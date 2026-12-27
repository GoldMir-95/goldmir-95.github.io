"""164-A — 패치 요약 SSOT(patch-digest) · 147-A ANANTA 환경 호환 · build.py 선택 데이터 복사 · 병합 런북 검증.

    python3 -m pytest tests/164a/ -q

검증 층
  1) `data/generated/patch-digest.json` 스키마 — 3게임(lol · tft · silver-palace) · 3줄 요약 · changes[]
     (direction ∈ buff|nerf|adjust · entity_ids[] · title · detail · status · source_url)
  2) 재생성 결정성 — `scripts/build_patch_digest.py --check` 저장본 == 재계산 결과
  3) 저장소 실데이터 대조 — 패치·버전·기준일·공식 URL 이 patch-pipeline / solo-snapshot / tft meta /
     silver meta / 증강 가이드와 일치 · entity_ids 가 저장소 데이터에 실재(챔피언·특성·아이템·캐릭터·증강)
  4) 공식 패치 노트 하이라이트 — LoL 26.24 챔피언 17명(▲8 ▼8 ◆1) · 아이템 1 · 클래식 1 · 아수라장 증강 9
     TFT 19.2(+19.2b 애니·잭스) · 실버 팰리스 12-24 업데이트(전부 adjust) · 날조 가드(변조 시 validate 실패)
  5) `scripts/build.py` — `if path.exists():` 가드 `copy_optional_static_data` (patch-digest · account-optimizer
     (PR #300) · matchup-counters(165-A)) 의 존재/복사/누락/손상 JSON 동작 · 본문 배선 순서
  6) 147-A ANANTA 기대값 환경 호환 — 계약 미충족이면 보류 · 0건이면 자동 편입(PR #295 + #299 결합 포함)
  7) 문서 — `docs/164a-*` · `docs/160a-release-merge-commands.md` (PR #299 · #300 · 164-A · 165-A · og:image:alt)
"""
from __future__ import annotations

import copy
import json
import pathlib
import subprocess
import sys
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build as nexa_build  # noqa: E402
import build_patch_digest as digest  # noqa: E402

DIGEST_PATH = ROOT / "data" / "generated" / "patch-digest.json"
SCRIPT_PATH = ROOT / "scripts" / "build_patch_digest.py"
BUILD_PY = ROOT / "scripts" / "build.py"
DOCS_DIR = ROOT / "docs"
RUNBOOK = DOCS_DIR / "160a-release-merge-commands.md"
T147A = ROOT / "tests" / "147a" / "test_147a_ananta_and_api6.py"

SAMPLES_DIR = ROOT / "data" / "lol"
TFT_DDRAGON = ROOT / "data" / "tft" / "sources" / "ddragon_16.24.1.json"
GUIDE = ROOT / "data" / "guides" / "lol-aram-mayhem-augment-guide.json"


def _read_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def saved() -> dict:
    assert DIGEST_PATH.is_file(), "data/generated/patch-digest.json 이 없습니다 (scripts/build_patch_digest.py --write)"
    return _read_json(DIGEST_PATH)


@pytest.fixture(scope="module")
def recomputed() -> dict:
    return digest.build_payload()


def _changes(game: dict, **filters) -> list[dict]:
    out = list(game["changes"])
    for key, want in filters.items():
        out = [c for c in out if c.get(key) == want]
    return out


