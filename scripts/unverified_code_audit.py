#!/usr/bin/env python3
"""117-A — NEXA 리딤 코드 '미검증·출처 유형·만료 임박(D-7)·중복·상태 불일치' 점검 유틸.

    python3 scripts/unverified_code_audit.py --as-of 2026-12-25
    python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --json
    python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --md
    python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --strict

설계 원칙
  · SSOT 는 site/static/js/nexa-shared-data.js 의 ACTIVE · EXPIRED 배열 하나만 읽습니다(표준 라이브러리만 사용).
    PR #194(111-A)의 scripts/coupon_audit.py · coupon_pages.py 와 겹치지 않는 **별도 단독 파일**입니다.
  · 기본은 리포트 전용(항상 exit 0). `--strict` 도 **구조 오류(error)** 가 있을 때만 exit 2 입니다
    (중복 코드·출처 누락·만료 코드 활성 잔존·EXPIRED 인데 s != dead·허용되지 않는 상태값).
    날짜 의존 경고(미검증·D-7·보도 단독·상태 불일치)는 strict 에서도 실패로 바꾸지 않습니다.
  · 기준일은 `--as-of` 로 고정합니다(생략 시 지금 KST). 날짜만 지정하면 그 날 00:00 KST 기준입니다.
  · CI(check_build.py · workflow)는 이 스크립트를 호출하지 않습니다.

규칙
  U1  unverified_code            활성 코드가 s=reported 이고 사용 성공 제보(report=success)·verify 없음     warn
  U2  verifying_split            verify=true — 출처마다 사용 가능/만료 판정이 갈리는 코드              warn
  U3  official_source_missing    s=official 인데 출처가 공식 도메인이 아님                              warn
  U4  unofficial_source_only     s=reported 이고 출처가 보도(event)·커뮤니티(community) 단독            warn
  U5  expiring_d7                활성 코드 만료가 오늘부터 D-7 이내(지난 코드는 U7)                      info/warn(D-3 이하 warn)
  U6  duplicate_code             같은 게임+코드가 ACTIVE/EXPIRED 전체에서 2회 이상(대소문자·공백 무시)   error
  U7  expired_still_active       활성 목록 코드가 s=dead 이거나 만료일이 지남                          error
  U8  expired_bucket_not_dead    EXPIRED 목록 코드인데 s != dead                                       error
  U9  missing_source             src 가 없거나 http(s) URL 이 아님                                     error
  U10 status_conflict            verify 와 report=success 동시, s=official 인데 verify/report=success,
                                 알 수 없는 s 값(허용: official · reported · dead)                    warn/error
  U11 date_conflict              expireDate · ends · expireAt 의 날짜 부분이 서로 어긋남                 warn
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
KST = timezone(timedelta(hours=9))
D7 = 7
D3 = 3
ALLOWED_STATUS = {"official", "reported", "dead"}
LEVEL_ORDER = {"error": 0, "warn": 1, "info": 2}

# 공식 도메인: 게임사 공식 사이트·공식 운영 커뮤니티(HoYoLAB 은 호요버스 공식 커뮤니티)
OFFICIAL_HOST = re.compile(
    r"(^|\.)(elementagames\.com|hoyoverse\.com|hoyolab\.com|kurogames\.com|kurogames-global\.com|"
    r"pokemon-home\.com|pokemonkorea\.co\.kr|pokemon\.com|leagueoflegends\.com|riotgames\.com)$",
    re.I,
)
# 커뮤니티(사용자 게시판·위키): official 도 event 도 아닌 'community'
COMMUNITY_HOST = re.compile(
    r"(^|\.)(reddit\.com|ruliweb\.com|dcinside\.com|naver\.com|discord\.com|discord\.gg|"
    r"wikiwiki\.jp|fandom\.com|teapaw\.net|teapawt\.net|inven\.co\.kr|arca\.live)$",
    re.I,
)


# --------------------------------------------------------------------------- #
# 시각·날짜
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO 문자열 → KST aware datetime. 생략 시 지금 KST."""
    if not text:
        return datetime.now(KST)
    s = str(text).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?", s)
    if not m:
        raise ValueError(f"--as-of 형식 오류: {text!r} (예: '2026-12-25')")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hh, mm, ss = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
    dt = datetime(y, mo, d, hh, mm, ss, tzinfo=KST)
    if s.endswith("Z"):
        dt = dt.astimezone(timezone.utc).astimezone(KST)
    return dt


