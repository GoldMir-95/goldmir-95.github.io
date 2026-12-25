#!/usr/bin/env python3
"""116-B 검색 입력·Opt-Out 토글·0건 CTA 컴포넌트 경계 회귀."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
build = (ROOT/"scripts/build.py").read_text()
search = (ROOT/"site/static/js/search.js").read_text()
fails=[]
def check(n,ok):
    print(("PASS " if ok else "FAIL ")+n)
    if not ok: fails.append(n)
check("SearchBox 마커+variant prop", 'data-component="SearchBox" data-variant="{variant}"' in build)
check("SearchInput 마커", 'data-component="SearchInput"' in build)
check("SearchEmptyState 마커", 'data-component="SearchEmptyState"' in build)
check("AnalyticsOptOutToggle 마커(패널+열기)", build.count("AnalyticsOptOutToggle") >= 2)
check("동의 버튼 aria-pressed 상태", "aria-pressed',st==='granted'" in build and "aria-pressed',st==='denied'" in build)
check("기존 키 보존", 'GA4_CONSENT_KEY = "nexa:analytics:consent"' in build and 'GA4_OPTOUT_KEY = "nexa:analytics:optout"' in build)
check("SearchEmptyCtas 마커+순번", 'data-component="SearchEmptyCtas"' in search and 'data-empty-cta="' in search)
check("고정 CTA 3종 유지", build.count("search.empty_cta.") >= 3)
dist = ROOT/"dist"
if dist.exists():
    home = (dist/"ko/index.html").read_text(errors="ignore")
    check("dist 홈 SearchBox/SearchInput", 'data-component="SearchBox"' in home and 'data-component="SearchInput"' in home)
else:
    print("SKIP dist 없음")
print(f"\n[116-B] {'FAIL '+str(len(fails)) if fails else 'all passed'}")
sys.exit(1 if fails else 0)
