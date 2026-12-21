#!/usr/bin/env python3
"""069-B LoL 후속 + TFT UI/UX: 보유 재료 인벤토리, 덱 즐겨찾기/최근, LoL 내 챔피언 스트립, 맨 위로."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
tft = (ROOT / "site/extra/tft/index.html").read_text()
lol = (ROOT / "site/extra/lol/index.html").read_text()
fails = []
def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

for name, s in [("tft", tft), ("lol", lol)]:
    ck(f"{name} 069-B 마커", "069-B" in s and 'data-069b="back-top"' in s)
    css = s[s.index("069-B:"):s.index("</style>", s.index("069-B:"))]
    sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
    ck(f"{name} 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
    ck(f"{name} 맨 위로 48px·safe-area", "width:48px;height:48px" in css and "safe-area-inset-bottom" in css)
    ck(f"{name} 스크롤 600px 후 표시", "window.scrollY<600" in s)

ck("tft 인벤토리 카드", 'data-069b="inventory"' in tft and "보유 재료로 지금 만들 수 있는 완성템" in tft)
ck("tft 덱 선반", 'data-069b="deck-shelf"' in tft and "b069RenderShelf" in tft)
ck("tft 모달 즐겨찾기 토글", 'id="b069-fav"' in tft and "b069ToggleFav" in tft)
ck("tft 최근 기록 훅", "b069TouchDeck(id)" in tft)
ck("tft 저장 키 분리", all(k in tft for k in ["nexa:tft:inv:v1", "nexa:tft:deck-fav:v1", "nexa:tft:deck-recent:v1"]))
ck("lol 내 챔피언 스트립", 'data-069b="fav-strip"' in lol and "b069RenderFavStrip" in lol)
ck("lol 기존 즐겨찾기 키 재사용(신규 키 없음)", "rosterReadIds(ROSTER_FAV_KEY)" in lol)
ck("lol 탭 복귀 갱신", "b069RenderFavStrip(); /* 069-B */" in lol)

# 순수 로직 실제 실행 (node): tft-data + 069-B 함수만 추출
data = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', tft, re.S).group(1))
loldata = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
js = r"""
const D = DATA;
function useCount(n){let c=0;D.decks.forEach(d=>d.units.forEach(u=>{if(u.items.includes(n))c++}));return c}
function deckById(id){return D.decks.find(d=>d.id===id)||null}
EXTRACT_TFT
const inv1={bow:1,glove:1}; // 곡궁+장갑
const can1=b069Craftable(inv1).map(i=>i.n);
console.log(JSON.stringify({
  can1, nearCount:b069Near({bf:1}).length,
  canBF2:b069Craftable({bf:2}).map(i=>i.n),
  missSame:b069Missing(D.items.find(i=>i.n==='죽음의 검'),{bf:1}),
  empty:b069Craftable({}).length, total36:D.items.length, decks:D.decks.length,
}));
"""
start = tft.index("function b069Need"); end = tft.index("function b069Total")
extract = tft[start:end]
# b069Craftable/Near 포함 구간인지 확인
assert "b069Craftable" in extract and "b069Near" in extract
script = js.replace("DATA", json.dumps(data)).replace("EXTRACT_TFT", extract)
out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
ck("node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("곡궁+장갑 → 최후의 속삭임", r["can1"] == ["최후의 속삭임"])
    ck("대검x2 → 죽음의 검", r["canBF2"] == ["죽음의 검"])
    ck("같은 재료 2개 필요 계산", r["missSame"] == ["bf"])
    ck("빈 인벤토리 완성템 0", r["empty"] == 0)
    ck("완성템 36·덱 11 유지", r["total36"] == 36 and r["decks"] == 11)
    ck("대검 1개면 하나만 더 후보 존재", r["nearCount"] >= 8)

# LoL 스트립 순수 로직
s2 = lol.index("function b069FavStripIds"); e2 = lol.index("function b069RenderFavStrip")
pool = [c["id"] for c in loldata["champs"]]
script2 = lol[s2:e2] + f"""
console.log(JSON.stringify(b069FavStripIds(['Ashe','NotInPool','Brand'],['Brand','Lux'],{json.dumps(pool)})));
"""
out2 = subprocess.run(["node", "-e", script2], capture_output=True, text=True)
ck("lol 스트립 로직 실행", out2.returncode == 0)
if out2.returncode == 0:
    ck("풀 밖 제외·즐겨찾기 우선·중복 제거", json.loads(out2.stdout.strip()) == ["Ashe", "Brand", "Lux"])
ck("lol 상세 풀 24명 유지", len(pool) == 24)

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
