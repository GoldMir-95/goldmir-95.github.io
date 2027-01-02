#!/usr/bin/env python3
"""265-A: TFT SSOT 스냅샷 자동 갱신 파이프라인 + 캘린더 SSOT(/feed/·/my/) 가드.

    python3 -m pytest tests/265a -q
    python3 tests/265a/test_265a_ssot_refresh_and_calendar.py

검증 범위
  1) scripts/refresh_tft_ssot_fill.py --check rc 0 (meta-light < 50,000B · team_code 11/11 · fill_counts 무회귀)
  2) --offline (캐시 없음) 멱등 — 바이트 동일
  3) 실패 보존 가드 — meta-light 50KB 가드 실패·스냅샷 손상 시 rc 1 & 파일 무변경, atomic_write_many 롤백
  4) 자동 매칭 규칙 — 겹침 ≥ 7 · 캐리 일치만 채택
  5) 캘린더 SSOT 드리프트 0 — calendar EVENTS ↔ data/generated/calendar-events.json ↔ /my/ EVENTS ↔ /feed/ 레일·noscript·checked
  6) 빌드 주입 날짜 경과 동작(2027-01-05 → 3건 · 2027-01-08 → 1건)
  7) nexa-shared-data.js sha256 f42837a6… 불변
  8) 레거시 테스트 079·140d rc 0 · check_build 오류 0(기준선 sts2 신선도 경고만 허용)
  9) node 있으면 MY EVENTS 블록 JS 파싱 검증(node 없으면 skip)
 10) 문서 docs/265a-jan-week1-watch.md · docs/265a-ssot-refresh-and-calendar-unify.md 커버리지
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FILL_PATH = ROOT / "data" / "tft" / "sources" / "tftanalytics_fill_TFTSet19.json"
GRADES_PATH = ROOT / "data" / "tft" / "sources" / "cdragon_tft_augment_grades_ko_kr.json"
META_PATH = ROOT / "data" / "tft" / "meta.json"
EVENTS_JSON = ROOT / "data" / "generated" / "calendar-events.json"
CAL_PATH = ROOT / "site" / "extra" / "calendar" / "index.html"
MY_PATH = ROOT / "site" / "extra" / "my" / "index.html"
FEED_PATH = ROOT / "site" / "extra" / "feed" / "index.html"
SHARED_PATH = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
WATCH_DOC = ROOT / "docs" / "265a-jan-week1-watch.md"
REPORT_DOC = ROOT / "docs" / "265a-ssot-refresh-and-calendar-unify.md"
REFRESH_SCRIPT = ROOT / "scripts" / "refresh_tft_ssot_fill.py"
SSOT_SCRIPT = ROOT / "scripts" / "sync_calendar_ssot.py"
NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
MAX_LIGHT_BYTES = 50_000


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(args: list[str], timeout: int = 300, env: dict | None = None) -> subprocess.CompletedProcess:
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout, env=full_env)


# --------------------------------------------------------------------------- #
# 1) refresh --check
# --------------------------------------------------------------------------- #
def test_refresh_check_passes_with_guards():
    res = _run([sys.executable, "scripts/refresh_tft_ssot_fill.py", "--check", "--json"])
    assert res.returncode == 0, res.stderr + res.stdout
    data = json.loads(res.stdout)
    assert data["ok"] is True and data["problems"] == []
    assert data["mode"] == "check"
    assert data["meta_light_bytes"] is not None and data["meta_light_bytes"] < MAX_LIGHT_BYTES
    counts = data["fill_counts"]
    assert counts["difficulty"] == 10 and counts["when_to_play"] == 8
    assert counts["early_board_units"] == 9 and counts["mid_board"] == 9
    assert counts["recommended_augment_grades"] == 73
    assert counts["playstyle"] == 11 and counts["leveling_steps"] == 11 and counts["positioning_tip"] == 11
    # team_code 11/11 verified (meta.json 직접 확인)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    verified = [d["id"] for d in meta["decks"]
                if d.get("team_code_status") == "verified" and re.fullmatch(r"02[0-9a-f]{30}TFTSet19", d.get("team_code") or "")]
    assert len(verified) == 11 == len(meta["decks"])
    # 스냅샷 ↔ meta 추적 필드
    fill = json.loads(FILL_PATH.read_text(encoding="utf-8"))
    grades = json.loads(GRADES_PATH.read_text(encoding="utf-8"))
    block = meta["tftacademy_ssot"]
    assert block["external_fill"]["fetched_at"] == fill["fetched_at"]
    assert block["augment_grades"]["source_file_sha256"] == grades["source_file_sha256"]
    assert block["augment_grades"]["counts"]["ambiguous_names"] == 0
    assert block["external_fill"]["unmatched"]["qiyana"]["candidates"]
    assert fill["decks"]["morde"]["source"] == "tftacademy" and fill["decks"]["morde"]["comp_slug"] == "set-19-pentakayle"
    assert len(fill["decks"]) == 10  # TFT Analytics 9덱 + TFTAcademy 난이도 1덱(morde)
    assert sum(1 for v in fill["decks"].values() if v["source"] == "tftanalytics") == 9
    assert "qiyana" not in fill["decks"] and "qiyana" in fill["unmatched"]


# --------------------------------------------------------------------------- #
# 2) --offline 멱등
# --------------------------------------------------------------------------- #
def test_refresh_offline_without_cache_is_idempotent():
    before = {p: p.read_bytes() for p in (FILL_PATH, GRADES_PATH, META_PATH)}
    res = _run([sys.executable, "scripts/refresh_tft_ssot_fill.py", "--offline", "--json"])
    assert res.returncode == 0, res.stderr + res.stdout
    data = json.loads(res.stdout)
    assert data["ok"] is True and data["mode"] == "offline"
    assert data["changed_files"] == []
    for p, b in before.items():
        assert p.read_bytes() == b, p


# --------------------------------------------------------------------------- #
# 3) 실패 보존 가드 · atomic_write_many 롤백
# --------------------------------------------------------------------------- #
def test_meta_light_guard_failure_preserves_files():
    mod = _load(REFRESH_SCRIPT, "refresh_265a_light_guard")
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        fill, grades, meta = tdp / "fill.json", tdp / "grades.json", tdp / "meta.json"
        shutil.copy2(FILL_PATH, fill)
        shutil.copy2(GRADES_PATH, grades)
        shutil.copy2(META_PATH, meta)
        before = {p: p.read_bytes() for p in (fill, grades, meta)}
        saved = (mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH, mod.MAX_META_LIGHT_BYTES)
        try:
            mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH = fill, grades, meta
            mod.MAX_META_LIGHT_BYTES = 10  # 가드를 강제로 실패시킨다
            args = mod.build_parser().parse_args(["--offline"])
            rc = mod.run_refresh(args, log=lambda *a: None, as_json=True)
        finally:
            mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH, mod.MAX_META_LIGHT_BYTES = saved
        assert rc == 1
        for p, b in before.items():
            assert p.read_bytes() == b, f"가드 실패인데 바뀐 파일: {p.name}"


def test_corrupt_snapshot_failure_preserves_files():
    mod = _load(REFRESH_SCRIPT, "refresh_265a_corrupt")
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        fill, grades, meta = tdp / "fill.json", tdp / "grades.json", tdp / "meta.json"
        shutil.copy2(FILL_PATH, fill)
        shutil.copy2(GRADES_PATH, grades)
        shutil.copy2(META_PATH, meta)
        bad = json.loads(fill.read_text(encoding="utf-8"))
        bad["decks"]["ashe"]["api_sha256"] = "not-a-sha"  # 스냅샷 손상
        fill.write_text(json.dumps(bad, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in (fill, grades, meta)}
        saved = (mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH)
        try:
            mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH = fill, grades, meta
            args = mod.build_parser().parse_args(["--offline"])
            rc = mod.run_refresh(args, log=lambda *a: None, as_json=True)
        finally:
            mod.FILL_PATH, mod.GRADES_PATH, mod.META_PATH = saved
        assert rc == 1
        for p, b in before.items():
            assert p.read_bytes() == b, f"손상 실패인데 바뀐 파일: {p.name}"


def test_atomic_write_many_rolls_back_on_midway_failure():
    mod = _load(REFRESH_SCRIPT, "refresh_265a_atomic")
    with tempfile.TemporaryDirectory() as td:
        a, b = Path(td) / "a.txt", Path(td) / "b.txt"
        a.write_bytes(b"AAA")
        b.write_bytes(b"BBB")
        real_replace = os.replace
        calls = []

        def flaky(src, dst):
            calls.append(str(dst))
            if len(calls) == 2:
                raise OSError("disk full (테스트 주입)")
            return real_replace(src, dst)

        mod.os.replace = flaky
        try:
            try:
                mod.atomic_write_many([(a, b"aaaa"), (b, b"bbbb")])
                raised = False
            except OSError:
                raised = True
        finally:
            mod.os.replace = real_replace
        assert raised, "중간 실패가 전파되지 않음"
        assert a.read_bytes() == b"AAA" and b.read_bytes() == b"BBB", "롤백 실패"


def test_atomic_write_many_skips_identical_and_writes_changed():
    mod = _load(REFRESH_SCRIPT, "refresh_265a_atomic2")
    with tempfile.TemporaryDirectory() as td:
        a, b = Path(td) / "a.txt", Path(td) / "b.txt"
        a.write_bytes(b"AAA")
        b.write_bytes(b"BBB")
        changed = mod.atomic_write_many([(a, b"AAA"), (b, b"NEW")])
        assert [p.name for p in changed] == ["b.txt"]
        assert a.read_bytes() == b"AAA" and b.read_bytes() == b"NEW"


# --------------------------------------------------------------------------- #
# 4) 자동 매칭 규칙
# --------------------------------------------------------------------------- #
def test_match_rule_overlap_and_carry():
    mod = _load(REFRESH_SCRIPT, "refresh_265a_match")
    en2 = {
        "Ashe": {"n": "애쉬", "c": "Ashe", "cost": 2},
        "Lulu": {"n": "룰루", "c": "Lulu", "cost": 2},
        "Annie": {"n": "애니", "c": "Annie", "cost": 2},
        "Ziggs": {"n": "직스", "c": "Ziggs", "cost": 1},
        "Taric": {"n": "타릭", "c": "Taric", "cost": 3},
        "Syndra": {"n": "신드라", "c": "Syndra", "cost": 5},
        "Yorick": {"n": "요릭", "c": "Yorick", "cost": 4},
        "Zac": {"n": "자크", "c": "Zac", "cost": 4},
        "Vayne": {"n": "베인", "c": "Vayne", "cost": 1},
    }
    deck_units = ["Ashe", "Lulu", "Annie", "Ziggs", "Taric", "Syndra", "Yorick", "Zac"]
    ko = {"Ashe": "애쉬", "Lulu": "룰루", "Annie": "애니", "Ziggs": "직스", "Taric": "타릭",
          "Syndra": "신드라", "Yorick": "요릭", "Zac": "자크"}
    deck = {"id": "d1", "carry": "애쉬", "units": [{"name": ko[c], "champion_id": c} for c in deck_units]}
    meta = {"decks": [deck]}
    comps = [
        # 채택 대상: 겹침 7/8 · 캐리 Ashe
        {"slug": "good", "name": "Good", "main_carry": "Ashe",
         "board_layout": [{"champion_name": n} for n in ("Ashe", "Lulu", "Annie", "Ziggs", "Taric", "Syndra", "Yorick")]},
        # 캐리 불일치(Lulu) → 탈락
        {"slug": "wrong-carry", "name": "Wrong Carry", "main_carry": "Lulu",
         "board_layout": [{"champion_name": n} for n in ("Ashe", "Lulu", "Annie", "Ziggs", "Taric", "Syndra", "Yorick")]},
        # 겹침 2 < 7 → 탈락
        {"slug": "small", "name": "Small", "main_carry": "Ashe",
         "board_layout": [{"champion_name": n} for n in ("Ashe", "Lulu")]},
    ]
    matched, cands, _ = mod.match_tftanalytics(meta, comps, en2)
    assert set(matched) == {"d1"}
    assert matched["d1"]["comp"]["slug"] == "good"
    assert cands == {} or "d1" not in cands

    # 매칭 없음 → 후보 증거만 남고 채택 0
    matched2, cands2, _ = mod.match_tftanalytics(meta, comps[1:], en2)
    assert matched2 == {}
    assert cands2["d1"] and cands2["d1"][0]["comp_slug"] == "wrong-carry"


# --------------------------------------------------------------------------- #
# 5) 캘린더 SSOT 드리프트 0
# --------------------------------------------------------------------------- #
def test_calendar_ssot_zero_drift():
    ssot = _load(SSOT_SCRIPT, "calendar_ssot_265a")
    problems = ssot.check_state()
    assert problems == [], problems

    events, cal_sha = ssot.load_calendar_events()
    assert len(events) == 27  # 271-A: k-ny2027(포켓몬 뉴이어 캠페인) 추가로 26 → 27
    assert hashlib.sha256(CAL_PATH.read_bytes()).hexdigest() == cal_sha

    # data/generated/calendar-events.json == 정본 추출
    gen = json.loads(EVENTS_JSON.read_text(encoding="utf-8"))
    assert gen["kind"] == "tierq-calendar-events" and gen["count"] == 27
    assert gen["source_sha256"] == cal_sha
    assert [e["id"] for e in gen["events"]] == [e["id"] for e in events]
    for g, e in zip(gen["events"], events):
        for k in ("g", "t", "short", "title", "start", "checked"):
            assert g[k] == e[k], (g["id"], k)

    # /my/ EVENTS == 정본 투영(드리프트 0 · 27건)
    my_html = MY_PATH.read_text(encoding="utf-8")
    m = re.search(r"/\* calendar-ssot:start key=my-events[^*]*\*/\n(.*?)\n\s*/\* calendar-ssot:end \*/", my_html, re.S)
    assert m, "my-events 마커 블록 없음"
    my_ids = re.findall(r'id: "([^"]+)"', m.group(1))
    assert my_ids == [e["id"] for e in events] and len(my_ids) == 27
    assert 'lol: "LoL"' in my_html  # EVENT_GAMES — l-next 표시용
    # my EVENTS 에 checked · title · short · start 가 정본과 같은지(투영 비교)
    want_rows = ssot.project_events(events, ssot.MY_FIELD_ORDER)
    for row in want_rows:
        assert f'id: "{row["id"]}"' in m.group(1)
        assert f'checked: "{row["checked"]}"' in m.group(1)

    # /feed/ 레일·noscript == ref 날짜 기준 생성 결과
    feed_html = FEED_PATH.read_text(encoding="utf-8")
    for key, fn in (("feed-rail", ssot.rail_items), ("feed-noscript", ssot.noscript_items)):
        mk = re.search(rf"calendar-ssot:start key={key} ref=(\d{{4}}-\d{{2}}-\d{{2}})[^>]*-->\n(.*?)\n\s*(?:<!--|/\*) calendar-ssot:end", feed_html, re.S)
        assert mk, f"{key} 마커 블록 없음"
        ref = mk.group(1)
        got = [re.sub(r"^\s+", "", ln) for ln in mk.group(2).splitlines() if ln.strip()]
        assert got == fn(events, ref), f"{key} 가 calendar EVENTS(ref={ref})와 드리프트"

    # ref 2027-01-02 레일에는 1월 1주차 4건 + 271-A k-ny2027(01-14 마감)까지 5건이 마감 순으로 들어 있다
    rail = re.search(r"calendar-ssot:start key=feed-rail ref=2027-01-02.*?-->\n(.*?)\n\s*<!-- calendar-ssot:end", feed_html, re.S)
    assert rail, "feed-rail ref=2027-01-02 블록 없음"
    for needle in ("신데렐라 픽업 종료", "배틀패스 M-9 종료", "TFT 다음 패치", "LoL 27.1 패치", "뉴이어 캠페인 종료"):
        assert needle in rail.group(1), needle
    assert rail.group(1).rstrip().splitlines()[-1].strip().startswith('<li data-until="2027-01-14T10:59"><b>01-14</b>')

    # /feed/ ITEMS checked — EVENTS 공통 id 전부 캘린더 checked 와 동일
    assert ssot._feed_checked_drift(feed_html, events) == []
    block = re.search(r"var ITEMS = \[\n(.*?)\n  \];", feed_html, re.S).group(1)
    checked = dict(re.findall(r'id: "([^"]+)", g: "[^"]+", t: "[^"]+", date: "[^"]+"[^\n]*?checked: "([^"]*)"', block))
    for e in events:
        if e["id"] in ("past-p-launch", "t-patch", "g-quest", "g-code1", "g-open", "p-code", "w-maint", "s-maint", "a-release"):
            assert checked.get(e["id"]) == e["checked"], e["id"]
    # 2026-12-17 09:20 checked 잔존은 캘린더 밖 피드 고유 항목(maple-1422) 1줄뿐
    stale = [ln for ln in block.splitlines() if 'checked: "2026-12-17 09:20 KST"' in ln]
    assert len(stale) == 1 and "maple-1422" in stale[0]


def test_calendar_check_cli_exit_zero():
    res = _run([sys.executable, "scripts/sync_calendar_ssot.py", "--check"])
    assert res.returncode == 0, res.stdout + res.stderr
    assert "드리프트 0" in res.stdout


# --------------------------------------------------------------------------- #
# 6) 빌드 주입 날짜 경과
# --------------------------------------------------------------------------- #
def test_build_injection_follows_build_date():
    ssot = _load(SSOT_SCRIPT, "calendar_ssot_265a_inject")
    html = FEED_PATH.read_text(encoding="utf-8")

    def rail_count(out: str) -> int:
        m = re.search(r"calendar-ssot:start key=feed-rail ref=\d{4}-\d{2}-\d{2}[^>]*-->\n(.*?)\n\s*<!-- calendar-ssot:end", out, re.S)
        return len(re.findall(r"<li", m.group(1)))

    assert rail_count(html) == 5          # ref 2027-01-02: p-banner·k-bp·t-next·l-next·k-ny2027(01-14)
    assert rail_count(ssot.inject_feed(html, "2027-01-05")) == 4   # p-banner(1/4) 지남
    assert rail_count(ssot.inject_feed(html, "2027-01-08")) == 2   # k-ny2027(1/14)·a-release(1/15)
    assert "예정된 일정이 없습니다" in ssot.inject_feed(html, "2027-01-20")
    my_out = ssot.inject_my(MY_PATH.read_text(encoding="utf-8"), "2027-01-08")
    assert len(re.findall(r'id: "', my_out.split("/* calendar-ssot:end */")[0].split("key=my-events")[1])) == 27


def test_dist_build_has_injected_blocks_if_built():
    dist_feed = ROOT / "dist" / "feed" / "index.html"
    dist_my = ROOT / "dist" / "my" / "index.html"
    if not dist_feed.is_file() or not dist_my.is_file():
        return  # 빌드 산출물 없으면 생략(CI 는 build 후 pytest 아님 · 로컬 검증은 build 후 실행)
    f = dist_feed.read_text(encoding="utf-8")
    assert "calendar-ssot:start key=feed-rail" in f and "calendar-ssot:start key=feed-noscript" in f
    assert not any('checked: "2026-12-17 09:20 KST"' in ln for ln in f.splitlines() if 'id: "' in ln and "maple-1422" not in ln)
    m = dist_my.read_text(encoding="utf-8")
    assert "calendar-ssot:start key=my-events" in m
    assert len(re.findall(r'id: "', m.split("/* calendar-ssot:end */")[0].split("key=my-events")[1])) == 27


# --------------------------------------------------------------------------- #
# 7) nexa-shared-data.js 불변
# --------------------------------------------------------------------------- #
def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED_PATH.read_bytes()).hexdigest() == NEXA_SHARED_SHA


# --------------------------------------------------------------------------- #
# 8) 레거시 테스트 · check_build
# --------------------------------------------------------------------------- #
def test_legacy_tests_079_and_140d_pass():
    if not (ROOT / "dist" / "codes" / "index.html").is_file():
        return
    for rel in ("tests/079/test_ux_polish_079.py", "tests/140d/test_140d_freeze_blockers.py"):
        res = _run([sys.executable, rel], timeout=180)
        assert res.returncode == 0, f"{rel} 실패:\n{res.stdout[-1500:]}\n{res.stderr[-500:]}"
    res = _run([sys.executable, "-m", "pytest", "tests/079/test_ux_polish_079.py", "tests/140d", "-q"], timeout=180)
    assert res.returncode == 0, res.stdout[-1500:]


def test_check_build_zero_errors_tz_utc():
    if not (ROOT / "dist" / "index.html").is_file():
        return
    res = _run([sys.executable, "scripts/check_build.py"], timeout=300, env={"TZ": "UTC"})
    out = res.stdout + res.stderr
    m = re.search(r"오류 (\d+) · 경고 (\d+)", out)
    assert m, out[-800:]
    assert m.group(1) == "0", f"check_build 오류 {m.group(1)}건:\n{out[-2500:]}"
    if m.group(2) != "0":
        # 허용되는 유일한 기준선 경고: sts2 허브 신선도(21일 초과) — 날짜 경과로 생기는 기존 경고(265-A 변경 무관)
        assert "신선도: sts2 허브가" in out, out[-1500:]
        assert int(m.group(2)) == 1, out[-1500:]


# --------------------------------------------------------------------------- #
# 9) node 있으면 MY EVENTS JS 파싱
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — MY EVENTS JS 파싱 생략")
def test_my_events_block_is_valid_js_with_node():
    html = MY_PATH.read_text(encoding="utf-8")
    m = re.search(r"/\* calendar-ssot:start key=my-events[^*]*\*/\n(.*?)\n\s*/\* calendar-ssot:end \*/", html, re.S)
    assert m
    script = m.group(1) + "\nconsole.log(JSON.stringify({n: EVENTS.length, ids: EVENTS.map(e => e.id), first: EVENTS[0].id}));"
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["n"] == 27 and data["ids"][0] == "g-maint"


# --------------------------------------------------------------------------- #
# 10) 문서
# --------------------------------------------------------------------------- #
def test_docs_cover_watch_and_report():
    watch = WATCH_DOC.read_text(encoding="utf-8")
    for needle in ("p-banner", "k-bp", "t-next", "l-next", "2027-01-04 11:59", "2027-01-06 10:59",
                   "January 6, 2027", "27.01", "newsDetail?id=258", "page/885.html", "360018987893"):
        assert needle in watch, needle
    report = REPORT_DOC.read_text(encoding="utf-8")
    for needle in ("refresh_tft_ssot_fill.py", "48,293", "meta-light", "calendar-events.json",
                   "WARNINGS=1", "sts2", "sync_calendar_ssot.py", "auto/review-06e25673907e",
                   "tests/140d", "tests/079", "f42837a6"):
        assert needle in report, needle


def main() -> None:
    test_refresh_check_passes_with_guards()
    test_refresh_offline_without_cache_is_idempotent()
    test_meta_light_guard_failure_preserves_files()
    test_corrupt_snapshot_failure_preserves_files()
    test_atomic_write_many_rolls_back_on_midway_failure()
    test_atomic_write_many_skips_identical_and_writes_changed()
    test_match_rule_overlap_and_carry()
    test_calendar_ssot_zero_drift()
    test_calendar_check_cli_exit_zero()
    test_build_injection_follows_build_date()
    test_dist_build_has_injected_blocks_if_built()
    test_nexa_shared_data_sha256_unchanged()
    test_legacy_tests_079_and_140d_pass()
    test_check_build_zero_errors_tz_utc()
    if shutil.which("node"):
        test_my_events_block_is_valid_js_with_node()
    test_docs_cover_watch_and_report()
    print("265a ok")


if __name__ == "__main__":
    main()
