#!/usr/bin/env python3
"""181-A — 서브 허브 3종(포켓몬 챔피언스 · 아크 레이더스 · ANANTA) 신선도 · 공식 출처 · 쿠폰 D-day 점검.

**실제 저장소 파일만 읽는다**(네트워크 요청 0 · 추측 값 0):
  · site/extra/<slug>/index.html            허브 HTML · 인라인 JSON 데이터 블록 · 공식 링크(href)
  · data/apps.json                          허브 갱신일 updated (apps / pending_apps)
  · data/patch-pipeline.json                게임별 checked_at · source_url · stale_after_days
  · data/games/<slug>/*.json                updated_at · patch_checked_at · official_links · sources
  · site/static/js/nexa-shared-data.js      리딤 코드(쿠폰) SSOT — 111-A coupon_audit 규칙의 원본

점검 항목(서브 허브마다)
  1) 데이터 확인일(checked_at / updated) — 근거 파일 경로 · 날짜를 함께 남긴다.
     · 허브 갱신일(data/apps.json updated) > 레지스트리 checked_at > 허브 인라인 기준일 >
       data/games/*.json updated_at 순으로 대표값을 고른다.
     · 14일 넘으면 stale · 14일 경계 7일 안(age >= 14-7)이면 due_soon.
     · 근거 날짜들이 서로 다르면(예: 앱 메타 12-26 vs 데이터 12-03) conflict 경고를 남긴다.
  2) 공식 출처 URL — 공식 도메인(pokemon-home.com·pokemonkorea.co.kr / arcraiders.com /
     anantagame.com)만 채택한다. 공식 도메인이 아니면 공식 출처로 세지 않는다.
  3) 쿠폰 만료일(D-day) — nexa-shared-data.js ACTIVE 코드의 expireDate/expireAt.
     · D-day = 만료일(KST 달력일) - 기준일(--as-of). 0 이면 당일 만료 · 음수는 만료.
     · 0 <= D-day <= 7 이면 expiring, D-day < 0 이면 expired.
     · 해당 게임의 활성 코드가 없으면 **추측하지 않고** expiry=null · status="unverified".

미확인 값 표기 규칙
  값이 없거나 근거 파일을 읽지 못한 항목은 값을 만들지 않고 `null` + `status: "unverified"` 로
  표기한다(값은 필드별 status: verified | unverified).

사용
    python3 scripts/check_subhubs_freshness.py                     # 사람용 요약 텍스트
    python3 scripts/check_subhubs_freshness.py --json              # JSON 하나만
    python3 scripts/check_subhubs_freshness.py --markdown          # 마크다운 리포트
    python3 scripts/check_subhubs_freshness.py --as-of 2026-12-27  # 기준일(KST) 지정
    python3 scripts/check_subhubs_freshness.py --as-of 2026-12-31 --json
    python3 scripts/check_subhubs_freshness.py --strict            # 경고·오류 있으면 종료 코드 2

종료 코드: 0 정상(리포트 전용 · 경고가 있어도 0) · 2 입력 오류 또는 --strict 에서
          오류/경고 존재(미확인 항목 · stale/due_soon · 만료 임박·만료 · 근거 충돌)
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from datetime import date, datetime, timedelta, timezone

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
KST = timezone(timedelta(hours=9))

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coupon_pages as cp  # noqa: E402  (111-A 리딤 코드 SSOT 로더)

TASK = "181-A"
SCHEMA = "nexa-subhubs-freshness"
SCHEMA_VERSION = "1.0.0"

DEFAULT_STALE_DAYS = 14
DEFAULT_WARN_WITHIN = 7
COUPON_EXPIRING_DAYS = 7

APPS_JSON = "data/apps.json"
PIPELINE_JSON = "data/patch-pipeline.json"
SHARED_DATA_JS = "site/static/js/nexa-shared-data.js"

# 서브 허브 3종 정의 — 실제 저장소 경로만 적는다(없으면 unverified).
SUBHUBS = (
    {
        "slug": "pokemon",
        "label": "포켓몬 챔피언스",
        "hub": "site/extra/pokemon/index.html",
        "apps_bucket": "apps",
        "registry_slug": None,
        "inline_json_id": "pkm-data",
        "inline_date_paths": (("meta", "official"),),
        "inline_sources_path": ("sources",),
        "data_dir": None,
        "coupon_game": "pokemon",
        "official_host_suffixes": ("pokemon-home.com", "pokemonkorea.co.kr", "pokemon.com"),
    },
    {
        "slug": "arc-raiders",
        "label": "아크 레이더스",
        "hub": "site/extra/arc-raiders/index.html",
        "apps_bucket": "apps",
        "registry_slug": "arc-raiders",
        "inline_json_id": "arc-data",
        "inline_date_paths": (),
        "inline_sources_path": None,
        "data_dir": "data/games/arc-raiders",
        "coupon_game": "arc-raiders",
        "official_host_suffixes": ("arcraiders.com", "embark.games"),
    },
    {
        "slug": "ananta",
        "label": "ANANTA",
        "hub": "site/extra/ananta/index.html",
        "apps_bucket": "pending_apps",
        "registry_slug": None,
        "inline_json_id": None,
        "inline_date_paths": (),
        "inline_sources_path": None,
        "data_dir": "data/games/ananta",
        "coupon_game": "ananta",
        "official_host_suffixes": ("anantagame.com",),
    },
)

# 대표 확인일 우선순위 (앞이 우선)
CHECKED_AT_PRIORITY = ("apps_updated", "registry_checked_at", "inline_official", "patch_checked_at")
DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
HREF_RE = re.compile(r'https?://[^\s"\'<>()]+')


# --------------------------------------------------------------------------- #
# 날짜 · 기본 유틸
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO → KST aware datetime. 생략 시 지금 KST."""
    if not text:
        return datetime.now(KST).replace(microsecond=0)
    s = str(text).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$", s)
    if m:
        return datetime(
            int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0), tzinfo=KST,
        )
    parsed = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST).replace(microsecond=0)


