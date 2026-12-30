from pathlib import Path

CSS = Path(__file__).resolve().parents[2] / "site/static/css/nexa-chrome.css"


def _print_block() -> str:
    text = CSS.read_text(encoding="utf-8")
    assert text.count("@media print") == 1
    return text.split("@media print", 1)[1]


def test_print_hides_screen_chrome():
    block = _print_block()
    for sel in (".nx-top", ".nx-tabbar", "[data-search-overlay]", ".nx-skip"):
        assert sel in block
    assert "display: none !important" in block


def test_print_is_ink_friendly_and_paginates():
    block = _print_block()
    assert "background: #fff !important" in block
    assert "break-inside: avoid" in block
    assert "@page" in block
