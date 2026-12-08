# -*- coding: utf-8 -*-
"""스텝백 2026-12-06(48주차) 개인 스탯 반영 검증.

    python3 src/verify_1206stat.py                                             # 로컬 index.html
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1206stat.py

검사 항목 (basketball/2026-12-06-스텝백-개인스탯.md 기준 기대값을 스크립트에 직접 박아 대조)
  1. 시즌 누적 19명 · 12/06 값(김영익·박해성·이승진) · 누적 1위 득점
  2. 시즌 누적(쿼터당) — 9항목 평균 + MVP는 총합 그대로(5.97)
  3. 직전 경기 13명 · 날짜 드롭다운 7개(12.06 최신·기본 선택) · 정동현 전 항목
  4. 직전 경기(쿼터당)·11.29 등 과거 회차 전환 시 행 수·MVP 열
  5. 개인 카드(김영익) — 직전 경기 32점·시즌 180점
  6. JS 오류 0 · 평문 실명 0
"""
import functools, http.server, io, json, os, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("SP_OUT") or os.path.join(SITE, "_verify")
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, ".entry-code"), encoding="utf-8").read().strip()
DATA = json.loads(io.open(os.path.join(SITE, "src", "data.json"), encoding="utf-8").read())
NAMES = {p["name"] for p in DATA["members"] + DATA["outsiders"] + DATA["guests"] + DATA["roster"]} | set(DATA["absent"])

# ---- 기대값(원본 md 판독값) ----
CAREER_N = 19
CAREER = {  # name: [pts, reb, orb, drb, ast, stl, blk, to, pf, fg2%, fg3%, ft%, mvp, gp]
    "김영익": ["180", "65", "18", "47", "44", "4", "–", "19", "5", "51%", "28%", "82%", "5.97", "36"],
    "박해성": ["44", "61", "18", "43", "29", "8", "2", "29", "20", "38%", "0%", "50%", "1.57", "36"],
    "이승진": ["101", "47", "5", "42", "18", "14", "2", "17", "18", "36%", "26%", "–", "2.35", "36"],
    "권태인": ["12", "11", "1", "10", "1", "2", "–", "4", "–", "60%", "–", "–", "2.75", "6"],
}
CAREER_MVP_TOP = "이신효"      # 6.92
CAREER_PTS_TOP = ("박덕원", "192")
EVENT_N = 13
EVENT = {  # 12/06 전체기록
    "정동현": ["22", "8", "3", "5", "11", "6", "1", "6", "7", "44%", "29%", "–", "3.83", "6"],
    "김영익": ["32", "14", "7", "7", "7", "1", "–", "4", "–", "55%", "25%", "71%", "7.08", "6"],
    "이신효": ["25", "15", "7", "8", "7", "4", "–", "–", "–", "71%", "42%", "–", "7.14", "7"],
}
EV_DATES = ["2026-12-06", "2026-11-29", "2026-11-22", "2026-11-15", "2026-11-08", "2026-11-01", "2026-10-25"]
EV_LABELS = ["12.06 경기", "11.29 경기", "11.22 경기", "11.15 경기", "11.08 경기", "11.01 경기", "10.25 경기"]
PERQ_KEYS = ["pts", "reb", "orb", "drb", "ast", "stl", "blk", "to", "pf"]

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
    print(("PASS " if cond else "FAIL ") + name + ((" — " + extra) if extra else ""))

def cells(page, name):
    # 슛 열은 `51% 59/116` 처럼 두 줄(성공률 + 성공/시도)이라 첫 토큰만 비교합니다
    raw = page.eval_on_selector(f"#statRows .strow[data-person='{name}']",
                                "tr=>Array.from(tr.children).slice(1).map(td=>td.innerText.replace(/\\s+/g,' ').trim())")
    return [v.split(' ')[0] if v else v for v in raw]

def qcells(page, name):
    return page.eval_on_selector(f"#statRows .strow[data-person='{name}']",
                                 "tr=>Array.from(tr.children).slice(1,10).map(td=>td.innerText.trim())")

