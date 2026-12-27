import pathlib
css=pathlib.Path('site/static/css/lol-solo.css').read_text()
assert '159-B' in css and '.lsx-fgroup .lsx-chip.is-sm{min-height:44px}' in css
assert '.lsx-empty' in css
for p in ['nextjs-app/src/app/opengraph-image.tsx','nextjs-app/src/app/lol/opengraph-image.tsx','nextjs-app/src/app/tft/opengraph-image.tsx','nextjs-app/src/app/lfg/opengraph-image.tsx']:
    assert pathlib.Path(p).exists(), p
print('159b ok')
