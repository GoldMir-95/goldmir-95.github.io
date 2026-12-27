#!/usr/bin/env python3
"""173-A 보완 — 결합 트리 잔여 테스트 호환 패치 3종 · 문서 정합 회귀 테스트.

    python3 -m pytest tests/173a_part2/ -v

검증 층
  1) 패치 3종 정적 계약 — unified diff 헤더·hunk·필수 토큰(각 PR 브랜치 파일 경로)
  2) git ref 가 있는 로컬 환경이면: 해당 브랜치 판본에 `git apply --check` → 적용 → `compile()` +
     패치된 내용 토큰 확인(없으면 사유와 함께 skip — CI 얕은 체크아웃에서도 안전)
  3) docs/173a-part2-residual-fixes.md — 원인·정확한 diff(패치 전문)·검증법·실측 결과 기록 여부,
     문서에 실린 diff 블록 == tests/173a_part2/patches/*.patch 본문
  4) `verify_residual_fixes.py` CLI 종료 코드 계약(정적 검사 --json)
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOC = ROOT / "docs" / "173a-part2-residual-fixes.md"
VERIFIER = HERE / "verify_residual_fixes.py"
PATCH_DIR = HERE / "patches"

EXPECTED_PATCHES = {
    "169a_306_disaster_recovery_202_headers.patch": {
        "file": "scripts/test_disaster_recovery.py", "pr": 306, "suite": "tests/169a",
        "tokens": ["headers: okHeaders", "headers: NO_STORE", "status: 202", "ok_202"],
    },
    "166a_305_overlay_bundle_sizes.patch": {
        "file": "tests/166a/test_166a_ops_health_digest.py", "pr": 305, "suite": "tests/166a",
        "tokens": ["35944", "37557", "31536", "36007", "37687", "35,944 B", "9,306 B", "33,889 B"],
    },
    "158a_291_env_compat_lol_baseline_state.patch": {
        "file": "tests/158a/test_158a_lol_solo_and_gate.py", "pr": 291, "suite": "tests/158a",
        "tokens": ["lol_baseline_state", "recorded_previous", "PINNED_TFT_AS_OF"],
    },
    "173a_316_node_harness_307_imports.patch": {
        "file": "tests/173a/test_173a_analytics_dimensions.py", "pr": 316, "suite": "tests/173a",
        "tokens": ["cache-headers-stub", "rate-limit-stub", "CACHE_HEADERS_STUB", "RATE_LIMIT_STUB",
                   "withSecurityHeaders", "enforceRateLimit"],
    },
}


def load_verifier():
    spec = importlib.util.spec_from_file_location("nexa_173a_p2_verify", VERIFIER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ResidualPatchStaticTests(unittest.TestCase):
    def test_patch_files_exist_and_are_unified_diffs(self):
        self.assertEqual(sorted(p.name for p in PATCH_DIR.glob("*.patch")), sorted(EXPECTED_PATCHES))
        for name, meta in EXPECTED_PATCHES.items():
            text = (PATCH_DIR / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"--- a/{meta['file']}\n"), name)
            self.assertIn(f"+++ b/{meta['file']}\n", text, name)
            self.assertRegex(text, r"(?m)^@@ -\d+,\d+ \+\d+,\d+ @@", name)
            for token in meta["tokens"]:
                self.assertIn(token, text, f"{name}: 필수 토큰 없음 {token}")

    def test_patch_forbids_silent_loosening(self):
        # 169a 패치: 202 응답 줄 체크는 NO_STORE/okHeaders 두 판본만 허용 — 다른 헤더 이름을 열어 두지 않는다
        p169 = (PATCH_DIR / "169a_306_disaster_recovery_202_headers.patch").read_text(encoding="utf-8")
        added = [l for l in p169.splitlines() if l.startswith("+") and not l.startswith("+++")]
        added_code = [l for l in added if not l.startswith("+    #")]
        self.assertEqual(sum(l.count("headers: ") for l in added_code), 2)
        self.assertEqual(sum(1 for l in added_code if "headers: NO_STORE });" in l), 1)
        self.assertEqual(sum(1 for l in added_code if "headers: okHeaders });" in l), 1)
        # 166a 패치: 정확한 두 실측값 집합만 허용(부분 일치·부등호 완화 아님)
        p166 = (PATCH_DIR / "166a_305_overlay_bundle_sizes.patch").read_text(encoding="utf-8")
        self.assertIn('{"tft": 36007, "lol": 37687, "silver-palace": 31536}', p166)
        self.assertIn('{"tft": 35944, "lol": 37557, "silver-palace": 31536}', p166)
        self.assertNotIn("raw_bytes >=", p166)
        # 158a 패치: lol_baseline_state 가 있으면 그대로 요구하고, 없을 때만 #294 판본 마커를 요구한다
        p158 = (PATCH_DIR / "158a_291_env_compat_lol_baseline_state.patch").read_text(encoding="utf-8")
        self.assertIn('if "def lol_baseline_state" in t149:', p158)
        self.assertIn('assert "def recorded_previous(" in t149 and "PINNED_TFT_AS_OF" in t149', p158)
        # 173a 패치: #307 병합 판본 route.ts 의 추가 import 를 스텁으로 돌리는 것뿐 — 통과 스텁만 둔다
        p173 = (PATCH_DIR / "173a_316_node_harness_307_imports.patch").read_text(encoding="utf-8")
        added173 = [l for l in p173.splitlines() if l.startswith("+") and not l.startswith("+++")]
        self.assertEqual(sum(1 for l in added173 if l.startswith("+CACHE_HEADERS_STUB =")), 1)
        self.assertEqual(sum(1 for l in added173 if l.startswith("+RATE_LIMIT_STUB =")), 1)
        self.assertIn('allowed: true, headers: {} as Record<string, string>', p173)
        self.assertNotIn("allowed: false", p173)

    def test_verifier_static_check_cli_json(self):
        proc = subprocess.run([sys.executable, str(VERIFIER), "--json"], capture_output=True, text=True,
                              cwd=str(ROOT), timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout[-1500:] + proc.stderr[-1000:])
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual([r["id"] for r in data["static"]], ["169a", "166a", "158a", "173a"])
        self.assertTrue(all(r["ok"] for r in data["static"]))


class ResidualPatchRefApplyTests(unittest.TestCase):
    """로컬에 PR 브랜치 ref 가 fetch 돼 있으면 그 판본에 패치를 적용해 본다(없으면 skip)."""

    def test_patches_apply_to_branch_refs_when_available(self):
        mod = load_verifier()
        checked = 0
        for spec in mod.PATCHES:
            res = mod.check_patch_against_ref(spec, ROOT)
            if res.get("skipped"):
                continue
            checked += 1
            self.assertTrue(res["ok"], f"{spec['id']}: {res.get('errors')}")
        if checked == 0:
            self.skipTest("PR 브랜치 ref(origin/feat/169a-*, 166a-*, 158a-*)가 없어 ref 적용 검사를 건너뜁니다")

    def test_combined_tree_verification_when_requested(self):
        import os
        tree = os.environ.get("NEXA_173A_P2_COMBINED_TREE")
        if not tree:
            self.skipTest("NEXA_173A_P2_COMBINED_TREE 미설정 — 결합 트리 실측은 verify_residual_fixes.py --combined-tree 로 실행")
        mod = load_verifier()
        res = mod.check_combined_tree(pathlib.Path(tree), run_tests=True)
        self.assertTrue(res["ok"], json.dumps(res, ensure_ascii=False)[-2000:])
        self.assertTrue(res["restored"])


class ResidualDocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = DOC.read_text(encoding="utf-8") if DOC.is_file() else ""

    def test_doc_exists_and_has_required_sections(self):
        self.assertTrue(DOC.is_file(), "docs/173a-part2-residual-fixes.md 없음")
        self.assertGreater(len(self.doc.splitlines()), 120)
        for heading in ("## 1. PR #306 (169-A)", "## 2. PR #305 (166-A)", "## 3. PR #291 (158-A)",
                        "## 3-2. PR #316 (173-A)", "## 4. 검증 방법", "## 5. 실측 결과"):
            self.assertIn(heading, self.doc, f"문서 섹션 누락: {heading}")

    def test_doc_records_root_cause_and_measured_values(self):
        for token in ("okHeaders", "NO_STORE", "35,944", "37,557", "31,536", "36,007", "37,687",
                      "lol_baseline_state", "recorded_previous", "PINNED_TFT_AS_OF",
                      "test_cli_exit_zero_and_stdout_is_pure_json", "test_overlay_sizes_all_under_50kb",
                      "test_markdown_is_single_digest_with_four_sections",
                      "test_regression_three_suites_env_compat_markers",
                      "test_route_game_slug_runtime", "cache-headers-stub", "rate-limit-stub",
                      "d6fb7c82", "feat/169a-disaster-recovery-and-master-runbook",
                      "feat/166a-tft-buildup-i18n-ops-digest", "feat/158a-bundle-gate-lol-solo-cleanup",
                      "feat/173a-analytics-dimensions-006", "사용자 승인 후"):
            self.assertIn(token, self.doc, f"문서에 근거 토큰 누락: {token}")

    def test_doc_embeds_exact_patch_text(self):
        for name in sorted(EXPECTED_PATCHES):
            patch_text = (PATCH_DIR / name).read_text(encoding="utf-8").strip()
            self.assertIn(patch_text, self.doc, f"문서의 diff 블록이 {name} 과 다릅니다")

    def test_doc_no_secret_literals(self):
        import re
        for pattern in (r"eyJ[A-Za-z0-9_-]{8,}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
                        r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}", r"\bAIza[0-9A-Za-z_-]{20,}",
                        r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}"):
            self.assertIsNone(re.search(pattern, self.doc), f"문서 비밀값/긴 해시 패턴: {pattern}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
