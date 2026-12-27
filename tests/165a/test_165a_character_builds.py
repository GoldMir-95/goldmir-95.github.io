"""165-A: 실버 팰리스 20인 캐릭터 육성 빌드 SSOT(character-builds.json) · --builds-check 교차 검증 테스트.

    python3 -m pytest tests/165a/test_165a_character_builds.py -q

검증 범위 (네트워크를 쓰지 않는다)
--------------------------------
1) data/game-data/silver-palace/character-builds.json
   - account-optimizer.json characters 20명과 1:1(id·순서·name·en·rarity·attr·role)
   - recommended_relics · main_stats · f2p_weapon · skill_priority 실측 규칙(순위·범위·순열)
   - sub_stats = null/unverified(게임에 랜덤 부옵션 없음) · 붉은 장미 = 공개 빌드 없음(null/unverified)
   - 저장소 가이드(장비 가이드 역할별 세트 · 무기·임플리먼트 가이드 스킬 우선순위)와의 대조 결과가
     guide_relic·guide_skill_priority_ko·*_source_match·conflicts·counts 에 그대로 반영
2) scripts/validate_account_optimizer.py --builds-check
   - 통과(exit 0) + 변조 탐지(이름·순서·미확인 수치·저장소 가이드 불일치·counts 불일치 등)
   - 기존 --check(163-A)는 그대로 통과
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import validate_account_optimizer as vao  # noqa: E402

BUILDS_PATH = ROOT / "data" / "game-data" / "silver-palace" / "character-builds.json"
OPT_PATH = ROOT / "data" / "game-data" / "silver-palace" / "account-optimizer.json"
SCRIPT_PATH = SCRIPTS / "validate_account_optimizer.py"


@pytest.fixture(scope="module")
def builds() -> dict:
    return vao.load_builds(BUILDS_PATH)


@pytest.fixture(scope="module")
def optimizer() -> dict:
    return vao.load_optimizer(OPT_PATH)


def _char(builds: dict, cid: str) -> dict:
    return next(c for c in builds["characters"] if c["id"] == cid)


# --------------------------------------------------------------------------- #
# 1) 데이터 문서
# --------------------------------------------------------------------------- #
class TestBuildsDocument:
    def test_validates_against_optimizer(self, builds, optimizer):
        problems = vao.validate_character_builds(builds, optimizer)
        assert problems == []

    def test_identity_and_one_to_one_order(self, builds, optimizer):
        assert builds["schema_version"] == "1.0"
        assert builds["game"] == "silver-palace" and builds["kind"] == "silver-palace-character-builds-ssot"
        assert builds["game_version"] == optimizer["game_version"] == "1.0"
        assert [c["id"] for c in builds["characters"]] == [c["id"] for c in optimizer["characters"]]
        assert len(builds["characters"]) == 20

    def test_counts(self, builds):
        c = builds["counts"]
        assert c["total"] == 20
        assert c["build_verified"] == 19 and c["partial"] == 0 and c["unverified"] == 1
        assert c["field_verified"] == {
            "recommended_relics": 19, "main_stats": 19, "sub_stats": 0, "f2p_weapon": 19, "skill_priority": 19,
        }
        assert c["field_unverified"] == {
            "recommended_relics": 1, "main_stats": 1, "sub_stats": 20, "f2p_weapon": 1, "skill_priority": 1,
        }
        assert c["f2p_weapon_4star"] == 19

    def test_sub_stats_is_null_unverified_everywhere(self, builds):
        for c in builds["characters"]:
            assert c["sub_stats"] is None
            assert c["field_status"]["sub_stats"] == "unverified"
            # 붉은 장미는 빌드 전체가 없음('*' 사유 1건), 나머지는 sub_stats 사유가 따로 있다
            fields = {n["field"] for n in c["unverified_notes"]}
            assert "sub_stats" in fields or "*" in fields

    def test_red_rose_has_no_public_build(self, builds):
        rr = _char(builds, "red-rose")
        assert rr["build_status"] == "unverified"
        for f in vao.BUILD_FIELDS:
            assert rr[f] is None
            assert rr["field_status"][f] == "unverified"
        # 저장소 장비 가이드의 역할별 세트는 남아 있다(가이드가 이름을 직접 적은 값)
        assert rr["guide_relic"]["set"] == "The Pre-Argent Light"

    def test_recommended_relics_rules(self, builds):
        for c in builds["characters"]:
            for r in c["recommended_relics"] or []:
                assert r["rank"] >= 1
                assert isinstance(r["set"], str) and r["set"]
                assert r["score_pct"] is None or 0 < r["score_pct"] <= 150
                assert r["url"].startswith("https://www.prydwen.gg/silver-palace/implements/")
                assert r["status"] == "verified"
        detective = _char(builds, "detective")
        assert detective["recommended_relics"][0]["set"] == "Queen's Divine Right"
        assert detective["recommended_relics"][0]["set_ko"] == "퀸즈 디바인 라이트"
        assert detective["recommended_relics"][0]["score_pct"] == 100.0
        rex = _char(builds, "rex")
        assert [r["set"] for r in rex["recommended_relics"]] == ["To Serve and Protect", "Illusion of Life"]
        assert rex["recommended_relics"][0]["score_pct"] == 100.0
        assert rex["recommended_relics"][1]["score_pct"] == 92.35

    def test_main_stats_match_primary_relic_set(self, builds):
        for c in builds["characters"]:
            ms = c["main_stats"]
            if ms is None:
                continue
            assert ms["status"] == "verified"
            assert ms["set"] == c["recommended_relics"][0]["set"]
            assert ms["piece_level"] in ("Lv20", "Lv40", "Lv60", "Lv70")
            assert [s["slot"] for s in ms["slots"]] == ["Head", "Neck", "Secondary Weapon", "Accessory"]
            for s in ms["slots"]:
                assert len(s["stats"]) == 2
                assert all(isinstance(st["value"], (int, float)) and st["value"] > 0 for st in s["stats"])
        detective = _char(builds, "detective")
        slots = {s["slot"]: s["stats"] for s in detective["main_stats"]["slots"]}
        assert slots["Head"] == [{"name": "HP", "value": 1764}, {"name": "ATK", "value": 162}]
        assert slots["Neck"] == [{"name": "ATK", "value": 325.5}, {"name": "ATK %", "value": 15}]
        assert slots["Secondary Weapon"][1] == {"name": "Gravitas DMG Bonus", "value": 15}
        assert slots["Accessory"][1] == {"name": "CRIT DMG", "value": 10}
        assert detective["stat_priority"]["order"][0] == "Crit Rate"
        assert detective["stat_priority"]["text"] == "Crit Rate > Crit DMG > ATK% > All Skill Levels > Skill DMG%"

    def test_stat_priority_ties(self, builds):
        rex = _char(builds, "rex")
        assert rex["stat_priority"]["order"][:2] == ["Resonance CRIT", "Resonance CRIT Multiplier"]
        assert rex["stat_priority"]["ties"] == [[0, 1]]
        assert rex["stat_priority"]["text"].startswith("Resonance CRIT > Resonance CRIT Multiplier")

    def test_f2p_weapon_is_highest_ranked_epic(self, builds):
        for c in builds["characters"]:
            fw = c["f2p_weapon"]
            if fw is None:
                continue
            assert fw["rarity"] == 4 and fw["refinement"].startswith("R")
            assert fw["url"].startswith("https://www.prydwen.gg/silver-palace/motives/")
            assert fw["status"] == "verified"
        detective = _char(builds, "detective")
        assert detective["f2p_weapon"]["name"] == "The Hatching Fledgling Mystery"
        assert detective["f2p_weapon"]["rank"] == 4
        rex = _char(builds, "rex")
        assert rex["f2p_weapon"]["name"] == "The Stolen Silver Mystery"
        assert rex["f2p_weapon"]["score_pct"] == 91.53
        # 5성 시그니처가 1순위여도 f2p_weapon 은 4성
        assert _char(builds, "detective")["recommended_relics"]  # sanity
        assert _char(builds, "cinderella")["f2p_weapon"]["name"] == "The Toiling Bees Mystery"

    def test_skill_priority_is_permutation(self, builds):
        for c in builds["characters"]:
            sk = c["skill_priority"]
            if sk is None:
                continue
            assert sorted(sk["order"]) == sorted(vao.SKILL_ORDER_VOCAB)
            assert sk["order_ko"] == [vao.SKILL_KO[x] for x in sk["order"]]
            assert sk["text_ko"] == " > ".join(sk["order_ko"])
        rex = _char(builds, "rex")
        assert rex["skill_priority"]["order_ko"] == ["스킬", "필살기", "일반 공격", "기습기"]
        assert rex["skill_priority"]["ties"] == []

    def test_guide_cross_check_matches_recorded_flags(self, builds):
        roster = vao.load_sp_sources()["characters"]["roster"]
        g_skills = vao.guide_skill_priorities(json.loads(vao.WEAPONS_GUIDE_PATH.read_text(encoding="utf-8")), roster)
        g_sets = vao.guide_role_sets(json.loads(vao.EQUIPMENT_GUIDE_PATH.read_text(encoding="utf-8")), roster)
        assert len(g_skills) == 19  # 붉은 장미는 가이드에도 스킬 순서 없음
        for c in builds["characters"]:
            cid = c["id"]
            assert c["guide_skill_priority_ko"] == g_skills.get(cid)
            if cid in g_sets:
                assert c["guide_relic"]["set"] == g_sets[cid]["set"]
                assert c["guide_relic"]["set_ko"] == g_sets[cid]["set_ko"]
                assert c["guide_relic"]["role_group"] == g_sets[cid]["role_group"]
            else:
                assert c["guide_relic"] is None  # 신시아 2세·페시·구시아 — '서포트 전반'으로만 묶임
        conflicts = builds["counts"]
        assert "cynthia-2" in conflicts["skill_priority_guide_conflicts"]
        assert conflicts["skill_priority_guide_conflicts"] == ["cynthia-2"]
        assert len(conflicts["relic_guide_conflicts"]) == 11
        assert set(conflicts["relic_guide_conflicts"]) == {
            "argos", "cordelia", "detective", "firtho", "gratia", "grimm",
            "lorin", "morgane", "skink", "susan", "tinsley",
        }
        assert len(builds["conflicts"]) == 11 + 1

    def test_conflict_keeps_both_sources(self, builds):
        detective = _char(builds, "detective")
        assert detective["recommended_relics"][0]["set"] == "Queen's Divine Right"   # Prydwen 최신
        assert detective["guide_relic"]["set"] == "Embers and Flame"                  # 저장소 가이드 역할 단위
        assert detective["relic_source_match"] is False
        cynthia = _char(builds, "cynthia-2")
        assert cynthia["skill_priority"]["order_ko"] == ["스킬", "일반 공격", "필살기", "기습기"]  # Prydwen
        assert cynthia["guide_skill_priority_ko"] == ["스킬", "필살기", "일반 공격", "기습기"]    # 가이드
        assert cynthia["skill_priority_source_match"] is False


# --------------------------------------------------------------------------- #
# 2) 변조 탐지 — validate_character_builds
# --------------------------------------------------------------------------- #
class TestBuildsTamperDetection:
    def _problems(self, builds, optimizer, mutate):
        d = copy.deepcopy(builds)
        mutate(d)
        return vao.validate_character_builds(d, optimizer)

    def test_detects_identity_drift(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["name"] = "다른 이름"
        problems = self._problems(builds, optimizer, mutate)
        assert any("name" in p for p in problems)

    def test_detects_order_drift_from_optimizer(self, builds, optimizer):
        def mutate(d):
            d["characters"][0], d["characters"][1] = d["characters"][1], d["characters"][0]
        problems = self._problems(builds, optimizer, mutate)
        assert any("1:1 이 아님" in p for p in problems)

    def test_detects_missing_character(self, builds, optimizer):
        def mutate(d):
            d["characters"] = d["characters"][:-1]
        problems = self._problems(builds, optimizer, mutate)
        assert any("20" in p for p in problems)

    def test_detects_verified_field_null(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["recommended_relics"] = None
        problems = self._problems(builds, optimizer, mutate)
        assert any("recommended_relics" in p for p in problems)

    def test_detects_fabricated_number_in_unverified(self, builds, optimizer):
        def mutate(d):
            rr = next(c for c in d["characters"] if c["id"] == "red-rose")
            rr["recommended_relics"] = [{"rank": 1, "set": "Fake", "set_ko": None, "score_pct": 100.0,
                                         "note": "지어냄", "url": "https://www.prydwen.gg/silver-palace/implements/fake",
                                         "status": "verified"}]
        problems = self._problems(builds, optimizer, mutate)
        assert any("red-rose" in p for p in problems)

    def test_detects_sub_stats_fabrication(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["sub_stats"] = ["CRIT Rate"]
            d["characters"][0]["field_status"]["sub_stats"] = "verified"
        problems = self._problems(builds, optimizer, mutate)
        assert any("sub_stats" in p for p in problems)

    def test_detects_bad_f2p_rarity(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["f2p_weapon"]["rarity"] = 5
        problems = self._problems(builds, optimizer, mutate)
        assert any("rarity" in p for p in problems)

    def test_detects_invalid_skill_order(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["skill_priority"]["order"] = ["Skill", "Skill", "Ultimate", "Basic Attack"]
        problems = self._problems(builds, optimizer, mutate)
        assert any("순열" in p for p in problems)

    def test_detects_guide_mismatch(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["guide_skill_priority_ko"] = ["스킬", "일반 공격", "필살기", "기습기"]
            d["characters"][0]["guide_relic"] = {"set": "Fake", "set_ko": "가짜", "role_group": "x",
                                                  "source": "data/guides/silver-palace-equipment-build-guide.json",
                                                  "status": "verified"}
        problems = self._problems(builds, optimizer, mutate)
        assert any("guide_skill_priority_ko" in p for p in problems)
        assert any("guide_relic" in p for p in problems)

    def test_detects_wrong_conflict_flag(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["relic_source_match"] = not d["characters"][0]["relic_source_match"]
        problems = self._problems(builds, optimizer, mutate)
        assert any("relic_source_match" in p for p in problems)

    def test_detects_counts_mismatch(self, builds, optimizer):
        def mutate(d):
            d["counts"]["field_verified"]["f2p_weapon"] = 20
        problems = self._problems(builds, optimizer, mutate)
        assert any("counts.field_verified" in p for p in problems)

    def test_detects_main_stats_set_mismatch(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["main_stats"]["set"] = "Illusion of Life"
        problems = self._problems(builds, optimizer, mutate)
        assert any("main_stats.set" in p for p in problems)

    def test_detects_ties_out_of_range(self, builds, optimizer):
        def mutate(d):
            d["characters"][0]["skill_priority"]["ties"] = [[0, 3]]
        problems = self._problems(builds, optimizer, mutate)
        assert any("ties" in p for p in problems)


# --------------------------------------------------------------------------- #
# 3) CLI
# --------------------------------------------------------------------------- #
class TestCli:
    def test_builds_check_ok(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--builds-check"],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "[validate_character_builds] OK · 오류 0건" in proc.stdout
        assert "캐릭터 20명" in proc.stdout

    def test_builds_check_json(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--builds-check", "--json"],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0
        assert json.loads(proc.stdout) == {"ok": True, "problems": []}

    def test_existing_check_still_passes(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--check"],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "[validate_account_optimizer] OK · 오류 0건" in proc.stdout

    def test_builds_check_fails_on_tampered_file(self, tmp_path):
        data = json.loads(BUILDS_PATH.read_text(encoding="utf-8"))
        data["characters"][0]["rarity"] = 4
        bad = tmp_path / "character-builds.json"
        bad.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--builds-check", "--builds", str(bad)],
                              capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        assert proc.returncode == 1
        assert "rarity" in proc.stdout
