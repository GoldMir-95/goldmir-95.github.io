#!/usr/bin/env python3
"""086-C ANANTA·DED.NET·팰월드 모바일 허브 대수술 — 정적 검증 (빌드 후 실행).

084-B 감사 P0-1 · P0-2 후속:
- scripts/build.py
  · subnav: 미출시 게임 '준비 중' 탭 제거(+탭 바 없음), ananta 홈은 섹션 탭(nx-seg)만
  · theme_css: ananta 홈·미출시 홈 전용 <style> 을 build.py 안에서만 붙임(공용 CSS 무수정)
  · ananta_home_body: 히어로 스펙 4칸 · 단일 nx-seg 탭 · 도구 3개 · 카드 4장 · 확인 그리드 7개
  · upcoming_body: state_pair·meta-row·meta-list·upcoming-release 카드 제거, 4칸 스펙 히어로
- data/games/ananta/home.json: hero.specs·footnote, kpis 제거, 확인 그리드 7행, tools, rail 정리
- data/games/{dednet,palworld-mobile}/home.json: hero.subtitle·specs·footnote
- dist: 3개 언어 ananta/dednet/palworld-mobile 출력 + gta-6·다른 페이지 회귀 없음
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE_DATA = ROOT / "data/games"

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def read_dist(rel):
    return (DIST / rel).read_text(encoding="utf-8")


build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")

# ================================================================== 1. build.py — subnav
subnav_src = build_py[build_py.index("def subnav("):build_py.index("def breadcrumb(")]
check("build.py subnav: 미출시 게임은 '준비 중' 탭 대신 탭 바 없음",
      'game.status == "upcoming"' in subnav_src and "return \"\"" in subnav_src)
check("build.py subnav: ananta 홈은 탭 바 없음(섹션 탭만)",
      'game.slug == "ananta" and page == "home"' in subnav_src)
check("build.py subnav: nx-tab is-planned 렌더 제거",
      "nx-tab is-planned" not in subnav_src and "badge.planned" not in subnav_src
      and "for module in MODULES:" not in subnav_src)
check("build.py subnav: gta-6 예외 유지(084-A)",
      'game.slug == "gta-6"' in subnav_src)

# ================================================================== 2. build.py — ananta 전용
check("build.py game_home_body: ananta → ananta_home_body",
      'if game.slug == "ananta":' in build_py and "return self.ananta_home_body(game, lang)" in build_py)
check("build.py ananta: 히어로·스펙·단일 nx-seg·도구·레일 렌더러",
      "def ananta_home_body(" in build_py and "def _ananta_hero(" in build_py
      and "def _ananta_panel_overview(" in build_py and "def _ananta_rail(" in build_py
      and "def _ananta_tools(" in build_py
      and '<section class="nx-strip">' in build_py and 'class="an-specs"' in build_py
      and '<div class="nx-seg" data-nx-tabs' in build_py)
check("build.py theme_css(game, page): ananta 홈·미출시 홈에만 전용 <style>",
      "def theme_css(self, game: Game | None, page: str = \"\") -> str:" in build_py
      and "self.theme_css(game, page)" in build_py
      and 'if page == "home" and game.slug == "ananta":' in build_py
      and 'if page == "home" and game.status == "upcoming":' in build_py
      and "def _ananta_hub_css(" in build_py and "def _upcoming_hub_css(" in build_py)
check("build.py ANANTA_HUB_CSS: 규칙이 body[data-game=\"ananta\"][data-page=\"home\"] 로 한정",
      'ANANTA_HUB_CSS = r"""' in build_py
      and build_py.count('body[data-game="ananta"][data-page="home"]') > 40
      and not re.search(r"(?m)^\.an-", build_py[build_py.index("ANANTA_HUB_CSS"):build_py.index("UPCOMING_ACCENTS")]))
check("build.py ANANTA_HUB_CSS: 절제된 파랑 1색(핑크·크림슨 제거)",
      "--an-accent:#1d4ed8" in build_py and "--an-accent:#93c5fd" in build_py
      and "#ff2e63" not in build_py[build_py.index("ANANTA_HUB_CSS"):build_py.index("UPCOMING_ACCENTS")])