def parse_date_value(value) -> date | None:
    """날짜 값(YYYY-MM-DD · 'YYYY-MM-DD HH:MM KST' · ISO datetime) → KST 달력일 date."""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m = DATE_ONLY_RE.match(s)
    if not m:
        return None
    head = s[:10]
    try:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    except ValueError:
        return None
    # 시간대가 있는 ISO datetime 이면 KST 로 변환해 달력일을 정한다.
    if len(s) > 10 and (s.endswith("Z") or re.search(r"[+-]\d{2}:?\d{2}$", s)):
        try:
            dtv = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dtv.tzinfo is not None:
                return dtv.astimezone(KST).date()
        except ValueError:
            pass
    try:
        date(y, mo, d)
    except ValueError:
        return None
    # 날짜만 · 'KST' 표기 · 시간대 없는 로컬 문자열은 적힌 달력일을 그대로 쓴다.
    return date(*map(int, head.split("-")))


def _host(url: str) -> str:
    m = re.match(r"https?://([^/?#]+)", str(url or ""))
    return m.group(1).lower() if m else ""


def _is_official_url(url: str, suffixes) -> bool:
    host = _host(url)
    if not host:
        return False
    host = host.split(":")[0]
    for suf in suffixes:
        suf = suf.lower()
        if host == suf or host.endswith("." + suf):
            return True
    return False


