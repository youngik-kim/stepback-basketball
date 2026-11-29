# -*- coding: utf-8 -*-
"""경기진행패치 검증 — 매치 프리뷰 등록(짝꿍·팀 구성 연동) → 🏀 경기 진행 기록지 → 사진 저장까지.

    python3 src/verify_match_progress.py                 # 로컬 index.html (390×844 · 1280×800)
    MP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_match_progress.py   # 라이브

검사: 프리뷰 등록(직접·짝꿍·팀 구성), 쿼터별 `게임시작` 버튼(점수 없이 출전 N·휴식 활성·점수 입력 시 사라짐·
      ⇄/초기화/저장 연동·레이아웃 1px 불변), 3파전 점수·휴식 횟수 0→1→2→3→0·휴식 순서 정하기·드래그,
      2파전 1~3Q/1~4Q·쉬는 순번·휴식 횟수 없음, 테마 3단계(어두운·중간·밝은)·글씨 크기 기본 크게·전체화면·
      초기화 확인·매치 프리뷰 정본 복원·확정 주차 정본 우선·사진 저장(PNG)·A4 인쇄·가로 분할 비율, JS 오류 0건, 평문 이름 0건.
"""
import functools, http.server, io, itertools, json, os, shutil, socketserver, subprocess, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('MP_OUT') or os.path.join(SITE, '_verify_mppatch')
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
DATA = json.loads(io.open(os.path.join(SITE, 'src', 'data.json'), encoding='utf-8').read())
NAMES = [p['name'] for p in DATA['members']] + [p['name'] for p in DATA['outsiders']]
GUESTS = [g['name'] for g in DATA['guests'] if not g.get('absent')]
POOL = NAMES + GUESTS
ALLNAMES = set(NAMES) | {g['name'] for g in DATA['guests']} | set(DATA['absent'])

# 개인 누적 승률(사이트 personTotals 와 같은 계산: 로스터×팀 성적 합산)
TOT = {}
for w in DATA['weeks']:
    for sh in w['sheets']:
        st = {s['team']: s for s in sh['standings']}
        for team, ns in sh['rosters'].items():
            s = st.get(team, {'w': 0, 'd': 0, 'l': 0})
            g = s['w'] + s.get('d', 0) + s['l']
            for n in ns:
                o = TOT.setdefault(n, {'w': 0, 'g': 0})
                o['w'] += s['w']
                o['g'] += g


def rate(n):
    t = TOT.get(n)
    return (t['w'] / t['g'] * 100) if t and t['g'] else None


def avg_rate(names):
    rs = [rate(n) for n in names if rate(n) is not None]
    return (sum(rs) / len(rs)) if rs else None


URL = os.environ.get('MP_URL')
httpd = None
if not URL:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=SITE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = 'http://127.0.0.1:%d/' % httpd.server_address[1]
print('target', URL)

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)) if extra else ''))


def txt(page, sel):
    try:
        return page.inner_text(sel)
    except Exception:
        return ''


