#!/usr/bin/env python3
"""048-E 회귀 테스트 — 허브 쿠폰 SSOT · calendar/MY 일정 단일화 · 코드 만료 일정 파생 (QuickJS).

    python3 tests/048/test_ssot_048e.py
    NEXA_ROOT=/workspace/work/048e-before python3 tests/048/test_ssot_048e.py  # 수정 전 실패 재현

확인 항목
  1. 3개 허브(genshin·wuwa·starrail)가 인라인 쿠폰 목록을 두지 않고
     nexa-shared-data.js(NEXA_CODES.hubCodes)를 읽습니다.
  2. 허브 상태 분류: 공식·확인 중 → active, 제보·미검증 → soft, 만료 → expired.
     NS4DU8AAGXBP는 공용 데이터 기준 만료(2026-12-02, 추적기 다수·공식 공지 미확인)로
     starrail 허브 활성 목록에서 빠지고 만료 목록에 나타납니다.
  3. 구 원신 허브에만 있던 GS73XANALH·GS73XANLRT(제보)·AZHG3SKV31LU·2BJ64QRZ7RT8(만료)이
     공용 데이터로 흡수되어 허브 목록에 남아 있습니다.
  4. 048 자동 강등(demote_expired_coupons)이 nexa-shared-data.js만 고쳤을 때
     허브 데이터(hubCodes)에서도 즉시 만료 목록으로 이동합니다.
  5. calendar·my 는 인라인 EVENTS 사본 없이 NEXA_CODES.events 한 곳을 읽고,
     코드 만료 일정(p-code·g-code2·k-code·s-code·g-code1·past-*)의 start 가
     쿠폰 expireAt/expireDate 에서 파생됩니다.
  6. 공식 확인 활성 쿠폰(TSARITSASCALLTOARMS)은 묶음에 없어도 자동 파생되고,
     제보(reported)만 있는 코드(YSUQJBOHAYII)는 일정으로 파생되지 않습니다.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(os.environ.get("NEXA_ROOT") or pathlib.Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))
SHARED_PATH = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"


def new_ctx(shared_text: str | None = None):
    ctx = quickjs.Context()
    ctx.eval(
        "var window = globalThis; window.localStorage = {_d:{},"
        "getItem:function(k){return this._d[k]===undefined?null:this._d[k];},"
        "setItem:function(k,v){this._d[k]=String(v);}};"
    )
    ctx.eval(shared_text if shared_text is not None else SHARED_PATH.read_text(encoding="utf-8"))
    return ctx


def hub_summary(ctx, game: str, iso: str) -> dict:
    if ctx.eval("typeof NEXA_CODES.hubCodes") != "function":
        return {"active": [], "soft": [], "expired": []}
    return json.loads(ctx.eval(
        "(function () {\n"
        f"  var h = window.NEXA_CODES.hubCodes({json.dumps(game)}, new Date({json.dumps(iso)}));\n"
        "  function map(list) { return list.map(function (r) {\n"
        "    return { code: r.code.code, status: r.status, label: r.info.label, date: r.info.dateLabel };\n"
        "  }); }\n"
        "  return JSON.stringify({ active: map(h.active), soft: map(h.soft), expired: map(h.expired) });\n"
        "})()"
    ))


def ids(rows) -> list[str]:
    return [r["code"] for r in rows]


def main() -> int:
    passed = failed = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"PASS {name}")
        else:
            failed += 1
            print(f"FAIL {name}" + (f" :: {detail}" if detail else ""))

    shared_text = SHARED_PATH.read_text(encoding="utf-8")

    # ---------------------------------------------------------------- 1) 허브 소스
    for slug in ("genshin", "wuwa", "starrail"):
        html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        check(f"{slug}: nexa-shared-data.js 로드", "assets/js/nexa-shared-data.js" in html)
        check(f"{slug}: NEXA_CODES.hubCodes 사용", "NEXA_CODES.hubCodes" in html)
        for legacy in ("var CODES_OK = [", "var CODES_SOFT = [", "var CODES_DEAD = [",
                       "var CODES_ACTIVE = [", "var CODES_EXPIRED = ["):
            check(f"{slug}: 인라인 목록 제거 ({legacy})", legacy not in html)

    # ---------------------------------------------------------------- 2) 허브 데이터
    ctx = new_ctx()
    check("nexa-shared-data.js: NEXA_CODES.hubCodes 제공",
          ctx.eval("typeof NEXA_CODES.hubCodes") == "function")
    g = hub_summary(ctx, "genshin", "2026-12-20T15:00:00+09:00")
    g_active, g_soft, g_exp = ids(g["active"]), ids(g["soft"]), ids(g["expired"])
    check("genshin active: PJ2KEBRAYSRM·TSARITSASCALLTOARMS·AMONGSNEZHNAYA·GENSHINGIFT",
          all(c in g_active for c in ("PJ2KEBRAYSRM", "TSARITSASCALLTOARMS", "AMONGSNEZHNAYA",
                                      "GENSHINGIFT", "BDDXLL2RKD9S", "GS73XOQOTQ", "GS73XIABBB",
                                      "ANASTASYA", "QYJWFB784MFL")), str(g_active))
    check("genshin active: 만료 확인 중 2건은 verifying_expiry",
          {r["code"]: r["status"] for r in g["active"]}.get("AZHGG7H2ZQZS") == "verifying_expiry"
          and {r["code"]: r["status"] for r in g["active"]}.get("CDOF4X83H7X2") == "verifying_expiry")
    check("genshin soft: 구 허브 전용 GS73XANALH·GS73XANLRT·ULBBS93Q1I7R 흡수",
          all(c in g_soft for c in ("GS73XANALH", "GS73XANLRT", "ULBBS93Q1I7R",
                                    "YSUQJBOHAYII", "QYJW92K1DS3X", "QYJW21ZVV5Z8",
                                    "QYJWQVRI39BE", "KHTQ9H12ZRJO")), str(g_soft))
    check("genshin expired: POYMANSXF877 + 구 허브 전용 AZHG3SKV31LU·2BJ64QRZ7RT8",
          all(c in g_exp for c in ("POYMANSXF877", "AZHG3SKV31LU", "2BJ64QRZ7RT8",
                                   "THEHEADMAID", "CRYOARCHONAFS", "THEWORLDSHELOVES")), str(g_exp))
    check("genshin 세 구역 중복 없음",
          len(g_active) + len(g_soft) + len(g_exp) == len(set(g_active + g_soft + g_exp)))
    check("genshin active 정렬: 만료 임박(PJ2KEBRAYSRM)이 먼저",
          len(g_active) >= 2 and g_active[0] == "PJ2KEBRAYSRM"
          and g_active[1] == "TSARITSASCALLTOARMS", str(g_active[:3]))

    w = hub_summary(ctx, "wuwa", "2026-12-20T15:00:00+09:00")
    check("wuwa active: WUTHERINGGIFT 하나", ids(w["active"]) == ["WUTHERINGGIFT"], str(ids(w["active"])))
    check("wuwa expired 6건", ids(w["expired"]) == [
        "NEWFEDERATION", "CHAPTEROFTHEYEAR", "MECHREADY",
        "TRAINOFSOULS", "BLOOMINGFLOWERS", "SCHOOLLIFE"], str(ids(w["expired"])))

    s = hub_summary(ctx, "starrail", "2026-12-20T15:00:00+09:00")
    s_active, s_exp = ids(s["active"]), ids(s["expired"])
    check("starrail active: 공식 7 + 확인 중 3 = 10건",
          len(s_active) == 10 and "NS4DU8AAGXBP" not in s_active, str(s_active))
    s_status = {r["code"]: r["status"] for r in s["active"]}
    check("starrail active: 5S6ZHRWTDNJB·4TKSX77Y58QK·CTK5DRQVT48F 는 만료 확인 중",
          all(s_status.get(c) == "verifying_expiry"
              for c in ("5S6ZHRWTDNJB", "4TKSX77Y58QK", "CTK5DRQVT48F")), str(s_status))
    ns4 = next((r for r in s["expired"] if r["code"] == "NS4DU8AAGXBP"), None)
    check("starrail expired: NS4DU8AAGXBP 공용 데이터 기준(2026-12-02)",
          ns4 is not None and ns4["date"] == "2026-12-02", str(ns4))
    check("starrail expired 9건", len(s_exp) == 9, str(s_exp))

    # ---------------------------------------------------------------- 3) 자동 강등 연동
    # 2026-12-31 09:00 KST: PJ2KEBRAYSRM(12-30 만료)이 ACTIVE → EXPIRED 로 이동해야 합니다.
    demoted_text, moved = ar.demote_expired_coupons(
        shared_text, datetime(2026, 12, 31, 9, 0, tzinfo=KST))
    moved_codes = [e["code"] for e in moved]
    check("자동 강등: 12-31 09:00 에 PJ2KEBRAYSRM 이동", "PJ2KEBRAYSRM" in moved_codes, str(moved_codes))
    check("자동 강등: 10M1NTRNR(12-31 날짜만)은 당일 유지", "10M1NTRNR" not in moved_codes, str(moved_codes))
    ctx2 = new_ctx(demoted_text)
    g2 = hub_summary(ctx2, "genshin", "2026-12-31T09:00:00+09:00")
    check("자동 강등 후 genshin 허브 active 에서 PJ2KEBRAYSRM 제거",
          "PJ2KEBRAYSRM" not in ids(g2["active"]), str(ids(g2["active"])))
    check("자동 강등 후 genshin 허브 expired 에 PJ2KEBRAYSRM 즉시 등장",
          "PJ2KEBRAYSRM" in ids(g2["expired"]) and
          next(r for r in g2["expired"] if r["code"] == "PJ2KEBRAYSRM")["status"] == "expired",
          str(ids(g2["expired"])[:4]))
    check("자동 강등 후에도 다른 활성 코드(TSARITSASCALLTOARMS) 유지",
          "TSARITSASCALLTOARMS" in ids(g2["active"]), str(ids(g2["active"])))
    # 자동 강등본도 데이터 검증(필드·중복)을 그대로 통과해야 합니다.
    initial = json.loads(ctx.eval(
        "JSON.stringify({a: NEXA_CODES.active.length, e: NEXA_CODES.expired.length})"))
    counts = json.loads(ctx2.eval(
        "JSON.stringify({a: NEXA_CODES.active.length, e: NEXA_CODES.expired.length})"))
    check("자동 강등 후 active·expired 가 이동 건수만큼 이동",
          counts["a"] == initial["a"] - len(moved_codes)
          and counts["e"] == initial["e"] + len(moved_codes),
          f"{counts} initial={initial} moved={moved_codes}")

    # ---------------------------------------------------------------- 4) 일정 단일화
    for slug in ("calendar", "my"):
        html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
        check(f"{slug}: NEXA_CODES.events 사용", "NEXA_CODES.events" in html)
        check(f"{slug}: 인라인 EVENTS 목록 사본 제거", "var EVENTS = [" not in html)
        check(f"{slug}: nexa-shared-data.js 로드", "assets/js/nexa-shared-data.js" in html)

    ev_raw = ctx.eval("JSON.stringify(typeof NEXA_CODES.events === 'undefined' ? null : NEXA_CODES.events)")
    events = json.loads(ev_raw) if ev_raw and ev_raw != "null" else []
    by_id = {e["id"]: e for e in events}
    check("공용 일정 23 + 자동 파생 1 = 24건", len(events) == 24, str(len(events)))
    expected_starts = {
        "g-code1": "2026-12-16T01:00",
        "g-code2": "2026-12-30",
        "s-code": "2026-12-18T00:59",
        "p-code": "2026-12-22T00:59",
        "k-code": "2026-12-31",
        "past-g-code": "2026-12-07T13:00",
        "past-w-code": "2026-12-14T01:00",
        "past-s-code": "2026-12-14T01:00",
    }
    for eid, start in expected_starts.items():
        check(f"일정 파생 {eid}.start = {start}",
              by_id.get(eid, {}).get("start") == start,
              str(by_id.get(eid, {}).get("start")))
    auto_id = "code-auto-genshin-TSARITSASCALLTOARMS"
    check("자동 파생 일정: TSARITSASCALLTOARMS 2027-01-16T00:59",
          auto_id in by_id and by_id[auto_id]["start"] == "2027-01-16T00:59"
          and by_id[auto_id]["t"] == "code", str(by_id.get(auto_id)))
    check("제보만 있는 YSUQJBOHAYII 는 일정으로 파생되지 않음",
          not any("YSUQJBOHAYII" in (e.get("codes") or []) or "YSUQJBOHAYII" in str(e.get("id"))
                  for e in events))
    check("기존 비(非)코드 일정은 그대로 유지(g-quest·a-release·t-patch)",
          by_id.get("g-quest", {}).get("start") == "2026-12-16T13:00"
          and by_id.get("a-release", {}).get("start") == "2027-01-15"
          and by_id.get("t-patch", {}).get("start") == "2026-12-16")
    check("파생 일정 시작 시각은 해당 쿠폰 expireAt/expireDate 와 일치",
          by_id.get("p-code", {}).get("start") == "2026-12-22T00:59"
          and "PJ2KEBRAYSRM" in by_id.get("g-code2", {}).get("codes", [])
          and "SILVERPALACE1214" in by_id.get("p-code", {}).get("codes", []))

    # 쿠폰 만료일을 바꾸면 파생 일정이 즉시 따라 움직여야 합니다.
    moved_start = None
    if ctx.eval("typeof NEXA_CODES.buildEvents") == "function":
        moved_start = json.loads(ctx.eval(
            "(function () {\n"
            "  var C = window.NEXA_CODES;\n"
            "  var target = null;\n"
            "  for (var i = 0; i < C.active.length; i++) if (C.active[i].code === 'SILVERPALACE1214') target = C.active[i];\n"
            "  target.expireAt = '2026-12-23T12:00'; target.ends = '2026-12-23T12:00';\n"
            "  var out = null, evs = C.buildEvents();\n"
            "  for (var j = 0; j < evs.length; j++) if (evs[j].id === 'p-code') out = evs[j].start;\n"
            "  return JSON.stringify(out);\n"
            "})()"
        ))
    check("쿠폰 expireAt 변경 → p-code 일정 start 자동 갱신", moved_start == "2026-12-23T12:00",
          str(moved_start))

    # rules: 코드 만료일이 없는 코드는 코드 일정을 만들지 않습니다(필터).
    no_exp = ["buildEvents 없음"] if ctx.eval("typeof NEXA_CODES.buildEvents") != "function" else json.loads(ctx.eval(
        "(function () {\n"
        "  var C = window.NEXA_CODES;\n"
        "  var e = C.buildEvents();\n"
        "  var bad = [];\n"
        "  for (var i = 0; i < e.length; i++) if (e[i].t === 'code' && !e[i].start) bad.push(e[i].id);\n"
        "  return JSON.stringify(bad);\n"
        "})()"
    ))
    check("모든 파생 코드 일정에 start 존재", no_exp == [], str(no_exp))

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
