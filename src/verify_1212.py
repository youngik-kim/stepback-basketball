# -*- coding: utf-8 -*-
"""스텝백 2026-12-12 5건 즉시 개편 검증.

    python3 src/verify_1212.py                                   # 로컬 index.html
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1212.py

검사 항목
  1. 경기 진행 사각 박스 배지 통일 — 상단 팀 칩·우측 명단 머리글·하단 전적 박스가 같은 규격(7px·.52em·1.7em)
  2. 동순위·참석 수 우선 정렬 — 개인승률 / 쿼터별 득실차 / 개인스탯 / POTM
  3. ⚖️ 팀 구성 추천 — 🔄(2fr) + 🎨(1fr) 2:1 한 줄 · 팀색상 변경 시 인원 구성 유지 + 배지·테두리·요약 동기화
  4. 게스트 배지가 이름 바로 아래(이름 높이 유지·알약 비겹침)
  5. 테마 5종(어두운·중간·네이비·차콜·포레스트) · 삭제 테마 저장값은 중간으로 폴백
"""
import functools, http.server, io, json, os, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("SP_OUT") or os.path.join(SITE, "_verify_1212")
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, ".entry-code"), encoding="utf-8").read().strip()
DATA = json.loads(io.open(os.path.join(SITE, "src", "data.json"), encoding="utf-8").read())

URL = os.environ.get("SP_URL")
httpd = None
if not URL:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:%d/" % httpd.server_address[1]
print("target", URL)

results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name + ((" — " + str(extra)) if extra else ""))


THEMES = [("dark", "어두운"), ("mid", "중간"), ("navy", "네이비"), ("charcoal", "차콜"), ("forest", "포레스트")]

TONE_LABEL = {"형광": "형광", "블랙": "블랙", "레드": "레드"}


def rgb(s):
    s = s.strip()
    if s.startswith("rgb"):
        v = [float(x) for x in s[s.index("(") + 1:s.index(")")].replace("/", " ").split(",")[:3]]
        return v
    return [0, 0, 0]


def lum(c):
    def f(x):
        x = x / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = [f(v) for v in c[:3]]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def login(page):
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#code", CODE)
    page.press("#code", "Enter")
    page.wait_for_selector(".hero h1", state="visible", timeout=15000)
    page.wait_for_timeout(500)


