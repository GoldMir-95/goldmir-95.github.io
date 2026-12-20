#!/usr/bin/env python3
"""업무 034-D 검증 — MY 게임 비서가 날짜만 있는 일정을 당일 00:01부터 제외하던 버그 수정.

    python3 tests/034d/verify_advisor_date_only.py

현상(수정 전 e9d5472): 일반 일정 목록(upcomingEvents/renderEvents)은 날짜만 있는 일정
(예: `2026-12-16`)을 당일 내내(D-day) 유지하는데, 게임 비서(advSnapshot → advHoursUntil)는
그 일정을 그날 00:00 KST 로 parse 해서 00:01 부터 "지난 일정"으로 보고 빼버렸습니다.

기대(수정 후) — site/extra/my/index.html
  1) 날짜만 있는 일정은 당일 00:01·13:00·23:59(그리고 23:59:59.999)까지 일반 목록과
     게임 비서(adv-events, advSnapshot.events)에 모두 남는다.
  2) 그 일정은 익일 00:00:00.000 KST 부터는 일반 목록·비서 양쪽에서 빠진다(일반 목록과 기준 일치).
  3) 시각이 지정된 일정(예: 2026-12-16T07:00)은 기존처럼 정확한 시각 기준으로 만료된다
     (06:59:59 포함, 07:00:00 포함 — 기존 eh < 0 기준, 07:00:01 제외).
  4) 비서의 7일 창은 날짜만 있는 일정에 대해 일반 목록과 같은 D-day 기준을 쓴다
     (D-7 포함, D-8 제외). 시각 지정 일정은 기존 168시간 기준 그대로다.
  5) advEventEnd/advHoursUntil: 날짜만 있는 일정의 끝은 그날 23:59:59.999 KST,
     시각 지정 일정은 지정 시각 그대로다.

공용 테스트(verify_codes_b19.py)의 가짜 DOM·고정 시각 QuickJS 틀을 재사용합니다.
"""
from __future__ import annotations

import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

try:
    import quickjs  # noqa: F401
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import verify_codes_b19 as b19  # noqa: E402

KST = timezone(timedelta(hours=9))

DATE_ONLY_DAY = "2026-12-16"          # EVENTS t-patch (날짜만 있음)
DATE_ONLY_TITLE = "롤토체스 19.2 패치 적용"
DATE_ONLY_D7 = "2026-12-30"           # EVENTS g-code2 (날짜만 있음)
DATE_ONLY_D7_TITLE = "원신 PJ2KEBRAYSRM 코드 만료"
TIMED_DAY_TIME = "2026-12-16T07:00"   # EVENTS g-maint (시각 지정)
TIMED_DAY_TITLE = "원신 7.3 「그녀가 사랑한 세상」 업데이트 점검"
TIMED_NOON = "2026-12-16T12:00"       # EVENTS g-open (시각 지정)
TIMED_NOON_TITLE = "전반 기원 「극야의 첫 여명」"

EXPORT_ANCHOR = "  loadAll();\n  renderAll();\n  startTabFromHash();"
EXPORT_LINE = (
    "  window.__myAdvisorTest = { advHoursUntil: advHoursUntil,"
    " advEventEnd: (typeof advEventEnd === \"function\" ? advEventEnd : null),"
    " advIsDateOnly: (typeof advIsDateOnly === \"function\" ? advIsDateOnly : null),"
    " parseStart: parseStart, ddayOf: ddayOf,"
    " advSnapshot: advSnapshot, EVENTS: EVENTS, ADV_SOON_DAYS: ADV_SOON_DAYS };\n"
)


def my_script() -> str:
    script = b19.inline_script(ROOT / "site" / "extra" / "my" / "index.html")
    script = script.replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")
    if EXPORT_ANCHOR not in script:
        raise SystemExit("MY 스크립트에서 테스트 훅 주입 위치를 찾지 못했습니다")
    return script.replace(EXPORT_ANCHOR, EXPORT_LINE + EXPORT_ANCHOR)


MY_JS = my_script()


