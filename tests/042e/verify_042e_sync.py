#!/usr/bin/env python3
"""042-E 후속 회귀 — 쿠폰 대조·만료 강등·캘린더 자동 강등·읽음 상태 동기화.

    python3 tests/042e/verify_042e_sync.py

검증 항목
  A. 스타레일 NS4DU8AAGXBP — 공용 데이터·스타레일 허브 모두 만료(12-02), 허브 활성 목록에 없음
  B. 전 게임 쿠폰 대조 — genshin·starrail·wuwa 허브 자체 목록 == 공용 데이터(활성/만료), 실팰 허브에 공용 활성 코드 안내
  C. 원신 허브 — TSARITSASCALLTOARMS·AMONGSNEZHNAYA·ULBBS93Q1I7R 포함, ANASTASYA 만료일 오기 제거(YSUQJBOHAYII에 2027-02-12)
  D. 임박 만료 3종(12-20 14:50 KST 기준) — SILVERPALACE1214·PJ2KEBRAYSRM·10M1NTRNR 모두 활성(만료 전)
  E. 캘린더 — 경과 일정 자동 강등(타이머 tick 후 upcoming → past-list, '이미 지난 N건은 접힘')
  F. 코드 센터 — NS4DU8AAGXBP 활성 목록에서 빠지고 만료 목록에만 1회, KPI 전체 점검 시각은 공용 VERIFIED_AT
  G. 피드 읽음 상태(nexa:feed:read:v1) — nexa-sync 감시 키 + 다른 탭 storage 이벤트로 즉시 다시 그림
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "036e"))
import harness as H  # noqa: E402

SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
SYNC = ROOT / "site" / "static" / "js" / "nexa-sync.js"
EXTRA = ROOT / "site" / "extra"

KST = 9 * 3600000


def kst_ms(y: int, mo: int, d: int, h: int = 0, mi: int = 0) -> int:
    import datetime
    tz = datetime.timezone(datetime.timedelta(hours=9))
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=tz).timestamp() * 1000)


def shared_arrays():
    text = SHARED.read_text(encoding="utf-8")
    active = json.loads(re.search(r"var ACTIVE = (\[.*?\]);", text, re.S).group(1))
    expired = json.loads(re.search(r"var EXPIRED = (\[.*?\]);", text, re.S).group(1))
    return active, expired


def hub_codes(html: str, var_name: str) -> list[str]:
    m = re.search(r"var " + re.escape(var_name) + r" = \[(.*?)\];", html, re.S)
    if not m:
        return []
    return re.findall(r'\{\s*code:\s*"([A-Z0-9]+)"', m.group(1))


def hub_note(html: str, var_name: str, code: str) -> str:
    m = re.search(r"var " + re.escape(var_name) + r" = \[(.*?)\];", html, re.S)
    if not m:
        return ""
    for mm in re.finditer(r'\{[^{}]*?code:\s*"' + re.escape(code) + r'"[^{}]*\}', m.group(1)):
        return mm.group(0)
    return ""


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if not cond:
            line = msg + ((" — " + str(detail)) if detail else "")
            problems.append(line)
            print("FAIL " + line)
        else:
            print("PASS " + msg)

    active, expired = shared_arrays()
    by_active: dict[str, list[str]] = {}
    by_expired: dict[str, list[str]] = {}
    for item in active:
        by_active.setdefault(item["g"], []).append(item["code"])
    for item in expired:
        by_expired.setdefault(item["g"], []).append(item["code"])

    # ---------------- A. NS4DU8AAGXBP -----------------
    ok("NS4DU8AAGXBP" in by_expired.get("starrail", []), "[A] 공용 데이터에서 NS4DU8AAGXBP 는 만료 목록")
    ok("NS4DU8AAGXBP" not in by_active.get("starrail", []), "[A] 공용 데이터 활성 목록에 NS4DU8AAGXBP 없음")
    sr_note = next((i.get("note", "") for i in expired if i.get("code") == "NS4DU8AAGXBP"), "")
    ok("12-02" in sr_note and "12-20" in sr_note, "[A] NS4DU8AAGXBP 메모에 12-02 만료·12-20 확인 기록", sr_note)
    sr_html = (EXTRA / "starrail" / "index.html").read_text(encoding="utf-8")
    sr_active = hub_codes(sr_html, "CODES_ACTIVE")
    sr_expired = hub_codes(sr_html, "CODES_EXPIRED")
    ok("NS4DU8AAGXBP" not in sr_active, "[A] 스타레일 허브 활성 목록에서 NS4DU8AAGXBP 제거")
    ok("NS4DU8AAGXBP" in sr_expired, "[A] 스타레일 허브 만료 목록에 NS4DU8AAGXBP 추가")
    sr_ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', sr_html, re.S).group(1)
    ok("NS4DU8AAGXBP는" in sr_ld and "만료됐" in sr_ld, "[A] 스타레일 FAQ JSON-LD가 NS4DU8AAGXBP 만료를 안내")
    ok("NS4DU8AAGXBP·AEONAHA" not in sr_ld, "[A] 스타레일 FAQ JSON-LD에 NS4DU8AAGXBP 활성 표기 잔존 없음")

    # ---------------- B. 전 게임 쿠폰 대조 -----------------
    specs = {
        "genshin": (["CODES_OK", "CODES_SOFT"], ["CODES_DEAD"]),
        "starrail": (["CODES_ACTIVE"], ["CODES_EXPIRED"]),
        "wuwa": (["CODES_ACTIVE"], ["CODES_EXPIRED"]),
    }
    for slug, (avars, evars) in specs.items():
        html = (EXTRA / slug / "index.html").read_text(encoding="utf-8")
        ha, he = [], []
        for v in avars:
            ha += hub_codes(html, v)
        for v in evars:
            he += hub_codes(html, v)
        ok(set(ha) == set(by_active.get(slug, [])), f"[B] {slug} 허브 활성 코드 == 공용 데이터",
           f"hub={sorted(set(ha) ^ set(by_active.get(slug, [])))}")
        ok(set(he) == set(by_expired.get(slug, [])), f"[B] {slug} 허브 만료 코드 == 공용 데이터",
           f"hub={sorted(set(he) ^ set(by_expired.get(slug, [])))}")
        ok(not (set(ha) & set(he)), f"[B] {slug} 허브 활성·만료 중복 0")
    silver_html = (EXTRA / "silver-palace" / "index.html").read_text(encoding="utf-8")
    ok(all(code in silver_html for code in by_active.get("silver", [])),
       "[B] 실버 팰리스 허브가 공용 활성 코드(공식+제보)를 모두 안내")
    ok("공식 발표 코드는 SILVERPALACE1214 하나" in silver_html, "[B] 실팰 허브에 공식 1종·제보 코드 구분 안내")

    # ---------------- C. 원신 허브 -----------------
    gh = (EXTRA / "genshin" / "index.html").read_text(encoding="utf-8")
    for code in ("TSARITSASCALLTOARMS", "AMONGSNEZHNAYA", "ULBBS93Q1I7R"):
        ok(code in hub_codes(gh, "CODES_OK") + hub_codes(gh, "CODES_SOFT"), f"[C] 원신 허브에 {code} 포함")
    anast = hub_note(gh, "CODES_OK", "ANASTASYA")
    ok("2027-02-12" not in anast, "[C] ANASTASYA 메모에서 2027-02-12 만료 오기 제거", anast[:120])
    ysu = hub_note(gh, "CODES_SOFT", "YSUQJBOHAYII")
    ok("2027-02-12" in ysu, "[C] YSUQJBOHAYII 메모에 2027-02-12 만료 표기", ysu[:120])
    for ghost in ("GS73XANALH", "GS73XANLRT", "AZHG3SKV31LU", "2BJ64QRZ7RT8"):
        ok(ghost not in gh, f"[C] 공용 데이터에 없는 원신 허브 단독 제보 코드 {ghost} 정리")

    # ---------------- D. 임박 만료 3종 (QuickJS 실데이터) -----------------
    ctx = H.new_ctx(kst_ms(2026, 12, 20, 14, 50), {}, shared=True)
    snap = json.loads(ctx.eval(r"""JSON.stringify((function () {
      var C = window.NEXA_CODES;
      var now = new Date(2026, 11, 20, 14, 50);
      var out = {};
      C.active.forEach(function (c) {
        if (["SILVERPALACE1214", "PJ2KEBRAYSRM", "10M1NTRNR", "NS4DU8AAGXBP"].indexOf(c.code) > -1) {
          var info = C.expiryInfo(c, now);
          out[c.code] = { status: C.classifyCodeStatus(c, now), expired: info.expired, dday: info.dday,
            hours: info.hours, label: info.label };
        }
      });
      return out;
    })())"""))
    ok(snap["SILVERPALACE1214"]["status"] == "official_active" and snap["SILVERPALACE1214"]["expired"] is False,
       "[D] SILVERPALACE1214 12-20 14:50 기준 활성", snap["SILVERPALACE1214"])
    ok(34.0 < (snap["SILVERPALACE1214"]["hours"] or 0) < 34.3, "[D] SILVERPALACE1214 남은 시간 ≈ 34.1시간(12-22 00:59까지)",
       snap["SILVERPALACE1214"]["hours"])
    ok(snap["PJ2KEBRAYSRM"]["status"] == "official_active" and snap["PJ2KEBRAYSRM"]["dday"] == 10,
       "[D] PJ2KEBRAYSRM 12-20 기준 만료 전(D-10)", snap["PJ2KEBRAYSRM"])
    ok(snap["10M1NTRNR"]["status"] == "official_active" and snap["10M1NTRNR"]["dday"] == 11,
       "[D] 10M1NTRNR 12-20 기준 만료 전(D-11)", snap["10M1NTRNR"])
    ok("NS4DU8AAGXBP" not in snap and "NS4DU8AAGXBP" in by_expired["starrail"],
       "[D] NS4DU8AAGXBP 는 활성 목록에 없음")

    # ---------------- E. 캘린더 경과 일정 자동 강등 -----------------
    t0 = kst_ms(2026, 12, 22, 11, 59)
    cal = H.new_ctx(t0, {}, shared=False)
    cal.eval("var __intervalFns = []; window.setInterval = function (fn, ms) { __intervalFns.push(fn); return __intervalFns.length; };")
    cal.eval(H.inline_script(H.PAGES["calendar"]))
    before_up = H.html_of(cal, "upcoming")
    ok("명조 4.0 「저물어 가는 고향" in before_up and "진행 중" in before_up,
       "[E] 12-22 11:59 명조 4.0 점검은 진행 중 일정으로 표시")
    cal.eval(f"__setNow({kst_ms(2026, 12, 22, 12, 1)});")
    cal.eval("if (__intervalFns.length) __intervalFns[0]();")
    after_up = H.html_of(cal, "upcoming")
    after_past = H.html_of(cal, "past-list")
    ok("명조 4.0 「저물어 가는 고향" not in after_up, "[E] 12-22 12:01 tick 후 upcoming 에서 점검 일정 강등")
    ok("명조 4.0 「저물어 가는 고향" in after_past and "is-past" in after_past,
       "[E] 12-22 12:01 tick 후 past-list 로 이동")
    ok(re.search(r"이미 지난 \d+건은 접힘", after_up) is not None, "[E] 같은 날 지난 일정 접힘 안내 유지", after_up[:200])

    # ---------------- F. 코드 센터 -----------------
    codes = H.codes_ctx(kst_ms(2026, 12, 20, 14, 50), {})
    list_html = H.html_of(codes, "co-list")
    dead_html = H.html_of(codes, "co-dead-list")
    ok('data-id="starrail:NS4DU8AAGXBP"' not in list_html, "[F] 코드 센터 활성 목록에 NS4DU8AAGXBP 없음")
    ok(dead_html.count('data-id="starrail:NS4DU8AAGXBP"') == 1, "[F] 코드 센터 만료 목록에 NS4DU8AAGXBP 정확히 1회")
    ok('data-id="silver:SILVERPALACE1214"' in list_html, "[F] 코드 센터 활성 목록에 SILVERPALACE1214 있음")
    ok(H.text_of(codes, "kpi-verified") == "2026-12-17 09:20",
       "[F] KPI 전체 점검 시각이 공용 VERIFIED_AT 와 일치", H.text_of(codes, "kpi-verified"))

    # ---------------- G. 피드 읽음 상태 크로스탭 동기화 -----------------
    fnow = kst_ms(2026, 12, 20, 14, 50)
    fctx = H.new_ctx(fnow, {}, shared=False)
    fctx.eval("window.NexaSync = undefined;")
    fctx.eval(SYNC.read_text(encoding="utf-8"))
    fctx.eval(H.inline_script(H.PAGES["feed"]))
    ok(fctx.eval('window.NexaSync && window.NexaSync.isWatched("nexa:feed:read:v1")') is True,
       "[G] nexa-sync 감시 키에 nexa:feed:read:v1 포함")
    ok('data-id="p-code"' in H.html_of(fctx, "feed-groups"), "[G] 피드 초기 렌더")
    fctx.eval(r"""
      window.localStorage.setItem("nexa:feed:read:v1", JSON.stringify({"p-code": 1797740000000}));
      var __ev = { key: "nexa:feed:read:v1", oldValue: null, newValue: JSON.stringify({"p-code": 1797740000000}), storageArea: window.localStorage };
      var __hs = window._h_storage || [];
      for (var i = 0; i < __hs.length; i++) __hs[i](__ev);
    """)
    fg = H.html_of(fctx, "feed-groups")
    m = re.search(r'<article class="fd[^"]*" data-id="p-code"[^>]*>', fg)
    ok(bool(m) and "is-read" in m.group(0), "[G] 다른 탭 storage 이벤트로 피드 p-code 카드가 읽음으로 다시 그려짐",
       m.group(0) if m else fg[:120])

    print()
    if problems:
        print(f"[042-E 후속 동기화] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[042-E 후속 동기화] 통과 {checks}건 — 쿠폰 대조·만료 강등·캘린더 자동 강등·읽음 동기화 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
