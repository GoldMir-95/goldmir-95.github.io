#!/usr/bin/env python3
"""094-A 원신·명조·붕괴 스타레일 전용 리딤 코드 페이지 — 정적·계약 검증 (빌드 후 실행)

    python3 tests/094a/test_coupon_pages_094a.py

검증 범위
  A. 공용 데이터(nexa-shared-data.js) 원본 검증 — 유효(공식 확인) / 미확인 / 만료 분리
  B. 만료 경계 — 정확 시각(KST)·날짜만(KST 자정)·검증 코드·확인 중 코드, JS(quickjs)와 같은 판정
  C. 기준일(신선도)·공식 URL·지역 표기 규칙
  D. 쿠폰 페이지 레코드·템플릿 계약
  E. 빌드 산출물(임시 연결 빌드 필요) — 고유 H1·제목·설명·canonical·OG·JSON-LD·sitemap·검색 색인·내부 링크·카드 정합
  F. 유효 코드 0개일 때의 정직한 빈 상태(정적 렌더)
  G. HTML 태그 짝(check_build.TagChecker)
"""
from __future__ import annotations

import copy
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402
import coupon_pages as cp  # noqa: E402
import check_build as cb  # noqa: E402

KST = timezone(timedelta(hours=9))
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = CONFIG["site_origin"].rstrip("/")
SITE = builder.Site(ORIGIN)

