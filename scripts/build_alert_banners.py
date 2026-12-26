#!/usr/bin/env python3
"""135-A — 마감 임박 쿠폰·신규 패치 탐지 배너 데이터 자동 생성 (결정적·읽기 전용).

기준 시각(--as-of, 기본 지금 KST) 하나로 홈/허브 배너가 바로 소비할 수 있는 구조화 JSON 을 만든다.
135-B UI 는 이 JSON 만 읽어 배너를 그린다(이 스크립트는 사이트 파일을 쓰지 않는다).

읽는 원본 (모두 읽기 전용)
  · 쿠폰 SSOT — site/static/js/nexa-shared-data.js
      (리포지토리에 `data/codes/` 가 따로 없어 /codes/·/my/ 와 같은 단일 소스인 이 JS 를
       `scripts/coupon_pages.load_shared_data` 로 파싱한다. 판정도 coupon_pages.expiry_info /
       classify_code 로 /codes/ 화면과 같은 규칙을 쓴다.)
  · 패치 레지스트리 — data/patch-pipeline.json (version·checked_at·next_patch_at·next_patch_note)
  · 허브 기준일 — data/apps.json (apps.<slug>.updated)

포함 규칙
  · 만료 임박 쿠폰 — KST 날짜 기준 D-day 0~7(D-7 이내, D-0 오늘 마감 포함)만 `coupons_expiring`.
      - 공식 확인(s=official · verify 아님)만 본 배너 섹션에 넣는다.
      - 미검증/제보(reported·verify·사용 성공 제보)는 `coupons_unverified_expiring` 으로 분리하고
        `unverified: true` 플래그를 단다.
      - 이미 만료(D<0 또는 만료 시각 경과)는 `coupons_expired` 로 분리한다.
      - 만료일이 없는 코드는 어떤 섹션에도 넣지 않는다(임의의 거짓 만료일 생성 금지).
  · 예정 패치 — next_patch_at 이 --as-of KST 날짜 기준 0~30일 뒤면 `patch_upcoming`(D-day),
      지났으면 `patch_overdue`. next_patch_at 이 null 이면 만들지 않는다(추정 날짜 금지).
  · 최근 72시간 업데이트 — apps.json updated 또는 patch-pipeline checked_at 이 --as-of 로부터
      72시간 이내(포함)인 허브를 `updates_recent` 로 합친다(같은 허브는 한 항목, sources 배열).
  · KST 일일 초기화 — 05:00 KST 기준 service_date·다음 초기화 시각(next_reset_at)을 meta 에 넣는다.

CLI
    python3 scripts/build_alert_banners.py --as-of "2026-12-26 15:00" \\
        --out data/generated/home-alerts-banner.json [--out-md reports/...md] [--strict]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coupon_pages as cp  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
COUPON_JS = "site/static/js/nexa-shared-data.js"
PATCH_PATH = "data/patch-pipeline.json"
APPS_PATH = "data/apps.json"
DEFAULT_OUT = "data/generated/home-alerts-banner.json"
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")

COUPON_WINDOW_DDAY = 7
UPCOMING_PATCH_WINDOW_DDAY = 30
RECENT_UPDATE_HOURS = 72
DAILY_RESET_HOUR = 5

# coupon game key(nexa-shared-data GAMES) → apps.json 허브 slug
GAME_HUB = {
    "silver": "silver-palace",
    "genshin": "genshin",
    "wuwa": "wuwa",
    "starrail": "starrail",
    "pokemon": "pokemon",
}


# --------------------------------------------------------------------------- #
# 시각 도우미
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> dt.datetime:
    """'YYYY-MM-DD HH:MM' / 'YYYY-MM-DDTHH:MM[:SS][+09:00]' / 날짜만 → KST aware datetime."""
    if not text:
        return dt.datetime.now(KST).replace(microsecond=0)
    raw = str(text).strip()
    m = DATE_RE.match(raw)
    if not m:
        raise ValueError(f"--as-of 형식 오류: {text!r} (예: '2026-12-26 15:00')")
    if "T" in raw or " " in raw:
        candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        try:
            parsed = dt.datetime.fromisoformat(candidate)
        except ValueError:
            parsed = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=KST)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=KST)
        return parsed.astimezone(KST).replace(microsecond=0)
    return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=KST)


def kst_iso(value: dt.datetime) -> str:
    return value.astimezone(KST).replace(microsecond=0).isoformat()


def parse_date_loose(value: Any) -> dt.date | None:
    if value is None:
        return None
    m = DATE_RE.match(str(value).strip())
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def service_day(as_of: dt.datetime, reset_hour: int = DAILY_RESET_HOUR) -> dict:
    """KST 05:00 일일 초기화 기준 service_date 와 다음 초기화 시각."""
    local = as_of.astimezone(KST)
    reset_today = local.replace(hour=reset_hour, minute=0, second=0, microsecond=0)
    if local < reset_today:
        service_date = (reset_today - dt.timedelta(days=1)).date()
        window_start = reset_today - dt.timedelta(days=1)
        next_reset = reset_today
        before_reset = True
    else:
        service_date = local.date()
        window_start = reset_today
        next_reset = reset_today + dt.timedelta(days=1)
        before_reset = False
    return {
        "timezone": "Asia/Seoul",
        "reset_time": f"{reset_hour:02d}:00 KST",
        "reset_hour": reset_hour,
        "service_date": service_date.isoformat(),
        "service_window": {"start": kst_iso(window_start), "end": kst_iso(next_reset)},
        "next_reset_at": kst_iso(next_reset),
        "as_of_before_reset": before_reset,
    }


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _date_age_hours(day: dt.date, as_of: dt.datetime) -> float:
    """날짜(그날 00:00 KST 기준) → --as-of 까지 경과 시간."""
    start = dt.datetime(day.year, day.month, day.day, tzinfo=KST)
    return (as_of.astimezone(KST) - start).total_seconds() / 3600.0


# --------------------------------------------------------------------------- #
# 쿠폰 → 배너 항목
# --------------------------------------------------------------------------- #
def _coupon_entry(code: dict, games: dict, as_of: dt.datetime, info: dict, state: str) -> dict:
    g = code.get("g")
    game_info = games.get(g) or {}
    exact = cp.parse_exact(code)
    date_only = cp.date_only_of(code)
    expires = code.get("expireAt") or code.get("expireDate") or (code.get("ends") if code.get("ends") else None)
    kind = "exact" if exact is not None else ("date" if date_only else None)
    expired = bool(info.get("expired")) or state == "expired"
    unverified = state != "official_active"
    flags: list[str] = []
    if unverified:
        flags.append("unverified")
    if expired:
        flags.append("expired")
    return {
        "code": code.get("code"),
        "game": g,
        "game_label": game_info.get("label") or g,
        "game_hub": GAME_HUB.get(g),
        "reward": code.get("reward"),
        "expires": expires,
        "expires_kind": kind,
        "date_label": info.get("dateLabel") or None,
        "dday": info.get("dday"),
        "expiry_label": info.get("label"),
        "urgency": "expired" if expired else (info.get("urgency") or ""),
        "state": state,
        "source_status": code.get("s"),
        "verify": bool(code.get("verify")),
        "unverified": unverified,
        "flags": flags,
        "src": code.get("src"),
        "note": code.get("note"),
        "href": "/codes/",
    }


def classify_coupons(coupon_data: dict, as_of: dt.datetime) -> dict:
    """활성 코드를 만료 임박(공식)/미검증 임박/만료로 나눈다. 만료일 없는 코드는 어디에도 넣지 않는다."""
    games = coupon_data.get("games") or {}
    expiring: list[dict] = []
    unverified_expiring: list[dict] = []
    expired: list[dict] = []
    unknown_expiry = 0
    for code in coupon_data.get("active") or []:
        info = cp.expiry_info(code, as_of)
        state = cp.classify_code(code, as_of)
        dday = info.get("dday")
        if dday is None:
            # 만료일 미정 — 거짓 만료일을 만들지 않고 임박 목록에서 제외한다.
            unknown_expiry += 1
            continue
        entry = _coupon_entry(code, games, as_of, info, state)
        if info.get("expired") or dday < 0 or state == "expired" or code.get("s") == "dead":
            expired.append(entry)
            continue
        if 0 <= dday <= COUPON_WINDOW_DDAY:
            if state == "official_active" and code.get("s") == "official" and not code.get("verify"):
                expiring.append(entry)
            else:
                unverified_expiring.append(entry)
    key = lambda e: (e["dday"], e["game"] or "", e["code"] or "")
    expiring.sort(key=key)
    unverified_expiring.sort(key=key)
    expired.sort(key=lambda e: (e["dday"] if e["dday"] is not None else 0, e["game"] or "", e["code"] or ""))
    return {
        "coupons_expiring": expiring,
        "coupons_unverified_expiring": unverified_expiring,
        "coupons_expired": expired,
        "coupons_unknown_expiry_active": unknown_expiry,
    }


# --------------------------------------------------------------------------- #
# 패치·업데이트 → 배너 항목
# --------------------------------------------------------------------------- #
def classify_patches(patch_pipeline: dict, apps: dict, as_of: dt.datetime) -> dict:
    today = as_of.astimezone(KST).date()
    upcoming: list[dict] = []
    overdue: list[dict] = []
    app_map = apps.get("apps") or {}
    for slug, meta in (patch_pipeline.get("games") or {}).items():
        nxt_raw = meta.get("next_patch_at")
        nxt = parse_date_loose(nxt_raw)
        if nxt is None:
            continue  # 공식 일정 미공개 — 추정 날짜를 만들지 않는다.
        dday = (nxt - today).days
        entry = {
            "game": slug,
            "label": meta.get("label") or slug,
            "hub": slug if slug in app_map else None,
            "version": meta.get("version"),
            "next_patch": meta.get("next_patch"),
            "next_patch_at": nxt.isoformat(),
            "dday": dday,
            "note": meta.get("next_patch_note"),
            "source_url": meta.get("source_url"),
            "checked_at": meta.get("checked_at"),
            "overdue": dday < 0,
            "href": f"/{slug}/",
        }
        if dday < 0:
            overdue.append(entry)
        elif dday <= UPCOMING_PATCH_WINDOW_DDAY:
            upcoming.append(entry)
    upcoming.sort(key=lambda e: (e["dday"], e["game"]))
    overdue.sort(key=lambda e: (e["dday"], e["game"]))

    # 최근 72시간 업데이트 — apps.json updated + patch-pipeline checked_at 병합
    recent: dict[str, dict] = {}
    for slug, meta in app_map.items():
        updated = parse_date_loose(meta.get("updated"))
        if updated is None:
            continue
        age = _date_age_hours(updated, as_of)
        if 0 <= age <= RECENT_UPDATE_HOURS:
            name = meta.get("name") or {}
            recent[slug] = {
                "game": slug,
                "label": (name.get("ko") if isinstance(name, dict) else name) or slug,
                "updated": updated.isoformat(),
                "age_hours": round(age, 1),
                "sources": ["apps.json"],
                "patch_current": None,
                "checked_at": None,
                "href": f"/{slug}/",
                "flags": [],
            }
    for slug, meta in (patch_pipeline.get("games") or {}).items():
        checked = parse_date_loose(meta.get("checked_at"))
        if checked is None:
            continue
        age = _date_age_hours(checked, as_of)
        if not (0 <= age <= RECENT_UPDATE_HOURS):
            continue
        existing = recent.get(slug)
        if existing is not None:
            if "patch-pipeline.json" not in existing["sources"]:
                existing["sources"].append("patch-pipeline.json")
            if checked.isoformat() > existing["updated"]:
                existing["updated"] = checked.isoformat()
                existing["age_hours"] = round(age, 1)
            existing["patch_current"] = meta.get("version")
            existing["checked_at"] = checked.isoformat()
            existing["label"] = meta.get("label") or existing["label"]
        else:
            recent[slug] = {
                "game": slug,
                "label": meta.get("label") or slug,
                "updated": checked.isoformat(),
                "age_hours": round(age, 1),
                "sources": ["patch-pipeline.json"],
                "patch_current": meta.get("version"),
                "checked_at": checked.isoformat(),
                "href": f"/{slug}/",
                "flags": [],
            }
    updates = sorted(recent.values(), key=lambda e: (float(e["age_hours"]), e["game"]))
    return {
        "patch_upcoming": upcoming,
        "patch_overdue": overdue,
        "updates_recent": updates,
    }


# --------------------------------------------------------------------------- #
# 소비용 배너 카드 목록
# --------------------------------------------------------------------------- #
def _coupon_priority(dday: int) -> int:
    return 1 if dday <= 2 else 2


def build_banner_cards(sections: dict) -> list[dict]:
    cards: list[dict] = []
    for entry in sections["coupons_expiring"]:
        dday = int(entry["dday"])
        cards.append({
            "id": f"coupon-expiring:{entry['game']}:{entry['code']}",
            "type": "coupon_expiring",
            "priority": _coupon_priority(dday),
            "badge": f"D-{dday}",
            "dday": dday,
            "title": f"{entry['game_label']} {entry['code']} 만료 임박",
            "subtitle": f"{entry.get('reward') or ''} · {entry.get('expiry_label') or ''}".strip(" ·"),
            "game": entry["game"],
            "game_hub": entry.get("game_hub"),
            # 140-D B-2: 쿠폰 카드는 140-B(nexa-132b.js normalizeBanner)가 원클릭 복사 버튼을 그리도록
            # code 계약 필드를 직접 싣는다. 주 동작이 복사라 href(이동 링크)는 두지 않는다.
            "code": entry["code"],
            "flags": [],
        })
    for entry in sections["coupons_unverified_expiring"]:
        dday = int(entry["dday"])
        cards.append({
            "id": f"coupon-unverified:{entry['game']}:{entry['code']}",
            "type": "coupon_unverified",
            "priority": 5,
            "badge": f"D-{dday}",
            "dday": dday,
            "title": f"{entry['game_label']} {entry['code']} 만료 임박 (미검증)",
            "subtitle": f"{entry.get('reward') or ''} · {entry.get('expiry_label') or ''}".strip(" ·"),
            "game": entry["game"],
            "game_hub": entry.get("game_hub"),
            # 140-D B-2: 쿠폰(미검증 포함) 카드는 code 계약 필드로 원클릭 복사 버튼을 그린다.
            "code": entry["code"],
            "flags": ["unverified"],
        })
    for entry in sections["patch_upcoming"]:
        dday = int(entry["dday"])
        patch_name = entry.get("next_patch") or "다음"
        cards.append({
            "id": f"patch-upcoming:{entry['game']}:{entry.get('next_patch_at')}",
            "type": "patch_upcoming",
            "priority": 2 if dday <= 7 else 3,
            "badge": f"D-{dday}",
            "dday": dday,
            "title": f"{entry['label']} {patch_name} 패치 예정",
            "subtitle": f"{entry.get('next_patch_at')} KST · 현재 {entry.get('version') or '-'}",
            "game": entry["game"],
            "game_hub": entry.get("hub"),
            "href": entry["href"],
            "flags": [],
        })
    for entry in sections["updates_recent"]:
        patch_part = f" · {entry['patch_current']}" if entry.get("patch_current") else ""
        cards.append({
            "id": f"update-recent:{entry['game']}:{entry['updated']}",
            "type": "update_recent",
            "priority": 4,
            "badge": "NEW",
            "dday": None,
            "title": f"{entry['label']} 최신 업데이트",
            "subtitle": f"{entry['updated']} 기준{patch_part}",
            "game": entry["game"],
            "game_hub": entry["game"],
            "href": entry["href"],
            "flags": [],
        })
    cards.sort(key=lambda c: (c["priority"], c["dday"] if c["dday"] is not None else 10 ** 6, c["id"]))
    return cards


# --------------------------------------------------------------------------- #
# 페이로드 조립
# --------------------------------------------------------------------------- #
def build_banner_payload(as_of: dt.datetime, coupon_data: dict, patch_pipeline: dict,
                         apps: dict, source_meta: dict | None = None) -> dict:
    as_of = as_of.astimezone(KST).replace(microsecond=0)
    coupon_sections = classify_coupons(coupon_data, as_of)
    patch_sections = classify_patches(patch_pipeline, apps, as_of)
    sections = {**coupon_sections, **patch_sections}
    banners = build_banner_cards(sections)
    reset = service_day(as_of)
    expired_bucket = len(coupon_data.get("expired") or [])
    summary = {
        "banner_count": len(banners),
        "coupons_expiring": len(sections["coupons_expiring"]),
        "coupons_unverified_expiring": len(sections["coupons_unverified_expiring"]),
        "coupons_expiring_today_d0": sum(1 for e in sections["coupons_expiring"] if e["dday"] == 0),
        "coupons_expired": len(sections["coupons_expired"]),
        "coupons_unknown_expiry_active": sections["coupons_unknown_expiry_active"],
        "coupons_expired_bucket": expired_bucket,
        "coupons_active_total": len(coupon_data.get("active") or []),
        "patch_upcoming": len(sections["patch_upcoming"]),
        "patch_overdue": len(sections["patch_overdue"]),
        "updates_recent": len(sections["updates_recent"]),
        "games_with_expiring_coupon": sorted({e["game"] for e in sections["coupons_expiring"] + sections["coupons_unverified_expiring"]}),
        "games_with_upcoming_patch": [e["game"] for e in sections["patch_upcoming"]],
        "games_updated_recently": [e["game"] for e in sections["updates_recent"]],
    }
    payload = {
        "schema_version": "1.0.0",
        "kind": "nexa-home-alerts-banner",
        "status": "generated",
        "generated_by": "scripts/build_alert_banners.py",
        "generated_at": kst_iso(as_of),
        "as_of": kst_iso(as_of),
        "timezone": "Asia/Seoul",
        "daily_reset": reset,
        "windows": {
            "coupon_expiring_max_dday": COUPON_WINDOW_DDAY,
            "upcoming_patch_max_dday": UPCOMING_PATCH_WINDOW_DDAY,
            "recent_update_hours": RECENT_UPDATE_HOURS,
            "daily_reset_hour_kst": DAILY_RESET_HOUR,
        },
        "sources": {
            "coupons": {
                "path": COUPON_JS,
                "verified_at": coupon_data.get("verified_at"),
                "verified_date": coupon_data.get("verified_date"),
                "active": len(coupon_data.get("active") or []),
                "expired_bucket": expired_bucket,
                **(source_meta.get("coupons") if source_meta else {}),
            },
            "patch_pipeline": {
                "path": PATCH_PATH,
                "updated_at": patch_pipeline.get("updated_at"),
                **(source_meta.get("patch_pipeline") if source_meta else {}),
            },
            "apps": {
                "path": APPS_PATH,
                "updated_at": apps.get("updated_at"),
                **(source_meta.get("apps") if source_meta else {}),
            },
        },
        "summary": summary,
        "banners": banners,
        "sections": sections,
        "guardrails": {
            "writes_source_data": False,
            "fabricates_expiry": False,
            "unverified_separated": True,
            "missing_expiry_excluded": True,
            "requires_ui_wiring": "135-B UI / 별도 PR",
        },
    }
    return payload


def check_guardrails(payload: dict) -> list[str]:
    """배너 페이로드 불변식 검사(빈 목록이면 통과)."""
    problems: list[str] = []
    windows = payload.get("windows") or {}
    max_dday = int(windows.get("coupon_expiring_max_dday", COUPON_WINDOW_DDAY))
    sections = payload.get("sections") or {}
    for name in ("coupons_expiring", "coupons_unverified_expiring"):
        for entry in sections.get(name) or []:
            dday = entry.get("dday")
            if not isinstance(dday, int) or not (0 <= dday <= max_dday):
                problems.append(f"{name} {entry.get('game')}:{entry.get('code')} — dday {dday!r} 가 0~{max_dday} 밖")
            if not entry.get("expires"):
                problems.append(f"{name} {entry.get('game')}:{entry.get('code')} — 만료일 없는 항목이 임박 목록에 있음")
        if name == "coupons_unverified_expiring" and any(not e.get("unverified") for e in sections.get(name) or []):
            problems.append("coupons_unverified_expiring 에 unverified=false 항목이 있음")
    if any(e.get("unverified") for e in sections.get("coupons_expiring") or []):
        problems.append("coupons_expiring 에 미검증 항목이 섞임")
    for entry in sections.get("coupons_expired") or []:
        dday = entry.get("dday")
        if isinstance(dday, int) and dday >= 0 and not entry.get("flags"):
            problems.append(f"coupons_expired {entry.get('game')}:{entry.get('code')} — 만료 표시가 없음")
    for entry in sections.get("patch_upcoming") or []:
        if not isinstance(entry.get("dday"), int) or entry["dday"] < 0:
            problems.append(f"patch_upcoming {entry.get('game')} — dday {entry.get('dday')!r} 이상")
        if not entry.get("next_patch_at"):
            problems.append(f"patch_upcoming {entry.get('game')} — next_patch_at 없음")
    reset = payload.get("daily_reset") or {}
    if reset.get("reset_hour") != DAILY_RESET_HOUR or not reset.get("service_date") or not reset.get("next_reset_at"):
        problems.append("daily_reset 메타 누락")
    # 140-D B-2: 140-B(nexa-132b.js normalizeBanner) 소비 계약 — 쿠폰 카드는 code(원클릭 복사),
    # 패치·업데이트 카드는 href(허브 이동). 둘 중 하나만 가지면 카드가 조용히 링크/버튼으로 바뀌므로 막는다.
    for card in payload.get("banners") or []:
        ctype = str(card.get("type") or "")
        if ctype in ("coupon_expiring", "coupon_unverified"):
            if not card.get("code"):
                problems.append(f"banners {card.get('id')} — 쿠폰 배너에 code 없음(140-B 복사 버튼 계약)")
            if card.get("href"):
                problems.append(f"banners {card.get('id')} — 쿠폰 배너는 복사가 주 동작이라 href 를 두지 않음")
        elif not card.get("href"):
            problems.append(f"banners {card.get('id')} — 이동 카드에 href 없음")
    return problems


# --------------------------------------------------------------------------- #
# 원본 읽기 (읽기 전용)
# --------------------------------------------------------------------------- #
def load_sources(repo_root: pathlib.Path) -> tuple[dict, dict, dict, dict]:
    coupon_path = repo_root / COUPON_JS
    patch_path = repo_root / PATCH_PATH
    apps_path = repo_root / APPS_PATH
    coupon_data = cp.load_shared_data(coupon_path)
    patch_pipeline = json.loads(patch_path.read_text(encoding="utf-8"))
    apps = json.loads(apps_path.read_text(encoding="utf-8"))
    meta = {
        "coupons": {"sha256": sha256_file(coupon_path)},
        "patch_pipeline": {"sha256": sha256_file(patch_path)},
        "apps": {"sha256": sha256_file(apps_path)},
    }
    return coupon_data, patch_pipeline, apps, meta


def render_markdown(payload: dict) -> str:
    s = payload["summary"]
    lines = [
        "# 135-A — 홈·허브 알림 배너 데이터 (자동 생성)",
        "",
        f"- 기준 시각: **{payload['as_of']}** · service_date: **{payload['daily_reset']['service_date']}** "
        f"· 다음 초기화: {payload['daily_reset']['next_reset_at']}",
        f"- 배너 카드 {s['banner_count']}개 · 만료 임박(공식) {s['coupons_expiring']} · 미검증 임박 {s['coupons_unverified_expiring']} "
        f"· 만료 분리 {s['coupons_expired']} · 예정 패치 {s['patch_upcoming']} · 최근 72시간 업데이트 {s['updates_recent']}",
        "",
        "| 우선순위 | 유형 | 배지 | 제목 | 부제 |",
        "|---:|---|---|---|---|",
    ]
    for card in payload["banners"]:
        lines.append(f"| {card['priority']} | {card['type']} | {card['badge']} | {card['title']} | {card['subtitle']} |")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NEXA 135-A 마감 임박 쿠폰·패치 배너 데이터 생성 (읽기 전용·결정적)")
    parser.add_argument("--as-of", default=None, help="기준 시각 KST ('2026-12-26 15:00' 또는 ISO 8601). 생략 시 지금 KST")
    parser.add_argument("--repo-root", default=None, help="저장소 루트 (기본: 이 스크립트의 상위 폴더)")
    parser.add_argument("--out", default=None, help=f"생성 JSON 경로 (예: {DEFAULT_OUT}; 생략 시 출력 안 함)")
    parser.add_argument("--out-md", default=None, help="Markdown 요약 경로(선택)")
    parser.add_argument("--strict", action="store_true", help="가드레일 위반 시 exit 1")
    parser.add_argument("--quiet", action="store_true", help="표준출력 요약 생략")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = pathlib.Path(args.repo_root).resolve() if args.repo_root else ROOT
    as_of = parse_as_of(args.as_of)
    coupon_data, patch_pipeline, apps, meta = load_sources(repo_root)
    payload = build_banner_payload(as_of, coupon_data, patch_pipeline, apps, source_meta=meta)
    problems = check_guardrails(payload)
    if problems and args.strict:
        for problem in problems:
            print(f"[guardrail] {problem}", file=sys.stderr)
        return 1
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        out_path = pathlib.Path(args.out)
        if not out_path.is_absolute():
            out_path = pathlib.Path.cwd() / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    if args.out_md:
        md_path = pathlib.Path(args.out_md)
        if not md_path.is_absolute():
            md_path = pathlib.Path.cwd() / md_path
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown(payload), encoding="utf-8")
    if not args.quiet:
        s = payload["summary"]
        print(f"[135a-banner] as_of={payload['as_of']} service_date={payload['daily_reset']['service_date']} "
              f"banners={s['banner_count']} expiring={s['coupons_expiring']} unverified={s['coupons_unverified_expiring']} "
              f"expired={s['coupons_expired']} patch={s['patch_upcoming']} updates={s['updates_recent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
