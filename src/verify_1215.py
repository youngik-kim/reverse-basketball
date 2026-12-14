# -*- coding: utf-8 -*-
"""리버스 홈페이지 2026-12-15 수정(3·4·5·6·7·9·10번) 검증.

    python3 src/verify_1215.py
    RV_URL=https://youngik-kim.github.io/reverse-basketball/ python3 src/verify_1215.py
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.abspath(os.environ.get('RV_OUT') or os.path.join(SITE, '..', 'screens', 'reverse-1215'))
os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('RV_CODE') or '2020'

URL = os.environ.get('RV_URL')
if not URL:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=SITE)
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    URL = 'http://127.0.0.1:%d/' % httpd.server_address[1]
print('URL:', URL)
TAG = 'live' if os.environ.get('RV_URL') else 'local'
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
    locked = page.evaluate("!!document.querySelector('#gateCode')")
    page.fill('#gateCode', CODE)
    page.click('#gateBtn')
    page.wait_for_timeout(1800)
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
    ok('입장 코드 잠금 유지', login(page))
    ok('데이터 복호화 · 카드 렌더', page.evaluate("!!document.querySelector('#resultCard').innerHTML.length"))

    # ⑤ 상단 여백
    geo = page.evaluate("""() => {
      const g = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {t:Math.round(r.top),b:Math.round(r.bottom),h:Math.round(r.height)}; };
      return { selbar: g('.selbar'), yearbar: g('.yearbar'), jump: g('.jump'), shead: g('#secResult .shead'), sel: g('#weekSel'), nav: g('#prevBtn') };
    }""")
    gaps = {'selbar→yearbar': geo['yearbar']['t'] - geo['selbar']['b'],
            'yearbar→jump': geo['jump']['t'] - geo['yearbar']['b'],
            'jump→shead': geo['shead']['t'] - geo['jump']['b']}
    ok('⑤ 상단 여백 컴팩트(간격 ≤ 12px)', all(v <= 12 for v in gaps.values()), {k: int(v) for k, v in gaps.items()})
    ok('⑤ 셀렉터·화살표 높이 축소(≤36px)', geo['nav']['h'] <= 36 and geo['sel']['h'] <= 36,
       {'nav': geo['nav']['h'], 'sel': geo['sel']['h']})
    page.screenshot(path=os.path.join(OUT, '01-top-%s.png' % TAG))

    # ⑥ 쿼터별 득실차
    page.evaluate("document.querySelector('#secRank').scrollIntoView()")
    page.wait_for_timeout(700)
    page.click('[data-rankcat="qm"]')
    page.wait_for_timeout(450)
    q = page.evaluate("""() => {
      const host = document.querySelector('#qmRows');
      const row = host ? host.querySelector('.qrow') : null;
      if (!row) return null;
      const q4 = row.querySelector('.q4');
      const cells = q4 ? [...q4.querySelectorAll('.qc')] : [];
      return { cells: cells.length, labels: cells.map(c => c.querySelector('em').textContent),
               namePx: getComputedStyle(row.querySelector('.nn')).fontSize,
               valPx: cells[0] ? getComputedStyle(cells[0].querySelector('b')).fontSize : '',
               q4w: q4 ? Math.round(q4.getBoundingClientRect().width) : 0,
               rowW: Math.round(row.getBoundingClientRect().width),
               hidden: document.querySelector('#rankQm').hidden };
    }""")
    ok('⑥ 쿼터 4열 표시', q and q['cells'] == 4 and q['labels'] == ['1Q', '2Q', '3Q', '4Q'], q and q['labels'])
    ok('⑥ 수치가 표 폭을 채움', q and q['rowW'] > 200 and q['q4w'] >= q['rowW'] * 0.88, q and {'q4w': q['q4w'], 'rowW': q['rowW']})
    ok('⑥ 글씨 확대(이름 ≥13px · 수치 ≥13px)',
       q and float(q['namePx'].replace('px', '')) >= 13 and float(q['valPx'].replace('px', '')) >= 13,
       q and {'name': q['namePx'], 'val': q['valPx']})
    page.screenshot(path=os.path.join(OUT, '02-qm-%s.png' % TAG))

    # ⑦ 순위 외 통합
    page.click('[data-rankcat="rate"]')
    page.wait_for_timeout(500)
    r = page.evaluate("""() => {
      const rows = [...document.querySelectorAll('#memberRows .rrow')];
      const outRows = rows.filter(x => x.classList.contains('outl'));
      return { total: rows.length, reg: rows.length - outRows.length, out: outRows.length,
               chips: outRows.map(x => (x.querySelector('.needchip') || {}).textContent || ''),
               rk: outRows.map(x => x.querySelector('.rk').textContent.trim()),
               outBox: !!document.querySelector('#outRows'),
               outHead: [...document.querySelectorAll('.shead h2')].some(h => h.textContent.trim() === '순위 외'),
               count: (document.querySelector('#rankCount') || {}).textContent || '' };
    }""")
    ok('⑦ `순위 외` 별도 박스·머리글 제거', (not r['outBox']) and (not r['outHead']), r)
    ok('⑦ 기준 미달 인원이 같은 표에 이어짐', r['out'] > 0 and r['total'] == r['reg'] + r['out'], {'total': r['total'], 'reg': r['reg'], 'out': r['out']})
    ok('⑦ `+N주` 칩', all(c.strip().startswith('+') for c in r['chips']) and len(r['chips']) > 0, r['chips'])
    ok('⑦ 순번이 이어짐', [int(x) for x in r['rk']] == list(range(r['reg'] + 1, r['total'] + 1)), r['rk'])
    ok('⑦ 순위 요약에 기준 미달', '기준 미달' in r['count'], r['count'])
    page.evaluate("document.querySelector('#memberRows .rrow.outl').scrollIntoView({block:'center'})")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, '03-rank-outsiders-%s.png' % TAG))

    # ⑨ 규칙
    page.click('#tacBtn')
    page.wait_for_timeout(600)
    page.click('[data-tbtab="rules"]')
    page.wait_for_timeout(350)
    rules = page.evaluate("""() => {
      const t = document.querySelector('#tbRuleList').textContent;
      const want = ['자유투 슈터','자유투 라인 진입','노차징 에어리어','실린더','무빙 스크린','바스켓 간섭','U파울','교대 소유권'];
      return { hit: want.filter(w => t.includes(w)) };
    }""")
    ok('⑨ 규칙 8종 추가', len(rules['hit']) == 8, rules['hit'])
    page.fill('#tbRuleQ', '노차징')
    page.wait_for_timeout(250)
    ok('⑨ 규칙 검색', page.evaluate("document.querySelector('#tbRuleList').textContent.includes('노차징')"))
    page.screenshot(path=os.path.join(OUT, '04-rules-%s.png' % TAG))
    page.fill('#tbRuleQ', '')
    page.evaluate("document.querySelector('#tbClose').click()")
    page.wait_for_timeout(400)

    # ⑩ 전환 이력 구조
    hist = page.evaluate("""() => {
      try { return { fn: typeof roleHistoryOf === 'function', keys: Object.keys((typeof DATA !== 'undefined' && DATA.roleHistory) || {}) }; }
      catch (e) { return { err: String(e) }; }
    }""")
    ok('⑩ 전환 이력 스키마·UI 준비', hist.get('fn') is True, hist)
    page.evaluate("openPerson('박광현')")
    page.wait_for_timeout(400)
    prof = page.evaluate("document.querySelector('#mPlay') ? document.querySelector('#mPlay').textContent.slice(0,120) : ''")
    ok('⑩ 개인 카드 가입일·전환 블록 렌더(오류 없음)',
       page.evaluate("(() => { const m=document.querySelector('#modal'); return !!m && !m.hidden && !!document.querySelector('#mPlay'); })()"), prof)
    page.screenshot(path=os.path.join(OUT, '05-profile-%s.png' % TAG))
    page.evaluate("document.querySelector('#modal .x').click()")
    page.wait_for_timeout(250)

    # ④ 경기 진행 진입 토스트
    page.evaluate("mpOpenProgress && (function(){ try { mpOpenProgress(); } catch(e){} })()")
    page.wait_for_timeout(700)
    t = page.evaluate("""() => {
      const vis = e => e ? !e.hidden && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().height > 0 : false;
      const a = document.querySelector('#mpToastEl'), b = document.querySelector('#mpRotToastEl');
      return { pg: !document.querySelector('#pg').hidden, mp: a ? a.textContent : '', mpVis: vis(a), rotVis: vis(b) };
    }""")
    ok('④ 경기 진행 화면 열림', t['pg'])
    ok('④ 진입 토스트 없음', (not t['mpVis']) and (not t['rotVis']), t)
    page.screenshot(path=os.path.join(OUT, '06-match-start-%s.png' % TAG))

    # ③ 매치 프리뷰 긴 설명 접힘 — NOTE가 있는 화면에서 확인
    page.evaluate("""() => { try { mpCloseProgress(); } catch(e){} }""")
    page.wait_for_timeout(400)
    note = page.evaluate("""() => {
      const box = document.querySelector('.note.pvn');
      if (!box) return null;
      const p = box.querySelector('.pvn1'), b = box.querySelector('.pvntog');
      const lh = parseFloat(getComputedStyle(p).lineHeight) || 16;
      return { h: Math.round(p.getBoundingClientRect().height), lh: Math.round(lh), open: box.classList.contains('open'), btn: b ? b.textContent.trim() : '' };
    }""")
    if note is None:
        print('INFO ③ 현재 화면에 NOTE 블록 없음 — pvStaticHtml 경로는 함수 단위로 확인')
        fn = page.evaluate("""() => {
          const html = pvNoteHtml('테스트 문장 하나. 두 번째 문장도 길게 이어집니다.');
          return { has: html.includes('note pvn'), btn: html.includes('상세 기준 보기'), clamp: html.includes('pvn1') };
        }""")
        ok('③ 프리뷰 설명 접기 헬퍼 동작', fn['has'] and fn['btn'] and fn['clamp'], fn)
    else:
        ok('③ 프리뷰 설명 기본 1줄 접힘', note['h'] <= int(note['lh'] * 1.6) and not note['open'], note)

    hs = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ok('가로 스크롤 없음', hs <= 0, hs)
    ok('콘솔/JS 에러 0', not errs, errs[:3])

    ctx2 = br.new_context(viewport={'width': 1280, 'height': 900})
    p2 = ctx2.new_page()
    e2 = []
    p2.on('console', cons_err(e2))
    p2.on('pageerror', lambda e: e2.append('pageerror: ' + str(e)))
    p2.goto(URL, wait_until='load')
    p2.fill('#gateCode', CODE)
    p2.click('#gateBtn')
    p2.wait_for_timeout(1800)
    p2.evaluate("document.querySelector('#secRank').scrollIntoView()")
    p2.wait_for_timeout(600)
    p2.screenshot(path=os.path.join(OUT, '07-desktop-%s.png' % TAG))
    ok('데스크톱 콘솔 에러 0', not e2, e2[:2])
    br.close()


with sync_playwright() as pw:
    run(pw)

bad = [r for r in results if not r[1]]
print('\n%s  %d/%d PASS' % ('✅ ALL PASS' if not bad else '❌ FAIL', len(results) - len(bad), len(results)))
for n, c, e in bad:
    print('  ✗', n, e)
sys.exit(1 if bad else 0)
