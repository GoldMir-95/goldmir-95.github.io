"""166-A: 실서비스 주간 운영 헬스 다이제스트(scritps/ops_health_digest.py) 회귀 테스트.

    python3 -m pytest tests/166a/ -v

검증 범위
  1) 3대 주력 허브 데이터 신선도 — 14일 stale 경계(14일 OK · 15일 WARN) · 기준일 미래 FAIL
  2) 외부 링크 감사 결과 — 존재 시 요약 · 없으면 N/A
  3) 오버레이 3종 용량 — 50KB(51,200 B) 미만 OK · 한도 초과 FAIL
  4) i18n 패리티 결과 — 통과 · 누락 시 FAIL
  5) 단일 마크다운 요약 · --json · --out · --strict CLI

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ops_health_digest.py"
I18N_PATH = ROOT / "data" / "i18n.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_module("ops_health_digest_166a", SCRIPT)


# --------------------------------------------------------------------------- #
# 1) 신선도 — 14일 stale 경계
# --------------------------------------------------------------------------- #
def test_freshness_boundary_14_days(mod):
    # 기준 허브 기준일: TFT 2026-12-26 · LoL 2026-12-26 · 실버 팰리스 2026-12-15
    at_boundary = mod.check_freshness(date(2027, 1, 9))  # TFT/LoL 14일 경과 → 아직 OK
    by_slug = {r["slug"]: r for r in at_boundary["rows"]}
    assert by_slug["tft"]["age_days"] == 14 and by_slug["tft"]["status"] == "OK"
    assert by_slug["lol"]["age_days"] == 14 and by_slug["lol"]["status"] == "OK"
    assert by_slug["silver-palace"]["age_days"] == 25 and by_slug["silver-palace"]["status"] == "WARN"
    assert at_boundary["status"] == "WARN" and at_boundary["stale"] == ["silver-palace"]

    next_day = mod.check_freshness(date(2027, 1, 10))  # TFT/LoL 15일 → stale
    by_slug = {r["slug"]: r for r in next_day["rows"]}
    assert by_slug["tft"]["age_days"] == 15 and by_slug["tft"]["status"] == "WARN"
    assert set(next_day["stale"]) == {"tft", "lol", "silver-palace"}

    today = mod.check_freshness(date(2026, 12, 27))
    assert today["status"] == "OK" and today["stale"] == []
    assert [r["as_of"] for r in today["rows"]] == ["2026-12-26", "2026-12-26", "2026-12-15"]
    assert [r["age_days"] for r in today["rows"]] == [1, 1, 12]


def test_freshness_future_date_is_fail(mod):
    fut = mod.check_freshness(date(2026, 12, 1))
    assert fut["status"] == "FAIL"
    assert all(r["status"] == "FAIL" and "미래" in r["detail"] for r in fut["rows"])


def test_freshness_missing_source_is_fail(mod, monkeypatch, tmp_path):
    monkeypatch.setattr(mod, "HUB_FRESHNESS", (
        {"slug": "tft", "name": "TFT", "file": "data/tft/does-not-exist.json", "field": "meta_checked"},
    ))
    res = mod.check_freshness(date(2026, 12, 27))
    assert res["status"] == "FAIL"
    assert "파일 없음" in res["rows"][0]["detail"]


# --------------------------------------------------------------------------- #
# 2) 외부 링크 감사
# --------------------------------------------------------------------------- #
def test_link_audit_uses_report_when_present(mod):
    res = mod.check_link_audit()
    assert res["available"] is True
    assert res["status"] == "OK"
    assert res["source"] == "reports/134a-core-hub-link-audit.json"
    assert res["total_unique_urls"] == 472 and res["broken"] == 0
    assert res["generated_at"].startswith("2026-12-26")


def test_link_audit_na_when_absent(mod, monkeypatch, tmp_path):
    monkeypatch.setattr(mod, "LINK_AUDIT_REPORT", tmp_path / "missing.json")
    monkeypatch.setattr(mod, "TFT_LINK_AUDIT_GLOB", "data/tft/sources/no_such_link_audit_*.json")
    res = mod.check_link_audit()
    assert res["available"] is False and res["status"] == "N/A"


# --------------------------------------------------------------------------- #
# 3) 오버레이 3종 용량
# --------------------------------------------------------------------------- #
def test_overlay_sizes_all_under_50kb(mod):
    res = mod.check_overlay()
    assert res["status"] == "OK", res
    assert res["max_bytes"] == 51200
    assert [r["slug"] for r in res["rows"]] == ["tft", "lol", "silver-palace"]
    for r in res["rows"]:
        assert r["status"] == "OK"
        assert r["raw_bytes"] < 51200 and r["gzip_bytes"] < 51200
        assert r["stored_bytes"] is not None and r["stored_bytes"] < 51200
    # 154-A · 163-A 실측값과 같은 크기(tft 36,007 · lol 37,687 · silver-palace 31,536)
    assert {r["slug"]: r["raw_bytes"] for r in res["rows"]} == {"tft": 36007, "lol": 37687, "silver-palace": 31536}


def test_overlay_limit_exceeded_is_fail(mod):
    res = mod.check_overlay(max_bytes=10_000)
    assert res["status"] == "FAIL"
    assert all(r["status"] == "FAIL" for r in res["rows"])


# --------------------------------------------------------------------------- #
# 4) i18n 패리티
# --------------------------------------------------------------------------- #
def test_i18n_parity_ok(mod):
    res = mod.check_i18n()
    assert res["status"] == "OK"
    assert res["total_keys"] == 822
    assert res["languages"] == ["ko", "en", "zh-Hant"]
    assert res["present_cells"] == res["expected_cells"] == 2466
    assert res["problems_total"] == 0


def test_i18n_parity_fail_on_broken_file(mod, tmp_path):
    payload = json.loads(I18N_PATH.read_text(encoding="utf-8"))
    payload["strings"]["tft.buildup.title"].pop("zh-Hant")
    payload["strings"]["lol.duo.games"]["en"] = "{count} games"
    bad = tmp_path / "i18n_bad.json"
    bad.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    res = mod.check_i18n(bad)
    assert res["status"] == "FAIL"
    assert res["counts"]["missing"] == 1
    assert res["counts"]["placeholder_mismatch"] == 2  # 기준(en)과 ko·zh-Hant 모두 불일치


# --------------------------------------------------------------------------- #
# 5) 다이제스트 조립 · CLI
# --------------------------------------------------------------------------- #
def test_build_digest_overall_ok_on_reference_day(mod):
    digest = mod.build_digest(date(2026, 12, 27))
    assert digest["overall"] == "OK"
    assert digest["as_of"] == "2026-12-27"
    assert digest["checks"]["freshness"]["status"] == "OK"
    assert digest["checks"]["link_audit"]["status"] == "OK"
    assert digest["checks"]["overlay"]["status"] == "OK"
    assert digest["checks"]["i18n"]["status"] == "OK"


def test_markdown_is_single_digest_with_four_sections(mod):
    md = mod.render_markdown(mod.build_digest(date(2026, 12, 27)))
    assert md.startswith("# NEXA 주간 운영 헬스 다이제스트 — 2026-12-27 (KST)")
    for heading in ("## 1. 3대 주력 허브 데이터 신선도", "## 2. 외부 링크 감사",
                    "## 3. 오버레이 3종 용량", "## 4. i18n 패리티"):
        assert heading in md
    assert "종합 ✅ OK" in md
    assert "| TFT (`tft`) | 2026-12-26 | 1일 | ✅ OK |" in md
    assert "472 URL" in md and "깨진 링크 0" in md
    assert "| tft | 33,889 B | 36,007 B | 9,342 B | ✅ OK |" in md
    assert "키 822 · 언어 ko/en/zh-Hant · 셀 2466/2466 · 문제 0건" in md
    # 한 다이제스트에 모든 점검이 들어간다
    assert md.count("# NEXA 주간 운영 헬스 다이제스트") == 1


def test_cli_markdown_json_out_strict(tmp_path, mod):
    out = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "2026-12-27"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "종합 ✅ OK" in out.stdout

    js = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "2026-12-27", "--json"],
                        capture_output=True, text=True, cwd=str(ROOT))
    assert js.returncode == 0
    digest = json.loads(js.stdout)
    assert digest["overall"] == "OK"
    assert set(digest["checks"]) == {"freshness", "link_audit", "overlay", "i18n"}

    target = tmp_path / "digest.md"
    wrote = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "2026-12-27", "--out", str(target)],
                           capture_output=True, text=True, cwd=str(ROOT))
    assert wrote.returncode == 0 and target.is_file()
    assert target.read_text(encoding="utf-8").startswith("# NEXA 주간 운영 헬스 다이제스트")

    # 15일 경과 기준일에서는 WARN → --strict 는 exit 1, 기본은 exit 0
    stale_default = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "2027-01-10"],
                                   capture_output=True, text=True, cwd=str(ROOT))
    assert stale_default.returncode == 0 and "종합 ⚠️ WARN" in stale_default.stdout
    stale_strict = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "2027-01-10", "--strict"],
                                  capture_output=True, text=True, cwd=str(ROOT))
    assert stale_strict.returncode == 1

    bad = subprocess.run([sys.executable, str(SCRIPT), "--as-of", "not-a-date"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert bad.returncode == 2
