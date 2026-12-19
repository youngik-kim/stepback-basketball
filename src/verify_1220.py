# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-19 — 2파전 팀 색상(블랙·레드·형광) 변경 + 12/20 매치 프리뷰 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1220.py
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1220.py

검사
  A. 12/20 정본 프리뷰 카드 — 2파전 · 블랙 5 / 형광 6 · 평균 46.7% vs 44.5% · 예상 1위 블랙 · 스탯 기반 33.5 vs 32.6
  B. 🏀 경기 진행하기 — 2파전 3쿼터 · 블랙 vs 형광 · 점수·승패·득실 · 휴식 표시 1~4안 형광 톤(tone-l) · 넘침 0
  C. 2파전 팀 색상 변경 — 편집 시트 ◀ ▶ 로 블랙·레드·형광 토글(중복 0) · 셀렉트 교환 · 저장 후 경기 시작
  D. 3파전은 기존대로 ◀ ▶ 가 팀 순서 이동
  E. 작전판 형광 토큰 스타일 유지
  F. 모바일 360px · 데스크톱 1280px — 콘솔/JS 에러 0 · 가로 스크롤 0
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1219-2p-color'))
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
DATE = '2026-12-20'
TAG = 'live' if os.environ.get('SP_URL') else 'local'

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
    def h(m):
        if m.type != 'error':
            return
        loc = (m.location or {}).get('url', '')
        if 'favicon.ico' in loc or 'abacus' in loc:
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
    page.wait_for_timeout(2000)
    return locked, boot


CARD = r'''() => {
  const c = document.querySelector('#previewSlot .pvcard-mp');
  if (!c) return null;
  const rows = [...c.querySelectorAll('.pvteam')].map(t => ({
    name: (t.querySelector('.hrow') || {}).textContent.trim(),
    avg: (t.querySelector('.avg') || {}).textContent.trim(),
    chips: [...t.querySelectorAll('.chip.mpn')].map(x => x.textContent.replace(/\s+/g, ' ').trim())
  }));
  return {
    head: (c.querySelector('.pvbadge') || {}).textContent.trim(),
    sub: (c.querySelector('.pvsub') || {}).textContent.replace(/\s+/g, ' ').trim(),
    rows,
    basis: [...c.querySelectorAll('[data-pvbasis]')].map(b => b.textContent.trim() + ':' + b.getAttribute('aria-pressed'))
  };
}'''

GAME = r'''() => {
  const scr = document.querySelector('#mpScreen');
  if (!scr || scr.hidden) return null;
  const p = MP.preview;
  const cs = (sel) => { const e = scr.querySelector(sel); if (!e) return null; const s = getComputedStyle(e); return { bg: s.backgroundImage + '|' + s.backgroundColor, color: s.color }; };
  const wrap = scr.querySelector('.pgtblwrap');
  return {
    date: p.date, type: p.type, quarters: p.quarters, games: p.games.length,
    teams: p.teams.map(t => t.name + ':' + t.players.length + ':' + t.players.map(x => x.name).join('/')),
    title: document.querySelector('#mpGameTitle').textContent,
    tmF: cs('.tm.tn-형광'), tnbF: cs('.tnb.tn-형광'),
    dotF: (() => { const e = scr.querySelector('.dot-형광'); return e ? getComputedStyle(e).backgroundColor : null; })(),
    tmB: cs('.tm.tn-블랙'), tnbB: cs('.tnb.tn-블랙'),
    tmR: cs('.tm.tn-레드'),
    chips: [...scr.querySelectorAll('.pggh2 .tm')].map(e => e.textContent.trim()),
    sum: [...scr.querySelectorAll('#mpSum .pgs')].map(e => ({ txt: e.textContent.replace(/\s+/g, ' ').trim(), style: e.getAttribute('style') || '' })),
    tots: [...scr.querySelectorAll('.pgtot')].map(e => e.textContent.replace(/\s+/g, ' ').trim()),
    restToneL: scr.querySelectorAll('.restl .tone-l').length,
    restToneB: scr.querySelectorAll('.restl .tone-b').length,
    restDotF: scr.querySelectorAll('.restl .dot-형광').length,
    restNone: scr.querySelectorAll('.restl .tone-none').length,
    restRs: [...scr.querySelectorAll('.restl')].map(e => e.getAttribute('data-rs') || 'r0').join(','),
    docX: document.documentElement.scrollWidth - window.innerWidth,
    tblX: wrap ? wrap.scrollWidth - wrap.clientWidth : 0,
    scrX: scr.scrollWidth - scr.clientWidth
  };
}'''

