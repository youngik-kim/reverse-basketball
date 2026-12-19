# -*- coding: utf-8 -*-
"""리버스 홈페이지 2026-12-19 — 2파전 팀 색상(블랙·화이트·형광·레드) ◀ ▶ 변경 검증 (로컬/라이브 공용).

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1219_2p_color.py
    RV_URL=https://youngik-kim.github.io/reverse-basketball/ python3 src/verify_1219_2p_color.py

검사
  ① 입장 salt 유지(이전 빌드와 동일) · 기존 세션 저장값으로 코드 재입력 없이 열림
  ② 매치 프리뷰 편집 2파전 — ◀ ▶ 가 팀 색상(블랙·화이트·형광·레드) 전환, 상대 팀 색 건너뜀 · 중복 0
  ③ 팀 이름 선택지 4색 · 셀렉트로 바꾸면 중복 없이 교환 · 3파전은 ◀ ▶ 가 팀 순서 이동 그대로
  ④ 형광 vs 레드 2파전 저장 → 경기 진행: 점수표 칩·팀 배지·승리팀 점·팀 전적 박스가 형광(tone-l/t-red) 스타일
  ⑤ 휴식 표시 1~4안 형광·레드 톤 (1안 dot.t-lime/t-red · 2~4안 tone-l/tone-r) · 넘침 0
  ⑥ 작전판 2파전이 프리뷰 팀 색(형광·레드)을 따라감 · 3파전 토글 정상 · 레드 토큰 스타일
  ⑦ 사진 저장(PNG) 형광·레드 팀 색으로 생성 · 잉크절약 흑백 구분
  ⑧ 모바일 360×800 · 데스크톱 1280×900 — 콘솔/JS 에러 0 · 가로 스크롤 0
"""
import base64, functools, hashlib, http.server, io, os, re, socketserver, sys, threading, urllib.request
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('RV_OUT') or os.path.join(SITE, '..', 'screens', 'reverse-1219-2p-color'))
os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('RV_CODE') or '2020'   # 리버스 입장 코드
OLD_SALT = '6Hv6mM4Lw0cf90G0arLRJg=='        # 2026-12-19 변경 전(HEAD) index.html 의 salt
LS_SESSION = 'reverse-unlock-v1'
POOL = ['블랙', '화이트', '형광', '레드']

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
        args=['--no-sandbox', '--disable-dev-shm-usage', '--single-process', '--no-zygote', '--disable-gpu'])


def login(page):
    page.goto(URL, wait_until='load')
    page.evaluate("localStorage.clear()")
    page.reload(wait_until='load')
    page.wait_for_timeout(300)
    locked = page.is_visible('#gateCode')
    page.fill('#gateCode', CODE)
    page.click('#gateBtn')
    page.wait_for_timeout(1800)
    return locked


def next_color(teams, slot, d):
    cur = teams[slot]
    opp = teams[1 - slot]
    idx = POOL.index(cur)
    for k in range(1, len(POOL) + 1):
        n = POOL[(idx + d * k) % len(POOL)]
        if n != opp and n != cur:
            return n
    return ''


def names_now(page):
    return page.evaluate("() => MPE ? MPE.teams.map(t => t.team) : null")


def click_arrow(page, slot, d):
    page.evaluate('''(a) => { const b = document.querySelector('#mpModal [data-mpcol="' + a + '"]'); if (b) b.click(); }''',
                  '%d:%d' % (slot, d))
    page.wait_for_timeout(220)


