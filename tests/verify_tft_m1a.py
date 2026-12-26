"""M1-A TFT: 조합표 분리 준비 · 보유 재료 역검색 · 공유 해시 · 데이터 기준 검증.

Run: python3 tests/verify_tft_m1a.py   (node 필요 — 페이지 JS를 DOM 스텁으로 실제 실행)
"""
import itertools
import json
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
page = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
data = json.loads(page.split('<script id="tft-data" type="application/json">')[1].split("</script>")[0])

# --- 4) 패치·데이터 기준: 표시 문구와 데이터 일치, 근거 없는 수치 없음 ---
patch = data["patch"]
assert patch == {"currentVersion": "19.2", "sampleVersion": "19.2",
                 "since": "2026-12-15", "checked": "2026-12-26"}, patch
assert len(data["decks"]) == 11 and len(data["items"]) == 36 and len(data["components"]) == 8
assert "덱 11종" in page and "2026-12-26 확인 · 분석 보드 4,272,632개" in page  # 126-B 슬림 헤드 메타 + 126-A 동기화
assert "메타 덱 <b>9</b>종" not in page  # 과거 요약줄 오류 재발 방지
assert "증강 티어 19.1" in page and 'data-m1a="data-basis"' in page
comps = [c["k"] for c in data["components"]]
pairs = {tuple(sorted((i["a"], i["b"]))) for i in data["items"]}
assert pairs == {tuple(sorted(x)) for x in itertools.combinations_with_replacement(comps, 2)}  # 36조합 완전
names = {i["n"] for i in data["items"]}
assert len({i["i"] for i in data["items"]}) == 36  # 아이템 slug 유일(독립 주소 후보)
for d in data["decks"]:
    # 126-A: 표본은 OP.GG 게임 수("122,381판")로 표기 — 모든 덱에 숫자+판 형식이 있어야 한다
    assert re.fullmatch(r"[\d,]+판", d["stats"]["games"]), (d["id"], d["stats"]["games"])
    for u in d["units"]:
        for n in u["items"] + u.get("itemAlt", []):
            assert n in names, (d["id"], n)

# --- 1) 분리 가능한 섹션 구성(독립 주소는 만들지 않음) ---
for sec in ("calculator", "matrix", "reverse-search", "item-search"):
    assert f'data-m1a-section="{sec}"' in page, sec
for anchor in ("m1a-calc", "m1a-matrix-card", "m1a-inv-card", "m1a-item-list"):
    assert f'id="{anchor}"' in page, anchor

# --- 3) 공유 해시에 개인 저장/식별 정보 금지 (m1a 블록 정적 검사) ---
m1a = page.split("M1-A: 조합표 매트릭스")[1].split("탭 · 테마")[0]
for banned in ("localStorage", "deck-fav", "deck-recent", "nexa:tft:theme", "fav=", "recent="):
    assert banned not in m1a, banned

# --- JS 실제 실행 (node + DOM 스텁) ---
main_js = None
for block in re.findall(r"<script>(.*?)</script>", page, re.S):
    if "tft-data" in block and "(function" in block:
        main_js = block