# --------------------------------------------------------------------------- #
# 1) 스키마
# --------------------------------------------------------------------------- #
class TestDigestSchema:
    def test_header_and_three_games(self, saved):
        assert saved["schema_version"] == "1.0"
        assert saved["kind"] == "nexa-patch-digest"
        assert saved["generated_by"] == "scripts/build_patch_digest.py"
        assert saved["as_of"] == digest.VERIFIED_AT == "2026-12-27"
        assert saved["timezone"] == "Asia/Seoul"
        assert tuple(saved["games"]) == ("lol", "tft", "silver-palace")
        assert saved["arrows"] == {"buff": "▲", "nerf": "▼", "adjust": "◆"}
        assert saved["directions"]["buff"].startswith("▲")
        assert saved["directions"]["nerf"].startswith("▼")

    @pytest.mark.parametrize("slug", ["lol", "tft", "silver-palace"])
    def test_game_summary_is_three_nonempty_lines(self, saved, slug):
        game = saved["games"][slug]
        lines = game["summary_lines"]
        assert isinstance(lines, list) and len(lines) == 3
        assert all(isinstance(x, str) and x.strip() for x in lines)
        assert all("\n" not in x for x in lines)
        assert isinstance(game["unverified"], list) and game["unverified"]
        assert game["status"] == "verified"

    @pytest.mark.parametrize("slug", ["lol", "tft", "silver-palace"])
    def test_changes_have_required_fields(self, saved, slug):
        game = saved["games"][slug]
        assert game["changes"], f"{slug}: changes 가 비었습니다"
        ids = set()
        for c in game["changes"]:
            for field in ("id", "category", "direction", "entity_ids", "title", "detail",
                          "status", "source_url", "patch_label", "verified_at"):
                assert field in c, f"{slug}: {field} 누락 ({c.get('id')})"
            assert c["direction"] in ("buff", "nerf", "adjust")
            assert isinstance(c["entity_ids"], list)
            assert all(isinstance(x, str) and x.strip() for x in c["entity_ids"])
            assert c["title"].strip() and c["detail"].strip()
            assert c["status"] in ("verified", "unverified")
            assert c["source_url"].startswith("https://")
            assert c["verified_at"] == digest.VERIFIED_AT
            assert c["id"] not in ids
            ids.add(c["id"])
        counts = game["direction_counts"]
        for d in ("buff", "nerf", "adjust"):
            assert counts[d] == sum(1 for c in game["changes"] if c["direction"] == d)

    def test_no_placeholders_or_tbd_in_texts(self, saved):
        blob = json.dumps(saved, ensure_ascii=False)
        for bad in ("TODO", "TBD", "FIXME", "미정", "추후 입력", "{{"):
            assert bad not in blob, f"플레이스홀더 의심 문자열: {bad}"

    def test_saved_matches_recomputed(self, saved, recomputed):
        assert saved == recomputed

    def test_cli_check_exit_zero(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--check"],
            capture_output=True, text=True, cwd=str(ROOT), timeout=120,
        )
        assert proc.returncode == 0, proc.stderr[-1000:]
        assert "[check] OK" in proc.stdout

    def test_cli_json_summary(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--json"],
            capture_output=True, text=True, cwd=str(ROOT), timeout=120,
        )
        assert proc.returncode == 0, proc.stderr[-1000:]
        line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")][-1]
        summary = json.loads(line)
        assert summary["ok"] is True
        assert summary["games"]["lol"]["patch"] == "16.24"
        assert summary["games"]["lol"]["patch_label"] == "26.24"
        assert summary["games"]["tft"]["patch"] == "19.2"
        assert summary["games"]["silver-palace"]["patch"] == "1.0"


