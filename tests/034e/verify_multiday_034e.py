#!/usr/bin/env python3
"""업무 034-E 과제① 검증 — 여러 날 일정이 캘린더·피드·MY에서 기간 내내 표시되는지 확인.

    python3 tests/034e/verify_multiday_034e.py
    NEXA_ROOT=<수정 전 저장소 루트> python3 tests/034e/verify_multiday_034e.py   # 실패 재현

검증 시각은 고정(브라우저 Date 주입)이며 실제 페이지 인라인 스크립트를 QuickJS로 실행합니다.
  A. 캘린더(2026-12-19 20:47 KST)
     - 다일 일정 k-mc(12-18 11:00~12-21 10:59)·g-quest(12-16 13:00~12-31 00:59)가 오늘·중간일·종료일
       날짜 그룹과 월간 달력 칸, 선택한 날짜 목록에 모두 나타난다.
     - 진행 중 일정 D-day 는 종료일 기준("종료 D-2"), 종료 날짜가 날짜까지 보인다("~12월 21일 10:59").
     - k-gc(12-25 11:00~12-28 10:59)도 시작일~종료일 칸 모두에 표시.
     - 종료일 당일 오전에는 "오늘 종료", 종료 시각이 지나면 지난 일정으로 이동.
  B. 피드(2026-12-24 12:00 KST — 시작일 12-16에서 8일 지난 중간일)
     - g-quest 카드가 계속 "진행 중 · 종료 D-7"으로 보이고 종료일(~12-31 00:59)이 표시된다.
     - "이번 주" 탭(오늘 ±7일)에도 기간이 겹치므로 남아 있다.
     - 시작 전에는 "예정 · D-n", 종료 후에는 "종료" 상태로 바뀐다.
     - 피드 ID가 캘린더와 통일(g-quest 등)되어 있고 옛 genshin-quest 같은 분리 ID가 없다.
  C. MY(2026-12-19 20:47 KST)
     - #events-list·#adv-events·#strip-next 에 진행 중 다일 일정이 남고, 날짜 범위·종료 D-day 가 보인다.
     - 종료일 다음 날에는 목록에서 빠진다. k-gc 시작 후에는 진행 중으로 종료 D-day 표시.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harness as H  # noqa: E402


def cal_cell_html(ctx, key: str) -> str:
    return str(ctx.eval(r"""
      (function () {
        var html = String(document.getElementById("cal-grid").innerHTML || "");
        var re = new RegExp('<button[^>]*data-key="' + %s + '"[^>]*>([\\s\\S]*?)</button>');
        var m = re.exec(html);
        return m ? m[1] : "";
      })()
    """ % json.dumps(key)) or "")


def feed_card_html(ctx, item_id: str) -> str:
    html = H.html_of(ctx, "feed-groups")
    m = re.search(r'<article[^>]*data-id="%s"[^>]*>.*?</article>' % re.escape(item_id), html, re.S)
    return m.group(0) if m else ""


def main() -> int:
    R = H.Report("과제① 다일 일정 표시")
    src_cal = (H.ROOT / "site/extra/calendar/index.html").read_text(encoding="utf-8")
    src_feed = (H.ROOT / "site/extra/feed/index.html").read_text(encoding="utf-8")
    src_my = (H.ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")

    # ------------------------------------------------------------------ A. 캘린더
    now = H.kst_ms(2026, 12, 19, 20, 47)
    cal = H.load_calendar(now)
    upcoming = H.html_of(cal, "upcoming")
    picked_before = H.html_of(cal, "picked-list")
    grid = H.html_of(cal, "cal-grid")
    week_first = H.html_of(cal, "week-first")
    next_list = H.html_of(cal, "next-list")

    # 오늘(12-19) 날짜 그룹에 진행 중 두 일정
    g19 = re.search(r'<div class="day-group">\s*<div class="day-head"><h3>12월 19일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    g19 = g19.group(0) if g19 else ""
    R.ok("Monthly Challenge" in g19, "캘린더 12-19 그룹에 k-mc 표시", g19[:120])
    R.ok("Discord Quest" in g19, "캘린더 12-19 그룹에 g-quest 표시", g19[:120])
    # 중간일(12-20)·종료일(12-21) 그룹에도 표시
    g20 = re.search(r'<h3>12월 20일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    g21 = re.search(r'<h3>12월 21일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    R.ok(bool(g20) and "Monthly Challenge" in g20.group(0), "캘린더 12-20(중간일)에 k-mc 표시")
    R.ok(bool(g21) and "Monthly Challenge" in g21.group(0), "캘린더 12-21(종료일)에 k-mc 표시")
    g25 = re.search(r'<h3>12월 25일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    g28 = re.search(r'<h3>12월 28일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    g31 = re.search(r'<h3>12월 31일</h3>.*?</ul>\s*</div>', upcoming, re.S)
    R.ok(bool(g25) and "Global Challenge" in g25.group(0), "캘린더 12-25(k-gc 시작일)에 k-gc 표시")
    R.ok(bool(g28) and "Global Challenge" in g28.group(0), "캘린더 12-28(k-gc 종료일)에 k-gc 표시")
    R.ok(bool(g31) and "Discord Quest" in g31.group(0), "캘린더 12-31(g-quest 종료일)에 g-quest 표시")

    # D-day 와 종료일 표기
    R.ok("종료 D-2" in upcoming, "캘린더 진행 중 D-day '종료 D-2' 표기")
    R.ok("~12월 21일 10:59" in upcoming, "캘린더 k-mc 종료 날짜 표기")
    R.ok("~12월 31일 00:59" in upcoming, "캘린더 g-quest 종료 날짜 표기")
    R.ok("종료 D-12" in upcoming, "캘린더 g-quest 종료 D-12 표기")

    # 월간 달력 칸
    for key in ("2026-12-19", "2026-12-20", "2026-12-21"):
        cell = cal_cell_html(cal, key)
        R.ok("월간 챌린지 개최" in cell, f"월간 달력 {key} 칸에 k-mc 칩")
    for key in ("2026-12-19", "2026-12-31"):
        cell = cal_cell_html(cal, key)
        R.ok("7.3 Discord Quest" in cell, f"월간 달력 {key} 칸에 g-quest 칩")
    for key in ("2026-12-25", "2026-12-27", "2026-12-28"):
        cell = cal_cell_html(cal, key)
        R.ok("글로벌 챌린지 개최" in cell, f"월간 달력 {key} 칸에 k-gc 칩")

    # 날짜 선택 시 목록
    cal.eval('__calClickCell("2026-12-19");')
    picked19 = H.html_of(cal, "picked-list")
    R.ok("Monthly Challenge" in picked19 and "Discord Quest" in picked19, "달력에서 12-19를 누르면 진행 중 두 일정이 펼쳐짐", picked19[:120])
    R.ok("~12월 21일 10:59" in picked19, "선택한 날짜의 일정 카드에도 종료 날짜 표시")
    cal.eval('__calClickCell("2026-12-21");')
    picked21 = H.html_of(cal, "picked-list")
    R.ok("Monthly Challenge" in picked21, "달력에서 종료일 12-21을 눌러도 k-mc 표시")
    R.ok("종료 D-2" in picked21 or "오늘 종료" in picked21, "종료일 카드 D-day 표기", picked21[:200])

    # 이번 주 먼저 할 것 · 오른쪽 다음 일정
    R.ok("Monthly Challenge" in week_first, "이번 주 먼저 할 것에 진행 중 다일 일정 포함", week_first[:200])
    R.ok("12월 21일" in week_first or "12월 31일" in week_first, "이번 주 먼저 할 것에 종료 날짜 표기")
    R.ok("종료 D-2" in next_list, "오른쪽 다음 일정 D-day '종료 D-2'", next_list[:200])
    R.ok("~12월 21일 10:59" in next_list or "12월 18일~12월 21일 10:59" in next_list, "오른쪽 다음 일정에 기간 표시", next_list[:300])

    # 종료일 당일 오전(오늘 종료) / 종료 후(지난 일정)
    cal_end = H.load_calendar(H.kst_ms(2026, 12, 21, 10, 0))
    R.ok("오늘 종료" in H.html_of(cal_end, "upcoming"), "k-mc 종료일 10:00 에는 '오늘 종료'로 표시")
    cal_past = H.load_calendar(H.kst_ms(2026, 12, 21, 11, 0))
    R.ok("Monthly Challenge" not in H.html_of(cal_past, "upcoming"), "k-mc 종료 시각(10:59)이 지나면 다가오는 목록에서 제외")
    R.ok("Monthly Challenge" in H.html_of(cal_past, "past-list"), "k-mc 종료 시각이 지나면 지난 일정 목록으로 이동")

    # ------------------------------------------------------------------ B. 피드
    fnow = H.kst_ms(2026, 12, 24, 12, 0)
    feed = H.load_feed(fnow)
    card = feed_card_html(feed, "g-quest")
    R.ok(bool(card), "피드에 g-quest 카드 존재(통일 ID)", "g-quest 카드 없음")
    R.ok("진행 중" in card and "종료 D-7" in card, "피드 중간일(12-24) g-quest '진행 중 · 종료 D-7'", card[:300])
    R.ok("~12-31 00:59" in card, "피드 g-quest 카드에 종료일(~12-31 00:59) 표시", card[:300])
    R.ok(feed_card_html(feed, "genshin-quest") == "", "피드에 옛 분리 ID genshin-quest 없음")
    feed.eval('window.__NEXAFEED__.setTab("week");')
    week_html = H.html_of(feed, "feed-groups")
    R.ok('data-id="g-quest"' in week_html, "피드 이번 주 탭(시작 8일 뒤)에도 g-quest 기간이 겹쳐 표시")
    feed.eval('window.__NEXAFEED__.setTab("all");')
    R.ok("g-quest" in H.html_of(feed, "rail-next") or "Discord Quest" in H.html_of(feed, "rail-next"), "피드 다음 일정 레일에 진행 중 g-quest 표시", H.html_of(feed, "rail-next")[:200])
    R.ok("12-31" in H.html_of(feed, "rail-next"), "피드 다음 일정 레일에 종료일 표시", H.html_of(feed, "rail-next")[:300])

    # 시작 전 / 종료 후
    feed_before = H.load_feed(H.kst_ms(2026, 12, 15, 12, 0))
    card_b = feed_card_html(feed_before, "g-quest")
    R.ok("예정" in card_b and "D-1" in card_b, "피드 g-quest 시작 전 '예정 · D-1'", card_b[:240])
    feed_after = H.load_feed(H.kst_ms(2026, 12, 31, 1, 30))
    card_a = feed_card_html(feed_after, "g-quest")
    R.ok("종료 ·" in card_a and "진행 중" not in card_a, "피드 g-quest 종료 후 '종료' 상태", card_a[:240])

    # 피드 ID 통일 — 캘린더와 겹치는 일정은 같은 ID
    # 048-E: 일정 단일 소스는 nexa-shared-data.js 의 EVENTS — calendar·MY 모두 같은 목록을 읽습니다.
    shared_events_src = (H.ROOT / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8")
    ev_items = shared_events_src.split("var EVENTS = [")[1].split("\n  ];")[0]
    cal_ids = set(re.findall(r'"id": "([a-z0-9-]+)"', ev_items))
    feed_ids = re.findall(r'id: "([a-z0-9-]+)"', src_feed.split("var ITEMS = [")[1].split("];")[0])
    my_ids = set(re.findall(r'"id": "([a-z0-9-]+)"', ev_items))
    R.ok("NEXA_CODES.events" in src_cal and "NEXA_CODES.events" in src_my and "var EVENTS = [" not in src_cal and "var EVENTS = [" not in src_my,
         "048-E calendar·MY 가 같은 EVENTS 단일 소스를 읽고 인라인 사본이 없음")
    for unified in ("g-quest", "g-open", "g-code1", "p-code", "w-maint", "s-maint", "a-release", "t-patch"):
        R.ok(unified in feed_ids, f"피드 ID 통일: {unified}")
    for old in ("genshin-quest", "genshin-code", "genshin-73", "silver-code", "wuwa-40", "starrail-48", "ananta-release", "tft-192", "silver-10"):
        R.ok(old not in feed_ids, f"피드 옛 ID 제거: {old}")
    R.ok(my_ids.issubset(cal_ids), "MY 일정 ID 가 캘린더 ID 와 모두 일치", str(my_ids - cal_ids))

    # ------------------------------------------------------------------ C. MY
    my = H.load_my(now)
    ev_html = H.html_of(my, "events-list")
    adv_html = H.html_of(my, "adv-events")
    strip = H.html_of(my, "strip-next")
    R.ok("12.18 11:00 ~ 12.21 10:59" in ev_html, "MY 일정 목록에 k-mc 날짜 범위 표시", ev_html[:300])
    R.ok("12.16 13:00 ~ 12.31 00:59" in ev_html, "MY 일정 목록에 g-quest 날짜 범위 표시", ev_html[:300])
    R.ok("종료 D-2" in ev_html, "MY 일정 목록 k-mc '종료 D-2'", ev_html[:300])
    R.ok("종료 D-12" in ev_html, "MY 일정 목록 g-quest '종료 D-12'")
    R.ok("12.25 11:00 ~ 12.28 10:59" in ev_html, "MY 일정 목록 k-gc 날짜 범위 표시")
    R.ok("D-6" in ev_html, "MY 일정 목록 k-gc D-6")
    R.ok("Discord Quest" in adv_html and "12.16 13:00 ~ 12.31 00:59" in adv_html, "MY 게임 비서 일정에 g-quest 날짜 범위 표시", adv_html[:300])
    R.ok("Monthly Challenge" in adv_html and "종료까지" in adv_html, "MY 게임 비서 일정에 진행 중 k-mc 표시", adv_html[:300])
    R.ok("종료 D-2" in strip, "MY 상단 스트립에 k-mc 종료 D-2", strip[:200])

    my25 = H.load_my(H.kst_ms(2026, 12, 25, 12, 0))
    ev25 = H.html_of(my25, "events-list")
    R.ok("12.25 11:00 ~ 12.28 10:59" in ev25 and "종료 D-3" in ev25, "MY 12-25(k-gc 시작 후) 진행 중 '종료 D-3'", ev25[:300])
    R.ok("12.16 13:00 ~ 12.31 00:59" in ev25 and "종료 D-6" in ev25, "MY 12-25 g-quest '종료 D-6'")
    R.ok("12.18 11:00" not in ev25, "MY 종료된 k-mc 는 12-25 목록에서 제외")

    my31 = H.load_my(H.kst_ms(2026, 12, 31, 1, 30))
    R.ok("7.3 Discord Quest" not in H.html_of(my31, "events-list"), "MY g-quest 종료 후 목록에서 제외")
    my16 = H.load_my(H.kst_ms(2026, 12, 16, 14, 0))
    R.ok("12.16 13:00 ~ 12.31 00:59" in H.html_of(my16, "events-list"), "MY 시작 당일에도 범위 표시")
    R.ok("12.16 13:00 ~ 12.31 00:59" in H.html_of(my16, "adv-events"), "MY 비서 시작 당일에도 표시")

    return R.finish()


if __name__ == "__main__":
    sys.exit(main())