def fmt_as_of(now: datetime) -> str:
    n = now.astimezone(KST)
    return f"{n.year:04d}-{n.month:02d}-{n.day:02d} {n.hour:02d}:{n.minute:02d} KST"


def _parse_when(raw: str) -> tuple[datetime | None, bool]:
    """만료 문자열 → (KST 기준 시각, 날짜만 여부). 해석 불가면 (None, False)."""
    s = str(raw or "").strip()
    if not s:
        return None, False
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?", s)
    if not m:
        return None, False
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        if m.group(4) is None:
            # 날짜만 — 그날 23:59:59(KST)까지 유효으로 본다
            return datetime(y, mo, d, 23, 59, 59, tzinfo=KST), True
        dt = datetime(y, mo, d, int(m.group(4)), int(m.group(5)), int(m.group(6) or 0), tzinfo=KST)
        if s.endswith("Z"):
            dt = dt.astimezone(timezone.utc).astimezone(KST)
        return dt, False
    except ValueError:
        return None, False


def expiry_of(rec: dict) -> tuple[datetime | None, bool, str]:
    """우선순위 expireAt → ends → expireDate. (시각, 날짜만 여부, 원문)"""
    for key in ("expireAt", "ends", "expireDate"):
        raw = rec.get(key)
        if raw:
            dt, date_only = _parse_when(raw)
            if dt is not None:
                return dt, date_only, str(raw)
    return None, False, ""


def dday_of(expiry: datetime | None, today: date) -> int | None:
    if expiry is None:
        return None
    return (expiry.date() - today).days


