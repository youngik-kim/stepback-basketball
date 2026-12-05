# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-06 수정 12건 검증.

    python3 src/verify_1206.py                 # 로컬 index.html (360·390·430·800×360·1280)
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1206.py

검사 항목
  1. 주간 결과/경기 결과 버튼 규격(🔮 매치 프리뷰 · ▶ 경기 영상 보기 · 📊 경기 기록 보기) 통일
  2. 매치 프리뷰 카드 `승률 기반 | 스탯 기반` 전환 토글
  3. `🧩 매치 프리뷰 초기화` 후 기기 저장본(MP.preview)=null → 정본 카드 1개만
  4. 출석부 김영수 2026-08-09~11-08 부상(부) + 경기 기록 충돌 0
  5. POTM 공동 순위(공동 1위 표기·각 2K 카드)
  6. POTM 2K 카드 MyTEAM 스타일(캔버스 렌더 확인)
  7. 히어로 우측 버튼 폭 축소(글자 넘침 0 · 360px)
  8. 3파전 `⇄` 좌우 변경 + 꼬리물기 자동 정렬(점수 포함)
  9. 쿼터별 트래킹 8칸(4×2) 전체 표기 · 1안/2안 On·Off · 이름·배지 비겹침
 10. 출석 표시 6안(배경 틴트)·7안(코너 리본)·8안(이름 강조)
 11. `게스트` 배지 position:absolute 오버레이(이름 세로 정중앙)
 12. 암호화 유지 · 평문 실명 0 · JS 오류 0
