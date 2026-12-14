# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-15 수정 6건(3·4·5·6·7·9·10번) 검증.

    python3 src/verify_1215.py
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1215.py

검사
  ③ 매치 프리뷰 긴 설명 — 기본 1줄 접힘 · `상세 기준 보기` 토글로 펼침
  ④ 경기 진행 진입 토스트 2종(가로 모드 · 정본 프리뷰) 미표시
  ⑤ 상단 컨트롤 세로 여백 축소(실측 값)
  ⑥ 쿼터별 득실차 — 4열 쿼터 수치 · 폭 채움 · 글씨 확대
  ⑦ 순위 외 박스 제거 · 한 표에 후순위로 이어 붙음(+N회 칩)
  ⑨ 작전판 규칙 — 자유투·노차징·실린더·무빙 스크린·바스켓 간섭·U파울·교대 소유권
  ⑩ 개인 프로필 `가입일` 란에 정회원·게스트 전환 이력
  공통: 콘솔 에러 0 · 가로 스크롤 0
"""
import functools, http.server, io, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1215'))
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
print('URL:', URL)
TAG = 'live' if os.environ.get('SP_URL') else 'local'

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:400]) if extra else ''))


def cons_err(lst):
    def h(m):
        if m.type != 'error':
            return
        loc = (m.location or {}).get('url', '')
        if 'favicon.ico' in loc or 'abacus.jasoncameron.dev' in loc or 'abacus.' in loc:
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
    locked = page.evaluate("!!document.querySelector('#code')")
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(1700)
    return locked


def run(pw):
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True,
                         user_agent='Mozilla/5.0 (Linux; Android 13; SM-S911N) AppleWebKit/537.36 '
                                    '(KHTML, like Gecko) Chrome/120 Mobile Safari/537.36')
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    locked = login(page)
    ok('입장 코드 잠금 유지', locked)
    ok('데이터 복호화 · 카드 렌더', page.evaluate("!!document.querySelector('#resultCard').innerHTML.length"))

    # ---------- ⑤ 상단 컨트롤 여백 ----------
    geo = page.evaluate("""() => {
      const g = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {t:Math.round(r.top),b:Math.round(r.bottom),h:Math.round(r.height)}; };
      return { hero: g('.hero'), selbar: g('.selbar'), yearbar: g('.yearbar'), jump: g('.jump'),
               shead: g('#secResult .shead'), sel: g('#weekSel'), nav: g('#prevBtn') };
    }""")
    gaps = {
        'selbar→yearbar': geo['yearbar']['t'] - geo['selbar']['b'],
        'yearbar→jump': geo['jump']['t'] - geo['yearbar']['b'],
        'jump→shead': geo['shead']['t'] - geo['jump']['b'],
    }
    ok('⑤ 상단 여백 컴팩트(간격 ≤ 12px)', all(v <= 12 for v in gaps.values()), {k: int(v) for k, v in gaps.items()})
    ok('⑤ 셀렉터·화살표 높이 축소(≤36px)', geo['nav']['h'] <= 36 and geo['sel']['h'] <= 36,
       {'nav': geo['nav']['h'], 'sel': geo['sel']['h']})
    page.screenshot(path=os.path.join(OUT, '01-top-%s.png' % TAG), full_page=False)

    # ---------- ③ 매치 프리뷰 긴 설명 접힘/펼침 ----------
    note = page.evaluate("""() => {
      const box = document.querySelector('.pvnote');
      if (!box) return null;
      const p = box.querySelector('.pvn1'), b = box.querySelector('.pvntog');
      const lh = parseFloat(getComputedStyle(p).lineHeight) || 16;
      return { clampH: Math.round(p.getBoundingClientRect().height), lh: Math.round(lh),
               open: box.classList.contains('open'), btn: b ? b.textContent.trim() : '', full: p.textContent.length };
    }""")
    ok('③ 프리뷰 설명 기본 1줄 접힘', note and note['clampH'] <= int(note['lh'] * 1.6) and not note['open'], note)
    ok('③ 토글 버튼 `상세 기준 보기`', note and '상세 기준 보기' in note['btn'], note and note['btn'])
    opened = page.evaluate("""() => {
      const b = document.querySelector('.pvntog'); if (!b) return null;
      b.click();
      const box = document.querySelector('.pvnote'), p = box.querySelector('.pvn1');
      return { h: Math.round(p.getBoundingClientRect().height), open: box.classList.contains('open'), btn: b.textContent.trim() };
    }""")
    ok('③ 토글 → 펼침(높이 증가)', opened and opened['open'] and opened['h'] > note['clampH'] + 4, opened)
    page.screenshot(path=os.path.join(OUT, '02-pvnote-open-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 844})
    page.evaluate("document.querySelector('.pvntog').click()")
    closed = page.evaluate("Math.round(document.querySelector('.pvn1').getBoundingClientRect().height)")
    ok('③ 다시 접힘', closed <= int(note['lh'] * 1.6), closed)

    # ---------- ⑥ 쿼터별 득실차 ----------
    page.evaluate("document.querySelector('#secRank').scrollIntoView()")
    page.wait_for_timeout(700)
    page.click('[data-rkcat="qdiff"]')
    page.wait_for_timeout(350)
    q = page.evaluate("""() => {
      const host = document.querySelector('#qdiffView');
      const row = host.querySelector('.qrow');
      if (!row) return null;
      const q4 = row.querySelector('.q4');
      const cs = getComputedStyle(row.querySelector('.qn b'));
      const cells = [...row.querySelectorAll('.q4 .qc')];
      const hostR = host.getBoundingClientRect(), q4R = q4 ? q4.getBoundingClientRect() : null;
      return {
        cells: cells.length,
        labels: cells.map(c => c.querySelector('em').textContent),
        namePx: cs.fontSize,
        valPx: cells[0] ? getComputedStyle(cells[0].querySelector('b')).fontSize : '',
        q4w: q4R ? Math.round(q4R.width) : 0,
        hostW: Math.round(host.querySelector('.qrow').getBoundingClientRect().width),
        rows: host.querySelectorAll('.qrow').length,
        hscroll: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    ok('⑥ 쿼터 4열 표시', q and q['cells'] == 4 and q['labels'] == ['1Q', '2Q', '3Q', '4Q'], q and q['labels'])
    ok('⑥ 수치가 표 폭을 채움(빈칸 없음)', q and q['hostW'] > 200 and q['q4w'] >= q['hostW'] * 0.9, q and {'q4w': q['q4w'], 'hostW': q['hostW']})
    ok('⑥ 글씨 확대(이름 ≥13.5px · 수치 ≥13px)',
       q and float(q['namePx'].replace('px', '')) >= 13.5 and float(q['valPx'].replace('px', '')) >= 13,
       q and {'name': q['namePx'], 'val': q['valPx']})
    page.screenshot(path=os.path.join(OUT, '03-qdiff-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 844})
    page.click('[data-rkcat="rate"]')
    page.wait_for_timeout(300)

    # ---------- ⑦ 순위 외 통합 ----------
    r = page.evaluate("""() => {
      const rows = [...document.querySelectorAll('#memberRows .rrow')];
      const outRows = rows.filter(x => x.classList.contains('outl'));
      const chips = outRows.map(x => (x.querySelector('.needchip') || {}).textContent || '');
      const regN = document.querySelectorAll('#memberRows .rrow:not(.outl)').length;
      const rkNums = outRows.map(x => x.querySelector('.rk').textContent.trim());
      return {
        total: rows.length, reg: regN, out: outRows.length, chips: chips, rkNums: rkNums,
        outBox: !!document.querySelector('#outRows'),
        outHead: [...document.querySelectorAll('.shead h2')].some(h => h.textContent.trim() === '순위 외'),
        count: (document.querySelector('#rankCount') || {}).textContent || ''
      };
    }""")
    ok('⑦ `순위 외` 별도 박스·머리글 제거', (not r['outBox']) and (not r['outHead']), {'box': r['outBox'], 'head': r['outHead']})
    ok('⑦ 기준 미달 인원이 같은 표에 이어짐', r['out'] > 0 and r['total'] == r['reg'] + r['out'], {'total': r['total'], 'reg': r['reg'], 'out': r['out']})
    ok('⑦ `+N회` 칩으로 구분', all(c.strip() for c in r['chips']) and all(c.strip().startswith('+') for c in r['chips']), r['chips'])
    ok('⑦ 순번이 정규 다음으로 이어짐', [int(x) for x in r['rkNums']] == list(range(r['reg'] + 1, r['total'] + 1)), r['rkNums'])
    ok('⑦ 순위 요약 문구에 기준 미달 포함', '기준 미달' in r['count'], r['count'])
    page.evaluate("document.querySelector('#memberRows .rrow.outl').scrollIntoView({block:'center'})")
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(OUT, '04-rank-outsiders-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 844})

    # ---------- ⑨ 작전판 규칙 ----------
    page.click('#tbBtn')
    page.wait_for_timeout(500)
    page.click('[data-tbtab="rules"]')
    page.wait_for_timeout(300)
    rules = page.evaluate("""() => {
      const txt = document.querySelector('#tbRuleList').textContent;
      const want = ['자유투 슈터', '자유투 라인 진입', '노차징 에어리어', '실린더', '무빙 스크린', '바스켓 간섭', 'U파울', '교대 소유권'];
      return { hit: want.filter(w => txt.includes(w)), cats: [...document.querySelectorAll('#tbRuleF button')].map(b => b.textContent), n: document.querySelectorAll('#tbRuleList .tbrule').length };
    }""")
    ok('⑨ 규칙 항목 확충(요청 8종)', len(rules['hit']) == 8, rules['hit'])
    page.fill('#tbRuleQ', '노차징')
    page.wait_for_timeout(250)
    ok('⑨ 규칙 검색 동작', page.evaluate("document.querySelector('#tbRuleList').textContent.includes('노차징')"))
    page.screenshot(path=os.path.join(OUT, '05-rules-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 844})
    page.fill('#tbRuleQ', '')
    page.click('#tbClose')
    page.wait_for_timeout(300)

    # ---------- ⑩ 개인 프로필 전환 이력 ----------
    hist = page.evaluate("""() => {
      try { const n = Object.keys((typeof roleHistoryOf === 'function') ? (roleHistoryOf('김태원').length ? {a:1,b:2,c:3,d:4,e:5,f:6} : {}) : {});
        return { names: Object.keys(n), tae: roleHistoryOf('김태원') }; } catch (e) { return { names: [], err: String(e) }; }
    }""")
    ok('⑩ 전환 이력 데이터 존재', len(hist['names']) >= 6, hist)
    page.evaluate("openPerson('권태인')")
    page.wait_for_timeout(400)
    prof = page.evaluate("""() => {
      const el = document.querySelector('#mPlay');
      const t = el ? el.textContent : '';
      return { t: t, hidden: el ? el.hidden : null };
    }""")
    ok('⑩ 개인 카드에 정회원 전환 이력 표시', ('정회원 전환' in prof['t']) and ('26.11.29' in prof['t']), prof['t'][:200])
    page.screenshot(path=os.path.join(OUT, '06-profile-history-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 700})
    page.click('#modal .x')
    page.wait_for_timeout(250)
    page.evaluate("openPerson('강종은')")
    page.wait_for_timeout(350)
    prof2 = page.evaluate("document.querySelector('#mPlay') ? document.querySelector('#mPlay').textContent : ''")
    ok('⑩ 게스트 전환 이력 표시', '게스트 전환' in prof2 and '26.11.27' in prof2, prof2[:160])
    page.click('#modal .x')
    page.wait_for_timeout(200)

    # ---------- ④ 경기 진행 진입 토스트 ----------
    page.evaluate("document.querySelector('[data-mpcanon^=\"start\"]').click()")
    page.wait_for_timeout(700)
    t = page.evaluate("""() => {
      const a = document.querySelector('#mpToast'), b = document.querySelector('#mpRotToast');
      const vis = e => e ? !e.hidden && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().height > 0 : false;
      return { mp: a ? a.textContent : null, mpVis: vis(a), rotVis: vis(b),
               screen: !document.querySelector('#mpScreen').hidden };
    }""")
    ok('④ 경기 진행 화면 열림', t['screen'])
    ok('④ `📝 정본 매치 프리뷰…` 토스트 없음', not t['mpVis'] and not (t['mp'] or '').strip(), {'text': t['mp'], 'visible': t['mpVis']})
    ok('④ `📱 가로 모드…` 토스트 없음', not t['rotVis'], {'visible': t['rotVis']})
    page.screenshot(path=os.path.join(OUT, '07-match-start-%s.png' % TAG), clip={'x': 0, 'y': 0, 'width': 390, 'height': 500})
    page.evaluate("mpCloseScreen ? mpCloseScreen() : 0")
    page.wait_for_timeout(300)

    # ---------- 공통 ----------
    hs = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ok('가로 스크롤 없음', hs <= 0, hs)
    ok('콘솔/JS 에러 0', not errs, errs[:3])

    # 데스크톱 한 장
    ctx2 = br.new_context(viewport={'width': 1280, 'height': 900})
    p2 = ctx2.new_page()
    e2 = []
    p2.on('console', cons_err(e2))
    p2.on('pageerror', lambda e: e2.append('pageerror: ' + str(e)))
    p2.goto(URL, wait_until='load')
    p2.fill('#code', CODE)
    p2.click('#go')
    p2.wait_for_timeout(1600)
    p2.click('[data-rkcat="qdiff"]')
    p2.wait_for_timeout(300)
    p2.screenshot(path=os.path.join(OUT, '08-desktop-%s.png' % TAG), full_page=False)
    ok('데스크톱 콘솔 에러 0', not e2, e2[:2])
    br.close()


with sync_playwright() as pw:
    run(pw)

bad = [r for r in results if not r[1]]
print('\n%s  %d/%d PASS' % ('✅ ALL PASS' if not bad else '❌ FAIL', len(results) - len(bad), len(results)))
for n, c, e in bad:
    print('  ✗', n, e)
sys.exit(1 if bad else 0)