EDITOR = r'''() => {
  const box = document.querySelector('#mpModal');
  const teams = [...box.querySelectorAll('.mpeTeam')];
  const selects = [...box.querySelectorAll('.mpeTeam select[data-mpcolor]')];
  const notes = [...box.querySelectorAll('.tnote')].map(e => e.textContent.replace(/\s+/g, ' ').trim());
  const rule = box.querySelector('#mpTeamRule');
  const arrows = [...box.querySelectorAll('.mpeArrow')].map(b => ({
    col: b.getAttribute('data-mpcol'), mv: b.getAttribute('data-mpmove'),
    lab: b.getAttribute('aria-label'), title: b.getAttribute('title') || '', txt: b.textContent.trim()
  }));
  const modeBtns = [...box.querySelectorAll('#mpMode [data-mpmode]')].map(b => b.textContent.trim() + ':' + b.getAttribute('aria-pressed'));
  return {
    open: !box.hidden,
    modeBtns,
    n: teams.length,
    names: selects.map(s => s.value),
    opts: selects.length ? [...selects[0].options].map(o => o.value) : [],
    arrows,
    nCol: box.querySelectorAll('[data-mpcol]').length,
    nMv: box.querySelectorAll('[data-mpmove]').length,
    notes,
    rule: rule ? rule.textContent.replace(/\s+/g, ' ').trim() : null,
    plead: [...box.querySelectorAll('.plead')].map(e => e.textContent.replace(/\s+/g, ' ').trim()).join(' | '),
    docX: document.documentElement.scrollWidth - innerWidth
  };
}'''

GAME = r'''() => {
  const pg = document.querySelector('#pg');
  if (!pg || pg.hidden) return null;
  const m = MPS;
  const cs = (sel) => { const e = pg.querySelector(sel); if (!e) return null; const s = getComputedStyle(e); return { bg: s.backgroundImage + '|' + s.backgroundColor, color: s.color }; };
  const wrap = pg.querySelector('.pgtblwrap');
  const dots = [...pg.querySelectorAll('.pgtbl .dot, .pgtot .dot, #pgSum .dot')];
  return {
    date: m.date, mode: m.mode, teams: m.teams.map(t => t.team + ':' + t.roster.length),
    chips: [...pg.querySelectorAll('.pggh2 .tm')].map(e => e.textContent.replace(/\s+/g, ' ').trim()),
    chipCls: [...pg.querySelectorAll('.pggh2 .tm')].map(e => e.className),
    chipStyle: [...pg.querySelectorAll('.pggh2 .tm')].map(e => e.getAttribute('style') || ''),
    tmF: cs('.pggh2 .tm.ton-l'), tmR: cs('.pggh2 .tm.ton-r'),
    tnbF: cs('#pgSum .tnb-l'), tnbR: cs('#pgSum .tnb-r'),
    pgs: [...pg.querySelectorAll('#pgSum .pgs')].map(e => ({ txt: e.textContent.replace(/\s+/g, ' ').trim(), cls: e.className, st: e.getAttribute('style') || '' })),
    pgthR: [...pg.querySelectorAll('.pgrshead .pgth .tnb-r')].length,
    pgthL: [...pg.querySelectorAll('.pgrshead .pgth .tnb-l')].length,
    dotRbg: (() => { const e = pg.querySelector('.dot.t-red'); return e ? getComputedStyle(e).backgroundColor : null; })(),
    dotLbg: (() => { const e = pg.querySelector('.dot.t-lime'); return e ? getComputedStyle(e).backgroundColor : null; })(),
    dotR: dots.filter(e => e.classList.contains('t-red')).length,
    dotL: dots.filter(e => e.classList.contains('t-lime')).length,
    tots: [...pg.querySelectorAll('.pgtot')].map(e => ({ txt: e.textContent.replace(/\s+/g, ' ').trim(),
      r: e.querySelectorAll('.dot.t-red').length, l: e.querySelectorAll('.dot.t-lime').length })),
    docX: document.documentElement.scrollWidth - innerWidth,
    wrapX: wrap ? wrap.scrollWidth - wrap.clientWidth : 0,
    pgX: pg.scrollWidth - pg.clientWidth
  };
}'''

