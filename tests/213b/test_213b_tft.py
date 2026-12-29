"""213-B: #372 CI 수리 + /tft/ TOP5 (CLS 예약·슬림·단일 진입점·잠정 배지·딥링크)."""
import json, re, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT/"site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT/"site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS = (ROOT/"site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")

def test_ci_font_floor():
    assert "font-size:10px" not in PAGE.split(".syn-prov")[1][:60]
    assert ".syn-prov{font-size:11.5px" in PAGE

def test_single_material_entry():
    assert 'id="b069-inv"' not in PAGE
    assert 'id="m1a-share-inv"' not in PAGE
    assert 'data-071b="first-component"' not in PAGE
    assert PAGE.count('id="tierq-211b-tft"') == 1
    assert "gotoMaterialTool" in PAGE
    # 제목 중복 제거: 바깥 h2 없음, 안쪽만
    assert "보유 재료로 바로 갈 덱 찾기" not in PAGE
    assert "보유 재료로 갈 수 있는 메타 덱" in JS

def test_cls_reserve_and_slim():
    assert "#tierq-211b-tft { min-height: 560px; }" in PAGE
    assert "min-height: 860px" in PAGE
    assert ".tq211-results { min-height: 132px;" in CSS
    assert "min-height: 18px" in CSS  # status 예약

def test_qiyana_provisional_badge():
    assert "잠정 집계" in PAGE
    assert "m.provisional ? ' 잠정'" in PAGE  # aria-label
    assert "증강 티어 19.1" in JS

def test_deck_open_aria():
    assert "' is-open open'" in PAGE
    assert 'aria-expanded="' in PAGE
    assert ".deck{cursor:pointer}" in PAGE
    assert "toggleDeckExpand(id, true)" in PAGE

def test_deeplinks():
    assert "'#item-'+slug" in PAGE
    assert "seg[1]==='inv'" in PAGE
    assert "m1a-matrix-card" in PAGE

def test_legacy_inv_hash_decode():
    script = """
const a=require('./site/static/js/tierq-211b-tft.js');
const comps=[{k:'bf'},{k:'bow'},{k:'tear'}];
console.log(JSON.stringify({
 legacy:a.decodeOwnedHash('#tab-items&inv=bf2.bow1',comps),
 fresh:a.decodeOwnedHash('#tft-mat=bf2.bow',comps),
 none:a.decodeOwnedHash('#tab-decks',comps)}));
"""
    out=subprocess.run(["node","-e",script],cwd=ROOT,capture_output=True,text=True,timeout=60)
    assert out.returncode==0, out.stderr
    d=json.loads(out.stdout)
    assert d["legacy"]["bf"]==2 and d["legacy"]["bow"]==1
    assert d["fresh"]["bf"]==2 and d["fresh"]["bow"]==1
    assert d["none"] is None
