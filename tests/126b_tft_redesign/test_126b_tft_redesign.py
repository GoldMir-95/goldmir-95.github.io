"""126-B TFT 전면 리디자인: 슬림 컨트롤 바·다크 고밀도 테이블·행 아코디언 검증.

Run: python3 tests/126b_tft_redesign/test_126b_tft_redesign.py  (node 필요)
"""
import json
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
checks = 0

# 258-A: JS 실행 하네스(데이터 아님 · 모듈 로드 시 실행되지 않도록 상수로 분리).
HARNESS = r"""
const fs=require('fs');
const DATA=fs.readFileSync(process.argv[2],'utf8');
let registry={}, store={};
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
global.location={hash:'',href:'https://example.test/tft/'};
global.history={replaceState(a,b,u){global.location.hash=u},pushState(a,b,u){global.location.hash=u},back(){}};
global.localStorage={getItem(k){return store[k]??null},setItem(k,v){store[k]=v}};
Object.defineProperty(global,'navigator',{value:{clipboard:{writeText(){return Promise.resolve()}}},configurable:true});
global.NXS={portrait(o){return '<span class="'+o.cls+'" data-l="'+o.name.charAt(0)+'"></span>'},media(o){return '<img alt="">'}};
eval(fs.readFileSync(process.argv[3],'utf8'));
const out={};
out.rows=registry['deck-rows'].innerHTML;
out.head=registry['deck-head-stats'].innerHTML;
out.traitOptions=registry['trait-select'].innerHTML;
out.sum=registry['tft-sum'].textContent;
global.toggleDeckExpand('ashe');
out.expanded=registry['deck-rows'].innerHTML;
global.toggleDeckExpand('ashe');
out.collapsed=registry['deck-rows'].innerHTML;
global.setDeckQ('ㅇㅅ');
out.choseong=registry['deck-rows'].innerHTML;
global.setDeckQ('');
global.setDeckTrait('전쟁기계');
out.trait=registry['deck-rows'].innerHTML;
global.setDeckTrait('전체');
global.toggleCompare('ashe'); global.toggleCompare('jhin');
out.compare=registry['deck-compare'].innerHTML;
out.rowsAfterCompare=registry['deck-rows'].innerHTML;
console.log(JSON.stringify(out));
"""


def check(cond, msg):
    global checks
    checks += 1
    assert cond, msg


