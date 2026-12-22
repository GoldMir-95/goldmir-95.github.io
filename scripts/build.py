#!/usr/bin/env python3
"""NEXA — 멀티게임 정보 플랫폼 정적 빌더.

게임을 플러그인처럼 끼워 넣는 구조입니다. 표준 라이브러리만 사용하며 `npm install`이 필요 없습니다.

    python3 scripts/build.py            # dist/ 생성
    python3 scripts/build.py --clean    # dist/ 비우고 새로 생성
    SITE_ORIGIN=https://example.com python3 scripts/build.py
    SITE_BASE_PATH=/gmeta-hub python3 scripts/build.py --clean   # 서브패스 배포

입력
    config.json                    사이트 주소·언어·분석/광고 ID
    data/registry.json             등록된 게임 목록(상태·모듈·테마·검색 키워드)
    data/apps.json                 site/extra/ 독립 허브의 이름·별칭·도구·상태·대표 이미지
    data/i18n.json                 플랫폼 공통 UI 문구 (ko/en/zh-Hant)
    data/pages.json                정책·소개 페이지(about·contact·privacy·terms) 본문
    data/guides/*.json             가이드 글 한 편 = 파일 하나 (게임 연결·태그·섹션·출처)
    data/games/<slug>/game_meta.json   게임 메타 (필수)
    data/games/<slug>/i18n.json        게임 전용 문구 (선택, 플랫폼 문구를 덮어씀)
    data/games/<slug>/characters.json  캐릭터 DB   (characters 모듈)
    data/games/<slug>/weapons.json     무기 데이터 (calculator 모듈, 없으면 weapons_sample.json)
    data/games/<slug>/locations.json   지도 데이터 (map 모듈)
    data/games/<slug>/updates.json     소식·수집 소스
    site/templates/base.html       페이지 껍데기
    site/static/                   css, js, img
    site/extra/                    독립 허브 앱(공통 크롬만 공유) — dist/ 루트로 복사. {{ORIGIN}}·{{BASE}}·{{BUILD_ID}} 치환

출력
    dist/{lang}/                                  멀티게임 허브
    dist/{lang}/{game}/                           게임 랜딩 (active=풀 허브, upcoming=출시 전 안내)
    dist/{lang}/{game}/characters/                캐릭터 DB
    dist/{lang}/{game}/tools/calculator/           피해 계산기
    dist/{lang}/{game}/map/                       지도 허브
    dist/{lang}/guides/                           가이드 목록
    dist/{lang}/guides/{slug}/                    가이드 글
    dist/{lang}/about/ · contact/ · privacy/ · terms/   소개·문의·개인정보처리방침·이용약관
    dist/{game}/                                  언어 자동 선택 바로가기
    dist/silver-palace/                          실버 팰리스 공략 허브 (site/extra/ 사본)
    dist/sitemap.xml · robots.txt · feed.xml · 404.html · _headers · ads.txt · .nojekyll
    dist/google<토큰>.html                        검색엔진 소유확인 파일 (config.json verification.google_html_file)
    dist/assets/data/search.json                  통합 검색 인덱스
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base64  # noqa: E402  (073-F 공유 카드 번들 디코드)
import game_data  # noqa: E402  (게임 자료 SSOT 로더 — data/game-data/ → assets/data/game-data/)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GAMES_DIR = DATA / "games"
GUIDES_DIR = DATA / "guides"
SITE = ROOT / "site"
DIST = ROOT / "dist"
EXTRA_DIR = SITE / "extra"

# 검색 별칭 — 게임 제목과 따로, 사람들이 실제로 입력하는 이름을 검색 인덱스에 더합니다.
# (예: 넷이즈 한국 공식 표기는 '무한대'라서 '무한대'로도 허브·계산기·지도가 잡혀야 합니다.)
# 초성(ㄹ·ㅇㅅ)·띄어쓰기 무시·간단한 오타 보정은 static/js/search.js 가 처리하므로 여기엔
# 사람들이 실제로 치는 '다른 이름'만 적습니다. 독립 허브(site/extra/)의 별칭은 data/apps.json 에 있습니다.
GAME_SEARCH_ALIASES = {
    "ananta": ["무한대", "무한대(ANANTA)", "무한대 아난타", "아난타", "ananta", "無限大", "노바시티", "project mugen"],
    "palworld-mobile": ["팰월드", "팰월드 모바일", "팰월드모바일", "palworld", "palworld mobile", "幻獸帕魯", "크래프톤"],
    "dednet": ["데드넷", "배그", "pubg", "배틀그라운드", "dednet", "ded.net", "pubg ded.net", "로그라이트"],
    "gta-6": ["gta", "gta6", "gta 6", "지타", "지티에이", "그타", "grand theft auto", "바이스시티", "vice city", "俠盜獵車手"],
}

# 게임별 대표 이미지 — site/static/img/games/<slug>.webp 한 장씩. 없으면 카드가 글자 타일로 물러납니다.
COVER_DIR = "img/games"

# NEXA 독자 심볼·공용 OG 이미지 — 허브·정책 페이지는 공용 한 장, 게임·가이드·
# 독립 허브는 타이틀별 카드(img/og/<slug>.jpg)를 씁니다(073-F).
# nexa-mark.svg·favicon.svg 는 scripts/nexa_mark.py, og-default.png 는
# scripts/make_og.py, 게임별 카드·PWA 아이콘은 scripts/make_share_assets.py 가 만듭니다.
BRAND_MARK_PATH = "/assets/img/nexa-mark.svg"
FAVICON_PATH = "/assets/img/favicon.svg"
APPLE_TOUCH_ICON_PATH = "/assets/img/apple-touch-icon.png"
OG_IMAGE_DEFAULT = "/assets/img/og-default.png"
# config.json 의 og_image_path 가 예전 기본값(og.png)이거나 비어 있으면 새 기본값을 씁니다.
OG_IMAGE_LEGACY = ("", "/assets/img/og.png", "assets/img/og.png")
OG_IMAGE_LEGACY_ALIAS = "/assets/img/og.png"
OG_CARD_DIR = "/assets/img/og"  # 073-F 타이틀별 공유 카드(<slug>.jpg, 1200×630)

# site/extra/ 독립 허브는 공통 템플릿을 쓰지 않으므로, build_extra() 가 아래 마크업을 같은 모양으로 바꿔 넣습니다.
BRAND_MARK_OLD = '<span class="nx-brand-mark" aria-hidden="true">N</span>'
BRAND_MARK_NEW = ('<span class="nx-brand-mark" aria-hidden="true">'
                  f'<img src="{{{{BASE}}}}{BRAND_MARK_PATH}" alt="" width="28" height="28" decoding="async">'
                  '</span>')
ICON_LINK_OLD = f'<link rel="icon" href="{{{{BASE}}}}{FAVICON_PATH}" type="image/svg+xml">'
ICON_LINK_NEW = (ICON_LINK_OLD +
                 f'\n<link rel="apple-touch-icon" href="{{{{BASE}}}}{APPLE_TOUCH_ICON_PATH}">')

# 정적 사전 렌더링(046-A 파일럿) — 독립 허브 원본에 이 자리표시자를 둔 허브만
# build_extra() 가 요약 문단+도구 링크 목록으로 바꿔 넣습니다. 없는 허브는 건너뛰고
# 빌드 로그에 남겨 점진 적용합니다. JS 는 이 섹션을 건드리지 않으므로 중복 렌더링이 없습니다.
PRERENDER_PLACEHOLDER = "<!--PRERENDER:SUMMARY-->"

# 게임 상태(game) ≠ 데이터 상태(data). 두 값을 따로 적어 카드·출시 일정·상세가 같은 값을 쓰게 합니다.
STATE_GAME_VALUES = ("live", "upcoming", "prereg")
STATE_DATA_VALUES = ("live", "preview")
# 카드의 NEW/UPDATED 배지 기준(일). since 는 허브·게임 공개일, updated 는 데이터를 마지막으로 손본 날.
NEW_WINDOW_DAYS = 21
UPDATED_WINDOW_DAYS = 2

# 게임 타이틀이 아니라 NEXA 가 직접 굴리는 플랫폼 도구 — 홈 통계의 '게임' 수,
# 킥커의 타이틀 수, '출시 일정' 표에서 제외합니다(카드·검색·네비에는 그대로 노출).
# 카드의 상태 표기도 게임과 다릅니다 — '도구 · 상시 운영' / '데이터 · 실시간·정기 갱신'.
PLATFORM_TOOLS = ("codes", "calendar", "my", "feed")

# '오늘의 NEXA'(P1 #08) — site/extra/ 독립 허브가 쓰는 게임 태그와 사이트 slug 가 다른 경우.
GAME_TAG_SLUG = {"silver": "silver-palace"}
# 숙제 목록(TASKS)이 있는 게임 중 MY NEXA 가 처음에 켜 두는 기본값 — my/index.html 의 DEFAULT_TASK_GAMES 와 같습니다.
TASK_DEFAULT_GAMES = ("silver-palace", "genshin", "wuwa", "starrail")
# 홈 '인기 게임'(⑤) 노출 순서 — 상단 메뉴에서 내려온 개별 게임을 앞에 둡니다.
POPULAR_GAMES = ("silver-palace", "lol", "ananta", "genshin", "starrail", "wuwa", "pokemon", "tft")
# 첫 방문 온보딩(#07)에 보여 줄 게임 — 대표 이미지가 있는 타이틀부터.
ONBOARD_GAMES = ("silver-palace", "lol", "ananta", "genshin", "starrail", "wuwa", "pokemon", "tft",
                 "arc-raiders", "maplestory", "sts2", "palworld-mobile")

# NEXA 공통 틀을 쓰지 않고 site/extra/ 에 통째로 두는 독립 허브 앱.
# build_extra() 가 dist/ 루트로 복사하며 {{ORIGIN}}·{{BASE}} 자리표시자를 실제 값으로 바꿉니다.
# card 는 허브 게임 그리드에 같은 모양으로 끼워 넣기 위한 정보입니다.
EXTRA_APPS = {
    "silver-palace": {
        "lang": "ko", "sitemap": True, "label_key": "nav.silver",
        "title_en": "Silver Palace",
        "release": "2026-12-14",
        "accent": "#d9b779",
        "mark": "S",
        "mods": [
            ("hub.silver.mod.roster", "#tab-roster"),
            ("hub.silver.mod.search", "#tab-search"),
            ("hub.silver.mod.routine", "#tab-routine"),
        ],
    },
    "lol": {
        "lang": "ko", "sitemap": True, "label_key": "nav.lol",
        "title_en": "League of Legends",
        "release_note_key": "hub.lol.release",
        "accent": "#c8aa6e",
        "mark": "L",
        "mods": [
            ("hub.lol.mod.mayhem", "#tab-mayhem"),
            ("hub.lol.mod.augments", "#tab-augments"),
            ("hub.lol.mod.solo", "#tab-solo"),
            ("hub.lol.mod.guide", "#tab-guide"),
        ],
    },
    "pokemon": {
        "lang": "ko", "sitemap": True, "label_key": "nav.pokemon",
        "title_en": "Pokémon Champions",
        "release_note_key": "hub.pokemon.release",
        "accent": "#f5c542",
        "mark": "P",
        "mods": [
            ("hub.pokemon.mod.rank", "#tab-rank"),
            ("hub.pokemon.mod.type", "#tab-type"),
            ("hub.pokemon.mod.team", "#tab-team"),
            ("hub.pokemon.mod.guide", "#tab-guide"),
        ],
    },
    "tft": {
        "lang": "ko", "sitemap": True, "label_key": "nav.tft",
        "title_en": "Teamfight Tactics",
        "release_note_key": "hub.tft.release",
        "accent": "#eab308",
        "mark": "TF",
        # mods 의 #앵커는 site/extra/tft/index.html 의 탭 버튼 id 와 같아야 합니다.
        "mods": [
            ("hub.tft.mod.decks", "#tab-decks"),
            ("hub.tft.mod.items", "#tab-items"),
            ("hub.tft.mod.aug", "#tab-aug"),
            ("hub.tft.mod.guide", "#tab-guide"),
        ],
    },
    "arc-raiders": {
        "lang": "ko", "sitemap": True, "label_key": "nav.arc-raiders",
        "title_en": "ARC Raiders",
        "release_note_key": "hub.arc-raiders.release",
        "accent": "#f97316",
        "mark": "AR",
        "mods": [
            ("hub.arc-raiders.mod.weapons", "#tab-weapons"),
            ("hub.arc-raiders.mod.planner", "#tab-planner"),
            ("hub.arc-raiders.mod.maps", "#tab-maps"),
            ("hub.arc-raiders.mod.guide", "#tab-guide"),
        ],
    },
    "wuwa": {
        "lang": "ko", "sitemap": True, "label_key": "nav.wuwa",
        "title_en": "Wuthering Waves",
        "release_note_key": "hub.wuwa.release",
        "accent": "#4fd3e0",
        "mark": "W",
        "mods": [
            ("hub.wuwa.mod.roster", "#tab-roster"),
            ("hub.wuwa.mod.tower", "#tab-tower"),
            ("hub.wuwa.mod.codes", "#tab-codes"),
        ],
    },
    "genshin": {
        "lang": "ko", "sitemap": True, "label_key": "nav.genshin",
        "title_en": "Genshin Impact",
        "release_note_key": "hub.genshin.release",
        "accent": "#60a5fa",
        "mark": "G",
        "mods": [
            ("hub.genshin.mod.roster", "#tab-roster"),
            ("hub.genshin.mod.reactions", "#tab-reactions"),
            ("hub.genshin.mod.codes", "#tab-codes"),
        ],
    },
    "starrail": {
        "lang": "ko", "sitemap": True, "label_key": "nav.starrail",
        "title_en": "Honkai: Star Rail",
        "release_note_key": "hub.starrail.release",
        "accent": "#d9b45a",
        "mark": "SR",
        "mods": [
            ("hub.starrail.mod.roster", "#tab-roster"),
            ("hub.starrail.mod.endgame", "#tab-endgame"),
            ("hub.starrail.mod.codes", "#tab-codes"),
        ],
    },
    "maplestory": {
        "lang": "ko", "sitemap": True, "label_key": "nav.maplestory",
        "title_en": "MapleStory",
        "release_note_key": "hub.maplestory.release",
        "accent": "#f0a83c",
        "mark": "M",
        "mods": [
            ("hub.maplestory.mod.jobs", "#tab-jobs"),
            ("hub.maplestory.mod.boss", "#tab-boss"),
            ("hub.maplestory.mod.starforce", "#tab-starforce"),
        ],
    },
    "sts2": {
        "lang": "ko", "sitemap": True, "label_key": "nav.sts2",
        "title_en": "Slay the Spire 2",
        "release_note_key": "hub.sts2.release",
        "accent": "#e3a03c",
        "mark": "S2",
        "mods": [
            ("hub.sts2.mod.cards", "#tab-cards"),
            ("hub.sts2.mod.builds", "#tab-builds"),
            ("hub.sts2.mod.patch", "#tab-patch"),
        ],
    },
    # 플랫폼 도구 — 게임 타이틀이 아니라 NEXA 가 직접 굴리는 유틸리티 허브.
    # 장르 묶음은 data/genres.json 의 "tools" 이고, 카드·검색 메타는 data/apps.json 에 있습니다.
    "codes": {
        "lang": "ko", "sitemap": True, "label_key": "nav.codes",
        "title_en": "Redeem Code Center",
        "release_note_key": "hub.codes.note",
        "accent": "#3ddc97",
        "mark": "RC",
        "mods": [
            ("hub.codes.mod.active", "#tab-active"),
            ("hub.codes.mod.expired", "#tab-expired"),
            ("hub.codes.mod.howto", "#tab-howto"),
        ],
    },
    "calendar": {
        "lang": "ko", "sitemap": True, "label_key": "nav.calendar",
        "title_en": "Game Calendar",
        "release_note_key": "hub.calendar.note",
        "accent": "#7ba6ff",
        "mark": "CAL",
        "mods": [
            ("hub.calendar.mod.list", "#tab-list"),
            ("hub.calendar.mod.month", "#tab-month"),
            ("hub.calendar.mod.info", "#tab-info"),
        ],
    },
    "my": {
        "lang": "ko", "sitemap": True, "label_key": "nav.my",
        "title_en": "My NEXA",
        "release_note_key": "hub.my.note",
        "accent": "#a78bfa",
        "mark": "MY",
        "mods": [
            ("hub.my.mod.overview", "#tab-overview"),
            ("hub.my.mod.tasks", "#tab-tasks"),
            ("hub.my.mod.roster", "#tab-roster"),
            ("hub.my.mod.codes", "#tab-codes"),
            ("hub.my.mod.advisor", "#tab-advisor"),
        ],
    },
    "feed": {
        "lang": "ko", "sitemap": True, "label_key": "nav.feed",
        "title_en": "Update Feed",
        "release_note_key": "hub.feed.note",
        "accent": "#3ddc97",
        "mark": "FD",
        # mods 의 #앵커는 site/extra/feed/index.html 의 탭 버튼 id 와 같아야 합니다.
        "mods": [
            ("hub.feed.mod.timeline", "#tab-all"),
            ("hub.feed.mod.week", "#tab-week"),
            ("hub.feed.mod.game", "#tab-game"),
        ],
    },
}

# 허브 첫 화면에서 바로 눌러 들어가는 실전 도구. (i18n 키, 게임 slug 또는 None, href)
HUB_TOOLS = [
    ("lol-aug", "lol", "#tab-mayhem"),
    ("lol-build", "lol", "#tab-mayhem"),
    ("pkm-type", "pokemon", "#tab-type"),
    ("pkm-rank", "pokemon", "#tab-rank"),
    ("sp-roster", "silver-palace", "#tab-roster"),
    ("sp-stamina", "silver-palace", "#tab-routine"),
    ("sp-search", "silver-palace", "#tab-search"),
    ("sp-cipher", "silver-palace", "#tab-cipher"),
    ("tft-decks", "tft", "#tab-decks"),
    ("tft-items", "tft", "#tab-items"),
    ("arc-weapons", "arc-raiders", "#tab-weapons"),
    ("arc-loadout", "arc-raiders", "#tab-planner"),
    ("wuwa-roster", "wuwa", "#tab-roster"),
    ("wuwa-tower", "wuwa", "#tab-tower"),
    ("ananta-calc", "ananta", "tools/calculator/"),
    ("ananta-map", "ananta", "map/"),
    ("ananta-chars", "ananta", "characters/"),
]

# 허브 첫 화면 오른쪽 바로가기. (i18n 키, 게임 slug 또는 None, href)
# 앞의 HUB_QUICK_VISIBLE 개만 펼친 채로 두고 나머지는 '더 보기' 뒤에 접어 둡니다 — 첫 화면에서
# 게임 목록이 보이도록 세로 길이를 줄이는 것이 목적입니다(P1 #06).
HUB_QUICK_VISIBLE = 5
HUB_QUICK_LINKS = [
    ("lol-aug", "lol", "#tab-mayhem"),
    ("pkm-type", "pokemon", "#tab-type"),
    ("sp-roster", "silver-palace", "#tab-roster"),
    ("tft-items", "tft", "#tab-items"),
    ("ananta-calc", "ananta", "tools/calculator/"),
    ("sp-stamina", "silver-palace", "#tab-routine"),
    ("arc-loadout", "arc-raiders", "#tab-planner"),
    ("wuwa-tower", "wuwa", "#tab-tower"),
    ("ananta-map", "ananta", "map/"),
]

# 게임과 무관한 플랫폼 페이지: id -> 언어 루트 기준 경로
STATIC_PAGES = {
    "guides": "guides/",
    "about": "about/",
    "contact": "contact/",
    "privacy": "privacy/",
    "terms": "terms/",
}
# ---------------------------------------------------------------- giscus 댓글
# 게임 허브·가이드 글 하단의 커뮤니티(댓글·팁·빌드 공유) 섹션.
# 스레드는 GitHub Discussions 의 "General" 카테고리에 페이지 주소(pathname)로 묶입니다.
GISCUS = {
    "repo": "GoldMir-95/goldmir-95.github.io",
    "repo_id": "R_kgDOWTwN6g",
    "category": "General",
    "category_id": "DIC_kwDOWTwN6s4DNiDc",
    "mapping": "pathname",
    "theme": "light",  # NEXA 기본 테마는 라이트 — 다크 선택 시 아래 스크립트가 위젯을 따라 바꿉니다.
}
# giscus 가 받는 언어 코드 (사이트 언어 → giscus data-lang)
GISCUS_LANGS = {"ko": "ko", "en": "en", "zh-Hant": "zh-TW"}
# 댓글을 붙이는 페이지 id. 정책·안내(about·contact·privacy·terms)·404 에는 붙이지 않습니다.
COMMENT_PAGES = {"home", "guides", "guide"}
# 독립 허브·본체 모두 라이트가 기본 테마이고, 밝은/어두운 전환 버튼이 있습니다.
# 위젯이 페이지 테마를 따라가도록 giscus 에 setConfig 를 postMessage 합니다(토글·OS 설정 모두 감시).
COMMENTS_THEME_SCRIPT = """<script>
(function () {
  var ORIGIN = "https://giscus.app";
  function currentTheme() {
    var t = document.documentElement.dataset.theme;
    if (t === "light" || t === "dark") return t;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  function sync() {
    var box = document.querySelector(".nx-comments-body");
    var frame = box && box.querySelector("iframe.giscus-frame");
    if (!frame || !frame.contentWindow) return;
    try { frame.contentWindow.postMessage({ giscus: { setConfig: { theme: currentTheme() } } }, ORIGIN); } catch (e) {}
  }
  var queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    setTimeout(function () { queued = false; sync(); }, 60);
  }
  try {
    new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) {
        if (records[i].attributeName === "data-theme") { schedule(); return; }
      }
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    var box = document.querySelector(".nx-comments-body");
    if (box) new MutationObserver(schedule).observe(box, { childList: true });
    if (window.matchMedia) {
      var mq = window.matchMedia("(prefers-color-scheme: light)");
      if (mq.addEventListener) mq.addEventListener("change", schedule);
    }
  } catch (e) {}
  window.addEventListener("load", schedule);
  schedule();
  setTimeout(schedule, 1500);
})();
</script>"""
GOOGLE_ADS_TXT_AUTHORITY = "f08c47fec0942fa0"

# page id -> 하위 경로 (게임 루트 기준)
PAGES = {
    "home": "",
    "characters": "characters/",
    "calculator": "tools/calculator/",
    "map": "map/",
}
MODULES = ["characters", "calculator", "map"]  # home은 항상 생성
PAGE_MODULE_FILE = {
    "characters": "characters.json",
    "calculator": "weapons.json",
    "map": "locations.json",
}
NAV_KEY = {"home": "nav.home", "characters": "nav.characters",
           "calculator": "nav.calculator", "map": "nav.map"}
TOOL_KEY = {"characters": "tool.characters", "calculator": "tool.calculator", "map": "tool.map"}
# 검색 드롭다운의 카테고리 배지 — 도감·터어표는 '통계', 계산기·지도는 '도구'.
PAGE_CAT = {"characters": "stats", "calculator": "tool", "map": "tool"}
PAGE_CAT_FALLBACK = "tool"

RAW_STRING_KEYS = {"calc.formula.html", "map.roadmap.html"}
OG_LOCALES = {"ko": "ko_KR", "en": "en_US", "zh-Hant": "zh_TW"}
HTML_LANGS = {"ko": "ko", "en": "en", "zh-Hant": "zh-Hant"}


# --------------------------------------------------------------------------- #
# 기반 유틸
# --------------------------------------------------------------------------- #
def load_json(path: Path, *, optional: bool = False, label: str = "") -> dict:
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        if optional:
            return {}
        die(f"데이터 파일을 찾을 수 없습니다: {label or path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        die(f"JSON 문법 오류 — {label or path.relative_to(ROOT)}: {exc}")
    return {}


def die(message: str) -> None:
    print(f"[build] 오류: {message}", file=sys.stderr)
    raise SystemExit(1)


def warn(message: str) -> None:
    print(f"[build] 경고: {message}", file=sys.stderr)


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def tr(value, lang: str) -> str:
    """{ko,en,zh-Hant} 사전이면 해당 언어를, 문자열이면 그대로 돌려줍니다."""
    if isinstance(value, dict):
        if lang in value:
            return value[lang]
        if "en" in value:
            return value["en"]
        for v in value.values():
            return v
        return ""
    return "" if value is None else str(value)


def tpl(template: str, **values) -> str:
    out = template
    for key, value in values.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def multi(value, lang: str, label: str) -> str:
    """{ko,en,zh-Hant} 사전에서 해당 언어만 꺼냅니다. 비어 있으면 빌드를 멈춥니다."""
    if isinstance(value, dict):
        text = value.get(lang)
        if not text:
            die(f"{label}: {lang} 번역이 없습니다.")
        return str(text)
    if value is None:
        return ""
    return str(value)


def require_langs(value, languages: list[str], label: str) -> None:
    """사전이면 모든 언어가 채워져 있는지 확인합니다(문자열은 통과)."""
    if isinstance(value, dict):
        for lang in languages:
            if not value.get(lang):
                die(f"{label}: {lang} 번역이 없습니다.")


def dedupe_keys(text: str) -> str:
    """검색 keys — registry 키워드와 별칭이 겹쳐도 한 번만 남김이나다(색인 크기 줄이기)."""
    seen: set[str] = set()
    out: list[str] = []
    for part in str(text or "").split():
        low = part.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append(part)
    return " ".join(out)


def block_texts(block: dict) -> list:
    """블록 하나에 들어 있는 모든 다국어 값(검증·읽기 시간 계산용)."""
    values: list = []
    if not isinstance(block, dict):
        return values
    if "text" in block:
        values.append(block["text"])
    for item in block.get("items", []) or []:
        values.append(item)
    for cell in block.get("head", []) or []:
        values.append(cell)
    for row in block.get("rows", []) or []:
        for cell in row:
            values.append(cell)
    return values


def render_blocks(blocks: list, lang: str, label: str) -> str:
    """가이드·정책 페이지가 함께 쓰는 작은 본문 블록 렌더러.

    블록 타입: p · h3 · note · ul/ol(list) · table
    """
    out: list[str] = []
    for index, block in enumerate(blocks):
        where = f"{label} blocks[{index}]"
        if not isinstance(block, dict):
            die(f"{where}: 객체가 아닙니다.")
        kind = block.get("type")
        if kind == "p":
            out.append(f"<p>{esc(multi(block.get('text'), lang, where))}</p>")
        elif kind == "h3":
            out.append(f"<h3>{esc(multi(block.get('text'), lang, where))}</h3>")
        elif kind == "note":
            out.append(f'<div class="note-block">{esc(multi(block.get("text"), lang, where))}</div>')
        elif kind in ("list", "ul", "ol"):
            ordered = kind == "ol" or bool(block.get("ordered"))
            tag = "ol" if ordered else "ul"
            items = block.get("items") or []
            if not items:
                die(f"{where}: list 에 items 가 없습니다.")
            body = "".join(f"<li>{esc(multi(item, lang, where))}</li>" for item in items)
            out.append(f"<{tag}>{body}</{tag}>")
        elif kind == "table":
            head = block.get("head") or []
            rows = block.get("rows") or []
            if not head or not rows:
                die(f"{where}: table 에 head/rows 가 필요합니다.")
            head_html = "".join(f"<th>{esc(multi(cell, lang, where))}</th>" for cell in head)
            rows_html = "".join(
                "<tr>" + "".join(f"<td>{esc(multi(cell, lang, where))}</td>" for cell in row) + "</tr>"
                for row in rows
            )
            out.append('<div class="table-wrap"><table class="data"><thead><tr>'
                       + head_html + "</tr></thead><tbody>" + rows_html + "</tbody></table></div>")
        else:
            die(f"{where}: 알 수 없는 블록 type {kind!r} — p, h3, note, list, table 만 씁니다.")
    return "\n".join(out)


def text_length(value) -> int:
    if isinstance(value, dict):
        return sum(len(str(v)) for v in value.values() if v)
    return len(str(value or ""))


def reading_minutes(value, lang: str) -> int:
    """언어별 글자 수로 대략적인 읽기 시간(분)을 계산합니다."""
    per_minute = {"ko": 480, "en": 1050, "zh-Hant": 620}.get(lang, 900)
    return max(1, round(text_length(value) / per_minute))


def fmt_int(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "—"


def fmt_num(value, decimals: int = 2) -> str:
    if value is None:
        return "—"
    number = round(float(value), decimals)
    if decimals == 0:
        return f"{int(number):,}"
    return f"{number:,}"


def slugify_lang(lang: str) -> str:
    return {"zh-Hant": "zh-hant"}.get(lang, lang.lower())


def normalize_base_path(value: str | None) -> str:
    """서브패스 배포용 접두사. '' 또는 '/gmeta-hub' 형태로 정리합니다."""
    text = (value or "").strip()
    if not text or text == "/":
        return ""
    if "://" in text:
        die(f"base_path 는 경로만 넣으세요 (예: /gmeta-hub). 지금: {text!r}")
    if not text.startswith("/"):
        text = "/" + text
    return text.rstrip("/")


def build_id(paths: list[Path]) -> str:
    digest = hashlib.sha1()
    for path in sorted(paths):
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


# --------------------------------------------------------------------------- #
# 다국어 문자열
# --------------------------------------------------------------------------- #
class Strings:
    """여러 문구 파일을 우선순위대로 합칩니다(뒤 파일이 앞 파일을 덮어씀)."""

    def __init__(self, payloads: list[dict], languages: list[str]):
        self.languages = languages
        self.raw: dict[str, dict] = {}
        for payload in payloads:
            self.raw.update(payload.get("strings", {}))

    def has(self, key: str) -> bool:
        return key in self.raw

    def get(self, key: str, lang: str) -> str:
        entry = self.raw.get(key)
        if entry is None:
            die(f"i18n 키가 없습니다: {key}")
        text = tr(entry, lang)
        if not text:
            die(f"i18n 번역이 비어 있습니다: {key} ({lang})")
        return text

    def raw_value(self, key: str, lang: str) -> str:
        if key not in RAW_STRING_KEYS:
            die(f"{key}는 raw 허용 목록에 없습니다.")
        return self.get(key, lang)

    def validate(self, label: str) -> list[str]:
        problems = []
        for key, entry in self.raw.items():
            if not isinstance(entry, dict):
                problems.append(f"{label}: {key} — 사전이 아님")
                continue
            for lang in self.languages:
                if not entry.get(lang):
                    problems.append(f"{label}: {key} — {lang} 번역 없음")
        return problems


# --------------------------------------------------------------------------- #
# 게임 (플러그인 단위)
# --------------------------------------------------------------------------- #
class Game:
    def __init__(self, entry: dict, platform_languages: list[str]):
        self.slug: str = entry["slug"]
        self.status: str = entry.get("status", "upcoming")
        self.order: int = entry.get("order", 99)
        self.modules: list[str] = list(entry.get("modules", ["home"]))
        self.theme: dict = entry.get("theme", {})
        self.keywords: list[str] = entry.get("search_keywords", [])
        self.dir = ROOT / entry["data_dir"]

        self.meta = load_json(self.dir / "game_meta.json", label=f"data/games/{self.slug}/game_meta.json")
        self.i18n_payload = load_json(self.dir / "i18n.json", optional=True)

        self.characters = load_json(self.dir / "characters.json", optional=True)
        self.locations = load_json(self.dir / "locations.json", optional=True)
        self.updates = load_json(self.dir / "updates.json", optional=True)
        self.home = load_json(self.dir / "home.json", optional=True)
        weapons_path = self.dir / "weapons.json"
        if weapons_path.exists():
            self.weapons = load_json(weapons_path)
            self.weapons_source = "weapons.json"
        else:
            self.weapons = load_json(self.dir / "weapons_sample.json", optional=True)
            self.weapons_source = "weapons_sample.json"

        self.S = Strings([self.i18n_payload], platform_languages)

        if not self.meta:
            die(f"data/games/{self.slug}/game_meta.json 이 비어 있습니다.")

    # ---- 표시값 ---- #
    def title(self, lang: str) -> str:
        return tr(self.meta.get("titles"), lang) or self.slug

    def title_en(self) -> str:
        return tr(self.meta.get("titles"), "en")

    def release_display(self, lang: str) -> str:
        display = self.meta.get("release_date_display")
        if display:
            return tr(display, lang)
        window = self.meta.get("release_window") or {}
        if window.get("year_start"):
            year = window["year_start"]
            if window.get("year_end") and window["year_end"] != year:
                return f"{year}–{window['year_end']}"
            return str(year)
        return ""

    def release_iso(self) -> str:
        return self.meta.get("release_date") or ""

    def genres(self, lang: str) -> str:
        out = []
        for genre in self.meta.get("genres", []):
            out.append(tr(genre.get("label"), lang) if isinstance(genre, dict) else str(genre))
        return ", ".join(g for g in out if g)

    def theme_value(self, key: str, fallback: str) -> str:
        return self.theme.get(key) or fallback

    def modules_active(self) -> list[str]:
        return ["home"] + [m for m in MODULES if m in self.modules]

    def has_weapons_data(self) -> bool:
        return bool(self.weapons.get("weapons"))

    # ---- 검증 ---- #
    def validate(self) -> list[str]:
        warnings: list[str] = []
        if self.status not in ("active", "upcoming"):
            die(f"{self.slug}: status 는 active 또는 upcoming 이어야 합니다 (지금: {self.status!r})")
        unknown = [m for m in self.modules if m not in ["home"] + MODULES]
        if unknown:
            die(f"{self.slug}: 알 수 없는 모듈 {unknown} — 사용 가능: home, {', '.join(MODULES)}")

        for module in MODULES:
            if module not in self.modules:
                continue
            if module == "calculator":
                if not self.has_weapons_data():
                    die(f"{self.slug}: calculator 모듈을 켰지만 data/games/{self.slug}/weapons(.json|_sample.json) 에 무기 데이터가 없습니다.")
                continue
            path = self.dir / PAGE_MODULE_FILE[module]
            if not path.exists():
                die(f"{self.slug}: {module} 모듈을 켰지만 {path.relative_to(ROOT)} 가 없습니다.")

        if self.meta.get("slug") and self.meta["slug"] != self.slug:
            die(f"{self.slug}: game_meta.json 의 slug({self.meta['slug']})가 registry와 다릅니다.")

        if self.status == "active":
            release = self.release_iso()
            if not release:
                die(f"{self.slug}: active 게임은 game_meta.release_date 가 필요합니다.")
            try:
                datetime.fromisoformat(release.replace("Z", "+00:00"))
            except ValueError:
                die(f"{self.slug}: release_date 형식이 올바르지 않습니다: {release!r}")

        for fact in self.meta.get("facts", []):
            if not fact.get("source_url"):
                warnings.append(f"{self.slug}: fact {fact.get('id')} — source_url 없음")
            if not fact.get("verified_at"):
                warnings.append(f"{self.slug}: fact {fact.get('id')} — verified_at 없음")

        legend = self.characters.get("status_legend", {})
        for person in self.characters.get("characters", []):
            if legend and person.get("status") not in legend:
                die(f"{self.slug}/characters.json: {person.get('id')} 의 status가 status_legend에 없습니다.")
            if not person.get("source_url"):
                warnings.append(f"{self.slug}: character {person.get('id')} — source_url 없음")

        for item in self.updates.get("items", []):
            if not item.get("url"):
                warnings.append(f"{self.slug}: update {item.get('id')} — url 없음")

        for weapon in self.weapons.get("weapons", []):
            if not weapon.get("sample") and self.weapons_source == "weapons_sample.json":
                warnings.append(f"{self.slug}: weapon {weapon.get('id')} — sample 플래그 없음(샘플 파일)")

        problems = self.S.validate(f"data/games/{self.slug}/i18n.json")
        if problems:
            die("게임 문구 검증 실패:\n  - " + "\n  - ".join(problems[:20]))
        return warnings

    # ---- 검색 인덱스 ---- #
    def search_entries(self, lang: str, url_for, t) -> list[dict]:
        name = self.title(lang)
        status_label = t(f"badge.{self.status}", lang, self)
        keys = [name, self.title_en(), self.slug, self.meta.get("developer", ""),
                self.meta.get("publisher", "")] + self.keywords
        entries = [{
            "kind": "game",
            "cat": "game",
            "title": name,
            "sub": tr(self.meta.get("card", {}).get("summary"), lang) or t(f"status.{self.status}", lang, self),
            "url": url_for(lang, self, "home"),
            "badge": status_label,
            "keys": " ".join(k for k in keys if k),
        }]
        for module in MODULES:
            if module not in self.modules:
                continue
            entries.append({
                "kind": "page",
                "cat": PAGE_CAT.get(module, PAGE_CAT_FALLBACK),
                "title": f"{name} · {t(NAV_KEY[module], lang, self)}",
                "sub": t(f"{TOOL_KEY[module]}.desc", lang, self),
                "url": url_for(lang, self, module),
                "badge": t("search.kind.page", lang, self),
                "keys": " ".join(k for k in [name, t(NAV_KEY[module], lang, self),
                                             t(f"{TOOL_KEY[module]}.title", lang, self),
                                             module] + self.keywords if k),
            })
        for person in self.characters.get("characters", []):
            person_name = tr(person.get("name"), lang)
            entries.append({
                "kind": "character",
                "cat": "character",
                "title": person_name,
                "sub": tr(person.get("role"), lang),
                "url": url_for(lang, self, "characters") + f"#char-{person['id']}",
                "badge": t("search.kind.character", lang, self),
                "keys": " ".join(filter(None, [
                    person_name, tr(person.get("name"), "en"), tr(person.get("name"), "ko"),
                    tr(person.get("role"), lang), person.get("affiliation", ""),
                    tr(person.get("weapon"), lang), name,
                ])),
            })
        return entries


# --------------------------------------------------------------------------- #
# 가이드 (글 한 편 = JSON 파일 하나)
# --------------------------------------------------------------------------- #
class Guide:
    """data/guides/<slug>.json 하나를 읽어 한 편의 글로 다룹니다.

    새 글은 파일을 하나 더 넣고 다시 빌드하면 됩니다(코드 수정 없음).
    """

    def __init__(self, path: Path, languages: list[str], game_slugs: set[str]):
        self.path = path
        self.languages = languages
        label = f"data/guides/{path.name}"
        payload = load_json(path, label=label)
        if not isinstance(payload, dict) or not payload:
            die(f"{label}: 내용이 비어 있습니다.")
        self.data = payload
        self.slug = str(payload.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", self.slug):
            die(f"{label}: slug 는 소문자·숫자·하이픈만 쓸 수 있습니다 (지금: {self.slug!r})")
        if self.slug != path.stem:
            die(f"{label}: 파일 이름과 slug({self.slug})가 다릅니다.")
        self.game = payload.get("game") or None
        if self.game and self.game not in game_slugs:
            die(f"{label}: game({self.game})이 registry.json 에 없습니다.")
        self.published_at = str(payload.get("published_at") or "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.published_at):
            die(f"{label}: published_at 은 YYYY-MM-DD 형식이어야 합니다.")
        self.updated_at = str(payload.get("updated_at") or self.published_at)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.updated_at):
            die(f"{label}: updated_at 은 YYYY-MM-DD 형식이어야 합니다.")
        self.tags = [str(t) for t in (payload.get("tags") or [])]
        self.sections = payload.get("sections") or []
        self.faq = payload.get("faq") or []
        self.sources = payload.get("sources") or []
        self._label = label

    # ---- 표시값 ---- #
    def title(self, lang: str) -> str:
        return multi(self.data.get("title"), lang, f"{self._label} title")

    def summary(self, lang: str) -> str:
        return multi(self.data.get("summary"), lang, f"{self._label} summary")

    def minutes(self, lang: str) -> int:
        return reading_minutes(self.body_texts(lang), lang)

    def body_texts(self, lang: str) -> list:
        """한 언어의 본문 글자 수를 세기 위한 문자열 목록."""
        raw: list = [self.data.get("title"), self.data.get("summary")]
        for section in self.sections:
            raw.append(section.get("title"))
            for block in section.get("blocks", []):
                raw.extend(block_texts(block))
        for item in self.faq:
            raw.append(item.get("q"))
            raw.append(item.get("a"))
        texts = []
        for value in raw:
            if isinstance(value, dict):
                texts.append(value.get(lang) or "")
            elif value:
                texts.append(str(value))
        return texts

    def search_blob(self, lang: str) -> str:
        return " ".join(filter(None, [self.title(lang), " ".join(self.tags),
                                     self.data.get("title", {}).get("en", "")]))

    # ---- 검증 ---- #
    def validate(self) -> list[str]:
        warnings: list[str] = []
        label = self._label
        for key in ("title", "summary"):
            if not isinstance(self.data.get(key), dict):
                die(f"{label}: {key} 는 {{ko,en,zh-Hant}} 사전이어야 합니다.")
            require_langs(self.data.get(key), self.languages, f"{label} {key}")
        if not self.sections:
            die(f"{label}: sections 가 비어 있습니다.")
        ids: set[str] = set()
        for index, section in enumerate(self.sections):
            where = f"{label} sections[{index}]"
            section_id = str(section.get("id") or "")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section_id):
                die(f"{where}: id 는 소문자·숫자·하이픈만 쓸 수 있습니다 (지금: {section_id!r})")
            if section_id in ids:
                die(f"{where}: section id 중복 — {section_id}")
            ids.add(section_id)
            if not section.get("title"):
                die(f"{where}: title 이 없습니다.")
            require_langs(section.get("title"), self.languages, f"{where} title")
            blocks = section.get("blocks") or []
            if not blocks:
                die(f"{where}: blocks 가 비어 있습니다.")
            for block in blocks:
                for value in block_texts(block):
                    require_langs(value, self.languages, f"{where} block")
        for index, item in enumerate(self.faq):
            require_langs(item.get("q"), self.languages, f"{label} faq[{index}] q")
            require_langs(item.get("a"), self.languages, f"{label} faq[{index}] a")
        for index, source in enumerate(self.sources):
            if not source.get("url"):
                die(f"{label} sources[{index}]: url 이 없습니다.")
            if not source.get("verified_at"):
                warnings.append(f"{label} sources[{index}]: verified_at 없음")
        if not self.sources:
            warnings.append(f"{label}: sources 가 없습니다 — 근거 링크를 넣어 주세요.")
        return warnings


# --------------------------------------------------------------------------- #
# 사이트
# --------------------------------------------------------------------------- #
class Site:
    def __init__(self, origin: str, base_path: str | None = None):
        self.config = load_json(ROOT / "config.json")
        self.registry = load_json(ROOT / self.config.get("registry_path", "data/registry.json"))
        self.languages: list[str] = self.config.get("languages", ["ko", "en", "zh-Hant"])
        self.default_lang: str = self.config.get("default_language", "en")
        self.slugs: dict[str, str] = self.config.get("lang_slugs", {})
        self.site_name = self.config.get("site_name", "NEXA")
        self.origin = origin.rstrip("/")
        self.base_path = normalize_base_path(
            base_path if base_path is not None else
            (os.environ["SITE_BASE_PATH"] if "SITE_BASE_PATH" in os.environ
             else self.config.get("base_path"))
        )
        self.contact_email = (self.config.get("contact_email") or "").strip()
        self.build_date = os.environ.get("BUILD_DATE") or datetime.now(timezone.utc).strftime("%Y-%m-%d")

        self.platform_payload = load_json(DATA / "i18n.json")
        self.P = Strings([self.platform_payload], self.languages)

        entries = self.registry.get("games", [])
        if not entries:
            die("data/registry.json 에 게임이 하나도 없습니다.")
        self.games: list[Game] = [Game(e, self.languages) for e in entries]
        seen: set[str] = set()
        for game in self.games:
            if game.slug in seen:
                die(f"registry.json: slug 중복 — {game.slug}")
            seen.add(game.slug)
        self.games.sort(key=lambda g: g.order)
        self.default_game = self.registry.get("default_game") or self.games[0].slug
        if self.default_game not in seen:
            die(f"registry.json: default_game({self.default_game})이 등록된 게임이 아닙니다.")
        self.by_slug = {g.slug: g for g in self.games}

        # 장르 묶음 — 상단 '전체 게임' 드롭다운과 홈 장르 필터가 이 한 목록을 같이 씁니다.
        self.genres_data = load_json(DATA / "genres.json", label="data/genres.json")
        self.genre_groups = self.resolve_genres()
        self.genre_of = {item["slug"]: group["id"]
                         for group in self.genre_groups for item in group["items"]
                         if item["kind"] == "game"}
        self.nav_quick = self.resolve_nav_quick()

        self.pages_data = load_json(DATA / "pages.json", label="data/pages.json")
        # site/extra/ 독립 허브의 검색·표시 메타 (없으면 EXTRA_APPS 값으로 최소 정보만 만듭니다)
        self.apps_meta: dict = load_json(DATA / "apps.json", optional=True).get("apps") or {}
        self.source_labels = load_json(DATA / "source-labels.json", optional=True).get("labels") or {}
        # 061-A 검색 유입: 독립 허브 관련 링크·FAQ 단일 소스(data/seo-related.json).
        self.seo_related = load_json(DATA / "seo-related.json", label="data/seo-related.json")
        for slug in self.seo_related.get("codes_for") or []:
            if slug not in EXTRA_APPS:
                die(f"data/seo-related.json codes_for: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
        for slug, faq in (self.seo_related.get("faq") or {}).items():
            if slug not in EXTRA_APPS:
                die(f"data/seo-related.json faq: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
            if not faq or any(not str(i.get("q") or "").strip() or not str(i.get("a") or "").strip()
                              for i in faq):
                die(f"data/seo-related.json faq.{slug}: q/a 가 빈 항목이 있습니다.")
        self.guides: list[Guide] = []
        if GUIDES_DIR.exists():
            for path in sorted(GUIDES_DIR.glob("*.json")):
                self.guides.append(Guide(path, self.languages, set(self.by_slug)))
        guide_slugs: set[str] = set()
        for guide in self.guides:
            if guide.slug in guide_slugs:
                die(f"data/guides: slug 중복 — {guide.slug}")
            guide_slugs.add(guide.slug)
        self.guides.sort(key=lambda g: (g.published_at, g.slug), reverse=True)

        assets = list((SITE / "static").rglob("*")) + list(DATA.rglob("*.json")) + [ROOT / "config.json"]
        self.build_id = build_id([p for p in assets if p.is_file()])
        self.template = (SITE / "templates" / "base.html").read_text(encoding="utf-8")
        self.warnings: list[str] = []

    # ---------------- 경로 ---------------- #
    def slug(self, lang: str) -> str:
        return self.slugs.get(lang, slugify_lang(lang))

    def site_url(self, lang: str, path: str = "") -> str:
        """언어 루트 기준 내부 주소. base_path(서브패스 배포)를 앞에 붙입니다."""
        return f"{self.base_path}/{self.slug(lang)}/{path}"

    def url(self, lang: str, game: Game | None, page: str) -> str:
        if page == "hub" or game is None:
            return self.site_url(lang)
        return self.site_url(lang, f"{game.slug}/" + PAGES[page])

    def static_url(self, lang: str, page_id: str) -> str:
        return self.site_url(lang, STATIC_PAGES[page_id])

    def guide_url(self, lang: str, guide: Guide) -> str:
        return self.site_url(lang, f"guides/{guide.slug}/")

    def asset_url(self, path: str) -> str:
        return f"{self.base_path}/{path.lstrip('/')}"

    def og_image_path(self, slug: str = "") -> str:
        """OG 대표 이미지 경로 — 타이틀 카드가 있으면 그 카드, 없으면 공용 이미지.

        073-F: 전 페이지가 공용 한 장이면 카카오·디스코드·검색 미리보기에서
        게임 구분이 안 됩니다. 카드 파일이 실제로 있을 때만 쓰고, 없으면
        공용 이미지로 물러나 깨진 미리보기를 만들지 않습니다.
        config.json 이 예전 기본값이면 새 기본값(og-default.png)을 씁니다.
        """
        # 카드 원본은 바이너리 push 불가로 base64 번들에 보관(copy_static이 풂).
        try:
            import share_assets_data as _share
            _has_card = f"img/og/{slug}.jpg" in _share.ASSETS
        except Exception:
            _has_card = False
        if slug and (_has_card or (SITE / "static" / "img" / "og" / f"{slug}.jpg").exists()):
            return f"{OG_CARD_DIR}/{slug}.jpg"
        configured = str(self.config.get("og_image_path") or "").strip()
        if configured in OG_IMAGE_LEGACY:
            return OG_IMAGE_DEFAULT
        return configured if configured.startswith("/") else "/" + configured

    def og_image_url(self, slug: str = "") -> str:
        return f"{self.origin}{self.asset_url(self.og_image_path(slug))}"

    def rss_url(self, lang: str) -> str:
        """073-F: 언어별 RSS 주소. 루트 /feed.xml 은 기본 언어판 호환용으로 유지."""
        return f"{self.base_path}/{self.slug(lang)}/feed.xml"

    def logo_url(self) -> str:
        """조직 로고(정사각) — OG 카드(1200×630)를 로고로 쓰면 검색 결과에서 잘립니다."""
        return f"{self.origin}{self.asset_url(APPLE_TOUCH_ICON_PATH)}"

    def url_by_lang(self, build) -> dict[str, str]:
        return {lang: build(lang) for lang in self.languages}

    def abs_url(self, lang: str, game: Game | None, page: str) -> str:
        return f"{self.origin}{self.url(lang, game, page)}"

    # ---------------- 장르 묶음 ---------------- #
    def resolve_genres(self) -> list[dict]:
        """data/genres.json 을 게임 객체로 풀어 둡니다. 빠지거나 겹친 게임은 빌드를 멈춥니다."""
        data = self.genres_data
        soon_map = data.get("soon") or {}
        groups: list[dict] = []
        placed: dict[str, str] = {}
        for entry in data.get("genres") or []:
            genre_id = str(entry.get("id") or "")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", genre_id):
                die(f"data/genres.json: genre id 는 소문자·숫자·하이픈으로 지정하세요 (지금: {genre_id!r})")
            items: list[dict] = []
            for raw in entry.get("games") or []:
                if raw.get("slug"):
                    slug = str(raw["slug"])
                    game = self.by_slug.get(slug)
                    if game is None and slug not in EXTRA_APPS:
                        die(f"data/genres.json: 등록되지 않은 게임 {slug} — registry 또는 EXTRA_APPS 에 먼저 등록하세요.")
                    if slug in placed:
                        die(f"data/genres.json: {slug} 가 {placed[slug]} 와 {genre_id} 두 장르에 있습니다.")
                    placed[slug] = genre_id
                    items.append({"kind": "game", "slug": slug, "genre": genre_id, "game": game})
                elif raw.get("soon"):
                    key = str(raw["soon"])
                    meta = soon_map.get(key) or {}
                    if not meta.get("name_key"):
                        die(f"data/genres.json: soon.{key} 에 name_key 가 없습니다.")
                    items.append({"kind": "soon", "slug": key, "genre": genre_id, "meta": meta})
                else:
                    die(f"data/genres.json: genres.{genre_id} 의 games 항목에는 slug 또는 soon 이 필요합니다.")
            groups.append({"id": genre_id, "items": items})
        if not groups:
            die("data/genres.json: genres 배열이 비어 있습니다.")
        missing = [slug for slug in list(self.by_slug) + list(EXTRA_APPS) if slug not in placed]
        if missing:
            die(f"data/genres.json: 장르가 정해지지 않은 게임 {', '.join(missing)}")
        return groups

    def resolve_nav_quick(self) -> list[dict]:
        """상단에 고정으로 남길 바로가기 — data/genres.json 의 nav_quick.

        계획서(#06)에 따라 개별 게임 대신 플랫폼 도구(my·codes·calendar·feed)를 둡니다.
        icon 은 화면에만 보이는 글자입니다(aria-hidden).
        """
        quick = []
        for raw in self.genres_data.get("nav_quick") or []:
            slug = str(raw.get("slug") or "")
            if slug not in self.by_slug and slug not in EXTRA_APPS:
                die(f"data/genres.json: nav_quick 의 {slug} 는 등록된 게임이 아닙니다.")
            key = str(raw.get("label_key") or "")
            if not key:
                die(f"data/genres.json: nav_quick 의 {slug} 에 label_key 가 없습니다.")
            quick.append({"slug": slug, "label_key": key, "icon": str(raw.get("icon") or "")})
        return quick

    def genre_items(self) -> list[dict]:
        return [item for group in self.genre_groups for item in group["items"]]

    def soon_items(self) -> list[dict]:
        return [item for item in self.genre_items() if item["kind"] == "soon"]

    def game_href(self, lang: str, slug: str) -> str:
        """게임 홈 주소 — 독립 허브(site/extra/)는 언어 없는 루트 주소를 씁니다."""
        if slug in EXTRA_APPS:
            return self.extra_app_href(slug)
        return self.url(lang, self.by_slug[slug], "home")

    def game_nav_label(self, lang: str, slug: str) -> str:
        if slug in EXTRA_APPS:
            return self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)
        key = f"nav.{slug.replace('-', '')}"
        return self.P.get(key, lang) if self.P.has(key) else self.by_slug[slug].title(lang)

    def genre_label(self, genre_id: str, lang: str) -> str:
        return self.P.get(f"genre.{genre_id}", lang)
    def genre_sub(self, genre_id: str, lang: str) -> str:
        return self.P.get(f"genre.{genre_id}.sub", lang)

    # ---------------- 독립 허브 메타 (data/apps.json) ---------------- #
    def app_meta(self, slug: str) -> dict:
        return self.apps_meta.get(slug) or {}

    def app_label(self, slug: str, lang: str) -> str:
        """상단 네비·카드에 쓰는 이름 — data/apps.json 의 name 이 있으면 그것을 씁니다."""
        name = self.app_meta(slug).get("name")
        if isinstance(name, dict) and tr(name, lang):
            return tr(name, lang)
        return self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)

    def app_name_en(self, slug: str) -> str:
        name = self.app_meta(slug).get("name")
        if isinstance(name, dict) and name.get("en"):
            return str(name["en"])
        return EXTRA_APPS[slug].get("title_en", "")

    def app_accent(self, slug: str) -> str:
        return EXTRA_APPS[slug].get("accent", "#d9b779")

    def cover_url(self, slug: str) -> str:
        """게임별 대표 이미지 — site/static/img/games/<slug>.webp 가 있을 때만."""
        if (SITE / "static" / COVER_DIR / f"{slug}.webp").is_file():
            return self.asset_url(f"/assets/{COVER_DIR}/{slug}.webp")
        return ""

    # ---- 상태(게임 ≠ 데이터) ---- #
    def _days_since(self, value: str) -> int | None:
        """기준일에서 오늘(빌드 날짜)까지 지난 일수. 날짜가 아니면 None."""
        text = str(value or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return None
        try:
            then = datetime.strptime(text, "%Y-%m-%d").date()
            today = datetime.strptime(str(self.build_date)[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
        return (today - then).days

    def game_states(self, game: Game) -> tuple[str, str]:
        """(게임 상태, 데이터 상태). game_meta.states 를 먼저 보고, 없으면 발매일·모듈로 정합니다."""
        states = game.meta.get("states") or {}
        game_state = states.get("game")
        if game_state not in STATE_GAME_VALUES:
            release = game.release_iso()
            if game.status == "active" and release:
                days = self._days_since(release)
                if days is not None and days >= 0:
                    game_state = "live"
                elif (game.meta.get("preregistration") or {}).get("status") == "confirmed":
                    game_state = "prereg"
                else:
                    game_state = "upcoming"
            else:
                game_state = "upcoming"
        data_state = states.get("data")
        if data_state not in STATE_DATA_VALUES:
            data_state = "live" if any(m in game.modules for m in MODULES) else "preview"
        return game_state, data_state

    def app_states(self, slug: str) -> tuple[str, str]:
        states = self.app_meta(slug).get("states") or {}
        game_state = states.get("game") if states.get("game") in STATE_GAME_VALUES else "live"
        data_state = states.get("data") if states.get("data") in STATE_DATA_VALUES else "live"
        return game_state, data_state

    def app_state_text(self, slug: str, lang: str) -> str:
        """검색 결과 부제용 상태 두 값 — 플랫폼 도구는 도구 전용 라벨을 씁니다."""
        game_state, data_state = self.app_states(slug)
        if slug in PLATFORM_TOOLS:
            return (f'{self._tool_state_text("state.tool", game_state, "state.game", lang)} · '
                    f'{self._tool_state_text("state.tool.data", data_state, "state.data", lang)}')
        return (f'{self.P.get("state.game." + game_state, lang)} · '
                f'{self.P.get("state.data." + data_state, lang)}')

    def _tool_state_text(self, key_prefix: str, value: str, fallback_prefix: str, lang: str) -> str:
        """도구 전용 상태 문구가 있으면 그것을, 없으면 게임 상태 문구를 그대로 씁니다."""
        key = f"{key_prefix}.{value}"
        return self.P.get(key if self.P.has(key) else f"{fallback_prefix}.{value}", lang)

    def state_pair(self, game_state: str, data_state: str, lang: str, *, cls: str = "",
                   tool: bool = False) -> str:
        """게임 상태와 데이터 상태를 라벨과 함께 따로 보여 줍니다(카드·출시 일정·상세가 같은 값 사용).

        tool=True 는 플랫폼 도구(codes·calendar·my) 카드용 — '게임 상태 · 정식 출시' 대신
        '도구 · 상시 운영' / '데이터 · 실시간·정기 갱신' 으로 적습니다.
        """
        if tool:
            cells = (
                ("game", game_state, self.P.get("state.label.tool", lang),
                 self._tool_state_text("state.tool", game_state, "state.game", lang)),
                ("data", data_state, self.P.get("state.label.data", lang),
                 self._tool_state_text("state.tool.data", data_state, "state.data", lang)),
            )
        else:
            cells = (
                ("game", game_state, self.P.get("state.label.game", lang), self.P.get(f"state.game.{game_state}", lang)),
                ("data", data_state, self.P.get("state.label.data", lang), self.P.get(f"state.data.{data_state}", lang)),
            )
        body = "".join(
            f'<span class="state-chip" data-state="{esc(value)}" data-kind="{kind}">'
            f'<i>{esc(label)}</i><b>{esc(text)}</b></span>'
            for kind, value, label, text in cells
        )
        return f'<span class="state-pair{" " + cls if cls else ""}">{body}</span>'

    def card_badge(self, since: str, updated: str) -> str:
        """NEW / UPDATED 배지 — 공개 직후는 NEW, 최근에 데이터를 손봤으면 UPDATED."""
        days_new = self._days_since(since)
        if days_new is not None and 0 <= days_new <= NEW_WINDOW_DAYS:
            return "new"
        days_upd = self._days_since(updated)
        if days_upd is not None and 0 <= days_upd <= UPDATED_WINDOW_DAYS:
            return "updated"
        return ""

    def game_badge(self, game: Game) -> str:
        return self.card_badge(game.release_iso(), str(game.meta.get("updated_at") or ""))

    def app_badge(self, slug: str) -> str:
        meta = self.app_meta(slug)
        return self.card_badge(str(meta.get("since") or ""), str(meta.get("updated") or ""))

    def badge_tag(self, kind: str, lang: str) -> str:
        if not kind:
            return ""
        return f'<span class="card-badge card-badge--{esc(kind)}">{esc(self.P.get("badge." + kind, lang))}</span>'

    def t(self, key: str, lang: str, game: Game | None = None) -> str:
        if game is not None and game.S.has(key):
            return game.S.get(key, lang)
        return self.P.get(key, lang)

    def source_label(self, label, lang: str) -> str:
        """가이드 출처 라벨 — 한국어 문자열이면 en/zh 대조표를 거쳐 보여 줍니다."""
        text = label if isinstance(label, str) else tr(label, lang)
        if lang == "ko":
            return text
        mapped = self.source_labels.get(text)
        if mapped:
            return tr(mapped, lang) or text
        return text

    def t_opt(self, key: str, lang: str, game: Game | None = None) -> str | None:
        if game is not None and game.S.has(key):
            return game.S.get(key, lang)
        if self.P.has(key):
            return self.P.get(key, lang)
        return None

    # ---------------- 검증 ---------------- #
    def validate(self) -> None:
        problems = self.P.validate("data/i18n.json")
        if problems:
            die("플랫폼 문구 검증 실패:\n  - " + "\n  - ".join(problems[:20]))
        for lang in self.languages:
            if lang not in self.slugs:
                die(f"config.json: lang_slugs 에 {lang} 이 없습니다.")
        if self.default_lang not in self.languages:
            die("config.json: default_language 가 languages 안에 없습니다.")
        for game in self.games:
            self.warnings.extend(game.validate())
        self.validate_policy_pages()
        self.validate_genres()
        for guide in self.guides:
            self.warnings.extend(guide.validate())

    def validate_genres(self) -> None:
        """장르 이름·부제·순차 오픈 이름·네비 라벨이 3개 언어로 모두 있는지 확인합니다."""
        for group in self.genre_groups:
            for key in (f"genre.{group['id']}", f"genre.{group['id']}.sub"):
                if not self.P.has(key):
                    die(f"data/genres.json: data/i18n.json 에 {key} 가 없습니다.")
            for item in group["items"]:
                if item["kind"] == "soon" and not self.P.has(item["meta"]["name_key"]):
                    die(f"data/genres.json: data/i18n.json 에 {item['meta']['name_key']} 가 없습니다.")
        for key in ("nav.all_games", "nav.all_by_genre", "genre.all", "genre.label",
                    "genre.view_all", "badge.soon", "hub.soon.note", "hub.soon.desc"):
            if not self.P.has(key):
                die(f"data/i18n.json 에 {key} 가 없습니다.")
        for item in self.nav_quick:
            if not self.P.has(item["label_key"]):
                die(f"data/i18n.json 에 nav_quick 라벨 {item['label_key']} 가 없습니다.")

    def validate_policy_pages(self) -> None:
        """애드센스 심사를 위해 항상 있어야 하는 페이지(소개·문의·개인정보·약관)."""
        pages = self.pages_data.get("pages") or {}
        for page_id in ("about", "contact", "privacy", "terms"):
            entry = pages.get(page_id)
            if not entry:
                die(f"data/pages.json: pages.{page_id} 가 없습니다.")
            label = f"data/pages.json pages.{page_id}"
            for key in ("title", "description", "summary"):
                if not entry.get(key):
                    die(f"{label}: {key} 가 없습니다.")
                require_langs(entry.get(key), self.languages, f"{label} {key}")
            sections = entry.get("sections") or []
            if not sections:
                die(f"{label}: sections 가 비어 있습니다.")
            ids: set[str] = set()
            for index, section in enumerate(sections):
                where = f"{label} sections[{index}]"
                section_id = str(section.get("id") or "")
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section_id):
                    die(f"{where}: id 를 소문자·숫자·하이픈으로 지정하세요 (지금: {section_id!r})")
                if section_id in ids:
                    die(f"{where}: section id 중복 — {section_id}")
                ids.add(section_id)
                require_langs(section.get("title"), self.languages, f"{where} title")
                blocks = section.get("blocks") or []
                if not blocks:
                    die(f"{where}: blocks 가 비어 있습니다.")
                for block in blocks:
                    for value in block_texts(block):
                        require_langs(value, self.languages, f"{where} block")
        if "{email}" in json.dumps(self.pages_data, ensure_ascii=False) and not self.contact_email:
            die("data/pages.json 이 {email} 자리표시자를 쓰지만 config.json 의 contact_email 이 비어 있습니다.")

    # ---------------- 공통 조각 ---------------- #
    # 게임 링크의 순서·묶음은 data/genres.json 한 곳에서 정합니다.
    # site/extra/ 독립 허브도 build_extra() 가 같은 nav() 결과를 받아 씁니다.

    def nav(self, lang: str, page: str, game: Game | None = None) -> str:
        """상단 탐색 — 게임 목록 · '전체 게임' 장르 드롭다운 · 핵심 허브 · 가이드/소개.

        게임이 12종을 넘어도 헤더 한 줄이 넘치지 않도록, 개별 게임 링크는 드롭다운 안에서
        장르별로 묶습니다. base.html 페이지와 site/extra/ 독립 허브가 이 함수 하나를 같이 씁니다.
        """
        hub_url = self.url(lang, None, "hub")
        current_slug = game.slug if game is not None else (page if page in EXTRA_APPS else None)
        quick_slugs = [item["slug"] for item in self.nav_quick]
        total = len(self.genre_items())

        columns = []
        for group in self.genre_groups:
            genre_id = group["id"]
            rows = []
            for item in group["items"]:
                if item["kind"] == "game":
                    current = ' aria-current="page"' if item["slug"] == current_slug else ""
                    rows.append(f'<li><a href="{self.game_href(lang, item["slug"])}"{current}>'
                                f'{esc(self.game_nav_label(lang, item["slug"]))}</a></li>')
                else:
                    rows.append(f'<li><span class="nx-mega-soon">{esc(self.P.get(item["meta"]["name_key"], lang))}'
                                f'<small>{esc(self.P.get("badge.soon", lang))}</small></span></li>')
            rows.append(f'<li><a class="nx-mega-all" href="{hub_url}?genre={genre_id}#games">'
                        f'{esc(self.P.get("genre.view_all", lang))} →</a></li>')
            columns.append(
                '<details class="nx-mega-col" open>'
                f'<summary class="nx-mega-head"><span>{esc(self.genre_label(genre_id, lang))}</span>'
                f'<small>{esc(self.genre_sub(genre_id, lang))}</small></summary>'
                f'<ul class="nx-mega-list">{"".join(rows)}</ul></details>'
            )

        mega_current = " is-current" if current_slug and current_slug not in quick_slugs else ""
        mega = (
            '<div class="nx-mega" data-nx-mega>'
            f'<button class="nx-mega-btn{mega_current}" type="button" data-nx-mega-btn '
            'aria-expanded="false" aria-controls="nx-mega-panel">'
            f'<span>{esc(self.P.get("nav.all_games", lang))}</span>'
            f'<span class="nx-mega-count" aria-hidden="true">{total}</span>'
            '<span class="nx-mega-caret" aria-hidden="true">▾</span></button>'
            '<div class="nx-mega-panel" id="nx-mega-panel" data-nx-mega-panel hidden>'
            # 045-A: 즐겨찾기·최근 방문이 있으면 chrome.js 가 이 행을 채워 어느 페이지에서든
            # 내 게임으로 한 번에 이동하게 합니다(없으면 hidden 유지 — 빈 행을 보여 주지 않음).
            f'<div class="nx-mega-mine" data-nx-mega-mine hidden '
            f'data-label-my="{esc(self.P.get("hub.fav.title", lang))}" '
            f'data-label-visited="{esc(self.P.get("hub.recent.title", lang))}"></div>'
            f'<div class="nx-mega-grid">{"".join(columns)}</div>'
            f'<p class="nx-mega-foot"><a href="{hub_url}#games">'
            f'{esc(self.P.get("nav.all_by_genre", lang))} →</a></p>'
            '</div></div>'
        )

        nav_svgs = {
            "my": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
            "codes": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
            "calendar": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
            "feed": '<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
        }
        out = [mega]
        for item in self.nav_quick:
            current = ' aria-current="page"' if item["slug"] == current_slug else ""
            svg = nav_svgs.get(item["slug"])
            icon = (f'<span class="nx-quick-ic" aria-hidden="true">{svg}</span>'
                    if svg else (f'<span class="nx-quick-ic" aria-hidden="true">{esc(item["icon"])}</span>' if item.get("icon") else ""))
            out.append(f'<a class="nx-quick" href="{self.game_href(lang, item["slug"])}"{current}>'
                       f'{icon}<span>{esc(self.P.get(item["label_key"], lang))}</span></a>')
        out.append('<span class="nx-games-sep" aria-hidden="true"></span>')
        guides_current = ' aria-current="page"' if page in ("guides", "guide") else ""
        out.append(f'<a class="nx-guides-link" href="{self.static_url(lang, "guides")}"{guides_current}>'
                   f'{esc(self.P.get("nav.guides", lang))}</a>')
        return (f'<nav class="nx-games" id="nx-games" aria-label="{esc(self.P.get("nav.label", lang))}">'
                + "".join(out) + '</nav>')

    def lang_home_url(self, lang: str) -> str:
        return self.url(lang, None, "hub")

    def brand_title(self, lang: str, game: Game | None, page: str) -> str:
        """헤더 브랜드 옆에 붙는 현재 위치 — 게임 페이지면 게임 이름."""
        if game is not None:
            return game.title(lang)
        if page == "hub":
            return self.P.get("brand.hub", lang)
        if page == "guide":
            return self.P.get("nav.guides", lang)
        key = f"nav.{page}"
        if self.P.has(key):
            return self.P.get(key, lang)
        return self.site_name

    def lang_switch(self, url_by_lang: dict[str, str], lang: str) -> str:
        cur_label = self.P.get(f"lang.{lang.lower()}", lang)
        cur_short = self.P.get(f"lang.short.{lang.lower()}", lang) if self.P.has(f"lang.short.{lang.lower()}") else lang.upper()
        globe = ('<svg class="nx-svg" width="15" height="15" viewBox="0 0 24 24" fill="none" '
                 'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                 '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/>'
                 '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>')
        items = []
        for other in self.languages:
            current = ' aria-current="true"' if other == lang else ""
            label = self.P.get(f"lang.{other.lower()}", lang)
            items.append(f'<a href="{url_by_lang[other]}" hreflang="{other}" role="menuitem"{current}>{esc(label)}</a>')
        return (
            f'<button class="nx-lang-btn" type="button" data-nx-lang-btn aria-expanded="false" aria-haspopup="menu">'
            f'{globe}<span class="nx-lang-full">{esc(cur_label)}</span>'
            f'<span class="nx-lang-short">{esc(cur_short)}</span>'
            f'<span class="nx-lang-caret" aria-hidden="true">▾</span></button>'
            f'<div class="nx-lang-menu" data-nx-lang-menu role="menu" hidden>{"".join(items)}</div>'
        )

    def hreflang_links(self, url_by_lang: dict[str, str]) -> str:
        lines = [f'<link rel="alternate" hreflang="{lang}" href="{self.origin}{url_by_lang[lang]}">'
                 for lang in self.languages]
        lines.append(f'<link rel="alternate" hreflang="x-default" '
                     f'href="{self.origin}{url_by_lang[self.default_lang]}">')
        return "\n".join(lines)

    def subnav(self, lang: str, game: Game, page: str) -> str:
        """게임 안 서브탭 — 독립 허브의 탭 바와 같은 높이·같은 모양(nx-tabbar)."""
        tabs = []
        for module in game.modules_active():
            href = self.url(lang, game, module)
            current = ' aria-current="page"' if module == page else ""
            tabs.append(f'<a class="nx-tab" href="{href}"{current}>{esc(self.t(NAV_KEY[module], lang, game))}</a>')
        for module in MODULES:
            if module in game.modules:
                continue
            tabs.append(
                f'<span class="nx-tab is-planned">{esc(self.t(NAV_KEY[module], lang, game))}'
                f'<em>{esc(self.t("badge.planned", lang, game))}</em></span>'
            )
        back = f'<a class="nx-tab nx-tab--back" href="{self.url(lang, None, "hub")}">← {esc(self.t("game.back", lang, game))}</a>'
        return (f'<div class="nx-tabbar"><div class="nx-shell nx-tabbar-inner" role="navigation" '
                f'aria-label="{esc(self.t("game.switch", lang, game))}">'
                f'<div class="nx-tabs">{"".join(tabs)}</div>{back}</div></div>')

    def breadcrumb(self, lang: str, game: Game | None, page: str) -> str:
        if game is None:
            return ""
        parts = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>',
                 f'<a href="{self.url(lang, game, "home")}">{esc(game.title(lang))}</a>']
        if page != "home":
            parts.append(f'<span aria-current="page">{esc(self.t(NAV_KEY[page], lang, game))}</span>')
        return f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(parts)}</nav>'

    def theme_css(self, game: Game | None) -> str:
        if game is None:
            return ""
        accent = game.theme_value("accent", "#ff2e63")
        soft = game.theme_value("accent_soft", "rgba(255,46,99,.14)")
        line = game.theme_value("accent_line", "rgba(255,46,99,.32)")
        gradient = game.theme_value("gradient", "linear-gradient(140deg,#ff2e63,#7a1030)")
        return (f"<style>:root{{--accent:{accent};--accent-soft:{soft};"
                f"--accent-line:{line};--accent-gradient:{gradient};}}</style>")

    def comments_section(self, lang: str, *, heading_id: str = "nx-comments-title") -> str:
        """게임 허브·가이드 하단의 giscus 댓글 카드 (커뮤니티 · 공략 제보 & 팁 공유).

        build_extra() 도 같은 마크업을 site/extra/ 독립 허브에 붙입니다.
        """
        data_lang = GISCUS_LANGS.get(lang, "en")
        threads = f"https://github.com/{GISCUS['repo']}/discussions"
        attrs = "\n              ".join(
            f'data-{k}="{esc(v)}"'
            for k, v in (
                ("repo", GISCUS["repo"]),
                ("repo-id", GISCUS["repo_id"]),
                ("category", GISCUS["category"]),
                ("category-id", GISCUS["category_id"]),
                ("mapping", GISCUS["mapping"]),
                ("strict", "0"),
                ("reactions-enabled", "1"),
                ("emit-metadata", "0"),
                ("input-position", "top"),
                ("theme", GISCUS["theme"]),
                ("lang", data_lang),
                ("loading", "lazy"),
            )
        )
        return f"""
<section class="nx-comments" aria-labelledby="{heading_id}">
  <div class="nx-comments-inner">
    <div class="nx-comments-head">
      <h2 class="nx-comments-title" id="{heading_id}"><span class="nx-comments-dot" aria-hidden="true"></span>{esc(self.P.get('comments.title', lang))}</h2>
      <p class="nx-comments-desc">{esc(self.P.get('comments.desc', lang))}</p>
    </div>
    <div class="nx-comments-body">
      <script src="https://giscus.app/client.js"
              {attrs}
              crossorigin="anonymous"
              async></script>
    </div>
    <p class="nx-comments-foot">{esc(self.P.get('comments.note', lang))} <a href="{threads}" rel="noopener nofollow" target="_blank">{esc(self.P.get('comments.open', lang))}</a></p>
  </div>
</section>
{COMMENTS_THEME_SCRIPT}
"""

    def footer_links(self, game: Game | None, lang: str) -> str:
        links = []
        if game is None:
            return (f'<li><a href="{self.asset_url("sitemap.xml")}">sitemap.xml</a></li>\n      '
                    f'<li><a href="{self.rss_url(lang)}">feed.xml</a></li>\n      '
                    f'<li><a href="{self.asset_url("robots.txt")}">robots.txt</a></li>')
        meta = game.meta
        for link in meta.get("official_links", [])[:4]:
            links.append(
                f'<li><a href="{esc(link["url"])}" rel="noopener nofollow" target="_blank">'
                f"{esc(tr(link['label'], lang))}</a></li>"
            )
        return "\n      ".join(links)

    def footer_policy_links(self, lang: str) -> str:
        """푸터에서 언어별로 항상 열리는 정책·소개 링크 (애드센스 심사 요건)."""
        items = [
            ("footer.guides", self.static_url(lang, "guides")),
            ("footer.about", self.static_url(lang, "about")),
            ("footer.contact", self.static_url(lang, "contact")),
            ("footer.privacy", self.static_url(lang, "privacy")),
            ("footer.terms", self.static_url(lang, "terms")),
        ]
        return "\n      ".join(
            f'<li><a href="{href}">{esc(self.P.get(key, lang))}</a></li>' for key, href in items
        )

    def footer_games(self, lang: str) -> str:
        items = [f'<li><a href="{self.url(lang, g, "home")}">{esc(g.title(lang))}</a></li>'
                 for g in self.games]
        items += [f'<li><a href="{self.extra_app_href(slug)}">'
                  f'{esc(self.P.get(meta.get("label_key", f"nav.{slug}"), lang))}</a></li>'
                  for slug, meta in EXTRA_APPS.items()]
        return "\n        ".join(items)

    def render_page(self, *, lang: str, game: Game | None, page: str, title: str, description: str,
                    body: str, scripts: str = "", jsonld: dict | None = None,
                    noindex: bool = False, urls: dict[str, str] | None = None,
                    og_type: str = "website", article_published: str = "",
                    article_modified: str = "", article_section: str = "",
                    article_tags: tuple[str, ...] = (), og_slug: str = "") -> str:
        if not title or not description:
            die(f"{page}: title/description 이 비었습니다.")
        # 071-F: 설명 상한(160자, 058-B)을 호출부마다가 아니라 여기서 강제합니다.
        # 가이드만 meta_description 을 거치고 허브·정적 페이지는 163~192자까지
        # 새어 나가 검색 스니펫이 임의 위치에서 잘렸습니다.
        description = self.meta_description(description)
        urls = urls or self.url_by_lang(lambda other: self.url(other, game, page))
        canonical = f"{self.origin}{urls[lang]}"
        og_image = self.og_image_path(og_slug or (game.slug if game else ""))
        values = {
            "HTML_LANG": HTML_LANGS.get(lang, lang),
            "LANG": lang,
            "LANG_SLUG": self.slug(lang),
            "BASE": self.base_path,
            "GAME_SLUG": game.slug if game else "",
            "GAME_NAME": esc(game.title(lang)) if game else "",
            "PAGE_ID": page,
            "TITLE": esc(title),
            "DESC": esc(description),
            "CANONICAL": canonical,
            "HREFLANG": self.hreflang_links(urls),
            "SITE_NAME": esc(self.site_name),
            "OG_IMAGE": f"{self.origin}{self.asset_url(og_image)}",
            "OG_IMAGE_TYPE": "image/jpeg" if og_image.endswith(".jpg") else "image/png",
            "RSS_URL": self.rss_url(lang),
            "OG_LOCALE": OG_LOCALES.get(lang, "en_US"),
            # 069-A: 다른 언어판 locale 을 alternate 로 알려 공유·검색 미리보기 언어 선택을 돕습니다.
            "OG_LOCALE_ALT": "\n".join(
                f'<meta property="og:locale:alternate" content="{OG_LOCALES.get(other, "en_US")}">'
                for other in self.languages if other != lang),
            "NAV": self.nav(lang, page, game),
            "BRAND_TITLE": esc(self.brand_title(lang, game, page)),
            "HOME_URL": urls and self.lang_home_url(lang),            "NAV_MENU": esc(self.P.get("nav.menu", lang)),
            "NAV_LABEL": esc(self.P.get("nav.label", lang)),
            "LANG_LABEL": esc(self.P.get("label.language", lang)),
            "LANG_SWITCH": self.lang_switch(urls, lang),
            "SEARCH_LABEL": esc(self.P.get("search.open", lang)),
            "THEME_LABEL": esc(self.P.get("label.theme", lang)),
            "BACK_TOP_LABEL": esc(self.P.get("label.back_top", lang)),
            "SEARCH_PLACEHOLDER": esc(self.P.get("search.placeholder", lang)),
            "SEARCH_HINT": esc(self.P.get("search.hint", lang)),
            "SEARCH_RESULTS_LABEL": esc(self.P.get("search.results", lang)),
            "SEARCH_LOADING": esc(self.P.get("search.loading", lang)),
            "SEARCH_EMPTY": esc(self.P.get("search.empty", lang) if self.P.has("search.empty") else self.P.get("hub.search.empty", lang)),
            "SEARCH_CLOSE": esc(self.P.get("search.close", lang)),
            "SEARCH_CLEAR_QUERY": esc(self.P.get("search.clear_query", lang)),
            "SEARCH_EMPTY_SUGGEST": esc(self.P.get("search.empty_suggest", lang)),
            "SEARCH_LOAD_FAILED": esc(self.P.get("search.load_failed", lang)),
            "SEARCH_RETRY": esc(self.P.get("search.retry", lang)),
            "SEARCH_INDEX_URL": self.search_index_url(),
            "SEARCH_POPULAR": "|".join(esc(self.P.get(f"search.pop.{n}", lang)) for n in range(1, 6)),
            "SEARCH_RECENT_LABEL": esc(self.P.get("search.recent", lang)),
            "SEARCH_MY_LABEL": esc(self.P.get("hub.fav.title", lang)),
            "SEARCH_VISITED_LABEL": esc(self.P.get("hub.recent.title", lang)),
            "SEARCH_POPULAR_LABEL": esc(self.P.get("search.popular", lang)),
            "SEARCH_CLEAR_ALL": esc(self.P.get("search.recent.clear", lang)),
            "SEARCH_TIP": esc(self.P.get("search.tip", lang)),
            "SEARCH_COUNT": esc(self.P.get("search.count", lang)),
            "SEARCH_FILTER_ALL": esc(self.P.get("search.filter.all", lang)),
            "SEARCH_REMOVE_RECENT": esc(self.P.get("search.recent.remove", lang)),
            "SEARCH_CAT_LABELS": "|".join(
                f"{cat}:{esc(self.P.get(f'search.cat.{cat}', lang))}"
                for cat in ("action", "game", "tool", "stats", "guide", "character", "related")),
            "SEARCH_ACTIONS": self.search_actions(lang),
            "SEARCH_KEYS_HINT": esc(self.P.get("search.keys_hint", lang)),
            "SEARCH_UPDATED_LABEL": esc(self.P.get("search.updated", lang)),
            "SEARCH_SHARE_LABEL": esc(self.P.get("search.share", lang)),
            "SEARCH_COPIED_LABEL": esc(self.P.get("search.copied", lang)),
            "SEARCH_CORRECTED_LABEL": esc(self.P.get("search.corrected", lang)),
            "SEARCH_FAV_LABEL": esc(self.P.get("hub.card.fav", lang)),
            "SEARCH_FAV_ON_LABEL": esc(self.P.get("hub.card.fav_on", lang)),
            "SKIP": esc(self.P.get("a11y.skip", lang)),
            "SUBNAV": self.subnav(lang, game, page) if game else "",
            "BREADCRUMB": self.breadcrumb(lang, game, page),
            "THEME_CSS": self.theme_css(game),
            # NXS 스크립트는 커버 슬롯이 있는 홈(허브)에서만 로드 — 나머지 페이지는 CSS만(검색 썸네일 대체 타일) (018-B)
            "NXS_JS": (f'<script src="{self.asset_url("/assets/js/nexa-image-system.js")}?v={self.build_id}" defer></script>\n'
                       if page == "hub" else ""),
            # 069-E 홈 한 화면 흐름(내 게임 우선 랭킹·빠른 이동) 전용 스타일 — 허브에서만 로드
            "HOME_CSS": self.home_css(page),
            "BODY": body,
            "COMMENTS": self.comments_section(lang) if page in COMMENT_PAGES else "",
            "SCRIPTS": scripts,
            "FOOTER_DISCLAIMER": esc(self.P.get("footer.disclaimer", lang)),
            "FOOTER_POLICY": esc(self.P.get("footer.data_policy", lang)),
            "FOOTER_BUILT": esc(self.P.get("footer.built", lang)),
            "FOOTER_LINKS": self.footer_links(game, lang),
            "FOOTER_POLICY_LINKS": self.footer_policy_links(lang),
            "CONTACT_EMAIL": esc(self.contact_email),
            "FOOTER_GAMES": self.footer_games(lang),
            "BUILD_ID": self.build_id,
            "BUILD_DATE": self.build_date,
            "OG_TYPE": esc(og_type),
            # 070-F: 가이드 글은 og:type=article + 발행/수정 시각을 JSON-LD·
            # sitemap lastmod 와 같은 날짜로 내보내 신선도 신호를 맞춥니다.
            # 071-F: article:section/tag 까지 — 공유·검색 분류 신호를
            # 화면 배지·JSON-LD keywords 와 같은 재료로 맞춥니다.
            "ARTICLE_META": "\n".join(filter(None, [
                *(f'<meta property="article:{kind}_time" content="{esc(value)}">'
                  for kind, value in (("published", article_published),
                                      ("modified", article_modified)) if value),
                (f'<meta property="article:section" content="{esc(article_section)}">'
                 if article_section else ""),
                *(f'<meta property="article:tag" content="{esc(tag)}">'
                  for tag in article_tags if tag),
            ])),
            "JSONLD": self.jsonld_tag(jsonld) if jsonld else "",
            "VERIFY": self.verify_tags(),
            # 069-A: 색인 페이지는 큰 이미지·긴 스니펫 미리보기를 허용합니다.
            "NOINDEX": ('<meta name="robots" content="noindex,follow">' if noindex else
                        '<meta name="robots" content="index,follow,max-image-preview:large,'
                        'max-snippet:-1,max-video-preview:-1">'),
        }
        out = self.template
        for key, value in values.items():
            out = out.replace("{{" + key + "}}", value)
        leftover = re.findall(r"\{\{[A-Za-z_]+\}\}", out)
        if leftover:
            die(f"base.html에 채우지 못한 자리표시자가 있습니다: {sorted(set(leftover))}")
        return self.oneflow_inject(out, lang, page, game)

    # 070-E 전 화면 공통 한 화면 흐름을 붙이는 base.html 페이지(홈·게임 홈·게임 도구)
    ONEFLOW_FULL_PAGES = {"hub", "home", "characters", "calculator", "map"}

    def oneflow_inject(self, out: str, lang: str, page: str, game: "Game | None") -> str:
        """070-E 전 화면 공통(하단 이동 바 · 내 게임 바 · 오늘 핵심)을 base.html 페이지에 이어 붙입니다.

        템플릿 자리표시자를 늘리지 않고 완성된 HTML에만 끼워 넣어, 같은 시기에 열린
        홈 개선(069-E, base.html)과 겹치지 않게 합니다.
        홈 · 게임 홈 · 게임 도구 페이지는 3종 세트 전체, 가이드·정책 페이지는 하단 이동 바만 붙입니다.
        """
        css = f'<link rel="stylesheet" href="{self.asset_url("/assets/css/nexa-oneflow.css")}?v={self.build_id}">'
        if css not in out and "</head>" in out:
            out = out.replace("</head>", css + "\n</head>", 1)
        # 하단 이동 바의 홈 링크가 언어 prefix(/ko/ · /en/ · /zh-hant/)를 지키도록 기준 경로만 전달합니다.
        html_tag = re.search(r"<html\b[^>]*>", out)
        if html_tag and "data-of-base=" not in html_tag.group(0):
            tag = html_tag.group(0)
            out = tag[:-1] + f' data-of-base="{esc(self.base_path)}">' + out[html_tag.end():]
        # 073-E: registry 게임 허브(게임 홈)도 코드 센터·독립 허브와 같은 첫 화면 압축 규칙을 받게 합니다.
        if page == "home" and game is not None:
            hub_tag = re.search(r"<html\b[^>]*>", out)
            if hub_tag and "data-of-hub=" not in hub_tag.group(0):
                tag = hub_tag.group(0)
                out = tag[:-1] + ' data-of-hub="1">' + out[hub_tag.end():]
        if page in self.ONEFLOW_FULL_PAGES and '<main id="main">' in out:
            mount = (
                '<div class="of-stack of-universal nx-shell" id="of-top" data-of-universal '
                f'data-page="{esc(page)}" data-lang="{esc(lang)}" data-game="{esc(game.slug if game else "")}">'
                '</div>'
            )
            out = out.replace('<main id="main">', '<main id="main">\n' + mount, 1)
            scripts = (
                f'<script src="{self.asset_url("/assets/js/nexa-sync.js")}?v={self.build_id}"></script>\n'
                f'<script src="{self.asset_url("/assets/js/nexa-shared-data.js")}?v={self.build_id}"></script>\n'
                f'<script src="{self.asset_url("/assets/js/nexa-oneflow.js")}?v={self.build_id}"></script>\n'
            )
        else:
            scripts = f'<script src="{self.asset_url("/assets/js/nexa-oneflow.js")}?v={self.build_id}"></script>\n'
        if "</body>" in out:
            out = out.replace("</body>", scripts + "</body>", 1)
        return out

    def extra_oneflow(self, text: str, slug: str, lang: str) -> str:
        """070-E 전 화면 공통 한 화면 흐름을 site/extra/ 독립 허브(codes · 게임 허브)에도 같은 모듈로 붙입니다.

        calendar · feed · MY 는 068-E 때 자체 마크업(#of-top · #of-dock)과 nexa-oneflow 를 이미 쓰므로
        그대로 둡니다. 원본 site/extra/ 파일은 건드리지 않고 빌드 결과(dist/)에만 넣습니다.
        """
        if "nexa-oneflow.js" in text or "</body>" not in text:
            return text
        # 073-E: codes · 독립 게임 허브는 같은 '첫 화면 압축' 규칙을 쓰도록 html 에 표시를 붙입니다.
        html_tag = re.search(r"<html\b[^>]*>", text)
        if html_tag and "data-of-hub=" not in html_tag.group(0):
            tag = html_tag.group(0)
            text = tag[:-1] + ' data-of-hub="1">' + text[html_tag.end():]
        if "nexa-oneflow.css" not in text and "</head>" in text:
            text = text.replace(
                "</head>",
                '<link rel="stylesheet" href="{{BASE}}/assets/css/nexa-oneflow.css?v={{BUILD_ID}}">\n</head>', 1)
        game = "" if slug == "codes" else slug
        mount = (
            '\n<div class="of-stack of-universal nx-shell" id="of-top" data-of-universal '
            f'data-page="{esc(slug)}" data-lang="{esc(lang)}" data-game="{esc(game)}" data-base="{{{{BASE}}}}"></div>\n'
        )
        anchor = re.search(r'^([ \t]*)<div class="nx-shell nx-layout"', text, re.M)
        if anchor:
            text = text[:anchor.start()] + mount + text[anchor.start():]
        else:
            foot = re.search(r'^([ \t]*)<footer\b', text, re.M)
            if foot:
                text = text[:foot.start()] + mount + text[foot.start():]
            else:
                text = text.replace("</body>", mount + "</body>", 1)
        add = ""
        if "nexa-sync.js" not in text:
            add += '<script src="{{BASE}}/assets/js/nexa-sync.js?v={{BUILD_ID}}"></script>\n'
        if "nexa-shared-data.js" not in text:
            add += '<script src="{{BASE}}/assets/js/nexa-shared-data.js?v={{BUILD_ID}}"></script>\n'
        add += '<script src="{{BASE}}/assets/js/nexa-oneflow.js?v={{BUILD_ID}}"></script>\n'
        text = text.replace("</body>", add + "</body>", 1)
        return text

    def verify_tags(self) -> str:
        verification = self.config.get("verification", {}) or {}
        tags = []
        if verification.get("google"):
            tags.append(f'<meta name="google-site-verification" content="{esc(verification["google"])}">')
        if verification.get("naver"):
            tags.append(f'<meta name="naver-site-verification" content="{esc(verification["naver"])}">')
        if verification.get("bing"):
            tags.append(f'<meta name="msvalidate.01" content="{esc(verification["bing"])}">')
        return "\n".join(tags)

    def jsonld_tag(self, payload: dict) -> str:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        return f'<script type="application/ld+json">{data}</script>'

    def analytics_snippet(self) -> str:
        bits = []
        analytics = self.config.get("analytics", {})
        ga4 = (analytics.get("ga4_id") or "").strip()
        if ga4:
            bits.append(
                '<script async src="https://www.googletagmanager.com/gtag/js?id=' + esc(ga4) + '"></script>\n'
                "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
                # send_page_view:false — page_view 는 chrome.js 가 1회만 보냅니다(이중 집계 방지, 036)
                "gtag('js',new Date());gtag('config','" + esc(ga4) + "',{send_page_view:false});</script>"
            )
        cf = (analytics.get("cloudflare_token") or "").strip()
        if cf:
            bits.append(
                '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                f'data-cf-beacon=\'{{"token":"{esc(cf)}"}}\'></script>'
            )
        ads = self.config.get("adsense", {})
        client = (ads.get("client") or "").strip()
        if ads.get("enabled") and client:
            bits.append(
                '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
                f'?client={esc(client)}" crossorigin="anonymous"></script>'
            )
        return "\n".join(bits)

    # ---------------- 검색 ---------------- #
    def search_actions(self, lang: str) -> str:
        """066-A 커맨드 팔레트식 빠른 이동 — 빈 검색/의도 검색어(쿠폰·일정 등)에서
        결과 맨 위에 뜨는 고정 액션. 형식: 이름~설명~주소~키워드 를 | 로 연결."""
        # 키워드는 페이지 언어만 — 타 언어 문자가 번역 검사를 깨지 않게 합니다.
        keys_by_lang = {
            "ko": ["쿠폰 코드 리딤 codes redeem", "일정 패치 이벤트 calendar",
                   "업데이트 소식 피드 feed news", "마이 내게임 즐겨찾기 숙제 my",
                   "가이드 공략 초보 guide"],
            "en": ["codes redeem coupon gift", "calendar schedule patch event",
                   "feed news update", "my favorites tasks saved",
                   "guides howto beginner"],
            "zh-Hant": ["兌換碼 禮包碼 codes", "行事曆 活動 改版 calendar",
                        "更新 動態 feed", "我的 收藏 任務 my",
                        "指南 攻略 guide"],
        }
        keys = keys_by_lang.get(lang, keys_by_lang["en"])
        rows = [
            ("hub.hero.shortcut.codes", "hub.hero.shortcut.codes_sub",
             self.extra_app_href("codes"), keys[0]),
            ("hub.hero.shortcut.calendar", "hub.hero.shortcut.calendar_sub",
             self.extra_app_href("calendar"), keys[1]),
            ("hub.hero.shortcut.feed", "hub.hero.shortcut.feed_sub",
             self.extra_app_href("feed"), keys[2]),
            ("hub.hero.shortcut.my", "hub.hero.shortcut.my_new",
             self.extra_app_href("my"), keys[3]),
            ("guides.title", "hub.guides.sub",
             self.static_url(lang, "guides"), keys[4]),
        ]
        return "|".join(
            "~".join([esc(self.P.get(t, lang)), esc(self.P.get(s, lang)), esc(href), esc(keys)])
            for t, s, href, keys in rows)

    def search_box(self, lang: str, *, variant: str) -> str:
        placeholder = esc(self.P.get("hub.search.placeholder" if variant == "inline" else "search.placeholder", lang))
        label = esc(self.P.get("hub.search.label" if variant == "inline" else "search.open", lang))
        hint = esc(self.P.get("hub.search.hint" if variant == "inline" else "search.hint", lang))
        empty = esc(self.P.get("hub.search.empty" if variant == "inline" else "search.empty", lang)
                    if (variant == "inline" or self.P.has("search.empty")) else self.P.get("hub.search.empty", lang))
        popular = "|".join(esc(self.P.get(f"search.pop.{n}", lang)) for n in range(1, 6))
        return f"""
      <form class="quick-search quick-search--{variant}" role="search" data-search-box autocomplete="off"
            data-popular="{popular}"
            data-label-recent="{esc(self.P.get('search.recent', lang))}"
            data-label-popular="{esc(self.P.get('search.popular', lang))}"
            data-label-clear="{esc(self.P.get('search.recent.clear', lang))}"
            data-label-tip="{esc(self.P.get('search.tip', lang))}"
            data-label-empty-suggest="{esc(self.P.get('search.empty_suggest', lang))}"
            data-label-load-failed="{esc(self.P.get('search.load_failed', lang))}"
            data-label-my="{esc(self.P.get('hub.fav.title', lang))}"
            data-label-visited="{esc(self.P.get('hub.recent.title', lang))}"
            data-label-retry="{esc(self.P.get('search.retry', lang))}"
            data-label-count="{esc(self.P.get('search.count', lang))}"
            data-label-filter-all="{esc(self.P.get('search.filter.all', lang))}"
            data-label-remove-recent="{esc(self.P.get('search.recent.remove', lang))}"
            data-cat-labels="{'|'.join(f"{cat}:{esc(self.P.get(f'search.cat.{cat}', lang))}" for cat in ('action', 'game', 'tool', 'stats', 'guide', 'character', 'related'))}"
            data-actions="{self.search_actions(lang)}"
            data-label-updated="{esc(self.P.get('search.updated', lang))}"
            data-label-share="{esc(self.P.get('search.share', lang))}"
            data-label-copied="{esc(self.P.get('search.copied', lang))}"
            data-label-more="{esc(self.P.get('search.more', lang))}"
            data-label-group-mine="{esc(self.P.get('search.group.mine', lang))}"
            data-label-group-featured="{esc(self.P.get('search.group.featured', lang))}"
            data-label-pin="{esc(self.P.get('search.pin', lang))}"
            data-label-unpin="{esc(self.P.get('search.unpin', lang))}"
            data-label-corrected="{esc(self.P.get('search.corrected', lang))}"
            data-label-fav="{esc(self.P.get('hub.card.fav', lang))}"
            data-label-fav-on="{esc(self.P.get('hub.card.fav_on', lang))}"{f' data-placeholder-examples="{popular}"' if variant == "inline" else ""}>
        <label class="visually-hidden" for="q-{variant}">{label}</label>
        <div class="quick-search-field">
          <span class="quick-search-icon" aria-hidden="true"><svg class="nx-svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg></span>
          <input id="q-{variant}" type="search" name="q" data-search-input placeholder="{placeholder}"
                 aria-label="{label}" aria-expanded="false" aria-controls="q-{variant}-results" role="combobox" aria-autocomplete="list">
          <button class="quick-search-clear" type="button" data-search-clear hidden aria-label="{esc(self.P.get('search.clear_query', lang))}">×</button>
        </div>
        <p class="quick-search-hint">{hint}</p>
        <div class="quick-search-panel" data-search-panel hidden>
          <div class="quick-search-chips" data-search-chips hidden></div>
          <div class="quick-search-filters" data-search-filters hidden></div>
          <p class="quick-search-status" data-search-status role="status" aria-live="polite" hidden>{esc(self.P.get("search.loading", lang))}</p>
          <ul class="quick-search-list" id="q-{variant}-results" role="listbox" aria-label="{esc(self.P.get('search.results', lang))}" data-search-results></ul>
          <div class="quick-search-empty" data-search-empty hidden>{empty}</div>
          <p class="quick-search-keys" aria-hidden="true">{esc(self.P.get('search.keys_hint', lang))}</p>
        </div>
      </form>"""

    # ---------------- 페이지: 허브 ---------------- #
    def fav_button(self, slug: str, title: str, url: str, color: str, cover: str, lang: str, feat: str = "") -> str:
        """게임 카드의 별표 — localStorage 에 쌓이는 '내 즐겨찾기' 토글(P1 #08).

        접근성(018-B): 버튼 영역은 44×44px, 접근성 이름에 게임명을 포함해 어느 카드의 ★인지 읽힌다.
        """
        star_svg = ('<svg class="nx-svg nx-star-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                    '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>')
        feat_attr = f' data-fav-feat="{esc(feat)}"' if feat else ""
        fav_label = self.P.get("hub.card.fav", lang)
        fav_label_on = self.P.get("hub.card.fav_on", lang)
        label = f"{title} — {fav_label}" if title else fav_label
        label_on = f"{title} — {fav_label_on}" if title else fav_label_on
        return (f'<button class="game-fav" type="button" data-fav-toggle="{esc(slug)}" '
                f'data-fav-name="{esc(title)}" data-fav-url="{esc(url)}" '
                f'data-fav-color="{esc(color)}" data-fav-img="{esc(cover)}"{feat_attr} '
                f'data-fav-label="{esc(label)}" '
                f'data-fav-label-on="{esc(label_on)}" '
                f'aria-pressed="false" aria-label="{esc(label)}" '
                f'title="{esc(label)}">'
                f'{star_svg}</button>')

    def cover_fallback(self, name: str, mark: str, compact: bool = False) -> str:
        """대표 이미지가 없거나 로딩에 실패했을 때 같은 박스를 채우는 자체 제작 대체 타일(018-B)."""
        name_html = "" if compact else f'<span class="cover-fallback-name">{esc(name)}</span>'
        return (f'<span class="cover-fallback" aria-hidden="true">'
                f'<span class="cover-fallback-mark">{esc(mark)}</span>{name_html}</span>')

    def cover_img(self, cover: str, loading: str = "lazy", priority: bool = False) -> str:
        """허용된 로컬 대표 이미지 <img> — 크기·지연·비동기·onerror 대체(coverFail) 속성을 항상 붙인다.

        073-F: 첫 화면 대표 표지 한 장에만 fetchpriority=high 를 붙여
        LCP 후보가 CSS·JS 뒤로 밀리지 않게 합니다(전부 high 면 무의미).
        """
        if not cover:
            return ""
        fetch = ' fetchpriority="high"' if priority else ""
        return (f'<img src="{esc(cover)}" alt="" width="720" height="405" '
                f'loading="{loading}" decoding="async"{fetch} onerror="window.NXS&amp;&amp;NXS.coverFail(this)">')

    def card_cover(self, cover: str, mark: str, color: str, tags: str, slug: str = "", name: str = "") -> str:
        """게임별 대표 이미지 — 없거나 실패하면 같은 박스의 자체 제작 대체 타일(.cover-fallback)로 물러납니다(P1 #07, 018-B)."""
        inner = self.cover_img(cover) if cover else ""
        fb = self.cover_fallback(name or slug, mark)
        return (f'<span class="game-card-cover{"" if cover else " is-mark"}" '
                f'data-cover-slot="{esc(slug)}" data-cover-name="{esc(name)}" '
                f'style="--cover-accent:{esc(color)}">{fb}{inner}'
                f'<span class="game-card-cover-tags">{tags}</span></span>')

    def game_card(self, game: Game, lang: str) -> str:
        accent = game.theme_value("accent", "#ff2e63")
        mark = game.theme_value("mark", game.slug[:1].upper())
        name = game.title(lang)
        name_en = game.title_en()
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        release = game.release_display(lang)
        genre_id = self.genre_of.get(game.slug, "")
        genre_chip = (f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>'
                      if genre_id else "")
        game_state, data_state = self.game_states(game)
        if game_state == "live" or release:
            release_line = f'{esc(self.t("hub.card.release", lang))} · {esc(release)}'
        else:
            window = game.meta.get("release_window") or {}
            release_line = tpl(self.t("upcoming.release_tbd", lang), year=window.get("year_start", "")) if window else ""
        mods = []
        for module in game.modules_active():
            mods.append(f'<span>{esc(self.t(NAV_KEY[module], lang, game))}</span>')
        for module in MODULES:
            if game.status == "upcoming" and module not in game.modules:
                mods.append(f'<span class="is-planned">{esc(self.t(NAV_KEY[module], lang, game))}</span>')
        cta = tr(game.meta.get("card", {}).get("cta"), lang) or self.t("hub.card.open", lang, game)
        summary = tr(game.meta.get("card", {}).get("summary"), lang)
        url = self.url(lang, game, "home")
        tags = genre_chip + self.badge_tag(self.game_badge(game), lang)
        return f"""
      <article class="card game-card" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(game.slug)}" data-name="{esc(name)}" data-state="{'live' if game_state == 'live' else 'upcoming'}" data-updated="{esc(str(game.meta.get('updated_at') or '')[:10])}" style="--card-accent:{esc(accent)}">
        {self.fav_button(game.slug, name, url, accent, self.cover_url(game.slug), lang)}
        <a class="game-card-main" href="{url}">
          {self.card_cover(self.cover_url(game.slug), mark, accent, tags, game.slug, name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-release">{release_line}</p>
            <p class="game-card-summary">{esc(summary)}</p>
            <div class="game-card-mods">{''.join(mods)}</div>
            <div class="game-card-foot">
              {self.state_pair(game_state, data_state, lang)}
              <span class="go">{esc(cta)} →</span>
            </div>
          </div>
        </a>
      </article>"""

    def kr_badge(self, lang: str, is_extra: bool = True, cls: str = "nx-lang-badge") -> str:
        """한국어 전용 독립 허브(site/extra)로 이동하는 비한국어(en·zh-Hant) 링크에 사전 언어 배지를 표시합니다."""
        if lang == "ko" or not is_extra:
            return ""
        badge = self.P.get("hub.kr_badge", lang)
        tip = self.P.get("hub.kr_tooltip", lang)
        if not badge:
            return ""
        return f'<span class="{cls}" title="{esc(tip)}" aria-label="{esc(tip)}">{esc(badge)}</span>'

    def extra_game_card(self, slug: str, lang: str) -> str:
        """site/extra/ 독립 허브를 게임 그리드에 같은 모양으로 끼워 넣는 카드."""
        meta = EXTRA_APPS[slug]
        accent = self.app_accent(slug)
        mark = meta.get("mark", slug[:1].upper())
        name = self.app_label(slug, lang)
        name_en = self.app_name_en(slug)
        sub = "" if (lang == "en" or not name_en or name == name_en) else f"<small>{esc(name_en)}</small>"
        mods = "".join(f"<span>{esc(self.P.get(key, lang))}</span>" for key, _ in meta.get("mods", []))
        release = meta.get("release", "")
        note = (self.P.get(meta["release_note_key"], lang)
                if meta.get("release_note_key") else meta.get("release_note", ""))
        release_line = esc(note) if note else (
            f'{esc(self.P.get("hub.card.release", lang))} · {esc(release)}' if release else "")
        genre_id = self.genre_of.get(slug, "")
        genre_chip = (f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>'
                      if genre_id else "")
        game_state, data_state = self.app_states(slug)
        url = self.extra_app_href(slug)
        tags = genre_chip + self.badge_tag(self.app_badge(slug), lang) + self.kr_badge(lang, True, cls="nx-tag nx-tag--kr")
        lang_note = (f'<span class="game-card-langnote">{esc(self.P.get("hub.card.offline_note", lang))}</span>'
                     if lang != "ko" else "")
        return f"""
      <article class="card game-card" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(slug)}" data-name="{esc(name)}" data-state="{'live' if game_state == 'live' else 'upcoming'}" data-updated="{esc(str(self.app_meta(slug).get('updated') or '')[:10])}" style="--card-accent:{esc(accent)}">
        {self.fav_button(slug, name, url, accent, self.cover_url(slug), lang)}
        <a class="game-card-main" href="{url}">
          {self.card_cover(self.cover_url(slug), mark, accent, tags, slug, name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-release">{release_line}</p>
            <p class="game-card-summary">{esc(self.P.get(f'hub.{slug}.card', lang))}</p>
            {lang_note}
            <div class="game-card-mods">{mods}</div>
            <div class="game-card-foot">
              {self.state_pair(game_state, data_state, lang, tool=slug in PLATFORM_TOOLS)}
              <span class="go">{esc(self.P.get('hub.extra.cta', lang))} →</span>
            </div>
          </div>
        </a>
      </article>"""

    def soon_card(self, item: dict, lang: str) -> str:
        """허브가 아직 없는 게임 — 링크 없는 카드로 장르 묶음 안에 자리만 집아 둡니다(404 링크 금지)."""
        meta = item["meta"]
        genre_id = item["genre"]
        name = self.P.get(meta["name_key"], lang)
        name_en = self.P.get(meta["name_key"], "en")
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        color = meta.get('accent', '#8b93a7')
        return f"""
      <div class="card game-card game-card--soon" data-genre-card data-genre="{esc(genre_id)}" data-slug="{esc(item['slug'])}" data-name="{esc(name)}" data-state="upcoming" data-updated="" style="--card-accent:{esc(color)}">
        <div class="game-card-main">
          {self.card_cover("", meta.get('mark') or name[:1], color, f'<span class="nx-tag nx-tag--genre">{esc(self.genre_label(genre_id, lang))}</span>', "", name)}
          <div class="game-card-text">
            <h3 class="game-card-name">{esc(name)}{sub}</h3>
            <p class="game-card-summary">{esc(self.P.get('hub.soon.desc', lang))}</p>
            <div class="game-card-foot">
              {self.state_pair("upcoming", "preview", lang)}
              <span class="go is-soon">{esc(self.P.get('badge.soon', lang))}</span>
            </div>
          </div>
        </div>
      </div>"""

    def hub_tool_href(self, lang: str, game_slug: str | None, href: str) -> str:
        if game_slug in EXTRA_APPS:
            return self.extra_app_href(game_slug) + href
        if game_slug:
            return self.site_url(lang, f"{game_slug}/{href.lstrip('/')}")
        return self.site_url(lang)

    def tools_section(self, lang: str) -> str:
        """OP.GG식 퀵 툴 진입 — 허브 첫 화면에서 계산기·도감으로 바로."""
        cards = []
        # Keep distinct tabs, but show each destination only once across both lists.
        seen = {self.hub_tool_href(lang, game, path) for _, game, path in HUB_QUICK_LINKS}
        for key, game_slug, href in HUB_TOOLS:
            destination = self.hub_tool_href(lang, game_slug, href)
            if destination in seen:
                continue
            seen.add(destination)
            kr = self.kr_badge(lang, game_slug in EXTRA_APPS)
            gname, gmark, gcolor, gcover = "", "?", "#ff2e63", ""
            if game_slug in EXTRA_APPS:
                gname, gcolor = self.app_label(game_slug, lang), self.app_accent(game_slug)
                gmark = EXTRA_APPS[game_slug].get("mark", game_slug[:1].upper())
            elif game_slug in self.by_slug:
                g = self.by_slug[game_slug]
                gname, gcolor = g.title(lang), g.theme_value("accent", "#ff2e63")
                gmark = g.theme_value("mark", game_slug[:1].upper())
            if game_slug:
                gcover = self.cover_url(game_slug)
            cover_thumb = ""
            if game_slug:
                cover_thumb = (
                    f'<span class="tool-cover" data-cover-slot="{esc(game_slug)}" data-cover-name="{esc(gname)}" '
                    f'style="--cover-accent:{esc(gcolor)}">{self.cover_fallback(gname, gmark, compact=True)}{self.cover_img(gcover)}</span>'
                )
            cards.append(f"""
      <a class="card tool-card" href="{self.hub_tool_href(lang, game_slug, href)}" style="--tool-accent:{esc(gcolor)}">
        <span class="tool-head">{cover_thumb}<span class="tool-tag-row"><span class="tool-tag">{esc(self.P.get(f'hub.tool.{key}.tag', lang))}</span>{kr}</span></span>
        <h3>{esc(self.P.get(f'hub.tool.{key}.title', lang))}</h3>
        <p>{esc(self.P.get(f'hub.tool.{key}.desc', lang))}</p>
        <span class="go">{esc(self.P.get('hub.tool.open', lang))} →</span>
      </a>""")
        extra_tools = max(0, len(cards) - 4)
        fold_btn = (
            f'\n    <div class="section-fold-bar" data-fold-bar="tools" hidden>'
            f'<button class="btn btn--sm section-fold-btn" type="button" data-fold-toggle="tools" aria-expanded="false" '
            f'data-more="{esc(tpl(self.P.get("hub.fold.more_tools", lang), n=extra_tools))}" '
            f'data-less="{esc(self.P.get("hub.fold.less", lang))}">'
            f'{esc(tpl(self.P.get("hub.fold.more_tools", lang), n=extra_tools))}'
            f' <span aria-hidden="true">▾</span></button></div>'
            if extra_tools > 0 else ""
        )
        return f"""
<section class="section" id="tools">
  <div class="wrap">
    <div class="section-head section-head--compact">
      <div class="section-head-row">
        <h2>{esc(self.P.get('hub.tools.title', lang))}</h2>
        <div class="section-head-actions">
          <a class="section-more-link" href="#quick-tools">{esc(self.P.get('hub.quick.title', lang))} ↑</a>
        </div>
      </div>
      <p class="section-sub">{esc(self.P.get('hub.tools.sub', lang))}</p>
    </div>
    <div class="tool-grid" data-fold-wrap="tools" data-fold-limit="4">{''.join(cards)}
    </div>{fold_btn}
  </div>
</section>
"""

    def personal_bar(self, lang: str) -> str:
        """재방문자·즐겨찾기 사용자의 '내 게임' + '최근 방문' 영역 — static/js/hub.js 가 localStorage 로 그립니다."""
        return f"""
    <div class="hub-personal" data-hub-personal hidden
         data-label-removed="{esc(self.P.get('hub.fav.removed', lang))}"
         data-label-cleared="{esc(self.P.get('hub.fav.cleared', lang))}"
         data-label-undo="{esc(self.P.get('hub.fav.undo', lang))}"
         data-label-fav-badge="★ {esc(self.P.get('hub.fav.title', lang))}"
         data-label-recent-badge="{esc(self.P.get('hub.recent.title', lang))}"
         data-label-remove-aria="{esc(self.P.get('hub.fav.remove_label', lang))}">
      <section class="personal-block personal-block--favs" data-fav-block>
        <div class="personal-head">
          <h2>{esc(self.P.get('hub.fav.title', lang))}<span class="personal-count" data-fav-count hidden></span></h2>
          <div class="personal-actions">
            <button class="personal-edit" type="button" data-onboard-open aria-expanded="false">{esc(self.P.get('hub.my.edit', lang))}</button>
            <button class="personal-clear" type="button" data-fav-clear hidden>{esc(self.P.get('hub.fav.clear', lang))}</button>
          </div>
        </div>
        <p class="personal-empty" data-fav-empty>{esc(self.P.get('hub.fav.empty', lang))}</p>
        <ul class="personal-list personal-list--cards" data-fav-list></ul>
      </section>
      <section class="personal-block personal-block--recent" data-recent-block hidden>
        <div class="personal-head">
          <h3>{esc(self.P.get('hub.recent.title', lang))}</h3>
          <button class="personal-clear" type="button" data-recent-clear>{esc(self.P.get('hub.recent.clear', lang))}</button>
        </div>
        <p class="personal-empty" data-recent-empty hidden>{esc(self.P.get('hub.recent.empty', lang))}</p>
        <ul class="personal-list personal-list--cards personal-list--recent-cards" data-recent-list></ul>
      </section>
    </div>
    <div class="nx-undo-toast" data-fav-undo-toast role="status" aria-live="polite" hidden>
      <span class="nx-undo-text" data-fav-undo-text></span>
      <button type="button" class="nx-undo-btn" data-fav-undo-btn>{esc(self.P.get('hub.fav.undo', lang))}</button>
    </div>"""

    # ---------------- 오늘의 NEXA (P1 #08) ---------------- #
    def extra_js_block(self, slug: str, marker: str, opener: str = "[", path: Path | None = None) -> str:
        """site/extra/<slug>/index.html (또는 지정한 파일) 안의 JS 배열·객체 리터럴 내용을 읽어 옵니다.

        독립 허브가 들고 있는 데이터(쿠폰·일정·숙제·피드)를 고치지 않고 읽기만 합니다.
        모양이 바뀌면 빈 문자열이 돌아오고, 부르는 쪽이 그 항목을 감춥니다(추측값 금지).
        """
        target = path or (SITE / "extra" / slug / "index.html")
        if not target.is_file():
            return ""
        close = {"[": "]", "{": "}"}.get(opener, "]")
        text = target.read_text(encoding="utf-8")
        start = text.find(marker)
        if start < 0:
            return ""
        begin = text.find(opener, start)
        if begin < 0:
            return ""
        depth = 0
        for index in range(begin, len(text)):
            char = text[index]
            if char == opener:
                depth += 1
            elif char == close:
                depth -= 1
                if depth == 0:
                    return text[begin + 1:index]
        return ""

    @staticmethod
    def json_items(block: str) -> list | None:
        """JSON 그대로 적힌 배열([{...}, {...}])이면 리스트로, 아니면 None.

        독립 허브가 공용 데이터(src=static/js/nexa-shared-data.js)로 옮겨 가도 같은 값을 읽도록
        두 모양(JSON 객체 / JS 객체 리터럴)을 모두 받습니다.
        """
        if not block.strip():
            return None
        text = "[" + block.strip().rstrip(",") + "]"
        try:
            value = json.loads(text)
        except json.JSONDecodeError:
            return None
        return value if isinstance(value, list) else None

    def today_stats(self) -> dict:
        """'오늘의 NEXA'가 세는 값의 원본 — 쿠폰 · 오늘 일정 · 숙제 · 신규 소식.

        모두 사이트가 이미 들고 있는 데이터에서 세고, 읽지 못한 항목은 None 으로 둡니다.
        """
        today = str(self.build_date)[:10]

        def slug_of(tag: str) -> str:
            return GAME_TAG_SLUG.get(tag, tag)

        data: dict = {"date": today, "codes": None, "events": None, "news": None,
                      "tasks": None, "taskDefault": list(TASK_DEFAULT_GAMES)}

        # 쿠폰 — 공식 확인(s == "official", verify 미설정)이며 만료일이 지나지 않은 코드만 집계.
        # 상태(s)가 비어 있거나 official 이 아닌 항목은 미확인으로 제외하고, 정확한 만료 시각(expireAt)과 상태 원문을 보존해
        # 브라우저(today.js)가 현재 시각 기준으로 실시간 재판정할 수 있게 합니다(B-19).
        shared = SITE / "static" / "js" / "nexa-shared-data.js"
        def read_codes(block: str) -> list | None:
            """JSON 으로 적힌 코드 배열 → [[태그, slug, 코드, 만료시각/일, 상태], ...]. JS 리터럴이면 None."""
            items = self.json_items(block)
            if items is None:
                return None
            rows = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                status = str(item.get("s") or "").strip()
                if status != "official":
                    continue
                if item.get("verify"):
                    continue
                tag = str(item.get("g") or "").strip()
                code = str(item.get("code") or "").strip()
                ends = str(item.get("expireAt") or item.get("ends") or item.get("expireDate") or "").strip()
                if not tag or not code:
                    continue
                if ends and ends[:10] < today:
                    continue
                rows.append([tag, slug_of(tag), code, ends, status])
            return rows

        codes = None
        if shared.is_file():
            codes = read_codes(self.extra_js_block("codes", "var ACTIVE = [", path=shared))
        if codes is None:
            block = self.extra_js_block("codes", "var ACTIVE = [")
            codes = read_codes(block)
            if codes is None and block:
                # 예전 모양: { g: "silver", code: "...", s: "official", ends: "..." } 한 줄짜리 JS 리터럴
                codes = []
                for match in re.finditer(r'\{[^\n]*?g:\s*"([^"]+)"[^\n]*?code:\s*"([^"]+)"[^\n]*?\}', block):
                    line = match.group(0)
                    if 's: "official"' not in line and 's:"official"' not in line:
                        continue
                    if re.search(r'\bverify:\s*true\b', line):
                        continue
                    tag, code = match.group(1), match.group(2)
                    ends_m = re.search(r'(?:expireAt|ends|expireDate):\s*"([^"]*)"', line)
                    ends = ends_m.group(1).strip() if ends_m else ""
                    if ends and ends[:10] < today:
                        continue
                    codes.append([tag, slug_of(tag), code, ends, "official"])
        if codes is not None:
            data["codes"] = codes

        # 일정 — 오늘 하루에 걸린 일정(진행 중 포함, 유형 t 보존)
        block = self.extra_js_block("calendar", "var EVENTS = [")
        if block:
            events: list = []
            items = self.json_items(block)
            if items is not None:
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    tag = str(item.get("g") or "")
                    start = str(item.get("start") or "")
                    end = str(item.get("end") or "")
                    kind = str(item.get("t") or "")
                    if not tag or not start:
                        continue
                    start_day = start[:10]
                    end_day = end[:10] if end else start_day
                    if start_day <= today <= end_day:
                        events.append([slug_of(tag), start, end_day, kind])
            else:
                for match in re.finditer(r'\{ id: "([^"]+)"(.*?)(?=\n    \{ id:|\Z)', block, re.S):
                    segment = match.group(2)
                    tag = re.search(r'g: "([^"]+)"', segment)
                    kind_m = re.search(r't: "([^"]+)"', segment)
                    start = re.search(r'start: "([^"]+)"', segment)
                    end = re.search(r'end: "([^"]+)"', segment)
                    if not tag or not start:
                        continue
                    start_day = start.group(1)[:10]
                    end_day = end.group(1)[:10] if end else start_day
                    if start_day <= today <= end_day:
                        events.append([slug_of(tag.group(1)), start.group(1), end_day, kind_m.group(1) if kind_m else ""])
            data["events"] = events

        # 신규 소식 — 오늘 날짜로 올라온 업데이트
        block = self.extra_js_block("feed", "var ITEMS = [")
        if block:
            news: list = []
            items = self.json_items(block)
            if items is not None:
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    tag = str(item.get("g") or "")
                    date = str(item.get("date") or "")
                    if tag and date[:10] == today:
                        news.append([slug_of(tag), date])
            else:
                for match in re.finditer(r'\{\s*id: "([^"]+)", g: "([^"]+)", t: "([^"]+)", date: "([^"]+)"', block):
                    if match.group(4)[:10] == today:
                        news.append([slug_of(match.group(2)), match.group(4)])
            data["news"] = news

        # 숙제 — MY NEXA 가 들고 있는 게임별 일일·주간 목록의 키
        block = self.extra_js_block("my", "var TASKS = {", opener="{")
        if block:
            tasks = {}
            for match in re.finditer(r'^    "([a-z0-9-]+)": \{', block, re.M):
                segment = block[match.end():]
                daily = re.search(r'daily: \[(.*?)\n      \]', segment, re.S)
                weekly = re.search(r'weekly: \[(.*?)\n      \]', segment, re.S)
                tasks[match.group(1)] = {
                    "d": re.findall(r'\{ k: "([^"]+)"', daily.group(1)) if daily else [],
                    "w": re.findall(r'\{ k: "([^"]+)"', weekly.group(1)) if weekly else [],
                }
            data["tasks"] = tasks
        return data

    def today_counts(self, data: dict) -> dict:
        """서버가 그리는 초기 숫자 — 즐겨찾기가 없을 때의 '전체' 기준값."""
        codes = data.get("codes")
        events = data.get("events")
        news = data.get("news")
        tasks = data.get("tasks")
        task_total = None
        if tasks is not None:
            task_total = 0
            for slug in data.get("taskDefault") or []:
                catalog = tasks.get(slug) or {}
                task_total += len(catalog.get("d") or []) + len(catalog.get("w") or [])
        today = str(data.get("date") or self.build_date)[:10]
        try:
            soon_limit = (datetime.fromisoformat(today) + timedelta(days=7)).strftime("%Y-%m-%d")
        except ValueError:
            soon_limit = ""
        code_count = None
        expiring_soon = 0
        if codes is not None:
            code_count = 0
            for row in codes:
                status = str(row[4]).strip() if len(row) > 4 else ""
                if status != "official":
                    continue
                ends_raw = str(row[3] if len(row) > 3 else "").strip()
                ends_day = ends_raw[:10]
                if ends_day and ends_day < today:
                    continue
                code_count += 1
                if soon_limit and ends_day and today <= ends_day <= soon_limit:
                    expiring_soon += 1
        ongoing_events = 0
        if events is not None:
            for row in events:
                kind = str(row[3] if len(row) > 3 else "")
                if kind in ("event", "banner"):
                    ongoing_events += 1
        return {
            "codes": code_count,
            "events": len(events) if events is not None else None,
            "tasks": task_total,
            "news": len(news) if news is not None else None,
            "expiring": expiring_soon,
            "ongoing": ongoing_events,
        }

    def today_section(self, lang: str) -> str:
        """'오늘의 NEXA' — 공식 확인 코드·확인된 일정·남은 숙제·신규 소식과 확인 가능한 만료 임박/진행 중 이벤트."""
        data = self.today_stats()
        counts = self.today_counts(data)
        today_svgs = {
            "codes": '<svg class="nx-svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
            "events": '<svg class="nx-svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
            "tasks": '<svg class="nx-svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="m9 12 2 2 4-4"/></svg>',
            "news": '<svg class="nx-svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
        }
        arrow_svg = '<svg class="nx-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>'
        tiles = [
            ("codes", "hub.today.codes", "codes"),
            ("events", "hub.today.events", "calendar"),
            ("tasks", "hub.today.tasks", "my"),
            ("news", "hub.today.news", "feed"),
        ]
        rows = []
        kr_tile = self.kr_badge(lang, True)
        for key, label_key, app in tiles:
            count = counts.get(key)
            if key == "tasks":
                value = esc(self.P.get("hub.today.tasks.setup", lang)) if count is not None else "—"
                state = "setup" if count is not None else "missing"
                state_cls = " is-setup" if count is not None else " is-missing"
                tile_label = esc(self.P.get("hub.today.tasks.setup_label", lang)) if count is not None else esc(self.P.get(label_key, lang))
            else:
                value = str(count) if count is not None else "—"
                state = "missing" if count is None else ("active" if count > 0 else "zero")
                state_cls = " is-missing" if count is None else (" is-empty" if count == 0 else "")
                tile_label = esc(self.P.get(label_key, lang))
            href = self.extra_app_href(app) + ("#tab-tasks" if key == "tasks" else "")
            rows.append(
                f'<li><a class="today-tile{state_cls}" href="{href}" data-today-tile="{key}" data-today-state="{state}">'
                f'<span class="today-ic today-ic--{key}" aria-hidden="true">{today_svgs[key]}</span>'
                f'<span class="today-body">'
                f'<b class="today-value" data-today-value="{key}">{value}</b>'
                f'<span class="today-label" data-today-label="{key}">{tile_label}{kr_tile}</span>'
                f'</span><span class="today-go" aria-hidden="true">{arrow_svg}</span></a></li>'
            )
        exp_n = counts.get("expiring") or 0
        on_n = counts.get("ongoing") or 0
        exp_text = tpl(self.P.get("hub.today.expiring", lang), n=exp_n) if exp_n else ""
        on_text = tpl(self.P.get("hub.today.ongoing", lang), n=on_n) if on_n else ""
        kr_note = self.P.get("hub.kr_note", lang)
        kr_note_html = f'<span class="today-kr-note">{esc(kr_note)}</span>' if (lang != "ko" and kr_note) else ""
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        return f"""
<section class="section section--today" id="today">
  <div class="wrap">
    <div class="today-card" data-today-card
         data-label-all="{esc(self.P.get('hub.today.scope.all', lang))}"
         data-label-mine="{esc(self.P.get('hub.today.scope.mine', lang))}"
         data-label-expiring="{esc(self.P.get('hub.today.expiring', lang))}"
         data-label-ongoing="{esc(self.P.get('hub.today.ongoing', lang))}"
         data-label-missing="{esc(self.P.get('hub.today.missing', lang))}"
         data-label-tasks-default="{esc(self.P.get('hub.today.tasks', lang))}"
         data-label-tasks-setup="{esc(self.P.get('hub.today.tasks.setup', lang))}"
         data-label-tasks-setup-label="{esc(self.P.get('hub.today.tasks.setup_label', lang))}">
      <div class="today-head">
        <div class="today-title">
          <h2>{esc(self.P.get('hub.today.title', lang))}</h2>
          <p class="section-sub">{esc(self.P.get('hub.today.sub', lang))}</p>
        </div>
        <div class="today-meta">
          <span class="today-scope" data-today-scope>{esc(self.P.get('hub.today.scope.all', lang))}</span>
          <a class="today-pill today-pill--warn" href="{self.extra_app_href('codes')}" data-today-expiring{"" if exp_n else " hidden"}>{esc(exp_text)}</a>
          <a class="today-pill today-pill--live" href="{self.extra_app_href('calendar')}" data-today-ongoing{"" if on_n else " hidden"}>{esc(on_text)}</a>
          <a class="today-my-link" href="{self.extra_app_href('my')}#tab-tasks" data-today-my-link>{esc(self.P.get('hub.today.my_link', lang))}{kr_tile}</a>
          {kr_note_html}
        </div>
      </div>
      <ul class="today-tiles">{''.join(rows)}</ul>
    </div>
    <script type="application/json" data-today-data>{payload}</script>
  </div>
</section>"""

    def hero_shortcuts(self, lang: str) -> str:
        """히어로 우측(PC 2×2) / 검색 하단(모바일 4열) 핵심 서비스 바로가기 패널(오늘의 NEXA 수치 중복 최소화)."""
        svgs = {
            "codes": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"/></svg>',
            "calendar": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
            "feed": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
            "my": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
        }
        kr = self.kr_badge(lang, True)
        items = [
            ("codes", "codes", "hub.hero.shortcut.codes", self.P.get("hub.hero.shortcut.codes_sub", lang)),
            ("events", "calendar", "hub.hero.shortcut.calendar", self.P.get("hub.hero.shortcut.calendar_sub", lang)),
            ("news", "feed", "hub.hero.shortcut.feed", self.P.get("hub.hero.shortcut.feed_sub", lang)),
            ("my", "my", "hub.hero.shortcut.my", self.P.get("hub.hero.shortcut.my_new", lang)),
        ]
        cards = []
        for stat_key, app, title_key, sub_val in items:
            link_attrs = f' data-hero-shortcut="{stat_key}"'
            stat_attrs = ""
            if stat_key == "my":
                link_attrs += ' data-hero-my-unset="true"'
                stat_attrs = (
                    f' data-hero-stat="my"'
                    f' data-label-new="{esc(self.P.get("hub.hero.shortcut.my_new", lang))}"'
                    f' data-label-mine="{esc(self.P.get("hub.hero.shortcut.my_mine", lang))}"'
                )
            cards.append(
                f'<a class="hero-sc hero-sc--{stat_key}" href="{self.extra_app_href(app)}"{link_attrs}>'
                f'<span class="hero-sc-ic" aria-hidden="true">{svgs[app]}</span>'
                f'<span class="hero-sc-body">'
                f'<strong class="hero-sc-title">{esc(self.P.get(title_key, lang))}{kr}</strong>'
                f'<span class="hero-sc-stat"{stat_attrs}>{esc(sub_val)}</span>'
                f'</span></a>'
            )
        return (
            f'<nav class="hub-hero-shortcuts" aria-label="{esc(self.P.get("hub.hero.shortcut.aria", lang))}">'
            f'{"".join(cards)}</nav>'
        )

    def hot_strip(self, lang: str) -> str:
        """히어로 검색 아래 인기 검색 순위 스트립 — 탭 한 번으로 검색 실행(065-A).

        실시간 집계가 아니라 기존 인기 검색어(search.pop.*)를 순위 칩으로 노출합니다."""
        flame = ('<svg class="nx-svg" width="14" height="14" viewBox="0 0 24 24" fill="none" '
                 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
                 'aria-hidden="true"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>')
        items = "".join(
            f'<li><button class="hub-hot-chip" type="button" data-hot-term="{esc(self.P.get(f"search.pop.{n}", lang))}">'
            f'<b class="hub-hot-rank" aria-hidden="true">{n}</b>{esc(self.P.get(f"search.pop.{n}", lang))}</button></li>'
            for n in range(1, 6))
        label = esc(self.P.get("search.popular", lang))
        return (f'<nav class="hub-hot" aria-label="{label}">'
                f'<span class="hub-hot-label">{flame}{label}</span>'
                f'<ol class="hub-hot-list">{items}</ol></nav>')

    def home_css(self, page: str) -> str:
        """069-E 홈 한 화면 흐름 스타일 — 허브 페이지에서만 로드합니다."""
        if page != "hub":
            return ""
        return f'<link rel="stylesheet" href="{self.asset_url("/assets/css/nexa-homeflow.css")}?v={self.build_id}">'

    def home_recent(self, lang: str) -> str:
        """069-E 홈 히어로 '최근 검색' 칩 자리 — static/js/search.js 가 nexa:recent-search:v1 로 그립니다."""
        return (
            f'<div class="hub-recent" data-home-recent hidden '
            f'data-label-recent="{esc(self.P.get("search.recent", lang))}" '
            f'data-label-clear="{esc(self.P.get("search.recent.clear", lang))}" '
            f'data-label-remove="{esc(self.P.get("search.recent.remove", lang))}">'
            f'<span class="hub-recent-label">{esc(self.P.get("search.recent", lang))}</span>'
            f'<div class="hub-recent-list" data-home-recent-list></div></div>'
        )

    def _flow_game(self, slug: str, lang: str) -> dict | None:
        """069-E 홈 랭킹 행에 쓸 게임 메타 — 인기·허브 게임 카드와 같은 값(POPULAR_GAMES 기준)."""
        if slug in EXTRA_APPS:
            meta = EXTRA_APPS[slug]
            name = self.app_label(slug, lang)
            accent, url = self.app_accent(slug), self.extra_app_href(slug)
            mark = meta.get("mark", slug[:1].upper())
        elif slug in self.by_slug:
            game = self.by_slug[slug]
            name = game.title(lang)
            accent, url = game.theme_value("accent", "#ff2e63"), self.url(lang, game, "home")
            mark = game.theme_value("mark", slug[:1].upper())
        else:
            return None
        genre_id = self.genre_of.get(slug, "")
        genre = self.genre_label(genre_id, lang) if genre_id else ""
        feat_key = f"hub.pop.feat.{slug}"
        subtitle = self.P.get(feat_key, lang) if self.P.has(feat_key) else genre
        return {"slug": slug, "name": name, "url": url, "accent": accent, "mark": mark,
                "cover": self.cover_url(slug), "subtitle": subtitle}

    def home_flow(self, lang: str) -> str:
        """069-E 홈 첫 화면 흐름 — ① 내 게임 우선 랭킹(즐겨찾기 → 최근 방문 → 인기 게임 순,
        즐겨찾기가 없으면 인기 게임이 그대로 채움) ② 빠른 이동(핵심 허브 타일 + 오늘 마감 쿠폰·
        일정·이벤트·소식·숙제 칩, static/js/nexa-homeflow.js 가 localStorage 로 갱신)을 한 묶음으로."""
        rows = []
        for idx, slug in enumerate(POPULAR_GAMES[:5], start=1):
            meta = self._flow_game(slug, lang)
            if not meta:
                continue
            fb = self.cover_fallback(meta["name"], meta["mark"], compact=True)
            art = self.cover_img(meta["cover"], "eager" if idx <= 2 else "lazy")
            badge = esc(self.P.get("hub.flow.rank.badge_popular", lang))
            rows.append(
                f'<li class="hf-rank-item">'
                f'<a class="hf-rank-row" href="{meta["url"]}" data-hf-slug="{esc(slug)}" data-hf-kind="popular">'
                f'<span class="hf-rank-num" aria-hidden="true">{idx}</span>'
                f'<span class="hf-rank-thumb" data-cover-slot="{esc(slug)}" data-cover-name="{esc(meta["name"])}" '
                f'style="--hf-accent:{esc(meta["accent"])}">{fb}{art}</span>'
                f'<span class="hf-rank-main"><span class="hf-rank-name">{esc(meta["name"])}</span>'
                f'<span class="hf-rank-sub">{esc(meta["subtitle"])}</span></span>'
                f'<span class="hf-rank-badge" data-hf-badge="popular">{badge}</span>'
                f'<span class="hf-rank-arrow" aria-hidden="true">›</span></a></li>'
            )
        hero_sc = self.hero_shortcuts(lang)
        my_href = self.extra_app_href("my")
        codes_href = self.extra_app_href("codes")
        calendar_href = self.extra_app_href("calendar")
        feed_href = self.extra_app_href("feed")
        return f"""
<section class="hf" id="home-flow" data-hf
  data-label-sub-mine="{esc(self.P.get('hub.flow.rank.sub_mine', lang))}"
  data-label-sub-popular="{esc(self.P.get('hub.flow.rank.sub_popular', lang))}"
  data-label-badge-mine="{esc(self.P.get('hub.flow.rank.badge_mine', lang))}"
  data-label-badge-visited="{esc(self.P.get('hub.flow.rank.badge_visited', lang))}"
  data-label-badge-popular="{esc(self.P.get('hub.flow.rank.badge_popular', lang))}"
  data-label-card-mine="{esc(self.P.get('hub.fav.title', lang))}"
  data-label-card-visited="{esc(self.P.get('hub.recent.title', lang))}"
  data-label-coupon="{esc(self.P.get('hub.flow.quick.coupon_today', lang))}"
  data-label-events="{esc(self.P.get('hub.flow.quick.events_today', lang))}"
  data-label-ongoing="{esc(self.P.get('hub.flow.quick.events_live', lang))}"
  data-label-news="{esc(self.P.get('hub.flow.quick.news_today', lang))}"
  data-label-tasks="{esc(self.P.get('hub.flow.quick.tasks_left', lang))}"
  data-href-codes="{codes_href}" data-href-calendar="{calendar_href}"
  data-href-feed="{feed_href}" data-href-my="{my_href}">
  <div class="wrap hf-wrap">
    <section class="hf-card hf-rank" aria-labelledby="hf-rank-title">
      <div class="hf-head">
        <h2 id="hf-rank-title">{esc(self.P.get('hub.flow.rank.title', lang))}</h2>
        <span class="hf-sub" data-hf-rank-sub>{esc(self.P.get('hub.flow.rank.sub_popular', lang))}</span>
        <a class="hf-link" href="#games">{esc(self.P.get('hub.flow.rank.all_link', lang))} →</a>
      </div>
      <ol class="hf-rank-list" data-hf-rank-list aria-label="{esc(self.P.get('hub.flow.rank.aria', lang))}">{''.join(rows)}</ol>
    </section>
    <section class="hf-card hf-quick" aria-labelledby="hf-quick-title">
      <div class="hf-head">
        <h2 id="hf-quick-title">{esc(self.P.get('hub.flow.quick.title', lang))}</h2>
      </div>
      {hero_sc}
      <div class="hf-chips" data-hf-chips hidden></div>
    </section>
  </div>
</section>"""

    def fresh_items(self, lang: str, limit: int = 8) -> list[dict]:
        """069-A 최근 업데이트 — 기존 updated/updated_at 만으로 최신순 정렬합니다.

        새 수치를 만들지 않습니다. 날짜가 없거나 미래인 항목은 빼고,
        같은 날짜는 이름순으로 고정해 빌드가 결정적입니다."""
        rows = []
        for slug in EXTRA_APPS:
            updated = str(self.app_meta(slug).get("updated") or "")[:10]
            days = self._days_since(updated)
            if days is None or days < 0:
                continue
            rows.append({"slug": slug, "name": self.app_label(slug, lang),
                         "url": self.extra_app_href(slug), "updated": updated,
                         "days": days, "accent": self.app_accent(slug),
                         "mark": EXTRA_APPS[slug].get("mark", slug[:1].upper()),
                         "extra": True})
        for game in self.games:
            updated = str(game.meta.get("updated_at") or "")[:10]
            days = self._days_since(updated)
            if days is None or days < 0:
                continue
            rows.append({"slug": game.slug, "name": game.title(lang),
                         "url": self.url(lang, game, "home"), "updated": updated,
                         "days": days,
                         "accent": game.theme_value("accent", "#ff2e63"),
                         "mark": game.theme_value("mark", game.slug[:1].upper()),
                         "extra": False})
        # 같은 날짜는 이름 오름차순, 날짜는 내림차순(안정 정렬 두 번).
        rows.sort(key=lambda r: r["name"])
        rows.sort(key=lambda r: r["updated"], reverse=True)
        return rows[:limit]

    def fresh_section(self, lang: str) -> str:
        """069-A Steam식 '최근 업데이트' 레일 — 한 줄 가로 스크롤, 날짜+상대시간.

        상대시간은 빌드 날짜 기준 서버 렌더 후 hub.js가 방문 날짜로 다시 계산해
        배포 뒤 며칠 지나도 '오늘'로 남지 않습니다."""
        items = self.fresh_items(lang)
        if not items:
            return ""
        cards = []
        for row in items:
            days = row["days"]
            if days == 0:
                rel = self.P.get("hub.fresh.today", lang)
                tone = "is-today"
            elif days == 1:
                rel = self.P.get("hub.fresh.yesterday", lang)
                tone = "is-week"
            else:
                rel = tpl(self.P.get("hub.fresh.days", lang), n=days)
                tone = "is-week" if days <= 7 else "is-old"
            cover = self.cover_url(row["slug"])
            kr = self.kr_badge(lang, row["extra"], cls="fresh-kr")
            cards.append(
                f'<li><a class="fresh-card" href="{esc(row["url"])}" '
                f'data-fresh-slug="{esc(row["slug"])}" style="--fresh-accent:{esc(row["accent"])}">'
                f'<span class="fresh-cover" data-cover-slot="{esc(row["slug"])}" '
                f'data-cover-name="{esc(row["name"])}" style="--cover-accent:{esc(row["accent"])}">'
                f'{self.cover_fallback(row["name"], row["mark"], compact=True)}'
                f'{self.cover_img(cover)}</span>'
                f'<span class="fresh-body"><b class="fresh-name">{esc(row["name"])}{kr}</b>'
                f'<span class="fresh-meta"><i class="fresh-dot {tone}" aria-hidden="true"></i>'
                f'<time datetime="{esc(row["updated"])}" data-fresh-date="{esc(row["updated"])}" '
                f'data-fresh-rel>{esc(rel)}</time>'
                f'<span class="fresh-date mono">{esc(row["updated"][5:])}</span></span>'
                f'</span></a></li>')
        return f"""
<section class="section section--fresh" id="fresh" data-fresh
         data-label-today="{esc(self.P.get('hub.fresh.today', lang))}"
         data-label-yesterday="{esc(self.P.get('hub.fresh.yesterday', lang))}"
         data-label-days="{esc(self.P.get('hub.fresh.days', lang))}">
  <div class="wrap">
    <div class="section-head section-head--compact fresh-head">
      <h2>{esc(self.P.get('hub.fresh.title', lang))}</h2>
      <p class="section-sub">{esc(self.P.get('hub.fresh.sub', lang))}</p>
      <span class="fresh-nav">
        <button class="fresh-nav-btn" type="button" data-fresh-prev aria-label="{esc(self.P.get('hub.fresh.prev', lang))}" disabled>‹</button>
        <button class="fresh-nav-btn" type="button" data-fresh-next aria-label="{esc(self.P.get('hub.fresh.next', lang))}">›</button>
      </span>
    </div>
    <ul class="fresh-rail" data-fresh-rail>{''.join(cards)}</ul>
    <div class="fresh-progress" aria-hidden="true"><i data-fresh-progress></i></div>
  </div>
</section>"""

    def popular_section(self, lang: str) -> str:
        """추천 게임 허브 — 첫 화면에서 큰 대표 이미지·게임명·장르/상태·핵심 기능 칩·즐겨찾기 버튼으로 바로 탐색합니다."""
        cards = []
        for slug in POPULAR_GAMES:
            is_extra = slug in EXTRA_APPS
            if is_extra:
                meta = EXTRA_APPS[slug]
                name = self.app_label(slug, lang)
                accent, url = self.app_accent(slug), self.extra_app_href(slug)
                mark = meta.get("mark", slug[:1].upper())
                g_state, _ = self.app_states(slug)
            elif slug in self.by_slug:
                game = self.by_slug[slug]
                name = game.title(lang)
                accent, url = game.theme_value("accent", "#ff2e63"), self.url(lang, game, "home")
                mark = game.theme_value("mark", slug[:1].upper())
                g_state, _ = self.game_states(game)
            else:
                continue
            genre_id = self.genre_of.get(slug, "")
            genre = self.genre_label(genre_id, lang) if genre_id else ""
            feat_key = f"hub.pop.feat.{slug}"
            subtitle = self.P.get(feat_key, lang) if self.P.has(feat_key) else genre
            feat_parts = [p.strip() for p in subtitle.split("·") if p.strip()]
            feat_html = "".join(f'<span class="pop-feat-chip">{esc(p)}</span>' for p in feat_parts) if feat_parts else esc(subtitle)
            cover = self.cover_url(slug)
            loading = "eager" if len(cards) < 4 else "lazy"
            fb = self.cover_fallback(name, mark)
            art = self.cover_img(cover, loading, priority=len(cards) == 0)
            kr = self.kr_badge(lang, is_extra, cls="pop-kr-badge")
            status_key = "hub.card.status.live" if g_state == "live" else "hub.card.status.upcoming"
            status_cls = "is-live" if g_state == "live" else "is-upcoming"
            meta_badges = (
                f'<span class="pop-meta-badges">'
                f'<span class="pop-status {status_cls}">{esc(self.P.get(status_key, lang))}</span>'
                + (f'<span class="pop-genre-pill">{esc(genre)}</span>' if genre else "")
                + '</span>'
            )
            fav = self.fav_button(slug, name, url, accent, cover, lang, feat=subtitle)
            cards.append(
                f'<li class="pop-item"><article class="pop-card" data-pop-slug="{esc(slug)}" data-genre="{esc(genre_id)}" style="--pop-accent:{esc(accent)}">'
                f'{fav}'
                f'<a class="pop-game" href="{url}">'
                f'<span class="pop-cover{"" if cover else " is-mark"}" data-cover-slot="{esc(slug)}" data-cover-name="{esc(name)}" style="--cover-accent:{esc(accent)}">{fb}{art}{meta_badges}{kr}</span>'
                f'<span class="pop-text"><span class="pop-title-row"><b>{esc(name)}</b><span class="pop-arrow" aria-hidden="true">→</span></span>'
                f'<span class="pop-features">{feat_html}</span></span></a></article></li>'
            )
        if not cards:
            return ""
        return f"""
<section class="section section--featured" id="popular">
  <div class="wrap">
    <div class="section-head section-head--compact">
      <div class="section-head-row">
        <h2 data-popular-title data-title-new="{esc(self.P.get('hub.popular.title', lang))}" data-title-returning="{esc(self.P.get('hub.popular.other', lang))}">{esc(self.P.get('hub.popular.title', lang))}</h2>
        <div class="section-head-actions">
          <button class="section-text-btn" type="button" data-onboard-open data-popular-pick aria-expanded="false" hidden>{esc(self.P.get('hub.onboard.reopen', lang))}</button>
          <a class="section-more-link" href="#games">{esc(self.P.get('hub.popular.all_link', lang))} →</a>
        </div>
      </div>
      <p class="section-sub">{esc(self.P.get('hub.popular.sub', lang))}</p>
    </div>
    <ul class="pop-grid">{''.join(cards)}</ul>
  </div>
</section>
"""

    def onboarding_dialog(self, lang: str) -> str:
        """첫 방문 비차단형 관심 게임 설정 — 초기 한 줄 안내 → '설정하기' 클릭 시 게임 목록 확장."""
        cards = []
        for slug in ONBOARD_GAMES:
            if slug in EXTRA_APPS:
                name = self.app_label(slug, lang)
                url, accent = self.extra_app_href(slug), self.app_accent(slug)
                mark = EXTRA_APPS[slug].get("mark", slug[:1].upper())
            elif slug in self.by_slug:
                game = self.by_slug[slug]
                name, url = game.title(lang), self.url(lang, game, "home")
                accent = game.theme_value("accent", "#ff2e63")
                mark = game.theme_value("mark", slug[:1].upper())
            else:
                continue
            cover = self.cover_url(slug)
            fb = self.cover_fallback(name, mark, compact=True)
            art = self.cover_img(cover)
            cards.append(
                f'<button class="onboard-card" type="button" aria-pressed="false"'
                f' data-onboard-game="{esc(slug)}" data-onboard-name="{esc(name)}"'
                f' data-onboard-url="{esc(url)}" data-onboard-color="{esc(accent)}"'
                f' data-onboard-img="{esc(cover)}" style="--onboard-accent:{esc(accent)}">'
                f'<span class="onboard-thumb{"" if cover else " is-mark"}" data-cover-slot="{esc(slug)}" data-cover-name="{esc(name)}" style="--cover-accent:{esc(accent)}">{fb}{art}</span>'
                f'<span class="onboard-name">{esc(name)}</span>'
                f'<span class="onboard-check" aria-hidden="true"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span></button>'
            )
        if not cards:
            return ""
        # <script type="application/json"> 안은 엔티티가 풀리지 않으므로 esc() 없이 넣습니다(</ 만 막음).
        labels_json = json.dumps({"picked": self.P.get("hub.onboard.picked", lang)},
                                 ensure_ascii=False).replace("</", "<\\/")
        sliders_svg = ('<svg class="nx-svg" width="16" height="16" viewBox="0 0 24 24" fill="none" '
                       'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                       '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>'
                       '<line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>'
                       '<line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>'
                       '<line x1="2" y1="14" x2="6" y2="14"/><line x1="10" y1="8" x2="14" y2="8"/>'
                       '<line x1="18" y1="16" x2="22" y2="16"/></svg>')
        return f"""
<section class="nx-onboard" data-onboard role="region" aria-labelledby="nx-onboard-title" hidden>
  <div class="nx-onboard-prompt" data-onboard-prompt>
    <span class="nx-onboard-prompt-ic" aria-hidden="true">{sliders_svg}</span>
    <p class="nx-onboard-prompt-text">{esc(self.P.get('hub.onboard.prompt', lang))}</p>
    <div class="nx-onboard-prompt-actions">
      <button class="btn btn--sm btn--primary" type="button" data-onboard-expand>{esc(self.P.get('hub.onboard.cta', lang))}</button>
      <button class="nx-onboard-close" type="button" data-onboard-skip aria-label="{esc(self.P.get('hub.onboard.close', lang))}">×</button>
    </div>
  </div>
  <div class="nx-onboard-panel" data-onboard-panel hidden>
    <div class="nx-onboard-head">
      <div class="nx-onboard-copy">
        <h2 id="nx-onboard-title">{esc(self.P.get('hub.onboard.title', lang))}</h2>
        <p class="nx-onboard-sub">{esc(self.P.get('hub.onboard.sub', lang))}</p>
      </div>
    </div>
    <div class="nx-onboard-grid">{''.join(cards)}</div>
    <div class="nx-onboard-foot">
      <p class="nx-onboard-hint" data-onboard-hint hidden>{esc(self.P.get('hub.onboard.hint', lang))}</p>
      <div class="nx-onboard-actions">
        <button class="btn btn--sm" type="button" data-onboard-skip>{esc(self.P.get('hub.onboard.close', lang))}</button>
        <button class="btn btn--sm btn--primary" type="button" data-onboard-done data-label-idle="{esc(self.P.get('hub.onboard.done', lang))}" disabled>{esc(self.P.get('hub.onboard.done', lang))}</button>
      </div>
    </div>
  </div>
</section>
<script type="application/json" data-onboard-labels>{labels_json}</script>
"""

    def quick_panel(self, lang: str) -> str:
        """추천 게임 도구 — 가로형 아이콘 카드 스트립(인기 순위 숫자 제거, 접기/펼치기 유지)."""
        tool_svgs = {
            "lol-augments": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
            "pokemon-type": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
            "silver-chars": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>',
            "tft-items": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>',
            "ananta-calc": '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="2"/><line x1="8" y1="6" x2="16" y2="6"/><line x1="8" y1="11" x2="8" y2="11"/><line x1="12" y1="11" x2="12" y2="11"/><line x1="16" y1="11" x2="16" y2="11"/><line x1="8" y1="15" x2="8" y2="15"/><line x1="12" y1="15" x2="12" y2="15"/><line x1="16" y1="15" x2="16" y2="15"/></svg>',
        }
        default_svg = '<svg class="nx-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>'
        rows = []
        for index, (key, game_slug, href) in enumerate(HUB_QUICK_LINKS, start=1):
            is_extra = game_slug in EXTRA_APPS
            gmark = "?"
            if is_extra:
                game_label = self.app_label(game_slug, lang)
                accent = self.app_accent(game_slug)
                gmark = EXTRA_APPS[game_slug].get("mark", game_slug[:1].upper())
            elif game_slug in self.by_slug:
                game_label = self.by_slug[game_slug].title(lang)
                accent = self.by_slug[game_slug].theme_value("accent", "#ff2e63")
                gmark = self.by_slug[game_slug].theme_value("mark", game_slug[:1].upper())
            else:
                game_label = ""
                accent = "#ff2e63"
            extra = ' class="is-extra" hidden' if index > HUB_QUICK_VISIBLE else ""
            kr = self.kr_badge(lang, is_extra)
            icon_svg = tool_svgs.get(key, default_svg)
            qt_cover = ""
            if game_slug:
                qt_cover = (
                    f'<span class="qt-cover" data-cover-slot="{esc(game_slug)}" data-cover-name="{esc(game_label)}" '
                    f'style="--cover-accent:{esc(accent)}">{self.cover_fallback(game_label, gmark, compact=True)}{self.cover_img(self.cover_url(game_slug))}</span>'
                )
            rows.append(f"""
        <li{extra}>
          <a class="quick-tool-card" href="{self.hub_tool_href(lang, game_slug, href)}" style="--qt-accent:{esc(accent)}">
            <span class="qt-ic" aria-hidden="true">{icon_svg}</span>
            <span class="t"><b>{esc(self.P.get(f'hub.tool.{key}.short', lang))}{kr}</b><small class="qt-sub">{qt_cover}<span class="qt-game">{esc(game_label)}</span></small></span>
            <span class="g" aria-hidden="true">→</span>
          </a>
        </li>""")
        hidden_count = max(0, len(HUB_QUICK_LINKS) - HUB_QUICK_VISIBLE)
        expand = (f'<button class="hub-quick-expand" type="button" data-quick-expand '
                  f'data-more="{esc(tpl(self.P.get("hub.quick.expand", lang), n=hidden_count))}" '
                  f'data-less="{esc(self.P.get("hub.quick.collapse", lang))}" aria-expanded="false">'
                  f'{esc(tpl(self.P.get("hub.quick.expand", lang), n=hidden_count))}'
                  f'<span aria-hidden="true">▾</span></button>' if hidden_count else "")
        return f"""
<section class="section section--quicktools" id="quick-tools">
  <div class="wrap">
    <div class="section-head section-head--compact">
      <div class="section-head-row">
        <h2>{esc(self.P.get('hub.quick.title', lang))}</h2>
        <div class="section-head-actions">
          {expand}
          <a class="section-more-link" href="#tools">{esc(self.P.get('hub.quick.more', lang))} →</a>
        </div>
      </div>
      <p class="section-sub">{esc(self.P.get('hub.quick.sub', lang))}</p>
    </div>
    <ul class="hub-quick-list" data-quick-list>{''.join(rows)}
    </ul>
  </div>
</section>"""

    def extra_titles(self) -> list[str]:
        """홈 통계에 세는 타이틀 — 플랫폼 도구(codes·calendar)는 제외."""
        return [slug for slug in EXTRA_APPS if slug not in PLATFORM_TOOLS]

    def hub_body(self, lang: str) -> str:
        # 장르 필터 탭 — 전체 + 장르별. 괄호 안 숫자는 그 묶음에 든 게임 수입니다.
        filters = [
            f'<button type="button" role="tab" aria-selected="true" data-genre-filter="all">'
            f'{esc(self.P.get("genre.all", lang))}<small>{len(self.genre_items())}</small></button>'
        ]
        for group in self.genre_groups:
            filters.append(
                f'<button type="button" role="tab" aria-selected="false" data-genre-filter="{group["id"]}">'
                f'{esc(self.genre_label(group["id"], lang))}<small>{len(group["items"])}</small></button>'
            )
        genre_filter = ('<div class="nx-seg nx-genretabs" role="tablist" '
                        f'aria-label="{esc(self.P.get("genre.label", lang))}">'
                        + "".join(filters) + '</div>')

        # 장르별 묶음 — 묶음 제목 아래에 게임 카드, 허브가 없는 게임은 링크 없는 카드로 자리만.
        blocks = []
        for group in self.genre_groups:
            group_cards = []
            for item in group["items"]:
                if item["kind"] == "game":
                    group_cards.append(self.extra_game_card(item["slug"], lang)
                                       if item["slug"] in EXTRA_APPS
                                       else self.game_card(item["game"], lang))
                else:
                    group_cards.append(self.soon_card(item, lang))
            blocks.append(
                f'<div class="genre-block" data-genre-group="{group["id"]}">'
                f'<h3 class="genre-head"><span>{esc(self.genre_label(group["id"], lang))}</span>'
                f'<small>{esc(self.genre_sub(group["id"], lang))}</small></h3>'
                f'<div class="game-grid">{"".join(group_cards)}</div></div>'
            )
        cards = "".join(blocks)
        points = "".join(
            f"""
      <article class="card feature-card">
        <h3><span class="feature-icon" aria-hidden="true">{glyph}</span>{esc(self.P.get(f'hub.point.{key}.title', lang))}</h3>
        <p>{esc(self.P.get(f'hub.point.{key}.desc', lang))}</p>
      </article>"""
            for key, glyph in (("data", "◈"), ("url", "⌁"), ("truth", "✓"))
        )
        releases = "".join(
            f"""
        <li class="release-row">
          <span class="release-dot" aria-hidden="true" style="background:{esc(g.theme_value('accent', '#ff2e63'))}"></span>
          <a class="release-name" href="{self.url(lang, g, 'home')}">
            <strong>{esc(g.title(lang))}</strong>
            <small>{esc(g.title_en())}</small>
          </a>
          <span class="release-genre">{esc(g.genres(lang))}</span>
          <span class="release-date mono">{esc(g.release_display(lang) or '—')}</span>
          {self.state_pair(*self.game_states(g), lang, cls="state-pair--row")}
        </li>"""
            for g in self.games
        )
        for slug, meta in EXTRA_APPS.items():
            # 플랫폼 도구(codes·calendar·my)는 게임이 아니므로 '출시 일정' 표에서 빠집니다.
            if slug in PLATFORM_TOOLS:
                continue
            releases += f"""
        <li class="release-row">
          <span class="release-dot" aria-hidden="true" style="background:{esc(self.app_accent(slug))}"></span>
          <a class="release-name" href="{self.extra_app_href(slug)}">
            <strong>{esc(self.app_label(slug, lang))}{self.kr_badge(lang, True)}</strong>
            <small>{esc(self.app_name_en(slug))}</small>
          </a>
          <span class="release-genre">{esc(self.P.get(f'hub.{slug}.genre', lang))}</span>
          <span class="release-date mono">{esc(self.P.get(meta['release_note_key'], lang) if meta.get('release_note_key') else (meta.get('release_note') or meta.get('release') or '—'))}</span>
          {self.state_pair(*self.app_states(slug), lang, cls="state-pair--row")}
        </li>"""
        search = self.search_box(lang, variant="inline")
        tools = self.tools_section(lang)
        quick = self.quick_panel(lang)
        personal = self.personal_bar(lang)
        today = self.today_section(lang)
        popular = self.popular_section(lang)
        fresh = self.fresh_section(lang)
        onboard = self.onboarding_dialog(lang)
        # 순차 오픈 게임이 하나도 없으면(전 타이틀 허브 가동) 안내 문단도 넣지 않습니다.
        genre_note = (f'<p class="genre-note" data-genre-note>{esc(self.P.get("hub.soon.note", lang))}</p>'
                      if self.soon_items() else "")
        extra_genres = max(0, len(blocks) - 2)
        games_fold = (
            f'\n    <div class="section-fold-bar section-fold-bar--mobile" data-fold-bar="games" hidden>'
            f'<button class="btn btn--sm section-fold-btn" type="button" data-fold-toggle="games" aria-expanded="false" '
            f'data-more="{esc(self.P.get("hub.fold.more_games", lang))}" '
            f'data-less="{esc(self.P.get("hub.fold.less", lang))}">'
            f'{esc(self.P.get("hub.fold.more_games", lang))} <span aria-hidden="true">▾</span></button></div>'
            if extra_genres > 0 else ""
        )
        roadmap_total = len(self.games) + sum(1 for s in EXTRA_APPS if s not in PLATFORM_TOOLS)
        extra_roadmap = max(0, roadmap_total - 5)
        roadmap_fold = (
            f'\n    <div class="section-fold-bar" data-fold-bar="roadmap" hidden>'
            f'<button class="btn btn--sm section-fold-btn" type="button" data-fold-toggle="roadmap" aria-expanded="false" '
            f'data-more="{esc(tpl(self.P.get("hub.fold.more_roadmap", lang), n=extra_roadmap))}" '
            f'data-less="{esc(self.P.get("hub.fold.less", lang))}">'
            f'{esc(tpl(self.P.get("hub.fold.more_roadmap", lang), n=extra_roadmap))} <span aria-hidden="true">▾</span></button></div>'
            if extra_roadmap > 0 else ""
        )
        gsec = self.guides_section(
            lang, self.guides[:6], section_id="guides",
            title_key="hub.guides.title", sub_key="hub.guides.sub",
            more_href=self.static_url(lang, "guides"),
            fold_limit=3,
        )
        hero_sc = self.hero_shortcuts(lang)
        hot = self.hot_strip(lang)
        # 069-E 홈 한 화면 흐름 — 최근 검색 칩 + 내 게임 우선 랭킹/빠른 이동.
        recent = self.home_recent(lang)
        flow = self.home_flow(lang)
        # 073-A 섹션 점프 내비 — Steam 스토어 서브내비/YouTube 칩처럼 긴 홈을 한 번에 이동.
        jump_items = [("fresh", "hub.fresh.title"), ("popular", "hub.popular.title"),
                      ("quick-tools", "hub.quick.title"), ("games", "hub.games.title"),
                      ("tools", "hub.tools.title"), ("guides", "hub.guides.title")]
        jump = ('<nav class="hub-jump" data-hub-jump aria-label="'
                + esc(self.P.get("hub.jump.label", lang)) + '"><div class="wrap hub-jump-row">'
                + "".join(f'<a class="hub-jump-chip" href="#{sid}" data-jump-link="{sid}">'
                          f'{esc(self.P.get(key, lang))}</a>' for sid, key in jump_items)
                + "</div></nav>")
        # 073-A 상태 필터 개수 — 카드 data-state 와 같은 버킷(live/그 외=upcoming)으로 셉니다.
        state_counts = {"live": 0, "upcoming": 0}
        for item in self.genre_items():
            if item["kind"] == "soon":
                state_counts["upcoming"] += 1
            elif item["slug"] in EXTRA_APPS:
                state_counts["live" if self.app_states(item["slug"])[0] == "live" else "upcoming"] += 1
            else:
                state_counts["live" if self.game_states(item["game"])[0] == "live" else "upcoming"] += 1
        state_seg = (
            f'<div class="games-state" role="group" aria-label="{esc(self.P.get("hub.games.state.label", lang))}">'
            f'<button type="button" data-game-state="all" aria-pressed="true">{esc(self.P.get("genre.all", lang))}</button>'
            f'<button type="button" data-game-state="live" aria-pressed="false">{esc(self.P.get("hub.card.status.live", lang))}<small>{state_counts["live"]}</small></button>'
            f'<button type="button" data-game-state="upcoming" aria-pressed="false">{esc(self.P.get("hub.card.status.upcoming", lang))}<small>{state_counts["upcoming"]}</small></button>'
            "</div>")
        return f"""
<section class="hero hero--hub">
  <div class="wrap">
    <div class="hub-hero-inner">
      <div class="hub-hero-main">
        <h1><span class="h1-name">{esc(self.P.get('hub.title_accent', lang))}</span><span class="h1-line">{esc(self.P.get('hub.title', lang))}</span></h1>
        {search}
        {hot}
        {recent}
      </div>
    </div>
  </div>
</section>
{flow}
{jump}
<button class="hub-sticky-search" type="button" data-search-open data-sticky-search hidden
        aria-label="{esc(self.P.get('hub.sticky_search', lang))}">
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
  <span>{esc(self.P.get('hub.sticky_search', lang))}</span>
</button>

<div class="hub-flow" data-hub-flow="new">
<section class="section section--mine" id="my-games" data-my-section data-has-personal="false">
  <div class="wrap">
    {personal}
    {onboard}
  </div>
</section>
{fresh}
{popular}
{today}
{quick}

<section class="section section--allgames" id="games">
  <div class="wrap">
    <div class="section-head section-head--compact">
      <div class="section-head-row">
        <h2>{esc(self.P.get('hub.games.title', lang))}</h2>
        <div class="section-head-actions">
          <a class="section-more-link" href="#today">{esc(self.P.get('hub.today.title', lang))} ↑</a>
        </div>
      </div>
      <p class="section-sub">{esc(self.P.get('hub.games.sub', lang))}</p>
    </div>
    <div class="games-controls">
      {genre_filter}
      <div class="games-controls-side">
        <span class="games-count" data-game-count data-count-tpl="{esc(self.P.get('hub.games.count', lang))}" aria-hidden="true">{esc(tpl(self.P.get('hub.games.count', lang), n=len(self.genre_items())))}</span>
        <button type="button" class="games-reset" data-game-reset hidden>{esc(self.P.get('hub.games.reset', lang))}</button>
        {state_seg}
        <button type="button" class="games-mine" data-game-mine aria-pressed="false" hidden>{esc(self.P.get('hub.games.mine_only', lang))}<small data-game-mine-count></small></button>
        <div class="games-sort" role="group" aria-label="{esc(self.P.get('hub.games.sort.label', lang))}">
          <button type="button" data-game-sort="default" aria-pressed="true">{esc(self.P.get('hub.games.sort.default', lang))}</button>
          <button type="button" data-game-sort="fresh" aria-pressed="false">{esc(self.P.get('hub.games.sort.fresh', lang))}</button>
          <button type="button" data-game-sort="name" aria-pressed="false">{esc(self.P.get('hub.games.sort.name', lang))}</button>
        </div>
        <div class="games-view" role="group" aria-label="{esc(self.P.get('hub.games.view.label', lang))}">
          <button type="button" data-game-view="grid" aria-pressed="true" aria-label="{esc(self.P.get('hub.games.view.grid', lang))}" title="{esc(self.P.get('hub.games.view.grid', lang))}">▦</button>
          <button type="button" data-game-view="list" aria-pressed="false" aria-label="{esc(self.P.get('hub.games.view.list', lang))}" title="{esc(self.P.get('hub.games.view.list', lang))}">☰</button>
        </div>
      </div>
    </div>
    <div class="genre-blocks" data-genre-blocks data-fold-wrap="games" data-fold-limit="2" data-fold-mobile-only="true" data-label-fresh="{esc(self.P.get('hub.fresh.title', lang))}">{cards}
    </div>
    <p class="games-mine-empty" data-game-mine-empty hidden>{esc(self.P.get('hub.games.mine_empty', lang))}</p>
    <p class="games-mine-empty" data-game-empty hidden>{esc(self.P.get('hub.games.empty', lang))}</p>{games_fold}
    {genre_note}
  </div>
</section>
</div>
{tools}
{gsec}

<section class="section" id="platform">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.P.get('hub.platform.title', lang))}</h2>
      <p>{esc(self.P.get('hub.platform.sub', lang))}</p>
    </div>
    <div class="grid grid-3">{points}
    </div>
  </div>
</section>

<section class="section" id="roadmap">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.P.get('hub.roadmap.title', lang))}</h2>
      <p>{esc(self.P.get('hub.roadmap.sub', lang))}</p>
    </div>
    <ul class="release-list" data-fold-wrap="roadmap" data-fold-limit="5">{releases}
    </ul>{roadmap_fold}
    <p class="small muted" style="margin:1rem 0 0">{esc(self.P.get('hub.roadmap.note', lang))}</p>
  </div>
</section>
{self.faq_section(self.hub_faq(lang), lang)}
"""

    # ---------------- 페이지: 액티브 게임 홈 ---------------- #
    def _release_state(self, game: Game) -> tuple[bool, int]:
        """(출시일이 지났는지, 남은/지난 일수). 한국 날짜(KST 자정) 기준 달력 일수.

        남은 시간을 24시간 단위로 내림하면 출시일까지의 달력 일수보다 하루 적게
        표시되므로(예: 12-18 → 1-15 출시가 D-27), 날짜 차이로 계산합니다.
        """
        try:
            target = datetime.fromisoformat(game.release_iso().replace("Z", "+00:00"))
        except ValueError:
            return False, 0
        kst = timezone(timedelta(hours=9))
        if target.tzinfo is None:
            target_date = target.date()
        else:
            target_date = target.astimezone(kst).date()
        today = datetime.now(kst).date()
        diff = (target_date - today).days
        if diff <= 0:
            return True, -diff
        return False, diff

    def _rail_href(self, lang: str, game: Game, url: str) -> tuple[str, bool]:
        """home.json 의 rail 링크 — '/characters/' 는 같은 게임 페이지, 나머지는 바깥 링크."""
        if url.startswith("/"):
            path = url.strip("/")
            if path in MODULES:
                return self.url(lang, game, path), False
            if path in STATIC_PAGES:
                return self.static_url(lang, path), False
            return self.url(lang, game, "home"), False
        return url, True

    def _kpi_cells(self, home: dict, lang: str) -> str:
        cells = []
        for kpi in home.get("kpis", []):
            raw = kpi.get("value")
            value = tr(raw, lang) if isinstance(raw, dict) else str(raw or "")
            label = tr(kpi.get("label"), lang)
            if not value or not label:
                continue
            cells.append(f'<div><b>{esc(value)}</b><span>{esc(label)}</span></div>')
        return f'<div class="nx-kpis">{"".join(cells)}</div>' if cells else ""

    def _strip_chips(self, game: Game, lang: str, released: bool, days: int) -> str:
        chips = []
        for platform in game.meta.get("platforms", [])[:4]:
            label = platform.get("label", "")
            code = {"PlayStation 5": "PS5", "Xbox Series X|S": "XBOX", "PC": "PC",
                    "Steam": "STEAM", "iOS": "iOS", "Android": "ANDROID",
                    "PC (Steam)": "STEAM"}.get(label, label)
            chips.append(f'<li><b>{esc(code)}</b>{esc(label)}</li>')
        price = game.meta.get("price_badge") or ""
        if price:
            chips.append(f'<li><b>{esc(price)}</b>{esc(self.t("home.meta.price", lang, game))}</li>')
        if game.release_iso():
            if released:
                value, note = f"D+{days}", self.P.get("home.countdown.since", lang)
            else:
                value, note = f"D-{days}", self.t("home.countdown.label", lang, game)
            chips.insert(0, f'<li><b>{esc(value)}</b>{esc(note)}</li>')
        return f'<ul class="nx-strip-art">{"".join(chips)}</ul>' if chips else ""

    def _kv_rows(self, rows: list[tuple[str, str]]) -> str:
        body = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in rows if v)
        return f'<dl class="nx-kv">{body}</dl>' if body else ""

    def _card(self, title: str, body_html: str, *, sub: str = "") -> str:
        head = f"<h2>{title}</h2>"
        if sub:
            head += f'<span class="nx-sp">{sub}</span>'
        return f'<section class="nx-card"><div class="nx-ch">{head}</div><div class="nx-cb">{body_html}</div></section>'

    def _inner_card(self, title: str, body_html: str) -> str:
        return (f'<section class="nx-card"><div class="nx-ch"><h3>{title}</h3></div>'
                f'<div class="nx-cb">{body_html}</div></section>')

    # ---- 패널 렌더러 (각각 카드 묶음을 돌려주고, 바깥에서 nx-panel 로 감쌉니다) ---- #
    def _panel_overview(self, game: Game, lang: str, panel: dict) -> str:
        out = []
        cards = ""
        for card in panel.get("cards", []):
            extra_cls = " nx-tile--accent" if card.get("tag_kind") == "accent" else ""
            tag = ""
            if card.get("tag"):
                tag = (f'<div class="nx-tag-row"><span class="nx-tag nx-tag--{esc(card.get("tag_kind", "mute"))}">'
                       f'{esc(tr(card.get("tag"), lang))}</span></div>')
            cards += (f'<article class="nx-tile{extra_cls}">'
                      f'<h3>{esc(tr(card.get("title"), lang))}</h3>'
                      f'<p>{esc(tr(card.get("text"), lang))}</p>{tag}</article>')
        if cards:
            out.append(f'<div class="nx-grid nx-grid--2">{cards}</div>')

        for section in panel.get("sections", []):
            title = esc(tr(section.get("title"), lang))
            if section.get("kind") == "editions":
                items = ""
                for item in section.get("items", []):
                    rows = "".join(f"<li>{esc(tr(entry, lang))}</li>" for entry in item.get("items", []))
                    items += ('<div class="nx-tile"><div class="nx-tag-row">'
                              f'<span class="nx-tag nx-tag--accent">{esc(item.get("name", ""))}</span>'
                              f'<span class="nx-tag">{esc(item.get("price", ""))}</span></div>'
                              f'<ul class="nx-dotlist">{rows}</ul></div>')
                note = tr(section.get("note"), lang)
                note_html = ""
                if note:
                    link = ""
                    if section.get("source_url"):
                        link = (f' · <a href="{esc(section["source_url"])}" rel="noopener nofollow" '
                                f'target="_blank">{esc(section.get("source_label", "source"))}</a>')
                    note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}{link}</p>'
                out.append(self._inner_card(title,
                                            f'<div class="nx-grid nx-grid--2">{items}</div>{note_html}'))
            elif section.get("kind") == "status":
                rows = ""
                for row in section.get("rows", []):
                    rows += (f'<tr><td>{esc(tr(row.get("item"), lang))}</td>'
                             f'<td>{esc(tr(row.get("value"), lang))}</td>'
                             f'<td class="nx-nowrap"><span class="nx-tag nx-tag--{esc(row.get("kind", "mute"))}">'
                             f'{esc(tr(row.get("status"), lang))}</span></td></tr>')
                head = (f'<thead><tr><th>{esc(self.P.get("home.facts.col", lang))}</th>'
                        f'<th>{esc(self.P.get("label.value", lang))}</th>'
                        f'<th>{esc(self.P.get("label.status", lang))}</th></tr></thead>')
                out.append(self._inner_card(title,
                                            f'<div class="nx-table-wrap"><table class="nx-table">{head}'
                                            f'<tbody>{rows}</tbody></table></div>'))
        return "".join(out)

    def _panel_checklist(self, game: Game, lang: str, panel: dict) -> str:
        storage = panel.get("storage", f"{game.slug}-board-v1")
        groups = ""
        total = 0
        for group in panel.get("groups", []):
            items = ""
            for item in group.get("items", []):
                total += 1
                items += ('<label class="nx-check">'
                          f'<input type="checkbox" data-check-id="{esc(item.get("id", ""))}">'
                          '<span class="nx-check-body">'
                          f'<strong>{esc(tr(item.get("label"), lang))}</strong>'
                          f'<span>{esc(tr(item.get("detail"), lang))}</span></span></label>')
            groups += ('<h3 class="nx-check-head">'
                       f'{esc(tr(group.get("title"), lang))}</h3>'
                       f'<div class="nx-checklist">{items}</div>')
        meter = ('<div class="nx-meter" data-nx-meter="' + esc(storage) + '">'
                 '<div class="nx-meter-bar"><span></span></div>'
                 f'<b>0/{total}</b>'
                 f'<button type="button" class="nx-reset" data-nx-reset="{esc(storage)}">'
                 f'{esc(self.P.get("home.board.reset", lang))}</button></div>')
        note = f'<p class="nx-note" style="margin-top:10px">{esc(self.P.get("home.board.saved", lang))}</p>'
        body = f'<div data-nx-check="{esc(storage)}">{meter}{groups}</div>{note}'
        return self._card(esc(tr(panel.get("title"), lang)), body,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_regions(self, game: Game, lang: str, panel: dict) -> str:
        cards = ""
        for item in panel.get("items", []):
            cards += ('<article class="nx-tile"><div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--accent">{esc(tr(item.get("grid"), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(item.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(item.get("desc"), lang))}</p></article>')
        body = [f'<div class="nx-grid nx-grid--3">{cards}</div>'] if cards else []
        for table in panel.get("tables", []):
            head = "".join(f"<th>{esc(tr(cell, lang))}</th>" for cell in table.get("head", []))
            rows = "".join("<tr>" + "".join(f"<td>{esc(tr(cell, lang))}</td>" for cell in row) + "</tr>"
                           for row in table.get("rows", []))
            note = tr(table.get("note"), lang)
            note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
            body.append(self._inner_card(esc(tr(table.get("title"), lang)),
                                         f'<div class="nx-table-wrap"><table class="nx-table">{head and "<thead><tr>" + head + "</tr></thead>"}'
                                         f'<tbody>{rows}</tbody></table></div>{note_html}'))
        if panel.get("source_url"):
            body.append(f'<p class="nx-note">{esc(self.P.get("label.source", lang))} · '
                        f'<a href="{esc(panel["source_url"])}" rel="noopener nofollow" target="_blank">'
                        f'{esc(panel.get("source_label", "source"))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)), "".join(body),
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_facts(self, game: Game, lang: str, panel: dict) -> str:
        rows = ""
        for fact in game.meta.get("facts", []):
            rows += (f'<tr><td>{esc(tr(fact.get("label"), lang))}</td>'
                     f'<td><a href="{esc(fact.get("source_url"))}" rel="noopener nofollow" target="_blank">'
                     f'{esc(fact.get("source_label", "source"))}</a></td>'
                     f'<td class="nx-nowrap mono">{esc(fact.get("verified_at", ""))}</td></tr>')
        table = ('<div class="nx-table-wrap"><table class="nx-table"><thead><tr>'
                 f'<th>{esc(self.t("home.facts.col", lang, game))}</th>'
                 f'<th>{esc(self.t("label.source", lang, game))}</th>'
                 f'<th>{esc(self.t("label.verified_at", lang, game))}</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>')
        faq_html = ""
        if panel.get("faq"):
            items = "".join(
                f"<details><summary>{esc(tr(item.get('q'), lang))}</summary>"
                f"<p>{esc(tr(item.get('a'), lang))}</p></details>"
                for item in panel["faq"]
            )
            faq_html = f'<div class="nx-faq" style="margin-top:12px">{items}</div>'
        return self._card(esc(tr(panel.get("title"), lang)), table + faq_html,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_guides(self, game: Game, lang: str, panel: dict) -> str:
        guides = self.guides_for(game.slug)
        if not guides:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        cards = "".join(self.guide_card(guide, lang) for guide in guides)
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.static_url(lang, "guides")}">'
                f'{esc(self.P.get("guides.more", lang))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="guide-grid">{cards}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_roster(self, game: Game, lang: str, panel: dict) -> str:
        legend = game.characters.get("status_legend", {})
        kinds = {"official_playable": "ok", "reported": "wait", "npc": "mute"}
        tiles = ""
        for person in game.characters.get("characters", []):
            tiles += (f'<a class="nx-tile" href="{self.url(lang, game, "characters")}#char-{esc(person.get("id", ""))}">'
                      '<div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--{kinds.get(person.get("status"), "mute")}">'
                      f'{esc(tr(legend.get(person.get("status"), {}), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(person.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(person.get("role"), lang))}</p></a>')
        if not tiles:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "characters")}">'
                f'{esc(self.t("nav.characters", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--3">{tiles}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_cities(self, game: Game, lang: str, panel: dict) -> str:
        tiles = ""
        for city in game.locations.get("cities", []):
            districts = "".join(
                f'<span class="nx-tag{" nx-tag--accent" if district.get("status") == "confirmed" else ""}">'
                f'{esc(tr(district.get("name"), lang))}</span>'
                for district in city.get("districts", [])
            )
            tiles += (f'<article class="nx-tile"><h3>{esc(tr(city.get("name"), lang))}</h3>'
                      f'<div class="nx-tag-row">{districts}</div></article>')
        if not tiles:
            empty_title = esc(tr(panel.get("title"), lang))
            return self._card(empty_title, f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        note = self.t("map.placeholder_notice", lang, game) if game.S.has("map.placeholder_notice") else ""
        note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
        more = ""
        if "map" in game.modules:
            more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "map")}">'
                    f'{esc(self.t("nav.map", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--2">{tiles}</div>{note_html}{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _rail(self, game: Game, lang: str, home: dict, released: bool, days: int) -> str:
        meta = game.meta
        cards = []

        if game.release_iso():
            label = self.P.get("home.countdown.since" if released else "home.countdown.label", lang)
            big = f'<div class="nx-big"><b>{"D+" + str(days) if released else "D-" + str(days)}</b>' \
                  f'<span>{esc(label)}</span></div>'
            note = self.t("home.countdown.note", lang, game) if game.S.has("home.countdown.note") else ""
            release_text = game.release_display(lang)
            if note and release_text and release_text in note:
                summary = esc(note)
            else:
                summary = esc(release_text) + ((" · " + esc(note)) if note else "")
            cards.append(self._card(esc(self.P.get("home.rail.status", lang)),
                                    f'{big}<p class="nx-note" style="margin-top:9px">{summary}</p>'
                                    f'{self.state_pair(*self.game_states(game), lang, cls="state-pair--rail")}'))

        rows = [
            (self.t("home.meta.release", lang, game), esc(game.release_display(lang))),
            (self.t("home.meta.price", lang, game),
             esc(self.t_opt("home.meta.price_value", lang, game) or (meta.get("price_badge") or ""))),
            (self.t("home.meta.regions", lang, game), esc(self.t_opt("home.meta.regions_value", lang, game) or "")),
            (self.t("home.meta.developer", lang, game),
             esc(f'{meta.get("developer", "")} / {meta.get("publisher", "")}')),
            (self.P.get("home.meta.platforms", lang),
             esc(" · ".join(p.get("label", "") for p in meta.get("platforms", [])))),
        ]
        cards.append(self._card(esc(self.P.get("home.rail.facts", lang)), self._kv_rows(rows)))

        links = []
        for module, nav_key in (("characters", "nav.characters"), ("calculator", "nav.calculator"), ("map", "nav.map")):
            if module in game.modules:
                links.append((self.t(nav_key, lang, game), self.url(lang, game, module), "→"))
        for guide in self.guides_for(game.slug)[:3]:
            links.append((guide.title(lang), self.guide_url(lang, guide), guide.published_at))
        if links:
            items = "".join(
                f'<li><a href="{href}"><span>{esc(label)}</span><span class="nx-sp">{esc(tag)}</span></a></li>'
                for label, href, tag in links
            )
            cards.append(self._card(esc(self.P.get("home.rail.jump", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        rail_links = (home.get("rail") or {}).get("links", [])
        if rail_links:
            items = ""
            for link in rail_links:
                href, external = self._rail_href(lang, game, link.get("url", ""))
                target = ' rel="noopener nofollow" target="_blank"' if external else ""
                items += (f'<li><a href="{href}"{target}><span>{esc(tr(link.get("label"), lang))}</span>'
                          f'<span class="nx-sp">↗</span></a></li>')
            cards.append(self._card(esc(self.P.get("home.rail.official", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        note = tr((home.get("rail") or {}).get("note"), lang)
        if note:
            cards.append(f'<section class="nx-card"><div class="nx-cb"><p class="nx-note">{esc(note)}</p></div></section>')

        label = esc(self.P.get("home.rail.label", lang))
        return f'<aside class="nx-rail" aria-label="{label}">{"".join(cards)}</aside>'

    def game_home_body(self, game: Game, lang: str) -> str:
        meta = game.meta
        home = game.home or {}
        name = game.title(lang)
        release_display = game.release_display(lang)
        released, days = self._release_state(game)

        kicker = self.t_opt("home.kicker", lang, game) or (
            f"{release_display} · " + " · ".join(p["label"] for p in meta.get("platforms", []))).strip(" ·")
        title_name = self.t_opt("home.title_name", lang, game) or name
        title_line = self.t_opt("home.title", lang, game) or tr(meta.get("tagline"), lang)
        hero_sub = self.t_opt("home.sub", lang, game) or tr(meta.get("card", {}).get("summary"), lang)

        crumb = (f'<nav class="nx-crumb" aria-label="Breadcrumb">'
                 f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>'
                 f'<span aria-hidden="true">/</span><span aria-current="page">{esc(name)}</span></nav>')

        strip = f"""
<section class="nx-strip">
  <div class="nx-shell nx-strip-inner">
    <div>
      {crumb}
      <p class="nx-eyebrow">{esc(kicker)}</p>
      <h1><em>{esc(title_name)}</em> {esc(title_line)}</h1>
      <p class="nx-lede">{esc(hero_sub)}</p>
      {self._kpi_cells(home, lang)}
    </div>
    <div class="nx-strip-side">
      {self._strip_chips(game, lang, released, days)}
      {self.state_pair(*self.game_states(game), lang, cls="state-pair--strip")}
    </div>
  </div>
</section>
"""

        renderers = {
            "overview": self._panel_overview,
            "checklist": self._panel_checklist,
            "regions": self._panel_regions,
            "facts": self._panel_facts,
            "guides": self._panel_guides,
            "roster": self._panel_roster,
            "cities": self._panel_cities,
        }
        panels = [panel for panel in home.get("panels", []) if panel.get("type") in renderers]
        if not panels:
            panels = [
                {"id": "facts", "label": {"ko": "출시 정보", "en": "Facts", "zh-Hant": "上市資訊"},
                 "type": "facts", "title": {"ko": "확인된 사실", "en": "Verified facts", "zh-Hant": "確認事實"}, "sub": ""},
                {"id": "guides", "label": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"},
                 "type": "guides", "title": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"}, "sub": ""},
            ]

        tabs = "".join(
            f'<button type="button" role="tab" data-nx-tab="{esc(panel.get("id", ""))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(tr(panel.get("label"), lang))}</button>'
            for index, panel in enumerate(panels)
        )
        bodies = []
        for index, panel in enumerate(panels):
            hidden = " hidden" if index else ""
            bodies.append(f'<div class="nx-panel" data-nx-panel="{esc(panel.get("id", ""))}"{hidden}>'
                          + renderers[panel["type"]](game, lang, panel) + "</div>")

        layout = f"""
<div class="nx-shell nx-layout">
  <div class="nx-main">
    <div class="nx-seg" data-nx-tabs role="tablist" aria-label="{esc(name)}">{tabs}</div>
    {''.join(bodies)}
  </div>
  {self._rail(game, lang, home, released, days)}
</div>
"""
        # 064-C: 게임 홈 끝 관련 내부링크(FAQ 는 패널 화면+JSON-LD).
        return strip + layout + self.game_related_section(game, lang, "home")

    def news_item(self, item: dict, lang: str, game: Game) -> str:
        date = (item.get("published_at") or "")[:10]
        title = tr(item.get("display_title") or item.get("title"), lang) or item.get("title", "")
        summary = tr(item.get("summary"), lang)
        kind = item.get("type") if item.get("type") in ("news", "notice", "patch") else "news"
        type_label = self.t(f"home.news.type.{kind}", lang, game)
        if item.get("source") == "editorial":
            source_label = self.t("home.news.editorial", lang, game)
        else:
            source_label = item.get("source_label") or item.get("source", "")
        original_lang = item.get("lang", "")
        lang_note = ""
        if original_lang and original_lang != "en" and original_lang != lang[:2]:
            lang_note = f'<span class="small muted">{esc(self.t("home.news.original_lang", lang, game).replace("{lang}", original_lang))}</span>'
        return f"""
      <article class="card news-item">
        <div class="news-date">{esc(date)}</div>
        <div>
          <h3 class="news-title"><a href="{esc(item.get('url'))}" rel="noopener nofollow" target="_blank">{esc(title)}</a></h3>
          <p class="news-summary">{esc(summary)}</p>
          <div class="news-meta">
            <span class="badge">{esc(type_label)}</span>
            <span class="small muted">{esc(source_label)}</span>
            {lang_note}
          </div>
        </div>
      </article>"""

    # ---------------- 페이지: 출시 전 게임 ---------------- #
    def upcoming_body(self, game: Game, lang: str) -> str:
        meta = game.meta
        name = game.title(lang)
        window = meta.get("release_window") or {}
        release = tpl(self.t("upcoming.release_tbd", lang, game), year=window.get("year_start", "")) if window else meta.get("release_note", "")
        platform_badges = "".join(
            f'<span class="badge">{esc(p["label"])}</span>' for p in meta.get("platforms", [])
        )
        official = (meta.get("official_links") or [{}])[0].get("url", "")

        what = "".join(
            f"""
        <li class="know-item">
          <span class="badge {'official' if item.get('status') == 'confirmed' else 'reported'}">
            {esc(self.t('badge.confirmed' if item.get('status') == 'confirmed' else 'badge.reported', lang, game))}
          </span>
          <div>
            <p class="know-label">{esc(tr(item.get('label'), lang))}</p>
            {f'<a class="src-link" href="{esc(item.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(item.get("source_label", "source"))}</a>' if item.get('source_url') else ''}
          </div>
        </li>"""
            for item in meta.get("what_we_know", [])
        )

        facts_rows = "".join(
            f"""
          <tr>
            <td>{esc(tr(fact.get("label"), lang))}</td>
            <td><a class="src-link" href="{esc(fact.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(fact.get("source_label", "source"))}</a></td>
            <td class="nowrap mono">{esc(fact.get("verified_at", ""))}</td>
          </tr>"""
            for fact in meta.get("facts", [])
        )

        timeline = "".join(
            f"""
        <li class="timeline-item">
          <span class="timeline-date mono">{esc(entry.get('date', ''))}</span>
          <span class="timeline-label">{esc(tr(entry.get('label'), lang))}</span>
          {f'<a class="src-link" href="{esc(entry.get("source_url"))}" rel="noopener nofollow" target="_blank">{esc(self.t("label.source", lang, game))}</a>' if entry.get('source_url') else ''}
        </li>"""
            for entry in meta.get("timeline", [])
        )

        planned = "".join(
            f"""
      <article class="card tool-card is-planned">
        <div class="tool-tag">{esc(self.t("game.tools.planned", lang, game))} · {esc(self.t(NAV_KEY[module], lang, game))}</div>
        <h3>{esc(self.t(f"{TOOL_KEY[module]}.title", lang, game))}</h3>
        <p>{esc(self.t(f"{TOOL_KEY[module]}.desc", lang, game))}</p>
      </article>"""
            for module in MODULES
        )

        questions = "".join(
            f'<li><span class="badge">{esc(self.t("status.unconfirmed", lang, game))}</span>{esc(tr(q.get("label"), lang))}</li>'
            for q in meta.get("open_questions", [])
        )

        official_links = "".join(
            f'<li><a class="src-link" href="{esc(link["url"])}" rel="noopener nofollow" target="_blank">'
            f'{esc(link["label"])}</a><span class="small muted">{esc(link.get("verified_at", ""))}</span></li>'
            for link in meta.get("official_links", [])
        )

        return f"""
<section class="hero hero--upcoming">
  <div class="wrap hero-grid">
    <div>
      {self.breadcrumb(lang, game, "home")}
      <p class="eyebrow">{esc(self.t("upcoming.badge", lang, game))}</p>
      <h1><span class="h1-name">{esc(name)}</span><span class="h1-line">{esc(tr(meta.get('tagline'), lang))}</span></h1>
      <p class="hero-sub">{esc(tr(meta.get('status_label'), lang))} · {esc(meta.get('developer', ''))}</p>
      <div class="meta-row">{platform_badges}</div>
      {self.state_pair(*self.game_states(game), lang, cls="state-pair--hero")}
      <div class="notice" style="margin-top:1.4rem">
        <div><strong>{esc(self.t("upcoming.notice.title", lang, game))}</strong> — {esc(self.t("upcoming.notice.body", lang, game))}</div>
      </div>
      <div class="hero-cta">
        {f'<a class="btn btn--primary" href="{esc(official)}" rel="noopener nofollow" target="_blank">{esc(self.t("upcoming.cta", lang, game))} ↗</a>' if official else ''}
        <a class="btn" href="{self.url(lang, None, "hub")}">{esc(self.t("upcoming.back", lang, game))}</a>
      </div>
    </div>
    <div>
      <div class="card card-pad">
        <p class="countdown-label">{esc(self.t("game.release", lang, game))}</p>
        <p class="upcoming-release">{esc(release)}</p>
        <p class="small muted" style="margin:.4rem 0 1rem">{esc(tr(meta.get('release_note'), lang))}</p>
        <ul class="meta-list">
          <li><span class="k">{esc(self.t('game.developer', lang, game))}</span><span class="v">{esc(meta.get('developer', '—'))}</span></li>
          <li><span class="k">{esc(self.t('game.publisher', lang, game))}</span><span class="v">{esc(meta.get('publisher', '—'))}</span></li>
          <li><span class="k">{esc(self.t('game.genre', lang, game))}</span><span class="v">{esc(game.genres(lang) or '—')}</span></li>
          <li><span class="k">{esc(self.t('game.platforms', lang, game))}</span><span class="v">{esc(', '.join(p['label'] for p in meta.get('platforms', [])) or '—')}</span></li>
        </ul>
      </div>
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.what.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.what.sub", lang, game))}</p>
    </div>
    <ul class="know-list">{what}
    </ul>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.timeline.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.timeline.sub", lang, game))}</p>
    </div>
    <ol class="timeline">{timeline}
    </ol>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.facts.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.facts.sub", lang, game))}</p>
    </div>
    <div class="table-wrap">
      <table class="data">
        <thead>
          <tr>
            <th>{esc(self.t("home.facts.col", lang, game))}</th>
            <th>{esc(self.t("label.source", lang, game))}</th>
            <th>{esc(self.t("label.verified_at", lang, game))}</th>
          </tr>
        </thead>
        <tbody>{facts_rows}
        </tbody>
      </table>
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.modules.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.modules.sub", lang, game))}</p>
    </div>
    <div class="grid grid-3">{planned}
    </div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.t("upcoming.questions.title", lang, game))}</h2>
      <p>{esc(self.t("upcoming.questions.sub", lang, game))}</p>
    </div>
    <ul class="question-list">{questions}
    </ul>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="card card-pad">
      <h2 style="font-size:1.05rem">{esc(self.t("game.official_links", lang, game))}</h2>
      <ul class="official-links">
        {official_links}
      </ul>
    </div>
  </div>
</section>
{self.faq_section(self.game_faq(game, lang), lang)}
{self.game_related_section(game, lang, "home")}
"""

    # ---------------- 페이지: 캐릭터 ---------------- #
    def characters_body(self, game: Game, lang: str) -> str:
        chars = game.characters
        legend = chars.get("status_legend", {})
        people = chars.get("characters", [])
        filters = [("all", self.t("characters.filter.all", lang, game), len(people))]
        for status_key in ("official_playable", "reported", "npc"):
            count = sum(1 for c in people if c.get("status") == status_key)
            filters.append((status_key, self.t(f"characters.filter.{self._filter_key(status_key)}", lang, game), count))
        chips = "".join(
            f'<button class="chip" type="button" data-status-filter="{key}" aria-pressed="{"true" if key == "all" else "false"}">'
            f"{esc(label)} {count}</button>"
            for key, label, count in filters
        )
        cards = "".join(self.character_card(person, lang, game) for person in people)
        total_note = f'{len(people)}'
        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "characters")}
    <div class="section-head">
      <h1>{esc(self.t("characters.title", lang, game))} <span class="h1-count">{total_note}</span></h1>
      <p>{esc(self.t("characters.sub", lang, game))}</p>
    </div>
    <div class="notice notice--info" style="margin-bottom:1.25rem">
      <div><strong>{esc(self.t("characters.note_title", lang, game))}</strong> — {esc(self.t("characters.note", lang, game))}</div>
    </div>
    <div class="filters">
      {chips}
      <input class="search-input" type="search" data-char-search placeholder="{esc(self.t("characters.search", lang, game))}" aria-label="{esc(self.t("characters.search", lang, game))}">
      <span class="filter-count" data-char-count data-template="{esc(self.t("characters.count", lang, game))}"></span>
    </div>
    <div class="char-grid">{cards}
    </div>
    <p class="char-empty" data-char-empty hidden>{esc(self.t("characters.empty", lang, game))}</p>
    <p class="small muted" style="margin-top:1.25rem">{esc(self.t("characters.stats_note", lang, game))}</p>
  </div>
</section>
{self.game_related_section(game, lang, "characters")}
"""

    @staticmethod
    def _filter_key(status: str) -> str:
        return {"official_playable": "official", "reported": "reported", "npc": "npc"}.get(status, status)

    def character_card(self, person: dict, lang: str, game: Game) -> str:
        status = person.get("status", "reported")
        badge_class = {"official_playable": "official", "reported": "reported", "npc": "npc"}.get(status, "")
        badge_label = self.t(f"characters.filter.{self._filter_key(status)}", lang, game)
        name = tr(person.get("name"), lang)
        name_en = tr(person.get("name"), "en")
        sub = "" if (lang == "en" or name == name_en) else f"<small>{esc(name_en)}</small>"
        weapon = tr(person.get("weapon"), lang) or self.t("characters.weapon_unknown", lang, game)
        playable = person.get("playable")
        play_badge = ""
        if playable is True:
            play_badge = f'<span class="badge official">{esc(self.t("characters.playable_yes", lang, game))}</span>'
        elif playable is None:
            play_badge = f'<span class="badge reported">{esc(self.t("characters.playable_unknown", lang, game))}</span>'
        note = tr(person.get("name_note"), lang)
        search_blob = " ".join(
            filter(None, [tr(person.get("name"), "en"), name, tr(person.get("role"), lang),
                          person.get("affiliation", ""), weapon, tr(person.get("weapon"), "en")])
        ).lower()
        return f"""
      <article class="card char-card" id="char-{esc(person['id'])}" data-char-card data-status="{esc(status)}" data-search="{esc(search_blob)}">
        <div class="char-top">
          <h3 class="char-name">{esc(name)}{sub}</h3>
          <span class="badge {badge_class}">{esc(badge_label)}</span>
        </div>
        <p class="char-role">{esc(tr(person.get("role"), lang))}</p>
        <div class="char-row"><span class="k">{esc(self.t("characters.col.affiliation", lang, game))}</span><span>{esc(person.get("affiliation", "—"))}</span></div>
        <div class="char-row"><span class="k">{esc(self.t("characters.col.weapon", lang, game))}</span><span>{esc(weapon)}</span></div>
        {f'<p class="char-note">{esc(note)}</p>' if note else ""}
        <div class="char-foot">
          {play_badge}
          <span>{esc(person.get("verified_at", ""))}</span>
          <a class="src-link" href="{esc(person.get("source_url") or (game.meta.get("official_links") or [{}])[0].get("url", "#"))}" rel="noopener nofollow" target="_blank">{esc(self.t("common.view_source", lang, game))}</a>
        </div>
      </article>"""

    # ---------------- 페이지: 계산기 ---------------- #
    def calculator_body(self, game: Game, lang: str) -> str:
        w = game.weapons
        weapons = w.get("weapons", [])
        targets = w.get("targets", [])
        k_default = w.get("formula", {}).get("defense_constant_default", 1000)
        first_w = weapons[0] if weapons else {"id": "", "base_damage": 0, "rpm": 0, "crit_rate": 0, "crit_multiplier": 1, "pellet_count": 1}
        first_t = targets[0] if targets else {"hp": 1, "defense": 0, "resistance": 0}

        preset_options = "".join(
            f'<option value="{esc(x["id"])}">{esc(tr(x.get("name"), lang))}</option>' for x in weapons
        )
        target_options = "".join(
            f'<option value="{esc(t["id"])}">{esc(tr(t.get("name"), lang))}</option>' for t in targets
        )

        def field(label_key, input_id, value, step="1", minimum="0", extra=""):
            return (
                '<div class="field">'
                f'<label for="{input_id}">{esc(self.t(label_key, lang, game))}</label>'
                f'<input id="{input_id}" type="number" inputmode="decimal" value="{value}" step="{step}" min="{minimum}"{extra}>'
                "</div>"
            )

        unit = self.t("calc.sec", lang, game)
        shared = {
            "defense": first_t.get("defense", 0),
            "k": k_default,
            "resistance": first_t.get("resistance", 0),
            "hp": first_t.get("hp", 1),
        }

        def stats_for(weapon: dict) -> dict:
            return compute_stats(
                base=weapon.get("base_damage", 0), pellets=weapon.get("pellet_count", 1),
                rpm=weapon.get("rpm", 0), crit_rate=weapon.get("crit_rate", 0),
                crit_mult=weapon.get("crit_multiplier", 1), **shared,
            )

        active = stats_for(first_w)
        output_values = {
            "out-effective": fmt_num(active["eff_dps"]),
            "out-ttk": fmt_num(active["ttk"]) + (f" {unit}" if active["ttk"] is not None else ""),
            "out-expected": fmt_num(active["expected_dps"]),
            "out-noncrit": fmt_num(active["non_crit_dps"]),
            "out-shots": fmt_num(active["shots"], 0),
            "out-mitigation": f'{active["mitigation"] * 100:.1f}%',
        }
        outputs = [
            ("out-effective", "calc.out.dps_effective", True),
            ("out-ttk", "calc.out.ttk", True),
            ("out-expected", "calc.out.dps_expected", False),
            ("out-noncrit", "calc.out.dps_raw", False),
            ("out-shots", "calc.out.stk", False),
            ("out-mitigation", "calc.out.mitigation", False),
        ]
        output_html = "".join(
            f'<div class="output{" primary" if primary else ""}"><div class="k">{esc(self.t(key_out, lang, game))}</div>'
            f'<div class="v"><span id="{oid}">{esc(output_values[oid])}</span></div></div>'
            for oid, key_out, primary in outputs
        )

        preset_stats = [(weapon, stats_for(weapon)) for weapon in weapons]
        max_ttk = max([s["ttk"] for _, s in preset_stats if s["ttk"] is not None] or [0])
        preset_rows, chart_rows = [], []
        for weapon, stat in preset_stats:
            is_active = weapon.get("id") == first_w.get("id")
            preset_rows.append(
                f"\n          <tr{' class=\"is-active\"' if is_active else ''}>"
                f"<td>{esc(tr(weapon.get('name'), lang))}</td>"
                f'<td class="num">{fmt_int(weapon.get("base_damage", 0) * weapon.get("pellet_count", 1))}</td>'
                f'<td class="num">{fmt_int(weapon.get("rpm", 0))}</td>'
                f'<td class="num">{round(weapon.get("crit_rate", 0) * 100)}% / {weapon.get("crit_multiplier", 1):.1f}x</td>'
                f'<td class="num">{fmt_num(stat["eff_dps"])}</td>'
                f'<td class="num">{fmt_num(stat["ttk"]) + (" " + unit if stat["ttk"] is not None else "")}</td>'
                "</tr>"
            )
            width = max(2.0, (stat["ttk"] / max_ttk) * 100) if (stat["ttk"] is not None and max_ttk) else 0
            chart_rows.append(
                f"\n          <div class=\"chart-row{' is-active' if is_active else ''}\">"
                f'<span class="chart-label">{esc(tr(weapon.get("name"), lang))}</span>'
                f'<span class="chart-track"><span class="chart-bar" style="width:{width:.1f}%"></span></span>'
                f'<span class="chart-value">{esc(fmt_num(stat["ttk"]) + (" " + unit if stat["ttk"] is not None else ""))}</span>'
                "</div>"
            )

        sample_label = (tr(w.get("sample_label"), lang) if isinstance(w.get("sample_label"), dict)
                        else self.t("badge.sample_long", lang, game))
        sample_notice = self.t_opt("calc.sample_notice", lang, game) or ""

        calc_payload = {
            "defenseConstant": k_default,
            "unit": unit,
            "activeId": first_w.get("id", ""),
            "weapons": [
                {
                    "id": x["id"],
                    "name": tr(x.get("name"), lang),
                    "base": x.get("base_damage", 0),
                    "pellets": x.get("pellet_count", 1),
                    "rpm": x.get("rpm", 0),
                    "critRate": x.get("crit_rate", 0),
                    "critMult": x.get("crit_multiplier", 1),
                }
                for x in weapons
            ],
            "targets": [
                {"id": t["id"], "name": tr(t.get("name"), lang), "hp": t.get("hp", 1),
                 "defense": t.get("defense", 0), "resistance": t.get("resistance", 0)}
                for t in targets
            ],
        }

        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "calculator")}
    <div class="section-head">
      <h1>{esc(self.t("calc.title", lang, game))} <span class="h1-count">{esc(game.title(lang))}</span></h1>
      <p>{esc(self.t("calc.sub", lang, game))}</p>
    </div>
    <div class="notice" style="margin-bottom:1.25rem">
      <div><strong>{esc(sample_label)}</strong><br>{esc(sample_notice)}</div>
    </div>

    <div class="calc-layout">
      <form class="card card-pad" id="calc-form" onsubmit="return false">
        <div class="field">
          <label for="in-preset">{esc(self.t("calc.in.preset", lang, game))}</label>
          <select id="in-preset">{preset_options}</select>
        </div>
        <div class="field-pair">
          {field("calc.in.base_damage", "in-base", first_w.get("base_damage", 0), step="0.1")}
          {field("calc.in.pellets", "in-pellets", first_w.get("pellet_count", 1))}
        </div>
        <div class="field-pair">
          {field("calc.in.rpm", "in-rpm", first_w.get("rpm", 0), step="1")}
          {field("calc.in.crit_rate", "in-crit-rate", round(first_w.get("crit_rate", 0) * 100, 1), step="0.1", minimum="0")}
        </div>
        <div class="field-pair">
          {field("calc.in.crit_mult", "in-crit-mult", first_w.get("crit_multiplier", 1), step="0.05", minimum="1")}
          {field("calc.in.defense_k", "in-k", k_default, step="10", minimum="1")}
        </div>
        <hr style="border:0;border-top:1px solid var(--border);margin:1rem 0">
        <div class="field">
          <label for="in-target">{esc(self.t("calc.in.target", lang, game))}</label>
          <select id="in-target">{target_options}</select>
        </div>
        <div class="field-pair">
          {field("calc.in.defense", "in-defense", first_t.get("defense", 0), step="10")}
          {field("calc.in.resistance", "in-resistance", round(first_t.get("resistance", 0) * 100, 1), step="0.5")}
        </div>
        {field("calc.in.target_hp", "in-hp", first_t.get("hp", 1), step="100", minimum="1")}
        <div class="meta-row" style="margin-top:.4rem">
          <button class="btn" type="button" id="btn-reset">{esc(self.t("calc.reset", lang, game))}</button>
        </div>
      </form>

      <div>
        <div class="output-grid">{output_html}</div>
        <p class="small muted" style="margin:.7rem 0 0">{esc(self.t("calc.hint", lang, game))}</p>

        <div class="card card-pad" style="margin-top:1.25rem">
          <h2 style="font-size:1.05rem">{esc(self.t("calc.chart.title", lang, game))}</h2>
          <p class="small muted" style="margin-top:-.3rem">{esc(self.t("calc.chart.note", lang, game))}</p>
          <div class="chart" id="chart">{''.join(chart_rows)}
          </div>
        </div>
      </div>
    </div>

    <div class="section-head" style="margin-top:2.5rem">
      <h2>{esc(self.t("calc.compare.title", lang, game))}</h2>
      <p>{esc(self.t("calc.compare.sub", lang, game))}</p>
    </div>
    <div class="table-wrap">
      <table class="data">
        <thead>
          <tr>
            <th>{esc(self.t("calc.compare.col.weapon", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.base", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.rpm", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.crit", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.dps", lang, game))}</th>
            <th class="num">{esc(self.t("calc.compare.col.ttk", lang, game))}</th>
          </tr>
        </thead>
        <tbody id="compare-body">{''.join(preset_rows)}
        </tbody>
      </table>
    </div>

    <div class="card card-pad" style="margin-top:1.5rem">
      <h2 style="font-size:1.05rem">{esc(self.t("calc.formula.title", lang, game))}</h2>
      <div class="formula">{self.t("calc.formula.html", lang, game) if game.S.has("calc.formula.html") else self.P.raw_value("calc.formula.html", lang)}</div>
    </div>
  </div>
</section>
<script>window.__CALC__ = {json.dumps(calc_payload, ensure_ascii=False)};</script>
{self.game_related_section(game, lang, "calculator")}
"""

    # ---------------- 페이지: 지도 ---------------- #
    def map_body(self, game: Game, lang: str) -> str:
        loc = game.locations
        districts = []
        for city in loc.get("cities", []):
            for district in city.get("districts", []):
                districts.append((district["id"], f'{tr(city.get("name"), lang)} · {tr(district.get("name"), lang)}'))
        district_options = f'<option value="all">{esc(self.t("map.district.all", lang, game))}</option>' + "".join(
            f'<option value="{esc(did)}">{esc(label)}</option>' for did, label in districts
        )
        district_map = {did: label for did, label in districts}

        layers = loc.get("layers", [])
        layer_buttons = (
            f'<button class="chip" type="button" data-layer-filter="all" aria-pressed="true">'
            f'{esc(self.t("map.layer.all", lang, game))}</button>'
        ) + "".join(
            f'<button class="chip" type="button" data-layer-filter="{esc(layer["id"])}" aria-pressed="false">'
            f'{esc(tr(layer.get("label"), lang))}</button>'
            for layer in layers
        )
        layer_map = {layer["id"]: tr(layer.get("label"), lang) for layer in layers}

        types = loc.get("marker_types", [])
        legend = "".join(
            f'<li><span class="legend-dot" style="background:{esc(t.get("color", "#888"))}"></span>{esc(tr(t.get("label"), lang))}</li>'
            for t in types
        )
        type_map = {t["id"]: t for t in types}

        markers = loc.get("markers", [])
        pins = "".join(
            f'<button class="map-pin" type="button" data-marker-id="{esc(m["id"])}" '
            f'data-district="{esc(m["district"])}" data-layer="{esc(m["layer"])}" '
            f'style="left:{m["x"]}%;top:{m["y"]}%;background:{esc(type_map.get(m["type"], {}).get("color", "#888"))}" '
            f'aria-label="{esc(tr(m.get("name"), lang))}" title="{esc(tr(m.get("name"), lang))}"></button>'
            for m in markers
        )

        marker_items = "".join(
            f"""
        <li class="marker-item" data-marker-item="{esc(m["id"])}" data-district="{esc(m["district"])}" data-layer="{esc(m["layer"])}">
          <span class="dot" style="background:{esc(type_map.get(m["type"], {}).get("color", "#888"))}"></span>
          <span class="name">{esc(tr(m.get("name"), lang))}</span>
          <span class="where">{esc(district_map.get(m["district"], ""))} · {esc(layer_map.get(m["layer"], ""))}</span>
          <input type="checkbox" aria-label="{esc(self.t("map.progress.label", lang, game))}">
        </li>"""
            for m in markers
        )

        blob_layout = {
            "downtown": (6, 10, 28, 34), "residential": (38, 8, 26, 30),
            "financial": (10, 52, 32, 34), "nightlife": (46, 44, 20, 42),
            "longqi-village": (70, 12, 26, 32), "temple-district": (72, 52, 24, 32),
        }
        blobs = ""
        for city in loc.get("cities", []):
            for district in city.get("districts", []):
                box = blob_layout.get(district["id"])
                if not box:
                    continue
                x, y, width, height = box
                blobs += (
                    f'<div class="map-blob" style="left:{x}%;top:{y}%;width:{width}%;height:{height}%">'
                    f'<span>{esc(tr(district.get("name"), lang))}</span></div>'
                )

        sample_label = (tr(loc.get("sample_label"), lang) if isinstance(loc.get("sample_label"), dict)
                        else self.t("badge.sample_long", lang, game))
        placeholder_note = self.t_opt("map.placeholder_notice", lang, game) or self.t("map.sub", lang, game)
        roadmap_html = self.t("map.roadmap.html", lang, game) if game.S.has("map.roadmap.html") else self.P.raw_value("map.roadmap.html", lang)

        return f"""
<section class="section">
  <div class="wrap">
    {self.breadcrumb(lang, game, "map")}
    <div class="section-head">
      <h1>{esc(self.t("map.title", lang, game))}</h1>
      <p>{esc(self.t("map.sub", lang, game))}</p>
    </div>
    <div class="notice" style="margin-bottom:1.25rem">
      <div><strong>{esc(sample_label)}</strong> — {esc(placeholder_note)}</div>
    </div>

    <div class="map-layout">
      <div class="card" style="padding:.6rem">
        <div class="map-stage" role="group" aria-label="{esc(self.t("map.title", lang, game))}">
          {blobs}
          {pins}
        </div>
        <p class="small muted" style="margin:.7rem .4rem .2rem">{esc(self.t("map.markers.placeholder", lang, game))} · {esc(sample_label)}</p>
      </div>

      <aside>
        <div class="card card-pad">
          <div class="field">
            <label for="in-district">{esc(self.t("map.district.title", lang, game))}</label>
            <select id="in-district" data-filter-district>{district_options}</select>
          </div>
          <div class="field" style="margin-bottom:.4rem">
            <span class="k small muted">{esc(self.t("map.layer.title", lang, game))}</span>
            <div class="layer-tabs" style="margin-top:.35rem">{layer_buttons}</div>
          </div>
        </div>

        <div class="card card-pad" style="margin-top:1rem">
          <h2 style="font-size:.95rem">{esc(self.t("map.legend.title", lang, game))}</h2>
          <ul class="map-legend">{legend}</ul>
        </div>

        <div class="card card-pad" style="margin-top:1rem">
          <h2 style="font-size:.95rem">{esc(self.t("map.markers.title", lang, game))}</h2>
          <div class="progress-bar"><span data-progress-bar style="width:0%"></span></div>
          <p class="small muted" data-progress-text data-template="{esc(self.t("map.progress.count", lang, game))}">{esc(self.t("map.progress.count", lang, game).replace("{done}", "0").replace("{total}", str(len(markers))))}</p>
          <ul class="marker-list" style="list-style:none;padding:0;margin:.4rem 0 0">{marker_items}
          </ul>
          <p class="small muted" data-map-empty hidden style="margin:.6rem 0 0">{esc(self.t("map.markers.empty", lang, game))}</p>
          <p class="small" style="color:var(--muted-2);margin:.5rem 0 .6rem">{esc(self.t("map.progress.saved", lang, game))}</p>
          <button class="btn" type="button" data-progress-reset>{esc(self.t("map.progress.reset", lang, game))}</button>
        </div>
      </aside>
    </div>

    <div class="card card-pad" style="margin-top:1.5rem">
      <h2 style="font-size:1.05rem">{esc(self.t("map.roadmap.title", lang, game))}</h2>
      <div class="formula">{roadmap_html}</div>
    </div>
  </div>
</section>
<script>window.__MAP__ = {json.dumps({"storageKey": f"gmeta:{game.slug}:visited:v1"}, ensure_ascii=False)};</script>
{self.game_related_section(game, lang, "map")}
"""

    # ---------------- 가이드·정책 페이지 ---------------- #
    def guides_for(self, game_slug: str | None) -> list[Guide]:
        if game_slug is None:
            return list(self.guides)
        return [guide for guide in self.guides if guide.game == game_slug]

    def guide_tag_label(self, tag: str, lang: str) -> str:
        key = f"guide.tag.{tag}"
        if self.P.has(key):
            return self.P.get(key, lang)
        return tag.replace("-", " ")

    def guide_card(self, guide: Guide, lang: str) -> str:
        game_name = ""
        if guide.game and guide.game in self.by_slug:
            game_name = self.by_slug[guide.game].title(lang)
        else:
            # 독립 허브(site/extra/)에서 다루는 게임의 글은 그 게임 이름을 붙입니다.
            for app_slug, app_meta in EXTRA_APPS.items():
                if guide.slug.startswith(app_slug + "-"):
                    game_name = self.P.get(app_meta.get("label_key", f"nav.{app_slug}"), lang)
                    break
        badge = (f'<span class="guide-game">{esc(game_name)}</span>' if game_name
                 else f'<span class="guide-game is-platform">{esc(self.site_name)}</span>')
        return f"""
      <a class="card guide-card" href="{self.guide_url(lang, guide)}">
        <div class="guide-card-top">
          {badge}
          <span class="guide-min">{esc(tpl(self.P.get('guides.min', lang), n=guide.minutes(lang)))}</span>
        </div>
        <h3 class="guide-card-title">{esc(guide.title(lang))}</h3>
        <p class="guide-card-summary">{esc(self.meta_description(guide.summary(lang), 110))}</p>
        <div class="guide-card-foot">
          <span class="mono">{esc(guide.published_at)}</span>
          <span class="go">{esc(self.P.get('guides.read', lang))} →</span>
        </div>
      </a>"""

    def guides_section(self, lang: str, guides: list[Guide], *, section_id: str,
                       title_key: str, sub_key: str, more_href: str | None = None,
                       fold_limit: int = 0) -> str:
        if not guides:
            return ""
        cards = "".join(self.guide_card(guide, lang) for guide in guides)
        extra = max(0, len(guides) - fold_limit) if fold_limit > 0 else 0
        fold_attrs = f' data-fold-wrap="guides" data-fold-limit="{fold_limit}" data-fold-mobile-only="true"' if extra > 0 else ""
        fold_btn = (
            f'\n      <button class="btn btn--sm section-fold-btn section-fold-btn--mobile" type="button" data-fold-toggle="guides" aria-expanded="false" '
            f'data-more="{esc(tpl(self.P.get("hub.fold.more_guides", lang), n=extra))}" '
            f'data-less="{esc(self.P.get("hub.fold.less", lang))}" hidden>'
            f'{esc(tpl(self.P.get("hub.fold.more_guides", lang), n=extra))} <span aria-hidden="true">▾</span></button>'
            if extra > 0 else ""
        )
        more_link = (f'<a class="btn" href="{more_href}">'
                     f'{esc(self.P.get("guides.more", lang))}</a>') if more_href else ""
        more = (f'\n      <div class="section-more">{fold_btn}{more_link}</div>') if (more_link or fold_btn) else ""
        return f"""
<section class="section" id="{esc(section_id)}">
  <div class="wrap">
    <div class="section-head">
      <h2>{esc(self.P.get(title_key, lang))}</h2>
      <p>{esc(self.P.get(sub_key, lang))}</p>
    </div>
    <div class="guide-grid"{fold_attrs}>{cards}
    </div>{more}
  </div>
</section>"""

    def guide_game_slug(self, guide: Guide) -> str | None:
        """가이드가 속한 게임 — registry 게임이거나 slug 접두사의 독립 허브(062-B).

        실버 팰리스 가이드는 game 이 비어 있어(독립 허브) 예전에는 관련 글이
        전체 가이드에서 뽑혔고, 목록의 게임별 묶음에도 안 잡혔습니다.
        """
        if guide.game:
            return guide.game
        for app_slug in EXTRA_APPS:
            if guide.slug.startswith(app_slug + "-"):
                return app_slug
        return None

    def related_guides(self, guide: Guide, limit: int = 3) -> list[Guide]:
        """같은 게임 가이드만 관련 글로 — 게임 없는 글은 최신 글에서(062-B).

        063-A: 공통 태그가 많은 글을 먼저 보여 줍니다.
        065-G: 태그만 보면 인기 글 몇 편에 링크가 몰리고(최대 10개) 받는
        링크가 0개인 글이 생겨, 이미 배정된 링크 수만큼 감점해 내부링크를
        고르게 나눕니다(결정적 탐욕 배정, 언어와 무관하게 같은 결과).
        같은 게임 글이 모자란 단일 글 그룹(GTA 6 등)은 게임 없는 일반
        가이드로 채워 관련 글 블록이 비지 않게 합니다.
        """
        cache = getattr(self, "_related_guides_cache", None)
        if cache is None:
            cache = {}
            indegree: dict[str, int] = {}
            order = {g.slug: i for i, g in enumerate(self.guides)}
            for src in self.guides:
                group = self.guide_game_slug(src)
                pool = [g for g in self.guides if g.slug != src.slug
                        and (group is None or self.guide_game_slug(g) == group)]
                if len(pool) < 3:
                    # 채움 후보는 전체 가이드 — 태그 겹침 정렬이 release·
                    # platform 같은 공통 주제로 골라 줍니다.
                    pool += [g for g in self.guides
                             if g.slug != src.slug and g not in pool]
                tags = set(src.tags)
                pool.sort(key=lambda g: (
                    indegree.get(g.slug, 0) - 1.5 * len(tags & set(g.tags)),
                    order[g.slug]))
                picked = pool[:3]
                cache[src.slug] = picked
                for g in picked:
                    indegree[g.slug] = indegree.get(g.slug, 0) + 1
            self._related_guides_cache = cache
        return cache.get(guide.slug, [])[:limit]

    def guide_index_faq(self, lang: str) -> list[dict]:
        """063-A: 가이드 목록 FAQ — 화면과 FAQPage JSON-LD 가 같은 문장."""
        return [{"q": self.P.get(f"guides.index_faq.{n}.q", lang),
                 "a": self.P.get(f"guides.index_faq.{n}.a", lang)}
                for n in (1, 2, 3)]

    # 064-C 검색 유입: FAQ 가 없던 홈·게임 콘텐츠 페이지 FAQ + 관련 내부링크.
    # 화면 문장과 FAQPage JSON-LD 는 아래 단일 소스를 함께 씁니다.
    def faq_section(self, items: list[dict], lang: str) -> str:
        if not items:
            return ""
        details = "".join(
            f'<details><summary>{esc(item["q"])}</summary>'
            f'<p>{esc(item["a"])}</p></details>'
            for item in items
        )
        return (f'\n<section class="section" data-seo-faq>\n  <div class="wrap">\n'
                f'    <div class="section-head"><h2>{esc(self.P.get("guides.faq", lang))}</h2></div>\n'
                f'    <div class="nx-faq">{details}</div>\n  </div>\n</section>')

    @staticmethod
    def faq_jsonld_node(items: list[dict]) -> dict | None:
        if not items:
            return None
        return {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": item["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                for item in items
            ],
        }

    def hub_faq(self, lang: str) -> list[dict]:
        return [{"q": self.P.get(f"hub.faq.{n}.q", lang),
                 "a": self.P.get(f"hub.faq.{n}.a", lang)}
                for n in (1, 2, 3)]

    def game_faq(self, game: Game, lang: str) -> list[dict]:
        """게임 홈 FAQ 단일 소스(064-C).

        액티브 게임은 이미 화면에 있는 패널 FAQ(home.json)를 그대로 쓰고
        (지금까지 JSON-LD 만 없었습니다), 출시 전 게임은 확인된 메타
        (상태·출시 메모·플랫폼·개발/퍼블리싱)만으로 답을 만듭니다.
        새 수치를 만들지 않습니다.
        """
        for panel in (game.home or {}).get("panels", []):
            faq = panel.get("faq") or []
            if faq:
                return [{"q": tr(item.get("q"), lang), "a": tr(item.get("a"), lang)}
                        for item in faq
                        if tr(item.get("q"), lang) and tr(item.get("a"), lang)]
        if game.status != "upcoming":
            return []
        name = game.title(lang)
        release_a = " ".join(filter(None, [
            tr(game.meta.get("status_label"), lang),
            tr(game.meta.get("release_note"), lang),
        ]))
        platforms = " · ".join(p.get("label", "") for p in game.meta.get("platforms", [])
                               if p.get("label"))
        items = []
        if release_a:
            items.append({"q": tpl(self.P.get("game.faq.release.q", lang), game=name),
                          "a": release_a})
        if platforms:
            items.append({
                "q": tpl(self.P.get("game.faq.platform.q", lang), game=name),
                "a": tpl(self.P.get("game.faq.platform.a", lang), platforms=platforms,
                         developer=game.meta.get("developer", ""),
                         publisher=game.meta.get("publisher", "")),
            })
        items.append({"q": tpl(self.P.get("game.faq.official.q", lang), game=name),
                      "a": self.P.get("game.faq.official.a", lang)})
        return items

    def game_related_section(self, game: Game, lang: str, page: str = "home") -> str:
        """게임 페이지 끝 관련 내부링크(064-C) — 다른 게임·모듈·가이드 목록.

        앵커는 게임명만 쓰지 않고 '공략 허브'까지 붙여 검색어에 가깝게 합니다.
        """
        links: list[tuple[str, str]] = []
        if page != "home":
            links.append((self._seo_anchor(game.slug, game.title(lang), lang),
                          self.url(lang, game, "home")))
            for module in ("characters", "calculator", "map"):
                if module in game.modules and module != page:
                    links.append((f"{game.title(lang)} {self.t(NAV_KEY[module], lang, game)}",
                                  self.url(lang, game, module)))
        for other in self.games:
            if other.slug != game.slug:
                links.append((self._seo_anchor(other.slug, other.title(lang), lang),
                              self.url(lang, other, "home")))
        links.append((self.P.get("seo.related.guides", lang),
                      self.static_url(lang, "guides")))
        items = "".join(f'<li><a href="{esc(href)}">{esc(label)}</a></li>'
                        for label, href in links)
        return (f'\n<section class="section" data-seo-related-game="{esc(game.slug)}">\n'
                f'  <div class="wrap">\n'
                f'    <div class="section-head"><h2>{esc(self.P.get("seo.related.title", lang))}</h2></div>\n'
                f'    <ul class="guide-stats">{items}</ul>\n  </div>\n</section>')

    def guide_index_body(self, lang: str) -> str:
        cards = "".join(self.guide_card(guide, lang) for guide in self.guides)
        empty = "" if self.guides else f'<p class="muted">{esc(self.P.get("guides.empty", lang))}</p>'
        # 061-A: 가이드 목록에서 쿠폰·일정·업데이트로 가는 내부링크.
        # 062-B: 앵커는 짧은 네비 이름 대신 페이지 이름(리딤 코드 센터)으로.
        tool_links = "".join(
            f'<li><a href="{self.extra_app_href(app)}">{esc(self.app_label(app, lang))}</a></li>'
            for app in ("codes", "calendar", "feed"))
        # 062-B: 가이드가 있는 게임만, 독립 허브(실버 팰리스) 포함해 글 수 순으로.
        counts: dict[str, int] = {}
        for guide in self.guides:
            slug = self.guide_game_slug(guide)
            if slug:
                counts[slug] = counts.get(slug, 0) + 1
        entries = []
        for slug, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            if slug in EXTRA_APPS:
                href, label = self.extra_app_href(slug), self.app_label(slug, lang)
            else:
                game = self.by_slug[slug]
                href, label = self.url(lang, game, "home"), game.title(lang)
            entries.append(f'<li><a href="{href}">{esc(label)}</a><span>{count}</span></li>')
        by_game = "".join(entries)
        # 063-A: 검색으로 처음 온 방문자용 짧은 FAQ(화면=JSON-LD 같은 문장).
        faq_rows = "".join(
            f'<details><summary>{esc(item["q"])}</summary>'
            f'<p class="prerender-summary-text">{esc(item["a"])}</p></details>'
            for item in self.guide_index_faq(lang))
        return f"""
<section class="hero hero--hub">
  <div class="wrap">
    <p class="eyebrow">{esc(self.P.get('guides.kicker', lang))}</p>
    <h1><span class="h1-name">{esc(self.P.get('guides.title', lang))}</span><span class="h1-line">{esc(self.P.get('guides.sub', lang))}</span></h1>
    <ul class="guide-stats">{by_game}</ul>
    <ul class="guide-stats">{tool_links}</ul>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="guide-grid">{cards}
    </div>
    {empty}
    <section class="guide-section guide-faq" id="faq">
      <h2>{esc(self.P.get('guides.faq', lang))}</h2>
      {faq_rows}
    </section>
  </div>
</section>
"""

    def guide_body(self, guide: Guide, lang: str) -> str:
        game = self.by_slug.get(guide.game) if guide.game else None
        hub = self.static_url(lang, "guides")
        crumbs = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.P.get("game.breadcrumb.hub", lang))}</a>',
                  f'<a href="{hub}">{esc(self.P.get("guides.title", lang))}</a>',
                  f'<span aria-current="page">{esc(guide.title(lang))}</span>']
        crumb_html = f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(crumbs)}</nav>'

        eyebrow = self.P.get("guides.badge", lang)
        if game is not None:
            eyebrow = f'{eyebrow} · {game.title(lang)}'
        game_link = (f'<a href="{self.url(lang, game, "home")}">{esc(game.title(lang))}</a>' if game else "")
        if not game_link:
            # 061-A: 독립 허브 게임의 가이드(실버 팰리스 등)는 game 이 비어 있어
            # 허브·쿠폰으로 돌아가는 내부링크가 없었다 — slug 접두사로 연결합니다.
            for app_slug in EXTRA_APPS:
                if guide.slug.startswith(app_slug + "-"):
                    game_link = (f'<a href="{self.extra_app_href(app_slug)}">'
                                 f'{esc(self.app_label(app_slug, lang))}</a>')
                    if app_slug in (self.seo_related.get("codes_for") or []):
                        game_link += (f'<a href="{self.extra_app_href("codes")}">'
                                      f'{esc(self.app_label("codes", lang))}</a>')
                    break

        toc = "".join(
            f'<li><a href="#{esc(section["id"])}">{esc(multi(section.get("title"), lang, guide._label))}</a></li>'
            for section in guide.sections
        )
        body_sections = "".join(
            f'<section class="guide-section" id="{esc(section["id"])}">\n  <h2>{esc(multi(section.get("title"), lang, guide._label))}</h2>\n'
            f'  {render_blocks(section.get("blocks", []), lang, f"{guide._label} {section["id"]}")}\n</section>'
            for section in guide.sections
        )

        faq = ""
        if guide.faq:
            rows = "".join(
                f'<div class="faq-item">\n      <h3>{esc(multi(item.get("q"), lang, guide._label))}</h3>\n'
                f'      <p>{esc(multi(item.get("a"), lang, guide._label))}</p>\n    </div>'
                for item in guide.faq
            )
            faq = (f'<section class="guide-section guide-faq" id="faq">\n'
                   f'  <h2>{esc(self.P.get("guides.faq", lang))}</h2>\n    {rows}\n</section>')

        sources = "".join(
            f'<li><a class="src-link" href="{esc(source["url"])}" rel="noopener nofollow" target="_blank">'
            f'{esc(self.source_label(source.get("label", source["url"]), lang))}</a>'
            f'<time class="small muted mono" datetime="{esc(source.get("verified_at", ""))}">'
            f'{esc(source.get("verified_at", ""))}</time></li>'
            for source in guide.sources
        )
        source_block = ""
        if sources:
            source_block = (f'<section class="card card-pad guide-sources">\n'
                            f'  <h2>{esc(self.P.get("guides.sources", lang))}</h2>\n'
                            f'  <ul class="source-list">{sources}</ul>\n</section>')

        related = self.related_guides(guide)  # 062-B: 같은 게임 글만
        related_block = ""
        if related:
            cards = "".join(self.guide_card(other, lang) for other in related)
            # 063-A: 글 끝에서 게임 허브·쿠폰으로 이어지는 내부링크(검색 앵커).
            group = self.guide_game_slug(guide)
            next_links = ""
            if group:
                label = (self.app_label(group, lang) if group in EXTRA_APPS
                         else self.by_slug[group].title(lang))
                next_links = (f'<li><a href="{esc(self.game_href(lang, group))}">'
                              f'{esc(self._seo_anchor(group, label, lang))}</a></li>')
                if group in (self.seo_related.get("codes_for") or []):
                    next_links += (f'<li><a href="{esc(self.extra_app_href("codes"))}">'
                                   f'{esc(self.app_label("codes", lang))}</a></li>')
            next_block = (f'\n    <ul class="guide-stats">{next_links}</ul>'
                          if next_links else "")
            related_block = (f'\n<section class="section">\n  <div class="wrap">\n'
                             f'    <div class="section-head"><h2>{esc(self.P.get("guides.related", lang))}</h2></div>\n'
                             f'    <div class="guide-grid">{cards}\n    </div>{next_block}\n  </div>\n</section>')

        # 071-F: 발행/수정일을 <time datetime> 으로 — 화면 날짜와
        # article:*_time·JSON-LD 가 같은 값임을 기계가 읽을 수 있게.
        meta_bits = [
            f'<span>{esc(self.P.get("guides.published", lang))} <time class="mono" datetime="{esc(guide.published_at)}">{esc(guide.published_at)}</time></span>',
            f'<span>{esc(self.P.get("guides.updated", lang))} <time class="mono" datetime="{esc(guide.updated_at)}">{esc(guide.updated_at)}</time></span>',
            f'<span>{esc(tpl(self.P.get("guides.min", lang), n=guide.minutes(lang)))}</span>',
        ]
        if game_link:
            meta_bits.append(game_link)
        def _norm_tag(value: str) -> str:
            return re.sub(r"[\s\-_·.,()/]+", "", str(value)).lower()

        game_names = {_norm_tag(slug) for slug in EXTRA_APPS}
        for game in self.games:
            game_names.add(_norm_tag(game.slug))
            for lang_code in self.languages:
                game_names.add(_norm_tag(game.title(lang_code)))

        title_norm = _norm_tag(guide.title(lang))

        def _tag_is_game(tag: str) -> bool:
            """게임 이름이나 글 제목 앞머리를 되풀이하는 태그는 배지에서 뺍니다."""
            norm = _norm_tag(tag)
            return (norm in game_names or title_norm.startswith(norm)
                    or norm.endswith("공략") or norm.endswith("guide"))

        tag_list, seen_tags = [], set()
        for tag in guide.tags:
            norm = _norm_tag(tag)
            if _tag_is_game(tag) or norm in seen_tags:
                continue
            seen_tags.add(norm)
            tag_list.append(tag)
            if len(tag_list) == 4:
                break
        tags = "".join(
            f'<span class="badge guide-tag">{esc(self.guide_tag_label(tag, lang))}</span>'
            for tag in tag_list
        )

        return f"""
<section class="section guide-page">
  <div class="wrap">
    {crumb_html}
    <article class="guide">
      <header class="guide-head">
        <p class="eyebrow">{esc(eyebrow)}</p>
        <h1>{esc(guide.title(lang))}</h1>
        <p class="hero-sub">{esc(guide.summary(lang))}</p>
        <div class="guide-meta">{''.join(meta_bits)}</div>
        <div class="meta-row" style="margin-top:.6rem">{tags}</div>
      </header>
      <div class="guide-layout">
        <aside class="card card-pad guide-toc">
          <p class="guide-toc-title">{esc(self.P.get("guides.toc", lang))}</p>
          <ol>{toc}</ol>
          <p class="small muted" style="margin:.9rem 0 0">{esc(self.P.get("footer.data_policy", lang))}</p>
        </aside>
        <div class="guide-body prose">
          {body_sections}
          {faq}
        </div>
      </div>
      {source_block}
    </article>
  </div>
</section>{related_block}
"""

    def static_body(self, page_id: str, lang: str) -> str:
        pages = self.pages_data.get("pages") or {}
        entry = pages[page_id]
        label = f"data/pages.json pages.{page_id}"
        sections = "".join(
            f'<section class="guide-section" id="{esc(section["id"])}">\n'
            f'  <h2>{esc(multi(section.get("title"), lang, label))}</h2>\n'
            f'  {render_blocks(section.get("blocks", []), lang, f"{label} {section["id"]}")}\n</section>'
            for section in entry.get("sections", [])
        )
        updated = str(entry.get("updated_at") or self.build_date)
        crumbs = [f'<a href="{self.url(lang, None, "hub")}">{esc(self.P.get("game.breadcrumb.hub", lang))}</a>',
                  f'<span aria-current="page">{esc(multi(entry.get("title"), lang, label))}</span>']
        crumb_html = f'<nav class="breadcrumb" aria-label="Breadcrumb">{"<span>/</span>".join(crumbs)}</nav>'
        contact = ""
        if page_id == "contact" and self.contact_email:
            contact = (f'<div class="card card-pad contact-card">\n'
                       f'  <p class="guide-toc-title">{esc(self.P.get("contact.email_label", lang))}</p>\n'
                       f'  <p><a class="btn btn--primary" href="mailto:{esc(self.contact_email)}">'
                       f'{esc(self.contact_email)}</a></p>\n'
                       f'  <p class="small muted" style="margin:.6rem 0 0">{esc(self.P.get("contact.email_note", lang))}</p>\n'
                       f'</div>')
        body = f"""
<section class="section guide-page">
  <div class="wrap">
    {crumb_html}
    <article class="guide prose" style="max-width:none">
      <header class="guide-head">
        <p class="eyebrow">{esc(self.site_name)}</p>
        <h1>{esc(multi(entry.get("title"), lang, label))}</h1>
        <p class="hero-sub">{esc(multi(entry.get("summary"), lang, label))}</p>
        <div class="guide-meta">
          <span>{esc(self.P.get("guides.updated", lang))} <time class="mono" datetime="{esc(updated)}">{esc(updated)}</time></span>
        </div>
      </header>
      {sections}
      {contact}
    </article>
  </div>
</section>
"""
        return body.replace("{email}", self.contact_email)

    def guide_jsonld(self, guide: Guide, lang: str) -> dict:
        game = self.by_slug.get(guide.game) if guide.game else None
        url = f"{self.origin}{self.guide_url(lang, guide)}"
        items = [
            {"@type": "ListItem", "position": 1, "name": self.P.get("game.breadcrumb.hub", lang),
             "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
            {"@type": "ListItem", "position": 2, "name": self.P.get("guides.title", lang),
             "item": f"{self.origin}{self.static_url(lang, 'guides')}"},
            {"@type": "ListItem", "position": 3, "name": guide.title(lang), "item": url},
        ]
        article = {
            "@type": "Article",
            "headline": guide.title(lang)[:110],
            "description": guide.summary(lang),
            "url": url,
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
            "inLanguage": HTML_LANGS.get(lang, lang),
            "datePublished": guide.published_at,
            "dateModified": guide.updated_at,
            "author": {"@type": "Organization", "name": self.site_name,
                       "url": f"{self.origin}{self.url(lang, None, 'hub')}"},
            "publisher": {"@type": "Organization", "name": self.site_name,
                          "url": f"{self.origin}{self.url(lang, None, 'hub')}",
                          "logo": {"@type": "ImageObject", "url": self.logo_url()}},
            "image": self.og_image_url(self.guide_game_slug(guide) or ""),
            "isAccessibleForFree": True,
        }
        if game is not None:
            article["about"] = {"@type": "VideoGame", "name": game.title(lang),
                               "url": f"{self.origin}{self.url(lang, game, 'home')}"}
        else:
            # 063-A: 독립 허브 게임(실버 팰리스 등) 가이드도 about 을 붙입니다.
            group = self.guide_game_slug(guide)
            if group in EXTRA_APPS:
                article["about"] = {"@type": "VideoGame",
                                    "name": self.app_label(group, lang),
                                    "url": f"{self.origin}{self.extra_app_href(group)}"}
        if guide.tags:
            article["keywords"] = ", ".join(guide.tags)
        graph = [article, {"@type": "BreadcrumbList", "itemListElement": items}]
        if guide.faq:
            # 061-A: 화면에 이미 있는 FAQ 를 구조화 데이터로도 냅니다(같은 문장).
            graph.append({
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question",
                     "name": multi(item.get("q"), lang, guide._label),
                     "acceptedAnswer": {"@type": "Answer",
                                        "text": multi(item.get("a"), lang, guide._label)}}
                    for item in guide.faq
                ],
            })
        return {"@context": "https://schema.org", "@graph": graph}

    def guide_index_jsonld(self, lang: str) -> dict:
        return {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "CollectionPage",
                 "name": self.P.get("guides.title", lang),
                 "description": self.P.get("meta.guides.desc", lang),
                 "url": f"{self.origin}{self.static_url(lang, 'guides')}",
                 "inLanguage": HTML_LANGS.get(lang, lang),
                 # 072-F: sitemap lastmod(가이드 최신 갱신일)와 같은 재료.
                 "dateModified": self._lastmod(*[g.updated_at for g in self.guides])},
                # 072-F: 가이드 글에는 있던 BreadcrumbList 를 목록에도.
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1,
                     "name": self.P.get("game.breadcrumb.hub", lang),
                     "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
                    {"@type": "ListItem", "position": 2,
                     "name": self.P.get("guides.title", lang),
                     "item": f"{self.origin}{self.static_url(lang, 'guides')}"},
                ]},
                {"@type": "ItemList",
                 "numberOfItems": len(self.guides),
                 "itemListElement": [
                     {"@type": "ListItem", "position": index, "name": guide.title(lang),
                      "url": f"{self.origin}{self.guide_url(lang, guide)}"}
                     for index, guide in enumerate(self.guides, start=1)
                 ]},
                # 063-A: 목록 화면 FAQ 와 같은 문장의 FAQPage.
                {"@type": "FAQPage",
                 "mainEntity": [
                     {"@type": "Question", "name": item["q"],
                      "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                     for item in self.guide_index_faq(lang)
                 ]},
            ],
        }

    def static_jsonld(self, page_id: str, lang: str) -> dict:
        pages = self.pages_data.get("pages") or {}
        entry = pages[page_id]
        label = f"data/pages.json pages.{page_id}"
        url = f"{self.origin}{self.static_url(lang, page_id)}"
        name = multi(entry.get("title"), lang, label)
        # 072-F: 정책 페이지도 dateModified(sitemap lastmod 와 같은 재료)와
        # BreadcrumbList 를 갖춥니다 — sitemap 등재 페이지 중 이 둘만 비어 있었습니다.
        return {
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "WebPage",
                 "name": name,
                 "description": multi(entry.get("description"), lang, label),
                 "url": url,
                 "inLanguage": HTML_LANGS.get(lang, lang),
                 "dateModified": self._lastmod(str(entry.get("updated_at") or "")),
                 "isPartOf": {"@type": "WebSite", "name": self.site_name,
                              "url": f"{self.origin}{self.url(lang, None, 'hub')}"}},
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1,
                     "name": self.P.get("game.breadcrumb.hub", lang),
                     "item": f"{self.origin}{self.url(lang, None, 'hub')}"},
                    {"@type": "ListItem", "position": 2, "name": name,
                     "item": url},
                ]},
            ],
        }

    # ---------------- JSON-LD ---------------- #
    def hub_jsonld(self, lang: str) -> dict:
        # 064-C: ItemList 를 화면 게임 목록과 맞춤 — 레지스트리 게임만이 아니라
        # 독립 허브 게임(플랫폼 도구 제외)까지 담습니다(기존 4개 → 전체 타이틀).
        game_items = [(game.title(lang), self.abs_url(lang, game, "home"))
                      for game in self.games]
        game_items += [(self.app_label(slug, lang),
                        f"{self.origin}{self.extra_app_href(slug)}")
                       for slug in EXTRA_APPS if slug not in PLATFORM_TOOLS]
        return {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Organization",
                    "@id": self.abs_url(lang, None, "hub") + "#org",
                    "name": self.site_name,
                    "url": self.abs_url(lang, None, "hub"),
                    "logo": {"@type": "ImageObject", "url": self.logo_url()},
                },
                {
                    "@type": "WebSite",
                    "@id": self.abs_url(lang, None, "hub") + "#website",
                    "name": self.site_name,
                    # 069-A: 언어별 표기(넥사/NEXA)를 alternateName 으로 함께 알립니다.
                    # en/zh 페이지에 한국어 잔재가 남지 않게 ko에서만 한글 표기를 넣습니다.
                    "alternateName": (sorted({self.P.get("site.name", other)
                                              for other in self.languages} - {self.site_name})
                                      if lang == "ko" else []),
                    "publisher": {"@id": self.abs_url(lang, None, "hub") + "#org"},
                    "url": self.abs_url(lang, None, "hub"),
                    "inLanguage": HTML_LANGS.get(lang, lang),
                    "description": self.P.get("meta.hub.desc", lang),
                    # 069-A: 실제 데이터 갱신일 중 최신값만 dateModified 로(빌드일 아님).
                    "dateModified": self._lastmod(
                        *[str(m.get("updated") or "") for m in self.apps_meta.values()],
                        *[str(g.meta.get("updated_at") or "") for g in self.games],
                        *[g.updated_at for g in self.guides]),
                    "potentialAction": {
                        "@type": "SearchAction",
                        "target": self.abs_url(lang, None, "hub") + "?q={search_term_string}",
                        "query-input": "required name=search_term_string",
                    },
                },
                {
                    "@type": "ItemList",
                    "name": self.P.get("hub.games.title", lang),
                    "numberOfItems": len(game_items),
                    "itemListElement": [
                        {"@type": "ListItem", "position": index,
                         "name": name, "url": url}
                        for index, (name, url) in enumerate(game_items, start=1)
                    ],
                },
                # 064-C: 홈 화면 FAQ 와 같은 문장의 FAQPage.
                self.faq_jsonld_node(self.hub_faq(lang)),
            ],
        }

    def game_jsonld(self, game: Game, lang: str, page: str) -> dict:
        meta = game.meta
        release = meta.get("release_date")
        video_game = {
            "@type": "VideoGame",
            "name": game.title(lang),
            "url": self.abs_url(lang, game, page),
            "image": self.og_image_url(game.slug),
            "description": self.page_description(game, page, lang),
            "applicationCategory": "Game",
            # 072-F: sitemap lastmod(게임 메타 updated_at)와 같은 재료.
            "dateModified": self._lastmod(str(meta.get("updated_at") or "")),
            "inLanguage": self.languages,
            "publisher": {"@type": "Organization", "name": meta.get("publisher", "")},
            "author": {"@type": "Organization", "name": meta.get("developer", "")},
            "gamePlatform": [p.get("label", "") for p in meta.get("platforms", [])],
        }
        if game.title_en() != game.title(lang):
            video_game["alternateName"] = [game.title_en()]
        for key in ("publisher", "author"):
            if not video_game[key]["name"]:
                del video_game[key]
        video_game["gamePlatform"] = [p for p in video_game["gamePlatform"] if p]
        if release:
            video_game["releaseDate"] = release[:10]
        items = [
            {"@type": "ListItem", "position": 1, "name": self.P.get("nav.hub", lang),
             "item": self.abs_url(lang, None, "hub")},
            {"@type": "ListItem", "position": 2, "name": game.title(lang),
             "item": self.abs_url(lang, game, "home")},
        ]
        if page != "home":
            items.append({"@type": "ListItem", "position": 3, "name": self.t(NAV_KEY[page], lang, game),
                          "item": self.abs_url(lang, game, page)})
        graph = [video_game, {"@type": "BreadcrumbList", "itemListElement": items}]
        if page == "home":
            # 064-C: 화면 FAQ(패널/출시 전 섹션)와 같은 문장의 FAQPage.
            faq_node = self.faq_jsonld_node(self.game_faq(game, lang))
            if faq_node:
                graph.append(faq_node)
        return {"@context": "https://schema.org", "@graph": graph}

    # ---------------- 메타 ---------------- #
    def page_title(self, game: Game | None, page: str, lang: str) -> str:
        if game is None:
            return f"{self.site_name} · {self.P.get('site.title_line', lang)}"
        name = game.title(lang)
        if game.status == "upcoming" and page == "home":
            title = tpl(self.P.get("meta.upcoming.title", lang), game=name)
        else:
            title = (game.S.get(f"meta.game.{page}.title", lang) if game.S.has(f"meta.game.{page}.title")
                     else tpl(self.P.get(f"meta.page.{page}", lang), game=name))
        return f"{title} · {self.site_name}"

    @staticmethod
    def meta_description(text: str, limit: int = 160) -> str:
        """검색 결과용 설명 — 긴 요약은 문장 경계에서 잘라 160자 안으로 맞춥니다(058-B)."""
        text = " ".join(text.split())
        if len(text) <= limit:
            return text
        cut = text[:limit]
        for sep in (". ", "。", "다. ", "요. "):
            idx = cut.rfind(sep)
            if idx >= limit * 0.5:
                return cut[:idx + len(sep)].strip()
        return cut.rsplit(" ", 1)[0].rstrip(",·—-") + "…"

    def page_description(self, game: Game | None, page: str, lang: str) -> str:
        if game is None:
            return self.P.get("meta.hub.desc", lang)
        name = game.title(lang)
        if game.status == "upcoming" and page == "home":
            return tpl(self.P.get("meta.upcoming.desc", lang), game=name)
        if game.S.has(f"meta.game.{page}.desc"):
            return game.S.get(f"meta.game.{page}.desc", lang)
        return tpl(self.P.get(f"meta.page.{page}", lang), game=name)

    # ---------------- 파일 생성 ---------------- #
    def write(self, rel: str, content: str) -> None:
        path = DIST / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not content.endswith("\n"):
            content += "\n"
        path.write_text(content, encoding="utf-8")

    def html_rel(self, url: str) -> str:
        """내부 주소를 dist/ 안의 파일 경로로 바꿉니다(base_path 접두사 제거)."""
        path = url
        if self.base_path and path.startswith(self.base_path):
            path = path[len(self.base_path):]
        path = path.strip("/")
        return path + "/index.html" if path else "index.html"

    def build_pages(self) -> int:
        count = 0
        analytics = self.analytics_snippet()
        for lang in self.languages:
            pages: list[tuple[Game | None, str, str, str, str, dict]] = [
                (None, "hub", self.page_title(None, "hub", lang), self.page_description(None, "hub", lang),
                 self.hub_body(lang), self.hub_jsonld(lang)),
            ]
            for game in self.games:
                pages.append((game, "home", self.page_title(game, "home", lang), self.page_description(game, "home", lang),
                              self.game_home_body(game, lang) if game.status == "active" else self.upcoming_body(game, lang),
                              self.game_jsonld(game, lang, "home")))
                if "characters" in game.modules:
                    pages.append((game, "characters", self.page_title(game, "characters", lang),
                                  self.page_description(game, "characters", lang), self.characters_body(game, lang),
                                  self.game_jsonld(game, lang, "characters")))
                if "calculator" in game.modules:
                    pages.append((game, "calculator", self.page_title(game, "calculator", lang),
                                  self.page_description(game, "calculator", lang), self.calculator_body(game, lang),
                                  self.game_jsonld(game, lang, "calculator")))
                if "map" in game.modules:
                    pages.append((game, "map", self.page_title(game, "map", lang),
                                  self.page_description(game, "map", lang), self.map_body(game, lang),
                                  self.game_jsonld(game, lang, "map")))

            for game, page, title, desc, body, jsonld in pages:
                scripts = ""
                if page == "hub":
                    scripts = (f'<script src="{self.asset_url("/assets/js/genre.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/hub.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/today.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/onboarding.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/nexa-sync.js")}?v={self.build_id}" defer></script>'
                               f'\n<script src="{self.asset_url("/assets/js/nexa-homeflow.js")}?v={self.build_id}" defer></script>')
                elif page == "home" and game.status == "active":
                    scripts = (f'<script>window.__RELEASE__ = {json.dumps({"iso": game.release_iso(), "liveLabel": self.t("home.countdown.live", lang, game)}, ensure_ascii=False)};</script>'
                               f'\n<script src="{self.asset_url("/assets/js/hub-tools.js")}?v={self.build_id}" defer></script>')
                elif page == "characters":
                    scripts = f'<script src="{self.asset_url("/assets/js/characters.js")}?v={self.build_id}" defer></script>'
                elif page == "calculator":
                    scripts = f'<script src="{self.asset_url("/assets/js/calculator.js")}?v={self.build_id}" defer></script>'
                elif page == "map":
                    scripts = f'<script src="{self.asset_url("/assets/js/map.js")}?v={self.build_id}" defer></script>'
                if analytics:
                    scripts = (scripts + "\n" + analytics).strip()
                html_out = self.render_page(lang=lang, game=game, page=page, title=title,
                                            description=desc, body=body, scripts=scripts, jsonld=jsonld)
                self.write(self.html_rel(self.url(lang, game, page)), html_out)
                count += 1
        return count

    def build_static_pages(self) -> int:
        """가이드 허브·가이드 글·소개·문의·개인정보처리방침·이용약관."""
        count = 0
        analytics = self.analytics_snippet()
        pages_data = self.pages_data.get("pages") or {}
        for lang in self.languages:
            for page_id in STATIC_PAGES:
                urls = self.url_by_lang(lambda other, pid=page_id: self.static_url(other, pid))
                if page_id == "guides":
                    # 063-A: '가이드'만으로는 검색 제목이 약해 게임명을 붙입니다.
                    title = f"{self.P.get('meta.guides.title', lang)} · {self.site_name}"
                    desc = self.P.get("meta.guides.desc", lang)
                    body = self.guide_index_body(lang)
                    jsonld = self.guide_index_jsonld(lang)
                else:
                    entry = pages_data[page_id]
                    label = f"data/pages.json pages.{page_id}"
                    title = f"{multi(entry.get('title'), lang, label)} · {self.site_name}"
                    desc = multi(entry.get("description"), lang, label)
                    body = self.static_body(page_id, lang)
                    jsonld = self.static_jsonld(page_id, lang)
                scripts = analytics or ""
                html_out = self.render_page(lang=lang, game=None, page=page_id, title=title,
                                            description=desc, body=body, scripts=scripts,
                                            jsonld=jsonld, urls=urls)
                self.write(self.html_rel(urls[lang]), html_out)
                count += 1

            for guide in self.guides:
                urls = self.url_by_lang(lambda other, g=guide: self.guide_url(other, g))
                scripts = analytics or ""
                # 065-G: 긴 가이드 제목은 검색 결과에서 잘리므로, 62자를
                # 넘으면 사이트명 접미사를 빼 핵심 키워드가 먼저 보이게 합니다.
                guide_title = guide.title(lang)
                if len(guide_title) + len(self.site_name) + 3 <= 62:
                    guide_title = f"{guide_title} · {self.site_name}"
                html_out = self.render_page(lang=lang, game=None, page="guide",
                                            title=guide_title,
                                            description=self.meta_description(guide.summary(lang)), body=self.guide_body(guide, lang),
                                            scripts=scripts, jsonld=self.guide_jsonld(guide, lang), urls=urls,
                                            og_type="article",
                                            article_published=guide.published_at,
                                            article_modified=guide.updated_at,
                                            article_section=(
                                                self.by_slug[guide.game].title(lang)
                                                if guide.game in self.by_slug
                                                else self.app_label(self.guide_game_slug(guide), lang)
                                                if self.guide_game_slug(guide) in EXTRA_APPS
                                                else self.P.get("guides.title", lang)),
                                            article_tags=tuple(
                                                self.guide_tag_label(tag, lang)
                                                for tag in guide.tags[:4]),
                                            og_slug=self.guide_game_slug(guide) or "")
                self.write(self.html_rel(urls[lang]), html_out)
                count += 1
        return count

    def build_root(self) -> None:
        """`/` — 브라우저 언어로 /ko/ · /en/ · /zh-hant/ 로 보냅니다."""
        links = "".join(
            f'<li><a href="{self.url(lang, None, "hub")}" hreflang="{lang}">'
            f'{esc(self.P.get("lang." + lang.lower(), lang))}</a></li>'
            for lang in self.languages
        )
        map_js = ", ".join(f'"{lang}":"{self.url(lang, None, "hub")}"' for lang in self.languages)
        root_urls = self.url_by_lang(lambda other: self.url(other, None, "hub"))
        root = f"""<!DOCTYPE html>
<html lang="{HTML_LANGS.get(self.default_lang, self.default_lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(self.site_name)}</title>
<meta name="description" content="{esc(self.meta_description(self.P.get("meta.hub.desc", self.default_lang)))}">
<meta name="robots" content="noindex,follow">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(self.site_name)}">
<meta property="og:description" content="{esc(self.meta_description(self.P.get("meta.hub.desc", self.default_lang)))}">
<meta property="og:image" content="{self.og_image_url()}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(self.site_name)}">
<meta property="og:url" content="{self.abs_url(self.default_lang, None, "hub")}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(self.site_name)}">
<meta name="twitter:description" content="{esc(self.meta_description(self.P.get("meta.hub.desc", self.default_lang)))}">
<meta name="twitter:image" content="{self.og_image_url()}">
<meta name="twitter:image:alt" content="{esc(self.site_name)}">
<meta name="theme-color" content="#f7f8fa">
<link rel="manifest" href="{self.base_path}/manifest.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{esc(self.site_name)}" href="{self.base_path}/feed.xml">
<link rel="canonical" href="{self.abs_url(self.default_lang, None, "hub")}">
<link rel="icon" href="{self.asset_url(FAVICON_PATH)}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{self.asset_url(APPLE_TOUCH_ICON_PATH)}">
<noscript><meta http-equiv="refresh" content="0; url={self.url(self.default_lang, None, "hub")}"></noscript>
{self.hreflang_links(root_urls)}
<style>body{{margin:0;background:#f7f8fa;color:#17202e;font:16px/1.6 -apple-system,"Noto Sans KR",sans-serif;display:grid;place-items:center;min-height:100vh}}
ul{{list-style:none;padding:0;display:flex;gap:1rem}} a{{color:#ff2e63;text-decoration:none;font-weight:700}}</style>
</head>
<body>
<main>
<h1>{esc(self.site_name)}</h1>
<ul>{links}</ul>
</main>
<script>var m=navigator.language||"en",s={json.dumps(self.languages)},t=s.filter(function(x){{return m.toLowerCase().indexOf(x.toLowerCase().slice(0,2))===0}})[0]||"{self.default_lang}";var u={{{map_js}}}[t]||"{self.url(self.default_lang, None, "hub")}";if(location.pathname==="{self.base_path}/"||location.pathname==="{self.base_path}")location.replace(u);</script>
</body>
</html>
"""
        self.write("index.html", root)

    def build_game_shortcuts(self) -> int:
        """`/{slug}` — 언어를 고르지 않고 게임 이름만으로 들어오는 짧은 주소."""
        count = 0
        for game in self.games:
            target_map = ", ".join(f'"{lang}":"{self.url(lang, game, "home")}"' for lang in self.languages)
            game_urls = self.url_by_lang(lambda other, g=game: self.url(other, g, "home"))
            links = "".join(
                f'<li><a href="{self.url(lang, game, "home")}" hreflang="{lang}">'
                f'{esc(self.P.get("lang." + lang.lower(), lang))}</a></li>'
                for lang in self.languages
            )
            page = f"""<!DOCTYPE html>
<html lang="{HTML_LANGS.get(self.default_lang, self.default_lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(game.title(self.default_lang))} · {esc(self.site_name)}</title>
<meta name="description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta name="robots" content="noindex,follow">
<link rel="icon" href="{self.asset_url(FAVICON_PATH)}" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(self.site_name)}">
<meta property="og:title" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta property="og:description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta property="og:url" content="{self.abs_url(self.default_lang, game, "home")}">
<meta property="og:image" content="{self.og_image_url(game.slug)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:alt" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="twitter:description" content="{esc(self.meta_description(self.page_description(game, "home", self.default_lang)))}">
<meta name="twitter:image" content="{self.og_image_url(game.slug)}">
<meta name="twitter:image:alt" content="{esc(game.title(self.default_lang))} · {esc(self.site_name)}">
<meta name="theme-color" content="#f7f8fa">
<link rel="manifest" href="{self.base_path}/manifest.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{esc(self.site_name)}" href="{self.base_path}/feed.xml">
<noscript><meta http-equiv="refresh" content="0; url={self.url(self.default_lang, game, "home")}"></noscript>
<link rel="canonical" href="{self.abs_url(self.default_lang, game, "home")}">
{self.hreflang_links(game_urls)}
<style>body{{margin:0;background:#f7f8fa;color:#17202e;font:16px/1.6 -apple-system,"Noto Sans KR",sans-serif;display:grid;place-items:center;min-height:100vh}}
ul{{list-style:none;padding:0;display:flex;gap:1rem}} a{{color:{esc(game.theme_value('accent', '#ff2e63'))};text-decoration:none;font-weight:700}}</style>
</head>
<body>
<main>
<h1>{esc(game.title(self.default_lang))}</h1>
<ul>{links}</ul>
</main>
<script>var m=navigator.language||"en",s={json.dumps(self.languages)},t=s.filter(function(x){{return m.toLowerCase().indexOf(x.toLowerCase().slice(0,2))===0}})[0]||"{self.default_lang}";var u={{{target_map}}}[t]||"{self.url(self.default_lang, game, "home")}";location.replace(u);</script>
</body>
</html>
"""
            self.write(self.html_rel("/" + game.slug + "/"), page)
            count += 1
        return count

    def _lastmod(self, *values: str) -> str:
        """sitemap lastmod(062-B) — 실제 갱신일 중 가장 최근 값.

        예전에는 전 페이지가 빌드 날짜라, 빌드할 때마다 128개 URL 이 전부
        '오늘 수정'으로 보여 검색엔진이 lastmod 를 신뢰하기 어려웠습니다.
        날짜가 없거나 미래면 빌드 날짜로 맞춥니다.
        """
        dates = [str(v)[:10] for v in values
                 if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")[:10])]
        latest = max(dates) if dates else self.build_date
        return min(latest, self.build_date)

    def url_groups(self) -> list[tuple[dict[str, str], str]]:
        """같은 페이지의 언어별 주소 묶음 + 실제 갱신일(sitemap lastmod)."""
        # 070-F: hub_jsonld dateModified 와 같은 재료(게임 메타 포함)를 써서
        # sitemap lastmod 와 구조화 데이터 수정일이 어긋나지 않게 합니다.
        hub_mod = self._lastmod(
            *[str(m.get("updated") or "") for m in self.apps_meta.values()],
            *[str(g.meta.get("updated_at") or "") for g in self.games],
            *[g.updated_at for g in self.guides])
        groups = [(self.url_by_lang(lambda lang: self.url(lang, None, "hub")), hub_mod)]
        for game in self.games:
            mod = self._lastmod(str(game.meta.get("updated_at") or ""))
            for module in game.modules_active():
                groups.append((self.url_by_lang(
                    lambda lang, g=game, m=module: self.url(lang, g, m)), mod))
        pages_data = self.pages_data.get("pages") or {}
        for page_id in STATIC_PAGES:
            if page_id == "guides":
                mod = self._lastmod(*[g.updated_at for g in self.guides])
            else:
                mod = self._lastmod(str((pages_data.get(page_id) or {}).get("updated_at") or ""))
            groups.append((self.url_by_lang(
                lambda lang, pid=page_id: self.static_url(lang, pid)), mod))
        for guide in self.guides:
            groups.append((self.url_by_lang(
                lambda lang, g=guide: self.guide_url(lang, g)),
                self._lastmod(guide.updated_at)))
        return groups

    def sitemap_image(self, path: str) -> str:
        """069-A sitemap 이미지 확장 — 페이지 대표 이미지가 확실할 때만 넣습니다.

        허브는 공용 OG, 게임/독립 허브는 타이틀별 OG 카드(073-F — 페이지
        og:image 와 같은 1200×630 이미지라 이미지 검색 신호가 갈라지지
        않습니다). 가이드·정책 페이지는 넣지 않습니다(중복 신호 방지)."""
        parts = [p for p in path.split("/") if p]
        if len(parts) == 1 and parts[0] in {self.slug(l) for l in self.languages}:
            return self.og_image_url()
        for part in parts:
            if part in EXTRA_APPS or part in self.by_slug:
                card = self.og_image_path(part)
                if card != self.og_image_path():
                    return f"{self.origin}{self.asset_url(card)}"
                cover = self.cover_url(part)
                return f"{self.origin}{cover}" if cover else ""
        return ""

    def build_sitemap(self) -> None:
        entries = []
        for app in self.extra_app_urls():
            if not app["sitemap"]:
                continue
            image = self.sitemap_image(app["url"])
            image_xml = (f"    <image:image><image:loc>{image}</image:loc></image:image>\n"
                         if image else "")
            entries.append(
                f"  <url>\n    <loc>{self.origin}{app['url']}</loc>\n"
                f"    <lastmod>{self._lastmod(str(self.app_meta(app['slug']).get('updated') or ''))}</lastmod>\n"
                f"{image_xml}"
                f'      <xhtml:link rel="alternate" hreflang="{app["lang"]}" '
                f'href="{self.origin}{app["url"]}"/>\n'
                f'      <xhtml:link rel="alternate" hreflang="x-default" '
                f'href="{self.origin}{app["url"]}"/>\n  </url>'
            )
        for group, lastmod in self.url_groups():
            alternates = "".join(
                f'\n      <xhtml:link rel="alternate" hreflang="{other}" href="{self.origin}{group[other]}"/>'
                for other in self.languages
            )
            alternates += (f'\n      <xhtml:link rel="alternate" hreflang="x-default" '
                           f'href="{self.origin}{group[self.default_lang]}"/>')
            for lang in self.languages:
                image = self.sitemap_image(group[lang])
                image_xml = (f"\n    <image:image><image:loc>{image}</image:loc></image:image>"
                             if image else "")
                entries.append(
                    f"  <url>\n    <loc>{self.origin}{group[lang]}</loc>\n"
                    f"    <lastmod>{lastmod}</lastmod>{image_xml}"
                    f"{alternates}\n  </url>"
                )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
            + "\n".join(entries) + "\n</urlset>"
        )
        self.write("sitemap.xml", xml)

    def build_robots(self) -> None:
        self.write("robots.txt",
                   f"User-agent: *\nAllow: /\n\nSitemap: {self.origin}{self.base_path}/sitemap.xml\n")

    def build_ads_txt(self) -> None:
        """ads.txt — config.json 의 adsense.client 가 채워지면 실제 레코드를 씁니다.

        주의: ads.txt 는 도메인 루트(https://도메인/ads.txt)에서만 효력이 있습니다.
        서브패스(예: /Partner/)에 배포하면 이 파일은 참고용이며,
        애드센스 승인 뒤에는 루트 도메인에 같은 내용을 두어야 합니다.
        """
        ads = self.config.get("adsense", {}) or {}
        client = (ads.get("client") or "").strip()
        if ads.get("enabled") and client:
            publisher = client
            if publisher.startswith("ca-"):
                publisher = publisher[3:]
            if re.fullmatch(r"pub-\d{16}", publisher):
                self.write("ads.txt", 
                           f"google.com, {publisher}, DIRECT, {GOOGLE_ADS_TXT_AUTHORITY}\n")
                return
            warn(f"adsense.client 형식이 이상합니다: {client!r} — ads.txt 는 주석 상태로 둡니다.")
        self.write("ads.txt", (
            "# NEXA — ads.txt\n"
            "# config.json 의 adsense.client(예: ca-pub-0000000000000000)를 넣고\n"
            "# adsense.enabled 를 true 로 바꾸면 이 파일이\n"
            f"#   google.com, pub-<16 digits>, DIRECT, {GOOGLE_ADS_TXT_AUTHORITY}\n"
            "# 로 자동 생성됩니다. 광고 승인 전에는 주석만 있는 상태가 정상입니다.\n"
            "# ads.txt 는 도메인 루트(/ads.txt)에서만 효력이 있습니다.\n"
        ))

    def build_nojekyll(self) -> None:
        """GitHub Pages 가 Jekyll 처리를 거치지 않도록 빈 표지 파일을 만듭니다."""
        (DIST / ".nojekyll").write_text("", encoding="utf-8")

    def build_google_verification_file(self) -> str | None:
        """Google Search Console 소유확인 HTML 파일을 dist/ 루트에 만듭니다.

        Google 은 <meta> 태그(config.json 의 verification.google)와 HTML 파일 업로드 방식을
        모두 받습니다. 파일 방식은 https://도메인/google<토큰>.html 이
        "google-site-verification: <파일명>" 한 줄을 정확히 돌려줘야 하므로,
        dist/ 를 --clean 으로 지웠다가 다시 빌드해도 사라지지 않도록 여기서 매번 생성합니다.
        파일은 도메인 루트(/)에서만 확인되므로 base_path 와 무관하게 dist/ 바로 아래에 씁니다.
        """
        verification = self.config.get("verification") or {}
        token = (verification.get("google_html_file") or "").strip()
        if not token:
            return None
        if not re.fullmatch(r"google[0-9a-f]{16}", token):
            warn(f"verification.google_html_file 형식이 이상합니다: {token!r} — 소유확인 파일을 만들지 않습니다.")
            return None
        rel = f"{token}.html"
        # Google 이 요구하는 본문: 'google-site-verification: <파일명>' 한 줄. 원본과 같게 끝 개행 없이 씁니다.
        (DIST / rel).write_text(f"google-site-verification: {rel}", encoding="utf-8")
        return rel

    def build_feed(self) -> None:
        """073-F: 언어별 RSS(/ko/feed.xml 등) + 루트 /feed.xml(기본 언어 호환).

        예전에는 영어판 하나뿐이라 한국어 페이지의 RSS 발견 링크까지
        영어 피드를 가리켰습니다. 가이드 제목·요약은 이미 3개 언어로
        있어 같은 재료로 언어판만 나눕니다. 기본 언어 guid 는 그대로
        둬 기존 구독자가 같은 글을 새 글로 다시 받지 않게 합니다.
        """
        for lang in self.languages:
            self.write(f"{self.slug(lang)}/feed.xml", self.feed_xml(lang))
        self.write("feed.xml", self.feed_xml(self.default_lang, root=True))

    def feed_xml(self, lang: str, *, root: bool = False) -> str:
        items = []
        for game in self.games:
            for item in game.updates.get("items", []):
                display = item.get("display_title") or {}
                summary = item.get("summary") or {}
                title = f"[{game.title(lang)}] " + (
                    display.get(lang) or display.get(self.default_lang)
                    or item.get("title", ""))
                desc = summary.get(lang) or summary.get("en") or ""
                guid = item.get("id") or ""
                if guid and lang != self.default_lang:
                    guid = f"{guid}-{self.slug(lang)}"
                items.append({
                    "published": item.get("published_at", ""),
                    "title": title,
                    "link": item.get("url", self.origin),
                    "guid": guid,
                    "category": game.title(lang),
                    "desc": desc,
                })
        for guide in self.guides:
            published = guide.published_at
            guid = f"guide-{guide.slug}"
            if lang != self.default_lang:
                guid = f"{guid}-{self.slug(lang)}"
            items.append({
                "published": f"{published}T09:00:00Z",
                "title": f"[{self.P.get('guides.badge', lang)}] {guide.title(lang)}",
                "link": f"{self.origin}{self.guide_url(lang, guide)}",
                "guid": guid,
                "category": (self.by_slug[guide.game].title(lang)
                             if guide.game else self.P.get("guides.title", lang)),
                "desc": guide.summary(lang),
            })
        # 066-G: RSS 2.0 날짜는 RFC 822 형식이어야 합니다. ISO 문자열을 그대로
        # 내보내면 검증기가 실패하고 일부 리더가 신선도 정렬을 못 합니다.
        def parse_dt(value: str) -> datetime | None:
            text = str(value or "").strip()
            if not text:
                return None
            try:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return None
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)

        for entry in items:
            entry["_dt"] = parse_dt(entry["published"])
        items.sort(key=lambda entry: entry["_dt"] or datetime.min.replace(
            tzinfo=timezone.utc), reverse=True)
        entries = []
        for entry in items[:20]:
            pub = (f"      <pubDate>{format_datetime(entry['_dt'], usegmt=True)}</pubDate>\n"
                   if entry["_dt"] else "")
            entries.append(
                "    <item>\n"
                f"      <title>{esc(entry['title'])}</title>\n"
                f"      <link>{esc(entry['link'])}</link>\n"
                f"      <guid isPermaLink=\"false\">{esc(entry['guid'] or entry['link'])}</guid>\n"
                + pub +
                f"      <category>{esc(entry['category'])}</category>\n"
                f"      <description>{esc(entry['desc'])}</description>\n"
                "    </item>"
            )
        build_dt = parse_dt(self.build_date) or datetime.now(timezone.utc)
        self_href = (f"{self.origin}{self.base_path}/feed.xml" if root
                     else f"{self.origin}{self.rss_url(lang)}")
        hub_href = f"{self.origin}{self.url(lang, None, 'hub')}"
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
            f"    <title>{esc(self.site_name)}</title>\n"
            f"    <link>{hub_href}</link>\n"
            f'    <atom:link href="{self_href}"'
            ' rel="self" type="application/rss+xml"/>\n'
            f"    <description>{esc(self.P.get('meta.hub.desc', lang))}</description>\n"
            f"    <language>{HTML_LANGS.get(lang, lang)}</language>\n"
            f"    <lastBuildDate>{format_datetime(build_dt, usegmt=True)}</lastBuildDate>\n"
            "    <image>\n"
            f"      <url>{self.logo_url()}</url>\n"
            f"      <title>{esc(self.site_name)}</title>\n"
            f"      <link>{hub_href}</link>\n"
            "    </image>\n"
            + "\n".join(entries) + "\n</channel></rss>"
        )

    def build_manifest(self) -> None:
        """070-F: 웹 앱 매니페스트 — 홈 화면 추가·설치 시 이름·아이콘·테마를
        밝은 기본 테마(#f7f8fa)로 맞춥니다. 시작 주소는 주 사용 언어(ko)
        허브입니다. 073-F: 설치 프롬프트 기준인 192/512 아이콘과 안전
        영역을 지킨 maskable 아이콘을 추가했습니다(make_share_assets.py)."""
        start_lang = "ko" if "ko" in self.languages else self.default_lang
        manifest = {
            "name": self.P.get("meta.hub.title", start_lang),
            "short_name": self.site_name,
            "description": self.P.get("meta.hub.desc", start_lang),
            "lang": HTML_LANGS.get(start_lang, start_lang),
            "start_url": self.url(start_lang, None, "hub"),
            "scope": f"{self.base_path}/",
            "display": "standalone",
            "background_color": "#f7f8fa",
            "theme_color": "#f7f8fa",
            "categories": ["games", "entertainment"],
            "icons": [
                {"src": self.asset_url("/assets/img/icon-192.png"),
                 "sizes": "192x192", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url("/assets/img/icon-512.png"),
                 "sizes": "512x512", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url("/assets/img/icon-maskable-512.png"),
                 "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                {"src": self.asset_url(APPLE_TOUCH_ICON_PATH),
                 "sizes": "180x180", "type": "image/png", "purpose": "any"},
                {"src": self.asset_url(FAVICON_PATH),
                 "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
            ],
        }
        self.write("manifest.webmanifest",
                   json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    def build_404(self) -> None:
        """404 복구 동선(073-F) — 막다른 길 대신 인기 허브·가이드로 보냅니다.

        예전에는 registry 게임 4종 링크만 있어, 실제 콘텐츠 대부분인
        독립 허브(한국어)로 가는 길이 없었습니다. GitHub Pages 는 404를
        한 파일로만 주므로 3개 언어 블록을 모두 넣고 주소 앞부분
        (/ko/·/zh-hant/)으로 골라 보여 줍니다. 기본값은 기본 언어이며,
        스크립트가 없어도 링크는 그대로 동작합니다.
        """
        lang = self.default_lang
        popular = [slug for slug in POPULAR_GAMES if slug in EXTRA_APPS] + ["codes"]
        blocks = []
        for block_lang in self.languages:
            chips = "".join(
                f'<li><a href="{self.extra_app_href(slug)}">'
                f'{esc(self.app_label(slug, block_lang))}'
                f'{" (KO)" if block_lang != "ko" else ""}</a></li>'
                for slug in popular)
            game_links = "".join(
                f'<li><a href="{self.url(block_lang, game, "home")}">'
                f'{esc(game.title(block_lang))}</a></li>' for game in self.games)
            hidden = "" if block_lang == lang else " hidden"
            blocks.append(f"""
    <div data-notfound-lang="{esc(block_lang)}" data-notfound-title="{esc(self.P.get("notfound.title", block_lang))}"{hidden}>
      <p>{esc(self.P.get("notfound.sub", block_lang))}</p>
      <p style="margin-top:1.5rem"><a class="btn btn--primary" href="{self.url(block_lang, None, "hub")}">{esc(self.P.get("notfound.cta", block_lang))}</a></p>
      <p class="notfound-label">{esc(self.P.get("hub.popular.title", block_lang))}</p>
      <ul class="notfound-games">{chips}</ul>
      <p class="notfound-label">{esc(self.P.get("guides.title", block_lang))} · {esc(self.P.get("notfound.games", block_lang))}</p>
      <ul class="notfound-games"><li><a href="{self.static_url(block_lang, "guides")}">{esc(self.P.get("guides.title", block_lang))}</a></li>{game_links}</ul>
    </div>""")
        body = f"""
<div class="center-page">
  <div class="wrap">
    <p class="eyebrow">404</p>
    <h1 data-notfound-heading>{esc(self.P.get("notfound.title", lang))}</h1>{''.join(blocks)}
  </div>
</div>
<script>
(function () {{
  var path = location.pathname;
  var lang = path.indexOf("{self.base_path}/ko/") === 0 ? "ko"
    : path.indexOf("{self.base_path}/zh-hant/") === 0 ? "zh-Hant" : "{lang}";
  var blocks = document.querySelectorAll("[data-notfound-lang]");
  for (var i = 0; i < blocks.length; i++) {{
    var show = blocks[i].getAttribute("data-notfound-lang") === lang;
    blocks[i].hidden = !show;
    if (show) {{
      var heading = document.querySelector("[data-notfound-heading]");
      if (heading) heading.textContent = blocks[i].getAttribute("data-notfound-title");
    }}
  }}
  document.documentElement.lang = lang === "zh-Hant" ? "zh-Hant" : lang;
}})();
</script>"""
        jsonld = {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": self.P.get("notfound.title", lang),
            "description": self.P.get("notfound.sub", lang),
        }
        self.write("404.html", self.render_page(
            lang=lang, game=None, page="hub", title=f"404 · {self.site_name}",
            description=self.P.get("notfound.sub", lang), body=body, jsonld=jsonld, noindex=True))

    def build_headers(self) -> None:
        self.write("_headers", (
            "/assets/data/*\n  Cache-Control: public, max-age=300\n"
            "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
            "/*\n  X-Content-Type-Options: nosniff\n"
            "  Referrer-Policy: strict-origin-when-cross-origin\n"
            "  X-Frame-Options: SAMEORIGIN\n"
        ))

    def app_search_entries(self, slug: str, lang: str) -> list[dict]:
        """독립 허브 한 개의 검색 항목 — 게임 한 건 + 하위 탭/도구 전부.

        허브 자체는 한국어 화면이라 언어별로 같은 주소를 넣고 titles 만 번역합니다.
        (영문 검색어로도 들어갈 수 있게 하는 것이 목적입니다.)
        """
        meta = self.app_meta(slug)
        name = self.app_label(slug, lang)
        name_en = self.app_name_en(slug)
        url = self.extra_app_href(slug)
        cover = self.cover_url(slug)
        color = self.app_accent(slug)
        genre = self.genre_of.get(slug, "")
        nav_label = self.P.get(EXTRA_APPS[slug].get("label_key", f"nav.{slug}"), lang)
        aliases = [str(a) for a in (meta.get("aliases") or [])]
        card_key = f"hub.{slug}.card"
        summary = self.P.get(card_key, lang) if self.P.has(card_key) else ""
        state_text = self.app_state_text(slug, lang)
        entries = [{
            "kind": "game", "cat": "game", "slug": slug, "title": name,
            "sub": summary or state_text,
            "url": url,
            "badge": self.P.get("search.cat.game", lang),
            "img": cover, "color": color, "genre": genre, "ui": "ko",
            "related_badge": self.P.get("search.cat.related", lang),
            "state": state_text,
            # 069-A: 검색 결과 신선도 칩 재료(실제 갱신일만).
            "updated": str(meta.get("updated") or "")[:10],
            "keys": dedupe_keys(" ".join(filter(None, [name, name_en, nav_label, slug, "hub", "허브"] + aliases))),
        }]
        for tool in meta.get("tools") or []:
            title = tr(tool.get("label"), lang)
            if not title:
                continue
            href = str(tool.get("href") or "")
            if not href.startswith("#"):
                continue
            cat = str(tool.get("cat") or "tool")
            entries.append({
                "kind": "tool", "cat": cat, "slug": slug, "title": title,
                "sub": name,
                "url": url + href,
                "badge": self.P.get(f"search.cat.{cat}", lang),
                "updated": str(meta.get("updated") or "")[:10],
                "img": cover, "color": color, "genre": genre, "ui": "ko",
                "keys": dedupe_keys(" ".join(filter(None, [title, name, name_en, slug]
                                                   + aliases
                                                   + [str(a) for a in (tool.get("aliases") or [])]))),
            })
        return entries

    def search_index(self) -> dict:
        entries = []
        for lang in self.languages:
            entries.append({
                "kind": "hub", "cat": "game", "lang": lang, "title": self.site_name,
                "sub": self.P.get("site.tagline", lang), "url": self.url(lang, None, "hub"),
                "badge": self.P.get("search.kind.hub", lang),
                "img": "", "color": "#ff2e63", "genre": "",
                "keys": " ".join(["gmeta", "넥사", self.site_name, "hub", "허브",
                                  "games", "게임 목록", "홈", "home"]),
            })
            for game in self.games:
                aliases = " ".join(GAME_SEARCH_ALIASES.get(game.slug, []))
                cover = self.cover_url(game.slug)
                accent = game.theme_value("accent", "#ff2e63")
                genre = self.genre_of.get(game.slug, "")
                game_state, data_state = self.game_states(game)
                for entry in game.search_entries(lang, self.url, self.t):
                    entry["slug"] = game.slug
                    entry["lang"] = lang
                    entry["img"] = cover
                    entry["color"] = accent
                    entry["genre"] = genre
                    entry["updated"] = str(game.meta.get("updated_at") or "")[:10]
                    entry.setdefault("cat", "game")
                    if entry["kind"] == "game":
                        # 카드·출시 일정과 같은 상태 두 값을 검색 결과 부제로도 보여 줍니다.
                        entry["badge"] = self.P.get(f"search.cat.game", lang)
                        entry["related_badge"] = self.P.get("search.cat.related", lang)
                        entry["state"] = f'{self.P.get("state.game." + game_state, lang)} · '\
                                        f'{self.P.get("state.data." + data_state, lang)}'
                    else:
                        entry["badge"] = self.P.get(f"search.cat.{entry['cat']}", lang) \
                            if entry["cat"] in ("game", "tool", "stats", "guide", "related") \
                            else self.P.get("search.kind.character", lang)
                    if aliases:
                        entry["keys"] = " ".join(filter(None, [entry.get("keys", ""), aliases]))
                    entry["keys"] = dedupe_keys(entry.get("keys", ""))
                    entries.append(entry)
            for slug in EXTRA_APPS:
                for entry in self.app_search_entries(slug, lang):
                    entry["lang"] = lang
                    entries.append(entry)
            for page_id in STATIC_PAGES:
                if page_id == "guides":
                    title = self.P.get("guides.title", lang)
                    sub = self.P.get("guides.sub", lang)
                    keys = " ".join([title, "guide", "guides", "가이드", "指南", "how to", "공략"])
                    cat = "guide"
                else:
                    entry_data = (self.pages_data.get("pages") or {})[page_id]
                    label = f"data/pages.json pages.{page_id}"
                    title = multi(entry_data.get("title"), lang, label)
                    sub = multi(entry_data.get("summary"), lang, label)
                    keys = " ".join([title, page_id, self.site_name])
                    cat = "guide"
                entries.append({
                    "kind": "page", "cat": cat, "lang": lang, "title": title, "sub": sub,
                    "url": self.static_url(lang, page_id),
                    "badge": self.P.get(f"search.cat.{cat}", lang), "keys": dedupe_keys(keys),
                    "img": "", "color": "#8b93a7", "genre": "",
                })
            for guide in self.guides:
                game_name = self.by_slug[guide.game].title(lang) if guide.game else self.site_name
                entries.append({
                    "kind": "guide", "cat": "guide", "slug": guide.game or "", "lang": lang, "title": guide.title(lang),
                    "updated": guide.updated_at,
                    "sub": guide.summary(lang), "url": self.guide_url(lang, guide),
                    "badge": self.P.get("search.cat.guide", lang),
                    "img": self.cover_url(guide.game) if guide.game else "",
                    "color": self.by_slug[guide.game].theme_value("accent", "#ff2e63") if guide.game else "#8b93a7",
                    "genre": self.genre_of.get(guide.game, "") if guide.game else "",
                    "keys": dedupe_keys(" ".join(filter(None, [guide.search_blob(lang), game_name,
                                                              " ".join(guide.tags), "가이드", "guide", "指南"]))),
                })
        return {"generated_at": self.build_date, "build_id": self.build_id, "entries": entries}

    def search_index_url(self) -> str:
        return self.asset_url(f"/assets/data/search-{self.build_id}.json")

    def extra_app_urls(self) -> list[dict]:
        """독립 허브 앱의 주소 목록 (sitemap·검증이 공유)."""
        items = []
        for slug, meta in EXTRA_APPS.items():
            items.append({
                "slug": slug,
                "url": f"{self.base_path}/{slug}/",
                "lang": meta.get("lang", self.default_lang),
                "sitemap": bool(meta.get("sitemap", True)),
            })
        return items

    def extra_app_href(self, slug: str) -> str:
        return f"{self.base_path}/{slug}/"

    def prerender_summary(self, slug: str, lang: str) -> str:
        """독립 허브 초기 HTML 에 넣을 정적 요약+도구 링크 목록(046-A 파일럿).

        data/apps.json 의 tools[] 와 data/i18n.json 의 hub.<slug>.desc/card 를
        단일 소스로 씁니다(JS 전용 도구 목록이 초기 HTML 에도 있게). 허브 JS 는
        이 섹션을 건드리지 않고, 도구 링크는 기존 #tab- 해시 동선을 그대로 타므로
        중복 렌더링 없이 탭 전환이 됩니다. 자료가 없으면 빈 섹션을 내보내지 않고
        빌드를 멈춥니다.
        """
        if slug not in EXTRA_APPS:
            die(f"사전 렌더링: {slug} 는 EXTRA_APPS 에 없는 허브입니다.")
        name = self.app_label(slug, lang)
        desc = ""
        for key in (f"hub.{slug}.desc", f"hub.{slug}.card"):
            if self.P.has(key):
                desc = self.P.get(key, lang)
                break
        meta_bits = [self.P.get(f"hub.{slug}.{part}", lang)
                     for part in ("genre", "release") if self.P.has(f"hub.{slug}.{part}")]
        items = []
        for tool in self.app_meta(slug).get("tools") or []:
            label = tr(tool.get("label"), lang)
            href = str(tool.get("href") or "")
            if not label or not href:
                continue
            if href.startswith("#"):
                href = self.extra_app_href(slug) + href
            elif not href.startswith(("http://", "https://", "/")):
                href = self.extra_app_href(slug) + href.lstrip("/")
            items.append(f'        <li><a href="{esc(href)}">{esc(label)}</a></li>')
        if not desc and not items:
            die(f"site/extra/{slug}/: 사전 렌더링 자료가 없습니다 — "
                f"data/i18n.json hub.{slug}.card 와 data/apps.json tools[] 를 확인하세요.")
        title = tpl(self.P.get("hub.prerender.title", lang), name=name)
        lines = [
            f'<section class="prerender-summary nx-card" data-prerender-summary="{esc(slug)}" '
            f'aria-labelledby="prerender-{esc(slug)}-title">',
            '  <div class="nx-ch">',
            f'    <h2 id="prerender-{esc(slug)}-title">{esc(title)}</h2>',
        ]
        if meta_bits:
            lines.append(f'    <small>{esc(" · ".join(meta_bits))}</small>')
        lines.append('  </div>')
        lines.append('  <div class="nx-cb">')
        if desc:
            lines.append(f'    <p class="prerender-summary-text">{esc(desc)}</p>')
        if items:
            lines.append('    <ul class="nx-linklist">')
            lines.extend(items)
            lines.append('    </ul>')
        lines.append(f'    <noscript><p class="nx-note">'
                     f'{esc(self.P.get("hub.prerender.noscript", lang))}</p></noscript>')
        lines.append('  </div>')
        lines.append('</section>')
        return "\n".join(lines)

    @staticmethod
    def _seo_anchor(slug: str, label: str, lang: str) -> str:
        """062-B: 관련 링크 앵커를 검색어에 가깝게 — '원신'보다 '원신 공략 허브'.

        플랫폼 도구(쿠폰·캘린더 등)는 이름 자체가 설명이라 그대로 둡니다.
        """
        if lang == "ko" and slug not in PLATFORM_TOOLS and not label.endswith("허브"):
            return f"{label} 공략 허브"
        return label

    @staticmethod
    def extra_faq_from_jsonld(text: str) -> list[dict]:
        """독립 허브 원본의 FAQPage JSON-LD 에서 Q&A 를 그대로 뽑습니다(062-B).

        calendar·codes·genshin·silver-palace·starrail·wuwa 는 FAQPage 만 있고
        화면에는 Q&A 가 없어, 구조화 데이터가 화면에 없는 내용을 주장했습니다.
        빌드가 같은 문장을 화면에도 렌더링해 둘을 일치시킵니다(원본 무수정).
        """
        found: list[dict] = []
        seen: set[str] = set()
        for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            nodes = payload.get("@graph") if isinstance(payload, dict) else None
            for node in nodes if isinstance(nodes, list) else [payload]:
                if not isinstance(node, dict) or node.get("@type") != "FAQPage":
                    continue
                for entry in node.get("mainEntity") or []:
                    if not isinstance(entry, dict):
                        continue
                    q = str(entry.get("name") or "").strip()
                    a = str((entry.get("acceptedAnswer") or {}).get("text") or "").strip()
                    if q and a and q not in seen:
                        seen.add(q)
                        found.append({"q": q, "a": a})
        return found

    def extra_seo_links(self, slug: str, lang: str) -> list[tuple[str, str]]:
        """061-A: 독립 허브 하단 내부링크 — 같은 장르 형제 허브 + 쿠폰/가이드/일정.

        장르는 data/genres.json 단일 소스를 따르고, 쿠폰 링크는
        data/seo-related.json codes_for 에 있는 게임에만 붙입니다.
        """
        links: list[tuple[str, str]] = []
        seen = {slug}
        if slug == "codes":
            # 쿠폰 센터에서 각 게임 허브로 — 검색 유입이 게임 페이지로 이어지게.
            for other in self.seo_related.get("codes_for") or []:
                seen.add(other)
                links.append((self.extra_app_href(other),
                              self._seo_anchor(other, self.app_label(other, lang), lang)))
        for group in self.genre_groups:
            slugs = [i["slug"] for i in group["items"] if i["kind"] == "game"]
            if slug not in slugs:
                continue
            for other in slugs:
                if other in seen or len(links) >= 3:
                    continue
                seen.add(other)
                links.append((self.game_href(lang, other),
                              self._seo_anchor(other, self.game_nav_label(lang, other), lang)))
        if slug in (self.seo_related.get("codes_for") or []) and "codes" not in seen:
            links.append((self.extra_app_href("codes"), self.app_label("codes", lang)))
            seen.add("codes")
        for app in ("calendar", "feed"):
            if app not in seen and slug not in PLATFORM_TOOLS:
                links.append((self.extra_app_href(app), self.app_label(app, lang)))
                seen.add(app)
        # 063-A: '가이드'보다 검색어에 가까운 앵커.
        guides_label = ("게임 공략 가이드" if lang == "ko"
                        else self.P.get("nav.guides", lang))
        links.append((self.static_url(lang, "guides"), guides_label))
        return links[:7]

    def extra_seo_block(self, slug: str, lang: str, *, has_faq: bool,
                        visible_faq: list[dict] | None = None) -> str:
        """관련 링크 + 짧은 FAQ. 기존 nx-card 재사용.

        FAQ 는 두 경우만 화면에 냅니다: ①원본 FAQPage 의 Q&A 를 그대로(062-B,
        visible_faq) ②FAQPage 가 없는 허브의 seo-related.json Q&A(061-A).
        """
        items = "".join(
            f'        <li><a href="{esc(href)}">{esc(label)}</a></li>\n'
            for href, label in self.extra_seo_links(slug, lang))
        lines = [
            # 푸터 앞(셸 밖)에 붙으므로 댓글 섹션과 같은 폭으로 맞춥니다(CSS 파일 무수정).
            f'<section class="prerender-summary nx-card" data-seo-related="{esc(slug)}" '
            f'aria-labelledby="seo-related-{esc(slug)}-title" '
            f'style="width:min(var(--nx-shell,1180px),calc(100% - var(--nx-gutter,36px)));'
            f'margin:24px auto 0">',
            '  <div class="nx-ch">',
            f'    <h2 id="seo-related-{esc(slug)}-title">'
            f'{esc(self.seo_related.get("related_title") or "함께 보면 좋아요")}</h2>',
            '  </div>',
            '  <div class="nx-cb">',
            '    <ul class="nx-linklist">',
            items.rstrip("\n"),
            '    </ul>',
        ]
        # 072-F: 허브 데이터 갱신일을 화면에도 — JSON-LD dateModified·
        # sitemap lastmod 와 같은 재료(data/apps.json updated)입니다.
        updated = self._lastmod(str(self.app_meta(slug).get("updated") or ""))
        lines.append(
            f'    <p class="prerender-summary-text">데이터 갱신일 '
            f'<time datetime="{updated}">{updated}</time></p>')
        faq = visible_faq or ([] if has_faq
                              else (self.seo_related.get("faq") or {}).get(slug) or [])
        if faq:
            lines.append(f'    <h3>{esc(self.seo_related.get("faq_title") or "자주 묻는 질문")}</h3>')
            for item in faq:
                lines.append(f'    <details><summary>{esc(item["q"])}</summary>'
                             f'<p class="prerender-summary-text">{esc(item["a"])}</p></details>')
        lines += ['  </div>', '</section>', '']
        return "\n".join(lines)

    def extra_seo_faq_jsonld(self, slug: str) -> str:
        """화면 FAQ 와 같은 문장의 FAQPage JSON-LD(061-A). 자료 없으면 빈 문자열."""
        faq = (self.seo_related.get("faq") or {}).get(slug) or []
        if not faq:
            return ""
        return self.jsonld_tag({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": item["q"],
                 "acceptedAnswer": {"@type": "Answer", "text": item["a"]}}
                for item in faq
            ],
        })

    def extra_seo_inject(self, text: str, slug: str, lang: str) -> str:
        """독립 허브 index 에 관련 링크·FAQ 를 푸터 앞, FAQPage 를 </head> 앞에 넣습니다.

        이미 FAQPage 가 있는 허브는 FAQ 를 중복으로 넣지 않고 링크만 붙입니다.
        원본(site/extra/)은 건드리지 않고 빌드 결과에만 넣습니다(extra_comments 와 같은 방식).
        """
        if 'data-seo-related="' in text:
            return text
        has_faq = '"FAQPage"' in text
        block = self.extra_seo_block(
            slug, lang, has_faq=has_faq,
            visible_faq=self.extra_faq_from_jsonld(text) if has_faq else None)
        match = re.search(r"^([ \t]*)<footer\b[^>]*>", text, re.M)
        if match:
            indent = match.group(1)
            if indent:
                block = "\n".join(indent + line if line.strip() else line
                                  for line in block.split("\n"))
            text = text[:match.start()] + block + text[match.start():]
        else:
            close = text.rfind("</body>")
            if close == -1:
                return text
            text = text[:close] + block + text[close:]
        if not has_faq:
            tag = self.extra_seo_faq_jsonld(slug)
            if tag and "</head>" in text:
                text = text.replace("</head>", tag + "\n</head>", 1)
        return text

    def extra_social_meta(self, text: str, slug: str = "") -> str:
        """066-G: 독립 허브에 twitter:title/description 이 없으면 og 값으로 채웁니다.

        본체 템플릿(base.html)은 둘 다 내보내지만 site/extra/ 허브 14종은
        twitter:card/image만 있어 공유 카드 제목·설명이 비어 보일 수 있습니다.
        원본은 건드리지 않고 빌드 결과에만 넣으며, 이미 있으면 그대로 둡니다.
        """
        if 'property="og:' not in text:
            return text
        # 073-F: 독립 허브 공유 이미지를 공용 한 장에서 타이틀별 카드로
        # 바꿉니다(원본 무수정, 빌드 결과만). 자리표시자 형태를 유지해
        # 뒤의 {{ORIGIN}}/{{BASE}} 치환이 그대로 동작합니다.
        card = self.og_image_path(slug) if slug else ""
        has_card = bool(card) and card != self.og_image_path()
        if has_card:
            card_ref = "{{ORIGIN}}{{BASE}}" + card
            text = re.sub(
                r'(<meta (?:property="og:image"|name="twitter:image") content=")[^"]*(")',
                lambda m: m.group(1) + card_ref + m.group(2), text)
            text = text.replace(
                '<meta property="og:image:type" content="image/png">',
                '<meta property="og:image:type" content="image/jpeg">')
        additions = []
        # 069-A: 본체(base.html)와 같은 미리보기 허용·이미지 메타를 독립 허브에도.
        if 'name="robots"' not in text:
            additions.append(
                '<meta name="robots" content="index,follow,max-image-preview:large,'
                'max-snippet:-1,max-video-preview:-1">')
        if 'property="og:image"' in text and 'property="og:image:type"' not in text:
            additions.append('<meta property="og:image:type" content="'
                             + ("image/jpeg" if has_card else "image/png") + '">')
        # 070-F: 본체(base.html)와 같은 OG 이미지 크기·대체텍스트, RSS·manifest
        # 발견 링크를 독립 허브에도 채웁니다(원본 site/extra/ 는 건드리지 않음).
        if 'property="og:image"' in text and 'property="og:image:width"' not in text:
            additions.append('<meta property="og:image:width" content="1200">')
            additions.append('<meta property="og:image:height" content="630">')
        # 071-F: alt 는 사이트명이 아니라 페이지 제목 — 전 페이지 alt 가
        # "NEXA" 하나면 공유 카드·이미지 검색에서 페이지 구분이 안 됩니다.
        og_title_m = re.search(r'<meta property="og:title" content="([^"]*)"', text)
        title_m = re.search(r"<title>([^<]+)</title>", text)
        share_alt = (og_title_m.group(1) if og_title_m
                     else esc(title_m.group(1).strip()) if title_m else "NEXA")
        if 'property="og:image"' in text and 'property="og:image:alt"' not in text:
            additions.append(f'<meta property="og:image:alt" content="{share_alt}">')
        else:
            text = text.replace(
                '<meta property="og:image:alt" content="NEXA">',
                f'<meta property="og:image:alt" content="{share_alt}">')
        # 073-F: 허브 언어판 RSS 를 가리킵니다(한국어 허브 → /ko/feed.xml).
        hub_lang = EXTRA_APPS.get(slug, {}).get("lang", "ko") if slug else "ko"
        if 'application/rss+xml' not in text:
            additions.append(
                f'<link rel="alternate" type="application/rss+xml" title="NEXA" '
                f'href="{self.rss_url(hub_lang)}">')
        else:
            text = re.sub(
                r'(<link rel="alternate" type="application/rss\+xml"[^>]*href=")[^"]*(")',
                lambda m: m.group(1) + self.rss_url(hub_lang) + m.group(2), text)
        if 'rel="manifest"' not in text:
            additions.append(
                f'<link rel="manifest" href="{self.base_path}/manifest.webmanifest">')
        if 'name="twitter:image:alt"' not in text:
            additions.append(f'<meta name="twitter:image:alt" content="{share_alt}">')
        else:
            text = text.replace(
                '<meta name="twitter:image:alt" content="NEXA">',
                f'<meta name="twitter:image:alt" content="{share_alt}">')
        # 071-F: 독립 허브 설명도 본체와 같은 160자 상한(문장 경계 절단).
        # description·og·twitter 셋을 함께 맞춰 스니펫이 갈라지지 않게 합니다.
        def _cap_desc(match: re.Match) -> str:
            raw = html.unescape(match.group(2))
            return match.group(1) + esc(self.meta_description(raw)) + '"'
        text = re.sub(
            r'(<meta (?:name="description"|property="og:description"|'
            r'name="twitter:description") content=")([^"]*)"',
            _cap_desc, text)
        if 'property="og:locale:alternate"' not in text:
            additions.append('<meta property="og:locale:alternate" content="en_US">')
            additions.append('<meta property="og:locale:alternate" content="zh_TW">')
        for twitter_name, og_name in (("twitter:title", "og:title"),
                                      ("twitter:description", "og:description")):
            if f'name="{twitter_name}"' in text:
                continue
            match = re.search(
                rf'<meta property="{og_name}" content="([^"]*)"', text)
            if match:
                additions.append(
                    f'<meta name="{twitter_name}" content="{match.group(1)}">')
        if "</head>" not in text:
            return text
        if not additions:
            return text  # alt 교체·설명 절단만 반영된 경우
        return text.replace("</head>", "\n".join(additions) + "\n</head>", 1)

    def extra_date_modified(self, text: str, slug: str) -> str:
        """072-F: 독립 허브 WebApplication JSON-LD 에 dateModified 를 채웁니다.

        재료는 sitemap lastmod 와 같은 data/apps.json updated 입니다.
        허브 14종 모두 이 값이 없어, 검색엔진이 보는 신선도 신호가
        sitemap 에만 있고 페이지 자체에는 없었습니다. 이미 있으면
        원본 값을 존중하고, 원본 파일은 건드리지 않습니다.
        """
        updated = self._lastmod(str(self.app_meta(slug).get("updated") or ""))

        def fill(match: re.Match) -> str:
            try:
                payload = json.loads(match.group(1))
            except ValueError:
                return match.group(0)
            nodes = payload.get("@graph") if isinstance(payload, dict) else None
            changed = False
            for node in nodes if isinstance(nodes, list) else [payload]:
                if (isinstance(node, dict)
                        and node.get("@type") == "WebApplication"
                        and "dateModified" not in node):
                    node["dateModified"] = updated
                    changed = True
            if not changed:
                return match.group(0)
            data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            return f'<script type="application/ld+json">{data}</script>'

        return re.sub(r'<script type="application/ld\+json">(.*?)</script>',
                      fill, text, flags=re.S)

    def extra_comments(self, text: str, lang: str) -> str:
        """독립 허브 HTML 의 최상위 <footer> 직전에 giscus 댓글 카드를 넣습니다.

        site/extra/ 허버는 공통 템플릿을 쓰지 않으므로 바디 끝(푸터 앞)에 한 번만 붙입니다.
        이미 들어 있으면(다시 빌드해도) 건드리지 않습니다.
        """
        if 'class="nx-comments"' in text or "giscus.app/client.js" in text:
            return text
        match = re.search(r"^([ \t]*)<footer\b[^>]*>", text, re.M)
        if match:
            indent = match.group(1)
            block = self.comments_section(lang, heading_id="nx-comments-title")
            if indent:
                block = "\n".join(indent + line if line.strip() else line for line in block.split("\n"))
            return text[:match.start()] + block + text[match.start():]
        close = text.rfind("</body>")
        if close == -1:
            return text
        return text[:close] + self.comments_section(lang, heading_id="nx-comments-title") + text[close:]

    def unify_brand_assets(self, text: str) -> str:
        """독립 허브 HTML 의 글자 로고·OG 주소를 NEXA 독자 심볼로 바꿉니다.

        site/extra/ 파일은 다른 작업이 함께 쓰므로 직접 고치지 않습니다.
        여기서 바꾸는 것은 빌드 결과(dist/)뿐입니다.
        """
        text = text.replace(BRAND_MARK_OLD, BRAND_MARK_NEW)
        text = text.replace(ICON_LINK_OLD, ICON_LINK_NEW)
        # OG 대표 이미지 — 옛 주소(og.png)를 쓰는 허브도 새 공용 이미지를 가리키게 합니다.
        for old in (f"{{{{BASE}}}}{OG_IMAGE_LEGACY_ALIAS}", f"{{{{ORIGIN}}}}{{{{BASE}}}}{OG_IMAGE_LEGACY_ALIAS}"):
            text = text.replace(old, old.replace(OG_IMAGE_LEGACY_ALIAS, OG_IMAGE_DEFAULT))
        return text

    def build_extra(self) -> int:
        """site/extra/ 아래 파일을 dist/ 루트로 복사하고 자리표시자를 치환합니다.

        {{NAV}} 는 이 사이트의 nav() 결과로 바뀝니다 — 독립 허브도 본체와 같은
        게임 드롭다운·현재 페이지 표시를 쓰도록 마크업을 한 곳에서 내려 줍니다.
        index.html 에는 같은 이유로 giscus 댓글 카드도 빌드가 직접 붙입니다.
        """
        if not EXTRA_DIR.exists():
            return 0
        count = 0
        # EXTRA_APPS 에 아직 등록되지 않은 폴더(다른 작업이 만드는 중인 허브)는 경고만 남기고 건너뜁니다.
        # 등록하면 다음 빌드부터 자동으로 dist/ 루트에 올라갑니다.
        skipped: set[str] = set()
        prerender_skipped: list[str] = []
        for path in sorted(EXTRA_DIR.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(EXTRA_DIR).as_posix()
            top = rel.split("/")[0] if "/" in rel else ""
            if top not in EXTRA_APPS:
                if top not in skipped:
                    print(f"[build] 안내: site/extra/{top}/ 는 EXTRA_APPS 에 없어 건너뜁니다 — 등록하면 함께 배포됩니다.")
                    skipped.add(top)
                continue
            text = path.read_text(encoding="utf-8")
            lang = self.default_lang
            if "{{NAV}}" in text:
                slug = rel.split("/")[0]
                lang = EXTRA_APPS[slug].get("lang", self.default_lang)
                text = text.replace("{{NAV}}", self.nav(lang, slug, None))
            # 독립 허브의 상단 로고·파비콘·OG 이미지를 본체와 같은 NEXA 심볼로 맞춥니다.
            # (site/extra/ 원본은 건드리지 않고, 빌드 결과만 바꿉니다.)
            text = self.unify_brand_assets(text)
            # 정적 사전 렌더링(046-A): 자리표시자를 둔 허브만 요약 섹션으로 치환하고,
            # 없는 허브 index 는 건너뛴 목록으로 로그에 남깁니다(점진 적용).
            if PRERENDER_PLACEHOLDER in text:
                if text.count(PRERENDER_PLACEHOLDER) != 1:
                    die(f"site/extra/{rel}: {PRERENDER_PLACEHOLDER} 가 "
                        f"{text.count(PRERENDER_PLACEHOLDER)}개입니다 — 1개만 두세요.")
                slug = rel.split("/")[0]
                lang = EXTRA_APPS[slug].get("lang", self.default_lang)
                text = text.replace(PRERENDER_PLACEHOLDER, self.prerender_summary(slug, lang))
            elif rel == f"{top}/index.html":
                prerender_skipped.append(top)
            if rel == f"{top}/index.html":
                lang = EXTRA_APPS.get(top, {}).get("lang", lang)
                text = self.extra_social_meta(text, top)
                text = self.extra_date_modified(text, top)
                text = self.extra_seo_inject(text, top, lang)
            if rel.endswith(".html"):
                lang = EXTRA_APPS.get(rel.split("/")[0], {}).get("lang", lang)
                text = self.extra_comments(text, lang)
                text = self.extra_oneflow(text, rel.split("/")[0], lang)
            text = (text.replace("{{ORIGIN}}", self.origin)
                        .replace("{{BASE}}", self.base_path)
                        .replace("{{SITE_NAME}}", self.site_name)
                        .replace("{{BUILD_DATE}}", self.build_date)
                        .replace("{{BUILD_ID}}", self.build_id))
            leftover = re.findall(r"\{\{[A-Za-z_]+\}\}", text)
            if leftover:
                die(f"site/extra/{rel}: 치환되지 않은 자리표시자 {', '.join(sorted(set(leftover)))}")
            if PRERENDER_PLACEHOLDER in text:
                die(f"site/extra/{rel}: 치환되지 않은 {PRERENDER_PLACEHOLDER} 가 남아 있습니다.")
            self.write(rel, text)
            count += 1
        if prerender_skipped:
            print(f"[build] 안내: 사전 렌더링 자리표시자 없음(건너뜀): {', '.join(prerender_skipped)}")
        return count

    def build_search_index(self) -> None:
        path = self.search_index_url()
        if self.base_path and path.startswith(self.base_path):
            path = path[len(self.base_path):]
        self.write(path.lstrip("/"),
                   json.dumps(self.search_index(), ensure_ascii=False, separators=(",", ":")))

    def copy_static(self) -> int:
        src = SITE / "static"
        dst = DIST / "assets"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        # 073-F: 공유 카드·PWA 아이콘은 base64 번들(scripts/share_assets_data.py)에서 풉니다.
        try:
            import share_assets_data as _share
            for _rel, _b64 in _share.ASSETS.items():
                _out = dst / _rel
                _out.parent.mkdir(parents=True, exist_ok=True)
                _out.write_bytes(base64.b64decode(_b64))
        except Exception:
            pass
        self.write_og_alias(dst)
        # 게임 자료 SSOT(data/game-data/)를 assets/ 아래 번들로 만듭니다(B-2).
        # copy_static 이 assets/ 를 통째로 지우므로 반드시 그 뒤에 씁니다.
        game_data.write_bundles(DIST)
        return sum(1 for p in dst.rglob("*") if p.is_file())

    def write_og_alias(self, dst: Path) -> None:
        """옛 OG 주소(/assets/img/og.png)로 이미 공유된 링크가 404 가 되지 않게 별칭을 둡니다."""
        canonical = dst / OG_IMAGE_DEFAULT.lstrip("/").removeprefix("assets/")
        alias = dst / OG_IMAGE_LEGACY_ALIAS.lstrip("/").removeprefix("assets/")
        if canonical.exists() and not alias.exists():
            shutil.copyfile(canonical, alias)


# --------------------------------------------------------------------------- #
# 계산기 수식 (site/static/js/calculator.js 와 동일)
# --------------------------------------------------------------------------- #
def compute_stats(*, base: float, pellets: int = 1, rpm: float, crit_rate: float,
                  crit_mult: float, defense: float, k: float, resistance: float,
                  hp: float) -> dict:
    dmg = float(base) * int(pellets or 1)
    crit_factor = 1 + float(crit_rate) * (float(crit_mult) - 1)
    mitigation = float(defense) / (float(defense) + float(k)) if (float(defense) + float(k)) else 0.0
    non_crit_dps = dmg * (float(rpm) / 60)
    expected_dps = non_crit_dps * crit_factor
    mult = (1 - mitigation) * (1 - float(resistance))
    eff_per_shot = dmg * crit_factor * mult
    eff_dps = expected_dps * mult
    ttk = hp / eff_dps if eff_dps > 0 else None
    shots = math.ceil(hp / eff_per_shot) if eff_per_shot > 0 else None
    return {"mitigation": mitigation, "non_crit_dps": non_crit_dps, "expected_dps": expected_dps,
            "eff_dps": eff_dps, "ttk": ttk, "shots": shots}


# --------------------------------------------------------------------------- #
# 진입점
# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="NEXA 멀티게임 정적 사이트 빌드")
    parser.add_argument("--clean", action="store_true", help="dist/를 지우고 새로 만듭니다")
    parser.add_argument("--origin", default=None, help="사이트 주소 (config.json의 site_origin 덮어쓰기)")
    parser.add_argument("--base-path", default=None,
                        help="서브패스 배포용 경로 (예: /Partner). 환경변수 SITE_BASE_PATH 보다 우선합니다")
    args = parser.parse_args()

    config = load_json(ROOT / "config.json")
    origin = args.origin or os.environ.get("SITE_ORIGIN") or config.get("site_origin") or ""
    if not origin:
        die("config.json의 site_origin을 채워 주세요.")
    if origin.endswith("/"):
        origin = origin.rstrip("/")

    site = Site(origin, args.base_path)
    site.validate()

    if args.clean and DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True, exist_ok=True)

    pages = site.build_pages()
    static_pages = site.build_static_pages()
    site.build_root()
    shortcuts = site.build_game_shortcuts()
    site.build_sitemap()
    site.build_robots()
    site.build_feed()
    site.build_manifest()
    site.build_404()
    site.build_headers()
    site.build_ads_txt()
    site.build_nojekyll()
    verification_file = site.build_google_verification_file()
    assets = site.copy_static()
    extra = site.build_extra()
    site.build_search_index()

    files = sum(1 for p in DIST.rglob("*") if p.is_file())
    print(f"[build] 완료 — 콘텐츠 페이지 {pages}개 (게임 {len(site.games)} × 언어 {len(site.languages)}), "
          f"가이드·정책 페이지 {static_pages}개 (가이드 {len(site.guides)}편 × 언어 {len(site.languages)} + 정책 5종), "
          f"바로가기 {shortcuts}개, 독립 허브 {extra}개 파일, 파일 {files}개, 에셋 {assets}개 → dist/")
    print(f"[build] 기준 주소 {site.origin}{site.base_path or '/'} · build id {site.build_id} · {site.build_date}")
    if verification_file:
        print(f"[build]   · /{verification_file} — 검색엔진 소유확인 파일 (Google Search Console)")
    for app in site.extra_app_urls():
        print(f"[build]   · {app['url']} — site/extra/{app['slug']}/ ({app['lang']})")
    for game in site.games:
        print(f"[build]   · /{{lang}}/{game.slug}/ — {game.status}, 모듈 {', '.join(game.modules_active())}")
    for guide in site.guides:
        print(f"[build]   · /{{lang}}/guides/{guide.slug}/ — {guide.published_at}, "
              f"게임 {guide.game or '플랫폼'}")
    for warning in site.warnings:
        print(f"[build] 경고: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
