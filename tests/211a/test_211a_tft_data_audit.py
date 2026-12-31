#!/usr/bin/env python3
"""211-A: data/tft/** 전수 정합 감사 + items.json(ID·한글명·별칭·초성) 검증.

    python3 -m pytest tests/211a/test_211a_tft_data_audit.py -v

검증 범위
  1) meta.json 신선도·버전 — hub #tft-data patch.currentVersion/checked · ddragon 캐시 ·
     data/patch-pipeline.json(games.tft) · README 와 일치. 추측 수치 0건(모든 수치가 출처로 추적됨).
  2) 덱 11종 정합 — 코스트=Data Dragon tft-champion cost · 7코스트 공식 4종 제한 · 아이템 36종 내 ·
     시너지 id/icon=Data Dragon tft-trait · stats=OP.GG comp 원본값(반올림 규칙) · tier 규칙(avg<4.30→S) ·
     sample_boards 4×7 좌표=덱 pos · star/cost/items 일치.
  3) 링크 — 현재 참조하는 아이콘 URL(유닛·시너지·아이템 44종·TFT 전용 3종) 전부 link_audit 200 OK.
  4) items.json — 8 재료 + 36 완성템: Data Dragon tft-item id↔한글명 대조 · 조합 36쌍 전수(빠짐·중복 0) ·
     아이콘 200 OK · 덱 사용 매핑(meta 덱 units 기준) · 별칭·초성 검색 누락 0 · 검색 키 충돌 0 ·
     초성(정식명) 충돌 0 · 재료→완성템/메타 덱 전환 가이드(builds/decks) 정합.
"""
from __future__ import annotations

import collections
import datetime as dt
import itertools
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TFT_DIR = ROOT / "data" / "tft"
HUB_HTML = ROOT / "site" / "extra" / "tft" / "index.html"
META_PATH = TFT_DIR / "meta.json"
ITEMS_PATH = TFT_DIR / "items.json"
README_PATH = TFT_DIR / "README.md"
PIPELINE_PATH = ROOT / "data" / "patch-pipeline.json"
LINK_AUDIT_PATH = TFT_DIR / "sources" / "link_audit_2026-12-26.json"


def latest_opgg_path() -> pathlib.Path:
    """214-A: 가장 최근 OP.GG 조합 캐시(opgg_comps_YYYY-MM-DD.json)를 파일명으로 동적 선택.

    meta.json 이 언제 동기화됐든(213-C: 2026-12-29) 그 기준 스냅샷과 대조하도록 날짜 하드코딩을 제거했다.
    """
    paths = sorted((TFT_DIR / "sources").glob("opgg_comps_*.json"))
    assert paths, "data/tft/sources/opgg_comps_*.json 이 없습니다"
    return paths[-1]


OPGG_PATH = latest_opgg_path()

CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
POS_RE = re.compile(r"^[0-3]-[0-6]$")
ALLOWED_COSTS = {1, 2, 3, 4, 5, 7}
SEVEN_COST_UNITS = {"스미치", "라칸", "소나", "내셔 남작"}


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def hub_data() -> dict:
    html = HUB_HTML.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', html, re.S)
    assert m, "hub #tft-data 없음"
    return json.loads(m.group(1))


