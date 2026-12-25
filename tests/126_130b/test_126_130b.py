"""126~130-B UI/테마/컴포넌트 마감 정적 계약 테스트."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT / p).read_text(encoding="utf-8")
css = read("site/static/css/nexa-chrome.css")
silver = read("site/extra/silver-palace/index.html")
build = read("scripts/build.py")
search = read("site/static/js/search.js")
checks = [
    ("126 전역 focus-visible", ":where(a, button, input, select, textarea, summary, [tabindex]):focus-visible" in css),
    ("126 실버 44px", 'html[data-nxs-game="silver-palace"] :where(button, summary, select)' in css),
    ("126 lol 44px", 'html[data-nxs-game="lol"] :where(button, summary, select)' in css),
    ("126 pokemon 44px", 'html[data-nxs-game="pokemon"] :where(button, summary, select)' in css),
    ("126 reduced-motion", "prefers-reduced-motion: reduce" in css and "scroll-behavior: auto" in css),
    ("126 0건 CTA 3종", all(k in build for k in ("search.empty_cta.codes", "search.empty_cta.silver", "search.empty_cta.lol"))),
    ("126 SearchEmptyCtas", "SearchEmptyCtas" in search),
    ("127 MissionSearchClient", 'data-component="MissionSearchClient"' in silver),
    ("127 AnalyticsOptOutToggle", "AnalyticsOptOutToggle" in build),
    ("128 ToolQuickNav 44px", '[data-component="ToolQuickNav"] a' in css),
    ("128 포켓몬 카운트다운 overflow", '[data-component="PokemonGiftCountdown"]' in css),
    ("129 og 메타", "og:title" in build and "og:description" in build and "twitter:card" in build),
    ("129 fav 44px", "[data-fav-toggle]" in css and 'aria-pressed="true"' in css),
    ("130 PartyEntry 토큰", "--nx-party-radius" in css and '[data-component="PartyEntry"]' in css),
    ("경쟁 브랜드 전면 표기 없음", "lol.ps" not in css.lower() and "PS순" not in css),
]
failed = [n for n, ok in checks if not ok]
for n, ok in checks: print(("PASS " if ok else "FAIL ") + n)
print(f"{len(checks)-len(failed)}/{len(checks)} 통과")
sys.exit(1 if failed else 0)