# --------------------------------------------------------------------------- #
# 2) 저장소 실데이터 대조
# --------------------------------------------------------------------------- #
class TestRepoDataConsistency:
    def test_versions_and_dates_match_repo(self, saved):
        pipeline = _read_json(ROOT / "data" / "patch-pipeline.json")["games"]
        solo = _read_json(SAMPLES_DIR / "solo-snapshot.json")
        synergy = _read_json(SAMPLES_DIR / "synergy-counter-meta.json")
        tft = _read_json(ROOT / "data" / "tft" / "meta.json")
        sp = _read_json(ROOT / "data" / "game-data" / "silver-palace" / "meta.json")

        lol = saved["games"]["lol"]
        assert lol["patch"] == solo["patch"] == "16.24"
        assert lol["riot_patch"] == pipeline["lol"]["version"] == synergy["patch"] == "26.24"
        assert lol["ddragon_version"] == solo["version"] == pipeline["lol"]["ddragon_version"] == "16.24.1"
        assert lol["checked_at"] == pipeline["lol"]["checked_at"] == "2026-12-26"
        assert lol["next_patch_at"] == pipeline["lol"]["next_patch_at"] == "2027-01-07"
        assert lol["next_patch"] == pipeline["lol"]["next_patch"] == "27.1"
        assert lol["source_url_en"] == pipeline["lol"]["source_url"]

        tft_g = saved["games"]["tft"]
        assert tft_g["patch"] == tft["patch_version"] == pipeline["tft"]["version"] == "19.2"
        assert tft_g["patch_label"] == tft["opgg"]["patch_label"] == "19.2b"
        assert tft_g["ddragon_version"] == tft["ddragon_version"] == "16.24.1"
        assert tft_g["checked_at"] == pipeline["tft"]["checked_at"]
        assert tft_g["next_patch_at"] == pipeline["tft"]["next_patch_at"] == "2027-01-07"
        assert tft_g["source_url"] == pipeline["tft"]["source_url"]

        sp_g = saved["games"]["silver-palace"]
        assert sp_g["patch"] == sp["patch_version"] == pipeline["silver-palace"]["version"] == "1.0"
        assert sp_g["checked_at"] == pipeline["silver-palace"]["checked_at"] == sp["checked_at"] == "2026-12-15"
        assert sp_g["next_patch_at"] is pipeline["silver-palace"]["next_patch_at"] is None

    def test_official_source_urls_exist_in_repo_sources(self, saved):
        guide_sources = [s["url"] for s in _read_json(GUIDE)["sources"]]
        tft_sources = [s["url"] for s in _read_json(ROOT / "data" / "tft" / "meta.json")["sources"]]
        assert saved["official_sources"]["lol"] == [digest.LOL_NOTES_EN, digest.LOL_NOTES_KO]
        assert all(u in guide_sources for u in saved["official_sources"]["lol"])
        assert saved["official_sources"]["tft"] == [digest.TFT_NOTES]
        assert digest.TFT_NOTES in tft_sources
        assert saved["official_sources"]["silver-palace"] == ["https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390"]
        for slug in ("lol", "tft", "silver-palace"):
            for c in saved["games"][slug]["changes"]:
                assert c["source_url"] in saved["official_sources"][slug]

    def test_lol_entity_ids_exist_in_repo(self, saved):
        solo_ids = {c["id"] for c in _read_json(SAMPLES_DIR / "solo-snapshot.json")["champions"]}
        guide = _read_json(GUIDE)
        section = next(s for s in guide["sections"] if s["id"] == "patch-26-24-changes")
        table = next(b for b in section["blocks"] if b["type"] == "table")
        guide_names = [row[0]["ko"] for row in table["rows"]]
        lol = saved["games"]["lol"]
        for c in _changes(lol, category="champion"):
            for cid in c["entity_ids"]:
                assert cid in solo_ids, cid
        for c in _changes(lol, category="augment"):
            assert len(c["entity_ids"]) == 1
            assert c["entity_ids"][0] in guide_names, c["entity_ids"][0]
        assert [c["entity_ids"][0] for c in _changes(lol, category="augment")] == guide_names
        item = _changes(lol, category="item")
        assert len(item) == 1 and item[0]["entity_ids"] == ["iceborn-gauntlet"]

    def test_tft_entity_ids_exist_in_ddragon_source(self, saved):
        src = _read_json(TFT_DDRAGON)
        champs = set(src["tft_champions"].keys())
        traits = set(src["tft_traits"].keys())
        items = set(src["tft_items"].values())
        game = saved["games"]["tft"]
        for c in _changes(game, category="champion"):
            for name in c["entity_ids"]:
                assert name in champs, name
        for c in _changes(game, category="trait"):
            for name in c["entity_ids"]:
                assert name in traits, name
        for c in _changes(game, category="item"):
            for name in c["entity_ids"]:
                assert name in items, name

    def test_silver_palace_entity_ids_exist_in_roster(self, saved):
        roster = {c["name"] for c in _read_json(ROOT / "data" / "game-data" / "silver-palace" / "characters.json")["roster"]}
        seen = set()
        for c in saved["games"]["silver-palace"]["changes"]:
            for name in c["entity_ids"]:
                assert name in roster, name
                seen.add(name)
        assert seen == {"퍼소", "렉스", "구시아", "신시아 2세", "알프", "덜커덩 팀장", "코델리아"}

    def test_meta_deltas_reflected_in_summary(self, saved):
        deltas = _read_json(ROOT / "data" / "generated" / "meta-deltas.json")
        tft_trend = deltas["games"]["tft"]["trend_counts"]
        assert saved["games"]["tft"]["data_basis"]["meta_deltas"]["trend_counts"] == tft_trend
        assert f"▲{tft_trend['up']} ▼{tft_trend['down']}" in saved["games"]["tft"]["summary_lines"][2]
        assert deltas["baseline_status"]["lol"]["baseline_required"] is True
        assert "baseline_required=true" in saved["games"]["lol"]["summary_lines"][2]


