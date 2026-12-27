"""170-B: 반영 체크 카드 + 패치 델타 요약(실데이터만) 정적 검증."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/nexa-170-171b.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/nexa-170-171b.css").read_text(encoding="utf-8")
BASE = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")


def test_include_two_lines():
    assert BASE.count("nexa-170-171b.css") == 1
    assert BASE.count("nexa-170-171b.js") == 1


def test_release_checks_no_done_claim():
    for item in ["병합 순서·충돌 해소 확인", "빌드·테스트 검증", "운영 화면 반영 확인"]:
        assert item in JS
    assert "완료" not in JS.split("RELEASE_CHECKS")[1].split("]")[0]


def test_delta_uses_real_generated_file():
    assert "../data/generated/meta-deltas.json" in JS
    data = json.loads((ROOT / "data/generated/meta-deltas.json").read_text(encoding="utf-8"))
    assert "changed_items" in data and "generated_at" in data


def test_summarize_deltas_via_node_or_skip():
    node = subprocess.run(["which", "node"], capture_output=True, text=True)
    if node.returncode != 0:
        # Node 부재 환경: 순수 함수 존재만 확인 (162b·163b 선례)
        assert "function summarizeDeltas" in JS
        return
    out = subprocess.run(
        ["node", "-e",
         "const m=require('./site/static/js/nexa-170-171b.js');"
         "const s=m.summarizeDeltas({generated_at:'2026-12-26T18:29:42+09:00',hotfix_detected:false,"
         "meta_shift_detected:true,changed_items:[{name:'A',summary:'x',trend:'up'}]});"
         "console.log(JSON.stringify(s));console.log(m.summarizeDeltas(null));"],
        cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    s = json.loads(out.stdout.splitlines()[0])
    assert s == {"generatedAt": "2026-12-26T18:29:42+09:00", "hotfix": False,
                 "metaShift": True, "changedCount": 1,
                 "top": [{"name": "A", "summary": "x", "trend": "up"}]}
    assert out.stdout.splitlines()[1] == "null"


def test_mobile_390_css():
    assert "@media (max-width:640px)" in CSS
    assert "minmax(0,1fr)" in CSS
    assert "max-width" not in CSS or "100%" in CSS
