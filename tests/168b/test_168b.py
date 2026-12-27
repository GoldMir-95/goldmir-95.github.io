"""168-B: 매니페스트 배선 가드 + 0건 클러스터 제안 UI 계약."""
import pathlib, re, shutil, subprocess
ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_build_wiring_guarded():
    s = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
    i = s.index("generated = site.build_generated_data()")
    seg = s[i:i+600]
    assert 'find_spec("build_data_manifest")' in seg
    assert "build_data_manifest.write_manifest()" in seg
    assert "건너뜀" in seg  # A 병합 전에도 빌드 유지

def test_include_two_lines():
    s = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
    assert s.count("nexa-168-169b.css") == 1 and s.count("nexa-168-169b.js") == 1

def test_js_variants_node():
    node = shutil.which("node")
    if not node:
        import pytest; pytest.skip("node 없음")
    code = """
const m=require(process.argv[1]);
const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw new Error(a+' != '+b)};
eq(m.variants('첫 신호'),['첫신호','첫','신호']);
eq(m.variants('시계탑'),[]);
eq(m.variants(''),[]);
eq(m.squish('포켓몬 챔피언스'),'포켓몬챔피언스');
console.log('ok')"""
    r = subprocess.run([node, "-e", code, str(ROOT/"site/static/js/nexa-168-169b.js")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

def test_no_fabricated_claims():
    s = (ROOT / "site/static/js/nexa-168-169b.js").read_text(encoding="utf-8")
    assert "data-search-empty" in s and "ZeroClusterSuggest" in s
    assert not re.search(r"정상|PASS|100%|가동률", s)
