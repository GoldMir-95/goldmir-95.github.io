#!/usr/bin/env python3
"""094-A 쿠폰 전용 리딤 코드 페이지 — /codes/genshin/ · /codes/wuwa/ · /codes/starrail/

진입점
-----
    from coupon_pages import register_coupon_pages
    register_coupon_pages(site)      # build.py main()에서 site 초기화·DIST 준비 뒤 1회

`register_coupon_pages(site)` 하나로 렌더링·검색 색인·사이트맵·허브 내부링크를 모두 등록합니다.

  · 코드 원본: site/static/js/nexa-shared-data.js (ACTIVE·EXPIRED·GAMES·VERIFIED_AT)만 읽습니다.
    페이지 전용 코드 목록을 새로 복사·보관하지 않습니다.
  · 초기 HTML: 점검 시각(VERIFIED_AT, 2027-01-01 03:00 KST) 기준으로 유효(공식 확인) /
    미확인(미검증·만료 확인 중·사용 성공 제보) / 만료를 나눠 정적으로 렌더합니다.
    화면(브라우저)에서는 같은 공용 규칙(NEXA_CODES)으로 지금 시각 기준 재판정합니다.
  · 빌드 시 등록:
      - dist/codes/<game>/index.html   (고유 H1·title·description·canonical·OG·JSON-LD)
      - sitemap.xml                    (lastmod=VERIFIED_DATE, hreflang ko+x-default)
      - 검색 색인(site.search_index)   (kind=tool, cat=tool, slug=codes)
      - dist/codes/index.html           <!--CP:GAME-LINKS--> 자리표시자를 게임별 링크 카드로 치환
  · 모듈 내부 오류는 잡지 않고 그대로 올립니다(데이터 검증 실패·템플릿 자리표시자 누락·sitemap 부재).

연결 지점(뮤즈 담당 공통 파일)
-----------------------------
  build.py main(): `site = Site(...)`, `site.validate()`, `--clean` 뒤 `DIST` 준비 뒤,
                   `site.build_pages()` 전에 위 진입점을 1회 호출합니다.
  check_build.py check_sitemap(): 기대 개수에 이 모듈의 순수 함수
                   `coupon_page_records(site)`가 돌려주는 3개 URL을 더하고
                   파일 존재·hreflang(ko, x-default)·lastmod=updated 를 확인합니다.
  (자세한 내용은 PR 본문과 `tests/094a/` 를 참고.)
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
TEMPLATE = ROOT / "site" / "templates" / "coupon-page.html"
KST = timezone(timedelta(hours=9))
STALE_DAYS = 7
COUPON_GAMES = ("genshin", "wuwa", "starrail")
CODES_HUB_URL = "/codes/"
HUB_LINK_SENTINEL = "<!--CP:GAME-LINKS-->"

# 279-A: 검색 스니펫(meta description) '표시 폭' 상한 — 전각(한글·한자·가나)=2, 그 밖=1.
#   277-A SEO 감사 기준(설명 <= 200폭) 안에서 20폭 여유를 둔 180폭이 목표입니다.
#   desc_tpl 세 문장이 168~178폭으로 스스로 끝나고, 코드 개수가 늘어 넘칠 때만
#   _fit_desc_width 가 문장 경계에서 자릅니다(278-A build.py 표시 폭 규칙과 같은 눈금).
DESC_DISPLAY_MAX = 180
DESC_DISPLAY_MIN = 80
_DESC_SENTENCE_END = ".!?…。！？"
_DESC_SENTENCE_CLOSE = "”’\"'」』】）)]"
_DESC_TERMINAL = (".", "!", "?", "…", "。", "！", "？", "”", "’", "\"", "'", "」", "』", "】", ")", "）", "]")
_DESC_TRAILING_TRIM = ",;:·—–-、/"


def _display_width(text: str) -> int:
    """279-A: 검색 스니펫 표시 폭 — 전각(CJK·한글) 2, 영문·숫자·기호 1."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _fit_desc_width(text: str, limit: int = DESC_DISPLAY_MAX) -> str:
    """279-A: 설명이 표시 폭 limit 을 넘으면 문장 경계에서 자릅니다(말줄임 … 금지).

    · 상한 안에 들어오는 마지막 '종결부호(+닫는 괄호·따옴표)' 뒤에서 자릅니다.
    · 그 문장이 80폭 미만이면 단어 경계에서 자르고 종결부호(.)로 마감합니다.
    """
    text = " ".join(str(text).split())
    if _display_width(text) <= limit:
        return text
    n = len(text)
    best_end, best_width = 0, 0
    i = 0
    while i < n:
        ch = text[i]
        if ch in _DESC_SENTENCE_END:
            j = i + 1
            while j < n and text[j] in _DESC_SENTENCE_CLOSE:
                j += 1
            if j >= n or text[j].isspace() or ch in "。！？":
                end_w = _display_width(text[:j])
                if end_w <= limit:
                    best_end, best_width = j, end_w
                else:
                    break  # 표시 폭은 뒤로 갈수록 커지므로 이후 문장 끝은 모두 상한 초과
            i = j
            continue
        i += 1
    if best_end and best_width >= DESC_DISPLAY_MIN:
        return text[:best_end]
    # 문장 경계가 없거나 너무 짧음: 단어 경계에서 자르고 종결부호로 마감합니다.
    budget = limit - 1
    cut, acc = 0, 0
    for m in re.finditer(r"\S+", text):
        w = _display_width(m.group(0))
        if acc + w > budget:
            break
        acc += w
        cut = m.end()
        if cut < n:
            acc += 1  # 공백 1폭
    if cut <= 0:
        # 띄어쓰기 없는 한자·가나 문장: 글자 경계로 예산을 채웁니다.
        for idx, ch in enumerate(text):
            cw = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
            if acc + cw > budget:
                break
            acc += cw
            cut = idx + 1
        if cut <= 0:
            cut = 1
    seg = text[:cut].rstrip().rstrip(_DESC_TRAILING_TRIM).rstrip()
    if not seg:
        seg = text[:cut]
    if not seg.endswith(_DESC_TERMINAL):
        seg += "."
    return seg


# 208-A: 표시 문구의 독립 단어 NEXA 를 config.json site_name 으로 치환합니다.
# NEXA_CODES · nexa:codes:used · nexa-*.png 같은 내부 식별자는 단어 경계 규칙으로 건드리지 않습니다.
_BRAND_WORD_RE = re.compile(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])")


def _brandify(text: str, site_name: str) -> str:
    """표시용 독립 단어 NEXA 를 사이트명으로 바꿉니다(site_name 이 NEXA 면 무변경)."""
    if not site_name or site_name == "NEXA":
        return text
    return _BRAND_WORD_RE.sub(site_name, text)

STATE_LABELS = {
    "official_active": "공식 확인",
    "user_reported_success": "사용 성공 제보",
    "unverified": "미검증",
    "verifying_expiry": "만료 확인 중",
    "expired": "만료",
}
STATE_DESCRIPTIONS = {
    "official_active": "공식 공지에서 확인했고 만료 기한 전인 코드",
    "user_reported_success": "공식 발표는 없지만 사용 성공 사례가 보고된 코드",
    "unverified": "출처는 있으나 공식 확인이나 사용 성공 확인이 없는 코드",
    "verifying_expiry": "일부 사용자 오류 제보가 있어 만료 여부를 확인 중인 코드",
    "expired": "만료된 코드",
}
STATE_RANK = {
    "official_active": 0, "user_reported_success": 1, "verifying_expiry": 2,
    "unverified": 3, "expired": 4,
}

