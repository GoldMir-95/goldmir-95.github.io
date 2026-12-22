#!/usr/bin/env python3
"""084-A GTA 6 허브 전면 정리 — 정적 검증 (빌드 후 실행).

- build.py: gta-6 전용 서브탭 제거(subnav "") · gta6_home_body · gta6-hub.css 링크
- data/games/gta-6/home.json: hero.subtitle/lede/specs(4칸)/footnote, kpis 제거
- site/static/css/gta6-hub.css: body[data-game="gta-6"][data-page="home"] 한정 ·
  스펙 4×1(데스크톱)/2×2(≤760) · 카드 1열(≤640) · 말줄임 해제 · 브레드크럼 nowrap
- dist: 중복 정보(준비 중 탭·KPI 칩·상태 칩·D+34·미확인 수집품·긴 슬로건) 제거 ·
  다른 게임 허브(아난타)는 그대로
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE = ROOT / "site"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
g6_css = (SITE / "static/css/gta6-hub.css").read_text(encoding="utf-8")
dist_css = (DIST / "assets/css/gta6-hub.css").read_text(encoding="utf-8")
home_data = json.loads((ROOT / "data/games/gta-6/home.json").read_text(encoding="utf-8"))

# ================================================================== 1. build.py
check("build.py: gta-6 subnav 제거(준비 중 탭 미출력)",
      'if game is not None and game.slug == "gta-6":' in build_py
      and "return \"\"" in build_py[build_py.index("def subnav("):build_py.index("def breadcrumb(")])
check("build.py: game_home_body → gta6_home_body 분기",
      'if game.slug == "gta-6":' in build_py
      and "return self.gta6_home_body(game, lang)" in build_py)
check("build.py: gta-6 홈에만 gta6-hub.css 를 PAGE_CSS 로 연결",
      'if game is not None and game.slug == "gta-6" and page == "home" else "")' in build_py
      and "gta6-hub.css" in build_py)
check("build.py: gta6_home_body — 히어로·스펙 그리드·섹션 탭 하나·전용 레일",
      "def gta6_home_body(self, game: Game, lang: str) -> str:" in build_py
      and 'class="g6-hero"' in build_py and 'class="g6-specs"' in build_py
      and 'class="nx-seg g6-tabs"' in build_py and "def _gta6_rail" in build_py
      and "def _gta6_panel_overview" in build_py)

# ================================================================== 2. home.json
hero = home_data.get("hero") or {}
check("home.json: hero.subtitle·lede 3개 언어",
      all(hero.get(k, {}).get(lang) for k in ("subtitle", "lede") for lang in ("ko", "en", "zh-Hant")))
check("home.json: hero.specs 4칸(출시일·플랫폼·가격·플레이 형태)",
      [s.get("id") for s in hero.get("specs", [])] == ["release", "platforms", "price", "play"]
      and all(s.get("label", {}).get("ko") and s.get("value", {}).get("ko") for s in hero.get("specs", [])))
check("home.json: 기준일 주석은 {date} 자리표시자를 쓴다",
      "{date}" in hero.get("footnote", {}).get("ko", ""))
check("home.json: 중복 KPI(kpis) 제거", "kpis" not in home_data)

# ================================================================== 3. CSS
check("gta6-hub.css: body[data-game=\"gta-6\"][data-page=\"home\"] 범위로 한정",
      'body[data-game="gta-6"][data-page="home"]' in g6_css
      and not re.search(r"(?m)^\.g6-", g6_css))
check("gta6-hub.css: 스펙 그리드 데스크톱 4열 · ≤760 2열",
      "grid-template-columns: repeat(4, minmax(0, 1fr));" in g6_css
      and "grid-template-columns: repeat(2, minmax(0, 1fr));" in g6_css)
check("gta6-hub.css: ≤640 카드·에디션 1열 풀폭",
      "@media (max-width: 640px)" in g6_css
      and ".g6-cards," in g6_css and ".g6-editions," in g6_css)
check("gta6-hub.css: 설명·타일 문장 말줄임 해제", "-webkit-line-clamp: unset;" in g6_css)
check("gta6-hub.css: 브레드크럼 한 줄(nowrap)", "flex-wrap: nowrap;" in g6_css
      and "white-space: nowrap;" in g6_css)
check("gta6-hub.css: 서브탭 바 오프셋 0 + 공통 토큰 위임", "--nx-tabbar-h: 0px;" in g6_css
      and "--accent: var(--g6-accent);" in g6_css)
check("gta6-hub.css: dist/assets/css 로 복사됨", g6_css == dist_css and len(dist_css) > 2000)

# ================================================================== 4. dist 3개 언어
for lang in ("ko", "en", "zh-hant"):
    raw = (DIST / lang / "gta-6/index.html").read_text(encoding="utf-8")
    body = raw[raw.index("<main"):raw.index("</main>")]
    label = {"ko": "ko", "en": "en", "zh-hant": "zh-Hant"}[lang]
    check(f"{lang}: gta6-hub.css 연결", "/assets/css/gta6-hub.css" in raw)
    check(f"{lang}: 상단 서브탭 바·준비 중 탭 없음",
          "nx-tabbar" not in raw and "준비 중" not in raw and "is-planned" not in raw)
    title_text = {"ko": "GTA 6", "en": "Grand Theft Auto VI", "zh-hant": "俠盜獵車手 VI"}[lang]
    check(f"{lang}: 단일 h1 = 게임 타이틀", len(re.findall(r"<h1[ >]", raw)) == 1
          and f'<h1 class="g6-title">{title_text}</h1>' in raw)
    check(f"{lang}: 부제·설명 원문 노출(말줄임 없음)",
          html.escape(hero["subtitle"][label], quote=False) in raw
          and html.escape(hero["lede"][label], quote=False) in raw)
    check(f"{lang}: 스펙 4칸 출력", body.count('class="g6-spec"') == 4
          and all(s["label"][label] in body for s in hero["specs"]))
    fn = re.search(r'<p class="g6-footnote">([^<]*)</p>', body)
    check(f"{lang}: 기준일 주석(치환 완료)", bool(fn) and "2026-12-15" in fn.group(1) and "{date}" not in fn.group(1))
    check(f"{lang}: 중복 정보 제거(D+34·KPI·상태 칩·미확인 수집품·긴 슬로건)",
          all(x not in body for x in ("D+34", "nx-kpis", "state-chip", "state-pair", "nx-strip-art",
                                      "nx-strip", "미확인", "게임 상태", "데이터 상태", "사전 정보 제공"))
          and "바이스시티, USA" not in body and "태양이 가장 밝은" not in body)
    check(f"{lang}: 섹션 탭 하나(5개) + 패널 5개",
          body.count("data-nx-tab=") == 5 and body.count("data-nx-panel=") == 5
          and 'class="nx-seg g6-tabs"' in body)
    check(f"{lang}: 공식 링크·데이터 출처 주석 유지",
          "rockstargames.com/VI" in body and "g6-side-note" in body)
    check(f"{lang}: 관련 링크 섹션 유지", f'data-seo-related-game="gta-6"' in body)

# ================================================================== 5. 다른 게임 허브는 그대로
ananta = (DIST / "ko/ananta/index.html").read_text(encoding="utf-8")
check("아난타 허브: gta6-hub.css 미연결 · 기존 nx-strip/nx-seg 구조 유지",
      "gta6-hub.css" not in ananta and 'class="nx-strip"' in ananta and 'class="nx-seg"' in ananta)
home_ko = (DIST / "ko/index.html").read_text(encoding="utf-8")
check("홈(074-E): gta6-hub.css 미연결", "gta6-hub.css" not in home_ko)

# ================================================================== 6. 보존
check("보존: 076 A안 로고·파비콘",
      (DIST / "assets/img/brand/nexa-logo-light.png").exists()
      and (DIST / "assets/img/brand/nexa-logo-dark.png").exists()
      and (DIST / "assets/img/brand/favicon-32.png").exists())
check("보존: 074-E 다크 홈 마커", 'data-theme-fixed="dark"' in home_ko and "nexa-home-dark.css" in home_ko)
check("보존: GTA 6 가이드 FAQ·JSON-LD",
      '"FAQPage"' in (DIST / "ko/gta-6/index.html").read_text(encoding="utf-8"))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
