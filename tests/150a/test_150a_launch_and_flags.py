#!/usr/bin/env python3
"""150-A 회귀 테스트 — 실서비스 런칭 런북 · missions 10열 템플릿 · Feature Flag(`ugc_enabled_games`) 격리.

    python3 -m pytest tests/150a/ -v
    python3 -m unittest tests/150a/test_150a_launch_and_flags.py -v

검증 층
  1) `docs/templates/150a-missions-sheet-10col.tsv` — 헤더 = `validate_missions_sheet.SHEET_COLUMNS` 10열 ·
     헤더 포함 53줄(실제 published 52행) · 행마다 10셀 · 줄바꿈 셀 인용 복원 · 실제 missions.json 과
     10열 값 완전 일치 · `validate_rows(require_category=False)` 문제 0 · 런북 부록 A(`M:O` 확장 3열)와
     합치면 원본 13필드와 완전 일치
  2) `nextjs-app/src/lib/feature-flags.ts` — 타입 표기만 걷어낸 런타임을 quickjs 로 실제 실행:
     · `ugc_enabled_games` 기본값 `[]`(전부 비활성) · 빈 문자열 킬 스위치 · 우선순위
     · KPI 경계 199 FAIL / 200 PASS · 14.9 FAIL / 15.0 PASS · 측정 없음/비수치/NaN/Inf → PENDING_DATA
     · 기능 게이트: tips·lfg·profile·overlay(지원 3게임) · 기본 꺼짐 · 이미지(PENDING_DATA) 차단
     · `isUgcEnabledForGame` == `getFeatureGateStatus().enabled`
     · `assertUgcFeatureEnabled` → `UgcFeatureDisabledError`(status 404, code) · 응답 본문에 수치 없음
     · 143-A 판정 리포트(`kpis.*.value`·`decision`)와 평면 측정값 모두 · 보수적 판정 우선
  3) `docs/150a-launch-runbook.md` — 필수 섹션(시트 템플릿·Supabase 001/RLS 검증 SQL·Vercel P/P/D env·
     도메인/Cloudflare DNS·즉시 롤백·사용자 몫 분리·KPI/플래그 계약) 존재 · 비밀값 패턴 0건
  4) 범위 — 기존 `supabase/*.sql` 개수 불변(새 SQL 0) · 산출물이 `dist/` 밖
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_missions_sheet as vms  # noqa: E402

TEMPLATE_TSV = ROOT / "docs" / "templates" / "150a-missions-sheet-10col.tsv"
RUNBOOK_MD = ROOT / "docs" / "150a-launch-runbook.md"
FLAGS_TS = ROOT / "nextjs-app" / "src" / "lib" / "feature-flags.ts"
MISSIONS_JSON = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
APPS_JSON = ROOT / "data" / "apps.json"
REGISTRY_JSON = ROOT / "data" / "registry.json"

NON_GAME_APP_SLUGS = {"codes", "calendar", "my", "feed"}


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1) 10열 TSV 템플릿
# --------------------------------------------------------------------------- #
def parse_tsv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text), delimiter="\t", quotechar='"'))


def template_records() -> list[list[str]]:
    return parse_tsv(read(TEMPLATE_TSV))


def original_rows() -> list[dict]:
    return json.loads(read(MISSIONS_JSON))["rows"]


class MissionsTemplateTests(unittest.TestCase):
    def test_template_exists_and_has_header_plus_52_rows(self):
        self.assertTrue(TEMPLATE_TSV.exists(), "10열 템플릿이 없습니다")
        records = template_records()
        self.assertEqual(len(records), 53, "헤더 1줄 + 실제 published 52행 = 53줄이어야 합니다")
        for i, row in enumerate(records):
            self.assertEqual(len(row), 10, f"레코드 {i} 가 10열이 아닙니다: {len(row)}")
        self.assertTrue(TEMPLATE_TSV.read_text(encoding="utf-8").endswith("\n"))

    def test_header_matches_single_source_sheet_columns_in_order(self):
        header = template_records()[0]
        self.assertEqual(header, list(vms.SHEET_COLUMNS))
        self.assertEqual(
            header,
            [
                "status",
                "slug",
                "title",
                "aliases",
                "next_action",
                "location_or_requirement",
                "steps",
                "game_version",
                "verified_at",
                "source_url",
            ],
        )

    def test_rows_match_real_missions_json_10_columns_exactly(self):
        records = template_records()
        header = records[0]
        body = [dict(zip(header, row)) for row in records[1:]]
        rebuilt = [vms.from_sheet_row(row) for row in body]
        original = original_rows()
        self.assertEqual(len(rebuilt), len(original), "실제 missions.json 행 수와 같아야 합니다")
        for i, (got, want) in enumerate(zip(rebuilt, original)):
            for col in vms.SHEET_COLUMNS:
                self.assertIn(col, got, f"행 {i}: {col} 누락")
                expected = want.get(col)
                if col in ("aliases", "steps"):
                    self.assertEqual(got[col], expected if expected is not None else [], f"행 {i} {col}")
                elif col == "source_url" and (expected is None or expected == ""):
                    self.assertNotIn("source_url", got)
                else:
                    self.assertEqual(got[col], str(expected), f"행 {i} {col}")
            # 10열 밖 확장 3열은 10열 템플릿에 없다(부록 A 담당).
            for extra in vms.EXTRA_COLUMNS:
                self.assertNotIn(extra, got)

    def test_multiline_steps_are_quoted_and_preserved(self):
        text = read(TEMPLATE_TSV)
        # 적어도 하나의 steps 셀은 실제 줄바꿈을 가진 인용 셀이다.
        self.assertIn('"', text)
        records = template_records()
        header = records[0]
        steps_idx = header.index("steps")
        newline_cells = [r[steps_idx] for r in records[1:] if "\n" in r[steps_idx]]
        self.assertGreater(len(newline_cells), 0, "steps 줄바꿈 셀이 있어야 합니다")
        # raw 파싱(csv 아님)으로는 헤더 다음 줄이 아니라 인용으로 줄이 이어진다.
        raw_lines = text.splitlines()
        self.assertGreater(len(raw_lines), 53, "steps 인용 셀 때문에 raw 줄 수는 53줄보다 많아야 합니다")

    def test_10_columns_pass_validator_without_category_and_rebuilt_rows_are_unique(self):
        records = template_records()
        header = records[0]
        rebuilt = [vms.from_sheet_row(dict(zip(header, row))) for row in records[1:]]
        problems = vms.validate_rows(rebuilt, require_category=False)
        self.assertEqual(problems, [], f"10열 템플릿 검증 문제: {problems[:5]}")
        slugs = [r["slug"] for r in rebuilt]
        self.assertEqual(len(slugs), len(set(slugs)), "slug 중복")
        self.assertTrue(all(r["status"] == "published" for r in rebuilt))
        self.assertEqual(len(vms.published_rows(rebuilt)), 52)

    def test_rows_are_all_published_and_slug_pattern_valid(self):
        for row in template_records()[1:]:
            self.assertEqual(row[0], "published")
            self.assertRegex(row[1], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


# --------------------------------------------------------------------------- #
# 2) Feature Flags — TS 런타임을 quickjs 로 실행
# --------------------------------------------------------------------------- #
_ANNOTATIONS = [
    ": value is Record<string, unknown>",
    ": EvaluatorReport | null | undefined",
    ": UgcDisabledResponseBody",
    ": UgcEnabledGamesResolution",
    ": FeatureGateReason",
    ": FeatureGateStatus",
    ": FeatureGateOptions",
    ": GameKpiGate",
    ": GameKpiInput",
    ": EnvRecord",
    ": KpiDecision | null",
    ": Record<string, unknown>",
    ": Record<string, boolean>",
    ": Record<string, GameKpiInput>",
    ": readonly UgcFeature[]",
    ": readonly string[]",
    ": unknown[]",
    ": string[]",
    ": GameKpiInput",
    ": KpiDecision",
    ": number | null",
    ": number",
    ": boolean",
    ": string",
    ": unknown",
]
_RUNTIME_START = "export const UGC_ENABLED_GAMES_ENV"


def flags_runtime_js() -> str:
    """feature-flags.ts 에서 타입 선언부를 떼고 런타임 부분의 타입 표기만 걷어낸 JS."""
    src = read(FLAGS_TS)
    assert _RUNTIME_START in src, "feature-flags.ts 런타임 시작점을 찾지 못했습니다"
    js = src[src.index(_RUNTIME_START):]
    js = js.replace("export ", "")
    js = re.sub(r"\s+as const", "", js)
    for ann in sorted(_ANNOTATIONS, key=len, reverse=True):
        js = js.replace(ann, "")
    leftovers = []
    for i, line in enumerate(js.split("\n"), 1):
        if re.search(r"\bfunction\s+\w+\([^)]*:", line) or re.search(r"\)\s*:\s*[A-Za-z]", line):
            leftovers.append((i, line.strip()))
        if re.search(r"\bconst\s+\w+\s*:\s*[A-Za-z]", line):
            leftovers.append((i, line.strip()))
    assert not leftovers, f"TS 타입 표기가 남았습니다: {leftovers[:5]}"
    return js


class FeatureFlagsContractSourceTests(unittest.TestCase):
    def test_flags_file_is_pure_typescript_without_framework_imports(self):
        self.assertTrue(FLAGS_TS.exists(), "feature-flags.ts 가 없습니다")
        src = read(FLAGS_TS)
        self.assertIsNone(re.search(r"(?m)^\s*import\s", src),
                          "외부 의존성(Next.js·Supabase) 없이 동작해야 합니다")
        self.assertNotIn("require(", src)
        runtime = src[src.index(_RUNTIME_START):]
        self.assertNotIn("NEXT_PUBLIC_", runtime, "플래그 목록은 서버 전용 — NEXT_PUBLIC_ 금지")
        for export in (
            "export function getFeatureGateStatus",
            "export function isUgcEnabledForGame",
            "export function assertUgcFeatureEnabled",
            "export function evaluateGameKpi",
            "export function getEnabledGames",
            "export function ugcDisabledResponseBody",
            "export function parseUgcEnabledGames",
            "export function resolveUgcEnabledGames",
            "export function kpiByGameFromReport",
            "export class UgcFeatureDisabledError",
        ):
            self.assertIn(export, src, f"필수 export 누락: {export}")
        self.assertIn('UGC_ENABLED_GAMES_ENV = "ugc_enabled_games"', src)
        self.assertIn("firstSearchBrowsers: 200", src)
        self.assertIn("researchRate14dPct: 15.0", src)

    def test_runtime_evaluates_in_quickjs_and_constants_match(self):
        from quickjs import Context

        ctx = Context()
        ctx.eval(flags_runtime_js())
        self.assertEqual(json.loads(ctx.eval("JSON.stringify(KPI_THRESHOLDS)")),
                         {"firstSearchBrowsers": 200, "researchRate14dPct": 15.0})
        self.assertEqual(ctx.eval("UGC_ENABLED_GAMES_ENV"), "ugc_enabled_games")
        self.assertEqual(ctx.eval("KPI_WINDOW_DAYS"), 14)
        self.assertEqual(ctx.eval("KPI_TIMEZONE"), "Asia/Seoul")
        self.assertEqual(json.loads(ctx.eval("JSON.stringify(UGC_FEATURES)")),
                         ["tips", "lfg", "profile", "overlay"])
        self.assertEqual(json.loads(ctx.eval("JSON.stringify(OVERLAY_SUPPORTED_GAMES)")),
                         ["tft", "lol", "silver-palace"])
        self.assertEqual(json.loads(ctx.eval("JSON.stringify(UGC_FEATURE_SOURCES.tips)")),
                         {"pr": 262, "task": "143-A", "label": "한줄 팁 UGC"})
        self.assertEqual(ctx.eval("UGC_FEATURE_SOURCES.lfg.pr"), 265)
        self.assertEqual(ctx.eval("UGC_FEATURE_SOURCES.profile.pr"), 265)
        self.assertEqual(ctx.eval("UGC_FEATURE_SOURCES.overlay.pr"), 264)


class FeatureFlagRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from quickjs import Context

        cls.ctx = Context()
        cls.ctx.eval(flags_runtime_js())

    def q(self, expr: str):
        return json.loads(self.ctx.eval(f"JSON.stringify({expr})"))

    def gate(self, game, options=None):
        return self.q(f"getFeatureGateStatus({json.dumps(game)}, {json.dumps(options or {})})")

    def kpi(self, inp_expr: str):
        return self.q(f"evaluateGameKpi({inp_expr})")

    # ---- ugc_enabled_games 기본값 · 파싱 -------------------------------------------------
    def test_default_is_all_disabled_when_env_unset(self):
        self.assertEqual(self.q("parseUgcEnabledGames(undefined)"), [])
        self.assertEqual(self.q("parseUgcEnabledGames(null)"), [])
        self.assertEqual(self.q("parseUgcEnabledGames('')"), [])
        self.assertEqual(self.q("readUgcEnabledGames({})"), {"games": [], "source": "none"})
        self.assertEqual(self.q("resolveUgcEnabledGames({})"), {"games": [], "source": "none"})
        # no options 전혀 없는 기본 호출도 닫힘
        status = self.q('getFeatureGateStatus("tft")')
        self.assertFalse(status["enabled"])
        self.assertFalse(status["flagListed"])
        self.assertEqual(status["flagSource"], "none")
        self.assertEqual(status["reason"], "flag_disabled")
        self.assertEqual(status["kpiDecision"], "PENDING_DATA")
        self.assertIs(self.q('isUgcEnabledForGame("tft")'), False)

    def test_parse_trims_lowercases_dedupes_sorts_and_drops_invalid(self):
        self.assertEqual(self.q("parseUgcEnabledGames(' TFT, lol ,tft,,bad/slug, -x, silver-palace ')"),
                         ["lol", "silver-palace", "tft"])
        self.assertEqual(self.q("parseUgcEnabledGames(' , , ')"), [])
        self.assertEqual(self.q("parseUgcEnabledGames(['TFT', 'lol', 'lol'])"), ["lol", "tft"])
        self.assertEqual(self.q("normalizeGameSlug('  Silver-Palace ')"), "silver-palace")
        for bad in ("", "   ", "tft/extra", "tft_extra", "tft!", None, 7):
            self.assertEqual(self.ctx.eval(f"normalizeGameSlug({json.dumps(bad)})"), "", repr(bad))

    def test_real_game_slugs_normalize_unchanged(self):
        apps = json.loads(read(APPS_JSON))["apps"]
        reg = json.loads(read(REGISTRY_JSON))
        slugs = {s for s in apps if s not in NON_GAME_APP_SLUGS}
        slugs |= {g["slug"] for g in reg.get("games", []) if isinstance(g, dict) and g.get("slug")}
        self.assertGreaterEqual(len(slugs), 10)
        self.assertIn("tft", slugs)
        self.assertIn("silver-palace", slugs)
        for slug in sorted(slugs):
            self.assertEqual(self.ctx.eval(f"normalizeGameSlug({json.dumps(slug)})"), slug, slug)

    def test_empty_env_string_is_a_kill_switch_even_with_db_or_kpi(self):
        kpi = {"tft": {"firstSearchBrowsers": 999, "researchRate14dPct": 99.0}}
        res = self.q("resolveUgcEnabledGames({env:{ugc_enabled_games:''}, dbEnabledGames:['tft']})")
        self.assertEqual(res, {"games": [], "source": "env"})
        status = self.gate("tft", {"env": {"ugc_enabled_games": ""}, "kpiByGame": kpi})
        self.assertFalse(status["enabled"])
        self.assertEqual(status["reason"], "flag_disabled")

    def test_resolve_precedence_explicit_then_env_then_db_then_none(self):
        self.assertEqual(
            self.q("resolveUgcEnabledGames({enabledGames:['lol'], env:{ugc_enabled_games:'tft'}, dbEnabledGames:['wuwa']})"),
            {"games": ["lol"], "source": "explicit"},
        )
        self.assertEqual(
            self.q("resolveUgcEnabledGames({env:{ugc_enabled_games:'tft'}, dbEnabledGames:['wuwa']})"),
            {"games": ["tft"], "source": "env"},
        )
        self.assertEqual(
            self.q("resolveUgcEnabledGames({env:{}, dbEnabledGames:['wuwa']})"),
            {"games": ["wuwa"], "source": "db"},
        )
        self.assertEqual(self.q("resolveUgcEnabledGames({env:{}, dbEnabledGames:[]})"),
                         {"games": [], "source": "db"})
        # 대문자 별칭도 읽는다
        self.assertEqual(self.q("readUgcEnabledGames({UGC_ENABLED_GAMES:'lol,tft'})"),
                         {"games": ["lol", "tft"], "source": "env"})
        self.assertEqual(self.q("readUgcEnabledGames({ugc_enabled_games:'tft', UGC_ENABLED_GAMES:'lol'})"),
                         {"games": ["tft"], "source": "env"})

    # ---- KPI 경계값 -----------------------------------------------------------------------
    def test_kpi_threshold_boundaries_match_143a(self):
        cases = [
            # (expr, decision, browsers_pass, rate_pass)
            ("{firstSearchBrowsers:199, researchRate14dPct:15.0}", "FAIL", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:15.0}", "PASS", True, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:14.9}", "FAIL", True, False),
            ("{firstSearchBrowsers:200, researchRate14dPct:15.0}", "PASS", True, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:15}", "PASS", True, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:14.999}", "FAIL", True, False),
            ("{firstSearchBrowsers:201, researchRate14dPct:15.01}", "PASS", True, True),
            ("{firstSearchBrowsers:0, researchRate14dPct:100}", "FAIL", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:100}", "PASS", True, True),
            ("{firstSearchBrowsers:-1, researchRate14dPct:15.0}", "FAIL", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:0}", "FAIL", True, False),
            # 측정 없음 · 비수치 · NaN/Inf · 비율 0~100 밖 → PENDING_DATA
            ("{}", "PENDING_DATA", False, False),
            ("null", "PENDING_DATA", False, False),
            ("{firstSearchBrowsers:null, researchRate14dPct:15.0}", "PENDING_DATA", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:null}", "PENDING_DATA", True, False),
            ("{firstSearchBrowsers:'200', researchRate14dPct:15.0}", "PENDING_DATA", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:'15.0'}", "PENDING_DATA", True, False),
            ("{firstSearchBrowsers:true, researchRate14dPct:15.0}", "PENDING_DATA", False, True),
            ("{firstSearchBrowsers:NaN, researchRate14dPct:15.0}", "PENDING_DATA", False, True),
            ("{firstSearchBrowsers:200, researchRate14dPct:Infinity}", "PENDING_DATA", True, False),
            ("{firstSearchBrowsers:200, researchRate14dPct:100.1}", "PENDING_DATA", True, False),
            ("{firstSearchBrowsers:200, researchRate14dPct:-0.1}", "PENDING_DATA", True, False),
        ]
        for expr, decision, bpass, rpass in cases:
            with self.subTest(expr=expr):
                got = self.kpi(expr)
                self.assertEqual(got["decision"], decision)
                self.assertEqual(got["firstSearchBrowsersPass"], bpass)
                self.assertEqual(got["researchRatePass"], rpass)

    def test_kpi_accepts_snake_case_and_evaluator_report_shape(self):
        snake = self.kpi("{first_search_browsers:210, research_rate_14d_pct:15.0}")
        self.assertEqual(snake["decision"], "PASS")
        self.assertEqual(snake["firstSearchBrowsers"], 210)
        report = self.q("""({
          slug: "tft",
          decision: "PASS",
          ugc_open_eligible: true,
          kpis: {
            first_search_browsers: { value: 210, decision: "PASS" },
            research_rate_14d_pct: { value: 15.0, decision: "PASS" }
          }
        })""")
        self.assertEqual(report["kpis"]["first_search_browsers"]["value"], 210)
        got = self.q("""evaluateGameKpi({
          slug: "tft", decision: "PASS", ugc_open_eligible: true,
          kpis: {
            first_search_browsers: { value: 199, decision: "PASS" },
            research_rate_14d_pct: { value: 15.0, decision: "PASS" }
          }
        })""")
        # 리포트 decision 이 PASS 여도 수치 199 는 FAIL 이다(수치 재계산).
        self.assertEqual(got["decision"], "FAIL")

    def test_evaluator_more_conservative_decision_wins(self):
        self.assertEqual(self.kpi("""{
          decision: "FAIL",
          firstSearchBrowsers: 300, researchRate14dPct: 30.0
        }""")["decision"], "FAIL")
        self.assertEqual(self.kpi("""{
          kpi_decision: "PENDING_DATA",
          firstSearchBrowsers: 300, researchRate14dPct: 30.0
        }""")["decision"], "PENDING_DATA")
        self.assertEqual(self.kpi("""{
          decision: "PASS", ugc_open_eligible: false,
          firstSearchBrowsers: 300, researchRate14dPct: 30.0
        }""")["decision"], "PENDING_DATA")
        self.assertEqual(self.kpi("""{
          decision: "PASS", ugc_open_eligible: true,
          firstSearchBrowsers: 300, researchRate14dPct: 30.0
        }""")["decision"], "PASS")

    def test_kpi_by_game_from_report_and_kpi_report_option(self):
        report = {
            "schema": "nexa-kpi-gate-report",
            "games": {
                "tft": {
                    "slug": "tft", "decision": "PASS", "ugc_open_eligible": True,
                    "kpis": {
                        "first_search_browsers": {"value": 220, "decision": "PASS"},
                        "research_rate_14d_pct": {"value": 16.5, "decision": "PASS"},
                    },
                },
                "lol": {
                    "slug": "lol", "decision": "FAIL", "ugc_open_eligible": False,
                    "kpis": {
                        "first_search_browsers": {"value": 150, "decision": "FAIL"},
                        "research_rate_14d_pct": {"value": 20.0, "decision": "PASS"},
                    },
                },
            },
        }
        flat = self.q(f"kpiByGameFromReport({json.dumps(report)})")
        self.assertEqual(sorted(flat.keys()), ["lol", "tft"])
        self.assertEqual(flat["tft"]["kpis"]["first_search_browsers"]["value"], 220)
        self.assertEqual(self.q("kpiByGameFromReport(null)"), {})
        # kpiReport 옵션으로도 같은 결과
        options = {"env": {"ugc_enabled_games": "tft,lol"}, "kpiReport": report}
        self.assertTrue(self.gate("tft", options)["enabled"])
        lol = self.gate("lol", options)
        self.assertFalse(lol["enabled"])
        self.assertEqual(lol["reason"], "kpi_fail")

    # ---- 게이트 판정: 기본 비활성 · 두 조건 AND · 독립성 ---------------------------------
    def test_only_listed_and_kpi_pass_game_is_enabled(self):
        kpi_by_game = {
            "tft": {"firstSearchBrowsers": 200, "researchRate14dPct": 15.0},
            "lol": {"firstSearchBrowsers": 199, "researchRate14dPct": 50.0},
            "silver-palace": {"firstSearchBrowsers": 500, "researchRate14dPct": 14.9},
        }
        # ① 목록에 없고 KPI 만 PASS → 닫힘
        s = self.gate("tft", {"env": {}, "kpiByGame": kpi_by_game})
        self.assertFalse(s["enabled"])
        self.assertEqual(s["reason"], "flag_disabled")
        self.assertEqual(s["kpiDecision"], "PASS")
        # ② 목록에 있지만 KPI 미제공 → PENDING_DATA 로 닫힘
        s = self.gate("tft", {"env": {"ugc_enabled_games": "tft"}})
        self.assertFalse(s["enabled"])
        self.assertEqual(s["reason"], "kpi_pending")
        self.assertEqual(s["kpiDecision"], "PENDING_DATA")
        # ③ 목록 + PASS → 열림
        s = self.gate("tft", {"env": {"ugc_enabled_games": "tft,lol,silver-palace"}, "kpiByGame": kpi_by_game})
        self.assertTrue(s["enabled"])
        self.assertEqual(s["reason"], "enabled")
        self.assertEqual(s["flagSource"], "env")
        self.assertEqual(s["kpi"]["firstSearchBrowsers"], 200)
        self.assertEqual(s["kpi"]["researchRate14dPct"], 15.0)
        # ④ 같은 목록이라도 FAIL 게임은 닫힘(게임 독립)
        lol = self.gate("lol", {"env": {"ugc_enabled_games": "tft,lol,silver-palace"}, "kpiByGame": kpi_by_game})
        sp = self.gate("silver-palace", {"env": {"ugc_enabled_games": "tft,lol,silver-palace"}, "kpiByGame": kpi_by_game})
        self.assertFalse(lol["enabled"])
        self.assertEqual(lol["reason"], "kpi_fail")
        self.assertFalse(sp["enabled"])
        self.assertEqual(sp["reason"], "kpi_fail")
        # ⑤ 한 게임만 열린 목록
        enabled = self.q(f"""getEnabledGames({{env:{{ugc_enabled_games:'tft,lol,silver-palace'}}, kpiByGame:{json.dumps(kpi_by_game)}}})""")
        self.assertEqual(enabled, ["tft"])
        # ⑥ 명시 enabledGames 가 env 보다 우선
        s = self.gate("lol", {"enabledGames": ["lol"], "env": {"ugc_enabled_games": "tft"}, "kpiByGame": kpi_by_game})
        self.assertFalse(s["enabled"])
        self.assertEqual(s["flagSource"], "explicit")
        self.assertEqual(s["reason"], "kpi_fail")
        # ⑦ DB 목록 기반
        s = self.gate("tft", {"env": {}, "dbEnabledGames": ["tft"], "kpiByGame": kpi_by_game})
        self.assertTrue(s["enabled"])
        self.assertEqual(s["flagSource"], "db")
        # ⑧ 게임 slug 정규화 후 판정
        s = self.gate(" TFT ", {"env": {"ugc_enabled_games": "tft"}, "kpiByGame": kpi_by_game})
        self.assertTrue(s["enabled"])
        self.assertEqual(s["game"], "tft")

    def test_invalid_and_unknown_inputs_fail_closed(self):
        kpi = {"tft": {"firstSearchBrowsers": 500, "researchRate14dPct": 50.0}}
        for bad in ("", "   ", "tft/extra", "tft_extra", None):
            s = self.gate(bad, {"env": {"ugc_enabled_games": "tft"}, "kpiByGame": kpi})
            self.assertFalse(s["enabled"], repr(bad))
            self.assertEqual(s["reason"], "invalid_game", repr(bad))
            self.assertEqual(s["game"], "")
        s = self.gate("tft", {"feature": "paywall", "env": {"ugc_enabled_games": "tft"}, "kpiByGame": kpi})
        self.assertFalse(s["enabled"])
        self.assertEqual(s["reason"], "unknown_feature")
        self.assertEqual(s["feature"], "paywall")

    def test_overlay_is_limited_to_three_supported_games(self):
        games = ["tft", "lol", "silver-palace", "ananta", "wuwa"]
        kpi = {g: {"firstSearchBrowsers": 500, "researchRate14dPct": 50.0} for g in games}
        env = {"ugc_enabled_games": ",".join(games)}
        for g in ("tft", "lol", "silver-palace"):
            s = self.gate(g, {"feature": "overlay", "env": env, "kpiByGame": kpi})
            self.assertTrue(s["enabled"], g)
            self.assertEqual(s["feature"], "overlay")
        for g in ("ananta", "wuwa"):
            s = self.gate(g, {"feature": "overlay", "env": env, "kpiByGame": kpi})
            self.assertFalse(s["enabled"], g)
            self.assertEqual(s["reason"], "feature_unsupported", g)
            # 같은 게임이라도 tips/lfg/profile 은 열린다(기능별 독립).
            for feature in ("tips", "lfg", "profile"):
                sk = self.gate(g, {"feature": feature, "env": env, "kpiByGame": kpi})
                self.assertTrue(sk["enabled"], f"{g}/{feature}")
        enabled_overlay = self.q(
            f"getEnabledGames({{feature:'overlay', env:{json.dumps(env)}, kpiByGame:{json.dumps(kpi)}}})"
        )
        self.assertEqual(enabled_overlay, ["lol", "silver-palace", "tft"])
        # 기능 인자를 빼면 기본 "tips"
        self.assertEqual(self.gate("tft", {"env": env, "kpiByGame": kpi})["feature"], "tips")

    def test_reason_precedence(self):
        # 미지원(overlay+ananta) + 미등록 → feature_unsupported 가 먼저
        s = self.gate("ananta", {"feature": "overlay", "env": {}})
        self.assertEqual(s["reason"], "feature_unsupported")
        # 미등록 + KPI FAIL → flag_disabled 가 먼저
        s = self.gate("tft", {"env": {}, "kpiByGame": {"tft": {"firstSearchBrowsers": 1, "researchRate14dPct": 1}}})
        self.assertEqual(s["reason"], "flag_disabled")
        # 등록 + KPI FAIL → kpi_fail
        s = self.gate("tft", {"env": {"ugc_enabled_games": "tft"},
                              "kpiByGame": {"tft": {"firstSearchBrowsers": 199}}})
        self.assertEqual(s["reason"], "kpi_fail")
        # 등록 + KPI PENDING → kpi_pending
        s = self.gate("tft", {"env": {"ugc_enabled_games": "tft"}, "kpiByGame": {"tft": {}}})
        self.assertEqual(s["reason"], "kpi_pending")

    def test_is_ugc_enabled_equals_gate_enabled_over_matrix(self):
        kpi = {
            "tft": {"firstSearchBrowsers": 200, "researchRate14dPct": 15.0},
            "lol": {"firstSearchBrowsers": 199, "researchRate14dPct": 15.0},
            "wuwa": {"firstSearchBrowsers": 500, "researchRate14dPct": 50.0},
        }
        option_sets = [
            {"env": {}},
            {"env": {"ugc_enabled_games": ""}},
            {"env": {"ugc_enabled_games": "tft,lol,wuwa"}, "kpiByGame": kpi},
            {"env": {"ugc_enabled_games": "lol"}, "kpiByGame": kpi},
            {"env": {}, "dbEnabledGames": ["tft", "wuwa"], "kpiByGame": kpi},
            {"env": {"ugc_enabled_games": "tft,wuwa"}, "kpiByGame": kpi, "feature": "overlay"},
            {"env": {"ugc_enabled_games": "tft,wuwa"}, "kpiByGame": kpi, "feature": "lfg"},
            {"env": {"ugc_enabled_games": "tft"}, "kpiByGame": kpi, "feature": "bogus"},
        ]
        for opts in option_sets:
            for game in ("tft", "lol", "wuwa", "ananta", "bad/slug", ""):
                with self.subTest(opts=opts, game=game):
                    gate = self.gate(game, opts)
                    enabled = self.q(f"isUgcEnabledForGame({json.dumps(game)}, {json.dumps(opts)})")
                    self.assertIs(enabled, gate["enabled"])

    def test_get_enabled_games_default_empty_and_missing_feature_is_empty(self):
        self.assertEqual(self.q("getEnabledGames({})"), [])
        self.assertEqual(self.q("getEnabledGames({feature:'bogus', env:{ugc_enabled_games:'tft'}})"), [])

    # ---- assert / 차단 오류 ----------------------------------------------------------------
    def test_assert_returns_gate_when_enabled(self):
        opts = {"env": {"ugc_enabled_games": "tft"},
                "kpiByGame": {"tft": {"firstSearchBrowsers": 200, "researchRate14dPct": 15.0}}}
        got = self.q(f"assertUgcFeatureEnabled('tft', {json.dumps(opts)})")
        self.assertTrue(got["enabled"])
        self.assertEqual(got["reason"], "enabled")

    def test_assert_throws_404_error_without_kpi_numbers(self):
        opts = {"feature": "overlay", "env": {"ugc_enabled_games": "tft,lol"},
                "kpiByGame": {"tft": {"firstSearchBrowsers": 199, "researchRate14dPct": 15.0}}}
        result = self.q(f"""(function() {{
          try {{ assertUgcFeatureEnabled('tft', {json.dumps(opts)}); return {{ threw: false }}; }}
          catch (error) {{
            return {{
              threw: true,
              isError: error instanceof Error,
              isUgcError: error instanceof UgcFeatureDisabledError,
              name: error.name, code: error.code, status: error.status,
              game: error.game, feature: error.feature, reason: error.reason,
              gateEnabled: error.gate.enabled,
              message: error.message,
              body: ugcDisabledResponseBody(error.gate)
            }};
          }}
        }})()""")
        self.assertTrue(result["threw"])
        self.assertTrue(result["isError"])
        self.assertTrue(result["isUgcError"])
        self.assertEqual(result["name"], "UgcFeatureDisabledError")
        self.assertEqual(result["code"], "ugc_feature_disabled")
        self.assertEqual(result["status"], 404)
        self.assertEqual(result["game"], "tft")
        self.assertEqual(result["feature"], "overlay")
        self.assertEqual(result["reason"], "kpi_fail")
        self.assertFalse(result["gateEnabled"])
        self.assertIn("ugc_feature_disabled", result["message"])
        self.assertEqual(result["body"], {
            "ok": False, "error": "ugc_feature_disabled", "code": "ugc_feature_disabled",
            "feature": "overlay", "game": "tft", "reason": "kpi_fail",
        })
        # 응답 본문에는 KPI 수치(199 등)가 없다
        self.assertNotIn("199", json.dumps(result["body"]))
        self.assertNotIn("15", json.dumps(result["body"]).replace("ugc_feature_disabled", ""))

    def test_assert_default_blocked_when_no_flags(self):
        result = self.q("""(function() {
          try { assertUgcFeatureEnabled('tft'); return { threw: false }; }
          catch (error) { return { threw: true, reason: error.reason, status: error.status, code: error.code }; }
        })()""")
        self.assertEqual(result, {"threw": True, "reason": "flag_disabled", "status": 404,
                                  "code": "ugc_feature_disabled"})

    def test_admin_tip_feature_sql_contract_alignment_strings(self):
        # 143-A 스키마(별도 PR)가 있으면 그 CHECK 와 우리 기본 닫힘 계약이 같은 방향인지 확인한다.
        sql = ROOT / "supabase" / "migrations" / "143a_ugc_tips.sql"
        if not sql.exists():
            self.skipTest("143-A 브랜치 파일 없음(병렬 PR) — 문자열 계약만 따름")
        text = read(sql)
        self.assertIn("feature_enabled", text)
        self.assertIn("kpi_decision = 'PASS'", text)


# --------------------------------------------------------------------------- #
# 3) 런북 — 필수 섹션 · 부록 A · 비밀값 0건
# --------------------------------------------------------------------------- #
class RunbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(RUNBOOK_MD)

    def test_required_sections_and_terms_exist(self):
        required = [
            "Google Sheets",
            "docs/templates/150a-missions-sheet-10col.tsv",
            "10열",
            "`aliases`",
            "`next_action`",
            "`location_or_requirement`",
            "`steps`",
            "`game_version`",
            "`verified_at`",
            "`source_url`",
            "001_init_production.sql",
            "RLS",
            "has_table_privilege",
            "pg_policies",
            "has_sequence_privilege",
            "role_table_grants",
            "set role anon",
            "Supabase",
            "Vercel",
            "Production",
            "Preview",
            "Development",
            "Cloudflare",
            "DNS",
            "185.199.108.153",
            "goldmir-95.github.io",
            "cname.vercel-dns.com",
            "즉시 롤백",
            "Instant Rollback",
            "vercel rollback",
            "사용자 몫 체크리스트",
            "AI·개발 몫",
            "ugc_enabled_games",
            "getFeatureGateStatus",
            "isUgcEnabledForGame",
            "assertUgcFeatureEnabled",
            "UgcFeatureDisabledError",
            "PENDING_DATA",
            "14일 KST",
            "15.0",
            "200",
            "category",
            "K1:M1",
            "K:M",
            "npm ci",
            "next build",
            "nextjs-app",
        ]
        for term in required:
            self.assertIn(term, self.doc, f"런북 필수 항목 누락: {term!r}")

    def test_extension_columns_start_at_k_contract(self):
        # 156-A → 158-A: 시트 어댑터 기본 범위 missions!A1:M · parseSheet 빈 헤더 구조 오류 방지 → 확장 3열은 K1:M1.
        for stale in ("M1:O1", "M:O", "M2:O53", "A1:O53"):
            self.assertNotIn(stale, self.doc, f"낡은 열 표기 잔재: {stale}")
        for term in ("K1:M1", "K:M", "K1", "missions!A1:M", "parseSheet"):
            self.assertIn(term, self.doc, f"열 계약 항목 누락: {term}")

    def test_key_sections_have_headings_in_order(self):
        headings = [
            "## 2. Google Sheets `missions` 10열 복붙 템플릿",
            "## 3. Supabase `001_init_production.sql` 적용 · RLS 검증 SQL 체크리스트",
            "## 4. Vercel 환경변수 · 독립 도메인 · Cloudflare DNS · 즉시 롤백",
            "## 5. 1차 KPI · Feature Flag(`ugc_enabled_games`) 격리 계약",
            "## 6. 사용자 몫 체크리스트",
        ]
        positions = [self.doc.find(h) for h in headings]
        for h, pos in zip(headings, positions):
            self.assertNotEqual(pos, -1, f"섹션 누락: {h}")
        self.assertEqual(positions, sorted(positions), "섹션 순서가 어긋났습니다")

    def test_rls_checklist_sql_blocks_cover_contract(self):
        for snippet in (
            "c.relrowsecurity as rls_enabled",
            "from pg_policies",
            "has_table_privilege(r.role, format('public.%I', t.tablename), 'select') as can_select",
            "has_table_privilege('service_role'",
            "has_sequence_privilege",
            "information_schema.role_table_grants",
            "set role anon;",
            "set role authenticated;",
            "insert into public.search_events (session_id, query_norm, results, lang, is_test)",
            "where feature_enabled = true",
        ):
            self.assertIn(snippet, self.doc, f"RLS 검증 SQL 누락: {snippet}")
        # 체크박스가 §3.3 에 실제로 여러 개 있다
        section = self.doc[self.doc.index("### 3.3 RLS 검증 SQL 체크리스트"): self.doc.index("### 3.4 Supabase 롤백")]
        self.assertGreaterEqual(section.count("- [ ]"), 10)

    def test_rollback_triggers_and_steps(self):
        start = self.doc.index("### 4.4 즉시 롤백 절차")
        section = self.doc[start: self.doc.index("## 5. 1차 KPI")]
        for snippet in (
            "ugc_enabled_games",
            "Redeploy",
            "Instant Rollback",
            "vercel rollback",
            "185.199.108.153",
            "goldmir-95.github.io",
            "버전 기록",
            "service_role",
            "롤백 후 검증 체크리스트",
        ):
            self.assertIn(snippet, section, f"롤백 절차 누락: {snippet}")

    def test_user_only_checklist_is_separated(self):
        start = self.doc.index("### 6-A. 사용자(계정 소유자) 몫")
        end = self.doc.index("### 6-B. AI·개발 몫")
        user = self.doc[start:end]
        for snippet in ("Google Cloud", "Google Sheets", "Supabase", "Vercel", "Cloudflare", "PR 병합·운영 배포 승인", "기능 오픈 승인"):
            self.assertIn(snippet, user)
        self.assertGreaterEqual(user.count("- [ ]"), 7)

    def test_env_matrix_lists_all_three_environments_and_flag(self):
        start = self.doc.index("### 4.2 환경변수")
        end = self.doc.index("### 4.3 Cloudflare DNS")
        matrix = self.doc[start:end]
        header = matrix.splitlines()[0:8]
        table = "\n".join(matrix.splitlines()[:12])
        self.assertIn("Production", table)
        self.assertIn("Preview", table)
        self.assertIn("Development", table)
        self.assertIn("ugc_enabled_games", matrix)
        self.assertIn("SUPABASE_SERVICE_ROLE_KEY", matrix)
        self.assertIn("NEXT_PUBLIC_", matrix)
        self.assertIn("빈 값", matrix)
        self.assertNotIn("NEXT_PUBLIC_ugc_enabled_games", self.doc)

    def test_appendix_extension_columns_combine_with_template_to_exact_original(self):
        m = re.search(r"```tsv\n(category\ttip\tlikes\n.*?)\n```", self.doc, re.S)
        self.assertIsNotNone(m, "부록 A 확장 3열 TSV 블록이 없습니다")
        ext = parse_tsv(m.group(1))
        self.assertEqual(ext[0], ["category", "tip", "likes"])
        self.assertEqual(len(ext), 53)
        self.assertTrue(all(len(r) == 3 for r in ext))
        ten = template_records()
        combined = []
        for a, b in zip(ten[1:], ext[1:]):
            cells = {**dict(zip(ten[0], a)), **dict(zip(ext[0], b))}
            combined.append(vms.from_sheet_row(cells))
        self.assertEqual(combined, original_rows(),
                         "10열 템플릿 + 부록 A 확장 3열이 실제 missions.json 13필드와 같아야 합니다")
        self.assertEqual(vms.validate_rows(combined), [])

    def test_runbook_has_zero_secret_patterns(self):
        patterns = {
            "jwt": r"eyJ[A-Za-z0-9_-]{8,}",
            "pem_private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            "stripe_like": r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}",
            "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
            "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
            "long_hex": r"\b[0-9a-f]{32,}\b",
            "password_assignment": r"(?i)\bpassword\s*=\s*\S+",
            "bearer_literal": r"(?i)bearer\s+[A-Za-z0-9._-]{10,}",
            "email_literal": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
            "supabase_url_literal": r"(?i)postgres(?:ql)?://[^\s<]",
            "service_role_value": r"(?i)SUPABASE_SERVICE_ROLE_KEY\s*=\s*\S+",
            "google_key_value": r"(?i)GOOGLE_PRIVATE_KEY\s*=\s*\S+",
        }
        for label, pattern in patterns.items():
            self.assertIsNone(re.search(pattern, self.doc), f"런북에 비밀값 패턴 발견: {label}")

    def test_template_and_flags_have_zero_secret_patterns(self):
        patterns = {
            "jwt": r"eyJ[A-Za-z0-9_-]{8,}",
            "pem_private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            "stripe_like": r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}",
            "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
            "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
            "long_hex": r"\b[0-9a-f]{32,}\b",
            "email_literal": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        }
        for path in (TEMPLATE_TSV, FLAGS_TS):
            text = read(path)
            for label, pattern in patterns.items():
                self.assertIsNone(re.search(pattern, text), f"{path.name}: 비밀값 패턴 {label}")

    def test_runbook_documents_unverified_items_honestly(self):
        self.assertIn("미검증", self.doc)
        for snippet in ("실제 외부 연결을 하지 않았다", "실측 KPI 수치", "❌ 없음", "Draft PR · 병합·운영 배포 없음"):
            self.assertIn(snippet, self.doc)


# --------------------------------------------------------------------------- #
# 4) 범위 · 격리
# --------------------------------------------------------------------------- #
class ScopeTests(unittest.TestCase):
    def test_no_new_sql_files_on_source_tree(self):
        sql_files = sorted(p.name for p in (ROOT / "supabase").glob("*.sql"))
        self.assertEqual(sql_files, ["analytics.sql", "analytics_reports_5.sql", "schema.sql"],
                         "이 PR 은 새 *.sql 을 만들지 않는다(113-A 스냅샷 가드 유지)")

    def test_deliverables_live_outside_dist(self):
        for path in (TEMPLATE_TSV, RUNBOOK_MD, FLAGS_TS):
            rel = path.relative_to(ROOT).as_posix()
            self.assertFalse(rel.startswith("dist/"), rel)

    def test_template_matches_validator_single_source_columns(self):
        header = template_records()[0]
        self.assertEqual(header, list(vms.SHEET_COLUMNS))
        # 확장 3열은 10열 밖 — 부록 A 가 담당한다
        self.assertTrue(set(vms.EXTRA_COLUMNS).isdisjoint(set(header)))

    def test_feature_sources_map_to_required_prs(self):
        src = read(FLAGS_TS)
        self.assertIn("pr: 262", src)
        self.assertIn("pr: 265", src)
        self.assertIn("pr: 264", src)
        self.assertIn("143-A", src)
        self.assertIn("144-A", src)
        self.assertIn("146-A", src)


if __name__ == "__main__":
    unittest.main()
