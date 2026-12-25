import pathlib
root = pathlib.Path(__file__).resolve().parents[2]
style = (root/"site/static/css/style.css").read_text()
tool_css = (root/"site/static/css/tool-pages.css").read_text()
tool_js = (root/"site/static/js/tool-pages.js").read_text()
search = (root/"site/static/js/search.js").read_text()
silver = (root/"site/extra/silver-palace/index.html").read_text()
def test_mark_contrast():
    assert "background: #ffe08a" in style and "color: #1a1400" in style
def test_touch_44():
    assert ".search-overlay-close { width: 44px; height: 44px" in style
    assert ".quick-empty-tools a" in style and "min-height: 44px" in style
    assert ".tc-share-bar .tc-btn { min-height: 44px" in tool_css
def test_copy_fallback():
    assert "복사 실패 — 길게 눌러 복사" in tool_js
    assert 'navigator.clipboard.writeText(url).then' in tool_js
def test_existing_contracts():
    assert 'data-component="SearchEmptyCtas"' in search
    assert "ArrowDown" in search and "Escape" in search
    assert "sp_spoiler" in silver and 'aria-pressed' in silver and 'role="progressbar"' in silver
