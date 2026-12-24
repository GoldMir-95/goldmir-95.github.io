import pathlib, re, sys
root = pathlib.Path(__file__).resolve().parents[2]
js = (root/'site/static/js/tool-pages.js').read_text()
css = (root/'site/static/css/tool-pages.css').read_text()
home = (root/'site/static/css/nexa-home-dark.css').read_text()
checks = [
 ('share text helper', 'function resultShareText' in js),
 ('recent helper', 'function recentToolsUpdate' in js),
 ('recent key', 'nexa:recent-tools:v1' in js),
 ('copy button', '결과 복사' in js),
 ('share guard', 'navigator.share' in js),
 ('hash stripped', 'split("#")[0]' in js),
 ('share css', '.tc-share-bar' in css and '.tc-recent' in css),
 ('recent touch 44', 'min-height: 44px' in css.split('.tc-recent a')[1][:300]),
 ('home font 15', '110-B 첫 화면 시인성' in home and 'font-size: 15px' in home),
 ('card name 14.5', 'font-size: 14.5px' in home),
 ('clipboard fallback', 'execCommand("copy")' in js and '복사 실패' in js),
 ('recent path guard', r'/^\/(?!\/)/' in js),
]
# pure logic via node-free reimplementation check: dedupe semantics documented in JS
assert 'e.path !== entry.path' in js
failed=[n for n,ok in checks if not ok]
print(f"110b {len(checks)-len(failed)}/{len(checks)}")
sys.exit(1 if failed else 0)
