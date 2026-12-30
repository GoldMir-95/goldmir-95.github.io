"""225-A Queue 3: /lol/ 빌드 산출물 인라인 분리(580KB → ~85KB) 회귀 테스트.

- 원본 site/extra/lol/index.html 은 SSOT 로 그대로(#lol-data 유지) — 소스 정규식 소비처를 깨지 않는다.
- dist/lol/index.html 만 빌드 단계에서 분리: <style> 3블록 → lol-hub.css / lol-hub-2.css,
  #lol-data JSON → assets/js/lol-data.js(window.__LOL_DATA__), 메인 <script> → assets/js/lol-hub.js.
- 분리 실행 순서(동기 클래식 스크립트)와 CSS 캐스케이드 위치(공통 CSS 앞/뒤)를 유지한다.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SRC = ROOT / "site" / "extra" / "lol" / "index.html"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402


def test_225a_lol_split_source_untouched():
    src = SRC.read_text(encoding="utf-8")
    assert '<script id="lol-data" type="application/json">' in src
    assert "JSON.parse(document.getElementById('lol-data').textContent)" in src


def test_225a_lol_split_builder_hook():
    b = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert "def externalize_lol_hub(self) -> None:" in b
    assert 'if rel == "lol/index.html":' in b and "self.externalize_lol_hub()" in b
    for needle in ("assets/css/lol-hub.css", "assets/css/lol-hub-2.css",
                   "assets/js/lol-data.js", "assets/js/lol-hub.js", "window.__LOL_DATA__"):
        assert needle in b, needle


def test_225a_lol_split_consumers_prefer_window_data():
    for name in ("site/static/js/nexa-132b.js", "site/static/js/lol-solo.js"):
        js = (ROOT / name).read_text(encoding="utf-8")
        assert "window.__LOL_DATA__" in js, name
        # 기존 DOM 폴백은 유지(원본/비분리 빌드 호환)
        assert "lol-data" in js, name


def test_225a_lol_split_dist_outputs():
    dist_html = DIST / "lol" / "index.html"
    if not dist_html.is_file():
        return  # dist 미빌드 환경에서는 스킵
    html = dist_html.read_text(encoding="utf-8")
    size = len(html.encode("utf-8"))
    assert size < 120_000, f"dist/lol/index.html 이 아직 큽니다: {size}B"
    assert '<script id="lol-data"' not in html
    assert "<style>" not in html and "</style>" not in html
    assert '<link rel="stylesheet" href="/assets/css/lol-hub.css' in html
    assert '<link rel="stylesheet" href="/assets/css/lol-hub-2.css' in html
    assert '<script src="/assets/js/lol-data.js' in html
    assert '<script src="/assets/js/lol-hub.js' in html
    # CSS 캐스케이드 순서: lol-hub.css → 공통(nexa-chrome) → lol-hub-2.css → lol-solo.css
    order = [html.index("/assets/css/lol-hub.css"), html.index("/assets/css/nexa-chrome.css"),
             html.index("/assets/css/lol-hub-2.css"), html.index("/assets/css/lol-solo.css")]
    assert order == sorted(order), order
    # 스크립트 실행 순서: lol-data.js → lol-hub.js (동기, 같은 위치)
    assert html.index("/assets/js/lol-data.js") < html.index("/assets/js/lol-hub.js") < html.index("/assets/js/chrome.js")

    for rel in ("assets/css/lol-hub.css", "assets/css/lol-hub-2.css", "assets/js/lol-data.js", "assets/js/lol-hub.js"):
        p = DIST / rel
        assert p.is_file() and p.stat().st_size > 100, rel

    # JSON 은 원본 #lol-data 와 동일(수치 무변경) — 빌드 brandify(NEXA→TIERQ)만 반영된다
    src = SRC.read_text(encoding="utf-8")
    src_json = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', src, re.S).group(1)
    data_js = (DIST / "assets" / "js" / "lol-data.js").read_text(encoding="utf-8")
    assert data_js.startswith("window.__LOL_DATA__=")
    assert JSON_equal(data_js[len("window.__LOL_DATA__="):].rstrip().rstrip(";").strip(),
                      builder.brandify(src_json, "TIERQ"))

    hub_js = (DIST / "assets" / "js" / "lol-hub.js").read_text(encoding="utf-8")
    assert "(window.__LOL_DATA__||JSON.parse(document.getElementById('lol-data').textContent))" in hub_js


def JSON_equal(a: str, b: str) -> bool:
    try:
        return json.loads(a) == json.loads(b)
    except Exception:
        return False
