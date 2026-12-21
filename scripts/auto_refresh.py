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
  3. 신선도 경고 (060-C) — 쿠폰 만료 임박(7일 이내), 쿠폰 데이터셋
     점검일(VERIFIED_DATE)·캘린더 일정 checked 가 기준 일수를 넘긴 경우,
     허브 <title> 버전이 홈 라벨보다 높은 경우(라벨만 낡은 경우)를
     보고서에 올립니다. 자동 수정은 하지 않습니다.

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
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
I18N = ROOT / "data" / "i18n.json"
SOURCES = ROOT / "data" / "auto-sources.json"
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


def patch_detections(labels: dict[str, str], fixture_dir: Path | None) -> list[str]:
    notes: list[str] = []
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
                notes.append(
                    f"LoL/TFT: Data Dragon 최신 {dd['latest']}"
                    f"(사이트 표기 환산 {site_patch}) vs 현재 라벨 "
                    f"\"{label}\" — 패치 데이터 갱신 필요 여부 확인")
            else:
                notes.append(f"LoL: Data Dragon {dd['latest']} = 현재 라벨 일치")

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
                notes.append(
                    f"{game['slug']}: Steam 뉴스 \"{item.get('title','')}\""
                    f" 버전 {vm.group(1)} vs 현재 라벨 \"{label}\""
                    f" — {item.get('url','')}")
                break
        else:
            if items:
                notes.append(f"{game['slug']}: Steam 최신 뉴스에 새 버전 표기 없음"
                             f" (\"{items[0].get('title','')}\")")

    for src in cfg.get("http_version_sources", []):
        ver = detect_http_version(src, fixture_dir)
        if not ver:
            continue
        label = labels.get(src["slug"], "")
        if _ver_tuple(ver) > max(
                (_ver_tuple(v) for v in VERSION_RE.findall(label)),
                default=()):
            notes.append(f"{src['slug']}: 공개 소스 버전 {ver} vs 현재 라벨"
                         f" \"{label}\" — 패치 데이터 갱신 필요 여부 확인"
                         f" ({src.get('url','')})")
        else:
            notes.append(f"{src['slug']}: 공개 소스 {ver} = 현재 라벨 일치")
    return notes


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


def upcoming_expiry(text: str, now: datetime, days: int = 7) -> list[str]:
    """ACTIVE 중 days일 이내 만료 예정 코드 (이미 지난 것은 강등 대상이라 제외)."""
    _, _, active = parse_entries(text.split("\n"), "var ACTIVE = [")
    out = []
    for e in active:
        dt = _expiry_dt(e)
        if dt and now < dt <= now + timedelta(days=days):
            out.append(f"{e.get('label','')} `{e.get('code','')}` "
                       f"만료 {e.get('expireAt') or e.get('expireDate')} "
                       f"({(dt - now).days}일 이내) — 후속 코드 확인 필요")
    return out


def _ver_tuple(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in s.split("."))


def freshness_warnings(text: str, labels: dict[str, str],
                       now: datetime) -> list[str]:
    warns: list[str] = []
    m = re.search(r'VERIFIED_DATE = "(\d{4}-\d{2}-\d{2})"', text)
    if m:
        age = (now.date() - datetime.fromisoformat(m.group(1)).date()).days
        if age > 3:
            warns.append(f"쿠폰 데이터셋 점검일 {m.group(1)} — {age}일 경과"
                         " (기준 3일) 재점검 필요")
    if CALENDAR.exists():
        checked = re.findall(r'checked: "(\d{4}-\d{2}-\d{2})',
                             CALENDAR.read_text(encoding="utf-8"))
        stale = [c for c in checked
                 if (now.date() - datetime.fromisoformat(c).date()).days > 7]
        if stale:
            warns.append(f"캘린더 일정 checked 7일 초과 {len(stale)}건"
                         f" (가장 오래된 {min(stale)}) 재확인 필요")
    # 허브 제목 버전 > 홈 라벨 버전이면 라벨만 낡은 것 (원신 7.3/7.2 사례)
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
        if title_vers and label_vers and max(title_vers) > max(label_vers):
            warns.append(
                f"{slug}: 허브 제목 버전 {'.'.join(map(str, max(title_vers)))}"
                f" > 홈 라벨 \"{label}\" — 라벨 갱신 필요")
    return warns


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
    ap.add_argument("--strict", action="store_true",
                    help="신선도 경고가 있으면 종료 코드 3")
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
    detections = patch_detections(labels, args.fixture_dir)
    warnings = upcoming_expiry(new_text, now) + \
        freshness_warnings(new_text, labels, now)

    lines = [f"# 자동 갱신 보고서 — {now.strftime('%Y-%m-%d %H:%M KST')}", ""]
    lines.append("## 자동 수정 (쿠폰 만료 강등)")
    if moved:
        for e in moved:
            lines.append(f"- {e.get('label','')} `{e.get('code','')}`"
                         f" 만료 {e.get('expireAt') or e.get('expireDate')}"
                         " → EXPIRED 이동")
    else:
        lines.append("- 만료 경과 쿠폰 없음")
    lines += ["", "## 패치 감지 (반자동 — 확인 후 수동 갱신)"]
    lines += [f"- {n}" for n in detections] or ["- 감지 결과 없음(소스 조회 실패 포함)"]
    lines += ["", "## 신선도 경고 (만료 임박·점검일 경과·라벨 불일치)"]
    lines += [f"- {n}" for n in warnings] or ["- 경고 없음"]
    report = "\n".join(lines) + "\n"
    print(report)

    if not args.dry_run:
        if moved:
            SHARED.write_text(new_text, encoding="utf-8")
            log(f"쿠폰 {len(moved)}건 강등, {SHARED.name} 갱신")
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(report, encoding="utf-8")
    # 워크플로가 PR 필요 여부를 알 수 있게 기계 판독용 한 줄
    print(f"CHANGED={'1' if moved else '0'} MOVED={len(moved)} "
          f"DETECTIONS={len(detections)} WARNINGS={len(warnings)} "
          f"NEEDS_REVIEW={'1' if warnings else '0'}")
    return 3 if (args.strict and warnings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
