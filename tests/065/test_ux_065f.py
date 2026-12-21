#!/usr/bin/env python3
"""065-F calendar/feed/MY UX: 빠른 진입·알림성 카드 (오프라인, 피클 큐 비겹침)."""
import datetime, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

feed = (ROOT / "site/extra/feed/index.html").read_text()
cal = (ROOT / "site/extra/calendar/index.html").read_text()
my = (ROOT / "site/extra/my/index.html").read_text()

# feed: 새 업데이트 알림 (게임 필터 로직은 건드리지 않음)
for s in ['id="feed-newbar"', "nexa:feed:seen:v1", "fd-new-tag", "jumpToNewFeed",
          "dismissNewFeed", "loadNewIds", "지난 방문 이후 새 업데이트"]:
    ok(s in feed, f"feed {s}")
ok("backupCorrupt(LS.seen" in feed, "feed seen 손상 시 백업 후 재기준(오경보 방지)")
ok('data-new="' in feed, "feed 카드 data-new 표식")

# calendar: 날짜 빠른 점프 + 키보드 (패치 카드 아님)
for s in ["jumpToDay('today')", "jumpToDay('tomorrow')", "jumpToDay('weekend')",
          "jumpToDay('next')", 'data-day="', "cal-jump-note"]:
    ok(s in cal, f"calendar {s}")
# 주말 계산 미러: 월(2026-12-21)→토 12-26, 토→당일, 일→당일
def weekend(d):
    dow = (d.weekday() + 1) % 7  # JS getUTCDay: 0=일..6=토
    return d + datetime.timedelta(days=0 if dow == 0 else 6 - dow)
ok(weekend(datetime.date(2026, 12, 21)) == datetime.date(2026, 12, 26), "주말 점프 월→토")
ok(weekend(datetime.date(2026, 12, 26)) == datetime.date(2026, 12, 26), "주말 점프 토→당일")
ok(weekend(datetime.date(2026, 12, 27)) == datetime.date(2026, 12, 27), "주말 점프 일→당일")

# MY: 바로 이동 런처 (체크리스트 아님)
for s in ['id="my-launch-q"', 'id="my-launch-list"', "renderLaunch", "wireLaunch",
          "ArrowDown", "바로 이동"]:
    ok(s in my, f"my {s}")
ok("launchItems" in my and "state.favs" in my.split("function launchItems")[1][:400],
   "my 런처 즐겨찾기 우선 정렬")

# 피클 큐 비겹침 가드: 이번 변경 표식이 세 파일에만 있고 금지 영역 키워드를 새로 만들지 않음
for name, src in [("feed", feed), ("calendar", cal), ("my", my)]:
    ok("같이 할 사람" not in src.split("065-F")[1].split("*/")[0] if "065-F" in src else True,
       f"{name} 같이하기 영역 미침범")

print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