# --------------------------------------------------------------------------- #
# 게임별 페이지 문구 (정적). 개수·기준 시각은 데이터에서 채웁니다.
# --------------------------------------------------------------------------- #
PAGE_CONFIG = {
    "genshin": {
        "game_label": "원신",
        "hub": "genshin",
        "title": "원신 리딤 코드 목록 — 유효 코드 복사·공식 교환 바로가기 | NEXA",
        "desc_tpl": (
            "원신 리딤 코드를 {date} 기준 공식 확인 {valid}개·미확인 {unconf}개·만료 {expired}개로 정리했습니다. "
            "코드를 눌러 복사하고 ‘바로 교환 ↗’으로 공식 교환 페이지를 열어 리딤 확인만 누르세요."
        ),
        "lede_tpl": (
            "지금 쓸 수 있는 원신 리딤 코드를 복사하고 공식 교환 페이지로 바로 이동하세요. "
            "{verified} 점검 기준이며, 화면에서는 지금 시각으로 유효 여부를 다시 판정합니다."
        ),
        "official_link": "https://genshin.hoyoverse.com/ko/gift",
        "official_label": "원신 공식 교환 페이지",
        "official_note": "공식 교환 페이지에서 호요버스 계정으로 로그인해 서버를 고른 뒤 코드를 입력합니다. 계정당 1회 · 우편 30일 보관.",
        "guide": [
            "<b>공식 교환 페이지</b>(genshin.hoyoverse.com/ko/gift)에서 원신과 연결된 호요버스 계정으로 로그인합니다.",
            "서버를 고릅니다. 한국에서 하는 계정은 대부분 <b>Asia</b>입니다.",
            "코드를 누르면 복사되고, <b>‘바로 교환 ↗’</b>을 누르면 코드가 자동으로 채워진 공식 페이지가 열립니다. 서버를 확인하고 <b>‘리딤 확인’</b>만 누르세요.",
            "게임에 접속해 우편함에서 받습니다(30일 보관). 상시 코드 GENSHINGIFT는 모험 등급 2 이상, 이벤트 코드는 보통 모험 등급 10 이상이 조건이고 계정당 1회입니다.",
        ],
        "guide_foot": (
            '공식 교환처: <a href="https://genshin.hoyoverse.com/ko/gift" target="_blank" rel="noopener nofollow">genshin.hoyoverse.com/ko/gift</a>'
            " · 모험 등급 2~10 이상 · 우편 30일 보관 · 계정당 1회"
        ),
        "notes": [
            ("확인일", "카드의 ‘기준일’은 코드 메모에 적힌 마지막 공식 게시·확인 날짜이고, 메모에 날짜가 없으면 페이지 전체 점검 시각({verified})을 씁니다. 기준일에서 7일이 지나면 ‘확인 필요’로 표시하고, 데이터에 있는 공식 도메인 URL만 ‘공식 링크’로 연결합니다(없으면 ‘공식 링크 없음(확인 필요)’)."),
            ("지역·서버", "원신은 공식 교환 페이지에서 서버를 선택합니다(한국 플레이어는 보통 Asia). 지역 제한은 출처에 표기된 경우에만 카드에 적고, 표기가 없으면 카드에 ‘지역 제한 표기 없음’이라고 표시합니다."),
            ("만료 시간대", "표시 시각은 모두 한국 시간(KST, UTC+9)입니다. 호요버스 공지 원문이 UTC+8 기준인 코드는 한국 시간으로 바꿔 적었습니다(예: 1월 15일 23:59 UTC+8 → 2027-01-16 00:59 KST). 날짜만 공지된 코드는 시각을 만들지 않고 ‘시각 미공지’로 둡니다."),
            ("상태 구분", "공식 공지에서 확인했고 기한 내인 코드만 ‘유효 코드(공식 확인)’로 셉니다. 사용 성공 제보·미검증·만료 확인 중은 ‘미확인 코드’, 기한이 지난 코드는 ‘만료 코드’로 따로 보여 줍니다. 화면을 열 때·탭으로 돌아올 때·기한이 지나는 순간마다 지금 시각으로 다시 판정합니다."),
        ],
        "faq": [
            ("원신 리딤 코드는 어디에 입력하나요?",
             "공식 교환 페이지(genshin.hoyoverse.com/ko/gift)에서 원신과 연결된 호요버스 계정으로 로그인해 서버를 고른 뒤 코드를 입력하거나, 게임 안 설정 → 계정 → 교환 코드에서 입력합니다. 이 페이지에서 ‘바로 교환 ↗’을 누르면 코드가 자동으로 채워진 공식 교환 페이지가 열려 ‘리딤 확인’만 누르면 됩니다."),
            ("원신 리딤 코드 만료 시각은 어느 시간대인가요?",
             "이 페이지의 모든 만료 시각은 한국 시간(KST, UTC+9)입니다. 호요버스 공지 원문이 UTC+8 기준인 코드는 한국 시간으로 바꿔 적었습니다(예: 공지 원문 2027년 1월 15일 23:59 UTC+8 → 2027-01-16 00:59 KST). 날짜만 공지된 코드는 시각을 만들지 않고 ‘시각 미공지’로 표시합니다."),
            ("미확인 코드는 왜 유효 코드와 따로 표시하나요?",
             "공식 공지나 사용 성공 확인이 없거나 사용자 오류 제보가 있어 만료 여부가 갈리는 원신 코드입니다. 출처는 있지만 공식 확인이 없으므로 유효 코드 수와 미사용 집계에 넣지 않고 ‘미확인’으로 따로 보여 줍니다. 만료일이 적히지 않은 코드에 임의로 유효 기간을 붙이지 않습니다."),
            ("원신 리딤 코드 복사가 안 되면 어떻게 하나요?",
             "브라우저가 클립보드를 막으면 코드가 선택된 입력칸이 뜨니 그 코드를 길게 눌러 직접 복사하세요. 입력이 안 될 때는 기한(UTC+8 원문을 KST로 바꿔 확인), 앞뒤 공백, 서버·캐릭터 선택, 이미 사용한 코드 여부를 확인하세요. 코드는 계정당 1회만 쓸 수 있습니다."),
            ("사용 완료 체크는 어디에 저장되나요?",
             "이 브라우저의 localStorage(nexa:codes:used)에만 저장되며 NEXA 통합 리딤 코드 센터·MY NEXA와 같은 값입니다. 서버로 보내지 않고, 브라우저 데이터를 지우면 함께 사라집니다."),
        ],
        "valid_empty": "지금은 공식 확인 상태의 유효한 원신 리딤 코드가 없습니다. 새 코드가 공식 채널에 공개되면 이 목록에 반영합니다. 공식 교환 페이지와 원신 공식을 확인해 주세요.",
        "keywords": ["원신 리딤 코드", "원신 쿠폰", "원신 교환 코드", "genshin redeem code", "원신코드"],
        "aliases": ["원신 리딤코드", "원신 리딤 코드 모음", "원신 쿠폰 코드"],
    },
    "starrail": {
        "game_label": "붕괴: 스타레일",
        "hub": "starrail",
        "title": "붕괴: 스타레일 리딤 코드 목록 — 유효 코드 복사·공식 교환 바로가기 | NEXA",
        "desc_tpl": (
            "붕괴: 스타레일 리딤 코드를 {date} 기준 공식 확인 {valid}개·미확인 {unconf}개·만료 {expired}개로 정리했습니다. "
            "코드를 눌러 복사하고 ‘바로 교환 ↗’으로 공식 교환 페이지를 열어 교환 확인만 누르세요."
        ),
        "lede_tpl": (
            "지금 쓸 수 있는 붕괴: 스타레일 리딤 코드를 복사하고 공식 교환 페이지로 바로 이동하세요. "
            "{verified} 점검 기준이며, 화면에서는 지금 시각으로 유효 여부를 다시 판정합니다."
        ),
        "official_link": "https://hsr.hoyoverse.com/gift",
        "official_label": "스타레일 공식 교환 페이지",
        "official_note": "언어 경로(/ko/gift)는 404라 언어 없는 주소만 씁니다. 계정당 1회 · 우편 보관 기간 있음.",
        "guide": [
            "<b>공식 교환 페이지</b>(hsr.hoyoverse.com/gift)에서 호요버스 계정으로 로그인하고 서버·캐릭터를 확인합니다. 언어 경로(/ko/gift)는 404라 언어 없는 주소만 씁니다.",
            "코드를 누르면 복사되고, <b>‘바로 교환 ↗’</b>을 누르면 코드가 자동으로 채워진 공식 페이지가 열립니다. 서버·캐릭터를 확인하고 <b>‘교환 확인’</b>만 누르세요.",
            "게임에 접속해 우편함에서 받습니다. 아이폰은 게임 안에 입력 버튼이 없어 웹 교환 페이지를 써야 합니다.",
            "계정당 1회이며 우편 보관 기간이 있습니다.",
        ],
        "guide_foot": (
            '공식 교환처: <a href="https://hsr.hoyoverse.com/gift" target="_blank" rel="noopener nofollow">hsr.hoyoverse.com/gift</a>'
            " · 계정당 1회 · 우편 보관 기간 있음"
        ),
        "notes": [
            ("확인일", "카드의 ‘기준일’은 코드 메모에 적힌 마지막 공식 게시·확인 날짜이고, 메모에 날짜가 없으면 페이지 전체 점검 시각({verified})을 씁니다. 기준일에서 7일이 지나면 ‘확인 필요’로 표시하고, 데이터에 있는 공식 도메인 URL만 ‘공식 링크’로 연결합니다(없으면 ‘공식 링크 없음(확인 필요)’)."),
            ("지역·서버", "공식 교환 페이지(hsr.hoyoverse.com/gift)에서 서버·캐릭터를 확인합니다. 언어 경로(/ko/gift)는 404이므로 언어 없는 주소만 씁니다. 지역 제한은 출처에 표기된 경우에만 카드에 적고, 표기가 없으면 카드에 ‘지역 제한 표기 없음’이라고 표시합니다."),
            ("만료 시간대", "표시 시각은 모두 한국 시간(KST, UTC+9)입니다. 공지가 UTC+8 기준이면 한국 시간으로 하루가 넘어갈 수 있어 바꿔 적습니다(예: 12월 17일 23:59 UTC+8 → 2026-12-18 00:59 KST). 날짜만 공지된 코드는 시각을 만들지 않고 ‘시각 미공지’로 둡니다."),
            ("상태 구분", "공식 공지에서 확인했고 기한 내인 코드만 ‘유효 코드(공식 확인)’로 셉니다. 사용 성공 제보·미검증·만료 확인 중은 ‘미확인 코드’, 기한이 지난 코드는 ‘만료 코드’로 따로 보여 줍니다. 화면을 열 때·탭으로 돌아올 때·기한이 지나는 순간마다 지금 시각으로 다시 판정합니다."),
        ],
        "faq": [
            ("붕괴: 스타레일 리딤 코드는 어디에 입력하나요?",
             "공식 교환 페이지(hsr.hoyoverse.com/gift)에서 호요버스 계정으로 로그인하고 서버·캐릭터를 확인한 뒤 코드를 입력하거나, 게임 안에서 입력합니다. 언어 경로(/ko/gift)는 404라 언어 없는 주소만 씁니다. 이 페이지의 ‘바로 교환 ↗’은 코드가 자동으로 채워진 공식 페이지를 엽니다."),
            ("붕괴: 스타레일 리딤 코드 만료 시각은 어느 시간대인가요?",
             "이 페이지의 모든 만료 시각은 한국 시간(KST, UTC+9)입니다. 공지가 UTC+8 기준이면 한국 시간으로 하루가 넘어갈 수 있어 바꿔 적습니다(예: 2026년 12월 17일 23:59 UTC+8 → 2026-12-18 00:59 KST). 날짜만 공지된 코드는 ‘시각 미공지’로 표시하고, 시각이 지나면 유효 목록에서 빠져 만료 코드로 옮깁니다."),
            ("미확인·만료 확인 중 코드는 왜 유효 코드와 따로 표시하나요?",
             "공식 공지나 사용 성공 확인이 없거나 사용자 오류 제보가 있어 만료 여부가 갈리는 스타레일 코드입니다. 유효 코드 수와 미사용 집계에 넣지 않고 ‘미확인’으로 따로 보여 주며, 만료일이 적히지 않은 코드에 임의로 유효 기간을 붙이지 않습니다."),
            ("붕괴: 스타레일 리딤 코드 복사가 안 되면 어떻게 하나요?",
             "브라우저가 클립보드를 막으면 코드가 선택된 입력칸이 뜨니 그 코드를 길게 눌러 직접 복사하세요. 아이폰은 게임 안에 입력 버튼이 없어 웹 교환 페이지를 써야 합니다. 입력이 안 될 때는 기한, 앞뒤 공백, 서버·캐릭터 선택, 이미 사용한 코드 여부를 확인하세요."),
            ("사용 완료 체크는 어디에 저장되나요?",
             "이 브라우저의 localStorage(nexa:codes:used)에만 저장되며 NEXA 통합 리딤 코드 센터·MY NEXA와 같은 값입니다. 서버로 보내지 않고, 브라우저 데이터를 지우면 함께 사라집니다."),
        ],
        "valid_empty": "지금은 공식 확인 상태의 유효한 붕괴: 스타레일 리딤 코드가 없습니다. 새 코드가 공식 채널에 공개되면 이 목록에 반영합니다. 공식 교환 페이지와 스타레일 공식을 확인해 주세요.",
        "keywords": ["붕괴 스타레일 리딤 코드", "스타레일 쿠폰", "스타레일 교환 코드", "hsr redeem code", "스타레일코드"],
        "aliases": ["스타레일 리딤코드", "붕괴 스타레일 리딤코드", "스타레일 쿠폰 코드"],
    },
    "wuwa": {
        "game_label": "명조",
        "hub": "wuwa",
        "title": "명조 리딤 코드 목록 — 유효 코드 복사·게임 내 입력 방법 | NEXA",
        "desc_tpl": (
            "명조 리딤 코드를 {date} 기준 공식 확인 {valid}개·미확인 {unconf}개·만료 {expired}개로 정리했습니다. "
            "코드를 복사해 게임 안(터미널 → 설정 → 기타 설정 → 교환 코드)에 붙여넣는 방법을 안내합니다."
        ),
        "lede_tpl": (
            "지금 쓸 수 있는 명조 리딤 코드를 복사해 게임 안에 붙여넣으세요. 웹 교환 페이지는 없습니다. "
            "{verified} 점검 기준이며, 화면에서는 지금 시각으로 유효 여부를 다시 판정합니다."
        ),
        "official_link": "https://wutheringwaves.kurogames.com/",
        "official_label": "명조 공식 사이트",
        "official_note": "웹 교환 페이지가 없어 게임 안(터미널 → 설정 → 기타 설정 → 교환 코드)에서만 입력합니다. 공식 사이트에서 로그인을 요구하는 쿠폰 페이지는 사칭입니다.",
        "guide": [
            "프롤로그를 진행해 <b>연각 레벨 2 이상</b>을 만듭니다.",
            "<b>터미널 → 설정(톱니바퀴) → 기타 설정 → 교환 코드</b>로 들어갑니다.",
            "코드를 누르거나 <b>‘게임 내 입력’</b>을 누르면 코드가 클립보드에 복사되고 공식 사이트가 열립니다. 게임 안에서 하나씩 붙여넣기(Ctrl+V)만 하세요. 여러 코드를 한 번에 넣으면 무효입니다.",
            "쿠로게임즈는 웹 교환 페이지를 두지 않았습니다. 공식 사이트(wutheringwaves.kurogames.com)에서 로그인을 요구하는 쿠폰 페이지는 사칭입니다.",
        ],
        "guide_foot": (
            '공식 사이트: <a href="https://wutheringwaves.kurogames.com/" target="_blank" rel="noopener nofollow">wutheringwaves.kurogames.com</a>'
            " · 게임 내 입력 전용 · 계정당 1회"
        ),
        "notes": [
            ("확인일", "카드의 ‘기준일’은 코드 메모에 적힌 마지막 확인·공개 날짜이고, 메모에 날짜가 없으면 페이지 전체 점검 시각({verified})을 씁니다. 기준일에서 7일이 지나면 ‘확인 필요’로 표시하고, 데이터에 있는 공식 도메인 URL만 ‘공식 링크’로 연결합니다(없으면 ‘공식 링크 없음(확인 필요)’)."),
            ("지역·서버", "명조는 웹 교환 페이지가 없어 게임 안에서만 입력합니다. 지역 제한은 출처에 표기된 경우에만 카드에 적고, 표기가 없으면 카드에 ‘지역 제한 표기 없음’이라고 표시합니다."),
            ("만료 시간대", "표시 시각은 모두 한국 시간(KST, UTC+9)입니다. 쿠로게임즈 공지가 PT 기준인 코드는 한국 시간으로 바꿔 적습니다(예: 12-13 08:00 PT → 12-14 01:00 KST). 날짜만 공지된 코드는 시각을 만들지 않고 ‘시각 미공지’로 둡니다."),
            ("상태 구분", "공식 공지에서 확인했고 기한 내인 코드만 ‘유효 코드(공식 확인)’로 셉니다. 사용 성공 제보·미검증·만료 확인 중은 ‘미확인 코드’, 기한이 지난 코드는 ‘만료 코드’로 따로 보여 줍니다. 화면을 열 때·탭으로 돌아올 때·기한이 지나는 순간마다 지금 시각으로 다시 판정합니다."),
        ],
        "faq": [
            ("명조 리딤 코드는 어디에 입력하나요?",
             "명조는 웹 교환 페이지가 없어 게임 안에서만 입력합니다. 터미널 → 설정(톱니바퀴) → 기타 설정 → 교환 코드로 들어가 복사한 코드를 하나씩 붙여넣으세요. 여러 코드를 한 번에 넣으면 무효입니다. 공식 사이트(wutheringwaves.kurogames.com)에서 로그인을 요구하는 쿠폰 페이지는 사칭입니다."),
            ("명조 리딤 코드 만료 시각은 어느 시간대인가요?",
             "이 페이지의 모든 만료 시각은 한국 시간(KST, UTC+9)입니다. 쿠로게임즈 공지가 PT 기준인 코드는 한국 시간으로 바꿔 적습니다(예: 12-13 08:00 PT → 12-14 01:00 KST). 날짜만 공지된 코드는 ‘시각 미공지’로 표시하고, 시각이 지나면 유효 목록에서 빠져 만료 코드로 옮깁니다."),
            ("미확인·만료 확인 중 코드는 왜 유효 코드와 따로 표시하나요?",
             "공식 공지나 사용 성공 확인이 없거나 사용자 오류 제보가 있어 만료 여부가 갈리는 명조 코드입니다. 유효 코드 수와 미사용 집계에 넣지 않고 ‘미확인’으로 따로 보여 주며, 만료일이 적히지 않은 코드에 임의로 유효 기간을 붙이지 않습니다."),
            ("명조 리딤 코드 복사가 안 되면 어떻게 하나요?",
             "브라우저가 클립보드를 막으면 코드가 선택된 입력칸이 뜨니 그 코드를 길게 눌러 직접 복사하세요. 입력이 안 될 때는 기한, 앞뒤 공백, 연각 레벨 2 이상인지, 이미 사용한 코드 여부를 확인하세요."),
            ("사용 완료 체크는 어디에 저장되나요?",
             "이 브라우저의 localStorage(nexa:codes:used)에만 저장되며 NEXA 통합 리딤 코드 센터·MY NEXA와 같은 값입니다. 서버로 보내지 않고, 브라우저 데이터를 지우면 함께 사라집니다."),
        ],
        "valid_empty": "지금은 공식 확인 상태의 유효한 명조 리딤 코드가 없습니다. 새 코드가 공식 채널에 공개되면 이 목록에 반영합니다. 명조 공식 채널을 확인해 주세요.",
        "keywords": ["명조 리딤 코드", "명조 쿠폰", "명조 교환 코드", "wuthering waves redeem code", "명조코드"],
        "aliases": ["명조 리딤코드", "명조 쿠폰 코드", "명조 교환코드"],
    },
}


