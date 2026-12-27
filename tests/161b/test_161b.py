"""161-B 3허브 3줄 요약 복사 · 토스트 aria-live 통일."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HUBS = ["site/extra/lol/index.html", "site/extra/tft/index.html",
        "site/extra/silver-palace/index.html"]


def test_three_hubs_have_copy3_button():
    for rel in HUBS:
        page = (ROOT / rel).read_text(encoding="utf-8")
        assert 'data-161b="copy3"' in page, rel
        assert "3줄 요약 복사" in page, rel
        assert "NEXA161B.copySummary()" in page, rel
        assert "nexa-132b.js" in page, rel


def test_unified_toast_aria_live():
    js = (ROOT / "site/static/js/nexa-132b.js").read_text(encoding="utf-8")
    for marker in ("161-B", "nx161-toast", 'setAttribute("aria-live", "polite")',
                   'setAttribute("aria-atomic", "true")', "window.NEXA161B",
                   "summary3", "copy3"):
        assert marker in js, marker
    css = (ROOT / "site/static/css/nexa-132b.css").read_text(encoding="utf-8")
    assert ".nx161-toast" in css and ".nx161-copy3{min-height:44px" in css
