"""073-D 명조/원신/스타레일 — 참고 플랫폼 장점 정제 테스트.

Prydwen 티어 행 뷰·같은 역할 대안, Game8/Prydwen 도감 무기종 facet(명조/원신,
스타레일은 운명 facet 기보유), HoYoLAB 보유 현황 요약, 위키식 추천 파티 상호링크.
기존 데이터 재배열만, 새 수치 없음. 단계 표기(명조 개막 전·스타레일 확인 전)는 불변.
"""
import json
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
passed = 0


def check(cond, msg):
    global passed
    assert cond, msg
    passed += 1


def extract_fn(src, name):
    i = src.index(f"function {name}(")
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError(name)


SRC = {g: (ROOT / f"site/extra/{g}/index.html").read_text(encoding="utf-8")
       for g in ("wuwa", "genshin", "starrail")}

for name, s in SRC.items():
    # 티어표 뷰 토글·컨테이너·저장
    check('data-view="card"' in s and 'data-view="tier"' in s, f"{name} view toggle")
    check('id="tier-board-073" data-073d="tierboard"' in s, f"{name} tier board")
    check('d66Save("view", view073)' in s and 'd66Load("view", "card")' in s, f"{name} view persist")
    check("grid.hidden = on" in s and "board.hidden = !(on && list.length)" in s, f"{name} view switch")
    check("현재 필터 결과" in s and "티어 기준은 위 도감 표기와 같습니다" in s, f"{name} tier basis honest")
    # 보유 요약
    check('id="owned-summary-073" data-073d="owned"' in s, f"{name} owned box")
    check("미보유 최상위(T0·T0.5)" in s and "없음</span>" in s, f"{name} owned summary copy")
    check("render073(list);" in s, f"{name} render hook")
    # 상세 대안 + 추천 파티 상호링크
    check('data-073d="alt"' in s and "같은 역할 대안" in s, f"{name} alt block")
    check("html += altBlock073(c);" in s, f"{name} alt wired")
    check("return teamChip073(n, i);" in s, f"{name} team chips linked")
    check("window.__073D__" in s, f"{name} hook exposed")
    # 글자 하한: 073-D CSS 블록 안 font-size 전부 11.5px 이상
    css = s[s.index("/* ===== 073-D"):s.index("</style>")]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    check(sizes and min(sizes) >= 11.5, f"{name} font floor {sizes}")
    # 단계 표기 불변 (개막 단정 금지 유지)
    check('data-072d="steps"' in s, f"{name} stepper intact")

check('<li data-step="after">확인 전</li>' in SRC["starrail"], "sr still 확인 전")
check('<li data-step="before">개막 전</li>' in SRC["wuwa"], "wu still 개막 전")

# 무기종 facet: 명조/원신만 (스타레일은 운명 facet 기보유)
for name in ("wuwa", "genshin"):
    s = SRC[name]
    check('id="filter-wp" data-073d="wp"' in s, f"{name} wp row")
    check(s.count('wp: "all"') == 2, f"{name} wp state init+reset")
    check('key === "wp" ? "filter-wp"' in s, f"{name} wp setFilter box")
    check('exceptKey !== "wp" && state.wp && state.wp !== "all" && c.wp !== state.wp' in s, f"{name} wp facet match")
    check('if (state.wp && state.wp !== "all" && c.wp !== state.wp) return false;' in s, f"{name} wp visible match")
    check('wp: "filter-wp"' in s, f"{name} wp facet counts box")
    check('{ key: "wp", label: "무기 "' in s, f"{name} wp applied chip")
    check('facetCount069("wp", val)' in s, f"{name} wp facet count")
    check('data-built' in s, f"{name} wp chips built once (focus preserved)")
check('id="filter-wp"' not in SRC["starrail"] and 'id="filter-path"' in SRC["starrail"],
      "sr keeps path facet, no wp row")

# 순수 함수 실제 실행 (3허브 동일 로직)
HARNESS = """
var ROSTER = [
  {id:"a",ko:"가",role:"dps",tier:"T0"}, {id:"b",ko:"나",role:"dps",tier:"T0.5"},
  {id:"c",ko:"다",role:"sup",tier:"T0"}, {id:"d",ko:"라",role:"dps",tier:"T2"},
  {id:"e",ko:"마",role:"sup",tier:"T1"}];
var TIER_VAL = {"T0":6,"T0.5":5.5,"T1":5,"T2":4};
function esc(s){return String(s);}
__FNS__
var rows = tierRows073(ROSTER, ["T0","T0.5","T1","T1.5","T2"]);
var sum = ownedSummary073(ROSTER, {a:true,c:true}, ["dps","sup","sub"]);
var sum0 = ownedSummary073(ROSTER, {}, ["dps","sup"]);
var alt = altChars073(ROSTER, ROSTER[3], TIER_VAL, 4);
console.log(JSON.stringify({
  rows: rows.map(function(r){return [r.tier, r.chars.map(function(c){return c.id;})];}),
  sum: {total:sum.total, owned:sum.owned, byRole:sum.byRole,
        missingTop:sum.missingTop.map(function(c){return c.id;})},
  sum0owned: sum0.owned,
  alt: alt.map(function(c){return c.id;}),
  teamKnown: teamChip073("가", 0), teamUnknown: teamChip073("없는이름", 1)
}));
"""
for name, s in SRC.items():
    fns = "\n".join(extract_fn(s, f) for f in
                    ("tierRows073", "ownedSummary073", "altChars073", "teamChip073"))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(HARNESS.replace("__FNS__", fns))
        fn = f.name
    out = subprocess.run(["node", fn], capture_output=True, text=True)
    check(out.returncode == 0, f"{name} node harness {out.stderr[:200]}")
    r = json.loads(out.stdout)
    check(r["rows"] == [["T0", ["a", "c"]], ["T0.5", ["b"]], ["T1", ["e"]], ["T2", ["d"]]],
          f"{name} tier rows skip empty {r['rows']}")
    check(r["sum"] == {"total": 5, "owned": 2, "byRole": {"dps": 1, "sup": 1, "sub": 0},
                       "missingTop": ["b"]}, f"{name} owned summary {r['sum']}")
    check(r["sum0owned"] == 0, f"{name} owned empty")
    check(r["alt"] == ["a", "b"], f"{name} alt same-role tier order, self excluded {r['alt']}")
    check('onclick="openChar(\'a\')"' in r["teamKnown"] and "first" in r["teamKnown"],
          f"{name} team known linked")
    check(r["teamUnknown"] == '<span class="">없는이름</span>', f"{name} team unknown static")

print(f"{passed} passed")
