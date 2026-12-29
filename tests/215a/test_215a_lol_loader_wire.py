#!/usr/bin/env python3
"""215-A 회귀 테스트 — PR #375(214-B) 확장 로더 계약 직결 · 214-A 후속 정합.

검증 층
  1) tool_content.render_lol_aug 생성 HTML — `data-augments-src="/lol/aram-augments.json"`
     (214-B 로더의 root.dataset.augmentsSrc 가 읽는 속성명·경로와 일치).
  2) embedded 챔피언 payload 24명 전원 `aliases` 필드 포함(허브 #lol-data 와 일치).
  3) data/lol/aram-augments.json — 로더가 소비하는 필드(pick·cat·aliases·effect·grade·tier)
     239종 정합, pick == pick_rate · cat == category.
  4) dist/lol/aram-augments.json — 정적 복사 존재 · 239종 · 원본과 바이트 일치(빌드 후).
  5) (214-B 병합 시) tool-pages.js 확장 로더 계약 문자열 정합.

    python3 -m pytest tests/215a/ -q
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL_CONTENT = ROOT / "scripts" / "tool_content.py"
HUB = ROOT / "site" / "extra" / "lol" / "index.html"
DOC = ROOT / "docs" / "099a-next-seo-data.md"
SSOT_AUG = ROOT / "data" / "lol" / "aram-augments.json"
DIST = ROOT / "dist"
DIST_JSON = DIST / "lol" / "aram-augments.json"
DIST_PAGE = DIST / "lol" / "aram-augment-tier" / "index.html"
TOOL_PAGES_JS = ROOT / "site" / "static" / "js" / "tool-pages.js"
SRC_PATH = "/lol/aram-augments.json"
LOADER_ATTR = 'data-augments-src="' + SRC_PATH + '"'


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def hub_lol_data() -> dict:
    html = HUB.read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*id="lol-data"[^>]*>(.*?)</script>', html, re.S)
    assert m, "#lol-data 블록 없음"
    return json.loads(m.group(1))


def embedded_payload(html: str) -> dict:
    m = re.search(
        r'<script type="application/json" id="lol-aug-data">(.*?)</script>', html, re.S)
    assert m, "lol-aug-data embedded payload 없음"
    return json.loads(m.group(1))


class LoLLoaderWireRenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tc = load_module(TOOL_CONTENT, "tool_content_215a")
        cls.hub = hub_lol_data()
        doc = DOC.read_text(encoding="utf-8")
        cls.doc_data, cls.faq = cls.tc.extract_doc_blocks(
            doc, "lol-aram-augment-tier", "tests/215a",
            prefix="099A", doc_name="docs/099a-next-seo-data.md")
        cls.html = cls.tc.render_lol_aug(
            cls.hub, cls.doc_data, cls.faq,
            hub_href="/lol/", label="tests/215a", site_name="NEXA")
        cls.payload = embedded_payload(cls.html)
        cls.ssot = load(SSOT_AUG)

    def test_section_wires_augments_src_to_loader_contract(self):
        m = re.search(
            r'<section[^>]*data-tool-content="lol-aram-augment-tier"[^>]*>', self.html)
        self.assertIsNotNone(m, "lol-aram-augment-tier 섹션 없음")
        tag = m.group(0)
        self.assertIn(LOADER_ATTR, tag, f"섹션 태그에 {LOADER_ATTR} 누락: {tag}")
        # 214-B 로더는 root.dataset.augmentsSrc(= data-augments-src) 만 fetch 한다.
        self.assertEqual(SRC_PATH, "/lol/aram-augments.json")
        self.assertTrue((ROOT / "data" / "lol" / "aram-augments.json").is_file())
        # 속성은 정확히 한 섹션(도구 루트)에만 붙는다.
        self.assertEqual(self.html.count(LOADER_ATTR), 1)

    def test_embedded_champs_carry_aliases(self):
        champs = self.payload["champs"]
        self.assertEqual(len(champs), len(self.hub["champs"]))
        hub_by = {c["id"]: c for c in self.hub["champs"]}
        for c in champs:
            self.assertIn("aliases", c, f"{c.get('name')} aliases 누락")
            self.assertIsInstance(c["aliases"], list, c["name"])
            self.assertTrue(c["aliases"], f"{c['name']} aliases 비어 있음")
            self.assertTrue(all(isinstance(a, str) and a for a in c["aliases"]))
            self.assertEqual(c["aliases"], hub_by[c["id"]]["aliases"], c["id"])
        # 214-B 빠른 검색 keys = [name, id, en, ...aliases] — 이름·id·별칭 동작 확인
        ashe = next(c for c in champs if c["id"] == "Ashe")
        self.assertIn("ashe", [a.lower() for a in ashe["aliases"]])
        self.assertIn("애쉬", ashe["aliases"])

    def test_embedded_augments_carry_aliases(self):
        augs = self.payload["augments"]
        self.assertGreaterEqual(len(augs), 50)
        for a in augs:
            self.assertIn("aliases", a, a["name"])
            self.assertIsInstance(a["aliases"], list)
            self.assertTrue(all(isinstance(x, str) for x in a["aliases"]))
        jewel = next(a for a in augs if a["name"] == "보석 건틀릿")
        self.assertIn("보건", jewel["aliases"])
        non_empty = [a for a in augs if a["aliases"]]
        self.assertGreater(len(non_empty), 30)

    def test_ssot_augments_match_loader_contract(self):
        augs = self.ssot["augments"]
        self.assertEqual(len(augs), 239)
        self.assertEqual(len({a["name"] for a in augs}), 239)
        for a in augs:
            self.assertIsInstance(a["name"], str)
            self.assertIn(a["grade"], ("프리즘", "골드", "실버"))
            self.assertIn("tier", a)
            self.assertTrue(a["tier"] is None or a["tier"] in ("S", "A", "B", "C", "D"))
            self.assertTrue(str(a["effect"]).strip(), a["name"])
            self.assertIsInstance(a["aliases"], list, a["name"])
            # 214-B 로더(lolMergeByName → renderTable/augMeta)가 직접 읽는 계약 필드
            self.assertIsInstance(a["pick"], (int, float), a["name"])
            self.assertEqual(a["pick"], a["pick_rate"], a["name"])
            self.assertIsInstance(a["cat"], str, a["name"])
            self.assertEqual(a["cat"], a["category"], a["name"])
        # embedded 83종은 전부 SSOT 239종의 부분 집합
        embedded_names = {a["name"] for a in self.payload["augments"]}
        self.assertEqual(len(embedded_names), 83)
        self.assertTrue(embedded_names <= {a["name"] for a in augs})
        # 정렬·표시 계약: pick(픽률)은 0~100 숫자, rank 는 1~239 유일값
        picks = [a["pick"] for a in augs]
        self.assertTrue(all(0 <= p <= 100 for p in picks))
        self.assertEqual(sorted(a["rank"] for a in augs), list(range(1, 240)))

    def test_loader_js_contract_when_214b_merged(self):
        js = TOOL_PAGES_JS.read_text(encoding="utf-8")
        if "augmentsSrc" not in js:
            self.skipTest("PR #375(214-B) 로더 미병합 브랜치 — 병합 후 자동 재검증")
        self.assertIn("root.dataset", js)
        self.assertIn("__TIERQ_LOL_AUGMENTS__", js)
        self.assertIn("fetchExtension(root.dataset.augmentsSrc)", js)
        # 속성명 계약: data-augments-src → dataset.augmentsSrc
        self.assertIn(LOADER_ATTR, self.html)

    def test_dist_lol_aram_augments_json_matches_239(self):
        if not DIST_PAGE.is_file():
            self.skipTest("dist/ 가 HEAD 복원 상태 — build.py --clean 후 검증")
        self.assertTrue(DIST_JSON.is_file(), "dist/lol/aram-augments.json 누락")
        self.assertEqual(DIST_JSON.read_bytes(), SSOT_AUG.read_bytes(),
                         "dist/lol/aram-augments.json 이 data/lol 원본과 다름")
        dist_doc = load(DIST_JSON)
        self.assertEqual(len(dist_doc["augments"]), 239)
        self.assertEqual(len({a["name"] for a in dist_doc["augments"]}), 239)
        self.assertTrue(all("pick" in a and "cat" in a and "aliases" in a
                            for a in dist_doc["augments"]))
        # URL /lol/aram-augments.json 이 dist 루트 기준 이 파일로 해석된다.
        self.assertEqual(SRC_PATH.lstrip("/"), str(DIST_JSON.relative_to(DIST)).replace("\\", "/"))

    def test_dist_page_has_loader_wire_and_aliases(self):
        if not DIST_PAGE.is_file():
            self.skipTest("dist/ 빌드 산출물 없음 — build.py --clean 후 검증")
        html = DIST_PAGE.read_text(encoding="utf-8")
        m = re.search(
            r'<section[^>]*data-tool-content="lol-aram-augment-tier"[^>]*>', html)
        self.assertIsNotNone(m, "dist 도구 페이지에 lol-aram-augment-tier 섹션 없음")
        self.assertIn(LOADER_ATTR, m.group(0))
        payload = embedded_payload(html)
        self.assertEqual(len(payload["champs"]), 24)
        self.assertTrue(all(c.get("aliases") for c in payload["champs"]))
        self.assertEqual(len(payload["augments"]), 83)


if __name__ == "__main__":
    unittest.main()