def _read_json(path: pathlib.Path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"{exc}"


def extract_inline_json(html: str, script_id: str) -> dict | None:
    """`<script id="..." type="application/json">...</script>` 블록 → dict (없으면 None)."""
    m = re.search(
        r'<script\b[^>]*\bid="' + re.escape(script_id) + r'"[^>]*\btype="application/json"[^>]*>(.*?)</script>',
        html, re.S,
    )
    if not m:
        m = re.search(
            r'<script\b[^>]*\btype="application/json"[^>]*\bid="' + re.escape(script_id) + r'"[^>]*>(.*?)</script>',
            html, re.S,
        )
    if not m:
        return None
    try:
        obj = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _dig(obj, path):
    cur = obj
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


# --------------------------------------------------------------------------- #
# 쿠폰 SSOT
# --------------------------------------------------------------------------- #
def load_shared(root: pathlib.Path):
    """nexa-shared-data.js → (data, error). 파일 없음/파싱 실패면 (None, 사유)."""
    path = root / SHARED_DATA_JS
    if not path.is_file():
        return None, f"{SHARED_DATA_JS} 없음"
    try:
        return cp.load_shared_data(path), None
    except Exception as exc:  # noqa: BLE001 — 어떤 실패도 unverified 로만 다룬다
        return None, f"{SHARED_DATA_JS} 읽기 실패 — {exc}"


def coupon_expiry_date(rec: dict) -> date | None:
    """쿠폰 레코드의 만료일 — expireAt(정확 시각) 우선, 없으면 expireDate."""
    for key in ("expireAt", "expireDate", "ends"):
        d = parse_date_value(rec.get(key))
        if d is not None:
            return d
    return None


def evaluate_coupon(cfg: dict, shared, shared_err: str | None, as_of_date: date) -> dict:
    """서브 허브 1종의 쿠폰 만료일 · D-day · 상태."""
    game = cfg.get("coupon_game")
    base = {
        "status": "unverified",
        "expiry_date": None,
        "d_day": None,
        "code": None,
        "code_status": None,
        "source": None,
        "verified_at": None,
        "active_codes": [],
        "expired_codes_count": 0,
        "reason": None,
    }
    if not game:
        base["reason"] = "쿠폰 게임 slug 없음"
        return base
    if shared is None:
        base["reason"] = shared_err or f"{SHARED_DATA_JS} 없음"
        return base

    active_rows = [r for r in (shared.get("active") or []) if isinstance(r, dict) and r.get("g") == game]
    expired_rows = [r for r in (shared.get("expired") or []) if isinstance(r, dict) and r.get("g") == game]
    base["expired_codes_count"] = len(expired_rows)
    base["verified_at"] = shared.get("verified_at")

    dated: list[tuple[date, dict]] = []
    for rec in active_rows:
        d = coupon_expiry_date(rec)
        if d is not None:
            dated.append((d, rec))
    if not dated:
        base["reason"] = (
            f"{SHARED_DATA_JS} ACTIVE 에서 {game} 쿠폰의 만료일을 찾지 못했습니다"
            + ("" if active_rows else f" ({game} 활성 쿠폰 레코드 없음)")
        )
        base["active_codes"] = [
            {"code": r.get("code"), "s": r.get("s"), "expireDate": r.get("expireDate"),
             "expireAt": r.get("expireAt")}
            for r in active_rows
        ]
        return base

    dated.sort(key=lambda pair: pair[0])
    expiry, rec = dated[0]
    d_day = (expiry - as_of_date).days
    if d_day < 0:
        status = "expired"
    elif d_day <= COUPON_EXPIRING_DAYS:
        status = "expiring"
    else:
        status = "ok"
    base.update({
        "status": status,
        "expiry_date": expiry.isoformat(),
        "d_day": d_day,
        "code": rec.get("code"),
        "code_status": rec.get("s"),
        "source": f"{SHARED_DATA_JS}#ACTIVE(g={game}, code={rec.get('code')})",
        "active_codes": [
            {"code": r.get("code"), "s": r.get("s"), "expireDate": r.get("expireDate"),
             "expireAt": r.get("expireAt"), "reward": r.get("reward"), "src": r.get("src")}
            for r in active_rows
        ],
    })
    return base


# --------------------------------------------------------------------------- #
# 서브 허브 1종 점검
# --------------------------------------------------------------------------- #
def collect_hub(root: pathlib.Path, cfg: dict, as_of_date: date, shared, shared_err: str | None) -> dict:
    slug = cfg["slug"]
    label = cfg["label"]
    hub_path = root / cfg["hub"]
    findings: list[dict] = []

    def add(rule: str, level: str, message: str, **extra) -> None:
        item = {"rule": rule, "level": level, "slug": slug, "message": message}
        item.update(extra)
        findings.append(item)

    evidence: list[dict] = []

    def add_evidence(source: str, raw, kind: str, field: str = "checked_at") -> date | None:
        d = parse_date_value(raw)
        if d is None:
            return None
        evidence.append({
            "source": source, "field": field, "raw": raw, "date": d.isoformat(), "kind": kind,
        })
        return d

    # 1) 허브 HTML · 인라인 JSON
    html = ""
    inline = None
    if not hub_path.is_file():
        add("SF1", "error", f"{label}: 허브 HTML 없음 — {cfg['hub']}")
    else:
        try:
            html = hub_path.read_text(encoding="utf-8")
        except OSError as exc:
            add("SF1", "error", f"{label}: 허브 HTML 읽기 실패 — {cfg['hub']} ({exc})")
        needs_inline = bool(cfg.get("inline_date_paths") or cfg.get("inline_sources_path"))
        if html and cfg.get("inline_json_id") and needs_inline:
            inline = extract_inline_json(html, cfg["inline_json_id"])
            if inline is None:
                add("SF11", "warn", f"{label}: 인라인 JSON 블록 #{cfg['inline_json_id']} 를 읽지 못했습니다")
            else:
                for dpath in cfg.get("inline_date_paths") or ():
                    raw = _dig(inline, dpath)
                    if raw is not None:
                        add_evidence(
                            f"{cfg['hub']}#{cfg['inline_json_id']}.{'.'.join(dpath)}",
                            raw, "inline_official",
                        )

    # 2) data/apps.json — 허브 갱신일(updated)
    apps_obj, apps_err = _read_json(root / APPS_JSON)
    if apps_err:
        add("SF12", "warn", f"{label}: {APPS_JSON} 읽기 실패 — {apps_err}")
    elif isinstance(apps_obj, dict):
        bucket = cfg.get("apps_bucket") or "apps"
        entry = (apps_obj.get(bucket) or {}).get(slug)
        if not isinstance(entry, dict):
            # 다른 버킷에 있으면 찾아준다(앱 등록 상태가 바뀌는 경우)
            for alt in ("apps", "pending_apps"):
                cand = (apps_obj.get(alt) or {}).get(slug)
                if isinstance(cand, dict):
                    entry, bucket = cand, alt
                    break
        if isinstance(entry, dict) and entry.get("updated") is not None:
            add_evidence(f"{APPS_JSON}#{bucket}.{slug}.updated", entry.get("updated"), "apps_updated",
                         field="updated")

    # 3) data/patch-pipeline.json — 레지스트리 checked_at · source_url · stale_after_days
    registry_entry: dict = {}
    pipeline_obj, pipeline_err = _read_json(root / PIPELINE_JSON)
    if pipeline_err:
        add("SF12", "warn", f"{label}: {PIPELINE_JSON} 읽기 실패 — {pipeline_err}")
    elif isinstance(pipeline_obj, dict):
        reg_slug = cfg.get("registry_slug")
        if reg_slug:
            cand = (pipeline_obj.get("games") or {}).get(reg_slug)
            if isinstance(cand, dict):
                registry_entry = cand
                if cand.get("checked_at") is not None:
                    add_evidence(f"{PIPELINE_JSON}#games.{reg_slug}.checked_at", cand.get("checked_at"),
                                 "registry_checked_at")

    # 4) data/games/<slug>/*.json — updated_at · patch_checked_at · official_links · sources
    official_candidates: list[dict] = []
    data_dir = cfg.get("data_dir")
    data_dates: list[date] = []
    if data_dir:
        dpath = root / data_dir
        if dpath.is_dir():
            for jf in sorted(dpath.glob("*.json")):
                obj, err = _read_json(jf)
                if err or not isinstance(obj, dict):
                    continue
                rel = f"{data_dir}/{jf.name}"
                if obj.get("updated_at") is not None:
                    d = add_evidence(f"{rel}#updated_at", obj.get("updated_at"), "data_updated_at",
                                     field="updated_at")
                    if d is not None:
                        data_dates.append(d)
                if obj.get("patch_checked_at") is not None:
                    add_evidence(f"{rel}#patch_checked_at", obj.get("patch_checked_at"), "patch_checked_at")
                for i, link in enumerate(obj.get("official_links") or []):
                    if isinstance(link, dict) and link.get("url"):
                        official_candidates.append({
                            "url": link["url"],
                            "label": link.get("label") or link.get("type"),
                            "source": f"{rel}#official_links[{i}]",
                            "priority": 1,
                        })
                for i, src in enumerate(obj.get("sources") or []):
                    if isinstance(src, dict) and src.get("url"):
                        official_candidates.append({
                            "url": src["url"],
                            "label": src.get("label") or src.get("id"),
                            "source": f"{rel}#sources[{i}]",
                            "priority": 2,
                        })

    # 5) 허브 인라인 sources (예: 포켓몬 pkm-data.sources = [[name, desc, url], ...])
    inline_sources_path = cfg.get("inline_sources_path")
    if inline is not None and inline_sources_path:
        sources = _dig(inline, inline_sources_path)
        if isinstance(sources, list):
            for i, row in enumerate(sources):
                url = None
                src_label = None
                if isinstance(row, list) and len(row) >= 3 and isinstance(row[2], str):
                    url = row[2]
                    src_label = str(row[0]) if row[0] else None
                elif isinstance(row, dict) and row.get("url"):
                    url = row["url"]
                    src_label = row.get("name") or row.get("label")
                if url:
                    official_candidates.append({
                        "url": url, "label": src_label,
                        "source": f"{cfg['hub']}#{cfg['inline_json_id']}.sources[{i}]",
                        "priority": 0,
                    })

    # 6) 레지스트리 source_url · 쿠폰 SSOT 의 게임 공식 교환 URL · 허브 HTML href
    if registry_entry.get("source_url"):
        official_candidates.append({
            "url": registry_entry["source_url"],
            "label": registry_entry.get("label"),
            "source": f"{PIPELINE_JSON}#games.{cfg.get('registry_slug')}.source_url",
            "priority": -1,
        })
    coupon_game = cfg.get("coupon_game")
    if shared is not None and coupon_game:
        game_info = (shared.get("games") or {}).get(coupon_game)
        if isinstance(game_info, dict) and game_info.get("redeem"):
            official_candidates.append({
                "url": game_info["redeem"],
                "label": f"{coupon_game} redeem",
                "source": f"{SHARED_DATA_JS}#GAMES.{coupon_game}.redeem",
                "priority": 3,
            })
    if html:
        for m in HREF_RE.finditer(html):
            official_candidates.append({
                "url": m.group(0), "label": None,
                "source": f"{cfg['hub']} href", "priority": 4,
            })

    # 공식 도메인만 채택 · 중복 제거 · 우선순위 정렬
    official_urls: list[dict] = []
    seen_urls: set[str] = set()
    for cand in sorted(official_candidates, key=lambda c: c["priority"]):
        url = (cand.get("url") or "").strip()
        if not url or url in seen_urls:
            continue
        if not _is_official_url(url, cfg["official_host_suffixes"]):
            continue
        seen_urls.add(url)
        official_urls.append({
            "url": url, "label": cand.get("label"), "source": cand.get("source"),
        })
    official_source_url = official_urls[0]["url"] if official_urls else None
    official_source = official_urls[0] if official_urls else None

    # 대표 데이터 확인일 선택
    by_kind: dict[str, list[dict]] = {}
    for ev in evidence:
        by_kind.setdefault(ev["kind"], []).append(ev)
    primary_ev = None
    for kind in CHECKED_AT_PRIORITY:
        if by_kind.get(kind):
            primary_ev = by_kind[kind][0]
            break
    if primary_ev is None and data_dates:
        # data/games/*.json updated_at 중 가장 최근 날짜
        latest = max(data_dates)
        primary_ev = next(ev for ev in evidence
                          if ev["kind"] == "data_updated_at" and ev["date"] == latest.isoformat())
    checked_date = parse_date_value(primary_ev["raw"]) if primary_ev else None

    stale_after = registry_entry.get("stale_after_days")
    if not isinstance(stale_after, int) or isinstance(stale_after, bool) or not (1 <= stale_after <= 60):
        stale_after = DEFAULT_STALE_DAYS

    age_days = (as_of_date - checked_date).days if checked_date else None
    remaining_days = (stale_after - age_days) if age_days is not None else None
    if checked_date is None:
        state = "unverified"
    elif age_days < 0:
        state = "future"
    elif age_days > stale_after:
        state = "stale"
    elif age_days >= stale_after - DEFAULT_WARN_WITHIN:
        state = "due_soon"
    else:
        state = "fresh"

    checked_at_status = "verified" if checked_date else "unverified"
    official_status = "verified" if official_source_url else "unverified"

    coupon = evaluate_coupon(cfg, shared, shared_err, as_of_date)
    coupon_expiry_status = "verified" if coupon["expiry_date"] else "unverified"

    # ---- findings ----
    if checked_date is None:
        add("SF2", "warn", f"{label}: 데이터 확인일(checked_at/updated)을 실제 파일에서 확인하지 못했습니다 — null(unverified)")
    elif state == "future":
        add("SF7", "warn",
            f"{label}: 확인일 {checked_date.isoformat()} 이(가) 기준일 {as_of_date.isoformat()} 보다 미래",
            date=checked_date.isoformat())
    elif state == "stale":
        add("SF5", "warn",
            f"{label}: 확인일 {checked_date.isoformat()} 경과 {age_days}일 > 임계 {stale_after}일 — stale(재확인 필요)",
            date=checked_date.isoformat())
    elif state == "due_soon":
        add("SF6", "warn",
            f"{label}: 확인일 {checked_date.isoformat()} 경과 {age_days}일 — {stale_after}일 경계까지 {remaining_days}일 남음 (경계 임박)",
            date=checked_date.isoformat())

    if official_source_url is None:
        add("SF3", "warn", f"{label}: 공식 출처 URL 을 실제 파일에서 확인하지 못했습니다 — null(unverified)")

    if coupon["expiry_date"] is None:
        add("SF4", "warn",
            f"{label}: 쿠폰 만료일을 확인하지 못했습니다 — null(unverified) ({coupon.get('reason') or '근거 없음'})")
    elif coupon["status"] == "expired":
        add("SF9", "warn",
            f"{label}: 쿠폰 {coupon['code']} 만료일 {coupon['expiry_date']} 경과 (D{coupon['d_day']}) — ACTIVE 목록 정리 필요",
            code=coupon["code"])
    elif coupon["status"] == "expiring":
        add("SF8", "warn",
            f"{label}: 쿠폰 {coupon['code']} 만료 임박 — {coupon['expiry_date']} · D-{coupon['d_day']}",
            code=coupon["code"])
    if coupon["code_status"] == "reported":
        add("SF13", "info",
            f"{label}: 쿠폰 {coupon['code']} 은 s=reported(제보·미확인) — 공식 확인 전까지 '미검증' 분류 유지",
            code=coupon["code"])

    distinct_dates = sorted({ev["date"] for ev in evidence})
    if len(distinct_dates) > 1:
        detail = ", ".join(f"{ev['kind']}={ev['date']}({ev['source']})" for ev in evidence)
        add("SF10", "warn", f"{label}: 확인일 근거가 서로 다릅니다 — {detail}")

    hub_result = {
        "slug": slug,
        "label": label,
        "hub_path": cfg["hub"],
        "hub_exists": hub_path.is_file(),
        "checked_at": checked_date.isoformat() if checked_date else None,
        "checked_at_status": checked_at_status,
        "checked_at_source": primary_ev["source"] if primary_ev else None,
        "age_days": age_days,
        "stale_after_days": stale_after,
        "remaining_days": remaining_days,
        "state": state,
        "stale": state == "stale",
        "due_soon": state == "due_soon",
        "official_source_url": official_source_url,
        "official_source_url_status": official_status,
        "official_source": official_source,
        "official_source_urls": official_urls,
        "coupon_expiry": coupon["expiry_date"],
        "coupon_expiry_status": coupon_expiry_status,
        "coupon_d_day": coupon["d_day"],
        "coupon_status": coupon["status"],
        "coupon": coupon,
        "date_evidence": evidence,
        "fields": {
            "checked_at": {
                "value": checked_date.isoformat() if checked_date else None,
                "status": checked_at_status,
                "source": primary_ev["source"] if primary_ev else None,
            },
            "official_source_url": {
                "value": official_source_url,
                "status": official_status,
                "source": official_source["source"] if official_source else None,
            },
            "coupon_expiry": {
                "value": coupon["expiry_date"],
                "status": coupon_expiry_status,
                "source": coupon["source"],
                "d_day": coupon["d_day"],
                "coupon_status": coupon["status"],
            },
        },
        "findings": findings,
    }
    return hub_result


def evaluate(root: pathlib.Path, as_of: datetime) -> dict:
    as_of = as_of.astimezone(KST)
    as_of_date = as_of.date()
    shared, shared_err = load_shared(root)

    subhubs = [collect_hub(root, cfg, as_of_date, shared, shared_err) for cfg in SUBHUBS]
    findings: list[dict] = []
    for hub in subhubs:
        findings.extend(hub["findings"])

    states = {"fresh": 0, "due_soon": 0, "stale": 0, "future": 0, "unverified": 0}
    for hub in subhubs:
        states[hub["state"]] = states.get(hub["state"], 0) + 1

    coupon_counts = {"ok": 0, "expiring": 0, "expired": 0, "unverified": 0}
    for hub in subhubs:
        coupon_counts[hub["coupon_status"]] = coupon_counts.get(hub["coupon_status"], 0) + 1

    verified_fields = 0
    unverified_fields = 0
    for hub in subhubs:
        for field in hub["fields"].values():
            if field["status"] == "verified":
                verified_fields += 1
            else:
                unverified_fields += 1

    errors = sum(1 for f in findings if f["level"] == "error")
    warnings = sum(1 for f in findings if f["level"] == "warn")
    ok = errors == 0 and warnings == 0

    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "as_of": as_of_date.isoformat(),
        "as_of_kst": as_of.isoformat(timespec="seconds"),
        "thresholds": {
            "stale_after_days": DEFAULT_STALE_DAYS,
            "warn_within_days": DEFAULT_WARN_WITHIN,
            "coupon_expiring_days": COUPON_EXPIRING_DAYS,
        },
        "sources_read": [
            "site/extra/pokemon/index.html",
            "site/extra/arc-raiders/index.html",
            "site/extra/ananta/index.html",
            APPS_JSON,
            PIPELINE_JSON,
            "data/games/arc-raiders/loadout-compare-v2.json",
            "data/games/ananta/*.json",
            SHARED_DATA_JS,
        ],
        "shared_data": {
            "path": SHARED_DATA_JS,
            "loaded": shared is not None,
            "verified_at": (shared or {}).get("verified_at") if shared else None,
            "error": shared_err,
        },
        "subhubs": subhubs,
        "findings": findings,
        "summary": {
            "total": len(subhubs),
            "states": states,
            "coupons": coupon_counts,
            "verified_fields": verified_fields,
            "unverified_fields": unverified_fields,
            "errors": errors,
            "warnings": warnings,
            "infos": sum(1 for f in findings if f["level"] == "info"),
            "ok": ok,
        },
        "ok": ok,
    }


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def _v(value) -> str:
    return "—" if value is None else str(value)