"""
import functools, http.server, io, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1206')
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
DATA = json.loads(io.open(os.path.join(SITE, 'src', 'data.json'), encoding='utf-8').read())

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
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:260]) if extra else ''))


def chrome(pw):
    return pw.chromium.launch(
        executable_path='/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
        args=['--no-sandbox'])


def login(page):
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(250)
    src = page.content()
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(1300)
    return src


def open_pg(page, date='2026-12-06'):
    page.evaluate("document.querySelector('[data-mpcanon^=\"start:\"]').click()")
    page.wait_for_timeout(800)


def set_qtr(page, on=True, num=None):
    page.evaluate("document.querySelector('#mpSetBtn').click()")
    page.wait_for_timeout(200)
    cur = page.evaluate("MP.preview && PREFS.qtr")
    if bool(cur) != bool(on):
        page.evaluate("document.querySelector('#mpSetQtr').click()")
        page.wait_for_timeout(500)
    if num:
        cur_num = page.evaluate("PREFS.qtrNum")
        if cur_num != num:
            page.evaluate("document.querySelector('#mpSetQnum%s').click()" % num)
            page.wait_for_timeout(450)
    page.evaluate("document.querySelector('[data-mpsetclose]').click()")
    page.wait_for_timeout(350)


def row_layout(page):
    return page.evaluate("""() => {
      const bad = [];
      document.querySelectorAll('#mpBody .pgrow').forEach(r => {
        const nm = r.querySelector('.pgnm'), q = r.querySelector('.qtr'), k = r.querySelector('.pgnk'), w = r.querySelector('.pgpill');
        if (!nm || !q) return;
        const rb = r.getBoundingClientRect(), nb = nm.getBoundingClientRect(), qb = q.getBoundingClientRect();
        if (nb.bottom - qb.top > 1.5) bad.push({n: nm.textContent, nameQ: Math.round(nb.bottom - qb.top)});
        if (nm.scrollWidth > nm.clientWidth + 1) bad.push({n: nm.textContent, clip: nm.scrollWidth - nm.clientWidth});
        if (k && k.getBoundingClientRect().bottom - nb.top > 1.5) bad.push({n: nm.textContent, badgeName: 1});
        if (w && nb.right - w.getBoundingClientRect().left > 0.5) bad.push({n: nm.textContent, pill: 1});
        if (q.getBoundingClientRect().right > rb.right + 2) bad.push({n: nm.textContent, qOver: 1});
      });
      return bad.slice(0, 10);
    }""")


def main():
    with sync_playwright() as pw:
        br = chrome(pw)

        # ---------------------------------------------------------------- 360 · 390 · 430
        for w, h, tag in [(360, 800, 'm360'), (390, 844, 'm390'), (430, 900, 'm430')]:
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2)
            page = ctx.new_page()
            errs = []
            page.on('pageerror', lambda e: errs.append(str(e)))
            src = login(page)
            # 12. 평문 이름 0
            names = set(p['name'] for p in DATA['members']) | set(p['name'] for p in DATA['outsiders']) \
                | set(p['name'] for p in DATA['guests']) | set(p['name'] for p in DATA['roster']) | set(DATA['absent'])
            leaks = [n for n in names if n and n in src]
            if w == 360:
                ok('12-a 평문 실명 노출 0건', not leaks, leaks[:5])
                ok('12-b 입장 코드 소스 노출 0건', CODE not in src)
            # 7. 히어로 우측 버튼
            hero = page.evaluate("""() => {
              const hr = document.querySelector('.heroRight'), b = document.querySelector('.bandbadge'), t = document.querySelector('.bandbadge .bandtx');
              const y = document.querySelector('.ytbadge');
              const rb = b.getBoundingClientRect();
              return {w: Math.round(hr.getBoundingClientRect().width), bandW: Math.round(rb.width),
                      bandOver: t.scrollWidth - t.clientWidth + (b.scrollWidth - b.clientWidth),
                      ytOver: y.scrollWidth - y.clientWidth, bandH: Math.round(rb.height)};
            }""")
            ok('7 히어로 버튼 폭 축소(%s)' % tag,
               hero['bandW'] <= (98 if w <= 370 else 108) and hero['bandOver'] <= 0 and hero['ytOver'] <= 0,
               hero)
            if w == 360:
                page.locator('.heroTop').screenshot(path=os.path.join(OUT, '08_hero_360.png'))
            # 1. 버튼 규격
            page.locator('#weekList').scroll_into_view_if_needed()
            page.wait_for_timeout(600)
            wk = page.evaluate("""() => {
              const s = document.querySelector('#weekList details.wkcard summary');
              const y = s.querySelector('.ytbtn'), r = s.querySelector('.recbtn2'), wk2 = s.querySelector('.wky');
              const b = e => [Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)];
              return {yt: b(y), rec: b(r), over: wk2.scrollWidth - wk2.clientWidth};
            }""")
            ok('1-a 주간 결과 버튼 높이 통일·넘침 0(%s)' % tag,
               wk['yt'][1] == wk['rec'][1] == 23 and wk['over'] <= 0, wk)
            page.evaluate("document.querySelector('#weekList details[data-date=\"2026-11-29\"] .pickbtn').click()")
            page.wait_for_timeout(800)
            rcb = page.evaluate("""() => {
              const q = s => document.querySelector('#resultCard ' + s);
              const b = e => [Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)];
              return {mpw: b(q('.mpwbtn')), yt: b(q('.ytbtn')), rec: b(q('.recbtn2'))};
            }""")
            ok('1-b 🔮·▶·📊 버튼 가로·세로 동일(%s)' % tag,
               rcb['mpw'] == rcb['yt'] == rcb['rec'] == [88, 23], rcb)
            if w == 360:
                page.locator('#resultCard .rcard .top').screenshot(path=os.path.join(OUT, '01_btn_top_360.png'))
                page.locator('#resultCard .rbtnrow').screenshot(path=os.path.join(OUT, '01_btn_row_360.png'))
            # 2. 매치 프리뷰 승률/스탯 토글
            page.locator('#previewSlot').scroll_into_view_if_needed()
            page.wait_for_timeout(500)
            cards0 = page.evaluate("""() => {
              const s = document.querySelector('#previewSlot');
              return {btns: [...s.querySelectorAll('[data-pvbasis]')].map(b => b.textContent.trim()),
                      pressed: [...s.querySelectorAll('[data-pvbasis]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent.trim()),
                      sub: s.querySelector('.pvsub').textContent, chip: s.querySelector('.mprt').textContent};
            }""")
            ok('2-a 기본은 승률 기반(%s)' % tag,
               cards0['btns'] == ['승률 기반', '스탯 기반'] and cards0['pressed'] == ['승률 기반'] and '%' in cards0['chip'], cards0)
            page.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"stat\"]').click()")
            page.wait_for_timeout(500)
            cards1 = page.evaluate("""() => {
              const s = document.querySelector('#previewSlot');
              return {pressed: [...s.querySelectorAll('[data-pvbasis]')].filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent.trim()),
                      sub: s.querySelector('.pvsub').textContent, chips: [...s.querySelectorAll('.mprt')].map(e => e.textContent).slice(0, 6),
                      stored: localStorage.getItem('stepback-pvbasis-v1')};
            }""")
            ok('2-b 스탯 기반 전환(점수·순위 재계산·기억)(%s)' % tag,
               cards1['pressed'] == ['스탯 기반'] and '점' in cards1['chips'][0] and cards1['stored'] == 'stat', cards1)
            if w == 390:
                page.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"rate\"]').click()")
                page.wait_for_timeout(300)
                page.locator('#previewSlot').screenshot(path=os.path.join(OUT, '02_pv_rate_390.png'))
                page.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"stat\"]').click()")
                page.wait_for_timeout(300)
                page.locator('#previewSlot').screenshot(path=os.path.join(OUT, '03_pv_stat_390.png'))
                page.evaluate("document.querySelector('#previewSlot [data-pvbasis=\"rate\"]').click()")
                page.wait_for_timeout(200)
            # 3. 초기화 중복 카드 제거
            page.evaluate("""() => {
              MP.preview = mpFromCanonical(mpFindCanonical('2026-12-06'));
              MP.previews = [MP.preview]; mpSave(); mpPaintHome();
            }""")
            page.wait_for_timeout(300)
            before = page.evaluate("({local: !!document.querySelector('#mpSlot .pvcard'), canon: document.querySelectorAll('#previewSlot .pvcard').length})")
            page.evaluate("mpOpenScreen()")
            page.wait_for_timeout(600)
            page.evaluate("document.querySelector('#mpSetBtn').click()")
            page.wait_for_timeout(200)
            page.evaluate("document.querySelector('#mpSetRestore').click()")
            page.wait_for_timeout(250)
            page.evaluate("document.querySelector('#mpCfOk').click()")
            page.wait_for_timeout(600)
            after = page.evaluate("""() => ({
              preview: MP.preview === null,
              stored: JSON.parse(localStorage.getItem('stepback-mpgame-v1')).previews.length,
              local: !!document.querySelector('#mpSlot .pvcard'),
              canon: document.querySelectorAll('#previewSlot .pvcard').length,
              screen: document.querySelector('#mpScreen').hidden
            })""")
            ok('3-a 설정 초기화 → MP.preview null·중복 카드 0(%s)' % tag,
               before['local'] and after['preview'] and after['stored'] == 0 and not after['local'] and after['canon'] == 1, {'before': before, 'after': after})
            if w == 390:
                page.evaluate("document.querySelector('#mpSlot').scrollIntoView({block:'center'})")
                page.wait_for_timeout(300)
                page.screenshot(path=os.path.join(OUT, '04_restore_after_390.png'))
            # 편집 모달 초기화
            page.evaluate("""() => {
              MP.preview = mpFromCanonical(mpFindCanonical('2026-12-06'));
              MP.previews = [MP.preview]; mpSave(); mpPaintHome(); mpOpenEditor(mpClone(MP.preview));
            }""")
            page.wait_for_timeout(500)
            page.evaluate("document.querySelector('#mpEdRestore').click()")
            page.wait_for_timeout(250)
            page.evaluate("document.querySelector('#mpEdCfOk').click()")
            page.wait_for_timeout(600)
            ed = page.evaluate("""() => ({preview: MP.preview === null,
              stored: JSON.parse(localStorage.getItem('stepback-mpgame-v1')).previews.length})""")
            ok('3-b 편집 모달 초기화 → 기기 저장본 비움(%s)' % tag, ed['preview'] and ed['stored'] == 0, ed)
            page.evaluate("document.querySelector('[data-mpclose]').click()")
            page.wait_for_timeout(400)
            cards = page.evaluate("({local: !!document.querySelector('#mpSlot .pvcard'), canon: document.querySelectorAll('#previewSlot .pvcard').length})")
            ok('3-c 초기화 뒤 정본 카드 1개만(%s)' % tag, not cards['local'] and cards['canon'] == 1, cards)
            # 9·10·11 경기 진행
            page.evaluate("document.querySelector('#mpSlot .pvcard [data-mpcanon^=\"start:\"]') ? 0 : 0")
            open_pg(page)
            set_qtr(page, True, '1')
            q1 = page.evaluate("""() => {
              const rows = [...document.querySelectorAll('#mpBody .pgrow')];
              const first = rows[0].querySelector('.qtr');
              return {rows: rows.length, cells: first.children.length,
                      labels: [...first.children].map(e => e.textContent),
                      cur: first.querySelectorAll('.cur').length,
                      on: first.querySelectorAll('.on').length,
                      grid: getComputedStyle(first).gridTemplateColumns.split(' ').length};
            }""")
            ok('9-a 3파전 8쿼터 4×2 전체 표기(%s)' % tag,
               q1['cells'] == 8 and q1['grid'] == 4 and q1['labels'] == [str(i) for i in range(1, 9)] and q1['cur'] == 2, q1)
            ok('9-b 이름·배지·칩 비겹침(%s)' % tag, not row_layout(page), row_layout(page))
            if w in (360, 390):
                page.screenshot(path=os.path.join(OUT, '10_qtr_1an_%s.png' % tag))
            set_qtr(page, True, '2')
            q2 = page.evaluate("[...document.querySelectorAll('#mpBody .qtr')[0].children].map(e => e.textContent)")
            ok('9-c 2안 경기별 ①1~④ 표기(%s)' % tag,
               q2 == ['①1', '①2', '①3', '①4', '②1', '②2', '②3', '②4'], q2)
            if w == 390:
                page.locator('#mpBody .pgrows[data-rt="0"]').screenshot(path=os.path.join(OUT, '11_qtr_2an_390.png'))
            set_qtr(page, True, '2')
            page.evaluate("document.querySelector('#mpSetBtn').click()")
            page.wait_for_timeout(200)
            page.evaluate("document.querySelector('#mpSetQnum2').click()")
            page.wait_for_timeout(450)
            page.evaluate("document.querySelector('[data-mpsetclose]').click()")
            page.wait_for_timeout(350)
            q3 = page.evaluate("[...document.querySelectorAll('#mpBody .qtr')[0].children].map(e => e.textContent)")
            ok('9-d 2안 다시 누르면 OFF(%s)' % tag, q3 == ['1', '2', '3', '4', '1', '2', '3', '4'], q3)
            set_qtr(page, True, '1')
            # 11. 게스트 배지 오버레이
            g = page.evaluate("""() => {
              const rows = [...document.querySelectorAll('#mpBody .pgrow')];
              const r = rows.filter(x => x.querySelector('.pgnk'))[0];
              if (!r) return null;
              const nm = r.querySelector('.pgnm'), k = r.querySelector('.pgnk');
              const rb = r.getBoundingClientRect(), nb = nm.getBoundingClientRect(), kb = k.getBoundingClientRect();
              return {pos: getComputedStyle(k).position, nameCenter: Math.round(nb.top + nb.height / 2),
                      rowCenter: Math.round(rb.top + rb.height / 2), badgeTop: Math.round(kb.top - rb.top),
                      badgeBottom: Math.round(kb.bottom - nb.top), overlap: kb.bottom - nb.top};
            }""")
            ok('11 게스트 배지 absolute 오버레이·이름 세로 정중앙(%s)' % tag,
               g and g['pos'] == 'absolute' and abs(g['nameCenter'] - g['rowCenter']) <= 1 and g['overlap'] <= 3, g)
            if w == 390:
                page.locator('#mpBody .pgrows[data-rt="0"]').screenshot(path=os.path.join(OUT, '13_guest_badge_390.png'))
            # 10. 출석 표시 6·7·8안
            page.evaluate("""() => {
              const t = MP.preview.teams[0].players.map(p => p.name);
              MP.preview.att[0] = {}; MP.preview.att[0][t[0]] = 'in'; MP.preview.att[0][t[1]] = 'in'; MP.preview.att[0][t[2]] = 'out';
              mpRender();
            }""")
            page.wait_for_timeout(300)
            atts = {}
            for s in ('6', '7', '8'):
                page.evaluate("MP.att='%s'; mpApplyTheme(); mpRender();" % s)
                page.wait_for_timeout(300)
                atts[s] = page.evaluate("""() => {
                  const r = [...document.querySelectorAll('#mpBody .pgrow')].filter(x => x.getAttribute('data-att') === 'in')[0];
                  if (!r) return null;
                  const cs = getComputedStyle(r), nm = r.querySelector('.pgnm');
                  const after = getComputedStyle(r, '::after');
                  return {style: document.querySelector('#mpScreen').getAttribute('data-attstyle'),
                          bg: cs.backgroundImage, nameColor: getComputedStyle(nm).color,
                          afterContent: after.content, afterBorder: after.borderTopWidth, attW: getComputedStyle(r.querySelector('.attb')).width};
                }""")
                if w == 390:
                    page.locator('#mpBody .pgrows[data-rt="0"]').screenshot(path=os.path.join(OUT, '12_att%s_390.png' % s))
            ok('10-a 6안 배경 틴트(%s)' % tag,
               atts['6'] and atts['6']['style'] == '6' and 'gradient' in atts['6']['bg'] and atts['6']['attW'] in ('0px', '0'), atts['6'])
            ok('10-b 7안 코너 리본(%s)' % tag,
               atts['7'] and atts['7']['style'] == '7' and atts['7']['afterBorder'] not in ('0px', ''), atts['7'])
            ok('10-c 8안 이름 강조(%s)' % tag,
               atts['8'] and atts['8']['style'] == '8' and '93' in atts['8']['nameColor'] or (atts['8'] and atts['8']['nameColor'] != atts['6']['nameColor']), atts['8'])
            page.evaluate("MP.att='1'; mpApplyTheme(); mpRender();")
            # 8. ⇄ 좌우 변경 + 꼬리물기
            page.evaluate("MP.preview.scores['g0q0']={a:'10',b:'8'}; mpRender()")
            before_sw = page.evaluate("MP.preview.gOrder.map(i=>MP.preview.teams[MP.preview.games[i].a].name+':'+MP.preview.teams[MP.preview.games[i].b].name).join(' → ')")
            clicked = page.evaluate("String(MP.preview.gOrder[0])")
            page.evaluate("document.querySelector('[data-gswap=\"%s\"]').click()" % clicked)
            page.wait_for_timeout(500)
            sw = page.evaluate("""() => {
              const p = MP.preview, g = p.gOrder.map(i => p.games[i]);
              return {order: p.gOrder.map(i=>p.teams[p.games[i].a].name+':'+p.teams[p.games[i].b].name).join(' → '),
                      chain: g[0].b === g[1].a && g[1].b === g[2].a && g[2].b === g[0].a,
                      score: p.scores['g0q0']};
            }""")
            # 클릭한 경기의 좌우가 바뀌었는지 그 경기 인덱스로 확인
            flipped = page.evaluate("""(gi) => {
              const p = MP.preview;
              return {now: p.teams[p.games[Number(gi)].a].name + ':' + p.teams[p.games[Number(gi)].b].name};
            }""", clicked)
            ok('8-c 클릭한 경기 좌우 반전(%s)' % tag,
               flipped['now'].split(':')[0] != before_sw.split(' → ')[0].split(':')[0], {'before': before_sw.split(' → ')[0], 'after': flipped['now']})
            ok('8-a ⇄ 꼬리물기 자동 정렬(%s)' % tag, sw['chain'], {'before': before_sw, 'after': sw['order']})
            ok('8-b ⇄ 클릭 경기 좌우·점수 함께 변경(%s)' % tag,
               sw['score']['a'] == '8' and sw['score']['b'] == '10', sw['score'])
            if w == 390:
                page.screenshot(path=os.path.join(OUT, '09_swap_after_390.png'))
            ok('12-c JS 오류 0(%s)' % tag, not errs, errs[:3])
            ctx.close()

        # ---------------------------------------------------------------- 800×360 · 1280
        for w, h, tag in [(800, 360, 'l800'), (1280, 900, 'd1280')]:
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2)
            page = ctx.new_page()
            errs = []
            page.on('pageerror', lambda e: errs.append(str(e)))
            login(page)
            open_pg(page)
            set_qtr(page, True, '1')
            q = page.evaluate("""() => {
              const f = document.querySelector('#mpBody .qtr');
              return {cells: f.children.length, labels: [...f.children].map(e => e.textContent)};
            }""")
            ok('9-e 8칸 전체(%s)' % tag, q['cells'] == 8 and q['labels'] == [str(i) for i in range(1, 9)], q)
            ok('9-f 비겹침(%s)' % tag, not row_layout(page), row_layout(page))
            page.screenshot(path=os.path.join(OUT, '10_qtr_1an_%s.png' % tag))
            ok('12-d JS 오류 0(%s)' % tag, not errs, errs[:3])
            ctx.close()

        # ---------------------------------------------------------------- 출석부 4 (김영수 부상)
        ov = DATA['attendance']['override']
        inj_dates = sorted(k for k in ov if '김영수' in ov[k] and ov[k]['김영수'] == 'inj')
        weeks_range = [w['date'] for w in DATA['weeks'] if '2026-08-09' <= w['date'] <= '2026-11-08']
        ok('4-a 김영수 부상 주차 = 2026-08-09~11-08 전 주차',
           inj_dates == weeks_range and len(inj_dates) >= 14, {'n': len(inj_dates), 'first': inj_dates[:1], 'last': inj_dates[-1:]})
        played = []
        for w in DATA['weeks']:
            if not ('2026-08-09' <= w['date'] <= '2026-11-08'):
                continue
            for sh in w['sheets']:
                for tm, names in (sh.get('rosters') or {}).items():
                    if '김영수' in names:
                        played.append((w['date'], tm))
        ok('4-b 부상 기간 실제 출전 기록 없음(충돌 0)', not played, played)
        ok('4-c 다음 출전 주차(2026-11-15)는 부상 아님', '김영수' not in ov.get('2026-11-15', {}))

        # ---------------------------------------------------------------- 5. POTM 공동 순위
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page = ctx.new_page()
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        login(page)
        pure = page.evaluate("""() => {
          const mk=(n,s,m)=>({name:n,score:s,games:10,rate:60,avgd:1.2,mvp:m});
          const a = potmRankRows([mk('가',70,.5),mk('나',70,.5),mk('다',68,.4),mk('라',68,.4),mk('마',68,.4),mk('바',60,.3)]).map(r=>r.name+':'+r.rank).join(' ');
          const b = potmRankRows([mk('가',70,.5),mk('나',70,.7)]).map(r=>r.name+':'+r.rank).join(' ');
          return {a:a, b:b};
        }""")
        ok('5-a 동률은 공동 순위(1,1,3,3,3,6)', pure['a'] == '가:1 나:1 다:3 라:3 마:3 바:6', pure['a'])
        ok('5-b MVP가 다르면 다른 순위', pure['b'] == '가:1 나:2', pure['b'])
        page.locator('#hlCards').scroll_into_view_if_needed()
        page.wait_for_timeout(700)
        page.evaluate("""() => {
          const mk=(n,s,g,r,d,m)=>({name:n,score:s,games:g,rate:r,avgd:d,mvp:m,eligible:true,dscore:60,w:6,d:0,l:4,mvpSrc:true,weeks:5,team:'레드'});
          const rows=[mk('김영익',78.7,7,71.4,12.6,.93),mk('박덕원',78.7,7,71.4,12.6,.93),mk('양정열',67.4,7,57.1,9.4,.84)];
          const all=rows.slice();
          window.potmTopBak = potmTop;
          potmTop = () => { potmRankRows(all); return {rows:all, all:all, gate:4, hasMvp:true, maxG:7}; };
          POTM_MONTH='2026-11'; renderPotm();
        }""")
        page.wait_for_timeout(400)
        joint = page.evaluate("""() => ({
          top: document.querySelector('#potmBody .p1top').textContent,
          names: [...document.querySelectorAll('#potmBody .potmJoint button')].map(b => b.textContent),
          rest: [...document.querySelectorAll('#potmBody .potmrow .rk')].map(e => e.textContent),
          hint: document.querySelector('#potmHint').textContent
        })""")
        ok('5-c 공동 1위 표기·각 2K 카드 버튼', '공동 1위' in joint['top'] and joint['names'] == ['김영익', '박덕원'] and joint['rest'] == ['3'], joint)
        ok('5-d 안내 문구 공동 순위 기준', '공동 순위' in joint['hint'], joint['hint'][-80:])
        page.locator('#hlCards').screenshot(path=os.path.join(OUT, '06_potm_joint_390.png'))
        page.evaluate("document.querySelectorAll('#potmBody .potmJoint button')[1].click()")
        page.wait_for_timeout(600)
        t2 = page.locator('#potmTitle').inner_text()
        ok('5-e 공동 1위 두 번째 선수 2K 카드 열림', '박덕원' in t2, t2)
        cv = page.evaluate("""() => {
          const cv = document.querySelector('#potmCv');
          const c = cv.getContext('2d');
          const d = c.getImageData(0, 0, cv.width, cv.height).data;
          let bright = 0, colors = new Set();
          for (let i = 0; i < d.length; i += 4 * 991) {
            if (d[i] + d[i+1] + d[i+2] > 240) bright++;
            colors.add((d[i] >> 5) + ',' + (d[i+1] >> 5) + ',' + (d[i+2] >> 5));
          }
          return {w: cv.width, h: cv.height, bright: bright, colors: colors.size};
        }""")
        ok('6 2K 카드 캔버스 렌더(금속 테두리·명암)', cv['w'] == 900 and cv['h'] == 1260 and cv['bright'] > 8 and cv['colors'] >= 40, cv)
        page.locator('#potmCv').screenshot(path=os.path.join(OUT, '07_potm_card.png'))
        page.evaluate("closePotm(); potmTop = window.potmTopBak; renderPotm();")
        page.wait_for_timeout(300)
        ok('12-e JS 오류 0(potm)', not errs, errs[:3])
        ctx.close()

        # ---------------------------------------------------------------- 출석부 화면(김영수 부)
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page = ctx.new_page()
        login(page)
        page.evaluate("document.querySelector('[data-attend]').click()")
        page.wait_for_timeout(600)
        page.evaluate("""() => {
          const sel = document.querySelector('#attBucket');
          const opt = [...sel.options].filter(o => o.text.indexOf('26.07') === 0)[0];
          if (opt) { sel.value = opt.value; sel.dispatchEvent(new Event('change', {bubbles:true})); }
        }""")
        page.wait_for_timeout(500)
        att = page.evaluate("""() => {
          const rows = [...document.querySelectorAll('#attBox .attn')];
          const r = rows.filter(x => x.textContent.indexOf('김영수') >= 0)[0];
          if (!r) return null;
          const cells = [];
          let el = r.nextElementSibling;
          while (el && el.classList.contains('attc')) { cells.push({t: el.textContent.trim(), c: el.className}); el = el.nextElementSibling; }
          const heads = [...document.querySelectorAll('#attBox .atth')].slice(1, -1).map(e => e.textContent.replace(/\s+/g, ''));
          const week = cells.filter(x => x.c.indexOf('tot') < 0);
          return {sel: document.querySelector('#attBucket').value, heads: heads, cells: week.map(x => x.t),
                  inj: week.filter(x => x.c.indexOf('inj') >= 0).length, n: week.length};
        }""")
        # 26.07~8월 구간 = 07-05 · 07-12 · 07-19 · 07-26 · 08-02? · 08-09 · 08-16 · 08-23 · 08-30
        n_inj_expected = len([h for h in (att or {}).get('heads', []) if h >= '0809'])
        ok('4-d 출석부 08~09 구간 김영수 = 부',
           att and att['sel'].startswith('26.07') and att['inj'] == n_inj_expected and n_inj_expected >= 3
           and att['cells'][4] == '부', att)
        page.locator('#attModal .sheet').screenshot(path=os.path.join(OUT, '05_attendance_kim_390.png'))
        ctx.close()
        br.close()

    bad = [r for r in results if not r[1]]
    print('\n==== %d / %d PASS ====' % (len(results) - len(bad), len(results)))
    if bad:
        print('실패:', [r[0] for r in bad])
        sys.exit(1)


if __name__ == '__main__':
    main()
