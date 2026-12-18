# -*- coding: utf-8 -*-
"""리버스 홈페이지 2026-12-19 — 경기 진행 테마에서 `🌲 포레스트` 삭제 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1219_theme.py
    RV_URL=https://youngik-kim.github.io/reverse-basketball/ python3 src/verify_1219_theme.py

검사
  ① ⚙️ 설정 → 테마 버튼이 `어두운 · 중간 · 네이비 · 차콜` 4종만 (포레스트 없음)
  ② 4종 각각 클릭 → pg-<id> 클래스 적용 · aria-pressed 1개 · 포레스트 클래스 없음
  ③ localStorage 에 `forest` 저장 → 다시 열면 오류 없이 중간(mid) 폴백 · 설정 표시도 중간
  ④ 사진 저장(PNG) 팔레트 — 옛 forest 값도 기본(어두운)으로 동작 · 4종 모두 생성
  ⑤ 기존 입장 세션(이전 빌드 salt 로 만든 저장 키)으로 코드 재입력 없이 열림
  ⑥ 콘솔/JS 에러 0 · 가로 스크롤 0
"""
import base64, functools, hashlib, http.server, io, os, re, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('RV_OUT') or os.path.join(SITE, '..', 'screens', 'reverse-1219-theme'))
os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('RV_CODE') or '2020'   # 리버스 입장 코드
OLD_SALT = '6Hv6mM4Lw0cf90G0arLRJg=='        # 2026-12-19 변경 전(HEAD) index.html 의 salt
LS_SESSION = 'reverse-unlock-v1'
LS_GAME = 'reverse-match-progress-v1'

URL = os.environ.get('RV_URL')
httpd = None
if not URL:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=SITE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = 'http://127.0.0.1:%d/' % httpd.server_address[1]
TAG = 'live' if os.environ.get('RV_URL') else 'local'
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
    page.fill('#gateCode', CODE)
    page.click('#gateBtn')
    page.wait_for_timeout(1800)


def open_pg(page):
    page.evaluate("() => { const b = document.querySelector('[data-mp-go]'); if (b) b.click(); }")
    page.wait_for_timeout(800)


def open_set(page):
    page.click('#pg [data-pg="set"]')
    page.wait_for_timeout(300)


def close_set(page):
    page.evaluate("() => { const x = document.querySelector('#pgSettings .pgx'); if (x) x.click(); }")
    page.wait_for_timeout(250)


def theme_row(page):
    return page.evaluate("""() => [...document.querySelectorAll('#pgSettings [data-pgtheme]')].map(b => [b.getAttribute('data-pgtheme'), b.textContent.trim(), b.getAttribute('aria-pressed')])""")