# --------------------------------------------------------------------------- #
# 공용 데이터(nexa-shared-data.js) 파싱·검증
# --------------------------------------------------------------------------- #
def _strip_js_comments(text: str) -> str:
    """JS 블록 주석만 제거합니다(문자열 안의 /* 는 데이터에 없음 — 안전 확인 후 사용)."""
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def load_shared_data(path: Path | None = None) -> dict:
    """site/static/js/nexa-shared-data.js 에서 원본 코드·게임 정보·점검 시각만 읽습니다."""
    src = Path(path or DATA_JS).read_text(encoding="utf-8")
    body = _strip_js_comments(src)

    def _literal(name: str, opener: str, closer: str) -> str:
        # 096-B: 값 안에 중첩 배열(예: "src": [...])이 있어도 끊기지 않게 괄호 깊이로 매칭
        m = re.search(r"var\s+" + re.escape(name) + r"\s*=\s*" + re.escape(opener), body)
        if not m:
            raise ValueError(f"nexa-shared-data.js: var {name} = {opener}...{closer}; 블록을 찾지 못했습니다.")
        depth, in_str, esc = 1, False, False
        for i in range(m.end(), len(body)):
            ch = body[i]
            if in_str:
                if esc: esc = False
                elif ch == "\\": esc = True
                elif ch == '"': in_str = False
                continue
            if ch == '"': in_str = True
            elif ch == opener: depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    return body[m.end():i]
        raise ValueError(f"nexa-shared-data.js: var {name} 블록 끝을 찾지 못했습니다.")

    active = json.loads("[" + re.sub(r",\s*$", "", _literal("ACTIVE", "[", "]").strip()) + "]")
    expired = json.loads("[" + re.sub(r",\s*$", "", _literal("EXPIRED", "[", "]").strip()) + "]")

    games_raw = _literal("GAMES", "{", "}")
    games: dict[str, dict] = {}
    for line in games_raw.splitlines():
        m = re.match(r"\s*([A-Za-z0-9_]+)\s*:\s*(\{.*\}),?\s*$", line)
        if not m:
            continue
        games[m.group(1)] = json.loads(m.group(2))
    if not games:
        raise ValueError("nexa-shared-data.js: GAMES 객체를 읽지 못했습니다.")

    verified_at = re.search(r'var\s+VERIFIED_AT\s*=\s*"([^"]+)"', body)
    verified_date = re.search(r'var\s+VERIFIED_DATE\s*=\s*"([^"]+)"', body)
    if not verified_at or not verified_date:
        raise ValueError("nexa-shared-data.js: VERIFIED_AT / VERIFIED_DATE 를 찾지 못했습니다.")
    return {
        "active": active,
        "expired": expired,
        "games": games,
        "verified_at": verified_at.group(1),
        "verified_date": verified_date.group(1),
    }


