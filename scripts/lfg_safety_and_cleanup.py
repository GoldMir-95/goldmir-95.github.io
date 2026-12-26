#!/usr/bin/env python3
"""144-A LFG(Duo/파티) 만료 자동 청소 · 신고/차단/PII 안전장치 — 순수 로직 + 정적 SQL 감사.

    python3 scripts/lfg_safety_and_cleanup.py --self-test
    python3 scripts/lfg_safety_and_cleanup.py --self-test --json
    python3 scripts/lfg_safety_and_cleanup.py --state state.json --now 2026-12-26T12:00:00+09:00 --json
    python3 scripts/lfg_safety_and_cleanup.py --audit-sql nextjs-app/supabase/migrations/003_lfg_and_profiles.sql --json

무엇을 하나
  · LFG 모집글(Duo/LFG)의 **만료 자동 제외·만료 전환·보관 기간 경과 정리**를 순수 함수로 계산한다.
  · **서로 다른 신고자 3명 이상 → 자동 removed**, 중복 신고 1회 계산, 자기 신고 거부,
    **악성 유저 쿨다운**(자동 숨김 2건/24h → 24h 작성 제한, 거부된 신고 3건/24h → 24h 신고 제한).
  · **PII**(실명·전화·이메일·주민번호·카드·계좌·외부 피싱 링크) 와 **XSS**(HTML 태그·javascript:·data:text/html)
    필터. 익명 핸들(^[a-z0-9_]{3,24}$)만 허용.
  · **차단 양방향 제외**(내가 차단한 사람 + 나를 차단한 사람) 목록 필터.
  · **동시 정원 초과 방지** — slots_filled 비교 후 교체(compare-and-set)로 마지막 자리 동시 차감 차단.
  · `--audit-sql` — 마이그레이션 SQL(nextjs-app/supabase/migrations/003_lfg_and_profiles.sql)을
    **정적으로만** 읽어 테이블·컬럼 화이트리스트·기본 거부 RLS·service_role 전용 권한·제약·함수 계약을 감사한다.
    (실제 DB 서버·클라이언트 연결 없음 — 이 저장소에는 DB 연결이 없다.)

레퍼런스 구현(TS): nextjs-app/src/lib/lfg/safety.ts — 같은 상수·정규식·경계값.
DB 방어층: nextjs-app/supabase/migrations/003_lfg_and_profiles.sql.

종료 코드: 0 정상, 1 감사 high 소견 또는 self-test 실패.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATION_PATH = ROOT / "nextjs-app" / "supabase" / "migrations" / "003_lfg_and_profiles.sql"

# ---------------------------------------------------------------------------
# 상수 — nextjs-app/src/lib/lfg/safety.ts · 003_lfg_and_profiles.sql 과 같은 값
# ---------------------------------------------------------------------------
GAME_SLUGS = (
    "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
    "wuwa", "genshin", "starrail", "maplestory", "sts2",
)
PLATFORM_TAGS = (
    "steam", "epic", "riot", "xbox", "playstation", "nintendo",
    "battlenet", "kakao", "naver", "discord", "google", "apple",
)
PURPOSE_TAGS = ("rank-duo", "mayhem-party", "boss-coop", "early-quest", "raid-coop", "other")
PURPOSE_LABELS = {
    "rank-duo": "랭크 듀오",
    "mayhem-party": "증바람 파티",
    "boss-coop": "보스 협동",
    "early-quest": "초반 퀘스트",
    "raid-coop": "레이드 협동",
    "other": "기타",
}
REPORT_REASONS = ("spam", "abuse", "pii", "scam", "off_topic", "other")
POST_STATUSES = ("open", "full", "closed", "expired", "removed")
VISIBILITIES = ("private", "friends", "public")

TTL_MIN_MINUTES = 30
TTL_DEFAULT_MINUTES = 120       # 기본 2시간
TTL_MAX_MINUTES = 24 * 60       # 최대 24시간
SLOTS_MIN = 2
SLOTS_MAX = 10
REPORT_REMOVE_THRESHOLD = 3     # 서로 다른 신고자 3명 이상 → 자동 removed
RETENTION_DAYS_DEFAULT = 7      # 만료·종료 글 보관 기간
AUTHOR_REMOVED_LIMIT = 2        # 24시간 내 자동 숨김 글 2건 → 작성 쿨다운
REPORTER_REJECTED_LIMIT = 3     # 24시간 내 거부된 신고 3건 → 신고 쿨다운
COOLDOWN_HOURS = 24
COOLDOWN_WINDOW_HOURS = 24

HANDLE_RE = re.compile(r"^[a-z0-9_]{3,24}$")
REGION_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
POST_ID_RE = re.compile(r"^lfg_[a-z0-9]{8,24}$")

# PII — scripts/search_pii_guard.py · supabase/schema.sql(search_events) 과 같은 범주 + 계좌/외부 링크
PII_PATTERNS = {
    "email": re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+"),
    "phone_kr": re.compile(r"(^|[^0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}([^0-9]|$)"),
    "phone_intl": re.compile(r"\+?[0-9][0-9\s().-]{7,}[0-9]"),
    "rrn": re.compile(r"(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)"),
    "card": re.compile(r"(^|[^0-9])([0-9]{4}[-\s]?){3}[0-9]{1,4}([^0-9]|$)"),
    "account": re.compile(r"(^|[^0-9])[0-9]([-\s]?[0-9]){9,18}([^0-9]|$)"),
    "url": re.compile(r"(https?://|www\.)", re.IGNORECASE),
    "contact_link": re.compile(
        r"(discord\.gg/|discord\.com/invite|open\.kakao\.com|pf\.kakao\.com|t\.me/|wa\.me/|bit\.ly/|tinyurl\.com/)",
        re.IGNORECASE,
    ),
}
XSS_PATTERNS = {
    "html_tag": re.compile(r"<\s*/?\s*[a-zA-Z][^>]*>"),
    "script_close": re.compile(r"</\s*script", re.IGNORECASE),
    "js_scheme": re.compile(r"javascript\s*:", re.IGNORECASE),
    "data_html": re.compile(r"data\s*:\s*text/html", re.IGNORECASE),
    "event_handler": re.compile(r"\bon[a-z]{2,}\s*=", re.IGNORECASE),
}

POST_FIELDS = (
    "game_slug", "server_region", "purpose_tag", "mic_required",
    "slots_total", "slots_filled", "contact_handle", "ttl_minutes",
)
PROFILE_FIELDS = (
    "handle", "display_name", "pinned_game", "favorite_games",
    "daily_routine", "platform_tags", "visibility", "deletion_requested_at",
)
REPORT_FIELDS = ("reason",)

# 감사 기준 — 마이그레이션의 테이블 컬럼 화이트리스트(선언 순서 그대로)
TABLE_COLUMNS = {
    "lfg_posts": ("id", "game_slug", "server_region", "purpose_tag", "mic_required",
                  "slots_total", "slots_filled", "contact_handle", "expires_at",
                  "status", "report_count", "created_at"),
    "gamer_profiles": ("handle", "display_name", "pinned_game", "favorite_games",
                       "daily_routine", "platform_tags", "visibility",
                       "deletion_requested_at", "created_at", "updated_at"),
    "lfg_reports": ("id", "post_id", "reporter_handle", "reason", "created_at"),
    "user_blocks": ("id", "blocker_handle", "blocked_handle", "created_at"),
}
FORBIDDEN_COLUMN_NAMES = frozenset({
    "email", "e_mail", "phone", "phone_number", "tel", "telephone",
    "real_name", "full_name", "name", "address", "home_address",
    "account", "account_number", "bank_account", "resident_number", "rrn", "ssn",
    "password", "password_hash", "token", "access_token", "refresh_token", "api_key",
    "ip", "ip_address", "user_agent", "cookie", "birthday", "birthdate",
})
FORBIDDEN_COLUMN_SUFFIXES = ("_email", "_phone", "_tel", "_address", "_account", "_token", "_password", "_rrn", "_ssn")
REQUIRED_FUNCTIONS = (
    "nexa_contains_pii", "lfg_posts_guard", "gamer_profiles_guard", "lfg_reports_guard",
    "lfg_reports_apply", "user_blocks_guard", "lfg_list_visible", "lfg_join_slot",
    "lfg_report_post", "cleanup_lfg_posts",
)
PUBLIC_RPC_FUNCTIONS = ("lfg_list_visible", "lfg_join_slot", "lfg_report_post", "cleanup_lfg_posts")


# ---------------------------------------------------------------------------
# 시간·문자열 도우미
# ---------------------------------------------------------------------------
def parse_dt(value) -> datetime:
    """오프셋 포함 ISO 8601 / datetime → aware datetime. 오프셋 없으면 ValueError."""
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone offset is required")
    return dt


def to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_dt(value) -> datetime:
    return value if isinstance(value, datetime) else parse_dt(value)


def normalize_text(value) -> str:
    """NFC 정규화 · 제어문자 → 공백 · 연속 공백 1칸 · 앞뒤 trim."""
    text = unicodedata.normalize("NFC", "" if value is None else str(value))
    text = "".join(" " if (ord(ch) < 32 or ord(ch) == 127) else ch for ch in text)
    return re.sub(r"\s+", " ", text).strip()


def scan_text(value) -> dict:
    """PII·XSS 패턴 이름 목록. {"pii": [...], "xss": [...]}."""
    text = "" if value is None else str(value)
    return {
        "pii": sorted(name for name, rx in PII_PATTERNS.items() if rx.search(text)),
        "xss": sorted(name for name, rx in XSS_PATTERNS.items() if rx.search(text)),
    }


def _scan_errors(text: str) -> list[str]:
    hit = scan_text(text)
    return [f"pii_blocked:{n}" for n in hit["pii"]] + [f"xss_blocked:{n}" for n in hit["xss"]]


def validate_handle(value) -> str | None:
    """익명 핸들만 허용(소문자 스네이크 3~24자). PII·XSS 가 섞이면 None."""
    if not isinstance(value, str):
        return None
    handle = value.strip().lower()
    if not HANDLE_RE.fullmatch(handle):
        return None
    hit = scan_text(handle)
    if hit["pii"] or hit["xss"]:
        return None
    return handle


def _as_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,6}", value.strip()):
        return int(value.strip())
    return None


def _unknown_fields(payload: dict, allowed: tuple[str, ...]) -> list[str]:
    return [f"unknown_field:{k}" for k in sorted(payload) if k not in allowed]


# ---------------------------------------------------------------------------
# 검증 — 모집글(payload) / 프로필(payload) / 신고(payload)
# ---------------------------------------------------------------------------
def validate_post(payload, now, author_handle: str | None = None) -> dict:
    """모집글 입력 검증·정규화. 반환 {ok, errors, post}.

    허용 필드: game_slug · server_region · purpose_tag · mic_required · slots_total ·
               slots_filled · contact_handle · ttl_minutes
    TTL: 기본 120분 · 허용 30~1440분(최대 24시간).
    """
    errors: list[str] = []
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["invalid_payload"], "post": None}
    now = _as_dt(now)

    errors += _unknown_fields(payload, POST_FIELDS)

    # 자유 문자열 1차 스캔(PII·XSS) — 필드 검증보다 먼저
    for key in ("game_slug", "server_region", "purpose_tag", "contact_handle"):
        val = payload.get(key)
        if isinstance(val, str):
            errors += _scan_errors(val)

    game_slug = str(payload.get("game_slug", "")).strip().lower()
    if game_slug not in GAME_SLUGS:
        errors.append("invalid_game_slug")

    server_region = str(payload.get("server_region", "")).strip().lower()
    if not (2 <= len(server_region) <= 32 and REGION_RE.fullmatch(server_region)):
        errors.append("invalid_server_region")

    purpose_tag = str(payload.get("purpose_tag", "")).strip().lower()
    if purpose_tag not in PURPOSE_TAGS:
        errors.append("invalid_purpose_tag")

    mic_raw = payload.get("mic_required", False)
    if not isinstance(mic_raw, bool):
        errors.append("invalid_mic_required")
        mic_required = False
    else:
        mic_required = mic_raw

    slots_total = _as_int(payload.get("slots_total"))
    if slots_total is None or not (SLOTS_MIN <= slots_total <= SLOTS_MAX):
        errors.append("invalid_slots_total")
        slots_total_ok = False
    else:
        slots_total_ok = True

    slots_filled_raw = payload.get("slots_filled", 1)
    slots_filled = _as_int(slots_filled_raw)
    if slots_filled is None or slots_filled < 0:
        errors.append("invalid_slots_filled")
    elif slots_total_ok and slots_filled > slots_total:
        errors.append("slots_filled_exceeds_total")

    ttl_raw = payload.get("ttl_minutes", TTL_DEFAULT_MINUTES)
    ttl_minutes = _as_int(ttl_raw)
    if ttl_minutes is None:
        errors.append("invalid_ttl")
    elif ttl_minutes < TTL_MIN_MINUTES:
        errors.append("ttl_too_short")
    elif ttl_minutes > TTL_MAX_MINUTES:
        errors.append("ttl_too_long")

    handle_source = payload.get("contact_handle", author_handle)
    contact_handle = validate_handle(handle_source) if handle_source is not None else None
    if contact_handle is None:
        errors.append("invalid_contact_handle")
    elif author_handle is not None and validate_handle(author_handle) not in (None, contact_handle):
        errors.append("handle_mismatch")

    if errors:
        return {"ok": False, "errors": sorted(set(errors)), "post": None}

    created_at = now
    expires_at = now + timedelta(minutes=ttl_minutes)
    status = "full" if slots_filled >= slots_total else "open"
    post = {
        "id": payload.get("id") if isinstance(payload.get("id"), str) else f"lfg_{secrets.token_hex(6)}",
        "game_slug": game_slug,
        "server_region": server_region,
        "purpose_tag": purpose_tag,
        "mic_required": mic_required,
        "slots_total": slots_total,
        "slots_filled": slots_filled,
        "contact_handle": contact_handle,
        "expires_at": to_iso(expires_at),
        "status": status,
        "report_count": 0,
        "created_at": to_iso(created_at),
        "ttl_minutes": ttl_minutes,
    }
    return {"ok": True, "errors": [], "post": post}


def validate_profile(payload) -> dict:
    """최소 크로스 플랫폼 프로필 검증·정규화. PII 컬럼 없음 — 문자열은 display_name 뿐."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["invalid_payload"], "profile": None}
    errors += _unknown_fields(payload, PROFILE_FIELDS)

    handle = validate_handle(payload.get("handle"))
    if handle is None:
        errors.append("invalid_handle")

    display_raw = payload.get("display_name")
    if not isinstance(display_raw, str):
        errors.append("invalid_display_name")
        display_name = ""
    else:
        errors += _scan_errors(display_raw)
        display_name = normalize_text(display_raw)
        if not (1 <= len(display_name) <= 32):
            errors.append("invalid_display_name")

    pinned_game = payload.get("pinned_game")
    if pinned_game is not None:
        pinned_game = str(pinned_game).strip().lower()
        if pinned_game not in GAME_SLUGS:
            errors.append("invalid_pinned_game")
    if pinned_game == "":
        pinned_game = None

    def _slug_list(key: str, max_len: int, allowed: tuple[str, ...], label: str) -> list[str]:
        raw = payload.get(key, [])
        if raw is None:
            raw = []
        if not isinstance(raw, list):
            errors.append(f"invalid_{label}")
            return []
        out: list[str] = []
        for item in raw:
            if not isinstance(item, str):
                errors.append(f"invalid_{label}")
                return []
            errors.extend(_scan_errors(item))
            slug = item.strip().lower()
            if slug not in allowed:
                errors.append(f"invalid_{label}")
                return []
            if slug in out:
                errors.append(f"duplicate_{label}")
                return []
            out.append(slug)
        if len(out) > max_len:
            errors.append(f"too_many_{label}")
        return out

    favorite_games = _slug_list("favorite_games", 10, GAME_SLUGS, "favorite_games")
    daily_routine = _slug_list("daily_routine", 6, GAME_SLUGS, "daily_routine")
    platform_tags = _slug_list("platform_tags", 10, PLATFORM_TAGS, "platform_tags")

    visibility = str(payload.get("visibility", "private")).strip().lower()
    if visibility not in VISIBILITIES:
        errors.append("invalid_visibility")

    deletion_raw = payload.get("deletion_requested_at")
    deletion_requested_at = None
    if deletion_raw is not None:
        try:
            deletion_requested_at = to_iso(parse_dt(deletion_raw))
        except ValueError:
            errors.append("invalid_deletion_requested_at")
        if visibility != "private":
            visibility = "private"  # 삭제 요청 → 비공개 강제

    if errors:
        return {"ok": False, "errors": sorted(set(errors)), "profile": None}

    return {
        "ok": True,
        "errors": [],
        "profile": {
            "handle": handle,
            "display_name": display_name,
            "pinned_game": pinned_game,
            "favorite_games": favorite_games,
            "daily_routine": daily_routine,
            "platform_tags": platform_tags,
            "visibility": visibility,
            "deletion_requested_at": deletion_requested_at,
        },
    }


