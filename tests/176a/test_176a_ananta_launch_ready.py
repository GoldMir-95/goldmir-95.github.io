"""176-A — `scripts/validate_ananta_launch_ready.py` 검증 테스트.

    python3 -m pytest tests/176a/test_176a_ananta_launch_ready.py -q

검증 층
  1) CLI 실측 — `--json` 구조·항목·종료 코드(기본 0 / --strict 는 PENDING 존재 시 1)
  2) ananta_missions 10열 계약 — schema ↔ Python 검증기 ↔ TS 열 계약 대조 (실제 저장소 파일)
  3) hub.ananta.* 3언어 i18n — 통과 + 변조(언어 누락) 시 FAIL 검출
  4) /ananta/ SEO·크롬 계약 — 미충족 11건을 PENDING 으로 정직하게 구분(FAIL 아님)
  5) 사이트맵 전환 — 현재(예약→미편입→미포함) · 계약충족→편입→/ananta/ 포함 · 도구 draft→published
  6) 결정론 — 같은 입력이면 JSON 두 실행 바이트 동일
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import validate_ananta_launch_ready as val  # noqa: E402


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "validate_ananta_launch_ready.py"), *args],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )


@pytest.fixture(scope="module")
def report() -> dict:
    proc = run_cli("--json")
    assert proc.returncode == 0, proc.stderr[-2000:]
    return json.loads(proc.stdout)


def by_id(rep: dict) -> dict:
    return {c["id"]: c for c in rep["checks"]}


def test_cli_json_shape_and_exit_codes(report):
    assert report["schema"] == "nexa.ananta-launch-ready.v1"
    assert report["task"] == "176-A"
    assert report["overall"] in ("PENDING", "READY")
    s = report["summary"]
    assert s["fail"] == 0
    assert s["total"] == len(report["checks"]) == s["pass"] + s["pending"] + s["unverified"] + s["fail"]
    assert s["pass"] >= 6

    strict = run_cli("--strict")
    if s["pending"] or s["unverified"]:
        assert strict.returncode == 1
    else:
        assert strict.returncode == 0

    text = run_cli()
    assert text.returncode == 0
    assert "ANANTA launch-ready" in text.stdout


def test_missions_contract_checks_pass(report):
    c = by_id(report)
    assert c["ananta_missions.schema_contract"]["status"] == "PASS"
    assert c["ananta_missions.sample_contract"]["status"] == "PASS"
    detail = "\n".join(c["ananta_missions.schema_contract"]["details"])
    assert "공통 10열" in detail
    assert "ANANTA 확장 8열" in detail
    assert "TS 열 계약 2파일" in detail
    # 실제 시트 시드/응답 파일은 source 에 없다 → 정직하게 PENDING (합성 샘플만)
    assert c["ananta_missions.real_seed"]["status"] in ("PENDING", "PASS")
    if c["ananta_missions.real_seed"]["status"] == "PENDING":
        joined = "\n".join(c["ananta_missions.real_seed"]["details"])
        assert "합성 샘플" in joined
        assert "wired_into_build=false" in joined
        assert "NEXA_ANANTA_SHEET_ID" in joined


def test_i18n_hub_ananta_3lang_pass(report):
    c = by_id(report)["i18n.hub_ananta_3lang"]
    assert c["status"] == "PASS"
    joined = "\n".join(c["details"])
    assert "hub.ananta.*" in joined
    assert "ko/en/zh-Hant" in joined


def test_i18n_tamper_missing_language_is_detected():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data" / "games" / "ananta").mkdir(parents=True)
        i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))
        del i18n["strings"]["hub.ananta.card"]["zh-Hant"]
        del i18n["strings"]["hub.tool.ananta-calc.title"]["en"]
        (root / "data" / "i18n.json").write_text(json.dumps(i18n, ensure_ascii=False), encoding="utf-8")
        shutil.copy(ROOT / "data" / "games" / "ananta" / "i18n.json",
                    root / "data" / "games" / "ananta" / "i18n.json")
        res = val.check_i18n(root)
        assert len(res) == 1 and res[0]["status"] == "FAIL"
        joined = "\n".join(res[0]["details"])
        assert "hub.ananta.card.zh-Hant" in joined
        assert "hub.tool.ananta-calc.title" in joined and "3언어 누락" in joined


def test_i18n_tamper_game_i18n_missing_language_is_detected():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data" / "games" / "ananta").mkdir(parents=True)
        shutil.copy(ROOT / "data" / "i18n.json", root / "data" / "i18n.json")
        gi = json.loads((ROOT / "data" / "games" / "ananta" / "i18n.json").read_text(encoding="utf-8"))
        first_key = next(iter(gi["strings"]))
        gi["strings"][first_key]["ko"] = "   "
        (root / "data" / "games" / "ananta" / "i18n.json").write_text(
            json.dumps(gi, ensure_ascii=False), encoding="utf-8")
        res = val.check_i18n(root)[0]
        assert res["status"] == "FAIL"
        assert any(first_key + ".ko" in d for d in res["details"])


def test_missions_schema_tamper_detected():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "data" / "schemas").mkdir(parents=True)
        (root / "packages" / "nexa-next-migration" / "src" / "sheets").mkdir(parents=True)
        (root / "nextjs-app" / "src" / "lib").mkdir(parents=True)
        schema = json.loads((ROOT / "data" / "schemas" / "ananta-missions.schema.json").read_text(encoding="utf-8"))
        # 10열 순서를 바꿔치기
        schema["x-nexa-columns"]["base_10"][0], schema["x-nexa-columns"]["base_10"][1] = (
            schema["x-nexa-columns"]["base_10"][1], schema["x-nexa-columns"]["base_10"][0])
        schema["x-nexa-columns"]["sheet_order"][0], schema["x-nexa-columns"]["sheet_order"][1] = (
            schema["x-nexa-columns"]["sheet_order"][1], schema["x-nexa-columns"]["sheet_order"][0])
        (root / "data" / "schemas" / "ananta-missions.schema.json").write_text(
            json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        res = val.check_missions_contract(root)
        contract = next(c for c in res if c["id"] == "ananta_missions.schema_contract")
        assert contract["status"] == "FAIL"
        assert any("base_10" in d for d in contract["details"])
        assert any("sheet_order" in d for d in contract["details"])
        assert any("TS 열 계약" in d for d in contract["details"])


def test_ananta_hub_contract_is_pending_not_fail(report):
    c = by_id(report)
    hub = c["ananta_hub.seo_chrome_contract"]
    assert hub["status"] in ("PENDING", "PASS")
    if hub["status"] == "PENDING":
        joined = "\n".join(hub["details"])
        assert "미충족 계약" in joined
        assert "147-A 예약 허브" in joined
        assert "PR #295" in joined or "PR #299" in joined
        # 147-A 계약 표지 항목이 최소 하나 이상 미충족으로 나열돼야 한다
        assert "source HTML:" in joined or "#tab-" in joined
    basics = c["ananta_hub.html_basics"]
    assert basics["status"] in ("PENDING", "PASS")
    data_c = c["ananta_hub.data_contract"]
    assert data_c["status"] in ("PENDING", "PASS")
    if data_c["status"] == "PENDING":
        assert any("#tab- 앵커" in d for d in data_c["details"])


def test_pending_merges_lists_unmerged_prs(report):
    items = report["pending_merges"]
    refs = {i["ref"] for i in items}
    c = by_id(report)
    if c["ananta_hub.seo_chrome_contract"]["status"] == "PENDING":
        assert "PR #295" in refs
    if any("#tab- 앵커" in d for d in c["ananta_hub.data_contract"]["details"]):
        assert "PR #299" in refs
    if not (ROOT / "scripts" / "audit_i18n_parity.py").is_file():
        assert "PR #305" in refs
    for item in items:
        assert item["status"] in ("PENDING", "UNVERIFIED")


def test_sitemap_current_and_transitions(report):
    c = by_id(report)
    assert c["sitemap.current_state"]["status"] == "PASS"
    assert c["sitemap.ananta_transition"]["status"] == "PASS"
    assert c["sitemap.tool_draft_to_published"]["status"] == "PASS"
    tr = "\n".join(c["sitemap.ananta_transition"]["details"])
    assert "https://goldmir-95.github.io/ananta/" in tr
    assert "hreflang ko/x-default" in tr
    if "ananta" not in __import__("build").EXTRA_APPS:
        assert "미포함(예약 상태 — 정상)" in "\n".join(c["sitemap.current_state"]["details"])
    td = "\n".join(c["sitemap.tool_draft_to_published"]["details"])
    assert "status=draft → sitemap 제외" in td
    assert "status=published → sitemap 포함" in td


def test_placeholder_problems():
    html = "{{ORIGIN}}{{BASE}}/ananta/ {{NAV}} {{BUILD_ID}} {{SITE_NAME}} {{BUILD_DATE}}"
    assert val._placeholder_problems(html) == []
    bad = html + " {{WEIRD_TOKEN}}"
    assert val._placeholder_problems(bad) == ["미지의 자리표시자: {{WEIRD_TOKEN}}"]


def test_report_is_deterministic(report):
    again = json.loads(run_cli("--json").stdout)
    assert again == report