check("build.py ANANTA_HUB_CSS: 스펙 4열/2열 · 카드·확인 그리드 모바일 1열",
      "grid-template-columns:repeat(4,minmax(0,1fr))" in build_py
      and "grid-template-columns:repeat(2,minmax(0,1fr))" in build_py
      and ".an-cards,body[data-game=\"ananta\"][data-page=\"home\"] .an-facts" in build_py
      and "grid-template-columns:1fr}" in build_py)

# ================================================================== 3. build.py — 미출시
up_src = build_py[build_py.index("def upcoming_body("):build_py.index("# ---------------- 페이지: 캐릭터")]
check("build.py upcoming_body: state_pair·meta-row·meta-list·upcoming-release 제거",
      all(tok not in up_src for tok in ("state_pair", "meta-row", "meta-list", "upcoming-release",
                                        "platform_badges", "state-pair")))
check("build.py upcoming_body: 4칸 스펙 히어로(up-specs · up-footnote · up-lede)",
      'class="up-specs"' in up_src and 'class="up-footnote"' in up_src and 'class="up-lede"' in up_src
      and "up-subtitle" in up_src)
check("build.py upcoming_body: 사실 표는 data-label + up-facts(모바일 카드형)",
      'class="data up-facts"' in up_src and 'data-label=' in up_src)
check("build.py UPCOMING_HUB_CSS: 슬러그별 포인트 색(registry 파생) 주입",
      "UPCOMING_ACCENTS = {" in build_py and '"dednet":' in build_py and '"palworld-mobile":' in build_py
      and 'body[data-game="__SLUG__"][data-page="home"]' in build_py
      and "__SLUG__" in build_py[build_py.index("UPCOMING_HUB_CSS"):])
check("build.py UPCOMING_HUB_CSS: 상태 배지는 점+글자 라벨로(알약 배경 제거)",
      ".badge{display:inline-flex" in build_py and "background:none!important" in build_py
      and ".badge::before{content:\"\"" in build_py)

# ================================================================== 4. data — ananta
ananta_home = json.loads((SITE_DATA / "ananta/home.json").read_text(encoding="utf-8"))
hero = ananta_home.get("hero") or {}
check("ananta home.json: kpis 제거", "kpis" not in ananta_home)
check("ananta home.json: hero.specs 4칸 = 출시일·플랫폼·가격·사전예약",
      [s.get("id") for s in hero.get("specs", [])] == ["release", "platforms", "price", "prereg"]
      and all(s.get("label", {}).get(lang) and s.get("value", {}).get(lang)
              for s in hero.get("specs", []) for lang in ("ko", "en", "zh-Hant")))
check("ananta home.json: 기준일 주석은 {date} 자리표시자",
      "{date}" in hero.get("footnote", {}).get("ko", "")
      and "{date}" in hero.get("footnote", {}).get("en", "")
      and "{date}" in hero.get("footnote", {}).get("zh-Hant", ""))
check("ananta home.json: tools 3개(characters·calculator·map)",
      [t.get("module") for t in ananta_home.get("tools", [])] == ["characters", "calculator", "map"]
      and all(t.get("label", {}).get(lang) for t in ananta_home.get("tools", []) for lang in ("ko", "en", "zh-Hant")))
ov = ananta_home["panels"][0]
status_secs = [s for s in ov.get("sections", []) if s.get("kind") == "status"]
rows = status_secs[0]["rows"] if status_secs else []
check("ananta home.json: overview 카드 4장 + '출시 전 확인 상태' 7행(245-A: 크로스플레이·지원 언어 ok)",
      len(ov.get("cards", [])) == 4 and len(rows) == 7
      and all(r.get("kind") in ("wait", "mute", "ok") for r in rows)
      and sum(1 for r in rows if r.get("kind") == "ok") == 2
      and all(r.get("item", {}).get(lang) and r.get("value", {}).get(lang)
              for r in rows for lang in ("ko", "en", "zh-Hant")))
