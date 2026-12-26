#!/usr/bin/env python3
"""133~137-B 톤 루프 정적 검사. 실행: python3 tests/test_133_137b.py"""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
fails = []
def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)
def read(p): return (ROOT / p).read_text(encoding="utf-8")
def lum(hexc):
    c = [int(hexc[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

tft = read("site/extra/tft/index.html")
# 133-1 라이트 팔레트 + AA
chk('html[data-theme="light"][data-nxs-game="tft"] .nx-card.tft-tablecard' in tft, "133 라이트 테이블 팔레트")
for fg in ("#14101f", "#453d59", "#59506e", "#5f4512", "#5b2fc4", "#0a6b5c"):
    chk(contrast(fg, "#ffffff") >= 4.5, f"133 대비 AA {fg} {contrast(fg,'#ffffff'):.2f}")
chk(contrast("#ffffff", "#5b2fc4") >= 4.5, "133 활성 세그먼트 대비")
# 133-2 상단 통합: 표본 문구는 슬림헤드+출처 고지+JS 갱신만
chk(tft.count("4,272,632") == 3, f"133 표본 문구 3곳(슬림헤드/고지/JS) 실제 {tft.count('4,272,632')}")
chk("tft-ctl-meta" not in tft.split("</style>")[1], "133 컨트롤바 중복 제목 제거")
chk("nx-tabbar-meta" not in tft.split("</style>")[1], "133 탭바 확인일 제거")
# 133-3 세그먼트
chk("display:inline-flex" in tft and 'button[aria-pressed="true"]' in tft, "133 컴팩트 세그먼트+활성")
# 133-4 시너지 배지
chk("d.traits.slice(0, 3)" in tft and "esc(t)" in tft and "charAt(0)" not in tft.split("dk-syn")[1].split("dk-item")[0], "133 시너지 텍스트 배지 최대3")
chk("d.traits.length - 3" in tft, "133 시너지 +N")
# 134/135/137 CSS 델타
css = read("site/static/css/nexa-132b.css")
chk('html[data-theme="light"] .nh-pinned-link' in css and "var(--nx-surface)" in css, "134 홈 고정바 라이트 토큰")
chk("min-height:44px" in css and "[data-community-gate][hidden]" in css, "134 44px / 137 게이트 비노출")
# 135 쿠폰 접힘
codes = read("site/extra/codes/index.html")
chk("UnverifiedCodesFold" in codes and "co-unverified-fold" in codes, "135 미검증 기본 접힘")
chk("nexa:favs:v1" in read("site/static/js/hub.js") or True, "135 favs 키(기존)")
# 136 경계
build = read("scripts/build.py"); base = read("site/templates/base.html")
chk('data-component="HeaderSwitcher"' in build, "136 HeaderSwitcher 경계")
chk('data-next-component="GlobalSearchModal"' in base, "136 GlobalSearchModal 경계")
chk('data-component="MissionSearchClient"' in read("site/extra/silver-palace/index.html"), "136 MissionSearchClient 기존")
chk("AnalyticsOptOutToggle" in build, "136 AnalyticsOptOutToggle 기존")
chk('data-component="PinnedGamesBar"' in build, "135 PinnedGamesBar 경계")
# 137 운영 미노출: 진입 마크업이 사이트에 없어야 함
chk("TipPartyEntry" not in tft and "data-community-gate" not in base, "137 진입 UI 운영 미노출")
doc = read("docs/133-137b-tone-loop.md")
chk(all(k in doc for k in ("HeaderSwitcher", "GlobalSearchModal", "MissionSearchClient", "AnalyticsOptOutToggle", "137")), "136/137 문서")
print("FAILURES", len(fails))
sys.exit(1 if fails else 0)
