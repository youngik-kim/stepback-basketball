# -*- coding: utf-8 -*-
"""스텝백 홈페이지 2026-12-19 — 경기 진행 테마에서 `🌲 포레스트` 삭제 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1219_theme.py
    SP_URL=https://youngik-kim.github.io/stepback-basketball/ python3 src/verify_1219_theme.py

검사
  ① ⚙️ 설정 → 테마 버튼이 `어두운 · 중간 · 네이비 · 차콜` 4종만 (포레스트 없음)
  ② 4종 각각 클릭 → pg-<id> 클래스 적용 · aria-pressed 1개 · 포레스트 클래스 없음
  ③ localStorage 에 `forest` 저장 → 다시 열면 오류 없이 기본 테마 어두운(dark) 폴백 · 설정 표시도 어두운
  ④ 옛 light/court/paper → 중간(mid) 폴백은 그대로
  ⑤ 기존 입장 세션(이전 빌드 salt 로 유도한 AES 키)으로 코드 재입력 없이 index·record 열림
  ⑥ 콘솔/JS 에러 0 · 가로 스크롤 0
"""
import base64, functools, hashlib, http.server, io, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'stepback-1219-theme'))
os.makedirs(OUT, exist_ok=True)
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
OLD_SALT = 'kJxaXNW2NHrHlQ6TTuzZlQ=='   # 2026-12-19 변경 전(HEAD) index/events/record 의 salt
LS_SESSION = 'stepback-lock-v1'
LS_GAME = 'stepback-mpgame-v1'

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
print('URL:', URL, '| code:', CODE)

results = []


def ok(name, cond, extra=''):
    results.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:400]) if extra else ''))


def cons_err(lst):
    def h(m):
        if m.type != 'error':
            return
        loc = (m.location or {}).get('url', '')
        if 'favicon.ico' in loc or 'abacus' in loc or 'abacus.' in (m.text or ''):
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


def open_date(page, date='2026-12-06'):
    page.evaluate("(d) => { mpStartCanonical(d); }", date)
    page.wait_for_timeout(900)


def close_set(page):
    page.evaluate("() => { const x = document.querySelector('#mpSet .x2'); if (x) x.click(); }")
    page.wait_for_timeout(250)


def theme_row(page):
    return page.evaluate("""() => [...document.querySelectorAll('#mpSetTheme [data-mptheme]')].map(b => [b.getAttribute('data-mptheme'), b.textContent.trim(), b.getAttribute('aria-pressed')])""")


