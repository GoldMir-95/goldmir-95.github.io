#!/usr/bin/env python3
"""269-A Queue 3: data/apps.json `updated` 갱신 후보 리포트 · diff 보조 스크립트 검증.

    python3 -m pytest tests/269a -q
    python3 tests/269a/test_269a_updated_candidate_diff.py

검증 범위
  1) --days 18 기준(기준일 대비 경과 일수) 후보 추출 · 18일 경계 · 미래/형식 오류 처리.
  2) --input-json(auto_refresh.py --json-out) hub-updated 경고 합집합 · 다른 카테고리 무시 · 미등재 슬러그 안내.
  3) 공식 확인 URL 해석 — data/patch-pipeline.json source_url 우선 · 오프라인 허브는 저장소 근거 URL · 내부 도구 표기.
  4) CLI: 리포트 출력 · --target-date unified diff 미리보기(기본 dry-run 파일 무변경) ·
     --apply 명시 시에만 저장 · --apply 단독/날짜 오류는 rc 2.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prepare_updated_candidate_diff.py"
APPS = ROOT / "data" / "apps.json"
PIPELINE = ROOT / "data" / "patch-pipeline.json"


def _load_script():
    spec = importlib.util.spec_from_file_location("prepare_updated_candidate_diff_269a", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fixture_apps() -> dict:
    return {
        "schema_version": "1.0.0",
        "updated_at": "2026-12-29",
        "apps": {
            "alpha": {"name": {"ko": "알파"}, "updated": "2026-12-15"},   # 2027-01-02 기준 18일
            "beta": {"name": {"ko": "베타"}, "updated": "2026-12-14"},     # 19일
            "gamma": {"name": {"ko": "감마"}, "updated": "2027-01-01"},    # 1일
            "delta": {"name": {"ko": "델타"}, "updated": "2027-01-05"},    # 미래
            "broken": {"name": {"ko": "브로큰"}, "updated": ""},
        },
    }


def _fixture_file(td: str, name: str, data: dict) -> Path:
    p = Path(td) / name
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def test_threshold_and_candidate_selection():
    mod = _load_script()
    data = _fixture_apps()
    cands, notes = mod.collect_candidates(data, as_of=mod.parse_date("2027-01-02"), days=18)
    assert [c["slug"] for c in cands] == ["beta", "alpha"]
    assert [c["age_days"] for c in cands] == [19, 18]
    assert all(c["from_input"] is False for c in cands)
    assert any("delta" in n and "미래" in n for n in notes)
    assert any("broken" in n for n in notes)

    cands20, _ = mod.collect_candidates(data, as_of=mod.parse_date("2027-01-02"), days=20)
    assert [c["slug"] for c in cands20] == []

    cands17, _ = mod.collect_candidates(data, as_of=mod.parse_date("2027-01-02"), days=17)
    assert [c["slug"] for c in cands17] == ["beta", "alpha"]


def test_input_json_union_and_unknown_slug():
    mod = _load_script()
    data = _fixture_apps()
    with tempfile.TemporaryDirectory() as td:
        inp = _fixture_file(td, "auto.json", {
            "warnings": [
                {"level": "warn", "category": "hub-updated", "key": "hub-updated:gamma:2027-01-01",
                 "message": "gamma: 허브 갱신일 2027-01-01 — 1일 경과"},
                {"level": "warn", "category": "expiry", "key": "expiry:X", "message": "무시"},
                {"level": "warn", "category": "hub-updated", "key": "hub-updated:ghost:2026-01-01",
                 "message": "ghost: 허브 갱신일 2026-01-01"},
            ],
        })
        slugs = mod.parse_input_json(inp)
    assert set(slugs) == {"gamma", "ghost"}
    cands, notes = mod.collect_candidates(data, as_of=mod.parse_date("2027-01-02"), days=18,
                                          input_slugs=slugs)
    assert {c["slug"] for c in cands} == {"beta", "alpha", "gamma"}
    gamma = next(c for c in cands if c["slug"] == "gamma")
    assert gamma["from_input"] is True and gamma["age_days"] == 1
    assert any("ghost" in n and "apps" in n for n in notes)


def test_checklist_url_resolution():
    mod = _load_script()
    urls = mod.load_pipeline_urls(PIPELINE)
    pipeline = json.loads(PIPELINE.read_text(encoding="utf-8"))["games"]
    for slug, meta in pipeline.items():
        assert urls[slug][0] == meta["source_url"]
    assert mod.checklist_url("genshin", urls)[0] == "https://genshin.hoyoverse.com/ko/news"
    assert mod.checklist_url("pokemon", urls)[0] == "https://pokemonkorea.co.kr/pokemon_champions"
    assert mod.checklist_url("codes", urls) == (None, None)
    assert mod.checklist_url("nope", urls) == (None, None)


def test_cli_report_dry_run_and_apply():
    with tempfile.TemporaryDirectory() as td:
        apps = _fixture_file(td, "apps.json", _fixture_apps())
        before = apps.read_bytes()

        # 리포트 + diff 미리보기 (dry-run)
        res = subprocess.run(
            [sys.executable, str(SCRIPT), "--apps", str(apps), "--as-of", "2027-01-02",
             "--days", "18", "--target-date", "2027-01-02"],
            capture_output=True, text=True, timeout=60,
        )
        assert res.returncode == 0, res.stdout + res.stderr
        out = res.stdout
        assert "대상 2곳 / 전체 5곳" in out
        assert "1. beta — 베타" in out and "2. alpha — 알파" in out
        for slug in ("beta", "alpha"):
            assert f"apps.{slug}.updated" in out
        assert "공식 확인 URL: (미등재 — 수동으로 공식 출처 확인)" in out
        assert "dry-run · 파일 무변경" in out
        assert '-      "updated": "2026-12-15"' in out
        assert '+      "updated": "2027-01-02"' in out
        assert '-      "updated": "2026-12-14"' in out
        assert apps.read_bytes() == before, "dry-run 은 파일을 바꾸면 안 됨"

        # --apply 명시 시에만 저장
        res2 = subprocess.run(
            [sys.executable, str(SCRIPT), "--apps", str(apps), "--as-of", "2027-01-02",
             "--days", "18", "--target-date", "2027-01-02", "--apply"],
            capture_output=True, text=True, timeout=60,
        )
        assert res2.returncode == 0, res2.stdout + res2.stderr
        assert "적용됨" in res2.stdout
        after = json.loads(apps.read_text(encoding="utf-8"))
        assert after["apps"]["alpha"]["updated"] == "2027-01-02"
        assert after["apps"]["beta"]["updated"] == "2027-01-02"
        assert after["apps"]["gamma"]["updated"] == "2027-01-01"
        assert after["apps"]["delta"]["updated"] == "2027-01-05"
        assert after["apps"]["broken"]["updated"] == ""
        # 포맷 유지 (2-space pretty JSON)
        raw = apps.read_text(encoding="utf-8")
        assert raw == json.dumps(after, ensure_ascii=False, indent=2) + "\n"


def test_cli_error_paths_and_real_data_smoke():
    mod = _load_script()
    with tempfile.TemporaryDirectory() as td:
        apps = _fixture_file(td, "apps.json", _fixture_apps())
        r1 = subprocess.run([sys.executable, str(SCRIPT), "--apps", str(apps), "--apply"],
                            capture_output=True, text=True, timeout=60)
        assert r1.returncode == 2
        r2 = subprocess.run([sys.executable, str(SCRIPT), "--apps", str(apps), "--as-of", "2027/01/02"],
                            capture_output=True, text=True, timeout=60)
        assert r2.returncode == 2
        r3 = subprocess.run([sys.executable, str(SCRIPT), "--apps", str(apps), "--target-date", "bad"],
                            capture_output=True, text=True, timeout=60)
        assert r3.returncode == 2
        r4 = subprocess.run([sys.executable, str(SCRIPT), "--apps", str(Path(td) / "missing.json")],
                            capture_output=True, text=True, timeout=60)
        assert r4.returncode == 2

    # 실데이터 스모크: 2027-01-02 기준 18일 이상 허브를 동적으로 계산해 스크립트 결과와 대조
    data = json.loads(APPS.read_text(encoding="utf-8"))
    apps_before = APPS.read_bytes()
    expected = sorted(
        slug for slug, meta in data["apps"].items()
        if meta.get("updated") and (mod.parse_date("2027-01-02") - mod.parse_date(str(meta["updated"])[:10])).days >= 18
    )
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--apps", str(APPS), "--as-of", "2027-01-02", "--days", "18"],
        capture_output=True, text=True, timeout=60,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    for slug in expected:
        assert f". {slug} — " in res.stdout, f"{slug} 후보 누락"
    assert f"대상 {len(expected)}곳 / 전체 {len(data['apps'])}곳" in res.stdout
    assert APPS.read_bytes() == apps_before, "리포트 실행은 data/apps.json 을 바꾸면 안 됨"


def main() -> int:
    tests = [
        test_threshold_and_candidate_selection,
        test_input_json_union_and_unknown_slug,
        test_checklist_url_resolution,
        test_cli_report_dry_run_and_apply,
        test_cli_error_paths_and_real_data_smoke,
    ]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print("269a updated candidate diff ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
