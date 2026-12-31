#!/usr/bin/env python3
"""087-C 홈·가이드 목록 말줄임·중복 정리 — 정적 검증 (빌드 후 실행).

084-C 감사 P1-1 · P1-2 후속:
- /ko/guides/ (3개 언어): 게임별 그룹 헤딩 + 필터 칩(전체/실버 팰리스/무한대/GTA 6/비교),
  목록 카드는 index=True 변형 — 게임 태그·'읽기 →' 반복 제거, 요약 110자 절단·2줄 클램프 해제,
  H1 두 span 사이 공백, 히어로 위아래 여백 압축(body[data-page="guides"]),
  guide-stats 링크 6개 이상(게임 허브 3 + 도구 3) 보존.
- /ko/ 홈 (3개 언어): 대체 커버는 이름 대신 모노그램(.nh-cover-monogram),
  기능 칩 최대 2개 + .nh-extra '+N', .nh-tool-desc 2줄·.nh-tool-title 줄바꿈 CSS.
- 기존 기본 guide_card(허브 패널·이어 읽을 가이드)는 그대로(요약 110자 이하).
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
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


site = builder.Site("https://goldmir-95.github.io", "")
style = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
home_css = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")

# ================================================================== 1. 가이드 목록 — 그룹·필터
guide_index_src = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
gi_fn = guide_index_src[guide_index_src.index("def guide_index_body("):guide_index_src.index("def guide_body(")]

for lang in site.languages:
    body = site.guide_index_body(lang)
    cards = re.findall(r'class="card guide-card guide-card--index"', body)
    groups = re.findall(r'data-guide-group="([^"]+)"', body)
    chips = re.findall(r'data-guide-filter="([^"]+)"[^>]*aria-pressed="(true|false)">(.*?)</button>', body)
    check(f"{lang} guide index: 카드 28장 모두 index 변형", len(cards) == len(site.guides) == 28, len(cards))
    check(f"{lang} guide index: 게임별 그룹 7개(실버·무한대·메이플·LoL·원신·GTA 6·비교)",
          groups == ["silver-palace", "ananta", "maplestory", "lol", "genshin", "gta-6", "compare"], groups)
    check(f"{lang} guide index: 필터 칩 8개 — 전체 선택·나머지 해제",
          len(chips) == 8 and chips[0][0] == "all" and chips[0][1] == "true"
          and all(c[1] == "false" for c in chips[1:])
          and [c[0] for c in chips[1:]] == ["silver-palace", "ananta", "maplestory", "lol", "genshin", "gta-6", "compare"],
          [c[0] for c in chips])
    head_counts = re.findall(r'class="guide-group-head"[^>]*>.*?<span>(\d+)</span></h2>', body, re.S)
    check(f"{lang} guide index: 그룹 헤딩 7개 — 실버 18·무한대 5·나머지 5그룹 각 1",
          body.count('class="guide-group-head"') == 7
          and head_counts == ["18", "5", "1", "1", "1", "1", "1"], head_counts)
    check(f"{lang} guide index: 필터 스크립트(aria-pressed·hidden 토글) 포함",
          "data-guide-filter-bar" in body and "data-guide-group" in body
          and "aria-pressed" in body and ".hidden = !" in body)
    # 게임 태그·읽기 CTA 반복 제거
    check(f"{lang} guide index: .guide-game 태그 반복 0", "guide-game" not in body)
    read = site.P.get("guides.read", lang)
    check(f"{lang} guide index: '읽기 →' 반복 0", f">{read} →<" not in body and 'class="go"' not in body)
    # 요약 말줄임 제거 — 카드 요약 = 원문 전문, '…' 없음
    summaries_raw = re.findall(r'<p class="guide-card-summary">(.*?)</p>', body, re.S)
    summaries = [html.unescape(s) for s in summaries_raw]
    check(f"{lang} guide index: 카드 요약 28개", len(summaries) == 28, len(summaries))
    check(f"{lang} guide index: 요약 말줄임('…') 0개",
          all("…" not in s for s in summaries_raw))
    by_slug = {}
    for g in site.guides:
        by_slug[g.slug] = " ".join(g.summary(lang).split())
    missing = [g.slug for g in site.guides
               if f'href="{site.guide_url(lang, g)}"' in body
               and not any(s == by_slug[g.slug] for s in summaries)]
    # 카드 href 와 요약이 짝이 맞는지 — 각 카드 블록 안에서 확인
    card_blocks = re.findall(r'<a class="card guide-card guide-card--index" href="([^"]+)">(.*?)</a>', body, re.S)
    full_ok = True
    for href, blk in card_blocks:
        m = re.search(r'<p class="guide-card-summary">(.*?)</p>', blk, re.S)
        g = next((x for x in site.guides if site.guide_url(lang, x) == href), None)
        if not g or not m or html.unescape(m.group(1)) != by_slug[g.slug]:
            full_ok = False
            break
    check(f"{lang} guide index: 카드 요약이 원문 전문과 일치", full_ok and not missing, missing[:2])
    # H1 두 span 사이 공백
    check(f"{lang} guide index: H1 두 span 사이 공백",
          re.search(r'<h1><span class="h1-name">[^<]+</span> <span class="h1-line">', body) is not None
          and site.P.get("guides.title", lang) + " " + site.P.get("guides.sub", lang) in
          re.sub(r"<[^>]+>", "", re.search(r"<h1>(.*?)</h1>", body, re.S).group(1)))
    # 내부링크(061·062)·FAQ·허브 링크 보존
    check(f"{lang} guide index: 도구 내부링크 3개 보존",
          all(f'href="/{a}/"' in body for a in ("codes", "calendar", "feed")))
    check(f"{lang} guide index: .guide-stats 링크 9개(게임 허브 6+도구 3) 보존",
          body.count('class="guide-stats"') == 2
          and len(re.findall(r'class="guide-stats".*?</ul>', body, re.S)) == 2
          and [len(re.findall(r"<li><a ", blk)) for blk in re.findall(r'<ul class="guide-stats">(.*?)</ul>', body, re.S)] == [6, 3])
    check(f"{lang} guide index: FAQ 보존", 'id="faq"' in body and body.count("<details>") == 3)

check("guide index: 'data/guides' 개발 메모 없음", "data/guides" not in site.guide_index_body("ko"))

# ================================================================== 2. 기본 guide_card 회귀 없음
for lang in ("ko",):
    for g in site.guides:
        card = site.guide_card(g, lang)
        summary = html.unescape(card.split('guide-card-summary">', 1)[1].split("</p>", 1)[0])
        if len(summary) > 115 or "guide-game" not in card or 'class="go"' not in card \
                or "guide-card--index" in card or "guide-card-top" not in card:
            check(f"guide_card 기본 회귀 {g.slug}", False, len(summary))
            break
    else:
        check(f"{lang} guide_card 기본 변형: 110자 이하 요약·게임 태그·읽기 →·guide-card-top 유지", True)

# ================================================================== 3. 홈 — 커버 모노그램·칩·도구 카드
for lang in site.languages:
    home = site.hub_body(lang)
    check(f"{lang} home: 대체 커버 이름(nh-cover-fallback-name) 제거",
          "nh-cover-fallback-name" not in home and home.count('class="nh-cover-fallback"') == 14)
    check(f"{lang} home: 모노그램 0개(104-B 제거)·빈 fallback 14개",
          home.count('class="nh-cover-monogram"') == 0 and home.count('class="nh-cover-fallback"') == 14
          and "cover-fallback-mark" not in home)
    # 기능 칩 최대 2개 + +N
    cards = re.findall(r'<article class="nh-card".*?</article>', home, re.S)
    max_chips = max(c.count('class="nh-chip"') for c in cards)
    more_cards = [c for c in cards if 'class="nh-extra"' in c]
    check(f"{lang} home: 카드당 nh-chip 최대 2개", max_chips == 2, max_chips)
    check(f"{lang} home: 칩 3개이던 11장에 '+1' 표시",
          len(more_cards) == 11 and all('class="nh-extra" aria-hidden="true">+1<' in c for c in more_cards))
    check(f"{lang} home: nh-chip 총 22개(33→22)", home.count('class="nh-chip"') == 22)
    check(f"{lang} home: 출시 예정 카드(팰월드·DED.NET) CTA 1개 규칙 유지",
          all('class="nh-chip"' not in c and c.count('class="nh-cta"') == 1
              for slug in ("palworld-mobile", "dednet")
              for c in cards if f'data-slug="{slug}"' in c))

# ================================================================== 4. CSS 규칙
desc_block = home_css[home_css.index(".nh-tool-desc {"):home_css.index(".nh-tool-desc {") + 400]
check("home css: .nh-tool-desc 2줄 허용", "-webkit-line-clamp: 2" in desc_block)
check("home css: 모바일(≤760px) 도구 설명 클램프 해제", "@media (max-width: 760px)" in desc_block
      and "-webkit-line-clamp: unset" in desc_block)
title_block = home_css[home_css.index(".nh-tool-title {"):home_css.index(".nh-tool-title {") + 300]
check("home css: .nh-tool-title nowrap 말줄임 완화(2줄 줄바꿈)",
      "white-space: nowrap" not in title_block and "-webkit-line-clamp: 2" in title_block)
check("home css: .nh-cover-monogram 스타일", ".nh-cover-monogram {" in home_css
      and ".nh-cover-fallback-name" not in home_css)
check("home css: .nh-extra 스타일", ".nh-extra {" in home_css)
check("style css: 가이드 필터 칩(라운드 10px — 완전 pill 아님)",
      ".guide-filter-btn {" in style and "border-radius: 10px" in style)
check("style css: 그룹 헤딩·index 그리드·요약 클램프 해제",
      ".guide-group-head {" in style and ".guide-grid--index {" in style
      and ".guide-card--index .guide-card-summary {" in style
      and "-webkit-line-clamp: unset" in style and "overflow-wrap: anywhere" in style)
check("style css: 가이드 목록 히어로·섹션 여백 압축",
      'body[data-page="guides"] .hero--hub' in style and 'body[data-page="guides"] .section' in style)
check("style css: 기존 전역 guide-card-summary 2줄 규칙 유지(다른 화면 회귀 없음)",
      re.search(r"\.guide-card-summary,\n", style) is not None)

# ================================================================== 5. dist 산출물
for folder in ("ko", "en", "zh-hant"):
    g = (DIST / folder / "guides/index.html").read_text(encoding="utf-8")
    h = (DIST / folder / "index.html").read_text(encoding="utf-8")
    check(f"dist {folder}/guides: 그룹 7·필터 칩 8·index 카드 28",
          g.count('data-guide-group="') == 7 and g.count("data-guide-filter=") == 8
          and g.count("guide-card--index") == 28)
    check(f"dist {folder}/guides: 요약에 '…' 없음", "…" not in "".join(
        re.findall(r'<p class="guide-card-summary">(.*?)</p>', g, re.S)))
    check(f"dist {folder}/: fallback 14·모노그램 0·+1 표시 11·nh-chip 22",
          h.count('class="nh-cover-fallback"') == 14 and h.count('class="nh-cover-monogram"') == 0
          and h.count('class="nh-extra"') == 11 and h.count('class="nh-chip"') == 22)
# 가이드 글 페이지(관련 카드)는 그대로 — guide-card--index 없음
art = (DIST / "ko/guides/silver-palace-weapons-implements-guide/index.html").read_text(encoding="utf-8")
check("dist 가이드 글: 관련 카드 기본 변형 유지(index 변형 없음)",
      "guide-card--index" not in art and art.count('class="card guide-card"') == 3
      and 'class="guide-card-top"' in art)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
