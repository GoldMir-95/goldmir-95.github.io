#!/usr/bin/env python3
"""269-A Queue 2: LoL 챔피언 id/en↔ko · 큐 라벨 매핑 모듈 검증.

    PATH=/workspace/tools/node/bin:$PATH python3 -m pytest tests/269a -q
    PATH=/workspace/tools/node/bin:$PATH python3 tests/269a/test_269a_lol_names_map.py

검증 범위
  1) site/static/js/tierq-269a-lol-names.js 가 data/lol/solo-snapshot.json 의 173종과
     1:1 일치(id·numId·ko)하고 champion-live-tier.json · duo-synergy.json 과도 정합.
  2) scripts/build_lol_names_map.py --check rc 0 · 드리프트 감지 rc 1 · 결정적 생성.
  3) Node 런타임: formatChampion(영문 id 대소문자·numId·한국어명) · formatQueue(표준 ID)
     · 모르는 queue ID 는 null · 프로토타입 오염 입력 안전 · 비문자열 null.
  4) XSS-safe: 생성 JS 에 원시 <, >, &, U+2028/2029 없음 · DOM/평가 API 미사용.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_JS = ROOT / "site" / "static" / "js" / "tierq-269a-lol-names.js"
SCRIPT = ROOT / "scripts" / "build_lol_names_map.py"
SOLO = ROOT / "data" / "lol" / "solo-snapshot.json"
LIVE = ROOT / "data" / "lol" / "champion-live-tier.json"
DUO = ROOT / "data" / "lol" / "duo-synergy.json"
NODE = shutil.which("node")


def _load_script():
    spec = importlib.util.spec_from_file_location("build_lol_names_map_269a", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_node(js: str) -> str:
    res = subprocess.run([NODE, "-e", js, str(MODULE_JS)], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr[:800]
    return res.stdout


def test_mapping_matches_existing_lol_data():
    gen = _load_script()
    champions = gen.load_champions(SOLO, LIVE, DUO)
    solo = json.loads(SOLO.read_text(encoding="utf-8"))["champions"]
    assert len(champions) == len(solo) == 173, f"solo={len(solo)} gen={len(champions)}"
    assert len({c["key"] for c in champions}) == 173
    assert len({c["ko"] for c in champions}) == 173
    assert len({c["numId"] for c in champions}) == 173

    live = json.loads(LIVE.read_text(encoding="utf-8"))["champions"]
    duo = json.loads(DUO.read_text(encoding="utf-8"))["champion_reverse_index"]
    by_key = {c["key"]: c for c in champions}
    for c in solo:
        key = c["id"].lower()
        assert key in by_key
        assert by_key[key]["id"] == c["id"]
        assert by_key[key]["en"] == c["id"]
        assert by_key[key]["ko"] == c["name"]
        assert by_key[key]["numId"] == int(c["numId"])
    for c in live:
        assert by_key[c["slug"].lower()]["ko"] == c["name"]
    assert set(duo) == {c["id"] for c in champions}
    for cid, meta in duo.items():
        assert by_key[cid.lower()]["ko"] == meta["ko"]

    js = MODULE_JS.read_text(encoding="utf-8")
    assert gen.render_module(champions, gen.QUEUES) == js, "모듈이 생성 결과와 다름 — 재생성 필요"
    assert "챔피언 173종" in js and "큐 8종" in js


def test_build_script_check_and_drift_detection():
    res = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "OK" in res.stdout and "173" in res.stdout

    with tempfile.TemporaryDirectory() as td:
        drifted = Path(td) / "drift.js"
        drifted.write_text(MODULE_JS.read_text(encoding="utf-8") + "\n// tampered\n", encoding="utf-8")
        res2 = subprocess.run([sys.executable, str(SCRIPT), "--check", "--out", str(drifted)],
                              capture_output=True, text=True, timeout=60)
        assert res2.returncode == 1, res2.stdout + res2.stderr
        assert "FAIL" in res2.stderr

        out1 = Path(td) / "a.js"
        out2 = Path(td) / "b.js"
        for out in (out1, out2):
            r = subprocess.run([sys.executable, str(SCRIPT), "--out", str(out)],
                               capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, r.stderr
        assert out1.read_bytes() == out2.read_bytes() == MODULE_JS.read_bytes()


def test_node_formatting_and_null_unknowns():
    if not NODE:
        import pytest
        pytest.skip("node 없음")
    js = """
    const assert = require('assert');
    const M = require(process.argv[1]);
    assert.deepStrictEqual(Object.keys(M).sort(), ['champions','formatChampion','formatQueue','queues']);
    assert.strictEqual(Object.keys(M.champions).length, 173);
    assert.ok(Object.keys(M.champions).every(k => k === k.toLowerCase()));
    // 챔피언: 영문 id(대소문자 무시) · numId(숫자/문자) · 한국어명
    assert.strictEqual(M.formatChampion('Garen'), '가렌');
    assert.strictEqual(M.formatChampion('garen'), '가렌');
    assert.strictEqual(M.formatChampion('  GAREN '), '가렌');
    assert.strictEqual(M.formatChampion(86), '가렌');
    assert.strictEqual(M.formatChampion('86'), '가렌');
    assert.strictEqual(M.formatChampion('가렌'), '가렌');
    assert.strictEqual(M.formatChampion('MasterYi'), '마스터 이');
    assert.strictEqual(M.formatChampion('Renata'), '레나타 글라스크');
    assert.strictEqual(M.formatChampion('Locke'), '로크');
    // 모르는 챔피언은 지어내지 않고 원문 유지 · 프로토타입 키 안전
    assert.strictEqual(M.formatChampion('NewChampion2027'), 'NewChampion2027');
    assert.strictEqual(M.formatChampion('__proto__'), '__proto__');
    assert.strictEqual(M.formatChampion('constructor'), 'constructor');
    assert.strictEqual(M.formatChampion('toString'), 'toString');
    // 비문자열/빈 값
    assert.strictEqual(M.formatChampion(null), null);
    assert.strictEqual(M.formatChampion(undefined), null);
    assert.strictEqual(M.formatChampion(''), null);
    assert.strictEqual(M.formatChampion('   '), null);
    assert.strictEqual(M.formatChampion(true), null);
    assert.strictEqual(M.formatChampion({}), null);
    assert.strictEqual(M.formatChampion([]), null);
    // 큐: 확인된 표준 ID
    assert.strictEqual(M.formatQueue(400), '일반 게임');
    assert.strictEqual(M.formatQueue(420), '솔로 랭크');
    assert.strictEqual(M.formatQueue(430), '일반 게임');
    assert.strictEqual(M.formatQueue(440), '자유 랭크');
    assert.strictEqual(M.formatQueue(450), '칼바람 나락');
    assert.strictEqual(M.formatQueue(490), '일반 게임');
    assert.strictEqual(M.formatQueue(1700), '아레나');
    assert.strictEqual(M.formatQueue(1710), '아레나');
    assert.strictEqual(M.formatQueue('420'), '솔로 랭크');
    assert.strictEqual(M.formatQueue(' 450 '), '칼바람 나락');
    // 모르는 ID · 잘못된 입력은 null
    for (const v of [9999, '9999', -1, 0, 420.5, '420.5', 'abc', '', '  ', null, undefined, true, {}, [], '__proto__', 'constructor']) {
      assert.strictEqual(M.formatQueue(v), null, 'formatQueue(' + JSON.stringify(v) + ') must be null');
    }
    // XSS: 스크립트 문자열은 큐 라벨이 없고(null), 챔피언은 원문 평문 그대로(실행/HTML 조작 없음)
    assert.strictEqual(M.formatQueue('<img src=x onerror=alert(1)>'), null);
    assert.strictEqual(M.formatChampion('<img src=x onerror=alert(1)>'), '<img src=x onerror=alert(1)>');
    process.stdout.write('NODE_OK');
    """
    out = _run_node(js)
    assert out == "NODE_OK"


def test_xss_safe_generated_source():
    gen = _load_script()
    js = MODULE_JS.read_text(encoding="utf-8")
    for raw in ("<", "</script", "\u2028", "\u2029"):
        assert raw not in js, f"생성 모듈에 원시 문자 {raw!r} 가 있습니다"
    data_lines = [ln for ln in js.splitlines() if ln.strip().startswith(("var CHAMPIONS =", "var QUEUES ="))]
    assert len(data_lines) == 2
    for ln in data_lines:
        for raw in ("<", ">", "&", "\u2028", "\u2029"):
            assert raw not in ln, f"생성 데이터에 원시 문자 {raw!r} 가 있습니다"
    for api in ("innerHTML", "outerHTML", "document.", "eval(", "new Function", "Function(", "setTimeout("):
        assert api not in js, f"생성 모듈이 {api} 를 쓰지 않아야 합니다"

    payload = "</script><img src=x onerror=alert(1)>&\u2028\u2029"
    escaped = gen._escape_for_js(payload)
    for raw in ("<", ">", "&", "\u2028", "\u2029"):
        assert raw not in escaped
    assert json.loads(escaped) == payload, "이스케이프해도 원래 문자열로 복원돼야 함"


def main() -> int:
    tests = [
        test_mapping_matches_existing_lol_data,
        test_build_script_check_and_drift_detection,
        test_node_formatting_and_null_unknowns,
        test_xss_safe_generated_source,
    ]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print("269a lol names ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
