#!/usr/bin/env python3
"""061-C auto_refresh 경고 표면화 오프라인 테스트.

핵심 회귀: 경고·조치 필요 패치 감지가 있어도 워크플로가 볼 수 있는
NEEDS_REVIEW/FINGERPRINT/URGENT 신호가 실제로 켜지는가.
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


SAMPLE = """(function () {
  var VERIFIED_DATE = "2026-12-20";
  var ACTIVE = [
    {"g": "genshin", "label": "원신", "code": "WEEK1", "s": "official", "expireAt": "2026-12-27T00:59", "note": "n"},
    {"g": "silver", "label": "실버", "code": "SOON1", "s": "official", "expireAt": "2026-12-22T00:59", "note": "n"}
  ];
  var EXPIRED = [
    {"g": "silver", "label": "실버", "code": "DEADGUIDE", "s": "dead", "expireAt": "2026-12-19T00:59", "note": "n"},
    {"g": "silver", "label": "실버", "code": "OLDGUIDE", "s": "dead", "expireAt": "2026-11-01T00:59", "note": "n"}
  ];
})();
"""
now = datetime(2026, 12, 21, 11, 55, tzinfo=KST)
INDEX = {"data/guides/a.json": "SOON1 DEADGUIDE OLDGUIDE",
         "data/guides/b.json": "SOON1",
         "site/extra/silver-palace/index.html": "SOON1 DEADGUIDE"}

# 임박: 만료 순 정렬 + 48시간 이내 urgent + 남은 시간 표기(0일 아님)
up = ar.upcoming_expiry_detailed(SAMPLE, now, mention_index=INDEX)
check("upcoming sorted urgent first",
      [w["key"].split(":")[2] for w in up] == ["SOON1", "WEEK1"]
      and up[0]["level"] == "urgent" and up[1]["level"] == "warn")
check("remaining hours not 0 days",
      "13시간 4분 남음" in up[0]["message"]
      and "0일" not in up[0]["message"])
check("mention scope in message",
      "가이드 2곳·허브 1곳" in up[0]["message"])
check("legacy upcoming_expiry strings",
      ar.upcoming_expiry(SAMPLE, now)[0].startswith("실버"))

# 만료 후 가이드 잔재: 14일 창 안만, 허브 언급은 제외
eg = ar.expired_mention_warnings(SAMPLE, now, mention_index=INDEX)
check("expired guide mention warned",
      len(eg) == 1 and "DEADGUIDE" in eg[0]["message"]
      and "가이드 1곳" in eg[0]["message"])

# 점검일 표기 누락/미래도 경고 (조용한 통과 방지)
check("verified missing warned", any(
    w["key"] == "verified:missing" for w in
    ar.freshness_warnings_detailed(SAMPLE.replace(
        'var VERIFIED_DATE = "2026-12-20";', ""), {}, now)))
check("verified future warned", any(
    w["key"].startswith("verified:future") for w in
    ar.freshness_warnings_detailed(
        SAMPLE.replace("2026-12-20", "2026-12-25"), {}, now)))

# 캘린더 파일/checked 누락 경고
orig_cal = ar.CALENDAR
try:
    ar.CALENDAR = ROOT / "tests" / "061" / "no-such-calendar.html"
    check("calendar missing warned", any(
        w["key"] == "calendar:missing" for w in
        ar.freshness_warnings_detailed(SAMPLE, {}, now)))
    with tempfile.NamedTemporaryFile("w", suffix=".html",
                                     delete=False) as fh:
        fh.write("<html>일정만 있고 checked 없음</html>")
        ar.CALENDAR = Path(fh.name)
    check("calendar no-checked warned", any(
        w["key"] == "calendar:no-checked" for w in
        ar.freshness_warnings_detailed(SAMPLE, {}, now)))
finally:
    ar.CALENDAR = orig_cal

# 라벨 불일치 양방향: 제목(7.3) < 라벨(7.4)도 감지
labels = dict(ar.current_labels(), genshin="버전 7.4 기준")
check("title older than label detected", any(
    w["key"].startswith("label:genshin:7.3:7.4") for w in
    ar.freshness_warnings_detailed(SAMPLE, labels, now)))
check("real labels no mismatch", not any(
    w["category"] == "label" for w in
    ar.freshness_warnings_detailed(SAMPLE, ar.current_labels(), now)))

# 조치 필요 패치 감지 분리 (fixture: LoL 26.25·ARC 2.11 조치, STS2 아님)
notes, actionable = ar.patch_detections_detailed(
    ar.current_labels(), ROOT / "tests" / "048" / "fixtures")
check("actionable patch keys",
      [a["key"] for a in actionable]
      == ["patch:lol:26.25", "patch:arc-raiders:2.11.0"])
check("needs_review from actionable only",
      ar.needs_review([], actionable) and not ar.needs_review([], []))

# fingerprint: 같은 문제면 시각이 흘러도 동일, 항목이 바뀌면 달라짐
w1 = ar.collect_warnings(SAMPLE, {}, now)
w2 = ar.collect_warnings(SAMPLE, {}, now + timedelta(hours=5))
check("fingerprint stable over time",
      ar.fingerprint(w1) == ar.fingerprint(w2)
      and len(ar.fingerprint(w1)) == 12)
check("fingerprint changes with items",
      ar.fingerprint(w1) != ar.fingerprint(w1 + actionable)
      and ar.fingerprint([]) == "none")

# 실데이터: SILVERPALACE1214 긴급 + 가이드 8곳 (2026-12-21 11:55 기준)
real = ar.SHARED.read_text(encoding="utf-8")
real_warns = ar.collect_warnings(real, ar.current_labels(), now)
silver = [w for w in real_warns if "SILVERPALACE1214" in w["message"]]
check("real silver urgent with guide scope",
      len(silver) == 1 and silver[0]["level"] == "urgent"
      and "가이드 8곳" in silver[0]["message"])

# CLI: 신호 한 줄 + JSON + GITHUB_OUTPUT + --strict
with tempfile.TemporaryDirectory() as td:
    json_out = Path(td) / "result.json"
    gh_out = Path(td) / "gh-output.txt"
    env = dict(os.environ, GITHUB_OUTPUT=str(gh_out))
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "auto_refresh.py"),
         "--dry-run", "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
         "--now", "2026-12-21T11:55", "--json-out", str(json_out)],
        capture_output=True, text=True, env=env)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    gh = gh_out.read_text(encoding="utf-8")
    check("cli signals", r.returncode == 0
          and "NEEDS_REVIEW=1" in r.stdout and "URGENT=1" in r.stdout
          and "ACTIONABLE=2" in r.stdout
          and f"FINGERPRINT={data['fingerprint']}" in r.stdout)
    check("cli json payload", data["needs_review"] is True
          and data["urgent"] == 1 and len(data["actionable"]) == 2
          and any(w["level"] == "urgent" for w in data["warnings"]))
    check("cli github output", "NEEDS_REVIEW=1" in gh
          and f"FINGERPRINT={data['fingerprint']}" in gh
          and "URGENT=1" in gh)
    check("report fingerprint marker",
          f"fingerprint={data['fingerprint']}" in r.stdout
          and "[긴급]" in r.stdout and "[조치 필요]" in r.stdout)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
