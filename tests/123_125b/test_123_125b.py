import pathlib
R=pathlib.Path(__file__).resolve().parents[2]
def read(p): return (R/p).read_text(encoding="utf-8")
def test_copy_live_region():
    js=read("site/static/js/chrome.js")
    assert 'data-component", "CopyToast"' in js and 'aria-live", "polite"' in js and "announceCopied" in js
def test_arc_touch_and_live_css():
    css=read("site/static/css/nexa-chrome.css")
    assert ".nx-copy-live" in css and 'html[data-nxs-game="arc-raiders"]' in css and "var(--nx-touch)" in css
def test_og_preview_meta():
    base=read("site/templates/base.html")
    for k in ("og:title","og:description","twitter:title","twitter:description"): assert k in base
