#!/usr/bin/env python3
"""033-B G 19-21: 메이플스토리 직업 범위·분류·필터 개수 정합 테스트.
실제 내장 데이터(maple-data JSON)와 렌더링 코드 경로를 대조한다."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HTML = Path(__file__).resolve().parents[3] / "site" / "extra" / "maplestory" / "index.html"
src = HTML.read_text(encoding="utf-8")
data = json.loads(re.search(r'<script id="maple-data"[^>]*>(.*?)</script>', src, re.S).group(1))
jobs, classes = data["jobs"], data["classes"]
fails = []


def check(name, cond, detail=""):
    print(("PASS" if cond else "FAIL"), name, detail)
    if not cond:
        fails.append(name)


# --- 실제 데이터 산출 ---
total = len(jobs)
by_cls = Counter(j["clsId"] for j in jobs)
print(f"데이터: 전체 {total}개, 계열별 {dict(by_cls)}, 직업 {[j['n'] for j in jobs]}")

# 19: 제공 범위는 모험가 5계열뿐 — '전 직업' 오해 문구 금지
check("19 제공 직업은 모험가 5계열 15개", total == 15 and set(by_cls) == {c["id"] for c in classes}
      and all(v == 3 for v in by_cls.values()))
check("19 '전 직업 코강' 제목/탭 없음", "전 직업 코강" not in src)
check("19 제목·메타가 모험가 범위를 밝힘",
      "모험가" in re.search(r"<title>(.*?)</title>", src).group(1)
      and "모험가" in re.search(r'name="description" content="(.*?)"', src).group(1))
check("19 '인기 직업' 선별 오해 문구 없음", "인기 직업" not in src)
check("19 4차 직업명 듀얼블레이더", any(j["n"] == "듀얼블레이더" for j in jobs)
      and not any(j["n"] == "듀얼블레이드" for j in jobs))

# 20: 직업·계열 분류 카드·필터·상세 일치, 개수는 데이터에서 산출
cls_name = {c["id"]: c["n"] for c in classes}
check("20 모든 직업 cls가 classes 정본과 일치",
      all(j["cls"] == cls_name.get(j["clsId"]) for j in jobs))
check("20 직업 id 중복 없음", len({j["id"] for j in jobs}) == total)
check("20 필터가 이름이 아닌 clsId로 판정",
      "j.clsId !== state.jobClass" in src and "j.cls === state.jobClass" not in src)
check("20 카드·상세 계열명을 clsId에서 도출(classNameOf)",
      src.count("classNameOf(j)") >= 2)
check("20 분류 명칭은 '계열'(직업군 오칭 없음)",
      'aria-label="계열 필터"' in src and 'aria-label="직업군 필터"' not in src
      and "<span>계열</span>" in src)
check("20 KPI 개수가 고정값 15가 아니라 데이터 산출",
      "<b>15</b><span>직업" not in src and "job-count-kpi" in src
      and "D.jobs.length" in src)

# 21: 필터 결과 수와 전체 제공 수 구분, 전체 복귀 복원
check("21 결과 수 표시 요소 존재", 'id="job-count"' in src)
check("21 '전체 제공 N개 중 M개 표시' 구분 문구 산출",
      "전체 제공 " in src and "개 중 " in src and "개 표시" in src)
check("21 필터 칩 개수가 데이터에서 산출",
      "jobCountOf" in src)
# 전체 복귀 시뮬레이션: 계열 필터 후 'all'로 되돌리면 전체 복원
def filtered(sel):
    return jobs if sel == "all" else [j for j in jobs if j["clsId"] == sel]

for c in classes:
    check(f"21 {c['n']} 필터 {by_cls[c['id']]}개", len(filtered(c["id"])) == by_cls[c["id"]])
check("21 전체 복귀 시 15개 복원", len(filtered("all")) == total)
check("21 전체 칩이 all 상태로 복귀", "id: 'all'" in src and "jobClass: 'all'" in src)
# 218-A: 069-E에서 직업 검색 입력(id="job-search")·이름/스탯 필터(jobHay·onJobSearch)가 추가됨 — 종전 "검색 입력 없음" 단언은 스테일
check("21 직업 검색 입력·이름 필터 존재(069-E)",
      'id="job-search"' in src and "function onJobSearch(" in src
      and "state.jobQuery" in src and "function jobHay(j)" in src
      and "j.n + ' ' + classNameOf(j) + ' ' + j.stat" in src
      and "jobHay(j).indexOf(q) >= 0" in src)

print("\n결과:", "전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
