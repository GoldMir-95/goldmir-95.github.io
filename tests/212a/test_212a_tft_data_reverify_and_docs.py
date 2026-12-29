#!/usr/bin/env python3
"""212-A: TFT 데이터 잔여 2건 재검증(qiyana · count=null) + 문서 정합 1건.

    python3 -m pytest tests/212a/test_212a_tft_data_reverify_and_docs.py -v

검증
  1) qiyana — confidence low·provisional=true 유지, 일류 비트 count=null·unverified 유지(추측 수치 0)
  2) viego 안무가 — OP.GG 라이브(2026-12-29) 같은 조합 id 표기 '2 안무가' · 로스터 8/8 → count=2 갱신
  3) 근거 스냅샷 data/tft/sources/opgg_comps_2026-12-29.json — 19.2b · 44조합 · 해당 조합 특성/유닛 일치
  4) scripts/sync_tft_meta.py --check → 오류 0건
  5) docs/auto-refresh-needs-review-pr.md — --base integration/026-home-tools 잔존 0 · --base source 5곳
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
META = ROOT / "data" / "tft" / "meta.json"
OPGG_1229 = ROOT / "data" / "tft" / "sources" / "opgg_comps_2026-12-29.json"
OPGG_1226 = ROOT / "data" / "tft" / "sources" / "opgg_comps_2026-12-26.json"
README = ROOT / "data" / "tft" / "README.md"
DOC = ROOT / "docs" / "auto-refresh-needs-review-pr.md"

QIYANA_COMP_ID = "4852cfb894cbd33aa7a0de965c9e15fd"
VIEGO_COMP_ID = "b5b937b4790ea707493a42a612d7f09a"


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


class TftReverifyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = load(META)
        cls.decks = {d["id"]: d for d in cls.meta["decks"]}

    def test_qiyana_stays_provisional_and_ilbeats_null(self):
        q = self.decks["qiyana"]
        self.assertEqual(q["stats_source"]["match"]["confidence"], "low")
        self.assertEqual(q["stats_source"]["match"]["provisional"], True)
        self.assertEqual(q["stats_source"]["match"]["roster_overlap"], "4/8")
        self.assertTrue(all(t["provisional"] for t in q["traits_meta"]))
        t = [x for x in q["traits_meta"] if x["name"] == "일류 비트"][0]
        self.assertIsNone(t["count"])
        self.assertEqual(t["count_source"], "none")
        self.assertEqual(t["short_label"], "일류 비트")
        joined = "\n".join(self.meta["audit"]["unverified"])
        self.assertIn("qiyana: OP.GG", joined)
        self.assertIn("qiyana: 시너지 '일류 비트'", joined)

    def test_viego_choreographer_updated_with_evidence(self):
        v = self.decks["viego"]
        t = [x for x in v["traits_meta"] if x["name"] == "안무가"][0]
        self.assertEqual(t["count"], 2)
        self.assertEqual(t["count_source"], "opgg-comp")
        self.assertEqual(t["short_label"], "2안무가")
        self.assertEqual(t["provisional"], False)
        self.assertEqual(v["stats_source"]["match"]["roster_overlap"], "8/8")
        self.assertEqual(v["stats_source"]["match"]["jaccard"], 1.0)
        joined = "\n".join(self.meta["audit"]["unverified"])
        self.assertNotIn("viego: 시너지 '안무가'", joined)
        # 남은 count=null 은 qiyana 일류 비트 1건뿐(추측 수치 0)
        nulls = [(d["id"], x["name"]) for d in self.meta["decks"] for x in d["traits_meta"] if x["count"] is None]
        self.assertEqual(nulls, [("qiyana", "일류 비트")])
        rev = self.meta["audit"].get("traits_count_reverified") or {}
        self.assertEqual(rev.get("date"), "2026-12-29")
        self.assertEqual(rev.get("source"), "data/tft/sources/opgg_comps_2026-12-29.json")

    def test_live_opgg_snapshot_evidence(self):
        live = load(OPGG_1229)
        self.assertEqual(live["patch_label"], "19.2b")
        self.assertEqual(len(live["comps"]), 44)
        by_id = {c["id"]: c for c in live["comps"]}
        vc = by_id[VIEGO_COMP_ID]
        self.assertIn("2 안무가", vc["traits"])
        self.assertEqual(sorted(u["name"] for u in vc["units"]),
                         sorted(u["name"] for u in self.decks["viego"]["units"]))
        qc = by_id[QIYANA_COMP_ID]
        self.assertFalse(any("일류 비트" in t for t in qc["traits"]))
        # 키아나가 포함된 OP.GG 조합은 이 1개뿐
        qiyana_comps = [c for c in live["comps"] if any(u["name"] == "키아나" for u in c["units"])]
        self.assertEqual([c["id"] for c in qiyana_comps], [QIYANA_COMP_ID])
        # 이전(12-26) 스냅샷에는 안무가 표기가 없었다 — 갱신 근거의 차이를 명시
        old = {c["id"]: c for c in load(OPGG_1226)["comps"]}[VIEGO_COMP_ID]
        self.assertFalse(any("안무가" in t for t in old["traits"]))

    def test_sync_check_passes_offline(self):
        proc = subprocess.run(
            ["python3", "scripts/sync_tft_meta.py", "--check"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)
        self.assertIn("오류 0건", proc.stdout)

    def test_augment_patch_not_guessed(self):
        # 19.2 증강 등급 공식 출처가 없어 augment_patch 는 19.1 유지(19.2 표기 금지)
        self.assertEqual(self.meta["augment_patch"], "19.1")
        self.assertIn("19.2", self.meta["augment_patch_note"])

    def test_readme_reflects_reverification(self):
        text = README.read_text(encoding="utf-8")
        self.assertIn("opgg_comps_2026-12-29.json", text)
        self.assertIn("안무가", text)
        self.assertIn("2 안무가", text.replace("`2 안무가`", "2 안무가"))


class AutoRefreshDocTests(unittest.TestCase):
    def test_base_branch_fixed_to_source(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertNotIn("integration/026-home-tools", text)
        self.assertEqual(text.count("--base source"), 5, text.count("--base source"))
        self.assertRegex(text, r"gh pr create --base source --head \"\$BRANCH\"")
        self.assertIn("gh pr list --base source", text)
        # 워크플로 초안 스텝 수는 유지(다른 내용은 건드리지 않음)
        self.assertIn("NEEDS_REVIEW == '1' && steps.refresh.outputs.CHANGED == '0'", text)


if __name__ == "__main__":
    unittest.main()
