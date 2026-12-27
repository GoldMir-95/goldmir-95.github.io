#!/usr/bin/env python3
"""168-A — 0건 검색어 자동 클러스터링 & `missions` 시트 draft 우선순위 스코어러.

0건 검색어 집계(JSON/CSV)를 입력으로 받아
  ① 띄어쓰기·초성·유사어 변형을 자동 병합해 **수요 TOP 20** 클러스터를 산출하고
  ② PII 60+ 패턴을 차단한 뒤
  ③ Google Sheets `missions` 10열 **draft TSV**(검수 전 공개 금지)를 출력한다.

병합 규칙 (결정적 · 순서 무관)
  · spacing  — `첫신호` ↔ `첫 신호` 처럼 구두점·띄어쓰기만 다른 검색어(공백 제거형이 같음)
  · choseong — `ㅅㄱㅌ` ↔ `시계탑` 처럼 초성만으로 이뤄진 검색어가 다른 검색어의 초성과 같음
               (토막별 초성 혼용도 허용: `ㅅㄱㅌ 공략` ↔ `시계탑 공략`)
  · fuzzy    — 오타 변형: 길이 3~5 는 편집거리 1, 6 이상은 2 이하(같은 길이·첫 초성 같은 경우),
               또는 접두 관계(길이 차 1 · 짧은 쪽 4자 이상: `포켓몬챔피언` ↔ `포켓몬챔피언스`)
  · synonym  — `--synonyms` JSON 으로 넘긴 동의어 묶음(선택)

점수 (수요 우선순위)
  · 클러스터 수요 = 변형별 `count` 합. 동률이면 변형 수 많은 쪽 → 대표어 사전순.
  · 순위 상위 `--top`(기본 20) 개를 TOP N 으로 내고, 각 클러스터를 draft 행 1개로 만든다.

PII 가드
  · `scripts/search_pii_guard.py` 기본 8패턴 + 이 파일의 확장 66패턴 = **74개 명명 패턴**(60+).
  · 검사는 80자 절단 **전** 정규화 원문 전체에 한다(NFKC 사본 · 날짜는 전화 검사에서만 제거).
  · 걸린 검색어는 **제외**하고 원문은 어떤 출력에도 남기지 않는다 — 종류별 건수만 남긴다.

missions 10열 draft
  · 열 순서는 `scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 가 단일 출처:
    status, slug, title, aliases, next_action, location_or_requirement, steps,
    game_version, verified_at, source_url
  · `status` 는 항상 `draft`. `slug` = `zero-cluster-<hub|q>-<sha1(term_key)[:8]>`.
  · 가짜 사실 0 — title 은 "<검색어> 가이드", next_action·steps 는 검토 안내 문구뿐이고
    `game_version` 은 "미정", `source_url` 은 비운다. `verified_at` 은 초안 생성일(KST).

CLI
    python3 scripts/cluster_zero_queries.py \\
        --input zero_results.json \\
        --out-json reports/168a-zero-clusters.json \\
        --out-tsv reports/168a-missions-drafts.tsv \\
        --top 20 --as-of 2026-12-27T18:00:00+09:00 --strict

종료 코드: 0 성공 · 1 가드레일 위반(`--strict`) · 2 입력·인자 오류.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import search_pii_guard as base_pii  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

__all__ = [
    "SCHEMA",
    "SCHEMA_VERSION",
    "COLUMNS",
    "MAX_TERM_LEN",
    "PII_PATTERN_NAMES",
    "PII_PATTERN_COUNT",
    "detect_pii",
    "pii_pattern_names",
    "normalize",
    "squish",
    "initials",
    "levenshtein",
    "typo_limit",
    "load_rows",
    "cluster_terms",
    "build_drafts",
    "render_tsv",
    "check_guardrails",
    "main",
]

KST = dt.timezone(dt.timedelta(hours=9))
SCHEMA = "nexa-zero-query-clusters"
SCHEMA_VERSION = "1.0.0"
TASK = "168-A"

#: `missions` 10열 — `validate_missions_sheet.SHEET_COLUMNS` 와 같은 순서(단일 출처).
COLUMNS: tuple[str, ...] = tuple(vms.SHEET_COLUMNS)
MAX_TERM_LEN = 80
DRAFT_STATUS = "draft"

DRAFT_NEXT_ACTION = "공식 출처 확인 후 초안 작성·검토 (자동 생성 draft)"
DRAFT_LOCATION = "미정 — 공식 출처 확인 필요"
DRAFT_GAME_VERSION = "미정"
DRAFT_TITLE_SUFFIX = " 가이드"
DRAFT_STEPS_TEMPLATE = (
    "검색 0건 검색어 '{term}' — 공식 출처에서 관련 내용을 확인합니다.",
    "확인된 내용만으로 본문을 작성합니다(미확인 수치·날짜·버전 기재 금지).",
    "검증 후 status 를 published 로 바꾸고 verified_at·source_url 을 실제 값으로 갱신합니다.",
)

# --------------------------------------------------------------------------- #
# 문자열 정규화 — site/static/js/search.js · 129-A 와 같은 규칙
# --------------------------------------------------------------------------- #
CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
       "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
JAMO_ONLY_RE = re.compile(r"^[\u3131-\u314e]+$")
SQUASH_RE = re.compile(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+]+")
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def normalize(value: Any) -> str:
    """소문자 + NFKC(호환 자모 복원) + 구두점→공백 + 공백 1칸·trim."""
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKC", text.lower())
    text = "".join(CHO[ord(ch) - 0x1100] if 0x1100 <= ord(ch) <= 0x1112 else ch for ch in text)
    return SQUASH_RE.sub(" ", text).strip()


def squish(value: Any) -> str:
    """공백까지 지운 형태 — 띄어쓰기 무시 비교용."""
    return normalize(value).replace(" ", "")


def char_initial(ch: str) -> str:
    code = ord(ch)
    if 0xAC00 <= code <= 0xD7A3:
        return CHO[(code - 0xAC00) // 588]
    return ch


def initials(text: Any) -> str:
    """한글 음절을 초성으로 바꾼 초성열(공백 제외)."""
    out = []
    for ch in normalize(text):
        if ch == " ":
            continue
        out.append(char_initial(ch))
    return "".join(out)


def levenshtein(a: str, b: str, limit: int | None = None) -> int:
    if a == b:
        return 0
    if limit is not None and abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if cur[j] < best:
                best = cur[j]
        if limit is not None and best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def typo_limit(token: str) -> int:
    """search.ts typoLimit 와 같은 값: 2자 이하 0 · 3~5자 1 · 6자 이상 2."""
    if len(token) <= 2:
        return 0
    if len(token) <= 5:
        return 1
    return 2


# --------------------------------------------------------------------------- #
# PII 60+ 패턴 — 기본 8패턴(search_pii_guard) + 확장 패턴(이 파일)
# --------------------------------------------------------------------------- #
#: (pattern_name, kind, regex)
EXTENDED_PII_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    # --- 이메일 변형 (3) ---
    ("email_mailto", "email", re.compile(r"mailto:[^\s@]+@[^\s@]+", re.IGNORECASE)),
    ("email_obfuscated", "email", re.compile(
        r"[a-z0-9._%+-]+\s*(?:\[at\]|\(at\)|\[골뱅이\]|골뱅이)\s*[a-z0-9-]+\s*(?:\[dot\]|\(dot\)|\.)\s*[a-z]{2,}",
        re.IGNORECASE)),
    ("email_urlencoded", "email", re.compile(r"[a-z0-9._%+-]+%40[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)),
    # --- 전화번호 (9) ---
    ("phone_kr_mobile", "phone", re.compile(r"(?<![0-9])01[016789][-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_kr_area", "phone", re.compile(r"(?<![0-9])0[2-6][0-9]?[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_kr_tollfree", "phone", re.compile(r"(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_intl", "phone", re.compile(r"(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}")),
    ("phone_plus82", "phone", re.compile(r"\+82[-.\s]?0?[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}")),
    ("phone_kr_paren", "phone", re.compile(r"\(0[0-9]{1,2}\)\s?[0-9]{3,4}[-.\s]?[0-9]{4}")),
    ("phone_us_format", "phone", re.compile(r"(?<![0-9])\(\d{3}\)\s?\d{3}[-.\s]\d{4}(?![0-9])")),
    ("phone_satellite", "phone", re.compile(r"(?<![0-9])\+?[0-9]{2,3}[-.\s]?[0-9]{2,4}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{3,4}(?![0-9])")),
    # --- 신원 번호 (7 — 기본 rrn 패턴은 search_pii_guard 재사용) ---
    ("foreigner_registration", "foreigner_id", re.compile(r"(?<![0-9])[0-9]{6}[- ]?[5-8][0-9]{6}(?![0-9])")),
    ("id_context", "id_number", re.compile(
        r"(?:주민(?:등록)?번호|주민등록|외국인등록번호|여권번호|운전면허번호|면허번호)\s*[:：]?\s*[0-9A-Za-z-]{6,}")),
    ("passport_kr", "passport", re.compile(r"(?<![A-Za-z0-9])[MSROD][0-9]{8}(?![A-Za-z0-9])")),
    ("driver_license_kr", "driver_license", re.compile(
        r"(?<![0-9])[0-9]{2}[- ]?[0-9]{2}[- ]?[0-9]{6}[- ]?[0-9]{2}(?![0-9])")),
    ("ssn", "ssn", re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])")),
    ("business_reg_no", "business_no", re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{5}(?![0-9])")),
    ("student_employee_context", "id_number", re.compile(
        r"(?:학번|사번|사원번호|직번|교번)\s*[:：]?\s*[0-9]{2,}-?[0-9]{2,}")),
    # --- 카드 · 계좌 (9) ---
    ("card_generic", "card", re.compile(r"(?<![0-9])(?:[0-9]{4}[- ]?){3}[0-9]{1,4}(?![0-9])")),
    ("card_amex", "card", re.compile(r"(?<![0-9])3[47][0-9]{2}[- ]?[0-9]{6}[- ]?[0-9]{5}(?![0-9])")),
    ("card_diners", "card", re.compile(r"(?<![0-9])3(?:0[0-5]|[68][0-9])[0-9][- ]?[0-9]{6}[- ]?[0-9]{4}(?![0-9])")),
    ("card_cvc_context", "card", re.compile(r"(?:cvc|cvv|보안\s?코드)\s*[:：]?\s*[0-9]{3,4}", re.IGNORECASE)),
    ("card_expiry_context", "card", re.compile(
        r"(?:유효\s?기간|exp(?:iry)?(?:\s?date)?)\s*[:：]?\s*(?:0[1-9]|1[0-2])\s*/\s*[0-9]{2,4}", re.IGNORECASE)),
    ("account_long_digits", "account", re.compile(r"(?<![0-9])[0-9](?:[- ]?[0-9]){9,18}(?![0-9])")),
    ("account_with_bank", "account", re.compile(
        r"(?:국민은행|신한은행|하나은행|우리은행|농협은행|기업은행|카카오뱅크|토스뱅크|케이뱅크|수협은행|우체국|은행|계좌(?:번호)?|입금)\s*[:：]?\s*[0-9][0-9-]{6,}")),
    ("iban", "account", re.compile(r"(?<![A-Z0-9])[A-Z]{2}[0-9]{2}[A-Z0-9]{10,30}(?![A-Z0-9])")),
    ("swift_bic_context", "account", re.compile(r"(?:swift|bic)\s*[:：]?\s*[A-Z0-9]{8,11}", re.IGNORECASE)),
    # --- URL · 링크 (6) ---
    ("url_scheme", "url", re.compile(r"(?:https?://|www\.)", re.IGNORECASE)),
    ("url_domain", "url", re.compile(
        r"(?<![@a-z0-9.-])[a-z0-9-]+(?:\." 
        r"(?:co\.kr|com|net|org|io|kr|gg|ly|me|app|dev|xyz|info|biz|shop|site|top|link))"
        r"(?:/[^\s]*)?(?![a-z0-9-])", re.IGNORECASE)),
    ("url_query_token", "url_token", re.compile(
        r"[?&](?:token|access_token|refresh_token|id_token|key|api_key|apikey|sig|signature|session|sessionid|auth|code|pw|pwd|password|secret)=[^\s&#]+",
        re.IGNORECASE)),
    ("url_query_pii", "url_token", re.compile(
        r"[?&](?:email|mail|user|username|phone|tel|mobile|ssn|account)=[^\s&#]+", re.IGNORECASE)),
    ("url_basic_auth", "url_token", re.compile(r"https?://[^\s/:@]+:[^\s/@]+@", re.IGNORECASE)),
    ("contact_link", "url", re.compile(
        r"(?:discord\.gg/|discord\.com/invite|open\.kakao\.com|pf\.kakao\.com|t\.me/|wa\.me/|bit\.ly/|tinyurl\.com/|linktr\.ee/)",
        re.IGNORECASE)),
    # --- IP · MAC (6) ---
    ("ipv4", "ip", re.compile(
        r"(?<![0-9.])(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])"
        r"(?:\.(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])){3}(?![0-9.])")),
    ("ipv4_port", "ip", re.compile(
        r"(?<![0-9.])(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])"
        r"(?:\.(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])){3}:[0-9]{2,5}(?![0-9])")),
    ("ipv6_full", "ip", re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}(?![0-9A-Fa-f:])")),
    ("ipv6_compressed", "ip", re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{1,4}:){1,7}:(?:[0-9A-Fa-f]{1,4})?(?![0-9A-Fa-f:])")),
    ("ip_context", "ip", re.compile(
        r"(?:아이피|ip\s?(?:주소|address)?)\s*[:：]?\s*[0-9]{1,3}(?:\.[0-9]{1,3}){1,3}", re.IGNORECASE)),
    ("mac_address", "mac", re.compile(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])")),
    # --- API 키 · 비밀 토큰 (13) ---
    ("api_key_openai", "api_key", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}")),
    ("api_key_google", "api_key", re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{20,}")),
    ("api_key_github", "api_key", re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,}")),
    ("api_key_aws", "api_key", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])")),
    ("api_key_slack", "api_key", re.compile(r"(?<![A-Za-z0-9-])xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("api_key_stripe", "api_key", re.compile(r"(?<![A-Za-z0-9_])(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{10,}")),
    ("jwt_token", "api_key", re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer_token", "api_key", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{10,}=*", re.IGNORECASE)),
    ("private_key_block", "api_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("telegram_bot_token", "api_key", re.compile(r"(?<![0-9:])[0-9]{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])")),
    ("discord_webhook", "url_token", re.compile(r"https://(?:discord|discordapp)\.com/api/webhooks/", re.IGNORECASE)),
    ("generic_secret_assignment", "secret", re.compile(
        r"\b(?:api[_-]?key|apikey|secret|token|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
        r"private[_-]?key|session[_-]?key)\s*[:=]\s*[A-Za-z0-9._~+/-]{8,}", re.IGNORECASE)),
    ("korean_secret", "secret", re.compile(
        r"(?:비밀번호|비번|패스워드|암호|인증키|시크릿)\s*(?:는|은|:|=)?\s*[A-Za-z0-9!@#$%^&*._-]{6,}")),
    # --- 비밀번호 문맥 (4) ---
    ("password_english", "password", re.compile(r"\b(?:password|passwd|pwd)\s*[:=]\s*\S{4,}", re.IGNORECASE)),
    ("korean_password_context", "password", re.compile(r"(?:비밀번호|비번|패스워드)\s*(?:는|은)?\s*[:：=]\s*\S{2,}")),
    ("pin_context", "password", re.compile(r"(?:비밀\s?번호|핀\s?번호|pin)\s*(?:는|은)?\s*[:：=]?\s*[0-9]{4,6}(?![0-9])", re.IGNORECASE)),
    ("otp_context", "password", re.compile(r"(?:인증\s?번호|otp|일회용\s?비밀번호)\s*(?:는|은)?\s*[:：=]?\s*[0-9]{6,8}", re.IGNORECASE)),
    # --- 생년월일 (6) ---
    ("birth_context_full", "birthdate", re.compile(
        r"(?:생일|생년월일|출생일|출생|birth\s?day|birthday|dob|b-day)\s*(?:은|는|이|가|:|=)?\s*"
        r"(?:19|20)[0-9]{2}[-./]?[0-9]{1,2}[-./]?[0-9]{1,2}", re.IGNORECASE)),
    ("birth_context_short", "birthdate", re.compile(
        r"(?:생일|생년월일|출생일|birthday|dob)\s*(?:은|는|:|=)?\s*[0-9]{2}[-./][0-9]{1,2}[-./][0-9]{1,2}",
        re.IGNORECASE)),
    ("birth_context_six", "birthdate", re.compile(
        r"(?:생일|생년월일|출생일|birthday|dob)\s*(?:은|는|:|=)?\s*[0-9]{6}(?![0-9])", re.IGNORECASE)),
    ("birth_8digit", "birthdate", re.compile(
        r"(?<![0-9])(?:19[0-9]{2}|200[0-9]|201[0-5])(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])(?![0-9])")),
    ("birth_korean", "birthdate", re.compile(
        r"(?:생일|생년월일|출생일)\s*(?:은|는|이)?\s*[0-9]{4}\s?년\s?[0-9]{1,2}\s?월\s?[0-9]{1,2}\s?일")),
    ("birth_mmdd_context", "birthdate", re.compile(
        r"(?:생일|생년월일|birthday)\s*(?:은|는|:|=)?\s*(?:0[1-9]|1[0-2])[-./월]\s*(?:0[1-9]|[12][0-9]|3[01])",
        re.IGNORECASE)),
    # --- 주소 · 차량 · 지갑 (4) ---
    ("vehicle_plate_kr", "vehicle", re.compile(r"(?<![0-9A-Za-z가-힣])[0-9]{2,3}\s?[가-힣]\s?[0-9]{4}(?![0-9])")),
    ("address_context", "address", re.compile(
        r"(?:[가-힣]{2,}(?:로|길)\s?[0-9]{1,4}(?:-[0-9]{1,4})?|(?:동|읍|면)\s?[0-9]{1,4}(?:-[0-9]{1,4})?\s?(?:번지|호))")),
    ("btc_address", "wallet", re.compile(r"(?<![A-Za-z0-9])(?:bc1[a-z0-9]{25,39}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})(?![A-Za-z0-9])")),
    ("eth_address", "wallet", re.compile(r"(?<![A-Za-z0-9])0x[a-fA-F0-9]{40}(?![A-Za-z0-9])")),
)

#: 기본(search_pii_guard) 8 + 확장 60+ — 전체 60개 이상.
PII_PATTERN_COUNT: int = len(base_pii.PII_PATTERNS) + len(EXTENDED_PII_PATTERNS)
PII_PATTERN_NAMES: tuple[str, ...] = tuple(
    [str(name) for name, _rx in base_pii.PII_PATTERNS] + [name for name, _kind, _rx in EXTENDED_PII_PATTERNS]
)
PII_KINDS: tuple[str, ...] = tuple(dict.fromkeys(
    [("phone" if str(name).startswith("phone") else str(name)) for name, _rx in base_pii.PII_PATTERNS]
    + [kind for _name, kind, _rx in EXTENDED_PII_PATTERNS]
))

_DATE_ONLY_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")
#: 게임 통계 사이트처럼 검색어로 흔한 안전 도메인 — url 패턴이 이것만 잡으면 PII 로 보지 않는다.
_SAFE_DOMAIN_RE = re.compile(r"(?<![a-z0-9.-])op\.gg(?![a-z0-9-])", re.IGNORECASE)


def _scan_patterns(text: Any) -> list[str]:
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return []
    probe = _SAFE_DOMAIN_RE.sub(" ", probe)
    probe_no_date = _DATE_ONLY_RE.sub(" ", probe)
    names: list[str] = []
    for name, rx in base_pii.PII_PATTERNS:
        hay = probe_no_date if str(name).startswith("phone") else probe
        if rx.search(hay) is not None:
            names.append(str(name))
    for name, kind, rx in EXTENDED_PII_PATTERNS:
        hay = probe_no_date if kind in ("phone", "account") else probe
        if rx.search(hay) is not None:
            names.append(name)
    return names


def pii_pattern_names(text: Any) -> list[str]:
    """검색어에서 걸린 PII 패턴 이름 목록(원문은 돌려주지 않는다)."""
    return _scan_patterns(text)


def detect_pii(text: Any) -> list[str]:
    """검색어에서 걸린 PII 종류 목록(기본 8패턴 + 확장 패턴, NFKC 사본에 적용)."""
    if text is None:
        return []
    kinds: list[str] = []
    try:
        for kind in base_pii.pii_kinds(text):
            k = "phone" if str(kind).startswith("phone") else str(kind)
            if k not in kinds:
                kinds.append(k)
    except Exception:  # pragma: no cover — 방어
        pass
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return kinds
    probe = _SAFE_DOMAIN_RE.sub(" ", probe)
    probe_no_date = _DATE_ONLY_RE.sub(" ", probe)
    for _name, kind, rx in EXTENDED_PII_PATTERNS:
        hay = probe_no_date if kind in ("phone", "account") else probe
        if rx.search(hay) is not None and kind not in kinds:
            kinds.append(kind)
    return kinds


# --------------------------------------------------------------------------- #
# 입력 로드
# --------------------------------------------------------------------------- #
TERM_KEYS = ("query_norm", "query_safe", "query", "term", "search_term", "keyword", "term_key", "q")
COUNT_KEYS = ("zero_results", "zero_count", "zero_result_count", "zeros", "empty_count", "empty", "count", "n", "hits", "searches")
HUB_KEYS = ("hub", "hub_slug", "game_slug", "game")
#: 한국어 게임 이름 → NEXA 허브 slug (slug 접두·리포트용, 점수와 무관)
HUB_ALIASES = {
    "lol": "lol", "롤": "lol", "lol 증바람": "lol", "리그 오브 레전드": "lol",
    "tft": "tft", "전략적 팀 전투": "tft",
    "명조": "wuwa", "wuwa": "wuwa",
    "원신": "genshin", "genshin": "genshin",
    "스타레일": "starrail", "붕괴 스타레일": "starrail", "starrail": "starrail",
    "실버 팰리스": "silver-palace", "silver palace": "silver-palace", "silver-palace": "silver-palace",
    "포켓몬": "pokemon", "포켓몬 챔피언스": "pokemon", "pokemon": "pokemon",
    "메이플": "maplestory", "메이플스토리": "maplestory", "maplestory": "maplestory",
    "슬더스2": "sts2", "sts2": "sts2",
    "아난타": "ananta", "ananta": "ananta",
    "gta 6": "gta-6", "gta6": "gta-6", "gta-6": "gta-6",
    "아크 레이더스": "arc-raiders", "arc raiders": "arc-raiders", "arc-raiders": "arc-raiders",
    "팰월드 모바일": "palworld-mobile", "palworld mobile": "palworld-mobile",
    "데드넷": "dednet", "dednet": "dednet",
}


def _first_value(row: dict[str, Any], keys: Iterable[str]) -> Any:
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    for key in keys:
        if key in lower and lower[key] not in (None, ""):
            return lower[key]
    return None


def _parse_count(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return int(value) if value >= 0 else None
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return int(number) if number >= 0 else None


def _hub_slug(value: Any) -> str | None:
    if value is None:
        return None
    raw = " ".join(str(value).split()).strip().lower()
    if not raw:
        return None
    if raw in HUB_ALIASES:
        return HUB_ALIASES[raw]
    if _SLUG_RE.match(raw) and len(raw) <= 24:
        return raw
    return None


def _flatten_payload(payload: Any) -> list[dict[str, Any]]:
    """운영 SQL 결과(section,row_no,data) · {rows:[...]} · 행 배열을 행 목록으로 편다."""
    if isinstance(payload, list):
        out: list[dict[str, Any]] = []
        for item in payload:
            if isinstance(item, dict) and isinstance(item.get("data"), dict):
                merged = dict(item["data"])
                if "section" in item and "_section" not in merged:
                    merged["_section"] = item["section"]
                out.append(merged)
            elif isinstance(item, dict):
                out.append(item)
        return out
    if isinstance(payload, dict):
        for key in ("rows", "data", "items", "queries", "terms", "top20", "events", "zero_queries"):
            value = payload.get(key)
            if isinstance(value, list):
                return _flatten_payload(value)
        # 단일 행 객체
        if any(k in payload for k in TERM_KEYS):
            return [payload]
    return []


def load_rows(path: pathlib.Path, fmt: str = "auto") -> tuple[list[dict[str, Any]], str]:
    """입력 파일(JSON/CSV)을 행 딕셔너리 목록으로 읽는다. 반환: (rows, format)."""
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if fmt == "auto":
        fmt = "json" if suffix == ".json" else "csv" if suffix == ".csv" else "json"
    if fmt == "json":
        payload = json.loads(text)
        return _flatten_payload(payload), fmt
    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(text))
        rows: list[dict[str, Any]] = []
        for row in reader:
            if "data" in row and row["data"] and (row.get("section") is not None or "row_no" in row):
                try:
                    cell = json.loads(row["data"])
                except (TypeError, json.JSONDecodeError):
                    cell = None
                if isinstance(cell, dict):
                    if row.get("section") is not None:
                        cell.setdefault("_section", row["section"])
                    rows.append(cell)
                    continue
            rows.append(dict(row))
        return rows, fmt
    raise ValueError(f"지원하지 않는 형식: {fmt}")


def _row_term(row: dict[str, Any]) -> str | None:
    value = _first_value(row, TERM_KEYS)
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return None
    text = " ".join(str(value).split()).strip()
    return text or None


# --------------------------------------------------------------------------- #
# 클러스터링
# --------------------------------------------------------------------------- #
@dataclass
class TermRow:
    term: str
    norm: str
    sq: str
    init: str
    count: int = 0
    hubs: Counter = field(default_factory=Counter)

    def tokens(self) -> list[str]:
        return self.norm.split(" ") if self.norm else []


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def _choseong_match(a: TermRow, b: TermRow) -> bool:
    """초성 검색어(전체 또는 토막)가 다른 검색어의 초성열과 맞는지."""
    if a.sq == b.sq:
        return False
    if JAMO_ONLY_RE.match(a.sq) and a.sq == b.init:
        return True
    if JAMO_ONLY_RE.match(b.sq) and b.sq == a.init:
        return True
    ta, tb = a.tokens(), b.tokens()
    if len(ta) != len(tb) or len(ta) < 2:
        return False
    used = False
    for x, y in zip(ta, tb):
        if x == y:
            continue
        if JAMO_ONLY_RE.match(x) and len(x) >= 2 and x == initials(y):
            used = True
            continue
        if JAMO_ONLY_RE.match(y) and len(y) >= 2 and y == initials(x):
            used = True
            continue
        return False
    return used


def _fuzzy_match(a: TermRow, b: TermRow) -> bool:
    """오타 변형 — 같은 길이 편집거리 또는 접두 관계(길이 차 1)."""
    if a.sq == b.sq:
        return False
    la, lb = len(a.sq), len(b.sq)
    if min(la, lb) < 3:
        return False
    if la == lb:
        if char_initial(a.sq[0]) != char_initial(b.sq[0]):
            return False
        return levenshtein(a.sq, b.sq, typo_limit(a.sq)) <= typo_limit(a.sq)
    shorter, longer = (a.sq, b.sq) if la < lb else (b.sq, a.sq)
    if len(longer) - len(shorter) == 1 and len(shorter) >= 4 and longer.startswith(shorter):
        return True
    return False


def _load_synonyms(path: pathlib.Path | None) -> list[list[str]]:
    """동의어 묶음 — {"groups": [["a","b"], ...]} 또는 {"canonical": ["v1", "v2"]} 또는 [["a","b"]]. """
    if path is None:
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    groups: list[list[str]] = []
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, list) and len(item) >= 2:
                groups.append([str(x) for x in item])
    elif isinstance(payload, dict):
        raw = payload.get("groups")
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, list) and len(item) >= 2:
                    groups.append([str(x) for x in item])
        for key, value in payload.items():
            if key == "groups":
                continue
            if isinstance(value, list) and value:
                groups.append([str(key)] + [str(x) for x in value])
    cleaned: list[list[str]] = []
    for group in groups:
        sqs = [squish(x) for x in group if squish(x)]
        if len(sqs) >= 2:
            cleaned.append(sqs)
    return cleaned


def cluster_terms(
    rows: list[dict[str, Any]],
    *,
    synonyms: list[list[str]] | None = None,
) -> dict[str, Any]:
    """행 목록 → 정규화·PII 차단·병합 클러스터. 원문 PII 는 결과에 남기지 않는다."""
    synonyms = synonyms or []
    skipped: Counter = Counter()
    pii_kinds: Counter = Counter()
    pii_patterns: Counter = Counter()
    blocked = 0
    blocked_events = 0

    aggregated: dict[str, TermRow] = {}
    rows_used = 0
    for row in rows:
        if not isinstance(row, dict):
            skipped["not_object"] += 1
            continue
        # 운영 SQL 결과(section,row_no,data)가 그대로 들어와도 data 안의 행을 읽는다.
        if isinstance(row.get("data"), dict):
            nested = dict(row["data"])
            if "_section" not in nested and row.get("section") is not None:
                nested["_section"] = row["section"]
            row = nested
        term_raw = _row_term(row)
        if term_raw is None:
            skipped["missing_term"] += 1
            continue
        # PII 검사는 80자 절단 전 원문 전체에 한다.
        names = pii_pattern_names(term_raw)
        if names:
            blocked += 1
            count_guess = _parse_count(_first_value(row, COUNT_KEYS)) or 1
            blocked_events += count_guess
            for name in names:
                pii_patterns[name] += 1
            for kind in detect_pii(term_raw):
                pii_kinds[kind] += 1
            continue

        norm = normalize(term_raw)
        if not norm:
            skipped["empty_after_normalize"] += 1
            continue
        if len(norm) > MAX_TERM_LEN:
            norm = norm[:MAX_TERM_LEN].rstrip()
        if not norm:
            skipped["empty_after_truncate"] += 1
            continue
        display = term_raw[:MAX_TERM_LEN].rstrip() or norm
        count = _parse_count(_first_value(row, COUNT_KEYS))
        count = 1 if count is None else count
        rows_used += 1

        row_obj = aggregated.get(norm)
        if row_obj is None:
            row_obj = TermRow(term=display, norm=norm, sq=squish(norm), init=initials(norm))
            aggregated[norm] = row_obj
        row_obj.count += count
        hub = _hub_slug(_first_value(row, HUB_KEYS) or row.get("_section"))
        if hub:
            row_obj.hubs[hub] += count

    terms = list(aggregated.values())
    terms.sort(key=lambda t: (-t.count, t.norm))

    n = len(terms)
    uf = UnionFind(n)

    def union_by(pred: Any) -> None:
        for i in range(n):
            for j in range(i + 1, n):
                if uf.find(i) == uf.find(j):
                    continue
                if pred(terms[i], terms[j]):
                    uf.union(i, j)

    # 1) 띄어쓰기·구두점만 다른 검색어 (공백 제거형이 같음)
    by_sq: dict[str, int] = {}
    for i, t in enumerate(terms):
        if t.sq in by_sq:
            uf.union(i, by_sq[t.sq])
        else:
            by_sq[t.sq] = i

    # 2) 초성 — 초성만으로 이뤄진 검색어 ↔ 다른 검색어의 초성열
    by_init: dict[str, list[int]] = {}
    for i, t in enumerate(terms):
        by_init.setdefault(t.init, []).append(i)
    for i, t in enumerate(terms):
        if JAMO_ONLY_RE.match(t.sq) and len(t.sq) >= 2:
            for j in by_init.get(t.sq, []):
                if j != i and terms[j].sq != t.sq:
                    uf.union(i, j)
    # 토막 초성 혼용(예: `ㅅㄱㅌ 공략` ↔ `시계탑 공략`) — 토막 수가 같은 것끼리만 비교
    by_token_count: dict[int, list[int]] = {}
    for i, t in enumerate(terms):
        by_token_count.setdefault(len(t.tokens()), []).append(i)
    for ids in by_token_count.values():
        if len(ids) < 2 or ids[0] == 0:
            continue
        if len(ids) > 400:  # 안전 상한 — 초대형 입력은 토막 초성 혼용을 생략한다
            continue
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                i, j = ids[x], ids[y]
                if uf.find(i) != uf.find(j) and _choseong_match(terms[i], terms[j]):
                    uf.union(i, j)

    # 3) fuzzy — 같은 길이(첫 초성 같음) 편집거리 · 접두 관계(길이 차 1)
    by_len_initial: dict[tuple[int, str], list[int]] = {}
    for i, t in enumerate(terms):
        by_len_initial.setdefault((len(t.sq), char_initial(t.sq[0]) if t.sq else ""), []).append(i)
    for ids in by_len_initial.values():
        if len(ids) < 2:
            continue
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                i, j = ids[x], ids[y]
                if uf.find(i) == uf.find(j):
                    continue
                a, b = terms[i], terms[j]
                la = len(a.sq)
                if la < 3 or la != len(b.sq):
                    continue
                if levenshtein(a.sq, b.sq, typo_limit(a.sq)) <= typo_limit(a.sq):
                    uf.union(i, j)
    prefix_map: dict[str, int] = {}
    for i, t in enumerate(terms):
        if len(t.sq) >= 5:
            prefix_map.setdefault(t.sq[:-1], i)
    for i, t in enumerate(terms):
        j = prefix_map.get(t.sq)
        if j is not None and j != i:
            uf.union(i, j)

    # 4) synonym — --synonyms 묶음
    via_synonym: set[tuple[int, int]] = set()
    for group in synonyms:
        member_ids = [i for i, t in enumerate(terms) if t.sq in group]
        for k in range(1, len(member_ids)):
            uf.union(member_ids[0], member_ids[k])
        for x in range(len(member_ids)):
            for y in range(x + 1, len(member_ids)):
                via_synonym.add((member_ids[x], member_ids[y]))

    # 클러스터 묶기
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(uf.find(i), []).append(i)

    def variant_reason(member: TermRow, rep: TermRow, both_ids: tuple[int, int]) -> str:
        if member.norm == rep.norm:
            return "exact"
        if member.sq == rep.sq:
            return "spacing"
        if _choseong_match(member, rep):
            return "choseong"
        if _fuzzy_match(member, rep):
            return "fuzzy"
        if both_ids in via_synonym or (both_ids[1], both_ids[0]) in via_synonym:
            return "synonym"
        for group in synonyms:
            if member.sq in group and rep.sq in group:
                return "synonym"
        return "linked"

    clusters: list[dict[str, Any]] = []
    for root, ids in groups.items():
        members = [terms[i] for i in ids]
        total = sum(m.count for m in members)
        # 대표어: 수요 최다 → 짧은 표시 → 사전순
        rep = sorted(ids, key=lambda i: (-terms[i].count, len(terms[i].term), terms[i].term))[0]
        rep_term = terms[rep]
        variants: list[dict[str, Any]] = []
        methods: list[str] = []
        for i in sorted(ids, key=lambda k: (-terms[k].count, terms[k].term)):
            m = terms[i]
            reason = "exact" if i == rep else variant_reason(m, rep_term, (i, rep))
            variants.append({"term": m.term, "count": m.count, "merged_by": reason})
            if reason != "exact" and reason not in methods:
                methods.append(reason)
        hub_counter: Counter = Counter()
        for m in members:
            hub_counter.update(m.hubs)
        clusters.append({
            "term": rep_term.term,
            "term_key": rep_term.sq,
            "norm": rep_term.norm,
            "total": total,
            "variants": variants,
            "variant_count": len(members),
            "merged_by": methods,
            "hubs": dict(hub_counter),
            "hub": (hub_counter.most_common(1)[0][0] if hub_counter else None),
        })

    clusters.sort(key=lambda c: (-c["total"], -c["variant_count"], c["term_key"], c["term"]))
    for rank, cluster in enumerate(clusters, 1):
        cluster["rank"] = rank

    return {
        "clusters": clusters,
        "terms_used": len(terms),
        "rows_used": rows_used,
        "rows_total": len(rows),
        "skipped": dict(skipped),
        "pii": {
            "pattern_count": PII_PATTERN_COUNT,
            "blocked_terms": blocked,
            "blocked_events": blocked_events,
            "kinds": dict(pii_kinds),
            "patterns": dict(pii_patterns),
        },
    }


# --------------------------------------------------------------------------- #
# missions 10열 draft
# --------------------------------------------------------------------------- #
def make_slug(term_key: str, hub: str | None) -> str:
    prefix = hub if hub and _SLUG_RE.match(hub) else "q"
    digest = hashlib.sha1(term_key.encode("utf-8")).hexdigest()[:8]
    return f"zero-cluster-{prefix}-{digest}"


def build_drafts(
    clusters: list[dict[str, Any]],
    *,
    as_of_date: str,
    top: int = 20,
    existing_slugs: set[str] | None = None,
) -> list[dict[str, Any]]:
    """상위 클러스터 → missions 10열 draft 행(JSON 모양, alias·steps 는 목록)."""
    existing = existing_slugs or set()
    drafts: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for cluster in clusters[:top]:
        term = str(cluster["term"]).strip()
        hub = cluster.get("hub")
        slug = make_slug(str(cluster["term_key"]), hub)
        if slug in existing or slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        title_term = term if len(term) <= 48 else term[:48].rstrip()
        aliases = [str(v["term"]) for v in cluster["variants"] if str(v["term"]) != term]
        # 같은 표시어 중복 제거(대소문자 무시) · 최대 10개
        unique_aliases: list[str] = []
        seen_terms: set[str] = set()
        for alias in aliases:
            key = alias.lower()
            if key in seen_terms or not alias.strip():
                continue
            seen_terms.add(key)
            unique_aliases.append(alias)
        draft = {
            "status": DRAFT_STATUS,
            "slug": slug,
            "title": f"{title_term}{DRAFT_TITLE_SUFFIX}",
            "aliases": unique_aliases[:10],
            "next_action": DRAFT_NEXT_ACTION,
            "location_or_requirement": DRAFT_LOCATION,
            "steps": [step.format(term=title_term) for step in DRAFT_STEPS_TEMPLATE],
            "game_version": DRAFT_GAME_VERSION,
            "verified_at": as_of_date,
            "source_url": None,
        }
        drafts.append(draft)
    return drafts


def render_tsv(drafts: list[dict[str, Any]]) -> str:
    """draft 행 목록 → Google Sheets 복붙용 10열 TSV(헤더 1줄 포함 · RFC 4180 탭 구분)."""
    buf = io.StringIO()
    writer = csv.writer(buf, dialect="excel-tab", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(list(COLUMNS))
    for draft in drafts:
        sheet_row = vms.to_sheet_row(draft)
        writer.writerow([sheet_row.get(col, "") for col in COLUMNS])
    return buf.getvalue()


def check_guardrails(result: dict[str, Any]) -> list[str]:
    """draft·클러스터 결과의 가드레일 위반 목록(빈 목록 = 통과)."""
    problems: list[str] = []
    drafts = result.get("drafts")
    if not isinstance(drafts, list):
        return ["drafts 가 배열이 아닙니다"]
    seen: set[str] = set()
    for idx, draft in enumerate(drafts):
        if not isinstance(draft, dict):
            problems.append(f"drafts[{idx}] 가 객체가 아닙니다")
            continue
        if draft.get("status") != DRAFT_STATUS:
            problems.append(f"drafts[{idx}] status 가 draft 가 아닙니다: {draft.get('status')!r}")
        slug = draft.get("slug")
        if not isinstance(slug, str) or not _SLUG_RE.match(slug):
            problems.append(f"drafts[{idx}] slug 형식 오류: {slug!r}")
        elif slug in seen:
            problems.append(f"drafts[{idx}] slug 중복: {slug}")
        else:
            seen.add(slug)
        if set(draft.keys()) - {"status", "slug", "title", "aliases", "next_action",
                                 "location_or_requirement", "steps", "game_version",
                                 "verified_at", "source_url"}:
            problems.append(f"drafts[{idx}] 10열 밖 필드가 있습니다: {sorted(set(draft.keys()) - set(COLUMNS))}")
        # 시트 셀 왕복 → 검증기 규칙
        sheet_row = vms.to_sheet_row(draft)
        roundtrip = vms.from_sheet_row(sheet_row)
        for issue in vms.validate_row(roundtrip, idx):
            problems.append(issue)
        # PII 가 draft 문구에 남아 있으면 안 된다
        for key in ("title", "next_action", "location_or_requirement", "game_version"):
            if pii_pattern_names(draft.get(key)):
                problems.append(f"drafts[{idx}] {key} 에 PII 패턴이 남았습니다")
        for alias in draft.get("aliases") or []:
            if pii_pattern_names(alias):
                problems.append(f"drafts[{idx}] aliases 에 PII 패턴이 남았습니다")
        for step in draft.get("steps") or []:
            if pii_pattern_names(step):
                problems.append(f"drafts[{idx}] steps 에 PII 패턴이 남았습니다")
    if len(drafts) > 20:
        problems.append(f"drafts 가 20개를 넘습니다: {len(drafts)}")
    for idx, cluster in enumerate(result.get("top") or []):
        total = cluster.get("total")
        if not isinstance(total, int) or total <= 0:
            problems.append(f"top[{idx}] total 이 양의 정수가 아닙니다: {total!r}")
    return problems


def _as_of(value: str | None) -> dt.datetime:
    if not value:
        return dt.datetime.now(KST).replace(microsecond=0)
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST)


def _markdown(result: dict[str, Any]) -> str:
    lines = [
        f"# NEXA 0건 검색어 클러스터 TOP {len(result.get('top') or [])} (168-A)",
        "",
        f"- 생성 {result.get('generated_at')} · 입력 행 {result.get('input', {}).get('rows_total')} "
        f"· 사용 {result.get('terms_used')} · PII 차단 {result.get('pii', {}).get('blocked_terms')} "
        f"(패턴 {result.get('pii', {}).get('pattern_count')})",
        "",
        "| 순위 | 대표 검색어 | 합계 | 변형 | 병합 | 허브 |",
        "|---:|---|---:|---:|---|---|",
    ]
    for cluster in result.get("top") or []:
        lines.append(
            f"| {cluster['rank']} | {cluster['term']} | {cluster['total']} | {cluster['variant_count']} "
            f"| {', '.join(cluster['merged_by']) or '-'} | {cluster.get('hub') or '-'} |")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="168-A 0건 검색어 클러스터링 → missions 10열 draft TSV")
    parser.add_argument("--input", required=True, help="0건 검색어 집계 JSON/CSV")
    parser.add_argument("--format", choices=("auto", "json", "csv"), default="auto")
    parser.add_argument("--top", type=int, default=20, help="상위 클러스터 수(기본 20)")
    parser.add_argument("--out-json", default=None, help="클러스터 리포트 JSON 경로")
    parser.add_argument("--out-tsv", default=None, help="missions 10열 draft TSV 경로")
    parser.add_argument("--out-md", default=None, help="Markdown 요약 경로")
    parser.add_argument("--as-of", default=None, help="기준 시각 ISO8601(기본 지금 KST)")
    parser.add_argument("--synonyms", default=None, help="동의어 묶음 JSON(선택)")
    parser.add_argument("--existing-slugs", default=None, help="이미 시트에 있는 slug 목록(줄 단위 텍스트)")
    parser.add_argument("--strict", action="store_true", help="가드레일 위반 시 종료 코드 1")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    input_path = pathlib.Path(args.input)
    if not input_path.is_file():
        print(f"[168a] 입력 파일 없음: {input_path}", file=sys.stderr)
        return 2
    if args.top < 1 or args.top > 20:
        print("[168a] --top 은 1~20 이어야 합니다", file=sys.stderr)
        return 2

    try:
        rows, fmt = load_rows(input_path, args.format)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"[168a] 입력 읽기 실패: {exc}", file=sys.stderr)
        return 2

    try:
        synonyms = _load_synonyms(pathlib.Path(args.synonyms) if args.synonyms else None)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"[168a] --synonyms 읽기 실패: {exc}", file=sys.stderr)
        return 2

    existing_slugs: set[str] = set()
    if args.existing_slugs:
        try:
            existing_slugs = {
                line.strip() for line in pathlib.Path(args.existing_slugs).read_text(encoding="utf-8").splitlines()
                if line.strip()
            }
        except OSError as exc:
            print(f"[168a] --existing-slugs 읽기 실패: {exc}", file=sys.stderr)
            return 2

    as_of = _as_of(args.as_of)
    as_of_date = as_of.date().isoformat()

    clustered = cluster_terms(rows, synonyms=synonyms)
    clusters = clustered["clusters"]
    top_clusters = clusters[: args.top]
    drafts = build_drafts(clusters, as_of_date=as_of_date, top=args.top, existing_slugs=existing_slugs)

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": SCHEMA,
        "task": TASK,
        "generated_at": as_of.isoformat(),
        "as_of_date": as_of_date,
        "input": {
            "path": str(input_path),
            "format": fmt,
            "rows_total": clustered["rows_total"],
            "rows_used": clustered["rows_used"],
            "terms_used": clustered["terms_used"],
            "skipped": clustered["skipped"],
        },
        "pii": clustered["pii"],
        "normalization": {
            "rules": ["nfkc", "lowercase", "punctuation_to_space", "squish_space", "choseong", "fuzzy", "synonym"],
            "typo_limit": {"<=2": 0, "3-5": 1, ">=6": 2},
            "max_term_len": MAX_TERM_LEN,
            "synonym_groups": len(synonyms),
        },
        "clusters": {"total": len(clusters), "shown": len(top_clusters), "top_n": args.top},
        "top": top_clusters,
        "drafts": drafts,
        "guardrails": {
            "auto_publish": False,
            "draft_status_only": True,
            "mutates_source_data": False,
            "columns": list(COLUMNS),
        },
    }
    problems = check_guardrails(result)
    result["guardrails"]["problems"] = problems
    result["guardrails"]["ok"] = not problems

    if args.out_json:
        out_json = pathlib.Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.out_tsv:
        out_tsv = pathlib.Path(args.out_tsv)
        out_tsv.parent.mkdir(parents=True, exist_ok=True)
        out_tsv.write_text(render_tsv(drafts), encoding="utf-8")
    if args.out_md:
        out_md = pathlib.Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(_markdown(result), encoding="utf-8")

    print(
        f"[168a] 행 {clustered['rows_total']} → 용어 {clustered['terms_used']} → 클러스터 {len(clusters)} "
        f"· TOP {len(top_clusters)} · draft {len(drafts)} · PII 차단 {clustered['pii']['blocked_terms']} "
        f"(패턴 {PII_PATTERN_COUNT}) · 가드레일 {'OK' if not problems else '위반 ' + str(len(problems))}"
    )
    if problems:
        for problem in problems:
            print(f"[168a] 가드레일: {problem}", file=sys.stderr)
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
