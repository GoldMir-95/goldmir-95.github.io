"""069-D 명조/원신/스타레일 UI/UX 최적화 테스트.

- 공통: 적용 조건 요약·개별 해제, 필터 행 라벨 복원, 빠른 진입 파티 배지,
  (명조/원신) 칩 건수 facet·빈 결과 회복·결과 수 라이브 영역
- 명조 4.0 개막 준비: 점검 전/점검 중/개막 후 단계 전환 + 개막 체크리스트
- 원신 7.3 전반→후반, 스타레일 4.7→4.8(공식 미공지 표기 유지) 단계 전환
"""
import pathlib, re, subprocess, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HUBS = {"wuwa": "wu", "genshin": "gi", "starrail": "sr"}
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

for hub, p in HUBS.items():
    s = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
    check(s.count("069-D") >= 3, f"{hub} 069-D markers")
    check('data-069d="applied"' in s and 'id="applied-069"' in s, f"{hub} applied row")
    check("renderApplied069(list.length)" in s, f"{hub} applied hook")
    check("clearCondition069" in s and "condList069" in s, f"{hub} cond clear")
    check('id="quick-party-count"' in s and "syncQuickParty069();" in s, f"{hub} party badge")
    check('aria-label="' in s and 'id="roster-q" aria-label=' in s, f"{hub} search aria")
    check('id="roster-reset"' in s, f"{hub} reset id (focus target)")
    check('data-069d="phase"' in s and 'id="phase-tag-top"' in s, f"{hub} phase tag")
    check("function phase069(" in s and "renderPhase069(now)" in s, f"{hub} phase js")
    # 필터 행 라벨이 renderFilterChips innerHTML에 포함돼 지워지지 않는다
    for label in (["속성", "역할", "티어", "등급"] if hub != "genshin" else ["원소", "역할", "티어", "등급"]):
        check(f'<span class="{p}-flabel">{label}</span>' in s, f"{hub} flabel {label}")
    if hub == "starrail":
        check('<span class="sr-flabel">운명</span>' in s, "sr flabel path")
    # d69 CSS 글자 하한 11.5px
    css = s[s.index("/* 069-D"):s.index("</style>")]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    check(sizes and min(sizes) >= 11.5, f"{hub} d69 font floor {sizes}")
    check("min-height: 36px" in css, f"{hub} d69 touch target")
    if hub != "starrail":
        check('data-069d="empty"' in s and 'id="roster-empty-conds"' in s, f"{hub} empty recovery")
        check('id="roster-empty-clear"' in s and 'id="roster-empty-reset"' in s, f"{hub} empty actions")
        check("updateFilterCounts069();" in s and "facetCount069" in s, f"{hub} facet counts")
        check('id="roster-shown" role="status" aria-live="polite"' in s, f"{hub} shown live")
        check("칩 숫자는 검색어와 다른 조건을 유지했을 때" in s, f"{hub} facet note")

wu = (ROOT / "site/extra/wuwa/index.html").read_text(encoding="utf-8")
check('data-069d="checklist"' in wu and wu.count("data-check=") == 4, "wu checklist 4 items")
check("wu_40check_v1" in wu and "toggleCheck069" in wu and "syncCheck069();" in wu, "wu checklist persist")
check("점검 보상(별의 소리 300·결정 용제 2) 대상" in wu, "wu checklist reward fact")
check("티어·육성은 3.8 기준 · 4.0 데이터 갱신 전" in wu, "wu open honesty (not claiming 4.0 data)")
check('"점검 중"' in wu and '"개막됨"' in wu, "wu countdown past labels")
gi = (ROOT / "site/extra/genshin/index.html").read_text(encoding="utf-8")
check("7.3 후반 기원 · 1/5~1/26" in gi and "니콜 · 바르카 복각" in gi, "gi p2 labels")
check("티어·육성은 7.2 기준 · 갱신 전" in gi, "gi after honesty")
sr = (ROOT / "site/extra/starrail/index.html").read_text(encoding="utf-8")
check("4.8 예정 시각 지남 · 공식 확인 전" in sr, "sr after: no unconfirmed opening claim")
check("공략 기준 4.7 · 4.8 데이터 갱신 전" in sr, "sr after honesty")
check('id="hero-phase-label">4.8 예상까지<' in sr, "sr hero timer label clarified")

# ---- node 실행: 단계 경계 + 조건 목록 + facet 건수 ----
harness_parts = []
for hub in HUBS:
    s = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
    harness_parts.append((hub, extract_fn(s, "phase069").replace("function phase069(", f"function phase_{hub}("), extract_fn(s, "condList069"),
                          extract_fn(s, "facetCount069") if hub != "starrail" else "",
                          extract_fn(s, "matchesState069") if hub != "starrail" else ""))