REST = r'''() => {
  const pg = document.querySelector('#pg');
  const wrap = pg.querySelector('.pgtblwrap');
  const rest = [...pg.querySelectorAll('.pgtbl .restl')];
  const by = {};
  rest.forEach(e => { const k = e.getAttribute('data-rs') || 'r0'; by[k] = (by[k] || 0) + 1; });
  const bg = (sel) => { const e = pg.querySelector(sel); return e ? getComputedStyle(e).backgroundImage + '|' + getComputedStyle(e).backgroundColor : null; };
  return {
    n: rest.length, by,
    nR0: pg.querySelectorAll('.restl:not([data-rs])').length,
    nR1: pg.querySelectorAll('.restl[data-rs="1"]').length,
    nR2: pg.querySelectorAll('.restl[data-rs="2"]').length,
    nR3: pg.querySelectorAll('.restl[data-rs="3"]').length,
    dotL: pg.querySelectorAll('.pgtbl .restl .dot.t-lime').length,
    dotR: pg.querySelectorAll('.pgtbl .restl .dot.t-red').length,
    chipL: pg.querySelectorAll('.pgtbl .restl .rchip.tone-l').length,
    chipR: pg.querySelectorAll('.pgtbl .restl .rchip.tone-r').length,
    pillL: pg.querySelectorAll('.pgtbl .restl .rpill.tone-l').length,
    pillR: pg.querySelectorAll('.pgtbl .restl .rpill.tone-r').length,
    rowL: pg.querySelectorAll('.pgtbl .restl .rnr.tone-l').length,
    rowR: pg.querySelectorAll('.pgtbl .restl .rnr.tone-r').length,
    none: pg.querySelectorAll('.pgtbl .restl .tone-none').length,
    bgChipL: bg('.pgtbl .restl .rchip.tone-l'), bgChipR: bg('.pgtbl .restl .rchip.tone-r'),
    bgPillL: bg('.pgtbl .restl .rpill.tone-l'), bgPillR: bg('.pgtbl .restl .rpill.tone-r'),
    bgRowL: bg('.pgtbl .restl .rnr.tone-l'), bgRowR: bg('.pgtbl .restl .rnr.tone-r'),
    wrapX: wrap ? wrap.scrollWidth - wrap.clientWidth : 0,
    wrapY: wrap ? wrap.scrollHeight - wrap.clientHeight : 0,
    docX: document.documentElement.scrollWidth - innerWidth
  };
}'''

TB = r'''() => {
  const el = document.querySelector('#tbScreen');
  const toks = [...document.querySelectorAll('#tbToks .tbtok')];
  const vis = toks.filter(e => !e.hasAttribute('hidden'));
  const team = vis.filter(e => !e.classList.contains('ball'));
  const by = {};
  team.forEach(e => { [...e.classList].forEach(c => { if (c !== 'tbtok') by[c] = (by[c] || 0) + 1; }); });
  const sw = (sel) => { const e = document.querySelector(sel); return e ? getComputedStyle(e).backgroundColor : null; };
  return {
    open: !el.hidden, n: vis.length, by, teamNames: (typeof tbTeamNames === 'function' ? tbTeamNames() : null),
    foot: [...document.querySelectorAll('#tbFootTeams i[data-tbteam]')].map(e => e.getAttribute('data-tbteam') + ':' + (e.hidden ? 'h' : 'v')),
    bgL: sw('#tbToks .tbtok.t형광'), bgR: sw('#tbToks .tbtok.t레드'), bgW: sw('#tbToks .tbtok.t화이트'), bgB: sw('#tbToks .tbtok.t블랙'),
    sub: (document.querySelector('#tbSub') || {}).textContent || '',
    docX: document.documentElement.scrollWidth - innerWidth
  };
}'''