def drag(page, from_sel, to_sel, steps=10, fx=0.5):
    try:
        page.locator(from_sel).first.scroll_into_view_if_needed()
    except Exception:
        pass
    a = page.locator(from_sel).first.bounding_box()
    b = page.locator(to_sel).first.bounding_box()
    if not a or not b:
        return False
    page.mouse.move(a['x'] + a['width'] * fx, a['y'] + a['height'] / 2)
    page.mouse.down()
    page.mouse.move(a['x'] + a['width'] * fx, a['y'] + a['height'] / 2 + 8, steps=3)
    page.mouse.move(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2, steps=steps)
    page.mouse.up()
    return True


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for tag, w, h in [('m', 390, 844), ('d', 1280, 800)]:
        ctx = browser.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if tag == 'm' else 1,
                                  accept_downloads=True)
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append('console.%s: %s' % (m.type, m.text)) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: %s' % e))
        page.goto(URL, wait_until='load')
        page.evaluate("localStorage.clear()")
        page.reload(wait_until='load')
        page.wait_for_timeout(300)
        src = page.content()
        ok('%s: 잠금 화면 소스에 평문 이름 0건' % tag, not any(n in src for n in ALLNAMES))
        page.fill('#code', CODE)
        page.click('#go')
        page.wait_for_timeout(1100)
        ok('%s: 입장' % tag, page.locator('#secResult').is_visible())

        # ---- 히어로 4등분 버튼 ----
        hb = page.eval_on_selector_all('.duobtns .pairbtn', '''els => els.map(e => ({
              t: e.innerText.replace(/\\s+/g, ' ').trim(),
              w: Math.round(e.getBoundingClientRect().width),
              top: Math.round(e.getBoundingClientRect().top),
              clip: e.scrollWidth > e.clientWidth + 1
            }))''')
        ok('%s: 히어로 버튼 5개(짝꿍·팀구성·프리뷰·작전판·게임)' % tag,
           len(hb) == 5 and all(k in hb[i]['t'] for i, k in enumerate(['짝꿍', '팀구성', '프리뷰', '작전판', '게임'])), hb)
        ok('%s: 히어로 5버튼 한 줄 5등분' % tag,
           len(hb) == 5 and len({h2['top'] for h2 in hb}) == 1
           and max(h2['w'] for h2 in hb) - min(h2['w'] for h2 in hb) <= 1
           and not any(h2['clip'] for h2 in hb), hb)
        page.screenshot(path='%s/%s_0_hero.png' % (OUT, tag))

        # ---- 📋 주요 변경점 기록 ----
        page.click('#chgBtn')
        page.wait_for_timeout(260)
        first = txt(page, '#chgList .cl.top')
        ok('%s: 주요 변경점 최상단 2026-11-29 기록(46회차)' % tag,
           '2026-11-29' in first and '기록' in first and '46회차' in first,
           first[:80].replace('\n', ' '))
        second = txt(page, '#chgList .cl:nth-of-type(2)')
        ok('%s: 주요 변경점 2번째 2026-11-29 기능 · 미니게임 · 사진 저장' % tag,
           '2026-11-29' in second and '기능' in second and '미니게임' in second
           and '다중 선택' in second,
           second[:80].replace('\n', ' '))
        page.click('#chgModal .x')
        page.wait_for_timeout(200)

        # ---- 등록 진입점은 히어로 📝 매치 프리뷰 1개 (경기 결과 위 점선 버튼 제거) ----
        ok('%s: 경기 결과 상단 점선 📝 등록 버튼 제거' % tag,
           page.locator('#mpRegBtn').count() == 0
           and page.locator('#secResult .mpen').count() == 0
           and page.locator('.mpenrow').count() == 0,
           page.locator('#secResult .mpen').count())
        ok('%s: 매치 프리뷰 진입점은 히어로 버튼 하나' % tag,
           page.locator('#mpHeroBtn').count() == 1 and page.locator('[data-mpreg]').count() == 0)

        # ---- 직접 등록 (3파전 · 4Q · 6/6/6) — 히어로 📝 매치 프리뷰 ----
        page.click('#mpHeroBtn')
        page.wait_for_timeout(260)
        ok('%s: 📝 매치 프리뷰 → 등록/편집 + 이력 모달' % tag,
           page.locator('#mpModal').is_visible() and page.locator('#mpType').is_visible()
           and page.locator('#mpHist').count() == 1, page.locator('#mpHist').is_hidden())
        ok('%s: 3파전 규칙 문구(최대 6명)' % tag, '최대 6명' in txt(page, '#mpRule') and '형광' in txt(page, '#mpRule'),
           txt(page, '#mpRule'))
        ok('%s: 기본 3파전·1~4Q' % tag,
           page.get_attribute('#mpType [data-mptype="3"]', 'aria-pressed') == 'true'
           and page.get_attribute('#mpQtr [data-mpq="4"]', 'aria-pressed') == 'true')
        # 정본 매치 프리뷰(2026-11-29)가 있으면 편집기가 그 정본으로 시드됩니다 — 직접 등록 흐름은 빈 상태에서 검증
        seeded = page.locator('#mpTeams .lst .who').count()
        ok('%s: 편집기 정본 시드 안내(정본 있을 때)' % tag,
           seeded == 0 or '정본' in txt(page, '#mpMsg'), '%d명 · %s' % (seeded, txt(page, '#mpMsg')[:40]))
        page.evaluate("""() => { MPED.teams.forEach((t, i) => { t.players = []; MPED.order[i] = []; });
              MPED.date = '2026-11-22'; const d = document.querySelector('#mpDate'); if (d) d.value = '2026-11-22';
              mpRenderEditor(); }""")
        page.wait_for_timeout(120)
        teams3 = [POOL[0:5] + [POOL[18]], POOL[5:11], POOL[11:17]]
        for ti, group in enumerate(teams3):
            page.locator('#mpTeams > .mpteam').nth(ti).click()
            for n in group:
                page.click('#mpPool [data-mppick="%s"]' % n)
            page.wait_for_timeout(60)
        counts = page.eval_on_selector_all('#mpTeams .cnt', 'els => els.map(e => e.textContent)')
        ok('%s: 팀별 인원 6/6/6 표시' % tag, counts == ['6/6명', '6/6명', '6/6명'], counts)
        page.screenshot(path='%s/%s_1_editor.png' % (OUT, tag))
        # 7번째는 막힘
        extra_name = POOL[19]
        page.locator('#mpTeams > .mpteam').nth(0).click()
        page.click('#mpPool [data-mppick="%s"]' % extra_name)
        page.wait_for_timeout(120)
        ok('%s: 3파전 팀당 최대 6명 제한' % tag, '최대 6명' in txt(page, '#mpMsg'), txt(page, '#mpMsg'))
        page.fill('#mpDate', '2026-11-22')
        page.click('#mpSave')
        page.wait_for_timeout(340)
        # 2026-11-29 수정 — 이미 정식 경기 결과가 등록된 날짜는 기기 카드를 결과 화면 위에 올리지 않습니다
        ok('%s: 확정 회차(11/22) 등록 → 카드 대신 안내(결과 화면 가리지 않음)' % tag,
           page.locator('#mpCard').count() == 0
           and '이미 11/22' in txt(page, '#mpToast'),
           txt(page, '#mpToast')[:80])
        page.screenshot(path='%s/%s_2_hidden_1122.png' % (OUT, tag))
        # 카드 표시·내용은 결과가 아직 없는 다음 경기 날짜(2026-12-06)에서 확인
        page.evaluate("""() => { const p = mpClone(MP.previews.filter(x => x.date === '2026-11-22')[0]);
              p.date = '2026-12-06'; MP.previews.push(p); MP.preview = p; mpSave(); mpPaintHome(); }""")
        page.wait_for_timeout(260)
        ok('%s: 결과 없는 날짜(12/06)는 매치 프리뷰 카드 표시' % tag,
           page.locator('#mpCard').count() == 1 and '2026-12-06' in txt(page, '#mpCard'),
           txt(page, '#mpCard').replace('\n', ' ')[:90])
        card = txt(page, '#mpCard')
        exp = sorted([(avg_rate(g), nm) for g, nm in zip(teams3, ['형광', '블랙', '레드'])], reverse=True)
        top = exp[0][1]
        ok('%s: 카드 예상 1위 = 평균 승률 1위(%s)' % (tag, top),
           ('예상 1위' in card) and (top in card.split('예상 1위')[1][:12]), card.split('★')[0][-20:])
        ok('%s: 카드에 평균 승률 %% 표시' % tag, '%' in card and '명' in card)
        page.screenshot(path='%s/%s_2_card.png' % (OUT, tag))
        # 등록한 11/22(확정 회차)는 이력·경기 진행 기준으로 되돌려 둡니다
        page.evaluate("""() => { MP.previews = MP.previews.filter(x => x.date !== '2026-12-06');
              MP.preview = MP.previews.filter(x => x.date === '2026-11-22')[0]; mpSave(); mpPaintHome(); }""")
        page.wait_for_timeout(200)

        # ---- 이력 목록 + 지난 주차 실제 결과 비교 ----
        page.click('#mpHeroBtn')
        page.wait_for_timeout(320)
        ok('%s: 모달에 매치 프리뷰 이력 표시' % tag,
           page.locator('#mpHist').is_visible() and page.locator('#mpHistList .mphrow').count() >= 1,
           page.locator('#mpHistList .mphrow').count())
        page.click('#mpHistList .mphrow[data-hdate="2026-11-22"] summary')
        page.wait_for_timeout(180)
        htxt = page.inner_text('#mpHistList .mphrow[data-hdate="2026-11-22"]')
        ok('%s: 이력에 예상 순위·평균 승률' % tag, '예상 1위' in htxt and '%' in htxt, htxt[:90].replace('\n', ' | '))
        ok('%s: 이력에 실제 결과 비교' % tag, '실제 1위' in htxt and ('✓' in htxt or '✗' in htxt), htxt[:140].replace('\n', ' | '))
        page.screenshot(path='%s/%s_2b_hist.png' % (OUT, tag))
        page.click('#mpModal .x')
        page.wait_for_timeout(200)
        ok('%s: 경기 결과 카드에 🔮 매치 프리뷰 배지' % tag,
           page.locator('.mpwbtn').count() >= 1, page.locator('.mpwbtn').count())
        page.click('.mpwbtn')
        page.wait_for_timeout(320)
        ok('%s: 🔮 배지 → 그 날짜 매치 프리뷰 열기' % tag,
           page.locator('#mpModal').is_visible()
           and page.locator('#mpHistList .mphrow[open][data-hdate="2026-11-29"]').count() == 1)
        page.screenshot(path='%s/%s_2c_weekbadge.png' % (OUT, tag))
        page.click('#mpModal .x')
        page.wait_for_timeout(200)

        # ---- 경기 진행 화면 (확정 회차 카드는 숨겨지므로 편집기 하단 🏀 버튼으로 진입) ----
        page.click('#mpHeroBtn')
        page.wait_for_timeout(300)
        page.click('#mpEdStart')
        page.wait_for_timeout(420)
        ok('%s: 🏀 경기 진행하기 → 진행 화면' % tag, page.locator('#mpScreen').is_visible())
        ok('%s: 진행 화면 제목(날짜·3파전)' % tag, '3파전' in txt(page, '#mpGameTitle') and '경기 진행' in txt(page, '#mpGameTitle')
           and '2026-11-22' in txt(page, '#mpGameTitle'), txt(page, '#mpGameTitle'))
        ok('%s: ⚙️ 설정 부제(날짜·3파전·인원)' % tag, '3파전' in txt(page, '#mpSetSub') and '명' in txt(page, '#mpSetSub'),
           txt(page, '#mpSetSub'))
        ins = page.locator('#mpBody [data-sc]')
        ok('%s: 점수 칸 24개(3경기×4쿼터×2팀)' % tag, ins.count() == 24, ins.count())
        ok('%s: 점수 칸 숫자 직접 입력(inputmode=numeric)' % tag,
           page.get_attribute('#mpBody [data-sc="0:0:a"]', 'inputmode') == 'numeric')
        note_txt = page.evaluate("() => document.querySelector('#mpSetNote').textContent")
        ok('%s: 인원 추가·삭제 안내 문구(⚙️ 설정 안내문)' % tag,
           '인원을 추가·삭제·수정하려면 매치 프리뷰 수정을 이용해 주세요' in note_txt, note_txt[-40:])
        ok('%s: 안내문구에 쿼터 `게임시작` 설명' % tag, '게임시작' in note_txt, note_txt[:120])

        # ---- ▶ 쿼터별 `게임시작` 버튼 (2026-11-29) ----
        # 점수 입력 전: 점수 칸 아래 보조 줄 자리에 초소형 `게임시작` 칩 12개(3경기×4쿼터)
        qsl = page.eval_on_selector_all('#mpBody [data-qstart]',
            'els => els.map(e => [e.getAttribute("data-qstart"), e.textContent.trim(), e.getAttribute("aria-pressed")])')
        ok('%s: 쿼터별 게임시작 버튼 12개(3경기×4쿼터)' % tag,
           len(qsl) == 12 and sorted(k for k, _, _ in qsl) == ['0:0', '0:1', '0:2', '0:3', '1:0', '1:1', '1:2', '1:3', '2:0', '2:1', '2:2', '2:3'],
           qsl[:3])
        ok('%s: 게임시작 버튼 라벨·초기 상태(누르기 전)' % tag,
           all(t == '게임시작' and p == 'false' for _, t, p in qsl), qsl[:2])
        geo = page.evaluate('''() => {
              const c = document.querySelector('#mpBody [data-cell="0:1"]');
              const scin = c.querySelector('.scin').getBoundingClientRect();
              const cum = c.querySelector('.cum').getBoundingClientRect();
              const b = c.querySelector('[data-qstart]').getBoundingClientRect();
              const cell = c.getBoundingClientRect();
              return { inBottom: +(scin.bottom).toFixed(2), btnTop: +(b.top).toFixed(2), btnBottom: +(b.bottom).toFixed(2),
                       cumH: +cum.height.toFixed(2), cumTop: +cum.top.toFixed(2), btnH: +b.height.toFixed(2),
                       btnW: +b.width.toFixed(2), cellW: +cell.width.toFixed(2), cellBottom: +cell.bottom.toFixed(2) }; }''')
        ok('%s: 게임시작 버튼 위치 = 점수칸 바로 아래 보조 줄 자리(점수칸 안)' % tag,
           geo['btnTop'] >= geo['inBottom'] - 1 and geo['btnBottom'] <= geo['cellBottom'] + 0.5
           and abs((geo['btnTop'] + geo['btnBottom']) / 2 - (geo['cumTop'] + geo['cumH'] / 2)) <= 1.5, geo)
        ok('%s: 게임시작 버튼 초소형(보조 줄 높이±2px·칸 폭의 3분의1 이내)' % tag,
           geo['btnH'] <= geo['cumH'] + 2 and geo['btnW'] <= geo['cellW'] / 3 * 1.05, geo)
        ok('%s: 게임시작 버튼이 칸 안에서 잘리지 않음' % tag,
           page.eval_on_selector_all('#mpBody [data-qstart]',
             'els => els.every(e => e.scrollWidth <= e.clientWidth + 4 && e.scrollHeight <= e.clientHeight + 4)'))
        # 누를 때 점수칸·보조 줄·이름·표 높이·글씨 크기가 1px 도 변하지 않아야 합니다
        LAYOUT_JS = '''() => {
              const r = e => +e.getBoundingClientRect().height.toFixed(2);
              return {
                cells: [...document.querySelectorAll('#mpBody .pgcell')].map(r),
                scin: [...document.querySelectorAll('#mpBody .scin')].map(r),
                cum: [...document.querySelectorAll('#mpBody .cum')].map(r),
                wrap: r(document.querySelector('#mpBody .pgtblwrap')), tbl: r(document.querySelector('#mpBody .pgtbl')),
                fit: r(document.querySelector('#mpBody .pgfit')), row: r(document.querySelector('#mpBody .pgrow')),
                nameFs: getComputedStyle(document.querySelector('#mpBody .pgnm')).fontSize,
                scoreFs: getComputedStyle(document.querySelector('#mpBody .sci')).fontSize,
                nameW: +document.querySelector('#mpBody .pgnm').getBoundingClientRect().width.toFixed(2) };
            }'''
        lay0 = page.evaluate(LAYOUT_JS)
        page.click('#mpBody [data-qstart="0:1"]')
        page.wait_for_timeout(260)
        lay1 = page.evaluate(LAYOUT_JS)
        ok('%s: 게임시작 눌러도 점수칸·보조 줄·이름·표 높이·글씨 크기 그대로' % tag, lay0 == lay1,
           '%s / %s' % (lay0['cells'][:2], lay1['cells'][:2]))
        ok('%s: 게임시작 → 진행중 칩(점수는 빈칸 유지)' % tag,
           page.get_attribute('#mpBody [data-qstart="0:1"]', 'aria-pressed') == 'true'
           and '진행중' in page.inner_text('#mpBody [data-qstart="0:1"]')
           and page.input_value('#mpBody [data-sc="0:1:a"]') == ''
           and page.input_value('#mpBody [data-sc="0:1:b"]') == '',
           page.inner_text('#mpBody [data-qstart="0:1"]'))
        ok('%s: 게임시작만으로 출전 N 즉시 +1 (경기0 형광·블랙 1 · 레드 0)' % tag,
           page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => t.querySelector('.pgpill').dataset.n)""")
           == ['1', '1', '0'])
        tots0 = page.eval_on_selector_all('#mpBody [data-tot]', 'els => els.map(e => e.textContent.replace(/\\s+/g, " ").trim())')
        ok('%s: 점수 없이 시작 → 합계·승리팀은 그대로(— · 승패 미반영)' % tag,
           all(t.startswith('—') for t in tots0) and '승' not in ''.join(tots0), tots0)
        sum0 = txt(page, '#mpSum').replace('\n', ' ')
        ok('%s: 점수 없이 시작 → 팀 순위 0승 0무 0패 유지' % tag,
           '0승 0무 0패' in sum0 and '1승' not in sum0, sum0[:80])
        pill0 = page.locator('#mpBody [data-rest]').first
        pn0 = pill0.get_attribute('data-rest')
        page.click('#mpBody [data-rest="%s"]' % pn0)
        page.wait_for_timeout(180)
        ok('%s: 게임시작 후 휴식 M 입력 가능(출전+휴식=N)' % tag,
           page.get_attribute('#mpBody [data-rest="%s"]' % pn0, 'data-m') == '1'
           and page.get_attribute('#mpBody [data-rest="%s"]' % pn0, 'data-n') == '1', pn0)
        page.click('#mpBody [data-rest="%s"]' % pn0)
        page.wait_for_timeout(180)
        ok('%s: 휴식 되돌리기(1 → 0)' % tag,
           page.get_attribute('#mpBody [data-rest="%s"]' % pn0, 'data-m') == '0')
        page.click('#mpBody [data-qstart="0:1"]')
        page.wait_for_timeout(220)
        ok('%s: 진행중 칩 누르면 게임시작 취소(N 0 복귀)' % tag,
           '게임시작' in page.inner_text('#mpBody [data-qstart="0:1"]')
           and page.get_attribute('#mpBody [data-qstart="0:1"]', 'aria-pressed') == 'false'
           and page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => t.querySelector('.pgpill').dataset.n)""") == ['0', '0', '0'])
        # 점수를 넣으면 버튼이 사라지고 쿼터점수, 지우면 진행중 칩으로 복귀(출전 유지)
        page.click('#mpBody [data-qstart="0:2"]')
        page.wait_for_timeout(160)
        page.fill('#mpBody [data-sc="0:2:a"]', '10')
        page.wait_for_timeout(240)
        ok('%s: 점수 입력 → 게임시작 버튼 사라지고 `쿼터점수 10 : –`' % tag,
           page.locator('#mpBody [data-cell="0:2"] [data-qstart]').count() == 0
           and '쿼터점수 10 : –' in page.inner_text('#mpBody [data-cell="0:2"] .cum'),
           page.inner_text('#mpBody [data-cell="0:2"] .cum'))
        page.fill('#mpBody [data-sc="0:2:a"]', '')
        page.wait_for_timeout(240)
        ok('%s: 점수를 지우면 진행중 칩 복귀(출전 N 유지)' % tag,
           page.locator('#mpBody [data-cell="0:2"] [data-qstart]').count() == 1
           and '진행중' in page.inner_text('#mpBody [data-cell="0:2"] .cum')
           and page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => t.querySelector('.pgpill').dataset.n)""") == ['1', '1', '0'])
        # ⇄ 좌우 바꾸기·드래그해도 칩은 그 쿼터에 그대로 따라갑니다
        page.click('#mpBody [data-gswap="0"]')
        page.wait_for_timeout(280)
        ok('%s: ⇄ 좌우 바꿔도 게임시작 상태 유지(칸 12개·진행중 1개)' % tag,
           page.locator('#mpBody [data-qstart]').count() == 12
           and page.locator('#mpBody [data-qstart=".on"]').count() == 0
           and page.locator('#mpBody .qsbtn.on').count() == 1
           and page.get_attribute('#mpBody [data-qstart="0:2"]', 'aria-pressed') == 'true')
        page.click('#mpBody [data-gswap="0"]')
        page.wait_for_timeout(280)
        st = page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('stepback-mpgame-v1') || '{}');
              const p = (o.previews || []).filter(x => x.date === '2026-11-22')[0]; return p ? p.started : null; }""")
        ok('%s: 게임시작 상태 localStorage 저장(stepback-mpgame-v1)' % tag, bool(st) and st.get('g0q2') == 1, st)
        page.click('#mpBody [data-qstart="0:2"]')
        page.wait_for_timeout(200)
        ok('%s: 게임시작 상태 원복(점수 입력 전 상태로)' % tag,
           page.locator('#mpBody [data-qstart]').count() == 12
           and page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => t.querySelector('.pgpill').dataset.n)""") == ['0', '0', '0'])
        # 점수 입력
        for key, val in [('0:0:a', '12'), ('0:0:b', '9'), ('0:1:a', '8'), ('0:1:b', '10'),
                         ('1:0:a', '5'), ('1:0:b', '5'), ('2:0:a', '20'), ('2:0:b', '11')]:
            page.fill('#mpBody [data-sc="%s"]' % key, val)
        page.wait_for_timeout(200)
        tots = page.eval_on_selector_all('#mpBody [data-tot]', 'els => els.map(e => e.textContent.replace(/\\s+/g," ").trim())')
        ok('%s: 경기 합계 자동 계산(마지막 입력 쿼터 누적)' % tag,
           '8 : 10' in tots[0] and '5 : 5' in tots[1] and '20 : 11' in tots[2], tots)
        ok('%s: 승리팀 표기(● 팀명 승 · 무승부는 무)' % tag,
           '블랙 승' in tots[0] and tots[1].endswith('무') and '레드 승' in tots[2], tots)
        ok('%s: 승리팀 팀 색 점(●) 표시' % tag,
           page.locator('#mpBody [data-tot] .totw .dot').count() == 2,
           page.locator('#mpBody [data-tot] .totw .dot').count())
        sumtxt = txt(page, '#mpSum').replace('\n', ' ')
        ok('%s: 팀별 승·무·패 자동 계산' % tag,
           '1승 1무 0패' in sumtxt and '0승 0무 2패' in sumtxt, sumtxt[:90])
        ok('%s: 득실은 참고 표기 (득실 +N)' % tag, '(득실 +' in sumtxt and '(득실 -' in sumtxt, sumtxt[:140])
        ok('%s: 순위는 승패(승률) 기준 — 동률이면 공동 순위' % tag,
           '공동 1위' in sumtxt and '#mpSum .pgs.win'.replace('#mpSum ', '')
           and page.locator('#mpSum .pgs.win').count() == 2, sumtxt[:120])
        page.screenshot(path='%s/%s_3_screen3.png' % (OUT, tag))

        # ---- 출전 N / 휴식 M 2줄 알약 (N = 그 팀이 점수를 넣은 쿼터 수) ----
        # 입력: 0경기 1Q·2Q(형광=game0 a), 1경기 1Q(블랙·레드), 2경기 1Q(레드·형광) → 형광 3 · 블랙 3 · 레드 2
        pill = page.locator('#mpBody [data-rest]').first
        name0 = pill.get_attribute('data-rest').split('|')[1]
        n0 = page.get_attribute('#mpBody [data-rest="0|%s"]' % name0, 'data-n')
        m0 = page.get_attribute('#mpBody [data-rest="0|%s"]' % name0, 'data-m')
        ok('%s: 알약 — 출전 N 자동 계산(형광 3쿼터)' % tag, n0 == '3' and m0 == '0', '%s / %s' % (n0, m0))
        two_line = page.inner_text('#mpBody [data-rest="0|%s"]' % name0).split('\n')
        ok('%s: 알약 2줄(위 출전 · 아래 휴식)' % tag,
           len(two_line) >= 2 and '출전' in two_line[0] and '휴식' in two_line[1], two_line)
        teamN = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => {
              const b = t.querySelector('.pgpill'); return b ? [b.dataset.n, b.dataset.m] : null; })""")
        ok('%s: 팀별 N — 형광 3 · 블랙 3 · 레드 2, 처음엔 휴식 0' % tag,
           all(b and b[1] == '0' for b in teamN) and [b[0] for b in teamN] == ['3', '3', '2'], teamN)
        seq = [m0]
        for _ in range(4):
            page.click('#mpBody [data-rest="0|%s"]' % name0)
            page.wait_for_timeout(90)
            seq.append(page.get_attribute('#mpBody [data-rest="0|%s"]' % name0, 'data-m'))
        ok('%s: 휴식 탭 순환 0 → 1 → 2 → 3 → 0 (N 에서 0 으로)' % tag,
           seq[:5] == ['0', '1', '2', '3', '0'], seq)
        played = page.get_attribute('#mpBody [data-rest="0|%s"]' % name0, 'data-n')
        shown = page.evaluate("""(n) => { const b = document.querySelector('#mpBody [data-rest="0|' + n + '"]');
              const t = b.innerText.split('\\n'); return [t[0].replace(/[^0-9]/g,''), t[1].replace(/[^0-9]/g,''), b.dataset.n, b.dataset.m]; }""", name0)
        ok('%s: 출전 + 휴식 = N (항상 일치)' % tag,
           int(shown[0]) + int(shown[1]) == int(shown[2]), shown)
        box = page.locator('#mpBody [data-rest="0|%s"]' % name0).bounding_box()
        page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        page.mouse.down(); page.wait_for_timeout(700); page.mouse.up()
        page.wait_for_timeout(300)
        m_long = page.get_attribute('#mpBody [data-rest="0|%s"]' % name0, 'data-m')
        ok('%s: 알약 길게 누르면 휴식 -1 (0 에서는 N 으로)' % tag, m_long == '3', m_long)
        ok('%s: 알약 · 게스트 배지 포함 명단 표기(18명)' % tag,
           page.locator('#mpBody [data-rest]').count() == 18,
           page.locator('#mpBody [data-rest]').count())

        # ---- 출석 토글해도 이름 크기·위치 불변 (고정 슬롯) ----
        def nmbox():
            return page.evaluate("""() => { const n = document.querySelector('#mpBody .pgrow .pgnm');
                  const r = n.getBoundingClientRect();
                  return [getComputedStyle(n).fontSize, +r.width.toFixed(2), +r.left.toFixed(2), +r.top.toFixed(2)]; }""")
        nb0 = nmbox()
        page.locator('#mpBody .pgrow').first.click(position={'x': 55, 'y': 18}); page.wait_for_timeout(300)
        nb1 = nmbox()
        page.locator('#mpBody .pgrow').first.click(position={'x': 55, 'y': 18}); page.wait_for_timeout(300)
        nb2 = nmbox()
        ok('%s: 출석 → 불참 토글에도 이름 크기·좌우 위치 그대로' % tag,
           nb0 == nb1 == nb2, '%s / %s / %s' % (nb0, nb1, nb2))
        attm = page.get_attribute('#mpBody .pgrow', 'data-att')
        ok('%s: 불참이면 알약이 – 로 계산 제외' % tag,
           attm == 'out' and page.inner_text('#mpBody .pgrow .pgpill').count('–') == 2,
           '%s / %s' % (attm, page.inner_text('#mpBody .pgrow .pgpill').replace('\n', ' ')))
        page.screenshot(path='%s/%s_3c_pill.png' % (OUT, tag))
        page.locator('#mpBody .pgrow').first.click(position={'x': 55, 'y': 18}); page.wait_for_timeout(250)

        # ---- 게스트(첫출전) 배지 — 이름 아래 분리, 이름 폭 미차감 ----
        gb = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrow')].map(r => {
              const k = r.querySelector('.pgnk'); if (!k) return null;
              const n = r.querySelector('.pgnm').getBoundingClientRect();
              const b = k.getBoundingClientRect();
              const rr = r.getBoundingClientRect();
              return [k.textContent.trim(), +(b.top - rr.top).toFixed(1), +rr.height.toFixed(1),
                      +b.right.toFixed(1), +rr.right.toFixed(1)]; }).filter(x => x)""")
        qs = page.eval_on_selector_all('#mpBody tr[data-qrow]', 'els => els.map(e => e.getAttribute("data-qrow"))')
        ok('%s: 쿼터 행 순서 그대로(0,1,2,3)' % tag, qs == ['0', '1', '2', '3'], qs)

        # ---- 합계행·순위카드 가운데 정렬 ----
        al = page.evaluate('''() => {
            const tot = document.querySelector('#mpBody tr.totrow td');
            const card = document.querySelector('#mpBody .pgs');
            const h = card.querySelector('.pgs1'), rec = card.querySelector('.pgs2');
            return { tot: getComputedStyle(tot).textAlign, card: getComputedStyle(card).textAlign,
                     hjust: getComputedStyle(h).justifyContent, rec: getComputedStyle(rec).justifyContent };
          }''')
        ok('%s: 합계행·팀 순위 카드 가운데 정렬' % tag,
           al['tot'] == 'center' and al['card'] == 'center' and al['hjust'] == 'center', al)

        # ---- 매치업(경기) 순서 — ⇄ 좌우 바꾸기 · 드래그 ----
        g0 = page.eval_on_selector_all('#mpBody thead th[data-gcol]', 'els => els.map(e => e.getAttribute("data-gcol"))')
        pair0 = page.evaluate('''() => [...document.querySelectorAll('#mpBody thead th.mh')].map(th =>
            [...th.querySelectorAll('.mpair .tm')].map(t => t.textContent.trim()))''')
        page.click('#mpBody [data-gswap="%s"]' % g0[0])
        page.wait_for_timeout(280)
        pair1 = page.evaluate('''() => [...document.querySelectorAll('#mpBody thead th.mh')].map(th =>
            [...th.querySelectorAll('.mpair .tm')].map(t => t.textContent.trim()))''')
        ok('%s: 매치업 ⇄ 좌우 바꾸기(3경기 모두 반전·꼬리물기 유지)' % tag,
           pair1 == [[b, a] for a, b in pair0]
           and page.locator('#mpBody [data-gmove]').count() == 0, '%s → %s' % (pair0, pair1))
        page.click('#mpBody [data-gswap="%s"]' % g0[0])
        page.wait_for_timeout(260)
        g1 = page.eval_on_selector_all('#mpBody thead th[data-gcol]', 'els => els.map(e => e.getAttribute("data-gcol"))')
        if drag(page, '[data-dragg="%s"]' % g1[2], 'thead th[data-gcol="%s"]' % g1[0], fx=0.28):
            page.wait_for_timeout(220)
        g2 = page.eval_on_selector_all('#mpBody thead th[data-gcol]', 'els => els.map(e => e.getAttribute("data-gcol"))')
        ok('%s: 매치업 순서 드래그 변경' % tag, g2 != g1, '%s → %s' % (g1, g2))

        # ---- 명단 순서 드래그 ----
        before = page.eval_on_selector_all('#mpBody .pgrows[data-rt="1"] .pgrow .pgnm', 'els => els.map(e => e.textContent)')
        if drag(page, '[data-dragp="1|%s"]' % before[0], '.pgrows[data-rt="1"] .pgrow:nth-child(3)'):
            page.wait_for_timeout(220)
        after = page.eval_on_selector_all('#mpBody .pgrows[data-rt="1"] .pgrow .pgnm', 'els => els.map(e => e.textContent)')
        ok('%s: 명단 인원 순서 드래그 변경' % tag, after != before, '%s → %s' % (before[:3], after[:3]))

        # ---- 상단 바 1줄(제목 · ⚙️ 설정 · ⛶ · ✕) ----
        bar = page.evaluate('''() => { const b = document.querySelector('.pgbar'); return {
              h: Math.round(b.getBoundingClientRect().height),
              btns: Array.from(b.querySelectorAll('button')).map(e => e.id),
              ctrls: document.querySelectorAll('.mpctrls').length }; }''')
        ok('%s: 상단 바 1줄 초컴팩트(제목·설정·전체화면·닫기)' % tag,
           bar['h'] <= 56 and bar['btns'] == ['mpSetBtn', 'mpFullBtn', 'mpClose'] and bar['ctrls'] == 0, bar)

        # ---- ⚙️ 설정 패널 ----
        # (초기화가 게임시작 상태까지 지우는지 보기 위해 한 쿼터를 미리 진행중으로)
        page.click('#mpBody [data-qstart="0:3"]')
        page.wait_for_timeout(200)
        ok('%s: 초기화 전 게임시작 → 진행중 표시' % tag,
           page.get_attribute('#mpBody [data-qstart="0:3"]', 'aria-pressed') == 'true')
        page.click('#mpSetBtn')
        page.wait_for_timeout(240)
        ok('%s: ⚙️ 설정 패널 열림·옵션 모음' % tag,
           page.locator('#mpSet').is_visible() and page.locator('#mpSet .row').count() >= 4
           and page.locator('#mpSet [data-mpctl="print"]').count() == 1
           and page.locator('#mpSet [data-mpctl="photo"]').count() == 1
           and page.locator('#mpSet [data-mpctl="reset"]').count() == 1
           and page.locator('#mpSetEdit').count() == 1)
        ok('%s: ⚙️ 설정 테마 3단계(어두운·중간·밝은)' % tag,
           page.eval_on_selector_all('#mpSetTheme [data-mptheme]', 'els => els.map(e => e.dataset.mptheme)')
           == ['dark', 'mid', 'light'],
           page.eval_on_selector_all('#mpSetTheme [data-mptheme]', 'els => els.map(e => e.textContent)'))
        ok('%s: ⚙️ 설정 🧩 매치 프리뷰 초기화(서버 정본 복원) 버튼' % tag,
           page.locator('#mpSetRestore').count() == 1
           and '매치 프리뷰 초기화' in txt(page, '#mpSetRestore')
           and '서버 정본 복원' in txt(page, '#mpSetRestore'), txt(page, '#mpSetRestore'))
        page.screenshot(path='%s/%s_4b_settings.png' % (OUT, tag))

        # 기본 글씨가 ‘보통’인지 먼저 확인(아무 설정도 건드리기 전) — 화면은 꽉 채우고 글씨만 3단계
        def name_fs():
            return page.evaluate("parseFloat(getComputedStyle(document.querySelector('#mpBody .pgnm')).fontSize)")
        big_fs = name_fs()
        ok('%s: 🔎 글씨 크기 기본값 보통' % tag,
           page.get_attribute('[data-mpfont="normal"]', 'aria-pressed') == 'true'
           and page.get_attribute('[data-mpfont="large"]', 'aria-pressed') == 'false', big_fs)
        ok('%s: 📱 화면 꽉 채우기(pg-full) 적용' % tag,
           page.evaluate("document.querySelector('#mpScreen').classList.contains('pg-full')")
           and page.evaluate("document.querySelectorAll('#mpBody .pgfit').length") == 2)

        # ---- 🌓 중간 테마 ----
        page.click('[data-mptheme="mid"]')
        page.wait_for_timeout(220)
        mid = page.evaluate('''() => { const s = document.querySelector('#mpScreen');
              const c = document.querySelector('#mpBody .pgs:not(.win)' ) || document.querySelector('#mpBody .pgs');
              return { cls: s.className, bg: getComputedStyle(s).backgroundColor,
                       card: getComputedStyle(c).backgroundColor, tx: getComputedStyle(s).color }; }''')
        ok('%s: 🌓 중간 테마 전환(차분한 슬레이트 그레이·어두운 톤)' % tag,
           'mid' in mid['cls'].split() and 'light' not in mid['cls'].split()
           and mid['bg'] == 'rgb(40, 48, 61)' and mid['card'] == 'rgb(50, 60, 76)'
           and mid['tx'] == 'rgb(236, 242, 250)'
           and page.get_attribute('[data-mptheme="mid"]', 'aria-pressed') == 'true', mid)
        page.screenshot(path='%s/%s_5a_mid.png' % (OUT, tag))

        page.click('[data-mptheme="light"]')
        page.wait_for_timeout(220)
        lig = page.evaluate('''() => { const s = document.querySelector('#mpScreen');
              const c = document.querySelector('#mpBody .pgs:not(.win)') || document.querySelector('#mpBody .pgs');
              return { bg: getComputedStyle(s).backgroundColor, card: getComputedStyle(c).backgroundColor,
                       tx: getComputedStyle(s).color }; }''')
        ok('%s: 🌓 밝은 테마 — 따뜻한 웜 오프화이트(순백 아님)' % tag,
           page.evaluate("document.querySelector('#mpScreen').classList.contains('light')")
           and lig['bg'] == 'rgb(231, 227, 218)' and lig['card'] == 'rgb(243, 240, 232)'
           and page.get_attribute('[data-mptheme="light"]', 'aria-pressed') == 'true', lig)
        page.screenshot(path='%s/%s_5_light.png' % (OUT, tag))
        page.click('[data-mptheme="dark"]')
        page.wait_for_timeout(160)
        ok('%s: 🌓 어두운 테마 복귀' % tag,
           not page.evaluate("document.querySelector('#mpScreen').classList.contains('light')")
           and not page.evaluate("document.querySelector('#mpScreen').classList.contains('mid')")
           and page.get_attribute('[data-mptheme="dark"]', 'aria-pressed') == 'true')

        # ---- 🔎 글씨 크기 — 보통 / 작게 / 크게 (박스는 그대로, 글씨만) ----
        box0 = page.evaluate("document.querySelector('#mpBody .pgrow').getBoundingClientRect().height")
        base_fs = name_fs()
        ok('%s: 🔎 글씨 크기 보통 = 기본' % tag, abs(base_fs - big_fs) < 0.6, '%s → %s' % (big_fs, base_fs))
        page.click('[data-mpfont="small"]')
        page.wait_for_timeout(260)
        small_fs = name_fs()
        ok('%s: 🔎 글씨 크기 작게' % tag, small_fs < base_fs, '%s → %s' % (base_fs, small_fs))
        page.click('[data-mpfont="large"]')
        page.wait_for_timeout(260)
        restore_fs = name_fs()
        ok('%s: 🔎 글씨 크게 — 잘리지 않는 최대' % tag, restore_fs > base_fs
           and page.get_attribute('[data-mpfont="large"]', 'aria-pressed') == 'true', restore_fs)
        ok('%s: 글씨를 키워도 명단 행 높이는 화면 그대로' % tag,
           abs(page.evaluate("document.querySelector('#mpBody .pgrow').getBoundingClientRect().height") - box0) <= 1.5,
           box0)
        page.click('[data-mpfont="normal"]')
        page.wait_for_timeout(200)
        ok('%s: 🔆 화면꺼짐 방지 토글(진입 시 자동 ON)' % tag,
           page.get_attribute('#mpSetWake', 'aria-pressed') == 'true' and 'ON' in txt(page, '#mpSetWake')
           and '화면꺼짐 방지' in txt(page, '#mpSetWake'))
        page.click('#mpSetWake')
        page.wait_for_timeout(200)
        ok('%s: 🔆 화면꺼짐 방지 OFF 전환' % tag,
           page.get_attribute('#mpSetWake', 'aria-pressed') == 'false')
        page.click('#mpSetWake')
        page.wait_for_timeout(200)
        page.click('#mpSet .x2')
        page.wait_for_timeout(200)
        ok('%s: ⚙️ 설정 패널 닫힘' % tag, page.locator('#mpSet').is_hidden())
        page.click('#mpFullBtn')
        page.wait_for_timeout(320)
        # 진입 시 자동 전체화면을 시도하므로, 버튼은 '켜짐/꺼짐'을 실제 상태대로 토글합니다
        fs0 = page.get_attribute('#mpFullBtn', 'aria-pressed')
        page.click('#mpFullBtn')
        page.wait_for_timeout(280)
        fs1 = page.get_attribute('#mpFullBtn', 'aria-pressed')
        ok('%s: ⛶ 전체화면 버튼 토글(요청 또는 오버레이 폴백)' % tag,
           fs0 != fs1 and fs1 in ('true', 'false')
           and page.get_attribute('#mpFullBtn', 'aria-label') in ('전체화면', '전체화면 종료'), (fs0, fs1))
        page.click('#mpFullBtn')
        page.wait_for_timeout(280)
        ok('%s: ⛶ 전체화면 되돌리기' % tag,
           page.get_attribute('#mpFullBtn', 'aria-pressed') == fs0)

        # ---- 사진 저장(PNG) — 다중 선택 팝업(가로·세로 × 어두운·중간 + 잉크절약) ----
        page.click('#mpSetBtn')
        page.wait_for_timeout(200)
        dls = []
        page.on('download', lambda d: dls.append(d))
        page.click('#mpSet [data-mpctl="photo"]')
        page.wait_for_timeout(260)
        ok('%s: 📸 사진 저장 — 선택 팝업(5종 체크박스)' % tag,
           page.locator('#mpPhotoPick').is_visible()
           and page.locator('#mpPhotoPick [data-phpick]').count() == 5,
           page.locator('#mpPhotoPick [data-phpick]').count())
        page.screenshot(path='%s/%s_photo_pick.png' % (OUT, tag))
        page.check('#mpPhotoPick [data-phpick="ink"]')
        page.wait_for_timeout(120)
        ok('%s: 📸 선택 개수 표시(5장)' % tag, '5장' in page.inner_text('#mpPhotoGo'), page.inner_text('#mpPhotoGo'))
        page.click('#mpPhotoGo')
        # 0.8초 간격으로 5장을 그립니다 — 기기 부하에 따라 늦어질 수 있어 5장이 다 올 때까지 기다립니다
        for _ in range(60):
            page.wait_for_timeout(200)
            if len(dls) >= 5:
                break
        page.wait_for_timeout(400)
        names = [d.suggested_filename for d in dls]
        ok('%s: 📸 사진 저장 5장 다운로드(가로·세로 × 2테마 + 잉크절약)' % tag, len(dls) == 5, names)
        if len(dls) == 5:
            files = []
            for d in dls:
                path = '%s/%s_photo5_%s' % (OUT, tag, d.suggested_filename)
                d.save_as(path)
                files.append((d.suggested_filename, path))
            ok('%s: 📸 파일명 — 가로/세로 · 어두운/중간 · 잉크절약' % tag,
               all(n.startswith('스텝백_3파전_경기기록_') and n.endswith('.png') for n in names)
               and all(any(k in n for k in ('가로_어두운', '가로_중간', '세로_어두운', '세로_중간'))
                       for n in names if '잉크절약' not in n)
               and any('잉크절약' in n for n in names), names)
            ok('%s: 📸 5장 모두 유효한 PNG' % tag,
               all(os.path.getsize(f[1]) > 8000
                   and io.open(f[1], 'rb').read(8) == b'\x89PNG\r\n\x1a\n' for f in files),
               [os.path.getsize(f[1]) for f in files])
            try:
                from PIL import Image
                by = {n: p for n, p in files}
                def pick(key):
                    for n, p in files:
                        if key in n:
                            return p
                    return None
                land = Image.open(pick('가로_어두운')).convert('RGB')
                port = Image.open(pick('세로_어두운')).convert('RGB')
                mid = Image.open(pick('가로_중간')).convert('RGB')
                ink = Image.open(pick('잉크절약')).convert('RGB')
                ok('%s: 📸 가로 PNG 가 세로보다 넓다' % tag, land.width > port.width, (land.size, port.size))
                ok('%s: 📸 잉크절약 — 흰 배경·검정 글씨' % tag,
                   ink.getpixel((5, 5)) == (255, 255, 255)
                   and sum(1 for px in ink.getdata() if max(px) <= 40) > 2000,
                   ink.getpixel((5, 5)))
                ok('%s: 📸 테마 배경 반영(어두운/중간 다름)' % tag,
                   land.getpixel((5, 5)) != mid.getpixel((5, 5)), (land.getpixel((5, 5)), mid.getpixel((5, 5))))
            except Exception as ex:
                ok('%s: 📸 PNG 색상 검사' % tag, False, str(ex)[:100])
        page.wait_for_timeout(200)

        # ---- A4 인쇄 ----
        try:
            page.click('#mpSet [data-mpctl="print"]', timeout=4000)
        except Exception:
            pass
        page.wait_for_timeout(250)
        ptxt = txt(page, '#mpPrint')
        ok('%s: 🖨️ A4 인쇄 레이어 생성(고대비 흑백 기록지)' % tag,
           '경기 기록지' in ptxt and '합계' in ptxt and '명단' in ptxt,
           ptxt[:60].replace('\n', ' '))
        page.evaluate("document.body.classList.add('mp-printing')")
        page.emulate_media(media='print')
        page.wait_for_timeout(200)
        shown = page.evaluate("getComputedStyle(document.querySelector('#mpPrint')).display !== 'none'")
        ok('%s: 🖨️ 인쇄 미디어에서 기록지만 표시' % tag, shown,
           page.evaluate("getComputedStyle(document.querySelector('.wrap')).display"))
        prc = page.evaluate('''() => {
            const pp = document.querySelector('#mpPrint .pp');
            const th = document.querySelector('#mpPrint th');
            const td = document.querySelector('#mpPrint td');
            return { body: getComputedStyle(document.body).backgroundColor,
                     bg: getComputedStyle(pp).backgroundColor, tx: getComputedStyle(pp).color,
                     thbg: getComputedStyle(th).backgroundColor, thtx: getComputedStyle(th).color,
                     tdb: getComputedStyle(td).borderTopColor, tdtx: getComputedStyle(td).color };
          }''')
        ok('%s: 🖨️ 인쇄 — 배경 순백·글씨·테두리 검정(어두운 테마에서도)' % tag,
           prc['body'] == 'rgb(255, 255, 255)' and prc['bg'] == 'rgb(255, 255, 255)'
           and prc['tx'] == 'rgb(0, 0, 0)' and prc['thbg'] == 'rgb(255, 255, 255)'
           and prc['thtx'] == 'rgb(0, 0, 0)' and prc['tdb'] == 'rgb(0, 0, 0)'
           and prc['tdtx'] == 'rgb(0, 0, 0)', prc)
        page.screenshot(path='%s/%s_6_print.png' % (OUT, tag), full_page=True)
        page.emulate_media(media='screen')
        page.evaluate("document.body.classList.remove('mp-printing')")

        # 중간 테마에서도 인쇄는 순백 배경·검정 글씨
        page.click('[data-mptheme="mid"]')
        page.wait_for_timeout(200)
        try:
            page.click('#mpSet [data-mpctl="print"]', timeout=4000)
        except Exception:
            pass
        page.wait_for_timeout(220)
        page.evaluate("document.body.classList.add('mp-printing')")
        page.emulate_media(media='print')
        page.wait_for_timeout(200)
        prm = page.evaluate('''() => {
            const pp = document.querySelector('#mpPrint .pp');
            const th = document.querySelector('#mpPrint th');
            return { body: getComputedStyle(document.body).backgroundColor,
                     bg: getComputedStyle(pp).backgroundColor, tx: getComputedStyle(pp).color,
                     thbg: getComputedStyle(th).backgroundColor,
                     tdb: getComputedStyle(document.querySelector('#mpPrint td')).borderTopColor };
          }''')
        ok('%s: 🖨️ 중간 테마에서도 인쇄 — 순백·검정' % tag,
           prm['body'] == 'rgb(255, 255, 255)' and prm['bg'] == 'rgb(255, 255, 255)'
           and prm['tx'] == 'rgb(0, 0, 0)' and prm['thbg'] == 'rgb(255, 255, 255)'
           and prm['tdb'] == 'rgb(0, 0, 0)', prm)
        page.emulate_media(media='screen')
        page.evaluate("document.body.classList.remove('mp-printing')")
        page.click('[data-mptheme="dark"]')
        page.wait_for_timeout(180)

        # ---- 초기화 확인 팝업 ----
        page.screenshot(path='%s/%s_7_before_reset.png' % (OUT, tag))
        page.click('#mpSet [data-mpctl="reset"]')
        page.wait_for_timeout(180)
        ok('%s: 🔄 전체 초기화 확인 팝업 문구' % tag,
           page.locator('#mpConfirm').is_visible()
           and txt(page, '#mpCfMsg').strip() == '초기화 시 기록이 삭제됩니다. 계속 진행하시겠어요?',
           txt(page, '#mpCfMsg'))
        page.screenshot(path='%s/%s_8_reset_confirm.png' % (OUT, tag))
        page.click('#mpCfNo')
        page.wait_for_timeout(120)
        ok('%s: 초기화 취소 시 기록 유지' % tag, page.input_value('#mpBody [data-sc="0:0:a"]') != '')
        page.click('#mpSet [data-mpctl="reset"]')
        page.wait_for_timeout(140)
        page.click('#mpCfOk')
        page.wait_for_timeout(220)
        empt = page.eval_on_selector_all('#mpBody [data-sc]', 'els => els.filter(e => e.value !== "").length')
        ok('%s: 초기화 확인 → 점수·기록 삭제' % tag, empt == 0 and '—' in txt(page, '#mpBody'), empt)
        ok('%s: 전체 초기화 → 게임시작 상태도 함께 초기화' % tag,
           page.locator('#mpBody [data-qstart]').count() == 12
           and page.eval_on_selector_all('#mpBody [data-qstart]',
             'els => els.every(e => e.getAttribute("aria-pressed") === "false" && e.textContent.trim() === "게임시작")')
           and not page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('stepback-mpgame-v1') || '{}');
                 const p = (o.previews || []).filter(x => x.date === '2026-11-22')[0];
                 return !!(p && p.started && Object.keys(p.started).length); }"""))

        # ---- 매치 프리뷰 수정하기(설정 패널) ----
        if page.locator('#mpSet').is_hidden():
            page.click('#mpSetBtn')
            page.wait_for_timeout(200)
        page.click('#mpSetEdit')
        page.wait_for_timeout(260)
        ok('%s: 진행 화면 → ✏️ 매치 프리뷰 수정하기' % tag,
           page.locator('#mpModal').is_visible() and '수정' in txt(page, '#mpTitle'))
        page.screenshot(path='%s/%s_9_edit_from_screen.png' % (OUT, tag))

        # ---- 2파전 (5~8명 · 1~3Q/1~4Q) ----
        page.click('#mpType [data-mptype="2"]')
        page.wait_for_timeout(200)
        ok('%s: 2파전 규칙 문구(5~8명·블랙·레드)' % tag,
           '5~8명' in txt(page, '#mpRule') and '블랙' in txt(page, '#mpRule'), txt(page, '#mpRule'))
        page.click('#mpQtr [data-mpq="3"]')
        page.wait_for_timeout(120)
        red = POOL[0:7]
        black = POOL[7:14]
        page.locator('#mpTeams > .mpteam').nth(0).click()
        for n in black:
            page.click('#mpPool [data-mppick="%s"]' % n)
        page.locator('#mpTeams > .mpteam').nth(1).click()
        for n in red:
            page.click('#mpPool [data-mppick="%s"]' % n)
        page.wait_for_timeout(100)
        ok('%s: 2파전 팀당 7명 구성' % tag,
           page.eval_on_selector_all('#mpTeams .cnt', 'els => els.map(e => e.textContent)') == ['7/8명', '7/8명'])
        # 확정 회차(11/22)는 카드가 숨겨지므로 카드·진행 확인은 결과 없는 날짜(12/13)로 등록합니다
        page.fill('#mpDate', '2026-12-13')
        page.click('#mpSave')
        page.wait_for_timeout(360)
        page.click('#mpClose')
        page.wait_for_timeout(260)
        ok('%s: 2파전 등록 → 카드 갱신' % tag, '2파전' in txt(page, '#mpCard') and '명' in txt(page, '#mpCard'),
           txt(page, '#mpCard')[:60].replace('\n', ' '))
        page.click('[data-mpgo]')
        page.wait_for_timeout(320)
        ok('%s: 2파전 진행 화면 입력 칸 18개(3경기×3쿼터×2)' % tag,
           page.locator('#mpBody [data-sc]').count() == 18, page.locator('#mpBody [data-sc]').count())
        # 경기(열)별로 쿼터를 따라 읽으면 1·2 → 3·4 → 5·6 → 7·1 순환
        rests = page.eval_on_selector_all('#mpBody [data-cell]',
            '''els => els.map(e => [e.getAttribute('data-cell'), e.querySelector('.restl').textContent.replace(/\\s+/g, ' ').trim()])''')
        rmap = dict(rests)
        ok('%s: 2파전 쉬는 순번 자동 표기(1·2 → 3·4 → 5·6 → 7·1)' % tag,
           all(x.replace(' ', '') in rmap[k].replace(' ', '') for x, k in [('1·2','0:0'),('3·4','0:1'),('5·6','0:2'),('7·1','1:0')]),
           [rmap[k] for k in ['0:0', '0:1', '0:2', '1:0', '1:1']])
        pills2 = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgpill')].map(b => [b.dataset.n, b.dataset.m])""")
        ok('%s: 2파전 — 알약 14개, 점수 전에는 출전 0 / 휴식 0' % tag,
           len(pills2) == 14 and all(n == '0' and m == '0' for n, m in pills2), pills2[:4])
        ok('%s: 2파전 — 쿼터별 게임시작 버튼 9개(3경기×3쿼터)' % tag,
           page.locator('#mpBody [data-qstart]').count() == 9, page.locator('#mpBody [data-qstart]').count())
        page.click('#mpBody [data-qstart="0:2"]')
        page.wait_for_timeout(240)
        pills2b = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t =>
              [...t.querySelectorAll('.pgpill')].map(b => [b.dataset.n, b.dataset.m]))""")
        ok('%s: 2파전 — 점수 없이 게임시작해도 양 팀 출전 N 1 (쉬는 순번대로 휴식 자동)' % tag,
           all(all(n == '1' for n, _ in T) for T in pills2b[:2])
           and all(sum(1 for _, m in T if m == '1') == 2 for T in pills2b[:2]), pills2b[:1])
        page.click('#mpBody [data-qstart="0:2"]')
        page.wait_for_timeout(240)
        ok('%s: 2파전 — 게임시작 취소하면 출전 0 복귀' % tag,
           page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t =>
              [...t.querySelectorAll('.pgpill')].every(b => b.dataset.n === '0'))"""))
        for k in ['0:0:a', '0:0:b', '0:1:a', '0:1:b', '0:2:a', '0:2:b']:
            page.fill('#mpBody [data-sc="%s"]' % k, '10')
        page.wait_for_timeout(300)
        pills2 = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')].map(t =>
              [...t.querySelectorAll('.pgpill')].map(b => [b.dataset.n, b.dataset.m]))""")
        ok('%s: 2파전 — 점수 넣으면 N 자동 · 쉬는 순번대로 휴식 자동(7명 중 6명 휴식 1)' % tag,
           all(all(n == '3' for n, _ in T) for T in pills2[:2])
           and all(sum(1 for _, m in T if m == '1') == 6 for T in pills2[:2])
           and all(int(n) - int(m) >= 0 for T in pills2[:2] for n, m in T), pills2[:2])
        ok('%s: 2파전 하이라이트 메모 없음' % tag, '하이라이트' not in txt(page, '#mpBody'))
        ok('%s: 2파전 휴식 순서 정하기 제공' % tag, page.locator('#mpBody [data-prd]').count() == 2)
        page.screenshot(path='%s/%s_10_screen2.png' % (OUT, tag))

        # 1~4Q 로 바꾸면 칸 수 증가
        page.click('#mpSetBtn')
        page.wait_for_timeout(220)
        page.click('#mpSetEdit')
        page.wait_for_timeout(260)
        page.click('#mpQtr [data-mpq="4"]')
        page.wait_for_timeout(140)
        page.click('#mpSave')
        page.wait_for_timeout(360)
        ok('%s: 2파전 1~4Q 전환 → 24칸' % tag, page.locator('#mpBody [data-sc]').count() == 24,
           page.locator('#mpBody [data-sc]').count())
        page.click('#mpClose')
        page.wait_for_timeout(240)

        # ---- 짝꿍 승률 계산기 → 매치 프리뷰 등록 ----
        page.click('#pairBtn')
        page.wait_for_timeout(300)
        picks = NAMES[0:5]
        for n in picks:
            page.click('#pChips [data-pick2="%s"]' % n)
        page.wait_for_timeout(200)
        ok('%s: 짝꿍 결과에 📝 매치 프리뷰 등록 버튼' % tag,
           page.locator('#pResult [data-mpfrompair]').count() == 1)
        page.click('#pResult [data-mpfrompair]')
        page.wait_for_timeout(320)
        ok('%s: 짝꿍 선택 인원이 프리뷰 팀에 들어감' % tag,
           page.locator('#mpModal').is_visible()
           and page.locator('#mpTeams .mpteam').nth(0).inner_text().count('\n') >= 5
           and all(n in page.locator('#mpTeams .mpteam').nth(0).inner_text() for n in picks),
           page.locator('#mpTeams .mpteam').nth(0).inner_text().replace('\n', ' ')[:80])
        page.screenshot(path='%s/%s_11_from_pair.png' % (OUT, tag))
        page.click('#mpModal .x')
        page.wait_for_timeout(200)
        page.click('#pairModal .x')
        page.wait_for_timeout(200)

        # ---- 팀 구성 추천 → 매치 프리뷰 등록 ----
        page.click('#teamBtn')
        page.wait_for_timeout(420)
        ok('%s: 팀 구성 결과에 📝 매치 프리뷰 등록 버튼' % tag,
           page.locator('#tResult [data-mpfromteam]').count() == 1)
        page.click('#tResult [data-mpfromteam]')
        page.wait_for_timeout(420)
        ok('%s: 팀 구성 → 매치 프리뷰 카드 즉시 등록' % tag,
           page.locator('#mpCard').count() == 1 and '3파전' in txt(page, '#mpCard'),
           txt(page, '#mpCard')[:50].replace('\n', ' '))
        ok('%s: 등록 카드가 경기 결과 최상단' % tag, page.evaluate("""() => {
              const c = document.querySelector('#mpCard').getBoundingClientRect();
              const r = document.querySelector('#resultCard').getBoundingClientRect();
              return c.top < r.top;
            }"""))
        page.screenshot(path='%s/%s_12_from_team.png' % (OUT, tag))

        # 가로 넘침 없음
        ok('%s: 가로 넘침 없음' % tag, page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),
           page.evaluate('document.documentElement.scrollWidth + "/" + innerWidth'))
        ok('%s: JS 오류 0건' % tag, not errs, ' / '.join(errs[:3]))
        ctx.close()

    # ---- 가로모드(844×390) — 좌: 점수표+순위 / 우: 명단, 스크롤 없이 한 화면 ----
    ctx = browser.new_context(viewport={'width': 844, 'height': 390}, device_scale_factor=2)
    page = ctx.new_page()
    lerrs = []
    page.on('pageerror', lambda e: lerrs.append(str(e)))
    page.on('console', lambda m: lerrs.append('console: ' + m.text) if m.type == 'error' else None)
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(300)
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(1000)
    page.click('#teamBtn')
    page.wait_for_timeout(700)
    page.click('#tResult [data-mpfromteam]')
    page.wait_for_timeout(500)
    page.click('[data-mpgo]')
    page.wait_for_timeout(450)
    geo = page.evaluate('''() => {
          const b = document.querySelector('.pgbody');
          const cols = document.querySelectorAll('.pgcol');
          const L = cols[0].getBoundingClientRect();
          const R = cols[1].getBoundingClientRect();
          const S = document.querySelector('#mpScreen');
          const bar = document.querySelector('.pgbar').getBoundingClientRect();
          return {display: getComputedStyle(b).display, leftRight: L.right, rightLeft: R.left,
                  sameTop: Math.abs(L.top - R.top) < 2, screenScroll: S.scrollHeight,
                  bodyScroll: b.scrollHeight, vh: innerHeight, rightBottom: R.bottom,
                  lw: L.width, rw: R.width,
                  cols: getComputedStyle(document.querySelector('.pgrshead')).gridTemplateColumns.split(' ').length,
                  barH: Math.round(bar.height)};
        }''')
    ok('l: 가로모드 좌우 분할(왼 점수표·순위 / 오른 명단)', geo['display'] == 'grid'
       and geo['sameTop'] and geo['leftRight'] <= geo['rightLeft'] + 1, geo)
    ok('l: 가로모드 명단 3열(3파전) + 번 열', geo['cols'] == 4, geo['cols'])
    share = geo['lw'] / (geo['lw'] + geo['rw'])
    # 리버스 최신 레이아웃과 동일 — 3파전은 좌우 1:1, 2파전은 점수표 열이 많아 1.3:1
    ok('l: 좌 점수표 : 우 명단 = 1:1(3파전)', 0.485 <= share <= 0.515,
       '%.1f%% : %.1f%% (%.1f / %.1f px)' % (share * 100, (1 - share) * 100, geo['lw'], geo['rw']))
    clipped = page.evaluate('''() => [...document.querySelectorAll('#mpBody .pgrows')].map(t => {
          const box = t.getBoundingClientRect();
          const last = t.querySelector('.pgrow .pgpill');
          return last ? Math.round(last.getBoundingClientRect().right - box.right) : 0; });''')
    ok('l: 오른쪽 명단 3열 잘림 없이 수납', all(c <= 0 for c in clipped) and page.evaluate(
        "[...document.querySelectorAll('#mpBody .pgrow .pgnm')].every(e => e.scrollWidth <= e.clientWidth + 1)"), clipped)
    ok('l: 스크롤 없이 한 화면(100dvh) 수납', geo['screenScroll'] <= geo['vh'] + 1
       and geo['rightBottom'] <= geo['vh'] + 1 and geo['barH'] <= 46,
       'scroll=%s vh=%s rightBottom=%s bar=%s' % (geo['screenScroll'], geo['vh'], geo['rightBottom'], geo['barH']))
    rest_visible = page.locator('#mpBody [data-rest]').count()
    ok('l: 가로모드에서도 점수표·명단 모두 보임', page.locator('#mpBody .pgtbl').is_visible()
       and page.locator('#mpBody .pgth').first.is_visible() and rest_visible >= 15, rest_visible)
    page.screenshot(path='%s/l_landscape.png' % OUT)
    page.click('#mpSetBtn')
    page.wait_for_timeout(260)
    ok('l: 가로모드 ⚙️ 설정 패널', page.locator('#mpSet').is_visible())
    page.screenshot(path='%s/l_landscape_settings.png' % OUT)
    page.click('#mpSet .x2')
    page.wait_for_timeout(180)
    ok('l: JS 오류 0건', not lerrs, ' / '.join(lerrs[:3]))
    ctx.close()

    # ---- 정본(data.json) 매치 프리뷰 연동 — 임시 빌드로 확인 ----
    tmp = os.path.join(OUT, '_canon')
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(os.path.join(tmp, 'src'))
    shutil.copy(os.path.join(SITE, 'src', 'template.html'), os.path.join(tmp, 'src', 'template.html'))
    shutil.copy(os.path.join(SITE, 'src', 'build_site.py'), os.path.join(tmp, 'src', 'build_site.py'))
    shutil.copy(os.path.join(SITE, '.entry-code'), os.path.join(tmp, '.entry-code'))
    cdata = json.loads(json.dumps(DATA))
    cnames = POOL[:18]
    cdata['upcomingPreviews'] = [{
        'date': '2026-12-06', 'type': '3파전',
        'teams': [{'team': '레드', 'rate': 48.0, 'players': cnames[0:6]},
                  {'team': '블랙', 'rate': 50.0, 'players': cnames[6:12]},
                  {'team': '형광', 'rate': 52.0, 'players': cnames[12:17] + ['안재윤']}],
        'expected': {'team': '형광', 'rate': 52.0}, 'written': '2026-11-27', 'note': '',
        'fakes': {'안재윤': 50.0}}]
    # 경기 결과가 이미 확정된 주차(2026-11-29)에도 정본 프리뷰를 넣어 우선순위를 검증
    cnames2 = POOL[20:38]
    cdata['weeks'][-1]['preview'] = {
        'type': '3파전',
        'teams': [{'team': '블랙', 'rate': 41.0, 'players': cnames2[0:6]},
                  {'team': '레드', 'rate': 46.5, 'players': cnames2[6:12]},
                  {'team': '형광', 'rate': 55.0, 'players': cnames2[12:18]}],
        'expected': {'team': '형광', 'rate': 55.0}, 'written': '2026-11-29', 'note': ''}
    io.open(os.path.join(tmp, 'src', 'data.json'), 'w', encoding='utf-8').write(json.dumps(cdata, ensure_ascii=False))
    r = subprocess.run([sys.executable, 'src/build_site.py', '--code', CODE], cwd=tmp, capture_output=True, text=True)
    ok('canon: 정본 프리뷰 포함 임시 빌드', r.returncode == 0, (r.stdout or r.stderr)[-120:])
    if r.returncode == 0:
        class Quiet2(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        h2 = functools.partial(Quiet2, directory=tmp)
        srv2 = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h2)
        threading.Thread(target=srv2.serve_forever, daemon=True).start()
        U2 = 'http://127.0.0.1:%d/' % srv2.server_address[1]
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page = ctx.new_page()
        cerrs = []
        page.on('pageerror', lambda e: cerrs.append(str(e)))
        page.goto(U2, wait_until='load')
        page.evaluate("localStorage.clear()")
        page.reload(wait_until='load')
        page.wait_for_timeout(320)
        if page.locator('#code').is_visible():
            page.fill('#code', CODE)
            page.click('#go')
        page.wait_for_timeout(1000)
        ok('canon: 메인 정본 프리뷰 카드에 🏀·✏️ 버튼', page.locator('#previewSlot .mpbtns button').count() == 2
           and '경기 진행하기' in page.inner_text('#previewSlot .mpbtns')
           and '수정하기' in page.inner_text('#previewSlot .mpbtns'),
           page.inner_text('#previewSlot .mpbtns').replace('\n', ' '))
        page.screenshot(path='%s/c_1_canoncard.png' % OUT)
        page.click('#mpHeroBtn')
        page.wait_for_timeout(320)
        cnt = page.eval_on_selector_all('#mpTeams .cnt', 'els => els.map(e => e.textContent)')
        ok('canon: 📝 모달이 빈 0명 대신 정본 팀·인원으로 시작', cnt == ['6/6명', '6/6명', '6/6명'],
           '%s | %s' % (cnt, txt(page, '#mpMsg')[:50]))
        page.screenshot(path='%s/c_2_canonmodal.png' % OUT)
        page.click('#mpModal .x')
        page.wait_for_timeout(200)
        page.click('#previewSlot [data-mpcanon="start:2026-12-06"]')
        page.wait_for_timeout(420)
        ok('canon: 정본 카드 🏀 → 경기 진행 화면', page.locator('#mpScreen').is_visible()
           and page.locator('#mpBody [data-sc]').count() == 24
           and page.locator('#mpBody [data-rest]').count() == 18,
           page.locator('#mpBody [data-sc]').count())
        cb = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrow')].map(r => {
              const k = r.querySelector('.pgnk'); return [r.querySelector('.pgnm').textContent, k ? k.textContent.trim() : ''];
            })""")
        first_badges = [n for n, t in cb if t == '게스트(첫출전)']
        ok('canon: 다음 경기 첫 출전 게스트 1명이 게스트(첫출전) 배지', len(first_badges) == 1
           and all(t in ('', '게스트', '게스트(첫출전)') for _, t in cb), cb)
        ok('canon: 정본 명단 알약 N 자동(점수 전 0)', page.locator('#mpBody .pgpill[data-n="0"]').count() == 18)
        # 5명 팀 — 알약은 `출전 N` 1줄만, 누르면 휴식이 늘지 않음
        page.evaluate("""() => { const p = MP.preview;
              p.teams[0].players = p.teams[0].players.slice(0, 5);
              p.order[0] = p.order[0].slice(0, 5); mpNormalize(p); mpRender(); mpApplyFit(); }""")
        page.wait_for_timeout(500)
        one = page.evaluate("""() => { const b = document.querySelector('#mpBody .pgrows .pgpill');
              return [b.className, b.innerText.replace(/\\n/g, ' '), b.dataset.n, b.dataset.m]; }""")
        ok('canon: 5명 이하 팀 — 알약이 `출전 N` 1줄만(휴식 줄 없음)',
           'one' in one[0] and '출전' in one[1] and '휴식' not in one[1], one)
        page.locator('#mpBody .pgrows .pgpill').first.click()
        page.wait_for_timeout(250)
        one2 = page.evaluate("""() => { const b = document.querySelector('#mpBody .pgrows .pgpill');
              return [b.dataset.n, b.dataset.m, b.innerText.replace(/\\n/g, ' ')]; }""")
        ok('canon: 5명 이하 팀 — 알약을 눌러도 휴식이 늘지 않음', one2[1] == '0' and '휴식' not in one2[2], one2)
        page.screenshot(path='%s/c_3b_one_line.png' % OUT)
        page.screenshot(path='%s/c_3_canonscreen.png' % OUT)
        page.click('#mpClose')
        page.wait_for_timeout(250)
        ok('canon: 진행 후 메인 카드도 등록 상태', page.locator('#mpCard').count() == 1
           and page.locator('#mpCard [data-mpgo]').count() == 1)

        # ---- 확정된 주차 — 기기 등록분보다 서버 정본 프리뷰 우선 ----
        page.evaluate("""() => {
          const c = { date: '2026-11-29', type: '3파전', pv: DATA.weeks[DATA.weeks.length - 1].preview };
          const p = mpFromCanonical(c);
          const a = p.teams[0].players, b = p.teams[1].players;
          p.teams[0].players = b; p.teams[1].players = a;   /* 기기에 다른 구성이 임시 저장된 상황 */
          localStorage.setItem('stepback-mpgame-v1', JSON.stringify({
            previews: [p], activeDate: '2026-11-29', theme: 'dark', font: 'large' }));
        }""")
        page.reload(wait_until='load')
        page.wait_for_timeout(320)
        if page.locator('#code').is_visible():
            page.fill('#code', CODE)
            page.click('#go')
        page.wait_for_timeout(1000)
        can22 = page.evaluate("""() => DATA.weeks[DATA.weeks.length - 1].preview.teams
              .map(t => t.team + ':' + t.players.join(','))""")
        cur22 = page.evaluate("""() => (MP.preview ? MP.preview.teams
              .map(t => t.name + ':' + t.players.map(x => x.name).join(',')) : null)""")
        ok('canon: 확정 주차(2026-11-29) 경기 진행 초기값 = 서버 정본', cur22 == can22,
           '%s / %s' % (str(cur22)[:60], str(can22)[:60]))
        saved22 = page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('stepback-mpgame-v1') || '{}');
              const p = (o.previews || []).filter(x => x.date === '2026-11-29')[0];
              return p ? p.teams.map(t => t.name + ':' + t.players.map(x => x.name).join(',')) : null; }""")
        ok('canon: 기기에 남은 그 날짜 프리뷰도 정본으로 정리', saved22 == can22, str(saved22)[:60])
        hidden_badge = page.locator('.mpwbtn').count()
        page.click('#mpHeroBtn')
        page.wait_for_timeout(320)
        row22 = page.evaluate("""() => { const r = document.querySelector('#mpHistList .mphrow[data-hdate="2026-11-29"]');
              if (!r) return null;
              return { tag: ((r.querySelector('.tag.site') || {}).textContent || '').trim(),
                       loc: !!r.querySelector('.tag.loc'),
                       btn: r.querySelectorAll('.acts button').length,
                       txt: r.innerText.replace(/\\s+/g, ' ').trim().slice(0, 80) }; }""")
        ok('canon: 이력 모달 — 확정 주차는 정본 프리뷰(내 기록 아님)',
           bool(row22) and row22['tag'] == '정본' and not row22['loc'] and row22['btn'] == 0, row22)
        page.screenshot(path='%s/c_4_hist_canon.png' % OUT)
        page.click('#mpModal .x')
        page.wait_for_timeout(200)
        ok('canon: 주간 결과 🔮 배지 표시', hidden_badge >= 1, hidden_badge)
        page.click('.mpwbtn')
        page.wait_for_timeout(320)
        opened = page.evaluate("""() => { const r = document.querySelector('#mpHistList .mphrow[open]');
              return r ? { d: r.dataset.hdate, site: !!r.querySelector('.tag.site') } : null; }""")
        ok('canon: 🔮 배지가 연 행 = 2026-11-29 정본', bool(opened) and opened['d'] == '2026-11-29'
           and opened['site'], opened)
        page.screenshot(path='%s/c_5_weekbadge.png' % OUT)
        page.click('#mpModal .x')
        page.wait_for_timeout(200)

        # ---- 🧩 매치 프리뷰 초기화 (서버 정본 복원) ----
        page.evaluate("""() => {
          const c = mpFindCanonical('2026-12-06');
          const p = mpFromCanonical(c);
          const a = p.teams[0].players, b = p.teams[1].players;
          p.teams[0].players = b; p.teams[1].players = a;
          localStorage.setItem('stepback-mpgame-v1', JSON.stringify({
            previews: [p], activeDate: '2026-12-06', theme: 'dark', font: 'large' }));
        }""")
        page.reload(wait_until='load')
        page.wait_for_timeout(320)
        if page.locator('#code').is_visible():
            page.fill('#code', CODE)
            page.click('#go')
        page.wait_for_timeout(1000)
        page.click('#mpCard [data-mpgo]')
        page.wait_for_timeout(420)
        page.click('#mpSetBtn')
        page.wait_for_timeout(240)
        page.click('#mpSetRestore')
        page.wait_for_timeout(220)
        ok('restore: 확인 팝업 문구', page.locator('#mpConfirm').is_visible()
           and txt(page, '#mpCfMsg').strip() == '기기에 임시 저장된 매치 프리뷰를 지우고 서버 정본 기준으로 되돌릴까요?',
           txt(page, '#mpCfMsg'))
        page.screenshot(path='%s/c_6_restore_confirm.png' % OUT)
        page.click('#mpCfOk')
        page.wait_for_timeout(320)
        gone = page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('stepback-mpgame-v1') || '{}');
              return (o.previews || []).filter(x => x.date === '2026-12-06').length; }""")
        up29 = page.evaluate("""() => DATA.upcomingPreviews[0].teams
              .map(t => t.team + ':' + t.players.join(','))""")
        now29 = page.evaluate("""() => (MP.preview ? MP.preview.teams
              .map(t => t.name + ':' + t.players.map(x => x.name).join(',')) : null)""")
        ok('restore: 기기 임시 프리뷰 삭제 + 정본 기준 재구성', gone == 0 and now29 == up29,
           '%s건 · %s' % (gone, str(now29)[:50]))
        roster29 = page.evaluate("""() => [...document.querySelectorAll('#mpBody .pgrows')]
              .map(u => u.querySelectorAll('.pgrow').length)""")
        ok('restore: 정본 팀·인원으로 즉시 재렌더링(6/6/6)', roster29 == [6, 6, 6], roster29)
        page.screenshot(path='%s/c_7_restored.png' % OUT)

        # 정본 프리뷰가 없는 날짜 → 빈 프리뷰/기본 화면
        page.evaluate("""() => {
          const c = mpFindCanonical('2026-11-29');
          const p = mpFromCanonical(c); p.date = '2026-12-13';
          localStorage.setItem('stepback-mpgame-v1', JSON.stringify({
            previews: [p], activeDate: '2026-12-13', theme: 'dark', font: 'large' }));
        }""")
        page.reload(wait_until='load')
        page.wait_for_timeout(320)
        if page.locator('#code').is_visible():
            page.fill('#code', CODE)
            page.click('#go')
        page.wait_for_timeout(1000)
        page.click('#mpCard [data-mpgo]')
        page.wait_for_timeout(420)
        page.click('#mpSetBtn')
        page.wait_for_timeout(240)
        page.click('#mpSetRestore')
        page.wait_for_timeout(200)
        page.click('#mpCfOk')
        page.wait_for_timeout(320)
        ok('restore: 정본 프리뷰 없는 날짜 → 완전 빈칸(0명) 프리뷰',
           page.evaluate('() => !!MP.preview && MP.preview.teams.every(t => t.players.length === 0)')
           and page.evaluate('() => MP.previews.length === 0')
           and page.locator('#mpScreen').is_visible()
           and page.locator('#mpBody [data-sc]').count() == 24
           and page.locator('#mpBody [data-rest]').count() == 0,
           'teams=%s previews=%s' % (
               page.evaluate('() => (MP.preview ? MP.preview.teams.map(t => t.players.length) : null)'),
               page.evaluate('() => MP.previews.length')))

        # ---- 📝 등록·편집 모달 하단 — 🧩 정본 초기화 · 🏀 경기 진행하기 ----
        page.click('#mpClose')
        page.wait_for_timeout(220)
        page.click('#mpHeroBtn')
        page.wait_for_timeout(300)
        ok('editor: 하단 🧩 매치 프리뷰 초기화(서버 정본) 버튼',
           page.locator('#mpEdRestore').count() == 1
           and '매치 프리뷰 초기화' in txt(page, '#mpEdRestore'), txt(page, '#mpEdRestore'))
        ok('editor: 하단 🏀 경기 진행하기 버튼',
           page.locator('#mpEdStart').count() == 1 and '경기 진행하기' in txt(page, '#mpEdStart'),
           txt(page, '#mpEdStart'))
        # 안내 문구 — 등록/취소 버튼 바로 위
        n2 = page.evaluate('''() => {
            const n = document.querySelector('#mpModal .mpnote2');
            const f = document.querySelector('#mpModal .mpfoot');
            if (!n || !f) return null;
            return { txt: n.innerText.replace(/\\s+/g, ' ').trim(),
                     above: n.getBoundingClientRect().bottom <= f.getBoundingClientRect().top + 1,
                     visible: getComputedStyle(n).display !== 'none' };
          }''')
        ok('editor: 등록 버튼 바로 위 기기 저장 안내 문구',
           bool(n2) and n2['above'] and n2['visible']
           and '현재 기기(브라우저)' in n2['txt']
           and '서버나 다른 팀원 화면에는 반영되지 않습니다' in n2['txt'], n2)
        # 정본이 있는 2026-11-29 → 정본 인원으로 복원
        page.fill('#mpDate', '2026-11-29')
        page.evaluate("""() => { const p = mpFromCanonical(mpFindCanonical('2026-11-29'));
              const a = p.teams[0].players, b = p.teams[1].players;
              p.teams[0].players = b; p.teams[1].players = a;
              MP.previews = MP.previews.filter(x => x.date !== '2026-11-29').concat([p]);
              MP.preview = p; mpSave(); mpOpenEditor(p); }""")
        page.wait_for_timeout(260)
        page.click('#mpEdRestore')
        page.wait_for_timeout(220)
        ok('editor: 초기화 확인 팝업 문구', page.locator('#mpEdConfirm').is_visible()
           and txt(page, '#mpEdCfMsg').strip() == '기기에 임시 저장된 매치 프리뷰를 지우고 서버 정본 기준으로 되돌릴까요?',
           txt(page, '#mpEdCfMsg'))
        page.screenshot(path='%s/c_8_editor_confirm.png' % OUT)
        page.click('#mpEdCfOk')
        page.wait_for_timeout(320)
        ed_cnt = page.eval_on_selector_all('#mpTeams .cnt', 'els => els.map(e => e.textContent)')
        up29b = page.evaluate("""() => mpFindCanonical('2026-11-29').pv.teams.map(t => t.team + ':' + t.players.join(','))""")
        ed_teams = page.evaluate("""() => MPED.teams.map(t => t.name + ':' + t.players.map(x => x.name).join(','))""")
        gone29 = page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('stepback-mpgame-v1') || '{}');
              return (o.previews || []).filter(x => x.date === '2026-11-29').length; }""")
        ok('editor: 기기 임시 저장 삭제 + 정본 인원으로 복원',
           gone29 == 0 and ed_teams == up29b and ed_cnt == ['6/6명', '6/6명', '6/6명'],
           '%s건 · %s · %s' % (gone29, ed_cnt, str(ed_teams)[:50]))
        page.screenshot(path='%s/c_9_editor_restored.png' % OUT)
        # 정본이 없는 날짜 → 0명 빈칸
        page.fill('#mpDate', '2026-12-13')
        page.click('#mpEdRestore')
        page.wait_for_timeout(200)
        page.click('#mpEdCfOk')
        page.wait_for_timeout(300)
        ed_cnt0 = page.eval_on_selector_all('#mpTeams .cnt', 'els => els.map(e => e.textContent)')
        ok('editor: 정본 없는 날짜 → 0명 빈칸 초기화', ed_cnt0 == ['0/6명', '0/6명', '0/6명']
           and page.evaluate('() => MPED.teams.every(t => t.players.length === 0)')
           and page.evaluate('() => MP.previews.length === 0'), ed_cnt0)
        page.screenshot(path='%s/c_10_editor_blank.png' % OUT)
        # 🏀 경기 진행하기 — 인원 미달이면 안내 후 중지
        page.click('#mpEdStart')
        page.wait_for_timeout(260)
        ok('editor: 🏀 인원 미달이면 안내하고 중지', page.locator('#mpModal').is_visible()
           and page.locator('#mpScreen').is_hidden() and '선수' in txt(page, '#mpMsg'), txt(page, '#mpMsg'))
        page.fill('#mpDate', '2026-11-29')
        page.click('#mpEdRestore')
        page.wait_for_timeout(200)
        page.click('#mpEdCfOk')
        page.wait_for_timeout(300)
        page.click('#mpEdStart')
        page.wait_for_timeout(420)
        ok('editor: 🏀 유효하면 저장 후 경기 진행 화면으로', page.locator('#mpScreen').is_visible()
           and page.locator('#mpModal').is_hidden()
           and page.locator('#mpBody [data-sc]').count() == 24
           and page.locator('#mpBody [data-rest]').count() == 18,
           '%s / %s' % (page.locator('#mpBody [data-sc]').count(), page.locator('#mpBody [data-rest]').count()))
        page.screenshot(path='%s/c_11_editor_start.png' % OUT)
        ok('canon: JS 오류 0건', not cerrs, ' / '.join(cerrs[:3]))
        ctx.close()
        srv2.shutdown()

    browser.close()

if httpd:
    httpd.shutdown()

fails = [r for r in results if not r[1]]
print('\n%d checks · %d passed · %d failed' % (len(results), len(results) - len(fails), len(fails)))
if fails:
    print('FAILED:')
    for f in fails:
        print(' -', f[0], ('| ' + str(f[2])) if f[2] else '')
    sys.exit(1)
