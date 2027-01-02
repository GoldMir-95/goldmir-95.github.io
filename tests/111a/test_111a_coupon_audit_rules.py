#!/usr/bin/env python3
"""111-A — 쿠폰 만료/미검증 자동 점검 규칙 회귀 테스트.

    python3 tests/111a/test_111a_coupon_audit_rules.py

검증 범위
  1) 규칙 단위 테스트(합성 fixture · 고정 시각) — 날짜 의존 없음
       R1 중복 코드 · R2 출처 URL 누락 · R3 만료 코드가 활성 목록에 잔존 ·
       R4 EXPIRED 인데 s!=dead · R5 D-3 · R6 D-7 · R7 판정 갈림(verify) ·
       R8 미검증(제보만) · R9 공식 근거 약함 · C1/C2 캘린더 만료·예정
  2) 경계값: D-7/D-3/오늘/어제, 정확 시각(expireAt) 경과·직전, D+8 제외
  3) CLI 기본은 리포트 전용(exit 0) · --strict 는 구조 오류(error)만 exit 2
  4) 실제 SSOT(site/static/js/nexa-shared-data.js) 를 고정 기준시각
     2026-12-24 22:26 KST 로 점검 — 구조 오류 0 · D-7 목록 · 판정 갈림 · 미검증 목록
  5) docs/111a-dates-and-coupon-rules.md 의 <!-- 111A-AUDIT --> JSON 스냅샷 == 규칙 실행 결과
     (벽시계가 아니라 고정 as_of 로 계산하므로 날짜가 흘러도 결과가 바뀌지 않음)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import coupon_audit as ca  # noqa: E402
import coupon_pages as cp  # noqa: E402

AS_OF = datetime(2026, 12, 24, 22, 26, tzinfo=ca.KST)
DOC = ROOT / "docs" / "111a-dates-and-coupon-rules.md"
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f" — {detail}" if detail else ""))


def mk(g: str = "genshin", code: str = "TESTCODE", s: str = "official", **kw) -> dict:
    base = {
        "g": g, "label": "테스트", "code": code, "reward": "원석 60 · 모험가의 경험 5",
        "s": s, "ends": "",
        "note": "12-24 공식 게시 확인" if s == "official" else "12-24 확인",
        "src": "https://genshin.hoyoverse.com/ko/gift" if s == "official" else "https://gachafeed.moe/ko/genshin/codes/",
    }
    base.update(kw)
    return base


def mkdata(active=None, expired=None) -> dict:
    return {
        "active": active or [], "expired": expired or [],
        "games": {"genshin": {"redeem": "https://genshin.hoyoverse.com/ko/gift"}},
        "verified_at": "2026-12-21 16:00 KST", "verified_date": "2026-12-21",
    }


def rules(report: dict) -> list[str]:
    return [f["rule"] for f in report["findings"]]


def codes(rows: list[dict]) -> set[str]:
    return {r["code"] for r in rows}


def ids(rows: list[dict]) -> set[str]:
    return {r["id"] for r in rows}


# --------------------------------------------------------------------------- #
# 1) 단위 테스트 — 합성 fixture
# --------------------------------------------------------------------------- #
def test_clean_fixture() -> None:
    data = mkdata(
        active=[
            mk(code="OFFICIAL1"),
            mk(code="SUCCESS1", s="reported", report="success", note="12-24 사용 성공"),
        ],
        expired=[mk(code="DEAD1", s="dead")],
    )
    r = ca.audit_coupons(data, AS_OF, [])
    check("clean: error 0", r["summary"]["errors"] == 0, str(r["findings"]))
    check("clean: warn 0", r["summary"]["warnings"] == 0, str(r["findings"]))
    check("clean: 활성 상태 집계 공식 1·성공 제보 1",
          r["dataset"]["active_by_state"]["official_active"] == 1
          and r["dataset"]["active_by_state"]["user_reported_success"] == 1)
    check("clean: 사용 성공 제보는 미검증 목록에 안 들어감",
          codes(r["lists"]["unverified"]) == set() and len(r["lists"]["user_reported_success"]) == 1)


def test_duplicate_and_src() -> None:
    r = ca.audit_coupons(mkdata(active=[mk(code="DUP")], expired=[mk(code="DUP", s="dead")]), AS_OF, [])
    check("R1: ACTIVE·EXPIRED 중복 검출", "R1" in rules(r) and r["summary"]["errors"] >= 1
          and r["lists"]["duplicates"][0]["buckets"] == ["active", "expired"])
    r2 = ca.audit_coupons(mkdata(active=[mk(code="DUP"), mk(code="DUP")]), AS_OF, [])
    check("R1: 같은 목록 내부 중복 검출", "R1" in rules(r2))
    r3 = ca.audit_coupons(mkdata(active=[mk(code="NOSRC", src="")]), AS_OF, [])
    check("R2: 빈 src 검출", "R2" in rules(r3) and codes(r3["lists"]["missing_src"]) == {"NOSRC"})
    r4 = ca.audit_coupons(mkdata(active=[mk(code="BADS", src="ftp://example.com/x")]), AS_OF, [])
    check("R2: http(s) 아닌 src 검출", "R2" in rules(r4))
    r5 = ca.audit_coupons(mkdata(expired=[mk(code="BADS2", s="dead", src="")]), AS_OF, [])
    check("R2: 만료 목록의 출처 누락도 검출", "R2" in rules(r5))


def test_expired_rules() -> None:
    r = ca.audit_coupons(mkdata(active=[mk(code="PAST", expireDate="2026-12-23", ends="2026-12-23")]), AS_OF, [])
    check("R3: 만료일 경과 코드가 ACTIVE 에 남음 → error",
          "R3" in rules(r) and r["summary"]["errors"] == 1
          and codes(r["lists"]["expired_overdue"]) == {"PAST"}
          and codes(r["lists"]["expiring_d7"]) == set())
    r2 = ca.audit_coupons(mkdata(active=[mk(code="DEADACT", s="dead")]), AS_OF, [])
    check("R3: s=dead 가 ACTIVE 에 있음 → error", "R3" in rules(r2) and r2["summary"]["errors"] == 1)
    r3 = ca.audit_coupons(mkdata(expired=[mk(code="NOTDEAD", s="reported", report="success")]), AS_OF, [])
    check("R4: EXPIRED 인데 s!=dead → error", "R4" in rules(r3) and r3["summary"]["errors"] == 1)


def test_expiry_boundaries() -> None:
    def run(**kw):
        return ca.audit_coupons(mkdata(active=[mk(code="B", **kw)]), AS_OF, [])

    d7 = run(expireDate="2026-12-31", ends="2026-12-31")
    check("R6: 오늘+7일 = D-7 만료 임박", "R6" in rules(d7) and codes(d7["lists"]["expiring_d7"]) == {"B"}
          and d7["lists"]["expiring_d7"][0]["dday"] == 7)
    d8 = run(expireDate="2027-01-01", ends="2027-01-01")
    check("D+8: 목록 제외", not ({"R5", "R6"} & set(rules(d8))))
    d4 = run(expireDate="2026-12-28", ends="2026-12-28")
    check("D-4: R6(임박)", "R6" in rules(d4) and "R5" not in rules(d4))
    d3 = run(expireDate="2026-12-27", ends="2026-12-27")
    check("R5: 오늘+3일 = D-3 긴급", "R5" in rules(d3) and codes(d3["lists"]["expiring_d3"]) == {"B"})
    d1 = run(expireDate="2026-12-25", ends="2026-12-25")
    check("R5: D-1", "R5" in rules(d1) and d1["lists"]["expiring_d3"][0]["dday"] == 1)
    d0 = run(expireDate="2026-12-24", ends="2026-12-24")
    check("R5: 오늘(D-0, 시각 미공지)은 만료 전 → 긴급", "R5" in rules(d0) and "R3" not in rules(d0))
    # 정확 시각(expireAt)
    ex_past = run(expireAt="2026-12-24T22:00", ends="2026-12-24T22:00")
    check("정확 시각: 기준 시각 직전이면 만료(R3)", "R3" in rules(ex_past))
    ex_future = run(expireAt="2026-12-27T22:26", ends="2026-12-27T22:26")
    check("정확 시각: 딱 72시간 뒤 → D-3", "R5" in rules(ex_future) and ex_future["lists"]["expiring_d3"][0]["dday"] == 3)
    ex7 = run(expireAt="2026-12-31T22:26", ends="2026-12-31T22:26")
    check("정확 시각: 딱 168시간 뒤 → D-7", "R6" in rules(ex7) and ex7["lists"]["expiring_d7"][0]["dday"] == 7)


def test_verifying_unverified_official() -> None:
    data = mkdata(active=[
        mk(code="SPLIT", s="reported", verify=True, note="12-24 판정 갈림"),
        mk(code="REPORTED", s="reported", note="12-24 제보"),
        mk(code="OK", s="reported", report="success", note="12-24 성공"),
        mk(code="WEAKBASIS", s="official", src="https://example.com/codes", note="12-24 확인"),
    ])
    r = ca.audit_coupons(data, AS_OF, [])
    check("R7: verify=true → 판정 갈림 목록", codes(r["lists"]["verifying_split"]) == {"SPLIT"}
          and "R7" in rules(r))
    check("R8: 제보만 → 미검증 목록(성공 제보·판정 갈림 제외)",
          codes(r["lists"]["unverified"]) == {"REPORTED"} and "R8" in rules(r))
    check("R9: s=official 인데 비공식 출처·공식 근거 없음 → warn",
          "R9" in rules(r) and any(f["code"] == "WEAKBASIS" for f in r["findings"] if f["rule"] == "R9"))


def test_calendar_rules() -> None:
    events = [
        {"id": "ev-d7", "g": "genshin", "t": "event", "short": "D-7 이벤트", "start": "2026-12-16T13:00",
         "end": "2026-12-31T00:59", "checked": "2026-12-21 16:00 KST"},
        {"id": "ev-d3", "g": "pokemon", "t": "cup", "short": "D-3 대회", "start": "2026-12-25T11:00",
         "end": "2026-12-27T10:59", "checked": "2026-12-21 16:00 KST"},
        {"id": "ev-past", "g": "genshin", "t": "code", "short": "지난 코드", "start": "2026-12-16T01:00",
         "checked": "2026-12-16 10:00 KST"},
        {"id": "ev-code", "g": "pokemon", "t": "code", "short": "코드 만료", "start": "2026-12-30",
         "checked": "2026-12-21 16:00 KST"},
        {"id": "ev-soon", "g": "tft", "t": "patch", "short": "다음 패치", "start": "2026-12-26",
         "checked": "2026-12-21 16:00 KST"},
        {"id": "ev-later", "g": "tft", "t": "patch", "short": "먼 패치", "start": "2027-01-06",
         "checked": "2026-12-21 16:00 KST"},
    ]
    r = ca.audit_coupons(mkdata(), AS_OF, events)
    check("C1: 이벤트 종료 D-7 → calendar_expiring_d7",
          ids(r["lists"]["calendar_expiring_d7"]) == {"ev-d7", "ev-code"},
          str(r["lists"]["calendar_expiring_d7"]))
    check("C1: 종료 D-3 → calendar_expiring_d3", {x["id"] for x in r["lists"]["calendar_expiring_d3"]} == {"ev-d3"})
    check("C1: 지난 코드 만료는 목록 제외", all(x["id"] != "ev-past" for x in r["lists"]["calendar_expiring_d7"]))
    check("C1: code 유형은 start=만료일로 계산(D-6)", any(x["id"] == "ev-code" and x["dday"] == 6
                                                    for x in r["lists"]["calendar_expiring_d7"]))
    check("C2: 예정 일정 D-7 이내만(2027-01-06 제외) — 12-25 대회 시작·12-26 패치 포함",
          ids(r["lists"]["calendar_upcoming_d7"]) == {"ev-d3", "ev-soon"},
          str(r["lists"]["calendar_upcoming_d7"]))


def test_exit_code() -> None:
    err = ca.audit_coupons(mkdata(active=[mk(code="DUP"), mk(code="DUP")]), AS_OF, [])
    warn = ca.audit_coupons(mkdata(active=[mk(code="P", expireDate="2026-12-27", ends="2026-12-27")]), AS_OF, [])
    check("exit: 기본 리포트 전용 → error 있어도 0", ca.exit_code(err, strict=False) == 0)
    check("exit: --strict → 구조 오류 있으면 2", ca.exit_code(err, strict=True) == 2)
    check("exit: --strict 여도 날짜 경고는 0", ca.exit_code(warn, strict=True) == 0)


# --------------------------------------------------------------------------- #
# 2) 실제 SSOT · 캘린더 · 문서 스냅샷
# --------------------------------------------------------------------------- #
def test_real_ssot() -> None:
    data = cp.load_shared_data(SHARED)
    events = ca.load_calendar_events()
    r = ca.audit_coupons(data, AS_OF, events)
    ds = r["dataset"]

    check("real: 캘린더 EVENTS 파싱 27건 · g-quest 존재", len(events) == 27  # 271-A: k-ny2027 추가로 26 → 27
          and any(e.get("id") == "g-quest" for e in events), str(len(events)))
    check("real: 구조 오류(error) 0", r["summary"]["errors"] == 0, str([f for f in r["findings"] if f["level"] == "error"]))
    check("real: 활성 40 · 만료 기록 37", ds["active_total"] == 40 and ds["expired_total"] == 37,
          f"{ds['active_total']} / {ds['expired_total']}")
    check("real: 상태 집계 공식 15·성공 제보 1·미검증 18·판정 갈림 6",
          ds["active_by_state"]["official_active"] == 15
          and ds["active_by_state"]["user_reported_success"] == 1
          and ds["active_by_state"]["unverified"] == 18
          and ds["active_by_state"]["verifying_expiry"] == 6
          and ds["active_by_state"]["expired"] == 0, json.dumps(ds["active_by_state"]))
    exp7 = {x["code"]: x["dday"] for x in r["lists"]["expiring_d7"]}
    check("real: D-7 목록 = PJ2KEBRAYSRM(D-5)·10M1NTRNR(D-7)", exp7 == {"PJ2KEBRAYSRM": 5, "10M1NTRNR": 7}, str(exp7))
    check("real: D-3 목록 없음", r["lists"]["expiring_d3"] == [])
    check("real: 판정 갈림 6종",
          codes(r["lists"]["verifying_split"]) == {"SILVERPALACESPB", "CDOF4X83H7X2", "DVME2MOHOQJT",
                                                    "5S6ZHRWTDNJB", "4TKSX77Y58QK", "CTK5DRQVT48F"},
          str(sorted(codes(r["lists"]["verifying_split"]))))
    check("real: 미검증(제보만) 18종", len(r["lists"]["unverified"]) == 18
          and "10M1NTRNR" in codes(r["lists"]["unverified"]))
    cal_ids = {x["id"]: x["dday"] for x in r["lists"]["calendar_expiring_d7"]}
    check("real: 캘린더 D-7 — Discord Quest(g-quest D-7)·10M1NTRNR(k-code D-7)·PJ2KEBRAYSRM(g-code2 D-6)·글로벌 챌린지(k-gc D-4)",
          cal_ids.get("g-quest") == 7 and cal_ids.get("k-code") == 7 and cal_ids.get("g-code2") == 6
          and cal_ids.get("k-gc") == 4, str(cal_ids))
    check("real: 경과 코드가 활성 목록에 남은 항목 0", r["lists"]["expired_overdue"] == [])
    check("real: 중복·출처 누락 0", r["lists"]["duplicates"] == [] and r["lists"]["missing_src"] == [])


def test_doc_snapshot() -> None:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*111A-AUDIT\s*-->\s*```json\s*(\{.*?\})\s*```", text, re.S)
    check("doc: <!-- 111A-AUDIT --> JSON 블록 존재", m is not None)
    if not m:
        return
    doc_report = json.loads(m.group(1))
    data = cp.load_shared_data(SHARED)
    live = ca.audit_coupons(data, ca.parse_as_of(doc_report["as_of"]), ca.load_calendar_events())
    check("doc: 스냅샷 as_of = 2026-12-24 22:26 KST", doc_report.get("as_of") == "2026-12-24 22:26 KST",
          str(doc_report.get("as_of")))
    check("doc: 스냅샷 == 현재 SSOT 규칙 실행 결과", doc_report == live,
          "SSOT 가 바뀌었으면 docs/111a-dates-and-coupon-rules.md 의 스냅샷을 재생성하세요")
    # 문서 요약표 핵심 문구
    check("doc: D-7 임박 문구(PJ2KEBRAYSRM·10M1NTRNR)와 Discord Quest 기재",
          "PJ2KEBRAYSRM" in text and "10M1NTRNR" in text and "Discord Quest" in text)


def main() -> int:
    test_clean_fixture()
    test_duplicate_and_src()
    test_expired_rules()
    test_expiry_boundaries()
    test_verifying_unverified_official()
    test_calendar_rules()
    test_exit_code()
    test_real_ssot()
    test_doc_snapshot()
    print(f"\n{passed} passed · {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