def run_view(pw, w, h, mobile, shots):
    tag = '%dx%d' % (w, h)
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    page = ctx.new_page()
    errs = []
    page.on('console', cons_err(errs))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    locked = login(page)
    ok(f'{tag} · 입장 코드 잠금 화면 먼저 표시', locked)
    ok(f'{tag} · 입장 후 페이지 열림', page.evaluate("() => typeof DATA !== 'undefined' && !!DATA && ALLW.length > 0"))

    # ---------- ② 매치 프리뷰 편집 2파전 ----------
    page.click('#mpPreviewBtn')
    page.wait_for_timeout(600)
    st = page.evaluate(EDITOR)
    ok(f'{tag} · 편집 시트 열림 · 2파전 선택', st['open'] and st['n'] == 2 and ('2파전:true' in st['modeBtns']), (st['n'], st['modeBtns']))
    ok(f'{tag} · 2파전 팀 이름 선택지 4색(블랙·화이트·형광·레드)', st['opts'] == POOL, st['opts'])
    ok(f'{tag} · 2파전 카드 ◀ ▶ = 색상 버튼 4개 · 순서 버튼 0', st['nCol'] == 4 and st['nMv'] == 0, (st['nCol'], st['nMv']))
    ok(f'{tag} · 색상 버튼 라벨에 다음 색 안내 · 모두 ◀/▶',
       all(('색상' in (a['lab'] or '')) and ('팀 색상' in (a['title'] or '')) for a in st['arrows'])
       and [a['txt'] for a in st['arrows']].count('◀') == 2 and [a['txt'] for a in st['arrows']].count('▶') == 2, st['arrows'][:2])
    rule2 = st['rule'] or ''
    note1 = st['notes'][0] if st['notes'] else ''
    ok(f'{tag} · 안내 문구 — 2파전 팀 색상(블랙·화이트·형광·레드) ◀ ▶',
       ('팀 색상' in rule2) and ('블랙 · 화이트 · 형광 · 레드' in rule2) and ('건너뜁니다' in rule2)
       and ('블랙 · 화이트 · 형광 · 레드' in note1) and ('색상' in note1) and ('팀 순서 변경' not in note1),
       (rule2, note1))
    ok(f'{tag} · 안내 문구 — plead 에도 2파전 색상 안내', ('◀ ▶' in st['plead']) and ('팀 색상' in st['plead']), st['plead'])
    ok(f'{tag} · 편집 시트 가로 스크롤 0', st['docX'] <= 0, st['docX'])
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-editor-2way-{TAG}.png')

    start = names_now(page)
    # ▶(슬롯0) — 상대 색을 건너뛰고 팔레트의 다음 자유 색
    exp_r = next_color(start, 0, 1)
    click_arrow(page, 0, 1)
    a1 = names_now(page)
    ok(f'{tag} · 슬롯0 ▶ → {start[0]}→{exp_r} (상대 {start[1]} 건너뜀)', a1[0] == exp_r and a1[1] == start[1] and a1[0] != a1[1], (start, a1))
    exp_l = next_color(a1, 0, -1)
    click_arrow(page, 0, -1)
    a2 = names_now(page)
    ok(f'{tag} · 슬롯0 ◀ → 되돌아 {exp_l}', a2[0] == exp_l and a2 == start, (a1, a2))
    # ◀ 와 ▶ 가 서로 다른 자유 색으로 간다(4색 팔레트라 양옆 두 색)
    click_arrow(page, 0, -1)
    a3 = names_now(page)
    exp_l2 = next_color(a2, 0, -1)
    ok(f'{tag} · 슬롯0 ◀ → {exp_l2} (▶의 {exp_r}와 다른 색)', a3[0] == exp_l2 and a3[0] != exp_r and a3 != a2, (a2, a3))

    seq = [(1, 1), (1, 1), (0, 1), (0, 1), (1, -1), (1, -1), (0, -1), (0, -1), (1, 1), (0, -1), (1, -1)]
    bad, nochange, seen = 0, 0, set()
    cur = names_now(page)
    for sl, d in seq:
        exp = list(cur); exp[sl] = next_color(cur, sl, d)
        click_arrow(page, sl, d)
        got = names_now(page)
        if got == cur:
            nochange += 1
        if got != exp or got[0] == got[1] or any(x not in POOL for x in got):
            bad += 1
            print('   ARROW MISMATCH', cur, sl, d, 'exp', exp, 'got', got)
        if got != cur:
            seen.add(tuple(got))
        cur = got
    ok(f'{tag} · ◀ ▶ 11연속 — 매번 바뀜 · 중복/오류 0', bad == 0 and nochange == 0 and len(seen) >= 5, (bad, nochange, sorted(seen)[:8]))
    ok(f'{tag} · 색상 조합 순환(8+ 조합·4색 모두 등장)', len(seen) >= 8 and set(sum([list(x) for x in seen], [])) == set(POOL), sorted(seen))

    # 셀렉트로 팀 색 바꾸기 — 중복 없이 교환
    cur = names_now(page)
    other = cur[1]
    page.select_option('#mpModal .mpeTeam select[data-mpcolor="0"]', other)
    page.wait_for_timeout(300)
    sw = names_now(page)
    ok(f'{tag} · 셀렉트로 상대 색 고르기 — 중복 없이 교환', sw[0] == other and sw[0] != sw[1] and set(sw) == set(cur), (cur, sw))
    page.select_option('#mpModal .mpeTeam select[data-mpcolor="1"]', '레드')
    page.wait_for_timeout(300)
    sw2 = names_now(page)
    ok(f'{tag} · 셀렉트에서 레드 선택 가능 · 중복 0', '레드' in sw2 and sw2[0] != sw2[1], sw2)

    # ---------- ③ 3파전은 기존대로 순서 이동 ----------
    page.click('#mpModal [data-mpmode="3"]')
    page.wait_for_timeout(400)
    st3 = page.evaluate(EDITOR)
    ok(f'{tag} · 3파전 — 카드 3개 · ◀ ▶ 순서 버튼 6개 · 색상 버튼 0',
       st3['n'] == 3 and st3['nMv'] == 6 and st3['nCol'] == 0 and st3['opts'] == ['화이트', '블랙', '형광'], (st3['n'], st3['nMv'], st3['nCol'], st3['opts']))
    ok(f'{tag} · 3파전 안내 — 팀 순서 변경 문구 유지',
       ('팀 순서를 바꿉니다' in (st3['rule'] or '')) and ('팀 순서 변경 가능' in (st3['notes'][0] or '')),
       (st3['rule'], st3['notes'][0]))
    ok(f'{tag} · 3파전 순서 버튼 라벨(팀 앞으로/뒤로)', any('팀 앞으로' in (a['lab'] or '') for a in st3['arrows']) and any('팀 뒤로' in (a['lab'] or '') for a in st3['arrows']), st3['arrows'][:2])
    before3 = names_now(page)
    page.evaluate('''() => { const b = document.querySelector('#mpModal [data-mpmove="1"][data-dir="-1"]'); if (b) b.click(); }''')
    page.wait_for_timeout(300)
    after3 = names_now(page)
    ok(f'{tag} · 3파전 ◀ 눌러 팀 순서 이동', before3 != after3 and sorted(before3) == sorted(after3), (before3, after3))
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-editor-3way-{TAG}.png')

    # ---------- ④ 형광 vs 레드 2파전 저장 → 경기 진행 ----------
    page.click('#mpModal [data-mpmode="2"]')
    page.wait_for_timeout(350)
    page.evaluate('''() => {
      const ns = regularNames();
      MPE.mode = 2; MPE.date = '2026-12-26'; MPE.quarters = 3; MPE.target = 0;
      MPE.teams = [
        { team: '형광', roster: ns.slice(0, 6), cap: ns[0] },
        { team: '레드', roster: ns.slice(6, 13), cap: ns[6] }
      ];
      mpMsg(''); mpRenderEditor();
    }''')
    page.wait_for_timeout(350)
    pre = names_now(page)
    ok(f'{tag} · 저장 전 편집 상태 형광 · 레드', pre == ['형광', '레드'], pre)
    page.click('#mpSaveGo')
    page.wait_for_timeout(1100)
    g = page.evaluate(GAME)
    ok(f'{tag} · 🏀 경기 진행하기 → 2파전 경기 진행 열림', bool(g) and g['mode'] == 2, None if not g else (g['mode'], g['teams']))
    if g:
        ok(f'{tag} · 대진 형광 6명 vs 레드 7명', g['teams'] == ['형광:6', '레드:7'], g['teams'])
        ok(f'{tag} · 점수표 헤더 칩 = 형광 · 레드 (ton-l / ton-r)',
           g['chips'] == ['형광', '레드'] and any('ton-l' in c for c in g['chipCls']) and any('ton-r' in c for c in g['chipCls']),
           (g['chips'], g['chipCls']))
        ok(f'{tag} · 칩 색 변수 --c:var(--c-lime) / var(--c-red)',
           any('--c-lime' in s for s in g['chipStyle']) and any('--c-red' in s for s in g['chipStyle']), g['chipStyle'])
        ok(f'{tag} · 형광·레드 칩 배경 서로 다름 · 레드 틴트 적용', g['tmF'] and g['tmR'] and g['tmF'] != g['tmR'], (g['tmF'], g['tmR']))
        ok(f'{tag} · 팀 전적 박스 배지 .tnb-l / .tnb-r · 명단 머리글 tnb-l·tnb-r',
           g['tnbF'] is not None and g['tnbR'] is not None and g['tnbF'] != g['tnbR'] and g['pgthL'] == 1 and g['pgthR'] == 1,
           (g['tnbF'], g['tnbR'], g['pgthL'], g['pgthR']))
        ok(f'{tag} · 점 색 — t-lime / t-red CSS 적용(빨강 #ff6b6b · 형광 #c8ff3d)',
           g['dotLbg'] == 'rgb(200, 255, 61)' and g['dotRbg'] == 'rgb(255, 107, 107)', (g['dotLbg'], g['dotRbg']))
        ok(f'{tag} · 경기 진행 가로 넘침 0', g['docX'] <= 0 and g['wrapX'] <= 1 and g['pgX'] <= 1, (g['docX'], g['wrapX'], g['pgX']))

        # 점수 입력 — 1G 40:38 형광 승 · 2G 35:42 레드 승 · 3G 48:40 형광 승
        inputs = page.evaluate("() => [...document.querySelectorAll('#pg .pgtbl input.sci')].map(e => ({sc: e.getAttribute('data-sc'), team: e.getAttribute('data-team'), q: e.getAttribute('data-q'), g: e.getAttribute('data-g')}))")
        scores = {
            ('1', '1'): (12, 10), ('1', '2'): (25, 24), ('1', '3'): (40, 38),
            ('2', '1'): (10, 14), ('2', '2'): (20, 26), ('2', '3'): (35, 42),
            ('3', '1'): (14, 12), ('3', '2'): (30, 26), ('3', '3'): (48, 40),
        }
        for idx, it in enumerate(inputs):
            a, b = scores[(it['g'], it['q'])]
            v = a if it['team'] == '형광' else b
            page.locator('#pg .pgtbl input.sci').nth(idx).fill(str(v))
            page.wait_for_timeout(35)
        page.wait_for_timeout(400)
        g = page.evaluate(GAME)
        ok(f'{tag} · 합계 — 1G 형광 승 · 2G 레드 승 · 3G 형광 승',
           len(g['tots']) == 3 and '형광' in g['tots'][0]['txt'] and g['tots'][0]['l'] >= 1 and '레드' in g['tots'][1]['txt'] and g['tots'][1]['r'] >= 1
           and '형광' in g['tots'][2]['txt'] and g['tots'][2]['l'] >= 1, g['tots'])
        ok(f'{tag} · 팀 전적 박스 — 형광 2승 0무 1패 1위 · 레드 1승 0무 2패',
           any('형광' in p['txt'] and '2승 0무 1패' in p['txt'] and '1위' in p['txt'] for p in g['pgs'])
           and any('레드' in p['txt'] and '1승 0무 2패' in p['txt'] for p in g['pgs']), g['pgs'])
        ok(f'{tag} · 전적 박스 클래스 ton-l / ton-r · --c 변수',
           any('ton-l' in p['cls'] and '--c-lime' in p['st'] for p in g['pgs']) and any('ton-r' in p['cls'] and '--c-red' in p['st'] for p in g['pgs']),
           [(p['cls'], p['st']) for p in g['pgs']])
        if shots:
            page.screenshot(path=f'{OUT}/{tag}-game-2p-{TAG}.png')

        # ---------- ⑤ 휴식 표시 1~4안 ----------
        page.click('#pg [data-pg="set"]')
        page.wait_for_timeout(300)
        for i in range(4):
            page.click('[data-pgrest="%d"]' % i)
            page.wait_for_timeout(450)
            page.evaluate("() => { const x = document.querySelector('#pgSettings .pgx'); if (x) x.click(); }")
            page.wait_for_timeout(300)
            r = page.evaluate(REST)
            if i == 0:
                ok(f'{tag} · 휴식 1안 — 9칸 · 형광 dot.t-lime 9 · 레드 dot.t-red 9',
                   r['nR0'] == 9 and r['dotL'] == 9 and r['dotR'] == 9 and r['none'] == 0, (r['by'], r['dotL'], r['dotR']))
            elif i == 1:
                ok(f'{tag} · 휴식 2안 — 9칸 · tone-l 9 · tone-r 9 · 톤 배경 서로 다름',
                   r['nR1'] == 9 and r['chipL'] == 9 and r['chipR'] == 9 and r['none'] == 0 and r['bgChipL'] != r['bgChipR'],
                   (r['by'], r['chipL'], r['chipR'], r['bgChipL'], r['bgChipR']))
            elif i == 2:
                ok(f'{tag} · 휴식 3안 — 9칸 · tone-l 9 · tone-r 9 · 알약 배경 서로 다름',
                   r['nR2'] == 9 and r['pillL'] == 9 and r['pillR'] == 9 and r['none'] == 0 and r['bgPillL'] != r['bgPillR'],
                   (r['by'], r['pillL'], r['pillR'], r['bgPillL'], r['bgPillR']))
            else:
                ok(f'{tag} · 휴식 4안 — 9칸 · tone-l 9 · tone-r 9 · 줄 배경 서로 다름',
                   r['nR3'] == 9 and r['rowL'] == 9 and r['rowR'] == 9 and r['none'] == 0 and r['bgRowL'] != r['bgRowR'],
                   (r['by'], r['rowL'], r['rowR'], r['bgRowL'], r['bgRowR']))
            ok(f'{tag} · 휴식 {i + 1}안 — 표/문서 넘침 0', r['wrapX'] <= 1 and r['wrapY'] <= 1 and r['docX'] <= 0, (r['wrapX'], r['wrapY'], r['docX']))
            if shots and i == 3:
                page.screenshot(path=f'{OUT}/{tag}-game-rest4-{TAG}.png')
            page.click('#pg [data-pg="set"]')
            page.wait_for_timeout(250)
        page.click('[data-pgrest="0"]')
        page.wait_for_timeout(250)
        page.evaluate("() => { const x = document.querySelector('#pgSettings .pgx'); if (x) x.click(); }")
        page.wait_for_timeout(250)

        # ---------- ⑦ 사진 저장(PNG) ----------
        png = page.evaluate('''() => {
          try {
            const a = mpPNGBuild(MPS, PGS, false, null, 'h');
            const b = mpPNGBuild(MPS, PGS, true, 'mid', 'v');
            return { a: [a.width, a.height], b: [b.width, b.height], red: MP_PNG_TEAM['레드'], tone: MP_TONE['레드'] };
          } catch (e) { return { err: String(e) }; }
        }''')
        ok(f'{tag} · 사진 저장 PNG — 컬러·잉크절약 모두 생성', 'err' not in png and png['a'][0] > 100 and png['b'][0] > 100 and png['red'] == '#ff6b6b' and bool(png['tone']), png)

    # ---------- ⑥ 작전판 ----------
    page.click('#pg [data-pg="close"]')
    page.wait_for_timeout(350)
    page.click('#tacBtn')
    page.wait_for_timeout(600)
    tb = page.evaluate(TB)
    ok(f'{tag} · 작전판 열림 · 2파전 팀이 프리뷰 색 형광·레드를 따라감',
       tb['open'] and tb['teamNames'] == ['형광', '레드'] and tb['by'].get('t형광') == 5 and tb['by'].get('t레드') == 5 and tb['n'] == 11,
       (tb['teamNames'], tb['by'], tb['n']))
    ok(f'{tag} · 작전판 하단 범례 — 형광·레드 표시 · 화이트·블랙 숨김',
       '형광:v' in tb['foot'] and '레드:v' in tb['foot'] and '화이트:h' in tb['foot'] and '블랙:h' in tb['foot'], tb['foot'])
    ok(f'{tag} · 레드 토큰 색 #ff5a5a · 형광 토큰 색 #c8ff3d',
       tb['bgR'] == 'rgb(255, 90, 90)' and tb['bgL'] == 'rgb(200, 255, 61)', (tb['bgR'], tb['bgL']))
    if shots:
        page.screenshot(path=f'{OUT}/{tag}-tacboard-2p-{TAG}.png')
    page.click('#tbMode [data-tbmode="3"]')
    page.wait_for_timeout(450)
    tb3 = page.evaluate(TB)
    ok(f'{tag} · 작전판 3파전 토글 — 화이트·블랙·형광 5명씩(16개) · 레드 0',
       tb3['by'].get('t화이트') == 5 and tb3['by'].get('t블랙') == 5 and tb3['by'].get('t형광') == 5 and not tb3['by'].get('t레드') and tb3['n'] == 16,
       (tb3['by'], tb3['n'], tb3['teamNames']))
    page.click('#tbMode [data-tbmode="2"]')
    page.wait_for_timeout(450)
    tb2 = page.evaluate(TB)
    ok(f'{tag} · 작전판 2파전 되돌리기 — 다시 형광·레드', tb2['teamNames'] == ['형광', '레드'] and tb2['by'].get('t형광') == 5 and tb2['by'].get('t레드') == 5, (tb2['teamNames'], tb2['by']))
    page.evaluate("() => { const b = document.querySelector('#tbTabs [data-tbtab=\"def\"]'); if (b) b.click(); }")
    page.wait_for_timeout(350)
    page.evaluate("() => { const b = document.querySelector('[data-tbplace]'); if (b) b.click(); }")
    page.wait_for_timeout(500)
    sub = page.evaluate("() => (document.querySelector('#tbSub') || {}).textContent || ''")
    ok(f'{tag} · 전술 [보드에 배치] — 형광 팀 말로 배치', '형광 팀 말 배치' in sub, sub)
    page.click('#tbClose')
    page.wait_for_timeout(300)

    ok(f'{tag} · 가로 스크롤 0', page.evaluate("() => document.documentElement.scrollWidth - innerWidth") <= 0)
    ok(f'{tag} · 콘솔/JS 에러 0', len(errs) == 0, errs[:3])
    ctx.close()
    br.close()