labels = [r["item"]["ko"] for r in rows]
check("ananta home.json: 확인 그리드 항목(출시 시각·요구 사양·전투 수치·크로스플레이·설치 용량·음성 언어·로스터)",
      labels == ["출시 시각·사전 다운로드", "요구 사양", "전투 수치·무기 계수",
                 "크로스플레이·크로스세이브", "설치 용량", "음성·자막 지원 언어",
                 "출시 플레이어블 로스터"], labels)
rail_urls = [l.get("url", "") for l in (ananta_home.get("rail") or {}).get("links", [])]
check("ananta home.json: rail 링크는 공식 바깥 링크만(내부 모듈 중복 제거)",
      rail_urls and all(u.startswith("https://") for u in rail_urls)
      and not any(u.startswith("/") for u in rail_urls))
check("ananta home.json: 탭 라벨 유지(한눈에·출시 준비·캐릭터·도시·출시 정보·가이드)",
      [p["label"]["ko"] for p in ananta_home["panels"]] == ["한눈에", "출시 준비", "캐릭터", "도시", "출시 정보", "가이드"])

# ================================================================== 5. data — 미출시
for slug in ("dednet", "palworld-mobile"):
    h = json.loads((SITE_DATA / slug / "home.json").read_text(encoding="utf-8"))
    hh = h.get("hero") or {}
    check(f"{slug} home.json: hero.subtitle·specs 4칸·footnote(3개 언어)",
          all(hh.get("subtitle", {}).get(lang) for lang in ("ko", "en", "zh-Hant"))
          and len(hh.get("specs", [])) == 4
          and all(s.get("label", {}).get(lang) and s.get("value", {}).get(lang)
                  for s in hh.get("specs", []) for lang in ("ko", "en", "zh-Hant"))
          and "{date}" in hh.get("footnote", {}).get("ko", ""))
    meta = json.loads((SITE_DATA / slug / "game_meta.json").read_text(encoding="utf-8"))
    check(f"{slug} home.json: 스펙 값은 meta 와 어긋나지 않는 출시 창·플랫폼·개발사",
          str(meta["release_window"]["year_start"]) in hh["specs"][0]["value"]["ko"]
          and all(p["label"] in " ".join(hh["specs"][1]["value"].values()) for p in meta["platforms"]))