def validate_report(payload) -> dict:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["invalid_payload"], "report": None}
    errors += _unknown_fields(payload, REPORT_FIELDS)
    reason = str(payload.get("reason", "")).strip().lower()
    if reason not in REPORT_REASONS:
        errors.append("invalid_reason")
    if errors:
        return {"ok": False, "errors": sorted(set(errors)), "report": None}
    return {"ok": True, "errors": [], "report": {"reason": reason}}


# ---------------------------------------------------------------------------
# 상태 전이 — 만료 · 노출 목록 · 신고 · 차단 · 참여 · 청소 · 쿨다운
# ---------------------------------------------------------------------------
def effective_status(post: dict, now) -> str:
    """expires_at <= now(정각 포함) 이면 유효 상태는 expired."""
    now = _as_dt(now)
    status = post.get("status", "open")
    if status in ("open", "full") and parse_dt(post["expires_at"]) <= now:
        return "expired"
    return status


def _blocked_for(blocks, viewer_handle: str | None) -> set[str]:
    """양방향 차단 집합 — 내가 차단한 사람 + 나를 차단한 사람."""
    viewer = (viewer_handle or "").strip().lower()
    blocked: set[str] = set()
    if not viewer:
        return blocked
    for block in blocks or ():
        blocker = str(block.get("blocker_handle", "")).strip().lower()
        target = str(block.get("blocked_handle", "")).strip().lower()
        if blocker == viewer:
            blocked.add(target)
        if target == viewer:
            blocked.add(blocker)
    return blocked


