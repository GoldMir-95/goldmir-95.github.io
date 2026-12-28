import pathlib,re
for f in ['site/extra/silver-palace/index.html','site/extra/lol/index.html']:
 s=pathlib.Path(f).read_text(); d=re.search(r'name="description" content="([^"]+)"',s).group(1); assert len(d)<=120,(f,len(d))
assert 'SILVERPALACE1214' not in re.search(r'name="description" content="([^"]+)"',pathlib.Path('site/extra/silver-palace/index.html').read_text()).group(1)
print('195b ok')
