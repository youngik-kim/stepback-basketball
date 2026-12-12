# -*- coding: utf-8 -*-
"""2026-12-12 스텝백 개편 검수 이미지 2종 생성.

    python3 src/shots_1212.py            # 로컬 index.html
    SP_URL=... python3 src/shots_1212.py

산출물
  downloads/stepback-1212-update-verify.png   경기 진행 화면·게스트 배지·테마 5종
  downloads/stepback-1212-teamcolor-verify.png 팀 구성 추천 2:1 버튼 + 팀색상 변경 전/후
"""
import functools, http.server, io, json, os, threading
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)
SHOT = os.path.join(SITE, "_verify_1212")
DL = os.path.join(ROOT, "downloads")
os.makedirs(SHOT, exist_ok=True)
os.makedirs(DL, exist_ok=True)
CODE = io.open(os.path.join(SITE, ".entry-code"), encoding="utf-8").read().strip()
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
F = lambda sz: ImageFont.truetype(FONT, sz)
BG, FG, SUB, ACC = (10, 14, 20), (238, 244, 255), (150, 166, 188), (255, 179, 71)

URL = os.environ.get("SP_URL")
httpd = None
if not URL:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:%d/" % httpd.server_address[1]
print("target", URL)


def login(page):
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#code", CODE)
    page.press("#code", "Enter")
    page.wait_for_selector(".hero h1", state="visible", timeout=15000)
    page.wait_for_timeout(500)


def label(d, xy, text, size=20, color=FG, anchor="la"):
    d.text(xy, text, font=F(size), fill=color, anchor=anchor)


