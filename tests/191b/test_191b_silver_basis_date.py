#!/usr/bin/env python3
"""191-B 묶음3 — 실버 팰리스 기준일 2026-12-28 표기 동기화 회귀 테스트.

허브 표기 2곳 · data/apps.json updated · meta.json checked_at ·
patch-pipeline.json checked_at 이 모두 2026-12-28 로 일치하는지 고정한다.
섹션별 확인일(sections_checked_at)과 출처 확인일은 재확인 이력이므로
덮어쓰지 않았는지도 함께 확인한다.

실행: python3 -m pytest tests/191b/test_191b_silver_basis_date.py -v
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import patch_pipeline_check as pp  # noqa: E402

BASIS = "2026-12-28"


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_hub_display_basis_date():
    hub = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
    assert f"KR · {BASIS} 기준" in hub
    assert f"공식 1.0 자료 확인 {BASIS}" in hub
    assert "KR · 2026-12-16 기준" not in hub
    assert "공식 1.0 자료 확인 2026-12-16" not in hub


def test_meta_apps_pipeline_basis_date_synced():
    meta = _json("data/game-data/silver-palace/meta.json")
    apps = _json("data/apps.json")
    registry = _json("data/patch-pipeline.json")
    assert meta["checked_at"] == BASIS
    assert apps["apps"]["silver-palace"]["updated"] == BASIS
    assert registry["games"]["silver-palace"]["checked_at"] == BASIS
    assert registry["updated_at"] == BASIS


def test_section_history_not_overwritten():
    meta = _json("data/game-data/silver-palace/meta.json")
    # 섹션·출처 확인일은 실제 재확인 이력이라 기준일 동기화로 덮지 않는다.
    assert meta["sections_checked_at"]["characters"] == "2026-12-15"
    assert meta["sections_checked_at"]["missions_gate_bosses"] == "2026-12-16"
    assert meta["sections_checked_at"]["puzzle_guides"] == "2026-12-26"
    # 192-B 정합: #338 이 공식 출처를 2026-12-28 재확인했으므로 출처별
    # 이력을 고정한다. 재확인하지 않은 보스 가이드만 2026-12-15 로 남는다.
    by_url = {s["url"]: s["checked_at"] for s in meta["sources"]}
    assert by_url["https://silverpalace.elementagames.com/ko-kr/roles"] == BASIS
    assert by_url[
        "https://silverpalacegame.wiki/guides/boss-guide-silver-palace/"
    ] == "2026-12-15"


def test_pipeline_check_silver_apps_match():
    assert "silver-palace" in pp.APPS_GAME_SLUGS
    rep = pp.check(ROOT, pp.parse_as_of(f"{BASIS} 04:40"))
    silver = rep["games"]["silver-palace"]
    assert silver["checked_at"] == silver["hub_checked_at"] == BASIS
    assert silver["apps_updated"] == BASIS and silver["apps_matches_hub_date"] is True
    assert rep["apps_dates"]["silver-palace"]["match"] is True
    assert [f for f in rep["findings"] if f["game"] == "silver-palace"
            and f["level"] in ("error", "warn")] == []
