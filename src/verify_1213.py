# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-13(49주차) 매치 프리뷰 검증.

    python3 src/verify_1213.py                                   # 로컬 index.html
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1213.py
    SHOT=/workspace/downloads/stepback-preview-1213.png python3 src/verify_1213.py

검사 항목
  1. 입장 코드 잠금 유지 · 평문 실명 0
  2. 12/13 프리뷰 카드 노출(경기 결과 맨 위 · 정본 배지 · 3파전 · 2026-12-13)
  3. 팀 3개 순위·평균 승률(형광 50.3 > 블랙 48.6 > 레드 48.0) · 15명 + 예비 1
  4. `예비인원` 칩 = `미정` 표시(무출전 아님) · 점선 칩
  5. `스탯 기반` 토글 → 레드 46.1 > 블랙 43.5 > 형광 41.7 (예비·스탯없는 게스트 제외)
  6. `🏀 경기 진행하기` 연동 — 3파전 4쿼터 · 3경기 · 팀당 5명(예비 제외)
  7. 콘솔 에러 0 · 페이지 오류 0 (모바일 390 / 데스크톱 1280)
  8. 카드 스크린샷 저장
"""
import functools, http.server, io, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1213')
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)
SHOT = os.environ.get('SHOT') or ''
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
DATA = json.loads(io.open(os.path.join(SITE, 'src', 'data.json'), encoding='utf-8').read())
DATE = '2026-12-13'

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
print('URL:', URL)

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:300]) if extra else ''))


def cons_err(lst):
    """콘솔 error 수집 — 사이트에 원래 없는 /favicon.ico 404 는 제외(로컬·라이브 공통)."""
    def h(m):
        if m.type != 'error':
            return
        loc = (m.location or {}).get('url', '')
        if 'favicon.ico' in loc:
            return
        lst.append(m.text + ' @ ' + loc)
    return h


def chrome(pw):
    return pw.chromium.launch(
        executable_path='/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
        args=['--no-sandbox'])


def login(page):
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(300)
    locked = page.evaluate("document.querySelector('#code') ? !document.querySelector('#code').closest('[hidden]') : false")
    boot = page.evaluate("document.body.innerText.indexOf('2026-12-13') >= 0")
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(1600)
    return locked, boot


def card_state(page):
    return page.evaluate("""() => {
      const c = document.querySelector('#previewSlot .pvcard-mp');
      if (!c) return null;
      const rows = [...c.querySelectorAll('.pvteam')].map(t => ({
        name: (t.querySelector('.hrow') || {}).textContent.trim(),
        avg: (t.querySelector('.avg') || {}).textContent.trim(),
        chips: [...t.querySelectorAll('.chip.mpn')].map(x => x.textContent.trim()),
        dashed: [...t.querySelectorAll('.chip.mpn.mpResv')].map(x => x.textContent.trim())
      }));
      return { head: c.querySelector('.pvbadge').textContent.trim(),
               sub: c.querySelector('.pvsub').textContent.replace(/\\s+/g, ' ').trim(),
               note: (c.querySelector('.mpnote') || {}).textContent || '',
               rows,
               basis: [...c.querySelectorAll('[data-pvbasis]')].map(b => b.textContent.trim() + ':' + b.getAttribute('aria-pressed')) };
    }""")


with sync_playwright() as pw:
    b = chrome(pw)

    # ---------- 데스크톱 1280 ----------
    pg = b.new_page(viewport={'width': 1280, 'height': 900})
    errs, perrs = [], []
    pg.on('console', cons_err(errs))
    pg.on('pageerror', lambda e: perrs.append(str(e)))
    locked, boot = login(pg)
    ok('입장 코드 잠금 유지(코드 입력 전 본문 비노출)', locked and not boot, 'locked=%s boot=%s' % (locked, boot))
    pg.evaluate("document.querySelector('#previewSlot').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(500)
    st = card_state(pg)
    ok('12/13 프리뷰 카드 노출', bool(st), 'none' if not st else st['head'])
    if st:
        ok('정본 배지 · 날짜 · 3파전', ('정본 매치 프리뷰' in st['head']) and (DATE in st['head']) and ('3파전' in st['head']), st['head'])
        ok('요약 "15명 + 예비 1"', ('15명' in st['sub']) and ('예비 1' in st['sub']), st['sub'])
        ok('예상 1위 형광 (평균 50.3%)', ('형광' in st['sub']) and ('50.3' in st['sub']), st['sub'])
        names = [r['name'] for r in st['rows']]
        ok('팀 순위 형광 > 블랙 > 레드', names[0].startswith('형광') and names[1].startswith('블랙') and names[2].startswith('레드'), names)
        avgs = [r['avg'] for r in st['rows']]
        ok('팀 평균 승률 50.3 / 48.6 / 48.0',
           ('50.3' in avgs[0]) and ('48.6' in avgs[1]) and ('48.0' in avgs[2]), avgs)
        allchips = [c for r in st['rows'] for c in r['chips']]
        ok('선수 칩 16개(15명 + 예비 1)', len(allchips) == 16, len(allchips))
        rsv = [c for c in allchips if c.startswith('예비인원')]
        ok('예비인원 칩 = "예비인원 미정" (무출전 아님)', len(rsv) == 1 and '미정' in rsv[0] and '무출전' not in rsv[0], rsv)
        ok('예비인원 점선 칩(mpResv)', sum(len(r['dashed']) for r in st['rows']) == 1,
           [r['dashed'] for r in st['rows']])
        noloss = [c for c in allchips if ('박덕원' in c or '김학현' in c or '정동현' in c)]
        ok('이름 있는 선수 칩에 개인 승률 표시', all(('%' in c) for c in noloss), noloss)
        ok('기준 토글 승률 기반 활성', any(x.startswith('승률 기반:true') for x in st['basis']), st['basis'])

    # 스탯 기반 전환
    pg.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"stat\"]').click()")
    pg.wait_for_timeout(600)
    st2 = card_state(pg)
    if st2:
        avgs2 = [r['avg'] for r in st2['rows']]
        names2 = [r['name'] for r in st2['rows']]
        ok('스탯 기반 팀 순위 레드 > 블랙 > 형광',
           names2[0].startswith('레드') and names2[1].startswith('블랙') and names2[2].startswith('형광'), names2)
        ok('스탯 기반 평균 46.1 / 43.5 / 41.7',
           ('46.1' in avgs2[0]) and ('43.5' in avgs2[1]) and ('41.7' in avgs2[2]), avgs2)
        ok('스탯 기반에서도 예비인원 미정 표시',
           any('미정' in c for r in st2['rows'] for c in r['chips'] if c.startswith('예비인원')), avgs2)
    pg.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"rate\"]').click()")
    pg.wait_for_timeout(400)

    # 스크린샷 (데스크톱 카드)
    if SHOT:
        os.makedirs(os.path.dirname(SHOT), exist_ok=True)
        el = pg.query_selector('#previewSlot .pvcard-mp')
        el.scroll_into_view_if_needed()
        pg.wait_for_timeout(300)
        el.screenshot(path=SHOT)
        ok('스크린샷 저장', os.path.exists(SHOT) and os.path.getsize(SHOT) > 10000, SHOT)
    pg.screenshot(path=os.path.join(OUT, 'desktop-1280.png'), full_page=False)

    # 경기 진행 연동
    pg.evaluate("document.querySelector('#previewSlot [data-mpcanon^=\"start:\"]').click()")
    pg.wait_for_timeout(1000)
    mp = pg.evaluate("""() => MP.preview ? {
      date: MP.preview.date, type: MP.preview.type, quarters: MP.preview.quarters,
      games: MP.preview.games.length, q: MP.preview.qOrder.length,
      teams: MP.preview.teams.map(t => t.name + ':' + t.players.length + ':' + t.players.map(p => p.name).join('/'))
    } : null""")
    ok('🏀 경기 진행하기 → 12/13 프리뷰 로드', bool(mp) and mp['date'] == DATE, mp)
    if mp:
        ok('3파전 · 4쿼터 · 3경기', mp['type'] == '3' and mp['quarters'] == 4 and mp['games'] == 3 and mp['q'] == 4, mp)
        ok('팀당 5명(예비인원 제외)', all(x.split(':')[1] == '5' for x in mp['teams']), mp['teams'])
        ok('경기 진행 명단에 예비인원 없음', all('예비인원' not in x for x in mp['teams']), mp['teams'])
    vis = pg.evaluate("!document.querySelector('#mpScreen').hidden && document.querySelector('#mpBody').innerText.length > 50")
    ok('경기 진행 화면 표시', bool(vis))
    scr = pg.screenshot(path=os.path.join(OUT, 'desktop-play-1280.png'))
    ok('콘솔 에러 0 (데스크톱)', not errs and not perrs, errs[:3] + perrs[:3])
    pg.close()

    # ---------- 모바일 390 ----------
    pm = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                    device_scale_factor=2)
    merrs, mperrs = [], []
    pm.on('console', cons_err(merrs))
    pm.on('pageerror', lambda e: mperrs.append(str(e)))
    login(pm)
    pm.evaluate("document.querySelector('#previewSlot').scrollIntoView({block:'center'})")
    pm.wait_for_timeout(600)
    mst = card_state(pm)
    ok('모바일 카드 노출 · 요약 유지', bool(mst) and ('15명' in mst['sub']) and ('예비 1' in mst['sub']),
       'none' if not mst else mst['sub'])
    if mst:
        ok('모바일 팀 순위 형광·블랙·레드',
           [r['name'][:2] for r in mst['rows']] == ['형광', '블랙', '레드'], [r['name'] for r in mst['rows']])
    over = pm.evaluate("""() => {
      const c = document.querySelector('#previewSlot .pvcard-mp');
      if (!c) return {ok:false};
      const r = c.getBoundingClientRect();
      const bad = [...c.querySelectorAll('*')].filter(e => e.scrollWidth - e.clientWidth > 2 && e.clientWidth > 0)
        .map(e => e.className + ':' + e.scrollWidth + '/' + e.clientWidth).slice(0, 5);
      return {ok: r.right <= window.innerWidth + 1 && r.left >= -1, w: Math.round(r.width), bad};
    }""")
    ok('모바일 카드 좌우 넘침 없음', over.get('ok'), over)
    pm.screenshot(path=os.path.join(OUT, 'mobile-390.png'))
    ok('콘솔 에러 0 (모바일)', not merrs and not mperrs, merrs[:3] + mperrs[:3])
    pm.close()
    b.close()

bad = [r for r in results if not r[1]]
print('\n%d/%d PASS' % (len(results) - len(bad), len(results)))
if bad:
    print('실패:', [r[0] for r in bad])
    sys.exit(1)