# --------------------------------------------------------------------------- #
# SSOT 파싱
# --------------------------------------------------------------------------- #
def _extract_array(src: str, name: str) -> list[dict]:
    m = re.search(r"var\s+" + re.escape(name) + r"\s*=\s*\[", src)
    if not m:
        return []
    i = m.end() - 1
    depth, in_str, esc = 0, False, False
    j = i
    while j < len(src):
        ch = src[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    break
        j += 1
    body = src[i + 1:j]
    dec = json.JSONDecoder()
    out: list[dict] = []
    pos = 0
    while True:
        k = body.find("{", pos)
        if k < 0:
            break
        try:
            obj, end = dec.raw_decode(body, k)
        except json.JSONDecodeError:
            break
        if isinstance(obj, dict):
            out.append(obj)
        pos = end
    return out


def load_shared_data(path: Path | None = None) -> dict:
    p = Path(path or SHARED)
    src = p.read_text(encoding="utf-8")
    vm = re.search(r'VERIFIED_DATE\s*=\s*"([^"]+)"', src)
    va = re.search(r'VERIFIED_AT\s*=\s*"([^"]+)"', src)
    return {
        "file": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
        "verified_date": vm.group(1) if vm else "",
        "verified_at": va.group(1) if va else "",
        "active": _extract_array(src, "ACTIVE"),
        "expired": _extract_array(src, "EXPIRED"),
    }


# --------------------------------------------------------------------------- #
# 출처 유형
# --------------------------------------------------------------------------- #
def _host(src: object) -> str:
    m = re.match(r"^https?://([^/?#]+)", str(src or "").strip())
    return m.group(1).lower() if m else ""


def _is_valid_src(src: object) -> bool:
    return bool(re.match(r"^https?://[^\s/]+", str(src or "").strip()))


def source_kind(src: object) -> str:
    """official | community | event | missing"""
    if not _is_valid_src(src):
        return "missing"
    host = _host(src)
    if OFFICIAL_HOST.search(host):
        return "official"
    if COMMUNITY_HOST.search(host):
        return "community"
    return "event"


# --------------------------------------------------------------------------- #
# 점검
# --------------------------------------------------------------------------- #
def audit(data: dict, now: datetime, d7: int = D7) -> dict:
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    now = now.astimezone(KST)
    today = date(now.year, now.month, now.day)

    findings: list[dict] = []

    def add(rule: str, level: str, message: str, **extra) -> None:
        item = {"rule": rule, "level": level, "message": message}
        item.update({k: v for k, v in extra.items() if v is not None})
        findings.append(item)

    active = list(data.get("active") or [])
    expired = list(data.get("expired") or [])
    rows = [("active", c) for c in active] + [("expired", c) for c in expired]

    lists: dict[str, list] = {
        "unverified": [],
        "verifying_split": [],
        "official_source_missing": [],
        "unofficial_source_only": [],
        "expiring_d7": [],
        "duplicates": [],
        "status_mismatches": [],
        "missing_source": [],
    }
    by_state = {"official_active": 0, "user_reported_success": 0, "unverified": 0,
                "verifying_split": 0, "expired_overdue": 0, "invalid_status": 0}
    seen: dict[tuple[str, str], list[str]] = {}

    for bucket, rec in rows:
        g = str(rec.get("g") or "").strip().lower()
        code = str(rec.get("code") or "").strip()
        norm_code = re.sub(r"\s+", "", code).upper()
        s = str(rec.get("s") or "").strip().lower()
        verify = bool(rec.get("verify"))
        report = str(rec.get("report") or "").strip().lower()
        src = rec.get("src")

        seen.setdefault((g, norm_code), []).append(bucket)

        # U9 출처 누락
        if not _is_valid_src(src):
            lists["missing_source"].append({"g": g, "code": code, "bucket": bucket, "src": src})
            add("U9", "error", f"{g}:{code} — 출처 URL 누락/형식 오류", g=g, code=code, bucket=bucket)

        kind = source_kind(src)

        # U10 상태 불일치(값 자체)
        if s not in ALLOWED_STATUS:
            lists["status_mismatches"].append({"g": g, "code": code, "bucket": bucket,
                                                "kind": "invalid_status", "s": rec.get("s")})
            add("U10", "error", f"{g}:{code} — 알 수 없는 상태값 s={rec.get('s')!r}",
                g=g, code=code, bucket=bucket)
        if verify and report == "success":
            lists["status_mismatches"].append({"g": g, "code": code, "bucket": bucket,
                                                "kind": "verify_and_success"})
            add("U10", "warn", f"{g}:{code} — verify=true 이면서 사용 성공 제보(report=success)가 함께 있음",
                g=g, code=code, bucket=bucket)
        if bucket == "active" and s == "official" and (verify or report == "success"):
            lists["status_mismatches"].append({"g": g, "code": code, "bucket": bucket,
                                                "kind": "official_with_verify_or_report"})
            add("U10", "warn", f"{g}:{code} — s=official 인데 verify/report=success 표시가 함께 있음",
                g=g, code=code, bucket=bucket)

        # U11 날짜 불일치
        date_parts = {}
        for key in ("expireAt", "ends", "expireDate"):
            val = rec.get(key)
            if val:
                m = re.match(r"^(\d{4}-\d{2}-\d{2})", str(val))
                if m:
                    date_parts[key] = m.group(1)
        if len(set(date_parts.values())) > 1:
            lists["status_mismatches"].append({"g": g, "code": code, "bucket": bucket,
                                                "kind": "date_conflict", "dates": date_parts})
            add("U11", "warn", f"{g}:{code} — 만료 날짜 표기 불일치 {date_parts}", g=g, code=code, bucket=bucket)

        # 만료 목록
        if bucket == "expired":
            if s != "dead":
                lists["status_mismatches"].append({"g": g, "code": code, "bucket": bucket,
                                                    "kind": "expired_bucket_not_dead", "s": rec.get("s")})
                add("U8", "error", f"{g}:{code} — EXPIRED 목록인데 s != dead", g=g, code=code, bucket=bucket)
            continue

        # 활성 목록
        expiry, date_only, raw = expiry_of(rec)
        passed = expiry is not None and now > expiry
        dd = dday_of(expiry, today)

        if s == "dead" or passed:
            by_state["expired_overdue"] += 1
            lists["status_mismatches"].append({
                "g": g, "code": code, "bucket": bucket, "kind": "expired_still_active",
                "s": rec.get("s"), "expiry": raw, "dday": dd,
            })
            add("U7", "error",
                f"{g}:{code} — 만료됐는데 ACTIVE 목록에 남아 있음 (s={rec.get('s')}, {raw or '만료'})",
                g=g, code=code, bucket=bucket, dday=dd)
            continue

        # 상태 분류
        if s == "official":
            by_state["official_active"] += 1
            if kind != "official":
                lists["official_source_missing"].append({
                    "g": g, "code": code, "source_kind": kind, "src": src, "note": str(rec.get("note") or "")[:80],
                })
                add("U3", "warn", f"{g}:{code} — s=official 인데 출처가 공식 도메인이 아님({kind})",
                    g=g, code=code, bucket=bucket)
        elif s == "reported":
            if verify:
                by_state["verifying_split"] += 1
                lists["verifying_split"].append({
                    "g": g, "code": code, "reward": rec.get("reward"), "src": src,
                    "note": str(rec.get("note") or "")[:80],
                })
                add("U2", "warn", f"{g}:{code} — 판정 갈림(만료 확인 중)", g=g, code=code, bucket=bucket)
            elif report == "success":
                by_state["user_reported_success"] += 1
            else:
                by_state["unverified"] += 1
                lists["unverified"].append({
                    "g": g, "code": code, "reward": rec.get("reward"),
                    "expiry": raw, "dday": dd, "source_kind": kind, "src": src,
                    "note": str(rec.get("note") or "")[:80],
                })
                add("U1", "warn", f"{g}:{code} — 미검증(제보만) · 출처 {kind}", g=g, code=code, bucket=bucket)

        # U4 보도/커뮤니티 단독
        if s == "reported" and kind in ("event", "community"):
            lists["unofficial_source_only"].append({
                "g": g, "code": code, "source_kind": kind, "src": src,
            })
            add("U4", "warn", f"{g}:{code} — 공식 출처 없이 {kind} 단독 코드", g=g, code=code, bucket=bucket)

        # U5 D-7 이내 만료 임박
        if dd is not None and 0 <= dd <= d7:
            entry = {
                "g": g, "code": code, "s": rec.get("s"), "verify": verify,
                "expiry": raw, "date_only": date_only, "dday": dd,
                "urgent": dd <= D3, "reward": rec.get("reward"), "source_kind": kind,
            }
            lists["expiring_d7"].append(entry)
            level = "warn" if dd <= D3 else "info"
            add("U5", level, f"{g}:{code} — D-{dd} 만료 임박 · {raw} · {rec.get('reward', '')}",
                g=g, code=code, bucket=bucket, dday=dd)

    # U6 중복
    for (g, code), buckets in seen.items():
        if len(buckets) > 1:
            lists["duplicates"].append({"g": g, "code": code, "buckets": buckets})
            add("U6", "error", f"{g}:{code} — 중복 코드({'+'.join(buckets)})",
                g=g, code=code, buckets=buckets)

    findings.sort(key=lambda f: (LEVEL_ORDER.get(f["level"], 9), f["rule"],
                                 f.get("g") or "", f.get("code") or ""))
    lists["expiring_d7"].sort(key=lambda e: (e["dday"], e["g"], e["code"]))
    summary = {
        "errors": sum(1 for f in findings if f["level"] == "error"),
        "warnings": sum(1 for f in findings if f["level"] == "warn"),
        "info": sum(1 for f in findings if f["level"] == "info"),
    }
    return {
        "as_of": fmt_as_of(now),
        "as_of_date": today.isoformat(),
        "dataset": {
            "file": data.get("file", "site/static/js/nexa-shared-data.js"),
            "verified_date": data.get("verified_date", ""),
            "verified_at": data.get("verified_at", ""),
            "active_total": len(active),
            "expired_total": len(expired),
            "active_by_state": by_state,
        },
        "summary": summary,
        "lists": lists,
        "findings": findings,
    }


def exit_code(report: dict, strict: bool = False) -> int:
    """기본 0(리포트 전용). --strict 는 구조 오류(error)만 exit 2."""
    if strict and report.get("summary", {}).get("errors", 0) > 0:
        return 2
    return 0


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def render_md(report: dict) -> str:
    ds, sm, ls = report["dataset"], report["summary"], report["lists"]
    bs = ds["active_by_state"]
    out = [
        f"# 미검증 코드 점검 리포트 · {report['as_of']}",
        "",
        f"- SSOT: `{ds['file']}` (데이터 점검 시각 {ds['verified_at']} · 활성 {ds['active_total']} / 만료 {ds['expired_total']})",
        f"- 활성 상태: 공식 확인 {bs['official_active']} · 사용 성공 제보 {bs['user_reported_success']} · "
        f"미검증 {bs['unverified']} · 만료 확인 중 {bs['verifying_split']} · 만료 잔존 {bs['expired_overdue']}",
        f"- 결과: error {sm['errors']} · warn {sm['warnings']} · info {sm['info']}",
        "",
        f"## 만료 임박 (D-7, 기준일 {report['as_of_date']})",
    ]
    if ls["expiring_d7"]:
        for r in ls["expiring_d7"]:
            out.append(f"- {r['g']}:{r['code']} — D-{r['dday']} · {r['expiry']} · s={r['s']} · {r['reward']}")
    else:
        out.append("- 없음")
    out += ["", "## 미검증(제보만)"]
    out += [f"- {r['g']}:{r['code']} — 출처 {r['source_kind']}" for r in ls["unverified"]] or ["- 없음"]
    out += ["", "## 공식 출처 없는 보도·커뮤니티 단독"]
    out += [f"- {r['g']}:{r['code']} — {r['source_kind']}" for r in ls["unofficial_source_only"]] or ["- 없음"]
    out += ["", "## 판정 갈림(만료 확인 중)"]
    out += [f"- {r['g']}:{r['code']}" for r in ls["verifying_split"]] or ["- 없음"]
    out += ["", "## 구조 오류"]
    errs = [f for f in report["findings"] if f["level"] == "error"]
    out += [f"- [{f['rule']}] {f['message']}" for f in errs] or ["- 없음"]
    return "\n".join(out) + "\n"


def render_text(report: dict) -> str:
    ds, sm = report["dataset"], report["summary"]
    bs = ds["active_by_state"]
    out = [
        f"미검증 코드 점검 · {report['as_of']} · 활성 {ds['active_total']} / 만료 {ds['expired_total']}",
        f"활성 상태: 공식 {bs['official_active']} · 성공 제보 {bs['user_reported_success']} · "
        f"미검증 {bs['unverified']} · 확인 중 {bs['verifying_split']} · 만료 잔존 {bs['expired_overdue']}",
        f"결과: error {sm['errors']} · warn {sm['warnings']} · info {sm['info']}",
        "만료 임박(D-7): " + (", ".join(f"{r['g']}:{r['code']} D-{r['dday']}" for r in report["lists"]["expiring_d7"]) or "없음"),
    ]
    for f in report["findings"]:
        out.append(f"  [{f['level']}] {f['rule']} {f['message']}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NEXA 리딤 코드 미검증·출처·만료 임박·중복 점검 (117-A)")
    ap.add_argument("--as-of", default=None, help="기준일/시각 KST (예: '2026-12-25'); 생략 시 지금")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--md", action="store_true", help="Markdown 요약 출력")
    ap.add_argument("--strict", action="store_true", help="구조 오류(error)가 있으면 exit 2")
    ap.add_argument("--d7", type=int, default=D7, help="만료 임박 일수(기본 7)")
    ap.add_argument("--data", default=None, help="테스트용 nexa-shared-data.js 경로")
    args = ap.parse_args(argv)

    now = parse_as_of(args.as_of)
    data = load_shared_data(Path(args.data) if args.data else None)
    report = audit(data, now, d7=args.d7)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.md:
        print(render_md(report), end="")
    else:
        print(render_text(report), end="")
    return exit_code(report, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
