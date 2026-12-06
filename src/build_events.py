# -*- coding: utf-8 -*-
"""스텝백 🏆 이벤트 페이지(events.html) 빌드 — 공식 이벤트 데이터를 index.html 과 같은 방식으로 암호화합니다.

    python3 src/build_events.py            # .entry-code 사용
    python3 src/build_events.py --code 2015

데이터 출처: /workspace/stepback_events_board_data.py (공용 보드 데이터) + basketball/stepback-events-official.md 의 회차별 근거표
배포물: events.html (선수 이름은 암호문으로만 들어갑니다)
"""
import argparse, base64, gzip, hashlib, importlib.util, io, json, os, re, secrets, sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)
ITER = 200000
b64 = lambda b: base64.b64encode(b).decode("ascii")
read = lambda p: io.open(p, encoding="utf-8").read()

ROUNDS = [
    dict(no=6, week="26년 3차", date="2026-03-01", kind="챌린지로 간주 (1등 제비뽑기 + 2/3/4등 자유투)",
         winners=[["박덕원", 1, "농구더플백", 3], ["김영수", 2, "농구양말", 0], ["이신효", 2, "농구양말", 0], ["정동현", 2, "맥주잔", 0]]),
    dict(no=7, week="26년 4차", date="2026-04-05", kind="챌린지 게임 + 자유투 대회",
         winners=[["이신효", 1, "커피머신세트", 3], ["정돈욱", 2, "대형텀블러", 2], ["박해성", 3, "마사지스틱", 1],
                  ["정동현", "자유투 1위", "마사지스틱", 2]]),
    dict(no=8, week="26년 5차", date="2026-05-10", kind="챌린지 게임 + 미니 자유투 대회 (자유투 1위 정승필 → 챌 2등으로 표기)",
         winners=[["김영수", 1, "나이키더플백", 3], ["정돈욱", 2, "NBA반팔티", 2], ["김인호", 3, "농구양말", 1],
                  ["정승필", "챌 2등", "마사지스틱", 2]]),
    dict(no=9, week="26년 6차", date="2026-06-07", kind="챌린지 게임",
         winners=[["김학현", 1, "언더아머농구화", 3], ["박해성", 2, "NBA반팔티", 2], ["이신효", 3, "NBA반팔티", 1]]),
    dict(no=10, week="26년 7차", date="2026-07-05", kind="챌린지 게임",
         winners=[["권태욱", "공동 1등", "농구공+방향제", 3], ["박덕원", "공동 1등", "헤어드라이기", 3],
                  ["정돈욱", "공동 2등", "NBA반팔티", 2], ["양정열", "공동 2등", "NBA반팔티", 2]]),
    dict(no=11, week="26년 8차", date="2026-08-02", kind="챌린지 게임",
         winners=[["김학현", "공동 1등", "농구화", 3], ["정동현", "공동 1등", "농구가방", 3], ["이신효", 3, "반팔티", 1]]),
    dict(no=12, week="26년 9차", date="2026-09-06", kind="챌린지 게임",
         winners=[["권태욱", "공동 1등", "휴대용선풍기", 3], ["김인호", "공동 1등", "농구가방", 3],
                  ["정승필", "공동 3등", "반팔티", 1], ["박해성", "공동 3등", "비치타올", 1]]),
    dict(no=13, week="26년 10차", date="2026-10-04", kind="챌린지 게임",
         winners=[["정돈욱", 1, "농구가방", 3], ["박덕원", 2, "MLB장우산", 2], ["권태욱", 3, "비치타올", 1], ["이승진", 4, "양말", 0]]),
    dict(no=14, week="26년 11차", date="2026-11-01", kind="챌린지 게임",
         winners=[["박해성", 1, "농구가방", 3], ["정동현", 2, "오버핏티셔츠", 2], ["김학현", 3, "오버핏티셔츠", 1], ["정돈욱", 4, "양말", 0]]),
    # 2026-12-06 — 12/01 확정 특별 규칙: 챌린지 1등 미경험자 대상 1회성, 모든 상품을 1등(3점)으로 카운트
    dict(no=15, week="26년 12차", date="2026-12-06",
         kind="특별 이벤트 — 챌린지 1등 미경험자 대상 1회성 · 모든 상품을 1등(3점)으로 카운트",
         winners=[["이가람", 1, "농구가방", 3], ["이승진", 1, "스마트체중계", 3], ["권태인", 1, "긴팔티", 3],
                  ["이준평", 1, "유니폼-사이즈오류제품", 3], ["이진세", 1, "유니폼-사이즈오류제품", 3],
                  ["양정열", 1, "비치타올", 3], ["정승필", 1, "비치타올", 3], ["김준성", 1, "비치타올", 3],
                  ["빈기호", 1, "비치타올", 3]]),
]


