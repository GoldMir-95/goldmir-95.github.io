"""154-A: PR #274 빌드 복사 파이프라인 · LoL 기준선 스냅샷 · 오버레이 < 50KB 검증.

    python3 -m pytest tests/154a/ -q

검증 범위
--------
1) `scripts/build.py` 의 PR #274(149-A) 데이터 산출물 6종 복사·검증 파이프라인
   - 파일이 없으면(PR #274 병합 전) 실패하지 않고 `[build] 안내: PR #274 데이터 대기 — …` 만 남긴다.
   - 파일이 있으면 JSON 유효성 검증 후 `dist/<같은 경로>` 로 바이트 그대로 복사한다.
   - 손상 JSON / 객체·배열이 아닌 JSON 은 `die()`(exit 1)로 빌드를 실패시킨다.
2) `data/meta-snapshots/lol-2026-12-26.json` LoL 증바람 기준선 스냅샷
   - `site/extra/lol/index.html#lol-data` 24챔프와 필드 단위로 일치(추측 수치 0).
   - `compute_meta_deltas.py` 가 읽는 스키마(game·as_of·patch·ddragon_version·champs[])와 일관.
   - `as_of == dataChecked.date(2026-12-15)` 이라 현재 26.24 데이터에서는 건너뛰어
     LoL 은 계속 baseline_required/new — 패치 27.1 처럼 date 가 바뀌면 직전 기준이 되어 ▲/▼ 계산.
3) `scripts/build_overlay_bundle.py` 오버레이 번들 3종(`tft`·`lol`·`silver-palace`)
   - 커밋된 번들이 비압축·gzip 모두 < 50KB(51,200 bytes) 이고 빌더 재실행과 바이트 동일.
   - PR #274 meta-deltas·daily-honey-champs 요약을 결합해도 3게임 모두 < 50KB 실측.
   - PR #274 파일이 없는 source 단독에서는 안내 폴백(`available: false`)으로 정상 빌드.

네트워크를 쓰지 않는다(CI 안정).
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUILD_PY = ROOT / "scripts" / "build.py"
OVERLAY_BUILDER = ROOT / "scripts" / "build_overlay_bundle.py"
OVERLAY_OUT = ROOT / "overlay-app" / "api" / "generated"
SNAPSHOT = ROOT / "data" / "meta-snapshots" / "lol-2026-12-26.json"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
SILVER_DATA = ROOT / "data" / "game-data" / "silver-palace"
DOCS = ROOT / "docs" / "154a-meta-build-pipeline-and-overlay-cap.md"

GAMES = ("tft", "lol", "silver-palace")
MAX_BYTES = 50 * 1024  # 51,200 bytes
PR274_FILES = (
    "data/generated/meta-deltas.json",
    "data/lol/daily-honey-champs.json",
    "data/lol/synergy-counter-meta.json",
    "data/game-data/silver-palace/district-time-clues.json",
    "data/game-data/silver-palace/growth-roadmap-1-30.json",
    "data/games/arc-raiders/loadout-compare-v2.json",
)
TIER_SCORE = {"S+": 3, "S": 2, "A": 1, "B": 0}
SNAPSHOT_CHAMP_KEYS = {"id", "name", "role", "tier", "tier_score", "best_augment", "best_augment_score"}


# --------------------------------------------------------------------------- #
# 모듈 로딩·헬퍼
# --------------------------------------------------------------------------- #
def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def builder():
    return _load_module("nexa_build_154a", BUILD_PY)


@pytest.fixture(scope="module")
def overlay():
    return _load_module("nexa_overlay_154a", OVERLAY_BUILDER)


def hub_json(path: Path, script_id: str) -> dict:
    html = path.read_text(encoding="utf-8")
    import re

    match = re.search(rf'<script id="{re.escape(script_id)}"[^>]*>(.*?)</script>', html, re.S)
    assert match, f"{path} 에 #{script_id} JSON 블록이 없습니다"
    return json.loads(match.group(1))


@pytest.fixture(scope="module")
def lol_hub() -> dict:
    return hub_json(LOL_HUB, "lol-data")


@pytest.fixture(scope="module")
def snapshot() -> dict:
    assert SNAPSHOT.exists(), f"LoL 기준선 스냅샷이 없습니다: {SNAPSHOT}"
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _copy_overlay_inputs(dst_root: Path) -> None:
    """오버레이 빌더가 읽는 source 원천 데이터만 임시 루트로 복사한다."""
    shutil.copyfile(TFT_META, _mkparent(dst_root / "data" / "tft" / "meta.json"))
    shutil.copyfile(TFT_HUB, _mkparent(dst_root / "site" / "extra" / "tft" / "index.html"))
    shutil.copyfile(LOL_HUB, _mkparent(dst_root / "site" / "extra" / "lol" / "index.html"))
    for name in ("meta", "missions", "characters", "bosses", "facts"):
        shutil.copyfile(SILVER_DATA / f"{name}.json",
                        _mkparent(dst_root / "data" / "game-data" / "silver-palace" / f"{name}.json"))


def _mkparent(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _write_pr274_fixtures(root: Path) -> None:
    """PR #274 산출물과 같은 스키마의 결합 시뮬레이션 픽스처(저장소에 #274 파일이 없을 때)."""
    tft_meta = json.loads((root / "data" / "tft" / "meta.json").read_text(encoding="utf-8"))
    lol = hub_json(root / "site" / "extra" / "lol" / "index.html", "lol-data")

    tft_items = []
    for i, d in enumerate(tft_meta.get("decks", [])):
        trend = "up" if i < 3 else ("down" if i < 9 else "same")
        tft_items.append({
            "id": d["id"],
            "name": d.get("name") or d["id"],
            "tier": d.get("tier"),
            "rank": i + 1,
            "delta_place": round(-0.02 if trend == "up" else (0.03 if trend == "down" else 0.0), 2),
            "delta_rank": 1 if trend == "up" else (-2 if trend == "down" else 0),
            "trend": trend,
            "summary": f"평균 4.20 → 4.{18 + i % 5:02d}",
            "tier_before": d.get("tier"),
            "avg_place": 4.2,
            "avg_place_before": 4.2,
            "changed_fields": ["avg_place"],
        })
    lol_items = []
    for i, c in enumerate(lol.get("champs", [])):
        lol_items.append({
            "id": c["id"],
            "tier": c.get("tier"),
            "derived_rank": i + 1,
            "tier_before": None,
            "delta_rank": None,
            "delta_tier": None,
            "trend": "new",
            "name": c.get("name"),
            "avg_place": None,
            "summary": f"기준 스냅샷 없음 — 파생 순위 {i + 1}위(편집 티어 기준)",
        })
    deltas = {
        "schema_version": "1.0",
        "generated_at": "2026-12-26T18:29:42+09:00",
        "generator": "scripts/compute_meta_deltas.py",
        "hotfix_detected": False,
        "meta_shift_detected": True,
        "patch_changes": [],
        "changed_items": tft_items,
        "banner": {
            "show": True,
            "kind": "meta_shift",
            "headline": "메타 변동 감지 — TFT 덱 11개 갱신",
            "subline": "패치 19.2 19.2b 유지 · ▲3 ▼6 · 기타 변동 2 · LoL 증바람은 직전 스냅샷 없음(baseline_required)",
            "changed_count": len(tft_items),
            "up": 3,
            "down": 6,
            "new": 0,
            "as_of": tft_meta.get("updated_at"),
            "baseline_as_of": "2026-12-26T13:20:08+09:00",
        },
        "baseline_status": {
            "tft": {"previous_available": True, "baseline_required": False,
                    "previous_source": "data/meta-snapshots/tft-2026-12-26T1320.json"},
            "lol": {"previous_available": False, "baseline_required": True, "previous_source": None},
        },
        "games": {
            "tft": {
                "patch_version": tft_meta.get("patch_version"),
                "as_of": tft_meta.get("updated_at"),
                "previous_as_of": "2026-12-26T13:20:08+09:00",
                "baseline_required": False,
                "trend_counts": {"up": 3, "down": 6, "new": 0, "same": 2},
                "items": tft_items,
            },
            "lol": {
                "patch": lol["dataChecked"]["patch"],
                "as_of": lol["dataChecked"]["date"],
                "previous_as_of": None,
                "baseline_required": True,
                "trend_counts": {"up": 0, "down": 0, "new": len(lol_items), "same": 0},
                "items": lol_items,
            },
        },
    }
    honey_today = [
        {"rank": i + 1, "id": c["id"], "name": c.get("name"), "role": c.get("role"),
         "tier": c.get("tier"), "best_augment": c.get("bestAug"),
         "best_augment_score": (c.get("augScores") or {}).get(c.get("bestAug")),
         "score": TIER_SCORE.get(c.get("tier"), 0) * 100 + ((c.get("augScores") or {}).get(c.get("bestAug")) or 0)}
        for i, c in enumerate(lol.get("champs", [])[:5])
    ]
    honey = {
        "schema_version": "1.0",
        "game": "lol",
        "mode": "aram-mayhem",
        "patch": lol["dataChecked"]["patch"],
        "data_checked": lol["dataChecked"]["date"],
        "basis_date": "2026-12-26",
        "editorial": True,
        "status": "normalized-draft",
        "today": honey_today,
        "alternates": [],
    }
    _write_json(root / "data" / "generated" / "meta-deltas.json", deltas)
    _write_json(root / "data" / "lol" / "daily-honey-champs.json", honey)


