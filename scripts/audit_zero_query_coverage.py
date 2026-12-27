#!/usr/bin/env python3
"""180-A — 0건 검색어 → 기존 커버리지 판정 · 신규 공략 후보 자동 분리 (읽기 전용).

`168-A scripts/cluster_zero_queries.py --out-json` 의 출력 JSON(0건 검색어 클러스터) 또는
같은 모양의 `--input` JSON 을 읽어, 클러스터마다

  ① **이미 커버됨(covered)** — `data/**` 의 공개 콘텐츠(미션·퍼즐 가이드·캐릭터·보스·속성·
     LoL/TFT 메타·가이드·허브 이름/별칭·공개 도구 제목/키워드)에 이미 있는 항목.
     별칭(alias) · 띄어쓰기(spacing) · 한글 초성(choseong: `ㅅㄱㅌ` ↔ `시계탑`) ·
     일반 접미어(`공략`·`가이드`·`티어표`…) · 접두(포켓몬챔피언 ↔ 포켓몬챔피언스) ·
     토큰 포함 으로 맞춰 본다.
  ② **신규 공략 필요(needs_new_guide)** — 어디에도 안 맞는 항목.
  ③ **PII 차단** — 신규 항목만 **74개 명명 패턴**(116-A `search_pii_guard` 기본 8 +
     168-A 확장 66)으로 다시 검사한다. 80자 절단 전 정규화 원문 전체에 적용하고,
     걸린 항목은 제외하며 원문은 어떤 출력에도 남기지 않는다(종류·패턴 이름·해시만).

그리고 ② 중 PII 를 통과한 안전한 항목만 **Google Sheets `missions` 10열** 초안으로 만든다.
  · 열 순서는 `scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 단일 출처.
  · `status` 는 입력에 무엇이 있든 **항상 `draft`** (자동 공개 없음).
  · `slug` = `zero-audit-<hub|q>-<sha1(term_key)[:8]>` — 기존 `missions` slug 와 겹치면 제외.
  · 가짜 사실 0 — `title` 은 "<검색어> 가이드", `next_action`·`location_or_requirement`·
    `steps` 는 검토 안내 문구뿐, `game_version` 은 "미정", `source_url` 은 비운다.
    `verified_at` 은 초안 생성일(기준일 KST).

미병합 파일(예: PR #297 `data/lol/duo-synergy.json`)은 없으면 `missing` 으로 정직하게
표기하고 크래시 없이 계속 진행한다(있는 파일만 색인에 더한다).

CLI
    python3 scripts/audit_zero_query_coverage.py --input clusters.json --json
    python3 scripts/audit_zero_query_coverage.py --input clusters.json --out-tsv reports/180a-new-guides.tsv
    python3 scripts/audit_zero_query_coverage.py --input clusters.json --json --out-json reports/180a-coverage.json --strict

종료 코드: 0 정상 · 1 `--strict` 가드레일 위반 · 2 입력 오류.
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
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import search_pii_guard as base_pii  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

TASK = "180-A"
SCHEMA = "nexa-zero-query-coverage-audit"
SCHEMA_VERSION = "1.0.0"
KST = dt.timezone(dt.timedelta(hours=9))

#: missions 10열 — validate_missions_sheet.SHEET_COLUMNS 가 단일 출처.
COLUMNS: tuple[str, ...] = tuple(vms.SHEET_COLUMNS)
DRAFT_STATUS = "draft"
MAX_TERM_LEN = 80
DRAFT_SLUG_PREFIX = "zero-audit"

DRAFT_NEXT_ACTION = "공식 출처 확인 후 초안 작성·검토 (자동 생성 draft)"
DRAFT_LOCATION = "미정 — 공식 출처 확인 필요"
DRAFT_GAME_VERSION = "미정"
DRAFT_TITLE_SUFFIX = " 가이드"
DRAFT_STEPS_TEMPLATE = (
    "검색 0건 검색어 '{term}' — 공식 출처에서 관련 내용을 확인합니다.",
    "확인된 내용만으로 본문을 작성합니다(미확인 수치·날짜·버전 기재 금지).",
    "검증 후 status 를 published 로 바꾸고 verified_at·source_url 을 실제 값으로 갱신합니다.",
)

#: 미병합일 수 있는 데이터 파일 — 없으면 missing 으로 표기한다.
OPTIONAL_DATA_FILES: tuple[str, ...] = (
    "data/lol/duo-synergy.json",
)

# --------------------------------------------------------------------------- #
# 문자열 정규화 (168-A cluster_zero_queries.py · search.js 와 같은 규칙)
# --------------------------------------------------------------------------- #
CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
JAMO_ONLY_RE = re.compile(r"^[\u3131-\u314e]+$")
SQUASH_RE = re.compile(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+~!?\[\]]+")
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

#: 검색어 뒤에 붙는 **표현 접미어** — 내용 주제가 아니라 보여 주는 방식만 가리키는 말.
#: 떼어 내고 핵심어가 기존 항목과 같으면 커버로 본다(예: `시계탑 공략` → `시계탑`).
#: `쿠폰`·`코드`·`보스`·`캐릭터` 같은 주제어는 여기 넣지 않는다 — 그것 자체가 별도 공략 대상이다.
GENERIC_TOKENS: frozenset[str] = frozenset({
    "공략", "가이드", "티어", "티어표", "티어리스트", "등급표", "위치", "지도", "맵",
    "빌드", "추천", "정리", "총정리", "방법", "하는법", "필수", "팁", "목록", "일정",
    "계산기", "확률", "표", "순위", "최신", "정답", "루트", "동선",
    "guide", "tier", "list", "build", "tip", "tips", "calculator", "map", "builds",
})


def normalize(value: Any) -> str:
    """소문자 + NFKC + 호환 자모 복원 + 구두점→공백 + 공백 1칸·trim."""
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


# --------------------------------------------------------------------------- #
# PII 74 패턴 — 116-A search_pii_guard 8 + 168-A 확장 66 (PR #307 이식)
# --------------------------------------------------------------------------- #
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

PII_PATTERN_COUNT: int = len(base_pii.PII_PATTERNS) + len(EXTENDED_PII_PATTERNS)
PII_PATTERN_NAMES: tuple[str, ...] = tuple(
    [str(name) for name, _rx in base_pii.PII_PATTERNS] + [name for name, _kind, _rx in EXTENDED_PII_PATTERNS]
)

_DATE_ONLY_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")
#: 게임 통계 사이트처럼 검색어로 흔한 안전 도메인 — url 패턴이 이것만 잡으면 PII 로 보지 않는다.
_SAFE_DOMAIN_RE = re.compile(r"(?<![a-z0-9.-])op\.gg(?![a-z0-9-])", re.IGNORECASE)


def pii_pattern_names(text: Any) -> list[str]:
    """검색어에서 걸린 PII 패턴 이름 목록(원문은 돌려주지 않는다)."""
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


def pii_kinds(text: Any) -> list[str]:
    """검색어에서 걸린 PII 종류 목록(기본 8 + 확장 66)."""
    if text is None:
        return []
    kinds: list[str] = []
    for kind in base_pii.pii_kinds(text):
        k = "phone" if str(kind).startswith("phone") else str(kind)
        if k not in kinds:
            kinds.append(k)
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return kinds
    probe = _SAFE_DOMAIN_RE.sub(" ", probe)
    probe_no_date = _DATE_ONLY_RE.sub(" ", probe)
    for _name, kind, rx in EXTENDED_PII_PATTERNS:
        if kind in ("phone", "account"):
            hay = probe_no_date
        else:
            hay = probe
        if rx.search(hay) is not None and kind not in kinds:
            kinds.append(kind)
    return kinds


def detect_pii(text: Any) -> list[str]:
    return pii_kinds(text)


# --------------------------------------------------------------------------- #
# 기존 콘텐츠 색인 (data/** 공개 데이터)
# --------------------------------------------------------------------------- #
class Entry:
    __slots__ = ("text", "norm", "squish", "initials", "tokens", "token_initials",
                 "source", "field", "slug", "hub", "jamo_only")

    def __init__(self, text: str, source: str, field: str, slug: str | None = None,
                 hub: str | None = None) -> None:
        self.text = text
        self.norm = normalize(text)
        self.squish = self.norm.replace(" ", "")
        self.initials = initials(text)
        self.tokens = self.norm.split() if self.norm else []
        self.token_initials = [initials(t) for t in self.tokens]
        self.jamo_only = bool(self.squish) and bool(JAMO_ONLY_RE.match(self.squish))
        self.source = source
        self.field = field
        self.slug = slug
        self.hub = hub

    def as_dict(self) -> dict:
        return {"source": self.source, "field": self.field, "value": self.text,
                "slug": self.slug, "hub": self.hub}


class CoverageIndex:
    """기존 공개 콘텐츠 문자열 색인."""

    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.files_scanned: list[str] = []
        self.missing_files: list[str] = []
        self.present_files: list[str] = []

    def add(self, text: Any, source: str, field: str, slug: str | None = None,
            hub: str | None = None) -> None:
        if text is None:
            return
        if isinstance(text, (dict, list, tuple)):
            return
        s = str(text).strip()
        if not s or len(s) > 120:
            return
        if not normalize(s):
            return
        self.entries.append(Entry(s, source, field, slug, hub))


def _iter_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _iter_strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _iter_strings(v)


def _name_values(value: Any):
    """{'ko':…, 'en':…} 형태의 이름 → 문자열들. 문자열이면 그대로."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key in ("ko", "en", "zh-Hant"):
            v = value.get(key)
            if isinstance(v, str) and v.strip():
                yield v