passed = 0
failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def kst(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone(KST)


DATA = cp.load_shared_data()
NOW = cp.parse_verified_at(DATA["verified_at"])
VERIFIED_MS = NOW.timestamp() * 1000.0


def by_code(game: str, code: str) -> dict:
    for rec in DATA["active"] + DATA["expired"]:
        if rec["g"] == game and rec["code"] == code:
            return rec
    raise KeyError(code)


# =========================================================================== #
# A. 공용 데이터 원본 검증
# =========================================================================== #
# 총량은 만료 전환 상태로 판정한다 — PJ2KEBRAYSRM 전환 후 39/38, 10M1NTRNR(2026-12-31 만료)
# 전환(205-A)까지 적용되면 38/39. 날짜 경계 전후 어느 상태에서도 같은 총합(77)을 검증한다.
_10m_active = any(c["code"] == "10M1NTRNR" for c in DATA["active"])
_exp_totals = (39, 38) if _10m_active else (38, 39)
check(f"A1 데이터 원본 로드 — ACTIVE {_exp_totals[0]} · EXPIRED {_exp_totals[1]}"
      f" (10M1NTRNR {'ACTIVE' if _10m_active else 'EXPIRED'})",
      (len(DATA["active"]), len(DATA["expired"])) == _exp_totals,
      f"{len(DATA['active'])}/{len(DATA['expired'])}")
try:
    cp.validate_shared_data(DATA)
    ok = True
except Exception as exc:  # noqa: BLE001
    ok = False
    print(exc)
check("A2 데이터 계약 검사 통과 (코드 형식·중복·src·note·reward·만료 형식)", ok)

EXPECT = {
    "genshin": {"valid": 7, "unconf": 13, "expired": 15},  # 119-A: IVYY41SS212I 미검증 추가(12→13) · 196-A: PJ2KEBRAYSRM 만료 전환(유효 8→7·만료 14→15)
    "wuwa": {"valid": 1, "unconf": 1, "expired": 6},
    "starrail": {"valid": 6, "unconf": 4, "expired": 11},  # 103-A: 101-A STARRAILZZERO 공식 추가(5→6) · 119-A: 5A5VAMGNBAV3 추가(3→4)
}
PARTS = {g: cp.partition_codes(DATA, g, NOW) for g in cp.COUPON_GAMES}
for g, exp in EXPECT.items():
    got = {k: len(PARTS[g][k]) for k in exp}
    check(f"A3 {g} 점검 시각 기준 분류 유효/미확인/만료 {exp['valid']}/{exp['unconf']}/{exp['expired']}",
          got == exp, str(got))

for g in cp.COUPON_GAMES:
    valid_ids = {f"{c['g']}:{c['code']}" for c in PARTS[g]["valid"]}
    unconf_ids = {f"{c['g']}:{c['code']}" for c in PARTS[g]["unconf"]}
    exp_ids = {f"{c['g']}:{c['code']}" for c in PARTS[g]["expired"]}
    all_ids = {f"{c['g']}:{c['code']}" for c in DATA["active"] + DATA["expired"] if c["g"] == g}
    check(f"A4 {g} 세 목록은 겹치지 않고 전체 코드를 한 번씩 덮는다",
          not (valid_ids & unconf_ids) and not (valid_ids & exp_ids) and not (unconf_ids & exp_ids)
          and (valid_ids | unconf_ids | exp_ids) == all_ids)
    check(f"A4b {g} 유효 목록은 classify == official_active 만",
          all(cp.classify_code(c, NOW) == "official_active" for c in PARTS[g]["valid"]))
    check(f"A4c {g} 미확인 목록에 official_active 없음",
          all(cp.classify_code(c, NOW) != "official_active" for c in PARTS[g]["unconf"]))
    check(f"A5 {g} 미검증·확인 중 코드가 유효 목록에 없음",
          not any(cp.classify_code(c, NOW) in ("unverified", "verifying_expiry") for c in PARTS[g]["valid"]))

audit = cp.audit_shared_data(DATA)
print(f"  · 검증 리포트: 공식 표기·공식 URL 동시 확인이 안 된 '공식 확인' 코드 {len(audit['official_without_explicit_basis'])}건 / "
      f"제보(미검증) 코드에 출처 만료일이 있는 항목 {len(audit['reported_with_expiry'])}건")
# A6: 미확인 코드의 만료 표기는 데이터에 있는 날짜에서만 나온다 — 날짜가 없으면 '만료일 미정'·'확인 중', 임의 기간 없음
for _g in cp.COUPON_GAMES:
    for _c in PARTS[_g]["unconf"]:
        _info = cp.expiry_info(_c, NOW)
        _has_date = cp.parse_exact(_c) is not None or bool(cp.date_only_of(_c))
        if not _has_date:
            ok_lbl = _info["label"] == "만료일 미정" or (_c.get("verify") and _info["label"] == "사용 가능 여부 확인 중")
            check(f"A6 {_g}:{_c['code']} 날짜 없는 미확인 코드는 만료일을 지어내지 않는다", ok_lbl, str(_info))
        else:
            src_date = str(_c.get("expireAt") or _c.get("expireDate") or _c.get("ends") or "")[:16]
            check(f"A6b {_g}:{_c['code']} 미확인 코드 만료 표기는 데이터 날짜에서 나온다",
                  src_date[:10] in (_info["dateLabel"] or ""))

tampered = copy.deepcopy(DATA)
tampered["active"][0]["src"] = ""
try:
    cp.validate_shared_data(tampered)
    caught = False
except ValueError:
    caught = True
check("A7 데이터 계약 위반(src 없음)을 조용히 넘기지 않음", caught)

tampered2 = copy.deepcopy(DATA)
tampered2["active"].append(copy.deepcopy(DATA["active"][0]))
try:
    cp.validate_shared_data(tampered2)
    caught2 = False
except ValueError:
    caught2 = True
check("A7b 같은 게임·코드 중복을 조용히 넘기지 않음", caught2)

# =========================================================================== #
# B. 만료 경계 (Python) + JS(quickjs) 파리티
# =========================================================================== #
ts = by_code("genshin", "TSARITSASCALLTOARMS")
check("B1 TSARITSASCALLTOARMS 만료 1초 전(00:58:59 KST)은 유효",
      cp.classify_code(ts, kst("2027-01-16T00:58:59+09:00")) == "official_active")
check("B1b 만료 정각(00:59:00 KST)부터 만료",
      cp.classify_code(ts, kst("2027-01-16T00:59:00+09:00")) == "expired")
check("B1c 1분 뒤도 만료",
      cp.classify_code(ts, kst("2027-01-16T01:00:00+09:00")) == "expired")
info = cp.expiry_info(ts, kst("2027-01-15T23:59:00+09:00"))
check("B2 정확 시각 코드의 표기는 KST — '2027-01-16 00:59' + 남은 시간",
      info["tier"] == "exact" and info["dateLabel"] == "2027-01-16 00:59" and info["label"].endswith("남음")
      and info["urgency"] == "urgent", str(info))
info_exp = cp.expiry_info(ts, kst("2027-01-16T00:59:00+09:00"))
check("B2b 만료 정각 expiryInfo.expired True · label 만료됨",
      info_exp["expired"] is True and info_exp["label"] == "만료됨" and info_exp["dateLabel"] == "2027-01-16 00:59")

# 날짜만 있는 코드의 경계 판정은 전환 전 상태(s=official)로 검증한다 — 실제 기록은
# 196-A 로 s=dead 가 돼 시점과 무관하게 expired 이므로, 합성 복사본으로 되돌린다.
pj = dict(by_code("genshin", "PJ2KEBRAYSRM"), s="official")
i_before = cp.expiry_info(pj, kst("2026-12-28T23:59:59+09:00"))
check("B3 날짜만 있는 코드(2026-12-29) 전날 23:59:59 → D-1·내일, 유효",
      cp.classify_code(pj, kst("2026-12-28T23:59:59+09:00")) == "official_active"
      and i_before["dday"] == 1 and i_before["label"] == "내일 만료 예정 · 시각 미공지", str(i_before))
i_day = cp.expiry_info(pj, kst("2026-12-29T00:00:00+09:00"))
check("B3b 당일 00:00 KST → dday 0·오늘, 아직 유효(시각 미공지)",
      cp.classify_code(pj, kst("2026-12-29T00:00:00+09:00")) == "official_active"
      and i_day["dday"] == 0 and i_day["label"] == "오늘 만료 예정 · 시각 미공지" and i_day["urgency"] == "urgent")
check("B3c 당일 23:59:59 KST 까지 유효", cp.classify_code(pj, kst("2026-12-29T23:59:59+09:00")) == "official_active")
check("B3d 다음 날 00:00 KST 부터 만료", cp.classify_code(pj, kst("2026-12-30T00:00:00+09:00")) == "expired")

i_d2 = cp.expiry_info(pj, kst("2026-12-27T00:00:00+09:00"))
check("B4 D-2 부터 urgent(48시간 이내)", i_d2["urgency"] == "urgent" and i_d2["dday"] == 2, str(i_d2))
i_d8 = cp.expiry_info(pj, kst("2026-12-21T00:00:00+09:00"))
check("B4b D-8 은 urgency 없음(D-7 부터 soon)", i_d8["urgency"] == "" and i_d8["dday"] == 8, str(i_d8))

# 10M1NTRNR(포켓몬 · reported · 날짜만 2026-12-31): 전환 전 기록 상태로 경계 검증 —
# 12-31 23:59:59 KST 까지 미검증(활성 목록), 2027-01-01 00:00 KST 부터 만료 분류.
_10m = dict(by_code("pokemon", "10M1NTRNR"), s="reported")
check("B5a 10M1NTRNR 2026-12-31 23:59:59 KST 까지 unverified(만료 아님)",
      cp.classify_code(_10m, kst("2026-12-31T23:59:59+09:00")) == "unverified"
      and cp.expiry_info(_10m, kst("2026-12-31T00:00:00+09:00"))["dday"] == 0)
check("B5b 10M1NTRNR 2027-01-01 00:00 KST 부터 expired",
      cp.classify_code(_10m, kst("2027-01-01T00:00:00+09:00")) == "expired")

ys = by_code("genshin", "YSUQJBOHAYII")
check("B5 제보(미검증) 코드도 만료일을 지나면 만료로 빠진다",
      cp.classify_code(ys, kst("2027-02-12T23:59:59+09:00")) == "unverified"
      and cp.classify_code(ys, kst("2027-02-13T00:00:00+09:00")) == "expired")

for g, code in (("genshin", "CDOF4X83H7X2"), ("wuwa", "DVME2MOHOQJT"), ("starrail", "5S6ZHRWTDNJB")):
    check(f"B6 확인 중 코드 {code} 는 verifying_expiry(유효 아님)",
          cp.classify_code(by_code(g, code), NOW) == "verifying_expiry" and cp.classify_code(by_code(g, code), NOW) != "official_active")
check("B7 만료 확정(s=dead) 기록은 항상 expired",
      all(cp.classify_code(c, NOW) == "expired" for c in DATA["expired"]))

gs = by_code("genshin", "GENSHINGIFT")
check("B8 만료일 없는 상시 코드는 '만료일 미정'(기간을 지어내지 않음)",
      cp.expiry_info(gs, NOW)["tier"] == "unknown" and cp.expiry_info(gs, NOW)["label"] == "만료일 미정")

# --- JS(nexa-shared-data.js) 와 같은 판정인지 그리드 비교 ---
try:
    import quickjs
except ImportError:
    quickjs = None
check("B9 quickjs 사용 가능", quickjs is not None)
if quickjs is not None:
    ctx = quickjs.Context()
    ctx.eval((ROOT / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8"))
    grid = [
        "2026-12-21T16:00:00+09:00", "2026-12-23T14:58:57+09:00", "2026-12-28T00:00:00+09:00",
        "2026-12-29T00:00:00+09:00", "2026-12-29T23:59:59+09:00", "2026-12-30T00:00:00+09:00",
        "2026-12-30T23:59:59+09:00", "2026-12-31T00:00:00+09:00", "2027-01-15T23:59:00+09:00",
        "2027-01-16T00:58:59+09:00", "2027-01-16T00:59:00+09:00", "2027-02-12T23:59:59+09:00",
        "2027-02-13T00:00:00+09:00", "2030-01-01T00:00:00+09:00",
    ]
    js = ctx.eval(
        "(function(dates){var out={};var codes=NEXA_CODES.active.concat(NEXA_CODES.expired);"
        "dates.forEach(function(ds){var d=new Date(ds);codes.forEach(function(c){"
        "if(['genshin','wuwa','starrail'].indexOf(c.g)<0)return;"
        "var k=ds+'|'+c.g+':'+c.code;"
        "out[k]={st:NEXA_CODES.classifyCodeStatus(c,d),info:NEXA_CODES.expiryInfo(c,d)};});});"
        "return JSON.stringify(out);})(" + json.dumps(grid) + ")")
    js_out = json.loads(js)
    mism = []
    fields = ("tier", "label", "detail", "dday", "urgency", "expired", "verify", "dateLabel")
    for ds in grid:
        now = kst(ds)
        for rec in DATA["active"] + DATA["expired"]:
            if rec["g"] not in cp.COUPON_GAMES:
                continue
            key = f"{ds}|{rec['g']}:{rec['code']}"
            jsr = js_out.get(key)
            py_st = cp.classify_code(rec, now)
            py_info = cp.expiry_info(rec, now)
            if jsr is None:
                mism.append((key, "missing"))
                continue
            if jsr["st"] != py_st:
                mism.append((key, "state", jsr["st"], py_st))
            for f in fields:
                if jsr["info"].get(f) != py_info.get(f):
                    mism.append((key, f, jsr["info"].get(f), py_info.get(f)))
    check(f"B9 파이썬 판정 == JS NEXA_CODES 판정 (코드 {sum(1 for c in DATA['active'] + DATA['expired'] if c['g'] in cp.COUPON_GAMES)}종 × 시각 {len(grid)}개)",
          not mism, str(mism[:5]))

# =========================================================================== #
# C. 기준일·공식 URL·지역 표기
# =========================================================================== #
check("C1 GENSHINGIFT 기준일 = 메모의 마지막 확인일(12-23)",
      cp.code_basis(gs, VERIFIED_MS, DATA["verified_at"])["date"] == "2026-12-23")
check("C1b 2026HYFXOXO(만료 기록) 기준일 = 12-11 공개일",
      cp.code_basis(by_code("starrail", "2026HYFXOXO"), VERIFIED_MS, DATA["verified_at"])["date"] == "2026-12-11")
check("C1c 날짜 범위(12-16~12-21)만 있는 메모는 날짜로 쓰지 않는다",
      cp.note_date_ms("기간은 12-16~12-21 입니다") is None)
check("C1d '12-16 공식 X 게시' 는 기준일 12-16",
      cp.code_basis({"note": "12-16 공식 X 게시 · 만료일 미표기"}, VERIFIED_MS, DATA["verified_at"])["date"] == "2026-12-16")
b_none = cp.code_basis({"note": "날짜 없는 메모"}, VERIFIED_MS, DATA["verified_at"])
check("C2 메모에 날짜가 없으면 점검 시각(2026-12-21 16:00)을 기준일로",
      b_none["kind"] == "dataset" and b_none["date"] == "2026-12-21" and "16:00" in b_none["text"], str(b_none))
b0 = {"ms": VERIFIED_MS, "date": "2026-12-21", "kind": "note", "text": "", "title": ""}
check("C3 기준일에서 정확히 7일은 확인 필요 아님(> 7일부터)",
      cp.is_code_stale(b0, NOW + timedelta(days=7)) is False
      and cp.is_code_stale(b0, NOW + timedelta(days=7, seconds=1)) is True)
check("C4 공식 URL 판별 — hoyoverse·kurogames·elementagames 만 공식",
      cp.is_official_code_url("https://genshin.hoyoverse.com/ko/news/detail/167688") is True
      and cp.is_official_code_url("https://hsr.hoyoverse.com/gift") is True
      and cp.is_official_code_url("https://wutheringwaves.kurogames.com/") is True
      and cp.is_official_code_url("https://gachafeed.moe/ko/hsr/codes/") is False
      and cp.is_official_code_url("https://game8.co/games/Genshin-Impact/archives/642585") is False)
rg = cp.region_label(gs)
check("C5 지역 표기 — 메모에 지역 제한 표기가 없으면 '지역 제한 표기 없음'",
      rg["text"] == "지역 제한 표기 없음" and rg["noted"] is False)
check("C5b 메모에 지역 표기가 있으면 그대로 드러낸다",
      cp.region_label({"note": "전 세계 공용 · 계정당 1회"})["text"] == "전 세계 공용"
      and cp.region_label({"note": "아시아 서버 교환 사례"})["noted"] is True)

check("C6 공식 교환 URL — 원신/스타레일은 ?code= 자동 입력, 명조는 붙이지 않음",
      cp.redeem_url(DATA["games"], "genshin", "GENSHINGIFT") == "https://genshin.hoyoverse.com/ko/gift?code=GENSHINGIFT"
      and cp.redeem_url(DATA["games"], "starrail", "OMEGA") == "https://hsr.hoyoverse.com/gift?code=OMEGA"
      and cp.redeem_url(DATA["games"], "wuwa", "WUTHERINGGIFT") == "https://wutheringwaves.kurogames.com/")

# =========================================================================== #
# D. 레코드·템플릿 계약
# =========================================================================== #
RECORDS = cp.coupon_page_records(SITE)
check("D1 레코드 3개 — /codes/genshin/ · /codes/wuwa/ · /codes/starrail/",
      [r["url"] for r in RECORDS] == ["/codes/genshin/", "/codes/wuwa/", "/codes/starrail/"], str([r["url"] for r in RECORDS]))
check("D1b abs_url · html_rel · lang · updated",
      all(r["abs_url"] == ORIGIN + r["url"] and r["html_rel"] == f"codes/{r['game']}/index.html"
          and r["lang"] == "ko" and r["updated"] == DATA["verified_date"] for r in RECORDS))
for r in RECORDS:
    exp = EXPECT[r["game"]]
    check(f"D1c {r['game']} 레코드 counts = {exp}", r["counts"]["valid"] == exp["valid"]
          and r["counts"]["unconf"] == exp["unconf"] and r["counts"]["expired"] == exp["expired"], str(r["counts"]))
check("D2 H1 3개 서로 다르고 게임 이름 + '리딤 코드' 포함",
      len({r["h1"] for r in RECORDS}) == 3 and all("리딤 코드" in r["h1"] for r in RECORDS),
      str([r["h1"] for r in RECORDS]))
check("D2b title 3개 서로 다르고 사이트 전체 기존 제목과 겹치지 않음(레코드 기준)",
      len({r["title"] for r in RECORDS}) == 3 and all(len(r["title"]) <= 70 for r in RECORDS))
check("D2c description 3개 서로 다르고 180자 이하",
      len({r["description"] for r in RECORDS}) == 3 and all(8 < len(r["description"]) <= 180 for r in RECORDS),
      str([len(r["description"]) for r in RECORDS]))
check("D2d og:image 는 게임 허브 타이틀 카드(/assets/img/og/<game>.jpg)",
      all(r["og_image"] == f"{ORIGIN}/assets/img/og/{r['game']}.jpg" for r in RECORDS),
      str([r["og_image"] for r in RECORDS]))

TEMPLATE_TEXT = cp.TEMPLATE.read_text(encoding="utf-8")
check("D3 템플릿에 자리표시자 [[CP:...]] 형식만 있고 남는 {{ }} 없음",
      "{{CP:" in TEMPLATE_TEXT and not re.search(r"\{\{(?!CP:)", TEMPLATE_TEXT))
check("D3b 템플릿은 공용 통계·GA4·인증 스니펫을 직접 넣지 않는다(모듈이 주입)",
      "googletagmanager" not in TEMPLATE_TEXT and "google-site-verification" not in TEMPLATE_TEXT)
check("D3c 템플릿에 giscus/댓글 안내 없음",
      all(x not in TEMPLATE_TEXT for x in ("giscus", "nx-comments", "GitHub Discussions")))

# =========================================================================== #
# E. 빌드 산출물 (임시 연결 빌드 필요)
# =========================================================================== #
missing_pages = [r["html_rel"] for r in RECORDS if not (DIST / r["html_rel"]).exists()]
check("E1 dist에 쿠폰 페이지 3개가 있다 (임시 연결 빌드 필요 — 아래 안내)",
      not missing_pages,
      "없음: " + ", ".join(missing_pages) + " — build.py main()에 register_coupon_pages(site) 임시 연결 후 build --clean")
if missing_pages:
    print(f"\n결과: {passed} passed · {failed} failed (dist 산출물 검사는 건너뜀 — 쿠폰 연결 빌드가 필요합니다)")
    raise SystemExit(1)

ALL_HTML = {p.relative_to(DIST).as_posix(): p.read_text(encoding="utf-8") for p in DIST.rglob("*.html")}


def _uniq_value(raw: str, pattern: str) -> str:
    m = re.search(pattern, raw)
    return m.group(1) if m else ""


all_titles: dict[str, str] = {}
all_descs: dict[str, str] = {}
for rel, raw in ALL_HTML.items():
    t = _uniq_value(raw, r"<title>([^<]+)</title>")
    if t:
        all_titles.setdefault(t, rel)
    d = _uniq_value(raw, r'<meta name="description" content="([^"]+)"')
    if d:
        all_descs.setdefault(d, rel)

for r in RECORDS:
    rel = r["html_rel"]
    raw = (DIST / rel).read_text(encoding="utf-8")
    g = r["game"]
    url = f"{ORIGIN}{r['url']}"
    check(f"E2 {g} <h1> 이 정확히 1개이고 고유하다",
          len(re.findall(r"<h1[ >]", raw)) == 1 and f"<em>{cp.PAGE_CONFIG[g]['game_label']}</em> 리딤 코드</h1>" in raw)
    check(f"E2b {g} title·description 고유",
          all_titles.get(r["title"]) == rel and all_descs.get(r["description"]) == rel,
          f"title={all_titles.get(r['title'])} desc={all_descs.get(r['description'])}")
    check(f"E2c {g} canonical == og:url == {url}",
          f'<link rel="canonical" href="{url}" />' in raw and f'<meta property="og:url" content="{url}" />' in raw)
    check(f"E2d {g} hreflang ko + x-default -> canonical",
          f'<link rel="alternate" hreflang="ko" href="{url}" />' in raw
          and f'<link rel="alternate" hreflang="x-default" href="{url}" />' in raw)
    check(f"E2e {g} og:image = {r['og_image']} (+ alt·width·height·twitter)",
          f'<meta property="og:image" content="{r["og_image"]}" />' in raw
          and 'property="og:image:width" content="1200"' in raw and 'property="og:image:height" content="630"' in raw
          and f'<meta property="og:image:alt" content="' in raw
          and f'<meta name="twitter:title" content="{cp._esc(r["title"])}" />' in raw
          and f'<meta name="twitter:image" content="{r["og_image"]}" />' in raw)
    check(f"E2f {g} manifest·RSS·favicon·브랜드 로고 2종",
          f'href="/manifest.webmanifest"' in raw and 'application/rss+xml' in raw
          and '/assets/img/brand/favicon-32.png' in raw
          and '/assets/img/brand/nexa-logo-light.png' in raw and '/assets/img/brand/nexa-logo-dark.png' in raw
          and 'nx-brand-mark" aria-hidden="true">N<' not in raw)
    check(f"E2g {g} robots index + AdSense 운영 호스트 가드 로더/메타",
          'name="robots" content="index,follow' in raw
          and 'google-adsense-account" content="ca-pub-5619557886268899"' in raw
          and f"location.hostname==='{builder.ADSENSE_PROD_HOST}'" in raw
          and 'adsbygoogle.js?client=ca-pub-5619557886268899' in raw)
    check(f"E2h {g} 남은 자리표시자·giscus 없음",
          not re.search(r"\{\{[^}]+\}\}", raw) and all(x not in raw for x in ("giscus", "nx-comments", "<!--CP:GAME-LINKS-->")))
    check(f"E2i {g} JSON-LD 파싱·dateModified=updated·WebApplication url=canonical",
          (lambda ld: ld["@graph"][0].get("dateModified") == r["updated"] and ld["@graph"][0].get("url") == url
           and ld["@graph"][1]["itemListElement"][-1]["item"] == url)(json.loads(_uniq_value(raw, r'<script type="application/ld\+json">(.*?)</script>'))))
    faq_ld = json.loads(_uniq_value(raw, r'<script type="application/ld\+json">(.*?)</script>'))
    faq_nodes = [n for n in faq_ld["@graph"] if n["@type"] == "FAQPage"]
    visible = re.sub(r'<script type="application/ld\+json">.*?</script>', "", raw, flags=re.S)
    qs = [q["name"] for q in faq_nodes[0]["mainEntity"]]
    check(f"E2j {g} FAQPage 1개 · 질문 5개가 화면에도 그대로 보인다",
          len(faq_nodes) == 1 and len(qs) == 5 and all(q in visible for q in qs))
    # 태그 짝 (check_build.TagChecker)
    parser = cb.TagChecker(rel)
    parser.feed(raw)
    tag_errs = list(parser.finish())
    check(f"E2k {g} HTML 태그 짝·구조 정상", not tag_errs, str(tag_errs[:3]))
    # 내부 링크 대상 존재 (check_build.check_internal_links)
    before = len(cb.errors)
    cb.check_internal_links(rel, raw)
    link_errs = cb.errors[before:]
    del cb.errors[before:]
    check(f"E2l {g} 내부 링크·에셋 경로 대상이 실제로 있다", not link_errs, str(link_errs[:5]))

# --- sitemap ---
sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
for r in RECORDS:
    block = re.search(r"<url>\s*<loc>" + re.escape(r["abs_url"]) + r"</loc>(.*?)</url>", sm, re.S)
    ok = bool(block) and f"<lastmod>{r['updated']}</lastmod>" in block.group(1) \
        and f'hreflang="ko" href="{r["abs_url"]}"' in block.group(1) \
        and f'hreflang="x-default" href="{r["abs_url"]}"' in block.group(1)
    check(f"E3 {r['game']} sitemap 등록 — lastmod={r['updated']} · hreflang ko/x-default", ok)
locs = re.findall(r"<loc>([^<]+)</loc>", sm)
check("E3b sitemap 에 쿠폰 페이지 loc 가 각각 1번씩만 있다",
      all(locs.count(r["abs_url"]) == 1 for r in RECORDS) and len(locs) == len(set(locs)))

# --- 검색 색인 ---
hub = (DIST / "ko" / "index.html").read_text(encoding="utf-8")
m_idx = re.search(r'<meta name="search-index" content="([^"]+)">', hub)
idx_path = DIST / m_idx.group(1).lstrip("/") if m_idx else None
idx = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path and idx_path.exists() else {}
entries = idx.get("entries") or []
for r in RECORDS:
    hit = [e for e in entries if e.get("url") == r["url"]]
    ok = (len(hit) == 1 and hit[0].get("kind") == "tool" and hit[0].get("cat") == "tool"
          and hit[0].get("slug") == "codes" and hit[0].get("lang") == "ko"
          and hit[0].get("title") == r["h1"] and hit[0].get("updated") == r["updated"]
          and bool(hit[0].get("keys")) and (DIST / r["html_rel"]).exists())
    check(f"E4 {r['game']} 검색 색인 항목 1개 — kind/cat=tool · url={r['url']}", ok,
          str(hit[:1]))

# --- 허브 내부 링크(유입) ---
codes_hub = (DIST / "codes" / "index.html").read_text(encoding="utf-8")
check("E5 /codes/ 허브에 게임별 페이지 링크 카드 3개가 주입됐다",
      codes_hub.count('data-cp-game-links="1"') == 1
      and all(f'href="{r["url"]}"' in codes_hub for r in RECORDS))
check("E5b /codes/ 허브에 자리표시자·원본 링크 카드가 남지 않았다",
      "<!--CP:GAME-LINKS-->" not in codes_hub)
for r in RECORDS:
    raw = (DIST / r["html_rel"]).read_text(encoding="utf-8")
    others = [o["url"] for o in RECORDS if o["game"] != r["game"]]
    g = r["game"]
    hub_path = "/" + cp.PAGE_CONFIG[g]["hub"] + "/"
    need = others + ["/codes/", f"/codes/?game={g}", hub_path, "/my/", "/calendar/"]
    check(f"E5c {g} 페이지 내부 링크 — 다른 게임 2개·통합 센터·게임 허브·MY·캘린더",
          all(f'href="{p}"' in raw or f"{p}" in raw and f'href="{p}"' in raw for p in need),
          str([p for p in need if f'href="{p}"' not in raw]))
# 유입 링크 수 (check_seo_uniqueness 와 같은 규칙)
inbound = {r["abs_url"]: 0 for r in RECORDS}
for rel, raw in ALL_HTML.items():
    if f"codes/{r['game']}/index.html" in rel:
        continue
    for href in re.findall(r'href="(/[^"]*)"', raw):
        target = ORIGIN + href.split("#")[0].split("?")[0]
        if target in inbound:
            inbound[target] += 1
check("E5d 쿠폰 페이지 3개 모두 내부 링크 유입이 1개 이상(고아 아님)",
      all(v >= 1 for v in inbound.values()), str(inbound))

# --- 정적 분류 정합 ---
def parse_cards(raw: str, list_id: str) -> list[dict]:
    m = re.search(r'<ul[^>]*id="' + re.escape(list_id) + r'"[^>]*>(.*?)</ul>', raw, re.S)
    body = m.group(1) if m else ""
    out = []
    for li in re.finditer(r'<li class="(cp-code[^"]*)"([^>]*)>(.*?)</li>', body, re.S):
        attrs = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', li.group(2)))
        inner = li.group(3)
        card = {"cls": li.group(1), **attrs}
        card["badge"] = _uniq_value(inner, r'<span class="cp-badge"[^>]*>([^<]+)</span>')
        card["badge_state"] = _uniq_value(inner, r'<span class="cp-badge" data-state="([^"]+)"')
        card["dday"] = _uniq_value(inner, r'<span class="cp-dday"[^>]*>([^<]*)</span>')
        card["dday_u"] = _uniq_value(inner, r'<span class="cp-dday" data-u="([^"]*)"')
        card["copy"] = _uniq_value(inner, r'data-copy="([^"]+)"')
        card["expiry"] = _uniq_value(inner, r'<span class="cp-expiry">([^<]*)</span>')
        card["region"] = _uniq_value(inner, r'<span class="cp-region" data-region="([^"]*)">')
        card["basis"] = _uniq_value(inner, r'class="cp-basis" data-basis="([^"]*)"')
        card["basis_kind"] = _uniq_value(inner, r'class="cp-basis"[^>]*data-kind="([^"]*)"')
        card["stale"] = _uniq_value(inner, r'class="cp-basis"[^>]*data-stale="([^"]*)"')
        card["used"] = _uniq_value(inner, r'data-used="([^"]+)"')
        rm = re.search(r'<a class="cp-redeem"([^>]*)>([^<]*)</a>', inner)
        card["redeem_attrs"] = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', rm.group(1))) if rm else {}
        card["redeem_label"] = rm.group(2) if rm else ""
        card["dead_tag"] = "cp-dead-tag" in inner
        out.append(card)
    return out


for r in RECORDS:
    g = r["game"]
    raw = (DIST / r["html_rel"]).read_text(encoding="utf-8")
    valid = parse_cards(raw, "cp-list-valid")
    unconf = parse_cards(raw, "cp-list-unconfirmed")
    expired = parse_cards(raw, "cp-list-expired")
    check(f"E7 {g} 정적 유효 목록 코드 == 파이썬 분류",
          [c["data-code"] for c in valid] == [c["code"] for c in PARTS[g]["valid"]],
          str([c["data-code"] for c in valid])[:200])
    check(f"E7b {g} 정적 미확인 목록 == 파이썬 분류",
          [c["data-code"] for c in unconf] == [c["code"] for c in PARTS[g]["unconf"]])
    check(f"E7c {g} 정적 만료 목록 == 파이썬 분류",
          [c["data-code"] for c in expired] == [c["code"] for c in PARTS[g]["expired"]])
    check(f"E7d {g} 유효 카드 배지는 모두 공식 확인(official_active)",
          all(c["data-state"] == "official_active" and c["badge"] == "공식 확인" for c in valid))
    check(f"E7e {g} 미확인 카드 배지는 미검증·만료 확인 중",
          all(c["data-state"] in ("unverified", "verifying_expiry") for c in unconf),
          str([(c["data-code"], c["data-state"]) for c in unconf][:5]))
    check(f"E7f {g} 만료 카드 배지는 만료·교환 불가 표시·복사만",
          all(c["data-state"] == "expired" and c["dead_tag"] and not c["used"] and not c["redeem_attrs"]
              and c["copy"] == c["data-code"] for c in expired))
    check(f"E7g {g} 유효·미확인 카드에 사용 완료 체크박스와 공식 링크가 있다",
          all(c["used"] == c["data-id"] and c["redeem_attrs"].get("data-redeem-code") == c["data-code"]
              for c in valid + unconf))
    if g in ("genshin", "starrail"):
        auto = "https://genshin.hoyoverse.com/ko/gift?code=" if g == "genshin" else "https://hsr.hoyoverse.com/gift?code="
        check(f"E8 {g} ‘바로 교환 ↗’ href == {auto}<CODE> (자동 입력)",
              all(c["redeem_attrs"].get("href") == auto + c["data-code"] and c["redeem_label"] == "바로 교환 ↗"
                  and c["redeem_attrs"].get("data-redeem-auto") == "1" for c in valid + unconf))
    else:
        check("E8 wuwa ‘게임 내 입력’ — ?code= 없는 공식 사이트만 (가짜 쿼리 금지)",
              all(c["redeem_attrs"].get("href") == "https://wutheringwaves.kurogames.com/"
                  and c["redeem_label"] == "게임 내 입력" and "?code=" not in c["redeem_attrs"].get("href", "")
                  and c["redeem_attrs"].get("data-redeem-auto") == "0" for c in valid + unconf))
    check(f"E8b {g} 모든 카드에 만료 표기·지역·기준일이 있다",
          all(c["expiry"] and c["region"] and c["basis"] for c in valid + unconf + expired))
    check(f"E8c {g} 유효 카드 중 만료일 미정 코드는 '만료일 미정'이고 기간을 지어내지 않는다",
          all((c["expiry"] == "만료일 미정") == (cp.date_only_of(by_code(g, c["data-code"])) == ""
                                             and cp.parse_exact(by_code(g, c["data-code"])) is None)
              for c in valid))
    check(f"E8d {g} 만료 카드 만료 표기 — KST 만료/시각 미공지/만료일 미상 중 하나",
          all(("KST 만료" in c["expiry"]) or ("시각 미공지" in c["expiry"]) or ("만료일 미상" in c["expiry"])
              for c in expired))
    check(f"E8e {g} 현재 시각 기준 확인 필요 카드 없음(점검 12-21 기준 7일 이내, 만료 카드 제외)",
          all(c["stale"] == "0" for c in valid + unconf + expired))

    def _num(el_id: str) -> str:
        return _uniq_value(raw, r'id="' + el_id + r'"[^>]*>([^<]*)<')
    exp = EXPECT[g]
    check(f"E9 {g} 정적 요약 수치 — 유효 {exp['valid']}·미확인 {exp['unconf']}·만료 {exp['expired']}",
          _num("cp-kpi-valid") == str(exp["valid"]) and _num("cp-kpi-unconf") == str(exp["unconf"])
          and _num("cp-kpi-expired") == str(exp["expired"])
          and _num("cp-valid-count") == f"{exp['valid']}개"
          and _num("cp-kpi-unused") == f"{exp['valid']}/{exp['valid']}")
    empty_block = re.search(r'<div class="cp-empty" id="cp-empty-valid"([^>]*)>', raw)
    check(f"E10 {g} 유효 코드가 있으면 빈 상태 블록은 hidden, 문구는 정직한 안내",
          bool(empty_block) and " hidden" in empty_block.group(1)
          and cp._esc(cp.PAGE_CONFIG[g]["valid_empty"]) in raw)

# =========================================================================== #
# F. 유효 코드 0개일 때의 정직한 빈 상태 (정적 렌더)
# =========================================================================== #
zero = copy.deepcopy(DATA)
for rec in zero["active"]:
    if rec["g"] == "genshin" and rec["s"] == "official":
        rec["s"] = "dead"
        rec.pop("verify", None)
recs_zero = cp.coupon_page_records(SITE, data=zero)
r0 = recs_zero[0]
html_zero = cp.render_coupon_page(SITE, r0, zero, cp.PAGE_CONFIG["genshin"])
empty_block = re.search(r'<div class="cp-empty" id="cp-empty-valid"([^>]*)>', html_zero)
ul = re.search(r'<ul[^>]*id="cp-list-valid"[^>]*>(.*?)</ul>', html_zero, re.S)
check("F1 유효 코드가 0개면 빈 상태 블록이 열리고(hidden 없음) 목록은 비어 있다",
      bool(empty_block) and " hidden" not in empty_block.group(1) and not ul.group(1).strip())
check("F2 빈 상태 문구는 정직한 안내 + 공식 교환처 링크",
      cp._esc(cp.PAGE_CONFIG["genshin"]["valid_empty"]) in html_zero
      and 'id="cp-empty-valid"' in html_zero and "genshin.hoyoverse.com/ko/gift" in html_zero)
check("F3 유효 0개일 때 요약 숫자도 0 · 미사용 0/0",
      'id="cp-kpi-valid">0<' in html_zero and 'id="cp-kpi-unused">0/0<' in html_zero
      and r0["counts"]["valid"] == 0)
zero_total = len([c for c in DATA["active"] + DATA["expired"] if c["g"] == "genshin"])
_exp_zero = len(parse_cards(html_zero, "cp-list-expired"))
_unconf_zero = len(parse_cards(html_zero, "cp-list-unconfirmed"))
check("F4 유효 0개여도 만료 목록으로 코드가 옮겨져 총합은 보존된다",
      _exp_zero == r0["counts"]["expired"] and _exp_zero + _unconf_zero == zero_total
      and _exp_zero == 22 and _unconf_zero == 13, f"{_exp_zero}+{_unconf_zero} != {zero_total}")

# =========================================================================== #
print(f"\n결과: {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
