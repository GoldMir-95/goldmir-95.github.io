#!/usr/bin/env python3
"""156-A — 통합 스택 잔여 회귀 3건 정합화 · 150-A 런북 K1:M1 정정 · 최종 병합 런북 v2 검증.

    python3 -m pytest tests/156a/ -q

검증 범위
  1) `docs/156a-final-merge-runbook-v2.md` — PR #252~#280(29건) 현황 · close 7건 · #277~#280 + 156-A 병합 순서 ·
     `--no-ff` 스크립트 · 충돌 해소 규칙 · 재생성 절차 · `verify_full_release_gate.py --require-all` · 5분 롤백 · 후속 PR 메모
  2) `docs/150a-launch-runbook.md` — 확장 3열 `M1:O1` 잔재 0건 · `K1:M1`/`K:M` 명시 · 정정 주석 ·
     `tests/150a` 도 같은 계약으로 갱신
  3) 갱신된 회귀 테스트 3종이 **단독(source) / 모의 통합 상태** 모두 정상 통과
     · tests/147a  — `hub.ananta.card/desc` i18n 키 유무에 따라 가드 단언이 갈린다(모의 양쪽 상태 실행)
     · tests/149a_meta — LoL 기준선 스냅샷 채택/건너뜀 두 상태(실측 헬퍼 + 합성 fixture 로 양쪽 실행)
     · tests/113a  — 현재 트리(단독) 실행 + 통합 스택 상태를 모사한 임시 사본(14→15허브 · 741→743 i18n ·
       85→87 localStorage · fetch 1→2 · supabase 1→6 · missions 4→6키)에서 실행
읽기 전용: 저장소 파일은 쓰지 않는다(임시 디렉터리만 사용).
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
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNBOOK_V2 = ROOT / "docs" / "156a-final-merge-runbook-v2.md"
RUNBOOK_150A = ROOT / "docs" / "150a-launch-runbook.md"
TEST_150A = ROOT / "tests" / "150a" / "test_150a_launch_and_flags.py"
TEST_147A = ROOT / "tests" / "147a" / "test_147a_ananta_and_api6.py"
TEST_149A = ROOT / "tests" / "149a_meta" / "test_149a_meta_deltas.py"
TEST_113A = ROOT / "tests" / "113a" / "test_113a_migration_map.py"

CLOSE_PRS = (252, 253, 254, 255, 256, 259, 263)


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def load_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, path
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# =========================================================================== #
# 1. 최종 병합 런북 v2
# =========================================================================== #
class FinalMergeRunbookV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(RUNBOOK_V2) if RUNBOOK_V2.is_file() else ""

    def test_runbook_exists_with_required_sections(self):
        self.assertTrue(RUNBOOK_V2.is_file(), "docs/156a-final-merge-runbook-v2.md 없음")
        self.assertGreater(len(self.doc), 6000)
        for token in ("## 0.", "## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 8.", "## 9."):
            self.assertIn(token, self.doc, token)
        for heading in ("## 0. 요약", "## 1. 열린 Draft PR 현황", "## 2. 충돌 예상 파일", "## 3. 최종 `--no-ff` 병합 시퀀스",
                        "## 4. 실측 시뮬레이션 결과", "## 6. 알려진 차이·후속", "## 7. 5분 롤백 절차"):
            self.assertIn(heading, self.doc, heading)

    def test_covers_pr_252_to_280_and_branch_names(self):
        for n in range(252, 281):
            self.assertIn(f"#{n}", self.doc, f"PR #{n} 누락")
        for branch in ("fix/140d-freeze-blockers-go", "feat/141-146b-detailed-plan", "feat/149a-nextjs-app-backend-core",
                       "feat/150a-launch-runbook-and-flags", "feat/143a-kpi-evaluator-and-ugc-schema",
                       "feat/144a-lfg-and-profile-schema", "feat/146a-overlay-light-api",
                       "feat/150a-151a-ops-sql-auth-profile", "feat/152a-lfg-realtime-and-tauri-overlay",
                       "feat/149a-meta-deltas-and-reference-data", "feat/148a-multigame-data-and-dist-prep",
                       "feat/147a-148a-ananta-and-api6", "feat/141c-static-v1-freeze-gate",
                       "feat/142-146c-v2-e2e-security-overlay-suite", "feat/142a-seo-indexing-and-curation-ops",
                       "feat/141a-nextjs-migration-pack", "feat/147-150c-freeze-tools-nextjs-launch",
                       "feat/151-152c-auth-lfg-overlay-benchmark", "feat/154a-meta-data-build-copy-and-overlay-cap",
                       "feat/153-155c-fullstack-killer-ux-final-gate", "feat/155a-full-release-gate-and-launch-checklist",
                       "feat/153a-regressions-ananta-auth-webhooks", "feat/156a-final-regressions-and-runbook-v2"):
            self.assertIn(branch, self.doc, branch)

    def test_close_targets_seven_and_gh_pr_close_commands(self):
        for n in CLOSE_PRS:
            self.assertIn(f"gh pr close {n} ", self.doc, f"close 명령 누락 #{n}")
        self.assertIn("close 대상 7건", self.doc)
        for n in (257, 258, 260, 261, 262, 264, 265, 266, 267, 268, 269, 270, 271, 272, 273, 274, 275, 276, 277, 278, 279, 280):
            self.assertIn(f"merge_pr {n} ", self.doc, f"merge_pr 누락 #{n}")

    def test_merge_order_is_numbered_and_156a_last(self):
        positions = [self.doc.index(f"merge_pr {n} ") for n in
                     (268, 266, 271, 269, 275, 274, 276, 277, 278, 279, 280)]
        self.assertEqual(positions, sorted(positions))
        last = self.doc.rindex("merge_pr 156 feat/156a-final-regressions-and-runbook-v2 theirs")
        self.assertGreater(last, max(positions))
        self.assertIn("--no-ff", self.doc)

    def test_conflict_files_and_resolution_rules(self):
        for token in ("tests/113a/test_113a_migration_map.py", "tests/149a_meta/test_149a_meta_deltas.py",
                      "tests/147a/test_147a_ananta_and_api6.py", "tests/153a/test_153a_ananta_auth_manner_webhook.py",
                      "docs/150a-launch-runbook.md", "tests/150a/test_150a_launch_and_flags.py",
                      "scripts/build_overlay_bundle.py", "overlay-app/api/generated/tft.json",
                      "overlay-app/api/generated/lol.json", "scripts/build.py", "copy_pr274_meta_data()",
                      "git checkout --theirs", "git checkout --ours", "hotfix", "K1:M1"):
            self.assertIn(token, self.doc, token)

    def test_regeneration_and_require_all_procedure(self):
        for token in ("python3 scripts/compute_meta_deltas.py --write", "python3 scripts/build_overlay_bundle.py",
                      "python3 scripts/verify_full_release_gate.py --require-all", "--json-out reports/release-gate.json",
                      "--restore-dist", "python3 scripts/build.py --clean", "python3 scripts/check_build.py",
                      "python3 tests/run_js_tests.py", "142 passed", "tests/154a", "NOT_INSTALLED"):
            self.assertIn(token, self.doc, token)

    def test_five_minute_rollback_procedure(self):
        start = self.doc.index("## 7. 5분 롤백 절차")
        section = self.doc[start:self.doc.index("## 8. 156-A 산출물")]
        for token in ("0:00~0:30", "0:30~2:00", "2:00~3:30", "3:30~5:00", "ugc_enabled_games",
                      "Instant Rollback", "git revert -m 1", "git reset --hard ORIG_HEAD", "Cloudflare DNS",
                      "--require-all"):
            self.assertIn(token, section, token)

    def test_states_no_merge_or_deploy_performed_and_notes_followup_prs(self):
        for token in ("사용자 명시 승인 대기", "운영 배포는 하지 않았다", "#281", "#282",
                      "feat/156c-unconditional-go-gate", "integ/latest-257-276-147-152b"):
            self.assertIn(token, self.doc, token)


# =========================================================================== #
# 2. 150-A 런북 확장 열 K1:M1 정정
# =========================================================================== #
class Runbook150ColumnFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(RUNBOOK_150A) if RUNBOOK_150A.is_file() else ""

    def test_no_stale_column_terms(self):
        self.assertTrue(self.doc, "docs/150a-launch-runbook.md 없음")
        for stale in ("M1:O1", "M:O", "M2:O53", "A1:O53"):
            self.assertNotIn(stale, self.doc, f"낡은 표기 잔재: {stale}")

    def test_k1_m1_contract_and_reason_note(self):
        for token in ("K1:M1", "K:M", "`K1`", "K2:M53", "A1:M53", "missions!A1:M", "parseSheet",
                      "정정(156-A)", "빈 헤더", "nextjs-app/src/lib/sheets.ts"):
            self.assertIn(token, self.doc, token)

    def test_section_2_2_uses_k_columns(self):
        start = self.doc.index("### 2.2")
        section = self.doc[start:self.doc.index("### 2.3")]
        self.assertIn("`K1:M1` 에 헤더 `category`, `tip`, `likes`", section)
        self.assertIn("`K2:M53`", section)
        self.assertIn("`A1:M53`", section)

    def test_150a_test_updated_to_k_contract(self):
        text = read(TEST_150A) if TEST_150A.is_file() else ""
        self.assertTrue(text, "tests/150a/test_150a_launch_and_flags.py 없음")
        self.assertIn('"K1:M1"', text)
        self.assertIn('"K:M"', text)
        self.assertIn("test_extension_columns_start_at_k_contract", text)
        # 필수 항목 목록에서 낡은 표기를 더 이상 요구하지 않는다.
        self.assertNotIn('            "M1:O1",\n', text)
        self.assertNotIn('            "M:O",\n', text)


# =========================================================================== #
# 3. 갱신된 회귀 테스트 3종 — 단독 / 모의 통합 상태
# =========================================================================== #
class UpdatedRegressionTestsBothStates(unittest.TestCase):
    # ------------------------------------------------------------------ 147a
    def test_147a_guard_assertion_both_i18n_states(self):
        mod = load_module("t147a_156a", TEST_147A)
        base_missing = [
            "source HTML: 공통 크롬(data-nx-nav-toggle 또는 data-nx-lang)",
            "source HTML: canonical",
            "source HTML: og:title",
            "source HTML: og:image",
            "source HTML: hreflang",
            "source HTML: JSON-LD",
            "source HTML: JSON-LD dateModified",
            "source HTML: AdSense 소유확인 메타",
            "source HTML: 허브 홈 링크",
            "source HTML: 탭 앵커(id=\"tab-…\")",
            "data/apps.json pending_apps.ananta.tools: #tab- 앵커 도구 없음",
        ]
        i18n_msg = "data/i18n.json hub.ananta.card(또는 .desc) 3언어 키 없음"

        # 단독(source) 상태: hub.ananta.card/desc 없음 → 가드가 i18n 키 누락을 보고
        self.assertFalse(mod.ananta_hub_i18n_present({}))
        with mock.patch.object(mod, "i18n_strings", return_value={"nav.ananta": {"ko": "x"}}), \
                mock.patch.object(mod.nexa_build, "extra_app_contract_missing",
                                  side_effect=lambda slug: base_missing + [i18n_msg], create=True):
            mod.AnantaExtraAppGuardTests("test_guard_blocks_pr266_minimal_page_chrome_contract").\
                test_guard_blocks_pr266_minimal_page_chrome_contract()

        # 통합 스택 상태: 153-A 가 hub.ananta.card/desc 를 채움 → 가드가 그 조건을 보고하지 않음
        self.assertTrue(mod.ananta_hub_i18n_present({"hub.ananta.card": {"ko": "x"}}))
        self.assertTrue(mod.ananta_hub_i18n_present({"hub.ananta.desc": {"ko": "x"}}))
        with mock.patch.object(mod, "i18n_strings",
                               return_value={"hub.ananta.card": {"ko": "x"}, "hub.ananta.desc": {"ko": "y"}}), \
                mock.patch.object(mod.nexa_build, "extra_app_contract_missing",
                                  side_effect=lambda slug: list(base_missing), create=True):
            mod.AnantaExtraAppGuardTests("test_guard_blocks_pr266_minimal_page_chrome_contract").\
                test_guard_blocks_pr266_minimal_page_chrome_contract()

    # ------------------------------------------------------------- 149a_meta
    def _lol_fixture(self):
        champs = []
        tiers = ["S+"] * 5 + ["S"] * 8 + ["A"] * 11
        ids = ["Brand", "Jinx", "Ashe", "MissFortune", "Seraphine"] + [f"Champ{i:02d}" for i in range(5, 24)]
        for i in range(24):
            champs.append({
                "id": ids[i], "name": f"챔프{i}", "role": "메이지", "tier": tiers[i],
                "bestAug": f"aug{i}", "augScores": {f"aug{i}": 100 - i},
            })
        hub = {"version": "16.24.1", "dataChecked": {"date": "2026-12-15", "patch": "26.24"}, "champs": champs}
        snap = {
            "schema_version": "1.0", "game": "lol", "kind": "baseline-snapshot", "as_of": "2026-12-15",
            "patch": "26.24", "ddragon_version": "16.24.1",
            "champs": [{
                "id": c["id"], "name": c["name"], "role": c["role"], "tier": c["tier"],
                "tier_score": {"S+": 3, "S": 2, "A": 1}[c["tier"]],
                "best_augment": c["bestAug"], "best_augment_score": c["augScores"][c["bestAug"]],
            } for c in champs],
        }
        return hub, snap

    def _deltas_fixture(self, hub, usable: bool, files: list[str]):
        items = []
        for i, c in enumerate(hub["champs"]):
            base = {
                "id": c["id"], "name": c["name"], "role": c["role"], "tier": c["tier"],
                "tier_score": {"S+": 3, "S": 2, "A": 1}[c["tier"]],
                "best_augment": c["bestAug"], "best_augment_score": c["augScores"][c["bestAug"]],
                "derived_rank": i + 1, "avg_place": None, "delta_place": None,
            }
            if usable:
                base.update({
                    "rank_before": i + 1, "tier_before": c["tier"], "delta_rank": 0, "delta_tier": 0,
                    "trend": "same", "baseline_required": False, "changed": False, "changed_fields": [],
                    "note": "증바람 평균 등수 통계 없음 — 편집 티어 순서(derived_rank)로만 비교",
                    "summary": "변동 없음",
                })
            else:
                base.update({
                    "rank_before": None, "tier_before": None, "delta_rank": None, "delta_tier": None,
                    "trend": "new", "baseline_required": True, "changed": False, "changed_fields": [],
                    "note": "이전 LoL 증바람 스냅샷이 저장소에 없습니다 — 추측 비교 대신 new/baseline_required 로 표기",
                    "summary": "기준 스냅샷 없음 — 파생 순위 %d위" % (i + 1),
                })
            items.append(base)
        lol = {
            "baseline_required": not usable,
            "previous_source": "data/meta-snapshots/lol-2026-12-26.json" if usable else None,
            "trend_counts": ({"up": 0, "down": 0, "new": 0, "same": 24} if usable
                             else {"up": 0, "down": 0, "new": 24, "same": 0}),
            "items": items,
        }
        lol_bs = {
            "previous_available": usable, "baseline_required": not usable,
            "previous_source": "data/meta-snapshots/lol-2026-12-26.json" if usable else None,
            "snapshot_files": list(files),
            "reason": None if usable else "LoL 증바람 데이터(패치 26.24 · 기준일 2026-12-15) 비교 스냅샷 없음",
        }
        changed = [
            {"game": "tft", "type": "deck", "id": "draven", "trend": "up", "tier_before": "A", "tier_after": "S",
             "summary": "s", "changed_fields": ["tier"]},
            {"game": "tft", "type": "deck", "id": "morde", "trend": "down", "tier_before": "S", "tier_after": "A",
             "summary": "s", "changed_fields": ["tier"]},
            {"game": "tft", "type": "deck", "id": "ahri", "trend": "down", "tier_before": "A", "tier_after": "A",
             "summary": "s", "changed_fields": ["avg_place"]},
        ]
        subline = "패치 19.2 19.2b 유지 · ▲3 ▼6 · 기타 변동 2"
        if not usable:
            subline += " · LoL 증바람은 직전 스냅샷 없음(baseline_required)"
        return {
            "changed_items": changed,
            "banner": {
                "show": True, "kind": "meta_shift", "changed_count": 11, "up": 3, "down": 6, "new": 0,
                "subline": subline, "as_of": "2026-12-26T15:08:02+09:00",
                "baseline_as_of": "2026-12-26T13:20:08+09:00", "headline": "메타 변동 감지 — TFT 덱 11개 갱신",
            },
            "baseline_status": {
                "tft": {"previous_available": True, "baseline_required": False,
                        "previous_source": "data/meta-snapshots/tft-2026-12-26T1320.json",
                        "previous_provenance": {"source_commit": "060659c"},
                        "snapshot_files": ["data/meta-snapshots/tft-2026-12-26T1320.json"]},
                "lol": lol_bs,
            },
            "games": {"lol": lol},
        }

    def _synergy_fixture(self, hub, data_checked: str, usable: bool):
        champs = []
        for i, c in enumerate(hub["champs"]):
            badge = {"derived_rank": i + 1, "patch": "26.24", "delta_place": None,
                     "trend": "new", "baseline_required": True, "delta_rank": None}
            champs.append({"id": c["id"], "patch_badge": badge})
        return {
            "schema_version": "1.0", "game": "lol", "mode": "aram-mayhem", "patch": "26.24",
            "ddragon_version": "16.24.1", "data_checked": data_checked, "editorial": True,
            "status": "normalized-draft", "slot_defs": [{"id": "ap"}, {"id": "ad"}, {"id": "tank"}],
            "source": {"champion_count": 24, "hub": "site/extra/lol/index.html#lol-data"},
            "champions": champs,
            "summary": {"all_champions_baseline_required": True},
        }

    def _rank_lol_stub(self):
        def rank_lol(champs):
            order = sorted(enumerate(champs), key=lambda pair: (
                -{"S+": 3, "S": 2, "A": 1}.get(pair[1].get("tier"), 0),
                -pair[1].get("best_augment_score", -1), pair[0]))
            return {c["id"]: i + 1 for i, (_, c) in enumerate(order)}
        return SimpleNamespace(rank_lol=rank_lol)

    def test_149a_both_baseline_states(self):
        mod = load_module("t149a_156a", TEST_149A)
        hub, snap = self._lol_fixture()
        snap_rel = "data/meta-snapshots/lol-2026-12-26.json"

        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "data" / "meta-snapshots").mkdir(parents=True)
            (base / snap_rel).write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")

            # 디스크 실측 헬퍼 3상태
            state_skip = dict(hub, dataChecked={"date": "2026-12-15", "patch": "26.24"})
            state_stack = dict(hub, dataChecked={"date": "2026-12-26", "patch": "26.24"})
            self.assertEqual(mod.lol_baseline_state(state_skip, root=base), (False, [snap_rel], None))
            self.assertEqual(mod.lol_baseline_state(state_stack, root=base), (True, [snap_rel], snap_rel))
            empty = base / "empty"
            empty.mkdir()
            self.assertEqual(mod.lol_baseline_state(state_stack, root=empty), (False, [], None))

            for usable, lol_state, key in ((False, state_skip, "skip"), (True, state_stack, "usable")):
                deltas = self._deltas_fixture(hub, usable, [snap_rel])
                synergy = self._synergy_fixture(hub, lol_state["dataChecked"]["date"], usable)
                with mock.patch.object(mod, "ROOT", base), \
                        mock.patch.object(mod, "load_engine", return_value=self._rank_lol_stub()):
                    t = mod.TestMetaDeltaEngine()
                    t.test_banner_summary(deltas, lol_state)
                    t.test_lol_items_all_new_without_baseline(deltas, lol_state)
                    t.test_changed_items_and_baseline_status(deltas, lol_state)
                    s = mod.TestLoLSynergyCounterMeta()
                    s.test_header(synergy, lol_state)
                    s.test_patch_badge_mirrors_meta_deltas(synergy, deltas, lol_state)
                self.assertTrue(True, key)

    # ------------------------------------------------------------------ 113a
    def test_113a_standalone_passes(self):
        proc = subprocess.run([sys.executable, str(TEST_113A)], cwd=str(ROOT),
                              capture_output=True, text=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-1000:])
        self.assertIn("0 failed", proc.stdout)

    def test_113a_mock_integrated_stack_passes(self):
        # 현재 트리가 source 단독이면 통합 스택 상태를 모사하고, 이미 통합 스택이면 그대로 검증한다.
        already_integrated = (ROOT / "site" / "extra" / "ananta").is_dir()
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp) / "repo"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", ".pytest_cache", "node_modules", ".next"))
            if not already_integrated:
                # 통합 스택 실측 상태를 모사한다(§4.1 기준선: 14→15 허브 · 741→743 i18n · 85→87 localStorage ·
                # fetch 1→2 · supabase 1→6 · missions 4→6키). 156-A 환경 호환 검사가 이 상태에서도 통과해야 한다.
                (dst / "site" / "extra" / "ananta").mkdir(parents=True, exist_ok=True)
                (dst / "site" / "extra" / "ananta" / "index.html").write_text(
                    "<!doctype html><html><body>ananta</body></html>", encoding="utf-8")
                i18n_p = dst / "data" / "i18n.json"
                i18n = json.loads(i18n_p.read_text(encoding="utf-8"))
                for k in ("hub.ananta.card", "hub.ananta.desc"):
                    i18n["strings"][k] = {"ko": "ANANTA", "en": "ANANTA", "zh-Hant": "無限大"}
                i18n_p.write_text(json.dumps(i18n, ensure_ascii=False), encoding="utf-8")
                mj_p = dst / "data" / "game-data" / "silver-palace" / "missions.json"
                mj = json.loads(mj_p.read_text(encoding="utf-8"))
                reordered = {"verified_at": mj["verified_at"], "checked_at": "2026-12-26",
                             "sources": ["mock"], "status": mj["status"], "note": mj["note"], "rows": mj["rows"]}
                mj_p.write_text(json.dumps(reordered, ensure_ascii=False), encoding="utf-8")
                for rel in ("scripts/run_zero_result_curation_pipeline.py", "scripts/lfg_ops_maintenance.py",
                            "scripts/verify_nextjs_migration_ready.py", "scripts/lfg_safety_and_cleanup.py",
                            "scripts/ugc_moderation_guard.py"):
                    (dst / rel).write_text("# mock: supabase/postgres reference\n", encoding="utf-8")
                js_p = dst / "site" / "static" / "js" / "nexa-132b.js"
                js_p.write_text(js_p.read_text(encoding="utf-8") +
                                "\n/* mock: \"nexa:home-banner-dismiss:v1\" */\n/* mock: fetch(\"x\") */\n",
                                encoding="utf-8")
                lol_p = dst / "site" / "extra" / "lol" / "index.html"
                lol_p.write_text(lol_p.read_text(encoding="utf-8") +
                                 "\n<!-- mock: \"nexa:patch-banner:lol:\" -->\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(dst / "tests" / "113a" / "test_113a_migration_map.py")],
                                  cwd=str(dst), capture_output=True, text=True, timeout=180)
            self.assertEqual(proc.returncode, 0, proc.stdout[-2500:] + proc.stderr[-1000:])
            self.assertIn("0 failed", proc.stdout)
            self.assertIn("환경 호환", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
