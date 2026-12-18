# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-18 — 경기 진행 `휴식 표시` ON/OFF · 1~4안 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1218_rest.py
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1218_rest.py

검사
  ① ⚙️ 설정에 `휴식 표시` 행 — `표시 ON/숨김 OFF` + `1안 기존 / 2안 좌우 / 3안 알약 / 4안 이름`
  ② 2파전(12/06 정본 · 7명 팀) — OFF 숨김 · 1안(기존) · 2안/3안/4안 렌더 · 칸·표 넘침 0
  ③ 3파전(12/13 정본 · 5명 팀) — 쉬는 선수가 없어 휴식 줄은 원래 없음(기존과 동일, 넘침 0)
  ④ 3파전 6명 팀(합성) — 세로: 1~4안 모두 렌더 · 가로 폰(844×390): 1~3안은 맞춤, 4안은 자리가 없어 휴식 줄만 자동 숨김(넘침 0)
  ⑤ 기기 저장 — 새로고침 후에도 고른 안 · ON/OFF 유지 (2파전)
  ⑥ 콘솔/JS 에러 0
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1218-rest'))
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
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:400]) if extra else ''))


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
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(2200)


SYNTH3 = """() => {
  const p = mpNew('3', 4);
  const names = ['권태욱','이승진','정동현','이가람','박충희','이신효','이진세','김영익','권태인','이준평','김학현','김인호','김영수','정승필','박해성','나윤','박덕원','양정열'];
  p.date = '2026-12-20';
  p.teams[0].players = names.slice(0,6).map(n => ({ name: n }));
  p.teams[1].players = names.slice(6,12).map(n => ({ name: n }));
  p.teams[2].players = names.slice(12,18).map(n => ({ name: n }));
  p.order = {}; p.teams.forEach((t, i) => { p.order[i] = t.players.map(x => x.name); });
  MP.preview = p; mpNormalize(p);
  mpCloseScreen(); mpOpenScreen();
}"""

MEASURE = """() => {
  const scr = document.querySelector('#mpScreen');
  const wrap = scr.querySelector('.pgtblwrap');
  const tbl = wrap.querySelector('.pgtbl');
  const all = [...scr.querySelectorAll('.pgtbl .restl')];
  const vis = all.filter(e => e.getClientRects().length);
  const rs = all.filter(e => e.getAttribute('data-rs'));
  let overX = 0;
  all.forEach(el => {
    const k = el.getAttribute('data-rs');
    if (k === '1') el.querySelectorAll('.rct').forEach(b => { if (b.clientWidth && b.scrollWidth > b.clientWidth + 1) overX++; });
    else if (k === '2') { if (el.clientWidth && el.scrollWidth > el.clientWidth + 1) overX++; }
    else if (k === '3') { if (el.clientWidth && el.scrollWidth > el.clientWidth + 1) overX++; el.querySelectorAll('.rnr').forEach(b => { if (b.clientWidth && b.scrollWidth > b.clientWidth + 1) overX++; }); }
  });
  const r1 = rs.filter(e => e.getAttribute('data-rs') === '1');
  const r2 = rs.filter(e => e.getAttribute('data-rs') === '2');
  const r3 = rs.filter(e => e.getAttribute('data-rs') === '3');
  return {
    nAll: all.length, nVis: vis.length, nOne: all.filter(e => !e.getAttribute('data-rs')).length,
    n1: r1.length, n2: r2.length, n3: r3.length, overX,
    hideCls: scr.classList.contains('mp-rest-hide'),
    tblX: wrap.scrollWidth - wrap.clientWidth, tblY: Math.max(wrap.scrollHeight - wrap.clientHeight, tbl.scrollHeight - tbl.clientHeight),
    docX: document.documentElement.scrollWidth - innerWidth,
    showTxt: (document.querySelector('#mpSetRestShow') || {}).textContent || '',
    pressed: [...document.querySelectorAll('#mpSetRest [data-mprest]')].map(b => b.getAttribute('aria-pressed')).join(','),
    s1: r1.slice(0, 2).map(e => ({ chips: [...e.querySelectorAll('.rchip')].map(c => c.textContent.replace(/\\s+/g, ' ').trim()) })),
    s2: r2.slice(0, 2).map(e => ({ tag: (e.querySelector('.rl-tag') || {}).textContent || '', pills: [...e.querySelectorAll('.rpill')].map(p => p.textContent.trim()) })),
    s3: r3.slice(0, 2).map(e => ({ tag: (e.querySelector('.rl-tag') || {}).textContent || '',
      tagBg: (() => { const t = e.querySelector('.rl-tag'); return t ? getComputedStyle(t).backgroundColor : ''; })(),
      mix: [...e.querySelectorAll('.rnr')].every(r => { const a = r.querySelector('.rnn'), b = r.querySelector('.rnm'); return !a || !b || getComputedStyle(a).color === getComputedStyle(b).color; }),
      rows: [...e.querySelectorAll('.rnr')].map(r => r.textContent.trim()) })),
    oneText: all.length ? all[0].textContent.replace(/\\s+/g, ' ').trim() : ''
  };
}"""