# --------------------------------------------------------------------------- #
# 3) 하이라이트 사실관계 (공식 패치 노트 대조분)
# --------------------------------------------------------------------------- #
class TestHighlights:
    def test_lol_champion_split(self, saved):
        lol = saved["games"]["lol"]
        champs = _changes(lol, category="champion", scope="sr")
        assert len(champs) == 17
        assert sum(1 for c in champs if c["direction"] == "buff") == 8
        assert sum(1 for c in champs if c["direction"] == "nerf") == 8
        assert sum(1 for c in champs if c["direction"] == "adjust") == 1
        buffs = {c["entity_ids"][0] for c in champs if c["direction"] == "buff"}
        nerfs = {c["entity_ids"][0] for c in champs if c["direction"] == "nerf"}
        assert buffs == {"Akshan", "Kennen", "Neeko", "Nocturne", "Rumble", "Ryze", "Vayne", "Ziggs"}
        assert nerfs == {"Briar", "Darius", "Ekko", "Kaisa", "Leona", "Shaco", "MonkeyKing", "Xayah"}
        assert [c["entity_ids"][0] for c in champs if c["direction"] == "adjust"] == ["Ivern"]
        vayne = next(c for c in champs if c["entity_ids"] == ["Vayne"])
        assert "85/95/105/115/125%" in vayne["detail"]
        leona = next(c for c in champs if c["entity_ids"] == ["Leona"])
        assert "43 → 38" in leona["detail"]

    def test_lol_item_and_classic(self, saved):
        lol = saved["games"]["lol"]
        item = _changes(lol, category="item")
        assert item[0]["direction"] == "buff" and "15 → 20" in item[0]["detail"]
        classic = _changes(lol, scope="classic")
        assert len(classic) == 1 and classic[0]["entity_ids"] == ["Urgot"] and classic[0]["direction"] == "adjust"
        assert "클래식" in classic[0]["detail"]

    def test_lol_aram_augments_nine(self, saved):
        augs = _changes(saved["games"]["lol"], category="augment")
        assert len(augs) == 9
        assert [c["entity_ids"][0] for c in augs] == list(digest.LOL_ARAM_AUGMENT_KO_ORDER)
        assert [c["direction"] for c in augs] == ["buff", "adjust", "buff", "nerf", "adjust", "nerf", "adjust", "buff", "adjust"]
        absent = [c["entity_ids"][0] for c in augs if "허브 증강 83종에는 없음" in c["detail"]]
        assert absent == list(digest.LOL_ARAM_AUGMENTS_ABSENT_FROM_HUB)
        surge = augs[-1]
        assert "방출 역장" in surge["title"] and "10초" in surge["detail"] and "150" in surge["detail"]
        assert all(c["scope"] == "aram-mayhem" for c in augs)

    def test_lol_summary_mentions_counts(self, saved):
        line1 = saved["games"]["lol"]["summary_lines"][0]
        assert "26.24" in line1 and "16.24.1" in line1 and "2026-12-08" in line1
        assert "상향 8명" in line1 and "하향 8명" in line1 and "조정 1명" in line1
        assert "베인" in line1 and "다리우스" in line1 and "아이번" in line1

    def test_tft_midpatch_19_2b_annie_and_jax(self, saved):
        tft = saved["games"]["tft"]
        mid = _changes(tft, patch_label="19.2b")
        assert len(mid) == 2
        assert {c["entity_ids"][0] for c in mid} == {"애니", "잭스"}
        assert all(c["direction"] == "nerf" for c in mid)
        annie = next(c for c in mid if c["entity_ids"] == ["애니"])
        assert "325/375/525" in annie["detail"] and "300/350/475" in annie["detail"]
        jax = next(c for c in mid if c["entity_ids"] == ["잭스"])
        assert "200/300/480" in jax["detail"] and "190/285/450" in jax["detail"]
        assert "19.2b" in tft["summary_lines"][1]

    def test_tft_categories_and_augment_note(self, saved):
        tft = saved["games"]["tft"]
        cats = {c["category"] for c in tft["changes"]}
        assert cats == {"champion", "trait", "item", "augment"}
        aug = _changes(tft, category="augment")
        assert len(aug) == 1 and aug[0]["entity_ids"] == ["복제 생성"] and aug[0]["direction"] == "adjust"
        note = _read_json(ROOT / "data" / "tft" / "meta.json")["augment_patch_note"]
        assert "복제 생성" in note and "복제 생성" in aug[0]["detail"]
        assert "19.1" in " ".join(tft["unverified"])

    def test_tft_traits_and_items_highlighted(self, saved):
        tft = saved["games"]["tft"]
        traits = {c["entity_ids"][0]: c["direction"] for c in _changes(tft, category="trait")}
        assert traits["비전 마법사"] == "buff" and traits["클래식"] == "adjust" and traits["재즈"] == "adjust"
        assert traits["True Damage"] == "buff" and traits["HEARTSTEEL"] == "buff" and traits["일류 비트"] == "buff"
        items = {c["entity_ids"][0]: c["direction"] for c in _changes(tft, category="item")}
        assert items["내셔의 이빨"] == "buff" and items["리치베인"] == "nerf" and items["역병의 보석"] == "nerf"

    def test_silver_palace_update_all_adjust(self, saved):
        sp = saved["games"]["silver-palace"]
        assert sp["update_notice_date"] == "2026-12-24"
        assert sp["source_url"] == "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390"
        assert all(c["direction"] == "adjust" for c in sp["changes"])
        assert sp["direction_counts"] == {"buff": 0, "nerf": 0, "adjust": len(sp["changes"])}
        assert "리액터 결정 ×100" in sp["compensation"]
        assert "1.0" in sp["summary_lines"][2] and "2026-12-15" in sp["summary_lines"][2]
        assert any("1.0.x" in u for u in sp["unverified"])
        assert "12월 24일" in sp["summary_lines"][0]
        assert "퍼소" in sp["summary_lines"][1] and "알프" in sp["summary_lines"][1]

    def test_every_change_status_verified(self, saved):
        for slug, game in saved["games"].items():
            assert all(c["status"] == "verified" for c in game["changes"]), slug


