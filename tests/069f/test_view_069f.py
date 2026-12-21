#!/usr/bin/env python3
"""069-F calendar/feed/MY 보기 최적화 회귀 테스트 (로컬 정적 + node 로직 실행).

- calendar: 기간 보기(전체/7일/30일) 개수·저장·점프 자동 확장·날짜별 건수
- feed: 간단히 보기(첫 줄만 + '+N줄 더')·저장·필터 초기화와 분리
- MY: 남은 숙제만 보기·완료 게임 한 줄 접기·저장/동기화 키
- 공용: .of-seg 44px·11.5px 하한·focus-visible·reduced-motion
- 피클 큐(홈 개인화/검색·전 화면 공통 이동 바)와 중복 없음: of-dock/홈 미수정 마커 확인
"""
from __future__ import annotations
import pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAL = (ROOT / "site/extra/calendar/index.html").read_text(encoding="utf-8")
FEED = (ROOT / "site/extra/feed/index.html").read_text(encoding="utf-8")
MY = (ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/nexa-oneflow.css").read_text(encoding="utf-8")

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

# 공용 세그먼트
check("seg 44px", ".of-seg button {" in CSS and "min-height: 44px" in CSS.split(".of-seg button {")[1][:400])
check("seg focus-visible", ".of-seg button:focus-visible" in CSS)
check("seg reduced-motion", ".of-seg button { transition: none !important; }" in CSS)
check("seg font >=11.5", not re.search(r"\.of-seg[^{]*\{[^}]*font-size:\s*(?:[0-9]|10|11(?:\.[0-4])?)px", CSS))
check("dock untouched marker count", CSS.count(".of-dock") >= 5 and "069-F" not in CSS.split(".of-dock {")[1].split("}")[0])

# calendar
for m in ['id="cal-range"', 'data-cal-range="7"', 'data-cal-range="30"', "nexa:cal:range:v1",
          "function inCalRange", "window.setCalRange", "renderCalRange(allUpcoming)",
          "전체 기간 보기", "day-n", "기간 안에 목표 이후 일정이 없으면 전체 기간으로"]:
    check(f"cal {m}", m in CAL)
check("cal ics not range-filtered note", "목록 표시 범위만 좁힙니다" in CAL)
check("cal tab count = total", 'document.getElementById("tab-n-list").textContent = upN;' in CAL and "var upN = allUpcoming.length;" in CAL)

# feed
for m in ['id="feed-density"', 'data-feed-density="compact"', "nexa:feed:density:v1",
          "function setFeedDensity", "function restoreDensity", "fd-more-lines", "줄 더 · 자세히 보기에서 확인",
          ".fd-groups.is-compact .fd-changes li:nth-child(n+2)"]:
    check(f"feed {m}", m in FEED)
check("feed compact keeps source/read", ".fd-groups.is-compact .srcs" not in FEED and ".fd-groups.is-compact .fd-read-btn" not in FEED)
reset = FEED.split("function resetFilters")[1].split("function refreshInterest")[0]
check("feed resetFilters keeps density", "density" not in reset)

# MY
for m in ['id="task-view"', 'data-task-left="1"', "nexa:my:tasks:left:v1",
          "window.setTasksLeftOnly", "my-group-done", "✓ 모두 완료", "완료 \" + totals.done + \"개 숨김",
          "LS.tasksLeft,"]:
    check(f"my {m}", m in MY)
check("my left-only skips done only in display", "if (state.tasksLeftOnly && dIsDone) continue;" in MY
      and "if (state.tasksLeftOnly && wIsDone) continue;" in MY)

# node: inCalRange 로직 실제 실행 (진행 중 다일 일정 포함)
m = re.search(r"function inCalRange\(ev, range\) \{.*?\n  \}", CAL, re.S)
check("cal inCalRange extract", bool(m))
if m:
    js = """
function ddayOf(s){ return {today:0, d7:7, d8:8, d30:30, d31:31, past:-2}[s]; }
function eventLastDay(ev){ return ev.end || ev.start; }
""" + m.group(0) + """
const cases = [
  [{start:'d7'}, '7', true], [{start:'d8'}, '7', false],
  [{start:'d30'}, '30', true], [{start:'d31'}, '30', false],
  [{start:'past', end:'today'}, '7', true],
  [{start:'past', end:'past'}, '7', false],
  [{start:'d31'}, 'all', true], [{start:'d31'}, 'bogus', true],
];
let bad = cases.filter(([ev,r,want]) => inCalRange(ev,r) !== want);
if (bad.length) { console.error(JSON.stringify(bad)); process.exit(1); }
console.log('inCalRange 8/8');
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js); path = f.name
    r = subprocess.run(["node", path], capture_output=True, text=True)
    check("cal inCalRange node", r.returncode == 0)
    print(r.stdout.strip(), r.stderr.strip())

# 인라인 JS 문법 (ld+json·외부 src 제외)
for name, text in [("calendar", CAL), ("feed", FEED), ("my", MY)]:
    scripts = re.findall(r"<script>(.*?)</script>", text, re.S)
    ok = True
    for s in scripts:
        s = s.replace("{{BASE}}", "").replace("{{ORIGIN}}", "").replace("{{BUILD_ID}}", "x")
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(s); path = f.name
        r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
        if r.returncode != 0:
            ok = False; print(r.stderr[:500])
    check(f"{name} inline JS syntax ({len(scripts)} blocks)", ok and bool(scripts))

print(f"\n{ 'FAIL ' + str(len(fails)) if fails else 'ALL PASS' }")
sys.exit(1 if fails else 0)