def _split_aka(value: str) -> list[str]:
    parts = re.split(r"[·/—–(),\n]|\s-\s", value)
    return [p.strip() for p in parts if p.strip() and len(p.strip()) >= 2]


def load_coverage_index(repo_root: pathlib.Path | str | None = None) -> CoverageIndex:
    """data/** 공개 콘텐츠에서 기존 커버리지 색인을 만든다."""
    repo_root = pathlib.Path(repo_root) if repo_root else ROOT
    data = repo_root / "data"
    idx = CoverageIndex()

    def rel(path: pathlib.Path) -> str:
        try:
            return path.relative_to(repo_root).as_posix()
        except ValueError:
            return str(path)

    def load(path: pathlib.Path):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            idx.files_scanned.append(rel(path))
            return payload
        except (OSError, json.JSONDecodeError):
            return None

    # 1) data/game-data/<game>/*.json -----------------------------------------
    gd = data / "game-data"
    if gd.is_dir():
        for game_dir in sorted(p for p in gd.iterdir() if p.is_dir()):
            game = game_dir.name

            missions = load(game_dir / "missions.json")
            if isinstance(missions, dict):
                for row in missions.get("rows") or []:
                    if not isinstance(row, dict):
                        continue
                    if str(row.get("status") or "published") != "published":
                        continue  # draft 초안은 커버리지로 치지 않는다
                    slug = row.get("slug")
                    idx.add(row.get("title"), rel(game_dir / "missions.json"), "title", slug, game)
                    for alias in row.get("aliases") or []:
                        idx.add(alias, rel(game_dir / "missions.json"), "aliases", slug, game)

            puzzles = load(game_dir / "puzzle-guides.json")
            if isinstance(puzzles, dict):
                for g in puzzles.get("guides") or []:
                    if not isinstance(g, dict):
                        continue
                    if str(g.get("verification") or g.get("status") or "verified") in ("unverified", "draft"):
                        continue
                    slug = g.get("id") or g.get("mission_slug")
                    idx.add(g.get("title"), rel(game_dir / "puzzle-guides.json"), "title", slug, game)
                    for alias in g.get("aliases") or []:
                        idx.add(alias, rel(game_dir / "puzzle-guides.json"), "aliases", slug, game)

            chars = load(game_dir / "characters.json")
            if isinstance(chars, dict):
                for row in chars.get("roster") or []:
                    if not isinstance(row, dict):
                        continue
                    slug = str(row.get("id") or "") or None
                    for key in ("name", "en", "job", "sub"):
                        idx.add(row.get(key), rel(game_dir / "characters.json"), key, slug, game)
                aka = chars.get("aka")
                if isinstance(aka, dict):
                    for key, value in aka.items():
                        if isinstance(value, str):
                            for part in _split_aka(value):
                                idx.add(part, rel(game_dir / "characters.json"), f"aka.{key}", None, game)
                        idx.add(key, rel(game_dir / "characters.json"), "aka", None, game)

            bosses = load(game_dir / "bosses.json")
            if isinstance(bosses, dict):
                for row in bosses.get("resist") or []:
                    if isinstance(row, dict):
                        idx.add(row.get("name"), rel(game_dir / "bosses.json"), "name",
                                str(row.get("row") or "") or None, game)

            attrs = load(game_dir / "attributes.json")
            if isinstance(attrs, dict) and isinstance(attrs.get("info"), dict):
                for key, row in attrs["info"].items():
                    if isinstance(row, dict):
                        for k2 in ("ko", "lat"):
                            idx.add(row.get(k2), rel(game_dir / "attributes.json"), f"info.{k2}", key, game)
                        idx.add(key, rel(game_dir / "attributes.json"), "info", key, game)

            meta = load(game_dir / "meta.json")
            if isinstance(meta, dict):
                for v in _name_values(meta.get("name")):
                    idx.add(v, rel(game_dir / "meta.json"), "name", game, game)

    # 2) data/lol -------------------------------------------------------------
    lol_dir = data / "lol"
    if lol_dir.is_dir():
        snap = load(lol_dir / "solo-snapshot.json")
        if isinstance(snap, dict):
            for champ in snap.get("champions") or []:
                if isinstance(champ, dict):
                    for key in ("name", "id", "title"):
                        idx.add(champ.get(key), rel(lol_dir / "solo-snapshot.json"), key,
                                str(champ.get("id") or "") or None, "lol")
            for ks in snap.get("keystones") or ([] if isinstance(snap.get("keystones"), list) else []):
                if isinstance(ks, dict):
                    for key in ("name", "ko"):
                        idx.add(ks.get(key), rel(lol_dir / "solo-snapshot.json"), f"keystone.{key}", None, "lol")
                elif isinstance(ks, str):
                    idx.add(ks, rel(lol_dir / "solo-snapshot.json"), "keystone", None, "lol")

        syn = load(lol_dir / "synergy-counter-meta.json")
        if isinstance(syn, dict):
            for champ in syn.get("champions") or []:
                if isinstance(champ, dict):
                    for key in ("name", "id", "best_augment"):
                        idx.add(champ.get(key), rel(lol_dir / "synergy-counter-meta.json"), key,
                                str(champ.get("id") or "") or None, "lol")
                    for aug in _iter_strings(champ.get("augments")):
                        idx.add(aug, rel(lol_dir / "synergy-counter-meta.json"), "augments", None, "lol")
            comps = syn.get("opponent_comps")
            if isinstance(comps, dict):
                for key, val in comps.items():
                    idx.add(key, rel(lol_dir / "synergy-counter-meta.json"), "opponent_comps", None, "lol")
                    if isinstance(val, dict):
                        for k2 in ("name", "label", "title"):
                            idx.add(val.get(k2), rel(lol_dir / "synergy-counter-meta.json"),
                                    f"opponent_comps.{k2}", None, "lol")
            elif isinstance(comps, list):
                for comp in comps:
                    if isinstance(comp, dict):
                        for k2 in ("name", "label", "title"):
                            idx.add(comp.get(k2), rel(lol_dir / "synergy-counter-meta.json"),
                                    f"opponent_comps.{k2}", None, "lol")

        honey = load(lol_dir / "daily-honey-champs.json")
        if isinstance(honey, dict):
            for key, val in honey.items():
                if isinstance(val, list) and val and isinstance(val[0], (dict, str)):
                    for item in val:
                        if isinstance(item, str):
                            idx.add(item, rel(lol_dir / "daily-honey-champs.json"), key, None, "lol")
                        elif isinstance(item, dict):
                            for k2 in ("name", "champion", "id", "label"):
                                idx.add(item.get(k2), rel(lol_dir / "daily-honey-champs.json"),
                                        f"{key}.{k2}", None, "lol")

    # 3) data/tft/meta.json ---------------------------------------------------
    tft_meta = load(data / "tft" / "meta.json")
    if isinstance(tft_meta, dict):
        src = "data/tft/meta.json"
        for deck in tft_meta.get("decks") or []:
            if isinstance(deck, dict):
                for key in ("name", "carry", "id"):
                    idx.add(deck.get(key), src, f"decks.{key}", str(deck.get("id") or "") or None, "tft")
                for trait in deck.get("traits") or []:
                    idx.add(trait, src, "decks.traits", str(deck.get("id") or "") or None, "tft")
                for tm in deck.get("traits_meta") or []:
                    if isinstance(tm, dict):
                        idx.add(tm.get("name"), src, "decks.traits_meta.name",
                                str(deck.get("id") or "") or None, "tft")
        traits = tft_meta.get("traits_meta")
        if isinstance(traits, dict):
            for key, val in traits.items():
                idx.add(key, src, "traits_meta", None, "tft")
                if isinstance(val, dict):
                    idx.add(val.get("name"), src, "traits_meta.name", None, "tft")
        for board in tft_meta.get("sample_boards") or []:
            if isinstance(board, dict):
                for unit in board.get("units") or []:
                    if isinstance(unit, dict):
                        idx.add(unit.get("name"), src, "sample_boards.units.name", None, "tft")
        for key in ("augments", "items", "champions"):
            val = tft_meta.get(key)
            for s in _iter_strings(val):
                idx.add(s, src, key, None, "tft")

    # 4) data/games/<slug> ----------------------------------------------------
    games_dir = data / "games"
    if games_dir.is_dir():
        for game_dir in sorted(p for p in games_dir.iterdir() if p.is_dir()):
            slug = game_dir.name
            for fname in ("characters.json", "locations.json", "game_meta.json", "home.json"):
                path = game_dir / fname
                if not path.is_file():
                    continue
                payload = load(path)
                if payload is None:
                    continue
                src = rel(path)
                if fname == "game_meta.json" and isinstance(payload, dict):
                    for v in _name_values(payload.get("titles")):
                        idx.add(v, src, "titles", slug, slug)
                    for key in ("former_title", "title_romanized", "slug"):
                        idx.add(payload.get(key), src, key, slug, slug)
                elif fname == "characters.json" and isinstance(payload, dict):
                    for ch in payload.get("characters") or []:
                        if isinstance(ch, dict):
                            for v in _name_values(ch.get("name")):
                                idx.add(v, src, "characters.name", str(ch.get("id") or "") or None, slug)
                            for key in ("id", "alias", "aliases", "title", "role"):
                                for v in _iter_strings(ch.get(key)):
                                    idx.add(v, src, f"characters.{key}", str(ch.get("id") or "") or None, slug)
                elif fname == "locations.json" and isinstance(payload, dict):
                    for col in ("cities", "districts", "regions", "locations"):
                        for item in payload.get(col) or []:
                            if isinstance(item, dict):
                                for v in _name_values(item.get("name")):
                                    idx.add(v, src, f"{col}.name", str(item.get("id") or "") or None, slug)
                elif fname == "home.json" and isinstance(payload, dict):
                    # home.json 은 문장이 대부분 — 짧은 이름/라벨만
                    for key in ("name", "title", "label"):
                        for v in _iter_strings(payload.get(key)):
                            idx.add(v, src, key, None, slug)

    # 5) data/guides/*.json ---------------------------------------------------
    guides_dir = data / "guides"
    if guides_dir.is_dir():
        for path in sorted(guides_dir.glob("*.json")):
            payload = load(path)
            if not isinstance(payload, dict):
                continue
            slug = payload.get("slug") or path.stem
            if str(payload.get("status") or "published") in ("draft", "unverified"):
                continue
            for v in _name_values(payload.get("title")):
                idx.add(v, rel(path), "title", slug, payload.get("game"))
            for tag in payload.get("tags") or []:
                idx.add(tag, rel(path), "tags", slug, payload.get("game"))

    # 6) data/apps.json -------------------------------------------------------
    apps_path = data / "apps.json"
    apps = load(apps_path)
    if isinstance(apps, dict):
        consts = apps.get("constants") if isinstance(apps.get("constants"), dict) else {}
        for slug, app in (apps.get("apps") or {}).items():
            if not isinstance(app, dict):
                continue
            for v in _name_values(app.get("name")):
                idx.add(v, "data/apps.json", f"apps.{slug}.name", slug, slug)
            idx.add(slug, "data/apps.json", f"apps.{slug}.slug", slug, slug)
            for alias in app.get("aliases") or []:
                idx.add(alias, "data/apps.json", f"apps.{slug}.aliases", slug, slug)
            for tool in app.get("tools") or []:
                if not isinstance(tool, dict):
                    continue
                for v in _name_values(tool.get("label")):
                    idx.add(v, "data/apps.json", f"apps.{slug}.tools.label", slug, slug)
                for alias in tool.get("aliases") or []:
                    idx.add(alias, "data/apps.json", f"apps.{slug}.tools.aliases", slug, slug)
        for cname, cval in consts.items():
            for s in _iter_strings(cval):
                idx.add(s, "data/apps.json", f"constants.{cname}", None, None)

    # 7) data/tool-pages.json -------------------------------------------------
    tools_path = data / "tool-pages.json"
    tools = load(tools_path)
    if isinstance(tools, dict):
        for tool in tools.get("tools") or []:
            if not isinstance(tool, dict) or str(tool.get("status") or "draft") != "published":
                continue
            hub = tool.get("hub")
            tid = tool.get("id") or tool.get("slug")
            for v in _name_values(tool.get("title")):
                idx.add(v, "data/tool-pages.json", f"tools.{tid}.title", tid, hub)
            for key in ("keywords", "aliases"):
                for k in tool.get(key) or []:
                    idx.add(k, "data/tool-pages.json", f"tools.{tid}.{key}", tid, hub)

    # 8) 미병합일 수 있는 선택 파일 --------------------------------------------
    for relpath in OPTIONAL_DATA_FILES:
        path = repo_root / relpath
        if not path.is_file():
            idx.missing_files.append(relpath)
            continue
        idx.present_files.append(relpath)
        payload = load(path)
        if payload is None:
            continue
        # duo-synergy 등 — name/champion/label/title/aliases 짧은 문자열을 재귀 수집
        def walk(node, hub=None):
            if isinstance(node, dict):
                for key, val in node.items():
                    if key in ("name", "champion", "champion_name", "label", "title", "alias", "aliases",
                               "partner", "partner_name", "duo", "pair", "slug", "id"):
                        for v in _iter_strings(val):
                            idx.add(v, relpath, key, None, hub)
                    elif isinstance(val, (dict, list)):
                        walk(val, hub)
            elif isinstance(node, list):
                for v in node:
                    walk(v, hub)

        walk(payload, "lol")

    return idx


