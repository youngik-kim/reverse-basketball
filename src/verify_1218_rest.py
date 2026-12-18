# -*- coding: utf-8 -*-
"""리버스 홈페이지 2026-12-18 — 경기 진행 `휴식 표시` ON/OFF · 1~4안 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1218_rest.py
    RV_URL=https://youngik-kim.github.io/reverse-basketball/ python3 src/verify_1218_rest.py

검사
  ① ⚙️ 설정에 `휴식 표시` 행 — `표시 ON/숨김 OFF` 토글 + `1안 기존 / 2안 좌우 / 3안 알약 / 4안 이름`
  ② OFF — 점수칸 위 휴식 줄 0개(숨김), 다시 ON — 복귀
  ③ 1안 기존 — `.restl` 기존 모양 그대로
  ④ 2안 좌우 분리 — `.restl.rs1[data-rs=1]` 팀 칩 2개(왼쪽 화이트 · 오른쪽 블랙), 칸 안 넘침
  ⑤ 3안 컬러 알약 — `.restl.rs2[data-rs=2]` `휴식` 태그 + 알약 2개, 칸 안 넘침
  ⑥ 4안 번호+이름 — `.restl.rs3[data-rs=3]` 두 줄(번호 · 쉬는 선수 이름), 줄마다 넘침 0
  ⑦ 표·문서 가로/세로 넘침 0 (390×844 · 844×390 · 1024×768)
  ⑧ 기기 저장 — 새로고침 후에도 고른 안·ON/OFF 유지
  ⑨ 콘솔/JS 에러 0
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('RV_OUT') or os.path.join(SITE, '..', 'screens', 'reverse-1218-rest'))
os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('RV_CODE') or '2020'   # 리버스 입장 코드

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
    page.fill('#gateCode', CODE)
    page.click('#gateBtn')
    page.wait_for_timeout(1800)


def open_pg(page):
    page.evaluate("() => { const b = document.querySelector('[data-mp-go]'); if (b) b.click(); }")
    page.wait_for_timeout(800)


MEASURE = """() => {
  const pg = document.querySelector('#pg');
  const wrap = pg.querySelector('.pgtblwrap');
  const tbl = wrap.querySelector('.pgtbl');
  const all = [...pg.querySelectorAll('.pgtbl .restl')];
  const rs = all.filter(e => e.getAttribute('data-rs'));
  let overX = 0;
  all.forEach(el => {
    const k = el.getAttribute('data-rs');
    if (k === '1') el.querySelectorAll('.rct').forEach(b => { if (b.clientWidth && b.scrollWidth > b.clientWidth + 1) overX++; });
    else if (k === '2') { if (el.clientWidth && el.scrollWidth > el.clientWidth + 1) overX++; }
    else if (k === '3') { if (el.clientWidth && el.scrollWidth > el.clientWidth + 1) overX++; el.querySelectorAll('.rnr').forEach(b => { if (b.clientWidth && b.scrollWidth > b.clientWidth + 1) overX++; }); }
  });
  const one = all.filter(e => !e.getAttribute('data-rs'));
  const r1 = rs.filter(e => e.getAttribute('data-rs') === '1');
  const r2 = rs.filter(e => e.getAttribute('data-rs') === '2');
  const r3 = rs.filter(e => e.getAttribute('data-rs') === '3');
  return {
    nAll: all.length, nOne: one.length, n1: r1.length, n2: r2.length, n3: r3.length, overX,
    tblX: wrap.scrollWidth - wrap.clientWidth, tblY: Math.max(wrap.scrollHeight - wrap.clientHeight, tbl.scrollHeight - tbl.clientHeight),
    docX: document.documentElement.scrollWidth - innerWidth,
    showTxt: (pg.querySelector('[data-pgrestshow]') || {}).textContent || '',
    pressed: [...pg.querySelectorAll('[data-pgrest]')].map(b => b.getAttribute('aria-pressed')).join(','),
    s1: r1.slice(0, 2).map(e => ({ chips: [...e.querySelectorAll('.rchip')].map(c => c.textContent.replace(/\\s+/g, ' ').trim()), nok: [...e.querySelectorAll('.rchip')].map(c => c.classList.contains('rl-nok')) })),
    s2: r2.slice(0, 2).map(e => ({ tag: (e.querySelector('.rl-tag') || {}).textContent || '', pills: [...e.querySelectorAll('.rpill')].map(p => p.textContent.trim()) })),
    s3: r3.slice(0, 2).map(e => ({ tag: (e.querySelector('.rl-tag') || {}).textContent || '',
      tagBg: (() => { const t = e.querySelector('.rl-tag'); return t ? getComputedStyle(t).backgroundColor : ''; })(),
      mix: [...e.querySelectorAll('.rnr')].every(r => { const a = r.querySelector('.rnn'), b = r.querySelector('.rnm'); return !a || !b || getComputedStyle(a).color === getComputedStyle(b).color; }),
      rows: [...e.querySelectorAll('.rnr')].map(r => r.textContent.trim()) })),
    oneText: one.length ? one[0].textContent.replace(/\\s+/g, ' ').trim() : ''
  };
}"""


def style_checks(tag, m, i):
    """i: 1=1안(기존) 2=2안 3=3안 4=4안"""
    ok(f'{tag} {i}안 · 렌더', m['nOne' if i == 1 else 'n%d' % (i - 1)] == 9, {k: m[k] for k in ('nOne', 'n1', 'n2', 'n3')})
    ok(f'{tag} {i}안 · 칸 안 넘침 0', m['overX'] == 0, m['overX'])
    ok(f'{tag} {i}안 · 표/문서 가로세로 넘침 0', m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0,
       (m['tblX'], m['tblY'], m['docX']))


def run_view(pw, w, h, mobile, shots):
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                         is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    open_pg(page)
    tag = f'{w}×{h}'
    ok(f'{tag} · 경기 진행 열림', page.evaluate("!document.querySelector('#pg').hidden"))

    page.click('#pg [data-pg="set"]')
    page.wait_for_timeout(300)
    row = page.evaluate("""() => { const rs = [...document.querySelectorAll('#pgSettings .pgsrow')].find(r => r.textContent.includes('휴식 표시'));
        return rs ? [...rs.querySelectorAll('button')].map(b => b.textContent.trim()) : null; }""")
    ok(f'{tag} · 설정 `휴식 표시` 행 (토글 + 1~4안)', row == ['표시 ON', '1안 기존', '2안 좌우', '3안 알약', '4안 이름'], row)
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-settings-{TAG}.png')

    m = page.evaluate(MEASURE)
    ok(f'{tag} · 기본 = 표시 ON · 1안(기존)', m['nOne'] == 9 and m['nAll'] == 9 and m['showTxt'] == '표시 ON' and m['pressed'] == 'true,false,false,false',
       (m['nAll'], m['showTxt'], m['pressed']))
    ok(f'{tag} · 1안 기존 문구 유지', '휴식' in m['oneText'] and ('·' in m['oneText']), m['oneText'])
    ok(f'{tag} · 기본 상태 넘침 0', m['tblX'] <= 1 and m['tblY'] <= 1 and m['docX'] <= 0, (m['tblX'], m['tblY'], m['docX']))

    # OFF
    page.click('[data-pgrestshow]')
    page.wait_for_timeout(350)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · OFF — 휴식 줄 0개(숨김)', m['nAll'] == 0 and m['showTxt'] == '숨김 OFF' and m['tblX'] <= 1 and m['tblY'] <= 1,
       (m['nAll'], m['showTxt']))
    if shots:
        page.evaluate("() => { const x = document.querySelector('#pgSettings .pgx'); if (x) x.click(); }")
        page.wait_for_timeout(300)
        page.screenshot(path=f'{OUT}/{tag}-off-{TAG}.png')
        page.click('#pg [data-pg="set"]')
        page.wait_for_timeout(250)
    page.click('[data-pgrestshow]')
    page.wait_for_timeout(300)
    ok(f'{tag} · 다시 ON — 복귀', page.evaluate("document.querySelectorAll('#pg .pgtbl .restl').length") == 9)

    for i in range(4):
        page.click(f'[data-pgrest="{i}"]')
        page.wait_for_timeout(450)
        page.evaluate("() => { const x = document.querySelector('#pgSettings .pgx'); if (x) x.click(); }")
        page.wait_for_timeout(300)
        m = page.evaluate(MEASURE)
        style_checks(tag, m, i + 1)
        if i == 1:
            ok(f'{tag} · 2안 팀 칩 2개(왼쪽 화이트 · 오른쪽 블랙)', all(len(x['chips']) == 2 for x in m['s1']) and m['n1'] == 9, m['s1'])
        if i == 2:
            ok(f'{tag} · 3안 `휴식` 태그 + 알약 2개', all(x['tag'] == '휴식' and len(x['pills']) == 2 for x in m['s2']) and m['n2'] == 9, m['s2'])
        if i == 3:
            ok(f'{tag} · 4안 왼쪽 `휴식` 라벨 + 두 줄(번호 + 이름)', all(x['tag'] == '휴식' and x['tagBg'] in ('rgba(0, 0, 0, 0)', 'transparent') and x['mix'] and len(x['rows']) == 2 and any('\u3131' <= ch <= '\ud7a3' for ch in x['rows'][1]) for x in m['s3']) and m['n3'] == 9, m['s3'])
        if shots:
            page.screenshot(path=f'{OUT}/{tag}-style{i + 1}-{TAG}.png')
        page.click('#pg [data-pg="set"]')
        page.wait_for_timeout(250)

    # ⑧ 기기 저장 — 3안 + ON 으로 두고 새로고침
    page.click('[data-pgrest="2"]')
    page.wait_for_timeout(300)
    page.reload(wait_until='load')
    page.wait_for_timeout(1800)
    open_pg(page)
    page.click('#pg [data-pg="set"]')
    page.wait_for_timeout(250)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · 새로고침 후 3안 유지', m['n2'] == 9 and m['pressed'] == 'false,false,true,false' and m['showTxt'] == '표시 ON', (m['n2'], m['pressed']))
    page.click('[data-pgrestshow]')
    page.wait_for_timeout(300)
    page.reload(wait_until='load')
    page.wait_for_timeout(1800)
    open_pg(page)
    page.click('#pg [data-pg="set"]')
    page.wait_for_timeout(250)
    m = page.evaluate(MEASURE)
    ok(f'{tag} · 새로고침 후 OFF 유지', m['nAll'] == 0 and m['showTxt'] == '숨김 OFF' and m['pressed'] == 'false,false,true,false', (m['nAll'], m['showTxt']))
    page.click('[data-pgrestshow]')
    page.wait_for_timeout(250)
    page.click('[data-pgrest="0"]')
    page.wait_for_timeout(250)

    ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def main():
    with sync_playwright() as pw:
        run_view(pw, 390, 844, True, True)
        run_view(pw, 844, 390, True, True)
        run_view(pw, 1024, 768, False, True)
    bad = [r for r in results if not r[1]]
    print('\n==== %d/%d PASS ====' % (len(results) - len(bad), len(results)))
    if bad:
        for n, _, e in bad:
            print('  FAIL:', n, e)
        sys.exit(1)


if __name__ == '__main__':
    main()