# ================================================================== 6. dist — 3개 언어
ACCENTS = {"dednet": ("#0e7490", "#67e8f9"), "palworld-mobile": ("#047857", "#6ee7b7")}
for lang in ("ko", "en", "zh-hant"):
    label = {"ko": "ko", "en": "en", "zh-hant": "zh-Hant"}[lang]
    raw = read_dist(f"{lang}/ananta/index.html")
    body = raw[raw.index("<main"):raw.index("</main>")]
    check(f"{lang} ananta: 상단 nx-tabbar 없음 · nx-strip/nx-seg 유지(084-A 테스트 호환)",
          'class="nx-tabbar' not in raw and 'class="nx-strip"' in raw and 'class="nx-seg"' in raw)
    check(f"{lang} ananta: 스펙 4칸 + 부제·설명 말줄임 없음",
          body.count('class="an-spec"') == 4 and 'class="an-subtitle"' in body
          and 'class="an-lede"' in body and '-webkit-line-clamp:unset' in raw)
    check(f"{lang} ananta: 상태 알약·KPI·strip-art·세그먼트 중복 없음",
          all(x not in body for x in ("state-chip", "state-pair", "nx-kpis", "nx-strip-art",
                                      "게임 상태", "데이터 상태", "사전 정보 제공",
                                      "Game status", "Data status", "Preview data only")))
    check(f"{lang} ananta: 기준일 주석 치환 완료",
          'class="an-footnote"' in body and 'class="an-date">2026-12-30</span>' in body and "{date}" not in body)
    check(f"{lang} ananta: 도구 3개 + 확인 그리드 7개 + 카드 4장",
          body.count('class="an-tool"') == 3 and body.count('class="an-fact"') == 7
          and body.count('class="an-card"') == 4 and body.count("data-nx-tab=") == 6
          and body.count("data-nx-panel=") == 6)
    check(f"{lang} ananta: 탭 이벤트 훅(data-nx-tabs) · rail 바로가기·공식 링크·주석",
          'data-nx-tabs role="tablist"' in body and body.count('class="an-side-card"') == 2
          and 'class="an-side-note"' in body)
    check(f"{lang} ananta: 파랑 포인트 + 다크 대비 값",
          "--an-accent:#1d4ed8" in raw and "--an-accent:#93c5fd" in raw)
    check(f"{lang} ananta: 모듈(캐릭터·계산기·지도) 링크 유지",
          "/ananta/characters/" in body and "/ananta/tools/calculator/" in body and "/ananta/map/" in body)
    # 관련 링크·FAQ 보존
    check(f"{lang} ananta: 관련 링크·FAQ(패널 내 details) 보존",
          'data-seo-related-game="ananta"' in body and 'class="nx-faq"' in body
          and html.escape(ananta_home["panels"][-2]["faq"][0]["q"][label], quote=False) in body)

    for slug in ("dednet", "palworld-mobile"):
        raw = read_dist(f"{lang}/{slug}/index.html")
        body = raw[raw.index("<main"):raw.index("</main>")]
        light, dark = ACCENTS[slug]
        check(f"{lang} {slug}: 탭 바·'준비 중' 탭 없음",
              'class="nx-tabbar' not in raw and 'nx-tab is-planned' not in raw)
        check(f"{lang} {slug}: 상태 알약·중복 카드·플랫폼 알약 제거",
              all(x not in body for x in ("state-chip", "state-pair", "meta-row", "meta-list",
                                          "upcoming-release", "countdown-label",
                                          "게임 상태", "데이터 상태", "사전 정보 제공",
                                          "Game status", "Data status", "Preview data only")))
        check(f"{lang} {slug}: 4칸 스펙 + 부제·설명·주석",
              body.count('class="up-spec"') == 4 and "up-subtitle" in body
              and 'class="up-lede"' in body and 'class="up-footnote"' in body
              and 'class="up-date">2026-12-03</span>' in body and "{date}" not in body)
        check(f"{lang} {slug}: 사실 표 data-label + 모바일 카드 CSS",
              'class="data up-facts"' in body and body.count("data-label=") >= 12
              and ".up-facts thead{display:none}" in raw)
        check(f"{lang} {slug}: 포인트 색(라이트 {light} · 다크 {dark})",
              f"--up-accent:{light}" in raw and f"--up-accent:{dark}" in raw)
        # 191-B: '도구(준비 중)'·'질문(미확인)' 빈 방 섹션은 제거, 실섹션만 보존
        check(f"{lang} {slug}: 하단 실섹션(확인된 것·타임라인·사실·공식 링크·FAQ·관련) 보존 + 빈 방 없음",
              all(tok in body for tok in ("know-list", "timeline", "up-facts",
                                          "official-links", "data-seo-faq",
                                          f'data-seo-related-game="{slug}"'))
              and "question-list" not in body and "is-planned" not in body)

# ================================================================== 7. 회귀 — gta-6 · 모듈 페이지
for lang in ("ko", "en", "zh-hant"):
    g6 = read_dist(f"{lang}/gta-6/index.html")
    check(f"{lang} gta-6(084-A): gta6-hub.css · 단일 nx-seg · 탭 5개 · nx-tabbar 없음",
          "/assets/css/gta6-hub.css" in g6 and 'class="nx-seg g6-tabs"' in g6
          and g6.count("data-nx-tab=") == 5 and 'class="nx-tabbar' not in g6
          and g6.count('class="g6-spec"') == 4)
ananta_chars = read_dist("ko/ananta/characters/index.html")
check("ananta 모듈 페이지(subnav 유지): 캐릭터 DB 페이지에 nx-tabbar 존재",
      'class="nx-tabbar' in ananta_chars and 'class="nx-tab is-planned"' not in ananta_chars)
check("다른 허브(독립형) 출력 변경 없음 표식 — tft nx-tabbar/nx-strip 유지",
      'class="nx-tabbar' in read_dist("tft/index.html"))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
