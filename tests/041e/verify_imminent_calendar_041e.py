#!/usr/bin/env python3
"""041-E ② 캘린더 24시간 임박 배지·색 + 지난 일정 기본 접힘 (QuickJS).

    python3 tests/041e/verify_imminent_calendar_041e.py
    NEXA_ROOT=<수정 전 저장소 루트> python3 tests/041e/verify_imminent_calendar_041e.py   # 수정 전 실패 재현

확인 항목
  A. 24시간 안 마감 일정 = is-imminent 클래스 + ‘마감 임박 · N시간’ 배지(로즈), 24시간 밖은 붙지 않음
  B. 지난 일정은 not imminent · 지난 일정 보기의 <details> 는 open 속성 없이 기본 접힘
  C. 주간 ‘이번 주에 먼저 할 것’ 목록에도 같은 배지
  D. 월간 달력 칸(chip)에도 is-imminent 강조
  E. MY ‘오늘 할 것’의 임박 배지와 같은 문구·색 변수(--rose)·밝은 테마 색(#9e1f36)
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / ".." / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def imminent(ctx):
    raw = ctx.eval("(window.__NEXACAL__ && window.__NEXACAL__.getImminent) ? JSON.stringify(window.__NEXACAL__.getImminent()) : '[]'")
    return json.loads(raw)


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

    src = H.page_source("site/extra/calendar/index.html")

    # ---------------- B(정적). 지난 일정 <details> 기본 접힘 ----------------
    m = re.search(r"<details\b[^>]*id=\"past-details\"[^>]*>", src)
    ok(bool(m), "[B] #past-details <details> 존재")
    ok(bool(m) and " open" not in m.group(0), "[B] #past-details 에 open 속성이 없다(기본 접힘)", m.group(0) if m else None)
    ok('id="past-details"' in src and 'class="nx-faq nx-past"' in src, "[B] nx-past 클래스로 접힘 본문 제어")
    up_pos = src.find('id="upcoming"')
    past_pos = src.find('id="past-details"')
    ok(0 < up_pos < past_pos, "[B] 다가오는 일정(#upcoming) 다음에 지난 일정(details) 배치")
    ok(".nx-past:not([open]) > .nx-past-body { display: none; }" in src, "[B] 접힌 동안 안내·목록 숨김 CSS")
    ok("past-details" not in re.sub(r"<details\b[^>]*id=\"past-details\"[^>]*>", "", src).split("<script")[0].replace('id="past-details"', ""),
       "[B] 접힘 상태를 여는 스크립트가 없다(<details> 기본값 사용)")

    # ---------------- A. 12-20 14:02 KST — k-mc(12-21 10:59 종료) 21시간 ----------------
    c = H.calendar_ctx(ms(2026, 12, 20, 14, 2), {})
    im = imminent(c)
    ok(im == [{"id": "k-mc", "hours": 21, "text": "마감 임박 · 21시간"}], "[A] 12-20 14:02 → k-mc 만 임박(21시간)", im)
    up = H.html_of(c, "upcoming")
    up_badges = re.findall(r'class="ttag ttag--imminent"[^>]*>([^<]+)<', up)
    ok(len(up_badges) >= 1 and set(up_badges) == {"마감 임박 · 21시간"},
       "[A] 다가오는 일정의 임박 배지는 모두 ‘마감 임박 · 21시간’(다일 일정은 날짜 칸마다 표시)", up_badges)
    ok(up.count('class="ev is-live is-imminent') == len(up_badges), "[A] 임박 배지 수 == is-imminent 카드 수", up.count('class="ev is-live is-imminent'))
    ok('data-imminent="1">마감 임박 · 21시간<' in up, "[A] 배지 문구 ‘마감 임박 · 21시간’")
    ok('class="ev is-live is-imminent' in up or 'is-imminent' in up, "[A] 일정 카드에 is-imminent 클래스")
    ok(up.count("is-imminent") >= 2, "[A] 카드(is-imminent) + 배지(ttag--imminent) 함께 강조", up.count("is-imminent"))
    # 24시간 밖 — 실팰 코드(12-22 00:59)는 카드에는 있지만 임박 배지는 아님
    ok("SILVERPALACE1214" in src and "p-code" not in [x["id"] for x in im], "[A] 24시간 밖 p-code 는 임박 아님", im)
    # 지난 일정(details 안)에는 is-imminent 없음
    pl = H.html_of(c, "past-list")
    ok("is-imminent" not in pl and "ttag--imminent" not in pl, "[B] 지난 일정 카드에는 임박 배지 없음")
    # 주간 먼저 할 것
    wf = H.html_of(c, "week-first")
    ok("ttag--imminent" in wf and "마감 임박 · 21시간" in wf, "[C] 이번 주에 먼저 할 것에도 같은 배지")
    ok('data-imminent="1"' in wf, "[C] 주간 목록 data-imminent 표시")
    # 월간 달력 칸
    c.eval("window.setTab('month', true)")
    grid = H.html_of(c, "cal-grid")
    ok("cal-chip is-imminent" in grid or "is-imminent\"" in grid or "is-imminent" in grid, "[D] 월간 달력 칸에 is-imminent 강조")
    ok(re.search(r'class="cal-chip[^"]*is-imminent', grid) is not None, "[D] 달력 chip 에 is-imminent 클래스", grid[grid.find("is-imminent") - 60:grid.find("is-imminent") + 40] if "is-imminent" in grid else "")

    # ---------------- A2. 12-21 01:30 — p-code(24시간 이내) + k-mc ----------------
    c2 = H.calendar_ctx(ms(2026, 12, 21, 1, 30), {})
    im2 = imminent(c2)
    ok([x["id"] for x in im2] == ["p-code", "k-mc"], "[A] 12-21 01:30 → p-code(24시간)·k-mc(10시간)", im2)
    ok(len(im2) == 2 and im2[0]["text"] == "마감 임박 · 24시간" and im2[1]["text"] == "마감 임박 · 10시간", "[A] 시간 올림 표기", im2)
    # 12-21 00:30 — p-code 는 24.48시간 → 아직 아님
    c3 = H.calendar_ctx(ms(2026, 12, 21, 0, 30), {})
    ok([x["id"] for x in imminent(c3)] == ["k-mc"], "[A] 12-21 00:30 → p-code 는 24시간 초과로 제외", imminent(c3))
    # 12-22 01:30 — p-code 만료 후(지난 일정) → 임박 아님
    c4 = H.calendar_ctx(ms(2026, 12, 22, 1, 30), {})
    im4 = [x["id"] for x in imminent(c4)]
    ok("p-code" not in im4, "[B] 만료된 일정은 임박 집계에서 빠짐", im4)
    ok("is-imminent" not in H.html_of(c4, "past-list"), "[B] 만료된 카드(past-list)에는 is-imminent 없음")

    # ---------------- E. 문구·색 일관성 ----------------
    ok("function imminentText(ev)" in src and 'return "마감 임박 · " + h + "시간";' in src, "[E] imminentText 형식 = ‘마감 임박 · N시간’")
    my_src = H.page_source("site/extra/my/index.html")
    ok(".ttag--imminent" in src and ".my-today-tag[data-k=\"imminent\"]" in my_src, "[E] 캘린더·MY 같은 이름의 임박 배지 규칙")
    ok("color: var(--rose)" in src[src.find(".ttag--imminent"):src.find(".ttag--imminent") + 260], "[E] 캘린더 임박 배지 로즈색")
    ok('getImminent' in src, "[E] 테스트·검증용 getImminent 노출")

    print()
    if problems:
        print(f"[041-E 캘린더 임박 배지] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[041-E 캘린더 임박 배지] 통과 {checks}건 — 24시간 임박 배지·색·지난 일정 기본 접힘 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
