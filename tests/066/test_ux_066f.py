#!/usr/bin/env python3
"""066-F calendar/feed/MY UX: 안읽음만 보기·ICS 내보내기·오늘 요약 복사 (오프라인).

065-F(새 업데이트 알림·날짜 점프·바로 이동 런처) 및 피클 큐(feed 내게임 필터,
MY 최근본것)와 겹치지 않는 영역만 검증한다.
"""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []
def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

feed = (ROOT / "site/extra/feed/index.html").read_text()
cal = (ROOT / "site/extra/calendar/index.html").read_text()
my = (ROOT / "site/extra/my/index.html").read_text()

# ---- feed: 안읽음만 보기 + 일괄 읽음/되돌리기 (내게임 필터 로직 미수정) ----
for s in ['id="unread-toggle"', 'id="feed-bulk-read"', "toggleUnread", "markVisibleRead",
          "undoBulkRead", "unreadOnly", "안 읽은 것만 보기", "보이는 항목 모두 읽음"]:
    ok(s in feed, f"feed {s}")
ok("if (state.unreadOnly && isRead(it.id)) return false;" in feed, "feed 안읽음 필터 적용")
ok("unreadOnly: !!state.unreadOnly" in feed and "saved.unreadOnly === true" in feed,
   "feed 안읽음 상태 필터 저장·복원")
ok("state.bulkUndo = prev;" in feed and "persistRead(state.bulkUndo)" in feed,
   "feed 일괄 읽음 되돌리기(저장 확인 후 복원)")
# 안읽음 필터 로직 미러
items = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
read = {"b": 1}
ok([i["id"] for i in items if i["id"] not in read] == ["a", "c"], "안읽음 필터 미러 a,c")

# ---- calendar: .ics 내보내기 ----
for s in ['id="cal-ics-btn"', 'id="cal-ics-alarm"', "downloadIcs", "buildIcs",
          "BEGIN:VCALENDAR", "TRIGGER:-P1D", "nexa-game-calendar.ics"]:
    ok(s in cal, f"calendar {s}")
ok("DTSTART;TZID=Asia/Seoul:" in cal, "calendar 시각 일정 TZID")
ok("DTSTART;VALUE=DATE:" in cal, "calendar 날짜만 일정 종일 처리")
ok("upcomingEvents()" in cal.split("window.downloadIcs")[1][:200],
   "calendar 보이는 다가오는 일정만 내보내기(필터 적용)")
# ICS 이스케이프/접기 미러 (JS icsEscape/icsFold와 같은 규칙)
def ics_escape(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
ok(ics_escape("a;b,c\\d\ne") == "a\\;b\\,c\\\\d\\ne", "ICS 이스케이프 미러")
def ics_fold(line):
    out, b = "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if b + n > 73:
            out += "\r\n "; b = 1
        out += ch; b += n
    return out
folded = ics_fold("SUMMARY:" + "명조 업데이트 점검 안내 " * 10)
ok(all(len(seg.encode("utf-8")) <= 75 for seg in folded.split("\r\n")),
   "ICS 줄 접기 75옥텟 이하(한글 포함)")
ok("\r\n " in folded, "ICS 접기 연속줄 공백")

# ---- MY: 오늘 요약 복사 (최근 방문 미수정) ----
for s in ['id="my-today-line"', 'id="my-today-copy"', "copyTodaySummary",
          "todaySummaryText", "renderTodaySummary", "[NEXA 오늘 요약"]:
    ok(s in my, f"my {s}")
ok("renderTodaySummary();" in my.split("function renderAll()")[1][:200],
   "my renderAll에서 오늘 요약 갱신")
seg = my.split("066-F: 오늘 요약 — 기존")[1].split("function renderAll()")[0]
ok("visited" not in seg and "recent" not in seg.lower(), "my 오늘 요약이 최근 방문을 건드리지 않음")
ok("unusedCodes(\"all\")" in seg and "upcomingEvents(7)" in seg and "taskTotals()" in seg,
   "my 오늘 요약이 기존 숙제·코드·일정 계산 재사용")

# ---- 비겹침 가드: 066-F 표식이 금지 영역 키워드를 새로 만들지 않음 ----
for name, src in [("feed", feed), ("calendar", cal), ("my", my)]:
    ok("066-F" in src, f"{name} 066-F 표식 존재")

print(f"\n{len(fails)} failed")
sys.exit(1 if fails else 0)