def visible_posts(posts, viewer_handle: str | None, now, game_slug: str | None = None, blocks=()) -> list[dict]:
    """공개 목록: 만료·removed/closed·신고 3명 이상·차단 양방향 제외. 최신순."""
    now = _as_dt(now)
    blocked = _blocked_for(blocks, viewer_handle)
    viewer = (viewer_handle or "").strip().lower()
    result = []
    for post in posts:
        status = effective_status(post, now)
        if status not in ("open", "full"):
            continue
        if int(post.get("report_count", 0)) >= REPORT_REMOVE_THRESHOLD:
            continue
        author = str(post.get("contact_handle", "")).strip().lower()
        # 자기 글은 자기 차단 집합에 걸리지 않지만, 타인 차단은 양방향 모두 제외
        if author in blocked and author != viewer:
            continue
        if game_slug and post.get("game_slug") != game_slug:
            continue
        result.append(post)
    result.sort(key=lambda p: parse_dt(p.get("created_at", p["expires_at"])), reverse=True)
    return result


def report_post(posts, reports, post_id: str, reporter_handle: str, reason: str, now, events=None) -> dict:
    """신고 1건 처리. 서로 다른 신고자 3명 이상 → status='removed' 자동 숨김.

    반환 {ok, code, duplicate, report_count, status, auto_removed}
    """
    now = _as_dt(now)
    reporter = validate_handle(reporter_handle)

    def _reject(code: str) -> dict:
        if events is not None and reporter is not None:
            events.append({"type": "rejected_report", "handle": reporter, "code": code, "at": to_iso(now)})
        return {"ok": False, "code": code, "duplicate": False}

    if reporter is None:
        return {"ok": False, "code": "invalid_handle", "duplicate": False}
    if reason not in REPORT_REASONS:
        return _reject("invalid_reason")

    post = next((p for p in posts if p.get("id") == post_id), None)
    if post is None:
        return _reject("not_found")
    if str(post.get("contact_handle", "")).lower() == reporter:
        return _reject("self_report")
    if effective_status(post, now) not in ("open", "full"):
        return {"ok": False, "code": "post_closed", "duplicate": False,
                "report_count": int(post.get("report_count", 0)), "status": post.get("status")}

    already = any(
        r.get("post_id") == post_id and str(r.get("reporter_handle", "")).lower() == reporter
        for r in reports
    )
    if already:
        return {"ok": True, "code": "duplicate_report", "duplicate": True,
                "report_count": int(post.get("report_count", 0)), "status": post.get("status"),
                "auto_removed": False}

    reports.append({"post_id": post_id, "reporter_handle": reporter, "reason": reason, "created_at": to_iso(now)})
    distinct = len({str(r.get("reporter_handle", "")).lower() for r in reports if r.get("post_id") == post_id})
    post["report_count"] = distinct
    auto_removed = False
    if distinct >= REPORT_REMOVE_THRESHOLD and post.get("status") in ("open", "full"):
        post["status"] = "removed"
        auto_removed = True
        if events is not None:
            events.append({"type": "auto_removed", "handle": str(post.get("contact_handle", "")).lower(),
                           "post_id": post_id, "at": to_iso(now)})
    return {"ok": True, "code": "reported", "duplicate": False, "report_count": distinct,
            "status": post.get("status"), "auto_removed": auto_removed}