def kst(y: int, mo: int, d: int, h: int, mi: int, s: int = 0, ms: int = 0) -> int:
    return int(datetime(y, mo, d, h, mi, s, ms * 1000, tzinfo=KST).timestamp() * 1000)


def run_at(now_ms: int) -> dict:
    """MY 페이지를 고정 시각(QuickJS)에서 실행하고 일반 목록·비서 목록 상태를 돌려줍니다."""
    ctx = b19.new_page_ctx(now_ms)
    ctx.eval(MY_JS)
    raw = ctx.eval(r"""
    (function () {
      function el(id) { return __els[id] || { innerHTML: "", textContent: "", hidden: true }; }
      var T = window.__myAdvisorTest;
      var snap = T.advSnapshot();
      var events = [];
      for (var i = 0; i < snap.events.length; i++) {
        events.push({ id: snap.events[i].ev.id, start: snap.events[i].ev.start,
                      h: snap.events[i].h, dd: snap.events[i].dd });
      }
      function hours(s) {
        var h = T.advHoursUntil(s);
        return h === null ? null : h;
      }
      return JSON.stringify({
        eventsList: el("events-list").innerHTML,
        advEvents: el("adv-events").innerHTML,
        advEventsEmpty: !!el("adv-events-empty").hidden,
        snapEvents: events,
        hoursDateOnly: hours("2026-12-16"),
        hoursTimed: hours("2026-12-16T07:00"),
        endDateOnly: T.advEventEnd ? T.advEventEnd("2026-12-16") : null,
        endTimed: T.advEventEnd ? T.advEventEnd("2026-12-16T07:00") : null,
        parseDateOnly: T.parseStart("2026-12-16").getTime(),
        parseTimed: T.parseStart("2026-12-16T07:00").getTime(),
        ddayDateOnly: T.ddayOf("2026-12-16"),
        ddayTimed: T.ddayOf("2026-12-16T07:00"),
        soonDays: T.ADV_SOON_DAYS
      });
    })()
    """)
    return json.loads(raw)


problems: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        problems.append(f"{name}: {detail}")


def has(html: str, needle: str) -> bool:
    return needle in html


def event_in(events: list, ev_id: str) -> dict | None:
    for e in events:
        if e["id"] == ev_id:
            return e
    return None


# ------------------------------------------------------------------ 날짜만 있는 일정: 당일 유지

def test_date_only_kept_whole_day() -> None:
    for label, ms in [
        ("00:01", kst(2026, 12, 16, 0, 1)),
        ("13:00", kst(2026, 12, 16, 13, 0)),
        ("23:59", kst(2026, 12, 16, 23, 59)),
        ("23:59:59.999", kst(2026, 12, 16, 23, 59, 59, 999)),
    ]:
        r = run_at(ms)
        check(f"{label} 일반 목록 date-only 유지", has(r["eventsList"], DATE_ONLY_TITLE), "일반 목록에 없음")
        check(f"{label} 비서 목록 date-only 유지", has(r["advEvents"], DATE_ONLY_TITLE), "adv-events 에 없음")
        check(f"{label} 비서 snapshot date-only 유지", event_in(r["snapEvents"], "t-patch") is not None, str([e["id"] for e in r["snapEvents"]]))
        check(f"{label} 비서 빈 안내 숨김", r["advEventsEmpty"] is True, "일정이 있는데 빈 안내가 보임")


def test_date_only_excluded_next_day() -> None:
    r = run_at(kst(2026, 12, 17, 0, 0))
    check("익일 00:00 일반 목록 date-only 제외", not has(r["eventsList"], DATE_ONLY_TITLE), "일반 목록에 남음")
    check("익일 00:00 비서 목록 date-only 제외", not has(r["advEvents"], DATE_ONLY_TITLE), "adv-events 에 남음")
    check("익일 00:00 비서 snapshot 제외", event_in(r["snapEvents"], "t-patch") is None, str([e["id"] for e in r["snapEvents"]]))


