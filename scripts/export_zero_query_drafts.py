#!/usr/bin/env python3
"""161-A — 0건 검색어 → Google Sheets `missions` 10열 `draft` 초안 자동 변환기 (초안 전용 · 읽기 전용).

운영 분석 SQL(`analytics_day1.sql` 의 `4_zero_result_queries` 절)에서 내려받은 결과 0건 검색어
CSV 또는 JSON 을 읽어, Google Sheets `missions` 시트에 붙여넣을 **10열 TSV(복붙용)** 초안을 만든다.

핵심 규칙
----------
1. **PII 재필터링 35+ 패턴** — `scripts/search_pii_guard.py` 의 기본 8패턴을 그대로 재사용하고
   (`scripts/search_pii_guard.py` 재사용), 그 위에 이메일 변형·전화·주민/외국인등록번호·여권·
   운전면허·카드·계좌·URL/URL 토큰·IP(v4/v6/MAC)·API 키·비밀번호·생년월일 등 확장 패턴을 더해
   **전체 35개 이상**의 명명 패턴으로 다시 검사한다.
   · 검사는 80자 절단 **전** 정규화 원문 전체에 적용한다(129-A·135-A 와 같은 순서).
   · PII 가 걸린 행은 기본값으로 **제외**하고 원문은 어떤 출력에도 남기지 않는다 —
     종류별·패턴별 건수와 마스킹 토큰(`[PII:<kind>]`)만 리포트에 적는다.
   · `--pii-mode mask` 를 주면 PII 구간만 `[PII:<kind>]` 로 치환한 검색어를 초안으로 남긴다
     (가려내고 남은 글자가 2자 미만이면 여전히 제외).
2. **`missions` 10열 규격** — 열 순서는 `scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS`
   (109-A 운영팩 10열)를 단일 출처로 그대로 쓴다:
   `status, slug, title, aliases, next_action, location_or_requirement, steps, game_version,
    verified_at, source_url`.
   · `status` 는 입력에 무엇이 적혀 있든 **항상 `draft` 로 강제**한다(자동 공개 없음).
   · `slug` 자동 정규화 — `zero-draft-<hub|query>-<sha1(term_key)[:8]>` · `^[a-z0-9]+(-[a-z0-9]+)*$`.
   · 기존 시트 slug(`--existing-slugs`)와 겹치는 초안은 **제외**한다(중복 차단).
   · 셀 직렬화(`aliases` `|` · `steps` 실제 줄바꿈)는 `validate_missions_sheet.to_sheet_row()` 를
     그대로 재사용하고, TSV 는 RFC 4180(csv writer · 탭 구분 · 줄바꿈 든 셀은 큰따옴표) 규격이다.
3. **가짜 사실 0** — 초안의 `title` 은 `"<검색어> 가이드"`, `next_action`·`location_or_requirement`·
   `steps`·`game_version` 은 사람이 검토할 때까지의 **초안 안내 문구**뿐이다. 공식 출처로 확인되지
   않은 수치·날짜·버전을 채우지 않는다. `verified_at` 은 초안 생성일(KST)이며 실제 검증일이
   아니므로 검증 후 사람이 갱신한다. `source_url` 은 입력 행에 유효한 http(s) URL 이 있을 때만
   싣는다.
4. 읽기 전용 — 어떤 원본 파일도 수정하지 않는다(`auto_publish=false`, `mutates_source_data=false`).

입력 형식 (`--input`, `--format auto|json|csv`)
-------------------------------------------------
* 운영 SQL 결과 JSON — `[{"section": "4_zero_result_queries", "row_no": 1, "data": {...}}, ...]`
  또는 `{"4_zero_result_queries": [...]}` · `{"rows": [...]}` · `{"data": [...]}` · 행 배열.
* 운영 SQL 결과 CSV — `section,row_no,data` (data 셀에 JSON 문자열) 또는 평탄화된 헤더.
* 평탄화 행에서 읽는 필드(이름 별칭 허용):
    검색어  `query_norm` · `query_safe` · `query` · `term` · `search_term` · `keyword`
    건수  `zero_results` · `zero_count` · `zero_result_count` · `zeros` · `empty_count` (없으면 1)
    보조    `n` · `zero_rate_pct` · `last_kst` · `zero_then_researched` · `hub` · `game` · `is_test` · `status` · `rank`

사용 예
-------
    python3 scripts/export_zero_query_drafts.py \\
        --input zero_result_queries.json \\
        --existing-slugs existing_slugs.txt \\
        --output reports/161a-zero-query-drafts.tsv \\
        --report reports/161a-zero-query-drafts-report.json \\
        --as-of 2026-12-27T16:00:00+09:00 --strict

종료 코드: 0 성공 · 1 가드레일/검증 위반(`--strict`) · 2 입력·인자 오류.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import pathlib
import re
import sys
import unicodedata
from typing import Any, Iterable

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import search_pii_guard as base_pii  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

__all__ = [
    "COLUMNS",
    "DRAFT_STATUS",
    "EXTENDED_PII_PATTERNS",
    "PII_PATTERN_COUNT",
    "PII_PATTERN_NAMES",
    "PII_KINDS",
    "detect_pii",
    "pii_pattern_names",
    "mask_query",
    "term_key_of",
    "make_slug",
    "load_input",
    "load_existing_slugs",
    "build_drafts",
    "render_tsv",
    "check_guardrails",
    "parse_as_of",
    "main",
]

KST = dt.timezone(dt.timedelta(hours=9))
SCHEMA = "nexa-zero-query-drafts"
SCHEMA_VERSION = "1.0.0"
TASK = "161-A"

#: `missions` 10열 — `validate_missions_sheet.SHEET_COLUMNS` 와 `nextjs-app/src/lib/sheets.ts`
#: `BASE_SHEET_COLUMNS` 의 단일 출처(순서 고정).
COLUMNS: tuple[str, ...] = tuple(vms.SHEET_COLUMNS)
DRAFT_STATUS = "draft"
FORBIDDEN_STATUSES = ("published", "live", "released")
ZERO_SECTION_HINT = "zero"

# --------------------------------------------------------------------------- #
# 초안 문구 — 공식 출처 없이 채우는 값은 '미정/검토 안내' 뿐(가짜 사실 0)
# --------------------------------------------------------------------------- #
DRAFT_NEXT_ACTION = "공식 출처 확인 후 초안 작성·검토 (자동 생성 draft)"
DRAFT_LOCATION = "미정 — 공식 출처 확인 필요"
DRAFT_GAME_VERSION = "미정"
DRAFT_TITLE_SUFFIX = " 가이드"
DRAFT_STEPS_TEMPLATE = (
    "검색 0건 검색어 '{term}' — 공식 출처에서 관련 내용을 확인합니다.",
    "확인된 내용만으로 본문을 작성합니다(미확인 수치·날짜·버전 기재 금지).",
    "사람 검토 후 status=published 로 전환합니다.",
)


# --------------------------------------------------------------------------- #
# PII 35+ 패턴 — 기본 8패턴(search_pii_guard) + 확장 패턴(이 파일)
# --------------------------------------------------------------------------- #
# (pattern_name, kind, regex)
EXTENDED_PII_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    # --- 이메일 변형 (3 — 기본 email 패턴은 search_pii_guard 재사용) ---
    ("email_mailto", "email", re.compile(r"mailto:[^\s@]+@[^\s@]+", re.IGNORECASE)),
    ("email_obfuscated", "email", re.compile(
        r"[a-z0-9._%+-]+\s*(?:\[at\]|\(at\)|\[골뱅이\]|골뱅이)\s*[a-z0-9-]+\s*(?:\[dot\]|\(dot\)|\.)\s*[a-z]{2,}",
        re.IGNORECASE)),
    ("email_urlencoded", "email", re.compile(r"[a-z0-9._%+-]+%40[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)),
    # --- 전화번호 (6) ---
    ("phone_kr_mobile", "phone", re.compile(r"(?<![0-9])01[016789][-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_kr_area", "phone", re.compile(r"(?<![0-9])0[2-6][0-9]?[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_kr_tollfree", "phone", re.compile(r"(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_intl", "phone", re.compile(r"(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}")),
    ("phone_plus82", "phone", re.compile(r"\+82[-.\s]?0?[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}")),
    ("phone_kr_paren", "phone", re.compile(r"\(0[0-9]{1,2}\)\s?[0-9]{3,4}[-.\s]?[0-9]{4}")),
    # --- 주민/외국인등록번호 · 여권 · 운전면허 · SSN (5 — 기본 rrn 패턴은 search_pii_guard 재사용) ---
    ("foreigner_registration", "foreigner_id", re.compile(r"(?<![0-9])[0-9]{6}[- ]?[5-8][0-9]{6}(?![0-9])")),
    ("id_context", "id_number", re.compile(
        r"(?:주민(?:등록)?번호|주민등록|외국인등록번호|여권번호|운전면허번호|면허번호)\s*[:：]?\s*[0-9A-Za-z-]{6,}")),
    ("passport_kr", "passport", re.compile(r"(?<![A-Za-z0-9])[MSROD][0-9]{8}(?![A-Za-z0-9])")),
    ("driver_license_kr", "driver_license", re.compile(
        r"(?<![0-9])[0-9]{2}[- ]?[0-9]{2}[- ]?[0-9]{6}[- ]?[0-9]{2}(?![0-9])")),
    ("ssn", "ssn", re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])")),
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
    # --- URL · URL 토큰 (6) ---
    ("url_scheme", "url", re.compile(r"(?:https?://|www\.)", re.IGNORECASE)),
    ("url_domain", "url", re.compile(
        r"(?<![@a-z0-9.-])[a-z0-9-]+(?:\.(?:co\.kr|com|net|org|io|kr|gg|ly|me|app|dev|xyz|info|biz|shop|site|top|link))"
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
    ("ipv6_full", "ip", re.compile(
        r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}(?![0-9A-Fa-f:])")),
    ("ipv6_compressed", "ip", re.compile(
        r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{1,4}:){1,7}:(?:[0-9A-Fa-f]{1,4})?(?![0-9A-Fa-f:])")),
    ("ip_context", "ip", re.compile(
        r"(?:아이피|ip\s?(?:주소|address)?)\s*[:：]?\s*[0-9]{1,3}(?:\.[0-9]{1,3}){1,3}", re.IGNORECASE)),
    ("mac_address", "mac", re.compile(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])")),
    # --- API 키 · 비밀 토큰 (12) ---
    ("api_key_openai", "api_key", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}")),
    ("api_key_google", "api_key", re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{20,}")),
    ("api_key_github", "api_key", re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,}")),
    ("api_key_aws", "api_key", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])")),
    ("api_key_slack", "api_key", re.compile(r"(?<![A-Za-z0-9-])xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("api_key_stripe", "api_key", re.compile(r"(?<![A-Za-z0-9_])(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{10,}")),
    ("jwt_token", "api_key", re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer_token", "api_key", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{10,}=*", re.IGNORECASE)),
    ("private_key_block", "api_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("generic_secret_assignment", "secret", re.compile(
        r"\b(?:api[_-]?key|apikey|secret|token|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
        r"private[_-]?key|session[_-]?key)\s*[:=]\s*[A-Za-z0-9._~+/-]{8,}", re.IGNORECASE)),
    ("korean_secret", "secret", re.compile(
        r"(?:비밀번호|비번|패스워드|암호|인증키|시크릿|토큰)\s*(?:는|은|:|=)?\s*[A-Za-z0-9!@#$%^&*._-]{6,}")),
    ("password_english", "password", re.compile(r"\b(?:password|passwd|pwd)\s*[:=]\s*\S{4,}", re.IGNORECASE)),
    ("korean_password_context", "password", re.compile(
        r"(?:비밀번호|비번|패스워드)\s*(?:는|은)?\s*[:：=]\s*\S{2,}")),
    # --- 생년월일 (5) ---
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
)

#: 기본(search_pii_guard) 8 + 확장 패턴. 35개 이상.
PII_PATTERN_COUNT: int = len(base_pii.PII_PATTERNS) + len(EXTENDED_PII_PATTERNS)
PII_PATTERN_NAMES: tuple[str, ...] = tuple(
    [name for name, _rx in base_pii.PII_PATTERNS] + [name for name, _kind, _rx in EXTENDED_PII_PATTERNS]
)
PII_KINDS: tuple[str, ...] = tuple(
    dict.fromkeys(
        [("phone" if str(name).startswith("phone") else str(name)) for name, _rx in base_pii.PII_PATTERNS]
        + [kind for _name, kind, _rx in EXTENDED_PII_PATTERNS]
    )
)

# `[PII:kind]` 마스킹 토큰을 걷어내고 '남은 글자'를 세기 위한 식
_PII_TOKEN_RE = re.compile(r"\[PII:[A-Za-z0-9_+:-]+\]")
_DATE_ONLY_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")


def detect_pii(text: Any) -> list[str]:
    """검색어에서 걸린 PII 종류 목록(기본 8패턴 + 확장 35+ 패턴, NFKC 사본에 적용)."""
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
    probe_no_date = _DATE_ONLY_RE.sub(" ", probe)
    for _name, kind, rx in EXTENDED_PII_PATTERNS:
        hay = probe_no_date if kind in ("phone", "account") else probe
        if rx.search(hay) is not None and kind not in kinds:
            kinds.append(kind)
    return kinds


def pii_pattern_names(text: Any) -> list[str]:
    """검색어에서 걸린 PII 패턴 이름 목록(기본 + 확장). 원문은 돌려주지 않는다."""
    if text is None:
        return []
    names: list[str] = []
    try:
        probe_base = unicodedata.normalize("NFKC", str(text))
        phone_probe = _DATE_ONLY_RE.sub(" ", probe_base)
        for name, rx in base_pii.PII_PATTERNS:
            hay = phone_probe if str(name).startswith("phone") else probe_base
            if rx.search(hay) is not None:
                names.append(str(name))
    except Exception:  # pragma: no cover — 방어
        pass
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return names
    probe_no_date = _DATE_ONLY_RE.sub(" ", probe)
    for name, kind, rx in EXTENDED_PII_PATTERNS:
        hay = probe_no_date if kind in ("phone", "account") else probe
        if rx.search(hay) is not None and name not in names:
            names.append(name)
    return names


_KIND_PRIORITY: dict[str, int] = {
    "rrn": 0, "foreigner_id": 1, "card": 2, "email": 3, "api_key": 4, "url_token": 5,
    "password": 5, "secret": 5, "birthdate": 6, "id_number": 6, "passport": 6,
    "driver_license": 6, "ssn": 6, "phone": 7, "account": 8, "ip": 9, "mac": 9,
    "url": 10, "long_id": 12,
}


def _merge_spans(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """겹치는 (start, end, kind) 구간을 합친다. 겹치면 더 구체적인 kind(우선순위)를 쓴다."""
    ordered = sorted(spans, key=lambda s: (s[0], -(s[1] - s[0])))
    merged: list[list] = []
    for start, end, kind in ordered:
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            p_start, p_end, p_kind = merged[-1]
            best = kind if _KIND_PRIORITY.get(kind, 99) < _KIND_PRIORITY.get(p_kind, 99) else p_kind
            merged[-1] = [p_start, max(p_end, end), best]
        else:
            merged.append([start, end, kind])
    return [(a, b, c) for a, b, c in merged]


def mask_query(text: Any) -> str:
    """PII 구간을 `[PII:<kind>]` 로 치환한 문자열. 원문 PII 를 남기지 않는다.

    확장 패턴으로 구간을 찾아 치환한 뒤에도 기본 PII 검사에 걸리면 문자열 전체를
    `[PII:<kind>+...]` 로 바꾼다(부분 노출 0).
    """
    original = "" if text is None else str(text)
    probe = unicodedata.normalize("NFKC", original)
    spans: list[tuple[int, int, str]] = []
    probe_no_date = _DATE_ONLY_RE.sub(lambda m: " " * len(m.group(0)), probe)
    for _name, kind, rx in EXTENDED_PII_PATTERNS:
        hay = probe_no_date if kind in ("phone", "account") else probe
        for m in rx.finditer(hay):
            if m.start() < m.end():
                spans.append((m.start(), m.end(), kind))
    merged = _merge_spans(spans)
    if merged:
        out = []
        cursor = 0
        for start, end, kind in merged:
            out.append(probe[cursor:start])
            out.append(f"[PII:{kind}]")
            cursor = end
        out.append(probe[cursor:])
        masked = "".join(out)
    else:
        masked = original
    remaining = detect_pii(masked)
    if remaining:
        return "[PII:" + "+".join(remaining) + "]"
    return masked


# --------------------------------------------------------------------------- #
# 입력 정규화 도우미
# --------------------------------------------------------------------------- #
def _norm_key(key: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(key).strip().lower().lstrip("\ufeff"))


def _row_norm(row: dict) -> dict:
    return {_norm_key(k): v for k, v in row.items() if k is not None}


def _field(row: dict, names: Iterable[str]) -> Any:
    for name in names:
        if name in row:
            value = row[name]
            if value is None:
                continue
            if isinstance(value, str) and value.strip() == "":
                continue
            return value
    return None


TERM_FIELDS = ("query_norm", "query_safe", "query", "term", "search_term", "keyword", "q")
ZERO_COUNT_FIELDS = ("zero_results", "zero_count", "zero_result_count", "zeros", "empty_count")
HUB_FIELDS = ("hub", "game_hub", "target_hub", "game", "game_slug")
IS_TEST_FIELDS = ("is_test", "test")
ALIAS_FIELDS = ("aliases", "alias")
SOURCE_URL_FIELDS = ("source_url",)
GAME_VERSION_FIELDS = ("game_version",)
LOCATION_FIELDS = ("location_or_requirement",)


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("true", "1", "t", "yes", "y", "예")


def parse_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(round(value))
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        num = float(text)
    except ValueError:
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return int(round(num))


def parse_as_of(value: Any) -> dt.datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO 8601 → KST aware datetime. 비면 지금 KST."""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return dt.datetime.now(KST).replace(microsecond=0)
    if isinstance(value, dt.datetime):
        d = value if value.tzinfo else value.replace(tzinfo=KST)
        return d.astimezone(KST).replace(microsecond=0)
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day, tzinfo=KST)
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(raw)
    except ValueError:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", raw)
        if not m:
            raise ValueError(f"--as-of 형식 오류: {value!r} (예: '2026-12-27T16:00:00+09:00')")
        parsed = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST).replace(microsecond=0)