def main():
    with sync_playwright() as pw:
        br = chrome(pw)

        # ---- 0) 현재 페이지 salt 가 이전 빌드와 같은지 (입장 세션 유지 조건)
        html = io.open(os.path.join(SITE, 'index.html'), encoding='utf-8').read()
        m = re.search(r'"salt":"([A-Za-z0-9+/=]+)"', html)
        ok('① 입장 salt 유지(이전 빌드와 동일)', m and m.group(1) == OLD_SALT, m.group(1) if m else None)

        for (w, h, mobile) in [(390, 844, True), (1024, 768, False)]:
            tag = f'{w}×{h}'
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                                 is_mobile=mobile, has_touch=mobile)
            page = ctx.new_page()
            errs = []
            page.on('console', cons_err(errs))
            page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            login(page)
            open_pg(page)
            ok(f'{tag} · 경기 진행 열림', page.evaluate("!document.querySelector('#pg').hidden"))
            open_set(page)

            rows = theme_row(page)
            ok(f'{tag} · 테마 버튼 4종(어두운·중간·네이비·차콜)',
               [r[0] for r in rows] == ['dark', 'mid', 'navy', 'charcoal'],
               rows)
            ok(f'{tag} · 버튼 라벨에 포레스트 없음',
               all('포레스트' not in r[1] and 'forest' not in r[1].lower() for r in rows)
               and [r[1] for r in rows][-1].endswith('차콜'), [r[1] for r in rows])
            ok(f'{tag} · MP_THEME_IDS 4종',
               page.evaluate("() => MP_THEME_IDS.join(',')") == 'dark,mid,navy,charcoal',
               page.evaluate("() => MP_THEME_IDS.join(',')"))
            if mobile:
                page.screenshot(path=f'{OUT}/{tag}-settings-{TAG}.png')

            # 4종 각각 클릭
            for th in ['dark', 'mid', 'navy', 'charcoal']:
                page.click(f'[data-pgtheme="{th}"]')
                page.wait_for_timeout(350)
                open_set(page) if page.evaluate("document.querySelector('#pgSettings').hidden") else None
                st = page.evaluate("""() => ({ theme: PGS.theme, cls: document.getElementById('pg').className,
                    pressed: [...document.querySelectorAll('#pgSettings [data-pgtheme]')].map(b => b.getAttribute('aria-pressed')),
                    bg: getComputedStyle(document.getElementById('pg')).backgroundColor })""")
                ok(f'{tag} · {th} 클릭 → pg-{th} · 저장',
                   st['theme'] == th and f'pg-{th}' in st['cls'].split()
                   and 'pg-forest' not in st['cls'].split()
                   and st['pressed'].count('true') == 1 and st['pressed'][['dark', 'mid', 'navy', 'charcoal'].index(th)] == 'true',
                   st)
                ok(f'{tag} · {th} 포레스트 CSS 제거 확인',
                   page.evaluate("() => [...document.styleSheets[0].cssRules].every(r => !String(r.cssText || '').includes('pg-forest'))")
                   if th == 'dark' else True)
            # 배경색이 테마별로 실제로 다름
            bgs = page.evaluate("""() => ['dark','mid','navy','charcoal'].map(t => {
                PGS.theme = t; mpPaintProgress(true);
                return getComputedStyle(document.getElementById('pg')).backgroundColor; })""")
            ok(f'{tag} · 4종 배경색 서로 다름', len(set(bgs)) == 4, bgs)

            # ③ forest 저장값 폴백 — localStorage 에 forest 를 넣고 새로고침
            page.evaluate("() => { PGS.theme = 'forest'; mpSavePGS(); }")
            stored = page.evaluate("() => { const db = JSON.parse(localStorage.getItem('%s')); const v = Object.values(db.items || {}).map(x => x.theme); return v; }" % LS_GAME)
            ok(f'{tag} · 저장소에 forest 기록됨', 'forest' in stored, stored)
            page.reload(wait_until='load')
            page.wait_for_timeout(1400)
            open_pg(page)
            fb = page.evaluate("""() => ({ theme: PGS.theme, cls: document.getElementById('pg').className,
                hidden: document.getElementById('pg').hidden })""")
            ok(f'{tag} · forest 저장값 → 중간(mid) 폴백 · pg-forest 없음',
               fb['theme'] == 'mid' and 'pg-mid' in fb['cls'].split() and 'pg-forest' not in fb['cls'].split() and not fb['hidden'], fb)
            open_set(page)
            rows = theme_row(page)
            ok(f'{tag} · 폴백 뒤 설정 선택 = 중간(mid)',
               [r[0] for r in rows if r[2] == 'true'] == ['mid'], rows)
            close_set(page)

            # ④ 사진 저장 팔레트 — 옛 forest 값도 오류 없이 기본(어두운)
            pal = page.evaluate("""() => {
                const p = mpPNGPalette(false, 'forest');
                const out = { bg: p && p.bg };
                try { const cv = mpPNGBuild(MPS, PGS, false, null, 'h'); out.cv = [cv.width, cv.height]; }
                catch (e) { out.err = String(e); }
                const all = {};
                ['dark','mid','navy','charcoal'].forEach(t => { try { const c = mpPNGBuild(MPS, PGS, false, t, 'h'); all[t] = [c.width, c.height]; } catch (e) { all[t] = 'ERR ' + e.message; } });
                out.all = all;
                return out; }""")
            ok(f'{tag} · mpPNGPalette 옛 forest → 어두운 팔레트', pal.get('bg') == '#0b1220', pal.get('bg'))
            ok(f'{tag} · 사진 저장 4종 + 옛 forest 모두 생성',
               isinstance(pal.get('cv'), list) and len(pal.get('cv')) == 2 and 'err' not in pal
               and all(isinstance(v, list) and v[0] > 100 for v in pal.get('all', {}).values()), pal)

            # 가로 스크롤 0
            sw = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            ok(f'{tag} · 가로 스크롤 0', sw <= 0, sw)
            ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
            ctx.close()

        # ⑤ 기존 입장 세션(이전 빌드 salt 로 유도한 저장 키) — 코드 재입력 없이 열림
        bits = hashlib.pbkdf2_hmac('sha256', CODE.encode('utf-8'), base64.b64decode(OLD_SALT), 100000, 64)
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errs = []
        page.on('console', cons_err(errs))
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        page.goto(URL, wait_until='load')
        page.evaluate("() => localStorage.clear()")
        page.evaluate("(v) => localStorage.setItem('%s', v)" % LS_SESSION, base64.b64encode(bits).decode('ascii'))
        page.reload(wait_until='load')
        page.wait_for_timeout(1800)
        st = page.evaluate("() => ({ locked: document.body.classList.contains('locked'), data: typeof DATA !== 'undefined' && !!DATA, weeks: (typeof ALLW !== 'undefined' && ALLW.length) || 0 })")
        ok('⑤ 이전 빌드 세션 저장값으로 입장 코드 재입력 없이 열림',
           (not st['locked']) and st['data'] and st['weeks'] > 0, st)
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
