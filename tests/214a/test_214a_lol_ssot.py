#!/usr/bin/env python3
"""214-A 회귀 테스트 — LoL 증바람 증강 SSOT 확장(239종) · 3택 비교기 augScores 확장(basis) ·
듀오 low_sample(<2000) 정합 · 라이브 티어 대조 · sync_tft_meta 보강 · sync-search-data tft/items 복사.

    python3 -m pytest tests/214a/ -q

검증 층
  1) data/lol/aram-augments.json — 증강 239종(등급 72/96/71 · 티어 S/A/B/C/D + 미순위 1) · 초성/별칭 인덱스 ·
     효과 출처(effect_source) · LOL.PS 교차 필드.
  2) data/lol/aram-augment-scores.json — 24챔피언 × 239증강 · basis(verified/editorial/heuristic) ·
     산출 규칙 재계산 일치 · 기존 168쌍(24×7) 원본 점수 보존 · heuristic 은 S 등급(88) 미만 · 커버리지 확대.
  3) data/lol/champion-live-tier.json — 증바GG 26.24 라이브 티어 173명 + editoral vs live 24명 대조.
  4) data/lol/duo-synergy.json — low_sample == games < 2000 (146쌍) · counts 정합.
  5) data/lol/synergy-counter-meta.json · daily-honey-champs.json — 라이브 티어 정직 메타 병기.
  6) scripts/build.py copy_lol_data_json — data/lol/*.json → dist/lol/ 복사(JSON 검증·손상 시 빌드 실패).
  7) scripts/sync_tft_meta.py — audit 확장 키 보존(icon_urls · trust_audit_189a · traits_count_reverified) +
     data/tool-pages.json tft-item-combiner.updated 자동 갱신.
  8) nextjs-app/scripts/sync-search-data.mjs — tft/items.json 복사 추가(9파일 · manifest ok).
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOL_DIR = ROOT / "data" / "lol"
AUG_PATH = LOL_DIR / "aram-augments.json"
IMAGE_REGISTRY = ROOT / "data" / "image-registry.json"
SCORES_PATH = LOL_DIR / "aram-augment-scores.json"
LIVE_PATH = LOL_DIR / "champion-live-tier.json"
DUO_PATH = LOL_DIR / "duo-synergy.json"
SYN_PATH = LOL_DIR / "synergy-counter-meta.json"
HONEY_PATH = LOL_DIR / "daily-honey-champs.json"
HUB = ROOT / "site" / "extra" / "lol" / "index.html"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
SYNC_SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"
BUILD_SCRIPT = ROOT / "scripts" / "build.py"
SEARCH_SYNC = ROOT / "nextjs-app" / "scripts" / "sync-search-data.mjs"

CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
MAP_TAGS = {"Marksman": "원거리", "Mage": "마법사", "Assassin": "암살자",
            "Fighter": "전사", "Tank": "탱커", "Support": "서포터"}
TIER_BASE_V = {"S": 90, "A": 86, "B": 80, "C": 74, "D": 66}
TIER_BASE_H = {"S": 82, "A": 77, "B": 71, "C": 65, "D": 57}


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def choseong(text: str) -> str:
    out = []
    for ch in str(text):
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            out.append(CHO[(code - 0xAC00) // 588])
        elif ch.isascii() and ch.isalnum():
            out.append(ch.lower())
        elif ch.isalpha():
            out.append(ch.lower())
    return "".join(out)


def pick_bonus(pick: float, table) -> int:
    for th, b in table:
        if pick >= th:
            return b
    return 0


def hub_lol_data() -> dict:
    html = HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', html, re.S)
    assert m, "#lol-data 없음"
    return json.loads(m.group(1))


def module_from(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================================================================ 1. aram-augments.json
class AramAugmentsSsotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load(AUG_PATH)
        cls.augs = cls.doc["augments"]
        cls.hub = hub_lol_data()
        cls.solo = load(LOL_DIR / "solo-snapshot.json")
        cls.allowed_cdn = set(load(IMAGE_REGISTRY)["hosts"]["allowed_cdn"])

    def test_counts_match_live_snapshot(self):
        d = self.doc
        self.assertEqual(d["game"], "lol")
        self.assertEqual(d["mode"], "aram-mayhem")
        self.assertEqual(d["patch"], "26.24")
        self.assertEqual(d["checked_at"], "2026-12-29")
        self.assertEqual(len(self.augs), 239)
        self.assertEqual(d["counts"]["total"], 239)
        self.assertEqual(len({a["name"] for a in self.augs}), 239)
        self.assertEqual(len({a["id"] for a in self.augs}), 239)
        self.assertEqual(sorted(a["rank"] for a in self.augs), list(range(1, 240)))
        self.assertEqual(d["counts"]["by_grade"], {"프리즘": 72, "골드": 96, "실버": 71})
        by_tier = d["counts"]["by_tier"]
        self.assertEqual(by_tier, {"S": 21, "A": 43, "B": 60, "C": 62, "D": 52})
        # 티어 셀이 비어 있는 1종(더욱 굳건한 태세)은 null 로 정직하게 둔다.
        self.assertEqual(d["counts"]["unranked_tier"], 1)
        self.assertEqual([a["name"] for a in self.augs if a["tier"] is None], ["더욱 굳건한 태세"])
        self.assertEqual(sum(by_tier.values()) + d["counts"]["unranked_tier"], 239)

    def test_all_83_previous_augments_preserved(self):
        old_names = {a["name"] for a in self.hub["augments"]}
        new_names = {a["name"] for a in self.augs}
        self.assertEqual(len(old_names), 83)
        self.assertTrue(old_names <= new_names)
        # 기존 83종은 증바GG 12-26 정밀 원문 효과를 유지
        old_effect = {a["name"]: a["effect"] for a in self.hub["augments"]}
        by = {a["name"]: a for a in self.augs}
        for name, eff in old_effect.items():
            self.assertEqual(by[name]["effect"], eff, name)
            self.assertEqual(by[name]["effect_source"], "증바GG 2026-12-26", name)
        self.assertEqual(self.doc["counts"]["effect_source"]["증바GG 2026-12-26"], 83)
        self.assertEqual(self.doc["counts"]["effect_source"]["LOL.PS 2026-12-29"], 152)
        self.assertEqual(self.doc["counts"]["effect_source"]["증바GG 1줄 요약"], 4)

    def test_every_augment_has_honest_fields(self):
        for a in self.augs:
            self.assertTrue(a["name"])
            self.assertIn(a["grade"], ("프리즘", "골드", "실버"))
            self.assertTrue(a["summary"].strip(), a["name"])
            self.assertTrue(a["effect"].strip(), a["name"])
            self.assertTrue(a["effect_source"], a["name"])
            self.assertIsInstance(a["pick_rate"], (int, float))
            self.assertGreaterEqual(a["pick_rate"], 0.0)
            self.assertLessEqual(a["pick_rate"], 100.0)
            # 216-A: 증바GG 아이콘(jeungba.gg)은 allowed_cdn 이 아니어서 외부 핫링크 금지 — icon_url=null · icon_source=null
            self.assertIsNone(a["icon_url"], a["name"])
            self.assertIsNone(a["icon_source"], a["name"])
            self.assertTrue(a["initials"])
            self.assertIsInstance(a["categories"], list)
            # 증바GG 분류 칸이 비어 있는 증강(예: 헤비·요새화)은 categories=[] 로 정직하게 둔다
            if a["category"]:
                self.assertTrue(a["categories"])
            for cat in a["categories"]:
                self.assertIn(cat, ("피해량", "저항", "보조", "속도", "아군", "일반", "퀘스트", "연계 퀘스트"), a["name"])
            self.assertLessEqual(len(a["best_champs"]), 4)
        self.assertEqual(self.doc["counts"]["with_lolps_id"], 235)
        # LOL.PS 교차 필드 — 이름·등급·클래스·추천 챔피언
        lp_aug = next(a for a in self.augs if a["name"] == "붐 앤 베이스")
        self.assertEqual(lp_aug["lolps_id"], "3078")
        self.assertEqual(lp_aug["tier"], "S")
        self.assertEqual(lp_aug["rank"], 1)
        self.assertEqual(lp_aug["best_champs"], ["camille", "ambessa", "fiora", "ekko"])
        self.assertEqual(lp_aug["lolps"]["recommended_champs"], ["피오라", "자헨", "헤카림"])
        self.assertIn("원거리", lp_aug["lolps"]["classes"])

    def test_no_icon_url_outside_allowed_cdn(self):
        # 허가 호스트 계약: icon_url 이 있다면 data/image-registry.json allowed_cdn 호스트만 (현재는 전부 null)
        for a in self.augs:
            if a["icon_url"] is not None:
                host = re.sub(r"^https?://([^/]+)/.*$", r"\1", a["icon_url"])
                self.assertIn(host, self.allowed_cdn, f"{a['name']} icon_url 미허가 호스트 {host}")
        self.assertEqual(self.doc["counts"]["with_icon"], 0)
        self.assertEqual(sum(1 for a in self.augs if a["icon_url"]), 0)
        raw = AUG_PATH.read_text(encoding="utf-8")
        self.assertNotIn("jeungba.gg/img/", raw)
        # 남은 jeungba.gg 는 이미지가 아닌 근거 페이지 인용 URL(source.primary/sources[0]) 뿐
        self.assertTrue(self.doc["source"]["primary"]["url"].startswith("https://jeungba.gg/"))
        self.assertTrue(self.doc["source"]["sources"][0]["url"].startswith("https://jeungba.gg/"))

    def test_choseong_and_alias_index(self):
        idx = self.doc["initial_index"]
        by_initial = idx["by_initial"]
        by_alias = idx["by_alias"]
        for a in self.augs:
            self.assertEqual(a["initials"], choseong(a["name"]), a["name"])
            self.assertIn(a["name"], by_initial.get(a["initials"], []), a["name"])
            for al in a["aliases"]:
                self.assertEqual(by_alias.get(al), a["name"], al)
                self.assertIn(a["name"], by_initial.get(choseong(al), []), al)
        # 실측 예: 붐 앤 베이스 → ㅂㅇㅂㅇㅅ, 별칭 붐베 / 거인 학살자 → ㄱㅇㅎㅅㅈ, 별칭 거학
        self.assertIn("붐 앤 베이스", by_initial["ㅂㅇㅂㅇㅅ"])
        self.assertEqual(by_alias["붐베"], "붐 앤 베이스")
        self.assertIn("거인 학살자", by_initial["ㄱㅇㅎㅅㅈ"])
        self.assertEqual(by_alias["거학"], "거인 학살자")
        self.assertEqual(idx["augment_count"], 239)
        self.assertGreater(idx["alias_keys"], 200)

    def test_best_champs_reference_real_champions(self):
        valid = {c["id"].lower() for c in self.solo["champions"]}
        slugs = {a["id"] for a in self.augs}
        for a in self.augs:
            for c in a["best_champs"]:
                self.assertIn(c, valid, f"{a['name']} best_champ {c}")
            for s in a["synergy_augments"]:
                self.assertIn(s, slugs, f"{a['name']} synergy {s}")


# ============================================================================ 2. aram-augment-scores.json
class AramAugmentScoresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load(SCORES_PATH)
        cls.aug = load(AUG_PATH)
        cls.live = load(LIVE_PATH)
        cls.hub = hub_lol_data()
        cls.solo = load(LOL_DIR / "solo-snapshot.json")
        cls.solo_by_id = {c["id"]: c for c in cls.solo["champions"]}
        cls.by_name = {a["name"]: a for a in cls.aug["augments"]}
        cls.aug_names = set(cls.by_name)
        cls.champs = cls.doc["champions"]

    def test_shape_and_contract_for_214b(self):
        d = self.doc
        self.assertEqual(d["game"], "lol")
        self.assertEqual(d["kind"], "aram-augment-scores-ssot")
        self.assertEqual(d["checked_at"], "2026-12-29")
        self.assertEqual(len(self.champs), 24)
        self.assertEqual([c["id"] for c in self.champs], [c["id"] for c in self.hub["champs"]])
        self.assertIn("augScores", d["consumer_contract"])
        self.assertIn("scoreBasis", d["consumer_contract"])
        self.assertEqual(set(d["basis_legend"]), {"verified", "editorial", "heuristic", "unscored"})
        self.assertEqual(d["counts"]["augments_total"], 239)
        self.assertEqual(d["counts"]["total_pairs"], 239 * 24)

    def test_scores_basis_evidence_consistent(self):
        total = {"verified": 0, "editorial": 0, "heuristic": 0}
        for c in self.champs:
            scores, basis, ev = c["augScores"], c["scoreBasis"], c["scoreEvidence"]
            self.assertEqual(set(scores), set(basis))
            self.assertEqual(set(scores), set(ev))
            for name, sc in scores.items():
                self.assertIn(name, self.aug_names, f"{c['id']} 미등록 증강 {name}")
                self.assertIsInstance(sc, int, name)
                self.assertGreaterEqual(sc, 1)
                self.assertLessEqual(sc, 100)
                self.assertIn(basis[name], ("verified", "editorial", "heuristic"), name)
                self.assertTrue(ev[name], name)
                total[basis[name]] += 1
            self.assertEqual(c["scoredCount"], len(scores))
            self.assertEqual(c["unscoredCount"], 239 - len(scores))
            self.assertEqual(c["basisCounts"]["verified"], sum(1 for v in basis.values() if v == "verified"))
            self.assertEqual(c["basisCounts"]["editorial"], sum(1 for v in basis.values() if v == "editorial"))
            self.assertEqual(c["basisCounts"]["heuristic"], sum(1 for v in basis.values() if v == "heuristic"))
            self.assertEqual(c["basisCounts"]["unscored"], c["unscoredCount"])
        self.assertEqual(total, self.doc["counts"]["by_basis"])
        self.assertEqual(sum(total.values()), self.doc["counts"]["pairs_scored"])
        self.assertEqual(sum(total.values()) + self.doc["counts"]["unscored_pairs"], 239 * 24)

    def test_heuristic_never_reaches_s_grade_and_formula_matches(self):
        for c in self.champs:
            for name, sc in c["augScores"].items():
                b = c["scoreBasis"][name]
                if b == "heuristic":
                    self.assertLess(sc, 88, f"{c['id']} {name} heuristic {sc} 가 S(88) 이상")
        # 루브릭 재계산: verified/heuristic 전수
        for c in self.champs:
            for name, sc in c["augScores"].items():
                b = c["scoreBasis"][name]
                if b == "editorial":
                    continue
                a = self.by_name[name]
                tier, pick = a["tier"], a["pick_rate"]
                if b == "heuristic":
                    exp = max(50, min(87, TIER_BASE_H[tier] + pick_bonus(pick, [(5.0, 3), (3.0, 2), (1.5, 1)])))
                else:
                    ev = c["scoreEvidence"][name]
                    bonus = 3 if ("증바GG:잘맞는챔피언" in ev or "증바GG:조건부S" in ev) else 1
                    exp = max(60, min(99, TIER_BASE_V[tier] + pick_bonus(pick, [(5.0, 4), (3.0, 3), (1.5, 2), (0.5, 1)]) + bonus))
                self.assertEqual(sc, exp, f"{c['id']} {name} {b}")

    def test_original_168_editorial_pairs_preserved(self):
        hub_by = {c["id"]: c for c in self.hub["champs"]}
        n = 0
        for c in self.champs:
            h = hub_by[c["id"]]
            self.assertEqual(len(h["augScores"]), 7)
            for name, sc in h["augScores"].items():
                n += 1
                self.assertEqual(c["augScores"].get(name), sc, f"{c['id']} {name} 기존 점수 보존")
                self.assertEqual(c["scoreBasis"].get(name), "editorial", f"{c['id']} {name}")
            self.assertEqual(c["augWhy"], h.get("augWhy") or {})
        self.assertEqual(n, 168)
        self.assertEqual(self.doc["counts"]["by_basis"]["editorial"], 168)

    def test_coverage_expanded_materially(self):
        d = self.doc["counts"]
        self.assertGreaterEqual(d["pairs_scored"], 2500)
        self.assertGreaterEqual(d["coverage_pct"], 40.0)
        self.assertLess(d["three_pick_estimate"]["all_unscored_pct_avg"], 20.0)
        self.assertEqual(d["three_pick_estimate"]["baseline_before_214a"]["all_unscored_pct"], 76.51)
        self.assertGreater(d["by_basis"]["verified"], 100)
        self.assertGreater(d["by_basis"]["heuristic"], 1500)

    def test_live_tier_reconciliation_present(self):
        live_by_slug = {c["slug"]: c for c in self.live["champions"]}
        for c in self.champs:
            lt = live_by_slug[c["id"].lower()]
            self.assertEqual(c["live_tier"], lt["live_tier"])
            self.assertEqual(c["live_rank_in_tier"], lt["rank_in_tier"])
            self.assertEqual(c["conditional_s_augment"], lt["conditional_s_augment"])
            self.assertIn(c["tier_reconciliation"], ("aligned", "editorial_higher", "editorial_lower"))
        # 애쉬: 편집 S+ vs 라이브 D — 차이를 숨기지 않는다
        ashe = next(c for c in self.champs if c["id"] == "Ashe")
        self.assertEqual((ashe["editorial_tier"], ashe["live_tier"]), ("S+", "D"))
        self.assertEqual(ashe["conditional_s_augment"], "대마법사")
        self.assertEqual(ashe["tier_reconciliation"], "editorial_higher")


# ============================================================================ 3. champion-live-tier.json
class ChampionLiveTierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load(LIVE_PATH)
        cls.hub = hub_lol_data()

    def test_173_live_tier_table(self):
        d = self.doc
        self.assertEqual(d["kind"], "champion-live-tier-table")
        self.assertEqual(d["patch"], "26.24")
        self.assertEqual(d["checked_at"], "2026-12-29")
        champs = d["champions"]
        self.assertEqual(len(champs), 173)
        self.assertEqual(len({c["slug"] for c in champs}), 173)
        self.assertEqual(d["counts"]["by_tier"], {"OP": 3, "S": 13, "A": 32, "B": 64, "C": 34, "D": 27})
        self.assertEqual(sum(d["counts"]["by_tier"].values()), 173)
        self.assertEqual(d["counts"]["with_conditional_s"], 50)
        for c in champs:
            self.assertIn(c["live_tier"], ("OP", "S", "A", "B", "C", "D"))
            self.assertGreaterEqual(c["rank_in_tier"], 1)

    def test_editorial_vs_live_24(self):
        rec = self.doc["editorial_vs_live_24"]
        self.assertEqual(len(rec["champions"]), 24)
        self.assertEqual([r["id"] for r in rec["champions"]], [c["id"] for c in self.hub["champs"]])
        counts = rec["counts"]
        self.assertEqual(sum(counts.values()), 24)
        self.assertEqual(counts, {"aligned": 3, "editorial_higher": 21, "editorial_lower": 0})
        for r, h in zip(rec["champions"], self.hub["champs"]):
            self.assertEqual(r["editorial_tier"], h["tier"])
            self.assertEqual(r["reconciliation"], "aligned" if r["editorial_tier"] == r["live_tier"] else "editorial_higher")


# ============================================================================ 4. duo-synergy low_sample
class DuoLowSampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.duo = load(DUO_PATH)

    def test_low_sample_games_under_2000(self):
        duos = self.duo["duos"]
        self.assertEqual(len(duos), 432)
        rule = self.duo["low_sample_rule"]
        self.assertEqual(rule["threshold_games"], 2000)
        low = [d for d in duos if d["low_sample"]]
        self.assertEqual(len(low), 146)
        self.assertEqual(self.duo["counts"]["low_sample"], 146)
        self.assertEqual(self.duo["counts"]["low_sample_threshold_games"], 2000)
        for d in duos:
            self.assertEqual(d["low_sample"], d["games"] < 2000, d["id"])
        self.assertEqual(min(d["games"] for d in duos), 951)
        self.assertEqual(len(low), sum(1 for d in duos if d["games"] < 2000))
        self.assertEqual(sum(1 for d in duos if d["games"] >= 2000), 432 - 146)


# ============================================================================ 5. 정직 메타 병기
class HonestMetaTests(unittest.TestCase):
    def test_synergy_counter_meta_has_live_tier_reconciliation(self):
        syn = load(SYN_PATH)
        live = {c["slug"]: c for c in load(LIVE_PATH)["champions"]}
        self.assertEqual(len(syn["champions"]), 24)
        for c in syn["champions"]:
            lt = live[c["id"].lower()]
            self.assertEqual(c["live_tier"], lt["live_tier"], c["id"])
            self.assertEqual(c["live_conditional_s_augment"], lt["conditional_s_augment"])
            self.assertIn("증바GG", c["live_tier_source"])
            self.assertEqual(c["tier_reconciliation"]["status"],
                             "aligned" if c["tier"] == c["live_tier"] else "editorial_higher")
        rec = syn["live_tier_reconciliation"]
        self.assertEqual(rec["counts"], {"aligned": 3, "editorial_higher": 21, "editorial_lower": 0})
        self.assertEqual(rec["file"], "data/lol/champion-live-tier.json")

    def test_daily_honey_has_live_tier_note(self):
        honey = load(HONEY_PATH)
        rec = honey["live_tier_reconciliation"]
        self.assertEqual(rec["counts"], {"aligned": 3, "editorial_higher": 21, "editorial_lower": 0})
        self.assertEqual(rec["file"], "data/lol/champion-live-tier.json")
        # 기존 구조(편집 티어)는 그대로다
        self.assertTrue(all(x["tier"] in ("S+", "S", "A") for x in honey["ranking"]))


# ============================================================================ 6. build.py copy_lol_data_json
class BuildCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.td = pathlib.Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_copy_lol_data_json_writes_dist_lol(self):
        mod = module_from(BUILD_SCRIPT, "build_214a_test")
        root = self.td / "root"
        dist = self.td / "dist"
        (root / "data" / "lol").mkdir(parents=True)
        for name in ("aram-augments.json", "aram-augment-scores.json", "champion-live-tier.json"):
            shutil.copyfile(LOL_DIR / name, root / "data" / "lol" / name)
        (dist / "lol").mkdir(parents=True)
        res = mod.copy_lol_data_json(root, dist, ("aram-augments.json", "aram-augment-scores.json",
                                                  "champion-live-tier.json", "없는파일.json"))
        self.assertEqual(len(res["copied"]), 3)
        self.assertEqual(res["missing"], ["없는파일.json"])
        for name in res["copied"]:
            self.assertEqual((dist / "lol" / name).read_bytes(), (root / "data" / "lol" / name).read_bytes())
        # 기본 목록은 data/lol 의 7개 SSOT 를 모두 담는다
        self.assertEqual(len(mod.LOL_DATA_FILES), 7)
        for name in mod.LOL_DATA_FILES:
            self.assertTrue((LOL_DIR / name).is_file(), name)

    def test_corrupt_json_stops_build(self):
        mod = module_from(BUILD_SCRIPT, "build_214a_test2")
        root = self.td / "badroot"
        dist = self.td / "baddist"
        (root / "data" / "lol").mkdir(parents=True)
        (root / "data" / "lol" / "aram-augments.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(SystemExit):
            mod.copy_lol_data_json(root, dist, ("aram-augments.json",))
        self.assertFalse((dist / "lol" / "aram-augments.json").exists())

    def test_build_main_calls_copy_lol_data_json(self):
        text = BUILD_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("def copy_lol_data_json(", text)
        self.assertIn("copy_lol_data_json(ROOT, DIST)", text)


# ============================================================================ 7. sync_tft_meta 보강
class SyncTftMetaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = module_from(SYNC_SCRIPT, "sync_tft_meta_214a_test")
        cls.meta = load(TFT_META)

    def test_preserved_audit_extras_keeps_manual_audit_keys(self):
        extras = self.mod.preserved_audit_extras(self.meta)
        for key in ("icon_urls", "trust_audit_189a", "traits_count_reverified"):
            self.assertIn(key, extras, key)
            self.assertEqual(extras[key], self.meta["audit"][key])
        for rebuilt in ("tier_rule", "unverified", "traits"):
            self.assertNotIn(rebuilt, extras)
        self.assertEqual(self.mod.preserved_audit_extras(None), {})
        self.assertEqual(self.mod.preserved_audit_extras({}), {})
        self.assertEqual(self.mod.preserved_audit_extras({"audit": "x"}), {})

    def test_build_snapshot_preserves_audit_extensions(self):
        mod = module_from(SYNC_SCRIPT, "sync_tft_meta_214a_test3")
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            meta_copy = td / "meta.json"
            prev = json.loads(TFT_META.read_text(encoding="utf-8"))
            prev["audit"]["보존센티널"] = {"ok": True}
            meta_copy.write_text(json.dumps(prev, ensure_ascii=False), encoding="utf-8")
            mod.META_PATH = meta_copy
            dd_path = mod.latest_cached_ddragon()
            opgg_path = mod.latest_cached_opgg()
            hub_text, hub_data = mod.read_hub()
            dd = mod.read_json(dd_path)
            opgg = mod.read_json(opgg_path)
            from datetime import datetime
            now = datetime.fromisoformat(prev["updated_at"])
            rebuilt, problems = mod.build_snapshot(hub_data, dd, opgg, now, None, prev.get("meta_checked_before"))
            self.assertEqual(problems, [])
            for key in ("icon_urls", "trust_audit_189a", "traits_count_reverified", "보존센티널"):
                self.assertIn(key, rebuilt["audit"], key)
            self.assertIn("tier_rule", rebuilt["audit"])
            self.assertIn("unverified", rebuilt["audit"])
            self.assertIn("traits", rebuilt["audit"])

    def test_update_tool_pages_updated_only_touches_target(self):
        mod = module_from(SYNC_SCRIPT, "sync_tft_meta_214a_test4")
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "tool-pages.json"
            original = load(TOOL_PAGES)
            for t in original["tools"]:
                if t["id"] == "tft-item-combiner":
                    t["updated"] = "2026-12-26"
            p.write_text(json.dumps(original, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            out = mod.update_tool_pages_updated("2026-12-29", p)
            self.assertEqual(out, "2026-12-29")
            after = load(p)
            self.assertEqual(next(t for t in after["tools"] if t["id"] == "tft-item-combiner")["updated"], "2026-12-29")
            # 다른 도구는 그대로
            before_other = {t["id"]: t.get("updated") for t in original["tools"] if t["id"] != "tft-item-combiner"}
            after_other = {t["id"]: t.get("updated") for t in after["tools"] if t["id"] != "tft-item-combiner"}
            self.assertEqual(before_other, after_other)
            # 없는 파일은 None
            self.assertIsNone(mod.update_tool_pages_updated("2026-12-29", pathlib.Path(td) / "nope.json"))

    def test_sync_script_mentions_tool_pages_and_audit_preservation(self):
        text = SYNC_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("update_tool_pages_updated", text)
        self.assertIn("preserved_audit_extras", text)
        self.assertIn("tft-item-combiner", text)


# ============================================================================ 8. sync-search-data.mjs tft/items
class SyncSearchDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SEARCH_SYNC.read_text(encoding="utf-8")

    def test_tft_items_json_added_without_breaking_195a_contract(self):
        # 214-A: tft/items.json 복사 추가 — 기존 195-A 계약(필수 6 · 선택 2 · manifest.files 8) 은 그대로 유지
        # 225-A 정합: 218-A에서 ARC 82항목(games/arc-raiders/loadout-compare-v2.json)도 extra 에 추가됨
        # 232-A 정합: 메이플 보스 56·직업 15(maplestory/maple-data.json)도 extra 에 추가됨
        self.assertRegex(
            self.text,
            r'EXTRA_SEARCH_DATA_FILES = \[\s*"tft/items\.json",\s*"games/arc-raiders/loadout-compare-v2\.json",\s*"maplestory/maple-data\.json",?\s*\]',
        )
        self.assertIn("copyExtraSearchFile", self.text)
        files = re.findall(r'file:\s*"([^"]+)"', self.text)
        self.assertEqual(len(files), 8, files)  # SEARCH_DATA_FILES 는 8개 그대로
        self.assertIn('"tft/items.json"', self.text)
        self.assertIn('"maplestory/maple-data.json"', self.text)
        self.assertIn('required: true', self.text)

    def test_manifest_extra_files_includes_tft_items(self):
        node = shutil.which("node") or ("/workspace/tools/node/bin/node"
                                        if pathlib.Path("/workspace/tools/node/bin/node").is_file() else None)
        if not node:
            self.skipTest("node 없음")
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            proc = subprocess.run([node, str(SEARCH_SYNC), "--source", str(ROOT / "data"), "--target", str(td)],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            manifest = json.loads((td / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["ok"], manifest["errors"])
            self.assertEqual(len(manifest["files"]), 8)
            extra = [f["file"] for f in manifest.get("extra_files") or []]
            # 225-A 정합: 218-A의 ARC 항목 · 232-A의 메이플 항목이 extra 에 추가되어 3건
            self.assertEqual(extra, ["tft/items.json", "games/arc-raiders/loadout-compare-v2.json", "maplestory/maple-data.json"])
            self.assertTrue((td / "tft" / "items.json").is_file())
            self.assertEqual((td / "tft" / "items.json").read_bytes(), (ROOT / "data" / "tft" / "items.json").read_bytes())
            self.assertTrue((td / "games" / "arc-raiders" / "loadout-compare-v2.json").is_file())
            self.assertTrue((td / "maplestory" / "maple-data.json").is_file())
            self.assertEqual((td / "maplestory" / "maple-data.json").read_bytes(), (ROOT / "data" / "maplestory" / "maple-data.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