def kst_iso(value: dt.datetime) -> str:
    return value.astimezone(KST).replace(microsecond=0).isoformat()


def term_key_of(term: str) -> str:
    """검색어 중복 키 — NFKC + 소문자 + 공백·구두점 제거(129-A squish 와 같은 방향)."""
    text = unicodedata.normalize("NFKC", "" if term is None else str(term)).lower()
    text = re.sub(r"[\s\u00a0·,./|(){}'\"’\-+_:;]+", "", text)
    return text


def _slug_token(value: Any) -> str:
    text = unicodedata.normalize("NFKC", "" if value is None else str(value)).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    text = re.sub(r"-{2,}", "-", text)
    return text[:24].strip("-")


def make_slug(term_key: str, hub: Any = None) -> str:
    """결정적 slug — `zero-draft-<hub|query>-<sha1(term_key)[:8]>` (129-A·135-A 와 같은 규칙)."""
    token = _slug_token(hub) or "query"
    digest = hashlib.sha1(term_key.encode("utf-8")).hexdigest()[:8]
    slug = f"zero-draft-{token}-{digest}"
    if not vms.SLUG_RE.match(slug):  # 방어 — 규칙상 나올 수 없지만 fail closed
        slug = f"zero-draft-query-{digest}"
    return slug


def _parse_aliases(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        out = [str(v) for v in value if v is not None and str(v).strip()]
    else:
        out = [part for part in re.split(r"[|\n]", str(value)) if part.strip()]
    cleaned: list[str] = []
    for item in out:
        text = base_pii.normalize_term(item)
        if not text:
            continue
        if text[: base_pii.MAX_LEN].rstrip() not in cleaned:
            cleaned.append(text[: base_pii.MAX_LEN].rstrip())
    return cleaned


# --------------------------------------------------------------------------- #
# 입력 로더 — JSON / CSV (analytics_day1.sql 결과 내보내기 포함)
# --------------------------------------------------------------------------- #
_JSON_LIST_KEYS = (
    "4_zero_result_queries",
    "zero_result_queries",
    "zero_queries",
    "zero_results",
    "rows",
    "items",
    "results",
    "terms",
    "data",
)


def _unwrap_zero_row(row: Any) -> dict | None:
    """행 1개를 정규화한다. 0건 검색어 섹션이 아니면 None."""
    if not isinstance(row, dict):
        return None
    row = _row_norm(row)
    section = row.get("section")
    if section not in (None, "") and ZERO_SECTION_HINT not in str(section).lower():
        return None
    data = row.get("data")
    if isinstance(data, str) and data.strip().startswith("{"):
        try:
            data = json.loads(data)
        except ValueError:
            data = None
    if isinstance(data, dict):
        merged = _row_norm(data)
        for key, value in row.items():
            if key == "data" or key in merged:
                continue
            if value not in (None, ""):
                merged[key] = value
        merged.setdefault("_section", str(section or "zero"))
        return merged
    if isinstance(data, str) and not any(f in row for f in TERM_FIELDS):
        return None
    return row


def _json_items(data: Any) -> tuple[list[Any], str]:
    if isinstance(data, list):
        return data, "json-list"
    if isinstance(data, dict):
        for key in _JSON_LIST_KEYS:
            value = data.get(key)
            if isinstance(value, list):
                return value, f"json-object:{key}"
            if isinstance(value, dict):
                inner, kind = _json_items(value)
                if inner:
                    return inner, f"json-object:{key}.{kind}"
        if isinstance(data.get("data"), dict):
            inner, kind = _json_items(data["data"])
            if inner:
                return inner, f"json-object:data.{kind}"
        if any(k in data for k in ("query_norm", "query", "term")):
            return [data], "json-single"
    return [], "json-empty"


def load_input(path: pathlib.Path | str, fmt: str = "auto") -> tuple[list[dict], str]:
    """입력 파일 → (0건 검색어 행 목록, 감지된 형식). 실패 시 ValueError."""
    p = pathlib.Path(path)
    if not p.is_file():
        raise ValueError(f"입력 파일이 없습니다: {p}")
    if fmt == "auto":
        fmt = "csv" if p.suffix.lower() == ".csv" else "json"
    if fmt == "csv":
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise ValueError("CSV 헤더가 비어 있습니다")
            rows: list[dict] = []
            for raw in reader:
                if not isinstance(raw, dict):
                    continue
                unwrapped = _unwrap_zero_row({k: v for k, v in raw.items() if k is not None})
                if unwrapped is not None:
                    rows.append(unwrapped)
            return rows, "csv"
    if fmt == "json":
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON 파싱 오류: {exc}") from exc
        items, kind = _json_items(data)
        rows = []
        for item in items:
            unwrapped = _unwrap_zero_row(item)
            if unwrapped is not None:
                rows.append(unwrapped)
        return rows, kind
    raise ValueError(f"알 수 없는 입력 형식: {fmt!r}")


def _slugs_from_json(data: Any) -> list[str]:
    out: list[str] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                for key in ("slug", "id"):
                    if isinstance(item.get(key), str):
                        out.append(item[key])
                        break
        return out
    if isinstance(data, dict):
        for key in ("slugs", "existing_slugs", "rows", "items", "data"):
            value = data.get(key)
            if isinstance(value, (list, dict)):
                found = _slugs_from_json(value)
                if found:
                    return found
        return [k for k in data if isinstance(k, str)]
    return out


def load_existing_slugs(value: str | None) -> list[str]:
    """기존 시트 slug 목록 — 파일(txt 줄바꿈 / csv·tsv `slug` 열 / json) 또는 쉼표 목록."""
    if not value:
        return []
    p = pathlib.Path(value)
    raw: list[str]
    if p.is_file():
        text = p.read_text(encoding="utf-8-sig")
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if data is not None:
            raw = _slugs_from_json(data)
        else:
            first_line = next((ln for ln in text.splitlines() if ln.strip()), "")
            if "\t" in first_line or "," in first_line:
                delimiter = "\t" if "\t" in first_line else ","
                parsed = list(csv.reader(io.StringIO(text), delimiter=delimiter))
                header = [_norm_key(h) for h in parsed[0]] if parsed else []
                if "slug" in header:
                    idx = header.index("slug")
                    raw = [r[idx] for r in parsed[1:] if len(r) > idx and r[idx].strip()]
                else:
                    raw = [row[0] for row in parsed if row and row[0].strip()]
            else:
                raw = [ln.split("#")[0].strip() for ln in text.splitlines()]
    else:
        raw = re.split(r"[,\n]+", value)
    return [s.strip().lower() for s in raw if s and s.strip()]


# --------------------------------------------------------------------------- #
# 초안 생성
# --------------------------------------------------------------------------- #
def _draft_row_dict(term: str, slug: str, row: dict, as_of_dt: dt.datetime) -> dict:
    """논리 `missions` 행(10열 dict) — status 는 언제나 draft 로 강제."""
    aliases = [term]
    for extra in _parse_aliases(_field(row, ALIAS_FIELDS)):
        if len(aliases) >= 10:
            break
        if extra.lower() in {a.lower() for a in aliases}:
            continue
        if detect_pii(extra):
            continue
        aliases.append(extra)
    steps = [step.format(term=term) for step in DRAFT_STEPS_TEMPLATE]
    location = _field(row, LOCATION_FIELDS)
    game_version = _field(row, GAME_VERSION_FIELDS)
    draft = {
        "status": DRAFT_STATUS,  # 입력 status 와 무관하게 강제
        "slug": slug,
        "title": f"{term}{DRAFT_TITLE_SUFFIX}",
        "aliases": aliases,
        "next_action": DRAFT_NEXT_ACTION,
        "location_or_requirement": (
            base_pii.normalize_term(location)[:120] if location is not None and str(location).strip() else DRAFT_LOCATION
        ),
        "steps": steps,
        "game_version": (
            base_pii.normalize_term(game_version)[:40]
            if game_version is not None and str(game_version).strip() else DRAFT_GAME_VERSION
        ),
        "verified_at": as_of_dt.date().isoformat(),
    }
    source_url = _field(row, SOURCE_URL_FIELDS)
    if isinstance(source_url, str) and source_url.strip().startswith(("http://", "https://")) \
            and not any(ch.isspace() for ch in source_url.strip()):
        draft["source_url"] = source_url.strip()
    return draft


def build_drafts(
    rows: list[Any],
    *,
    existing_slugs: Iterable[str] | None = None,
    as_of: Any = None,
    pii_mode: str = "exclude",
    limit: int | None = None,
    input_name: str = "",
    input_format: str = "",
) -> dict:
    """0건 검색어 행 → `missions` draft 초안 + 리포트(JSON 직렬화 가능 dict)."""
    if pii_mode not in ("exclude", "mask"):
        raise ValueError(f"pii_mode 는 exclude|mask 중 하나여야 합니다: {pii_mode!r}")
    as_of_dt = parse_as_of(as_of)
    existing = {str(s).strip().lower() for s in (existing_slugs or []) if str(s).strip()}

    counts = {
        "input_rows": 0,
        "draft_rows": 0,
        "excluded_pii": 0,
        "excluded_is_test": 0,
        "excluded_invalid": 0,
        "excluded_single_char": 0,
        "excluded_existing_slug": 0,
        "excluded_duplicate_slug": 0,
        "duplicates_merged": 0,
        "masked_rows_kept": 0,
        "truncated_by_limit": 0,
    }
    pii_by_kind: dict[str, int] = {}
    pii_by_pattern: dict[str, int] = {}
    masked_previews: list[str] = []
    candidates: list[dict] = []
    seen_keys: set[str] = set()

    for raw in rows:
        counts["input_rows"] += 1
        if not isinstance(raw, dict):
            counts["excluded_invalid"] += 1
            continue
        row = _row_norm(raw)
        raw_term = _field(row, TERM_FIELDS)
        if raw_term is None:
            counts["excluded_invalid"] += 1
            continue
        term_full = base_pii.normalize_term(raw_term)
        if term_full is None:
            counts["excluded_invalid"] += 1
            continue
        if parse_bool(_field(row, IS_TEST_FIELDS)):
            counts["excluded_is_test"] += 1
            continue
        zero_raw = _field(row, ZERO_COUNT_FIELDS)
        if zero_raw is None:
            zero_count = 1
        else:
            parsed_zero = parse_int(zero_raw)
            if parsed_zero is None or parsed_zero <= 0:
                counts["excluded_invalid"] += 1
                continue
            zero_count = parsed_zero

        # PII 검사 — 80자 절단 전 정규화 원문 전체
        hits = detect_pii(term_full)
        if hits:
            counts["excluded_pii"] += 1
            for kind in hits:
                pii_by_kind[kind] = pii_by_kind.get(kind, 0) + 1
            for name in pii_pattern_names(term_full):
                pii_by_pattern[name] = pii_by_pattern.get(name, 0) + 1
            masked_previews.append(mask_query(term_full))
            if pii_mode != "mask":
                continue
            masked = mask_query(term_full)
            visible = _PII_TOKEN_RE.sub("", masked).strip()
            if len(term_key_of(visible)) < 2:
                continue
            term = masked
            pii_masked = True
            counts["masked_rows_kept"] += 1
        else:
            term = term_full[: base_pii.MAX_LEN].rstrip()
            if not term:
                counts["excluded_invalid"] += 1
                continue
            pii_masked = False

        key = term_key_of(term)
        if len(key) < 2:
            counts["excluded_single_char"] += 1
            continue
        hub = _field(row, HUB_FIELDS)
        hub_value = str(hub).strip() if hub is not None else None
        if key in seen_keys:
            # 중복 검색어 — 빈도 합산(결정적: 먼저 정렬된 대표가 메타를 갖는다)
            for cand in candidates:
                if cand["term_key"] == key:
                    cand["zero_count"] += zero_count
                    break
            counts["duplicates_merged"] += 1
            continue
        seen_keys.add(key)
        candidates.append({
            "term": term,
            "term_key": key,
            "zero_count": zero_count,
            "hub": hub_value,
            "pii_masked": pii_masked,
            "row": row,
        })

    # 결정적 정렬 — 빈도 내림차순 → term_key 오름차순
    candidates.sort(key=lambda c: (-c["zero_count"], c["term_key"]))

    drafts: list[dict] = []
    sheet_rows: list[dict] = []
    generated_slugs: set[str] = set()
    for cand in candidates:
        if limit is not None and len(drafts) >= int(limit):
            counts["truncated_by_limit"] += 1
            continue
        slug = make_slug(cand["term_key"], cand["hub"])
        if slug in existing:
            counts["excluded_existing_slug"] += 1
            continue
        if slug in generated_slugs:
            counts["excluded_duplicate_slug"] += 1
            continue
        draft = _draft_row_dict(cand["term"], slug, cand["row"], as_of_dt)
        generated_slugs.add(slug)
        drafts.append({
            "slug": slug,
            "title": draft["title"],
            "term": cand["term"],
            "zero_count": cand["zero_count"],
            "hub": cand["hub"],
            "pii_masked": cand["pii_masked"],
            "status": draft["status"],
        })
        sheet_rows.append(draft)
    counts["draft_rows"] = len(drafts)

    validation_problems = vms.validate_rows(sheet_rows, require_category=False)
    guardrail_problems = check_guardrails(sheet_rows, drafts, masked_previews)

    report = {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "status": "draft",
        "auto_publish": False,
        "generated_at": kst_iso(as_of_dt),
        "columns": list(COLUMNS),
        "input": {"file": input_name, "format": input_format, "rows": counts["input_rows"]},
        "pii": {
            "mode": pii_mode,
            "pattern_count": PII_PATTERN_COUNT,
            "base_pattern_count": len(base_pii.PII_PATTERNS),
            "extended_pattern_count": len(EXTENDED_PII_PATTERNS),
            "patterns": list(PII_PATTERN_NAMES),
            "kinds": list(PII_KINDS),
            "detected_rows": counts["excluded_pii"],
            "by_kind": dict(sorted(pii_by_kind.items())),
            "by_pattern": dict(sorted(pii_by_pattern.items())),
            "masked_previews": masked_previews,
            "raw_text_in_report": False,
        },
        "summary": counts,
        "drafts": drafts,
        "guardrails": {
            "draft_status_forced": DRAFT_STATUS,
            "forbidden_statuses": list(FORBIDDEN_STATUSES),
            "auto_publish": False,
            "mutates_source_data": False,
            "forbid_raw_pii_in_output": True,
            "requires_human_review": True,
            "draft_placeholders": {
                "next_action": DRAFT_NEXT_ACTION,
                "location_or_requirement": DRAFT_LOCATION,
                "game_version": DRAFT_GAME_VERSION,
                "verified_at": "초안 생성일(KST) — 실제 검증일 아님(검증 후 갱신)",
            },
        },
        "validation": {
            "problems": validation_problems,
            "guardrail_problems": guardrail_problems,
        },
    }
    result = {
        "report": report,
        "drafts": drafts,
        "sheet_rows": sheet_rows,
        "validation_problems": validation_problems,
        "guardrail_problems": guardrail_problems,
    }
    return result


def check_guardrails(sheet_rows: list[dict], drafts: list[dict], masked_previews: list[str]) -> list[str]:
    """가드레일 검사 — draft 강제 · 금지 status · 출력 PII 잔존 · 원문 PII 미출력."""
    problems: list[str] = []
    for i, row in enumerate(sheet_rows):
        if row.get("status") != DRAFT_STATUS:
            problems.append(f"sheet_rows[{i}]: status 가 draft 가 아님({row.get('status')!r})")
        for col in ("title", "next_action", "location_or_requirement", "game_version"):
            value = row.get(col)
            if value is not None and detect_pii(value):
                problems.append(f"sheet_rows[{i}].{col}: PII 패턴이 남음")
        for j, alias in enumerate(row.get("aliases") or []):
            if detect_pii(alias):
                problems.append(f"sheet_rows[{i}].aliases[{j}]: PII 패턴이 남음")
        for j, step in enumerate(row.get("steps") or []):
            if detect_pii(step):
                problems.append(f"sheet_rows[{i}].steps[{j}]: PII 패턴이 남음")
    for i, draft in enumerate(drafts):
        if draft.get("status") != DRAFT_STATUS:
            problems.append(f"drafts[{i}]: status 가 draft 가 아님")
        if detect_pii(draft.get("term")):
            problems.append(f"drafts[{i}].term: PII 패턴이 남음")
    for i, preview in enumerate(masked_previews):
        if detect_pii(preview):
            problems.append(f"masked_previews[{i}]: 마스킹 뒤에도 PII 패턴이 남음")
    return problems


# --------------------------------------------------------------------------- #
# TSV 렌더링
# --------------------------------------------------------------------------- #
def render_tsv(sheet_rows: list[dict]) -> str:
    """`missions` 10열 TSV(RFC 4180 · 탭 구분 · 줄바꿈 든 셀은 큰따옴표) — 헤더 1행 포함."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(list(COLUMNS))
    for logical in sheet_rows:
        cell_row = vms.to_sheet_row(logical)
        writer.writerow(["" if cell_row.get(col) is None else cell_row.get(col) for col in COLUMNS])
    return buf.getvalue()


def render_summary(report: dict) -> str:
    s = report["summary"]
    return (
        f"[161-A] input={s['input_rows']} rows · drafts={s['draft_rows']} · "
        f"excluded: pii={s['excluded_pii']} is_test={s['excluded_is_test']} invalid={s['excluded_invalid']} "
        f"single_char={s['excluded_single_char']} existing_slug={s['excluded_existing_slug']} "
        f"duplicate_slug={s['excluded_duplicate_slug']} duplicates_merged={s['duplicates_merged']} · "
        f"pii_patterns={report['pii']['pattern_count']} (mode={report['pii']['mode']})"
    )


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="161-A — 0건 검색어 → Google Sheets missions 10열 draft 초안 변환기 (초안 전용)"
    )
    parser.add_argument("--input", required=True, help="0건 검색어 CSV/JSON 파일 (analytics_day1.sql 4_zero_result_queries 내보내기)")
    parser.add_argument("--format", default="auto", choices=("auto", "json", "csv"), help="입력 형식 (기본 auto)")
    parser.add_argument("--existing-slugs", default=None,
                        help="기존 시트 slug 목록 파일(txt/csv/tsv/json) 또는 쉼표 목록 (선택)")
    parser.add_argument("--output", default=None, help="출력 TSV 경로 (없으면 표준출력)")
    parser.add_argument("--report", default=None, help="요약 리포트 JSON 경로 (선택)")
    parser.add_argument("--as-of", default=None, help="기준 시각 (ISO 8601 / 'YYYY-MM-DD HH:MM', KST · 기본 지금)")
    parser.add_argument("--pii-mode", default="exclude", choices=("exclude", "mask"),
                        help="PII 검출 시 처리 — exclude(기본, 제외) | mask(구간 마스킹 후 유지)")
    parser.add_argument("--limit", type=int, default=None, help="초안 최대 행 수 (선택)")
    parser.add_argument("--strict", action="store_true", help="검증·가드레일 위반 시 exit 1")
    parser.add_argument("--quiet", action="store_true", help="요약 한 줄 출력 생략")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        rows, detected = load_input(args.input, args.format)
        existing = load_existing_slugs(args.existing_slugs)
        built = build_drafts(
            rows,
            existing_slugs=existing,
            as_of=args.as_of,
            pii_mode=args.pii_mode,
            limit=args.limit,
            input_name=pathlib.Path(args.input).name,
            input_format=detected,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report = built["report"]
    tsv_text = render_tsv(built["sheet_rows"])

    # 출력 TSV 자체의 PII 잔존 검사(방어)
    tsv_problems = []
    for i, logical in enumerate(built["sheet_rows"]):
        if detect_pii(logical.get("title")) or detect_pii(" ".join(logical.get("aliases") or [])):
            tsv_problems.append(f"sheet_rows[{i}]: TSV 출력에 PII 잔존")
    problems = list(built["validation_problems"]) + list(built["guardrail_problems"]) + tsv_problems
    report["validation"]["problems"] = list(built["validation_problems"]) + tsv_problems

    if args.output:
        out_path = pathlib.Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(tsv_text, encoding="utf-8")
        report["tsv"] = {"path": str(out_path), "data_rows": len(built["sheet_rows"]),
                         "header": list(COLUMNS)}
    else:
        sys.stdout.write(tsv_text)

    if args.report:
        rep_path = pathlib.Path(args.report)
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if problems and args.strict:
        for problem in problems:
            print(f"[guardrail] {problem}", file=sys.stderr)
        return 1
    if problems:
        # 생성기 자체 결함 — 조용히 넘기지 않는다
        for problem in problems:
            print(f"[guardrail] {problem}", file=sys.stderr)
        return 1
    if not args.quiet and args.output:
        print(render_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