# --------------------------------------------------------------------------- #
# 4) 날조 가드 — 변조·불일치면 validate/build 가 멈춘다
# --------------------------------------------------------------------------- #
class TestNoFabricationGuards:
    def test_validate_rejects_bad_direction(self, saved):
        bad = copy.deepcopy(saved)
        bad["games"]["lol"]["changes"][0]["direction"] = "bufff"
        with pytest.raises(ValueError):
            digest.validate_payload(bad)

    def test_validate_rejects_wrong_summary_length(self, saved):
        bad = copy.deepcopy(saved)
        bad["games"]["tft"]["summary_lines"] = ["a", "b"]
        with pytest.raises(ValueError):
            digest.validate_payload(bad)

    def test_validate_rejects_duplicate_ids_and_missing_source(self, saved):
        dup = copy.deepcopy(saved)
        dup["games"]["lol"]["changes"][1]["id"] = dup["games"]["lol"]["changes"][0]["id"]
        with pytest.raises(ValueError):
            digest.validate_payload(dup)
        no_url = copy.deepcopy(saved)
        no_url["games"]["lol"]["changes"][0]["source_url"] = "http://insecure.example"
        with pytest.raises(ValueError):
            digest.validate_payload(no_url)

    def test_validate_rejects_count_mismatch(self, saved):
        bad = copy.deepcopy(saved)
        bad["games"]["tft"]["direction_counts"]["buff"] += 1
        with pytest.raises(ValueError):
            digest.validate_payload(bad)

    def test_build_stops_when_versions_drift(self, saved):
        pipeline = _read_json(ROOT / "data" / "patch-pipeline.json")
        solo = _read_json(SAMPLES_DIR / "solo-snapshot.json")
        synergy = _read_json(SAMPLES_DIR / "synergy-counter-meta.json")
        honey = _read_json(SAMPLES_DIR / "daily-honey-champs.json")
        guide = _read_json(GUIDE)
        deltas = _read_json(ROOT / "data" / "generated" / "meta-deltas.json")
        drifted = copy.deepcopy(pipeline)
        drifted["games"]["lol"]["version"] = "27.1"
        with pytest.raises(ValueError):
            digest.build_lol(drifted, solo, synergy, honey, guide, deltas)

        tft_meta = _read_json(ROOT / "data" / "tft" / "meta.json")
        ddragon_src = _read_json(TFT_DDRAGON)
        drifted_tft = copy.deepcopy(pipeline)
        drifted_tft["games"]["tft"]["version"] = "19.3"
        with pytest.raises(ValueError):
            digest.build_tft(drifted_tft, tft_meta, ddragon_src, deltas)

        sp_meta = _read_json(ROOT / "data" / "game-data" / "silver-palace" / "meta.json")
        sp_facts = _read_json(ROOT / "data" / "game-data" / "silver-palace" / "facts.json")
        sp_chars = _read_json(ROOT / "data" / "game-data" / "silver-palace" / "characters.json")
        drifted_sp = copy.deepcopy(pipeline)
        drifted_sp["games"]["silver-palace"]["version"] = "1.1"
        with pytest.raises(ValueError):
            digest.build_silver_palace(drifted_sp, sp_meta, sp_facts, sp_chars)

    def test_augment_guide_order_is_checked(self, saved):
        guide = _read_json(GUIDE)
        section = next(s for s in guide["sections"] if s["id"] == "patch-26-24-changes")
        table = next(b for b in section["blocks"] if b["type"] == "table")
        table["rows"] = list(reversed(table["rows"]))
        with pytest.raises(ValueError):
            digest._validate_augment_guide(guide)