js = r"""
function T(iso) { return new Date(iso).getTime(); }
var EL = { fusion: { ko: "용융" }, pyro: { ko: "불" }, fire: { ko: "화염" } };
var ROLE = { dps: { ko: "메인 딜러" } };
var PATH = { hunt: { ko: "수렵" } };
function assertEq(got, want, msg) {
  if (got !== want) { console.error("FAIL " + msg + ": " + got + " != " + want); process.exit(1); }
}
"""
# 명조
js += "var PHASE_END=T('2026-12-22T05:00:00+09:00'), V40=T('2026-12-22T12:00:00+09:00');\n"
js += harness_parts[0][1] + "\n"
js += r"""
assertEq(phase_wuwa(T('2026-12-21T18:45:00+09:00')).key, 'before', 'wu before');
assertEq(phase_wuwa(T('2026-12-22T04:59:59+09:00')).key, 'before', 'wu before edge');
assertEq(phase_wuwa(T('2026-12-22T05:00:00+09:00')).key, 'maint', 'wu maint start');
assertEq(phase_wuwa(T('2026-12-22T11:59:59+09:00')).key, 'maint', 'wu maint edge');
assertEq(phase_wuwa(T('2026-12-22T12:00:00+09:00')).key, 'open', 'wu open');
assertEq(phase_wuwa(T('2026-12-25T00:00:00+09:00')).sub.indexOf('3.8 기준') >= 0, true, 'wu open sub');
"""
# 원신
js += "var P1_END=T('2027-01-05T18:59:00+09:00'), P2_START=T('2027-01-05T19:00:00+09:00'), P2_END=T('2027-01-26T15:59:00+09:00');\n"
js += harness_parts[1][1] + "\n"
js += r"""
assertEq(phase_genshin(T('2026-12-21T18:45:00+09:00')).key, 'p1', 'gi p1');
assertEq(phase_genshin(T('2027-01-05T18:59:30+09:00')).key, 'gap', 'gi gap');
assertEq(phase_genshin(T('2027-01-05T19:00:00+09:00')).key, 'p2', 'gi p2');
assertEq(phase_genshin(T('2027-01-26T15:59:00+09:00')).key, 'after', 'gi after');
assertEq(phase_genshin(T('2027-01-10T00:00:00+09:00')).main, '니콜 · 바르카 복각', 'gi p2 main');
"""
# 스타레일
js += "var BANNER_END=T('2026-12-22T16:00:00+09:00'), PATCH_END=T('2026-12-23T07:00:00+09:00');\n"
js += harness_parts[2][1] + "\n"
js += r"""
assertEq(phase_starrail(T('2026-12-21T18:45:00+09:00')).key, 'banner', 'sr banner');
assertEq(phase_starrail(T('2026-12-22T20:00:00+09:00')).key, 'wait', 'sr wait');
assertEq(phase_starrail(T('2026-12-23T07:00:00+09:00')).key, 'after', 'sr after');
assertEq(phase_starrail(T('2026-12-24T00:00:00+09:00')).top.indexOf('공식 확인 전') >= 0, true, 'sr after top');
"""
# 조건 목록 (명조판) + facet (명조판)
js += r"""
var state = { q: '안나', el: 'fusion', role: 'dps', tier: 'T0', rar: '5', ownedOnly: true };
var ownedSet = { a: true };
function matches(c, q) { return !q || c.ko.indexOf(q) >= 0; }
var ROSTER = [
  { id: 'a', ko: '안나가', el: 'fusion', role: 'dps', tier: 'T0', r: 5 },
  { id: 'b', ko: '안나나', el: 'fusion', role: 'sub', tier: 'T1', r: 4 },
  { id: 'c', ko: '다른이', el: 'aero', role: 'dps', tier: 'T0', r: 5 }
];
"""
js += harness_parts[0][2] + "\n" + harness_parts[0][4] + "\n" + harness_parts[0][3] + "\n"
js += r"""
var conds = condList069();
assertEq(conds.length, 6, 'cond count');
assertEq(conds.map(function(c){return c.key;}).join(','), 'q,el,role,tier,rar,ownedOnly', 'cond keys');
assertEq(conds[1].label, '속성 용융', 'cond el label');
state = { q: '', el: 'all', role: 'all', tier: 'all', rar: 'all', ownedOnly: false };
assertEq(condList069().length, 0, 'cond empty');
/* facet: role=dps 유지 시 el=fusion 결과는 a만 1, el 전체는 a,c 2 */
state = { q: '', el: 'all', role: 'dps', tier: 'all', rar: 'all', ownedOnly: false };
assertEq(facetCount069('el', 'fusion'), 1, 'facet el fusion under dps');
assertEq(facetCount069('el', 'all'), 2, 'facet el all under dps');
assertEq(facetCount069('rar', '5'), 2, 'facet rar5 under dps');
state.ownedOnly = true;
assertEq(facetCount069('el', 'all'), 1, 'facet owned only');
console.log('HARNESS OK');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    name = f.name
r = subprocess.run(["node", name], capture_output=True, text=True)
check(r.returncode == 0 and "HARNESS OK" in r.stdout, f"node harness: {r.stdout} {r.stderr}")

print(f"{passed} passed, 0 failed")