def main():
    with sync_playwright() as pw:
        # ---- ① salt 확인 + 기존 세션 유지
        if os.environ.get('RV_URL'):
            html = urllib.request.urlopen(URL, timeout=30).read().decode('utf-8', 'replace')
        else:
            html = io.open(os.path.join(SITE, 'index.html'), encoding='utf-8').read()
        m = re.search(r'"salt":"([A-Za-z0-9+/=]+)"', html)
        ok('① 입장 salt 유지(이전 빌드와 동일)', m and m.group(1) == OLD_SALT, m.group(1) if m else None)

        br = chrome(pw)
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
        ok('① 이전 빌드 세션 저장값으로 입장 코드 재입력 없이 열림', (not st['locked']) and st['data'] and st['weeks'] > 0, st)
        ok('① 세션 유지 확인 콘솔 에러 0', len(errs) == 0, errs[:3])
        ctx.close()
        br.close()

        run_view(pw, 1280, 900, False, True)
        run_view(pw, 360, 800, True, True)

    bad = [r for r in results if not r[1]]
    print('\n==== %s %d/%d PASS ====' % (TAG, len(results) - len(bad), len(results)))
    if bad:
        for n, _, e in bad:
            print('  FAIL:', n, e)
        sys.exit(1)


if __name__ == '__main__':
    main()
