# -*- coding: utf-8 -*-
"""스텝백 웹페이지용 DATA 생성 + 누적 기록 검증.

원본:
  basketball/stepback-records.md
  basketball/stepback-guests.md
  basketball/2026-12-06-스텝백-개인스탯.md   (최신 회차 전체기록 · 시즌 누적)
  basketball/2026-11-29-스텝백-개인스탯.md   (직전 회차 전체기록)
  basketball/2026-11-22-스텝백-개인스탯.md   (그 이전 회차 전체기록 · 로스터/팀 편성 규칙)
출력:
  stepback-basketball-site/src/data.json   (평문 — 배포 금지, .gitignore 대상)
"""
import io, json, os, re, sys, math

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)

def read(p):
    return io.open(os.path.join(ROOT, p), encoding="utf-8").read()

rec = read("basketball/stepback-records.md")
gst = read("basketball/stepback-guests.md")
stat = read("basketball/2026-12-06-스텝백-개인스탯.md")
stat_prev = read("basketball/2026-11-29-스텝백-개인스탯.md")
stat_rules = read("basketball/2026-11-22-스텝백-개인스탯.md")   # 로스터·팀 편성 규칙 전용(매주 고정)
hist = read("basketball/2026-10-25~11-15-스텝백-개인스탯.md")
PREVIEW_PATH = "basketball/stepback-match-preview.md"
prev_txt = read(PREVIEW_PATH) if os.path.exists(os.path.join(ROOT, PREVIEW_PATH)) else ""

def clean(s):
    return s.replace("**", "").replace("`", "").strip()

