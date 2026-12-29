#!/usr/bin/env python3
"""211-A 문서·표면화 산출물 가드.

    python3 -m pytest tests/211a/test_211a_docs_and_surface.py -v

- docs/211a-tft-data-and-autorefresh-surface.md 에 NEEDS_REVIEW 표면화 최소 개선안 3줄이 있다.
- data/tft/README.md 에 items.json(211-B 아이템 검색 SSOT)이 문서화돼 있다.
- .github/workflows/auto-refresh.yml 은 이번 차수에서 수정하지 않았다(여전히 `ref: source` 체크아웃).
"""
from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "211a-tft-data-and-autorefresh-surface.md"
README = ROOT / "data" / "tft" / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "auto-refresh.yml"
SMOKE = ROOT / "scripts" / "smoke_tierq_cutover.py"


class SurfaceDocsTests(unittest.TestCase):
    def test_doc_contains_three_line_needs_review_surface_plan(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("NEEDS_REVIEW", text)
        self.assertIn("워크플로 무수정", text)
        section = text.split("## 4.", 1)[1].split("## 5.", 1)[0]
        items = [ln for ln in section.splitlines() if re.match(r"^\d+\.\s", ln)]
        self.assertEqual(len(items), 3, f"최소 개선안은 정확히 3줄이어야 함: {items}")
        self.assertIn("Draft PR", items[0])
        self.assertIn("auto/review-", items[1])
        self.assertIn("::warning", items[2])

    def test_readme_documents_items_json(self):
        text = README.read_text(encoding="utf-8")
        self.assertIn("items.json", text)
        for field in ("name_initials", "initials", "aliases", "builds", "decks", "hub_key"):
            self.assertIn(field, text)

    def test_auto_refresh_workflow_still_checks_out_source_untouched(self):
        wf = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("ref: source", wf)
        self.assertIn("gh pr create --base source", wf)
        # 211-A 는 워크플로를 수정하지 않는다 — 211-A 표면화 스텝이 아직 없다.
        self.assertNotIn("auto/review-", wf)

    def test_smoke_script_exposes_retry_constants(self):
        src = SMOKE.read_text(encoding="utf-8")
        self.assertIn("RETRY_STATUSES = frozenset({522})", src)
        self.assertIn("RETRY_DELAY_SECONDS = 3.0", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
