#!/usr/bin/env python3
"""085-B /calendar/ 필터벽·알약 대수술 — 정적 검증 (빌드 후 실행).

- site/extra/calendar/index.html 단독 수정 확인(필터 1줄 가로 스크롤 · 도구바 .cal-tools ·
  이벤트 카드 상단 배지 2개(게임·구분) + 상태 텍스트 + 메타(확인·출처) · 12px 하한 · 빈 내 게임 접기)
- 078 nextActionMs · 079 구글 캘린더 링크 · 082 #of-dock · data-*/id 보존 확인
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


cal_src = (SITE / "extra/calendar/index.html").read_text(encoding="utf-8")
cal = (DIST / "calendar/index.html").read_text(encoding="utf-8")

# ------------------------------------------------------------------ 1. 도구바·필터벽
check("source: 도구바 .cal-tools 가 기간·바로가기·내보내기를 감쌈",
      'class="cal-tools"' in cal_src and 'id="cal-range"' in cal_src
      and 'class="cal-jump"' in cal_src and 'class="cal-export"' in cal_src)
check("source: 모바일 필터 1줄 가로 스크롤(nowrap + overflow-x auto)",
      "#filter-list.cal-filter" in cal_src
      and "flex-wrap: nowrap; overflow-x: auto;" in cal_src)
check("source: 12px 미만 메타 금지 하한 규칙", "12px 미만 메타 금지" in cal_src and "font-size: 12px; }" in cal_src)
check("source: 빈 내 게임 카드 접기 (:has(.of-empty))",
      'html[data-nxs-game="calendar"] #of-top .of-mygames:has(.of-empty) { display: none; }' in cal_src)

# ------------------------------------------------------------------ 2. 이벤트 카드 위계
row = cal_src[cal_src.index("function eventRow(ev, past) {"):cal_src.index("/* 다일 일정은 기간의 모든 날짜에 배치합니다")]
check("eventRow: 상단 배지 게임(gtag)·구분(ttag)", 'class="gtag" data-g="' in row and 'class="ttag" data-t="' in row)
check("eventRow: 진행 중은 배지(ttag--live) 대신 ev-live 텍스트", "ttag--live" not in row and "ev-live" in row)
check("eventRow: 확인 배지는 .fresh 메타 요소(상단 배지 아님) · data-state/data-checked 유지",
      'class="fresh" data-state="' in row and 'data-checked="' in row)
check("eventRow: 확인·출처는 ev-info 메타 줄로 이동", "ev-info" in row and "ev-src" in row)
check("eventRow: 카운트다운은 ev-state 텍스트(미니버튼 알약 아님)", "ev-state" in row and "eventCountdownText(ev)" in row)
check("eventRow: 이전 카운트다운 미니버튼 chip 제거", 'class=\\"mini-btn\\" aria-hidden' not in row and "var chip" not in row)
check("css: .ev .fresh 는 테두리·배경 없는 메타 텍스트",
      ".ev .fresh {" in cal_src and "border: 0; background: none; padding: 0; border-radius: 0;" in cal_src)

# ------------------------------------------------------------------ 3. 보존 (078/079/082)
check("078: nextActionMs 마감 우선 정렬 유지",
      "function nextActionMs" in cal_src and "nextActionMs(a) - nextActionMs(b)" in cal_src)
check("078: eventCountdownText 유형 명사 유지", "function eventCountdownText" in cal_src and '"만료"' in cal_src)
check("079: 카드 캘린더 추가 + (class/aria/data-gcal) 유지",
      '(past ? \'\' : \'<a class="mini-btn ev-gcal" data-gcal="1"' in cal_src
      and ">캘린더 추가 +</a>" in cal_src)
check("079: 다음 일정 레일 캘린더 + 유지",
      'class="next-gcal" data-gcal="1"' in cal_src and ">캘린더 +</a>" in cal_src)
check("082: #of-dock 유지", 'id="of-dock"' in cal_src and "OF.dockHtml" in cal_src)
check("보존: 기존 id/data-* 유지",
      all(s in cal_src for s in ('id="of-top"', 'id="of-fav-row"', 'id="of-scope"', 'id="of-coupons"',
                                 'id="of-patches"', 'id="filter-list"', 'id="upcoming"', 'id="cal-ics-btn"',
                                 'id="cal-ics-alarm"', 'data-cal-range="7"', 'data-cal-range="30"',
                                 'id="panel-list"', 'id="panel-month"', 'id="panel-info"')))
check("dist: 빌드 산출물에도 같은 마크업 반영",
      'class="cal-tools"' in cal and 'class="ev-info"' in cal and "12px 미만 메타 금지" in cal
      and "ev-state" in cal)

# 271-A: 스크립트형 테스트를 pytest 가 수집해도 INTERNALERROR(SystemExit) 없이 실행되도록
#   결과 출력·종료 코드는 __main__ 에서만 내고, pytest 진입점은 서브프로세스로 본 스크립트를 돌린다(064f·265-A 방식).
if __name__ == "__main__":
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(0 if failed == 0 else 1)


def test_calendar_085b_static() -> None:
    import subprocess
    import sys
    res = subprocess.run([sys.executable, str(Path(__file__).resolve())], capture_output=True, text=True)
    assert res.returncode == 0, (res.stdout[-2000:] + res.stderr[-500:])
    assert "failed" in res.stdout and " 0 failed" in res.stdout, res.stdout[-500:]