assert main_js
harness = r"""
const fs=require('fs');
const DATA=fs.readFileSync(process.argv[2],'utf8');
const HASH=process.argv[3];
let registry={}, clipboard=[], store={};
function mkEl(id){ const el={id:id||'',value:'',textContent:'',hidden:false,style:{},dataset:{},
  children:[],classList:{add(){},remove(){},toggle(){},contains(){return false}},
  setAttribute(k,v){el['attr_'+k]=v},getAttribute(k){return el['attr_'+k]??null},
  addEventListener(){},appendChild(c){el.children.push(c);return c},removeChild(){},
  querySelector(){return null},querySelectorAll(){return[]},scrollIntoView(){},focus(){},select(){}};
  Object.defineProperty(el,'innerHTML',{get(){return el._h||''},set(v){el._h=v}});
  if(id)registry[id]=el; return el; }
global.document={documentElement:{dataset:{theme:'light'}},body:mkEl('body'),
  getElementById(id){return registry[id]||mkEl(id)},
  querySelector(){return null},querySelectorAll(){return[]},
  addEventListener(){},createElement(){return mkEl('')}};
registry['tft-data']=mkEl('tft-data'); registry['tft-data'].textContent=DATA;
global.window=global; global.innerWidth=1280; global.scrollY=0;
global.addEventListener=()=>{}; global.scrollTo=()=>{};
global.location={hash:HASH,href:'https://example.test/tft/'+HASH};
global.history={replaceState(a,b,u){global.location.hash=u},pushState(a,b,u){global.location.hash=u},back(){}};
global.localStorage={getItem(k){return store[k]??null},setItem(k,v){store[k]=v}};
Object.defineProperty(global,'navigator',{value:{clipboard:{writeText(t){clipboard.push(t);return Promise.resolve()}}},configurable:true});
global.NXS={portrait(o){return '<span>'+o.name+'</span>'},media(o){return '<img alt="">'}};
eval(fs.readFileSync(process.argv[4],'utf8'));
const btn={textContent:'링크 복사'};
if(global.m1aShareCalc)global.m1aShareCalc(btn);
if(global.m1aShareInv)global.m1aShareInv(btn);
if(global.m1aShareCompare)global.m1aShareCompare(btn);
setTimeout(()=>{ console.log(JSON.stringify({
  calc:registry['calc-out']?registry['calc-out'].innerHTML:'',
  matrix:registry['m1a-matrix']?registry['m1a-matrix'].innerHTML:'',
  inv:registry['b069-inv-out']?registry['b069-inv-out'].innerHTML:'',
  modal:registry['modal-box']?registry['modal-box'].innerHTML:'',
  compare:registry['deck-compare']?registry['deck-compare'].innerHTML:'',
  clipboard:clipboard, store:Object.keys(store), hash:global.location.hash}));
},50);
"""
def run(hash_):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (td / "main.js").write_text(main_js, encoding="utf-8")
        (td / "harness.js").write_text(harness, encoding="utf-8")
        out = subprocess.run(["node", str(td / "harness.js"), str(td / "data.json"), hash_, str(td / "main.js")],
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout.strip().splitlines()[-1])

# 조합 공유 해시 → 계산기·매트릭스 반영
r = run("#tab-items&a=bf&b=bow")
assert "거인 학살자" in r["calc"], r["calc"][:200]
assert r["matrix"].count("data-m1a-a=") == 64 and "is-on" in r["matrix"]
assert any(c.endswith("#tab-items&a=bf&b=bow") for c in r["clipboard"]), r["clipboard"]
assert all("fav" not in c and "recent" not in c and "theme" not in c for c in r["clipboard"])

# 보유 재료 공유 해시 → 역검색 반영, 기기 저장본은 덮지 않음, 덱 이름 정상 표기
r = run("#tab-items&inv=bow1.glove1")
assert "최후의 속삭임" in r["inv"] and "[object Object]" not in r["inv"]
assert "공유 링크에서 불러온" in r["inv"]
assert "nexa:tft:inv:v1" not in r["store"], r["store"]
assert any("inv=bow1.glove1" in c for c in r["clipboard"]), r["clipboard"]

# 동시 제작안 + 덱 적합도 + 하나 더 열림
r = run("#tab-items&inv=bf2.bow2.glove2.tear1")
assert "동시에 만들면" in r["inv"] and "바로 닿는 메타 덱" in r["inv"], r["inv"][:400]
assert "열림" in r["inv"]

# 덱 + 비교 공유 해시 (기존 #deck- 호환)
r = run("#deck-ashe&cmp=jhin.kayle")
assert "전쟁기계 애쉬" in r["modal"]
assert "덱 비교" in r["compare"] and any("cmp=jhin.kayle" in c for c in r["clipboard"]), r["clipboard"]

# 아이템 딥링크 + 기존 탭 해시 호환
r = run("#item-tft_item_deathblade")
assert "죽음의 검" in r["calc"]
r = run("#tab-items")
assert r["matrix"].count("data-m1a-a=") == 64
r = run("")
assert "거인 학살자" not in r["calc"]  # 기본 진입은 재료 미선택

print("verify_tft_m1a: OK (data basis, sections, share hash, reverse search, matrix)")
