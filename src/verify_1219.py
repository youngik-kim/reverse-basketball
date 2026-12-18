# -*- coding: utf-8 -*-
"""2026-12-19 (12주차) 리버스 매치 프리뷰 검증 — 로컬/라이브 공용.

    LD_LIBRARY_PATH="$(cat ../.libs/ldpath.txt)" python3 src/verify_1219.py
    SP_URL=https://youngik-kim.github.io/reverse-basketball/ python3 src/verify_1219.py

검사
  ① 입장 코드 복호화 · 예정 프리뷰 2026-12-19 카드 렌더
  ② 정본 매치 프리뷰 카드 · 2파전 · 12명 (화이트 6 · 블랙 6)
  ③ 팀별 예상 순위(화이트 1위·블랙 2위)와 평균 승률(53.8% · 38.0%)
  ④ 명단 12명 전원 · 팀장(박광현·김영익) · 첫 출전 2명(이창열·허명원) ‘첫 출전’ 배지
  ⑤ 기존 예정 프리뷰 상세에 예상 성적·NOTE(허명원·이창열 무출전 안내) 포함
  ⑥ 콘솔/JS 에러 0 · 가로 스크롤 0
"""
import functools, http.server, io, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 저장소 루트
OUT = os.path.abspath(os.environ.get('SP_OUT') or os.path.join(SITE, '..', 'screens', 'preview-1219'))
os.makedirs(OUT, exist_ok=True)
CODE = os.environ.get('REVERSE_CODE') or '2020'   # 리버스 입장 코드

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
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(extra)[:600]) if extra else ''))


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
    page.wait_for_timeout(2200)


PROBE = """() => {
  const card = document.querySelector('#resultCard .pvcard.mpcard');
  const out = { hasCard: !!card, hasPreview: !!PREVIEW, pvDate: PREVIEW && PREVIEW.date,
                latest: LATEST && LATEST.date };
  if (!card) { out.html = document.querySelector('#resultCard').innerHTML.slice(0, 400); return out; }
  out.badge = (card.querySelector('.pvbadge') || {}).textContent || '';
  out.sub = (card.querySelector('.pvsub') || {}).textContent || '';
  out.week = (document.querySelector('#resWeek') || {}).textContent || '';
  out.teams = [...card.querySelectorAll('.pvteam')].filter(t => !t.closest('details.mporig')).map(t => ({
    team: t.getAttribute('data-team') || ((t.querySelector('.hrow') || {}).textContent || '').includes('화이트') ? '화이트' : '블랙',
    head: (t.querySelector('.hrow') || {}).textContent || '',
    cap: (t.querySelector('.cap') || {}).textContent || '',
    avg: (t.querySelector('.avg') || {}).textContent || '',
    chips: [...t.querySelectorAll('.chip.mpn, .chip')].map(c => ({
      name: [...c.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim(),
      text: c.textContent.trim(),
      html: c.outerHTML.slice(0, 200),
      rate: ((c.querySelector('.mprt') || {}).textContent || '').trim(),
      crown: !!c.querySelector('.st')
    }))
  }));
  const det = card.querySelector('details.mporig');
  out.orig = det ? det.textContent.replace(/\\s+/g, ' ').trim() : '';
  out.note = (card.querySelector('.note') || {}).textContent || '';
  out.docW = document.documentElement.scrollWidth; out.winW = window.innerWidth;
  return out;
}"""