def rows(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|") and not re.match(r"^\|[\s\-:|]+\|$", line):
            out.append([c.strip() for c in line.strip("|").split("|")])
    return out

def wdl(s):
    """'59승 4무 31패' / '5승 2패' -> (w, d, l)"""
    s = clean(s)
    w = re.search(r"(\d+)승", s)
    d = re.search(r"(\d+)무", s)
    l = re.search(r"(\d+)패", s)
    return (int(w.group(1)) if w else 0,
            int(d.group(1)) if d else 0,
            int(l.group(1)) if l else 0)

def name_of(cell):
    c = clean(cell)
    # 이름 옆 '(구분)' 표기는 로스터 role 에서 관리하므로 이름에서 걷어낸다
    c = re.sub(r"\*?\(\s*(?:준회원|게스트)\s*\)\*?", " ", c)
    c = re.sub(r"\s{2,}", " ", c).strip()
    perfect = "[개근]" in c
    c = c.replace("[개근]", "").strip()
    return c, perfect

# ---------------------------------------------------------------- 정규 / 순위 외
reg_block = rec.split("## 🏆 정규 순위")[1].split("## ⏳ 순위 외")[0]
out_block = rec.split("## ⏳ 순위 외")[1].split("## 🎖️ 시즌 하이라이트")[0]

members = []
for r in rows(reg_block)[1:]:
    name, perfect = name_of(r[1])
    weeks = int(re.search(r"(\d+)회", r[2]).group(1))
    att = float(re.search(r"\(([\d.]+)%\)", r[2]).group(1))
    games = int(re.search(r"(\d+)경기", r[3]).group(1))
    w, d, l = wdl(r[4])
    rate = float(clean(r[5]).replace("%", ""))
    tw, td, tl = wdl(r[6])
    hw, hd, hl = wdl(r[7])
    members.append(dict(rank=int(clean(r[0])), name=name, weeks=weeks, att=att,
                        games=games, w=w, d=d, l=l, rate=rate,
                        two=dict(w=tw, d=td, l=tl), three=dict(w=hw, d=hd, l=hl),
                        perfect=perfect))

outsiders = []
for r in rows(out_block)[1:]:
    name, perfect = name_of(r[1])
    weeks = int(re.search(r"(\d+)회", r[2]).group(1))
    att = float(re.search(r"\(([\d.]+)%\)", r[2]).group(1))
    games = int(re.search(r"(\d+)경기", r[3]).group(1))
    w, d, l = wdl(r[4])
    rate = float(clean(r[5]).replace("%", ""))
    note = clean(r[6])
    outsiders.append(dict(rank=clean(r[0]), name=name, weeks=weeks, att=att,
                          games=games, w=w, d=d, l=l, rate=rate, note=note,
                          perfect=perfect))

absent = []        # 미출전 정회원
absent_guests = [] # 미출전 게스트 (로스터에만 등록)
for pat, bucket in ((r"미출전 정회원 \((\d+)명\): ([^\n]+)", absent),):
    m = re.search(pat, rec)
    if m:
        names = m.group(2).split("—")[0]
        bucket.extend([a.strip() for a in names.split(",") if a.strip()])
m = re.search(r"미출전 게스트 \((\d+)명\): ([^\n]+)", gst)
if m:
    names = m.group(2).split("—")[0]
    absent_guests.extend([a.strip() for a in names.split(",") if a.strip()])

# ---------------------------------------------------------------- 게스트
guests = []
for r in rows(gst.split("## 📊 게스트 누적 전적")[1])[1:]:
    name, _ = name_of(r[1])
    weeks = int(re.search(r"(\d+)회?", r[2]).group(1))
    w, d, l = wdl(r[3])
    rate = float(clean(r[4]).replace("%", ""))
    dates = [x.strip() for x in r[5].split(",")]
    guests.append(dict(rank=int(clean(r[0])), name=name, weeks=weeks, w=w, d=d, l=l,
                       rate=rate, dates=dates, absent=False))

# 출전 기록이 없는 게스트(로스터에만 등록) — 순위 맨 뒤, 출전 0회로 표기
guest_rows_played = len(guests)
for nm in absent_guests:
    guests.append(dict(rank=guest_rows_played + 1 + absent_guests.index(nm), name=nm, weeks=0,
                       w=0, d=0, l=0, rate=None, dates=[], absent=True, first=False))

# ---------------------------------------------------------------- 주간 로그
log = rec.split("## 📅 주간 경기 로그")[1]
blocks = re.split(r"^### ", log, flags=re.M)[1:]

TEAM_RE = re.compile(r"([가-힣]{2,4})\s+(\d+)승(\d+)무(\d+)패")
GAME_RE = re.compile(r"^\s*-\s*([가-힣A-Za-z0-9]+)\s+(\d+)\s*:\s*(\d+)\s+([가-힣A-Za-z0-9]+)")

weeks = []
for b in blocks:
    lines = b.split("\n")
    head = lines[0].strip()
    dm = re.match(r"(\d{4}-\d{2}-\d{2})\s*·\s*(.+)$", head)
    date, wtype = dm.group(1), dm.group(2).strip()

    body = "\n".join(lines[1:])
    memos = []
    stat_line = None
    youtube = None
    score_lines, roster_line = [], None
    mode = None
    for ln in lines[1:]:
        if "**팀 성적**" in ln:
            stat_line = ln.split("**팀 성적**:")[1].strip(); mode = None
        elif "**유튜브**" in ln or "**경기 영상**" in ln:
            v = ln.split("**:", 1)[1].strip() if "**:" in ln else ""
            youtube = v or youtube; mode = None
        elif "**메모**" in ln:
            memos.append(ln.split("**메모**:")[1].strip()); mode = None
        elif "**스코어**" in ln:
            mode = "score"
        elif "**명단**" in ln:
            mode = "roster"; roster_line = ln.split("**명단**:")[1].strip()
        elif mode == "score" and re.match(r"^\s*-\s*", ln):
            score_lines.append(ln.strip())

    standings = []
    if stat_line:
        for i, mm in enumerate(TEAM_RE.finditer(stat_line)):
            standings.append(dict(team=mm.group(1), w=int(mm.group(2)),
                                  d=int(mm.group(3)), l=int(mm.group(4)), diff=0, pos=i + 1))
    by_team = {s["team"]: s for s in standings}

    games = []
    for ln in score_lines:
        gm = GAME_RE.match(ln)
        if not gm:
            continue
        a, as_, bs, bb = gm.group(1), int(gm.group(2)), int(gm.group(3)), gm.group(4)
        if "무승부" in ln:
            win = "무"
        else:
            wm = re.search(r"\*\*([^*]+?)\s*승\*\*", ln)
            win = wm.group(1).strip() if wm else ("A" if as_ > bs else "B" if bs > as_ else "무")
        # 원본 기록지에 쿼터 누적 점수(1Q 18:12 → 2Q …)가 적힌 줄은 그대로 담아 둡니다
        quarters = [[int(qm2.group(2)), int(qm2.group(3))]
                    for qm2 in re.finditer(r"(\d)Q\s*(\d+)\s*:\s*(\d+)", ln)]
        games.append(dict(a=a, as_=as_, b=bb, bs=bs, win=win, quarters=quarters))
        if a in by_team:
            by_team[a]["diff"] += as_ - bs
        if bb in by_team:
            by_team[bb]["diff"] += bs - as_

    rosters = {}
    if roster_line:
        for team, names in re.findall(r"([가-힣]{2,4})\(([^)]*)\)", roster_line):
            cells = [n.strip() for n in names.split(",") if n.strip()]
            if len(cells) == 1 and ("미기재" in cells[0] or cells[0] == ""):
                cells = []
            rosters[team] = cells

    order = {s["team"]: i for i, s in enumerate(standings)}
    # 미출전(백업 등)은 항상 뒤로, 출전 팀만 순위를 매긴다
    standings.sort(key=lambda s: (0 if (s["w"] + s["d"] + s["l"]) > 0 else 1,
                                  -s["w"], -s["d"], -s["diff"], order[s["team"]]))
    pos = 0
    prev_key = None
    for i, s in enumerate(standings):
        if (s["w"] + s["d"] + s["l"]) > 0:
            key = (s["w"], s["d"], s["l"])
            if prev_key is not None and key == prev_key:
                s["pos"] = standings[i - 1]["pos"]
            else:
                s["pos"] = i + 1
            s["tie"] = False
            prev_key = key
        else:
            s["pos"] = None
            prev_key = None
    # 같은 순위(공동) 표시 — 승패가 같으면 득실차로 가르지 않습니다
    counts = {}
    for s in standings:
        if s["pos"]:
            counts[s["pos"]] = counts.get(s["pos"], 0) + 1
    for s in standings:
        s["tie"] = bool(s["pos"]) and counts[s["pos"]] > 1

    sheet = dict(standings=standings, games=games, rosters=rosters,
                 labeled=bool(rosters), note=memos[-1] if memos else "")
    weeks.append(dict(date=date, type=wtype, sheets=[sheet], youtube=youtube,
                      note=memos[0] if memos else ""))

# 교류전(토요일 등 정규 일요일 회차 밖 경기)은 정규 집계에서 빼고 따로 담는다 —
# 회차 수·참여율·개근·승패 산정에 전혀 영향을 주지 않습니다(2026-12-02 사용자 요청).
friendly = [w for w in weeks if "교류" in w["type"]]
weeks = [w for w in weeks if "교류" not in w["type"]]

# 같은 날짜(2/15) 두 장은 한 회차로 합친다 — 개인 집계는 장별 팀 성적을 따로 적용
merged = []
for wk in weeks:
    if merged and merged[-1]["date"] == wk["date"]:
        merged[-1]["sheets"].extend(wk["sheets"])
        merged[-1]["note"] = (merged[-1]["note"] + " / " + wk["note"]).strip(" /")
    else:
        merged.append(wk)
weeks = merged


def label(d):
    return d[5:7] + "/" + d[8:10]

# ---------------------------------------------------------------- 검증: 로스터 재계산
calc = {}
for wk in weeks:
    for sheet in wk["sheets"]:
        by_team = {s["team"]: s for s in sheet["standings"]}
        for team, names in sheet["rosters"].items():
            st = by_team.get(team, dict(w=0, d=0, l=0))
            for nm in names:
                c = calc.setdefault(nm, dict(w=0, d=0, l=0, weeks=set(),
                                             two=dict(w=0, d=0, l=0), three=dict(w=0, d=0, l=0)))
                c["w"] += st["w"]; c["d"] += st["d"]; c["l"] += st["l"]
                c["weeks"].add(wk["date"])
                key = "two" if wk["type"].startswith("2") else "three"
                c[key]["w"] += st["w"]; c[key]["d"] += st["d"]; c[key]["l"] += st["l"]

errors = []
def check(p, kind):
    c = calc.get(p["name"])
    if not c:
        errors.append(f"{kind} 미출전? {p['name']}")
        return
    got = (c["w"], c["d"], c["l"])
    exp = (p["w"], p["d"], p["l"])
    if got != exp:
        errors.append(f"{kind} {p['name']}: 표 {exp} vs 계산 {got}")
    if len(c["weeks"]) != p["weeks"]:
        errors.append(f"{kind} {p['name']}: 출전 {p['weeks']} vs 계산 {len(c['weeks'])}")
    if kind == "정규" and ("two" in p):
        if (c["two"]["w"], c["two"]["d"], c["two"]["l"]) != (p["two"]["w"], p["two"]["d"], p["two"]["l"]):
            errors.append(f"{kind} {p['name']}: 2파전 표 {p['two']} vs 계산 {c['two']}")
        if (c["three"]["w"], c["three"]["d"], c["three"]["l"]) != (p["three"]["w"], p["three"]["d"], p["three"]["l"]):
            errors.append(f"{kind} {p['name']}: 3파전 표 {p['three']} vs 계산 {c['three']}")

for p in members:
    check(p, "정규")
for p in outsiders:
    check(p, "순위외")
for g in guests:
    if not g["absent"]:
        check(g, "게스트")

unknown = sorted(set(calc) - set(m["name"] for m in members) - set(o["name"] for o in outsiders)
                 - set(g["name"] for g in guests))
if unknown:
    errors.append("명단에만 있는 이름: " + ", ".join(unknown))

# 순위 검증 — 2026-12-12 정렬 규칙: 승률 내림차순 → 해당 기간 참석(출전 주수) 많은 순
#   → 둘 다 같으면 순위를 가르지 않고 공동 순위(1, 1, 1, 4). 이름은 표시 순서만 정합니다.
_ord = sorted(members, key=lambda p: (-p["rate"], -p["weeks"], p["name"]))
_calc_rank, _prev_key, _prev_rank = [], None, 0
for _i, _p in enumerate(_ord):
    _k = (_p["rate"], _p["weeks"])
    _r = _prev_rank if (_i and _k == _prev_key) else _i + 1
    _calc_rank.append(_r)
    _prev_key, _prev_rank = _k, _r
if [_p["rank"] for _p in _ord] != _calc_rank:
    errors.append("정규 순위 불일치: " + ", ".join(
        f"{_p['rank']}(계산 {_calc_rank[_i]}) {_p['name']}" for _i, _p in enumerate(_ord)))

two_n = sum(1 for w in weeks if w["type"].startswith("2"))
three_n = sum(1 for w in weeks if w["type"].startswith("3"))
games_n = sum(len(s["games"]) for w in weeks for s in w["sheets"])

# ---------------------------------------------------------------- 출석부(2026-12-03)
# 상태 정의와 인원별 예외(부상 등)입니다. 새 분류는 여기에만 추가하면 사이트 표·범례·합계가 따라갑니다.
#   예: ATT_OVERRIDE = {"2026-11-22": {"김영익": "inj"}}   ← 경기일에 그 주차에 못 뛴(부상) 인원
ATT_STATUS = [
    {"id": "in", "label": "출석", "short": "출"},
    {"id": "out", "label": "불참", "short": "불"},
    {"id": "inj", "label": "부상", "short": "부"},
]
# 부상 자동 표시 — {이름: 시작일}. 시작일 주차부터 "경기 결과에 출전 기록이 다시 나타나기 전까지"
# 자동으로 '부'(부상)로 표시하고 합계에서도 '부'로 셉니다. 다시 출전한 주차부터는 원래대로 돌아갑니다.
ATT_INJ_FROM = {"정돈욱": "2026-11-29", "김준성": "2026-12-06", "김영수": "2026-08-09"}
# 해당 주차만 '-' 로 표시(합계 미산입) — 예: 새로 합류한 회원의 첫 주차
ATT_NONE = {"권태인": "2026-11-29"}
ATT_OVERRIDE = {}


def _att_played(name, wk):
    for sh in wk.get("sheets", []):
        for tm, names in (sh.get("rosters") or {}).items():
            if name in (names or []):
                return True
    return False


for _nm, _from in ATT_INJ_FROM.items():
    _ret = next((w["date"] for w in weeks if w["date"] >= _from and _att_played(_nm, w)), None)
    for w in weeks:
        if w["date"] < _from:
            continue
        if _ret and w["date"] >= _ret:
            continue
        if _att_played(_nm, w):
            continue
        ATT_OVERRIDE.setdefault(w["date"], {})[_nm] = "inj"
for _nm, _d in ATT_NONE.items():
    if any(w["date"] == _d for w in weeks):
        ATT_OVERRIDE.setdefault(_d, {})[_nm] = "none"
if ATT_OVERRIDE:
    print("출석부 예외:", ATT_OVERRIDE)

print(f"주차 {len(weeks)} (2파전 {two_n} / 3파전 {three_n}) · 경기 {games_n} · 기록지 {sum(len(w['sheets']) for w in weeks)}장")
print(f"정규 {len(members)} · 순위외 {len(outsiders)} · 게스트 {len(guests)}(미출전 {len(absent_guests)}) · 미출전 정회원 {absent}")
print("검증 오류:", errors if errors else "없음")

# ---------------------------------------------------------------- 스탯 · 누적
def parse_shot(cell):
    c = clean(cell)
    if c in ("-", "", "—"):
        return None
    m = re.match(r"([\d.]+)\s*/\s*([\d.]+)\s*\(([\d.]+)%\)", c)
    if not m:
        return None
    return dict(m=float(m.group(1)), a=float(m.group(2)), p=float(m.group(3)))

def num(cell):
    c = clean(cell)
    if c in ("-", "", "—"):
        return None
    try:
        return float(c)
    except ValueError:
        return None

def parse_stats(block):
    out = []
    for r in rows(block)[1:]:
        if len(r) < 14:
            continue
        rec_p = dict(
            name=clean(r[0]),
            fg2=parse_shot(r[1]), fg3=parse_shot(r[2]), ft=parse_shot(r[3]),
            pts=num(r[4]), orb=num(r[5]), drb=num(r[6]), ast=num(r[7]),
            stl=num(r[8]), blk=num(r[9]), to=num(r[10]), pf=num(r[11]),
            mvp=num(r[12]), gp=num(r[13]),
        )
        rec_p["reb"] = (rec_p["orb"] or 0) + (rec_p["drb"] or 0)
        # 쿼터당 평균득점 = 총득점 ÷ 출전수 (출전 0이면 없음)
        rec_p["ppg"] = round(rec_p["pts"] / rec_p["gp"], 1) if (rec_p["pts"] is not None and rec_p["gp"]) else None
        out.append(rec_p)
    return out

overall = parse_stats(stat.split("## 스텝백 누적기록")[0])
career = parse_stats(stat.split("## 스텝백 누적기록")[1].split("## 스텝백 정회원 신장")[0])
overall_prev = parse_stats(stat_prev.split("## 스텝백 누적기록")[0])
overall_prev2 = parse_stats(stat_rules.split("## 스텝백 누적기록")[0])

# --- 경기 날짜별 전체기록(12/06 최신 + 11/29 + 11/22 + 10/25~11/15 5주치) — 최신순
events = [dict(date="2026-12-06", rows=overall, tag=""),
          dict(date="2026-11-29", rows=overall_prev, tag=""),
          dict(date="2026-11-22", rows=overall_prev2, tag="")]
for sec in re.split(r"^## ", hist, flags=re.M)[1:]:
    head, _, body = sec.partition("\n")
    if "누적" in head:          # 11/8 기준 누적 스냅샷은 참고용 — 드롭다운에 넣지 않는다
        continue
    dm = re.search(r"(\d{4}-\d{2}-\d{2})", head)
    if not dm:
        continue
    events.append(dict(date=dm.group(1), rows=parse_stats(body), tag=""))   # `3G` 표기는 쓰지 않습니다
events.sort(key=lambda e: e["date"], reverse=True)
roster_block = stat_rules.split("## 스텝백 로스터(정회원·게스트) 신장")[1]

roster = []
for r in rows(roster_block)[1:]:
    if len(r) < 4:
        continue
    nm = clean(r[0])
    no = clean(r[1]); h = clean(r[2]); pos = clean(r[3])
    role = "게스트" if len(r) > 4 and "게스트" in clean(r[4]) else "정회원"
    # 최초 가입일(2026-12-02) — 로스터 표의 `최초 가입일` 열(YYYY-MM-DD). 창단일 가입자는 `(원년멤버)`.
    joined, founding = "", False
    if len(r) > 5:
        jm = re.search(r"(\d{4}-\d{2}-\d{2})", clean(r[5]))
        if jm:
            joined = jm.group(1)
            founding = ("원년" in clean(r[5])) or joined == "2015-07-19"
    roster.append(dict(name=nm, no=(None if no in ("-", "") else no),
                       height=(None if h in ("-", "") else int(h)), pos=pos,
                       posMain=pos.split("/")[0], role=role,
                       first=(len(r) > 4 and "첫출전" in clean(r[4])),
                       joined=joined, founding=founding))

# 로스터의 구분(정회원/게스트)을 순위 표에도 붙인다
ROLE = {r["name"]: r["role"] for r in roster}
for p in members + outsiders:
    p["role"] = ROLE.get(p["name"], "정회원")

# 2026-12-15 ⑩ 정회원↔게스트 전환 이력 — 정본에서 확인된 것만 넣는다.
#   개인 카드 `가입일` 아래에 `정회원 전환 26.11.29` 처럼 표시합니다.
#   출처: basketball/stepback-records.md·stepback-guests.md·stepback-roster.md 비고
ROLE_HISTORY = {
    "강종은": [dict(date="2026-11-27", to="게스트", frm="준회원", note="준회원 폐지")],
    "김태원": [dict(date="2026-11-27", to="게스트", frm="준회원", note="준회원 폐지")],
    "김재욱": [dict(date="2026-11-27", to="게스트", frm="준회원", note="준회원 폐지")],
    "박지수": [dict(date="2026-11-27", to="게스트", frm="준회원", note="준회원 폐지")],
    "권태인": [dict(date="2026-11-29", to="정회원", frm="게스트", note="게스트 10회·22경기 뒤 승격")],
    "김준성": [dict(date="2026-11-29", to="정회원", frm="게스트", note="11/29 첫 출전 뒤 등록")],
}

guest_names = [r["name"] for r in roster if r["role"] == "게스트"]
reg_names = [r["name"] for r in roster if r["role"] == "정회원"]
# 첫 출전 게스트(기록 없이 로스터에만 등록) — 사이트에서는 `게스트(첫출전)` 배지
FIRST_GUESTS = {r["name"] for r in roster if r.get("first")}
for g in guests:
    g["first"] = g["name"] in FIRST_GUESTS
if len(roster) != 23 or len(reg_names) != 19 or len(guest_names) != 4:
    errors.append(f"로스터 구분 인원 이상: 전체 {len(roster)} · 정회원 {len(reg_names)} · 게스트 {len(guest_names)} ({', '.join(guest_names)})")
# 게스트 표(출전 + 미출전)와 로스터 게스트가 일치하는지
if len(guests) != 76 or len([g for g in guests if not g["absent"]]) != 75:
    errors.append(f"게스트 인원 이상: 표 {len(guests)}명(미출전 {len(absent_guests)}) — 75 출전 + 1 미출전 기대")
missing_guest = [n for n in guest_names if n not in {g["name"] for g in guests}]
if missing_guest:
    errors.append("로스터 게스트가 게스트 표에 없음: " + ", ".join(missing_guest))
if len(members) != 15 or len(outsiders) != 4:
    errors.append(f"정규 순위 인원 이상: 정규 {len(members)} · 순위 외 {len(outsiders)} (15 · 4 기대)")

# --- 스탯 열 완비 검사 (2점·3점·자유투·ORB·DRB·리바총합·어시·스틸·블락·턴오버·파울·MVP·출전)
STAT_KEYS = ["pts", "ppg", "fg2", "fg3", "ft", "orb", "drb", "reb", "ast", "stl", "blk", "to", "pf", "mvp", "gp"]
for label, srows, exp in (("12/06", overall, 13), ("누적", career, 19)):
    missing = [(r["name"], k) for r in srows for k in STAT_KEYS if k not in r]
    if missing:
        errors.append(f"스탯 {label} 열 누락: {missing}")
    if len(srows) != exp:
        errors.append(f"스탯 {label} 인원 {len(srows)}명 (기록지 {exp}명)")
    for r in srows:
        if (r["orb"] or 0) + (r["drb"] or 0) != r["reb"]:
            errors.append(f"스탯 {label} {r['name']}: 리바총합 {r['reb']} != ORB+DRB")
        if r["gp"] and r["pts"] is not None:
            if r["ppg"] != round(r["pts"] / r["gp"], 1):
                errors.append(f"스탯 {label} {r['name']}: 평균 {r['ppg']} != {r['pts']}/{r['gp']}")
    if any(r["name"] != clean(r["name"]) for r in srows):
        errors.append(f"스탯 {label} 이름 정리 오류")

print(f"스탯: 12/06 {len(overall)}명 · 누적 {len(career)}명 · 로스터 {len(roster)}명 · 열 {len(STAT_KEYS)}종(리바총합 포함) 확인")
print(f"로스터 구분: 정회원 {len(reg_names)}명 · 게스트 {len(guest_names)}명 ({', '.join(guest_names)})")

# --- 경기 날짜별 기록(12/06·11/29·11/22·11/15·11/08·11/01·10/25) 검산
EXPECT_EVENTS = [("2026-12-06", 13, True), ("2026-11-29", 17, True), ("2026-11-22", 15, True),
                 ("2026-11-15", 12, True), ("2026-11-08", 14, True), ("2026-11-01", 12, False),
                 ("2026-10-25", 10, False)]
warn = []
if [e["date"] for e in events] != [x[0] for x in EXPECT_EVENTS]:
    errors.append("경기 날짜 목록 이상: " + ", ".join(e["date"] for e in events))
for e, (ed, en, has_mvp) in zip(events, EXPECT_EVENTS):
    rs = e["rows"]
    if len(rs) != en:
        errors.append(f"경기 {ed} 인원 {len(rs)}명 (기록지 {en}명)")
    if len({r["name"] for r in rs}) != len(rs):
        errors.append(f"경기 {ed} 이름 중복")
    for r in rs:
        if (r["orb"] or 0) + (r["drb"] or 0) != r["reb"]:
            errors.append(f"경기 {ed} {r['name']}: 리바총합 {r['reb']} != ORB+DRB")
        if r["gp"] and r["pts"] is not None and r["ppg"] != round(r["pts"] / r["gp"], 1):
            errors.append(f"경기 {ed} {r['name']}: 평균 {r['ppg']} != {r['pts']}/{r['gp']}")
        if has_mvp and r["mvp"] is None:
            errors.append(f"경기 {ed} {r['name']}: MVP 포인트 없음")
        if not has_mvp and r["mvp"] is not None:
            errors.append(f"경기 {ed} {r['name']}: MVP 포인트 {r['mvp']} (기록지에 없는 열)")
        # 총득점은 시트 원본 값 — 시트가 자유투 성공을 두 번 더하는 특성이 있어 참고 경고만 남긴다
        pm2 = r["fg2"]["m"] if r["fg2"] else 0
        pm3 = r["fg3"]["m"] if r["fg3"] else 0
        ftm = r["ft"]["m"] if r["ft"] else 0
        base = 2 * pm2 + 3 * pm3
        if r["pts"] is not None and min(abs(r["pts"] - (base + ftm)), abs(r["pts"] - (base + 2 * ftm))) > 0.01:
            warn.append(f"{ed} {r['name']}: 총득점 {r['pts']} · 샷합 {base} · 자유투 {ftm}")

print("경기별: " + " · ".join(f"{e['date'][5:]}{('(' + e['tag'] + ')') if e['tag'] else ''} {len(e['rows'])}명" for e in events))
print("총득점 검산 경고(시트 산식 차이):", warn if warn else "없음")

# ---------------------------------------------------------------- 매치 프리뷰 (경기 전 예상)
# basketball/stepback-match-preview.md — 회차(경기일)별 `### YYYY-MM-DD · 형식` 블록
#   - **작성**: YYYY-MM-DD
#   - **예상 1위**: 팀 승률%
#   - **팀별 예상**  ->  `- 팀명 승률% — 선수, 선수, …`
#   - **가상**: 가상선수 50.0%   (선택 · 가상 선수의 가정 승률)
#   - **메모**: 한 줄
def parse_previews(text):
    out = {}
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)   # 예시 블록은 주석이라 건너뜁니다
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)   # 코드블록 안 예시도 건너뜁니다
    for sec in re.split(r"^### ", text, flags=re.M)[1:]:
        head, _, body = sec.partition("\n")
        dm = re.match(r"(\d{4}-\d{2}-\d{2})\s*·\s*(.+?)\s*$", head.strip())
        if not dm:
            continue
        date, wtype = dm.group(1), dm.group(2)
        written, expected, note, teams = None, None, "", []
        fakes, exp_teams = {}, {}
        mode = None
        for ln in body.splitlines():
            s = ln.strip()
            if not s or s.startswith(">") or s.startswith("<!--") or s.startswith("#"):
                continue
            if "**작성**" in s:
                written = clean(re.split(r"[:：]", s, 1)[1]) if re.search(r"[:：]", s) else None
                mode = None
            elif "**예상 1위**" in s:
                mv = re.search(r"([^\s:：]+)\s+([\d.]+)\s*%?", s.split("**", 2)[-1])
                if mv:
                    expected = dict(team=mv.group(1).strip(), rate=float(mv.group(2)))
                mode = None
            elif "**팀별 예상**" in s:
                mode = "teams"
            elif "**예상 승패**" in s:
                # 선택 값 — 팀별 예상 전적 한 줄: `- 레드 2승 0패 또는 1승 1패`
                mode = "exp"
            elif "**가상**" in s or "**게스트(첫출전)**" in s:
                seg = re.split(r"[:：]", s, 1)[1] if re.search(r"[:：]", s) else ""
                for tok in re.split(r"[,·]", seg):
                    mf = re.match(r"^\s*([^\s]+)\s+([\d.]+)\s*%?\s*$", tok.strip())
                    if mf:
                        fakes[mf.group(1)] = float(mf.group(2))
                mode = None
            elif "**메모**" in s:
                note = clean(re.split(r"[:：]", s, 1)[1]) if re.search(r"[:：]", s) else ""
                mode = None
            elif mode == "teams" and re.match(r"^[-*]\s+", s):
                mt = re.match(r"^[-*]\s*(.+?)\s+([\d.]+)\s*%\s*(?:[—–\-]\s*)?(.*)$", s)
                if mt:
                    players = [p.strip() for p in re.split(r"[,·]", mt.group(3)) if p.strip()]
                    teams.append(dict(team=mt.group(1).strip(), rate=float(mt.group(2)), players=players))
            elif mode == "exp" and re.match(r"^[-*]\s+", s):
                me = re.match(r"^[-*]\s*(\S+)\s+(.+?)\s*$", s)
                if me:
                    exp_teams[me.group(1).strip()] = me.group(2).strip()
        teams.sort(key=lambda t: -t["rate"])
        if not teams:
            continue
        for t in teams:
            t["expected"] = exp_teams.get(t["team"], "")
        if not expected:
            expected = dict(team=teams[0]["team"], rate=teams[0]["rate"])
        out[date] = dict(date=date, type=wtype, written=written, expected=expected,
                         teams=teams, note=note, fakes=fakes)
    return out