with sync_playwright() as p:
    browser = p.chromium.launch()
    for tag, w, h in [("m", 390, 844), ("d", 1280, 800)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if tag == "m" else 1)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append("console.error: " + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(400)
        ok(f"{tag}: 평문 실명 0", not any(n in page.content() for n in NAMES))
        page.fill("#code", CODE)
        page.press("#code", "Enter")
        page.wait_for_selector(".hero h1", state="visible", timeout=10000)
        page.wait_for_timeout(600)

        # 1) 시즌 누적
        page.locator("#secStats").scroll_into_view_if_needed(); page.wait_for_timeout(400)
        ok(f"{tag}: 시즌 누적 {CAREER_N}명", page.locator("#statRows .strow").count() == CAREER_N,
           f"rows={page.locator('#statRows .strow').count()}")
        for nm, exp in CAREER.items():
            got = cells(page, nm)
            ok(f"{tag}: 시즌 누적 {nm} 전 항목", got == exp, " | ".join(got) if got != exp else "OK")
        mvp_col = page.eval_on_selector_all("#statRows .strow",
            "els=>els.map(tr=>[tr.getAttribute('data-person'), tr.children[13].innerText.trim()])")
        top = max([(n, float(v)) for n, v in mvp_col if v not in ('–', '')], key=lambda x: x[1])
        ok(f"{tag}: 누적 MVP 1위 {CAREER_MVP_TOP} 6.92", top == (CAREER_MVP_TOP, 6.92), str(top))
        pts_col = page.eval_on_selector_all("#statRows .strow",
            "els=>els.map(tr=>[tr.getAttribute('data-person'), tr.children[1].innerText.trim()])")
        ptop = max([(n, int(v)) for n, v in pts_col if v not in ('–', '')], key=lambda x: x[1])
        ok(f"{tag}: 누적 득점 1위 {CAREER_PTS_TOP[0]} {CAREER_PTS_TOP[1]}", ptop == (CAREER_PTS_TOP[0], int(CAREER_PTS_TOP[1])), str(ptop))
        page.screenshot(path=f"{OUT}/{tag}_12_06_stat_career.png")

        # 2) 시즌 누적(쿼터당) — 김영익: pts 180/36=5.0 ... MVP는 총합 5.97 그대로
        page.click("#tabCareerQ"); page.wait_for_timeout(400)
        got = qcells(page, "김영익")
        expq = ["5.0", "1.8", "0.5", "1.3", "1.2", "0.1", "–", "0.5", "0.1"]
        ok(f"{tag}: 시즌 누적(쿼터당) 김영익 9항목 평균", got == expq, f"{got} vs {expq}")
        mvp_q = cells(page, "김영익")[12]
        ok(f"{tag}: 쿼터당 보기에서도 MVP는 총합 5.97", mvp_q == "5.97", mvp_q)
        mvp_q_top = page.eval_on_selector_all("#statRows .strow",
            "els=>els.map(tr=>[tr.getAttribute('data-person'), tr.children[13].innerText.trim()])")
        qtop = max([(n, float(v)) for n, v in mvp_q_top if v not in ('–', '')], key=lambda x: x[1])
        ok(f"{tag}: 쿼터당 MVP 1위도 총합 기준({CAREER_MVP_TOP})", qtop == (CAREER_MVP_TOP, 6.92), str(qtop))
        page.screenshot(path=f"{OUT}/{tag}_12_06_stat_careerq.png")

        # 3) 직전 경기
        page.click("#tabEvent"); page.wait_for_timeout(500)
        asof = page.inner_text("#statAsOf")
        ok(f"{tag}: 직전 경기 {EVENT_N}명 · 기본 12.06", page.locator("#statRows .strow").count() == EVENT_N
           and page.eval_on_selector("#evSel", "el=>el.options[el.selectedIndex].text").strip() == "12.06 경기"
           and page.locator("#evWrap").is_visible(),
           f"rows={page.locator('#statRows .strow').count()} · {asof[:40]}")
        for nm, exp in EVENT.items():
            got = cells(page, nm)
            ok(f"{tag}: 직전 경기 {nm} 전 항목", got == exp, " | ".join(got) if got != exp else "OK")
        opts = page.eval_on_selector_all("#evSel option", "els=>els.map(e=>[e.value, e.textContent.trim()])")
        ok(f"{tag}: 경기 날짜 7개(최신순)", [o[0] for o in opts] == EV_DATES and [o[1] for o in opts] == EV_LABELS,
           " / ".join(o[1] for o in opts))
        page.screenshot(path=f"{OUT}/{tag}_12_06_stat_event.png")

        # 4) 직전 경기 쿼터당 + 과거 회차
        page.click("#evView [data-evview='perq']"); page.wait_for_timeout(350)
        gotq = qcells(page, "정동현")
        exp2 = ["3.7", "1.3", "0.5", "0.8", "1.8", "1.0", "0.2", "1.0", "1.2"]
        ok(f"{tag}: 직전 경기(쿼터당) 정동현 9항목", gotq == exp2, f"{gotq} vs {exp2}")
        ok(f"{tag}: 직전 경기(쿼터당) MVP 총합 3.83 유지", cells(page, "정동현")[12] == "3.83", cells(page, "정동현")[12])
        page.click("#evView [data-evview='total']"); page.wait_for_timeout(250)
        for d, n in zip(EV_DATES[1:], [17, 15, 12, 14, 12, 10]):
            page.select_option("#evSel", d); page.wait_for_timeout(320)
            cnt = page.locator("#statRows .strow").count()
            ok(f"{tag}: {d} — {n}명", cnt == n, f"rows={cnt}")
        page.select_option("#evSel", EV_DATES[0]); page.wait_for_timeout(300)
        ok(f"{tag}: 12.06 복귀", page.locator("#statRows .strow").count() == EVENT_N
           and cells(page, "김영익")[0] == "32")

        # 5) 개인 카드 — 김영익
        page.fill("#q", "김영익"); page.wait_for_timeout(400)
        page.evaluate("()=>{try{renderSection('rank')}catch(e){}}"); page.wait_for_timeout(300)
        page.locator("#memberRows .rrow").first.click()
        page.wait_for_selector("#modal:not([hidden])", timeout=5000)
        body = page.inner_text("#mBody")
        ok(f"{tag}: 개인 카드에 직전 32점·시즌 180점", ("32" in body) and ("180" in body) and ("5.97" in body),
           body.replace("\n", " ")[:90])
        page.screenshot(path=f"{OUT}/{tag}_12_06_stat_card.png")
        page.keyboard.press("Escape"); page.wait_for_timeout(200)

        ok(f"{tag}: JS 오류 0", not errs, " / ".join(errs[:3]))
        ctx.close()
    browser.close()

bad = [r for r in results if not r[1]]
print("\n=== %d/%d PASS ===" % (len(results) - len(bad), len(results)))
for b in bad:
    print("FAIL:", b[0], "—", b[2])
raise SystemExit(1 if bad else 0)