_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EXACT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:?\d{2})?$")


def validate_shared_data(data: dict) -> None:
    """원본 데이터 계약 검사 — 어긋나면 ValueError로 멈춥니다(조용히 넘기지 않음)."""
    problems: list[str] = []
    games = data.get("games") or {}
    for g in COUPON_GAMES:
        info = games.get(g)
        if not info:
            problems.append(f"GAMES.{g} 없음")
        elif not str(info.get("redeem") or "").startswith("https://"):
            problems.append(f"GAMES.{g}.redeem 이 https 주소가 아님")
    seen: set[tuple[str, str]] = set()
    for bucket in ("active", "expired"):
        rows = data.get(bucket)
        if not isinstance(rows, list):
            problems.append(f"{bucket} 는 배열이어야 합니다")
            continue
        for i, rec in enumerate(rows):
            label = f"{bucket}[{i}] {rec.get('g') if isinstance(rec, dict) else '?'}:{rec.get('code') if isinstance(rec, dict) else '?'}"
            if not isinstance(rec, dict):
                problems.append(f"{label} — 객체가 아님")
                continue
            g, code = rec.get("g"), rec.get("code")
            if g not in games:
                problems.append(f"{label} — GAMES 에 없는 게임 {g!r}")
            if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9]+", code):
                problems.append(f"{label} — 코드 형식 오류 {code!r}")
            key = (str(g), str(code))
            if key in seen:
                problems.append(f"{label} — 같은 게임·코드 중복")
            seen.add(key)
            if not str(rec.get("reward") or "").strip():
                problems.append(f"{label} — reward 없음")
            if not str(rec.get("note") or "").strip():
                problems.append(f"{label} — note 없음")
            if not re.match(r"^https?://", str(rec.get("src") or "")):
                problems.append(f"{label} — src URL 없음/형식 오류")
            if rec.get("s") not in ("official", "reported", "dead"):
                problems.append(f"{label} — s 값이 official/reported/dead 가 아님: {rec.get('s')!r}")
            ea = rec.get("expireAt")
            if ea is not None and not _EXACT_RE.match(str(ea)):
                problems.append(f"{label} — expireAt 형식 오류 {ea!r} (KST 'YYYY-MM-DDTHH:MM' 형식이어야 함)")
            ed = rec.get("expireDate")
            if ed is not None and not _DATE_ONLY_RE.match(str(ed)):
                problems.append(f"{label} — expireDate 형식 오류 {ed!r}")
            if bucket == "expired" and rec.get("s") != "dead":
                # 만료 목록에는 만료 확정(s=dead)만 둡니다.
                problems.append(f"{label} — EXPIRED 에 s != 'dead' 항목")
    for g in COUPON_GAMES:
        if not any(c.get("g") == g for c in data.get("active") or [] + list(data.get("expired") or [])):
            problems.append(f"{g}: 코드가 하나도 없음")
    if problems:
        raise ValueError("nexa-shared-data.js 검증 실패:\n - " + "\n - ".join(problems))


def audit_shared_data(data: dict) -> dict:
    """검증 리포트(실패가 아닌 보완 후보). '공식 확인'인데 공식 도메인 URL도 '공식' 표기도 없는 항목 등."""
    official_hosts = re.compile(
        r"(^|\.)(elementagames\.com|hoyoverse\.com|hoyolab\.com|kurogames\.com|pokemon-home\.com|pokemonkorea\.co\.kr|leagueoflegends\.com)$", re.I)
    out = {"total": 0, "official_without_explicit_basis": [], "reported_with_expiry": [], "missing_note_date": []}
    for rec in data["active"] + data["expired"]:
        if rec.get("g") not in COUPON_GAMES:
            continue
        out["total"] += 1
        src = str(rec.get("src") or "")
        host = (re.match(r"https?://([^/?#]+)", src).group(1) if re.match(r"https?://([^/?#]+)", src) else "").lower()
        has_off_src = bool(official_hosts.search(host))
        has_off_word = "공식" in str(rec.get("note") or "")
        if rec.get("s") == "official" and not (has_off_src and has_off_word):
            out["official_without_explicit_basis"].append(f"{rec['g']}:{rec['code']} (src={host or '-'}, note공식={has_off_word})")
        if rec.get("s") == "reported" and not rec.get("verify") and (rec.get("expireAt") or rec.get("expireDate")):
            out["reported_with_expiry"].append(f"{rec['g']}:{rec['code']}")
        if note_date_ms(rec.get("note") or "") is None:
            out["missing_note_date"].append(f"{rec['g']}:{rec['code']}")
    return out


# --------------------------------------------------------------------------- #
# 시각·판정 — site/static/js/nexa-shared-data.js 의 expiryInfo/classifyCodeStatus 와 같은 규칙
# --------------------------------------------------------------------------- #
def parse_verified_at(verified_at: str) -> datetime:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})", str(verified_at))
    if not m:
        raise ValueError(f"VERIFIED_AT 형식 오류: {verified_at!r}")
    return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                    int(m.group(4)), int(m.group(5)), tzinfo=KST)


def parse_exact(code: dict) -> datetime | None:
    ends = code.get("ends")
    raw = code.get("expireAt") or (ends if isinstance(ends, str) and "T" in ends else "")
    if not raw:
        return None
    s = str(raw)
    if not re.search(r"T\d{2}:\d{2}", s):
        return None
    has_sec = bool(re.search(r"T\d{2}:\d{2}:\d{2}", s))
    has_zone = bool(re.search(r"(Z|[+-]\d{2}:?\d{2})$", s))
    text = s + ("" if has_sec else ":00") + ("" if has_zone else "+09:00")
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(KST)


def date_only_of(code: dict) -> str:
    if code.get("expireDate"):
        return str(code["expireDate"])[:10]
    ends = code.get("ends")
    if isinstance(ends, str) and ends and "T" not in ends:
        return ends[:10]
    return ""


def _duration_ko(ms: float) -> str:
    if ms <= 0:
        return "0분"
    total_min = math.floor(ms / 60000)
    if total_min < 1:
        return "1분 미만"
    days = total_min // 1440
    hh = (total_min % 1440) // 60
    mm = total_min % 60
    if days > 0:
        return f"{days}일" + (f" {hh}시간" if hh else "") + (f" {mm}분" if mm and days < 2 else "")
    if hh > 0:
        return f"{hh}시간" + (f" {mm}분" if mm else "")
    return f"{mm}분"


def _kst_parts(dt: datetime) -> tuple[int, int, int, int, int]:
    d = dt.astimezone(KST)
    return d.year, d.month, d.day, d.hour, d.minute