def initials(text: str) -> str:
    out = []
    for ch in str(text):
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            out.append(CHO[(code - 0xAC00) // 588])
        elif ch.isascii() and ch.isalnum():
            out.append(ch.lower())
    return "".join(out)


def norm(text: str) -> str:
    return re.sub(r"[\s\.\,\/\|\'\"\:\;\+\-\(\)\{\}·]+", "", str(text).lower())


class TftMetaAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = load_json(META_PATH)
        cls.hub = hub_data()
        cls.dd = load_json(TFT_DIR / "sources" / f"ddragon_{json.loads(META_PATH.read_text(encoding='utf-8'))['ddragon_version']}.json")
        cls.opgg = load_json(latest_opgg_path())
        cls.link_audit = load_json(LINK_AUDIT_PATH)
        cls.pipeline = load_json(PIPELINE_PATH)

    # ------------------------------------------------------------------ 1. 신선도·버전
    def test_versions_and_freshness_match_sources(self):
        meta, hub = self.meta, self.hub
        self.assertEqual(meta["schema_version"], "1.0")
        self.assertEqual(meta["game"], "tft")
        self.assertEqual(meta["patch_version"], hub["patch"]["currentVersion"])
        # 246-A: data/tft/meta.json 은 3시간 라이브 갱신된다 — 정적 허브 #tft-data(뮤즈 246-B 독점)는 마지막 허브 반영 시점이라
        #   meta_checked 가 hub patch.checked 보다 앞설 수 있다(뒤처지면 안 된다).
        hub_checked = dt.date.fromisoformat(hub["patch"]["checked"])
        self.assertGreaterEqual(dt.date.fromisoformat(meta["meta_checked"]), hub_checked)
        self.assertEqual(meta["checked_at"], meta["meta_checked"])
        self.assertEqual(meta["patch_since"], hub["patch"]["since"])
        self.assertEqual(meta["ddragon_version"], self.dd["version"])
        self.assertTrue(str(meta["updated_at"]).endswith("+09:00"))
        self.assertRegex(meta["meta_checked"], r"^\d{4}-\d{2}-\d{2}$")
        # 패치 파이프라인(다음 패치 일정·신선도 기준)과 일치 — 214-A: checked_at 날짜 하드코딩 제거, 동적 파생.
        # meta_checked(마지막 동기화)는 패치 파이프라인 checked_at(패치 일정 마지막 확인일) 이후일 수 있다.
        pipe = self.pipeline["games"]["tft"]
        self.assertEqual(pipe["version"], meta["patch_version"])
        pipe_checked = dt.date.fromisoformat(pipe["checked_at"])
        checked = dt.date.fromisoformat(meta["meta_checked"])
        next_patch = dt.date.fromisoformat(pipe["next_patch_at"])
        self.assertGreaterEqual(checked, pipe_checked, "meta 동기화가 패치 일정 확인일보다 먼저일 수 없다")
        self.assertLessEqual(checked, next_patch, "meta_checked 는 다음 패치일 이전이어야 한다")
        self.assertLessEqual((checked - pipe_checked).days, pipe["stale_after_days"],
                             "meta_checked 가 패치 파이프라인 확인일로부터 stale_after_days 를 넘었다")
        self.assertGreater(next_patch, pipe_checked, "next_patch_at 은 checked_at 이후여야 한다")
        # ddragon URL bases = 버전·경로 고정
        dd = meta["ddragon"]
        v = meta["ddragon_version"]
        self.assertTrue(dd["champion_base"].endswith(f"/cdn/{v}/img/champion/"))
        self.assertTrue(dd["tft_champion_base"].endswith(f"/cdn/{v}/img/tft-champion/"))
        self.assertTrue(dd["tft_item_base"].endswith(f"/cdn/{v}/img/tft-item/"))
        self.assertTrue(dd["tft_trait_base"].endswith(f"/cdn/{v}/img/tft-trait/"))
        # 증강 등급은 19.1 판단 유지 명시(19.2 재판정 출처 없음)
        self.assertEqual(meta["augment_patch"], "19.1")
        self.assertIn("19.2", meta["augment_patch_note"])
        # README 가 같은 버전·핵심 수치를 서술
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertIn(f"패치 `{meta['patch_version']}`", readme)
        self.assertIn(meta["ddragon_version"], readme)

    # ------------------------------------------------------------------ 2. 덱 정합·추적성
    def test_decks_traceable_to_opgg_and_tierp_rule(self):
        meta = self.meta
        decks = meta["decks"]
        self.assertEqual(len(decks), 11)
        self.assertEqual(len({d["id"] for d in decks}), 11)
        self.assertEqual(len({d["name"] for d in decks}), 11)
        comps = {c["id"]: c for c in self.opgg.get("comps") or []}
        self.assertGreaterEqual(len(comps), 1)
        tiers = collections.Counter()
        for d in decks:
            st = d["stats"]
            # tier 규칙 실측
            exp_tier = "S" if st["avg_place"] < 4.30 else "A"
            self.assertEqual(d["tier"], exp_tier, d["id"])
            tiers[d["tier"]] += 1
            # 4대 지표 범위·부등식
            self.assertGreaterEqual(st["avg_place"], 1.0)
            self.assertLessEqual(st["avg_place"], 8.0)
            for k in ("top4_rate", "win_rate", "pick_rate"):
                self.assertGreaterEqual(st[k], 0.0, d["id"])
                self.assertLessEqual(st[k], 1.0, d["id"])
            self.assertLessEqual(st["win_rate"], st["top4_rate"])
            # 모든 수치가 OP.GG 원본 comp 에서 그대로 파생(날조 0건)
            src = d["stats_source"]
            self.assertEqual(src["provider"], "op.gg")
            comp = comps.get(src["comp_id"])
            self.assertIsNotNone(comp, f"{d['id']} OP.GG comp {src['comp_id']} 없음")
            self.assertEqual(src["comp_name"], comp["name"])
            self.assertEqual(st["avg_place"], round(comp["avg"], 2))
            self.assertEqual(st["top4_rate"], round(comp["top4"] / 100.0, 4))
            self.assertEqual(st["win_rate"], round(comp["win"] / 100.0, 4))
            self.assertEqual(st["pick_rate"], round(comp["pick"] / 100.0, 4))
            self.assertEqual(st["games"], int(comp["games"]))
            # 매칭 신뢰도·잠정 표시
            match = src["match"]
            self.assertIn(match["confidence"], ("high", "medium", "low", "manual"))
            self.assertEqual(match["provisional"], match["confidence"] == "low")
        # 214-A: 티어 분포(12-26 S 5·A 6 → 12-29 S 3·A 8)는 스냅샷마다 바뀐다 — 고정 건수를 하드코딩하지 않고 규칙 파생값과만 대조한다.
        self.assertEqual(set(tiers), {"S", "A"})
        self.assertEqual(sum(tiers.values()), len(decks))
        self.assertEqual(tiers, collections.Counter(
            "S" if d["stats"]["avg_place"] < 4.30 else "A" for d in decks))

    def test_units_cost_icon_items_and_traits_match_ddragon(self):
        meta, dd = self.meta, self.dd
        hub_by_id = {d["id"]: d for d in self.hub["decks"]}
        item_names = {c["n"] for c in self.hub["components"]} | {i["n"] for i in self.hub["items"]}
        for d in meta["decks"]:
            self.assertGreaterEqual(len(d["units"]), 7, d["id"])
            self.assertEqual(len({u["name"] for u in d["units"]}), len(d["units"]))
            for u in d["units"]:
                ent = dd["tft_champions"].get(u["name"])
                self.assertIsNotNone(ent, f"{d['id']} '{u['name']}' Data Dragon tft-champion 없음")
                self.assertEqual(u["cost"], ent["cost"], f"{d['id']} '{u['name']}' cost")
                self.assertIn(u["cost"], ALLOWED_COSTS)
                if u["cost"] == 7:
                    self.assertIn(u["name"], SEVEN_COST_UNITS)
                self.assertIn(u["star"], (1, 2, 3))
                self.assertRegex(u["pos"], POS_RE)
                self.assertIsInstance(u["items"], list)
                self.assertLessEqual(len(u["items"]), 3)
                for it in u["items"]:
                    self.assertIn(it, item_names, f"{d['id']} '{u['name']}' 미등록 아이템 {it}")
                # 아이콘: Data Dragon 공식 경로만
                if u["champion_id"] in set(dd.get("champion_ids") or []):
                    self.assertTrue(u["icon"].endswith(f"/img/champion/{u['champion_id']}.png"), u["icon"])
                else:
                    self.assertTrue(u["icon"].endswith("/img/tft-champion/" + ent["icon"]), u["icon"])
                    self.assertIn(u["champion_id"], meta["tft_only_icons"])
            # 시너지: Data Dragon tft-trait id/icon 일치 · count/short_label 규칙
            self.assertEqual([t["name"] for t in d["traits_meta"]], d["traits"])
            for t in d["traits_meta"]:
                tra = dd["tft_traits"].get(t["name"])
                self.assertIsNotNone(tra, f"{d['id']} 시너지 '{t['name']}' Data Dragon 없음")
                self.assertEqual(t["id"], tra["id"])
                self.assertEqual(t["icon"], tra["icon"])
                self.assertTrue(t["icon_url"].endswith("/img/tft-trait/" + tra["icon"]), t["icon_url"])
                if t["count"] is None:
                    self.assertEqual(t["short_label"], t["name"])
                    self.assertEqual(t["count_source"], "none")
                else:
                    self.assertIsInstance(t["count"], int)
                    self.assertGreater(t["count"], 0)
                    self.assertEqual(t["short_label"], f"{t['count']}{t['name']}")
                    self.assertEqual(t["count_source"], "opgg-comp")
            # 허브 덱과 동일한 유닛·아이템 순서
            hub_deck = hub_by_id.get(d["id"])
            self.assertIsNotNone(hub_deck, f"허브에 덱 {d['id']} 없음")
            hub_units = {u["n"]: u for u in hub_deck["units"]}
            for u in d["units"]:
                self.assertIn(u["name"], hub_units)
                self.assertEqual(list(hub_units[u["name"]].get("items") or []), u["items"])

    def test_sample_boards_match_decks(self):
        meta = self.meta
        boards = meta["sample_boards"]
        self.assertEqual(len(boards), len(meta["decks"]))
        by_id = {b["deck_id"]: b for b in boards}
        for d in meta["decks"]:
            b = by_id.get(d["id"])
            self.assertIsNotNone(b, d["id"])
            self.assertEqual((b["rows"], b["cols"]), (4, 7))
            deck_units = {u["name"]: u for u in d["units"]}
            seen = set()
            for bu in b["units"]:
                self.assertIn(bu["name"], deck_units, f"{d['id']} 보드 유닛 {bu['name']}")
                du = deck_units[bu["name"]]
                self.assertEqual(bu["pos"], du["pos"])
                self.assertEqual(bu["pos"], f"{bu['row']}-{bu['col']}")
                self.assertEqual(bu["star"], du["star"])
                self.assertEqual(bu["cost"], du["cost"])
                self.assertEqual(bu["items"], du["items"])
                self.assertTrue(0 <= bu["row"] <= 3 and 0 <= bu["col"] <= 6)
                seen.add((bu["row"], bu["col"]))
            self.assertEqual(len(seen), len(b["units"]))
            self.assertEqual(len(b["units"]), sum(1 for u in d["units"] if u.get("pos")))

    def test_traits_catalog_is_complete(self):
        meta, dd = self.meta, self.dd
        catalog = meta["traits_meta"]
        used = {t for d in meta["decks"] for t in d["traits"]}
        self.assertEqual(set(catalog), used)
        for name, cat in catalog.items():
            self.assertEqual(cat["name"], name)
            tra = dd["tft_traits"].get(name)
            self.assertIsNotNone(tra, name)
            self.assertEqual(cat["id"], tra["id"])
            self.assertTrue(cat["icon_url"].endswith("/img/tft-trait/" + tra["icon"]))
            expect_decks = sorted({d["id"] for d in meta["decks"] if name in d["traits"]})
            self.assertEqual(sorted(cat["decks"]), expect_decks)

    # ------------------------------------------------------------------ 3. 아이콘 링크 실측
    def test_every_referenced_icon_url_is_link_audit_200(self):
        meta = self.meta
        status = {r["url"]: r["status"] for r in self.link_audit["results"]}
        self.assertEqual(self.link_audit["broken"], 0)
        self.assertEqual(self.link_audit["ok"], self.link_audit["total"])
        self.assertEqual(self.link_audit["item_name_mismatch"], 0)
        self.assertEqual(self.link_audit["unit_icon_mismatch"], 0)
        self.assertEqual(self.link_audit["trait_icon_mismatch"], 0)
        refs = set()
        for d in meta["decks"]:
            for u in d["units"]:
                refs.add(u["icon"])
            for t in d["traits_meta"]:
                refs.add(t["icon_url"])
        for info in meta["tft_only_icons"].values():
            refs.add(info["url"])
        items_doc = load_json(ITEMS_PATH)
        for c in items_doc["components"]:
            refs.add(c["icon"])
        for it in items_doc["items"]:
            refs.add(it["icon"])
        missing = sorted(u for u in refs if status.get(u) != 200)
        self.assertEqual(missing, [], f"link_audit 200 아닌 참조 URL: {missing[:5]}")

    # ------------------------------------------------------------------ 4. 미확인·가정 목록
    def test_unverified_list_explicit_and_no_silent_guesses(self):
        meta = self.meta
        unv = meta["audit"]["unverified"]
        self.assertIsInstance(unv, list)
        joined = "\n".join(unv)
        for needle in ("augment_patch: 19.1", "star_source='default-2star'", "pos/pos_estimated", "items: 허브 편집"):
            self.assertIn(needle, joined)
        # low confidence 덱은 전부 unverified 에 명시되고 provisional=true
        low = [d for d in meta["decks"] if d["stats_source"]["match"]["confidence"] == "low"]
        self.assertEqual([d["id"] for d in low], ["qiyana"])
        for d in low:
            self.assertIn(f"{d['id']}: OP.GG", joined)
            self.assertTrue(all(t["provisional"] for t in d["traits_meta"]))
        # count=null 특성 전부 명시
        for d in meta["decks"]:
            for t in d["traits_meta"]:
                if t["count"] is None:
                    self.assertIn(f"{d['id']}: 시너지 '{t['name']}'", joined)


class TftItems211aTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_json(ITEMS_PATH)
        cls.meta = load_json(META_PATH)
        cls.hub = hub_data()
        cls.dd = load_json(TFT_DIR / "sources" / f"ddragon_{cls.meta['ddragon_version']}.json")
        cls.link_audit = load_json(LINK_AUDIT_PATH)
        cls.html = HUB_HTML.read_text(encoding="utf-8")
        m = re.search(r"var itemImages = \{(.*?)\};", cls.html, re.S)
        cls.item_images = dict(re.findall(r'"([^"]+)":\s*"([^"]+)"', m.group(1)))
        cls.entities = cls.doc["components"] + cls.doc["items"]

    def test_versions_and_counts(self):
        doc, meta, hub = self.doc, self.meta, self.hub
        self.assertEqual(doc["schema_version"], "1.0")
        self.assertEqual(doc["game"], "tft")
        self.assertEqual(doc["patch_version"], meta["patch_version"])
        self.assertEqual(doc["ddragon_version"], meta["ddragon_version"])
        self.assertEqual(len(doc["components"]), 8)
        self.assertEqual(len(doc["items"]), 36)
        self.assertEqual(doc["component_keys"], [c["k"] for c in hub["components"]])
        self.assertEqual([c["key"] for c in doc["components"]], doc["component_keys"])
        self.assertEqual({i["name"] for i in doc["items"]}, {i["n"] for i in hub["items"]})

    def test_component_ids_names_slugs_stats_icons_match_sources(self):
        doc, dd, hub = self.doc, self.dd, self.hub
        hub_by_key = {c["k"]: c for c in hub["components"]}
        base = self.meta["ddragon"]["tft_item_base"]
        for c in doc["components"]:
            h = hub_by_key[c["key"]]
            self.assertEqual(c["name"], h["n"])
            self.assertEqual(c["slug"], h["s"])
            self.assertEqual(c["stat"], h["stat"])
            # Data Dragon tft_items: id ↔ 한글명 양방향 일치
            self.assertEqual(dd["tft_items"].get(c["id"]), c["name"])
            self.assertEqual(self.item_images.get(c["name"]), c["id"])
            self.assertEqual(c["icon"], base + c["id"] + ".png")
            self.assertEqual(c["icon_status"], 200)

    def test_items_ids_recipes_and_ddragon_names_match(self):
        doc, dd, hub = self.doc, self.dd, self.hub
        comp_keys = [c["key"] for c in doc["components"]]
        comp_id = {c["key"]: c["id"] for c in doc["components"]}
        hub_items = {i["n"]: i for i in hub["items"]}
        base = self.meta["ddragon"]["tft_item_base"]
        pairs = []
        for it in doc["items"]:
            h = hub_items[it["name"]]
            self.assertEqual(it["hub_key"], h["i"])
            self.assertEqual(it["components"], [h["a"], h["b"]])
            self.assertEqual(it["component_ids"], [comp_id[h["a"]], comp_id[h["b"]]])
            self.assertEqual(dd["tft_items"].get(it["id"]), it["name"])
            self.assertEqual(self.item_images.get(it["name"]), it["id"])
            self.assertEqual(it["icon"], base + it["id"] + ".png")
            self.assertEqual(it["icon_status"], 200)
            pairs.append(tuple(sorted(it["components"])))
        # 8 재료로 만들 수 있는 조합 36쌍 전수 — 빠짐·중복 0
        expected = {tuple(sorted(p)) for p in itertools.combinations_with_replacement(comp_keys, 2)}
        self.assertEqual(len(pairs), 36)
        self.assertEqual(len(set(pairs)), 36)
        self.assertEqual(set(pairs), expected)
        # 36 아이템 id 도 유일
        self.assertEqual(len({i["id"] for i in doc["items"]}), 36)

    def test_deck_usage_and_conversion_guide_match_meta(self):
        doc, meta = self.doc, self.meta
        item_by_id = {i["id"]: i for i in doc["items"]}
        item_by_name = {i["name"]: i for i in doc["items"]}
        # meta 덱 유닛 아이템에서 직접 집계
        use = collections.defaultdict(list)
        count = collections.Counter()
        for d in meta["decks"]:
            for u in d["units"]:
                for n in u["items"]:
                    count[n] += 1
                    if d["id"] not in use[n]:
                        use[n].append(d["id"])
        used_items = [i for i in doc["items"] if i["name"] in count]
        self.assertEqual(len(used_items), 26)
        for it in doc["items"]:
            self.assertEqual(it["decks"], use.get(it["name"], []), it["name"])
            self.assertEqual(it["use_count"], count.get(it["name"], 0), it["name"])
            if it["use_count"] > 0:
                self.assertGreater(len(it["decks"]), 0)
        self.assertEqual(doc["audit"]["items_used_in_decks"], 26)
        # 재료 클릭 → 완성템(전환) · 메타 덱 추천 목록 정합
        for c in doc["components"]:
            builds = [i for i in doc["items"] if c["key"] in i["components"]]
            self.assertEqual(len(c["builds"]), len(builds))
            self.assertEqual(set(c["builds"]), {i["id"] for i in builds})
            # 사용 많은 순 정렬
            ordered = [item_by_id[i] for i in c["builds"]]
            self.assertEqual([i["use_count"] for i in ordered], sorted((i["use_count"] for i in ordered), reverse=True))
            reachable = set()
            for i in builds:
                reachable.update(i["decks"])
            self.assertEqual(set(c["decks"]), reachable)
            self.assertEqual(set(c["decks"]) - {d["id"] for d in meta["decks"]}, set())
        # 모든 덱이 어떤 재료의 전환 가이드에라도 걸린다
        reach_decks = {d for c in doc["components"] for d in c["decks"]}
        self.assertEqual(reach_decks, {d["id"] for d in meta["decks"]})

    def test_aliases_present_and_never_ambiguous(self):
        doc = self.doc
        search_owner = collections.defaultdict(list)
        for e in self.entities:
            key = e.get("key") or e["id"]
            self.assertIsInstance(e["aliases"], list)
            self.assertGreaterEqual(len(e["aliases"]), 1, f"{e['name']} 별칭 0개")
            self.assertEqual(len({norm(a) for a in e["aliases"]}), len(e["aliases"]), e["name"])
            for a in e["aliases"]:
                self.assertTrue(a.strip())
                self.assertNotEqual(norm(a), norm(e["name"]), f"{e['name']} 별칭이 이름과 중복")
            # 이름·별칭·id·slug·hub_key 모두 정규화 검색 키에 포함
            keys = set(e["search"])
            for s in [e["name"], *e["aliases"], e["id"]]:
                self.assertIn(norm(s), keys, f"{e['name']} 검색 키 누락: {s}")
            for k in keys:
                search_owner[k].append((e["type"], key) if "type" in e else ("entity", key))
        collisions = {k: v for k, v in search_owner.items() if len(v) > 1}
        self.assertEqual(collisions, {}, f"검색 키 충돌: {list(collisions.items())[:5]}")
        self.assertEqual(doc["audit"]["search_key_collisions"], 0)

    def test_initials_cover_name_and_aliases(self):
        doc = self.doc
        name_owner = collections.defaultdict(list)
        for e in self.entities:
            self.assertGreaterEqual(len(e["name_initials"]), 1, f"{e['name']} name_initials 없음")
            # 정식명 초성은 사이트 search.js 규칙(한글→초성, ASCII 소문자 유지, 구두점 제거)과 동일
            full = initials(e["name"])
            self.assertIn(full, e["name_initials"], f"{e['name']} 초성 {full}")
            jamo = "".join(ch for ch in full if ch in CHO)
            if jamo and jamo != full:
                self.assertIn(jamo, e["name_initials"])
            for k in e["name_initials"]:
                name_owner[k].append(e["name"])
            # 별칭 초성도 누락 없이 initials 에 포함
            for a in e["aliases"]:
                ini = initials(a)
                j = "".join(ch for ch in ini if ch in CHO)
                if len(ini) >= 2:
                    self.assertIn(ini, e["initials"], f"{e['name']} 별칭 {a} 초성 {ini} 누락")
                if len(j) >= 2 and j != ini:
                    self.assertIn(j, e["initials"], f"{e['name']} 별칭 {a} 초성 {j} 누락")
            # 1글자 자모 초성은 검색 노이즈라 넣지 않는다
            for k in e["initials"]:
                self.assertRegex(k, r"^[ㄱ-ㅎa-z0-9]+$")
                if k and all(ch in CHO for ch in k):
                    self.assertGreaterEqual(len(k), 2, f"{e['name']} 단자모 초성 {k}")
        # 정식명 초성은 44종 전체에서 유일
        coll = {k: v for k, v in name_owner.items() if len(v) > 1}
        self.assertEqual(coll, {}, f"정식명 초성 충돌: {coll}")
        self.assertEqual(doc["audit"]["name_initials_collisions"], 0)

    def test_lookup_by_id_name_alias_initials_hits_exactly(self):
        """211-B '보유 재료 아이템 클릭 → 즉시 추천' 이 쓰는 조회 규칙을 모의 검증."""
        doc = self.doc
        by_search: dict[str, list[dict]] = collections.defaultdict(list)
        by_name_ini: dict[str, list[dict]] = collections.defaultdict(list)
        by_alias_ini: dict[str, list[dict]] = collections.defaultdict(list)
        for e in doc["components"] + doc["items"]:
            for k in e["search"]:
                by_search[k].append(e)
            for k in e["name_initials"]:
                by_name_ini[k].append(e)
            for k in e["initials"]:
                if k not in e["name_initials"]:
                    by_alias_ini[k].append(e)

        def lookup(query: str):
            q = str(query).strip()
            nq = norm(q)
            if nq in by_search:
                return by_search[nq]
            # 초성: 정식명 초성 우선, 없으면 별칭 초성 후보
            key = initials(q) if not all(ch in CHO for ch in q) else "".join(ch for ch in q if ch not in " .-")
            key = "".join(ch for ch in q if ch in CHO) if all(ch in CHO or ch.isspace() for ch in q) else initials(q)
            if key in by_name_ini:
                return by_name_ini[key]
            return by_alias_ini.get(key, [])

        # 모든 엔티티: id·이름·별칭·정식명 초성 각각 단일 매칭
        for e in doc["components"] + doc["items"]:
            for q in (e["id"], e["name"], *e["aliases"], *e["name_initials"]):
                hits = lookup(q)
                self.assertEqual(len(hits), 1, f"'{q}' → {[h['name'] for h in hits]}")
                self.assertIs(hits[0], e, f"'{q}' → {hits[0]['name']} (기대 {e['name']})")
        # 대표 실전 쿼리 표
        cases = {
            "DA_Component_BFSword": "B.F. 대검",
            "DA_Deathblade": "죽음의 검",
            "죽검": "죽음의 검",
            "ㅈㅇㅇㄱ": "죽음의 검",
            "무대": "무한의 대검",
            "ㅁㅎㅇㄷㄱ": "무한의 대검",
            "여눈": "여신의 눈물",
            "ㅇㄴ": "여신의 눈물",
            "ㄷㄱ": "B.F. 대검",
            "bf": "B.F. 대검",
            "곡궁": "곡궁",
            "활": "곡궁",
            "ㅌㅂ": "태양불꽃 망토",
            "태불망": "태양불꽃 망토",
            "보건": "보석 건틀릿",
            "도장": "도적의 장갑",
            "수은": "수은",
        }
        for q, want in cases.items():
            hits = lookup(q)
            self.assertGreaterEqual(len(hits), 1, q)
            self.assertEqual(hits[0]["name"], want, f"'{q}' → {[h['name'] for h in hits]}")

    def test_audit_block_matches_actual_counts(self):
        doc = self.doc
        audit = doc["audit"]
        self.assertEqual(audit["components"], 8)
        self.assertEqual(audit["items"], 36)
        self.assertEqual(audit["recipes_unique_pairs"], 36)
        self.assertEqual(audit["recipes_expected_pairs"], 36)
        self.assertEqual(audit["component_icon_urls"], {"total": 8, "ok": 8})
        self.assertEqual(audit["item_icon_urls"], {"total": 36, "ok": 36})
        self.assertEqual(audit["alias_collisions" if "alias_collisions" in audit else "search_key_collisions"], 0)
        self.assertEqual(audit["unverified"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
