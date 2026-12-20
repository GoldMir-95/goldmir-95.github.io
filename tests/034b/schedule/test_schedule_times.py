"""034-B 일정 시각 회귀 테스트.

고정 날짜 주입으로 ANANTA D-day 경계와 원신 Discord Quest 시각 변환을 검증한다.
실행: python3 tests/034b/schedule/test_schedule_times.py
환경변수 SCHEDULE_ROOT 로 검사할 저장소 루트를 바꿀 수 있다(수정 전/후 비교용).
"""
import ast
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get("SCHEDULE_ROOT") or Path(__file__).resolve().parents[3])
FAIL = []

def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAIL.append(name)

def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")

# --- (a) 원신 Discord Quest: 공식 2026-12-16 12:00 ~ 12-30 23:59 (UTC+8) ---
utc8 = timezone(timedelta(hours=8)); kst = timezone(timedelta(hours=9))
start_kst = datetime(2026, 12, 16, 12, 0, tzinfo=utc8).astimezone(kst)
end_kst = datetime(2026, 12, 30, 23, 59, tzinfo=utc8).astimezone(kst)
check("공식 시작 UTC+8→KST 변환", start_kst.strftime("%Y-%m-%dT%H:%M") == "2026-12-16T13:00", str(start_kst))
check("공식 종료 UTC+8→KST 변환", end_kst.strftime("%Y-%m-%dT%H:%M") == "2026-12-31T00:59", str(end_kst))

# 048-E: 일정 단일 소스(nexa-shared-data.js)의 EVENTS 를 calendar 와 MY 가 함께 읽습니다.
shared = read("site/static/js/nexa-shared-data.js")
cal = read("site/extra/calendar/index.html") + "\n" + shared
m = re.search(r'"id": "g-quest".*?"start": "([^"]+)", "end": "([^"]+)"', shared, re.S)
check("캘린더 g-quest 시작", bool(m) and m.group(1) == "2026-12-16T13:00", m.group(1) if m else "없음")
check("캘린더 g-quest 종료", bool(m) and m.group(2) == "2026-12-31T00:59", m.group(2) if m else "없음")
check("캘린더 잘못된 변환 문구 없음", "한국 시간 12-17 01:00" not in cal)
check("캘린더 보상 기한 KST 표기", "2027-01-27 00:59" in cal)

my = read("site/extra/my/index.html") + "\n" + shared
m = re.search(r'"id": "g-quest".*?"start": "([^"]+)"', shared, re.S)
check("MY g-quest 시작", bool(m) and m.group(1) == "2026-12-16T13:00", m.group(1) if m else "없음")

feed = read("site/extra/feed/index.html")
m = re.search(r'id: "g-quest".*?date: "([^"]+)"', feed, re.S)
check("피드 g-quest 날짜", bool(m) and m.group(1) == "2026-12-16T13:00", m.group(1) if m else "없음")
check("피드 잘못된 변환 문구 없음", "한국 시간으로는 12-17 01:00" not in feed)
check("피드 보상 기한 KST 표기", "2027-01-27 00:59" in feed)

# --- (b) ANANTA D-day: 한국 날짜 기준, 2026-12-18 → D-28 ---
meta = json.loads(read("data/games/ananta/game_meta.json"))
check("ANANTA release_date KST 자정", meta.get("release_date") == "2027-01-15T00:00:00+09:00", str(meta.get("release_date")))
for rel in ["data/games/ananta/game_meta.json", "data/games/ananta/home.json", "data/games/ananta/i18n.json"]:
    check(f"{rel} 00:00 UTC 기준 문구 없음", "00:00 UTC" not in read(rel))

# build.py 의 실제 _release_state 소스를 꺼내 고정 시각을 주입해 실행한다.
src = read("scripts/build.py")
tree = ast.parse(src)
fn = None
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == "_release_state":
        fn = node; break
check("build.py _release_state 존재", fn is not None)
if fn is not None:
    fn.decorator_list = []
    fn.returns = None
    for a in fn.args.args: a.annotation = None
    code = compile(ast.Module(body=[fn], type_ignores=[]), "build.py:_release_state", "exec")
    class FakeGame:
        def release_iso(self): return meta.get("release_date") or ""
    def run_at(now_utc):
        class FakeDT(datetime):
            @classmethod
            def now(cls, tz=None): return now_utc.astimezone(tz) if tz else now_utc
        ns = {"datetime": FakeDT, "timedelta": timedelta, "timezone": timezone}
        exec(code, ns)
        return ns["_release_state"](None, FakeGame())
    cases = [
        ("2026-12-18 15:00 KST → D-28", datetime(2026,12,18,6,0,tzinfo=timezone.utc), (False, 28)),
        ("2026-12-18 00:30 KST → D-28", datetime(2026,12,17,15,30,tzinfo=timezone.utc), (False, 28)),
        ("2026-12-19 00:00 KST → D-27", datetime(2026,12,18,15,0,tzinfo=timezone.utc), (False, 27)),
        ("2027-01-14 23:59 KST → D-1", datetime(2027,1,14,14,59,tzinfo=timezone.utc), (False, 1)),
        ("2027-01-15 00:00 KST → 출시일", datetime(2027,1,14,15,0,tzinfo=timezone.utc), (True, 0)),
        ("2027-01-16 12:00 KST → D+1", datetime(2027,1,16,3,0,tzinfo=timezone.utc), (True, 1)),
    ]
    for name, now, want in cases:
        got = run_at(now)
        check(name, got == want, f"got={got} want={want}")

print(f"\n{len(FAIL)} failed" if FAIL else "\nall passed")
sys.exit(1 if FAIL else 0)
