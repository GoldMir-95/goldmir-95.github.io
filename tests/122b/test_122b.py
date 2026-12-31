#!/usr/bin/env python3
"""122-B 상세 기능 마감 회귀: 실버 전술 맵·주력 3종·공용 컴포넌트·가이드."""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
fails=[]
def check(n,ok):
    print(("PASS " if ok else "FAIL ")+n)
    if not ok: fails.append(n)

def main():
    fails.clear()
    sp=read("site/extra/silver-palace/index.html"); lol=read("site/extra/lol/index.html")
    tft=read("site/extra/tft/index.html"); pk=read("site/extra/pokemon/index.html")
    build=read("scripts/build.py"); chrome_css=read("site/static/css/nexa-chrome.css")
    style=read("site/static/css/style.css"); chrome_js=read("site/static/js/chrome.js")
    base=read("site/templates/base.html")

    # 실버: 전술 맵은 SSOT만 읽고 수치를 허브에 다시 적지 않음
    check("실버 전술 맵 카드", 'data-component="SilverTacticalMap"' in sp and 'id="sp-tactical-map"' in sp)
    check("실버 시간대 필터 4종", all(f'data-sp-time="{k}"' in sp for k in ("all","long","mid","short")))
    check("실버 병목 경고 aria-live", 'id="sp-tactical-warn" role="status" aria-live="polite"' in sp)
    check("실버 SSOT slug 참조", 'silvernia-district-index' in sp and 'spTacticalZones' in sp)
    missions=json.loads(read("data/game-data/silver-palace/missions.json"))
    rows=missions["rows"] if isinstance(missions,dict) else missions
    row=[r for r in rows if r.get("slug")=="silvernia-district-index"][0]
    check("실버 상위5 원본 존재", len(row["steps"][0].split("·"))==5)
    check("실버 구역 수치 하드코딩 없음", "센트럴 토로이드 600" not in sp)
    check("실버 보조기 존재", all(x in sp for x in ("4자리 자물쇠","회중시계 거울 반전","로마 숫자 변환")))
    check("실버 활력240/천장80", "상한 240" in sp and 'value="80"' in sp)
    check("실버 터치44", ".sp-tactical-filters button{flex:none;min-height:44px" in sp and "#tab-cipher .tumbler-btn{min-width:44px}" in sp)
    check("실버 복사 토스트 polite", 'id="toast" role="status" aria-live="polite"' in sp)

    # 주력 3종
    check("LoL 3택 모바일 3열 압축", "grid-template-columns:repeat(3,minmax(0,1fr))" in lol and 'data-component="LolAugmentCompare"' in lol)
    check("LoL 보정 배지 위계", ".mod.neg{border-color" in lol and 'data-component="BalanceBadges"' in lol)
    check("LoL 복사 토스트 polite", 'id="toast" role="status" aria-live="polite"' in lol)
    check("TFT 4x7 미니보드", 'data-component="TftMiniBoard"' in tft and "표준 배치 4행 7열" in tft and "repeat(7, minmax(0, 1fr))" in tft)
    check("TFT 시너지 태그", tft.count('data-component="SynergyTags"')>=1 and ".tchips i{padding:3px 8px" in tft)  # 126-B 레일 제거 후 모달 특성 1곳
    check("포켓몬 4배 하이라이트", ".tt.hit4{outline:2px" in pk and 'data-component="PokemonTypeChart"' in pk)
    check("포켓몬 선물 카드", 'data-component="PokemonGiftCountdown"' in pk and "nexa-shared-data.js" in pk)
    check("포켓몬 선물 타게임 혼입 차단", "c.g!=='pokemon'" in pk)
    check("포켓몬 선물 만료 경계", "T23:59:59+09:00" in pk and "c.s==='dead'" in pk)
    check("포켓몬 복사 토스트 polite", 'id="pk-toast" role="status" aria-live="polite"' in pk)

    # 공용 컴포넌트·스위처
    check("스위처 배지 규칙", "def switcher_badge" in build and all(x in build for x in ('"LIVE"','"BETA"','"예정"')))
    check("스위처 data-component", 'data-component="GameSwitcher"' in build and 'data-component="GameSwitcherItem"' in build)
    check("스위처 활성 표시", 'a[aria-current="page"]' in chrome_css and "nx-state-badge--live" in chrome_css)
    for comp in ("SiteHeader","SiteFooter","SearchOverlay","SearchBox","SearchInput","FilterChipGroup","SearchEmptyState"):
        check(f"base {comp}", f'data-component="{comp}"' in base)
    check("복사 버튼 경계", all('data-component="CopyButton"' in x for x in (sp,lol,pk)))
    check("푸터 Opt-Out", 'data-component="FooterOptOutToggle"' in build and "FooterOptOutToggle" in chrome_js)
    check("Opt-Out 토큰 CSS", ".nx-footer-optout" in chrome_css and "var(--nx-touch)" in chrome_css)

    # 가이드
    check("가이드 목차 sticky 칩", ".guide-toc" in style and "position:sticky;top:var(--nx-header-h,64px);z-index:28" in chrome_css)
    check("가이드 요약 박스", 'data-component="GuideSummary"' in build and ".guide-summary" in style)
    check("가이드 관련 도구 간격", 'data-component="RelatedTools"' in build and ".guide-tools { margin-top: 1.6rem; }" in style)

    # dist 산출물(빌드 후)
    dist=ROOT/"dist"
    if (dist/"ko/index.html").exists():
        home=(dist/"ko/index.html").read_text(errors="ignore")
        check("dist 스위처 배지", "nx-state-badge--" in home and 'data-component="GameSwitcher"' in home)
        check("dist 푸터 Opt-Out", 'data-component="FooterOptOutToggle"' in home)
        guide=next((dist/"ko/guides").glob("*/index.html"),None)
        if guide:
            g=guide.read_text(errors="ignore")
            check("dist 가이드 요약/목차", 'data-component="GuideSummary"' in g and 'data-component="GuideToc"' in g)
    else:
        print("SKIP dist 없음")

    print(f"\n[122-B] {'FAIL '+str(len(fails)) if fails else 'all passed'}")
    return 1 if fails else 0


def test_122b():
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
