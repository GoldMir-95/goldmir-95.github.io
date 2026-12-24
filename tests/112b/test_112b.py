import pathlib
root=pathlib.Path(__file__).resolve().parents[2]
js=(root/"site/static/js/tool-pages.js").read_text()
css=(root/"site/static/css/tool-pages.css").read_text()
assert "<<<<<<<" not in js+css
assert "initJumpNav(root)" in js and "initToolShare(root)" in js
assert ".tc-jump" in css and ".tc-share-bar" in css and ".tc-recent" in css
assert "min-height: 44px" in css
print("112b ok")