def expiry_info(code: dict, now: datetime) -> dict:
    """nexa-shared-data.js expiryInfo() 와 같은 결과(필드 이름도 같게)."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    now = now.astimezone(KST)
    t_num = date(now.year, now.month, now.day).toordinal()
    exact = parse_exact(code)
    date_str = date_only_of(code)
    out = {"tier": "unknown", "label": "만료일 미정", "detail": "", "hours": None, "dday": None,
           "urgency": "", "expired": False, "verify": bool(code.get("verify")), "dateLabel": "", "countdownLabel": ""}
    if exact is not None:
        diff_ms = (exact - now).total_seconds() * 1000.0
        y, mo, d, h, mi = _kst_parts(exact)
        out["dateLabel"] = f"{y:04d}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}"
        out["hours"] = diff_ms / 3600000.0
        out["dday"] = date(y, mo, d).toordinal() - t_num
        if diff_ms <= 0:
            out["expired"] = True
            out["tier"] = "exact"
            out["label"] = "만료됨"
        else:
            out["tier"] = "exact"
            out["label"] = _duration_ko(diff_ms) + " 남음"
        out["countdownLabel"] = out["label"]
    elif date_str:
        try:
            y, mo, d = (int(x) for x in date_str.split("-"))
            exp_num = date(y, mo, d).toordinal()
        except ValueError:
            exp_num = None
        if exp_num is not None:
            dd = exp_num - t_num
            out["dday"] = dd
            out["dateLabel"] = date_str
            out["tier"] = "date"
            if dd < 0:
                out["expired"] = True
                out["label"] = date_str + " 만료 · 시각 미공지"
            elif dd == 0:
                out["label"] = "오늘 만료 예정 · 시각 미공지"
            elif dd == 1:
                out["label"] = "내일 만료 예정 · 시각 미공지"
            else:
                out["label"] = date_str + " 만료 예정 · 시각 미공지"
            out["countdownLabel"] = out["label"]
    if not out["expired"]:
        if out["tier"] == "exact":
            if out["hours"] is not None and out["hours"] <= 48:
                out["urgency"] = "urgent"
            elif out["hours"] is not None and out["hours"] <= 168:
                out["urgency"] = "soon"
        elif out["dday"] is not None:
            if out["dday"] <= 2:
                out["urgency"] = "urgent"
            elif out["dday"] <= 7:
                out["urgency"] = "soon"
    if out["verify"] and not out["expired"]:
        out["tier"] = "check"
        out["detail"] = out["label"]
        out["label"] = "사용 가능 여부 확인 중"
    return out


def classify_code(code: dict, now: datetime) -> str:
    if not code:
        return "unverified"
    info = expiry_info(code, now)
    if code.get("s") == "dead" or info["expired"]:
        return "expired"
    if code.get("verify"):
        return "verifying_expiry"
    if code.get("s") == "official":
        return "official_active"
    if code.get("s") == "reported" and (code.get("report") == "success" or code.get("success") is True):
        return "user_reported_success"
    return "unverified"


def sort_time(code: dict, now: datetime) -> float:
    exact = parse_exact(code)
    if exact is not None:
        return exact.timestamp() * 1000.0
    ds = date_only_of(code)
    if ds:
        try:
            y, mo, d = (int(x) for x in ds.split("-"))
            return datetime(y, mo, d, 23, 59, 59, tzinfo=KST).timestamp() * 1000.0
        except ValueError:
            return float("inf")
    return float("inf")


def note_date_ms(note: str, ref_ms: float | None = None) -> float | None:
    """nexa-shared-data.js(037-E) noteDateMs 와 같은 규칙 — 메모에 적힌 마지막 확인·공개 날짜.

    259-A: ISO 날짜(YYYY-MM-DD)도 같은 문맥 규칙(확인·공개·배포… 또는 괄호)으로 인식하고, 연도 없는
    월-일은 기준 시각(ref_ms — 없으면 2026년)의 연도를 쓰되 기준보다 하루 넘게 뒤면 전년으로 본다.
    2027-01-01 이후 메모의 '2027-01-01 확인'·'1-01' 이 2026년으로 굳지 않는다.
    """
    best: float | None = None
    ref_dt = datetime.fromtimestamp(ref_ms / 1000.0, tz=KST) if ref_ms is not None else None

    def consider_ms(ms: float | None) -> None:
        nonlocal best
        if ms is not None and (best is None or ms > best):
            best = ms

    def consider_year(y: int, m: str, d: str) -> None:
        mi, di = int(m), int(d)
        if not (1 <= mi <= 12 and 1 <= di <= 31):
            return
        try:
            consider_ms(datetime(y, mi, di, tzinfo=KST).timestamp() * 1000.0)
        except ValueError:
            return

    def consider(m: str, d: str) -> None:
        mi, di = int(m), int(d)
        if not (1 <= mi <= 12 and 1 <= di <= 31):
            return
        y = ref_dt.year if ref_dt is not None else 2026
        try:
            cand = datetime(y, mi, di, tzinfo=KST)
        except ValueError:
            return
        if ref_dt is not None and cand > ref_dt + timedelta(hours=24):
            try:
                cand = datetime(y - 1, mi, di, tzinfo=KST)
            except ValueError:
                return
        consider_ms(cand.timestamp() * 1000.0)

    # 259-A: ISO 날짜(YYYY-MM-DD) — 연도를 그대로 쓴다. ISO 안의 'MM-DD' 는 앞 글자가 '-' 라 아래 루프가 건너뛴다.
    for mm in re.finditer(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", note):
        prev = note[mm.start() - 1] if mm.start() > 0 else ""
        after = note[mm.end():]
        tail = after[1:] if after.startswith(")") else after
        verb = bool(re.match(r"^\s*(?:공식\s*X?\s*게시|확인|발견|배포|공개|발표|GachaFeed|출시\s*후부터|추적기)", tail))
        paren = prev == "(" and after.startswith(")")
        if verb or paren:
            consider_year(int(mm.group(1)), mm.group(2), mm.group(3))
    for mm in re.finditer(r"(\d{1,2})-(\d{1,2})", note):
        idx = mm.start()
        prev = note[idx - 1] if idx > 0 else ""
        if prev and re.match(r"[\d\-~]", prev):
            continue
        after = note[mm.end():]
        if after.startswith("~"):
            continue
        tail = after[1:] if after.startswith(")") else after
        verb = bool(re.match(r"^\s*(?:공식\s*X?\s*게시|확인|발견|배포|공개|발표|GachaFeed|출시\s*후부터|추적기)", tail))
        paren = prev == "(" and after.startswith(")")
        if verb or paren:
            consider(mm.group(1), mm.group(2))
    for mo in re.finditer(r"(\d{1,2})월부터", note):
        consider(mo.group(1), "1")
    return best


def code_basis(code: dict, verified_ms: float, verified_label: str) -> dict:
    nd = note_date_ms(str(code.get("note") or ""), verified_ms)
    if nd is not None:
        d = datetime.fromtimestamp(nd / 1000.0, tz=KST)
        date_s = f"{d.year:04d}-{d.month:02d}-{d.day:02d}"
        return {"ms": nd, "date": date_s, "kind": "note", "text": "기준일 " + date_s[5:],
                "title": f"코드 메모에 적힌 마지막 확인·공개 날짜({date_s})를 기준일로 씁니다"}
    v = datetime.fromtimestamp(verified_ms / 1000.0, tz=KST)
    vdate = f"{v.year:04d}-{v.month:02d}-{v.day:02d}"
    return {"ms": verified_ms, "date": vdate, "kind": "dataset",
            "text": f"기준일 {vdate[5:]} {v.hour:02d}:{v.minute:02d}",
            "title": f"코드 메모에 날짜가 없어 전체 페이지 점검 시각({verified_label})을 기준일로 씁니다"}


def is_code_stale(basis: dict, now: datetime) -> bool:
    return (now.timestamp() * 1000.0 - basis["ms"]) > STALE_DAYS * 86400000


_OFFICIAL_HOST_RE = re.compile(
    r"(^|\.)(elementagames\.com|hoyoverse\.com|hoyolab\.com|kurogames\.com|pokemon-home\.com|pokemonkorea\.co\.kr|leagueoflegends\.com)$", re.I)


def is_official_code_url(url: str) -> bool:
    if not url:
        return False
    m = re.match(r"^https?://([^/?#]+)", str(url), re.I)
    if not m:
        return False
    host = m.group(1).lower().split(":")[0]
    if host == "game.naver.com" and re.search(r"/lounge/WutheringWaves(/|$)", str(url), re.I):
        return True
    return bool(_OFFICIAL_HOST_RE.search(host))


def region_label(code: dict) -> dict:
    note = str(code.get("note") or "")
    if re.search(r"전\s*세계", note):
        return {"text": "전 세계 공용", "noted": True}
    if "아시아" in note:
        return {"text": "아시아 서버 표기", "noted": True}
    return {"text": "지역 제한 표기 없음", "noted": False}


def redeem_url(games: dict, game: str, code: str) -> str:
    info = games.get(game) or {}
    redeem = str(info.get("redeem") or "")
    if not redeem:
        return ""
    clean = re.sub(r"\s+", "", str(code if code is not None else ""))
    if info.get("redeemCodeParam") and clean:
        sep = "&" if "?" in redeem else "?"
        return redeem + sep + "code=" + quote(clean, safe="")
    return redeem


def _esc(value) -> str:
    """nexa-shared-data.js 페이지의 esc() 와 같은 이스케이프(& < > \" ')."""
    return (str("" if value is None else value)
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _dd_text_for(info: dict, expired: bool) -> str:
    if expired or info["expired"]:
        return "만료"
    if info["tier"] == "unknown" or info["dday"] is None:
        return "만료일 미정"
    dd = info["dday"]
    if dd < 0:
        return "D+" + str(abs(dd))
    if dd == 0:
        return "오늘"
    if dd == 1:
        return "내일"
    return f"D-{dd}"


def _fmt_ends(info: dict) -> str:
    if info["tier"] == "check" and info["detail"]:
        return info["label"] + " · " + info["detail"]
    if info["tier"] == "exact" and not info["expired"] and info["dateLabel"]:
        return info["dateLabel"] + " KST까지"
    return info["label"]


def _expired_ends_text(code: dict, info: dict) -> str:
    if parse_exact(code) is not None and info["dateLabel"]:
        return info["dateLabel"] + " KST 만료"
    if code.get("expireAt"):
        return str(code["expireAt"]).replace("T", " ") + " KST 만료"
    if code.get("expireDate"):
        return str(code["expireDate"]) + " 만료 · 시각 미공지"
    return "만료일 미상"


def _data_index_map(data: dict) -> dict[str, int]:
    idx: dict[str, int] = {}
    i = 0
    for c in data["expired"]:
        idx[f"{c['g']}:{c['code']}"] = i
        i += 1
    for c in data["active"]:
        idx[f"{c['g']}:{c['code']}"] = i
        i += 1
    return idx


def partition_codes(data: dict, game: str, now: datetime) -> dict:
    """지금 시각 기준으로 한 게임의 코드를 유효(공식 확인) / 미확인 / 만료로 나눕니다.

    nexa-shared-data.js splitCodes 와 같은 순서: EXPIRED 먼저(데이터 순서), 그 뒤 ACTIVE 중
    기한이 지난 코드(ACTIVE 순서). 같은 코드는 한 번만.
    """
    idx = _data_index_map(data)
    expired: list[dict] = [c for c in data["expired"] if c.get("g") == game]
    active: list[dict] = []
    for c in data["active"]:
        if c.get("g") != game:
            continue
        if classify_code(c, now) == "expired":
            expired.append(c)
        else:
            active.append(c)
    valid: list[dict] = []
    unconf: list[dict] = []
    for c in active:
        if classify_code(c, now) == "official_active":
            valid.append(c)
        else:
            unconf.append(c)
    valid.sort(key=lambda c: (sort_time(c, now), idx.get(f"{c['g']}:{c['code']}", 0)))
    unconf.sort(key=lambda c: (STATE_RANK.get(classify_code(c, now), 9), sort_time(c, now),
                               idx.get(f"{c['g']}:{c['code']}", 0)))
    return {"valid": valid, "unconf": unconf, "expired": expired}


def card_html(code: dict, group: str, now: datetime, data: dict, verified_ms: float,
              verified_label: str) -> str:
    """한 코드 카드 — site/templates/coupon-page.html 의 JS cardHtml() 과 같은 마크업."""
    g, ccode = code["g"], code["code"]
    cid = f"{g}:{ccode}"
    expired = group == "expired"
    info = expiry_info(code, now)
    st = "expired" if expired else classify_code(code, now)
    dd_text = _dd_text_for(info, expired)
    urgency = "" if (expired or info["expired"]) else (info["urgency"] or "")
    exp_text = _expired_ends_text(code, info) if expired else _fmt_ends(info)
    basis = code_basis(code, verified_ms, verified_label)
    stale = (not expired) and is_code_stale(basis, now)
    region = region_label(code)
    fresh_html = (
        f'<span class="cp-basis" data-basis="{_esc(basis["date"])}" data-kind="{_esc(basis["kind"])}" '
        f'data-stale="{"1" if stale else "0"}" title="{_esc(basis["title"])}">'
        f'{"확인 필요 · " if stale else ""}{_esc(basis["text"])}</span>'
    )
    if stale:
        if is_official_code_url(str(code.get("src") or "")):
            fresh_html += (f' <a class="cp-fresh-link" href="{_esc(code["src"])}" target="_blank" '
                           f'rel="noopener nofollow">공식 링크</a>')
        else:
            fresh_html += (' <span class="cp-fresh-missing" data-official="missing" '
                           'title="데이터에 공식 URL이 없어 링크를 새로 만들지 않았습니다">공식 링크 없음(확인 필요)</span>')
    if expired:
        foot = '<span class="cp-dead-tag" title="기한이 지나 서버가 거부하는 코드입니다">만료 · 교환 불가</span>'
    else:
        auto = bool((data["games"].get(g) or {}).get("redeemCodeParam"))
        auto_label = "바로 교환 ↗" if auto else "게임 내 입력"
        auto_title = ("공식 교환 페이지에 코드가 자동 입력되어 열려요 · 리딤 확인만 누르세요" if auto
                      else "코드를 복사하고 공식 사이트를 열어요 · 게임 안에서 붙여넣기만 하세요")
        glabel = (data["games"].get(g) or {}).get("label") or g
        foot = (
            f'<label class="cp-used" title="내 계정에서 이미 썼다는 개인 기록(이 브라우저에만 저장)">'
            f'<input type="checkbox" data-used="{_esc(cid)}"> 사용 완료</label>'
            f'<a class="cp-redeem" data-redeem-game="{_esc(g)}" data-redeem-code="{_esc(ccode)}" '
            f'data-redeem-id="{_esc(cid)}" data-redeem-auto="{"1" if auto else "0"}" '
            f'href="{_esc(redeem_url(data["games"], g, ccode))}" target="_blank" rel="noopener nofollow" '
            f'title="{_esc(auto_title)}" aria-label="{_esc(auto_label + " · " + glabel + " " + ccode)}">'
            f'{_esc(auto_label)}</a>'
        )
    src = code.get("src")
    note_html = _esc(code.get("note") or "") + (
        f' <a href="{_esc(src)}" target="_blank" rel="noopener nofollow">출처</a>' if src else "")
    return (
        f'<li class="cp-code{" is-dead" if expired else ""}" data-id="{_esc(cid)}" data-code="{_esc(ccode)}" '
        f'data-state="{_esc(st)}" id="code-{_esc(ccode)}">'
        f'<div class="cp-top">'
        f'<span class="cp-badge" data-state="{_esc(st)}" title="{_esc(STATE_DESCRIPTIONS.get(st, ""))}">{_esc(STATE_LABELS.get(st, st))}</span>'
        f'<span class="cp-dday" data-u="{_esc(urgency)}">{_esc(dd_text)}</span>'
        f'</div>'
        f'<button type="button" class="cp-code-btn" data-copy="{_esc(ccode)}" aria-label="{_esc(ccode)}{" 복사 (만료된 코드)" if expired else " 복사"}">'
        f'<span class="mono">{_esc(ccode)}</span><span class="cp-cp" aria-hidden="true">복사</span>'
        f'</button>'
        f'<p class="cp-reward">{_esc(code.get("reward") or "")}</p>'
        f'<p class="cp-note">{note_html}</p>'
        f'<p class="cp-meta">'
        f'<span class="cp-expiry">{_esc(exp_text)}</span>'
        f'<span class="cp-region" data-region="{"noted" if region["noted"] else "none"}">지역: {_esc(region["text"])}</span>'
        f'{fresh_html}'
        f'</p>'
        f'<div class="cp-foot">{foot}</div>'
        f'</li>'
    )


# --------------------------------------------------------------------------- #
# 페이지 레코드 (부작용 없는 순수 함수 — check_build 연결에도 씁니다)
# --------------------------------------------------------------------------- #
def _site_attr(site, name: str, default=None):
    return getattr(site, name, default)


def _base_path(site) -> str:
    base = _site_attr(site, "base_path", "") or ""
    return base.rstrip("/")


def _cdn_urls(site) -> dict:
    origin = str(_site_attr(site, "origin", "") or "").rstrip("/")
    base = _base_path(site)
    return {"origin": origin, "base": base}


def _og_image_url(site, og_slug: str) -> str:
    """게임 허브 타이틀 카드(/assets/img/og/<slug>.jpg) — 없으면 공용 이미지."""
    origin = str(_site_attr(site, "origin", "") or "").rstrip("/")
    base = _base_path(site)
    try:
        import share_assets_data as _share
        has_card = f"img/og/{og_slug}.jpg" in _share.ASSETS
    except Exception:
        has_card = False
    if not has_card:
        has_card = (ROOT / "site" / "static" / "img" / "og" / f"{og_slug}.jpg").exists()
    if has_card:
        return f"{origin}{base}/assets/img/og/{og_slug}.jpg"
    return f"{origin}{base}/assets/img/og-default.png"


def _search_cat_tool(site) -> str:
    P = _site_attr(site, "P", None)
    if P is not None and hasattr(P, "has") and P.has("search.cat.tool"):
        return P.get("search.cat.tool", "ko")
    return "도구"


def coupon_page_records(site, *, data: dict | None = None) -> list[dict]:
    """쿠폰 페이지 3종의 레코드(순수 함수, dist를 쓰지 않음).

    반환: [{game, slug, hub, url, abs_url, html_rel, lang, h1, title, og_title, description,
            og_image, updated, verified_at, counts, keywords, aliases, search_keys, search_img,
            search_color, genre, search_badge}]
    """
    data = data if data is not None else load_shared_data()
    validate_shared_data(data)
    now = parse_verified_at(data["verified_at"])
    verified_date = str(data["verified_date"])
    urls = _cdn_urls(site)
    origin, base = urls["origin"], urls["base"]
    site_name = str(_site_attr(site, "site_name", "NEXA") or "NEXA")
    records: list[dict] = []
    for game in COUPON_GAMES:
        cfg = PAGE_CONFIG[game]
        parts = partition_codes(data, game, now)
        counts = {
            "valid": len(parts["valid"]),
            "unconf": len(parts["unconf"]),
            "expired": len(parts["expired"]),
            "eligible": len(parts["valid"]),
        }
        url = f"{base}/codes/{game}/"
        h1 = f"{cfg['game_label']} 리딤 코드"
        description = cfg["desc_tpl"].format(valid=counts["valid"], unconf=counts["unconf"],
                                             expired=counts["expired"], verified=data["verified_at"],
                                             date=verified_date)
        # 279-A: 검색 스니펫 표시 폭(<=180폭 — 277-A 감사 200폭 이하). 데이터 개수가 늘어
        #   desc_tpl 이 180폭을 넘으면 문장 경계에서 자릅니다.
        description = _fit_desc_width(description)
        if len(description) > 180:
            raise ValueError(f"coupon_pages: {game} description 이 {len(description)}자 — 180자 이하로 줄일 것")
        title = _brandify(cfg["title"], site_name)
        h1 = _brandify(h1, site_name)
        search_keys = " ".join(dict.fromkeys(
            [h1, cfg["game_label"], "리딤 코드", "리딤코드", "쿠폰", "redeem code", "coupon",
             "codes", game] + list(cfg["keywords"]) + list(cfg["aliases"])))
        records.append({
            "game": game,
            "slug": game,
            "hub": cfg["hub"],
            "url": url,
            "abs_url": f"{origin}{url}",
            "html_rel": f"codes/{game}/index.html",
            "lang": "ko",
            "h1": h1,
            "title": title,
            "og_title": title,
            "description": description,
            "og_image": _og_image_url(site, game),
            "og_image_slug": game,
            "updated": verified_date,
            "verified_at": data["verified_at"],
            "counts": counts,
            "keywords": list(cfg["keywords"]),
            "aliases": list(cfg["aliases"]),
            "search_keys": search_keys,
            "search_img": _site_attr(site, "cover_url", lambda *_: "")(game) if callable(_site_attr(site, "cover_url", None)) else "",
            "search_color": (site.app_accent(game) if callable(getattr(site, "app_accent", None)) else "#0b7a55"),
            "search_genre": (getattr(site, "genre_of", {}) or {}).get("codes", ""),
            "search_badge": _search_cat_tool(site),
        })
    return records


# --------------------------------------------------------------------------- #
# 렌더
# --------------------------------------------------------------------------- #
def _substitute(template: str, values: dict[str, str]) -> str:
    missing: list[str] = []
    found: list[str] = []

    def repl(m: re.Match) -> str:
        key = m.group(1)
        found.append(key)
        if key not in values:
            missing.append(key)
            return m.group(0)
        return values[key]

    out = re.sub(r"\{\{([A-Z0-9_:]+)\}\}", repl, template)
    if missing:
        raise ValueError(f"coupon-page.html: 채우지 못한 자리표시자 {sorted(set(missing))}")
    unknown = sorted({k for k in found if k not in values and k not in ("CP",)})
    if unknown:
        raise ValueError(f"coupon-page.html: 알 수 없는 자리표시자 {unknown}")
    leftover = re.findall(r"\{\{[^}]+\}\}", out)
    if leftover:
        raise ValueError(f"coupon-page.html: 치환되지 않은 자리표시자 {sorted(set(leftover))[:5]}")
    return out


def _guide_html(cfg: dict, verified_at: str) -> str:
    steps = "".join(f"<li>{step}</li>" for step in cfg["guide"])
    return (f'<ol>{steps}</ol>'
            f'<p class="cp-guide-foot">{cfg["guide_foot"].replace("{verified}", _esc(verified_at))}</p>')


def _notes_html(cfg: dict, verified_at: str) -> str:
    rows = "".join(
        f"<dt>{_esc(dt)}</dt><dd>{dt_body.replace('{verified}', _esc(verified_at))}</dd>"
        for dt, dt_body in cfg["notes"])
    return f"<dl>{rows}</dl>"


def _faq_html(cfg: dict) -> str:
    return "".join(
        f'<details><summary>{_esc(q)}</summary><p>{_esc(a)}</p></details>'
        for q, a in cfg["faq"])


def _jsonld(record: dict, cfg: dict, site_name: str, origin_base: str) -> str:
    canonical = record["abs_url"]
    home = origin_base + "/"
    hub = origin_base + "/codes/"
    nodes = [
        {
            "@type": "WebApplication",
            "@id": canonical + "#app",
            "name": record["title"],
            "description": record["description"],
            "url": canonical,
            "applicationCategory": "GameApplication",
            "operatingSystem": "Web",
            "inLanguage": "ko",
            "isAccessibleForFree": True,
            "dateModified": record["updated"],
            "keywords": ", ".join(record["keywords"]),
            "publisher": {"@type": "Organization", "name": site_name, "url": home},
            "isPartOf": {"@type": "WebSite", "name": site_name, "url": home},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": site_name, "item": home},
                {"@type": "ListItem", "position": 2, "name": "통합 리딤 코드 센터", "item": hub},
                {"@type": "ListItem", "position": 3, "name": record["h1"], "item": canonical},
            ],
        },
        {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q,
                 "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in cfg["faq"]
            ],
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": nodes},
                      ensure_ascii=False, separators=(",", ":"))


def _related_html(game: str, base: str) -> str:
    cfg = PAGE_CONFIG[game]
    cards = []
    for other in COUPON_GAMES:
        if other == game:
            continue
        ocfg = PAGE_CONFIG[other]
        cards.append(
            f'<a class="cp-link" href="{base}/codes/{other}/" data-cp-related="{other}">'
            f'{_esc(ocfg["game_label"])} 리딤 코드<small>전용 페이지 · 유효·미확인·만료 분리</small></a>')
    cards.append(
        f'<a class="cp-link cp-link--wide" href="{base}/codes/" data-cp-related="codes">'
        f'통합 리딤 코드 센터<small>실버 팰리스·원신·명조·스타레일·포켓몬 챔피언스 5종을 한 화면에</small></a>')
    text_links = (
        f'<div class="cp-textlinks">'
        f'<a href="{base}/codes/?game={game}">통합 센터에서 {_esc(cfg["game_label"])}만 보기</a>'
        f'<a href="{base}/{cfg["hub"]}/">{_esc(cfg["game_label"])} 공략 허브</a>'
        f'<a href="{base}/my/">MY NEXA — 내 리딤 코드·숙제</a>'
        f'<a href="{base}/calendar/">게임 캘린더</a>'
        f'</div>'
    )
    return f'<div class="cp-links">{"".join(cards)}</div>{text_links}'


def _other_links_rail(game: str, base: str) -> str:
    items = []
    for other in COUPON_GAMES:
        if other == game:
            continue
        items.append(f'<a href="{base}/codes/{other}/">{_esc(PAGE_CONFIG[other]["game_label"])} 리딤 코드 →</a>')
    items.append(f'<a href="{base}/codes/">통합 리딤 코드 센터 →</a>')
    return f'<div class="cp-rail-links">{"".join(items)}</div>'


def render_coupon_page(site, record: dict, data: dict, cfg: dict) -> str:
    """한 게임 페이지의 최종 HTML 문자열."""
    now = parse_verified_at(data["verified_at"])
    verified_ms = now.timestamp() * 1000.0
    verified_label = data["verified_at"]
    game = record["game"]
    origin, base = _cdn_urls(site)["origin"], _cdn_urls(site)["base"]
    site_name = str(_site_attr(site, "site_name", "NEXA") or "NEXA")
    parts = partition_codes(data, game, now)

    valid_html = "".join(card_html(c, "valid", now, data, verified_ms, verified_label) for c in parts["valid"])
    unconf_html = "".join(card_html(c, "unconf", now, data, verified_ms, verified_label) for c in parts["unconf"])
    expired_html = "".join(card_html(c, "expired", now, data, verified_ms, verified_label) for c in parts["expired"])

    soon = 0
    for c in parts["valid"]:
        info = expiry_info(c, now)
        if info["urgency"] in ("urgent", "soon"):
            soon += 1
    counts = {
        "valid": len(parts["valid"]), "unconf": len(parts["unconf"]), "expired": len(parts["expired"]),
        "eligible": len(parts["valid"]), "soon": soon,
    }
    nav = ""
    if callable(getattr(site, "nav", None)):
        nav = site.nav("ko", "codes", None)
    desc = record["description"]
    lede = cfg["lede_tpl"].format(verified=data["verified_at"])
    values = {
        "CP:TITLE": _esc(record["title"]),
        "CP:DESC": _esc(desc),
        "CP:OG_TITLE": _esc(record["og_title"]),
        "CP:OG_DESC": _esc(desc),
        "CP:OG_IMAGE": _esc(record["og_image"]),
        "CP:OG_ALT": _esc(record["og_title"]),
        "CP:CANONICAL": _esc(record["abs_url"]),
        "CP:RSS": _esc(f"{origin}{base}/ko/feed.xml"),
        "CP:SITE_NAME": _esc(site_name),
        "CP:BASE": base,
        "CP:BUILD_ID": _esc(str(_site_attr(site, "build_id", "") or "")),
        "CP:NAV": nav,
        "CP:GAME_ID": game,
        "CP:GAME_LABEL": _esc(cfg["game_label"]),
        "CP:HUB": _esc(cfg["hub"]),
        "CP:H1": _esc(record["h1"]),
        "CP:LEDE": _esc(lede),
        "CP:VERIFIED_AT": _esc(verified_label),
        "CP:VALID_COUNT": str(counts["valid"]),
        "CP:VALID_COUNT_PLAIN": str(counts["valid"]),
        "CP:ELIGIBLE_COUNT": str(counts["eligible"]),
        "CP:SOON_COUNT": str(soon),
        "CP:UNCONF_COUNT": str(counts["unconf"]),
        "CP:EXPIRED_COUNT": str(counts["expired"]),
        "CP:VALID_HTML": valid_html,
        "CP:UNCONF_HTML": unconf_html,
        "CP:EXPIRED_HTML": expired_html,
        "CP:VALID_EMPTY_HIDDEN": "" if counts["valid"] == 0 else " hidden",
        "CP:VALID_EMPTY_TEXT": _esc(cfg["valid_empty"]),
        "CP:OFFICIAL_LINK": _esc(cfg["official_link"]),
        "CP:OFFICIAL_LABEL": _esc(cfg["official_label"]),
        "CP:OFFICIAL_NOTE": _esc(cfg["official_note"]),
        "CP:GUIDE_HTML": _guide_html(cfg, verified_label),
        "CP:NOTES_HTML": _notes_html(cfg, verified_label),
        "CP:FAQ_HTML": _faq_html(cfg),
        "CP:JSONLD": _jsonld(record, cfg, site_name, f"{origin}{base}"),
        "CP:RELATED_HTML": _related_html(game, base),
        "CP:OTHER_LINKS": _other_links_rail(game, base),
        "CP:FOOT_NOTE": _esc(
            f"리딤 코드 데이터는 {site_name} 공용 데이터(nexa-shared-data.js, 전체 점검 {verified_label})를 원본으로 게임별로 정리했습니다. "
            "공식 확인·미확인·만료를 나눠 표시하고, 공식 확인 코드라도 서버·계정·선착순·기간 등 조건에 따라 교환이 되지 않을 수 있습니다. "
            f"{site_name}는 엘리멘타·호요버스·쿠로게임즈와 무관한 비공식 정보 사이트이며 게임 이름과 상표는 각 권리자에게 있습니다."),
    }
    template = TEMPLATE.read_text(encoding="utf-8")
    text = _substitute(template, values)
    if hasattr(site, "unify_brand_assets"):
        text = site.unify_brand_assets(text)
    if hasattr(site, "unify_extra_chrome"):
        text = site.unify_extra_chrome(text, "codes", "ko")
    if hasattr(site, "inject_verify_tags"):
        text = site.inject_verify_tags(text)
    ga4 = site.ga4_snippet() if hasattr(site, "ga4_snippet") else ""
    if ga4 and "</body>" in text and "googletagmanager.com/gtag" not in text:
        text = text.replace("</body>", ga4 + "\n</body>", 1)
    leftover = re.findall(r"\{\{[^}]+\}\}", text)
    if leftover:
        raise ValueError(f"coupon page({game}): 치환되지 않은 자리표시자 {sorted(set(leftover))[:5]}")
    # 208-A: 본문·FAQ·JSON-LD 의 표시용 NEXA 를 사이트명으로 맞춥니다(템플릿 원본은 수정하지 않음).
    text = _brandify(text, site_name)
    return text


def _dist_dir(site) -> Path:
    mod = sys.modules.get(type(site).__module__)
    dist = getattr(mod, "DIST", None) if mod is not None else None
    return Path(dist) if dist is not None else (ROOT / "dist")


def _render_pages(site, records: list[dict]) -> None:
    data = load_shared_data()
    validate_shared_data(data)
    for record in records:
        cfg = PAGE_CONFIG[record["game"]]
        html_text = render_coupon_page(site, record, data, cfg)
        site.write(record["html_rel"], html_text)


# --------------------------------------------------------------------------- #
# 사이트맵·검색 색인·허브 링크 등록
# --------------------------------------------------------------------------- #
def _sitemap_entry(record: dict) -> str:
    loc = record["abs_url"]
    lang = record["lang"]
    return (
        "  <url>\n"
        f"    <loc>{loc}</loc>\n"
        f"    <lastmod>{record['updated']}</lastmod>\n"
        f'      <xhtml:link rel="alternate" hreflang="{lang}" href="{loc}"/>\n'
        f'      <xhtml:link rel="alternate" hreflang="x-default" href="{loc}"/>\n'
        "  </url>"
    )


def _inject_sitemap(site, records: list[dict]) -> None:
    path = _dist_dir(site) / "sitemap.xml"
    if not path.exists():
        raise RuntimeError("coupon_pages: dist/sitemap.xml 이 없어 쿠폰 페이지를 등록할 수 없습니다.")
    xml = path.read_text(encoding="utf-8")
    idx = xml.rfind("</urlset>")
    if idx < 0:
        raise RuntimeError("coupon_pages: sitemap.xml 에 </urlset> 이 없습니다.")
    blocks = []
    for record in records:
        if f"<loc>{record['abs_url']}</loc>" in xml:
            continue
        blocks.append(_sitemap_entry(record))
    if not blocks:
        return
    xml = xml[:idx] + "\n".join(blocks) + "\n" + xml[idx:]
    path.write_text(xml, encoding="utf-8")


def _hub_links_block(records: list[dict], base: str) -> str:
    items = "".join(
        f'<li><a href="{base}/codes/{r["game"]}/" data-cp-hub-link="{r["game"]}">'
        f'{_esc(PAGE_CONFIG[r["game"]]["game_label"])} 리딤 코드 <span class="nx-sp">전용 페이지</span></a></li>'
        for r in records)
    return (
        '<div class="nx-card" data-cp-game-links="1">\n'
        '      <div class="nx-ch"><h3>게임별 리딤 코드 페이지</h3></div>\n'
        '      <div class="nx-cb">\n'
        f'        <ul class="nx-linklist">{items}</ul>\n'
        '      </div>\n'
        '    </div>'
    )


def _inject_hub_links(site, records: list[dict]) -> None:
    path = _dist_dir(site) / "codes" / "index.html"
    if not path.exists():
        raise RuntimeError("coupon_pages: dist/codes/index.html 이 없어 게임별 페이지 링크를 넣을 수 없습니다.")
    text = path.read_text(encoding="utf-8")
    block = _hub_links_block(records, _base_path(site))
    if HUB_LINK_SENTINEL in text:
        text = text.replace(HUB_LINK_SENTINEL, block, 1)
    elif 'data-cp-game-links="1"' not in text:
        raise RuntimeError(
            "coupon_pages: site/extra/codes/index.html 에 <!--CP:GAME-LINKS--> 자리표시자가 없습니다.")
    path.write_text(text, encoding="utf-8")


def _append_search_entries(site, payload: dict, records: list[dict]) -> None:
    entries = payload.setdefault("entries", [])
    existing = {e.get("url") for e in entries if isinstance(e, dict)}
    for record in records:
        if record["url"] in existing:
            continue
        entries.append({
            "kind": "tool",
            "cat": "tool",
            "slug": "codes",
            "lang": record["lang"],
            "title": record["h1"],
            "sub": f"리딤 코드 센터 · {PAGE_CONFIG[record['game']]['game_label']}",
            "url": record["url"],
            "badge": record["search_badge"],
            "updated": record["updated"],
            "img": record["search_img"] or "",
            "color": record["search_color"] or "#0b7a55",
            "genre": record["search_genre"] or "",
            "ui": "ko",
            "keys": record["search_keys"],
        })


# --------------------------------------------------------------------------- #
# 진입점
# --------------------------------------------------------------------------- #
def register_coupon_pages(site) -> list[dict]:
    """build.py 가 site 초기화 뒤 1회 호출하는 진입점.

    페이지 렌더링·검색 색인·사이트맵·/codes/ 내부 링크를 등록하고 레코드 목록을 돌려줍니다.
    모듈 내부 오류는 잡지 않고 그대로 올립니다.
    """
    if getattr(site, "_coupon_pages_registered", False):
        return list(getattr(site, "coupon_pages", []))
    records = coupon_page_records(site)
    site.coupon_pages = records
    site._coupon_pages_registered = True

    orig_sitemap = site.build_sitemap

    def wrapped_build_sitemap() -> None:
        # clean 이후 시점 보장: sitemap을 쓰기 직전에 페이지를 멱등 렌더합니다.
        _render_pages(site, records)
        orig_sitemap()
        _inject_sitemap(site, records)

    site.build_sitemap = wrapped_build_sitemap

    orig_extra = site.build_extra

    def wrapped_build_extra() -> int:
        count = orig_extra()
        # build_extra 가 site/extra/codes/index.html 을 복사한 뒤에 링크 자리표시자를 치환합니다.
        if not getattr(site, "_coupon_pages_rendered", False):
            _render_pages(site, records)
            site._coupon_pages_rendered = True
        _inject_hub_links(site, records)
        return count

    site.build_extra = wrapped_build_extra

    orig_search = site.search_index

    def wrapped_search_index() -> dict:
        payload = orig_search()
        _append_search_entries(site, payload, records)
        return payload

    site.search_index = wrapped_search_index

    # build_sitemap 이 먼저 불리면 렌더 완료 표시
    orig_wrapped_sitemap = wrapped_build_sitemap
    return records


def _cli() -> int:
    """python3 scripts/coupon_pages.py — 데이터 검증·현재 분류 출력(읽기 전용)."""
    data = load_shared_data()
    validate_shared_data(data)
    audit = audit_shared_data(data)
    now = parse_verified_at(data["verified_at"])
    print(f"[coupon_pages] 데이터 점검 {data['verified_at']} · 코드 {len(data['active'])}+{len(data['expired'])}")
    for game in COUPON_GAMES:
        parts = partition_codes(data, game, now)
        print(f"  · {game}: 유효 {len(parts['valid'])} · 미확인 {len(parts['unconf'])} · 만료 {len(parts['expired'])}")
    print(f"  검증 리포트: 공식 표기·공식 URL 이 함께 확인되지 않은 '공식 확인' 코드 {len(audit['official_without_explicit_basis'])}건")
    for item in audit["official_without_explicit_basis"]:
        print("    -", item)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
