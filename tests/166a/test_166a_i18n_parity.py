"""166-A: 3언어(ko/en/zh-Hant) i18n 키 100% 패리티 자동 감시기 회귀 테스트.

    python3 -m pytest tests/166a/ -v

검증 범위
  1) data/i18n.json — 3언어 누락 0 · 빈 문자열 0 · 플레이스홀더 불일치 0
  2) 166-A 보강 키 — LoL 듀오·카운터, 실버 최적 파티·육성 빌드, 패치 3줄 요약, TFT 복합 피벗·빌드업
  3) scripts/audit_i18n_parity.py — 누락·빈 문자열·플레이스홀더 불일치·알 수 없는 언어 검출, --check/--json CLI

네트워크를 쓰지 않는다.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "audit_i18n_parity.py"
I18N_PATH = ROOT / "data" / "i18n.json"
LANGS = ("ko", "en", "zh-Hant")

EXPECTED_PREFIXES = {
    "lol.duo.": 20,
    "lol.counter.": 11,
    "silver.optimizer.": 11,
    "silver.build.": 9,
    "patch.digest.": 11,
    "tft.pivot.": 8,
    "tft.buildup.": 9,
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_module("audit_i18n_parity_166a", SCRIPT)


@pytest.fixture(scope="module")
def payload():
    return json.loads(I18N_PATH.read_text(encoding="utf-8"))


def test_real_i18n_is_full_parity(mod, payload):
    assert payload["languages"] == list(LANGS)
    assert payload["default_language"] == "en"
    report = mod.audit_i18n(payload)
    assert report["ok"] is True, report["problems"][:10]
    assert report["problems_total"] == 0
    assert report["counts"] == {"missing": 0, "empty": 0, "placeholder_mismatch": 0, "unknown_language": 0}
    assert report["total_keys"] == len(payload["strings"]) == 822
    assert report["present_cells"] == report["expected_cells"] == 822 * 3


def test_166a_expansion_keys_exist_in_all_languages(payload):
    strings = payload["strings"]
    for prefix, expected in EXPECTED_PREFIXES.items():
        keys = [k for k in strings if k.startswith(prefix)]
        assert len(keys) == expected, (prefix, len(keys), sorted(keys))
        for k in keys:
            assert set(strings[k]) == set(LANGS), k
            for lang in LANGS:
                assert strings[k][lang].strip(), f"{k}.{lang}"


def test_166a_key_topics_covered(payload):
    keys = set(payload["strings"])
    for required in (
        "lol.duo.title", "lol.duo.delta", "lol.duo.win_rate", "lol.duo.pair.bot_duo",
        "lol.counter.title", "lol.counter.hard", "lol.counter.easy", "lol.counter.vs_win_rate",
        "silver.optimizer.title", "silver.optimizer.vitality", "silver.build.title", "silver.build.skill_priority",
        "patch.digest.title", "patch.digest.buff", "patch.digest.nerf", "patch.digest.adjust",
        "tft.pivot.title", "tft.pivot.fit", "tft.buildup.title", "tft.buildup.carousel",
        "tft.buildup.verified", "tft.buildup.unverified",
    ):
        assert required in keys, required
        for lang in LANGS:
            assert payload["strings"][required][lang].strip()


def test_existing_keys_preserved(payload):
    strings = payload["strings"]
    # 기존 119-C 게이트 키와 허브 키가 그대로 남아 있다
    for key in ("site.name", "hub.tft.card", "hub.silver-palace.card", "hub.lol.mod.augments",
                "hub.tool.codes.badge", "search.empty_cta.silver"):
        assert key in strings
        for lang in LANGS:
            assert strings[key][lang].strip()


def test_detects_missing_key(mod, payload):
    bad = copy.deepcopy(payload)
    bad["strings"]["tft.buildup.title"].pop("zh-Hant")
    report = mod.audit_i18n(bad)
    assert report["ok"] is False
    assert report["counts"]["missing"] == 1
    assert any(p["type"] == "missing" and p["key"] == "tft.buildup.title" and p["language"] == "zh-Hant"
               for p in report["problems"])


def test_detects_empty_and_non_string(mod, payload):
    bad = copy.deepcopy(payload)
    bad["strings"]["lol.duo.title"]["en"] = "   "
    bad["strings"]["lol.duo.sub"]["ko"] = ""
    bad["strings"]["patch.digest.title"]["zh-Hant"] = 123
    report = mod.audit_i18n(bad)
    assert report["ok"] is False
    assert report["counts"]["empty"] == 3
    keys = {(p["key"], p["language"]) for p in report["problems"] if p["type"] == "empty"}
    assert keys == {("lol.duo.title", "en"), ("lol.duo.sub", "ko"), ("patch.digest.title", "zh-Hant")}


def test_detects_placeholder_mismatch(mod, payload):
    bad = copy.deepcopy(payload)
    # ko/en 은 {n}, zh-Hant 만 {count} 로 바뀜
    bad["strings"]["lol.duo.games"]["zh-Hant"] = "{count} 場樣本"
    bad["strings"]["patch.digest.counts"]["en"] = "▲ {buff} · ▼ {nerf}"  # {adjust} 누락
    report = mod.audit_i18n(bad)
    assert report["ok"] is False
    # 기준(default=en) 대비: lol.duo.games zh-Hant 1건 + patch.digest.counts ko·zh-Hant 2건
    assert report["counts"]["placeholder_mismatch"] == 3
    mism = [p for p in report["problems"] if p["type"] == "placeholder_mismatch"]
    games = [p for p in mism if p["key"] == "lol.duo.games"]
    counts = [p for p in mism if p["key"] == "patch.digest.counts"]
    assert [p["language"] for p in games] == ["zh-Hant"]
    assert "count" in games[0]["detail"]
    assert sorted(p["language"] for p in counts) == ["ko", "zh-Hant"]
    assert all("adjust" in p["detail"] for p in counts)


def test_detects_unknown_language_extra(mod, payload):
    bad = copy.deepcopy(payload)
    bad["strings"]["tft.buildup.title"]["ja"] = "レベル4→5→6→7"
    report = mod.audit_i18n(bad)
    assert report["ok"] is False
    assert report["counts"]["unknown_language"] == 1
    assert report["problems"][0]["language"] == "ja"


def test_prefix_filter(mod, payload):
    report = mod.audit_i18n(payload, prefix="tft.buildup.")
    assert report["ok"] is True and report["total_keys"] == 9
    assert set(report["by_prefix"]) == {"tft"}


def test_cli_check_and_json(mod, tmp_path):
    ok = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=str(ROOT))
    assert ok.returncode == 0, ok.stdout + ok.stderr
    assert "OK" in ok.stdout and "키 822" in ok.stdout and "누락 0" in ok.stdout

    js = subprocess.run([sys.executable, str(SCRIPT), "--json"], capture_output=True, text=True, cwd=str(ROOT))
    assert js.returncode == 0, js.stdout + js.stderr
    report = json.loads(js.stdout)
    assert report["ok"] is True and report["total_keys"] == 822
    assert report["file"] == str(I18N_PATH)

    bad = copy.deepcopy(json.loads(I18N_PATH.read_text(encoding="utf-8")))
    bad["strings"]["lol.counter.title"].pop("en")
    bad_path = tmp_path / "i18n_bad.json"
    bad_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    fail = subprocess.run([sys.executable, str(SCRIPT), "--check", "--path", str(bad_path)],
                          capture_output=True, text=True, cwd=str(ROOT))
    assert fail.returncode == 1
    assert "missing 1" in fail.stdout and "lol.counter.title.en" in fail.stdout

    fail_json = subprocess.run([sys.executable, str(SCRIPT), "--json", "--path", str(bad_path)],
                               capture_output=True, text=True, cwd=str(ROOT))
    assert fail_json.returncode == 1
    payload = json.loads(fail_json.stdout)
    assert payload["ok"] is False and payload["counts"]["missing"] == 1


def test_cli_unreadable_file_returns_error(mod, tmp_path):
    missing = tmp_path / "nope.json"
    out = subprocess.run([sys.executable, str(SCRIPT), "--check", "--path", str(missing)],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 1
    assert "읽지 못했습니다" in out.stderr