def block_user(blocks, blocker_handle: str, blocked_handle: str, now) -> dict:
    """차단 추가(단방향 저장). 자기 차단·중복 차단 거부."""
    blocker = validate_handle(blocker_handle)
    blocked = validate_handle(blocked_handle)
    if blocker is None or blocked is None:
        return {"ok": False, "code": "invalid_handle"}
    if blocker == blocked:
        return {"ok": False, "code": "self_block"}
    for b in blocks:
        if (str(b.get("blocker_handle", "")).lower() == blocker
                and str(b.get("blocked_handle", "")).lower() == blocked):
            return {"ok": True, "code": "duplicate_block", "duplicate": True}
    blocks.append({"blocker_handle": blocker, "blocked_handle": blocked, "created_at": to_iso(_as_dt(now))})
    return {"ok": True, "code": "blocked", "duplicate": False}


def join_slot(posts, post_id: str, expected_filled: int, viewer_handle: str, now, blocks=()) -> dict:
    """한 자리 참여 — slots_filled == expected_filled 일 때만 1 증가(compare-and-set).

    같은 기대값으로 동시에 두 요청이 와도 하나만 성공한다(나머지 conflict = 409).
    반환 {ok, code, post} — code: joined | conflict | full | expired | closed | blocked | self | not_found | invalid_*
    """
    now = _as_dt(now)
    viewer = validate_handle(viewer_handle)
    if viewer is None:
        return {"ok": False, "code": "invalid_handle", "post": None}
    post = next((p for p in posts if p.get("id") == post_id), None)
    if post is None:
        return {"ok": False, "code": "not_found", "post": None}

    status = effective_status(post, now)
    if status == "expired":
        return {"ok": False, "code": "expired", "post": post}
    if status in ("closed", "removed"):
        return {"ok": False, "code": "closed", "post": post}
    if str(post.get("contact_handle", "")).lower() == viewer:
        return {"ok": False, "code": "self", "post": post}
    if str(post.get("contact_handle", "")).lower() in _blocked_for(blocks, viewer):
        return {"ok": False, "code": "blocked", "post": post}
    if int(post.get("report_count", 0)) >= REPORT_REMOVE_THRESHOLD:
        return {"ok": False, "code": "closed", "post": post}
    if status == "full" or int(post["slots_filled"]) >= int(post["slots_total"]):
        return {"ok": False, "code": "full", "post": post}
    if _as_int(expected_filled) != int(post["slots_filled"]):
        return {"ok": False, "code": "conflict", "post": post}

    post["slots_filled"] = int(post["slots_filled"]) + 1
    post["status"] = "full" if post["slots_filled"] >= int(post["slots_total"]) else "open"
    return {"ok": True, "code": "joined", "post": post}


