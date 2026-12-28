#!/usr/bin/env python3
"""192-B — PR #338(190-A) + #341(190-B) 결합 후 #342(191-B) 정합 회귀 테스트.

중복 파일 2건의 의미 검증 결과를 고정한다.
- data/game-data/silver-palace/meta.json: #338·#342 모두 checked_at 을
  2026-12-28 로 올렸고, #338 의 공식 출처 재확인(2026-12-28)·신규 출처
  3건·freshness_review 가 유지돼야 하며, 재확인하지 않은 보스 가이드
  출처와 sections_checked_at 이력은 그대로여야 한다.
- data/patch-pipeline.json: 실버 checked_at 2026-12-28(#338·#342 공통)과
  #342 의 updated_at 2026-12-28 이 함께 유지돼야 한다(최신 기준일 유지).
또한 세 PR 의 대표 산출물이 한 트리에 공존하는지 확인한다.

실행: python3 -m pytest tests/192b/ -q
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASIS = "2026-12-28"


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_silver_meta_union_of_338_and_342():
    meta = _json("data/game-data/silver-palace/meta.json")
    assert meta["checked_at"] == BASIS
    # #338 freshness_review 유지
    review = meta["freshness_review"]
    assert review["checked_at"] == BASIS
    assert review["previous_checked_at"] == "2026-12-15"
    # #338 공식 출처 재확인·신규 출처 유지, 미재확인 출처 이력 보존
    by_url = {s["url"]: s["checked_at"] for s in meta["sources"]}
    assert by_url["https://silverpalace.elementagames.com/ko-kr/roles"] == BASIS
    assert by_url["https://silverpalace.elementagames.com/ko-kr/news"] == BASIS
    assert by_url[
        "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390"
    ] == BASIS
    assert by_url[
        "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378"
    ] == BASIS
    assert by_url[
        "https://silverpalacegame.wiki/guides/boss-guide-silver-palace/"
    ] == "2026-12-15"
    # 섹션별 이력은 어느 PR 도 덮지 않는다
    assert meta["sections_checked_at"]["characters"] == "2026-12-15"
    assert meta["sections_checked_at"]["missions_gate_bosses"] == "2026-12-16"
    assert meta["sections_checked_at"]["puzzle_guides"] == "2026-12-26"


def test_patch_pipeline_latest_basis_kept():
    registry = _json("data/patch-pipeline.json")
    meta = _json("data/game-data/silver-palace/meta.json")
    assert registry["updated_at"] == BASIS  # #342
    silver = registry["games"]["silver-palace"]
    assert silver["checked_at"] == BASIS == meta["checked_at"]  # #338·#342 공통
    assert silver["next_patch_at"] is None  # 공식 일정 미공개, 추정 금지 유지


def test_three_pr_deliverables_coexist():
    # #338 (190-A)
    assert (ROOT / "docs/190a-live-infra-status.md").is_file()
    assert (ROOT / "data/codes/coupon-status-2026-12-28.json").is_file()
    # #341 (190-B)
    assert (ROOT / "tests/190b/test_190b_silver_copy_redeem.py").is_file()
    # #342 (191-B)
    assert (ROOT / "tests/191b/test_191b_my_sync_ui.py").is_file()
    hub = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
    assert f"KR · {BASIS} 기준" in hub