def load_board():
    spec = importlib.util.spec_from_file_location("board", os.path.join(ROOT, "stepback_events_board_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# 2026-12-03 — 이벤트 대상 정회원 18명(주최자 김영익 제외)을 누적 순위에 표시합니다.
#   수상자 12명 + 0개·0점 정회원 6명(이가람·빈기호·이준평·이진세·권태인·김준성).
#   게스트 4명(김재욱·강종은·김태원·박지수)은 순위표에 넣지 않고 아래 '게스트' 줄에만 둡니다.
REGULAR_ZERO = []   # 2026-12-06 15회에서 정회원 전원이 수상 → 0개·0점 정회원 없음


def build_data():
    m = load_board()
    players = []
    for (name, cnt, pts, detail, goods, _av, lim, pos) in m.PLAYERS:
        players.append(dict(rank=int(pos), name=name, goods=cnt, points=pts, detail=detail,
                            items=goods, limit=lim, zero=False))
    zero_map = {n: c[0] for (n, _av, c) in m.ZEROS}
    nxt = len(players) + 1
    for name in REGULAR_ZERO:
        players.append(dict(rank=nxt, name=name, goods=0, points=0,
                            detail="0개 · 0점 · 다음 이벤트를 노립니다",
                            items=[], limit=None, zero=True))
        nxt += 1
    # 주최자(김영익)는 순위·게스트 어디에도 넣지 않습니다(이벤트 대상 18명).
    HOST_EXCLUDE = {"김영익"}
    guests = [n for n in m.ZEROS_OTHER if n not in REGULAR_ZERO and n not in HOST_EXCLUDE]
    zeros = [dict(name=n, cheer=dict(zip([z[0] for z in m.ZEROS], [z[2][0] for z in m.ZEROS])).get(n, "다음 이벤트를 노립니다")) for n in guests]
    rules = [dict(no=r[0], label=r[1], text=r[2]) for r in m.RULES]
    data = dict(
        title="스텝백 공식 이벤트",
        updated="2026-12-06",
        total=dict(players=len(players), awarded=len(m.PLAYERS), goods=43, points=89,
                   rounds="6~15회 (10개 회차)", max=12),
        players=players,
        zeros=zeros,
        zerosOther=[n for n in m.ZEROS_OTHER if n in REGULAR_ZERO],
        rules=rules,
        footnotes=m.FOOTNOTES,
        rounds=ROUNDS,
        badges=dict(w2=m.BADGE_W2_FULL, cond=m.BADGE_COND_FULL),
    )
    return data


def shared_salt():
    """공용 salt(src/enc_salt.b64)를 씁니다 — 같은 입장 코드에서 같은 키가 유도되어,
    메인에서 한 번 입장한 기기(localStorage 의 키)로 events.html 이 바로 열립니다.
    (공용 salt 파일이 없으면 index.html 의 ENC salt 로 대체합니다.)"""
    sfile = os.path.join(SITE, "src", "enc_salt.b64")
    if os.path.exists(sfile):
        s = read(sfile).strip()
        if s:
            return base64.b64decode(s)
    p = os.path.join(SITE, "index.html")
    if not os.path.exists(p):
        sys.exit("index.html 이 없습니다. 먼저 python3 src/build_site.py 로 메인을 빌드하세요.")
    m = re.search(r'"salt":"([A-Za-z0-9+/=]+)"', read(p))
    if not m:
        sys.exit("index.html 에서 ENC salt 를 찾지 못했습니다.")
    return base64.b64decode(m.group(1))


def encrypt(payload, code):
    plain = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw = gzip.compress(plain, 9)
    salt, iv = shared_salt(), secrets.token_bytes(12)
    key = hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, ITER, dklen=32)
    ct = AESGCM(key).encrypt(iv, raw, None)
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": ITER, "cipher": "AES-GCM", "zip": "gzip",
            "salt": b64(salt), "iv": b64(iv), "ct": b64(ct), "raw": len(plain)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code")
    args = ap.parse_args()
    code = (args.code or os.environ.get("STEPBACK_ENTRY_CODE") or "").strip()
    code_file = os.path.join(SITE, ".entry-code")
    if not code and os.path.exists(code_file):
        code = read(code_file).strip()
    if not code:
        sys.exit("입장 코드가 없습니다 (.entry-code 또는 --code)")

    data = build_data()
    enc = encrypt(data, code)
    tpl = read(os.path.join(SITE, "src", "events.template.html"))
    out = tpl.replace("/*__ENC__*/", json.dumps(enc, separators=(",", ":")))
    # 누출 검사 — 선수 이름이 HTML 소스에 평문으로 남으면 중단
    names = [p["name"] for p in data["players"]] + [z["name"] for z in data["zeros"]] + data["zerosOther"]
    leaks = [n for n in names if n and n in out]
    if leaks:
        sys.exit("빌드 중단 — 평문 이름 노출: " + ", ".join(leaks))
    if code in out:
        sys.exit("빌드 중단 — 입장 코드가 소스에 그대로 있음")
    io.open(os.path.join(SITE, "events.html"), "w", encoding="utf-8", newline="\n").write(out)
    io.open(os.path.join(SITE, "src", "events.data.json"), "w", encoding="utf-8").write(
        json.dumps(data, ensure_ascii=False, indent=1))
    print("events.html", f"{len(out.encode('utf-8')):,} bytes", "· 암호문", f"{len(enc['ct']):,} chars",
          "· 평문 이름 검사 통과", len(names))


if __name__ == "__main__":
    main()
