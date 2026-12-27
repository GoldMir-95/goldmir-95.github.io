"""176-A — `scripts/verify_gacha_calculators_math.py` 검증 테스트.

    python3 -m pytest tests/176a/test_176a_gacha_math.py -q

검증 층
  1) CLI 실측 — 6대 계산기 · PASS 28 · UNVERIFIED 2 · FAIL 0 / --strict exit 1
  2) 수학 헬퍼 — 50:50 확정 보장 해석식 · 소프트 피티 곡선 · 누적 확률
  3) 실제 JS 실행 항목(quickjs) — 설치돼 있으면 PASS, 없으면 UNVERIFIED 로 정직하게
  4) 저장소에 없는 값은 UNVERIFIED (실버 팰리스 소프트 피티 · 명조 회차별 곡선) — 날조 0
  5) 결정론 — JSON 두 실행 동일
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import verify_gacha_calculators_math as gm  # noqa: E402

EXPECTED_CALCULATORS = {
    "silver-palace-pity",
    "genshin-pity-calculator",
    "starrail-warp-calculator",
    "wuwa-convene-calculator",
    "maplestory-starforce-calculator",
    "maplestory-boss-crystal-calculator",
}
UNVERIFIED_EXPECTED = {
    ("silver-palace-pity", "silver_palace.soft_pity"),
    ("wuwa-convene-calculator", "wuwa_convene.soft_pity_curve"),
}


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "verify_gacha_calculators_math.py"), *args],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180,
    )


@pytest.fixture(scope="module")
def report() -> dict:
    proc = run_cli("--json")
    assert proc.returncode == 0, proc.stderr[-2000:]
    return json.loads(proc.stdout)


def checks_of(rep: dict) -> dict:
    return {c["id"]: c for calc in rep["calculators"] for c in calc["checks"]}


def test_cli_shape_six_calculators(report):
    assert report["schema"] == "nexa.gacha-calculators-math.v1"
    assert report["task"] == "176-A"
    assert report["overall"] in ("PASS", "PASS_WITH_UNVERIFIED")
    s = report["summary"]
    assert s["calculators"] == 6
    assert s["fail"] == 0
    assert {c["id"] for c in report["calculators"]} == EXPECTED_CALCULATORS
    assert s["total"] == s["pass"] + s["fail"] + s["unverified"]
    assert s["total"] == len(checks_of(report))


def test_unverified_is_honest_and_exact(report):
    got = {(u["calculator"], u["check"]) for u in report["unverified"]}
    assert got == UNVERIFIED_EXPECTED
    for u in report["unverified"]:
        joined = " ".join(u["details"])
        assert "추정 상수 만들지 않음" in joined or "UNVERIFIED" in joined
    # --strict 는 UNVERIFIED 가 있는 동안 exit 1
    strict = run_cli("--strict")
    assert strict.returncode == (1 if report["summary"]["unverified"] else 0)


def test_every_calculator_has_core_checks(report):
    by_id = checks_of(report)
    for cid in (
        "silver_palace.constants", "silver_palace.guide_math", "silver_palace.js_boundaries",
        "genshin_pity.constants", "genshin_pity.soft_pity_math", "genshin_pity.flat_base_math",
        "genshin_pity.rules_examples", "genshin_pity.js_boundaries",
        "starrail_warp.constants", "starrail_warp.soft_pity_math", "starrail_warp.flat_base_math",
        "starrail_warp.rules_examples", "starrail_warp.js_boundaries",
        "wuwa_convene.constants", "wuwa_convene.rules_examples", "wuwa_convene.js_boundaries",
        "starforce.tables", "starforce.option_invariants", "starforce.expected_value",
        "starforce.js_three_way",
        "boss_crystal.data", "boss_crystal.math", "boss_crystal.js_parity",
    ):
        assert cid in by_id, cid
        assert by_id[cid]["status"] == "PASS", (cid, by_id[cid])

    # 도구 페이지 선언 계약 4종
    for tid in ("genshin-pity-calculator", "starrail-warp-calculator",
                "wuwa-convene-calculator", "maplestory-starforce-calculator",
                "maplestory-boss-crystal-calculator"):
        c = by_id[f"{tid}.tool_page_contract"]
        assert c["status"] == "PASS"


def test_js_execution_checks_run_when_quickjs_available(report):
    by_id = checks_of(report)
    js_checks = ["silver_palace.js_boundaries", "genshin_pity.js_boundaries",
                 "starrail_warp.js_boundaries", "wuwa_convene.js_boundaries",
                 "starforce.js_three_way", "boss_crystal.js_parity"]
    if gm._qjs_module() is None:
        for cid in js_checks:
            assert by_id[cid]["status"] == "UNVERIFIED"
    else:
        for cid in js_checks:
            assert by_id[cid]["status"] == "PASS", (cid, by_id[cid])
        # 경계값 케이스가 실제로 돌았는지
        assert "types 3종 × 경계 10케이스 = 30" in " ".join(by_id["genshin_pity.js_boundaries"]["details"])
        assert "42케이스" in " ".join(by_id["wuwa_convene.js_boundaries"]["details"])
        assert "33개" in " ".join(by_id["silver_palace.js_boundaries"]["details"])


def test_starforce_three_way_counts(report):
    d = " ".join(checks_of(report)["starforce.js_three_way"]["details"])
    assert "3자 일치" in d
    assert "clamp 경계" in d
    assert "확률표 20행 × 옵션 7조합" in d
    # 허브 전용 free 옵션은 참고로만 남긴다(도구 페이지 미노출)
    assert "free 옵션" in d


def test_featured_guarantee_math_helper():
    s50 = gm._featured_guarantee_stats(50.0, 90)
    assert s50["expected_5stars_per_featured"] == 1.5
    assert s50["worst_5stars_per_featured"] == 2 and s50["worst_pulls"] == 180
    s75 = gm._featured_guarantee_stats(75.0, 80)
    assert s75["expected_5stars_per_featured"] == 1.25
    assert s75["worst_pulls"] == 160
    s100 = gm._featured_guarantee_stats(100.0, 80)
    assert s100["expected_5stars_per_featured"] == 1.0
    assert s100["worst_5stars_per_featured"] == 1 and s100["worst_pulls"] == 80


def test_soft_pity_curve_helper_matches_doc_examples():
    curve = gm._soft_pity_curve(0.6, 74, 6.0, 90)
    assert len(curve) == 90
    assert curve[-1] == 100.0
    assert all(curve[i] >= curve[i - 1] for i in range(1, len(curve)))
    assert round(gm._cum_prob(curve[:74]), 2) == 39.81
    assert round(gm._cum_prob(curve[:80]), 2) == 91.85
    assert round(gm._cum_prob(curve[:85]), 2) == 99.93
    assert round(gm._cum_prob(curve[:89]), 2) == 100.0
    wcurve = gm._soft_pity_curve(0.7, 63, 7.0, 80)
    assert round(gm._cum_prob(wcurve[:63]), 2) == 40.29
    assert round(gm._cum_prob(wcurve[:70]), 2) == 97.72
    assert wcurve[-1] == 100.0
    lccurve = gm._soft_pity_curve(0.8, 66, 7.0, 80)
    assert round(gm._cum_prob(lccurve[:66]), 2) == 45.3
    assert round(gm._cum_prob(lccurve[:70]), 2) == 83.34
    assert round(gm._cum_prob(lccurve[:75]), 2) == 99.78


def test_flat_base_model_helper():
    n = 80
    assert round((1 - (1 - 0.008) ** n) * 100, 2) == 47.41
    assert round((1 - (1 - 0.008) ** 160) * 100, 2) == 72.34
    assert round((1 - (1 - 0.006) ** 90) * 100, 2) == 41.82


def test_extract_js_function_braces_and_strings():
    src = '''
    function foo(a) {
      if (a) { return "{"; }
      // }
      var s = "}";
      return s;
    }
    function bar() { return 1; }
    '''
    fn = gm._extract_js_function(src, "foo")
    assert fn is not None
    assert fn.startswith("function foo(a)")
    assert fn.rstrip().endswith("}")
    assert "function bar" not in fn
    assert gm._extract_js_function(src, "missing") is None


def test_report_is_deterministic(report):
    again = json.loads(run_cli("--json").stdout)
    assert again == report
