#!/usr/bin/env python3
"""181-A 회귀 테스트 — 2단계(UGC·LFG) Feature Flag 안전 토글 · 서브 허브 3종 신선도 · 성장 추이 SQL.

    python3 -m pytest tests/181a/test_181a_phase2_and_subhubs.py -v
    python3 -m unittest tests/181a/test_181a_phase2_and_subhubs.py -v

검증 층
  1) 소유권·산출물 — 허용 목록의 파일만 존재 · 평문 비밀값 0
  2) `scripts/toggle_phase2_flags.py` — 경계값(199/200 · 14.9/15.0) · 보수적 재계산 ·
     미통과 게임 강제 활성화 차단(exit 3) · 1단계 수익화 플래그 0% 비활성 강제/차단(exit 4) ·
     dry-run 기본 · --apply + --config 시에만 그 파일 하나 갱신 · --json · --force 같은 우회 옵션 없음
  3) `scripts/check_subhubs_freshness.py` — 실제 저장소 스모크(3종) · --as-of D-day/경과일 경계 ·
     미확인 값 null + status "unverified" · --markdown · --strict 종료 코드 · 픽스처 루트
  4) `nextjs-app/supabase/analytics_growth_trend.sql` — pglast 전 문장 SelectStmt(읽기 전용) ·
     변이 키워드 0 · 필수 리포트 열 · 실제 migrations 스키마 컬럼만 참조 · 없는 컬럼 NULL 정직 표기
  5) `docs/181a-phase2-flags-and-subhubs.md` — 사용법 · 경계값 차단 규칙 · 실측 신선도 · SQL 스키마 주석
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
TOGGLE = SCRIPTS / "toggle_phase2_flags.py"
FRESH = SCRIPTS / "check_subhubs_freshness.py"
SQL = ROOT / "nextjs-app" / "supabase" / "analytics_growth_trend.sql"
MIGRATIONS = ROOT / "nextjs-app" / "supabase" / "migrations"
MIG_001 = MIGRATIONS / "001_init_production.sql"
DOC = ROOT / "docs" / "181a-phase2-flags-and-subhubs.md"

try:  # pglast 는 이 환경에 설치돼 있지만, 없으면 해당 검증만 skip 한다.
    import pglast  # type: ignore
except Exception:  # pragma: no cover
    pglast = None

MUTATING_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b", re.IGNORECASE
)

SECRET_PATTERNS = [
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"(?i)service_role\s*[:=]\s*['\"]eyJ"),
]


# --------------------------------------------------------------------------- #
# 헬퍼
# --------------------------------------------------------------------------- #
def run_cli(script: pathlib.Path, args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True, text=True, cwd=str(ROOT), input=input_text,
    )


def kpi_nested(games: dict) -> dict:
    """143-A evaluate_kpi_gate.py --format json 형태."""
    return {"schema": "nexa-kpi-gate-report", "task": "143-A", "report_date": "2026-12-27", "games": games}


def game_kpis(browsers, rate, browsers_decision=None, rate_decision=None) -> dict:
    return {
        "kpis": {
            "first_search_browsers": {
                "value": browsers,
                "decision": browsers_decision or ("PASS" if browsers is not None and browsers >= 200 else "FAIL"),
            },
            "research_rate_14d_pct": {
                "value": rate,
                "decision": rate_decision or ("PASS" if rate is not None and rate >= 15.0 else "FAIL"),
            },
        }
    }


def make_clean_fixture(root: pathlib.Path, updated: str = "2026-12-22", expiry: str = "2027-01-20") -> None:
    """모든 항목이 verified · fresh · 쿠폰 여유 있는 최소 저장소 픽스처."""
    (root / "site" / "extra" / "pokemon").mkdir(parents=True, exist_ok=True)
    (root / "site" / "extra" / "arc-raiders").mkdir(parents=True, exist_ok=True)
    (root / "site" / "extra" / "ananta").mkdir(parents=True, exist_ok=True)
    (root / "data" / "games" / "ananta").mkdir(parents=True, exist_ok=True)
    (root / "data" / "games" / "arc-raiders").mkdir(parents=True, exist_ok=True)
    (root / "site" / "static" / "js").mkdir(parents=True, exist_ok=True)

    pkm_inline = {
        "meta": {"official": f"{updated} 10:00 KST"},
        "sources": [
            ["참고 매체", "비공식", "https://example.invalid/stats"],
            ["포켓몬 챔피언스 공식 공지", "공지", "https://champions-news.pokemon-home.com/ko/page/878.html"],
        ],
    }
    (root / "site" / "extra" / "pokemon" / "index.html").write_text(
        "<!doctype html><html><body><script id=\"pkm-data\" type=\"application/json\">"
        + json.dumps(pkm_inline, ensure_ascii=False)
        + "</script></body></html>", encoding="utf-8",
    )
    (root / "site" / "extra" / "arc-raiders" / "index.html").write_text(
        "<!doctype html><html><body><a href=\"https://arcraiders.com/news\">news</a></body></html>",
        encoding="utf-8",
    )
    (root / "site" / "extra" / "ananta" / "index.html").write_text(
        "<!doctype html><html><body><a href=\"https://www.anantagame.com/\">site</a></body></html>",
        encoding="utf-8",
    )
    (root / "data" / "apps.json").write_text(json.dumps({
        "apps": {"pokemon": {"updated": updated}, "arc-raiders": {"updated": updated}},
        "pending_apps": {"ananta": {"updated": updated}},
    }, ensure_ascii=False), encoding="utf-8")
    (root / "data" / "patch-pipeline.json").write_text(json.dumps({
        "games": {"arc-raiders": {
            "checked_at": updated,
            "source_url": "https://arcraiders.com/news/store-update-2-11-0",
            "stale_after_days": 14,
        }}
    }, ensure_ascii=False), encoding="utf-8")
    (root / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json").write_text(
        json.dumps({"patch_checked_at": updated}), encoding="utf-8")
    (root / "data" / "games" / "ananta" / "game_meta.json").write_text(json.dumps({
        "updated_at": updated,
        "official_links": [{"type": "official_site", "label": "anantagame.com", "url": "https://www.anantagame.com/"}],
    }, ensure_ascii=False), encoding="utf-8")
    active = [
        {"g": g, "label": g, "code": f"CODE{g[:3].upper()}", "reward": "x", "s": "official",
         "expireDate": expiry, "note": "fixture", "src": "https://example.invalid/src"}
        for g in ("pokemon", "arc-raiders", "ananta")
    ]
    shared_js = (
        "/* fixture */\n(function (root) {\n"
        '  var VERIFIED_DATE = "2026-12-21";\n'
        '  var VERIFIED_AT = "2026-12-21 16:00 KST";\n'
        '  var GAMES = {\n'
        '    pokemon: {"label": "포켓몬 챔피언스", "redeem": "https://pokemonkorea.co.kr/pokemon_champions"}\n'
        '  };\n'
        "  var ACTIVE = [\n"
        + ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in active)
        + "\n  ];\n"
        "  var EXPIRED = [\n  ];\n"
        "})(this);\n"
    )
    (root / "site" / "static" / "js" / "nexa-shared-data.js").write_text(shared_js, encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1. toggle_phase2_flags.py
# --------------------------------------------------------------------------- #
class TestTogglePhase2Flags(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="nexa-181a-toggle-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.kpi_path = self.tmp / "kpi.json"

    def write_kpi(self, data) -> pathlib.Path:
        self.kpi_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return self.kpi_path

    def run_json(self, args: list[str], **kw):
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--json", *args], **kw)
        data = json.loads(proc.stdout) if proc.stdout.strip() else None
        return proc.returncode, data, proc.stderr

    # ---- 경계값 199/200 · 14.9/15.0 ----
    def test_boundary_199_200_and_14_9_15_0(self) -> None:
        self.write_kpi(kpi_nested({
            "g199": {"first_search_browsers": 199, "research_rate_14d_pct": 25.0},
            "g149": {"first_search_browsers": 250, "research_rate_14d_pct": 14.9},
            "g200": {"first_search_browsers": 200, "research_rate_14d_pct": 15.0},
            "g201": {"first_search_browsers": 201, "research_rate_14d_pct": 15.0},
        }))
        rc, plan, _ = self.run_json([])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["status"], "ok")
        self.assertEqual(plan["eligible"], ["g200", "g201"])
        self.assertEqual(plan["games_report"]["g199"]["decision"], "FAIL")
        self.assertEqual(plan["games_report"]["g149"]["decision"], "FAIL")
        self.assertEqual(plan["games_report"]["g200"]["decision"], "PASS")
        self.assertFalse(plan["games_report"]["g199"]["eligible"])
        self.assertFalse(plan["games_report"]["g149"]["eligible"])
        self.assertEqual(plan["ugc_enabled_games"]["next"], ["g200", "g201"])
        self.assertEqual(plan["lfg_enabled_games"]["next"], ["g200", "g201"])

    def test_boundary_failures_cannot_be_force_enabled_exit3(self) -> None:
        self.write_kpi(kpi_nested({
            "g199": {"first_search_browsers": 199, "research_rate_14d_pct": 30.0},
            "g149": {"first_search_browsers": 300, "research_rate_14d_pct": 14.9},
            "g200": {"first_search_browsers": 200, "research_rate_14d_pct": 15.0},
        }))
        for bad in ("g199", "g149"):
            for flag_opt in ("--enable-ugc", "--enable-lfg"):
                rc, plan, _ = self.run_json([flag_opt, bad])
                self.assertEqual(rc, 3, f"{flag_opt} {bad}")
                self.assertEqual(plan["status"], "blocked")
                self.assertEqual(plan["blocked"][0]["game"], bad)
                self.assertEqual(plan["blocked"][0]["reason"], "kpi_fail")

    def test_nested_gate_report_is_conservative(self) -> None:
        games = {
            # 수치는 PASS 지만 리포트 판정이 FAIL → 보수적으로 차단
            "reported-fail": {
                "decision": "FAIL",
                **game_kpis(250, 20.0, "PASS", "PASS"),
            },
            # 값이 없는데 PASS 라고만 적음 → PENDING_DATA(가짜 PASS 차단)
            "fake-pass": {"decision": "PASS", "kpis": {
                "first_search_browsers": {"value": None, "decision": "PASS"},
                "research_rate_14d_pct": {"value": None, "decision": "PASS"},
            }},
            "missing-metric": {"first_search_browsers": 250},
            "good": game_kpis(210, 15.0),
        }
        games["good"]["decision"] = "PASS"
        self.write_kpi(kpi_nested(games))
        rc, plan, _ = self.run_json([])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["eligible"], ["good"])
        self.assertEqual(plan["games_report"]["reported-fail"]["decision"], "FAIL")
        self.assertEqual(plan["games_report"]["fake-pass"]["decision"], "PENDING_DATA")
        self.assertEqual(plan["games_report"]["missing-metric"]["decision"], "PENDING_DATA")

    def test_pending_data_force_enable_blocked_exit3(self) -> None:
        self.write_kpi(kpi_nested({"missing": {"first_search_browsers": 250}}))
        rc, plan, _ = self.run_json(["--enable-ugc", "missing"])
        self.assertEqual(rc, 3)
        self.assertEqual(plan["blocked"][0]["reason"], "kpi_pending_data")

    def test_unknown_game_force_enable_blocked_exit3(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        rc, plan, _ = self.run_json(["--enable-ugc", "not-in-report"])
        self.assertEqual(rc, 3)
        self.assertEqual(plan["blocked"][0]["reason"], "not_in_report")

    # ---- dry-run 기본 · --apply + --config ----
    def test_dry_run_is_default_and_writes_nothing(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        original = '{"ugc_enabled_games": [], "lfg_enabled_games": []}'
        cfg.write_text(original, encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg)])
        self.assertEqual(rc, 0)
        self.assertTrue(plan["dry_run"])
        self.assertFalse(plan["applied"])
        self.assertEqual(plan["ugc_enabled_games"]["next"], ["good"])
        self.assertEqual(cfg.read_text(encoding="utf-8"), original)

    def test_apply_updates_config_and_forces_monetization_zero(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply"])
        self.assertEqual(rc, 0)
        self.assertTrue(plan["applied"])
        self.assertFalse(plan["dry_run"])
        self.assertEqual(plan["written"], {"config": str(cfg)})
        saved = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(saved["ugc_enabled_games"], ["good"])
        self.assertEqual(saved["lfg_enabled_games"], ["good"])
        self.assertIs(saved["phase1_monetization_enabled"], False)
        self.assertEqual(saved["phase1_monetization_pct"], 0)
        self.assertEqual(saved["schema"], "nexa-phase2-flags")

    def test_apply_without_config_exit2(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--apply", "--json"])
        self.assertEqual(proc.returncode, 2)

    def test_dry_run_and_apply_are_mutually_exclusive(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--dry-run", "--apply"])
        self.assertEqual(proc.returncode, 2)

    # ---- 현재 목록 정리 · 킬 스위치 · 플래그 선택 ----
    def test_existing_non_pass_game_removed_fail_closed(self) -> None:
        self.write_kpi(kpi_nested({
            "good": game_kpis(210, 15.0),
            "g199": {"first_search_browsers": 199, "research_rate_14d_pct": 20.0},
        }))
        cfg = self.tmp / "flags.json"
        cfg.write_text(json.dumps({"ugc_enabled_games": ["g199", "good"], "lfg_enabled_games": ["g199"]}),
                       encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply"])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["ugc_enabled_games"]["next"], ["good"])
        self.assertEqual(plan["ugc_enabled_games"]["removed_not_pass"], ["g199"])
        self.assertEqual(plan["lfg_enabled_games"]["next"], ["good"])
        saved = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(saved["ugc_enabled_games"], ["good"])
        self.assertEqual(saved["lfg_enabled_games"], ["good"])

    def test_clear_is_kill_switch(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        cfg.write_text(json.dumps({"ugc_enabled_games": ["good"], "lfg_enabled_games": ["good"]}),
                       encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply", "--clear"])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["ugc_enabled_games"]["next"], [])
        self.assertEqual(plan["ugc_enabled_games"]["action"], "clear")
        saved = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(saved["ugc_enabled_games"], [])
        self.assertEqual(saved["lfg_enabled_games"], [])

    def test_flags_selection_updates_only_chosen_flag(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        cfg.write_text(json.dumps({"ugc_enabled_games": [], "lfg_enabled_games": ["prev"]}),
                       encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply", "--flags", "ugc"])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["ugc_enabled_games"]["next"], ["good"])
        self.assertEqual(plan["lfg_enabled_games"]["next"], ["prev"])
        self.assertFalse(plan["lfg_enabled_games"]["updated"])
        saved = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(saved["lfg_enabled_games"], ["prev"])

    def test_disable_removes_game(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0), "also": game_kpis(300, 20.0)}))
        cfg = self.tmp / "flags.json"
        cfg.write_text(json.dumps({"ugc_enabled_games": ["good", "also"]}), encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply", "--disable-ugc", "also"])
        self.assertEqual(rc, 0)
        self.assertEqual(plan["ugc_enabled_games"]["next"], ["good"])

    def test_force_enable_block_does_not_write_config_even_with_apply(self) -> None:
        self.write_kpi(kpi_nested({
            "good": game_kpis(210, 15.0),
            "g199": {"first_search_browsers": 199, "research_rate_14d_pct": 20.0},
        }))
        cfg = self.tmp / "flags.json"
        original = '{"ugc_enabled_games": ["good"]}'
        cfg.write_text(original, encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply", "--enable-ugc", "g199"])
        self.assertEqual(rc, 3)
        self.assertFalse(plan["applied"])
        self.assertEqual(cfg.read_text(encoding="utf-8"), original)

    # ---- 1단계 수익화 플래그 0% 비활성 강제 ----
    def test_monetization_cli_attempts_blocked_exit4(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        rc, plan, _ = self.run_json(["--monetization-pct", "10"])
        self.assertEqual(rc, 4)
        self.assertEqual(plan["status"], "blocked_monetization")
        self.assertFalse(plan["applied"])
        self.assertTrue(plan["phase1_monetization"]["violations"])
        rc2, plan2, _ = self.run_json(["--enable-monetization"])
        self.assertEqual(rc2, 4)
        self.assertEqual(plan2["status"], "blocked_monetization")

    def test_monetization_zero_cli_is_allowed(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        rc, plan, _ = self.run_json(["--monetization-pct", "0"])
        self.assertEqual(rc, 0)
        self.assertIs(plan["phase1_monetization"]["enabled"], False)
        self.assertEqual(plan["phase1_monetization"]["rollout_pct"], 0)

    def test_monetization_violation_in_config_blocked_exit4_and_not_written(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        original = json.dumps({
            "ugc_enabled_games": [],
            "phase1_monetization_enabled": True,
            "phase1_monetization_pct": 25,
        })
        cfg.write_text(original, encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply"])
        self.assertEqual(rc, 4)
        self.assertEqual(plan["status"], "blocked_monetization")
        self.assertFalse(plan["applied"])
        keys = {v["key"] for v in plan["phase1_monetization"]["violations"]}
        self.assertIn("phase1_monetization_enabled", keys)
        self.assertIn("phase1_monetization_pct", keys)
        self.assertEqual(cfg.read_text(encoding="utf-8"), original)

    def test_nested_monetization_object_violation_blocked(self) -> None:
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        cfg = self.tmp / "flags.json"
        cfg.write_text(json.dumps({"phase1_monetization": {"enabled": True, "rollout_pct": 50}}),
                       encoding="utf-8")
        rc, plan, _ = self.run_json(["--config", str(cfg), "--apply"])
        self.assertEqual(rc, 4)
        self.assertEqual(plan["status"], "blocked_monetization")
        self.assertGreaterEqual(len(plan["phase1_monetization"]["violations"]), 1)

    # ---- 입력 · 우회 옵션 ----
    def test_stdin_kpi_json(self) -> None:
        payload = json.dumps(kpi_nested({"good": game_kpis(210, 15.0)}), ensure_ascii=False)
        proc = run_cli(TOGGLE, ["--kpi-json", "-", "--json"], input_text=payload)
        self.assertEqual(proc.returncode, 0)
        plan = json.loads(proc.stdout)
        self.assertEqual(plan["eligible"], ["good"])

    def test_bad_inputs_exit2(self) -> None:
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.tmp / "missing.json"), "--json"])
        self.assertEqual(proc.returncode, 2)
        self.kpi_path.write_text("{not json", encoding="utf-8")
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--json"])
        self.assertEqual(proc.returncode, 2)
        self.write_kpi(kpi_nested({"good": game_kpis(210, 15.0)}))
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--enable-ugc", "Bad Slug!", "--json"])
        self.assertEqual(proc.returncode, 2)

    def test_no_force_bypass_option(self) -> None:
        self.write_kpi(kpi_nested({"g199": {"first_search_browsers": 199, "research_rate_14d_pct": 20.0}}))
        proc = run_cli(TOGGLE, ["--kpi-json", str(self.kpi_path), "--enable-ugc", "g199", "--force"])
        self.assertEqual(proc.returncode, 2)  # argparse 미지원 옵션 → 우회 경로 없음

    def test_script_contract_text(self) -> None:
        src = TOGGLE.read_text(encoding="utf-8")
        self.assertIn("dry", src.lower())
        self.assertIn("ugc_enabled_games", src)
        self.assertIn("lfg_enabled_games", src)
        self.assertIn("phase1_monetization", src)


# --------------------------------------------------------------------------- #
# 2. check_subhubs_freshness.py
# --------------------------------------------------------------------------- #
class TestSubhubsFreshness(unittest.TestCase):
    def _json(self, args: list[str]) -> tuple[int, dict, str]:
        proc = run_cli(FRESH, ["--json", *args])
        data = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else None
        return proc.returncode, data, proc.stderr

    def test_real_repo_smoke_as_of_2026_12_27(self) -> None:
        rc, rep, _ = self._json(["--as-of", "2026-12-27"])
        self.assertEqual(rc, 0)
        self.assertEqual(rep["schema"], "nexa-subhubs-freshness")
        self.assertEqual(rep["task"], "181-A")
        self.assertEqual(rep["as_of"], "2026-12-27")
        self.assertEqual([h["slug"] for h in rep["subhubs"]], ["pokemon", "arc-raiders", "ananta"])
        by = {h["slug"]: h for h in rep["subhubs"]}

        pkm = by["pokemon"]
        self.assertEqual(pkm["checked_at"], "2026-12-15")
        self.assertEqual(pkm["age_days"], 12)
        self.assertEqual(pkm["state"], "due_soon")
        self.assertIn("pokemon-home.com", pkm["official_source_url"])
        self.assertEqual(pkm["coupon_expiry"], "2026-12-31")
        self.assertEqual(pkm["coupon_d_day"], 4)
        self.assertEqual(pkm["coupon_status"], "expiring")
        self.assertEqual(pkm["coupon"]["code"], "10M1NTRNR")
        self.assertEqual(pkm["coupon"]["code_status"], "reported")
        for field in ("checked_at", "official_source_url", "coupon_expiry"):
            self.assertEqual(pkm["fields"][field]["status"], "verified")
            self.assertIsNotNone(pkm["fields"][field]["value"])

        arc = by["arc-raiders"]
        self.assertEqual(arc["checked_at"], "2026-12-22")
        self.assertEqual(arc["age_days"], 5)
        self.assertEqual(arc["state"], "fresh")
        self.assertIn("arcraiders.com", arc["official_source_url"])
        self.assertIsNone(arc["coupon_expiry"])
        self.assertIsNone(arc["coupon_d_day"])
        self.assertEqual(arc["coupon_status"], "unverified")
        self.assertEqual(arc["fields"]["coupon_expiry"]["status"], "unverified")
        self.assertEqual(arc["fields"]["checked_at"]["status"], "verified")
        self.assertEqual(arc["fields"]["official_source_url"]["status"], "verified")

        ana = by["ananta"]
        self.assertEqual(ana["checked_at"], "2026-12-26")
        self.assertEqual(ana["age_days"], 1)
        self.assertEqual(ana["state"], "fresh")
        self.assertIn("anantagame.com", ana["official_source_url"])
        self.assertIsNone(ana["coupon_expiry"])
        self.assertEqual(ana["fields"]["coupon_expiry"]["status"], "unverified")

        # 미확인 값은 추측하지 않고 null + unverified 여야 한다.
        for hub in rep["subhubs"]:
            for field in hub["fields"].values():
                if field["status"] == "unverified":
                    self.assertIsNone(field["value"])
        # ANANTA 확인일 근거 충돌(앱 메타 12-26 vs 데이터 파일 12-03·12-15)은 경고로 남는다.
        ana_rules = {f["rule"] for f in ana["findings"]}
        self.assertIn("SF10", ana_rules)

    def test_as_of_d_day_and_age_boundaries(self) -> None:
        cases = [
            ("2026-12-27", 4, "expiring", 12, "due_soon"),
            ("2026-12-29", 2, "expiring", 14, "due_soon"),   # age == 14 → 아직 stale 아님
            ("2026-12-30", 1, "expiring", 15, "stale"),      # age > 14 → stale
            ("2026-12-31", 0, "expiring", 16, "stale"),      # D-day 0 → 당일 만료(expiring)
            ("2027-01-01", -1, "expired", 17, "stale"),      # D-day 음수 → expired
        ]
        for as_of, dday, cstatus, age, state in cases:
            rc, rep, _ = self._json(["--as-of", as_of])
            self.assertEqual(rc, 0, as_of)
            pkm = rep["subhubs"][0]
            self.assertEqual(pkm["slug"], "pokemon")
            self.assertEqual(pkm["coupon_d_day"], dday, as_of)
            self.assertEqual(pkm["coupon_status"], cstatus, as_of)
            self.assertEqual(pkm["age_days"], age, as_of)
            self.assertEqual(pkm["state"], state, as_of)

    def test_markdown_output(self) -> None:
        proc = run_cli(FRESH, ["--markdown", "--as-of", "2026-12-27"])
        self.assertEqual(proc.returncode, 0)
        md = proc.stdout
        self.assertIn("| 서브 허브 |", md)
        self.assertIn("포켓몬 챔피언스", md)
        self.assertIn("아크 레이더스", md)
        self.assertIn("ANANTA", md)
        self.assertIn("10M1NTRNR", md)
        self.assertIn("D-4", md)
        self.assertIn("unverified", md)
        self.assertIn("2026-12-15", md)
        self.assertIn("2026-12-22", md)
        self.assertIn("2026-12-26", md)

    def test_strict_exit_code_on_repo_has_warnings(self) -> None:
        proc = run_cli(FRESH, ["--as-of", "2026-12-27", "--strict", "--json"])
        self.assertEqual(proc.returncode, 2)
        rep = json.loads(proc.stdout)
        self.assertFalse(rep["ok"])
        self.assertGreater(rep["summary"]["warnings"], 0)

    def test_clean_fixture_all_verified_and_strict_passes(self) -> None:
        root = pathlib.Path(tempfile.mkdtemp(prefix="nexa-181a-fresh-"))
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        make_clean_fixture(root)
        rc, rep, _ = self._json(["--root", str(root), "--as-of", "2026-12-27"])
        self.assertEqual(rc, 0)
        self.assertTrue(rep["ok"], rep["findings"])
        self.assertEqual(rep["findings"], [])
        for hub in rep["subhubs"]:
            self.assertEqual(hub["state"], "fresh")
            for field in ("checked_at", "official_source_url", "coupon_expiry"):
                self.assertEqual(hub["fields"][field]["status"], "verified")
        proc = run_cli(FRESH, ["--root", str(root), "--as-of", "2026-12-27", "--strict", "--json"])
        self.assertEqual(proc.returncode, 0)

    def test_fixture_dday_and_expired(self) -> None:
        root = pathlib.Path(tempfile.mkdtemp(prefix="nexa-181a-fresh-"))
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        make_clean_fixture(root, updated="2026-12-22", expiry="2026-12-31")
        rc, rep, _ = self._json(["--root", str(root), "--as-of", "2026-12-31"])
        self.assertEqual(rc, 0)
        self.assertEqual(rep["subhubs"][0]["coupon_d_day"], 0)
        self.assertEqual(rep["subhubs"][0]["coupon_status"], "expiring")
        rc, rep, _ = self._json(["--root", str(root), "--as-of", "2027-01-01"])
        self.assertEqual(rep["subhubs"][0]["coupon_d_day"], -1)
        self.assertEqual(rep["subhubs"][0]["coupon_status"], "expired")
        # 만료 + stale → strict 실패
        proc = run_cli(FRESH, ["--root", str(root), "--as-of", "2027-01-01", "--strict", "--json"])
        self.assertEqual(proc.returncode, 2)

    def test_unverified_nulls_when_files_missing(self) -> None:
        root = pathlib.Path(tempfile.mkdtemp(prefix="nexa-181a-empty-"))
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        (root / "site" / "extra" / "pokemon").mkdir(parents=True)
        rc, rep, _ = self._json(["--root", str(root), "--as-of", "2026-12-27"])
        self.assertEqual(rc, 0)
        self.assertFalse(rep["ok"])
        pkm = rep["subhubs"][0]
        self.assertIsNone(pkm["checked_at"])
        self.assertEqual(pkm["checked_at_status"], "unverified")
        self.assertIsNone(pkm["official_source_url"])
        self.assertEqual(pkm["official_source_url_status"], "unverified")
        self.assertIsNone(pkm["coupon_expiry"])
        self.assertEqual(pkm["coupon_expiry_status"], "unverified")
        self.assertEqual(pkm["state"], "unverified")
        for field in pkm["fields"].values():
            self.assertEqual(field["status"], "unverified")
            self.assertIsNone(field["value"])
        rules = {f["rule"] for f in rep["findings"]}
        self.assertIn("SF1", rules)   # 다른 두 허브 HTML 없음(error)
        self.assertIn("SF2", rules)   # 확인일 미확인
        self.assertIn("SF4", rules)   # 쿠폰 만료일 미확인

    def test_invalid_as_of_exit2(self) -> None:
        proc = run_cli(FRESH, ["--as-of", "not-a-date"])
        self.assertEqual(proc.returncode, 2)


# --------------------------------------------------------------------------- #
# 3. analytics_growth_trend.sql
# --------------------------------------------------------------------------- #
class TestAnalyticsGrowthTrendSql(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = SQL.read_text(encoding="utf-8")
        cls.cleaned = re.sub(r"--[^\n]*", "", cls.raw)
        cls.cleaned = re.sub(r"/\*.*?\*/", "", cls.cleaned, flags=re.DOTALL)

    def test_sql_file_exists_and_is_readonly_text(self) -> None:
        self.assertTrue(SQL.is_file())
        self.assertIn("SELECT", self.cleaned.upper())
        self.assertIsNone(MUTATING_SQL_RE.search(self.cleaned),
                          "analytics_growth_trend.sql must be strictly read-only SELECT")
        self.assertIn("$1::date", self.raw)

    def test_pglast_parses_all_statements_as_select(self) -> None:
        if pglast is None:  # pragma: no cover
            self.skipTest("pglast 미설치")
        stmts = pglast.parse_sql(self.raw)
        self.assertEqual(len(stmts), 4)
        for idx, raw_stmt in enumerate(stmts):
            stmt = raw_stmt.stmt
            self.assertIsInstance(stmt, pglast.ast.SelectStmt, f"statement {idx} is not SELECT")
            # SELECT ... INTO 는 테이블을 만들므로 금지
            self.assertIsNone(getattr(stmt, "intoClause", None), f"statement {idx} has SELECT INTO")

    def test_required_report_outputs_present(self) -> None:
        for token in (
            # ① 전주 대비 UV/PV 증감률
            "prev_week_pv", "this_week_pv", "pv_change_pct",
            "prev_week_uv", "this_week_uv", "uv_change_pct",
            # ② 유입경로별 전환(검색 실행률)
            "channel", "pv_share_pct", "search_events_attributed",
            "search_execution_rate_pct", "conversion_status", "unavailable_schema",
            "search_events_per_100_page_views",
            # ③ 0건 검색어 해소율
            "before_zero_rate_pct", "after_zero_rate_pct", "zero_rate_change_pp",
            "zero_queries_before", "resolved_queries", "zero_query_resolution_rate_pct",
        ):
            self.assertIn(token, self.cleaned, token)

    def test_honest_null_for_missing_schema(self) -> None:
        # source migrations 에 없는 컬럼(006 device_class · game_slug)은 읽지 않고 NULL + 주석.
        self.assertNotRegex(self.cleaned, r"\be\.(device_class|game_slug)\b")
        self.assertRegex(self.cleaned, r"null::numeric\s+as search_execution_rate_pct")
        self.assertRegex(self.cleaned, r"null::text\s+as device_class")
        self.assertRegex(self.cleaned, r"null::text\s+as game_slug")
        self.assertIn("006", self.raw)
        self.assertIn("unavailable_schema", self.raw)

    def test_source_columns_exist_in_migrations(self) -> None:
        """SQL 이 참조하는 e.<col> 은 실제 001 스키마 컬럼이어야 한다(추정 컬럼 0)."""
        mig_text = MIG_001.read_text(encoding="utf-8")
        page_views_block = mig_text.split("create table if not exists public.page_views")[1].split(");")[0]
        search_events_block = mig_text.split("create table if not exists public.search_events")[1].split(");")[0]
        allowed = set(re.findall(r"^\s+([a-z_]+)\s+", page_views_block, re.M))
        allowed |= set(re.findall(r"^\s+([a-z_]+)\s+", search_events_block, re.M))
        self.assertIn("browser_id", allowed)
        self.assertIn("session_id", allowed)
        self.assertIn("query_norm", allowed)
        self.assertIn("results", allowed)
        self.assertNotIn("device_class", allowed)
        self.assertNotIn("game_slug", allowed)
        used = set(re.findall(r"\be\.([a-z_][a-z0-9_]*)", self.cleaned))
        self.assertTrue(used)
        self.assertEqual(sorted(used - allowed), [], "SQL references columns not in migrations 001")
        # source migrations 어디에도 device_class/game_slug 컬럼 정의가 없어야 한다.
        for mig in sorted(MIGRATIONS.glob("*.sql")):
            text = mig.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"add\s+column\s+if\s+not\s+exists\s+(device_class|game_slug)")

    def test_week_and_before_after_windows_defined(self) -> None:
        for token in ("prev_start_at", "prev_end_at", "this_end_at", "before_start_at", "cutoff_at", "after_end_at"):
            self.assertIn(token, self.cleaned)


# --------------------------------------------------------------------------- #
# 4. 산출물 · 문서 · 비밀값
# --------------------------------------------------------------------------- #
class TestDeliverablesAndDocs(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        for path in (TOGGLE, FRESH, SQL, DOC):
            self.assertTrue(path.is_file(), str(path))
        self.assertTrue((ROOT / "tests" / "181a" / "test_181a_phase2_and_subhubs.py").is_file())

    def test_doc_covers_usage_boundaries_results_and_sql_schema(self) -> None:
        text = DOC.read_text(encoding="utf-8")
        for token in (
            "toggle_phase2_flags.py", "--kpi-json", "--config", "--apply", "--dry-run", "--json",
            "199", "200", "14.9", "15.0", "exit 3", "exit 4", "종료 코드 3", "종료 코드 4",
            "check_subhubs_freshness.py", "--markdown", "--as-of", "--strict",
            "10M1NTRNR", "2026-12-31", "D-4", "unverified",
            "analytics_growth_trend.sql", "pglast", "device_class", "game_slug",
            "NULL", "unavailable_schema",
        ):
            self.assertIn(token, text, token)

    def test_149a_sql_allowlist_patch_provided(self) -> None:
        """181-A 새 SQL 은 tests/149a 허용 목록 밖이라 1줄 패치를 제출한다(독점 영역 밖 파일 미수정)."""
        patch = ROOT / "tests" / "181a" / "patches" / "149a_allow_181a_analytics_growth_trend.patch"
        self.assertTrue(patch.is_file())
        text = patch.read_text(encoding="utf-8")
        self.assertIn("+            \"nextjs-app/supabase/analytics_growth_trend.sql\"", text)
        self.assertIn("tests/149a/test_149a_nextjs_backend.py", text)
        if (ROOT / ".git").exists():
            proc = subprocess.run(["git", "apply", "--check", str(patch)],
                                  cwd=str(ROOT), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_no_secret_like_values_in_new_files(self) -> None:
        for path in (TOGGLE, FRESH, SQL, DOC):
            text = path.read_text(encoding="utf-8")
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(text), f"secret-like value in {path}")


if __name__ == "__main__":
    unittest.main()
