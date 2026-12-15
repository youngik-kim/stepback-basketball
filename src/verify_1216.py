# -*- coding: utf-8 -*-
"""2026-12-16 — 쿼터별 득실차 `1Q~4Q` 배경 박스 4개 → 얇은 1줄 인라인 검증.

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1216.py
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1216.py   # 라이브

검사
  ① 배경 박스 없음(각 .qc 배경 투명·패딩 0)
  ② 쿼터 줄 4개 값이 한 줄(높이 ≤ 1.4줄)
  ③ 줄 높이가 이전 4열 박스(≈34px)보다 작음(≤ 20px)
  ④ 구분자 `·` 3개
  ⑤ 가로 스크롤 0
  ⑥ 콘솔/JS 에러 0
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'q4-inline-1216'))
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()

URL = os.environ.get('SP_URL')
httpd = None
if not URL:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=SITE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = 'http://127.0.0.1:%d/' % httpd.server_address[1]
TAG = 'live' if os.environ.get('SP_URL') else 'local'
print('URL:', URL)

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:500]) if extra else ''))


def chrome(pw):
    return pw.chromium.launch(
        executable_path='/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
        args=['--no-sandbox'])


def login(page):
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(300)
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(2000)


PROBE = """() => {
  const host = document.querySelector('#qdiffView');
  const rows = [...host.querySelectorAll('.qrow')];
  if (!rows.length) return {err: 'no rows'};
  const q4 = rows[0].querySelector('.q4');
  const q4R = q4.getBoundingClientRect();
  const cells = [...q4.querySelectorAll('.qc')];
  const cs0 = getComputedStyle(cells[0]);
  const bcs = getComputedStyle(cells[0].querySelector('b'));
  const lh = parseFloat(bcs.lineHeight) || 14;
  const seps = [...q4.querySelectorAll('.qs')].map(e => e.textContent.trim());
  return {
    cells: cells.length, q4h: Math.round(q4R.height),
    q4text: q4.textContent.replace(/\\s+/g, ' ').trim(),
    cellBg: cs0.backgroundColor, cellPad: cs0.paddingTop + ' ' + cs0.paddingRight,
    font: bcs.fontSize, lh: Math.round(lh), sepCount: seps.length, seps: seps,
    rowHeights: rows.slice(0, 4).map(r => Math.round(r.getBoundingClientRect().height)),
    docW: document.documentElement.scrollWidth, winW: window.innerWidth
  };
}"""


def run(pw):
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True,
                         user_agent='Mozilla/5.0 (Linux; Android 13; SM-S911N) AppleWebKit/537.36 '
                                    '(KHTML, like Gecko) Chrome/120 Mobile Safari/537.36')
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: None if m.type != 'error' or any(
        x in ((m.location or {}).get('url', '')) for x in ('favicon', 'abacus.'))
        else errs.append(m.text + ' @ ' + (m.location or {}).get('url', '')))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    ok('데이터 복호화 · 카드 렌더', page.evaluate("!!document.querySelector('#resultCard') && document.querySelector('#resultCard').innerHTML.length > 0"))

    page.evaluate("document.querySelector('#secRank').scrollIntoView()")
    page.wait_for_timeout(500)
    page.click('[data-rkcat="qdiff"]')
    page.wait_for_timeout(500)

    probe = page.evaluate(PROBE)
    print('probe:', probe)
    ok('쿼터 값 4개 표시', probe.get('cells') == 4, probe.get('q4text'))
    ok('① 배경 박스 없음(투명·패딩 0)', probe.get('cellBg', '').startswith('rgba(0, 0, 0, 0)') and
       probe.get('cellPad', '').startswith('0px 0px'), {'bg': probe.get('cellBg'), 'pad': probe.get('cellPad')})
    ok('② 한 줄(높이 ≤ 1.4줄)', probe.get('q4h', 99) <= int(probe.get('lh', 14) * 1.4),
       {'q4h': probe.get('q4h'), 'lh': probe.get('lh')})
    ok('③ 예전 4열 박스(≈34px)보다 얇음(≤ 20px)', probe.get('q4h', 99) <= 20, probe.get('q4h'))
    ok('④ 구분자 `·` 3개', probe.get('sepCount') == 3 and all(s == '·' for s in probe.get('seps', [])), probe.get('seps'))
    ok('⑤ 가로 스크롤 없음', probe.get('docW', 0) <= probe.get('winW', 0), {'docW': probe.get('docW'), 'winW': probe.get('winW')})
    ok('⑥ 콘솔 에러 0', not errs, errs[:3])

    page.evaluate("document.querySelector('#qdiffView').scrollIntoView({block:'start'})")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, '01-qdiff-%s.png' % TAG))

    ctx2 = br.new_context(viewport={'width': 1280, 'height': 900})
    p2 = ctx2.new_page()
    login(p2)
    p2.evaluate("document.querySelector('#secRank').scrollIntoView()")
    p2.wait_for_timeout(400)
    p2.click('[data-rkcat="qdiff"]')
    p2.wait_for_timeout(500)
    p2.evaluate("document.querySelector('#qdiffView').scrollIntoView({block:'start'})")
    p2.wait_for_timeout(300)
    p2.screenshot(path=os.path.join(OUT, '02-qdiff-desktop-%s.png' % TAG))
    p2.close()
    br.close()


with sync_playwright() as pw:
    run(pw)

if httpd:
    httpd.shutdown()
bad = [r for r in results if not r[1]]
print('\n%d/%d PASS' % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