def main():
    with sync_playwright() as pw:
        br = chrome(pw)

        # ---- 0) salt 유지 (index·events·record)
        salts = {}
        for f in ('index.html', 'events.html', 'record.html'):
            m = re.search(r'"salt":"([A-Za-z0-9+/=]+)"', io.open(os.path.join(SITE, f), encoding='utf-8').read())
            salts[f] = m.group(1) if m else None
        ok('① 입장 salt 유지 — index·events·record 모두 이전 빌드와 동일',
           all(v == OLD_SALT for v in salts.values()), salts)

        for (w, h, mobile) in [(390, 844, True), (1024, 768, False)]:
            tag = f'{w}×{h}'
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                                 is_mobile=mobile, has_touch=mobile)
            page = ctx.new_page()
            errs = []
            page.on('console', cons_err(errs))
            page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            login(page)
            open_date(page)
            ok(f'{tag} · 경기 진행 열림', page.evaluate("!document.querySelector('#mpScreen').hidden"))

            page.click('#mpSetBtn')
            page.wait_for_timeout(350)
            rows = theme_row(page)
            ok(f'{tag} · 테마 버튼 4종(어두운·중간·네이비·차콜)',
               [r[0] for r in rows] == ['dark', 'mid', 'navy', 'charcoal'], rows)
            ok(f'{tag} · 버튼 라벨에 포레스트 없음',
               all('포레스트' not in r[1] and 'forest' not in r[1].lower() for r in rows)
               and rows[-1][1].endswith('차콜'), [r[1] for r in rows])
            ok(f'{tag} · MP_THEME_LABEL 4종',
               page.evaluate("() => Object.keys(MP_THEME_LABEL).join(',')") == 'dark,mid,navy,charcoal',
               page.evaluate("() => Object.keys(MP_THEME_LABEL).join(',')"))
            if mobile:
                page.screenshot(path=f'{OUT}/{tag}-settings-{TAG}.png')

            for th in ['dark', 'mid', 'navy', 'charcoal']:
                if page.evaluate("document.querySelector('#mpSet').hidden"):
                    page.click('#mpSetBtn')
                    page.wait_for_timeout(250)
                page.click(f'#mpSetTheme [data-mptheme="{th}"]')
                page.wait_for_timeout(400)
                st = page.evaluate("""() => ({ theme: MP.theme, cls: document.getElementById('mpScreen').className,
                    pressed: [...document.querySelectorAll('#mpSetTheme [data-mptheme]')].map(b => b.getAttribute('aria-pressed')),
                    bg: getComputedStyle(document.getElementById('mpScreen')).backgroundColor })""")
                ok(f'{tag} · {th} 클릭 → 적용 · 저장',
                   st['theme'] == th and (('pg-' + th) in st['cls'].split() if th != 'dark' else not any(c.startswith('pg-') and c not in ('pg-m2', 'pg-v', 'pg-h', 'pg-full', 'pg-tab', 'pg-tight') for c in st['cls'].split()))
                   and 'pg-forest' not in st['cls'].split()
                   and st['pressed'].count('true') == 1 and st['pressed'][['dark', 'mid', 'navy', 'charcoal'].index(th)] == 'true',
                   st)
                if th == 'dark':
                    ok(f'{tag} · pg-forest CSS 규칙 제거됨',
                       page.evaluate("() => [...document.styleSheets[0].cssRules].every(r => !String(r.cssText || '').includes('pg-forest'))"))
            bgs = page.evaluate("""() => ['dark','mid','navy','charcoal'].map(t => {
                MP.theme = t; mpApplyTheme();
                return getComputedStyle(document.getElementById('mpScreen')).backgroundColor; })""")
            ok(f'{tag} · 4종 배경색 서로 다름', len(set(bgs)) == 4, bgs)

            # ② forest 저장값 폴백 — localStorage 의 theme 를 forest 로 바꾸고 새로고침
            stored = page.evaluate("""() => { const o = JSON.parse(localStorage.getItem('%s') || '{}'); o.theme = 'forest';
                localStorage.setItem('%s', JSON.stringify(o)); return o.theme; }""" % (LS_GAME, LS_GAME))
            ok(f'{tag} · 저장소에 forest 기록됨', stored == 'forest', stored)
            page.reload(wait_until='load')
            page.wait_for_timeout(2200)
            ok(f'{tag} · 새로고침 후 코드 없이 열림(세션 유지)', page.evaluate("!document.body.classList.contains('locked')"))
            open_date(page)
            fb = page.evaluate("""() => ({ theme: MP.theme, cls: document.getElementById('mpScreen').className,
                hidden: document.getElementById('mpScreen').hidden })""")
            ok(f'{tag} · forest 저장값 → 어두운(dark) 폴백 · pg-forest 없음',
               fb['theme'] == 'dark' and 'pg-forest' not in fb['cls'].split() and not fb['hidden'], fb)
            page.click('#mpSetBtn')
            page.wait_for_timeout(300)
            rows = theme_row(page)
            ok(f'{tag} · 폴백 뒤 설정 선택 = 어두운(dark)',
               [r[0] for r in rows if r[2] == 'true'] == ['dark'], rows)
            close_set(page)

            # ③ 옛 light/court/paper → 중간 폴백 유지
            fb2 = page.evaluate("""() => { const out = {};
                ['light','court','paper','forest','bogus'].forEach(t => out[t] = mpThemeFix(t));
                return out; }""")
            ok(f'{tag} · 테마 정리 규칙 — light/court/paper→mid · forest→dark · 모르는 값→dark',
               fb2 == {'light': 'mid', 'court': 'mid', 'paper': 'mid', 'forest': 'dark', 'bogus': 'dark'}, fb2)

            sw = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            ok(f'{tag} · 가로 스크롤 0', sw <= 0, sw)
            ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
            ctx.close()

        # ⑤ 기존 입장 세션(이전 빌드 salt 로 유도한 AES 키) — 코드 재입력 없이 열림
        salt = base64.b64decode(OLD_SALT)
        key = hashlib.pbkdf2_hmac('sha256', CODE.encode('utf-8'), salt, 200000, 32)
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', cons_err(errs))
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(URL, wait_until='load')
        page.evaluate("() => localStorage.clear()")
        page.evaluate("(v) => localStorage.setItem('%s', v)" % LS_SESSION, base64.b64encode(key).decode('ascii'))
        page.reload(wait_until='load')
        page.wait_for_timeout(2200)
        st = page.evaluate("() => ({ locked: document.body.classList.contains('locked'), data: typeof DATA !== 'undefined' && !!DATA, weeks: (typeof DATA !== 'undefined' && DATA && DATA.weeks && DATA.weeks.length) || 0 })")
        ok('⑤ 이전 빌드 세션 저장값으로 index 코드 재입력 없이 열림', (not st['locked']) and st['data'] and st['weeks'] > 0, st)
        page.goto(URL + 'record.html', wait_until='load')
        page.wait_for_timeout(1800)
        st2 = page.evaluate("() => ({ locked: document.body.classList.contains('locked'), lockHidden: !!(document.getElementById('lock') || {}).hidden })")
        ok('⑤ 같은 세션으로 record.html 코드 재입력 없이 열림', (not st2['locked']) or st2['lockHidden'], st2)
        ok('⑤ 세션 유지 확인 콘솔 에러 0', len(errs) == 0, errs[:3])
        ctx.close()
        br.close()

    bad = [r for r in results if not r[1]]
    print('\n==== %d/%d PASS ====' % (len(results) - len(bad), len(results)))
    if bad:
        for n, _, e in bad:
            print('  FAIL:', n, e)
        sys.exit(1)


if __name__ == '__main__':
    main()