def cleanup_expired(posts, now, retention_days: float = RETENTION_DAYS_DEFAULT) -> tuple[list[dict], dict]:
    """만료 자동 청소 — ① open/full + expires_at <= now → expired, ② 보관 기간 지난 expired/closed/removed 삭제."""
    now = _as_dt(now)
    cutoff = now - timedelta(days=retention_days)
    remaining: list[dict] = []
    expired_now: list[str] = []
    purged: list[str] = []
    for post in posts:
        status = effective_status(post, now)
        expires_at = parse_dt(post["expires_at"])
        if status in ("closed", "expired", "removed") and expires_at <= cutoff:
            purged.append(post["id"])
            continue
        if status == "expired" and post.get("status") != "expired":
            post["status"] = "expired"
            expired_now.append(post["id"])
        elif post.get("status") != status and status in ("open", "full"):
            post["status"] = status
        remaining.append(post)
    return remaining, {"expired_now": expired_now, "purged": purged, "kept": len(remaining)}


def _recent_events(events, handle: str, event_type: str, now: datetime) -> list[dict]:
    handle = handle.strip().lower()
    lower = now - timedelta(hours=COOLDOWN_WINDOW_HOURS)
    out = []
    for ev in events or ():
        if ev.get("type") != event_type:
            continue
        if str(ev.get("handle", "")).strip().lower() != handle:
            continue
        at = parse_dt(ev["at"])
        if lower <= at <= now:
            out.append(ev)
    return out


def author_cooldown(events, handle: str, now) -> dict:
    """악성 유저 쿨다운(작성): 24h 내 자동 숨김(removed) 글 AUTHOR_REMOVED_LIMIT(2)건 이상 → 24h 작성 제한."""
    now = _as_dt(now)
    hits = _recent_events(events, handle, "auto_removed", now)
    if len(hits) >= AUTHOR_REMOVED_LIMIT:
        until = max(parse_dt(h["at"]) for h in hits) + timedelta(hours=COOLDOWN_HOURS)
        if until > now:
            return {"active": True, "until": to_iso(until), "count": len(hits)}
    return {"active": False, "until": None, "count": len(hits)}


def reporter_cooldown(events, handle: str, now) -> dict:
    """악성 신고 쿨다운: 24h 내 거부된 신고(자기 신고·없는 글 등) REPORTER_REJECTED_LIMIT(3)건 이상 → 24h 신고 제한."""
    now = _as_dt(now)
    hits = _recent_events(events, handle, "rejected_report", now)
    if len(hits) >= REPORTER_REJECTED_LIMIT:
        until = max(parse_dt(h["at"]) for h in hits) + timedelta(hours=COOLDOWN_HOURS)
        if until > now:
            return {"active": True, "until": to_iso(until), "count": len(hits)}
    return {"active": False, "until": None, "count": len(hits)}


def can_post(events, handle: str, now) -> dict:
    cd = author_cooldown(events, handle, now)
    if cd["active"]:
        return {"allowed": False, "code": "cooldown", "until": cd["until"]}
    return {"allowed": True, "code": "ok", "until": None}


