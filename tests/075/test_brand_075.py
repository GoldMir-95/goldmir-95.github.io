import pathlib, re, sys
root=pathlib.Path(__file__).resolve().parents[2]
fails=[]
def ck(name,cond):
 print(("PASS " if cond else "FAIL ")+name)
 if not cond: fails.append(name)
lol=(root/"site/extra/lol/index.html").read_text()
tft=(root/"site/extra/tft/index.html").read_text()
ck("lol PS/LOL.PS 전면 표기 없음", not re.search(r"LOL\.PS|PS순|PS 점수", lol))
ck("lol 종합 점수·추천순", "종합 점수" in lol and "추천순" in lol)
ck("lol 출처 링크 유지", "https://lol.ps/statistics" in lol)
# tft: 푸터/작은 출처(gd-src, foot-note, m-src, 원본 링크) 제외 전면 표기 없음
front=[l for l in tft.splitlines() if "OP.GG" in l and not any(k in l for k in ("gd-src","foot-note","m-src","메타 원본","verification"))]
ck("tft OP.GG 전면 표기 없음", not front)
ck("tft 메타 집계 표기", "19.2 메타 집계" in tft)
for game in ("genshin","starrail","wuwa","silver-palace"):
 t=(root/f"site/extra/{game}/index.html").read_text()
 front=[l for l in t.splitlines() if re.search(r"Prydwen|Game8",l) and not any(k in l for k in ("자료 출처","prydwen.gg"))]
 ck(f"{game} 경쟁 브랜드 전면 표기 없음", not front)
sys.exit(1 if fails else 0)