# --------------------------------------------------------------------------- #
# 5) scripts/build.py — if path.exists(): 가드 선택 데이터 복사
# --------------------------------------------------------------------------- #
EXPECTED_OPTIONAL = (
    "data/generated/patch-digest.json",
    "data/game-data/silver-palace/account-optimizer.json",
    "data/lol/matchup-counters.json",
)


class TestBuildOptionalCopy:
    def test_optional_file_list(self):
        assert tuple(nexa_build.OPTIONAL_STATIC_DATA_FILES) == EXPECTED_OPTIONAL
        # PR #274 6종 목록은 그대로(기존 테스트 보호)
        assert len(nexa_build.PR274_META_DATA_FILES) == 6
        assert "data/generated/patch-digest.json" not in nexa_build.PR274_META_DATA_FILES

    def test_all_missing_is_silent(self, tmp_path, capsys):
        empty = tmp_path / "root"
        empty.mkdir()
        dist = tmp_path / "dist"
        result = nexa_build.copy_optional_static_data(root=empty, dist=dist)
        assert result == {"copied": [], "skipped": list(EXPECTED_OPTIONAL)}
        assert not dist.exists()
        assert capsys.readouterr().out == ""

    def test_only_existing_files_copied(self, tmp_path, capsys):
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        (root / EXPECTED_OPTIONAL[0]).parent.mkdir(parents=True)
        (root / EXPECTED_OPTIONAL[0]).write_text(json.dumps({"kind": "x"}), encoding="utf-8")
        result = nexa_build.copy_optional_static_data(root=root, dist=dist)
        assert result["copied"] == [EXPECTED_OPTIONAL[0]]
        assert result["skipped"] == list(EXPECTED_OPTIONAL[1:])
        assert (dist / EXPECTED_OPTIONAL[0]).read_bytes() == (root / EXPECTED_OPTIONAL[0]).read_bytes()
        assert not (dist / EXPECTED_OPTIONAL[1]).exists()
        out = capsys.readouterr().out
        assert "164-A 선택 데이터 복사 — 1종" in out

    def test_pr300_and_165a_files_copied_when_present(self, tmp_path):
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        for i, rel in enumerate(EXPECTED_OPTIONAL):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"schema_version": "1.0", "i": i}), encoding="utf-8")
        result = nexa_build.copy_optional_static_data(root=root, dist=dist)
        assert result == {"copied": list(EXPECTED_OPTIONAL), "skipped": []}
        for rel in EXPECTED_OPTIONAL:
            assert (dist / rel).read_bytes() == (root / rel).read_bytes()

    def test_corrupt_json_fails_build(self, tmp_path, capsys):
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        bad = root / EXPECTED_OPTIONAL[0]
        bad.parent.mkdir(parents=True)
        bad.write_text('{"broken": ', encoding="utf-8")
        with pytest.raises(SystemExit) as exc:
            nexa_build.copy_optional_static_data(root=root, dist=dist)
        assert exc.value.code == 1
        assert "164-A 선택 데이터 JSON 검증 실패" in capsys.readouterr().err
        assert not (dist / EXPECTED_OPTIONAL[0]).exists()

    def test_non_container_json_fails_build(self, tmp_path, capsys):
        root = tmp_path / "root"
        dist = tmp_path / "dist"
        p = root / EXPECTED_OPTIONAL[0]
        p.parent.mkdir(parents=True)
        p.write_text('"just a string"', encoding="utf-8")
        with pytest.raises(SystemExit) as exc:
            nexa_build.copy_optional_static_data(root=root, dist=dist)
        assert exc.value.code == 1
        assert "최상위가 객체/배열이 아닙니다" in capsys.readouterr().err

    def test_build_source_wiring_and_exists_guard(self):
        src = BUILD_PY.read_text(encoding="utf-8")
        assert "def copy_optional_static_data" in src
        assert "if path.exists():" in src
        assert "copy_optional_static_data()" in src
        main_block = src.split("def main(", 1)[1]
        assert main_block.index("    copy_pr274_meta_data()") < main_block.index("    copy_optional_static_data()")
        assert main_block.index("    copy_optional_static_data()") < main_block.index("    generated = site.build_generated_data()")

    def test_copy_happens_after_pr274_in_current_main(self):
        # 실제 main() 호출 순서 확인: PR #274 복사 → 164-A 선택 복사 → build_generated_data
        src = BUILD_PY.read_text(encoding="utf-8")
        idx_274 = src.index("    copy_pr274_meta_data()")
        idx_opt = src.index("    copy_optional_static_data()")
        idx_gen = src.index("    generated = site.build_generated_data()")
        assert idx_274 < idx_opt < idx_gen