def test_other_date_only_event_on_its_day() -> None:
    # 2026-12-30(g-code2, 코드 만료 일정) D-day 00:01 — 일반 목록과 비서 snapshot 에 모두 있어야 합니다.
    # (t="code" 일정은 비서의 '7일 안 일정' DOM 목록이 아니라 코드 섹션에서 다루므로 snapshot 으로 확인합니다.)
    r = run_at(kst(2026, 12, 30, 0, 1))
    check("12-30 00:01 일반 목록 g-code2", has(r["eventsList"], DATE_ONLY_D7_TITLE), "일반 목록에 없음")
    check("12-30 00:01 비서 snapshot g-code2", event_in(r["snapEvents"], "g-code2") is not None, str([e["id"] for e in r["snapEvents"]]))
    check("12-30 00:01 비서 snapshot g-code2 h>0", (event_in(r["snapEvents"], "g-code2") or {}).get("h", -1) > 0, str(event_in(r["snapEvents"], "g-code2")))
    # 2026-12-31 00:00 — 전날(12-30) 일정은 빠지고 12-31 일정은 남습니다.
    r2 = run_at(kst(2026, 12, 31, 0, 0))
    check("12-31 00:00 비서 g-code2 제외", event_in(r2["snapEvents"], "g-code2") is None, "전날 일정이 남음")
    check("12-31 00:00 비서 k-code 유지", event_in(r2["snapEvents"], "k-code") is not None, "12-31 날짜만 일정이 없음")
    check("12-31 00:00 일반 목록 k-code", has(r2["eventsList"], "포켓몬 챔피언스 10M1NTRNR 시리얼 코드 만료"), "일반 목록에 없음")
    # 날짜만 있는 release 일정(2027-01-15 a-release)은 당일 00:01 비서 DOM 목록에도 보입니다.
    r3 = run_at(kst(2027, 1, 15, 0, 1))
    check("2027-01-15 00:01 비서 DOM a-release", has(r3["advEvents"], "무한대(ANANTA) 전 세계 동시 출시"), "adv-events 에 없음")
    check("2027-01-15 00:01 일반 목록 a-release", has(r3["eventsList"], "무한대(ANANTA) 전 세계 동시 출시"), "일반 목록에 없음")


# ------------------------------------------------------------------ 시각 지정 일정: 정확한 시각 기준

def test_timed_event_exact_time() -> None:
    # 06:59:59 — 07:00 점검 전: 비서에 남아야 합니다.
    r_before = run_at(kst(2026, 12, 16, 6, 59, 59))
    check("06:59:59 비서 시각 지정 유지", has(r_before["advEvents"], TIMED_DAY_TITLE), "adv-events 에 없음")
    # 07:00:00 — 기존 eh < 0 기준과 동일하게 0시간 시점까지 포함.
    r_exact = run_at(kst(2026, 12, 16, 7, 0, 0))
    check("07:00:00 비서 시각 지정 기존 기준 유지", has(r_exact["advEvents"], TIMED_DAY_TITLE), "adv-events 에 없음")
    # 048-E: MY가 캘린더 단일 소스 EVENTS를 쓰면서 g-maint에 종료 시각(12:00)이 함께 들어옵니다.
    # 07:00:01에는 진행 중인 점검으로 남고, 12:00:01 종료 후에는 비서에서 빠집니다.
    r_after = run_at(kst(2026, 12, 16, 7, 0, 1))
    check("07:00:01 비서 진행 중 점검 유지(12:00 종료)", has(r_after["advEvents"], TIMED_DAY_TITLE), "adv-events 에서 빠짐")
    r_maint_end = run_at(kst(2026, 12, 16, 12, 0, 1))
    check("12:00:01 비서 점검 종료 후 제외", not has(r_maint_end["advEvents"], TIMED_DAY_TITLE), "adv-events 에 남음")
    check("07:00:01 일반 목록은 기존처럼 당일 유지", has(r_after["eventsList"], TIMED_DAY_TITLE), "일반 목록에서도 빠짐(기존 동작과 다름)")

    # 12:00 개막도 같은 기준.
    r_noon_before = run_at(kst(2026, 12, 16, 11, 59, 59))
    check("11:59:59 비서 12:00 일정 유지", has(r_noon_before["advEvents"], TIMED_NOON_TITLE), "adv-events 에 없음")
    r_noon_after = run_at(kst(2026, 12, 16, 12, 0, 1))
    check("12:00:01 비서 12:00 일정 제외", not has(r_noon_after["advEvents"], TIMED_NOON_TITLE), "adv-events 에 남음")