# --------------------------------------------------------------------------- #
# 1) build.py — PR #274 데이터 복사·검증 파이프라인
# --------------------------------------------------------------------------- #
class TestBuildCopyPipeline:
    def test_file_list_matches_pr274_six_outputs(self, builder) -> None:
        assert tuple(builder.PR274_META_DATA_FILES) == PR274_FILES
        assert len(set(builder.PR274_META_DATA_FILES)) == 6

    def test_missing_files_wait_without_error(self, builder, tmp_path, capsys) -> None:
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        root.mkdir()
        result = builder.copy_pr274_meta_data(root=root, dist=dist)
        assert result == {"copied": [], "waiting": list(PR274_FILES)}
        out = capsys.readouterr().out
        for rel in PR274_FILES:
            assert f"[build] 안내: PR #274 데이터 대기 — {rel}" in out
        assert not dist.exists()

    def test_present_files_are_validated_and_copied(self, builder, tmp_path, capsys) -> None:
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        for i, rel in enumerate(PR274_FILES):
            _write_json(root / rel, {"schema_version": "1.0", "index": i})
        result = builder.copy_pr274_meta_data(root=root, dist=dist)
        assert result == {"copied": list(PR274_FILES), "waiting": []}
        for rel in PR274_FILES:
            assert (dist / rel).read_bytes() == (root / rel).read_bytes()
            assert json.loads((dist / rel).read_text(encoding="utf-8"))["index"] == PR274_FILES.index(rel)
        out = capsys.readouterr().out
        assert "[build] 안내: PR #274 데이터 복사 — 6/6종 → dist/data/" in out
        assert "PR #274 데이터 대기" not in out

    def test_mixed_present_and_missing(self, builder, tmp_path) -> None:
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        for rel in PR274_FILES[:2]:
            _write_json(root / rel, {"ok": True})
        result = builder.copy_pr274_meta_data(root=root, dist=dist)
        assert result["copied"] == list(PR274_FILES[:2])
        assert result["waiting"] == list(PR274_FILES[2:])
        for rel in PR274_FILES:
            assert (dist / rel).exists() == (rel in PR274_FILES[:2])

    def test_corrupt_json_fails_build_without_copying(self, builder, tmp_path, capsys) -> None:
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        _write_json(root / PR274_FILES[0], {"ok": True})
        broken = root / PR274_FILES[1]
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_text('{"broken": ', encoding="utf-8")
        with pytest.raises(SystemExit) as exc:
            builder.copy_pr274_meta_data(root=root, dist=dist)
        assert exc.value.code == 1
        err = capsys.readouterr().err
        assert "PR #274 데이터 JSON 검증 실패" in err
        assert PR274_FILES[1] in err
        assert not (dist / PR274_FILES[1]).exists()

    def test_non_object_json_fails_build(self, builder, tmp_path, capsys) -> None:
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        path = root / PR274_FILES[0]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('"just a string"', encoding="utf-8")
        with pytest.raises(SystemExit) as exc:
            builder.copy_pr274_meta_data(root=root, dist=dist)
        assert exc.value.code == 1
        assert "최상위가 객체/배열이 아닙니다" in capsys.readouterr().err

    def test_main_wires_copy_after_search_index(self, builder) -> None:
        source = BUILD_PY.read_text(encoding="utf-8")
        assert "copy_pr274_meta_data()" in source
        assert source.index("site.build_search_index()") < source.index("    copy_pr274_meta_data()")


