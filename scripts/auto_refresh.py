#!/usr/bin/env python3
"""NEXA 데이터 자동 갱신 파이프라인 (048).

매일 GitHub Actions(.github/workflows/auto-refresh.yml)가 실행합니다.

자동으로 고치는 것 (안전한 것만):
  1. 쿠폰 만료 강등 — site/static/js/nexa-shared-data.js 의 ACTIVE 중
     expireAt/expireDate 가 지난 코드를 EXPIRED 로 이동 (s:"dead").
     화면 판정은 원래 런타임(classifyCodeStatus)이 하지만, 데이터 파일도
     정리해 두면 카운트·검색·정적 문구가 어긋나지 않습니다.

감지만 하고 보고하는 것 (반자동 — 사람이 확인 후 갱신):
  2. 패치 버전 감지 — Riot Data Dragon versions.json, Steam 뉴스(ARC/STS2 등)
     제목의 버전 표기를 data/i18n.json 의 hub.*.release 라벨과 비교.
     라벨만 올리고 데이터(티어표 등)를 안 바꾸면 거짓 표기가 되므로
     자동 수정하지 않고 PR 본문/보고서에 "갱신 필요"로 올립니다.
     data/auto-sources.json 의 http_version_sources 로 임의의 공개
     텍스트/JSON 소스(URL+정규식)도 같은 방식으로 비교할 수 있습니다.
  3. 신선도 경고 (060-C, 061-C 표면화 보강) — 쿠폰 만료 임박(7일 이내,
     48시간 이내는 긴급), 쿠폰 데이터셋 점검일(VERIFIED_DATE)·캘린더 일정
     checked 가 기준 일수를 넘긴 경우, 허브 <title> 버전과 홈 라벨 버전이
     어느 방향으로든 어긋난 경우, 만료된 코드가 가이드·허브 본문에 아직
     남아 있는 경우를 보고서에 올립니다. 자동 수정은 하지 않습니다.
     경고·조치 필요 패치 감지는 안정 키(fingerprint)로 묶여
     NEEDS_REVIEW=1 로 표면화됩니다 — 워크플로가 이를 PR로 올리는 설계는
     docs/auto-refresh-needs-review-pr.md 참조 (워크플로 파일은 별도 승인).

원칙:
  - 네트워크 실패 시 해당 소스만 건너뛰고 나머지는 계속 (전체를 깨지 않음).
  - 변경이 없으면 파일을 건드리지 않음 (불필요한 PR 방지).
  - --dry-run: 쓰지 않고 무엇이 바뀔지만 출력.
  - --fixture-dir: 테스트용 오프라인 응답 디렉터리 (ddragon-versions.json,
    steam-<appid>.json). 네트워크를 타지 않습니다.
  - 종료 코드: 0=정상(변경 유무 무관), 2=쿠폰 데이터 파싱 실패 등 치명 오류.
  - 보고서: reports/auto-refresh.md (변경 diff 요약 + 감지 결과).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
I18N = ROOT / "data" / "i18n.json"
SOURCES = ROOT / "data" / "auto-sources.json"
APPS = ROOT / "data" / "apps.json"
REPORT = ROOT / "reports" / "auto-refresh.md"
KST = timezone(timedelta(hours=9))
USER_AGENT = "nexa-auto-refresh/1.0 (+https://goldmir-95.github.io/)"


def log(msg: str) -> None:
    print(f"[auto-refresh] {msg}")


def http_get_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


# --------------------------------------------------------------------------- #
# 1. 쿠폰 만료 강등
# --------------------------------------------------------------------------- #
ENTRY_RE = re.compile(r'^(\s*)(\{.*\}),?\s*$')


def parse_entries(lines: list[str], start_marker: str) -> tuple[int, int, list[dict]]:
    """`var ACTIVE = [` 다음 줄부터 `];` 전까지의 한 줄 JSON 항목들을 파싱."""
    start = next(i for i, l in enumerate(lines) if start_marker in l)
    entries, i = [], start + 1
    while i < len(lines) and lines[i].strip() != "];":
        m = ENTRY_RE.match(lines[i])
        if m:
            entries.append(json.loads(m.group(2)))
        i += 1
    return start, i, entries  # i = `];` 줄 인덱스


def is_expired(entry: dict, now: datetime) -> bool:
    expire_at = entry.get("expireAt") or ""
    expire_date = entry.get("expireDate") or ""
    if expire_at:
        try:
            dt = datetime.fromisoformat(expire_at)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KST)
            return dt <= now
        except ValueError:
            return False
    if expire_date:
        try:
            d = datetime.fromisoformat(expire_date).replace(tzinfo=KST)
            # 날짜만 있는 만료일은 그날 23:59:59 KST까지 유효로 본다.
            return d + timedelta(days=1) <= now
        except ValueError:
            return False
    return False


def demote_expired_coupons(text: str, now: datetime) -> tuple[str, list[dict]]:
    lines = text.split("\n")
    a_start, a_end, active = parse_entries(lines, "var ACTIVE = [")
    e_start, e_end, expired = parse_entries(lines, "var EXPIRED = [")
    moving_idx = {i for i, e in enumerate(active) if is_expired(e, now)}
    moving = [active[i] for i in sorted(moving_idx)]
    if not moving:
        return text, []
    # dict 동등성으로 거르면 내용이 같은 중복 항목까지 사라지므로 인덱스로 거른다.
    stay = [e for i, e in enumerate(active) if i not in moving_idx]
    today = now.strftime("%Y-%m-%d")
    for e in moving:
        e["s"] = "dead"
        e.pop("verify", None)
        e.pop("report", None)
        note = e.get("note", "")
        e["note"] = (note + f" · {today} 자동 강등(만료일 경과)").strip(" ·")
    new_expired = moving + expired

    def render(entries: list[dict]) -> list[str]:
        out = []
        for idx, e in enumerate(entries):
            comma = "," if idx < len(entries) - 1 else ""
            out.append("    " + json.dumps(e, ensure_ascii=False) + comma)
        return out

    # 뒤쪽(EXPIRED)부터 교체해야 앞쪽 인덱스가 안 밀린다.
    lines[e_start + 1:e_end] = render(new_expired)
    lines[a_start + 1:a_end] = render(stay)
    return "\n".join(lines), moving


# --------------------------------------------------------------------------- #
# 2. 패치 버전 감지 (반자동)
# --------------------------------------------------------------------------- #
def current_labels() -> dict[str, str]:
    data = json.loads(I18N.read_text(encoding="utf-8"))
    strings = data.get("strings", {})
    labels = {}
    for key, val in strings.items():
        m = re.match(r"hub\.([\w-]+)\.release$", key)
        if m and isinstance(val, dict):
            labels[m.group(1)] = val.get("ko", "")
    return labels


def detect_ddragon(fixture_dir: Path | None) -> dict | None:
    try:
        if fixture_dir:
            versions = json.loads((fixture_dir / "ddragon-versions.json")
                                  .read_text(encoding="utf-8"))
        else:
            versions = http_get_json(
                "https://ddragon.leagueoflegends.com/api/versions.json")
        return {"latest": versions[0]} if versions else None
    except Exception as exc:  # 네트워크 실패는 전체를 깨지 않는다
        log(f"Data Dragon 조회 실패(건너뜀): {exc}")
        return None


def detect_steam(appid: int, fixture_dir: Path | None) -> list[dict]:
    try:
        if fixture_dir:
            data = json.loads((fixture_dir / f"steam-{appid}.json")
                              .read_text(encoding="utf-8"))
        else:
            data = http_get_json(
                "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
                f"?appid={appid}&count=5&maxlength=300&format=json"
                "&feeds=steam_community_announcements")
        return data.get("appnews", {}).get("newsitems", [])
    except Exception as exc:
        log(f"Steam 뉴스 조회 실패 appid={appid}(건너뜀): {exc}")
        return []


VERSION_RE = re.compile(r"(?:v(?:ersion)?\.?\s*)?(\d+\.\d+(?:\.\d+)?)", re.I)


def _updated_hint(slug: str) -> str:
    """data/apps.json 의 현재 updated 표기를 붙여 갱신 후보 판단을 돕는다."""
    try:
        apps = json.loads(APPS.read_text(encoding="utf-8")).get("apps", {})
        updated = str((apps.get(slug) or {}).get("updated") or "")
    except (OSError, ValueError):
        updated = ""
    return f" (현재 data/apps.json updated {updated or '없음'})"


def patch_scan_detailed(
        labels: dict[str, str],
        fixture_dir: Path | None) -> tuple[list[str], list[dict], list[dict]]:
    """(전체 감지 문장, 조치 필요 항목, updated 갱신 후보).

    · 조치 필요 항목만 NEEDS_REVIEW 를 켠다 — 날짜·남은 기간 같은 휘발성 값
      없이 slug+버전으로 만든 안정 키를 가진다(061-C).
    · 공식 뉴스/버전 소스가 확인됐는데 패치 변동이 없으면 `data/apps.json`
      `updated` 갱신 후보(info)로 남긴다. 21일 경과로 CI 가 갑자기 깨지기
      전에 공식 확인 근거로 갱신할 수 있게 하려는 것이다(CI 비차단).
    """
    notes: list[str] = []
    actionable: list[dict] = []
    candidates: list[dict] = []

    def act(key: str, msg: str) -> None:
        notes.append(msg)
        actionable.append({"level": "warn", "category": "patch",
                           "key": key, "message": msg})

    def candidate(slug: str, source: str, observed: str, msg: str) -> None:
        candidates.append({"level": "info", "category": "updated-candidate",
                           "key": f"updated-candidate:{slug}", "slug": slug,
                           "source": source, "observed": observed,
                           "message": msg})

    cfg = {}
    if SOURCES.exists():
        cfg = json.loads(SOURCES.read_text(encoding="utf-8"))

    dd = detect_ddragon(fixture_dir)
    if dd:
        # Data Dragon 16.24.1 ↔ 사이트 표기 26.24 (연도 오프셋 +10, 마이너 동일)
        m = re.match(r"(\d+)\.(\d+)", dd["latest"])
        if m:
            site_patch = f"{int(m.group(1)) + 10}.{m.group(2)}"
            label = labels.get("lol", "")
            if site_patch not in label:
                act(f"patch:lol:{site_patch}",
                    f"LoL/TFT: Data Dragon 최신 {dd['latest']}"
                    f"(사이트 표기 환산 {site_patch}) vs 현재 라벨 "
                    f"\"{label}\" — 패치 데이터 갱신 필요 여부 확인")
            else:
                notes.append(f"LoL: Data Dragon {dd['latest']} = 현재 라벨 일치")
                candidate("lol", "datadragon", dd["latest"],
                          f"lol: Data Dragon {dd['latest']} = 현재 라벨 일치"
                          " — 공식 소스 확인·패치 변동 없음 → data/apps.json"
                          f" updated 갱신 후보{_updated_hint('lol')}")

    for game in cfg.get("steam_games", []):
        items = detect_steam(game["appid"], fixture_dir)
        label = labels.get(game["slug"], "")
        # 제3자 전재(external)는 제외 — 공식 게시만 본다 (BUGS B-6 교훈)
        items = [i for i in items
                 if i.get("feedlabel") in ("Community Announcements",
                                           "Steam Announcements",
                                           "Product Updates")]
        label_vers = [tuple(int(x) for x in m.split("."))
                      for m in VERSION_RE.findall(label)]
        label_ver = max(label_vers) if label_vers else ()
        for item in items[:5]:
            vm = VERSION_RE.search(item.get("title", ""))
            ver = tuple(int(x) for x in vm.group(1).split(".")) if vm else ()
            if vm and ver > label_ver:
                act(f"patch:{game['slug']}:{vm.group(1)}",
                    f"{game['slug']}: Steam 뉴스 \"{item.get('title','')}\""
                    f" 버전 {vm.group(1)} vs 현재 라벨 \"{label}\""
                    f" — {item.get('url','')}")
                break
        else:
            if items:
                title = items[0].get("title", "")
                notes.append(f"{game['slug']}: Steam 최신 뉴스에 새 버전 표기 없음"
                             f" (\"{title}\")")
                candidate(game["slug"], "steam", title,
                          f"{game['slug']}: Steam 공식 뉴스 \"{title}\" 확인"
                          " — 패치 변동 없음 → data/apps.json updated 갱신 후보"
                          + _updated_hint(game["slug"]))

    for src in cfg.get("http_version_sources", []):
        ver = detect_http_version(src, fixture_dir)
        if not ver:
            continue
        label = labels.get(src["slug"], "")
        if _ver_tuple(ver) > max(
                (_ver_tuple(v) for v in VERSION_RE.findall(label)),
                default=()):
            act(f"patch:{src['slug']}:{ver}",
                f"{src['slug']}: 공개 소스 버전 {ver} vs 현재 라벨"
                f" \"{label}\" — 패치 데이터 갱신 필요 여부 확인"
                f" ({src.get('url','')})")
        else:
            notes.append(f"{src['slug']}: 공개 소스 {ver} = 현재 라벨 일치")
            candidate(src["slug"], "http", ver,
                      f"{src['slug']}: 공개 소스 {ver} = 현재 라벨 일치"
                      " — 패치 변동 없음 → data/apps.json updated 갱신 후보"
                      + _updated_hint(src["slug"]))
    return notes, actionable, candidates


def patch_detections_detailed(
        labels: dict[str, str],
        fixture_dir: Path | None) -> tuple[list[str], list[dict]]:
    """하위 호환 2-튜플 래퍼(전체 감지 문장, 조치 필요 항목)."""
    notes, actionable, _ = patch_scan_detailed(labels, fixture_dir)
    return notes, actionable


def patch_detections(labels: dict[str, str], fixture_dir: Path | None) -> list[str]:
    return patch_detections_detailed(labels, fixture_dir)[0]


# --------------------------------------------------------------------------- #
# 3. 신선도 경고 (060-C)
# --------------------------------------------------------------------------- #
CALENDAR = ROOT / "site" / "extra" / "calendar" / "index.html"
EXTRA = ROOT / "site" / "extra"


def _expiry_dt(entry: dict) -> datetime | None:
    raw = entry.get("expireAt") or entry.get("expireDate") or ""
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    if "T" not in raw:  # 날짜만: 그날 끝까지 유효
        dt += timedelta(days=1)
    return dt


def _warn(level: str, category: str, key: str, message: str) -> dict:
    return {"level": level, "category": category, "key": key,
            "message": message}


def _remaining(dt: datetime, now: datetime) -> str:
    """남은 시간 사람 표기. 기존 `(dt-now).days` 는 13시간을 '0일'로 찍었다."""
    mins = max(0, int((dt - now).total_seconds()) // 60)
    if mins < 60:
        return f"{mins}분"
    hours, mins = divmod(mins, 60)
    if hours < 48:
        return f"{hours}시간" + (f" {mins}분" if mins else "")
    days, hours = divmod(hours, 24)
    return f"{days}일" + (f" {hours}시간" if hours else "")


_MENTION_CACHE: dict[str, str] | None = None


def code_mentions() -> dict[str, str]:
    """가이드 JSON·허브 HTML 본문에 리터럴로 박힌 코드 → 파일 목록.

    쿠폰 강등은 공유 데이터만 고친다. 가이드 본문("기한 전에 반드시
    넣으세요")은 만료 후에도 그대로 남으므로, 임박·만료 코드가 본문
    몇 곳에 있는지 경고에 함께 실어야 실제 수정 범위가 보인다.
    """
    global _MENTION_CACHE
    if _MENTION_CACHE is None:
        _MENTION_CACHE = {}
        files = sorted((ROOT / "data" / "guides").glob("*.json")) + \
            sorted(EXTRA.glob("*/index.html"))
        for f in files:
            try:
                _MENTION_CACHE[str(f.relative_to(ROOT))] = \
                    f.read_text(encoding="utf-8")
            except OSError:
                continue
    return _MENTION_CACHE


def _mention_note(code: str, index: dict[str, str] | None,
                  guides_only: bool = False) -> str:
    texts = index if index is not None else code_mentions()
    guides = [p for p, t in texts.items()
              if p.startswith("data/guides/") and code in t]
    # 허브 언급은 until 날짜가 붙은 구조화 코드 목록·과거 일정이 대부분이라
    # 만료 후 잔재 판정에서는 제외한다 (가이드 산문만 "사용 안내"로 본다).
    hubs = [] if guides_only else [p for p, t in texts.items()
            if p.startswith("site/extra/") and code in t]
    parts = ([f"가이드 {len(guides)}곳"] if guides else []) + \
        ([f"허브 {len(hubs)}곳"] if hubs else [])
    return f" · 본문 언급 {'·'.join(parts)} 동시 수정 필요" if parts else ""


def upcoming_expiry_detailed(text: str, now: datetime, days: int = 7,
                             mention_index: dict[str, str] | None = None
                             ) -> list[dict]:
    """ACTIVE 중 days일 이내 만료 예정. 48시간 이내는 urgent, 만료 순 정렬."""
    _, _, active = parse_entries(text.split("\n"), "var ACTIVE = [")
    dated = [(dt, e) for e in active if (dt := _expiry_dt(e))
             and now < dt <= now + timedelta(days=days)]
    out = []
    for dt, e in sorted(dated, key=lambda x: x[0]):
        code = e.get("code", "")
        level = "urgent" if dt - now <= timedelta(hours=48) else "warn"
        out.append(_warn(
            level, "expiry",
            f"expiry:{e.get('g','')}:{code}:{e.get('expireAt') or e.get('expireDate')}",
            f"{e.get('label','')} `{code}` "
            f"만료 {e.get('expireAt') or e.get('expireDate')} "
            f"({_remaining(dt, now)} 남음) — 후속 코드 확인 필요"
            + _mention_note(code, mention_index)))
    return out


def upcoming_expiry(text: str, now: datetime, days: int = 7) -> list[str]:
    return [w["message"] for w in upcoming_expiry_detailed(text, now, days)]


def _dated_mention(code: str, body: str, expiry: str) -> bool:
    """코드 언급 전부에 만료일이 함께 적혀 있으면 True (063-C).

    "SILVERPALACE1214(2026-12-22 00:59 KST까지)"처럼 기한이 병기된
    언급은 만료 후에도 스스로 낡음을 드러내므로 정리 경고 대상이 아니다.
    한 곳이라도 기한 없이 '사용하세요'로 남아 있으면 False.
    """
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", expiry or "")
    if not m or code not in body:
        return False
    y, mo, d = m.group(1), int(m.group(2)), int(m.group(3))
    date_re = re.compile(
        rf"{y}-{mo:02d}-{d:02d}|{mo:02d}-{d:02d}|{mo}월 {d}일|"
        rf"{d} Dec|December {d}|{mo} 月 {d} 日")
    for hit in re.finditer(re.escape(code), body):
        window = body[max(0, hit.start() - 160):hit.end() + 160]
        if not date_re.search(window):
            return False
    return True


def expired_mention_warnings(text: str, now: datetime, within_days: int = 14,
                             mention_index: dict[str, str] | None = None
                             ) -> list[dict]:
    """최근 만료된 코드가 가이드 본문에 기한 없이 '사용 가능'처럼 남은 경우.

    within_days 창을 두는 이유: 오래된 코드의 역사적 언급까지 매일
    경고하면 경고 자체가 무시된다. 창 안에서는 본문 정리를 요구한다.
    만료일이 병기된 언급(_dated_mention)은 경고하지 않는다.

    허브 본문은 런타임 강등 훅(data-coupon-card·data-until 등)이 있어
    제외하지만, 검색·공유용 메타 설명(description·og:description)은
    런타임이 고치지 못하는 정적 표면이라 기한 없는 코드 언급만 따로
    경고한다 (064-B: 실버 허브 메타의 SILVERPALACE1214가 그 사례).
    """
    _, _, expired = parse_entries(text.split("\n"), "var EXPIRED = [")
    texts = mention_index if mention_index is not None else code_mentions()
    out = []
    for e in expired:
        dt = _expiry_dt(e)
        if not dt or not (now - timedelta(days=within_days) < dt <= now):
            continue
        code = e.get("code", "")
        expiry = e.get("expireAt") or e.get("expireDate") or ""
        stale = [path for path, body in texts.items()
                 if path.startswith("data/guides/") and code in body
                 and not _dated_mention(code, body, expiry)]
        if stale:
            out.append(_warn(
                "warn", "guide-expired",
                f"guide-expired:{e.get('g','')}:{code}",
                f"{e.get('label','')} `{code}` 만료 {expiry} 경과 — "
                f"본문의 사용 안내 정리 필요 · 가이드 {len(stale)}곳"
                " 동시 수정 필요"))
        meta_stale = [path for path, body in texts.items()
                      if path.startswith("site/extra/")
                      and _bare_meta_mention(code, body, expiry)]
        if meta_stale:
            out.append(_warn(
                "warn", "hub-meta-expired",
                f"hub-meta-expired:{e.get('g','')}:{code}",
                f"{e.get('label','')} `{code}` 만료 {expiry} 경과 — "
                f"허브 메타 설명의 기한 없는 언급 정리 필요 · "
                f"허브 {len(meta_stale)}곳 동시 수정 필요"))
    return out


_META_DESC_RE = re.compile(
    r'<meta[^>]+(?:name|property)="(?:description|og:description|'
    r'twitter:description)"[^>]*>', re.I)
_META_CONTENT_RE = re.compile(r'content="([^"]*)"', re.I)


def _bare_meta_mention(code: str, body: str, expiry: str) -> bool:
    """메타 설명에 코드가 기한 병기 없이 있으면 True (064-B)."""
    for tag in _META_DESC_RE.findall(body):
        m = _META_CONTENT_RE.search(tag)
        if m and code in m.group(1) and \
                not _dated_mention(code, m.group(1), expiry):
            return True
    return False


def _ver_tuple(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in s.split("."))


def freshness_warnings_detailed(text: str, labels: dict[str, str],
                                now: datetime) -> list[dict]:
    warns: list[dict] = []
    m = re.search(r'VERIFIED_DATE = "(\d{4}-\d{2}-\d{2})"', text)
    if not m:
        # 점검일 표기가 사라지면 조용히 통과하던 구멍 (061-C)
        warns.append(_warn("warn", "verified", "verified:missing",
                           "쿠폰 데이터셋 점검일(VERIFIED_DATE) 표기 없음"
                           " — 신선도 판정 불가, 표기 복구 필요"))
    else:
        age = (now.date() - datetime.fromisoformat(m.group(1)).date()).days
        if age < 0:
            warns.append(_warn("warn", "verified", f"verified:future:{m.group(1)}",
                               f"쿠폰 데이터셋 점검일 {m.group(1)} 이 미래"
                               " — 오기 여부 확인 필요"))
        elif age > 3:
            warns.append(_warn("warn", "verified", f"verified:{m.group(1)}",
                               f"쿠폰 데이터셋 점검일 {m.group(1)} — {age}일 경과"
                               " (기준 3일) 재점검 필요"))
    if not CALENDAR.exists():
        warns.append(_warn("warn", "calendar", "calendar:missing",
                           "캘린더 파일 없음 — 일정 checked 판정 불가"))
    else:
        checked = re.findall(r'checked: "(\d{4}-\d{2}-\d{2})',
                             CALENDAR.read_text(encoding="utf-8"))
        if not checked:
            warns.append(_warn("warn", "calendar", "calendar:no-checked",
                               "캘린더 일정 checked 표기 없음"
                               " — 신선도 판정 불가"))
        stale = [c for c in checked
                 if (now.date() - datetime.fromisoformat(c).date()).days > 7]
        if stale:
            warns.append(_warn(
                "warn", "calendar", f"calendar:{min(stale)}:{len(stale)}",
                f"캘린더 일정 checked 7일 초과 {len(stale)}건"
                f" (가장 오래된 {min(stale)}) 재확인 필요"))
    # 허브 제목 버전 ≠ 홈 라벨 버전이면 어느 쪽이든 낡은 것.
    # 제목>라벨(원신 7.3/7.2 사례)만 보던 것을 양방향으로 (061-C).
    for slug, label in sorted(labels.items()):
        hub = EXTRA / slug / "index.html"
        if not hub.exists():
            continue
        tm = re.search(r"<title>([^<]*)</title>",
                       hub.read_text(encoding="utf-8"))
        if not tm:
            continue
        title_vers = [_ver_tuple(v) for v in VERSION_RE.findall(tm.group(1))]
        label_vers = [_ver_tuple(v) for v in VERSION_RE.findall(label)]
        if not (title_vers and label_vers):
            continue
        tv, lv = max(title_vers), max(label_vers)
        if tv != lv:
            side = "라벨" if tv > lv else "허브 제목"
            warns.append(_warn(
                "warn", "label",
                f"label:{slug}:{'.'.join(map(str, tv))}:{'.'.join(map(str, lv))}",
                f"{slug}: 허브 제목 버전 {'.'.join(map(str, tv))}"
                f" ≠ 홈 라벨 \"{label}\" — {side} 갱신 필요"))
    return warns


def freshness_warnings(text: str, labels: dict[str, str],
                       now: datetime) -> list[str]:
    return [w["message"]
            for w in freshness_warnings_detailed(text, labels, now)]


def hub_updated_warnings(now: datetime, apps_path: Path = APPS,
                         max_age_days: int = 21) -> list[dict]:
    """072-F: 허브 갱신일(data/apps.json updated) 방치 경고.

    이 날짜가 sitemap lastmod·JSON-LD dateModified·화면 갱신일의
    단일 재료라, 오래되면 신선도 신호 전체가 낡습니다. check_build
    065-G 가 빌드 때만 21일 기준으로 경고하던 것을 매일 도는
    auto_refresh 에서도 감지합니다(자동 수정은 하지 않음).
    """
    try:
        data = json.loads(apps_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [_warn("warn", "hub-updated", "hub-updated:unreadable",
                      "data/apps.json 을 읽지 못해 허브 갱신일 판정 불가")]
    apps = data.get("apps") if isinstance(data, dict) else None
    if not isinstance(apps, dict):
        return [_warn("warn", "hub-updated", "hub-updated:unreadable",
                      "data/apps.json apps 구조가 달라 허브 갱신일 판정 불가")]
    warns: list[dict] = []
    for slug, meta in sorted(apps.items()):
        updated = str((meta or {}).get("updated") or "")[:10]
        try:
            age = (now.date() - datetime.fromisoformat(updated).date()).days
        except ValueError:
            warns.append(_warn(
                "warn", "hub-updated", f"hub-updated:{slug}:missing",
                f"{slug}: 허브 갱신일(updated) 없음/형식 오류"
                " — sitemap·dateModified 재료 복구 필요"))
            continue
        if age < 0:
            warns.append(_warn(
                "warn", "hub-updated", f"hub-updated:{slug}:future:{updated}",
                f"{slug}: 허브 갱신일 {updated} 이 미래 — 오기 여부 확인 필요"))
        elif age > max_age_days:
            warns.append(_warn(
                "warn", "hub-updated", f"hub-updated:{slug}:{updated}",
                f"{slug}: 허브 갱신일 {updated} — {age}일 경과"
                f" (기준 {max_age_days}일) 데이터 재확인 후 updated 갱신 필요"))
        elif max_age_days - 3 <= age < max_age_days:
            # D-3 사전 예고: 18~20일 경과(info) — 21일 초과 CI 경고 전에
            # 공식 뉴스 확인으로 updated 를 갱신할 수 있게 미리 알린다(비차단).
            days_left = max_age_days - age
            warns.append(_warn(
                "info", "hub-updated-pre", f"hub-updated-pre:{slug}:{updated}",
                f"{slug}: 허브 갱신일 {updated} — {age}일 경과"
                f" (기준 {max_age_days}일 · D-{days_left} 사전 예고) "
                "공식 뉴스로 최신 확인되면 updated 갱신 권장(CI 비차단)"))
    return warns


def collect_warnings(text: str, labels: dict[str, str], now: datetime,
                     expiry_days: int = 7) -> list[dict]:
    """긴급 먼저, 그다음 경고, 마지막 정보(info) 순서의 전체 신선도 경고."""
    warns = upcoming_expiry_detailed(text, now, expiry_days) + \
        expired_mention_warnings(text, now) + \
        freshness_warnings_detailed(text, labels, now) + \
        hub_updated_warnings(now)
    order = {"urgent": 0, "warn": 1, "info": 2}
    return sorted(warns, key=lambda w: order.get(w.get("level"), 1))


def fingerprint(items: list[dict]) -> str:
    """경고·조치 항목 집합의 안정 지문. 같은 문제면 날짜가 바뀌어도 동일.

    워크플로가 '이미 같은 내용의 검토 PR이 열려 있는가'를 판정하는 키.
    남은 시간·경과 일수 같은 휘발성 값은 키에 넣지 않는다.
    """
    if not items:
        return "none"
    keys = "\n".join(sorted(w["key"] for w in items))
    return hashlib.sha256(keys.encode("utf-8")).hexdigest()[:12]


def needs_review(warnings: list[dict], actionable: list[dict]) -> bool:
    """조치 필요 패치 또는 info 가 아닌 경고만 검토 대상으로 본다.

    D-3 사전 예고(info)는 CI 비차단 — NEEDS_REVIEW·--strict 를 켜지 않는다.
    """
    return bool(actionable) or any(w.get("level") != "info" for w in warnings)


# 071-F: 보고서 첫 화면 요약 — 검토자가 섹션을 다 읽기 전에
# "자동으로 고쳐진 것 / 사람이 봐야 할 것" 건수를 한눈에 보게 합니다.
# 경고 message·key(fingerprint 재료)는 건드리지 않고 표시만 바꿉니다.
CATEGORY_LABELS = {
    "expiry": "쿠폰 만료 임박",
    "guide-expired": "가이드 본문 만료 코드 잔재",
    "hub-meta-expired": "허브 메타 만료 코드 잔재",
    "hub-updated": "허브 갱신일 방치",
    "hub-updated-pre": "허브 갱신일 D-3 사전 예고",
    "updated-candidate": "updated 갱신 후보",
    "verified": "쿠폰 점검일",
    "calendar": "캘린더 일정 점검일",
    "label": "버전 라벨 불일치",
    "patch": "패치 감지(조치 필요)",
}


def summary_counts(moved: list, warnings: list[dict],
                   actionable: list[dict]) -> dict:
    """기계·사람 공용 요약 건수 (071-F). 카테고리는 안정 키 순서 유지.

    info(D-3 사전 예고)는 CI 비차단이라 warnings 건수에 넣지 않는다.
    """
    blocking = [w for w in warnings if w.get("level") != "info"]
    by_category: dict[str, int] = {}
    for item in warnings + actionable:
        cat = str(item.get("category") or "기타")
        by_category[cat] = by_category.get(cat, 0) + 1
    return {
        "moved": len(moved),
        "actionable": len(actionable),
        "warnings": len(blocking),
        "urgent": sum(1 for w in warnings if w.get("level") == "urgent"),
        "by_category": dict(sorted(by_category.items())),
    }


def summary_lines(moved: list, warnings: list[dict],
                  actionable: list[dict]) -> list[str]:
    counts = summary_counts(moved, warnings, actionable)
    blocking = [w for w in warnings if w.get("level") != "info"]
    info_n = len(warnings) - len(blocking)
    status = ("확인 필요" if (blocking or actionable)
              else "이상 없음 — 조치 불필요")
    lines = ["## 한눈에 보기", "",
             f"- 상태: **{status}**",
             f"- 자동 수정(쿠폰 강등): {counts['moved']}건",
             f"- 조치 필요 패치 감지: {counts['actionable']}건",
             f"- 신선도 경고: {counts['warnings']}건"
             f" (긴급 {counts['urgent']}건)"]
    if info_n:
        lines.append(f"- D-3 사전 예고(정보 · CI 비차단): {info_n}건")
    if counts["by_category"]:
        detail = " · ".join(
            f"{CATEGORY_LABELS.get(cat, cat)} {n}건"
            for cat, n in counts["by_category"].items())
        lines.append(f"- 종류별: {detail}")
    lines.append("")
    return lines


def detect_http_version(src: dict, fixture_dir: Path | None) -> str | None:
    """auto-sources.json http_version_sources 항목 하나의 버전 문자열."""
    try:
        if fixture_dir:
            body = (fixture_dir / f"http-{src['slug']}.txt") \
                .read_text(encoding="utf-8")
        else:
            req = urllib.request.Request(
                src["url"], headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = resp.read().decode("utf-8", "replace")
        m = re.search(src["regex"], body)
        return m.group(1) if m else None
    except Exception as exc:
        log(f"HTTP 버전 소스 조회 실패 {src.get('slug')}(건너뜀): {exc}")
        return None


# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fixture-dir", type=Path)
    ap.add_argument("--now", help="테스트용 현재 시각 ISO (KST)")
    ap.add_argument("--expiry-days", type=int, default=7,
                    help="만료 임박 경고 창(일, 기본 7)")
    ap.add_argument("--json-out", type=Path,
                    help="기계 판독용 결과 JSON 경로 (--dry-run 이어도 씀)")
    ap.add_argument("--strict", action="store_true",
                    help="경고 또는 조치 필요 패치 감지가 있으면 종료 코드 3")
    args = ap.parse_args()

    now = (datetime.fromisoformat(args.now).replace(tzinfo=KST)
           if args.now else datetime.now(KST))

    text = SHARED.read_text(encoding="utf-8")
    try:
        new_text, moved = demote_expired_coupons(text, now)
    except Exception as exc:
        print(f"[auto-refresh] 쿠폰 데이터 파싱 실패, 중단: {exc}", file=sys.stderr)
        return 2

    labels = current_labels()
    detections, actionable, renewal_candidates = patch_scan_detailed(
        labels, args.fixture_dir)
    warnings = collect_warnings(new_text, labels, now, args.expiry_days)
    review = needs_review(warnings, actionable)
    urgent = sum(1 for w in warnings if w["level"] == "urgent")
    info_n = sum(1 for w in warnings if w.get("level") == "info")
    warning_n = len(warnings) - info_n
    fp = fingerprint(warnings + actionable)
    act_msgs = {a["message"] for a in actionable}

    lines = [f"# 자동 갱신 보고서 — {now.strftime('%Y-%m-%d %H:%M KST')}", "",
             f"<!-- nexa-auto-refresh fingerprint={fp} "
             f"needs_review={int(review)} urgent={urgent} -->", ""]
    lines += summary_lines(moved, warnings, actionable)
    lines.append("## 자동 수정 (쿠폰 만료 강등)")
    if moved:
        for e in moved:
            lines.append(f"- {e.get('label','')} `{e.get('code','')}`"
                         f" 만료 {e.get('expireAt') or e.get('expireDate')}"
                         " → EXPIRED 이동")
    else:
        lines.append("- 만료 경과 쿠폰 없음")
    lines += ["", "## 패치 감지 (반자동 — 확인 후 수동 갱신)"]
    lines += [f"- {'[조치 필요] ' if n in act_msgs else ''}{n}"
              for n in detections] or ["- 감지 결과 없음(소스 조회 실패 포함)"]
    lines += ["", "## apps.json updated 갱신 후보 (공식 뉴스 확인 · 패치 변동 없음)"]
    if renewal_candidates:
        lines += [f"- [후보] {c['message']}" for c in renewal_candidates]
    else:
        lines.append("- 후보 없음")
    lines += ["", "## 신선도 경고 (만료 임박·점검일 경과·라벨 불일치·본문 잔재)"]
    if warnings:
        # 071-F: 종류별 소제목으로 묶어 같은 종류를 한 번에 처리하게 합니다.
        seen_cats: list[str] = []
        for w in warnings:
            cat = str(w.get("category") or "기타")
            if cat not in seen_cats:
                seen_cats.append(cat)
        for cat in seen_cats:
            group = [w for w in warnings
                     if str(w.get("category") or "기타") == cat]
            lines.append(f"### {CATEGORY_LABELS.get(cat, cat)} ({len(group)}건)")
            level_label = {"urgent": "긴급", "warn": "경고", "info": "정보"}
            lines += [f"- [{level_label.get(w['level'], '경고')}] "
                      f"{w['message']}" for w in group]
    else:
        lines.append("- 경고 없음")
    if review:
        lines += ["", "## 다음 조치",
                  "- 위 [긴급]/[경고]/[조치 필요] 항목을 확인해 데이터·본문을"
                  " 갱신하거나, 확인만으로 충분하면 점검일(VERIFIED_DATE·"
                  "checked)을 갱신해 경고를 해소한다.",
                  "- 해소 전까지 같은 fingerprint 의 검토 PR은 새로 만들지"
                  " 않는다 (docs/auto-refresh-needs-review-pr.md)."]
    report = "\n".join(lines) + "\n"
    print(report)

    if not args.dry_run:
        if moved:
            SHARED.write_text(new_text, encoding="utf-8")
            log(f"쿠폰 {len(moved)}건 강등, {SHARED.name} 갱신")
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(report, encoding="utf-8")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps({
            "generated_at": now.isoformat(), "changed": bool(moved),
            "moved": [e.get("code", "") for e in moved],
            "needs_review": review, "urgent": urgent,
            "summary": summary_counts(moved, warnings, actionable),
            "fingerprint": fp, "warnings": warnings,
            "actionable": actionable, "detections": detections,
            "renewal_candidates": renewal_candidates,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 워크플로가 PR 필요 여부를 알 수 있게 기계 판독용 한 줄.
    # GITHUB_OUTPUT 이 있으면 grep 없이 바로 step output 으로도 내보낸다.
    print(f"CHANGED={'1' if moved else '0'} MOVED={len(moved)} "
          f"DETECTIONS={len(detections)} ACTIONABLE={len(actionable)} "
          f"WARNINGS={warning_n} URGENT={urgent} "
          f"NEEDS_REVIEW={'1' if review else '0'} FINGERPRINT={fp} "
          f"CANDIDATES={len(renewal_candidates)} INFO={info_n}")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"CHANGED={'1' if moved else '0'}\n"
                     f"NEEDS_REVIEW={'1' if review else '0'}\n"
                     f"URGENT={urgent}\nFINGERPRINT={fp}\n")
    return 3 if (args.strict and review) else 0


if __name__ == "__main__":
    raise SystemExit(main())