# ------------------------------------------------------------------ 함수 수준 경계

def test_function_boundaries() -> None:
    r_0001 = run_at(kst(2026, 12, 16, 0, 1))
    # 날짜만 있는 일정: 그날 23:59:59.999 KST 가 끝.
    expect_end = kst(2026, 12, 16, 23, 59, 59, 999)
    check("advEventEnd(date-only) = 23:59:59.999 KST", r_0001["endDateOnly"] == expect_end, str(r_0001["endDateOnly"]))
    check("advEventEnd(timed) = 지정 시각", r_0001["endTimed"] == kst(2026, 12, 16, 7, 0, 0), str(r_0001["endTimed"]))
    check("parseStart(date-only) = 그날 00:00 KST", r_0001["parseDateOnly"] == kst(2026, 12, 16, 0, 0), str(r_0001["parseDateOnly"]))
    check("parseStart(timed) = 지정 시각", r_0001["parseTimed"] == kst(2026, 12, 16, 7, 0, 0), str(r_0001["parseTimed"]))

    expect_h_0001 = (expect_end - kst(2026, 12, 16, 0, 1)) / 3600000.0
    check("00:01 advHoursUntil(date-only)", abs(r_0001["hoursDateOnly"] - expect_h_0001) < 1e-9,
          f'{r_0001["hoursDateOnly"]} vs {expect_h_0001}')
    check("00:01 advHoursUntil(timed)", abs(r_0001["hoursTimed"] - (kst(2026, 12, 16, 7, 0) - kst(2026, 12, 16, 0, 1)) / 3600000.0) < 1e-9,
          str(r_0001["hoursTimed"]))

    r_1300 = run_at(kst(2026, 12, 16, 13, 0))
    check("13:00 advHoursUntil(date-only) > 0", r_1300["hoursDateOnly"] is not None and r_1300["hoursDateOnly"] > 0, str(r_1300["hoursDateOnly"]))
    r_2359 = run_at(kst(2026, 12, 16, 23, 59))
    check("23:59 advHoursUntil(date-only) > 0", r_2359["hoursDateOnly"] is not None and r_2359["hoursDateOnly"] > 0, str(r_2359["hoursDateOnly"]))
    r_next = run_at(kst(2026, 12, 17, 0, 0))
    check("익일 00:00 advHoursUntil(date-only) < 0", r_next["hoursDateOnly"] is not None and r_next["hoursDateOnly"] < 0, str(r_next["hoursDateOnly"]))
    # 시각 지정 일정은 07:00:01 에 음수.
    r_after = run_at(kst(2026, 12, 16, 7, 0, 1))
    check("07:00:01 advHoursUntil(timed) < 0", r_after["hoursTimed"] is not None and r_after["hoursTimed"] < 0, str(r_after["hoursTimed"]))


# ------------------------------------------------------------------ 7일 창(D-day 기준) 일치

def test_seven_day_window_date_only() -> None:
    # 2026-12-23 00:01 → 12-30 은 D-7. 일반 목록·비서 snapshot 모두 포함.
    r_d7 = run_at(kst(2026, 12, 23, 0, 1))
    check("D-7 날짜만 일정 일반 목록 포함", has(r_d7["eventsList"], DATE_ONLY_D7_TITLE), "일반 목록에 없음")
    check("D-7 날짜만 일정 비서 포함", event_in(r_d7["snapEvents"], "g-code2") is not None, str([e["id"] for e in r_d7["snapEvents"]]))
    # 2026-12-22 00:01 → 12-30 은 D-8. 일반 목록에는 있고(14일 창) 비서에는 없음.
    r_d8 = run_at(kst(2026, 12, 22, 0, 1))
    check("D-8 날짜만 일정 일반 목록 포함", has(r_d8["eventsList"], DATE_ONLY_D7_TITLE), "일반 목록에 없음")
    check("D-8 날짜만 일정 비서 제외", event_in(r_d8["snapEvents"], "g-code2") is None, "비서에 남음")
    # 2026-12-24 00:01 → D-6. 비서 포함.
    r_d6 = run_at(kst(2026, 12, 24, 0, 1))
    check("D-6 날짜만 일정 비서 포함", event_in(r_d6["snapEvents"], "g-code2") is not None, str([e["id"] for e in r_d6["snapEvents"]]))