def run(pw):
    br = chrome(pw)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True,
                         user_agent='Mozilla/5.0 (Linux; Android 13; SM-S911N) AppleWebKit/537.36 '
                                    '(KHTML, like Gecko) Chrome/120 Mobile Safari/537.36')
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: None if m.type != 'error' or any(
        x in ((m.location or {}).get('url', '')) for x in ('favicon', 'abacus.'))
        else errs.append(m.text + ' @ ' + (m.location or {}).get('url', '')))
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    login(page)
    ok('① 입장 코드 복호화 · 데이터 로드', page.evaluate("!!(window.DATA || document.querySelector('#resultCard').innerHTML.length > 100)"))

    page.wait_for_timeout(600)
    pr = page.evaluate(PROBE)
    print('probe:', {k: v for k, v in pr.items() if k not in ('teams', 'orig', 'note')})
    ok('① 예정 프리뷰 2026-12-19 · 최신 확정 2026-12-12',
       pr.get('hasPreview') and pr.get('pvDate') == '2026-12-19' and pr.get('latest') == '2026-12-12',
       {'pv': pr.get('pvDate'), 'latest': pr.get('latest')})
    ok('② 정본 매치 프리뷰 카드 · 2파전 · 12명',
       '정본 매치 프리뷰' in pr.get('badge', '') and '2파전' in pr.get('sub', '') and '12명' in pr.get('sub', ''),
       {'badge': pr.get('badge'), 'sub': pr.get('sub')})

    teams = {t['team']: t for t in pr.get('teams', [])}
    w, b = teams.get('화이트'), teams.get('블랙')
    ok('③ 화이트 예상 1위 · 평균 53.8% / 블랙 예상 2위 · 평균 38.0%',
       w and b and '예상 1위' in w['avg'] and '53.8%' in w['avg']
       and '예상 2위' in b['avg'] and '38.0%' in b['avg'],
       {'화이트': w and w['avg'], '블랙': b and b['avg']})
    ok('③ 예상 1위 화이트 표기(카드 요약)', '예상 1위' in pr.get('sub', '') and '화이트' in pr.get('sub', '') and '53.8%' in pr.get('sub', ''), pr.get('sub'))

    wnames = [c['name'] for c in (w or {}).get('chips', [])]
    bnames = [c['name'] for c in (b or {}).get('chips', [])]
    exp_b = ['이정태', '정승혁', '김재민', '김영익', '이승훈', '유근우']
    exp_w = ['변정훈', '박광현', '김준성', '변동훈', '이창열', '허명원']
    ok('④ 블랙 6명 명단 일치', bnames == exp_b, bnames)
    ok('④ 화이트 6명 명단 일치', wnames == exp_w, wnames)
    ok('④ 팀장 박광현(화이트) · 김영익(블랙)',
       w and '박광현' in w['cap'] and any(c['name'] == '박광현' and c['crown'] for c in w['chips'])
       and b and '김영익' in b['cap'] and any(c['name'] == '김영익' and c['crown'] for c in b['chips']),
       {'화이트 cap': w and w['cap'], '블랙 cap': b and b['cap']})
    wrates = {c['name']: c['rate'] for c in (w or {}).get('chips', [])}
    brates = {c['name']: c['rate'] for c in (b or {}).get('chips', [])}
    ok('④ 첫 출전 2명(이창열·허명원) 첫 출전 배지',
       wrates.get('이창열') == '첫 출전' and wrates.get('허명원') == '첫 출전',
       {'이창열': wrates.get('이창열'), '허명원': wrates.get('허명원'), '블랙': brates})
    ok('④ 개인 승률 표시(박광현 60.9% · 이정태 63.2% · 김재민 0.0%)',
       wrates.get('박광현') == '60.9%' and brates.get('이정태') == '63.2%' and brates.get('김재민') == '0.0%',
       {'박광현': wrates.get('박광현'), '이정태': brates.get('이정태'), '김재민': brates.get('김재민')})

    orig = pr.get('orig', '')
    note = pr.get('note', '')
    ok('⑤ 기존 예정 프리뷰 상세 · 예상 성적/NOTE 포함',
       '기존 예정 프리뷰 보기 (2026-12-19)' in orig and '2승 1패 또는 3승 0패' in orig
       and '1승 2패 또는 0승 3패' in orig and '11주차' in orig,
       orig[:260])
    ok('⑤ NOTE 허명원·이창열 리버스 기록 없음 안내 · 6vs6·4명 평균',
       '허명원' in note and '이창열' in note and '11주차' in note
       and '블랙 6명' in note and '화이트 6명' in note and '4명' in note, note[:240])
    ok('⑥ 콘솔/JS 에러 0', not errs, errs[:3])
    ok('⑥ 가로 스크롤 없음(모바일 390)', pr.get('docW', 0) <= pr.get('winW', 0), {'docW': pr.get('docW'), 'winW': pr.get('winW')})

    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, '01-preview-mobile-%s.png' % TAG), full_page=False)
    card = page.query_selector('#resultCard')
    if card:
        card.screenshot(path=os.path.join(OUT, '02-preview-card-mobile-%s.png' % TAG))
    ctx.close()

    ctx2 = br.new_context(viewport={'width': 1280, 'height': 900})
    p2 = ctx2.new_page()
    errs2 = []
    p2.on('console', lambda m: None if m.type != 'error' or any(
        x in ((m.location or {}).get('url', '')) for x in ('favicon', 'abacus.'))
        else errs2.append(m.text))
    p2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
    login(p2)
    p2.wait_for_timeout(600)
    p2.screenshot(path=os.path.join(OUT, '03-preview-desktop-%s.png' % TAG))
    card2 = p2.query_selector('#resultCard')
    if card2:
        card2.screenshot(path=os.path.join(OUT, '04-preview-card-desktop-%s.png' % TAG))
    ok('⑥ 데스크톱 콘솔/JS 에러 0', not errs2, errs2[:3])
    ctx2.close()
    br.close()


with sync_playwright() as pw:
    run(pw)

if httpd:
    httpd.shutdown()
bad = [r for r in results if not r[1]]
print('\n%d/%d PASS' % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
