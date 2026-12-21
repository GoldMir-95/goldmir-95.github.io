#!/usr/bin/env python3
"""065-G SEO/신선도 회귀 테스트 (오프라인).

- 관련 가이드 내부링크가 한 글에 몰리지 않고, 받는 링크 0개인 글이 없다.
- 단일 글 그룹(GTA 6)도 관련 가이드 3편이 채워진다.
- check_build에 FAQ 화면=JSON-LD 검사와 신선도 가드가 연결돼 있다.
- 긴 가이드 제목은 사이트명 접미사를 빼는 규칙이 빌드에 있다.
"""
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


site = builder.Site("https://goldmir-95.github.io")
indegree = collections.Counter()
for guide in site.guides:
    related = site.related_guides(guide)
    check(f"{guide.slug}: related 3편", len(related) == 3)
    check(f"{guide.slug}: 자기 자신 제외",
          all(g.slug != guide.slug for g in related))
    for other in related:
        indegree[other.slug] += 1

counts = [indegree[g.slug] for g in site.guides]
check(f"받는 링크 0개인 가이드 없음 (min={min(counts)})", min(counts) >= 1)
check(f"한 글에 링크 쏠림 없음 (max={max(counts)} <= 5)", max(counts) <= 5)

# 결정적: 다시 계산해도 같은 배정
again = {g.slug: [o.slug for o in site.related_guides(g)] for g in site.guides}
site2 = builder.Site("https://goldmir-95.github.io")
check("관련 가이드 배정 결정적",
      again == {g.slug: [o.slug for o in site2.related_guides(g)]
                for g in site2.guides})

check_src = (ROOT / "scripts" / "check_build.py").read_text(encoding="utf-8")
check("FAQ 화면=JSON-LD 검사 연결", "check_faq_visible()" in check_src)
check("신선도 가드 연결", "check_freshness(site)" in check_src)
build_src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
check("긴 가이드 제목 접미사 생략 규칙", "065-G" in build_src and "<= 62" in build_src)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
