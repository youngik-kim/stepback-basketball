# -*- coding: utf-8 -*-
"""2026-12-13(49주차) 재생목록 연결 검증."""
import io, os, sys
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = io.open(os.path.join(SITE, '.entry-code'), encoding='utf-8').read().strip()
URL = os.environ.get('SP_URL') or 'https://youngik-kim.github.io/stepback-basketball/?cb=' + str(int(__import__('time').time()))
TARGET = 'https://www.youtube.com/playlist?list=PLHq3EH1zhuws'
DATE = '2026-12-13'
OUT = os.path.abspath(os.path.join(SITE, '..', 'screens', 'stepback-1213-yt'))
os.makedirs(OUT, exist_ok=True)
res = []


def ok(name, cond, extra=''):
    res.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:400]) if extra else ''))


with sync_playwright() as pw:
    br = pw.chromium.launch(
        executable_path='/workspace/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
        args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    page = ctx.new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.goto(URL, wait_until='load')
    page.wait_for_timeout(500)
    page.fill('#code', CODE)
    page.click('#go')
    page.wait_for_timeout(2000)
    print('url:', page.url)
    print('entry visible:', page.evaluate("() => !!document.querySelector('#code') && getComputedStyle(document.querySelector('#code')).display !== 'none'"))
    print('has DATA:', page.evaluate("() => typeof DATA"))

    info = page.evaluate("""(d) => {
        const ws = (typeof DATA !== 'undefined' && DATA.weeks) || [];
        const x = ws.find(v => v.date === d);
        return {n: ws.length, last: ws.length ? ws[ws.length-1].date : null,
                found: x ? {date: x.date, type: x.type, youtube: x.youtube} : null,
                ytCount: ws.filter(v => v.youtube).length};
    }""", DATE)
    ok('1 DATA 2026-12-13 week.youtube', info['found'] and info['found']['youtube'] == TARGET, info)

    page.evaluate("() => { try { renderWeeks(); } catch(e) {} }")
    page.locator('#weekList').scroll_into_view_if_needed()
    page.wait_for_timeout(700)
    wk = page.evaluate("""(d) => {
        const c = document.querySelector('details.wkcard[data-date="' + d + '"]');
        if (!c) return null;
        const a = c.querySelector('a.ytbtn');
        return {href: a ? a.getAttribute('href') : null, text: a ? a.textContent.trim() : null,
                target: a ? a.getAttribute('target') : null, rel: a ? a.getAttribute('rel') : null,
                cardText: c.querySelector('summary') ? c.querySelector('summary').textContent.replace(/\\s+/g, ' ').trim().slice(0, 90) : null};
    }""", DATE)
    ok('2 주간 결과 전체 — 12/13 카드 ▶ 버튼', wk and wk['href'] == TARGET and '경기 영상 보기' in (wk['text'] or ''), wk)

    # 경기 결과 카드 — 12/06 회차 선택
    sel = page.evaluate("""(d) => {
        curDate = d; renderResult(); renderWeeks();
        const row = document.querySelector('.rbtnrow');
        const a = row ? row.querySelector('a.ytbtn') : null;
        return {resWeek: (document.querySelector('#resWeek')||{}).textContent,
                href: a ? a.getAttribute('href') : null, text: a ? a.textContent.trim() : null,
                target: a ? a.getAttribute('target') : null, rel: a ? a.getAttribute('rel') : null};
    }""", DATE)
    ok('3 경기 결과 카드 ▶ 버튼', sel and sel['href'] == TARGET and '경기 영상 보기' in (sel['text'] or ''), sel)
    ok('3b 새 탭·noopener', sel and sel['target'] == '_blank' and 'noopener' in (sel['rel'] or ''), sel)

    p = page.evaluate("""(d) => { const x = DATA.weeks.find(v => v.date === d); return x ? x.youtube : null; }""", '2026-11-29')
    ok('4 11/29 기존 링크 유지', p == 'https://www.youtube.com/playlist?list=PLGM5PV8KOt0g', p)

    cnt = page.evaluate("""() => ({ytWeeks: DATA.weeks.filter(w => w.youtube).length,
                                btns: document.querySelectorAll('details.wkcard a.ytbtn').length})""")
    ok('5 주간 영상 버튼 수 == youtube 주차 수', cnt['btns'] == cnt['ytWeeks'], cnt)

    # 6) 결과 카드 스크린샷 + 잘림 여부
    page.evaluate("() => { const r = document.querySelector('.rbtnrow'); r && r.scrollIntoView({block:'center'}); }")
    page.wait_for_timeout(500)
    shot = os.path.join(OUT, 'result_card_1213.png')
    try:
        page.locator('.rbtnrow').screenshot(path=shot)
        c = page.evaluate("""() => { const a = document.querySelector('.rbtnrow a.ytbtn'); const b = a && a.getBoundingClientRect();
            return a ? {w: Math.round(b.width), h: Math.round(b.height), over: a.scrollWidth - a.clientWidth} : null; }""")
        ok('6 ▶ 버튼 잘림 없음', c and c['over'] <= 1 and c['h'] >= 20, c)
    except Exception as e:
        print('screenshot skip', e)
    page.evaluate("() => { const r = document.querySelector('details.wkcard[data-date=\"2026-12-13\"]'); r && r.scrollIntoView({block:'center'}); }")
    page.wait_for_timeout(400)
    try:
        page.locator('details.wkcard[data-date="2026-12-06"]').screenshot(path=os.path.join(OUT, 'wkcard_1213.png'))
    except Exception as e:
        print('screenshot skip', e)

    ok('7 JS 오류 0', not errs, errs[:3])
    print('screens:', OUT)
    br.close()

bad = [n for n, c in res if not c]
print('\n%d/%d PASS' % (len(res) - len(bad), len(res)))
sys.exit(1 if bad else 0)