previews = parse_previews(prev_txt)
print("매치 프리뷰:", ", ".join(f"{d}({p['type']}, {len(p['teams'])}팀)" for d, p in sorted(previews.items())) or "없음")
last_date = weeks[-1]["date"]
for d in previews:
    if d not in {w["date"] for w in weeks} and d < last_date:
        errors.append(f"프리뷰 날짜 {d} 가 회차 로그에 없습니다(오타?)")
upcoming = [previews[d] for d in sorted(previews) if d > last_date]

# ---------------------------------------------------------------- 하이라이트
MINW = math.ceil(len(weeks) * 0.4)   # 참여율 40% 기준 — 46회 -> 19회

best = max(members, key=lambda p: p["rate"])
most_w = max(members, key=lambda p: p["w"])
most_weeks = max(members, key=lambda p: p["weeks"])
perfect = [p["name"] for p in members if p["perfect"]]
h = dict(best=dict(name=best["name"], rate=best["rate"], w=best["w"], d=best["d"], l=best["l"]),
         mostWins=dict(name=most_w["name"], w=most_w["w"], rate=most_w["rate"]),
         mostWeeks=dict(name=most_weeks["name"], weeks=most_weeks["weeks"]),
         perfect=perfect)

# ---------------------------------------------------------------- POTM 일러스트
# 2026-12-03 — 이달의 선수 2K 카드에 넣는 김영수 애니 일러스트.
#   원본 downloads/potm-stepback-kimyeongsu-anime.png 를 웹용 webp(660px)로 줄여 data URI 로 담습니다.
#   data.json 은 암호화 빌드에만 쓰이므로 그림도 암호문 안에 들어가 평문 노출이 없습니다.
import base64
potm_art = {}
_art_path = os.path.join(SITE, "src", "potm-art-kimyeongsu.webp")
if os.path.exists(_art_path):
    potm_art["김영수"] = "data:image/webp;base64," + base64.b64encode(io.open(_art_path, "rb").read()).decode("ascii")
    print("POTM 일러스트:", list(potm_art), os.path.getsize(_art_path), "bytes")

