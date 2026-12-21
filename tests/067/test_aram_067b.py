#!/usr/bin/env python3
"""067-B 증바람 전용 보완 검증 (오프라인).

역할군 카드·리롤/벤치·초중후반 운영·팀 조합 체크·등급 원칙이
가이드 탭에 있고, 수치는 기존 lol-data에서 도출되며, 편집 추천 표기와
11.5px 하한·모바일 오버플로 방지 규칙을 지키는지 확인한다.
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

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


# --- 데이터 ---
m = re.search(r'<script id="lol-data"[^>]*>(.*?)</script>', HTML, re.S)
check("lol-data 존재", bool(m))
D = json.loads(m.group(1))
champs, augs = D["champs"], D["augments"]
roles = []
for c in champs:
    if c["role"] not in roles:
        roles.append(c["role"])
# 067 통합: 067-A 24명 확장으로 카타리나(암살자)가 들어와 역할군 6종
check("역할군 6종(067-A 24명)", roles == ["원딜", "메이지", "탱커", "전사", "서포터", "암살자"], str(roles))
grade_counts = {}
for a in augs:
    grade_counts[a["grade"]] = grade_counts.get(a["grade"], 0) + 1
check("등급 3종", set(grade_counts) == {"프리즘", "골드", "실버"}, str(grade_counts))

# --- 섹션 마커: 각 1회, 가이드 탭 내부, 순서 ---
guide_start = HTML.find('id="view-guide"')
guide_end = HTML.find("<!--PRERENDER:SUMMARY-->", guide_start)
check("가이드 탭 구간", 0 < guide_start < guide_end)
order = ["roles", "reroll", "phases", "team", "grades"]
pos = []
for key in order:
    marker = f'data-067b="{key}"'
    check(f"마커 {key} 1회", HTML.count(marker) == 1)
    i = HTML.find(marker)
    check(f"마커 {key} 가이드 내부", guide_start < i < guide_end)
    pos.append(i)
check("섹션 순서", pos == sorted(pos))
seg = HTML[pos[0]:guide_end]

# --- (1) 역할군 카드: JS가 데이터에서 렌더 ---
for needle in ("증바람 역할군별 추천", 'id="b067-roles"', "b067RenderRoles",
               "대표 1순위 증강(편집)", "편집 추천 · 실경기 표본 없음"):
    check(f"역할군 {needle}", needle in HTML)
for role in roles:
    check(f"역할 방향 {role}", f"'{role}':" in HTML)
check("역할 카드 챔피언 클릭→비교기", "setTab('mayhem');pickChamp('" in HTML)
# 대표 증강은 bestAug 재사용 (새 수치 없음)
check("bestAug 재사용", "c.bestAug" in HTML)

# --- (2) 리롤/벤치 ---
for needle in ("리롤 · 벤치 판단 가이드", "리롤을 고려할 때", "벤치부터 확인할 때",
               "그대로 갈 때", "하지 말 것", "벤치 확인 → 그래도 겹치면 리롤"):
    check(f"리롤 {needle}", needle in seg)

# --- (3) 초중후반 ---
for needle in ("초반 · 중반 · 후반 운영", "방향 확정", "증강 방향 굳히기", "역할 분담 한타"):
    check(f"운영 {needle}", needle in seg)

# --- (4) 팀 조합 체크 도구 ---
for needle in ("팀 조합 체크 도구", 'id="b067-team-champs"', 'id="b067-team-diag"',
               'id="b067-team-count"', "b067TeamToggle", "b067TeamClear", "b067TeamExample",
               "window.b067TeamToggle", "aria-pressed", "최대 5명"):
    check(f"팀체크 {needle}", needle in HTML)
check("팀 최대 5명 가드", "b067Team.length < 5" in HTML)
for axis in ("앞줄", "지속딜", "광역/포킹", "유틸/회복"):
    check(f"커버리지 축 {axis}", axis in HTML)
# 축-역할 매핑이 실제 역할군만 참조
axes_src = re.search(r"var B067_AXES = \[(.*?)\];", HTML, re.S).group(1)
axis_roles = re.findall(r"roles: \[([^\]]*)\]", axes_src)
check("축 4개", len(axis_roles) == 4)
for r in axis_roles:
    names = re.findall(r"'([^']+)'", r)
    check(f"축 역할 실존 {names}", all(n in roles for n in names))
# 예시 조합 챔피언 실존 + 커버리지 전부 충족 (역할 기준 재계산)
ex = re.search(r"b067Team = \[('Malphite'[^\]]*)\]", HTML).group(1)
ex_ids = re.findall(r"'([^']+)'", ex)
by_id = {c["id"]: c for c in champs}
check("예시 5명 실존", len(ex_ids) == 5 and all(i in by_id for i in ex_ids), str(ex_ids))
ex_roles = {by_id[i]["role"] for i in ex_ids}
for r in axis_roles:
    names = set(re.findall(r"'([^']+)'", r))
    check(f"예시 커버리지 {names}", bool(names & ex_roles))
check("편집 진단 표기", "편집 진단 · 실경기 승률 예측 아님" in HTML)

# --- (5) 등급별 원칙 ---
for needle in ("증강 등급별 선택 원칙", "빌드 방향을 정하는 등급", "핵심 강화를 챙기는 등급",
               "약점 보완과 범용 가치"):
    check(f"등급 {needle}", needle in seg)
for g in ("프리즘", "골드", "실버"):
    check(f"등급 개수 자리 {g}", f'data-b067-grade="{g}"' in HTML)
    check(f"등급 도감 연결 {g}", f"setGrade('{g}')" in HTML)
check("등급 개수 데이터 도출", "counts[a.grade]" in HTML)

# --- 수치 날조 방지: 신규 정적 구간에 % 수치 없음 ---
check("신규 구간 % 없음", "%" not in seg)
check("승률 주장 없음", "승률 " not in seg.replace("실경기 승률 예측이 아니며", "")
      .replace("실경기 승률 예측 아님", ""))

# --- CSS: 11.5px 하한 + 모바일 오버플로 방지 ---
css = re.search(r"/\* 067-B 증바람 전용.*?\n(.*?)\n</style>", HTML, re.S)
check("067-B CSS 존재", bool(css))
if css:
    sizes = [float(v) for v in re.findall(r"font-size:\s*([\d.]+)px", css.group(1))]
    check("글자 하한 11.5px", sizes and min(sizes) >= 11.5, str(sizes))
    check("그리드 minmax(min(...))", "minmax(min(240px,100%),1fr)" in css.group(1))
    check("flex-wrap", "flex-wrap:wrap" in css.group(1))
    check("min-width:0", "min-width:0" in css.group(1))
    check("overflow-wrap", "overflow-wrap:anywhere" in css.group(1))
    check("터치 44px", "min-height:44px" in css.group(1))

# --- 구조 균형 ---
check("div 균형", HTML.count("<div") == HTML.count("</div>"),
      f"{HTML.count('<div')} vs {HTML.count('</div>')}")
check("section 균형", HTML.count("<section") == HTML.count("</section>"))


class P(HTMLParser):
    VOID = {"img", "br", "input", "meta", "link", "hr", "source"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"unclosed {self.stack.pop()}")
            self.stack.pop()
        else:
            self.errors.append(f"stray /{tag}")


parser = P()
parser.feed(HTML[guide_start:guide_end].rsplit('</section>', 1)[0])
check("가이드 구간 태그 균형", not parser.errors and not parser.stack,
      f"{parser.errors[:3]} stack={parser.stack[:5]}")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
