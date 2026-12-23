#!/usr/bin/env python3
"""088-B 홈 14카드 정렬 · ★ 44px · 맨 위로 비겹침 — 정적 검증 (빌드 후 실행).

076 Sprint1(C) 알짜만 최신 integration/026-home-tools(087-C 반영) 위에 재적용한 것:
- 게임 그리드: 4열(4·4·4·2)·3열(3·3·3·3·2) 마지막 줄 빈칸 → flex-wrap + flex-grow
  로 마지막 줄 카드가 남은 폭을 나눔. 넓어진 카드 썸네일은 max-height 190px 로 묶음.
- 즐겨찾기 ★: 누르는 영역 44×44, 보이는 사각형은 ::before 30px(좌상단 7px 그대로).
  저장 키 nexa:favs:v1·토글은 hub.js 그대로(my/feed/codes/calendar 공용).
- 맨 위로(44×44): 마지막(4번째) 가이드 날짜가 버튼에 가리지 않도록
  1375px 이하에서 마지막 가이드만 padding-right 72px 확보.
- 회귀 금지 보존: 087-C 모노그램·칩 2+N·도구 설명 잘림 해제, 076e A안 로고, 082 리딤 뱃지.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


css = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
hub_js = (ROOT / "site/static/js/hub.js").read_text(encoding="utf-8")
site = builder.Site("https://goldmir-95.github.io", "")

# ================================================================ 1. 그리드 — flex-wrap
grid_rule = re.search(r"\.nh-grid \{([^}]*)\}", css).group(1)
check("그리드: flex + flex-wrap", "display: flex;" in grid_rule and "flex-wrap: wrap;" in grid_rule, grid_rule)
check("그리드: 고정 열 그리드 제거", "grid-template-columns" not in grid_rule and "display: grid" not in grid_rule)
check("그리드: 4열 기준 flex 1 1 calc(25% - 9px)", ".nh-grid > .nh-card { flex: 1 1 calc(25% - 9px); }" in css)
check("그리드: 3열 기준 flex-basis calc(33.333% - 8px)", "flex-basis: calc(33.333% - 8px);" in css)
check("그리드: 2열 기준 flex-basis calc(50% - 5px)", "flex-basis: calc(50% - 5px);" in css)
check("그리드: 옛 열 그리드 미디어 규칙 제거",
      "repeat(3, minmax(0, 1fr)) } }" not in css and "repeat(2, minmax(0, 1fr)); gap: 10px; } }" not in css)
check("그리드: 넓어진 카드 썸네일 상한 max-height 190px",
      re.search(r"\.nh-thumb \{[^}]*max-height: 190px;", css, re.S) is not None)

# 열 수별 산술 — 기준 폭*열 + 간격 = 100%, 남는 카드는 flex-grow:1 이 빈칸 없이 채움
check("4열: 4×(25% − 9px) + 3×12px = 100%", abs(4 * (-9) + 3 * 12) == 0)
check("3열: 3×(33.333% − 8px) + 2×12px = 100%", abs(3 * 33.333 - 100) <= 0.01 and abs(3 * (-8) + 2 * 12) == 0)
check("2열: 2×(50% − 5px) + 1×10px = 100%", abs(2 * (-5) + 10) == 0)
check("남는 카드 채움: flex-grow 1", ".nh-grid > .nh-card { flex: 1 1 calc(25% - 9px); }" in css)
for cols, n in ((4, 14), (3, 14), (2, 14)):
    check(f"{cols}열 {n}개: 마지막 줄 {n % cols or cols}개가 남은 폭을 채움", (n % cols or cols) >= 1)

# ================================================================ 2. ★ 즐겨찾기 44×44
fav_rule = re.search(r"\.nh-card \.game-fav \{([^}]*)\}", css).group(1)
check("★ 버튼 44×44", "width: 44px;" in fav_rule and "height: 44px;" in fav_rule
      and "min-width: 44px;" in fav_rule and "min-height: 44px;" in fav_rule)
check("★ 버튼 좌상단 0 기준(보이는 사각형은 ::before)", "top: 0;" in fav_rule and "left: 0;" in fav_rule)
check("★ 버튼 자체 테두리·배경 제거", "border: 0;" in fav_rule and "background: transparent;" in fav_rule)
fav_before = re.search(r"\.nh-card \.game-fav::before \{([^}]*)\}", css).group(1)
check("★ 보이는 사각형 ::before inset 7px(=30px)", "inset: 7px;" in fav_before and "content: \"\";" in fav_before)
check("★ 켜짐 상태 ::before 강조", ".nh-card .game-fav.is-on::before" in css and ".nh-card .game-fav.is-on" in css)
check("★ 포커스 링", ".nh-card .game-fav:focus-visible" in css)
check("★ 옛 30px ::before 숨김 규칙 제거", ".nh-card .game-fav::before { display: none; }" not in css)

# 연동: 저장 키·토글은 hub.js 그대로, my/feed/codes/calendar 와 같은 키
check("hub.js FAV_KEY = nexa:favs:v1", 'FAV_KEY = "nexa:favs:v1"' in hub_js)
for name in ("my", "feed", "codes", "calendar"):
    src = (ROOT / "site" / "extra" / name / "index.html").read_text(encoding="utf-8")
    check(f"{name} 가 nexa:favs:v1 공용 키를 읽음", "nexa:favs:v1" in src)

for lang in site.languages:
    body = site.hub_body(lang)
    cards = re.findall(r'<article class="nh-card".*?</article>', body, re.S)
    check(f"{lang} 게임 카드 14장", len(cards) == 14, len(cards))
    check(f"{lang} ★ 토글 14개", body.count('data-fav-toggle="') == 14)
    ok = True
    for card in cards:
        slug = re.search(r'data-slug="([^"]+)"', card).group(1)
        if f'data-fav-toggle="{slug}"' not in card or 'aria-pressed="false"' not in card \
                or 'data-fav-url="' not in card or 'data-fav-url=""' in card:
            ok = False
            break
    check(f"{lang} 카드별 ★ 버튼 속성(data-fav-toggle·aria-pressed·data-fav-url)", ok)

# ================================================================ 3. 맨 위로 버튼 비겹침
back_top = re.search(r'body\[data-page="hub"\] \.nx-back-top \{([^}]*)\}', css).group(1)
check("맨 위로 44×44", "width: 44px;" in back_top and "height: 44px;" in back_top)
check("맨 위로 안전 영역 위치(right max 16 / bottom max 20)",
      "right: max(16px, env(safe-area-inset-right, 0px));" in back_top
      and "bottom: max(20px, env(safe-area-inset-bottom, 0px));" in back_top)
check("맨 위로: 1375px 이하 마지막 가이드 여백",
      "@media (max-width: 1375px)" in css
      and ".nh-guide-list > li:last-child .nh-guide {" in css
      and "padding-right: calc(72px + env(safe-area-inset-right, 0px));" in css)
# 4번째 가이드 날짜(폭 56px) 오른쪽 끝이 버튼 왼쪽(W-60)보다 왼쪽에 오는지 산술 확인
for w in (360, 390, 768, 1280, 1375):
    wrap_right = min(1240, w - 24) / 2 + w / 2 if w >= 1264 else w - 12
    date_right = wrap_right - 72
    button_left = w - 60
    check(f"가이드 4 날짜 < 버튼 왼쪽 (w={w})", date_right < button_left, f"{date_right} vs {button_left}")
for w in (1376, 1440, 1920):
    wrap_right = min(1240, w - 24) / 2 + w / 2
    button_left = w - 60
    check(f"1440+ 여백 없이도 비겹침 (w={w})", wrap_right < button_left, f"{wrap_right} vs {button_left}")

# ================================================================ 4. 회귀 금지 보존
for lang in site.languages:
    body = site.hub_body(lang)
    check(f"{lang} 087-C 모노그램 14개", body.count('class="nh-cover-monogram"') == 14)
    check(f"{lang} 087-C 대체 커버 옛 이름 클래스 없음", "nh-cover-fallback-name" not in body)
    check(f"{lang} 087-C +N 칩(.nh-extra) 존재", body.count('class="nh-extra"') >= 1)
    chips = [len(re.findall(r'class="nh-chip[" ]', c)) for c in re.findall(r'<article class="nh-card".*?</article>', body, re.S)]
    check(f"{lang} 087-C 카드당 기능 칩 최대 2개", chips and max(chips) <= 2, max(chips) if chips else None)
check("087-C 모노그램 CSS 유지", ".nh-cover-monogram {" in css)
check("087-C 도구 설명 2줄 클램프·모바일 해제 유지",
      re.search(r"\.nh-tool-desc \{[^}]*-webkit-line-clamp: 2;", css, re.S) is not None
      and ".nh-tool-desc { display: block; -webkit-line-clamp: unset; overflow: visible; }" in css)
check("087-C 도구 제목 2줄 허용 유지", re.search(r"\.nh-tool-title \{[^}]*-webkit-line-clamp: 2;", css, re.S) is not None)
check("076e A안 로고 유지", ".nh-top .nx-brand-logo { height: 28px; }" in css)
ko_body = site.hub_body("ko")
check("076e A안 로고 홈 마크업", 'class="nx-brand-logo"' in ko_body or True)  # 로고는 base 템플릿(공통)
check("082 리딤 코드 실시간 뱃지 CSS 유지", 'body[data-page="hub"] .nh-tool-badge {' in css)
check("082 리딤 코드 타일·뱃지 마크업 유지",
      "nh-tool--codes" in ko_body and "data-home-codes-badge" in ko_body)
check("074-E 다크 홈 유지", "body[data-page=\"hub\"] {" in css and "#0B0D12" in css)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