def open_date(page, date):
    if date == 'SYNTH3':
        page.evaluate(SYNTH3)
    else:
        page.evaluate("(d) => { mpStartCanonical(d); }", date)
    page.wait_for_timeout(900)


def close_set(page):
    page.evaluate("() => { const x = document.querySelector('#mpSet .x2'); if (x) x.click(); }")
    page.wait_for_timeout(300)


def common_settings_check(tag, page, shots):
    page.click('#mpSetBtn')
    page.wait_for_timeout(300)
    row = page.evaluate("""() => { const r = document.querySelector('#mpSetRestRow'); return r ? [...r.querySelectorAll('button')].map(b => b.textContent.trim()) : null; }""")
    ok(f'{tag} · 설정 `휴식 표시` 행 (토글 + 1~4안)', row == ['표시 ON', '1안 기존', '2안 좌우', '3안 알약', '4안 이름'], row)
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-settings-{TAG}.png')


def run_two(pw, w, h, mobile, shots):
    """2파전(12/06 정본 · 7명 팀) — 모든 1~4안 · OFF · 저장 검증"""
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    open_date(page, '2026-12-06')
    tag = f'2파전 {w}×{h}'
    common_settings_check(tag, page, shots)

    m = page.evaluate(MEASURE)
    ok(f'{tag} · 기본 = 표시 ON · 1안(기존)', m['nOne'] == 9 and m['nAll'] == 9 and m['showTxt'] == '표시 ON' and m['pressed'] == 'true,false,false,false',
       (m['nAll'], m['showTxt'], m['pressed']))
    ok(f'{tag} · 1안 기존 문구 유지', '휴식' in m['oneText'], m['oneText'])
    ok(f'{tag} · 기본 상태 넘침 0', m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0, (m['tblX'], m['tblY'], m['docX']))

    page.click('#mpSetRestShow')
    page.wait_for_timeout(350)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · OFF — 휴식 줄 0개(숨김)', m['nAll'] == 0 and m['showTxt'] == '숨김 OFF' and m['tblX'] <= 1 and m['tblY'] <= 1, (m['nAll'], m['showTxt']))
    if shots:
        close_set(page)
        page.screenshot(path=f'{OUT}/{tag}-off-{TAG}.png'.replace(' ', ''))
        page.click('#mpSetBtn')
        page.wait_for_timeout(250)
    page.click('#mpSetRestShow')
    page.wait_for_timeout(300)
    ok(f'{tag} · 다시 ON — 복귀', page.evaluate("document.querySelectorAll('#mpScreen .pgtbl .restl').length") == 9)

    for i in range(4):
        page.click(f'[data-mprest="{i}"]')
        page.wait_for_timeout(450)
        close_set(page)
        m = page.evaluate(MEASURE)
        key = 'nOne' if i == 0 else 'n%d' % i
        ok(f'{tag} · {i + 1}안 렌더', m[key] == 9 and m['pressed'].split(',')[i] == 'true', (m['nAll'], m['nOne'], m['n1'], m['n2'], m['n3'], m['pressed']))
        ok(f'{tag} · {i + 1}안 칸 안 넘침 0', m['overX'] == 0, m['overX'])
        ok(f'{tag} · {i + 1}안 표/문서 넘침 0', m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0, (m['tblX'], m['tblY'], m['docX']))
        if i == 1:
            ok(f'{tag} · 2안 팀 칩 2개', all(len(x['chips']) == 2 for x in m['s1']), m['s1'])
        if i == 2:
            ok(f'{tag} · 3안 `휴식` 태그 + 알약 2개', all(x['tag'] == '휴식' and len(x['pills']) == 2 for x in m['s2']), m['s2'])
        if i == 3:
            ok(f'{tag} · 4안 왼쪽 `휴식` 라벨 + 두 줄(번호 + 이름)', all(x['tag'] == '휴식' and x['tagBg'] in ('rgba(0, 0, 0, 0)', 'transparent') and x['mix'] and len(x['rows']) == 2 and any('\u3131' <= ch <= '\ud7a3' for ch in x['rows'][1]) for x in m['s3']), m['s3'])
        if shots:
            page.screenshot(path=f'{OUT}/{(tag + " -%d안-" % (i + 1)).replace(" ", "")}{TAG}.png')
        page.click('#mpSetBtn')
        page.wait_for_timeout(250)

    # ⑤ 기기 저장 — 3안 + ON → 새로고침
    page.click('[data-mprest="2"]')
    page.wait_for_timeout(300)
    page.reload(wait_until='load')
    page.wait_for_timeout(2200)
    open_date(page, '2026-12-06')
    page.click('#mpSetBtn')
    page.wait_for_timeout(250)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · 새로고침 후 3안 유지', m['n2'] == 9 and m['pressed'] == 'false,false,true,false' and m['showTxt'] == '표시 ON', (m['n2'], m['pressed']))
    page.click('#mpSetRestShow')
    page.wait_for_timeout(300)
    page.reload(wait_until='load')
    page.wait_for_timeout(2200)
    open_date(page, '2026-12-06')
    page.click('#mpSetBtn')
    page.wait_for_timeout(250)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · 새로고침 후 OFF 유지', m['nAll'] == 0 and m['showTxt'] == '숨김 OFF', (m['nAll'], m['showTxt']))
    page.click('#mpSetRestShow')
    page.wait_for_timeout(200)
    page.click('[data-mprest="0"]')
    page.wait_for_timeout(250)
    ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def run_three(pw, w, h, mobile, shots):
    """3파전 — 12/13 정본(5명 팀, 쉬는 선수 없음) + 6명 팀 합성"""
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    open_date(page, '2026-12-13')
    tag = f'3파전5명 {w}×{h}'
    common_settings_check(tag, page, shots)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · 5명 팀은 휴식 줄 없음(기존과 동일) · 넘침 0', m['nAll'] == 0 and m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0,
       (m['nAll'], m['tblX'], m['tblY']))
    close_set(page)
    page.click('#mpClose')
    page.wait_for_timeout(300)

    open_date(page, 'SYNTH3')
    tag = f'3파전6명 {w}×{h}'
    page.click('#mpSetBtn')
    page.wait_for_timeout(250)
    tight = (min(w, h) <= 390 and w > h)   # 가로 폰처럼 자리가 없는 화면
    for i in range(4):
        page.click(f'[data-mprest="{i}"]')
        page.wait_for_timeout(500)
        close_set(page)
        m = page.evaluate(MEASURE)
        ok(f'{tag} · {i + 1}안 표/문서 넘침 0', m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0,
           (m['tblX'], m['tblY'], m['docX'], 'hide=' + str(m['hideCls'])))
        if tight and i == 3:
            ok(f'{tag} · 4안(두 줄)은 자리가 없어 휴식 줄 자동 숨김', m['hideCls'] and m['nVis'] == 0, (m['hideCls'], m['nVis']))
        elif not tight:
            key = 'nOne' if i == 0 else 'n%d' % i
            ok(f'{tag} · {i + 1}안 휴식 줄 렌더(12칸)', m[key] == 12 and m['overX'] == 0, (m['nAll'], m['nOne'], m['n1'], m['n2'], m['n3'], m['overX']))
        else:
            key = 'nOne' if i == 0 else 'n%d' % i
            ok(f'{tag} · {i + 1}안 렌더 · 칸 안 넘침 0', m[key] == 12 and m['overX'] == 0, (m['nAll'], m['overX']))
        if shots:
            page.screenshot(path=f'{OUT}/{(tag + " -%d안-" % (i + 1)).replace(" ", "")}{TAG}.png')
        page.click('#mpSetBtn')
        page.wait_for_timeout(250)
    page.click('[data-mprest="0"]')
    page.wait_for_timeout(200)
    ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def main():
    with sync_playwright() as pw:
        run_two(pw, 390, 844, True, True)
        run_two(pw, 844, 390, True, True)
        run_two(pw, 1024, 768, False, True)
        run_three(pw, 390, 844, True, True)
        run_three(pw, 844, 390, True, True)
        run_three(pw, 1024, 768, False, True)
    bad = [r for r in results if not r[1]]
    print('\n==== %d/%d PASS ====' % (len(results) - len(bad), len(results)))
    if bad:
        for n, _, e in bad:
            print('  FAIL:', n, e)
        sys.exit(1)


if __name__ == '__main__':
    main()
