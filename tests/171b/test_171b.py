"""171-B: 오버레이 미리보기 — 171-A(PR #312) 스펙 상수·단축키·투명도 영속 검증."""
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/nexa-170-171b.js").read_text(encoding="utf-8")


def test_spec_constants_match_171a():
    for token in ["width: 360", "height: 520", "opacityMin: 40", "opacityMax: 95",
                  "opacityDefault: 92", '"nexa:overlay-ui:v1"']:
        assert token in JS, token


def test_shortcuts_and_preview_label():
    assert 'k === "x"' in JS and 'k === "c"' in JS
    assert "미리보기" in JS  # 실제 앱으로 오인 방지 표기
    assert "localStorage.setItem" in JS and "localStorage.getItem" in JS


def test_no_competitor_brand():
    for brand in ["MetaTFT", "OP.GG", "lol.ps", "LOL.PS", "Overwolf"]:
        assert brand not in JS


def test_clamp_opacity_via_node_or_skip():
    node = subprocess.run(["which", "node"], capture_output=True, text=True)
    if node.returncode != 0:
        assert "function clampOpacity" in JS
        return
    out = subprocess.run(
        ["node", "-e",
         "const m=require('./site/static/js/nexa-170-171b.js');"
         "console.log([m.clampOpacity(10),m.clampOpacity(200),m.clampOpacity(70.4),m.clampOpacity('x')].join(','));"],
        cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "40,95,70,92"