def main():
    global checks
    checks = 0
    page = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
    data = json.loads(page.split('<script id="tft-data" type="application/json">')[1].split("</script>")[0])

    # --- 정적: 히어로·우측 사이드바 제거, 슬림 바, 보존 항목 ---
    check('<aside class="nx-rail"' not in page, "우측 중복 사이드바 제거")
    check('id="strip-decks"' not in page and 'class="nx-lede"' not in page, "거대 히어로 제거")
    check('class="nx-strip tft-slimhead"' in page, "슬림 헤드")
    check('class="tft-controlbar"' in page and 'id="trait-select"' in page, "초슬림 컨트롤 바 + 특성 셀렉트")
    # 258-A 현행화: 허브 확인일·분석 보드 표본은 hub #tft-data 의 patch.checked 와 같은 날짜다(data-driven).
    checked = data["patch"]["checked"]
    check("패치 19.2" in page, "패치 배지 표기")
    check(re.search(r"분석 보드 [\d,]+개", page) is not None, "표본 수 표기(분석 보드 수)")
    check(f"{checked} 확인" in page, f"확인일 표기 {checked}")
    for tab in ("tab-decks", "tab-items", "tab-aug", "tab-guide"):
        check(f'id="{tab}"' in page, f"탭 보존 {tab}")
    for key in ("nexa:tft:theme", "nexa:tft:inv:v1", "nexa:tft:deck-fav:v1", "nexa:tft:deck-recent:v1"):
        check(key in page, f"localStorage 키 보존 {key}")
    # 경쟁 브랜드명 화면 표기 금지 (데이터 JSON·링크 href는 출처로 제외)
    visible = re.sub(r'<script id="tft-data".*?</script>', "", page, flags=re.S)
    visible = re.sub(r'href="[^"]*"', "", visible)
    for brand in ("OP.GG", "MetaTFT", "lolchess", "TFT Analytics"):
        check(brand.lower() not in visible.lower(), f"경쟁 브랜드 화면 표기 없음: {brand}")
    # 126-A 통합: 1등률·코스트 필드 채워짐 → 동적 열·코스트 테두리 표시 전제
    check(all(d["stats"].get("win") for d in data["decks"]), "win 데이터 11덱 전부 있음(126-A)")
    check(all(u.get("cost") for d in data["decks"] for u in d["units"]), "cost 데이터 전부 있음(126-A)")
    check("deckStatCols" in page and "d.stats.win" in page, "지표 열 데이터 기반 동적 구성")
    check("onerror=" in page and "this.parentNode.classList.add" in page and "is-broken" in page, "이미지 onerror 모노그램 폴백")
    check(".ico.cost-5.is-broken::before" in page, "코스트 컬러 모노그램 CSS")
    check("grid-template-columns:minmax(0,1fr)" in page and "tft-wide" in page, "와이드 단일 컬럼")
    check("background:#0e1017" in page, "다크 테이블 카드")

    # --- JS 실제 실행 (node + DOM 스텁) ---
    main_js = None
    for block in re.findall(r"<script>(.*?)</script>", page, re.S):
        if "tft-data" in block and "(function" in block:
            main_js = block
    check(main_js, "메인 JS 블록")

    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (td / "main.js").write_text(main_js, encoding="utf-8")
        (td / "harness.js").write_text(HARNESS, encoding="utf-8")
        proc = subprocess.run(["node", str(td / "harness.js"), str(td / "data.json"), str(td / "main.js")],
                              capture_output=True, text=True, timeout=60)
        check(proc.returncode == 0, proc.stderr)
        r = json.loads(proc.stdout.strip().splitlines()[-1])

    rows = r["rows"]
    check(rows.count('class="deck-wrap"') == 11, "덱 행 11개")
    check(rows.count('class="dk-tempo"') == 11, "운영 칩 행당 1개")
    check(rows.count('class="dk-syn"') == 11, "시너지 미니 행당 1개")
    check('class="tchips"' not in rows and "dk-meta" not in rows, "접힌 행 특성 텍스트 칩·장문 메타 제거")
    check("50골드 위 슬로우 롤" not in rows, "접힌 행 레벨링 장문 제거")
    check(rows.count('class="dk-expand"') == 11 and rows.count('aria-expanded="false"') == 11, "펼치기 버튼")
    check(rows.count('class="dk-cmp"') == 11, "비교 버튼 보존")
    slots = rows.count('class="dk-item"') + rows.count('class="dk-slot-empty"')
    check(slots == 33, f"캐리 아이템 3슬롯×11 (실제 {slots})")
    for wrap in rows.split('class="deck-wrap"')[1:]:
        n = wrap.count('class="dk-unit"') + wrap.count('class="dk-unit is-carry"')
        check(6 <= n <= 8, f"유닛 초상화 6~8개 (실제 {n})")
    check("★3" in rows, "3성 별표")
    check("onerror=" in rows and "is-broken" in rows, "초상화 onerror 폴백 렌더")
    # 지표: 헤더-행 일치, 126-A 1등률 표시, 순서 평균·픽률·1등·순방
    check(r["head"] == "<span>평균 등수</span><span>픽률</span><span>1등</span><span>순방</span>", f"헤더 지표 {r['head']}")
    check("1등" in rows, "1등률 행 표시(126-A)")
    first = rows.split('class="dk-stats"')[1]
    check(first.index("평균 등수") < first.index("픽률") < first.index("순방"), "지표 순서")
    check("특성 전체 (11)" in r["traitOptions"], "특성 셀렉트 옵션")
    # 258-A 현행화: 슬림 헤드 메타 갱신 — 확인일은 hub patch.checked, 표본 수는 페이지 표기값과 일치.
    check(f"{checked} 확인" in r["sum"], f"슬림 헤드 확인일 {checked}")
    m_boards = re.search(r"분석 보드 ([\d,]+)개", r["sum"])
    check(m_boards is not None and m_boards.group(0) in page, "슬림 헤드 표본 수가 허브 표기와 일치")
    # 아코디언
    exp = r["expanded"]
    check('id="deck-panel-ashe"' in exp and 'aria-expanded="true"' in exp, "아코디언 열림")
    check(exp.count('class="bcell') == 28, "4×7 배치 보드 28칸")
    check("빌드업 · 레벨링" in exp and "dp-timeline" in exp, "빌드업·레벨링 타임라인 칩")
    check("아이템 · 초밥 우선순위" in exp, "초밥 우선순위 섹션")
    check("최종 배치 4×7" in exp and "openDeck('ashe')" in exp, "배치 + 상세 모달 연결 보존")
    check('id="deck-panel-ashe"' not in r["collapsed"], "아코디언 다시 접힘")
    # 검색·필터·비교 보존
    check('data-id="ashe"' in r["choseong"] and r["choseong"].count('class="deck-wrap"') < 11, "초성 검색 ㅇㅅ")
    check(0 < r["trait"].count('class="deck-wrap"') < 11, "특성 필터 동작")
    check("덱 비교" in r["compare"] and "비교 중" in r["rowsAfterCompare"], "비교 보존")

    print(f"126b_tft_redesign: OK ({checks} checks)")


def test_126b_tft_redesign():
    """pytest 수집용 래퍼 — 본문은 main() 하나(258-A)."""
    main()


if __name__ == "__main__":
    main()