def _dday(value) -> str:
    if value is None:
        return "—"
    return f"D-{value}" if value >= 0 else f"D+{abs(value)}"


def render_text(report: dict) -> str:
    lines = [
        f"[{TASK}] 서브 허브 신선도 점검 — 기준일 {report['as_of']} KST",
        f"  상태: {'OK' if report['ok'] else '주의'} · 오류 {report['summary']['errors']}"
        f" · 경고 {report['summary']['warnings']} · 참고 {report['summary']['infos']}",
    ]
    for hub in report["subhubs"]:
        coupon_bit = (
            f"쿠폰 {hub['coupon']['code']} 만료 {hub['coupon_expiry']} ({_dday(hub['coupon_d_day'])}, {hub['coupon_status']})"
            if hub["coupon_expiry"] else f"쿠폰 만료일 미확인({hub['coupon_status']})"
        )
        lines.append(
            f"  - {hub['label']} ({hub['slug']}): 확인일 {_v(hub['checked_at'])}"
            f" · 경과 {_v(hub['age_days'])}일 / {hub['stale_after_days']}일 → {hub['state']}"
            f" · 공식 출처 {_v(hub['official_source_url'])} · {coupon_bit}"
        )
    if report["findings"]:
        lines.append("발견:")
        for f in report["findings"]:
            lines.append(f"  - [{f['level']}] {f['rule']} {f['message']}")
    return "\n".join(lines) + "\n"


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"# 서브 허브 신선도 점검 — 포켓몬 챔피언스 · 아크 레이더스 · ANANTA",
        "",
        f"- **기준일**: {report['as_of']} (KST) · **스키마**: `{report['schema']}` v{report['schema_version']}",
        f"- **판정**: {'OK' if report['ok'] else '주의'} — 오류 {s['errors']} · 경고 {s['warnings']} · 참고 {s['infos']}",
        f"- **임계**: 데이터 확인일 {DEFAULT_STALE_DAYS}일(stale) · 경계 {DEFAULT_WARN_WITHIN}일 전(due_soon) · 쿠폰 만료 임박 D-{COUPON_EXPIRING_DAYS}",
        f"- **쿠폰 SSOT**: `{SHARED_DATA_JS}` (verified_at {_v(report['shared_data'].get('verified_at'))})",
        "",
        "| 서브 허브 | 데이터 확인일 | 경과 / 임계 | 상태 | 공식 출처 URL | 쿠폰 만료일 | D-day | 쿠폰 상태 |",
        "|---|---:|---:|---|---|---|---:|---|",
    ]
    for hub in report["subhubs"]:
        lines.append(
            f"| {hub['label']} (`{hub['slug']}`) | {_v(hub['checked_at'])} | "
            f"{_v(hub['age_days'])} / {hub['stale_after_days']}일 | **{hub['state']}** | "
            f"{_v(hub['official_source_url'])} | {_v(hub['coupon_expiry'])} | "
            f"{_dday(hub['coupon_d_day'])} | {hub['coupon_status']} |"
        )
    lines.append("")
    lines.append("## 항목별 근거")
    for hub in report["subhubs"]:
        lines.append("")
        lines.append(f"### {hub['label']} (`{hub['slug']}`)")
        lines.append(f"- 허브 HTML: `{hub['hub_path']}` ({'존재' if hub['hub_exists'] else '없음'})")
        f_checked = hub["fields"]["checked_at"]
        lines.append(
            f"- 데이터 확인일: `{_v(f_checked['value'])}` · status `{f_checked['status']}` · 근거 `{_v(f_checked['source'])}`"
        )
        f_official = hub["fields"]["official_source_url"]
        lines.append(
            f"- 공식 출처 URL: {_v(f_official['value'])} · status `{f_official['status']}` · 근거 `{_v(f_official['source'])}`"
        )
        f_coupon = hub["fields"]["coupon_expiry"]
        lines.append(
            f"- 쿠폰 만료일: `{_v(f_coupon['value'])}` · D-day `{_dday(f_coupon['d_day'])}`"
            f" · status `{f_coupon['status']}` · 쿠폰 상태 `{f_coupon['coupon_status']}`"
            + (f" · 코드 `{hub['coupon']['code']}` ({hub['coupon']['code_status']})" if hub["coupon"].get("code") else "")
            + (f" · 근거 `{_v(f_coupon['source'])}`")
        )
        if hub["date_evidence"]:
            lines.append("- 확인일 근거 목록:")
            for ev in hub["date_evidence"]:
                lines.append(f"  - `{ev['date']}` ← `{ev['source']}` ({ev['raw']})")
        if hub["coupon"].get("reason"):
            lines.append(f"- 쿠폰 미확인 사유: {hub['coupon']['reason']}")
    if report["findings"]:
        lines.append("")
        lines.append("## 발견 사항")
        for f in report["findings"]:
            lines.append(f"- **[{f['level']}] {f['rule']}** {f['message']}")
    else:
        lines.append("")
        lines.append("## 발견 사항")
        lines.append("- 없음 (모든 항목 verified · 신선 · 쿠폰 만료 임박 아님)")
    lines.append("")
    lines.append("> 값이 없는 항목은 추측하지 않고 `null` + `status: \"unverified\"` 로 표기했습니다.")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="181-A 서브 허브 3종(포켓몬·아크 레이더스·ANANTA) 신선도 · 공식 출처 · 쿠폰 D-day 점검"
    )
    fmt = ap.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="표준출력에 JSON 하나만 출력")
    fmt.add_argument("--markdown", action="store_true", help="표준출력에 마크다운 리포트 출력")
    ap.add_argument("--as-of", default=None, help="기준일 YYYY-MM-DD[ HH:MM] (KST). 생략 시 지금")
    ap.add_argument("--strict", action="store_true",
                    help="오류/경고(미확인 항목 · stale/due_soon · 쿠폰 임박·만료 · 근거 충돌)가 있으면 종료 코드 2")
    ap.add_argument("--root", default=None, help="저장소 루트 대신 읽을 디렉터리 (테스트용)")
    args = ap.parse_args(argv)

    try:
        as_of = parse_as_of(args.as_of)
    except ValueError as exc:
        print(f"[181a] --as-of 형식 오류: {exc}", file=sys.stderr)
        return 2
    root = pathlib.Path(args.root).resolve() if args.root else ROOT
    if not root.is_dir():
        print(f"[181a] --root 디렉터리 없음: {root}", file=sys.stderr)
        return 2

    report = evaluate(root, as_of)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.markdown:
        print(render_markdown(report), end="")
    else:
        print(render_text(report), end="")

    if args.strict and not report["ok"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
