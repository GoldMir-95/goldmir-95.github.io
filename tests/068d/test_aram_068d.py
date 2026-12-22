#!/usr/bin/env python3
"""068-D 증바람 첫 화면 핵심화 검증 (오프라인).

흐름 스트립·선택 챔피언 빌드/증강 패널·팀 조합 진단 개선·리롤 판단 카드·
역할군 필터/검색 UX가 증바람 탭 첫 화면에 있고, 수치는 기존 lol-data
편집 데이터에서만 도출되며 11.5px 하한·모바일 오버플로 규칙을 지키는지 확인.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


D = json.loads(re.search(r'<script id="lol-data"[^>]*>(.*?)</script>', HTML, re.S).group(1))
champs, augs = D["champs"], D["augments"]
aug_names = {a["name"] for a in augs}
roles = []
for c in champs:
    if c["role"] not in roles:
        roles.append(c["role"])

# --- 마커: 각 1회, 증바람 탭 내부, 순서 (흐름 → 선택 → 패널 → 비교기 → 티어표 → 팀) ---
mayhem = HTML.find('id="view-mayhem"')
roster = HTML.find('id="view-roster"')
check("증바람 탭 구간", 0 < mayhem < roster)
order = ["flow", "champ-flow", "team"]
pos = []
for key in order:
    marker = f'data-068d="{key}"'
    check(f"마커 {key} 1회", HTML.count(marker) == 1)
    i = HTML.find(marker)
    check(f"마커 {key} 증바람 탭 내부", mayhem < i < roster)
    pos.append(i)
check("섹션 순서", pos == sorted(pos))
check("흐름이 챔피언 선택보다 앞", pos[0] < HTML.find('id="champ-grid"'))
check("패널이 비교기보다 앞", pos[1] < HTML.find('class="card cmp-card"'))
check("팀 카드가 티어표 뒤", pos[2] > HTML.find('id="tier-rows"'))
seg = HTML[pos[0]:roster]

# --- (1) 흐름 스트립 ---
for needle in ("챔피언 선택", "추천 빌드 · 증강 3택", "팀 조합 · 리롤 판단",
               'id="d068-step-pick"', 'id="d068-step-build"', 'id="d068-step-team"',
               "d068Jump('d068-anchor-pick')", "d068Jump('d068-anchor-build')",
               "d068Jump('d068-anchor-team')", "d068RenderSteps"):
    check(f"흐름 {needle}", needle in HTML)

# --- (2) 선택 챔피언 → 빌드/증강 패널 ---
for needle in ("선택 챔피언 · 추천 빌드와 증강", 'id="d068-flow"', "d068RenderFlow",
               "추천 증강 TOP 3", "추천 빌드 방향", "시작 아이템",
               "상세 빌드 · 룬 · 카운터", "팀 조합에 넣기", "d068UseAug",
               "편집 추천 · 실경기 표본 없음"):
    check(f"패널 {needle}", needle in HTML)
check("render()에서 패널·리롤 갱신", "d068RenderFlow();\n    d068RenderSteps();\n    d068RenderReroll();" in HTML)
# 패널 데이터 전제: 전 챔피언 빌드 3방향·추천 증강 실존·역할 방향 문구
for c in champs:
    check(f"{c['name']} 빌드 3방향", set(c["builds"]) >= {"base", "jewel", "haste"})
    top = sorted(c["augScores"].items(), key=lambda kv: -kv[1])[:3]
    check(f"{c['name']} TOP3 증강 실존", len(top) == 3 and all(n in aug_names for n, _ in top))
    check(f"{c['name']} 역할 방향 문구", f"'{c['role']}':" in HTML)

# --- (3) 팀 조합 진단 개선 ---
for needle in ('id="d068-team-champs"', 'id="d068-team-diag"', 'id="d068-team-count"',
               "d068DiagHtml", "d068Candidates", "후보(편집 순)",
               "d068RenderTeamSide", "d068AddPickToTeam", "선택 챔피언 넣기"):
    check(f"팀진단 {needle}", needle in HTML)
check("가이드·첫 화면 진단 공용", HTML.count("diag.innerHTML = d068DiagHtml();") == 2
      and "if (diag) diag.innerHTML = d068DiagHtml();" in HTML)
check("팀 상태 공유(b067Team)", "d068RenderTeamSide();" in HTML)
# 부족 축 후보가 실제로 존재하는지 역할 기준으로 재계산
axes = re.findall(r"\{ key: '(\w+)', label: '([^']+)', roles: \[([^\]]*)\]", HTML)
check("진단 축 4개", len(axes) == 4, str(axes))
for key, label, role_src in axes:
    axis_roles = re.findall(r"'([^']+)'", role_src)
    cand = [c for c in champs if c["role"] in axis_roles]
    check(f"축 {label} 후보 존재", len(cand) >= 2, str(axis_roles))

# --- (4) 리롤 판단 카드 ---
for needle in ("리롤 판단 카드", 'id="d068-reroll"', "d068RenderReroll",
               "유지 추천", "벤치 확인 → 그래도 겹치면 리롤", "벤치부터 확인",
               "손에 익은 챔피언", "처음 잡는 챔피언", "d068SetFamiliar",
               "편집 판단 · 실경기 승률 예측 아님",
               "팀에 없는 역할(앞줄·지속딜·유틸)부터 확인"):
    check(f"리롤 {needle}", needle in HTML)
check("유일 담당 판정", "유일한" in HTML and "sole" in HTML)
check("역할 겹침 판정", "sameRole >= 3" in HTML)

# --- (5) 검색/필터 UX: 역할군 필터 + 검색 지우기 + 해시 ---
for needle in ('id="role-filters"', "ROLE_FILTERS", "ROLE_SLUG", "역할군 필터",
               "state.role === '전체' || c.role === state.role",
               "'role-' + ROLE_SLUG[state.role]", "key === 'role'",
               'id="champ-q-clear"', "clearChampSearch", "챔피언 검색 지우기"):
    check(f"필터 {needle}", needle in HTML)
role_filters = re.search(r"ROLE_FILTERS = \[([^\]]*)\]", HTML).group(1)
check("역할 필터 = 실제 역할군", re.findall(r"'([^']+)'", role_filters) == ["전체"] + roles,
      role_filters)
check("setRole이 그리드·티어표 동시 갱신", "function setRole(r) { state.role" in HTML
      and "refreshChampViews(); }" in HTML)
check("필터 초기화 역할 포함 (074-B 포지션 필터 제거)", "state.role = '전체'; state.tierF = '전체'" in HTML and "state.pos" not in HTML)

# --- 수치 날조 방지: 신규 정적 구간에 %·승률 주장 없음 ---
new_cards = HTML[pos[0]:HTML.find('id="d068-anchor-pick"')] + HTML[pos[1]:HTML.find('class="card cmp-card"')] + HTML[pos[2]:roster]
static_seg = re.sub(r"<script.*?</script>", "", new_cards, flags=re.S)
check("신규 구간 % 없음", "%" not in static_seg)
check("승률 주장 없음", "승률" not in static_seg.replace("실경기 승률 예측이 아니며", ""))

# --- CSS: 11.5px 하한 + 모바일 오버플로 방지 ---
css = re.search(r"/\* 068-D 증바람 첫 화면 핵심화.*?\n(.*?)\n</style>", HTML, re.S)
check("068-D CSS 존재", bool(css))
if css:
    sizes = [float(v) for v in re.findall(r"font-size:\s*([\d.]+)px", css.group(1))]
    check("글자 하한 11.5px", sizes and min(sizes) >= 11.5, str(sizes))
    check("그리드 minmax(min(...))", "minmax(min(260px,100%),1fr)" in css.group(1)
          and "minmax(min(300px,100%),1fr)" in css.group(1))
    check("flex-wrap", "flex-wrap:wrap" in css.group(1))
    check("min-width:0", "min-width:0" in css.group(1))
    check("overflow-wrap", "overflow-wrap:anywhere" in css.group(1))
    check("터치 44px", "min-height:44px" in css.group(1))

# --- 구조 균형 ---
check("div 균형", HTML.count("<div") == HTML.count("</div>"),
      f"{HTML.count('<div')} vs {HTML.count('</div>')}")
check("section 균형", HTML.count("<section") == HTML.count("</section>"))

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
