"""149-A 패치 변동 델타 엔진 · 4대 레퍼런스 심화 데이터 정규화 회귀 테스트.

    python3 -m pytest tests/149a_meta/ -v

검증 범위
---------
1) `scripts/compute_meta_deltas.py` + `data/generated/meta-deltas.json`
   - TFT 덱 11종: 직전 스냅샷(data/meta-snapshots/tft-2026-12-26T1320.json) 대비 delta_place·delta_rank·trend.
   - LoL 증바람 챔피언 24명: 직전 스냅샷 없음 → trend="new" · delta_place=null · baseline_required=true.
   - hotfix_detected=false(패치 식별자 유지) · meta_shift_detected=true(덱 11개 변동) · changed_items[]·banner.
   - 추측 금지: LoL avg_place/delta_place 는 null, win_rate_before/games 이전값은 null.
2) `data/lol/synergy-counter-meta.json` — 빌드 AP/AD/탱 슬롯 · 상대 조합(탱커 다수/포킹) 대응 · 카운터 · 패치 배지.
3) `data/lol/daily-honey-champs.json` — 오늘의 꿀챔 상위 5명(편집 점수 순).
4) `data/game-data/silver-palace/district-time-clues.json` — 5대 구역 × 낮/황혼/심야(게임 내 시간 단서는 unverified).
5) `data/game-data/silver-palace/growth-roadmap-1-30.json` — Lv.1~30 활력·재화 순서 · 미확인 필드 unverified.
6) `data/games/arc-raiders/loadout-compare-v2.json` — 무기 26·로드아웃 6·맵 7 리소스 좌표 v2(좌표/POI는 null+unverified).
7) 문서 존재 · 신규 파일에 금지 문자열 없음 · 기존 113a Supabase 참조 수 불변에 영향 없음.

156-A 환경 호환(LoL 기준선 스냅샷): `data/meta-snapshots/lol-*.json` 실측에 따라 분기한다.
  · 스냅샷 as_of == 현재 lol-data dataChecked.date(또는 스냅샷 없음): 24명 new · previous_available:false ·
    baseline_required:true 불변식을 그대로 엄격 유지.
  · 스냅샷 as_of != 현재 dataChecked.date(통합 스택 실측: PR #268 이 2026-12-26 으로 올리고 PR #277 스냅샷은
    as_of 2026-12-15): previous_available:true · baseline_required:false · 스냅샷 파일 실존 · 24챔프 전 필드 동등
    (delta_rank·delta_tier 0 · trend same, avg_place·delta_place 는 None)을 검증.

160-A 자동 메타 동기화 호환(검증 분리):
  · `TestMetaDeltaEngine` = 스키마·불변식 검증(항상 실행) — 저장된 meta-deltas.json 이 *스스로 기록한*
    기준선(previous_source)과 현재 data/tft/meta.json · #lol-data 로부터 delta·trend·banner·changed_items 를
    파생해 대조한다. 기준선 스냅샷 파일이 새로 추가되거나 자동 메타 동기화(159-A 워크플로)가 TFT 기준일을
    옮겨도 계산 규칙만 맞으면 통과한다.
  · `TestMetaDeltaPinned20261226` = 고정 날짜(2026-12-26) 스냅샷 검증 — 현재 기준일이 2026-12-26T15:08:02+09:00
    인 저장본일 때만 실행하고, 기준일이 넘어가면 skip 한다(거짓 실패 방지).
  · `--check` 는 저장본 == 재계산 결과면 0(OK), 저장본이 현재 입력보다 낡았으면 1(FAIL) 인지만 계약으로 검사한다.

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TFT_META = ROOT / "data" / "tft" / "meta.json"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
ARC_HUB = ROOT / "site" / "extra" / "arc-raiders" / "index.html"
ARC_IMAGES = ROOT / "site" / "static" / "js" / "arc-hub-images.js"
SP_HUB = ROOT / "site" / "extra" / "silver-palace" / "index.html"
MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
FACTS = ROOT / "data" / "game-data" / "silver-palace" / "facts.json"
SP_EXPLORE_GUIDE = ROOT / "data" / "guides" / "silver-palace-district-exploration-guide.json"
SP_BEGINNER_GUIDE = ROOT / "data" / "guides" / "silver-palace-beginner-progression-guide.json"
SP_DAILY_GUIDE = ROOT / "data" / "guides" / "silver-palace-daily-vitality-farming-guide.json"
LOL_GUIDE = ROOT / "data" / "guides" / "lol-aram-mayhem-augment-guide.json"
ARC_SCHEMA = ROOT / "data" / "schemas" / "arc-raiders-v2.schema.json"

META_DELTAS = ROOT / "data" / "generated" / "meta-deltas.json"
TFT_PREV = ROOT / "data" / "meta-snapshots" / "tft-2026-12-26T1320.json"
SYNERGY = ROOT / "data" / "lol" / "synergy-counter-meta.json"
HONEY = ROOT / "data" / "lol" / "daily-honey-champs.json"
DISTRICT_CLUES = ROOT / "data" / "game-data" / "silver-palace" / "district-time-clues.json"
ROADMAP = ROOT / "data" / "game-data" / "silver-palace" / "growth-roadmap-1-30.json"
ARC_COMPARE = ROOT / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json"
DOC = ROOT / "docs" / "149a-meta-deltas-and-reference-data.md"
ENGINE = ROOT / "scripts" / "compute_meta_deltas.py"


def read_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def html_json(html_path: Path, script_id: str) -> dict:
    html = html_path.read_text(encoding="utf-8")
    m = re.search(rf'<script id="{script_id}"[^>]*>(.*?)</script>', html, re.S)
    assert m, f"{html_path.name} #{script_id} 블록 없음"
    return json.loads(m.group(1))


def load_engine():
    spec = importlib.util.spec_from_file_location("compute_meta_deltas_149a", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def deltas() -> dict:
    assert META_DELTAS.exists(), "data/generated/meta-deltas.json 이 없습니다"
    return read_json(META_DELTAS)


@pytest.fixture(scope="module")
def tft_meta() -> dict:
    return read_json(TFT_META)


@pytest.fixture(scope="module")
def lol() -> dict:
    return html_json(LOL_HUB, "lol-data")


@pytest.fixture(scope="module")
def arc() -> dict:
    return html_json(ARC_HUB, "arc-data")


@pytest.fixture(scope="module")
def missions() -> dict:
    return read_json(MISSIONS)


@pytest.fixture(scope="module")
def facts() -> dict:
    return read_json(FACTS)


@pytest.fixture(scope="module")
def synergy() -> dict:
    return read_json(SYNERGY)


@pytest.fixture(scope="module")
def honey() -> dict:
    return read_json(HONEY)


@pytest.fixture(scope="module")
def district_clues() -> dict:
    return read_json(DISTRICT_CLUES)


@pytest.fixture(scope="module")
def roadmap() -> dict:
    return read_json(ROADMAP)


@pytest.fixture(scope="module")
def arc_compare() -> dict:
    return read_json(ARC_COMPARE)


# =========================================================================== #
# 1. 패치 변동 델타 엔진
# =========================================================================== #
PINNED_TFT_AS_OF = "2026-12-26T15:08:02+09:00"


def recorded_previous(deltas: dict, game: str) -> tuple[dict | None, str | None]:
    """저장된 meta-deltas.json 이 스스로 기록한 직전 스냅샷(previous_source)을 읽는다.

    160-A 자동 메타 동기화 호환: 디스크의 가장 최근 스냅샷(find_previous)이 아니라 저장본의
    기준선 기록으로 검증해야, 기준선 스냅샷 파일이 나중에 추가되거나(예: 158-A 재생성 전) /
    자동 동기화가 meta.json 을 갱신해 기준일이 움직여도 tests 가 거짓 실패하지 않는다.
    """
    src = ((deltas.get("baseline_status") or {}).get(game) or {}).get("previous_source")
    if not src:
        return None, None
    path = ROOT / src
    if not path.exists():
        return None, src
    return read_json(path), src


@pytest.fixture(scope="module")
def pinned_deltas(deltas):
    """고정 날짜(2026-12-26) 스냅샷 검증 전용 — 현재 기준일이 다르면 skip (160-A)."""
    if (deltas.get("banner") or {}).get("as_of") != PINNED_TFT_AS_OF:
        pytest.skip("고정 날짜 스냅샷(2026-12-26)이 아님 — 현재 기준일 "
                    f"{deltas.get('banner', {}).get('as_of')} · 자동 메타 동기화 호환(160-A)")
    return deltas


# =========================================================================== #
# 1. 패치 변동 델타 엔진 — 스키마·불변식 (항상 실행 · 현재 데이터 기준 동적)
#    고정 날짜(2026-12-26) 스냅샷 검증은 아래 TestMetaDeltaPinned20261226 에 분리 (160-A)
# =========================================================================== #
class TestMetaDeltaEngine:
    def test_engine_exists_and_build_is_deterministic(self):
        assert ENGINE.exists()
        mod = load_engine()
        from datetime import datetime
        now = datetime.fromisoformat("2026-12-27T09:00:00+09:00")
        first = mod.build_payload(now)
        second = mod.build_payload(now)
        assert first == second
        assert first["generated_at"] == "2026-12-27T09:00:00+09:00"

    def test_engine_cli_check_matches_stored_vs_recomputed(self, deltas):
        """--check 계약: 저장본 == 재계산 결과면 0(OK), 저장본이 현재 입력보다 낡았으면 1(FAIL)."""
        mod = load_engine()
        from datetime import datetime
        again = mod.build_payload(datetime.fromisoformat(deltas["generated_at"]))
        a = dict(again)
        b = dict(deltas)
        a.pop("generated_at", None)
        b.pop("generated_at", None)
        proc = subprocess.run([sys.executable, str(ENGINE), "--check"], cwd=str(ROOT),
                              capture_output=True, text=True)
        if a == b:
            assert proc.returncode == 0, proc.stdout + proc.stderr
            assert "OK" in proc.stdout
        else:
            # 기준선 스냅샷 파일이 나중에 추가된 직후처럼 저장본이 낡은 상태 — --check 는 정직하게 FAIL
            assert proc.returncode == 1, proc.stdout + proc.stderr
            assert "FAIL" in proc.stdout

    def test_top_level_schema_and_banner_invariants(self, deltas):
        assert deltas["schema_version"] == "1.0"
        assert deltas["generator"] == "scripts/compute_meta_deltas.py"
        assert set(deltas["games"].keys()) == {"tft", "lol"}
        assert set(deltas["rules"]["trend_values"]) == {"up", "down", "new", "same"}
        assert deltas["rules"]["delta_place_threshold"] == 0.01
        assert isinstance(deltas["hotfix_detected"], bool)
        assert deltas["hotfix_detected"] == bool(deltas["patch_changes"])
        assert isinstance(deltas["meta_shift_detected"], bool)
        assert deltas["meta_shift_detected"] == bool(deltas["changed_items"])

        b = deltas["banner"]
        changed = deltas["changed_items"]
        assert b["show"] == (deltas["hotfix_detected"] or deltas["meta_shift_detected"])
        assert b["changed_count"] == len(changed)
        assert b["up"] == sum(1 for i in changed if i["trend"] == "up")
        assert b["down"] == sum(1 for i in changed if i["trend"] == "down")
        assert b["new"] == sum(1 for i in changed if i["trend"] == "new")
        if deltas["hotfix_detected"]:
            assert b["kind"] == "hotfix"
        elif deltas["meta_shift_detected"]:
            assert b["kind"] == "meta_shift"
            assert "TFT 덱" in b["headline"] or "LoL 챔피언" in b["headline"]
        else:
            assert b["kind"] == "none" and b["headline"] == "변동 없음"
        assert b["as_of"] == deltas["games"]["tft"]["as_of"]
        assert b["baseline_as_of"] == deltas["baseline_status"]["tft"]["previous_as_of"]
        assert b["baseline_as_of"] == deltas["games"]["tft"]["previous_as_of"]

        # 저장본의 기준선 경로는 sources · baseline_status · games 세 곳에서 같아야 한다
        tft = deltas["baseline_status"]["tft"]
        lol = deltas["baseline_status"]["lol"]
        assert deltas["sources"]["previous_tft"] == tft["previous_source"] == deltas["games"]["tft"]["previous_source"]
        assert deltas["sources"]["previous_lol"] == lol["previous_source"] == deltas["games"]["lol"]["previous_source"]
        assert tft["previous_available"] is (tft["previous_source"] is not None)
        assert tft["baseline_required"] is (tft["previous_source"] is None)
        assert lol["previous_available"] is (lol["previous_source"] is not None)
        assert lol["baseline_required"] is (lol["previous_source"] is None)
        # 스냅샷 파일 목록: 기록된 파일은 모두 디스크에 실존하고, 기준선 파일은 목록에 들어 있다.
        # (목록 == 디스크 전체를 강제하면 기준선 스냅샷 파일이 나중에 추가된 직후 거짓 실패한다)
        for name in (tft.get("snapshot_files") or []) + (lol.get("snapshot_files") or []):
            assert (ROOT / name).exists(), name
        if tft["previous_source"]:
            assert tft["previous_source"] in tft["snapshot_files"]
        if lol["previous_source"]:
            assert lol["previous_source"] in lol["snapshot_files"]

    def test_tft_items_match_source_and_recorded_baseline(self, deltas, tft_meta):
        meta_by_id = {d["id"]: d for d in tft_meta["decks"]}
        g = deltas["games"]["tft"]
        items = g["items"]
        assert [i["id"] for i in items] == [d["id"] for d in tft_meta["decks"]]
        assert len(items) == 11 and g["item_count"] == 11
        assert g["as_of"] == tft_meta["updated_at"]
        assert g["meta_checked"] == tft_meta["meta_checked"]
        prev, prev_src = recorded_previous(deltas, "tft")
        assert prev is not None, "TFT 직전 스냅샷 기록 경로를 읽지 못했습니다"
        assert prev_src == g["previous_source"]
        assert prev.get("as_of") == g["previous_as_of"] == deltas["banner"]["baseline_as_of"]
        mod = load_engine()
        prev_by_id = {d["id"]: d for d in prev["decks"]}
        prev_rank = mod.rank_tft(list(prev["decks"]))
        for it in items:
            src = meta_by_id[it["id"]]
            assert it["avg_place"] == src["stats"]["avg_place"]
            assert it["tier"] == src["tier"]
            assert it["top4_rate"] == src["stats"]["top4_rate"]
            assert it["pick_rate"] == src["stats"]["pick_rate"]
            assert it["win_rate"] == src["stats"]["win_rate"]
            assert it["games"] == src["stats"]["games"]
            p = prev_by_id[it["id"]]
            # delta_place = 현재 − 직전 (음수 = 개선)
            assert it["delta_place"] == round(src["stats"]["avg_place"] - p["avg_place"], 2)
            assert it["avg_place_before"] == p["avg_place"]
            assert it["tier_before"] == p["tier"]
            assert it["baseline_required"] is False
            assert it["trend"] in {"up", "down", "new", "same"}
            # delta_rank = 직전 순위 − 현재 순위
            assert it["rank_before"] == prev_rank[it["id"]]
            assert it["delta_rank"] == it["rank_before"] - it["rank"]
            assert it["delta_tier"] == (mod.TFT_TIER_SCORE.get(it["tier"], 0)
                                        - mod.TFT_TIER_SCORE.get(p["tier"], 0))
            assert it["trend"] == mod._trend_tft(it["delta_place"], it["delta_rank"], it["delta_tier"])
            # win_rate·games 직전값은 기록이 없어 null (추정 금지)
            assert p["win_rate"] is None and p["games"] is None
            assert it["win_rate_before"] is None
            assert it["changed"] == (bool(it["changed_fields"]) or it["trend"] != "same")
            if it["changed"]:
                assert it["summary"]
            if it["delta_rank"] == 0:
                assert "rank" not in it["changed_fields"]

    def test_tft_trend_counts_consistent(self, deltas):
        items = deltas["games"]["tft"]["items"]
        counts = {"up": 0, "down": 0, "new": 0, "same": 0}
        for it in items:
            counts[it["trend"]] += 1
        assert deltas["games"]["tft"]["trend_counts"] == counts

    def test_tft_rank_order_rule(self, deltas):
        items = deltas["games"]["tft"]["items"]
        ordered = sorted(items, key=lambda i: (i["avg_place"], -(i["top4_rate"] or 0), i["id"]))
        assert [i["id"] for i in ordered] == [i["id"] for i in sorted(items, key=lambda x: x["rank"])]
        assert sorted(i["rank"] for i in items) == list(range(1, 12))

    def test_lol_items_match_source_and_recorded_baseline(self, deltas, lol):
        g = deltas["games"]["lol"]
        assert len(g["items"]) == 24 and g["item_count"] == 24
        assert [i["id"] for i in g["items"]] == [c["id"] for c in lol["champs"]]
        prev, prev_src = recorded_previous(deltas, "lol")
        assert g["previous_source"] == prev_src
        mod = load_engine()
        hub_by = {c["id"]: c for c in lol["champs"]}
        score = {"S+": 3, "S": 2, "A": 1, "B": 0}
        if prev_src is None:
            # 기준선 미사용 — 24명 new 불변식 엄격 유지
            assert g["baseline_required"] is True
            assert g["previous_as_of"] is None
            assert g["trend_counts"] == {"up": 0, "down": 0, "new": 24, "same": 0}
            for it in g["items"]:
                assert it["trend"] == "new"
                assert it["baseline_required"] is True
                assert it["delta_place"] is None and it["avg_place"] is None
                assert it["delta_rank"] is None and it["rank_before"] is None
                assert it["delta_tier"] is None and it["tier_before"] is None
                assert it["changed"] is False
                assert "baseline" in it["note"]
                # 현재 허브와의 일치(티어·대표 증강·파생 순위)는 기준선 유무와 무관하게 지킨다
                src = hub_by[it["id"]]
                assert it["tier"] == src["tier"] and it["tier_score"] == score[src["tier"]]
                assert it["best_augment"] == src["bestAug"]
                assert it["best_augment_score"] == src["augScores"][src["bestAug"]]
        else:
            assert prev is not None
            assert g["baseline_required"] is False
            assert prev.get("as_of") == g["previous_as_of"]
            snap_by = {c["id"]: c for c in prev["champs"]}
            assert len(snap_by) == 24
            prev_rank = mod.rank_lol(list(snap_by.values()))
            counts = {"up": 0, "down": 0, "new": 0, "same": 0}
            for it in g["items"]:
                p = snap_by[it["id"]]
                src = hub_by[it["id"]]
                exp_tier_score = score[src["tier"]]
                assert it["tier"] == src["tier"]
                assert it["tier_before"] == p["tier"]
                assert it["tier_score"] == exp_tier_score
                assert it["best_augment"] == src["bestAug"]
                assert it["best_augment_score"] == src["augScores"][src["bestAug"]]
                assert it["rank_before"] == prev_rank[it["id"]]
                assert it["delta_rank"] == it["rank_before"] - it["derived_rank"]
                assert it["delta_tier"] == exp_tier_score - p["tier_score"]
                assert it["trend"] == mod._trend_lol(it["delta_rank"], it["delta_tier"])
                assert it["avg_place"] is None and it["delta_place"] is None  # 평균 등수 추측 금지
                assert it["baseline_required"] is False
                assert it["changed"] == (bool(it["changed_fields"]) or it["trend"] != "same")
                counts[it["trend"]] += 1
            assert g["trend_counts"] == counts
        assert len({i["derived_rank"] for i in g["items"]}) == 24
        assert sorted(i["derived_rank"] for i in g["items"]) == list(range(1, 25))
        top = min(g["items"], key=lambda i: i["derived_rank"])
        assert top["id"] == "Brand" and top["tier"] == "S+"
        # 편집 티어가 본관 순위보다 먼저 — A 티어가 S 티어보다 위로 갈 수 없다
        max_s = max(i["derived_rank"] for i in g["items"] if i["tier"] == "S+")
        min_a = min(i["derived_rank"] for i in g["items"] if i["tier"] == "A")
        assert max_s < min_a

    def test_lol_tier_score_matches_hub(self, deltas, lol):
        score = {"S+": 3, "S": 2, "A": 1}
        hub = {c["id"]: c for c in lol["champs"]}
        for it in deltas["games"]["lol"]["items"]:
            c = hub[it["id"]]
            assert it["tier"] == c["tier"]
            assert it["tier_score"] == score[c["tier"]]
            assert it["best_augment"] == c["bestAug"]
            assert it["best_augment_score"] == c["augScores"][c["bestAug"]]
            assert it["name"] == c["name"] and it["role"] == c["role"]

    def test_changed_items_match_game_items(self, deltas):
        changed = deltas["changed_items"]
        by_key = {}
        for game in ("tft", "lol"):
            for it in deltas["games"][game]["items"]:
                by_key[(game, it["id"])] = it
        assert {(c["game"], c["id"]) for c in changed} == {k for k, it in by_key.items() if it["changed"]}
        for c in changed:
            src = by_key[(c["game"], c["id"])]
            assert c["type"] == ("deck" if c["game"] == "tft" else "champion")
            assert c["name"] == src["name"]
            assert c["trend"] == src["trend"]
            assert c["delta_place"] == src["delta_place"]
            assert c["delta_rank"] == src["delta_rank"]
            assert c["tier_after"] == src["tier"]
            assert c["tier_before"] == src.get("tier_before")
            assert c["changed_fields"] == src["changed_fields"]
            assert c["summary"] == src["summary"]
            assert c["summary"] and c["changed_fields"]
            assert c["trend"] in {"up", "down", "new", "same"}

    def test_previous_snapshot_archive_is_honest(self):
        prev = read_json(TFT_PREV)
        assert prev["game"] == "tft" and prev["kind"] == "previous-snapshot"
        assert prev["as_of"] == "2026-12-26T13:20:08+09:00"
        assert prev["patch_version"] == "19.2" and prev["patch_label"] == "19.2b"
        assert prev["provenance"]["kind"] == "reconstructed-from-recorded-diff"
        assert prev["provenance"]["source_commit"] == "060659c"
        assert len(prev["decks"]) == 11
        by = {d["id"]: d for d in prev["decks"]}
        # 기록된 before 값 그대로 — 지어낸 값이 없는지 대표 표본 확인
        assert by["ashe"]["avg_place"] == 4.14
        assert by["ahri"]["avg_place"] == 4.40
        assert by["draven"]["tier"] == "A" and by["morde"]["tier"] == "S"
        for d in prev["decks"]:
            assert d["win_rate"] is None and d["games"] is None

    def test_engine_pure_functions(self):
        mod = load_engine()
        decks = [
            {"id": "a", "avg_place": 4.0, "top4_rate": 0.6, "tier": "S"},
            {"id": "b", "avg_place": 4.2, "top4_rate": 0.55, "tier": "S"},
            {"id": "c", "avg_place": 4.2, "top4_rate": 0.50, "tier": "A"},
        ]
        ranks = mod.rank_tft(decks)
        assert ranks == {"a": 1, "b": 2, "c": 3}
        assert mod._trend_tft(-0.02, 0, 0) == "up"
        assert mod._trend_tft(0.02, 0, 0) == "down"
        assert mod._trend_tft(0.0, 2, 0) == "up"
        assert mod._trend_tft(0.0, -2, 0) == "down"
        assert mod._trend_tft(0.0, 0, 1) == "up"
        assert mod._trend_tft(0.0, 0, 0) == "same"
        assert mod._trend_lol(1, 0) == "up"
        assert mod._trend_lol(-1, 0) == "down"
        assert mod._trend_lol(0, 0) == "same"
        # 직전 스냅샷 없는 항목은 new / baseline_required
        cur = {"id": "x", "name": "X", "tier": "A", "avg_place": 4.5, "top4_rate": 0.5,
               "win_rate": None, "pick_rate": 0.01, "games": 10, "comp_id": None, "confidence": None, "provisional": False}
        item = mod._tft_item(cur, None, 1, None)
        assert item["trend"] == "new" and item["baseline_required"] is True and item["delta_place"] is None
        assert item["delta_rank"] is None and item["changed"] is False


# =========================================================================== #
# 1-b. 고정 날짜 스냅샷(2026-12-26) 검증 — 현재 기준일이 2026-12-26 일 때만 (160-A)
#      자동 메타 동기화로 기준일이 넘어가면 이 클래스만 skip 되고 위 불변식은 계속 돈다.
# =========================================================================== #
class TestMetaDeltaPinned20261226:
    def test_pinned_banner_and_counts(self, pinned_deltas):
        deltas = pinned_deltas
        b = deltas["banner"]
        lol_prev = deltas["baseline_status"]["lol"]["previous_source"]
        assert b["show"] is True and b["kind"] == "meta_shift"
        assert b["changed_count"] == 11
        assert b["up"] == 3 and b["down"] == 6 and b["new"] == 0
        assert "TFT" in b["headline"]
        assert "19.2b" in b["subline"] and "유지" in b["subline"]
        if lol_prev is None:
            # 기준선 미사용 시점의 저장본 — LoL baseline_required 안내 유지
            assert "baseline_required" in b["subline"]
        else:
            # 기준선 스냅샷이 채택된 저장본 — 안내 없음
            assert "baseline_required" not in b["subline"]
        assert b["as_of"] == "2026-12-26T15:08:02+09:00"
        assert b["baseline_as_of"] == "2026-12-26T13:20:08+09:00"
        assert deltas["hotfix_detected"] is False and deltas["patch_changes"] == []
        assert deltas["meta_shift_detected"] is True

    def test_pinned_tft_trend_counts_and_specific_moves(self, pinned_deltas):
        deltas = pinned_deltas
        items = {i["id"]: i for i in deltas["games"]["tft"]["items"]}
        assert deltas["games"]["tft"]["trend_counts"] == {"up": 3, "down": 6, "new": 0, "same": 2}
        assert {k for k, v in items.items() if v["trend"] == "up"} == {"qiyana", "draven", "viego"}
        assert {k for k, v in items.items() if v["trend"] == "down"} == {"ashe", "jhin", "kayle", "morde", "ahri", "vayne"}
        assert {k for k, v in items.items() if v["trend"] == "same"} == {"jax", "malzahar"}

        draven = items["draven"]
        assert draven["tier"] == "S" and draven["tier_before"] == "A"
        assert draven["delta_place"] == -0.04 and draven["delta_rank"] == 3
        assert draven["trend"] == "up"
        assert draven["summary"] == "평균 4.30 → 4.26 (▲0.04) · 6위 → 3위 · A → S"

        morde = items["morde"]
        assert morde["tier"] == "A" and morde["tier_before"] == "S"
        assert morde["delta_place"] == 0.07 and morde["delta_rank"] == -2
        assert morde["trend"] == "down"

        ahri = items["ahri"]
        assert ahri["delta_place"] == 0.36 and ahri["trend"] == "down"

        # 순위는 평균 등수 오름차순 — 1위 ashe(4.17) · qiyana 는 4위→2위
        assert items["ashe"]["rank"] == 1
        assert items["qiyana"]["rank"] == 2
        assert items["qiyana"]["rank_before"] == 4

    def test_pinned_changed_items_and_tier_swaps(self, pinned_deltas):
        changed = pinned_deltas["changed_items"]
        assert all(c["game"] == "tft" and c["type"] == "deck" for c in changed)
        ids = [c["id"] for c in changed]
        assert "draven" in ids and "morde" in ids
        swaps = [c for c in changed if c["tier_before"] != c["tier_after"]]
        assert {(c["id"], c["tier_before"], c["tier_after"]) for c in swaps} == {
            ("draven", "A", "S"), ("morde", "S", "A")}

    def test_pinned_tft_baseline_provenance(self, pinned_deltas):
        bs = pinned_deltas["baseline_status"]["tft"]
        assert bs["previous_available"] is True
        assert bs["baseline_required"] is False
        assert bs["previous_source"] == "data/meta-snapshots/tft-2026-12-26T1320.json"
        assert bs["previous_provenance"]["source_commit"] == "060659c"
        assert "data/meta-snapshots/tft-2026-12-26T1320.json" in bs["snapshot_files"]


# =========================================================================== #
# 2. LoL 증바람 카운터 · 상황별 빌드 정규화
# =========================================================================== #
class TestLoLSynergyCounterMeta:
    def test_header(self, synergy, lol):
        assert synergy["schema_version"] == "1.0"
        assert synergy["game"] == "lol" and synergy["mode"] == "aram-mayhem"
        assert synergy["patch"] == lol["dataChecked"]["patch"] == "26.24"
        assert synergy["ddragon_version"] == lol["version"] == "16.24.1"
        # 156-A 환경 호환: source 단독 2026-12-15 · PR #268(140-D LoL 최신화) 병합 후 2026-12-26 — 둘 다 허용(patch 26.24 일치는 위에서 유지)
        assert synergy["data_checked"] in {"2026-12-15", "2026-12-26"}
        assert lol["dataChecked"]["date"] in {"2026-12-15", "2026-12-26"}
        assert synergy["editorial"] is True
        assert synergy["status"] == "normalized-draft"
        assert [s["id"] for s in synergy["slot_defs"]] == ["ap", "ad", "tank"]
        assert synergy["source"]["champion_count"] == 24
        assert synergy["source"]["hub"] == "site/extra/lol/index.html#lol-data"

    def test_all_champions_in_hub_order(self, synergy, lol):
        assert [c["id"] for c in synergy["champions"]] == [c["id"] for c in lol["champs"]]
        assert len(synergy["champions"]) == 24

    def test_builds_match_source_exactly(self, synergy, lol):
        hub = {c["id"]: c for c in lol["champs"]}
        for c in synergy["champions"]:
            src = hub[c["id"]]
            assert set(c["builds"].keys()) == {"base", "jewel", "haste"}
            for key, b in c["builds"].items():
                sb = src["builds"][key]
                assert b["build_key"] == key
                assert b["label"] == sb["label"]
                assert [i["name"] for i in b["items"]] == [i["name"] for i in sb["items"]]
                assert [i["img"] for i in b["items"]] == [i["img"] for i in sb["items"]]
                assert b["class"] in {"ap", "ad", "tank", "util", "hybrid"}
                assert b["class_basis"].startswith(("label-keyword:", "item-class-majority:"))

    def test_slots_are_valid_and_consistent(self, synergy):
        filled = {"ap": 0, "ad": 0, "tank": 0}
        missing = 0
        for c in synergy["champions"]:
            assert set(c["slots"].keys()) == {"ap", "ad", "tank"}
            for slot, s in c["slots"].items():
                assert s["status"] in {"verified", "derived", "unverified"}
                if s["build_key"] is not None:
                    assert s["build_key"] in c["builds"]
                    filled[slot] += 1
                    b = c["builds"][s["build_key"]]
                    if s["status"] == "verified":
                        assert s["mixed"] is False
                        assert b["class"] == slot, (c["id"], slot, b["class"])
                    elif s["status"] == "derived":
                        assert s["mixed"] is True
                        assert b["class"] == "hybrid"
                        assert s.get("note")
                else:
                    assert s["status"] == "unverified"
                    assert s["mixed"] is False
                    assert s.get("note")
                    missing += 1
        assert filled == {"ap": 17, "ad": 12, "tank": 7}
        assert missing == 36
        assert synergy["summary"]["slots_filled"] == filled
        assert synergy["summary"]["slots_missing_count"] == missing
        assert len(synergy["summary"]["slots_missing"]) == missing

    def test_slot_examples(self, synergy):
        by = {c["id"]: c for c in synergy["champions"]}
        # Ashe: AD=base, AP=haste, 탱 없음
        ashe = by["Ashe"]["slots"]
        assert ashe["ad"]["build_key"] == "base" and ashe["ap"]["build_key"] == "haste"
        assert ashe["tank"]["build_key"] is None and ashe["tank"]["status"] == "unverified"
        # Malphite: 탱=base, AP=jewel
        mal = by["Malphite"]["slots"]
        assert mal["tank"]["build_key"] == "base" and mal["ap"]["build_key"] == "jewel"
        # Kaisa: 하이브리드 base 를 AD 슬롯에 mixed 로
        kaisa = by["Kaisa"]["slots"]
        assert kaisa["ad"]["build_key"] == "base" and kaisa["ad"]["mixed"] is True
        assert kaisa["ad"]["status"] == "derived"
        assert by["Kaisa"]["builds"]["base"]["class"] == "hybrid"
        # Sona: util base 는 AP/AD/탱 슬롯에 안 넣고 jewel(딜소나)=AP
        sona = by["Sona"]
        assert sona["builds"]["base"]["class"] == "util"
        assert sona["slots"]["ap"]["build_key"] == "jewel"

    def test_vs_comp_tank_heavy(self, synergy, lol):
        hub = {c["id"]: c for c in lol["champs"]}
        verified = unverified = 0
        for c in synergy["champions"]:
            vs = c["vs_comp"]["tank_heavy"]
            situ = {s["when"]: s["item"]["name"] for s in hub[c["id"]].get("situational") or []}
            if vs["status"] == "verified":
                verified += 1
                assert vs["items"] and vs["tip"]
                for it in vs["items"]:
                    assert it["when"] in {"상대 탱커가 많을 때", "마법 저항이 높을 때"}
                    assert situ[it["when"]] == it["name"]
                assert set(vs["when"]) == {it["when"] for it in vs["items"]}
            else:
                unverified += 1
                assert vs["status"] == "unverified"
                assert vs["items"] == [] and vs["tip"] is None and vs.get("note")
            # 데이터에 '상대 탱커가 많을 때'/'마법 저항이 높을 때' 가 있는데 unverified 일 수 없다
            has = bool({"상대 탱커가 많을 때", "마법 저항이 높을 때"} & set(situ))
            assert (vs["status"] == "verified") == has
        assert (verified, unverified) == (19, 5)
        assert synergy["summary"]["vs_tank_heavy"] == {"verified": 19, "unverified": 5}
        comp = synergy["opponent_comps"]["tank_heavy"]
        assert comp["label"] == "탱커 다수"
        assert comp["status"] == "partial"
        assert comp["champions_with_data"] == 19 and comp["champions_without_data"] == 5
        assert [m["id"] for m in comp["members_in_pool"]] == ["Malphite", "DrMundo", "Amumu"]
        assert "거인 학살자" in comp["general_tip"]

    def test_vs_comp_poke(self, synergy, lol):
        hub = {c["id"]: c for c in lol["champs"]}
        poke_ids = set(synergy["summary"]["poke_member_ids"])
        assert poke_ids == {"Ashe", "Caitlyn", "Jayce", "Seraphine", "Varus", "Ziggs"}
        verified = unverified = 0
        for c in synergy["champions"]:
            vs = c["vs_comp"]["poke"]
            hard_ids = [h["id"] for h in hub[c["id"]]["counters"]["hard"]]
            situ_whens = {s["when"]: s["item"]["name"] for s in hub[c["id"]].get("situational") or []}
            if vs["status"] == "verified":
                verified += 1
                assert vs["tip"]
                for h in vs["hard_counters_among_poke"]:
                    assert h["id"] in poke_ids and h["id"] in hard_ids
                for it in vs["anti_magic_items"]:
                    assert it["when"] in {"주문 보호막이 필요할 때", "마법 폭딜이 셀 때"}
                    assert situ_whens[it["when"]] == it["name"]
                assert vs["hard_counters_among_poke"] or vs["anti_magic_items"]
            else:
                unverified += 1
                assert vs["status"] == "unverified"
                assert vs["hard_counters_among_poke"] == [] and vs["anti_magic_items"] == []
                assert vs["tip"] is None and vs.get("note")
            has = any(h in poke_ids for h in hard_ids) or bool({"주문 보호막이 필요할 때", "마법 폭딜이 셀 때"} & set(situ_whens))
            assert (vs["status"] == "verified") == has
        assert (verified, unverified) == (12, 12)
        assert synergy["summary"]["vs_poke"] == {"verified": 12, "unverified": 12}
        comp = synergy["opponent_comps"]["poke"]
        assert comp["label"] == "포킹 조합" and comp["status"] == "partial"
        assert comp["champions_with_data"] == 12 and comp["champions_without_data"] == 12
        assert "포킹형" in comp["general_tip_source"]

    def test_counters_match_source(self, synergy, lol):
        hub = {c["id"]: c for c in lol["champs"]}
        name_by = {c["id"]: c["name"] for c in lol["champs"]}
        for c in synergy["champions"]:
            for kind in ("hard", "easy"):
                got = c["counters"][kind]
                want = hub[c["id"]]["counters"][kind]
                assert [g["id"] for g in got] == [w["id"] for w in want]
                assert [g["why"] for g in got] == [w["why"] for w in want]
                assert [g["name"] for g in got] == [name_by[w["id"]] for w in want]

    def test_patch_badge_mirrors_meta_deltas(self, synergy, deltas, lol):
        # 160-A: synergy 패치 배지는 저장본의 기준선 기록(previous_source)에 따라 기준선 유무를 판정한다.
        d = {i["id"]: i for i in deltas["games"]["lol"]["items"]}
        recorded_prev = deltas["games"]["lol"]["previous_source"]
        for c in synergy["champions"]:
            b = c["patch_badge"]
            src = d[c["id"]]
            # 파생 순위·패치 식별자·추측 금지(delta_place None)는 두 상태 모두 일치해야 한다.
            assert b["derived_rank"] == src["derived_rank"]
            assert b["patch"] == "26.24"
            assert b["delta_place"] == src["delta_place"] is None
            # 149-A synergy 스냅샷은 기준선 미사용 시점에 작성 — 배지는 new/baseline_required 로 남는다.
            assert b["trend"] == "new" and b["baseline_required"] is True and b["delta_rank"] is None
            if recorded_prev is None:
                assert src["trend"] == "new" and src["baseline_required"] is True
                assert src["delta_rank"] is None
            else:
                assert src["baseline_required"] is False
                assert src["delta_rank"] == src["rank_before"] - src["derived_rank"]
                assert src["trend"] in {"up", "down", "same"}
        assert synergy["summary"]["all_champions_baseline_required"] is True

    def test_info_fields_match_hub(self, synergy, lol):
        hub = {c["id"]: c for c in lol["champs"]}
        for c in synergy["champions"]:
            s = hub[c["id"]]
            assert c["name"] == s["name"] and c["role"] == s["role"] and c["tier"] == s["tier"]
            assert c["best_augment"] == s["bestAug"]
            assert c["best_augment_score"] == s["augScores"][s["bestAug"]]
            assert c["tier_score"] == {"S+": 3, "S": 2, "A": 1}[s["tier"]]

    def test_general_tip_sources_exist(self, synergy):
        guide = read_json(LOL_GUIDE)
        guide_text = json.dumps(guide, ensure_ascii=False)
        assert synergy["opponent_comps"]["tank_heavy"]["general_tip"] in guide_text
        hub_html = LOL_HUB.read_text(encoding="utf-8")
        assert synergy["opponent_comps"]["poke"]["general_tip"] in hub_html


# =========================================================================== #
# 3. 오늘의 꿀챔
# =========================================================================== #
class TestDailyHoneyChamps:
    def test_structure_and_ranking(self, honey, lol):
        assert honey["game"] == "lol" and honey["patch"] == "26.24"
        assert honey["editorial"] is True
        assert honey["basis_date"] == "2026-12-26"
        assert len(honey["ranking"]) == 24
        assert [r["rank"] for r in honey["ranking"]] == list(range(1, 25))
        scores = [r["score"] for r in honey["ranking"]]
        assert scores == sorted(scores, reverse=True)
        hub = {c["id"]: c for c in lol["champs"]}
        for r in honey["ranking"]:
            c = hub[r["id"]]
            assert r["tier"] == c["tier"]
            assert r["tier_score"] == {"S+": 3, "S": 2, "A": 1}[c["tier"]]
            assert r["best_augment"] == c["bestAug"]
            assert r["best_augment_score"] == c["augScores"][c["bestAug"]]
            assert r["score"] == r["tier_score"] * 100 + r["best_augment_score"]

    def test_today_and_alternates(self, honey, lol):
        assert len(honey["today"]) == 5 and len(honey["alternates"]) == 5
        assert [x["id"] for x in honey["today"]] == [r["id"] for r in honey["ranking"][:5]]
        assert [x["id"] for x in honey["alternates"]] == [r["id"] for r in honey["ranking"][5:10]]
        assert [x["id"] for x in honey["today"]] == ["Brand", "Jinx", "Ashe", "MissFortune", "Seraphine"]
        assert all(x["tier"] == "S+" for x in honey["today"])
        hub = {c["id"]: c for c in lol["champs"]}
        for x in honey["today"] + honey["alternates"]:
            c = hub[x["id"]]
            assert x["why"] == (c.get("augWhy") or {}).get(c["bestAug"])
            assert x["mayhem_tip"] == c.get("mayhemTip")
            assert x["status"] == "verified"
            assert x["build_labels"] == {k: v["label"] for k, v in c["builds"].items() if v}


# =========================================================================== #
# 4. 실버 팰리스 5대 구역 시간대별 단서
# =========================================================================== #
class TestSilverPalaceDistrictTimeClues:
    def test_top_level(self, district_clues):
        d = district_clues
        assert d["schema_version"] == "1.0" and d["game"] == "silver-palace"
        assert d["game_version"] == "1.0"
        assert d["status"] == "partial"
        assert [s["id"] for s in d["time_slots"]] == ["day", "dusk", "night"]
        assert [s["label"] for s in d["time_slots"]] == ["낮", "황혼", "심야"]
        assert [s["icon"] for s in d["time_slots"]] == ["☀️", "🌇", "🌙"]
        assert len(d["districts"]) == 5
        # 허브 전술 맵과 같은 시간대 버킷 근거(게임 내 시간 제한 아님)
        for s in d["time_slots"]:
            assert s["in_game_time_gate"]["status"] == "unverified"
        for dist in d["districts"]:
            assert dist["time_assignment"]["basis"] == "relative-route-order"
            assert dist["time_assignment"]["in_game_time_limit"] is False

    def test_districts_match_sources(self, district_clues, missions):
        rows = {r["slug"]: r for r in missions["rows"]}
        guide = read_json(SP_EXPLORE_GUIDE)
        table = None
        for sec in guide["sections"]:
            for b in sec["blocks"]:
                if b.get("type") == "table" and isinstance(b["head"][0], dict) and b["head"][0].get("ko") == "구역":
                    table = b["rows"]
        assert table is not None
        by_name = {r[0]["ko"]: r for r in table}
        idx = rows["silvernia-district-index"]
        top5 = []
        for part in idx["steps"][0].split("·"):
            name, count = part.strip().rsplit(" ", 1)
            top5.append((name.strip(), int(count.replace(",", ""))))
        assert len(top5) == 5

        for i, dist in enumerate(district_clues["districts"]):
            name, crystals = top5[i]
            assert dist["name"] == name
            assert dist["rank"] == i + 1
            assert dist["crystals"] == crystals
            row = by_name[name]
            assert dist["crystals"] == int(row[1])
            assert dist["chests"] == int(row[2])
            assert dist["puzzles"] == int(row[3])
            assert dist["fights"] == int(row[4])
            assert dist["lost_packages"] == int(row[5])
            assert dist["name_en"] == row[0]["en"]
            assert dist["bucket_label"] in {"긴 동선", "보통", "짧게 마무리"}

    def test_time_slot_totals(self, district_clues):
        slots = {s["id"]: s for s in district_clues["time_slots"]}
        assert slots["day"]["districts"] == ["central-toroid", "first-crown"]
        assert slots["dusk"]["districts"] == ["felix", "north-church"]
        assert slots["night"]["districts"] == ["meadow"]
        assert slots["day"]["crystals"] == 1170 and slots["dusk"]["crystals"] == 1105 and slots["night"]["crystals"] == 545
        assert sum(s["crystals"] for s in slots.values()) == 600 + 570 + 560 + 545 + 545
        assert slots["day"]["route_bucket"] == "long" and slots["dusk"]["route_bucket"] == "mid" and slots["night"]["route_bucket"] == "short"

    def test_times_unverified_honesty(self, district_clues):
        cells = 0
        for dist in district_clues["districts"]:
            assert set(dist["times"].keys()) == {"day", "dusk", "night"}
            defaults = [k for k, v in dist["times"].items() if v["is_default_slot"]]
            assert defaults == [dist["time_slot"]]
            for k, t in dist["times"].items():
                cells += 1
                assert t["status"] == "unverified"
                assert t["in_game_clue"] is None
                assert "확인되지 않았" in t["note"]
                assert t["slot"] == k and t["label"] in {"낮", "황혼", "심야"}
        assert cells == 15
        assert district_clues["summary"]["unverified_time_cells"] == 15

    def test_bottleneck_mission_refs_and_shared(self, district_clues, missions):
        rows = {r["slug"]: r for r in missions["rows"]}
        assert len(rows) == 52
        used = set()
        for dist in district_clues["districts"]:
            assert dist["bottleneck_missions"], dist["id"]
            for m in dist["bottleneck_missions"]:
                src = rows[m["slug"]]
                assert src["status"] == "published"
                assert m["title"] == src["title"] and m["next_action"] == src["next_action"]
                assert m["status"] == "verified" and m["verified_at"] == src["verified_at"]
                used.add(m["slug"])
        # 4개 금고 임무가 5대 구역 병목으로 연결(lockbox-early-four 는 펠릭스·메도우 공용)
        assert used == {"lockbox-central-toroid", "lockbox-first-crown-riverside", "lockbox-early-four", "lockbox-north-church"}
        assert district_clues["summary"]["bottleneck_mission_slugs"] == sorted(used)
        for m in district_clues["shared_missions"]:
            src = rows[m["slug"]]
            assert src["status"] == "published" and m["title"] == src["title"]
        assert {m["slug"] for m in district_clues["shared_missions"]} == {
            "safe-code-index", "silvernia-district-index", "chest-types", "puzzle-types",
            "hidden-rewards", "exploration-daily-route", "silvernia-movement", "lockpick-quality"}

    def test_district_clues_verified(self, district_clues):
        total = 0
        for dist in district_clues["districts"]:
            assert dist["district_clues"], dist["id"]
            for c in dist["district_clues"]:
                total += 1
                assert c["status"] == "verified"
                assert c["text"] and c["source"]
        assert total == district_clues["summary"]["verified_district_clues"] == 16

    def test_time_condition_mission(self, district_clues, missions):
        rows = {r["slug"]: r for r in missions["rows"]}
        cond = district_clues["time_condition_missions"]
        assert len(cond) == 1
        m = cond[0]
        assert m["slug"] == "the-dead-scene"
        assert m["condition"] == "17:00 이후"
        assert "17:00 이후" in rows["the-dead-scene"]["location_or_requirement"]
        assert m["status"] == "verified"
        assert m["district"] is None
        assert district_clues["summary"]["verified_time_condition_missions"] == 1


# =========================================================================== #
# 5. 실버 팰리스 Lv.1~30 성장 로드맵
# =========================================================================== #
class TestSilverPalaceGrowthRoadmap:
    def test_header_scope_and_facts(self, roadmap, facts):
        assert roadmap["schema_version"] == "1.0"
        assert roadmap["game"] == "silver-palace" and roadmap["game_version"] == "1.0"
        assert roadmap["scope"]["level_min"] == 1 and roadmap["scope"]["level_max"] == 30
        assert roadmap["scope"]["level_cap"] == 30
        f = roadmap["facts"]
        assert f["vitality_cap"] == facts["vitality"]["cap"] == 240
        assert f["vitality_recovery_minutes"] == facts["vitality"]["recovery_minutes"] == 6
        assert f["free_time_cap"] == facts["vitality"]["free_time_cap"] == 300
        assert f["gate_count"] == facts["gates"]["count"] == 8
        assert f["gate_bosses"] == facts["gates"]["gate_bosses"] == 4
        assert f["pity_cost_per_pull"] == facts["pity"]["cost"] == 160
        assert f["starter_pull_guaranteed_characters"] == facts["starter_pull"]["guaranteed_characters"] == 1
        assert f["crisis_level_1_level_cap"] == 30 and f["renown_for_crisis_2"] == 20
        assert f["gate_vitality_cost"] == 30 and f["weekly_review_vitality_cost"] == 60 and f["weekly_review_limit"] == 3
        assert f["daily_reset_kst"] == "05:00"

    def test_vitality_and_currency_priority(self, roadmap):
        vp = roadmap["vitality_priority"]
        assert [x["order"] for x in vp] == [1, 2, 3, 4, 5]
        assert "전투 훈련" in vp[0]["content"] and vp[0]["when"] == "캐릭터 20레벨 전"
        assert "자금 모으기" in vp[1]["content"]
        assert "에피파니" in vp[4]["target"]
        for x in vp:
            assert x["status"] == "verified" and x["source"]
        cp = roadmap["currency_priority"]
        assert len(cp) == 4
        assert cp[0]["currency"].startswith("오운스")
        assert any("임플리먼트" in s and "200,000" in s for s in cp[0]["order"])
        assert cp[1]["currency"] == "리액터 결정" and "160" in cp[1]["order"][0]

    def test_phases_cover_1_to_30(self, roadmap):
        phases = roadmap["phases"]
        assert len(phases) == 3
        ranges = [tuple(p["level_range"]) for p in phases]
        assert ranges == [(1, 10), (11, 20), (21, 30)]
        # 구간이 빈틈없이 이어진다
        assert ranges[0][1] + 1 == ranges[1][0] and ranges[1][1] + 1 == ranges[2][0]
        allowed = {"verified", "derived", "unverified", "expired", "out_of_scope"}
        for p in phases:
            assert p["segmentation"] == "editorial"
            assert p["goals"] and p["vitality_plan"] and p["checklist"]
            for g in p["goals"]:
                assert g["status"] in allowed and g["source"]
            for v in p["vitality_plan"]:
                assert v["status"] in allowed and v["source"]
            for c in p["checklist"]:
                assert c["status"] in allowed
        # 20레벨 개방 · 잠재 돌파 Lv.2 · 명성 20 정신 돌파 I
        p2 = json.dumps(phases[1], ensure_ascii=False)
        assert "20레벨" in p2 and "잠재 탐색" in p2 and "메서드" in p2
        p3 = json.dumps(phases[2], ensure_ascii=False)
        assert "명성 20" in p3 and "정신 돌파 I" in p3 and "위기 등급 2" in p3
        assert "20→30은 1개" in p3
        # 만료된 쿠폰은 expired 로 정직하게
        expired = [c for c in phases[0]["checklist"] if c["status"] == "expired"]
        assert len(expired) == 1 and "SILVERPALACE1214" in expired[0]["item"]

    def test_milestones_and_daily_steps(self, roadmap):
        ms = {m["id"]: m for m in roadmap["milestones"]}
        assert "lv-20" in ms and ms["lv-20"]["level"] == 20
        assert "crisis-2" in ms and ms["crisis-2"]["renown"] == 20
        assert any("레벨 상한 40" in u for u in ms["crisis-2"]["unlocks"])
        steps = roadmap["daily_100_steps"]
        assert steps["total"] == 100
        assert sum(s["steps"] for s in steps["fastest_combo"]) == 100
        assert [s["steps"] for s in steps["fastest_combo"]] == [20, 60, 20]

    def test_unverified_fields_marked(self, roadmap):
        unv = roadmap["unverified"]
        assert len(unv) == 7
        unverified = [u for u in unv if u["status"] == "unverified"]
        assert len(unverified) == 6
        assert all(u["reason"] for u in unv)
        assert [u for u in unv if u["status"] == "out_of_scope"][0]["field"] == "lv31_plus"
        fields = {u["field"] for u in unv}
        assert "level_exp_curve" in fields and "daily_100_steps_crystal_total" in fields
        assert roadmap["summary"]["unverified_items"] == 6

    def test_phase_mission_slugs_exist_and_unique(self, roadmap, missions):
        rows = {r["slug"]: r for r in missions["rows"]}
        for p in roadmap["phases"]:
            assert len(p["missions"]) == len(set(p["missions"]))
            for slug in p["missions"]:
                assert slug in rows, slug
                assert rows[slug]["status"] == "published"

    def test_claims_are_backed_by_guides(self, roadmap):
        guide_text = "\n".join(
            p.read_text(encoding="utf-8") for p in (SP_BEGINNER_GUIDE, SP_DAILY_GUIDE)
        )
        for needle in ("레벨 20에서 잠재 탐색과 메서드가 열리", "20→30은 1개", "정신 돌파 I", "활력은 상한 240",
                       "접속 20 + 활력 150 소모 60 + 궁극기 3회 20", "4피스 200,000"):
            assert needle in guide_text, needle


# =========================================================================== #
# 6. 아크 레이더스 로드아웃 비교 v2
# =========================================================================== #
class TestArcLoadoutCompareV2:
    def test_header(self, arc_compare):
        a = arc_compare
        assert a["schema_version"] == "2.0"
        assert a["game"] == "arc-raiders"
        assert a["patch_version"] == "2.11.0"
        assert a["status"] == "normalized-draft"
        assert a["summary"]["weapons"] == 26
        assert a["summary"]["loadouts"] == 6
        assert a["summary"]["maps"] == 7
        assert a["summary"]["augments"] == 10 and a["summary"]["shields"] == 3
        assert a["summary"]["quick_use"] == 10 and a["summary"]["ammo_types"] == 6

    def test_weapons_match_hub_and_formulas(self, arc_compare, arc):
        ws = arc_compare["weapons"]
        assert [w["name"] for w in ws] == [w["n"] for w in arc["weapons"]]
        hub = {w["n"]: w for w in arc["weapons"]}

        def num_of(v):
            m = re.search(r"[0-9]+(\.[0-9]+)?", str(v))
            return float(m.group(0)) if m else None

        for w in ws:
            h = hub[w["name"]]
            assert w["class"] == h["cls"] and w["ammo"] == h["ammo"] and w["rarity"] == h["rar"]
            assert w["mode"] == h["mode"]
            assert w["dmg_raw"] == h["dmg"] and w["rpm_raw"] == h["rpm"]
            assert w["dmg"] == num_of(h["dmg"]) and w["rpm"] == num_of(h["rpm"])
            assert w["mag"] == int(num_of(h["mag"])) and w["head"] == num_of(h["head"])
            assert w["range"] == h["range"]
            assert w["pvp"] == h["pvp"] and w["pve"] == h["pve"]
            assert w["slots"] == h["slots"] and w["slot_count"] == len(h["slots"])
            assert w["note"] == h["note"] and w["one"] == h["one"]
            # 허브 dpsOf/magDmgOf 와 같은 식
            assert w["derived"]["cycle_dps"] == round(w["dmg"] * w["rpm"] / 60 * 10) / 10
            assert w["derived"]["mag_damage"] == round(w["dmg"] * w["mag"] * 10) / 10
            assert w["derived"]["head_cycle_dps"] == round(w["head"] * w["rpm"] / 60 * 10) / 10
            assert w["conditional"] == ("(" in h["dmg"] or "(" in h["rpm"])
            assert w["pvp_score"] == {"S": 4, "A": 3, "B": 2, "C": 1, "✗": 0}[h["pvp"]]
            assert w["pve_score"] == {"S": 4, "A": 3, "B": 2, "C": 1}[h["pve"]]
            assert w["ammo_profile"]["code"] == h["ammo"]
            assert w["ammo_profile"]["armor_label"] in {"장갑에 매우 효과적", "장갑에 다소 효과적", "장갑에 약함"}

        assert arc_compare["summary"]["conditional_weapons"] == ["Dolabra", "Venator", "Bantam", "Rascal", "Hullcracker"]

    def test_ammo_table_matches_hub_constant(self, arc_compare):
        html = ARC_HUB.read_text(encoding="utf-8")
        i = html.find("var AMMO = ")
        j = html.find("var ARMOR_LABEL", i)
        block = html[i:j]
        table = {}
        for m in re.finditer(r"(\w+):\s*\{\s*label:\s*'([^']+)',\s*pen:\s*'([^']+)',\s*armor:\s*'(\w+)',\s*w:\s*([\d.]+),\s*stack:\s*(\d+)\s*\}", block):
            table[m.group(1)] = {"label": m.group(2), "pen": m.group(3), "armor": m.group(4),
                                 "weight_per_round": float(m.group(5)), "stack": int(m.group(6))}
        assert len(table) == 6
        for code, row in table.items():
            got = arc_compare["compare"]["ammo_table"][code]
            for k, v in row.items():
                assert got[k] == v, (code, k)

    def test_dolabra_dual_range_and_unverified_coordinates(self, arc_compare):
        dolabra = next(w for w in arc_compare["weapons"] if w["name"] == "Dolabra")
        assert dolabra["range"] is None
        assert dolabra["range_dual"] == {"hip": 20, "ads": 100, "unit": "m",
                                         "source_url": "https://arcraiders.wiki/wiki/Dolabra",
                                         "verified_at": "2026-12-26"}
        assert dolabra["ads_rpm"] == 37.0
        assert "이중 모드" in dolabra["range_note"]
        bantam = next(w for w in arc_compare["weapons"] if w["name"] == "Bantam")
        assert bantam["ads_rpm"] == 85.0 and bantam["range"] == 32.4
        # 128-A 스키마의 verified_reference 와 일치
        schema = read_json(ARC_SCHEMA)
        gaps = {g["id"]: g for g in schema["x-nexa"]["gaps"]}
        ref = gaps["GAP-ARC-1"]["verified_reference"]
        assert ref["hip_m"] == dolabra["range_dual"]["hip"] and ref["ads_m"] == dolabra["range_dual"]["ads"]

    def test_leaderboards(self, arc_compare):
        lb = arc_compare["compare"]["leaderboards"]
        ws = arc_compare["weapons"]
        assert lb["pve_s"] == [w["name"] for w in ws if w["pve"] == "S"] == ["Bettina", "Anvil", "Jupiter", "Hullcracker", "Equalizer"]
        assert lb["pvp_s"] == [w["name"] for w in ws if w["pvp"] == "S"] == ["Tempest", "Renegade", "Bobcat", "Vulcano", "Dolabra", "Anvil"]
        assert lb["armor_strongest"] == [w["name"] for w in ws if w["ammo_profile"]["armor"] == "hi"]
        assert lb["top_range"][0]["name"] == "Osprey" and lb["top_range"][0]["range"] == 80.3
        assert lb["top_mag"][0]["name"] == "Torrente" and lb["top_mag"][0]["mag"] == 60
        assert lb["top_cycle_dps"][0]["name"] == "Torrente" and lb["top_cycle_dps"][0]["cycle_dps"] == 106.7
        assert lb["top_mag_damage"][0]["name"] == "Hullcracker" and lb["top_mag_damage"][0]["mag_damage"] == 500.0
        for k in ("top_cycle_dps", "top_mag_damage"):
            vals = [x.get("cycle_dps") or x.get("mag_damage") for x in lb[k]]
            assert vals == sorted(vals, reverse=True)

    def test_loadouts(self, arc_compare, arc):
        loads = arc_compare["loadouts"]
        assert [l["id"] for l in loads] == ["beginner", "free", "solo", "farming", "pvp", "arc"]
        assert [l["name"] for l in loads] == ["첫 판 · 초보", "무자본 · 프리 로드아웃", "솔로", "파밍", "PvP", "ARC 사냥"]
        w_names = {w["n"] for w in arc["weapons"]}
        map_names = {m["n"] for m in arc["maps"]}
        quick = arc_compare["catalogs"]["quick_use"]
        aug_ids = {a["id"] for a in arc_compare["catalogs"]["augments"]}
        shield_ids = {s["id"] for s in arc_compare["catalogs"]["shields"]}
        for l in loads:
            assert l["primary"]["name"] in w_names and l["secondary"]["name"] in w_names
            assert l["augment"]["id"] in aug_ids
            assert l["shield"]["id"] in shield_ids
            assert l["map"] in map_names
            assert set(l["quick_use"]) <= set(quick)
            assert l["why"] and l["card_lines"]
            # 파생 탄약 무게 = 스택 × 탄약 1발 무게
            w1 = next(w for w in arc_compare["weapons"] if w["name"] == l["primary"]["name"])
            assert l["derived_ammo_weight"] == round(l["ammo_stack"] * w1["ammo_profile"]["weight_per_round"], 2)
            # 방패 호환: 증강 shields 에 방패 id 가 있어야 한다
            assert l["shield"]["id"] in l["augment"]["shields"]
        by = {l["id"]: l for l in loads}
        assert by["beginner"]["primary"]["name"] == "Ferro" and by["beginner"]["secondary"]["name"] == "Stitcher"
        assert by["pvp"]["primary"]["name"] == "Tempest" and by["pvp"]["secondary"]["name"] == "Vulcano" and by["pvp"]["ammo_stack"] == 160
        assert by["arc"]["primary"]["name"] == "Hullcracker" and by["arc"]["secondary"]["name"] == "Bettina" and by["arc"]["ammo_stack"] == 24
        assert by["solo"]["primary"]["name"] == "Anvil" and by["solo"]["ammo_stack"] == 60
        assert by["free"]["primary"]["name"] == "Kettle" and by["free"]["ammo_stack"] == 100
        assert by["farming"]["primary"]["name"] == "Ferro" and by["farming"]["ammo_stack"] == 60

    def test_maps_and_resources(self, arc_compare, arc):
        maps = arc_compare["maps"]
        hub = {m["n"]: m for m in arc["maps"]}
        assert [m["name"] for m in maps] == [m["n"] for m in arc["maps"]]
        images_js = ARC_IMAGES.read_text(encoding="utf-8")
        hub_images = json.loads(re.search(r"window\.ARC_HUB_IMAGES=(\{.*\});?\s*$", images_js, re.S).group(1))
        images = hub_images["maps"]
        assert len(images) == 7
        for m in maps:
            h = hub[m["name"]]
            assert m["ko"] == h["ko"] and m["unlock_after_rounds"] == h["rounds"]
            assert m["duration"] == h["dur"] and m["tip"] == h["tip"] and m["alt"] == h["alt"]
            assert m["file_field"] == h.get("file")
            res = m["image_resource"]
            key = m["name"].lower().replace(" ", "_")
            assert res["key"] == key and res["present"] is True
            assert res["img_hash"] == h["img"]
            assert res["width"] == 480 and res["height"] == 270
            uri = images[key]
            assert uri.startswith("data:image/webp;base64,")
            assert res["decoded_bytes"] == len(base64.b64decode(uri.split(",", 1)[1]))
            assert res["wiki_file"].endswith(".png")
            assert res["wiki_file_page"].startswith("https://arcraiders.wiki/wiki/File:")
            assert m["landmark_mark"]["color"].startswith("#") and m["landmark_mark"]["svg_path"]
            # 좌표·POI 는 출처 확인 전이라 넣지 않는다
            assert m["coordinates"] is None and m["coordinates_status"] == "unverified"
            assert m["poi"] is None and m["poi_status"] == "unverified"
            assert m["coordinates_spec"]["crs"] == "normalized-0-1"
            assert "GAP-ARC-3" in m["coordinates_spec"]["note"]
        assert arc_compare["summary"]["maps_with_image_resource"] == 7
        assert arc_compare["summary"]["maps_with_coordinates"] == 0
        assert next(m for m in maps if m["name"] == "The Blue Gate")["image_resource"]["wiki_file"] == "Blue_Gate.png"

    def test_unverified_list(self, arc_compare):
        unv = arc_compare["unverified"]
        assert len(unv) == 4
        fields = {u["field"] for u in unv}
        assert "maps[].coordinates" in fields and "maps[].poi" in fields and "skills" in fields
        assert all(u["reason"] for u in unv)


# =========================================================================== #
# 7. 문서 · 위생
# =========================================================================== #
class TestDocsAndHygiene:
    def test_doc_exists_with_required_sections(self):
        assert DOC.exists(), "docs/149a-meta-deltas-and-reference-data.md 가 없습니다"
        text = DOC.read_text(encoding="utf-8")
        assert len(text) > 6000
        for needle in (
            "149-A", "compute_meta_deltas.py", "data/generated/meta-deltas.json",
            "synergy-counter-meta.json", "daily-honey-champs.json",
            "district-time-clues.json", "growth-roadmap-1-30.json", "loadout-compare-v2.json",
            "baseline_required", "unverified", "Draft PR", "병합",
            "tft-2026-12-26T1320.json", "060659c",
        ):
            assert needle in text, needle

    def test_new_files_do_not_break_113a_ref_counts(self):
        # 113a 는 scripts/site/data 전체에서 supabase|postgres 참조가 1건인지 센다 — 새 파일이 늘리면 안 된다.
        new_paths = [SYNERGY, HONEY, DISTRICT_CLUES, ROADMAP, ARC_COMPARE, META_DELTAS, TFT_PREV, ENGINE]
        for p in new_paths:
            if p.exists():
                t = p.read_text(encoding="utf-8", errors="ignore")
                assert not re.search(r"\bsupabase\b|\bpostgres(?:ql)?\b", t, re.I), p.name
                assert "sheets.googleapis" not in t

    def test_mission_snapshot_unchanged(self, missions):
        # 기존 missions.json 52행은 수정하지 않는다(신규 파일만 추가)
        assert len(missions["rows"]) == 52
        assert missions["verified_at"] == "2026-12-15"

    def test_silver_palace_sections_untouched(self):
        meta = read_json(ROOT / "data" / "game-data" / "silver-palace" / "meta.json")
        # 새 JSON 2종은 game_data 번들 섹션(meta.sections)에 넣지 않는다(빌드 무수정)
        assert meta["sections"] == ["characters", "attributes", "bosses", "missions", "facts"]
        assert "district-time-clues" not in meta["sections"]
        assert "growth-roadmap-1-30" not in meta["sections"]

    def test_all_new_json_parse(self):
        for p in (META_DELTAS, TFT_PREV, SYNERGY, HONEY, DISTRICT_CLUES, ROADMAP, ARC_COMPARE):
            assert p.exists(), p.name
            assert isinstance(read_json(p), dict)