# --------------------------------------------------------------------------- #
# 2) LoL 증바람 기준선 스냅샷
# --------------------------------------------------------------------------- #
class TestLolBaselineSnapshot:
    def test_header_fields(self, snapshot, lol_hub) -> None:
        checked = lol_hub["dataChecked"]
        assert snapshot["schema_version"] == "1.0"
        assert snapshot["game"] == "lol"
        assert snapshot["kind"] == "baseline-snapshot"
        assert snapshot["source"] == "site/extra/lol/index.html#lol-data"
        assert snapshot["as_of"] == checked["date"] == "2026-12-15"
        assert snapshot["patch"] == checked["patch"] == "26.24"
        assert snapshot["ddragon_version"] == lol_hub["version"] == "16.24.1"
        assert snapshot["snapshot_date"] == "2026-12-26"
        prov = snapshot["provenance"]
        assert prov["kind"] == "extracted-from-hub"
        assert prov["source_file"] == "site/extra/lol/index.html#lol-data"
        assert prov["verified_at"] == "2026-12-26"
        assert prov["note"].strip()

    def test_24_champs_match_hub_exactly(self, snapshot, lol_hub) -> None:
        champs = snapshot["champs"]
        hub = lol_hub["champs"]
        assert len(champs) == len(hub) == 24
        assert [c["id"] for c in champs] == [c["id"] for c in hub]
        for snap, src in zip(champs, hub):
            assert set(snap.keys()) == SNAPSHOT_CHAMP_KEYS
            assert snap["id"] == src["id"]
            assert snap["name"] == src.get("name") or src["id"]
            assert snap["role"] == src.get("role")
            assert snap["tier"] == src.get("tier")
            assert snap["tier_score"] == TIER_SCORE.get(src.get("tier"), 0)
            assert snap["best_augment"] == src.get("bestAug")
            assert snap["best_augment_score"] == (src.get("augScores") or {}).get(src.get("bestAug"))
            assert isinstance(snap["best_augment_score"], int)

    def test_no_fabricated_avg_place(self, snapshot) -> None:
        # #lol-data 에 없는 평균 등수 통계를 스냅샷이 지어내지 않는다.
        assert "avg_place" not in snapshot
        assert all("avg_place" not in c for c in snapshot["champs"])

    def test_snapshot_is_reproducible_from_hub(self, snapshot, lol_hub) -> None:
        expected = [
            {
                "id": c["id"],
                "name": c.get("name") or c["id"],
                "role": c.get("role"),
                "tier": c.get("tier"),
                "tier_score": TIER_SCORE.get(c.get("tier"), 0),
                "best_augment": c.get("bestAug"),
                "best_augment_score": (c.get("augScores") or {}).get(c.get("bestAug")),
            }
            for c in lol_hub["champs"]
        ]
        assert snapshot["champs"] == expected

    def test_same_as_of_is_skipped_today_and_used_next_patch(self, snapshot, lol_hub) -> None:
        # compute_meta_deltas.find_previous 는 as_of == 현재 as_of 인 스냅샷을 건너뛴다.
        current_as_of = lol_hub["dataChecked"]["date"]
        assert snapshot["as_of"] == current_as_of  # 지금(26.24)은 비교 대상에서 건너뜀 → baseline_required 유지
        # 패치 27.1 처럼 dataChecked.date 가 바뀌면 이 스냅샷이 직전 기준이 된다.
        assert snapshot["as_of"] != "2027-01-08"

    def test_rank_and_delta_capable_for_next_patch(self, snapshot) -> None:
        def rank_lol(champs: list[dict]) -> dict[str, int]:
            indexed = list(enumerate(champs))
            indexed.sort(key=lambda pair: (
                -TIER_SCORE.get(pair[1].get("tier"), 0),
                -(pair[1].get("best_augment_score") if pair[1].get("best_augment_score") is not None else -1),
                pair[0],
            ))
            return {c["id"]: i + 1 for i, (_, c) in enumerate(indexed)}

        prev_rank = rank_lol(snapshot["champs"])
        assert prev_rank["Brand"] == 1 and prev_rank["Jinx"] == 2 and prev_rank["DrMundo"] == 24

        # 다음 패치 시뮬레이션: Brand S+→S(하락), DrMundo A→S(상승)
        nxt = json.loads(json.dumps(snapshot["champs"], ensure_ascii=False))
        by_id = {c["id"]: c for c in nxt}
        by_id["Brand"]["tier"] = "S"
        by_id["Brand"]["tier_score"] = TIER_SCORE["S"]
        by_id["DrMundo"]["tier"] = "S"
        by_id["DrMundo"]["tier_score"] = TIER_SCORE["S"]
        cur_rank = rank_lol(nxt)

        brand_delta_rank = prev_rank["Brand"] - cur_rank["Brand"]
        brand_delta_tier = by_id["Brand"]["tier_score"] - snapshot["champs"][0]["tier_score"]
        assert brand_delta_rank < 0 and brand_delta_tier == -1   # ▼ 하락
        mundo_prev = next(c for c in snapshot["champs"] if c["id"] == "DrMundo")
        mundo_delta_rank = prev_rank["DrMundo"] - cur_rank["DrMundo"]
        mundo_delta_tier = by_id["DrMundo"]["tier_score"] - mundo_prev["tier_score"]
        assert mundo_delta_rank > 0 and mundo_delta_tier == 1    # ▲ 상승