# --------------------------------------------------------------------------- #
# 매칭
# --------------------------------------------------------------------------- #
MATCH_PRIORITY: dict[str, int] = {
    "exact": 0,
    "spacing": 1,
    "suffix": 2,
    "choseong": 3,
    "prefix": 4,
    "token": 5,
}


def _tokens_query(text: str) -> list[str]:
    return normalize(text).split()


def _strip_generic(tokens: list[str]) -> list[str]:
    out = list(tokens)
    while out and out[-1] in GENERIC_TOKENS:
        out.pop()
    return out


def match_query(query: str, entry: Entry) -> str | None:
    """검색어 1개 vs 기존 항목 1개 → 매칭 종류 또는 None."""
    qn = normalize(query)
    if not qn or not entry.norm:
        return None
    qs = qn.replace(" ", "")
    es = entry.squish

    if qs == es:
        return "exact" if qn == entry.norm else "spacing"

    q_tokens = qn.split()
    core = _strip_generic(q_tokens)
    if core and core != q_tokens:
        core_sq = "".join(core)
        if core_sq == es:
            return "suffix"
        # 핵심어가 기존 항목 토큰 전부와 같을 때(순서 무관)
        if sorted(core) == sorted(entry.tokens):
            return "suffix"

    # 한글 초성: 검색어가 초성만(`ㅅㄱㅌ`) 또는 초성 토큰 포함(`ㅅㄱㅌ 공략`)
    jamo_tokens = [t for t in q_tokens if JAMO_ONLY_RE.match(t)]
    if jamo_tokens:
        non_jamo = [t for t in q_tokens if not JAMO_ONLY_RE.match(t)]
        non_generic = [t for t in non_jamo if t not in GENERIC_TOKENS]
        if "".join(jamo_tokens) == entry.initials and not [t for t in non_generic if t not in entry.tokens]:
            return "choseong"
        if all(j in entry.token_initials for j in jamo_tokens) and all(
            t in entry.tokens for t in non_generic
        ):
            return "choseong"
        if not non_generic and len(jamo_tokens) == 1 and jamo_tokens[0] in entry.token_initials:
            return "choseong"

    # 기존 항목이 초성만 적힌 별칭인 경우 — 검색어 초성열과 비교
    if entry.jamo_only and entry.squish == initials(query):
        return "choseong"

    # 접두: 검색어가 기존 항목의 앞부분(길이 4 이상 · 2자 이내 차이)
    if len(qs) >= 4 and es.startswith(qs) and 0 <= len(es) - len(qs) <= 2:
        return "prefix"

    # 토큰 포함: 검색어 토큰이 모두 기존 항목 토큰에 있음(토큰 2개 이상)
    if len(q_tokens) >= 2 and all(t in entry.tokens for t in q_tokens):
        return "token"

    return None