# ---------------------------------------------------------------- 연도별 분기
# weeks[].year · weeks[].weekNo — 연도별 보기(2026 · 전체 누적)의 기준값.
# 새 해(2027 등) 기록이 들어오면 자동으로 years 에 추가되고 그 해 1주차부터 다시 셉니다.
years = sorted({w["date"][:4] for w in weeks})
_wk = {}
for w in weeks:
    y = w["date"][:4]
    _wk[y] = _wk.get(y, 0) + 1
    w["year"], w["weekNo"] = y, _wk[y]
print("연도:", ", ".join(f"{y} {_wk[y]}주차" for y in years))

data = dict(
    team="스텝백", teamEn="STEPBACK", venue="시흥 SH스포츠센터", day="일요일",
    period=dict(start=weeks[0]["date"], end=weeks[-1]["date"], weeks=len(weeks),
                sheets=sum(len(w["sheets"]) for w in weeks), games=games_n,
                two=two_n, three=three_n),
    criteria=dict(minRate=40, minWeeks=MINW, totalWeeks=len(weeks),
                  text=f"전체 {len(weeks)}회 중 참여율 40% 이상({MINW}회 이상) — 승률 내림차순 → 동률 시 해당 기간 참석(출전) 많은 순 → 같으면 공동 순위"),
    members=members, outsiders=outsiders, absent=absent, absentGuests=absent_guests,
    guests=guests, roster=roster, roleHistory=ROLE_HISTORY,
    rosterMeta=dict(total=len(roster), regular=len(reg_names), guest=len(guest_names),
                    founding=len([r for r in roster if r.get("founding")])),
    stats=dict(event=dict(date=events[0]["date"], tag=events[0]["tag"],
                          label=events[0]["date"][5:7] + "." + events[0]["date"][8:10] + " 경기", rows=events[0]["rows"]),
               career=dict(date=events[0]["date"], label="시즌 누적", rows=career),
               events=[dict(date=e["date"], tag=e["tag"],
                            label=e["date"][5:7] + "." + e["date"][8:10] + " 경기" + (" " + e["tag"] if e["tag"] else ""),
                            rows=e["rows"]) for e in events]),
    highlight=h,
    potmArt=potm_art,
    years=years,
    attendance=dict(status=ATT_STATUS, override=ATT_OVERRIDE),

    weeks=[dict(date=w["date"], type=w["type"], note=w["note"], sheets=w["sheets"],
                youtube=w.get("youtube"), preview=previews.get(w["date"]),
                year=w["year"], weekNo=w["weekNo"])
           for w in weeks],
    upcomingPreviews=upcoming,
    friendly=[dict(date=w["date"], type=w["type"], note=w["note"],
                   sheets=[dict(games=sh["games"], standings=sh["standings"]) for sh in w["sheets"]])
              for w in friendly],
)

out_path = os.path.join(SITE, "src", "data.json")
json.dump(data, io.open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("저장:", out_path, os.path.getsize(out_path), "bytes")
if errors:
    print("검증 오류(최종):", errors)
    sys.exit(1)
