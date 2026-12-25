"""116-A — 검색어 PII 차단·정규화 가드 (제안 구현).

`public.search_events.query_norm` 에 남기기 전에 검색어를 정규화하고, 개인정보(PII)
패턴이 보이면 ``None`` 을 돌려 "저장하지 않음"을 나타낸다. 저장소의 정적 사이트는
아직 DB 에 연결되어 있지 않으며, 이 모듈은 수집 Edge Function·배치 적재가 쓰게 될
레퍼런스 구현이다. (실제 Postgres 실행은 미검증 — supabase/schema.sql 의 CHECK·트리거와
같은 범주를 같은 순서로 적용한다.)

정책 (docs/116a-supabase-search-events-and-pii.md §5 와 같은 값)
------------------------------------------------------------------
1. 정규화 — 공백류(스페이스·탭·개행 등) 연속을 1칸으로 줄이고 앞뒤를 trim 한다.
   (chrome.js ``clean()`` 의 공백 축약·trim 과 같은 규칙. 대소문자·구두점은 바꾸지 않는다.)
2. 빈 값 — 빈 문자열·공백만 남으면 ``None`` (저장 안 함).
3. PII 검사 — 정규화한 **전체 문자열(80자 절단 전)** 에서 이메일·전화번호(국내/국제)·
   URL(http://, https://, www.)·주민등록번호·카드번호 패턴을 찾는다.
   하나라도 걸리면 ``None``. 검사용 사본에만 NFKC 를 적용해 전각 숫자·문자를 펴서 본다.
4. 길이 제한 80자 — **80자 초과는 절단(truncate)** 해서 80자까지 저장한다.
   ``None``(폐기)이 아니다 — chrome.js ``clean(term, 60)`` 의 절단과 같은 방향.
   절단은 PII 검사 **뒤**에 하므로, 80자 밖으로 잘려 나갈 PII 조각이 검사를 빠져나갈 수 없다.
   절단 뒤 끝에 남은 공백은 다시 trim 한다.
"""
from __future__ import annotations

import re
import unicodedata

__all__ = [
    "MAX_LEN",
    "PII_PATTERNS",
    "pii_kinds",
    "contains_pii",
    "normalize_term",
    "sanitize_query",
]

MAX_LEN = 80

_WS_RE = re.compile(r"\s+")

# --- PII 패턴 -----------------------------------------------------------------
# 이메일: 공백·@ 없이 이어진 로컬@도메인.표기  (chrome.js scrubPII 와 같은 식)
_EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
# URL: http:// · https:// · www.  (대소문자 무시)
_URL_RE = re.compile(r"(?:https?://|www\.)", re.IGNORECASE)
# 전화 — 국제·일반: 숫자 9개 이상이 공백·괄호·점·하이픈(최대 2칸)으로 이어진 형태
#   (예: 010-1234-5678 · 02-123-4567 · +82 10-1234-5678 · +1 (415) 555-2671)
#   8자리 이하(날짜 2026-12-25 등)는 숫자가 모자라 여기 걸리지 않는다.
_PHONE_RE = re.compile(r"(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}")
# 전화 — 국내 지역·휴대: 0으로 시작 (02-123-4567, 010-1234-5678, 01012345678)
_PHONE_KR_RE = re.compile(r"(?<![0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")
# 전화 — 국내 대표번호: 1588-1234 같은 8자리
_PHONE_KR_REP_RE = re.compile(r"(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])")
# 주민등록번호: 6자리 + 7자리 (900101-1234567 / 9001011234567)
_RRN_RE = re.compile(r"(?<![0-9])[0-9]{6}[- ]?[0-9]{7}(?![0-9])")
# 카드번호: 4자리 묶음 3개 + 1~4자리 (4111-1111-1111-1111 / 4111111111111111)
_CARD_RE = re.compile(r"(?<![0-9])(?:[0-9]{4}[- ]?){3}[0-9]{1,4}(?![0-9])")
# 긴 숫자열: 13~19자리(구분자 허용) — 주민번호·카드번호·계좌류 포괄 차단
_LONG_DIGITS_RE = re.compile(r"(?<![0-9])[0-9](?:[- ]?[0-9]){12,18}(?![0-9])")
# 날짜(YYYY-MM-DD · YYYY.MM.DD · YYYY/MM/DD) — 전화 검사에서만 잠시 지운다.
#   날짜 검색어(예: '2026-12-25')가 전화로 오인되지 않게 한다.
_DATE_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")

PII_PATTERNS = (
    ("email", _EMAIL_RE),
    ("url", _URL_RE),
    ("phone", _PHONE_RE),
    ("phone_kr", _PHONE_KR_RE),
    ("phone_kr_rep", _PHONE_KR_REP_RE),
    ("rrn", _RRN_RE),
    ("card", _CARD_RE),
    ("long_id", _LONG_DIGITS_RE),
)


def normalize_term(term) -> str | None:
    """공백류 연속을 1칸으로 줄이고 앞뒤를 trim. 비면 ``None``."""
    if term is None:
        return None
    value = _WS_RE.sub(" ", str(term)).strip()
    return value or None


def pii_kinds(text) -> list[str]:
    """검색어에서 걸린 PII 패턴 이름 목록(비어 있으면 PII 없음)."""
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return []
    phone_probe = _DATE_RE.sub(" ", probe)
    found: list[str] = []
    for name, rx in PII_PATTERNS:
        hay = phone_probe if name.startswith("phone") else probe
        if rx.search(hay) is not None:
            found.append(name)
    return found


def contains_pii(text) -> bool:
    """PII 패턴이 하나라도 걸리면 True."""
    return bool(pii_kinds(text))


def sanitize_query(term) -> str | None:
    """검색어를 로그용 query_norm 으로 바꾼다. PII·빈 값이면 ``None``.

    순서: 공백 정규화 → 빈 값 폐기 → PII 검사(80자 절단 전) → 80자 절단 → 끝 공백 trim.
    """
    norm = normalize_term(term)
    if norm is None:
        return None
    if pii_kinds(norm):
        return None
    out = norm[:MAX_LEN].rstrip()
    return out or None