OPEN_EDIT = '''() => { document.querySelector('#previewSlot [data-mpcanon^="edit:"]').click(); }'''


def names_now(page):
    return page.evaluate("() => [...document.querySelectorAll('#mpTeams .mpteam select')].map(s => s.value)")


def click_arrow(page, slot, dir):
    page.evaluate('''(a) => { const b = document.querySelector('#mpTeams [data-mpcol="' + a + '"]'); if (b) b.click(); }''', '%d:%d' % (slot, dir))
    page.wait_for_timeout(200)


def close_set(page):
    page.evaluate("() => { const x = document.querySelector('#mpSet .x2'); if (x) x.click(); }")
    page.wait_for_timeout(250)


def run_client(pw, w, h, mobile, shots):
    tag = '%dx%d' % (w, h)
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    locked, boot = login(page)
    ok(f'{tag} · 입장 코드 잠금 유지', locked and not boot, 'locked=%s boot=%s' % (locked, boot))

    # ---------- A. 12/20 정본 프리뷰 카드 ----------
    page.evaluate("document.querySelector('#previewSlot').scrollIntoView({block:'center'})")
    page.wait_for_timeout(500)
    st = page.evaluate(CARD)
    ok(f'{tag} · 12/20 프리뷰 카드 노출', bool(st), 'none' if not st else st['head'])
    if st:
        ok(f'{tag} · 정본 배지 · 날짜 · 2파전', ('정본 매치 프리뷰' in st['head']) and (DATE in st['head']) and ('2파전' in st['head']), st['head'])
        ok(f'{tag} · 요약 11명 · 예상 1위 블랙 (평균 46.7%)',
           ('11명' in st['sub']) and ('예상 1위 블랙' in st['sub']) and ('46.7' in st['sub']), st['sub'])
        r0, r1 = st['rows'][0], st['rows'][1]
        ok(f'{tag} · 팀 순서 블랙 > 형광', r0['name'].startswith('블랙') and r1['name'].startswith('형광'), [r['name'] for r in st['rows']])
        ok(f'{tag} · 팀 평균 블랙 46.7% / 형광 44.5%', ('46.7%' in r0['avg']) and ('44.5%' in r1['avg']), [r0['avg'], r1['avg']])
        bnames = [c[:3] for c in r0['chips']]
        hnames = [c[:3] for c in r1['chips']]
        ok(f'{tag} · 블랙 5명 = 이준평·정동현·유근우·최영빈·김준성',
           bnames == ['이준평', '정동현', '유근우', '최영빈', '김준성'], r0['chips'])
        ok(f'{tag} · 형광 6명 = 김학현·이승진·김인호·권태욱·김영익·이진세',
           hnames == ['김학현', '이승진', '김인호', '권태욱', '김영익', '이진세'], r1['chips'])
        bchip = ' '.join(r0['chips']); hchip = ' '.join(r1['chips'])
        ok(f'{tag} · 블랙 개인 승률 표시(최영빈 57.1 · 김준성 0.0 · 이준평 39.3)',
           ('57.1%' in bchip) and ('0.0%' in bchip) and ('39.3%' in bchip), r0['chips'])
        ok(f'{tag} · 형광 개인 승률 표시(이승진 50.0 · 권태욱 44.0 · 김영익 40.0)',
           ('50.0%' in hchip) and ('44.0%' in hchip) and ('40.0%' in hchip), r1['chips'])

    page.evaluate('''document.querySelector('#previewSlot [data-pvbasis="stat"]').click()''')
    page.wait_for_timeout(500)
    st2 = page.evaluate(CARD)
    if st2:
        ok(f'{tag} · 스탯 기반 블랙 33.5% > 형광 32.6%',
           ('33.5' in st2['rows'][0]['avg']) and ('32.6' in st2['rows'][1]['avg']) and st2['rows'][0]['name'].startswith('블랙'), [r['avg'] for r in st2['rows']])
    page.evaluate('''document.querySelector('#previewSlot [data-pvbasis="rate"]').click()''')
    page.wait_for_timeout(300)
    overMain = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    ok(f'{tag} · 메인 가로 스크롤 0', overMain <= 0, overMain)
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-card-{TAG}.png')

    # ---------- 3파전(12/13) 기준 형광 스타일 기록 ----------
    page.evaluate("() => { mpStartCanonical('2026-12-13'); }")
    page.wait_for_timeout(900)
    g3 = page.evaluate(GAME)
    ok(f'{tag} · (기준) 3파전 12/13 경기 진행 열림', bool(g3) and g3['type'] == '3', None if not g3 else g3['type'])
    page.evaluate("() => { mpCloseScreen(); }")
    page.wait_for_timeout(300)

    # ---------- B. 12/20 경기 진행 (블랙 vs 형광) ----------
    page.evaluate('''document.querySelector('#previewSlot [data-mpcanon^="start:"]').click()''')
    page.wait_for_timeout(1000)
    g = page.evaluate(GAME)
    ok(f'{tag} · 🏀 경기 진행하기 → 12/20 로드', bool(g) and g['date'] == DATE, None if not g else (g['date'], g['type']))
    if g:
        ok(f'{tag} · 2파전 · 3쿼터 · 3경기', g['type'] == '2' and g['quarters'] == 3 and g['games'] == 3, (g['type'], g['quarters'], g['games']))
        ok(f'{tag} · 대진 블랙 5명 vs 형광 6명',
           g['teams'][0].startswith('블랙:5:') and g['teams'][1].startswith('형광:6:'), g['teams'])
        ok(f'{tag} · 점수표 헤더 칩 = 블랙 · 형광', g['chips'] == ['블랙', '형광'], g['chips'])
        ok(f'{tag} · 형광 스타일 3파전과 동일 (.tm / .tnb / .dot)',
           g['tmF'] is not None and g['tnbF'] is not None and g['dotF'] is not None
           and g['tmF'] == g3['tmF'] and g['tnbF'] == g3['tnbF'] and g['dotF'] == g3['dotF'],
           (g['tmF'], g3['tmF']))
        ok(f'{tag} · 형광 팀 칩 배경이 블랙과 구분', g['tmF'] != g['tmB'], (g['tmF'], g['tmB']))

        for gi, qa, qb in ((0, 40, 35), (1, 30, 40), (2, 50, 42)):
            for qi, (va, vb) in enumerate(((qa - 10, qb - 8), (qa - 5, qb - 4), (qa, qb))):
                page.fill('[data-sc="%d:%d:a"]' % (gi, qi), str(va))
                page.fill('[data-sc="%d:%d:b"]' % (gi, qi), str(vb))
                page.wait_for_timeout(60)
        page.wait_for_timeout(400)
        g = page.evaluate(GAME)
        ok(f'{tag} · 합계 블랙 승 · 형광 승 · 블랙 승',
           len(g['tots']) == 3 and ('블랙 승' in g['tots'][0]) and ('형광 승' in g['tots'][1]) and ('블랙 승' in g['tots'][2]), g['tots'])
        ok(f'{tag} · 승리팀 표기 점 색 — 형광 승에 dot-형광',
           page.evaluate("() => { const w=[...document.querySelectorAll('.pgtot .totw')].find(e=>e.textContent.indexOf('형광')>=0); return !!(w && w.querySelector('.dot-형광')); }"))
        sumTxt = ' '.join(x['txt'] for x in g['sum'])
        sumSty = ' '.join(x['style'] for x in g['sum'])
        ok(f'{tag} · 팀 전적 박스 — 블랙 2승 0무 1패 1위 · 형광 1승 0무 2패 (득실)',
           ('블랙' in sumTxt) and ('2승 0무 1패' in sumTxt) and ('1위' in sumTxt) and ('형광' in sumTxt) and ('1승 0무 2패' in sumTxt) and ('득실' in sumTxt), sumTxt)
        ok(f'{tag} · 전적 박스 형광 색 변수 --c:var(--c-형광)', '--c-형광' in sumSty and '--c-블랙' in sumSty, sumSty)

        page.click('#mpSetBtn')
        page.wait_for_timeout(300)
        for i in range(4):
            page.click('[data-mprest="%d"]' % i)
            page.wait_for_timeout(400)
            close_set(page)
            g = page.evaluate(GAME)
            if i == 0:
                ok(f'{tag} · 휴식 표시 1안 — 형광 휴식줄에 dot-형광 표기', g['restDotF'] >= 1, (g['restDotF'], g['restRs']))
            else:
                ok(f'{tag} · 휴식 표시 {i + 1}안 — 형광 tone-l 표기(9칸) · 블랙은 쉬는 선수 없음', g['restToneL'] == 9 and g['restToneB'] == 0 and (i != 1 or g['restNone'] == 9), (g['restToneL'], g['restToneB'], g['restNone'], g['restRs']))
            ok(f'{tag} · 휴식 표시 {i + 1}안 — 표/화면 넘침 0',
               g['tblX'] <= 1 and g['scrX'] <= 1 and g['docX'] <= 0, (g['tblX'], g['scrX'], g['docX']))
            if shots and i == 3:
                page.screenshot(path=f'{OUT}/{tag}-game-rest4-{TAG}.png')
            page.click('#mpSetBtn')
            page.wait_for_timeout(250)
        page.click('[data-mprest="0"]')
        page.wait_for_timeout(200)
        close_set(page)
        ok(f'{tag} · 경기 진행 가로 스크롤 0', g['docX'] <= 0 and g['scrX'] <= 1, (g['docX'], g['scrX']))
        if shots:
            page.screenshot(path=f'{OUT}/{tag}-game-{TAG}.png')
    page.evaluate("() => { mpCloseScreen(); }")
    page.wait_for_timeout(300)

    # ---------- E. 작전판 형광 토큰 ----------
    page.click('#tbBtn')
    page.wait_for_timeout(500)
    page.click('#tbMode [data-tbmode="3"]')
    page.wait_for_timeout(400)
    tb = page.evaluate("""() => { const e=document.querySelector('#tbToks .tbtok.t형광'); if(!e) return null; const s=getComputedStyle(e); return {bg:s.backgroundColor, txt:e.textContent.trim()}; }""")
    ok(f'{tag} · 작전판 3파전 형광 토큰 스타일 유지', bool(tb) and tb['bg'] == 'rgb(200, 255, 61)', tb)
    page.click('#tbMode [data-tbmode="2"]')
    page.wait_for_timeout(300)
    tb2 = page.evaluate("() => ({n: document.querySelectorAll('#tbToks .tbtok.t형광').length, h: document.querySelectorAll('#tbToks .tbtok:not([hidden])').length})")
    ok(f'{tag} · 작전판 2파전 토글 정상(토큰 11 = 레드·블랙 각 5 + 공)', tb2['n'] == 0 and tb2['h'] == 11, tb2)
    page.click('#tbClose')
    page.wait_for_timeout(300)
    ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def run_editor(pw, w, h, mobile, shots):
    tag = '%dx%d' % (w, h)
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    page.evaluate("document.querySelector('#previewSlot').scrollIntoView({block:'center'})")
    page.wait_for_timeout(400)
    page.evaluate(OPEN_EDIT)
    page.wait_for_timeout(600)

    two_on = page.evaluate('''() => !document.querySelector('#mpModal').hidden && document.querySelector('#mpType [data-mptype="2"]').getAttribute('aria-pressed') === 'true' ''')
    ok(f'{tag} · 편집 시트 열림 · 2파전 선택', two_on)
    rule = page.evaluate("() => document.querySelector('#mpRule').textContent.replace(/\\s+/g,' ').trim()")
    ok(f'{tag} · 2파전 안내 — 블랙 · 레드 · 형광 중 2팀 · ◀ ▶ 색상',
       ('블랙 · 레드 · 형광' in rule) and ('2팀' in rule) and ('5~8명' in rule) and ('색상' in rule), rule)
    trule = page.evaluate("() => document.querySelector('#mpTeamRule').textContent.replace(/\\s+/g,' ').trim()")
    ok(f'{tag} · 팀 구성 안내 — 2파전은 ◀ ▶ 팀 색상 변경', ('팀 색상' in trule) and ('블랙 · 레드 · 형광' in trule) and ('팀 순서를 바꿉니다' not in trule), trule)
    opts = page.evaluate("() => [...document.querySelector('#mpTeams .mpteam select').options].map(o=>o.value)")
    ok(f'{tag} · 팀 이름 선택지 3종(블랙·레드·형광)', opts == ['블랙', '레드', '형광'], opts)
    arrows = page.evaluate("() => ({col: document.querySelectorAll('#mpTeams [data-mpcol]').length, mv: document.querySelectorAll('#mpTeams [data-mpmove]').length, dis: [...document.querySelectorAll('#mpTeams [data-mpcol]')].filter(b=>b.disabled).length})")
    ok(f'{tag} · 2파전 카드 ◀ ▶ = 색상 버튼 4개(비활성 0) · 순서 버튼 없음', arrows == {'col': 4, 'mv': 0, 'dis': 0}, arrows)
    ok(f'{tag} · 시작 상태 블랙 · 형광', names_now(page) == ['블랙', '형광'], names_now(page))

    seen, dup, nochange = set(), 0, 0
    seq = [(0, 1), (0, 1), (1, -1), (1, 1), (0, 1), (1, 1), (0, -1), (1, -1)]
    for sl, d in seq:
        before = names_now(page)
        click_arrow(page, sl, d)
        after = names_now(page)
        if after == before:
            nochange += 1
        if after[0] == after[1] or any(x not in ('블랙', '레드', '형광') for x in after):
            dup += 1
        if after != before:
            seen.add(tuple(after))
    ok(f'{tag} · ◀ ▶ 색상 전환 — 매번 바뀜 · 중복/이상 색 0', dup == 0 and nochange == 0, (dup, nochange, names_now(page)))
    ok(f'{tag} · 색상 조합 순환(블랙·형광 / 레드·형광 / 형광·블랙 등 4+ 조합)', len(seen) >= 4, sorted(seen))
    cur = names_now(page)
    other = '레드' if cur[0] != '레드' else '블랙'
    page.select_option('#mpTeams [data-mpteamsel="0"]', other)
    page.wait_for_timeout(300)
    cur2 = names_now(page)
    ok(f'{tag} · 셀렉트로 팀 색 바꾸기 — 중복 없이 교환', cur2[0] == other and cur2[0] != cur2[1] and set(cur2) == set(cur), (cur, cur2))

    # 형광으로 바꿔 저장 → 형광 vs 블랙 2파전 경기 시작
    page.evaluate("""() => { MPED.teams[0].name = '형광'; MPED.teams[1].name = '블랙'; mpRenderEditor(); }""")
    page.wait_for_timeout(250)
    ok(f'{tag} · 저장 전 형광 · 블랙', names_now(page) == ['형광', '블랙'], names_now(page))
    page.click('#mpEdStart')
    page.wait_for_timeout(900)
    st = page.evaluate("""() => MP.preview ? { type: MP.preview.type, q: MP.preview.quarters, teams: MP.preview.teams.map(t=>t.name+':'+t.players.length) } : null""")
    ok(f'{tag} · 색 변경 후 🏀 경기 진행하기 → 형광 vs 블랙 2파전', bool(st) and st['type'] == '2' and st['teams'] == ['형광:5', '블랙:6'], st)
    g = page.evaluate(GAME)
    ok(f'{tag} · 경기 화면 팀 칩 = 형광 · 블랙 · 넘침 0', bool(g) and g['chips'] == ['형광', '블랙'] and g['docX'] <= 0 and g['tmF'] is not None, None if not g else (g['chips'], g['docX']))
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-editor-juho-{TAG}.png')
    page.evaluate("() => { mpCloseScreen(); }")
    page.wait_for_timeout(300)

    # ---------- D. 3파전은 기존대로 순서 이동 ----------
    page.evaluate("() => { mpOpenEditor(); }")
    page.wait_for_timeout(500)
    page.click('#mpType [data-mptype="3"]')
    page.wait_for_timeout(400)
    a3 = page.evaluate("() => ({c:document.querySelectorAll('#mpTeams .mpteam').length, mv:document.querySelectorAll('#mpTeams [data-mpmove]').length, col:document.querySelectorAll('#mpTeams [data-mpcol]').length})")
    ok(f'{tag} · 3파전 전환 — 카드 3개 · 순서 버튼 6개 · 색상 버튼 0', a3 == {'c': 3, 'mv': 6, 'col': 0}, a3)
    t3 = page.evaluate("() => document.querySelector('#mpTeamRule').textContent")
    r3 = page.evaluate("() => document.querySelector('#mpRule').textContent")
    ok(f'{tag} · 3파전 안내 문구 유지(팀 순서)', ('팀 순서를 바꿉니다' in t3) and ('형광 · 블랙 · 레드' in r3), (t3, r3))
    before = page.evaluate("() => [...document.querySelectorAll('#mpTeams .mpteam select')].map(s=>s.value)")
    page.evaluate('''() => { document.querySelector('#mpTeams [data-mpmove="1:-1"]').click(); }''')
    page.wait_for_timeout(300)
    after = page.evaluate("() => [...document.querySelectorAll('#mpTeams .mpteam select')].map(s=>s.value)")
    ok(f'{tag} · 3파전 ◀ 눌러 팀 순서 이동', before != after and sorted(before) == sorted(after), (before, after))
    page.evaluate("() => { const b=document.querySelector('#mpModal .x'); if (b) b.click(); }")
    page.wait_for_timeout(300)
    ok(f'{tag} · 편집 시트 가로 스크롤 0', page.evaluate("document.documentElement.scrollWidth - window.innerWidth") <= 0)
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-editor-3way-{TAG}.png')
    ok(f'{tag} · 편집 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def main():
    with sync_playwright() as pw:
        run_client(pw, 1280, 900, False, True)
        run_client(pw, 360, 800, True, True)
        run_editor(pw, 1280, 900, False, True)
        run_editor(pw, 360, 800, True, True)
    bad = [r for r in results if not r[1]]
    print('\n==== %s %d/%d PASS ====' % (TAG, len(results) - len(bad), len(results)))
    if bad:
        for n, _, e in bad:
            print('  FAIL:', n, e)
        sys.exit(1)


if __name__ == '__main__':
    main()
