#!/usr/bin/env python3
"""095-A 회귀 테스트 — 게임 데이터 최신성(명조 4.0 · 스타레일 4.8 · 메이플 1.2.422(4))과
쿠폰 17건(원신 9 · 명조 1 · 스타레일 7) 공식 출처 기준 정비 결과를 정적으로 확인합니다.

    python3 tests/095a/test_095a_regression.py

포함 항목
  1) 공용 쿠폰 데이터(nexa-shared-data.js): 17건 판정(유지/수정/만료/보류), 중복 없음,
     공식 확인 코드의 공식 도메인 출처·메모, 만료 경계(PJ2KEBRAYSRM 2026-12-29), 집계(eligible 15 — 101-A에서 스타레일 STARRAILZZZERO 공식 추가).
  2) 허브 쿠폰 목록 동기화: genshin CODES_OK/SOFT/DEAD · starrail CODES_ACTIVE/EXPIRED ·
     wuwa CODES_ACTIVE, /codes/ FAQ·noscript 문구.
  3) 쿠폰 검증 테스트 헬퍼 회귀: verify_codes_b19.inline_script 가 /codes/ 인라인 스크립트 2개(083 보조
     스크립트 추가) 중 메인 스크립트를 고르는지, 0개·구분 불가 시 실패하는지.
  4) 게임 데이터 최신성 문구: 명조 4.0 개막, 스타레일 4.8 개막(티어·빌드 4.7 기준 유지),
     메이플 1.2.422(4)·12-22 마이너(3)(4) 반영.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
SHARED_PATH = SITE / "static" / "js" / "nexa-shared-data.js"

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name}" + (f" · {detail}" if detail else ""))


def block(text: str, name: str):
    m = re.search(r"  var %s = \[\n(.*?)\n  \];" % name, text, re.S)
    assert m, f"{name} 블록을 찾지 못했습니다"
    out = []
    for line in m.group(1).split("\n"):
        s = line.strip()
        if not s:
            continue
        if s.endswith(","):
            s = s[:-1]
        out.append(json.loads(s))
    return out


SHARED = SHARED_PATH.read_text(encoding="utf-8")
ACTIVE = block(SHARED, "ACTIVE")
EXPIRED = block(SHARED, "EXPIRED")
BY_KEY = {(r["g"], r["code"]): r for r in ACTIVE + EXPIRED}
ACTIVE_KEYS = {(r["g"], r["code"]) for r in ACTIVE}
EXPIRED_KEYS = {(r["g"], r["code"]) for r in EXPIRED}

OFFICIAL_HOSTS = re.compile(
    r"(^|\.)(elementagames\.com|hoyoverse\.com|hoyolab\.com|kurogames\.com|"
    r"pokemon-home\.com|pokemonkorea\.co\.kr|leagueoflegends\.com)$", re.I)


def host_of(url: str) -> str:
    m = re.match(r"https?://([^/?#]+)", str(url or ""))
    return (m.group(1) if m else "").lower().replace(":443", "")


def is_official_url(url: str) -> bool:
    u = str(url or "")
    if "game.naver.com/lounge/WutheringWaves" in u:
        return True
    return bool(OFFICIAL_HOSTS.search(host_of(u)))


# ---------------------------------------------------------------- 1) 17건 판정
TARGET_ACTIVE_OFFICIAL = [
    ("genshin", "PJ2KEBRAYSRM"), ("genshin", "AMONGSNEZHNAYA"), ("genshin", "BDDXLL2RKD9S"),
    ("genshin", "GS73XIABBB"), ("genshin", "GS73XDGELU"), ("genshin", "ANASTASYA"),
    ("wuwa", "WUTHERINGGIFT"),
    ("starrail", "STARRAILGIFT"), ("starrail", "OMEGA"), ("starrail", "CREATIONNYMPH"),
    ("starrail", "FAREWELL"), ("starrail", "IFYOUAREREADINGTHIS"),
]
TARGET_ACTIVE_DOWNGRADED = [("genshin", "QYJWFB784MFL"), ("genshin", "CDOF4X83H7X2")]
TARGET_EXPIRED = [("genshin", "GENSHINGIFT"), ("starrail", "7B4VU9SSYEVT"), ("starrail", "AEONAHA")]

check("17건 대상 수 = 12 유지 + 2 강등/보류 + 3 만료",
      len(TARGET_ACTIVE_OFFICIAL) + len(TARGET_ACTIVE_DOWNGRADED) + len(TARGET_EXPIRED) == 17)

for key in TARGET_ACTIVE_OFFICIAL:
    r = BY_KEY.get(key)
    check(f"{key[1]} 활성 유지", key in ACTIVE_KEYS, str(r))
    if not r:
        continue
    check(f"{key[1]} official 상태", r.get("s") == "official", r.get("s"))
    check(f"{key[1]} 공식 도메인 출처", is_official_url(r.get("src")), r.get("src"))
    check(f"{key[1]} 메모에 '공식' 근거", "공식" in (r.get("note") or ""), r.get("note"))
    check(f"{key[1]} 12-23 재확인 표기", "12-23" in (r.get("note") or ""), r.get("note"))

for key in TARGET_ACTIVE_DOWNGRADED:
    r = BY_KEY.get(key)
    check(f"{key[1]} 활성 유지(강등/보류)", key in ACTIVE_KEYS and key not in EXPIRED_KEYS, str(r))
    if r:
        check(f"{key[1]} official 단정 해제(reported)", r.get("s") == "reported", r.get("s"))

cdof = BY_KEY[("genshin", "CDOF4X83H7X2")]
check("CDOF4X83H7X2 만료 확인 중(보류) 유지", bool(cdof.get("verify")) and "판정 갈림" in cdof.get("note", ""))

for key in TARGET_EXPIRED:
    r = BY_KEY.get(key)
    check(f"{key[1]} 만료 코드로 이동", key in EXPIRED_KEYS and key not in ACTIVE_KEYS, str(r))
    if r:
        check(f"{key[1]} s=dead", r.get("s") == "dead", r.get("s"))

gj = BY_KEY[("genshin", "GENSHINGIFT")]
check("GENSHINGIFT 만료 근거(2026-05-20 사용 한도)",
      "2026-05-20" in gj.get("note", "") and "사용 한도" in gj.get("note", ""), gj.get("note"))
for code in ("7B4VU9SSYEVT", "AEONAHA"):
    r = BY_KEY[("starrail", code)]
    check(f"{code} 만료 분류 근거(12-22)", "12-22" in r.get("note", "") and "만료" in r.get("note", ""), r.get("note"))

pj = BY_KEY[("genshin", "PJ2KEBRAYSRM")]
check("PJ2KEBRAYSRM 만료일 2026-12-29 표기", pj.get("expireDate") == "2026-12-29", pj.get("expireDate"))
check("PJ2KEBRAYSRM 12-29~30 추적기 차이 메모", "12-30" in pj.get("note", "") and "추적기" in pj.get("note", ""))

keys = [(r["g"], r["code"]) for r in ACTIVE + EXPIRED]
check("활성·만료 코드 중복 없음", len(keys) == len(set(keys)))
check("활성 38건 · 만료 37건", len(ACTIVE) == 38 and len(EXPIRED) == 37, f"{len(ACTIVE)}/{len(EXPIRED)}")
check("활성 official 15건(원신 8 · 명조 1 · 스타레일 6 · 포켓몬 0 — 101-A STARRAILZZZERO 추가)",
      sum(1 for r in ACTIVE if r.get("s") == "official") == 15,
      str([(r["g"], r["code"]) for r in ACTIVE if r.get("s") == "official"]))

# ---------------------------------------------------------------- 2) JS 동작(quickjs)
try:
    import quickjs
except ImportError:  # pragma: no cover
    print("FAIL quickjs 미설치 — tests/requirements-dev.txt 필요")
    sys.exit(1)

ctx = quickjs.Context()
ctx.eval("""
var window = globalThis;
window.localStorage = { _d: {}, getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); }, removeItem: function (k) { delete this._d[k]; } };
""")
ctx.eval(SHARED)
summary = json.loads(ctx.eval("""(function () {
  var now = new Date("2026-12-23T20:30:00+09:00");
  var s = NEXA_CODES.summarize({}, now);
  return JSON.stringify({ active: s.active, eligible: s.eligible, soon: s.soon, urgent: s.urgent });
})()"""))
check("12-23 20:30 KST 집계 active 38", summary["active"] == 38, str(summary))
check("12-23 20:30 KST 공식 확인 미사용 eligible 15", summary["eligible"] == 15, str(summary))
check("12-23 20:30 KST soon 1(PJ2KEBRAYSRM)", summary["soon"] == 1, str(summary))

states = json.loads(ctx.eval("""(function () {
  var now = new Date("2026-12-23T20:30:00+09:00");
  var out = {};
  NEXA_CODES.active.forEach(function (c) { out[c.code] = NEXA_CODES.classifyCodeStatus(c, now); });
  return JSON.stringify(out);
})()"""))
check("CDOF4X83H7X2 = verifying_expiry", states.get("CDOF4X83H7X2") == "verifying_expiry", str(states.get("CDOF4X83H7X2")))
check("QYJWFB784MFL = unverified", states.get("QYJWFB784MFL") == "unverified", str(states.get("QYJWFB784MFL")))
check("WUTHERINGGIFT = official_active", states.get("WUTHERINGGIFT") == "official_active", str(states.get("WUTHERINGGIFT")))
check("GENSHINGIFT·7B4VU9SSYEVT·AEONAHA 활성 목록에서 제외",
      all(c not in states for c in ("GENSHINGIFT", "7B4VU9SSYEVT", "AEONAHA")))

bound = json.loads(ctx.eval("""(function () {
  var c = NEXA_CODES.active.filter(function (x) { return x.code === "PJ2KEBRAYSRM"; })[0];
  return JSON.stringify({
    d29: NEXA_CODES.classifyCodeStatus(c, new Date("2026-12-29T23:00:00+09:00")),
    d30: NEXA_CODES.classifyCodeStatus(c, new Date("2026-12-30T00:30:00+09:00"))
  });
})()"""))
check("PJ2KEBRAYSRM 12-29 23:00 KST 활성", bound["d29"] == "official_active", str(bound))
check("PJ2KEBRAYSRM 12-30 00:30 KST 만료", bound["d30"] == "expired", str(bound))

# ---------------------------------------------------------------- 3) 허브 목록 동기화
genshin = (SITE / "extra" / "genshin" / "index.html").read_text(encoding="utf-8")
gi_ok = genshin.split("var CODES_OK = [")[1].split("];")[0]
gi_soft = genshin.split("var CODES_SOFT = [")[1].split("];")[0]
gi_dead = genshin.split("var CODES_DEAD = [")[1].split("];")[0]
for code in ("GENSHINGIFT", "CDOF4X83H7X2", "QYJWFB784MFL"):
    check(f"genshin hub CODES_OK 에서 {code} 제외", code not in gi_ok)
check("genshin hub CODES_SOFT 에 QYJWFB784MFL·CDOF4X83H7X2", "QYJWFB784MFL" in gi_soft and "CDOF4X83H7X2" in gi_soft)
check("genshin hub CODES_DEAD 에 GENSHINGIFT", "GENSHINGIFT" in gi_dead)
check("genshin hub FAQ 12-23 재점검 문구", "2026년 12월 23일 확인 기준" in genshin and "GENSHINGIFT는 2026년 5월 20일 사용 한도 도달로 만료" in genshin)

starrail = (SITE / "extra" / "starrail" / "index.html").read_text(encoding="utf-8")
sr_active = starrail.split("var CODES_ACTIVE = [")[1].split("];")[0]
sr_expired = starrail.split("var CODES_EXPIRED = [")[1].split("];")[0]
for code in ("AEONAHA", "7B4VU9SSYEVT"):
    check(f"starrail hub CODES_ACTIVE 에서 {code} 제외", code not in sr_active)
    check(f"starrail hub CODES_EXPIRED 에 {code}", code in sr_expired)
for code in ("STARRAILZZZERO", "STARRAILGIFT", "OMEGA", "CREATIONNYMPH", "FAREWELL", "IFYOUAREREADINGTHIS"):
    check(f"starrail hub CODES_ACTIVE 에 {code}", code in sr_active)

# 101-A: 스타레일 신규 공식 코드 STARRAILZZZERO (HoYoLAB 47913275 · 12-24 확인)
srzz = BY_KEY.get(("starrail", "STARRAILZZZERO"))
check("STARRAILZZZERO 공식 활성", ("starrail", "STARRAILZZZERO") in ACTIVE_KEYS and srzz is not None, str(srzz))
if srzz:
    check("STARRAILZZZERO s=official", srzz.get("s") == "official", srzz.get("s"))
    check("STARRAILZZZERO src HoYoLAB 47913275", srzz.get("src") == "https://www.hoyolab.com/article/47913275", srzz.get("src"))
    check("STARRAILZZZERO ends 비움(만료일 미표기)", srzz.get("ends") == "", repr(srzz.get("ends")))
    check("STARRAILZZZERO note 12-24 확인·콜라보·추적기 보상 표기",
          "12-24 확인" in srzz.get("note", "") and "콜라보" in srzz.get("note", "") and "추적기" in srzz.get("note", ""), srzz.get("note"))
check("STARRAILZZZERO 리딤 URL 자동입력", "hsr.hoyoverse.com/gift?code=STARRAILZZZERO" in ctx.eval('NEXA_CODES.redeemUrl("starrail", "STARRAILZZZERO")'), ctx.eval('NEXA_CODES.redeemUrl("starrail", "STARRAILZZZERO")'))

wuwa = (SITE / "extra" / "wuwa" / "index.html").read_text(encoding="utf-8")
wu_active = wuwa.split("var CODES_ACTIVE = [")[1].split("];")[0]
check("wuwa hub CODES_ACTIVE = WUTHERINGGIFT", "WUTHERINGGIFT" in wu_active and wu_active.count("code:") == 1)

codes_html = (SITE / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
faq_m = re.search(r'"name":"공식 공지에서 확인된 리딤 코드는 무엇인가요\?".*?"text":"(.*?)"\}\}', codes_html, re.S)
check("codes hub FAQ 추출", bool(faq_m))
if faq_m:
    faq_text = faq_m.group(1)
    check("codes hub FAQ 12-24 기준", "2026-12-24" in faq_text)
    check("codes hub FAQ STARRAILZZZERO", "STARRAILZZZERO" in faq_text)
    check("codes hub FAQ GENSHINGIFT 만료 표기", "GENSHINGIFT는 2026-05-20 사용 한도 도달로 만료" in faq_text)
    check("codes hub FAQ 4.8 개막 후 공식 목록 갱신", "OMEGA" in faq_text and "CREATIONNYMPH" in faq_text and "WUTHERINGGIFT" in faq_text)
noscript = codes_html.split("<noscript>")[1].split("</noscript>")[0]
check("codes hub noscript 12-24 재점검", "2026-12-24 재점검 기준" in noscript)
check("codes hub noscript STARRAILZZZERO", "STARRAILZZZERO" in noscript)
check("codes hub noscript GENSHINGIFT 만료 표기", "GENSHINGIFT</span>(2026-05-20 사용 한도 도달)" in noscript)
check("codes hub '상시 코드' 문구에서 GENSHINGIFT 제외",
      "GENSHINGIFT·WUTHERINGGIFT·STARRAILGIFT는 오래 남아 있지만" not in codes_html)

# ---------------------------------------------------------------- 4) 쿠폰 테스트 헬퍼 회귀
spec = importlib.util.spec_from_file_location("verify_codes_b19_095a", ROOT / "tests" / "verify_codes_b19.py")
b19 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b19)

picked = b19.inline_script(SITE / "extra" / "codes" / "index.html")
check("inline_script: /codes/ 메인 스크립트 선택(>10,000자 · NEXA_CODES 포함)",
      len(picked) > 10000 and "NEXA_CODES" in picked, f"len={len(picked)}")
scripts_all = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", codes_html, re.S)
check("inline_script: 083 보조 스크립트(1,248자) 대신 본문 선택",
      len([s for s in scripts_all if "(function ()" in s]) >= 2 and picked != max(
          [s for s in scripts_all if "(function ()" in s and len(s) < 10000] or [""], key=len))

tmp = pathlib.Path("/tmp/095a_inline_empty.html")
tmp.write_text("<script>var a = 1;</script>", encoding="utf-8")
try:
    b19.inline_script(tmp)
    check("inline_script: 인라인 스크립트 0개면 SystemExit", False)
except SystemExit:
    check("inline_script: 인라인 스크립트 0개면 SystemExit", True)
tmp.write_text("<script>(function () { var x = 1; })();</script><script>(function () { var y = 2; })();</script>", encoding="utf-8")
try:
    b19.inline_script(tmp)
    check("inline_script: 짧은 스크립트만 있으면 SystemExit", False)
except SystemExit:
    check("inline_script: 짧은 스크립트만 있으면 SystemExit", True)
tmp.unlink()

check("b19: 이전 id meter-txt 잔존 없음", "meter-txt" not in (ROOT / "tests" / "verify_codes_b19.py").read_text(encoding="utf-8").replace("rail-meter-txt", ""))
check("b19: rail-meter-txt 사용", "rail-meter-txt" in (ROOT / "tests" / "verify_codes_b19.py").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- 5) 게임 데이터 최신성
check("명조: phase-meta 4.0 개막", 'id="phase-meta">KR · 4.0 개막 · 티어 3.8 기준<' in wuwa)
check("명조: eyebrow 4.0 개막", 'id="phase-eyebrow">Ver 4.0 개막 · 티어 3.8 기준<' in wuwa)
check("명조: 개막 후 체크 문구", 'id="check-title">개막 후 체크<' in wuwa)
check("명조: 일정 4.0 개막", 'id="sched-open-t">4.0 개막<' in wuwa)
check("명조: 픽업 레일 4.0 픽업", "<h2>4.0 픽업</h2>" in wuwa and 'id="rail-pickup-sp">4.0 개막<' in wuwa)
check("명조: 4.0 공식 업데이트 내용 2026-12-24 대조 기준 유지", "4.0 공식 업데이트 내용 2026-12-24 대조(12-24 18:00 KST 인게임 핫픽스 포함) · 티어·도감은 3.8 기준" in wuwa)
check("명조: 정적 HTML 에 '개막 전' 노출 없음",
      not re.search(r'(phase-meta|phase-eyebrow|phase-tag-top|check-title|sched-open-t|rail-pickup-sp)[^<]*[^>]*>[^<]*개막 전', wuwa))
check("명조: open 분기에 후반 루시엘 '예정' 제거",
      'main: "안나(전반) · 루시엘(후반)"' in wuwa and 'schedOpen: "전반 안나(용융·증폭기) 픽업 · 후반 루시엘(회절·권총) · 티어·육성은 3.8 기준"' in wuwa)

check("스타레일: title 4.8 개막", "4.8 개막 캐릭터 티어·도감" in starrail)
check("스타레일: phase-tag-top 4.8 개막", 'id="phase-tag-top">4.8 개막 · 엘렌 · 아스트라 야오<' in starrail)
check("스타레일: check-title 4.8 개막 후 체크", 'id="check-title">4.8 개막 후 체크<' in starrail)
check("스타레일: rail pickup 4.8", 'id="rail-pickup-title">4.8 픽업<' in starrail and 'id="rail-pickup-sp">4.8<' in starrail)
check("스타레일: 4.8 FAQ 개막 확인", "4.8 버전이 개막했습니다" in starrail and "2027년 2월 1일 07:00 KST" in starrail)
check("스타레일: 티어·빌드 4.7 기준 유지 표기", "티어·빌드 4.7 기준" in starrail and "공략 기준 4.7 · 4.8 데이터 갱신 전" in starrail)
check("스타레일: 미개막 단정 문구 제거", "종료 예정 지남 · 공식 확인 전" not in starrail and "4.8 예정 두 명" not in starrail)
sr_after_patch = starrail.split("if (nowMs < PATCH_END + 5 * 3600000)")[1]
check("스타레일: 점검 이후 분기(maint·open)에 '4.8 예정' 없음", "4.8 예정" not in sr_after_patch)
check("스타레일: '4.8 예정' 잔존은 점검 전 분기 2곳뿐", len([l for l in starrail.split("\n") if "4.8 예정" in l]) == 2)
check("스타레일: phase069 open 분기 4.8 개막", 'top: "4.8 개막 · 엘렌 · 아스트라 야오"' in starrail and 'hero: "4.8 개막"' in starrail)
check("스타레일: 4.8 신규 2명 공식 한국어 광추명",
      "비 오는 날엔 근무 배정 금지" in starrail and "밝게 빛나는 그녀처럼" in starrail)

maple = (SITE / "extra" / "maplestory" / "index.html").read_text(encoding="utf-8")
i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
check("메이플: 1.2.422(4) 현재 버전 표기", "현재 1.2.422(4) · 수치 1.2.421 기준" in maple)
check("메이플: 12-22 마이너(3)·(4) 반영", "마이너(3)" in maple and "마이너(4)" in maple and "12-22 21:51" in maple)
check("메이플: 1.2.422(2) 잔존 없음", "1.2.422(2)" not in maple)
mpatch = json.loads(re.search(r'<script id="maple-data" type="application/json">(\{.*?\})\s*</script>', maple, re.S).group(1))["patch"]
check("메이플: patch JSON current/since/checked/dataBasis",
      mpatch == {"current": "1.2.422(4)", "since": "2026-12-22", "dataBasis": "1.2.421", "checked": "2026-12-23",
                 "source": "https://maplestory.nexon.com/News/Notice/150701"}, str(mpatch))
check("메이플: i18n release 1.2.422(4)", i18n["hub.maplestory.release"]["ko"] == "현재 1.2.422(4) · 수치 1.2.421 기준")
check("스타레일: i18n release 4.8 개막", i18n["hub.starrail.release"]["ko"] == "4.8 개막 · 티어 4.7 기준")
check("명조: i18n release 4.0 개막 유지", i18n["hub.wuwa.release"]["ko"] == "4.0 개막 · 티어 3.8 기준")

print(f"[095-A] {passed} passed, {failed} failed")
if failed:
    sys.exit(1)
print("[095-A] 모두 통과 — 쿠폰 17건 기준 정비 · 허브 동기화 · 테스트 헬퍼 회귀 · 게임 데이터 최신성 확인")
