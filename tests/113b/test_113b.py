import pathlib, sys
root = pathlib.Path(__file__).resolve().parents[2]
js = (root/'site/static/js/tool-pages.js').read_text()
css = (root/'site/static/css/tool-pages.css').read_text()
checks = [
 ('jump+share coexist init', 'initJumpNav(root)' in js and 'initToolShare(root)' in js),
 ('jump aria-label', '"섹션 바로가기"' in js),
 ('recent aria-label', '"최근 본 도구"' in js),
 ('scrollspy aria-current', 'setAttribute("aria-current", "location")' in js and 'removeAttribute("aria-current")' in js),
 ('recent after jump', 'root.querySelector(".tc-jump")' in js and 'jump.nextSibling' in js),
 ('copy aria-live', 'copy.setAttribute("aria-live", "polite")' in js),
 ('jump focus-visible', '.tc-jump a:focus-visible' in css),
 ('recent focus-visible', '.tc-recent a:focus-visible' in css),
 ('jump focus not clipped', 'scroll-padding-inline: 4px' in css and 'padding: .45em 4px' in css),
 ('jump touch 44', 'min-height: 44px' in css.split('.tc-jump a {')[1][:300]),
 ('recent touch 44 + no overflow', 'min-height: 44px' in css.split('.tc-recent a {')[1][:300] and '.tc-recent a { max-width: 100%' in css),
 ('share btn 44 + no overflow', '.tc-share-bar .tc-btn { min-width: 44px; max-width: 100%' in css),
 ('coexist spacing', '.tc-jump + .tc-recent { margin-top: .2em; }' in css),
 ('sticky below header', 'position: sticky; top: var(--nx-header-h, 64px)' in css),
 ('scroll margin clears sticky', '.tc h2[id] { scroll-margin-top: calc(var(--nx-header-h, 64px) + 60px); }' in css),
 ('no conflict markers', '<<<<<<<' not in js+css),
]
failed=[n for n,ok in checks if not ok]
print(f"113b {len(checks)-len(failed)}/{len(checks)}", failed or "")
sys.exit(1 if failed else 0)