with sync_playwright() as p:
    browser = p.chromium.launch()
    # ---------------------------------------------------------- 태블릿 1280
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
    page = ctx.new_page()
    login(page)
    page.evaluate("() => { mpStartCanonical('2026-12-13'); }")
    page.wait_for_timeout(3000)
    page.evaluate("() => { const t=document.querySelector('#mpToast'); if(t) t.hidden=true; }")
    page.wait_for_timeout(200)
    themes = [("dark", "① 어두운"), ("mid", "② 중간"), ("navy", "③ 네이비"), ("charcoal", "④ 차콜"), ("forest", "⑤ 포레스트")]
    for tv, _ in themes:
        page.evaluate("(tv) => { MP.theme = tv; mpApplyTheme(); mpSave(); const t=document.querySelector('#mpToast'); if(t) t.hidden=true; }", tv)
        page.wait_for_timeout(350)
        page.screenshot(path="%s/shot_theme_%s.png" % (SHOT, tv))
    page.evaluate("() => { MP.theme='dark'; mpApplyTheme(); mpSave(); }")
    page.wait_for_timeout(300)

    # 확대 크롭 좌표 — 게스트 배지 행 / 머리글 + 전적 박스
    boxes = page.evaluate("""() => {
        const r = el => { const b = el.getBoundingClientRect(); return {x:b.x,y:b.y,w:b.width,h:b.height}; };
        const grows = Array.from(document.querySelectorAll('#mpScreen .pgrow')).filter(e => e.querySelector('.pgnk'));
        const g1 = r(grows[0]), g2 = r(grows[grows.length - 1]);
        const th = document.querySelector('#mpScreen .pgrshead');
        const sum = document.querySelector('#mpScreen .pgsums');
        return { gx: Math.min(g1.x, g2.x), gy: Math.min(g1.y, g2.y),
                 gw: Math.max(g1.x + g1.w, g2.x + g2.w) - Math.min(g1.x, g2.x),
                 gh: Math.max(g1.y + g1.h, g2.y + g2.h) - Math.min(g1.y, g2.y),
                 head: r(th), sum: r(sum) };
    }""")
    g, h, s = boxes, boxes["head"], boxes["sum"]
    page.screenshot(path="%s/shot_guest_zoom.png" % SHOT,
                    clip={"x": max(0, g["gx"] - 8), "y": max(0, g["gy"] - 8),
                          "width": min(1280 - g["gx"], g["gw"] + 16), "height": g["gh"] + 16})
    page.screenshot(path="%s/shot_head_zoom.png" % SHOT,
                    clip={"x": max(0, h["x"] - 6), "y": max(0, h["y"] - 8),
                          "width": 420, "height": 60})
    page.screenshot(path="%s/shot_sum_zoom.png" % SHOT,
                    clip={"x": max(0, s["x"] - 8), "y": max(0, s["y"] - 8),
                          "width": min(1280 - s["x"], 660), "height": 108})
    page.screenshot(path="%s/shot_tab_dark.png" % SHOT)

    # 팀 구성 — 3파전 결과 + 2:1 버튼
    page.evaluate("() => { mpCloseScreen && mpCloseScreen(); }")
    page.wait_for_timeout(500)
    page.locator("#teamBtn").scroll_into_view_if_needed()
    page.click("#teamBtn")
    page.wait_for_timeout(700)
    page.click('[data-tpreset="regular"]')
    page.wait_for_timeout(900)
    btn = page.evaluate("""() => { const r = document.querySelector('#tResult .tbtnrow').getBoundingClientRect();
        return {x:r.x,y:r.y,w:r.width,h:r.height,
          ow: document.querySelector('#tOther').getBoundingClientRect().width,
          cw: document.querySelector('#tColor').getBoundingClientRect().width}; }""")
    page.screenshot(path="%s/shot_team_btn.png" % SHOT,
                    clip={"x": max(0, btn["x"] - 10), "y": max(0, btn["y"] - 10), "width": btn["w"] + 20, "height": btn["h"] + 20})
    page.screenshot(path="%s/shot_team_tab.png" % SHOT)
    page.click("#tColor")
    page.wait_for_timeout(700)
    page.screenshot(path="%s/shot_team_tab_after.png" % SHOT)
    page.click("#tColor"); page.click("#tColor"); page.wait_for_timeout(600)
    ctx.close()

    # ---------------------------------------------------------- 모바일 390
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3)
    page = ctx.new_page()
    login(page)
    page.evaluate("() => { mpStartCanonical('2026-12-13'); }")
    page.wait_for_timeout(3000)
    page.evaluate("() => { const t=document.querySelector('#mpToast'); if(t) t.hidden=true; }")
    page.wait_for_timeout(200)
    page.screenshot(path="%s/shot_mob_pg.png" % SHOT)
    page.evaluate("() => { mpCloseScreen && mpCloseScreen(); }")
    page.wait_for_timeout(500)
    page.locator("#teamBtn").scroll_into_view_if_needed()
    page.click("#teamBtn")
    page.wait_for_timeout(700)
    page.click('[data-tpreset="regular"]')
    page.wait_for_timeout(900)
    mb = page.evaluate("""() => { const r = document.querySelector('#tResult .tbtnrow').getBoundingClientRect();
        return {x:r.x,y:r.y,w:r.width,h:r.height,
          ow: document.querySelector('#tOther').getBoundingClientRect().width,
          cw: document.querySelector('#tColor').getBoundingClientRect().width}; }""")
    page.screenshot(path="%s/shot_mob_team_before.png" % SHOT)
    page.screenshot(path="%s/shot_mob_team_btn.png" % SHOT,
                    clip={"x": max(0, mb["x"] - 8), "y": max(0, mb["y"] - 8), "width": mb["w"] + 16, "height": mb["h"] + 16})
    page.click("#tColor")
    page.wait_for_timeout(700)
    page.screenshot(path="%s/shot_mob_team_after.png" % SHOT)
    ctx.close()
    browser.close()

print("captured")
import json as _json
_json.dump({"ow": mb["ow"], "cw": mb["cw"], "ratio": mb["ow"] / mb["cw"]},
           io.open("%s/ratio.json" % SHOT, "w", encoding="utf-8"))