# --------------------------------------------------------------------------- #
# 6) 147-A ANANTA 기대값 환경 호환
# --------------------------------------------------------------------------- #
class Test147aEnvironmentCompat:
    def test_ananta_activation_follows_contract(self):
        # 계약 미충족이면 보류 · 계약 0건 충족이면 import 시점 자동 편입 — 어느 환경 상태든 이 불변식이 성립한다.
        missing = nexa_build.extra_app_contract_missing("ananta")
        if missing:
            assert "ananta" not in nexa_build.EXTRA_APPS, "계약 미충족인데 편입됨"
            assert len(nexa_build.EXTRA_APPS) == 14
        else:
            assert "ananta" in nexa_build.EXTRA_APPS, "계약 0건인데 편입 안 됨"
            assert nexa_build.EXTRA_APPS["ananta"] is nexa_build.ANANTA_EXTRA_HUB

    def test_apps_json_href_is_anchor_or_legacy_path(self):
        apps = _read_json(ROOT / "data" / "apps.json")
        href = apps["pending_apps"]["ananta"]["tools"][0]["href"]
        assert href in ("/ko/ananta/tools/calculator/", "#tab-calc")
        if "ananta" in nexa_build.EXTRA_APPS:
            assert href == "#tab-calc"

    def test_147a_test_source_has_compat_branches(self):
        text = T147A.read_text(encoding="utf-8")
        assert "#tab-calc" in text
        assert "if \"ananta\" in nexa_build.EXTRA_APPS:" in text
        assert "if \"ananta\" in nexa_build.EXTRA_APPS" in text
        assert 'base_extra = {k: v for k, v in nexa_build.EXTRA_APPS.items() if k != "ananta"}' in text

    def test_147a_suite_passes_in_current_tree(self):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/147a/", "-q"],
            capture_output=True, text=True, cwd=str(ROOT), timeout=180,
        )
        assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-1000:]
        assert "failed" not in proc.stdout.splitlines()[-1]


# --------------------------------------------------------------------------- #
# 7) 문서
# --------------------------------------------------------------------------- #
class TestDocs:
    def test_164a_doc_exists(self):
        docs = sorted(DOCS_DIR.glob("164a-*.md"))
        assert docs, "docs/164a-*.md 가 없습니다"
        text = docs[0].read_text(encoding="utf-8")
        for needle in ("164-A", "patch-digest.json", "build_patch_digest.py", "tests/147a",
                       "copy_optional_static_data", "if path.exists():", "#295", "#299", "#300", "165-A",
                       "og:image:alt", "▲", "▼"):
            assert needle in text, needle

    def test_runbook_updated_for_164a(self):
        assert RUNBOOK.is_file(), "docs/160a-release-merge-commands.md 가 없습니다"
        text = RUNBOOK.read_text(encoding="utf-8")
        for needle in ("PR #299", "#299", "#300", "164-A", "165-A", "og:image:alt",
                       "patch-digest", "tests/147a", "docs/164a-"):
            assert needle in text, needle
        # PR #299 판본의 핵심 절 보존
        for needle in ("## 1. 최종 병합 순서", "## 4. 병합 실행", "## 5. 구형 PR close 명령", "## 6."):
            assert needle in text, needle
