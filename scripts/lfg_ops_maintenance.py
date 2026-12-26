#!/usr/bin/env python3
"""152-A LFG 운영 유지보수 — 3신고 자동 숨김 · 24h 쿨다운 · 매너 점수 · 마이그레이션 정적 감사.

    python3 scripts/lfg_ops_maintenance.py --self-test
    python3 scripts/lfg_ops_maintenance.py --self-test --json
    python3 scripts/lfg_ops_maintenance.py --state state.json --now 2026-12-26T12:00:00+09:00 --json
    python3 scripts/lfg_ops_maintenance.py --audit-sql nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql --json

무엇을 하나
  · **3신고 자동 숨김** — 서로 다른 신고자 3명 이상이면 lfg_posts.status='removed'(144-A 003 의
    lfg_report_post·lfg_reports_apply 와 같은 규칙). 자기 신고·중복 신고는 1회로 계산한다.
  · **24h 쿨다운** — 24시간 안에 자동 숨김(removed)된 글이 2건 이상인 작성자 → 작성 쿨다운(24h),
    24시간 안에 거부된 신고가 3건 이상인 신고자 → 신고 쿨다운(24h).
    (144-A 의 nextjs-app/src/app/api/lfg/route.ts · scripts/lfg_safety_and_cleanup.py 와 같은 한도)
  · **매너 점수** — 파티 완료(full/closed) 후 상호 엄지척(lfg_manner_votes) 집계.
    004 SQL 의 뷰 public.lfg_manner_scores 와 같은 식: manner_score = least(100, 받은×5 + 상호쌍×5).
  · **만료 청소** — open/full + expires_at <= now → expired, 보관 기간(기본 7일) 지난 글 삭제
    (004 SQL 의 pg_cron 작업 nexa_lfg_expire_cleanup 이 부르는 cleanup_lfg_posts 와 같은 규칙).
  · `--audit-sql` — 004 마이그레이션(nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql)을
    **정적으로만** 읽어 매너 투표 제약·기본 거부 RLS·Realtime publication/broadcast/policy·
    pg_cron 멱등 등록·security definer 금지를 감사한다(실제 DB 연결 없음).

종료 코드: 0 정상, 1 감사 high 소견 또는 self-test 실패.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATION_004 = ROOT / "nextjs-app" / "supabase" / "migrations" / "004_lfg_realtime_and_manner.sql"

# ---------------------------------------------------------------------------
# 상수 — 144-A scripts/lfg_safety_and_cleanup.py · 003_lfg_and_profiles.sql 과 같은 값
# ---------------------------------------------------------------------------
GAME_SLUGS = (
    "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
    "wuwa", "genshin", "starrail", "maplestory", "sts2",
)
REPORT_REMOVE_THRESHOLD = 3       # 서로 다른 신고자 3명 이상 → 자동 removed
AUTHOR_REMOVED_LIMIT = 2          # 24h 내 자동 숨김 글 2건 → 작성 쿨다운
REPORTER_REJECTED_LIMIT = 3       # 24h 내 거부된 신고 3건 → 신고 쿨다운
COOLDOWN_HOURS = 24
COOLDOWN_WINDOW_HOURS = 24
RETENTION_DAYS_DEFAULT = 7

POST_STATUSES = ("open", "full", "closed", "expired", "removed")
VOTE_ELIGIBLE_STATUSES = ("full", "closed")   # 파티 완료(정원 충족 또는 작성자 마감)
VOTE_CLOSED_STATUSES = ("expired", "removed")
MANNER_SCORE_STEP = 5             # 받은 엄지척 1개 = 5점 · 상호 쌍 1개 = 5점
MANNER_SCORE_MAX = 100

HANDLE_RE = re.compile(r"^[a-z0-9_]{3,24}$")
# 004 SQL 의 nexa_contains_pii 범주 중 핸들 검증에 필요한 최소 대응(핸들 정규식이 이미 막지만 이중 방어)
PII_SNIPPETS = (
    re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+"),
    re.compile(r"(https?://|www\.|discord\.gg/|discord\.com/invite|open\.kakao\.com|t\.me/)", re.I),
)


# ---------------------------------------------------------------------------
# 시각 · 핸들 유틸
# ---------------------------------------------------------------------------
def parse_dt(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if value is None:
        raise ValueError("timestamp required")
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def to_iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def normalize_handle(value) -> str | None:
    if not isinstance(value, str):
        return None
    handle = value.strip().lower()
    if not HANDLE_RE.match(handle):
        return None
    if any(p.search(handle) for p in PII_SNIPPETS):
        return None
    return handle


# ---------------------------------------------------------------------------
# 1) 3신고 자동 숨김
# ---------------------------------------------------------------------------
def enforce_three_report_hide(posts, reports, now: datetime) -> tuple[list[dict], list[dict]]:
    """서로 다른 신고자 3명 이상이면 open/full 글을 removed 로 바꾼다.

    - 자기 신고(신고자 == 작성자)는 계산하지 않는다.
    - 같은 신고자의 중복 신고는 1회로 센다(144-A 003 의 UNIQUE(post_id, reporter_handle) 와 같음).
    - 반환: (갱신된 글 목록 사본, action 목록)
    """
    posts = [dict(p) for p in posts]
    reporters_by_post: dict[str, set[str]] = {}
    for rep in reports or []:
        post_id = rep.get("post_id")
        reporter = normalize_handle(rep.get("reporter_handle"))
        if not post_id or not reporter:
            continue
        if rep.get("created_at") is not None and parse_dt(rep["created_at"]) > now:
            continue  # 미래 시각 신고는 무시
        reporters_by_post.setdefault(post_id, set()).add(reporter)

    actions: list[dict] = []
    for post in posts:
        post_id = post.get("id")
        author = normalize_handle(post.get("contact_handle"))
        reporters = set(reporters_by_post.get(post_id, set()))
        if author:
            reporters.discard(author)  # 자기 신고 제외
        count = len(reporters)
        if count == 0 and post.get("report_count") in (None, 0):
            post["report_count"] = 0
            continue
        before_status = post.get("status", "open")
        if before_status in ("open", "full"):
            post["report_count"] = count
            if count >= REPORT_REMOVE_THRESHOLD:
                post["status"] = "removed"
                actions.append({
                    "type": "auto_hide",
                    "post_id": post_id,
                    "action": "auto_removed",
                    "reporters": count,
                    "threshold": REPORT_REMOVE_THRESHOLD,
                    "status_before": before_status,
                    "status_after": "removed",
                    "contact_handle": author,
                })
        elif before_status == "removed":
            post["report_count"] = max(int(post.get("report_count") or 0), count)
    return posts, actions


# ---------------------------------------------------------------------------
# 2) 24h 쿨다운
# ---------------------------------------------------------------------------
def compute_cooldowns(posts, events, now: datetime) -> list[dict]:
    """24h 창 쿨다운 — 작성 쿨다운(자동 숨김 2건) · 신고 쿨다운(거부된 신고 3건)."""
    window = timedelta(hours=COOLDOWN_WINDOW_HOURS)
    since = now - window
    out: list[dict] = []

    # 작성 쿨다운: 24h 안에 removed 된 글 수 (144-A route.ts 와 같이 created_at 기준)
    removed_by_author: dict[str, list[datetime]] = {}
    for post in posts or []:
        if post.get("status") != "removed":
            continue
        handle = normalize_handle(post.get("contact_handle"))
        if not handle:
            continue
        try:
            created = parse_dt(post.get("removed_at") or post.get("created_at"))
        except ValueError:
            continue
        if since <= created <= now:
            removed_by_author.setdefault(handle, []).append(created)
    for handle, times in sorted(removed_by_author.items()):
        if len(times) >= AUTHOR_REMOVED_LIMIT:
            until = max(times) + window
            out.append({
                "kind": "post_cooldown",
                "handle": handle,
                "count": len(times),
                "limit": AUTHOR_REMOVED_LIMIT,
                "window_hours": COOLDOWN_WINDOW_HOURS,
                "active": now < until,
                "until": to_iso(until),
            })

    # 신고 쿨다운: 24h 안에 거부된 신고 수 (events: {"type": "report_rejected", "handle", "created_at"})
    rejected_by_reporter: dict[str, list[datetime]] = {}
    for ev in events or []:
        if ev.get("type") != "report_rejected":
            continue
        handle = normalize_handle(ev.get("handle") or ev.get("reporter_handle"))
        if not handle:
            continue
        try:
            at = parse_dt(ev.get("created_at"))
        except ValueError:
            continue
        if since <= at <= now:
            rejected_by_reporter.setdefault(handle, []).append(at)
    for handle, times in sorted(rejected_by_reporter.items()):
        if len(times) >= REPORTER_REJECTED_LIMIT:
            until = max(times) + window
            out.append({
                "kind": "report_cooldown",
                "handle": handle,
                "count": len(times),
                "limit": REPORTER_REJECTED_LIMIT,
                "window_hours": COOLDOWN_WINDOW_HOURS,
                "active": now < until,
                "until": to_iso(until),
            })
    return out


# ---------------------------------------------------------------------------
# 3) 매너 점수 — 004 SQL 의 public.lfg_manner_scores 뷰와 같은 식
# ---------------------------------------------------------------------------
def compute_manner_scores(votes) -> dict[str, dict]:
    received: dict[str, int] = {}
    given: dict[str, int] = {}
    mutual: dict[str, int] = {}
    seen: set[tuple] = set()

    valid: list[dict] = []
    for v in votes or []:
        voter = normalize_handle(v.get("voter_handle"))
        target = normalize_handle(v.get("target_handle"))
        if not voter or not target or voter == target:
            continue
        if v.get("vote", 1) != 1:
            continue
        key = (v.get("post_id"), voter, target)
        if key in seen:
            continue  # UNIQUE (post_id, voter_handle, target_handle)
        seen.add(key)
        valid.append({"post_id": v.get("post_id"), "voter": voter, "target": target})
        received[target] = received.get(target, 0) + 1
        given[voter] = given.get(voter, 0) + 1

    pairs = {(x["post_id"], x["voter"], x["target"]) for x in valid}
    for x in valid:
        if (x["post_id"], x["target"], x["voter"]) in pairs:
            mutual[x["target"]] = mutual.get(x["target"], 0) + 1

    handles = sorted(set(received) | set(given))
    out: dict[str, dict] = {}
    for handle in handles:
        r = received.get(handle, 0)
        m = mutual.get(handle, 0)
        out[handle] = {
            "handle": handle,
            "thumbs_up_received": r,
            "thumbs_up_given": given.get(handle, 0),
            "mutual_pairs": m,
            "manner_score": min(MANNER_SCORE_MAX, r * MANNER_SCORE_STEP + m * MANNER_SCORE_STEP),
        }
    return out


def validate_manner_vote(post: dict | None, voter, target, existing_votes) -> dict:
    """004 SQL 의 lfg_manner_vote() RPC 와 같은 판정(순수 로직)."""
    v = normalize_handle(voter)
    t = normalize_handle(target)
    if not v or not t:
        return {"ok": False, "code": "invalid_handle"}
    if v == t:
        return {"ok": False, "code": "self_vote"}
    if not post:
        return {"ok": False, "code": "not_found"}
    status = post.get("status", "open")
    if status in VOTE_CLOSED_STATUSES:
        return {"ok": False, "code": "vote_closed", "status": status}
    if status not in VOTE_ELIGIBLE_STATUSES:
        return {"ok": False, "code": "party_not_completed", "status": status}
    author = normalize_handle(post.get("contact_handle"))
    if author and v != author and t != author:
        return {"ok": False, "code": "not_party_member"}
    for x in existing_votes or []:
        if (
            x.get("post_id") == post.get("id")
            and normalize_handle(x.get("voter_handle")) == v
            and normalize_handle(x.get("target_handle")) == t
        ):
            return {"ok": True, "duplicate": True, "code": "duplicate_vote"}
    return {"ok": True, "duplicate": False, "code": "voted"}


# ---------------------------------------------------------------------------
# 4) 만료 청소 — 003 cleanup_lfg_posts(interval, timestamptz) 와 같은 규칙
# ---------------------------------------------------------------------------
def cleanup_expired(posts, now: datetime, retention_days: float = RETENTION_DAYS_DEFAULT):
    retention = timedelta(days=retention_days)
    kept: list[dict] = []
    expired_ids: list[str] = []
    purged_ids: list[str] = []
    for post in posts or []:
        p = dict(post)
        expires = parse_dt(p.get("expires_at"))
        if p.get("status") in ("open", "full") and expires <= now:
            p["status"] = "expired"
            expired_ids.append(p.get("id"))
        if p.get("status") in ("expired", "closed", "removed") and expires <= now - retention:
            purged_ids.append(p.get("id"))
            continue
        kept.append(p)
    return kept, {"expired_count": len(expired_ids), "purged_count": len(purged_ids),
                  "expired_ids": expired_ids, "purged_ids": purged_ids}


# ---------------------------------------------------------------------------
# 5) 004 SQL 정적 감사
# ---------------------------------------------------------------------------
def _strip_sql_comments(sql: str) -> str:
    return "\n".join(re.sub(r"--.*$", "", line) for line in sql.splitlines())


def _function_body(sql: str, name: str) -> str:
    """create or replace function public.<name>( ... ) ... $$<body>$$; 본문 추출."""
    m = re.search(
        rf"create\s+or\s+replace\s+function\s+public\.{re.escape(name)}\s*\(.*?\)(.*?)\$\$(.*?)\$\$",
        sql, re.S | re.I,
    )
    return m.group(2) if m else ""


def audit_sql(path: Path | str = MIGRATION_004) -> dict:
    path = Path(path)
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "", severity: str = "high"):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "severity": severity})

    if not path.exists():
        return {"ok": False, "path": str(path),
                "checks": [{"name": "file_exists", "ok": False, "detail": "missing", "severity": "high"}],
                "findings": [{"severity": "high", "code": "file_missing", "message": f"{path} 없음"}]}

    raw = path.read_text(encoding="utf-8")
    sql = _strip_sql_comments(raw)
    low = sql.lower()

    # ① 매너 투표 테이블·제약
    check("table lfg_manner_votes (if not exists)", bool(re.search(
        r"create\s+table\s+if\s+not\s+exists\s+public\.lfg_manner_votes\b", low)))
    check("FK post_id → public.lfg_posts (on delete cascade)", bool(re.search(
        r"post_id\s+uuid\s+not\s+null\s+references\s+public\.lfg_posts\s*\(\s*id\s*\)\s+on\s+delete\s+cascade", low)))
    check("UNIQUE (post_id, voter_handle, target_handle)", bool(re.search(
        r"unique\s*\(\s*post_id\s*,\s*voter_handle\s*,\s*target_handle\s*\)", low)))
    check("CHECK voter_handle <> target_handle (자기 투표 차단)", bool(re.search(
        r"check\s*\(\s*voter_handle\s*<>\s*target_handle\s*\)", low)))
    check("CHECK vote = 1 (엄지척 고정)", bool(re.search(r"check\s*\(\s*vote\s*=\s*1\s*\)", low)))
    check("CHECK 익명 핸들 형식(^[a-z0-9_]{3,24}$)", "^[a-z0-9_]{3,24}$" in sql and "voter_handle ~" in low)

    # ② 가드 트리거·RPC
    guard_body = _function_body(sql, "lfg_manner_votes_guard").lower()
    check("guard 트리거 함수 lfg_manner_votes_guard", bool(guard_body))
    check("guard: nexa_contains_pii 재사용", "public.nexa_contains_pii(" in guard_body)
    check("guard: 자기 투표 거부", "self vote blocked" in guard_body and "new.voter_handle = new.target_handle" in guard_body)
    check("guard: 파티 완료(full/closed) 후에만", "not in ('full', 'closed')" in guard_body)
    check("guard: expired/removed 거부", "in ('expired', 'removed')" in guard_body)
    check("guard: 작성자 한쪽 포함 강제", "v_author" in guard_body and "new.voter_handle <> v_author" in guard_body)
    check("트리거 lfg_manner_votes_guard_trg (before insert or update)", bool(re.search(
        r"create\s+trigger\s+lfg_manner_votes_guard_trg\s+before\s+insert\s+or\s+update\s+on\s+public\.lfg_manner_votes", low)))

    vote_body = _function_body(sql, "lfg_manner_vote").lower()
    check("RPC lfg_manner_vote(...) returns jsonb", bool(re.search(
        r"create\s+or\s+replace\s+function\s+public\.lfg_manner_vote\s*\(.*?\)\s*returns\s+jsonb", sql, re.S | re.I)))
    for code in ("self_vote", "duplicate_vote", "not_found", "vote_closed", "party_not_completed", "not_party_member"):
        check(f"RPC 반환 코드 {code}", f"'{code}'" in vote_body)
    check("RPC: UNIQUE 예외(unique_violation)를 멱등 처리", "exception when unique_violation" in vote_body)

    # ③ 집계 뷰
    check("view public.lfg_manner_scores + security_invoker", bool(re.search(
        r"create\s+or\s+replace\s+view\s+public\.lfg_manner_scores\s+with\s*\(\s*security_invoker\s*=\s*true\s*\)\s+as", sql, re.S | re.I)))
    check("view: 상호 쌍 self-join (mutual_pairs)", "mutual_pairs" in low and re.search(
        r"join\s+public\.lfg_manner_votes\s+b\s+on\s+b\.post_id\s*=\s*a\.post_id", low) is not None)
    check("view: manner_score = least(100, 받은×5 + 상호쌍×5)", bool(re.search(
        r"least\s*\(\s*100\s*,\s*coalesce\s*\(\s*r\.thumbs_up_received\s*,\s*0\s*\)\s*\*\s*5\s*\+\s*coalesce\s*\(\s*m\.mutual_pairs\s*,\s*0\s*\)\s*\*\s*5\s*\)", low)))

    # ④ 기본 거부 RLS · 권한
    check("RLS enable on lfg_manner_votes", bool(re.search(
        r"alter\s+table\s+public\.lfg_manner_votes\s+enable\s+row\s+level\s+security", low)))
    check("RESTRICTIVE deny policy(lfg_manner_votes_deny_public · anon, authenticated · using/with check false)",
          bool(re.search(r"create\s+policy\s+lfg_manner_votes_deny_public\s+on\s+public\.lfg_manner_votes\s+as\s+restrictive\s+for\s+all\s+to\s+anon\s*,\s*authenticated\s+using\s*\(\s*false\s*\)\s+with\s+check\s*\(\s*false\s*\)", low)))
    check("revoke all on table lfg_manner_votes from anon, authenticated", bool(re.search(
        r"revoke\s+all\s+on\s+table\s+public\.lfg_manner_votes\s+from\s+anon\s*,\s*authenticated", low)))
    check("revoke all on table lfg_manner_scores from anon, authenticated", bool(re.search(
        r"revoke\s+all\s+on\s+table\s+public\.lfg_manner_scores\s+from\s+anon\s*,\s*authenticated", low)))
    check("revoke all on sequence lfg_manner_votes_id_seq from anon, authenticated", bool(re.search(
        r"revoke\s+all\s+on\s+sequence\s+public\.lfg_manner_votes_id_seq\s+from\s+anon\s*,\s*authenticated", low)))
    check("grant ... on lfg_manner_votes to service_role", bool(re.search(
        r"grant\s+select\s*,\s*insert\s*,\s*update\s*,\s*delete\s+on\s+table\s+public\.lfg_manner_votes\s+to\s+service_role", low)))
    check("grant select on lfg_manner_scores to service_role", bool(re.search(
        r"grant\s+select\s+on\s+table\s+public\.lfg_manner_scores\s+to\s+service_role", low)))
    check("함수 revoke from public, anon, authenticated (3종)",
          len(re.findall(r"revoke\s+all\s+on\s+function\s+public\.\w+\([^)]*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated", low)) >= 3)
    check("grant execute on lfg_manner_vote to service_role", bool(re.search(
        r"grant\s+execute\s+on\s+function\s+public\.lfg_manner_vote\s*\([^)]*\)\s+to\s+service_role", low)))

    # ⑤ Realtime — publication · broadcast · realtime.messages RLS
    check("replica identity full on public.lfg_posts", bool(re.search(
        r"alter\s+table\s+public\.lfg_posts\s+replica\s+identity\s+full", low)))
    check("publication supabase_realtime 멱등 등록(pg_publication·pg_publication_tables 가드 + alter publication add table)",
          "pg_publication " in low and "pg_publication_tables" in low
          and "alter publication supabase_realtime add table public.lfg_posts" in low)
    check("pg_publication 존재 가드(pubname = 'supabase_realtime')", bool(re.search(
        r"from\s+pg_publication\s+where\s+pubname\s*=\s*'supabase_realtime'", low)))
    bcast_body = _function_body(sql, "lfg_posts_broadcast")
    bcast_low = bcast_body.lower()
    check("broadcast 트리거 함수 lfg_posts_broadcast", bool(bcast_low))
    check("broadcast: realtime.send(...) 를 to_regprocedure 가드 뒤에서만 호출", bool(re.search(
        r"if\s+to_regprocedure\s*\(\s*'realtime\.send\(jsonb,text,text,boolean\)'\s*\)\s+is\s+not\s+null\s+then\s+perform\s+realtime\.send\s*\(", bcast_low)))
    check("broadcast: 토픽 'lfg:feed:' || game_slug · private=true", bool(re.search(
        r"'lfg:feed:'\s*\|\|\s*v_game_slug\s*,\s*true\s*\)", bcast_low)))
    check("broadcast: payload 에 contact_handle 없음", "'contact_handle'" not in bcast_low)
    check("broadcast: payload 에 report_count 없음", "'report_count'" not in bcast_low)
    check("broadcast: 이벤트명 lfg_post_<op>", "'lfg_post_' || lower(tg_op)" in bcast_low)
    check("broadcast 트리거 lfg_posts_broadcast_trg (after insert or update or delete)",
          bool(re.search(r"create\s+trigger\s+lfg_posts_broadcast_trg\s+after\s+insert\s+or\s+update\s+or\s+delete\s+on\s+public\.lfg_posts", low)))
    check("realtime.messages RLS enable", bool(re.search(
        r"alter\s+table\s+realtime\.messages\s+enable\s+row\s+level\s+security", low)))
    check("policy nexa_lfg_feed_read on realtime.messages (select · anon, authenticated · broadcast)",
          bool(re.search(r"create\s+policy\s+nexa_lfg_feed_read\s+on\s+realtime\.messages\s+as\s+permissive\s+for\s+select\s+to\s+anon\s*,\s*authenticated\s+using\s*\(", low))
          and "realtime.messages.extension = 'broadcast'" in low)
    topic_re = re.search(r"realtime\.topic\(\)\s*~\s*'\^lfg:feed:\(([^)]+)\)\$'", low)
    check("realtime.messages 토픽 정규식 = 게임 slug 10종", bool(topic_re) and
          tuple(topic_re.group(1).split("|")) == GAME_SLUGS,
          topic_re.group(0) if topic_re else "missing")
    check("realtime.messages 에 anon/authenticated INSERT(발행) 정책 없음",
          not re.search(r"create\s+policy\s+\w+\s+on\s+realtime\.messages[^;]*for\s+insert", low))

    # ⑥ pg_cron
    cron_blocks = re.findall(r"do\s+\$\$(.*?)\$\$", sql, re.S | re.I)
    cron_body = next((b for b in cron_blocks if "cron.schedule" in b.lower()), "")
    cron_low = cron_body.lower()
    check("pg_cron DO 블록 존재(cron.schedule)", bool(cron_low))
    check("pg_cron 가드: pg_extension extname='pg_cron' + to_regclass('cron.job')", bool(re.search(
        r"pg_extension\s+where\s+extname\s*=\s*'pg_cron'", cron_low)) and "to_regclass('cron.job')" in cron_low)
    check("pg_cron 멱등: 기존 jobname 을 jobid 로 unschedule 후 schedule", "cron.unschedule(v_job_id)" in cron_low
          and "where j.jobname = 'nexa_lfg_expire_cleanup'" in cron_low)
    check("pg_cron 스케줄 '*/5 * * * *' · 작업명 nexa_lfg_expire_cleanup", "'*/5 * * * *'" in cron_body
          and "'nexa_lfg_expire_cleanup'" in cron_body)
    check("pg_cron 명령 = public.cleanup_lfg_posts(interval '7 days')",
          "select public.cleanup_lfg_posts(interval ''7 days'')" in cron_body)

    # ⑦ security definer 금지 · 멱등 토큰
    check("security definer 사용 없음", "security definer" not in low)
    check("멱등: if not exists · create or replace · drop ... if exists",
          "if not exists" in low and "create or replace" in low and "drop trigger if exists" in low and "drop policy if exists" in low)

    findings: list[dict] = []
    for i, c in enumerate(checks):
        if not c["ok"]:
            findings.append({
                "severity": c["severity"],
                "code": f"sql_check_failed_{i:02d}",
                "message": f"{c['name']} — {c['detail'] or '미충족'}",
            })
    high = [f for f in findings if f["severity"] == "high"]
    return {
        "ok": len(high) == 0,
        "path": str(path),
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "high_findings": len(high),
        "checks": checks,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# self-test · state maintenance
# ---------------------------------------------------------------------------
def run_self_test(now_iso: str = "2026-12-26T12:00:00+09:00") -> dict:
    now = parse_dt(now_iso)
    results: list[dict] = []

    def ok(name: str, cond: bool, detail: str = ""):
        results.append({"name": name, "ok": bool(cond), "detail": detail})

    # 3신고 자동 숨김 — 같은 신고자 중복·자기 신고 제외
    posts = [
        {"id": "p1", "contact_handle": "host_alpha", "status": "open", "created_at": "2026-12-26T11:30:00+09:00"},
        {"id": "p2", "contact_handle": "host_beta", "status": "full", "created_at": "2026-12-26T11:00:00+09:00"},
        {"id": "p3", "contact_handle": "host_gamma", "status": "open", "created_at": "2026-12-26T10:00:00+09:00"},
    ]
    reports = [
        {"post_id": "p1", "reporter_handle": "user_one", "reason": "spam", "created_at": "2026-12-26T11:40:00+09:00"},
        {"post_id": "p1", "reporter_handle": "user_one", "reason": "abuse", "created_at": "2026-12-26T11:41:00+09:00"},
        {"post_id": "p1", "reporter_handle": "user_two", "reason": "spam", "created_at": "2026-12-26T11:42:00+09:00"},
        {"post_id": "p1", "reporter_handle": "host_alpha", "reason": "other", "created_at": "2026-12-26T11:43:00+09:00"},
        {"post_id": "p1", "reporter_handle": "user_three", "reason": "scam", "created_at": "2026-12-26T11:44:00+09:00"},
        {"post_id": "p2", "reporter_handle": "user_one", "reason": "spam", "created_at": "2026-12-26T11:10:00+09:00"},
        {"post_id": "p2", "reporter_handle": "user_two", "reason": "spam", "created_at": "2026-12-26T11:11:00+09:00"},
    ]
    updated, actions = enforce_three_report_hide(posts, reports, now)
    by_id = {p["id"]: p for p in updated}
    ok("3신고 자동 숨김: 서로 다른 신고자 3명(user_one·user_two·user_three) → removed", by_id["p1"]["status"] == "removed" and by_id["p1"]["report_count"] == 3,
       f"p1={by_id['p1']}")
    ok("중복 신고·자기 신고는 1회/0회로 계산", by_id["p2"]["status"] == "full" and by_id["p2"]["report_count"] == 2,
       f"p2={by_id['p2']}")
    ok("3신고 미만 글은 상태 유지", by_id["p3"]["status"] == "open")
    ok("자동 숨김 action 1건(p1)", len(actions) == 1 and actions[0]["post_id"] == "p1" and actions[0]["action"] == "auto_removed")

    # 24h 쿨다운
    cooldown_posts = [
        {"id": "c1", "contact_handle": "host_alpha", "status": "removed", "created_at": "2026-12-26T03:00:00+09:00"},
        {"id": "c2", "contact_handle": "host_alpha", "status": "removed", "created_at": "2026-12-26T09:00:00+09:00"},
        {"id": "c3", "contact_handle": "host_beta", "status": "removed", "created_at": "2026-12-24T09:00:00+09:00"},
    ]
    events = [
        {"type": "report_rejected", "handle": "spammy_user", "created_at": "2026-12-26T01:00:00+09:00"},
        {"type": "report_rejected", "handle": "spammy_user", "created_at": "2026-12-26T02:00:00+09:00"},
        {"type": "report_rejected", "handle": "spammy_user", "created_at": "2026-12-26T03:00:00+09:00"},
        {"type": "report_rejected", "handle": "once_user", "created_at": "2026-12-26T03:00:00+09:00"},
    ]
    cooldowns = compute_cooldowns(cooldown_posts, events, now)
    kinds = {(c["kind"], c["handle"]): c for c in cooldowns}
    ok("작성 쿨다운: 24h 내 removed 2건 → post_cooldown 24h", ("post_cooldown", "host_alpha") in kinds
       and kinds[("post_cooldown", "host_alpha")]["active"] is True
       and kinds[("post_cooldown", "host_alpha")]["until"] == "2026-12-27T09:00:00+09:00")
    ok("24h 밖 removed 글은 쿨다운 미적용(host_beta)", ("post_cooldown", "host_beta") not in kinds)
    ok("신고 쿨다운: 거부된 신고 3건 → report_cooldown", ("report_cooldown", "spammy_user") in kinds
       and kinds[("report_cooldown", "spammy_user")]["until"] == "2026-12-27T03:00:00+09:00")
    ok("거부 1건은 신고 쿨다운 아님(once_user)", ("report_cooldown", "once_user") not in kinds)

    # 매너 점수 — 004 뷰와 같은 식
    votes = [
        {"post_id": "p1", "voter_handle": "guest_beta", "target_handle": "host_alpha", "vote": 1},
        {"post_id": "p1", "voter_handle": "host_alpha", "target_handle": "guest_beta", "vote": 1},
        {"post_id": "p1", "voter_handle": "guest_beta", "target_handle": "host_alpha", "vote": 1},  # 중복 → 1회
        {"post_id": "p1", "voter_handle": "guest_gamma", "target_handle": "host_alpha", "vote": 1},
        {"post_id": "p1", "voter_handle": "host_alpha", "target_handle": "host_alpha", "vote": 1},  # 자기 투표 무시
    ]
    scores = compute_manner_scores(votes)
    ok("매너 점수: host_alpha received 2 · mutual 1 → 2*5 + 1*5 = 15",
       scores["host_alpha"] == {"handle": "host_alpha", "thumbs_up_received": 2, "thumbs_up_given": 1,
                                "mutual_pairs": 1, "manner_score": 15}, str(scores.get("host_alpha")))
    ok("매너 점수: guest_beta received 1 · mutual 1 → 10", scores["guest_beta"]["manner_score"] == 10)
    ok("매너 점수: guest_gamma received 0 · given 1 → 0", scores["guest_gamma"]["manner_score"] == 0)

    # 투표 자격 판정
    ok("자기 투표 거부", validate_manner_vote({"id": "p1", "status": "closed", "contact_handle": "host_alpha"},
                                              "host_alpha", "host_alpha", [])["code"] == "self_vote")
    ok("모집 중(open) 글 투표 거부", validate_manner_vote({"id": "p1", "status": "open", "contact_handle": "host_alpha"},
                                                       "guest_beta", "host_alpha", [])["code"] == "party_not_completed")
    ok("완료(closed) 글 작성자-참여자 투표 허용", validate_manner_vote({"id": "p1", "status": "closed", "contact_handle": "host_alpha"},
                                                              "guest_beta", "host_alpha", [])["code"] == "voted")
    ok("중복 투표 멱등(duplicate_vote)", validate_manner_vote(
        {"id": "p1", "status": "closed", "contact_handle": "host_alpha"}, "guest_beta", "host_alpha",
        [{"post_id": "p1", "voter_handle": "guest_beta", "target_handle": "host_alpha"}])["code"] == "duplicate_vote")
    ok("작성자 없는 쌍 거부(not_party_member)", validate_manner_vote(
        {"id": "p1", "status": "closed", "contact_handle": "host_alpha"}, "guest_beta", "guest_gamma", [])["code"] == "not_party_member")

    # 만료 청소
    exp_posts = [
        {"id": "e1", "status": "open", "expires_at": "2026-12-26T11:00:00+09:00"},
        {"id": "e2", "status": "expired", "expires_at": "2026-12-18T00:00:00+09:00"},
        {"id": "e3", "status": "open", "expires_at": "2026-12-26T18:00:00+09:00"},
    ]
    kept, summary = cleanup_expired(exp_posts, now)
    ok("만료 청소: open + expires_at<=now → expired, 7일 지난 expired → 삭제",
       summary["expired_count"] == 1 and summary["purged_count"] == 1 and [p["id"] for p in kept] == ["e1", "e3"],
       str(summary))

    passed = sum(1 for r in results if r["ok"])
    return {"ok": passed == len(results), "passed": passed, "failed": len(results) - passed, "total": len(results),
            "checks": results}


def _cmd_state(args) -> int:
    state = json.loads(Path(args.state).read_text(encoding="utf-8"))
    now = parse_dt(args.now or state.get("now"))
    posts = state.get("posts", [])
    reports = state.get("reports", [])
    events = state.get("events", [])
    votes = state.get("manner_votes", [])

    posts, actions = enforce_three_report_hide(posts, reports, now)
    cooldowns = compute_cooldowns(posts, events, now)
    kept, cleanup = cleanup_expired(posts, now, args.retention_days)
    scores = compute_manner_scores(votes)
    result = {
        "ok": True,
        "now": to_iso(now),
        "actions": actions,
        "cooldowns": cooldowns,
        "cleanup": cleanup,
        "posts": kept,
        "manner_scores": scores,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[152-A] now={result['now']} auto_hide={len(actions)} cooldowns={len(cooldowns)} "
              f"expired={cleanup['expired_count']} purged={cleanup['purged_count']} handles={len(scores)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="152-A LFG 운영 유지보수 — 3신고 자동 숨김·24h 쿨다운·매너 점수·SQL 감사")
    parser.add_argument("--self-test", action="store_true", help="합성 시나리오로 순수 로직 검증")
    parser.add_argument("--state", help="상태 JSON 파일(posts/reports/events/manner_votes)")
    parser.add_argument("--now", help="기준 시각 ISO 8601(오프셋 포함)")
    parser.add_argument("--retention-days", type=float, default=RETENTION_DAYS_DEFAULT)
    parser.add_argument("--audit-sql", nargs="?", const=str(MIGRATION_004), default=None,
                        help="004 마이그레이션 정적 감사(경로 생략 시 기본 경로)")
    parser.add_argument("--json", action="store_true", help="JSON 출력")
    args = parser.parse_args(argv)

    if args.self_test:
        result = run_self_test(args.now or "2026-12-26T12:00:00+09:00")
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for c in result["checks"]:
                print(("  ok  " if c["ok"] else "  FAIL") + f" {c['name']}" + (f" — {c['detail']}" if c["detail"] and not c["ok"] else ""))
            print(f"[152-A lfg_ops_maintenance] self-test {result['passed']}/{result['total']} passed")
        return 0 if result["ok"] else 1

    if args.audit_sql is not None:
        result = audit_sql(args.audit_sql)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for c in result["checks"]:
                print(("  ok  " if c["ok"] else "  FAIL") + f" {c['name']}" + (f" — {c['detail']}" if c["detail"] else ""))
            print(f"[152-A audit] {result['checks_passed']}/{result['checks_total']} passed · high {result['high_findings']} → {'OK' if result['ok'] else 'FAIL'}")
        return 0 if result["ok"] else 1

    if args.state:
        return _cmd_state(args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
