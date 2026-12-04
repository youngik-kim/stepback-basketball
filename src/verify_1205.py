# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-05 수정 검증 — 7건 + 통계 점검.

    python3 src/verify_1205.py                  # 로컬 index.html (360×800 · 800×360 · 1280×800)
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1205.py   # 라이브

검사: (1) 경기 진행 — 리버스형 명단 배치(이름/출전·휴식 알약 비겹침)·터치/마우스 드래그(세로·가로, 5명·6명 팀),
      (2) 12/06 매치 프리뷰(팀별 평균·예상 승패, 박충희 수치 제외), (3) POTM 산정식·항목별 점수,
      (4) 길찾기 시트 리버스 레이아웃, (5) 작전판 자동 전체화면 없음, (6) 김준성 부상 규칙,
      (7) 수정 모달 버튼 높이, 미니게임 100dvh, 평문 이름 0건, JS 오류 0건.
"""
import functools, http.server, io, json, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1205')
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
DATA = json.loads(io.open(os.path.join(SITE, 'src', 'data.json'), encoding='utf-8').read())
ALLNAMES = set(p['name'] for p in DATA['members']) | set(p['name'] for p in DATA['outsiders']) \
    | set(p['name'] for p in DATA['guests']) | set(p['name'] for p in DATA['roster']) | set(DATA['absent'])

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

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:300]) if extra else ''))


def chrome(pw):
    return pw.chromium.launch(
        executable_path='/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
        args=['--no-sandbox'])


def touch_drag(ctx, page, frm, to, steps=12):
    a, b = frm.bounding_box(), to.bounding_box()
    cdp = ctx.new_cdp_session(page)
    x1, y1 = a['x'] + a['width'] / 2, a['y'] + a['height'] / 2
    x2, y2 = b['x'] + b['width'] / 2, b['y'] + b['height'] / 2
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x1, 'y': y1, 'id': 1}]})
    page.wait_for_timeout(50)
    for i in range(1, steps + 1):
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [
            {'x': x1 + (x2 - x1) * i / steps, 'y': y1 + (y2 - y1) * i / steps, 'id': 1}]})
        page.wait_for_timeout(14)
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    page.wait_for_timeout(350)


def mouse_drag(page, frm, to, steps=10):
    a, b = frm.bounding_box(), to.bounding_box()
    page.mouse.move(a['x'] + a['width'] / 2, a['y'] + a['height'] / 2)
    page.mouse.down()
    page.mouse.move(a['x'] + a['width'] / 2, a['y'] + a['height'] / 2 + 10, steps=3)
    page.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2, steps=steps)
    page.mouse.up()
    page.wait_for_timeout(350)


def order(page, slot):
    return page.eval_on_selector_all('#mpBody .pgrows[data-rt="%s"] .pgrow' % slot,
                                     "els => els.map(e => e.getAttribute('data-row-name'))")


def layout_issues(page):
    return page.evaluate("""() => {
      const bad = [];
      document.querySelectorAll('#mpBody .pgrow').forEach(r => {
        const n = r.querySelector('.pgnm'), p = r.querySelector('.pgpill'), w = r.querySelector('.pgnmw');
        if (!n || !p) return;
        const nb = n.getBoundingClientRect(), pb = p.getBoundingClientRect();
        if (nb.right - pb.left > 0.5) bad.push({n: n.textContent, overlap: Math.round(nb.right - pb.left)});
        if (n.scrollWidth > n.clientWidth + 1) bad.push({n: n.textContent, clipName: n.scrollWidth - n.clientWidth});
        if (w && w.scrollHeight > w.clientHeight + 1) bad.push({n: n.textContent, clipCell: w.scrollHeight - w.clientHeight});
        if (r.scrollWidth > r.clientWidth + 1) bad.push({n: n.textContent, clipRow: r.scrollWidth - r.clientWidth});
      });
      return bad.slice(0, 12);
    }""")


def login(page):
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(250)
    src = page.content()
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(1200)
    return src


# ---------------------------------------------------------------- 김준성 부상 규칙(빌드 로직) — build_data.py 규칙을 그대로 실행
def check_inj_rule():
    src = io.open(os.path.join(SITE, 'src', 'build_data.py'), encoding='utf-8').read()
    m = re.search(r'ATT_INJ_FROM\s*=\s*\{(.+?)\}', src, re.S)
    body = m.group(1) if m else ''
    ok('6: 김준성 부상 시작일 규칙(ATT_INJ_FROM 2026-12-06)', '김준성' in body and '2026-12-06' in body, body.strip())
    # 빌드 규칙 블록을 그대로 떼어 12/06 결과 주차를 넣고 실행 — 김준성이 명단에 없으면 그 주차가 '부'
    blk = src[src.index('ATT_INJ_FROM ='):src.index('if ATT_OVERRIDE:')]
    ns = {'weeks': [
        {'date': '2026-11-29', 'sheets': [{'rosters': {'레드': ['정동현']}}]},
        {'date': '2026-12-06', 'sheets': [{'rosters': {'레드': ['정동현'], '블랙': ['김학현']}}]},
    ]}
    exec(blk, ns)
    ov = ns['ATT_OVERRIDE']
    ok('6: 12/06 결과 반영 시 김준성 자동 부상 표기', ov.get('2026-12-06', {}).get('김준성') == 'inj', ov)
    ns2 = {'weeks': [{'date': '2026-12-06', 'sheets': [{'rosters': {'레드': ['김준성']}}]}]}
    exec(blk, ns2)
    ok('6: 김준성이 다시 출전하면 부상 표기 해제', ns2['ATT_OVERRIDE'].get('2026-12-06', {}).get('김준성') != 'inj', ns2['ATT_OVERRIDE'])
    ok('6: 12/06 프리뷰 명단에 김준성 없음(부상과 일관)',
       bool(pv) and all('김준성' not in t['players'] for t in pv['teams']))


# 12/06 프리뷰 정본 확인
up = DATA.get('upcomingPreviews') or []
pv = up[0] if up else None
check_inj_rule()
ok('2: data.json 에 12/06 프리뷰 등록', bool(pv) and pv.get('date') == '2026-12-06', pv and pv.get('date'))
if pv:
    teams = {t['team']: t for t in pv['teams']}
    ok('2: 팀별 인원 5/5/5', sorted(len(t['players']) for t in pv['teams']) == [5, 5, 5],
       {k: len(v['players']) for k, v in teams.items()})
    ok('2: 레드 평균 53.2%(박충희 제외 4명)', abs(teams['레드']['rate'] - 53.2) < 0.05, teams['레드']['rate'])
    ok('2: 형광 42.4 · 블랙 48.0', abs(teams['형광']['rate'] - 42.4) < 0.05 and abs(teams['블랙']['rate'] - 48.0) < 0.05,
       (teams['형광']['rate'], teams['블랙']['rate']))
    ok('2: 박충희는 명단에 포함', '박충희' in teams['레드']['players'], teams['레드']['players'])
    ok('2: 예상 승패 3팀 표기', all(t.get('expected') for t in pv['teams']),
       {k: v.get('expected') for k, v in teams.items()})

with sync_playwright() as pw:
    browser = chrome(pw)
    for tag, w, h in [('m360', 360, 800), ('land', 800, 360), ('d1280', 1280, 800)]:
        ctx = browser.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if w < 700 else 1,
                                  has_touch=w < 700, is_mobile=w < 700, accept_downloads=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
        page.on('pageerror', lambda e: errs.append('pageerror: %s' % e))
        src = login(page)
        ok('%s: 입장' % tag, page.locator('#secResult').is_visible())
        ok('%s: 잠금 화면 소스에 평문 이름 0건' % tag, not any(n in src for n in ALLNAMES if n),
           [n for n in ALLNAMES if n in src][:5])

        # ---- (2) 12/06 매치 프리뷰 카드 ----
        card = page.locator('.pvcard-mp[data-canon]')
        ok('%s: 12/06 정본 프리뷰 카드 표시' % tag, card.count() == 1 and '2026-12-06' in card.first.inner_text(),
           card.first.inner_text()[:80] if card.count() else '')
        if card.count():
            ct = card.first.inner_text()
            ok('%s: 카드에 팀별 예상 승패 표기' % tag, '2승 0패 또는 1승 1패' in ct and '1승 1패' in ct)
            ok('%s: 카드에 박충희 제외 메모' % tag, '박충희' in ct and '53.2' in ct)
            card.first.scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(OUT, '%s_1_preview.png' % tag), clip=card.first.bounding_box())

        # ---- (3) POTM 산정식 + 항목별 점수 ----
        page.evaluate("() => { renderSection('rank'); }")
        page.wait_for_timeout(500)
        potm = page.locator('.hlcard.potm')
        potm.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        fml = page.inner_text('#potmFormula')
        ok('%s: POTM 산정식 한 줄' % tag, ('승률' in fml and '+' in fml and '출전' in fml), fml)
        parts = page.eval_on_selector_all('.potmrow .potmParts', 'els=>els.map(e=>e.textContent.trim())')
        ok('%s: 2·3위 행 항목별 점수 표기' % tag, len(parts) >= 2 and all(re.match(r'^\d+\.\d\+\d+\.\d', p) for p in parts), parts)
        one = page.inner_text('.potm1 .p1top')
        ok('%s: 1위 카드 항목별 점수 표기' % tag, bool(re.search(r'\d+\.\d\+\d+\.\d', one)), one)
        over = page.evaluate("""() => {
          const bad=[];
          document.querySelectorAll('.potmrow').forEach(r=>{ if (r.scrollWidth > r.clientWidth+1) bad.push(Math.round(r.scrollWidth-r.clientWidth)); });
          const f=document.querySelector('#potmFormula'); if (f && f.scrollWidth>f.clientWidth+1) bad.push('formula');
          return bad;
        }""")
        ok('%s: POTM 행·산정식 줄바꿈/넘침 없음' % tag, not over, over)
        page.evaluate("() => { POTM_ALL = true; renderPotm(); }")
        page.wait_for_timeout(300)
        allp = page.eval_on_selector_all('.potmAllRow .potmParts', 'els=>els.length')
        ok('%s: 전체 순위 항목별 점수 표기' % tag, allp >= 5, allp)
        page.screenshot(path=os.path.join(OUT, '%s_2_potm.png' % tag), clip=potm.bounding_box())
        page.evaluate("() => { POTM_ALL = false; renderPotm(); }")

        # ---- (4) 길찾기 시트 ----
        page.click('.brandlogo')
        page.wait_for_timeout(400)
        box = page.evaluate("""() => {
          const s=document.querySelector('#navModal .sheet');
          const a=document.querySelector('#navModal .vaddr'), t=document.querySelector('#navModal .vtxt'), c=document.querySelector('#addrCopy');
          const nm=document.querySelector('#navModal .vname'), hint=document.querySelector('#navModal .vhint');
          const navs=[...document.querySelectorAll('#navModal .vnav')];
          const tb=t.getBoundingClientRect(), cb=c.getBoundingClientRect();
          return {sheet:!!s, addrText:t.textContent.trim(), oneRow: Math.abs((tb.top+tb.bottom)/2 - (cb.top+cb.bottom)/2) < 6 && cb.left > tb.right,
            name: nm.textContent.trim(), hint: hint.textContent.trim(), navs: navs.length,
            navH: navs.map(n=>Math.round(n.getBoundingClientRect().height)),
            icoW: navs.length?Math.round(navs[0].querySelector('.vico').getBoundingClientRect().width):0,
            visible: s.getBoundingClientRect().height > 100};
        }""")
        ok('%s: 길찾기 시트 열림' % tag, box['visible'], box)
        ok('%s: 🏀 시흥 SH스포츠센터 제목 + 매주 일요일 · 스텝백' % tag,
           '시흥 SH스포츠센터' in box['name'] and page.inner_text('#navModal .vsub').strip() == '매주 일요일 · 스텝백', box['name'])
        ok('%s: 주소 왼쪽 + 주소 복사 오른쪽 한 줄' % tag, box['oneRow'] and box['addrText'] == '경기도 시흥시 대야동 500-2', box['addrText'])
        ok('%s: 길찾기 앱 선택 + 3개 컴팩트 행' % tag, box['hint'] == '길찾기 앱 선택' and box['navs'] == 3
           and max(box['navH']) <= 46 and box['icoW'] <= 28, box)
        page.screenshot(path=os.path.join(OUT, '%s_3_nav.png' % tag),
                        clip=page.locator('#navModal .sheet').bounding_box())
        page.click('#navModal .x')
        page.wait_for_timeout(250)

        # ---- (7) 매치 프리뷰 수정 모달 버튼 슬림화 ----
        if card.count():
            card.first.locator('.mpedit').click()
            page.wait_for_timeout(600)
            hs = page.eval_on_selector_all('#mpModal .mpsegs button, #mpModal .mpfoot button, #mpModal .mpfoot2 button, #mpModal .pchip',
                                           "els=>els.map(e=>Math.round(e.getBoundingClientRect().height))")
            ok('%s: 수정 모달 버튼 높이 슬림(≤34px)' % tag, hs and max(hs) <= 34, sorted(set(hs)))
            ok('%s: 수정 모달 3파전·2파전·1~4Q 버튼 30px' % tag,
               page.eval_on_selector_all('#mpModal .mpsegs button', 'els=>els.map(e=>Math.round(e.getBoundingClientRect().height))') == [30, 30, 30, 30]
               or w < 700, '')
            page.screenshot(path=os.path.join(OUT, '%s_4_edit_top.png' % tag), clip=page.locator('#mpModal .sheet').bounding_box())
            page.evaluate("() => { const s=document.querySelector('#mpModal .sheet'); s.scrollTop = s.scrollHeight; }")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(OUT, '%s_4_edit_bottom.png' % tag), clip=page.locator('#mpModal .sheet').bounding_box())
            page.click('#mpModal .x')
            page.wait_for_timeout(300)

        # ---- (5) 작전판 — 자동 전체화면 없음 ----
        page.evaluate("() => window.scrollTo(0, 0)")
        page.click('#tbBtn')
        page.wait_for_timeout(800)
        ok('%s: 작전판 자동 전체화면 없음(일반 오버레이)' % tag,
           not page.evaluate("() => !!document.fullscreenElement") and page.locator('#tbScreen').is_visible())
        ok('%s: 작전판 수동 전체화면 버튼 유지' % tag, page.locator('#tbScreen [data-tbfs], #tbScreen .tbfs, #tbFs').count() >= 1
           or page.evaluate("() => !!document.querySelector('#tbScreen button[title*=\"전체화면\"]')"))
        page.screenshot(path=os.path.join(OUT, '%s_5_tactics.png' % tag))
        page.click('#tbClose')
        page.wait_for_timeout(300)

        # ---- (8) 미니게임 100dvh ----
        page.click('#gameBtn')
        page.wait_for_timeout(700)
        gs = page.evaluate("""() => {
          const s=document.querySelector('#gameModal .gsheet'); const r=s.getBoundingClientRect();
          const cs=getComputedStyle(s);
          return {h: Math.round(r.height), top: Math.round(r.top), vh: window.innerHeight,
                  radius: cs.borderTopLeftRadius, vv: window.visualViewport ? Math.round(window.visualViewport.height) : null};
        }""")
        ok('%s: 미니게임 시트가 화면 위끝까지(높이=뷰포트, top 0)' % tag,
           abs(gs['h'] - gs['vh']) <= 2 and gs['top'] <= 1, gs)
        ok('%s: 미니게임 시트 모서리 둥글기 0' % tag, gs['radius'] in ('0px', '0'), gs['radius'])
        page.screenshot(path=os.path.join(OUT, '%s_6_game.png' % tag))
        page.click('#gameModal [data-gclose]')
        page.wait_for_timeout(300)

        # ---- (1) 경기 진행 — 배치·드래그 ----
        if card.count():
            card.first.scroll_into_view_if_needed()
            card.first.locator('.mpgo').click()
            page.wait_for_timeout(900)
            ok('%s: 경기 진행 화면 열림' % tag, page.locator('#mpScreen').is_visible())
            page.screenshot(path=os.path.join(OUT, '%s_7_pg_normal.png' % tag))
            for lvl, label in [('small', '작게'), ('normal', '보통'), ('large', '크게'), ('full', '꽉차게')]:
                page.evaluate("(v) => { MP.font = v; mpApplyFit(); }", lvl)
                page.wait_for_timeout(450)
                bad = layout_issues(page)
                ok('%s: 경기 진행 명단 이름/알약 겹침·잘림 없음(%s)' % (tag, label), not bad, bad)
                page.screenshot(path=os.path.join(OUT, '%s_7_pg_%s.png' % (tag, lvl)))
            page.evaluate("() => { MP.font = 'large'; mpApplyFit(); }")
            page.wait_for_timeout(400)
            # 터치 드래그 (세로 1번째 → 3번째)
            slot = 2
            rows = page.locator('#mpBody .pgrows[data-rt="%d"] .pgrow' % slot)
            before = order(page, slot)
            if w < 700:
                touch_drag(ctx, page, rows.nth(0), rows.nth(2))
            else:
                mouse_drag(page, rows.nth(0), rows.nth(2))
            after = order(page, slot)
            ok('%s: 명단 %s 드래그로 순서 변경' % (tag, '터치' if w < 700 else '마우스'), before != after, (before, after))
            ok('%s: 드래그 후 레이아웃 정상' % tag, not layout_issues(page), layout_issues(page))
            # 마우스로 한 번 더(두 방식 모두)
            before2 = order(page, slot)
            mouse_drag(page, page.locator('#mpBody .pgrows[data-rt="%d"] .pgrow' % slot).nth(2),
                       page.locator('#mpBody .pgrows[data-rt="%d"] .pgrow' % slot).nth(0))
            ok('%s: 마우스 드래그도 동작' % tag, order(page, slot) != before2, (before2, order(page, slot)))
            page.click('#mpClose')
            page.wait_for_timeout(400)

        # ---- 6명 팀(11/29 정본) — 2줄 알약 겹침 확인 ----
        if tag == 'm360':
            page.evaluate("""() => {
              const pv = DATA.weeks.filter(w => w.date === '2026-11-29')[0].preview;
              const r = mpResetPreviewTo('2026-11-29', '3', 4);
              MP.preview = mpFromCanonical(r.c || pv); mpSave(); mpOpenScreen();
            }""")
            page.wait_for_timeout(900)
            for lvl, label in [('large', '크게'), ('full', '꽉차게')]:
                page.evaluate("(v) => { MP.font = v; mpApplyFit(); }", lvl)
                page.wait_for_timeout(450)
                bad = layout_issues(page)
                two = page.evaluate("() => [...document.querySelectorAll('#mpBody .pgpill')].filter(p=>p.textContent.replace(/\\s/g,'').includes('휴식')).length")
                ok('m360: 6명 팀 이름/휴식 알약 겹침 없음(%s)' % label, not bad and two > 0, (bad, two))
                page.screenshot(path=os.path.join(OUT, 'm360_8_pg6_%s.png' % lvl))
            page.click('#mpClose')
            page.wait_for_timeout(300)

        ok('%s: JS 오류 0건' % tag, not errs, errs[:3])
        ctx.close()
    browser.close()

print('\n=== 결과 %d/%d PASS ===' % (sum(1 for r in results if r[1]), len(results)))
for n, c, e in results:
    if not c:
        print('FAIL', n, e)
sys.exit(0 if all(r[1] for r in results) else 1)