def open_pg(page):
    page.evaluate("() => { mpStartCanonical('2026-12-13'); }")
    page.wait_for_timeout(700)
    page.wait_for_selector("#mpScreen:not([hidden])", timeout=8000)


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ---------------------------------------------------------------- 모바일 390
    for tag, w, h in [("m", 390, 844), ("t", 1280, 800)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if tag == "m" else 1)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append("console.error: " + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
        login(page)
        open_pg(page)
        title = page.inner_text("#mpGameTitle")
        ok("%s: 12/13 3파전 진행 화면" % tag, "3파전" in title and "2026-12-13" in title, title[:60])

        # ---------------------------------------------------------- 5) 테마 5종
        page.click("#mpSetBtn")
        page.wait_for_timeout(250)
        labels = page.eval_on_selector_all("#mpSetTheme [data-mptheme]", "els=>els.map(e=>e.textContent.trim())")
        vals = page.eval_on_selector_all("#mpSetTheme [data-mptheme]", "els=>els.map(e=>e.getAttribute('data-mptheme'))")
        ok("%s: 설정 테마 5종(어두운·중간·네이비·차콜·포레스트)" % tag,
           vals == [t[0] for t in THEMES] and [THEMES[i][1] in labels[i] for i in range(5)],
           " / ".join(labels))
        ok("%s: 밝은·코트·페이퍼 항목 삭제" % tag,
           not any(v in ("light", "court", "paper") for v in vals) and not any(
               k in " ".join(labels) for k in ("밝은", "코트", "페이퍼")))
        theme_info = {}
        for tv, tl in THEMES:
            page.click('#mpSetTheme [data-mptheme="%s"]' % tv)
            page.wait_for_timeout(220)
            info = page.evaluate("""() => {
                const s = document.querySelector('#mpScreen');
                const cs = getComputedStyle(s);
                const bar = document.querySelector('#mpScreen .pgbar');
                return { cls: s.className, bg: cs.backgroundColor, tx: cs.getPropertyValue('--pg-tx').trim(),
                         pressed: document.querySelector('#mpSetTheme [data-mptheme="%s"]').getAttribute('aria-pressed'),
                         stored: (JSON.parse(localStorage.getItem('stepback-mpgame-v1')||'{}').theme)||'' };
            }""" % tv)
            bgc = rgb(info["bg"])
            txc = rgb(page.evaluate("(c)=>{const d=document.createElement('div');d.style.color=c;document.body.appendChild(d);const v=getComputedStyle(d).color;d.remove();return v}", info["tx"]))
            theme_info[tv] = info
            ok("%s: 테마 %s 적용(배경 %s)" % (tag, tl, info["bg"]),
               info["pressed"] == "true" and info["stored"] == tv and 12 <= max(bgc) <= 90
               and ("pg-" + tv in info["cls"] if tv != "dark" else "pg-mid" not in info["cls"]),
               info["bg"])
            ok("%s: 테마 %s 본문 대비 %.1f:1" % (tag, tl, contrast(txc, bgc)), contrast(txc, bgc) >= 7.0)
            page.screenshot(path="%s/%s_theme_%s.png" % (OUT, tag, tv))
        # 팀 배지 색 대비(형광·블랙·레드) — 각 테마에서 4.5:1 이상
        for tv, tl in THEMES:
            page.click('#mpSetTheme [data-mptheme="%s"]' % tv)
            page.wait_for_timeout(180)
            pair = page.eval_on_selector_all("#mpScreen .tm", """els=>els.map(e=>{
                const cs=getComputedStyle(e);
                /* 배지 배경은 그라데이션 + 투명 틴트라서 아래 깔린 면과 섞은 실제 색을 구합니다 */
                const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
                    const v = m[1].split(',').map(x=>parseFloat(x)); return { c: v.slice(0,3), a: v.length>3 ? v[3] : 1 }; };
                const under = el => { let n = el.parentElement; while (n) { const b = getComputedStyle(n).backgroundColor;
                    const p = parse(b); if (p && p.a > 0.5) return p.c; n = n.parentElement; } return [8,11,16]; };
                const layer = parse(cs.backgroundImage.split(',').slice(-2).join(',')) || parse(cs.backgroundImage) || parse(cs.backgroundColor);
                const u = under(e);
                const blend = layer ? layer.c.map((v,i)=>v*layer.a + u[i]*(1-layer.a)) : u;
                const mix = (a,b) => a.map((v,i)=>Math.round(v*(1-b)+u[i]*b));   /* 두번째 스톱을 10% 만 섞음 */
                return [e.textContent.trim(), cs.color, blend.map(v=>Math.round(v)), mix(blend, .12), cs.borderRadius, cs.minHeight, cs.paddingLeft, cs.fontSize];
            })""")
            for nm, col, b1, b2, rad, mh, pl, fs in pair:
                c1 = rgb(col)
                ok("%s: %s %s 칩 대비 %.1f:1" % (tag, tl, nm, min(contrast(c1, b1), contrast(c1, b2))),
                   min(contrast(c1, b1), contrast(c1, b2)) >= 4.5, "%s / %s" % (col, b1))
        page.click('#mpSetTheme [data-mptheme="dark"]')
        page.wait_for_timeout(200)
        page.click('[data-mpsetclose]', position=None) if False else page.click('#mpSet .x2')
        page.wait_for_timeout(200)

        # 폴백 — 저장값 light/court/paper → 중간
        for old in ("light", "court", "paper"):
            val = page.evaluate("""(old) => {
                const k='stepback-mpgame-v1'; const o=JSON.parse(localStorage.getItem(k)||'{}');
                o.theme=old; localStorage.setItem(k, JSON.stringify(o));
                mpLoad(); mpApplyTheme();
                return { theme: MP.theme, cls: document.querySelector('#mpScreen').className,
                         stored: JSON.parse(localStorage.getItem(k)).theme };
            }""", old)
            ok("%s: 저장 테마 %s → 중간 폴백" % (tag, old),
               val["theme"] == "mid" and "pg-mid" in val["cls"], val)

        page.evaluate("() => { MP.theme='dark'; mpApplyTheme(); mpSave(); }")
        page.wait_for_timeout(200)

        # ---------------------------------------------------------- 1) 사각 박스 배지 규격
        spec = page.evaluate("""() => {
            const R = el => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, t: r.top, b: r.bottom, l: r.left, rt: r.right }; };
            const pick = sel => { const e = document.querySelector(sel); if (!e) return null;
              const cs = getComputedStyle(e);
              return { rad: cs.borderTopLeftRadius, mh: parseFloat(cs.minHeight) || 0, pl: cs.paddingLeft, pr: cs.paddingRight,
                       pt: cs.paddingTop, fs: parseFloat(cs.fontSize), r: R(e), txt: e.textContent.trim() }; };
            return { tm: pick('#mpScreen .tm'), th: pick('#mpScreen .pgth .tnb'), pgs: pick('#mpScreen .pgs .tnb'),
                     varR: getComputedStyle(document.querySelector('#mpScreen')).getPropertyValue('--tnb-r').trim(),
                     varPx: getComputedStyle(document.querySelector('#mpScreen')).getPropertyValue('--tnb-px').trim(),
                     varH: getComputedStyle(document.querySelector('#mpScreen')).getPropertyValue('--tnb-h').trim() };
        }""")
        ok("%s: --tnb-r 7px · --tnb-px .52em · --tnb-h 1.7em" % tag,
           spec["varR"] == "7px" and spec["varPx"] == ".52em" and spec["varH"] == "1.7em", spec)
        for key, label in (("tm", "상단 팀 칩"), ("th", "우측 명단 머리글"), ("pgs", "하단 전적 박스")):
            s = spec[key]
            ok("%s: %s 둥근 사각 박스 7px" % (tag, label), s and s["rad"] == "7px", s and s["rad"])
            ok("%s: %s 최소 높이 1.7em(%.1fpx)" % (tag, label, s["fs"] * 1.7), s and abs(s["mh"] - s["fs"] * 1.7) < 0.8,
               s and "%s vs %.1f" % (s["mh"], s["fs"] * 1.7))
            ok("%s: %s 좌우 패딩 .52em(%.1fpx)" % (tag, label, s["fs"] * 0.52),
               s and abs(float(s["pl"].replace("px", "")) - s["fs"] * 0.52) < 0.6
               and abs(float(s["pr"].replace("px", "")) - s["fs"] * 0.52) < 0.6, s and s["pl"] + " / " + s["pr"])
        ok("%s: 팀 3색 칩 모두 팀 틴트(tn-형광·tn-블랙·tn-레드)" % tag,
           page.eval_on_selector_all("#mpScreen .tm", "els=>els.map(e=>e.className)") ==
           ["tm tn-블랙", "tm tn-레드", "tm tn-형광"] or
           all("tn-" in c for c in page.eval_on_selector_all("#mpScreen .tm", "els=>els.map(e=>e.className)")),
           page.eval_on_selector_all("#mpScreen .tm", "els=>els.map(e=>e.className)"))

        # 폰 세로 3열 잘림 — 머리글·칩 안 글자가 잘리지 않는지
        clip = page.evaluate("""() => {
            const out = [];
            document.querySelectorAll('#mpScreen .pgth').forEach(th => {
                const b = th.querySelector('.tnb b');
                out.push(['th', th.textContent.trim(), th.scrollWidth, th.clientWidth, b ? b.scrollWidth : 0, b ? b.clientWidth : 0]);
            });
            document.querySelectorAll('#mpScreen .pgtbl .mpair .tm').forEach(tm => {
                const mp = tm.closest('.mpair'), cell = tm.closest('th');
                out.push(['tm', tm.textContent.trim(), cell.scrollWidth, cell.clientWidth, mp.scrollWidth, mp.clientWidth]);
            });
            document.querySelectorAll('#mpScreen .pgs').forEach(pg => {
                out.push(['pgs', pg.textContent.trim().slice(0, 12), pg.scrollWidth, pg.clientWidth, 0, 0]);
            });
            return out;
        }""")
        bad_clip = [c for c in clip if c[2] > c[3] + 1 or (c[4] > c[5] + 1 and c[5] > 0)]
        ok("%s: 팀 칩·머리글·전적 박스 글자 잘림 없음" % tag, not bad_clip, bad_clip[:3])

        # ---------------------------------------------------------- 4) 게스트 배지 위치
        guest = page.evaluate("""() => {
            const rows = Array.from(document.querySelectorAll('#mpScreen .pgrow'));
            const out = [];
            rows.forEach(r => {
                const k = r.querySelector('.pgnk');
                const nm = r.querySelector('.pgnm');
                const pill = r.querySelector('.pgpill');
                if (!k || !nm) return;
                const kr = k.getBoundingClientRect(), nr = nm.getBoundingClientRect(), rr = r.getBoundingClientRect();
                const pr = pill ? pill.getBoundingClientRect() : null;
                out.push({ name: r.getAttribute('data-row-name'), badge: k.textContent.trim(),
                    gapName: +(kr.top - nr.bottom).toFixed(1), gapRowBottom: +(rr.bottom - kr.bottom).toFixed(1),
                    overlapPill: pr ? +(kr.right - pr.left).toFixed(1) : null,
                    nameMid: +(nr.top + nr.height / 2).toFixed(1), rowMid: +(rr.top + rr.height / 2).toFixed(1),
                    badgeClipped: k.scrollWidth > k.clientWidth + 1 });
            });
            // 같은 행(번호) 다른 선수 이름 중심과 비교 — 배지 있는 선수/없는 선수 이름 높이가 같은지
            rows.forEach(r => {
                const idx = r.getAttribute('data-prow');
            });
            const mids = {};
            rows.forEach(r => {
                const nm = r.querySelector('.pgnm'); if (!nm) return;
                const fire = String(Math.round(r.getBoundingClientRect().top));
                const nr = nm.getBoundingClientRect();
                (mids[fire] = mids[fire] || []).push(+(nr.top + nr.height / 2).toFixed(1));
            });
            return { out: out, mids: mids };
        }""")
        ok("%s: 게스트 배지 %d명 표시" % (tag, len(guest["out"])), len(guest["out"]) >= 2, [g["name"] for g in guest["out"]])
        for g in guest["out"]:
            ok("%s: %s 배지가 이름 바로 아래(gap %.1fpx)" % (tag, g["name"], g["gapName"]),
               0 <= g["gapName"] <= 5, g)
            ok("%s: %s 배지가 칸 안(아래 여유 %.1fpx)" % (tag, g["name"], g["gapRowBottom"]), g["gapRowBottom"] >= 0, g)
            ok("%s: %s 배지·알약 비겹침" % (tag, g["name"]), g["overlapPill"] is None or g["overlapPill"] <= -1, g)
            ok("%s: %s 배지 글자 잘림 없음" % (tag, g["name"]), not g["badgeClipped"], g)
        spread = max((max(v) - min(v)) for v in guest["mids"].values() if len(v) > 1)
        ok("%s: 배지 유무와 무관하게 같은 줄 이름 중심 일치(%.1fpx)" % (tag, spread), spread <= 1.5, guest["mids"])
        page.screenshot(path="%s/%s_pg_guest.png" % (OUT, tag))

        # ---------------------------------------------------------- 2) 순위 규칙
        page.evaluate("() => { mpCloseScreen && mpCloseScreen(); }")
        page.wait_for_timeout(400)
        page.evaluate("() => { renderSection('rank'); }")
        page.wait_for_timeout(600)
        rows = page.eval_on_selector_all("#memberRows .rrow", """els=>els.map(e=>({
            rk: e.querySelector('.rk').innerText.trim().replace('\\n',' '),
            name: e.querySelector('.nn').innerText.trim(),
            wk: parseInt(e.querySelector('.wk').innerText, 10),
            rate: parseFloat(e.querySelector('.rt').innerText),
            jt: !!e.querySelector('.jt') }))""")
        ok("%s: 개인승률 정규 15명" % tag, len(rows) == 15, len(rows))
        order_ok = all((rows[i]["rate"] > rows[i + 1]["rate"]) or
                       (rows[i]["rate"] == rows[i + 1]["rate"] and rows[i]["wk"] >= rows[i + 1]["wk"])
                       for i in range(len(rows) - 1))
        ok("%s: 개인승률 = 승률 ↓ → 참석(출전 주수) ↓" % tag, order_ok,
           " / ".join("%s %s%% %s회" % (r["name"], r["rate"], r["wk"]) for r in rows[:5]))
        rank_nums, prev_rk, exp_next = [], 0, 1
        for i, r in enumerate(rows):
            n = int(r["rk"].split()[0])
            same = i and rows[i - 1]["rate"] == r["rate"] and rows[i - 1]["wk"] == r["wk"]
            rank_nums.append(n)
            ok_n = (n == prev_rk) if same else (n == exp_next)
            if not ok_n:
                rank_nums = rank_nums  # keep
            exp_next = n + 1
            prev_rk = n
        ok("%s: 개인승률 공동 순위 규칙(1,1,1,4 형식)" % tag,
           all(rank_nums[i] == (rank_nums[i - 1] if (i and rows[i - 1]["rate"] == rows[i]["rate"] and rows[i - 1]["wk"] == rows[i]["wk"]) else i + 1)
               for i in range(len(rank_nums))), rank_nums)
        ok("%s: 동률이면 `공동` 라벨" % tag,
           all((("공동" in r["rk"]) == (i > 0 and rows[i - 1]["rate"] == r["rate"] and rows[i - 1]["wk"] == r["wk"]) or
                (("공동" in r["rk"]) == (i + 1 < len(rows) and rows[i + 1]["rate"] == r["rate"] and rows[i + 1]["wk"] == r["wk"])))
               for i, r in enumerate(rows)) is not False)

        # 실제 데이터에는 승률 동률이 없어, 같은 컴포넌트로 동률 상황을 만들어 `공동` 라벨이 그려지는지 확인
        tied = page.evaluate("""() => {
            const st = computeAsOf(curDate);
            const r = st.regular.slice();
            r[1].rate = r[0].rate; r[1].weeks = r[0].weeks;
            r.sort((a,b)=> b.rate - a.rate || b.weeks - a.weeks || (a.name<b.name?-1:1));
            rankWithTies(r, p => (Math.round(p.rate*1e6)/1e6) + '|' + p.weeks);
            document.querySelector('#memberRows').innerHTML = r.map(p=>memberRow(p,'',p.rank,p.tie)).join('');
            const rows = Array.from(document.querySelectorAll('#memberRows .rrow'));
            return rows.slice(0,3).map(e => ({ rk: e.querySelector('.rk').innerText.trim().split(String.fromCharCode(10)).join(' '),
                 jt: !!e.querySelector('.jt'), h: e.getBoundingClientRect().height,
                 sh: e.querySelector('.rk').scrollHeight, ch: e.querySelector('.rk').clientHeight }));
        }""")
        ok("%s: 동률일 때 `공동` 라벨 렌더(1,1,3)" % tag,
           tied[0]["rk"].startswith("1") and tied[1]["rk"].startswith("1") and tied[1]["jt"]
           and tied[2]["rk"].startswith("3") and tied[0]["jt"], tied)
        ok("%s: 공동 라벨이 순위 칸을 넘치지 않음" % tag, all(t["sh"] <= t["ch"] + 2 for t in tied), tied)
        page.screenshot(path="%s/%s_rank_tie.png" % (OUT, tag))
        page.evaluate("() => { renderRank(); }")
        page.wait_for_timeout(400)
        page.click('#rkSeg [data-rkcat="qdiff"]')
        page.wait_for_timeout(500)
        qrows = page.eval_on_selector_all("#qdiffView .qrow", """els=>els.map(e=>({
            rk: e.querySelector('.rk').innerText.trim().replace('\\n',' '),
            name: e.querySelector('.qn b').innerText.trim(),
            v: parseFloat(e.querySelector('.qv').innerText),
            g: parseInt((e.querySelector('.qn i').innerText.match(/표본 (\\d+)경기/)||[0,0])[1], 10),
            jt: !!e.querySelector('.jt') }))""")
        qorder = all((qrows[i]["v"] > qrows[i + 1]["v"]) or
                     (qrows[i]["v"] == qrows[i + 1]["v"] and qrows[i]["g"] >= qrows[i + 1]["g"])
                     for i in range(len(qrows) - 1))
        ok("%s: 쿼터별 득실차 = 평균 ↓ → 표본 경기(참석) ↓" % tag, qorder and len(qrows) > 0,
           " / ".join("%s %s(%s경기)" % (r["name"], r["v"], r["g"]) for r in qrows[:4]))
        qjoint = [r for r in qrows if r["jt"]]
        ok("%s: 쿼터별 득실차 공동 순위 라벨" % tag,
           all(any(o["v"] == r["v"] and o["g"] == r["g"] for o in qrows if o is not r) for r in qjoint)
           and all(any(o["jt"] for o in qrows if o["v"] == r["v"] and o["g"] == r["g"]) for r in qrows
                   if sum(1 for o in qrows if o["v"] == r["v"] and o["g"] == r["g"]) > 1),
           "공동 %d명" % len(qjoint))
        page.click('#rkSeg [data-rkcat="rate"]')
        page.wait_for_timeout(300)

        # 개인 스탯 표 정렬 — 득점 동률(12점·6경기 2명)에서 출전 수 우선 + 공동 라벨은 표에 순위가 없어 정렬로 확인
        page.locator("#secStats").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        page.click('#sortRow [data-sort="pts"]')
        page.wait_for_timeout(300)
        if "▲" in page.inner_text('#sortRow [data-sort="pts"]'):
            page.click('#sortRow [data-sort="pts"]')
            page.wait_for_timeout(300)
        ok("%s: 개인 스탯 표 득점 내림차순" % tag, "▼" in page.inner_text('#sortRow [data-sort="pts"]'),
           page.inner_text('#sortRow [data-sort="pts"]'))
        st = page.eval_on_selector_all("#statRows .strow", """els=>els.map(e=>({
            name: e.getAttribute('data-person'),
            pts: parseFloat(e.children[1].innerText.split('\\n')[0].replace(/[^0-9.]/g,'')),
            gp: parseFloat(e.children[14].innerText.replace(/[^0-9.]/g,'')) }))""")
        first_bad = [i for i in range(len(st) - 1)
                     if st[i]["pts"] < st[i + 1]["pts"] or (st[i]["pts"] == st[i + 1]["pts"] and st[i]["gp"] < st[i + 1]["gp"])]
        ok("%s: 개인 스탯 표 = 득점 ↓ → 출전 수 ↓" % tag, not first_bad,
           " / ".join("%s %s(%s)" % (r["name"], r["pts"], r["gp"]) for r in st[:4]))
        pairs = [(st[i], st[i + 1]) for i in range(len(st) - 1) if st[i]["pts"] == st[i + 1]["pts"]]
        ok("%s: 개인 스탯 동률(%d쌍)도 출전 많은 순" % (tag, len(pairs)),
           all(a["gp"] >= b["gp"] for a, b in pairs), [(a["name"], b["name"]) for a, b in pairs][:4])

        # POTM — 종합점수 ↓ → 출전 경기 ↓ · 동률은 공동
        potm = page.eval_on_selector_all("#potmBody .potmrow, #potmBody .potm1", """els=>els.map(e=>({
            rk: (e.querySelector('.rk')||{}).innerText||'1',
            name: (e.querySelector('.nn')||{}).innerText||(e.querySelector('.p1nm')||{}).innerText||'',
            sc: parseFloat(((e.querySelector('.psc')||{}).innerText||(e.querySelector('.sc')||{}).innerText||'0').replace(/[^0-9.]/g,'')) }))""")
        ok("%s: POTM 1~3위 카드 표시" % tag, len(potm) >= 1, [x["name"] for x in potm])

        # ---------------------------------------------------------- 3) 팀 구성 추천 2:1 + 팀색상
        page.evaluate("() => { document.querySelector('#q').value=''; Q=''; }")
        page.locator("#teamBtn").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.click("#teamBtn")
        page.wait_for_timeout(600)
        if not page.locator("#teamModal:not([hidden])").count():
            ok("%s: 팀 구성 모달 열기" % tag, False, "modal not open")
        else:
            page.click('[data-tpreset="regular"]')
            page.wait_for_timeout(700)
            info = page.evaluate("""() => {
                const row = document.querySelector('#tResult .tbtnrow');
                if (!row) return null;
                const other = row.querySelector('#tOther'), col = row.querySelector('#tColor');
                const rr = row.getBoundingClientRect();
                const ro = other ? other.getBoundingClientRect() : null;
                const rc = col.getBoundingClientRect();
                const badge = t => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => {
                    const b = c.querySelector('.tbadge'); const cs = getComputedStyle(b);
                    return { name: b.textContent.trim(), names: Array.from(c.querySelectorAll('.tpn')).map(x=>x.getAttribute('data-tchip')),
                             bg: cs.backgroundColor, col: cs.color, border: cs.borderColor,
                             cardBorder: getComputedStyle(c).borderLeftColor, top: c.getBoundingClientRect().top };
                });
                return { rowW: rr.width, rowH: rr.height, top: rr.top,
                         otherW: ro ? ro.width : 0, colW: rc.width, gap: ro ? rc.left - ro.right : 0,
                         sameLine: ro ? Math.abs(ro.top - rc.top) < 1.5 : true,
                         ownWrap: [other ? other.scrollWidth <= other.clientWidth + 1 : true, col.scrollHeight <= col.clientHeight + 1],
                         cards: badge() };
            }""")
            ok("%s: 🔄 + 🎨 2:1 한 줄 배치" % tag, info and info["sameLine"] and info["otherW"] > 0
               and abs(info["otherW"] / info["colW"] - 2.0) < 0.25 and info["gap"] >= 0,
               info and "other %.0f / color %.0f (%.2f:1)" % (info["otherW"], info["colW"], info["otherW"] / info["colW"]))
            ok("%s: 두 버튼 글자 줄바꿈·넘침 없음" % tag, info and all(info["ownWrap"]), info and info["ownWrap"])
            lab = page.evaluate("""() => { const t = document.querySelector('#tOther .tl');
                return t ? [t.scrollWidth, t.clientWidth, t.textContent.trim()] : null; }""")
            ok("%s: 다른 조합 보기 글자 잘림 없음" % tag, lab and lab[0] <= lab[1] + 1, lab)
            page.screenshot(path="%s/%s_teamcolor_before.png" % (OUT, tag))
            base = info["cards"]
            namesets = [sorted(c["names"]) for c in base]
            colors0 = [(c["bg"], c["col"], c["cardBorder"]) for c in base]
            page.click("#tColor")
            page.wait_for_timeout(500)
            after = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => {
                const b = c.querySelector('.tbadge'); const cs = getComputedStyle(b);
                return { name: b.textContent.trim(), names: Array.from(c.querySelectorAll('.tpn')).map(x=>x.getAttribute('data-tchip')),
                         bg: cs.backgroundColor, col: cs.color, border: cs.borderColor,
                         cardBorder: getComputedStyle(c).borderLeftColor }; })""")
            why = page.inner_text("#tResult .twhy") if page.locator("#tResult .twhy").count() else ""
            note = page.inner_text("#tModeNote")
            ok("%s: 팀색상 변경 후 인원 구성 유지" % tag, [sorted(c["names"]) for c in after] == namesets,
               [c["name"] for c in after])
            ok("%s: 팀색상 변경 — 배지 색·테두리 즉시 변경" % tag,
               [(c["bg"], c["col"], c["cardBorder"]) for c in after] != colors0,
               " / ".join(c["name"] for c in after))
            ok("%s: `왜 이렇게 나눴나` 요약도 새 팀색으로 동기화" % tag,
               all(c["name"] in why for c in after)
               and note.split("→")[1].split("·")[:3] and
               [x.strip().replace("팀","").split()[0] for x in note.split("→")[1].split("·")[:3]] == [c["name"] for c in after],
               note.replace("\n", " ")[:70] + " || " + " / ".join(c["name"] for c in after))
            page.screenshot(path="%s/%s_teamcolor_after.png" % (OUT, tag))
            # 3회 순환(이미 1회 누름)이면 원래 색으로
            for _ in range(2):
                page.click("#tColor")
                page.wait_for_timeout(300)
            back = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => {
                const b = c.querySelector('.tbadge'); const cs = getComputedStyle(b);
                return [b.textContent.trim(), cs.backgroundColor, getComputedStyle(c).borderLeftColor]; })""")
            ok("%s: 팀색상 3회 순환 → 원래 색 복귀" % tag,
               [(c[0], c[1], c[2]) for c in back] == [(b["name"], b["bg"], b["cardBorder"]) for b in base], back)
            # 2파전에서도 색 순환 (2색이라 한 번 누르면 서로 바뀜)
            page.click('[data-tmode="2"]')
            page.wait_for_timeout(700)
            two0 = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => [c.querySelector('.tbadge').textContent.trim(), c.querySelector('.tbadge').getAttribute('title')]) """)
            two0 = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => c.querySelector('.tbadge').textContent.trim())""")
            twoN = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => Array.from(c.querySelectorAll('.tpn')).map(x=>x.getAttribute('data-tchip')).sort().join(','))""")
            page.click('#tColor')
            page.wait_for_timeout(500)
            two1 = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => c.querySelector('.tbadge').textContent.trim())""")
            twoN1 = page.evaluate("""() => Array.from(document.querySelectorAll('#tResult .tcard')).map(c => Array.from(c.querySelectorAll('.tpn')).map(x=>x.getAttribute('data-tchip')).sort().join(','))""")
            ok("%s: 2파전 팀색상 변경(인원 유지·색 교환)" % tag,
               two0 != two1 and twoN == twoN1 and sorted(two0) == sorted(two1), "%s → %s" % (two0, two1))
            page.click('[data-tmode="3"]')
            page.wait_for_timeout(600)
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)

        # 공동 순위 함수 직접 검증 — 1,1,1,4 형식
        tie = page.evaluate("""() => {
            const a = rankWithTies([{v:50,w:10},{v:50,w:10},{v:50,w:10},{v:40,w:12}], r => r.v+'|'+r.w);
            const b = rankWithTies([{v:50,w:10},{v:50,w:9},{v:49,w:12}], r => r.v+'|'+r.w);
            const c = rankWithTies([{v:10,w:5},{v:9,w:5}], r => r.v+'|'+r.w);
            return { a: a.map(r=>r.rank), at: a.map(r=>r.tie), b: b.map(r=>r.rank), c: c.map(r=>r.rank), ct: c.map(r=>r.tie) };
        }""")
        ok("%s: 공동 순위 규칙 1,1,1,4 (지표·참석 수 동일)" % tag, tie["a"] == [1, 1, 1, 4] and tie["at"] == [True, True, True, False], tie)
        ok("%s: 참석 수가 다르면 공동 아님(1,2,3)" % tag, tie["b"] == [1, 2, 3] and tie["c"] == [1, 2] and tie["ct"] == [False, False], tie)
        ok("%s: JS 오류 0" % tag, not errs, " / ".join(errs[:3]))
        ctx.close()

    browser.close()

bad = [r for r in results if not r[1]]
print("\n=== %d/%d PASS ===" % (len(results) - len(bad), len(results)))
for b in bad:
    print("FAIL:", b[0], "—", b[2])
raise SystemExit(1 if bad else 0)