def test_date_only_alignment_with_general_list() -> None:
    """같은 고정 시각에서 날짜만 있는 일정의 포함 여부가 일반 목록과 비서(7일 창 안)에서 어긋나지 않아야 합니다."""
    evs = None
    r0 = run_at(kst(2026, 12, 16, 0, 1))
    ctx = b19.new_page_ctx(kst(2026, 12, 16, 0, 1))
    ctx.eval(MY_JS)
    evs = json.loads(ctx.eval("JSON.stringify(window.__myAdvisorTest.EVENTS)"))
    date_only = [e for e in evs if "T" not in e["start"]]
    check("날짜만 있는 EVENTS 존재", len(date_only) >= 3, str(len(date_only)))
    for (y, mo, d, h, mi) in [
        (2026, 12, 16, 0, 1), (2026, 12, 16, 12, 0), (2026, 12, 16, 23, 59),
        (2026, 12, 17, 0, 0), (2026, 12, 29, 23, 59), (2026, 12, 30, 0, 1),
        (2026, 12, 31, 0, 0), (2027, 1, 14, 0, 1), (2027, 1, 15, 0, 1), (2027, 1, 16, 0, 0),
    ]:
        r = run_at(kst(y, mo, d, h, mi))
        for e in date_only:
            in_general = has(r["eventsList"], e["title"])
            in_snap = event_in(r["snapEvents"], e["id"]) is not None
            # t="code" 일정은 비서의 '7일 안 일정' DOM 목록에서 제외(코드 섹션)되므로 DOM 비교는 비코드 일정만.
            in_advisor = in_snap if e["t"] == "code" else has(r["advEvents"], e["title"])
            if e["t"] != "code":
                check(f"{y}-{mo:02d}-{d:02d} {h:02d}:{mi:02d} {e['id']} 비서 목록=snapshot", in_advisor == in_snap,
                      f"adv={in_advisor} snap={in_snap}")
            # 일반 목록(14일) 안에 있으면서 비서(7일) 창 안이면 비서에도 있어야 합니다.
            if in_general:
                r_dd = _dday_of(e["start"], kst(y, mo, d, h, mi))
                if 0 <= r_dd <= 7:
                    check(f"{y}-{mo:02d}-{d:02d} {h:02d}:{mi:02d} {e['id']} 일반=비서 일치(D-{r_dd})",
                          in_advisor, "일반 목록엔 있고 비서엔 없음")
            if in_advisor:
                check(f"{y}-{mo:02d}-{d:02d} {h:02d}:{mi:02d} {e['id']} 비서⊆일반", in_general, "비서엔 있고 일반 목록엔 없음")


def _dday_of(date_only: str, now_ms: int) -> int:
    y, mo, d = [int(x) for x in date_only.split("-")]
    t = datetime(y, mo, d, tzinfo=KST)
    now = datetime.fromtimestamp(now_ms / 1000.0, tz=KST)
    return (t.date() - now.date()).days


def main() -> int:
    tests = [
        test_date_only_kept_whole_day,
        test_date_only_excluded_next_day,
        test_other_date_only_event_on_its_day,
        test_timed_event_exact_time,
        test_function_boundaries,
        test_seven_day_window_date_only,
        test_date_only_alignment_with_general_list,
    ]
    for t in tests:
        t()
    print(f"[034-D] MY 비서 날짜만 있는 일정 당일 유지 — {'OK' if not problems else '오류 ' + str(len(problems)) + '건'}")
    for p in problems:
        print(f"[034-D] 실패: {p}", file=sys.stderr)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