# ---------------------------------------------------------------------------
# 정적 SQL 감사 — 마이그레이션 텍스트만 읽는다(DB 연결 없음)
# ---------------------------------------------------------------------------
def _strip_sql_comments(sql: str) -> str:
    out: list[str] = []
    in_quote = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
            i += 1
            continue
        if not in_quote and ch == "-" and i + 1 < n and sql[i + 1] == "-":
            while i < n and sql[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _norm(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip().lower()


def _balanced_block(text: str, open_idx: int) -> tuple[str, int]:
    depth = 0
    in_quote = False
    i = open_idx
    while i < len(text):
        ch = text[i]
        if ch == "'":
            if in_quote and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1:i], i
        i += 1
    raise ValueError("unbalanced parentheses")


def _split_top_level(body: str) -> list[str]:
    items: list[str] = []
    depth = 0
    in_quote = False
    start = 0
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "'":
            if in_quote and i + 1 < len(body) and body[i + 1] == "'":
                i += 2
                continue
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                items.append(body[start:i].strip())
                start = i + 1
        i += 1
    tail = body[start:].strip()
    if tail:
        items.append(tail)
    return items


def parse_tables(sql: str) -> dict:
    """create table if not exists public.<name> (...) → {table: {"columns": [...], "constraints": {name: text}}}"""
    clean = _strip_sql_comments(sql)
    tables: dict[str, dict] = {}
    pattern = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?public\.([a-z_][a-z0-9_]*)\s*\(", re.IGNORECASE)
    for m in pattern.finditer(clean):
        name = m.group(1).lower()
        open_idx = clean.find("(", m.start())
        body, _ = _balanced_block(clean, open_idx)
        columns: list[str] = []
        constraints: dict[str, str] = {}
        for item in _split_top_level(body):
            low = item.lower()
            if low.startswith("constraint "):
                cname = low.split()[1].strip('"')
                constraints[cname] = _norm(item)
            elif low.startswith(("primary ", "unique ", "check ", "foreign ", "exclude ")):
                constraints[low.split()[0]] = _norm(item)
            else:
                col = re.split(r"\s+", item.strip(), maxsplit=1)[0].strip('"').lower()
                columns.append(col)
        tables[name] = {"columns": columns, "constraints": constraints}
    return tables


def _functions(sql: str) -> dict:
    clean = _strip_sql_comments(sql)
    out: dict[str, str] = {}
    pattern = re.compile(r"create\s+or\s+replace\s+function\s+public\.([a-z_][a-z0-9_]*)\s*\(", re.IGNORECASE)
    for m in pattern.finditer(clean):
        name = m.group(1).lower()
        open_idx = clean.find("(", m.start())
        _, close_idx = _balanced_block(clean, open_idx)
        signature = clean[m.start():close_idx + 1]
        # 다음 $$ ... $$ 본문까지
        rest = clean[close_idx + 1:]
        dollar = rest.find("$$")
        if dollar == -1:
            out[name] = signature + rest
            continue
        end = rest.find("$$", dollar + 2)
        out[name] = signature + (rest[:end + 2] if end != -1 else rest)
    return out


def audit_sql(path: Path | str = MIGRATION_PATH) -> dict:
    """마이그레이션 SQL 정적 감사. findings(level high/warning) 목록 반환."""
    path = Path(path)
    sql = path.read_text(encoding="utf-8")
    clean = _strip_sql_comments(sql)
    low = _norm(clean)
    findings: list[dict] = []

    def high(code: str, detail: str) -> None:
        findings.append({"level": "high", "code": code, "detail": detail})

    def warn(code: str, detail: str) -> None:
        findings.append({"level": "warning", "code": code, "detail": detail})

    tables = parse_tables(sql)
    funcs = _functions(sql)

    # 1) 테이블 · 컬럼 화이트리스트
    for table, expected in TABLE_COLUMNS.items():
        if table not in tables:
            high("missing_table", f"public.{table} 없음")
            continue
        cols = tuple(tables[table]["columns"])
        if cols != expected:
            high("column_whitelist_mismatch", f"public.{table}: {cols} != {expected}")
        for col in cols:
            if col in FORBIDDEN_COLUMN_NAMES or col.endswith(FORBIDDEN_COLUMN_SUFFIXES):
                high("forbidden_pii_column", f"public.{table}.{col}")

    # 2) 기본 거부 RLS · 권한
    for table in TABLE_COLUMNS:
        if f"alter table public.{table} enable row level security" not in low:
            high("rls_not_enabled", table)
        if f"revoke all on table public.{table} from anon, authenticated" not in low:
            high("table_revoke_missing", table)
        if not re.search(
            rf"create policy [a-z0-9_]+ on public\.{table} as restrictive for all to anon, authenticated "
            rf"using \(false\) with check \(false\)",
            low,
        ):
            high("deny_policy_missing", table)
        grant_m = re.search(rf"grant ([a-z, ]+) on table public\.{table} to ([a-z_, ]+)", low)
        if not grant_m:
            high("service_role_grant_missing", table)
        else:
            roles = [r.strip() for r in grant_m.group(2).split(",")]
            if roles != ["service_role"]:
                high("grant_to_non_service_role", f"{table}: {roles}")
            if "insert" not in grant_m.group(1) or "update" not in grant_m.group(1):
                high("service_role_write_grant_missing", table)

    # 3) 공개 역할 permissive 정책 · 위험 구문
    for stmt in re.findall(r"create policy [^;]+;", low):
        if any(r in stmt for r in ("to anon", "to authenticated", "to public")) and "as restrictive" not in stmt:
            high("permissive_public_policy", f"anon/authenticated/public 대상 permissive 정책: {stmt[:80]}")
    if re.search(r"using \(\s*true\s*\)", low):
        high("using_true_policy", "using(true) 정책 존재")
    if re.search(r"grant [^;]*to (anon|authenticated|public)\b", low):
        high("grant_to_public_role", "anon/authenticated/public 에 grant 존재")
    if "on all tables in schema" in low or "on all sequences in schema" in low:
        high("schema_wide_grant", "스키마 전체 grant 금지")
    if "security definer" in low:
        high("security_definer", "security definer 함수 금지")
    if "bypassrls" in low:
        high("bypassrls", "bypassrls 금지")
    if re.search(r"\b(insert\s+into|update\s+public\.|delete\s+from)\b", low):
        # 함수 본문 밖 DML 금지(보상: create function 본문은 제거하고 검사)
        outside = low
        for body in re.findall(r"as \$\$.*?\$\$", outside, flags=re.S):
            outside = outside.replace(body, "as $$ $$")
        if re.search(r"\b(insert\s+into|update\s+public\.|delete\s+from)\b", outside):
            high("top_level_dml", "스키마 파일 최상위 DML 존재")

    # 4) lfg_posts 제약 — 정원·TTL·상태·목적
    lp = " ".join(tables.get("lfg_posts", {}).get("constraints", {}).values())
    for needle, code in (
        ("slots_total between 2 and 10", "slots_total_bounds_missing"),
        ("slots_filled <= slots_total", "slots_filled_bound_missing"),
        ("status in ('open', 'full', 'closed', 'expired', 'removed')", "status_enum_missing"),
        ("expires_at > created_at", "expires_after_created_missing"),
        ("expires_at <= created_at + interval '24 hours'", "ttl_max_24h_missing"),
        ("contact_handle ~ '^[a-z0-9_]{3,24}$'", "handle_format_check_missing"),
        ("report_count between 0 and 1000", "report_count_bound_missing"),
    ):
        if needle not in lp:
            high(code, needle)
    for tag in PURPOSE_TAGS:
        if f"'{tag}'" not in lp:
            high("purpose_tag_missing", tag)

    # 5) 신고·차단 UNIQUE · 자기 신고
    rep = " ".join(tables.get("lfg_reports", {}).get("constraints", {}).values())
    if "unique (post_id, reporter_handle)" not in rep:
        high("report_unique_missing", "lfg_reports UNIQUE(post_id, reporter_handle)")
    blk = " ".join(tables.get("user_blocks", {}).get("constraints", {}).values())
    if "unique (blocker_handle, blocked_handle)" not in blk:
        high("block_unique_missing", "user_blocks UNIQUE(blocker_handle, blocked_handle)")
    if "blocker_handle <> blocked_handle" not in blk:
        high("self_block_check_missing", "")

    # 6) 함수 계약
    for fn in REQUIRED_FUNCTIONS:
        if fn not in funcs:
            high("missing_function", fn)
    apply_body = _norm(funcs.get("lfg_reports_apply", ""))
    if "v_count >= 3" not in apply_body or "'removed'" not in apply_body:
        high("auto_remove_trigger_missing", "lfg_reports_apply: v_count >= 3 → removed")
    guard_body = _norm(funcs.get("lfg_reports_guard", ""))
    if "self-report blocked" not in guard_body:
        high("self_report_guard_missing", "lfg_reports_guard")
    cleanup_body = _norm(funcs.get("cleanup_lfg_posts", ""))
    for needle, code in (
        ("set status = 'expired'", "cleanup_mark_missing"),
        ("p.expires_at <= p_now", "cleanup_expired_condition_missing"),
        ("delete from public.lfg_posts", "cleanup_purge_missing"),
        ("p_now - p_retention", "cleanup_retention_missing"),
    ):
        if needle not in cleanup_body:
            high(code, needle)
    visible_body = _norm(funcs.get("lfg_list_visible", ""))
    for needle, code in (
        ("p.expires_at > p_now", "visible_expiry_filter_missing"),
        ("p.report_count < 3", "visible_report_filter_missing"),
        ("p.status in ('open', 'full')", "visible_status_filter_missing"),
        ("b.blocker_handle = coalesce(p_viewer_handle, '') and b.blocked_handle = p.contact_handle",
         "visible_block_forward_missing"),
        ("b.blocker_handle = p.contact_handle and b.blocked_handle = coalesce(p_viewer_handle, '')",
         "visible_block_reverse_missing"),
    ):
        if needle not in visible_body:
            high(code, needle)
    join_body = _norm(funcs.get("lfg_join_slot", ""))
    for needle, code in (
        ("p.slots_filled = p_expected_filled", "join_compare_and_set_missing"),
        ("slots_filled = p.slots_filled + 1", "join_increment_missing"),
        ("p.slots_filled < p.slots_total", "join_capacity_guard_missing"),
        ("then 'full'", "join_full_transition_missing"),
    ):
        if needle not in join_body:
            high(code, needle)
    pii_body = _norm(funcs.get("nexa_contains_pii", ""))
    for needle in ("https?://", "discord\\.gg/", "javascript", "<[[:space:]]"):
        if needle not in pii_body:
            high("pii_helper_pattern_missing", needle)

    # 7) 함수 실행 권한 — service_role 전용
    for fn in PUBLIC_RPC_FUNCTIONS:
        if not re.search(rf"revoke all on function public\.{fn}\(", low):
            high("function_revoke_missing", fn)
        if not re.search(rf"grant execute on function public\.{fn}\([^)]*\) to service_role", low):
            high("function_grant_missing", fn)

    return {
        "path": str(path),
        "ok": not any(f["level"] == "high" for f in findings),
        "tables": {t: {"columns": info["columns"], "constraints": sorted(info["constraints"])}
                   for t, info in tables.items()},
        "functions": sorted(funcs),
        "findings": findings,
    }


def rls_matrix(sql: str) -> dict:
    """역할(anon·authenticated·service_role) × 작업(select·insert·update·delete) 실효 권한 요약.

    테이블 권한(revoke/grant) 과 RLS 정책(restrictive deny)을 합산해 계산한다.
    """
    clean = _strip_sql_comments(sql)
    low = _norm(clean)
    matrix: dict[str, dict[str, dict[str, bool]]] = {}
    for table in TABLE_COLUMNS:
        matrix[table] = {role: {op: False for op in ("select", "insert", "update", "delete")}
                         for role in ("anon", "authenticated", "service_role")}
        revoked = f"revoke all on table public.{table} from anon, authenticated" in low
        deny_policy = bool(re.search(
            rf"create policy [a-z0-9_]+ on public\.{table} as restrictive for all to anon, authenticated "
            rf"using \(false\) with check \(false\)", low))
        grant_m = re.search(rf"grant ([a-z, ]+) on table public\.{table} to ([a-z_, ]+)", low)
        if grant_m and grant_m.group(2).strip() == "service_role":
            ops = [o.strip() for o in grant_m.group(1).split(",")]
            for op in ops:
                if op in matrix[table]["service_role"]:
                    matrix[table]["service_role"][op] = True
        # anon / authenticated: 테이블 권한 회수 또는 deny 정책이면 전부 불가
        if revoked or deny_policy:
            for role in ("anon", "authenticated"):
                for op in ("select", "insert", "update", "delete"):
                    matrix[table][role][op] = False
    return matrix


# ---------------------------------------------------------------------------
# self-test · CLI
# ---------------------------------------------------------------------------
def run_self_test(now_iso: str = "2026-12-26T12:00:00+09:00") -> dict:
    now = parse_dt(now_iso)
    posts: list[dict] = []
    reports: list[dict] = []
    blocks: list[dict] = []
    events: list[dict] = []

    base = {"game_slug": "lol", "server_region": "kr", "purpose_tag": "rank-duo",
            "mic_required": True, "slots_total": 2, "slots_filled": 1, "ttl_minutes": 120}
    created = []
    for i in range(3):
        res = validate_post({**base, "contact_handle": f"host_{i}"}, now, author_handle=f"host_{i}")
        assert res["ok"], res
        posts.append(res["post"])
        created.append(res["post"]["id"])

    # PII / XSS 차단
    assert not validate_post({**base, "contact_handle": "01012345678"}, now)["ok"]
    assert validate_profile({"handle": "abuser", "display_name": "010-1234-5678"})["ok"] is False
    assert validate_profile({"handle": "abuser", "display_name": "<script>alert(1)</script>"})["ok"] is False

    # 만료 제외
    expired_post = validate_post({**base, "contact_handle": "late_host", "ttl_minutes": 30}, now)["post"]
    posts.append(expired_post)
    later = now + timedelta(minutes=30)
    assert expired_post["id"] not in [p["id"] for p in visible_posts(posts, "viewer_1", later)]

    # 신고 3명 → removed
    for reporter in ("viewer_1", "viewer_2", "viewer_3"):
        result = report_post(posts, reports, created[0], reporter, "spam", now, events)
    assert result["auto_removed"] and result["status"] == "removed" and result["report_count"] == 3

    # 중복 신고·자기 신고
    first = report_post(posts, reports, created[1], "viewer_1", "spam", now)
    dup = report_post(posts, reports, created[1], "viewer_1", "spam", now)
    assert first["ok"] and not first["duplicate"] and dup["duplicate"] and dup["report_count"] == 1
    self_rep = report_post(posts, reports, created[1], "host_1", "spam", now)
    assert self_rep["code"] == "self_report"

    # 차단 양방향 — viewer_1 이 host_1 을 차단하면 viewer_1 에게도, host_1 에게도 서로의 글이 안 보인다
    viewer_post = validate_post({**base, "contact_handle": "viewer_1"}, now)["post"]
    posts.append(viewer_post)
    block_user(blocks, "viewer_1", "host_1", now)
    assert created[1] not in [p["id"] for p in visible_posts(posts, "viewer_1", now, blocks=blocks)]
    assert viewer_post["id"] not in [p["id"] for p in visible_posts(posts, "host_1", now, blocks=blocks)]
    assert viewer_post["id"] in [p["id"] for p in visible_posts(posts, "viewer_1", now, blocks=blocks)]
    assert created[2] in [p["id"] for p in visible_posts(posts, "viewer_2", now, blocks=blocks)]

    # 동시 정원 초과 방지 — 마지막 한 자리에 같은 기대값으로 두 요청 → 하나만 성공
    last = join_slot(posts, created[2], 1, "viewer_1", now)
    second = join_slot(posts, created[2], 1, "viewer_2", now)
    assert last["ok"] and last["post"]["status"] == "full" and last["post"]["slots_filled"] == 2
    assert not second["ok"] and second["code"] == "full"

    # 만료 청소 · 보관 기간(8일 뒤 → 만료 글은 보관 7일 경과로 삭제)
    remaining, stats = cleanup_expired(posts, now + timedelta(days=8))
    assert expired_post["id"] in stats["purged"]
    assert not any(p["id"] == expired_post["id"] for p in remaining)

    # 쿨다운 — 자동 숨김 2건/24h → 24h 작성 제한
    for i in range(2):
        post = validate_post({**base, "contact_handle": "bad_actor", "ttl_minutes": 60}, now)["post"]
        posts.append(post)
        for reporter in (f"r_{i}_1", f"r_{i}_2", f"r_{i}_3"):
            report_post(posts, reports, post["id"], reporter, "abuse", now, events)
    assert can_post(events, "bad_actor", now)["allowed"] is False
    assert can_post(events, "bad_actor", now + timedelta(hours=25))["allowed"] is True

    return {
        "ok": True,
        "now": to_iso(now),
        "checks": [
            "expired_excluded", "report_3_auto_removed", "duplicate_report_ignored", "self_report_rejected",
            "pii_blocked", "xss_blocked", "block_bidirectional", "join_compare_and_set",
            "cleanup_expire_and_purge", "author_cooldown",
        ],
        "purged": stats["purged"],
    }


def _cmd_state(args) -> int:
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))
    posts = state.get("posts", [])
    blocks = state.get("blocks", [])
    now = parse_dt(args.now) if args.now else parse_dt(
        datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds"))
    remaining, stats = cleanup_expired(posts, now, args.retention_days)
    visible = visible_posts(remaining, args.viewer, now, game_slug=args.game, blocks=blocks)
    out = {"ok": True, "now": to_iso(now), "cleanup": stats,
           "visible_ids": [p["id"] for p in visible], "remaining": len(remaining)}
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="144-A LFG 안전장치·만료 청소·SQL 감사")
    parser.add_argument("--self-test", action="store_true", help="합성 시나리오로 순수 로직 검증")
    parser.add_argument("--state", help="상태 JSON 파일(posts/reports/blocks) — 만료 청소·노출 목록 계산")
    parser.add_argument("--now", help="기준 시각 ISO 8601(오프셋 포함)")
    parser.add_argument("--retention-days", type=float, default=RETENTION_DAYS_DEFAULT)
    parser.add_argument("--viewer", default="", help="조회자 익명 핸들(차단 양방향 필터)")
    parser.add_argument("--game", default=None, help="게임 slug 필터")
    parser.add_argument("--audit-sql", nargs="?", const=str(MIGRATION_PATH), default=None,
                        help="마이그레이션 SQL 정적 감사")
    parser.add_argument("--json", action="store_true", help="JSON 출력")
    args = parser.parse_args(argv)

    if args.audit_sql:
        result = audit_sql(args.audit_sql)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"[lfg-audit] ok={result['ok']} findings={len(result['findings'])} tables={sorted(result['tables'])}")
            for f in result["findings"]:
                print(f"  - {f['level']}: {f['code']} — {f['detail']}")
        return 0 if result["ok"] else 1

    if args.state:
        return _cmd_state(args)

    # 기본: self-test
    result = run_self_test(args.now) if args.now else run_self_test()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[lfg-safety] self-test ok={result['ok']} checks={len(result['checks'])}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
