# -*- coding: utf-8 -*-
"""리버스 웹페이지용 DATA 생성 + 누적 기록 검증 (원본: basketball/reverse-records.md, reverse-guests.md)"""
import json, re, sys, io, os, math, datetime

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)
rec = io.open(ROOT + "/basketball/reverse-records.md", encoding="utf-8").read()
gst = io.open(ROOT + "/basketball/reverse-guests.md", encoding="utf-8").read()

def clean(s):
    return s.replace("**", "").replace("`", "").strip()

def parse_name(cell):
    c = clean(cell)
    captain = "👑" in c
    perfect = "🔥" in c
    name = c.replace("👑", "").replace("🔥", "").strip()
    return name, captain, perfect

def rows(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|") and not re.match(r"^\|[\s\-|]+\|$", line):
            cells = [c.strip() for c in line.strip("|").split("|")]
            out.append(cells)
    return out

# ---------- 정규 / 순위 외 ----------
reg_block = rec.split("## 🏆 정규 순위")[1].split("## ⏳ 순위 외")[0]
out_block = rec.split("## ⏳ 순위 외")[1].split("## 📅 주간 경기 로그")[0]

members = []
for r in rows(reg_block)[1:]:
    name, cap, perf = parse_name(r[1])
    weeks = int(re.search(r"(\d+)주", r[2]).group(1))
    att = float(re.search(r"\(([\d.]+)%\)", r[2]).group(1))
    m = re.search(r"(\d+)승\s*(\d+)패", r[3])
    w, l = int(m.group(1)), int(m.group(2))
    rate = float(clean(r[4]).replace("%", ""))
    lead = None
    lm = re.search(r"(\d+)승\s*(\d+)패\s*\(([\d.]+)%\)", clean(r[5]))
    if lm:
        lead = {"w": int(lm.group(1)), "l": int(lm.group(2)), "rate": float(lm.group(3))}
    members.append(dict(rank=int(clean(r[0])), name=name, weeks=weeks, att=att, w=w, l=l,
                        rate=rate, lead=lead, captain=cap, perfect=perf))

outsiders = []
for r in rows(out_block)[1:]:
    name, cap, perf = parse_name(r[1])
    weeks = int(re.search(r"(\d+)주", r[2]).group(1))
    att = float(re.search(r"\(([\d.]+)%\)", r[2]).group(1))
    m = re.search(r"(\d+)승\s*(\d+)패", r[3])
    w, l = int(m.group(1)), int(m.group(2))
    rate = float(clean(r[4]).replace("%", "%").replace("%", ""))
    lead = None
    lm = re.search(r"(\d+)승\s*(\d+)패\s*\(([\d.]+)%\)", clean(r[5]))
    if lm:
        lead = {"w": int(lm.group(1)), "l": int(lm.group(2)), "rate": float(lm.group(3))}
    note = clean(r[6])
    outsiders.append(dict(rank=clean(r[0]), name=name, weeks=weeks, att=att, w=w, l=l,
                          rate=rate, lead=lead, captain=cap, perfect=perf, note=note))

_am = re.search(r"미출전 정회원 \(\d+명\): (.+)", rec)
absent = [a.strip() for a in _am.group(1).split(",")] if _am else []

# ---------- 게스트 ----------
guests = []
for r in rows(gst.split("## 📊 게스트 누적 전적")[1])[1:]:
    name, _, _ = parse_name(r[1])
    weeks = int(re.search(r"(\d+)주", r[2]).group(1))
    dates = [d.strip() for d in r[3].split(",")]
    w, l = [int(x) for x in re.findall(r"(\d+)승\s*(\d+)패", r[4])[0]] if False else \
           (int(re.search(r"(\d+)승", r[4]).group(1)), int(re.search(r"(\d+)패", r[4]).group(1)))
    rate = float(clean(r[5]).replace("%", ""))
    guests.append(dict(rank=int(clean(r[0])), name=name, weeks=weeks, dates=dates, w=w, l=l, rate=rate))

# ---------- 로스터(등번호·신장·포지션·플레이 장단점) ----------
# basketball/reverse-roster.md — 「이름 | 신장 | 등번호 | 포지션 | 비고」 표. 계속 추가되는 파일이므로
# 헤더 이름으로 열을 찾아 읽습니다. 신발사이즈·정회원 가입일·장점·단점(strengths/weaknesses) 열을 나중에 덧붙여도 자동으로 인식되며,
# 등록된 선수만 height(cm)·number·position·join·strengths·weaknesses 필드를 붙이고, 미등록 선수는 필드 없이 둡니다.
ROSTER_PATH = ROOT + "/basketball/reverse-roster.md"
POSITIONS = ("PG", "SG", "SF", "PF", "C")
EMPTY_VALS = ("", "-", "—", "–", "없음", "n/a", "N/A", "x", "X")

def parse_position(cell):
    """'PF/SF' -> 'PF/SF'. 적힌 순서를 그대로 보존하고, 허용 포지션만 남깁니다."""
    raw = clean(cell).upper().replace(" ", "").replace(",", "/").replace("ㆍ", "/")
    picked = []
    for t in raw.split("/"):
        if t in POSITIONS and t not in picked:
            picked.append(t)
    return "/".join(picked)

def col_index(header, *keys):
    """헤더셀에 keys 중 하나가 들어 있는 열 번호(없으면 None)."""
    for i, cell in enumerate(header):
        c = clean(cell).lower()
        for k in keys:
            if k.lower() in c:
                return i
    return None

def parse_joindate(cell):
    """'2024-03-15' / '2024.03.15' / '24.03.15' → 'YYYY-MM-DD'. 읽을 수 없으면 None.
    리버스는 2026년 시작 팀이라 두 자리 연도는 20YY로 읽습니다."""
    s = clean(cell)
    m = re.search(r"(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})", s)
    if not m:
        m2 = re.search(r"(\d{2})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,2})", s)
        if not m2:
            return None
        y, mo, d = 2000 + int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
    else:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        dt = datetime.date(y, mo, d)
    except ValueError:
        return None
    return dt.isoformat()

roster = {}
roster_list = []          # reverse-roster.md 표 순서 그대로 (로스터 탭 표기용 — 정보가 비어 있어도 포함)
if os.path.isfile(ROSTER_PATH):
    rrows = rows(io.open(ROSTER_PATH, encoding="utf-8").read())
    cols = {"name": 0, "height": 1, "number": 2, "position": 3,
            "shoe": None, "join": None, "strengths": None, "weaknesses": None}
    data_rows = rrows
    for i, r in enumerate(rrows):
        if clean(r[0]) in ("이름", "선수", "성명"):
            ni = col_index(r, "이름", "선수", "성명")
            cols = {
                "name": 0 if ni is None else ni,
                "height": col_index(r, "신장", "키"),
                "number": col_index(r, "등번호", "번호"),
                "position": col_index(r, "포지션", "position"),
                "shoe": col_index(r, "신발", "shoe"),
                "join": col_index(r, "가입일", "가입", "join"),
                "strengths": col_index(r, "장점", "강점", "strengths"),
                "weaknesses": col_index(r, "단점", "약점", "weaknesses"),
            }
            data_rows = rrows[i + 1:]
            break
    seen = set()
    for r in data_rows:
        if len(r) < 2:
            continue
        def cell(key):
            i = cols.get(key)
            return clean(r[i]) if i is not None and i < len(r) else ""
        name = cell("name")
        if not name or name in seen:
            continue
        seen.add(name)
        hm = re.search(r"(\d+(?:\.\d+)?)", cell("height"))
        nm = re.search(r"(\d+)", cell("number"))
        info = {}
        if hm:
            hv = float(hm.group(1))
            info["height"] = int(hv) if hv.is_integer() else hv
        if nm:
            info["number"] = int(nm.group(1))
        pos = parse_position(cell("position"))
        if pos:
            info["position"] = pos
        # 신발사이즈(mm, 선택) — '280mm' / '280' 모두 숫자만 읽습니다.
        sm = re.search(r"(\d{3})", cell("shoe"))
        if sm:
            info["shoe"] = int(sm.group(1))
        # 정회원 가입일(선택, YYYY-MM-DD) — 적혀 있을 때만 필드를 넣습니다.
        jd = parse_joindate(cell("join"))
        if jd:
            info["join"] = jd
        # 장점·단점은 선택 항목: 값이 있을 때만 필드를 넣습니다.
        for key in ("strengths", "weaknesses"):
            v = cell(key)
            if v not in EMPTY_VALS:
                info[key] = v
        if info:
            roster[name] = info
        # 로스터 탭에는 표에 있는 선수를 빠짐없이 싣습니다(키·번호·포지션이 비어 있어도).
        roster_list.append(dict(name=name, **info))
for p in members + outsiders + guests:
    p.update(roster.get(p["name"], {}))

# 로스터 구분(정규 / 순위 외 / 미출전) — 기록지 기준으로 붙입니다.
_reg = {p["name"] for p in members}
_out = {p["name"] for p in outsiders}
_abs = set(absent)
for r in roster_list:
    n = r["name"]
    r["group"] = "정규" if n in _reg else ("순위 외" if n in _out else ("미출전" if n in _abs else "정회원"))
    r["role"] = "member"
REGULAR_TOTAL = len(members) + len(outsiders) + len(absent)
print("로스터 등록", len(roster), "명:", ", ".join(
    f"{n} #{v.get('number', '-')} {v.get('height', '-')}cm {v.get('position', '-')}"
    for n, v in roster.items()) or "없음")

# ---------- 주간 로그 ----------
week_blocks = re.split(r"### ", rec.split("## 📅 주간 경기 로그")[1])[1:]
weeks = []
for b in week_blocks:
    head, body = b.split("\n", 1)
    dm = re.match(r"(\d{4}-\d{2}-\d{2}) \(토\) (.+?)(?: — (.+))?$", head.strip())
    date, title, venue = dm.group(1), dm.group(2), (dm.group(3) or "부천JW스포츠센터")
    no_leader = "(팀장 없음)" in title
    standings = []
    for part in [p.strip() for p in re.search(r"\*\*최종 순위\*\*: (.+)", body).group(1).split(" / ")]:
        sm = re.match(r"(\d)위\s*(\S+?)\((\d+)승(?:\s*\d+무)?\s*(\d+)패(?:,\s*`?\*([^)`]+)`?)?\)", part)
        standings.append(dict(pos=int(sm.group(1)), team=sm.group(2), w=int(sm.group(3)),
                              l=int(sm.group(4)), cap=(sm.group(5) or "").strip()))
    games = []
    for part in [p.strip() for p in re.search(r"\*\*스코어\*\*: (.+)", body).group(1).split(" / ")]:
        gm = re.match(r"(\S+)\s+(\d+):(\d+)\s+(\S+)", part)
        games.append(dict(a=gm.group(1), as_=int(gm.group(2)), b=gm.group(4), bs=int(gm.group(3))))
    rosters = {}
    for team, names in re.findall(r"([가-힣]+)\(([^)]+)\)", re.search(r"\*\*명단\*\*: (.+)", body).group(1)):
        rosters[team] = [n.strip().replace("`", "").replace("*", "") for n in names.split("·")]
    note = ""
    nm = re.search(r"\*\*비고\*\*: (.+)", body)
    if nm:
        note = nm.group(1).strip()
    # 회차별 경기 영상(선택) — `- **유튜브**: https://...` 또는 `- **경기 영상**: https://...`
    youtube = None
    ym = re.search(r"\*\*(?:유튜브|경기 영상)\*\*: (\S+)", body)
    if ym:
        youtube = ym.group(1).strip()
    # 쿼터별 점수(선택) — `- **쿼터**: 형광 vs 화이트 — 1Q 13:2 · 2Q 33:8 · 3Q 41:25 / ...`
    #   원본 기록지에 쿼터 점수가 있는 회차만 들어갑니다(누적 점수 그대로 표기).
    quarters = []
    qm = re.search(r"\*\*쿼터\*\*: (.+)", body)
    if qm:
        for part in [x.strip() for x in qm.group(1).split(" / ")]:
            mm = re.match(r"(\S+)\s+vs\s+(\S+)\s+—\s+(.+)", part)
            if not mm:
                continue
            qs = []
            for seg in [x.strip() for x in mm.group(3).split("·")]:
                sm2 = re.match(r"(\d)Q\s+(\d+):(\d+)", seg)
                if sm2:
                    qs.append([int(sm2.group(1)), int(sm2.group(2)), int(sm2.group(3))])
            if qs:
                quarters.append(dict(a=mm.group(1), b=mm.group(2), qs=qs))
    # 전적 예외(선택) — 한 주에 일부 경기만 뛰었거나(조기퇴근) 경기 중 팀을 옮긴 선수
    #   `- **전적 예외**: 이름 — 1G·2G 화이트(조기퇴근) / 이름 — 1G·2G 블랙 · 3G 화이트(팀 변경)`
    #   경기 번호(1G…)와 그 경기에 뛴 팀을 읽어 승·패를 직접 셉니다 → {이름: {w, l, games:[[번호, 팀],…], note}}
    partial = {}
    pm = re.search(r"\*\*전적 예외\*\*: (.+)", body)
    if pm:
        for part in [x.strip() for x in pm.group(1).split(" / ")]:
            pname = clean(part.split("—")[0])
            pgs = []
            for gm_ in re.finditer(r"((?:\dG(?:·\dG)*))\s*(화이트|블랙|형광)", part):
                for gn in re.findall(r"(\d)G", gm_.group(1)):
                    pgs.append([int(gn), gm_.group(2)])
            pw = pl = 0
            for gn, tm in pgs:
                g_ = games[gn - 1]
                mine, opp = (g_["as_"], g_["bs"]) if g_["a"] == tm else (g_["bs"], g_["as_"])
                if mine > opp:
                    pw += 1
                else:
                    pl += 1
            partial[pname] = dict(w=pw, l=pl, games=pgs,
                                  note=clean(part.split("—", 1)[1]) if "—" in part else "")
    _wk = dict(date=date, title=title, venue=venue, noLeader=no_leader, youtube=youtube,
               standings=standings, games=games, rosters=rosters, note=note, quarters=quarters)
    if partial:
        _wk["partial"] = partial
    weeks.append(_wk)

weeks.sort(key=lambda x: x["date"], reverse=True)

# ---------- 집계 기간·정규 순위 기준 ----------
# 주차 로그에서 자동 산출합니다 — 9주면 40% = 3.6 → 올림 4주.
TOTAL_WEEKS = len(weeks)
PERIOD_END = weeks[0]["date"] if weeks else "2026-11-28"
MIN_WEEKS = max(1, math.ceil(TOTAL_WEEKS * 40 / 100))

# ---------- 출석부 예외 (부상) ----------
# `모든 이름: 시작일` — 시작일 주차부터 "경기 결과지에 그 이름이 다시 나오기 전까지" 출석부에 '부'(부상)로
# 표시하고 구간 합계도 '불' 대신 '부'로 셉니다. 다시 나온 주차부터는 자동으로 해제됩니다.
# 원본은 basketball/reverse-records.md 의 `## 🚑 부상 명단` 한 곳입니다.
#   `- **이름** — **2026-11-28 주차부터 부상** ...` 형식의 줄에서 이름·시작일을 읽습니다.
#   (빌드 스크립트에 선수 실명을 적지 않기 위해 기록지에서 파싱합니다)
ATT_INJ_FROM = {}
_ib = rec.split("## 🚑 부상 명단")[1].split("\n## ")[0] if "## 🚑 부상 명단" in rec else ""
for _line in _ib.splitlines():
    _m = re.match(r"-\s*\*\*(.+?)\*\*.*?(\d{4}-\d{2}-\d{2})\s*주차부터", _line)
    if _m:
        ATT_INJ_FROM[_m.group(1).strip()] = _m.group(2)
ATT_STATUS = [
    {"id": "in", "label": "출석", "short": "출"},
    {"id": "out", "label": "불참", "short": "불"},
    {"id": "inj", "label": "부상", "short": "부"},
]
ATT_OVERRIDE = {}


def _att_played(name, wk):
    return any(name in (names or []) for names in (wk.get("rosters") or {}).values())


for _nm, _from in ATT_INJ_FROM.items():
    _ret = next((w["date"] for w in sorted(weeks, key=lambda x: x["date"])
                 if w["date"] >= _from and _att_played(_nm, w)), None)
    for w in weeks:
        if w["date"] < _from:
            continue
        if _ret and w["date"] >= _ret:
            continue
        if _att_played(_nm, w):
            continue
        ATT_OVERRIDE.setdefault(w["date"], {})[_nm] = "inj"
# ---------- 출석부 예외 (참석 · 경기 미출전) ----------
# 경기 출전 명단(로스터)에 없어도 현장에 나온 정회원은 출석부에 '출'(참석)로 남깁니다.
#   `{날짜: {이름: 상태}}` — 상태는 ATT_STATUS 의 id('in'·'out'·'inj').
#   그 주차 결과지가 등록되어 출석부에 열이 생기면, 로스터에 없는 이름이라도 이 값이 우선합니다.
#   (경기에는 안 뛰었지만 출석부에는 참석으로 기록해야 하는 날에만 한 줄 추가 — 끝난 주차는 지우지 않습니다)
ATT_PLAN = {
    "2026-12-12": {"김영익": "in"},
}
for _d, _m in ATT_PLAN.items():
    ATT_OVERRIDE.setdefault(_d, {}).update(_m)
if ATT_OVERRIDE:
    print("출석부 예외 표기:", ATT_OVERRIDE)

# ---------- 검증: 주차별 로스터로 개인 전적 재계산 ----------
def label(d):
    return d[5:7] + "/" + d[8:10]

errors = []
calc = {}
week_detail = {}
for wk in weeks:
    twl = {s["team"]: (s["w"], s["l"]) for s in wk["standings"]}
    for pn in (wk.get("partial") or {}):
        if not any(pn in names for names in wk["rosters"].values()):
            errors.append(f"전적 예외 {pn}: {wk['date']} 명단에 없음")
    for team, names in wk["rosters"].items():
        for nm in names:
            c = calc.setdefault(nm, {"w": 0, "l": 0, "weeks": []})
            ov = (wk.get("partial") or {}).get(nm)
            rw, rl = (ov["w"], ov["l"]) if ov else (twl[team][0], twl[team][1])
            c["w"] += rw
            c["l"] += rl
            detail = {"date": wk["date"], "label": label(wk["date"]), "team": team,
                      "tw": rw, "tl": rl}
            if team in [s["team"] for s in wk["standings"] if s["cap"] == nm]:
                detail["cap"] = True
            week_detail.setdefault(nm, []).append(detail)

for p in members + outsiders:
    c = calc.get(p["name"])
    if not c:
        errors.append("미출전? " + p["name"]); continue
    if (c["w"], c["l"]) != (p["w"], p["l"]):
        errors.append(f"{p['name']}: 표 {p['w']}-{p['l']} vs 계산 {c['w']}-{c['l']}")
    if len(c["weeks"]) if False else len(week_detail[p["name"]]) != p["weeks"]:
        errors.append(f"{p['name']}: 주차수 {p['weeks']} vs 계산 {len(week_detail[p['name']])}")
for g in guests:
    c = calc.get(g["name"])
    if not c:
        errors.append("게스트 미출전? " + g["name"]); continue
    if (c["w"], c["l"]) != (g["w"], g["l"]):
        errors.append(f"게스트 {g['name']}: 표 {g['w']}-{g['l']} vs 계산 {c['w']}-{c['l']}")

# 정규 / 순위 외 구분이 참여율 40%(올림) 기준과 맞는지
for p in members:
    if p["weeks"] < MIN_WEEKS:
        errors.append(f"정규 {p['name']}: {p['weeks']}주 < 기준 {MIN_WEEKS}주")
for p in outsiders:
    if p["weeks"] >= MIN_WEEKS:
        errors.append(f"순위 외 {p['name']}: {p['weeks']}주 >= 기준 {MIN_WEEKS}주 (정규로 올려야 함)")

print("정규", len(members), "순위외", len(outsiders), "게스트", len(guests), "주차", len(weeks))
print("등번호·신장·포지션 포함 선수:", [p["name"] for p in members + outsiders + guests
                              if "number" in p or "height" in p or "position" in p] or "없음")
print("플레이 장점·단점 포함 선수:", [p["name"] for p in members + outsiders + guests
                                if "strengths" in p or "weaknesses" in p] or "없음")
print("검증 오류:", errors if errors else "없음")

# 순위 검증 (2026-12-12 규칙): ① 승률 내림차순 ② 같은 승률이면 그 기간에 더 많이 출전한(주수가 많은) 선수 우선
#  ③ 1·2차까지 같으면 공동 순위로 적고 다음 순위를 건너뜁니다(예: 1·1·1·4). 이름순은 표시 순서만 정합니다.
sorted_check = sorted(members, key=lambda p: (-p["rate"], -p["weeks"], p["name"]))
_ranks, _prev, _prev_rank = [], None, 0
for _i, _p in enumerate(sorted_check, 1):
    _k = (round(_p["rate"], 1), _p["weeks"])
    _r = _prev_rank if _prev == _k else _i
    _ranks.append(_r)
    _prev, _prev_rank = _k, _r
_rank_ok = _ranks == [p["rank"] for p in sorted_check]
print("순위 규칙(승률→출전 주수→공동 순위) 일치:", _rank_ok)
if not _rank_ok:
    print("  표:", [(p["name"], p["rank"]) for p in sorted_check])
    print("  계산:", list(zip([p["name"] for p in sorted_check], _ranks)))

# 예정 경기 프리뷰 — 주차별로 하나씩 쌓아 두는 목록입니다(PREVIEWS).
#  · 결과지가 없는(=아직 치르지 않은) 가장 마지막 날짜 → data.preview 로 화면 '경기 결과' 자리에 표시
#  · 결과지가 들어온 날짜 → 그 주차 카드에 preview 로 붙어 '주간 결과 이력'에 경기 전 예상이 보존됩니다.
#  다음 주차 프리뷰가 확정되면 이 목록에 새 항목을 추가하고, 지난 항목은 지우지 마세요(비교 이력).
#  이 값은 누적 승률·순위(PERIOD/members/outsiders/guests)에 포함되지 않습니다.
PREVIEWS = [
 dict(
    date="2026-12-19",
    label="2026-12-19 (예정 · 12주차 프리뷰)",
    title="매치 프리뷰 & 승률 예상",
    venue="부천JW스포츠센터",
    note="아직 치르지 않은 경기이므로 승률·순위·누적 집계는 2026-12-12(11주차) 확정 기준을 그대로 유지합니다. 이번 주는 2파전(블랙 6명 · 화이트 6명)이고, 평균 승률은 블랙 6명 전원, 화이트는 리버스 기록이 없는 2명(이창열·허명원)을 빼고 4명의 11주 확정 개인 승률 단순 평균입니다.",
    teams=[
        dict(team="블랙", cap="김영익", avg=38.0, expected="1승 2패 또는 0승 3패", note="이정태 63.2% 최고 · 김재민 0.0% 최저",
             roster=["이정태", "정승혁", "김재민", "김영익", "이승훈", "유근우"]),
        dict(team="화이트", cap="박광현", avg=53.8, expected="2승 1패 또는 3승 0패", note="박광현 60.9% · 변정훈 57.1% 상위 · 이창열·허명원 리버스 첫 출전(무출전)",
             roster=["변정훈", "박광현", "김준성", "변동훈", "이창열", "허명원"]),
    ],
 ),
 dict(
    date="2026-12-12",
    label="2026-12-12 (예정 · 11주차 프리뷰)",
    title="매치 프리뷰 & 승률 예상",
    venue="부천JW스포츠센터",
    note="아직 치르지 않은 경기이므로 승률·순위·누적 집계는 2026-12-05(10주차) 확정 기준을 그대로 유지합니다. 이번 주는 2파전(블랙 7명 · 화이트 7명)이고, 평균 승률은 블랙 7명 전원, 화이트는 리버스 기록이 없는 1명(이신효)을 빼고 6명의 10주 확정 개인 승률 단순 평균입니다.",
    teams=[
        dict(team="블랙", cap="나윤", avg=53.5, expected="2승 1패 또는 3승 0패", note="나윤 77.8% 최고 · 정민규 21.4% 최저",
             roster=["정민규", "박광현", "이정태", "김현민", "김도현", "나윤", "김영수"]),
        dict(team="화이트", cap="변정훈", avg=51.7, expected="1승 2패 또는 2승 1패", note="이승훈 64.3% · 변정훈 61.1% 상위 · 이신효 리버스 첫 출전(무출전)",
             roster=["변정훈", "신지우", "정승혁", "심호길", "변동훈", "이신효", "이승훈"]),
    ],
 ),
 dict(
    date="2026-12-05",
    label="2026-12-05 (예정 · 10주차 프리뷰)",
    title="매치 프리뷰 & 승률 예상",
    venue="부천JW스포츠센터",
    note="아직 치르지 않은 경기이므로 승률·순위·누적 집계는 2026-11-28(9주차) 확정 기준을 그대로 유지합니다. 평균 승률은 각 팀 기록 보유 선수의 9주 확정 개인 승률 단순 평균입니다.",
    teams=[
        dict(team="화이트", cap="김도현", avg=49.3, expected="1승 1패 또는 2승 0패", note="김재민 이번 시즌 기록 없음",
             roster=["박광현", "조성현", "김재민", "김도현", "김영익"]),
        dict(team="형광", cap="김준성", avg=44.0, expected="1승 1패", note="",
             roster=["고건우", "김준성", "변동훈", "유동훈", "유근우"]),
        dict(team="블랙", cap="김현민", avg=40.0, expected="0승 2패 또는 1승 1패", note="나윤·변정훈 승률 상위 — 이변 시 1승",
             roster=["정민규", "변정훈", "김현민", "정승혁", "나윤", "김영수"]),
    ],
 ),
 dict(
    date="2026-11-28",
    label="2026-11-28 (예정 · 9주차 프리뷰)",
    title="매치 프리뷰 & 승률 예상",
    venue="부천JW스포츠센터",
    note="아직 치르지 않은 경기이므로 승률·순위·누적 집계는 2026-11-21(8주차) 확정 기준을 그대로 유지합니다. 평균 승률은 각 팀 기록 보유 선수의 8주 확정 개인 승률 단순 평균입니다.",
    teams=[
        dict(team="형광", cap="박광현", avg=53.7, expected="2승 0패 또는 1승 1패", note="최정범 첫 출전",
             roster=["박광현", "김준성", "심호길", "김현준", "최정범"]),
        dict(team="화이트", cap="유동훈", avg=51.3, expected="1승 1패 또는 2승 0패", note="",
             roster=["변정훈", "정승혁", "유동훈", "나윤", "김영익"]),
        dict(team="블랙", cap="고건우", avg=41.3, expected="0승 2패", note="이변 시 1승",
             roster=["정민규", "고건우", "조성현", "김재호", "김영수"]),
    ],
 ),
]

# 프리뷰를 '경기 전 예상' 순위와 함께 고정(이력으로 남을 때 그대로 보존)
for _pv in PREVIEWS:
    _pv["teams"].sort(key=lambda t: -t["avg"])
    for _i, _t in enumerate(_pv["teams"], 1):
        _t["predPos"] = _i

weeks_by_date = {w["date"]: w for w in weeks}
PENDING = None
for _pv in sorted(PREVIEWS, key=lambda x: x["date"]):
    if _pv["date"] in weeks_by_date:
        _pv["archived"] = True
        weeks_by_date[_pv["date"]]["preview"] = _pv
    else:
        PENDING = _pv

print("프리뷰:", [(p["date"], "이력" if p.get("archived") else "예정") for p in PREVIEWS],
      "· 정회원 총", REGULAR_TOTAL, "명 · 로스터", len(roster_list), "명")

# 연도별 분기 — weeks[].year · weekNo (연도별 보기 기준값, 새 해 자동 추가)
years = sorted({w["date"][:4] for w in weeks if w.get("date")})
_wn = {}
for w in sorted(weeks, key=lambda x: x.get("date") or ""):
    if not w.get("date"):
        continue
    y = w["date"][:4]
    _wn[y] = _wn.get(y, 0) + 1
    w["year"], w["weekNo"] = y, _wn[y]
print("연도:", ", ".join(f"{y} {_wn[y]}주차" for y in years))

# ⑩ 정회원·게스트 전환 이력(정본에서 확인된 것만)
ROLE_HISTORY = {}

data = dict(
    team="리버스", teamEn="REVERSE", venue="부천JW스포츠센터",
    years=years,
    preview=PENDING,
    roster=roster_list,
    rosterMeta=dict(total=len(roster_list), regular=REGULAR_TOTAL,
                    ranked=len(members), outsiders=len(outsiders), absent=len(absent)),
    period=dict(start="2026-10-03", end=PERIOD_END, weeks=TOTAL_WEEKS),
    criteria=dict(minRate=40, minWeeks=MIN_WEEKS, totalWeeks=TOTAL_WEEKS,
                  tiebreak=["참석(출전) 주수", "공동 순위"],
                  text=f"전체 경기 수 40% 이상 참여자 정규 순위 집계 ({TOTAL_WEEKS}주 중 {MIN_WEEKS}주 이상) · 동률이면 더 많이 출전한 선수 우선, 그것까지 같으면 공동 순위"),
    members=members, outsiders=outsiders, absent=absent, guests=guests, weeks=weeks,
    # 2026-12-15 ⑩ 정회원↔게스트 전환 이력 — 정본에서 확인된 인원만 넣습니다.
    #   지금은 리버스 기록(reverse-records.md·reverse-guests.md·reverse-roster.md)에
    #   전환일이 남아 있는 회원이 없어 비어 있습니다. 확인되면 아래 형식으로 추가하세요.
    #   예) roleHistory={"이름": [dict(date="2026-12-19", to="정회원", frm="게스트", note="4주 출전 뒤 승격")]},
    roleHistory=ROLE_HISTORY,
    attendance=dict(status=ATT_STATUS, override=ATT_OVERRIDE),
    leaders=[dict(name=p["name"], **p["lead"]) for p in members + outsiders if p["lead"]],
)
json_text = json.dumps(data, ensure_ascii=False, indent=1)
# build_site.py 는 src/data.json 을 우선 읽는다 → 두 경로 모두 최신으로 유지
for path in (SITE + "/src/data.json", SITE + "/data.json"):
    io.open(path, "w", encoding="utf-8").write(json_text)
print("저장 완료:", "src/data.json, data.json")
