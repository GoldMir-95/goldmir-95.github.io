"""235-B: 통합검색 배지 폴백 — maple 신설 타입 + 나머지 type 누락 보강.

근거: API hit(UnifiedSearchHit)에는 badge 필드가 없어 프런트 폴백이
유일한 배지 공급원인데, arc만 처리해 maple(232-A 신설)·champion·duo·
deck·item·mission·character·coupon·tool 행이 전부 빈 배지였다.
서버 UNIFIED_TYPE_LABELS(nextjs-app/src/lib/unified-search.ts)를
미러링했는지 실측(node 실행)으로 검증한다.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS175 = ROOT / "site/static/js/nexa-175-176b.js"
SEARCH = ROOT / "site/static/js/search.js"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node 없음")

TYPE_LABELS = {
    "champion": "LoL 챔피언", "duo": "LoL 듀오", "deck": "TFT 메타 덱",
    "item": "TFT 아이템", "mission": "실버 팰리스 임무",
    "character": "실버 팰리스 캐릭터", "coupon": "쿠폰", "tool": "도구",
    "arc": "ARC 레이더스", "maple": "메이플스토리",
}


def node_eval(js_path, expr):
    code = f"const m=require({json.dumps(str(js_path))});console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_sanitize_badge_for_every_unified_type():
    rows = [{"title": t, "url": "/x/", "type": t} for t in TYPE_LABELS]
    got = node_eval(JS175, f"m.sanitizeApiResults({{results:{json.dumps(rows)}}}).map(r=>r.badge)")
    assert got == list(TYPE_LABELS.values())


def test_sanitize_maple_by_game_and_badge_precedence():
    rows = [
        {"title": "a", "url": "/maplestory/", "game": "maplestory"},
        {"title": "b", "url": "/arc-raiders/", "game": "arc-raiders"},
        {"title": "c", "url": "/x/", "type": "maple", "badge": "직접 배지"},
        {"title": "d", "url": "/x/", "type": "unknown-type"},
    ]
    got = node_eval(JS175, f"m.sanitizeApiResults({{results:{json.dumps(rows, ensure_ascii=False)}}}).map(r=>r.badge)")
    assert got == ["메이플스토리", "ARC 레이더스", "직접 배지", ""]


def search_eval(expr):
    """search.js는 module.exports 없이 window.__MIRSEARCH__로 노출한다."""
    prelude = (
        "var window=this;"
        "var document={querySelector:function(){return null;},"
        "querySelectorAll:function(){return [];},"
        "documentElement:{getAttribute:function(){return 'ko';}},"
        "addEventListener:function(){}};"
        "var location={search:''};"
    )
    code = (
        "const fs=require('fs'),vm=require('vm');"
        f"const ctx={{console}};vm.createContext(ctx);"
        f"vm.runInContext({json.dumps(prelude)},ctx);"
        f"vm.runInContext(fs.readFileSync({json.dumps(str(SEARCH))},'utf8'),ctx);"
        f"console.log(JSON.stringify(vm.runInContext({json.dumps(expr)},ctx)));"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_search_js_maple_cat_normalization():
    entries = [
        {"type": "maple", "game": "maplestory"},
        {"game": "maplestory"},
        {"cat": "maple"},
        {"type": "arc", "game": "arc-raiders"},
        {"kind": "game"},
    ]
    got = search_eval(f"{json.dumps(entries)}.map(function(e){{return __MIRSEARCH__.entryCat(e);}})")
    assert got == ["maple", "maple", "maple", "arc", "game"]
    assert search_eval("__MIRSEARCH__.isMapleEntry({type:'maple'})") is True
    assert search_eval("__MIRSEARCH__.isMapleEntry({type:'arc'})") is False


def test_search_js_maple_badge_and_chip_fallback_strings():
    s = SEARCH.read_text()
    assert 'cat === "maple" ? "메이플스토리"' in s
    assert '"arc", "tool", "maple"' in s  # 필터 칩 정렬 순서(219b 리터럴 유지)