def find_coverage(cluster: dict, index: CoverageIndex) -> list[dict]:
    """클러스터(대표어 + 변형들) → 기존 콘텐츠 매칭 목록(비어 있으면 신규)."""
    queries: list[str] = []
    term = str(cluster.get("term") or "").strip()
    if term:
        queries.append(term)
    for v in cluster.get("variants") or []:
        vt = v.get("term") if isinstance(v, dict) else v
        if isinstance(vt, str) and vt.strip() and vt.strip() not in queries:
            queries.append(vt.strip())

    hits: list[dict] = []
    for q in queries:
        best: dict | None = None
        for e in index.entries:
            m = match_query(q, e)
            if m is None:
                continue
            cand = {"query": q, "match": m, **e.as_dict()}
            if best is None or MATCH_PRIORITY.get(m, 99) < MATCH_PRIORITY.get(best["match"], 99):
                best = cand
        if best is not None:
            hits.append(best)

    # 같은 기존 항목은 1번만
    seen: set[tuple] = set()
    uniq: list[dict] = []
    for h in hits:
        key = (h["source"], h["field"], h["value"], h["slug"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(h)
    uniq.sort(key=lambda h: (MATCH_PRIORITY.get(h["match"], 99), h["source"], h["field"]))
    return uniq


# --------------------------------------------------------------------------- #
# 입력 클러스터 로드
# --------------------------------------------------------------------------- #
def load_clusters(data: Any) -> tuple[list[dict], dict]:
    """cluster_zero_queries.py --out-json 또는 클러스터/행 배열 → 정규 클러스터 목록."""
    meta: dict = {"kind": None, "as_of_date": None, "input_terms": 0}
    if isinstance(data, dict):
        meta["kind"] = data.get("kind") or data.get("schema_version")
        meta["as_of_date"] = data.get("as_of_date") or data.get("generated_at")
        raw = None
        if isinstance(data.get("top"), list) and data["top"]:
            raw = data["top"]
        elif isinstance(data.get("clusters"), list):
            raw = data["clusters"]
        elif isinstance(data.get("clusters"), dict) and isinstance(data["clusters"].get("items"), list):
            raw = data["clusters"]["items"]
        elif isinstance(data.get("rows"), list):
            raw = data["rows"]
        elif isinstance(data.get("items"), list):
            raw = data["items"]
        data = raw if raw is not None else []
    if not isinstance(data, list):
        raise ValueError("클러스터 입력은 배열 또는 {top|clusters|rows} 를 담은 객체여야 합니다")

    clusters: list[dict] = []
    for item in data:
        if isinstance(item, str):
            item = {"term": item}
        if not isinstance(item, dict):
            continue
        term = item.get("term") or item.get("query_norm") or item.get("query") or item.get("keyword")
        if not isinstance(term, str) or not term.strip():
            continue
        variants = item.get("variants")
        norm_variants: list[dict] = []
        if isinstance(variants, list):
            for v in variants:
                if isinstance(v, dict) and isinstance(v.get("term"), str):
                    norm_variants.append({"term": v["term"], "count": v.get("count"),
                                          "merged_by": v.get("merged_by")})
                elif isinstance(v, str):
                    norm_variants.append({"term": v, "count": None, "merged_by": None})
        total = item.get("total") or item.get("count") or item.get("zero_count") or item.get("n") or 1
        try:
            total = int(total)
        except (TypeError, ValueError):
            total = 1
        term_key = item.get("term_key") or squish(term)
        clusters.append({
            "term": term.strip(),
            "term_key": str(term_key),
            "norm": normalize(term),
            "total": total,
            "variant_count": item.get("variant_count") or len(norm_variants) or 1,
            "merged_by": item.get("merged_by") or [],
            "variants": norm_variants,
            "hub": item.get("hub"),
            "hubs": item.get("hubs") if isinstance(item.get("hubs"), dict) else {},
            "rank": item.get("rank"),
        })
    clusters.sort(key=lambda c: (-c["total"], str(c["term_key"]), c["term"]))
    for i, c in enumerate(clusters, 1):
        c["rank"] = i
    meta["input_terms"] = len(clusters)
    return clusters, meta


# --------------------------------------------------------------------------- #
# 허브 매핑 · PII · draft 행
# --------------------------------------------------------------------------- #
def build_hub_lookup(repo_root: pathlib.Path) -> dict[str, str]:
    """한글·별칭 문자열 → 허브 slug (data/apps.json + data/registry.json + game_meta)."""
    lookup: dict[str, str] = {}
    apps = None
    try:
        apps = json.loads((repo_root / "data" / "apps.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        apps = None
    if isinstance(apps, dict):
        for slug, app in (apps.get("apps") or {}).items():
            if not isinstance(app, dict):
                continue
            lookup[slug] = slug
            for v in _name_values(app.get("name")):
                lookup[normalize(v).replace(" ", "")] = slug
            for alias in app.get("aliases") or []:
                lookup.setdefault(normalize(alias).replace(" ", ""), slug)
        for slug, app in (apps.get("pending_apps") or {}).items():
            if isinstance(app, dict):
                lookup.setdefault(slug, slug)
                for v in _name_values(app.get("name")):
                    lookup.setdefault(normalize(v).replace(" ", ""), slug)
    try:
        registry = json.loads((repo_root / "data" / "registry.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        registry = None
    if isinstance(registry, dict):
        for g in registry.get("games") or []:
            if isinstance(g, dict) and g.get("slug"):
                slug = str(g["slug"])
                lookup.setdefault(slug, slug)
                for word in g.get("search_keywords") or []:
                    if isinstance(word, str) and len(word) <= 24:
                        lookup.setdefault(normalize(word).replace(" ", ""), slug)
    return lookup


def resolve_hub(cluster: dict, lookup: dict[str, str]) -> str | None:
    hub = cluster.get("hub")
    if isinstance(hub, str) and hub.strip():
        key = normalize(hub).replace(" ", "")
        if hub in lookup.values() or hub in lookup:
            return lookup.get(hub, hub) if hub in lookup else hub
        if key in lookup:
            return lookup[key]
        # hubs 빈도 표에서도 찾아본다
    hubs = cluster.get("hubs") or {}
    if isinstance(hubs, dict) and hubs:
        for name, _count in sorted(hubs.items(), key=lambda kv: (-kv[1], kv[0])):
            key = normalize(name).replace(" ", "")
            if key in lookup:
                return lookup[key]
    return None


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def make_slug(term_key: str, hub: str | None) -> str:
    prefix = hub if hub and _SLUG_RE.match(hub) else "q"
    return f"{DRAFT_SLUG_PREFIX}-{prefix}-{_sha1(term_key)[:8]}"


def build_draft_row(cluster: dict, *, hub: str | None, as_of_date: str) -> dict:
    """신규 클러스터 1개 → missions 10열 draft 행(JSON 모양)."""
    term = str(cluster["term"]).strip()
    title_term = term if len(term) <= 48 else term[:48].rstrip()
    aliases: list[str] = []
    seen: set[str] = set()
    for v in cluster.get("variants") or []:
        vt = str(v.get("term") or "").strip()
        if not vt or vt == term:
            continue
        key = vt.lower()
        if key in seen:
            continue
        seen.add(key)
        aliases.append(vt)
    return {
        "status": DRAFT_STATUS,
        "slug": make_slug(str(cluster["term_key"]), hub),
        "title": f"{title_term}{DRAFT_TITLE_SUFFIX}",
        "aliases": aliases[:10],
        "next_action": DRAFT_NEXT_ACTION,
        "location_or_requirement": DRAFT_LOCATION,
        "steps": [step.format(term=title_term) for step in DRAFT_STEPS_TEMPLATE],
        "game_version": DRAFT_GAME_VERSION,
        "verified_at": as_of_date,
        "source_url": None,
    }


def existing_mission_slugs(repo_root: pathlib.Path) -> set[str]:
    slugs: set[str] = set()
    gd = repo_root / "data" / "game-data"
    if gd.is_dir():
        for path in gd.glob("*/missions.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for row in payload.get("rows") or []:
                if isinstance(row, dict) and isinstance(row.get("slug"), str):
                    slugs.add(row["slug"])
    return slugs


# --------------------------------------------------------------------------- #
# 핵심 빌더
# --------------------------------------------------------------------------- #
def build_audit(
    input_data: Any,
    *,
    repo_root: pathlib.Path | str | None = None,
    as_of: str | None = None,
    input_path: str | None = None,
    max_new: int = 0,
) -> dict:
    """클러스터 입력 → 커버리지 감사 리포트(dict). 테스트가 직접 호출한다."""
    repo_root = pathlib.Path(repo_root) if repo_root else ROOT
    clusters, meta = load_clusters(input_data)

    as_of_date = None
    if isinstance(as_of, str) and as_of.strip():
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", as_of.strip())
        if m:
            as_of_date = m.group(1)
    if not as_of_date and isinstance(meta.get("as_of_date"), str):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", meta["as_of_date"])
        if m:
            as_of_date = m.group(1)
    if not as_of_date:
        as_of_date = dt.datetime.now(KST).date().isoformat()

    index = load_coverage_index(repo_root)
    hub_lookup = build_hub_lookup(repo_root)
    existing_slugs = existing_mission_slugs(repo_root)

    covered: list[dict] = []
    needs_new: list[dict] = []
    pii_blocked: list[dict] = []
    drafts: list[dict] = []
    problems: list[str] = []

    pii_kinds_count: dict[str, int] = {}
    pii_patterns_count: dict[str, int] = {}

    for cluster in clusters:
        hits = find_coverage(cluster, index)
        hub = resolve_hub(cluster, hub_lookup)
        base = {
            "rank": cluster["rank"],
            "term": cluster["term"],
            "term_key": cluster["term_key"],
            "total": cluster["total"],
            "variant_count": cluster["variant_count"],
            "variants": [v["term"] for v in cluster["variants"]],
            "hub": hub,
        }
        if hits:
            covered.append({**base, "status": "covered",
                            "best_match": hits[0]["match"],
                            "evidence": hits[:5]})
            continue

        # 신규 — PII 74+ 패턴 재검증 (대표어 + 변형 전부)
        texts = [cluster["term"]] + [v["term"] for v in cluster["variants"]]
        kinds: list[str] = []
        patterns: list[str] = []
        for t in texts:
            for k in pii_kinds(t):
                if k not in kinds:
                    kinds.append(k)
            for p in pii_pattern_names(t):
                if p not in patterns:
                    patterns.append(p)
        if kinds or patterns:
            for k in kinds:
                pii_kinds_count[k] = pii_kinds_count.get(k, 0) + 1
            for p in patterns:
                pii_patterns_count[p] = pii_patterns_count.get(p, 0) + 1
            # 원문은 남기지 않는다 — 해시·종류·패턴 이름·건수만
            pii_blocked.append({
                "rank": cluster["rank"],
                "term_sha1": _sha1(cluster["term_key"] or cluster["term"]),
                "term_len": len(cluster["term"]),
                "total": cluster["total"],
                "kinds": kinds,
                "patterns": patterns,
            })
            continue

        entry = {**base, "status": "needs_new_guide"}
        needs_new.append(entry)

        slug = make_slug(cluster["term_key"], hub)
        if slug in existing_slugs:
            entry["draft_skipped"] = f"slug 충돌: {slug}"
            continue
        draft = build_draft_row(cluster, hub=hub, as_of_date=as_of_date)
        # 안전장치: status 는 항상 draft · 10열 밖 필드 없음
        draft["status"] = DRAFT_STATUS
        drafts.append(draft)

    if max_new and max_new > 0:
        drafts = drafts[:max_new]

    # --- 가드레일 -----------------------------------------------------------
    seen_slugs: set[str] = set()
    for idx, d in enumerate(drafts):
        if set(d.keys()) - set(COLUMNS):
            problems.append(f"drafts[{idx}] 10열 밖 필드: {sorted(set(d.keys()) - set(COLUMNS))}")
        if d.get("status") != DRAFT_STATUS:
            problems.append(f"drafts[{idx}] status 가 draft 가 아님: {d.get('status')!r}")
        slug = d.get("slug")
        if not isinstance(slug, str) or not _SLUG_RE.match(slug):
            problems.append(f"drafts[{idx}] slug 형식 오류: {slug!r}")
        elif slug in seen_slugs:
            problems.append(f"drafts[{idx}] slug 중복: {slug}")
        seen_slugs.add(str(slug))
        if slug in existing_slugs:
            problems.append(f"drafts[{idx}] 기존 missions slug 와 충돌: {slug}")
        sheet = vms.to_sheet_row(d)
        roundtrip = vms.from_sheet_row(sheet)
        for issue in vms.validate_row(roundtrip, idx):
            problems.append(issue)
        for key in ("title", "next_action", "location_or_requirement", "game_version"):
            if pii_pattern_names(d.get(key)):
                problems.append(f"drafts[{idx}] {key} 에 PII 패턴이 남았습니다")
        for alias in d.get("aliases") or []:
            if pii_pattern_names(alias):
                problems.append(f"drafts[{idx}] aliases 에 PII 패턴이 남았습니다")
        for step in d.get("steps") or []:
            if pii_pattern_names(step):
                problems.append(f"drafts[{idx}] steps 에 PII 패턴이 남았습니다")

    # PII 원문 비노출 확인 — 차단 목록에 원문이 없는지
    for i, b in enumerate(pii_blocked):
        if "term" in b:
            problems.append(f"pii_blocked[{i}] 에 원문 term 이 들어 있습니다")

    summary = {
        "clusters_total": len(clusters),
        "covered": len(covered),
        "needs_new_guide": len(needs_new),
        "pii_blocked": len(pii_blocked),
        "draft_rows": len(drafts),
        "existing_entries": len(index.entries),
        "existing_files_scanned": len(index.files_scanned),
    }

    report = {
        "schema_version": SCHEMA_VERSION,
        "kind": SCHEMA,
        "task": TASK,
        "generated_at": dt.datetime.now(KST).replace(microsecond=0).isoformat(),
        "as_of_date": as_of_date,
        "input": {
            "path": input_path,
            "kind": meta.get("kind"),
            "clusters": len(clusters),
        },
        "existing_sources": {
            "files_scanned": index.files_scanned,
            "files_scanned_count": len(index.files_scanned),
            "entries": len(index.entries),
            "optional_files": {
                rel: ("present" if rel in index.present_files else "missing")
                for rel in OPTIONAL_DATA_FILES
            },
            "missing": list(index.missing_files),
            "present": list(index.present_files),
        },
        "pii": {
            "pattern_count": PII_PATTERN_COUNT,
            "blocked": len(pii_blocked),
            "kinds": pii_kinds_count,
            "patterns": pii_patterns_count,
        },
        "summary": summary,
        "covered": covered,
        "needs_new_guide": needs_new,
        "pii_blocked": pii_blocked,
        "drafts": drafts,
        "guardrails": {
            "auto_publish": False,
            "draft_status_only": True,
            "mutates_source_data": False,
            "columns": list(COLUMNS),
            "ok": not problems,
            "problems": problems,
        },
    }
    return report


# --------------------------------------------------------------------------- #
# TSV 렌더
# --------------------------------------------------------------------------- #
def render_tsv(drafts: list[dict]) -> str:
    """draft 행 목록 → missions 10열 TSV(헤더 1줄 · RFC 4180 탭 구분)."""
    buf = io.StringIO()
    writer = csv.writer(buf, dialect="excel-tab", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(list(COLUMNS))
    for draft in drafts:
        sheet = vms.to_sheet_row(draft)
        writer.writerow([sheet.get(col, "") for col in COLUMNS])
    return buf.getvalue()


def parse_tsv(text: str) -> list[dict]:
    """TSV → 헤더 + 행 dict 목록(테스트·검증용)."""
    reader = csv.reader(io.StringIO(text), dialect="excel-tab")
    rows = list(reader)
    if not rows:
        return []
    header = rows[0]
    return [dict(zip(header, r)) for r in rows[1:]]


def render_summary(report: dict) -> str:
    s = report["summary"]
    opt = report["existing_sources"]["optional_files"]
    opt_txt = " · ".join(f"{k} {v}" for k, v in opt.items())
    return (
        f"[180-A] 0건 검색어 커버리지 — 클러스터 {s['clusters_total']} · 기존 커버 {s['covered']} "
        f"· 신규 {s['needs_new_guide']} · PII 차단 {s['pii_blocked']} (패턴 {report['pii']['pattern_count']}) "
        f"· draft {s['draft_rows']} · 가드레일 {'OK' if report['guardrails']['ok'] else '위반 ' + str(len(report['guardrails']['problems']))}\n"
        f"        기존 색인 {s['existing_entries']}건 / 파일 {s['existing_files_scanned']} · {opt_txt}"
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="180-A 0건 검색어 기존 커버리지 판정 · 신규 공략 후보 분리 (읽기 전용)"
    )
    p.add_argument("--input", required=True, help="cluster_zero_queries.py --out-json JSON 또는 클러스터 JSON")
    p.add_argument("--repo-root", default=str(ROOT), help="저장소 루트 (기본: 이 스크립트의 상위)")
    p.add_argument("--json", action="store_true", help="JSON 리포트를 표준 출력으로")
    p.add_argument("--out-json", default=None, help="JSON 리포트 파일 경로")
    p.add_argument("--out-tsv", default=None, help="missions 10열 draft TSV 출력 경로")
    p.add_argument("--as-of", default=None, help="초안 verified_at 기준일 YYYY-MM-DD (기본: 입력 as_of_date 또는 오늘 KST)")
    p.add_argument("--max-new", type=int, default=0, help="draft 행 최대 개수 (0 = 전체)")
    p.add_argument("--strict", action="store_true", help="가드레일 위반 시 종료 코드 1")
    p.add_argument("--quiet", action="store_true", help="표준 오류 요약 생략")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    in_path = pathlib.Path(args.input)
    if not in_path.is_file():
        print(f"[180-A] 입력 파일 없음: {in_path}", file=sys.stderr)
        return 2
    try:
        payload = json.loads(in_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[180-A] 입력 읽기 실패: {exc}", file=sys.stderr)
        return 2
    try:
        report = build_audit(payload, repo_root=args.repo_root, as_of=args.as_of,
                             input_path=str(in_path), max_new=args.max_new)
    except ValueError as exc:
        print(f"[180-A] 입력 오류: {exc}", file=sys.stderr)
        return 2

    tsv = render_tsv(report["drafts"])
    if args.out_tsv:
        out_tsv = pathlib.Path(args.out_tsv)
        out_tsv.parent.mkdir(parents=True, exist_ok=True)
        out_tsv.write_text(tsv, encoding="utf-8")
    elif not args.json and not args.out_json:
        sys.stdout.write(tsv)

    if args.out_json:
        out_json = pathlib.Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    if not args.quiet:
        print(render_summary(report), file=sys.stderr)

    if args.strict and not report["guardrails"]["ok"]:
        for problem in report["guardrails"]["problems"]:
            print(f"[180-A] 가드레일: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