# --------------------------------------------------------------------------- #
# 3) 오버레이 번들 3종 — < 50KB (PR #274 요약 결합 포함)
# --------------------------------------------------------------------------- #
class TestOverlayBundles:
    @pytest.mark.parametrize("slug", GAMES)
    def test_committed_bundle_under_50kb_raw_and_gzip(self, slug: str) -> None:
        path = OVERLAY_OUT / f"{slug}.json"
        assert path.exists(), f"{slug}: 커밋된 번들이 없습니다 — scripts/build_overlay_bundle.py 로 생성"
        raw = path.read_bytes()
        gz = gzip.compress(raw, compresslevel=9, mtime=0)
        assert 0 < len(raw) < MAX_BYTES, f"{slug}: raw {len(raw):,} bytes"
        assert 0 < len(gz) < MAX_BYTES, f"{slug}: gzip {len(gz):,} bytes"
        print(f"[154-A] {slug}: raw={len(raw):,}B gzip={len(gz):,}B ({len(raw) / MAX_BYTES * 100:.1f}% of 50KB)")

    def test_committed_bundles_equal_builder_output(self, overlay) -> None:
        outputs = overlay.build_outputs(ROOT)
        for slug in GAMES:
            committed = (OVERLAY_OUT / f"{slug}.json").read_bytes()
            assert committed == outputs[slug]["bytes"], f"{slug}: 커밋된 번들이 최신 빌드 결과와 다릅니다"
            assert outputs[slug]["raw_bytes"] < MAX_BYTES
            assert outputs[slug]["gzip_bytes"] < MAX_BYTES

    def test_source_alone_fallback_when_pr274_missing(self, overlay, tmp_path) -> None:
        root = tmp_path / "root"
        _copy_overlay_inputs(root)
        assert not (root / "data" / "generated" / "meta-deltas.json").exists()
        outputs = overlay.build_outputs(root)
        tft = json.loads(outputs["tft"]["bytes"])["data"]["meta_deltas"]
        lol = json.loads(outputs["lol"]["bytes"])["data"]
        assert tft["available"] is False and "PR #274 데이터 대기" in tft["reason"]
        assert lol["meta_deltas"]["available"] is False
        assert lol["honey_champs"]["available"] is False
        assert "meta_deltas" not in json.loads(outputs["silver-palace"]["bytes"])["data"]
        for slug in GAMES:
            assert 0 < outputs[slug]["raw_bytes"] < MAX_BYTES
            assert 0 < outputs[slug]["gzip_bytes"] < MAX_BYTES
            assert outputs[slug]["pr274_summaries"] == (
                {"meta_deltas": False} if slug == "tft"
                else ({"meta_deltas": False, "honey_champs": False} if slug == "lol" else {})
            )

    def test_pr274_summaries_combined_stay_under_50kb(self, overlay, tmp_path) -> None:
        root = tmp_path / "root"
        _copy_overlay_inputs(root)
        _write_pr274_fixtures(root)
        outputs = overlay.build_outputs(root)
        tft = json.loads(outputs["tft"]["bytes"])["data"]
        lol = json.loads(outputs["lol"]["bytes"])["data"]
        assert tft["meta_deltas"]["available"] is True
        assert tft["meta_deltas"]["source"] == "data/generated/meta-deltas.json"
        assert len(tft["meta_deltas"]["items"]) == 11
        assert tft["meta_deltas"]["banner"]["kind"] == "meta_shift"
        assert tft["meta_deltas"]["banner"]["changed_count"] == 11
        assert lol["meta_deltas"]["available"] is True
        assert len(lol["meta_deltas"]["items"]) == 24
        assert lol["honey_champs"]["available"] is True
        assert 1 <= len(lol["honey_champs"]["today"]) <= 5
        assert outputs["tft"]["pr274_summaries"] == {"meta_deltas": True}
        assert outputs["lol"]["pr274_summaries"] == {"meta_deltas": True, "honey_champs": True}
        for slug in GAMES:
            assert 0 < outputs[slug]["raw_bytes"] < MAX_BYTES, f"{slug}: raw {outputs[slug]['raw_bytes']:,}"
            assert 0 < outputs[slug]["gzip_bytes"] < MAX_BYTES, f"{slug}: gzip {outputs[slug]['gzip_bytes']:,}"
        # silver-palace 는 #274 요약을 싣지 않는다 → 결합 전후 바이트 동일.
        plain = tmp_path / "plain"
        _copy_overlay_inputs(plain)
        baseline = overlay.build_outputs(plain)["silver-palace"]
        assert outputs["silver-palace"]["bytes"] == baseline["bytes"]

    def test_real_pr274_files_when_present_stay_under_50kb(self, overlay, tmp_path) -> None:
        deltas_src = ROOT / "data" / "generated" / "meta-deltas.json"
        honey_src = ROOT / "data" / "lol" / "daily-honey-champs.json"
        if not (deltas_src.is_file() and honey_src.is_file()):
            pytest.skip("PR #274 산출물이 아직 저장소에 없음(source 단독) — 픽스처 결합 테스트로 검증")
        root = tmp_path / "root"
        _copy_overlay_inputs(root)
        shutil.copyfile(deltas_src, _mkparent(root / "data" / "generated" / "meta-deltas.json"))
        shutil.copyfile(honey_src, _mkparent(root / "data" / "lol" / "daily-honey-champs.json"))
        outputs = overlay.build_outputs(root)
        for slug in GAMES:
            assert 0 < outputs[slug]["raw_bytes"] < MAX_BYTES
            assert 0 < outputs[slug]["gzip_bytes"] < MAX_BYTES

    def test_corrupt_pr274_json_fails_bundle_build(self, overlay, tmp_path) -> None:
        root = tmp_path / "root"
        _copy_overlay_inputs(root)
        bad = root / "data" / "generated" / "meta-deltas.json"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text("{not json", encoding="utf-8")
        with pytest.raises(overlay.BundleBuildError) as exc:
            overlay.build_outputs(root)
        assert "PR #274" in str(exc.value)

    def test_cli_json_reports_three_games_under_limit(self, tmp_path) -> None:
        out_dir = tmp_path / "out"
        proc = subprocess.run(
            [sys.executable, str(OVERLAY_BUILDER), "--json", "--out-dir", str(out_dir)],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        summary = json.loads(proc.stdout)
        assert [g["slug"] for g in summary["games"]] == list(GAMES)
        assert all(g["under_limit"] is True for g in summary["games"])
        for game in summary["games"]:
            committed = (OVERLAY_OUT / f"{game['slug']}.json").read_bytes()
            assert (out_dir / f"{game['slug']}.json").read_bytes() == committed
            assert game["raw_bytes"] == len(committed) < MAX_BYTES


# --------------------------------------------------------------------------- #
# 4) 문서
# --------------------------------------------------------------------------- #
class TestDocs:
    def test_doc_exists_and_states_contract(self) -> None:
        assert DOCS.exists(), "docs/154a-meta-build-pipeline-and-overlay-cap.md 가 없습니다"
        text = DOCS.read_text(encoding="utf-8")
        for needle in (
            "154-A",
            "PR #274",
            "PR #264",
            "51,200",
            "lol-2026-12-26.json",
            "meta-deltas.json",
            "daily-honey-champs.json",
            "copy_pr274_meta_data",
            "meta_deltas",
            "honey_champs",
        ):
            assert needle in text, f"문서에 {needle!r} 가 없습니다"
