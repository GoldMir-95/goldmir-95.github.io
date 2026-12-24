#!/usr/bin/env python3
"""111-A — NEXA 리딤 코드 만료·상태 점검 규칙 (재사용 검증 유틸).

    python3 scripts/coupon_audit.py                       # 지금(KST) 기준 리포트
    python3 scripts/coupon_audit.py --as-of "2026-12-24 22:26"
    python3 scripts/coupon_audit.py --as-of "2026-12-24 22:26" --json
    python3 scripts/coupon_audit.py --as-of "2026-12-24 22:26" --strict

설계 원칙
  · SSOT 는 site/static/js/nexa-shared-data.js 하나만 읽습니다(별도 사본 없음).
    판정 규칙(expiryInfo/classifyCodeStatus/noteDateMs)은 scripts/coupon_pages.py 의
    파이썬 이식본을 그대로 써서 화면(/codes/)과 같은 결과를 냅니다.
  · 기본 실행은 **리포트 전용**입니다. 날짜가 흐르면 D-7/D-3 목록이 바뀌므로
    CI(check_build.py)는 이 스크립트를 호출하지 않으며, 호출해도 항상 exit 0 입니다.
    구조 오류(중복·출처 누락·만료 코드가 활성 목록에 남음 등)만 `--strict` 에서
    exit 2 로 실패시킵니다. 날짜 의존 경고는 strict 에서도 실패로 바꾸지 않습니다.

규칙
  R1  duplicate_code          같은 게임+코드가 ACTIVE/EXPIRED 어디든 두 번 이상        error
  R2  missing_source_url      src 가 없거나 http(s) URL 이 아님                        error
  R3  expired_still_active    ACTIVE 목록인데 만료일 경과 또는 s=dead                 error
  R4  expired_bucket_not_dead EXPIRED 목록인데 s != dead                             error
  R5  expiring_d3             활성 코드 만료 D-3 이내 (긴급)                           warn
  R6  expiring_d7             활성 코드 만료 D-4~D-7 (임박)                            warn
  R7  verifying_split         verify=true — 출처마다 판정이 갈리는 '만료 확인 중'       warn
  R8  unverified              공식 확인·사용 성공 제보 없이 '미검증(제보만)'             warn
  R9  official_without_basis  s=official 인데 공식 도메인 출처·메모 근거가 없음         warn
  C1  calendar_expiring_d3/d7 캘린더의 코드 만료·이벤트 종료가 D-7/D-3 이내             warn
  C2  calendar_upcoming_d7    캘린더의 예정 일정(점검·패치·출시·픽업 종료 등) D-7 이내   info
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coupon_pages as cp  # noqa: E402

KST = timezone(timedelta(hours=9))
CALENDAR = ROOT / "site" / "extra" / "calendar" / "index.html"
D7 = 7
D3 = 3

LEVEL_ORDER = {"error": 0, "warn": 1, "info": 2}


def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD HH:MM' / 'YYYY-MM-DDTHH:MM' / ISO 문자열 → KST aware datetime."""
    if not text:
        return datetime.now(KST)
    s = str(text).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?", s)
    if not m:
        raise ValueError(f"--as-of 형식 오류: {text!r} (예: '2026-12-24 22:26')")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hh = int(m.group(4) or 0)
    mm = int(m.group(5) or 0)
    ss = int(m.group(6) or 0)
    dt = datetime(y, mo, d, hh, mm, ss, tzinfo=KST)
    if s.endswith("Z"):
        dt = dt.astimezone(timezone.utc).astimezone(KST)
    return dt


def fmt_as_of(now: datetime) -> str:
    n = now.astimezone(KST)
    return f"{n.year:04d}-{n.month:02d}-{n.day:02d} {n.hour:02d}:{n.minute:02d} KST"


def _host(url: str) -> str:
    m = re.match(r"https?://([^/?#]+)", str(url or ""))
    return m.group(1).lower() if m else ""


_OFFICIAL_HOST = re.compile(
    r"(^|\.)(elementagames\.com|hoyoverse\.com|hoyolab\.com|kurogames\.com|kurogames-global\.com|"
    r"pokemon-home\.com|pokemonkorea\.co\.kr|pokemon\.com|leagueoflegends\.com)$", re.I)


def _is_valid_src(src: object) -> bool:
    return bool(re.match(r"^https?://[^\s/]+", str(src or "")))


# --------------------------------------------------------------------------- #
# 캘린더 EVENTS 파싱 (인라인 JS 객체 → 평평한 dict 목록)
# --------------------------------------------------------------------------- #
def load_calendar_events(path: Path | None = None) -> list[dict]:
    src = Path(path or CALENDAR).read_text(encoding="utf-8")
    m = re.search(r"var\s+EVENTS\s*=\s*\[", src)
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
    blocks = re.split(r'\n\s*(?=\{\s*id:\s*")', body)
    events: list[dict] = []
    for b in blocks:
        if not re.search(r'^\s*\{\s*id:\s*"', b):
            continue
        ev: dict = {}
        for k in ("id", "g", "t", "short", "checked", "title", "start", "end", "note", "src", "srcName"):
            mm = re.search(r"(?:^|[{,\s])" + k + r':\s*"((?:[^"\\]|\\.)*)"', b)
            if mm:
                ev[k] = mm.group(1).replace('\\"', '"').replace("\\\\", "\\")
        if ev.get("id"):
            events.append(ev)
    return events


def _event_date(raw: str) -> date | None:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(raw or ""))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _cal_dday(raw: str, today: date) -> int | None:
    d = _event_date(raw)
    return (d - today).days if d is not None else None


# --------------------------------------------------------------------------- #
# 핵심 점검
# --------------------------------------------------------------------------- #
def audit_coupons(data: dict, now: datetime, calendar_events: list[dict] | None = None) -> dict:
    """쿠폰 SSOT(+선택 캘린더 일정)를 now 기준으로 점검해 리포트 dict 를 돌려줍니다."""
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

    counts = {k: 0 for k in cp.STATE_LABELS}
    seen: dict[tuple[str, str], list[str]] = {}
    lists: dict[str, list] = {
        "expiring_d3": [],
        "expiring_d7": [],
        "expired_overdue": [],
        "verifying_split": [],
        "unverified": [],
        "user_reported_success": [],
        "duplicates": [],
        "missing_src": [],
        "calendar_expiring_d3": [],
        "calendar_expiring_d7": [],
        "calendar_upcoming_d7": [],
    }

    for bucket, rec in rows:
        g, code = str(rec.get("g") or ""), str(rec.get("code") or "")
        key = (g, code)
        seen.setdefault(key, []).append(bucket)

        src = rec.get("src")
        if not _is_valid_src(src):
            lists["missing_src"].append({"g": g, "code": code, "bucket": bucket, "src": src})
            add("R2", "error", f"{g}:{code} — 출처 URL 누락/형식 오류", g=g, code=code, bucket=bucket)

        note = str(rec.get("note") or "")
        if rec.get("s") == "official" and bucket == "active":
            if not (_OFFICIAL_HOST.search(_host(str(src or ""))) and "공식" in note):
                add("R9", "warn", f"{g}:{code} — 공식 확인인데 공식 출처·근거 문구가 약함",
                    g=g, code=code, bucket=bucket)

        if bucket == "expired":
            if rec.get("s") != "dead":
                add("R4", "error", f"{g}:{code} — EXPIRED 목록인데 s != dead", g=g, code=code, bucket=bucket)
            continue

        cls = cp.classify_code(rec, now)
        counts[cls] = counts.get(cls, 0) + 1
        info = cp.expiry_info(rec, now)

        if cls == "expired":
            lists["expired_overdue"].append({
                "g": g, "code": code, "s": rec.get("s"), "verify": bool(rec.get("verify")),
                "date": info.get("dateLabel") or "", "dday": info.get("dday"),
                "note": note[:80],
            })
            add("R3", "error",
                f"{g}:{code} — 만료일이 지났는데 ACTIVE 목록에 남아 있음 ({info.get('dateLabel') or '만료'})",
                g=g, code=code, bucket=bucket)
            continue

        if rec.get("verify"):
            lists["verifying_split"].append({
                "g": g, "code": code, "s": rec.get("s"), "reward": rec.get("reward"),
                "note": note, "src": src,
            })
            add("R7", "warn", f"{g}:{code} — 판정 갈림(만료 확인 중)", g=g, code=code, bucket=bucket)

        if cls == "unverified":
            lists["unverified"].append({
                "g": g, "code": code, "expireDate": cp.date_only_of(rec) or "",
                "dday": info.get("dday"), "reward": rec.get("reward"), "note": note[:60], "src": src,
            })
            add("R8", "warn", f"{g}:{code} — 미검증(제보만)", g=g, code=code, bucket=bucket)
        elif cls == "user_reported_success":
            lists["user_reported_success"].append({"g": g, "code": code, "reward": rec.get("reward")})

        dday = info.get("dday")
        if dday is not None and not info.get("expired") and dday <= D7:
            entry = {
                "g": g, "code": code, "s": rec.get("s"), "verify": bool(rec.get("verify")),
                "date": info.get("dateLabel") or cp.date_only_of(rec), "dday": dday,
                "label": info.get("label"), "reward": rec.get("reward"),
            }
            if dday <= D3:
                lists["expiring_d3"].append(entry)
                add("R5", "warn", f"{g}:{code} — D-{dday} 만료 임박(긴급) · {entry['date']}",
                    g=g, code=code, bucket=bucket, dday=dday)
            else:
                lists["expiring_d7"].append(entry)
                add("R6", "warn", f"{g}:{code} — D-{dday} 만료 임박 · {entry['date']}",
                    g=g, code=code, bucket=bucket, dday=dday)

    for key, buckets in seen.items():
        if len(buckets) > 1:
            lists["duplicates"].append({"g": key[0], "code": key[1], "buckets": buckets})
            add("R1", "error", f"{key[0]}:{key[1]} — 중복 코드({'+'.join(buckets)})",
                g=key[0], code=key[1], buckets=buckets)

    # ---- 캘린더: 코드 만료·이벤트 종료 / 예정 일정 -------------------------- #
    if calendar_events is not None:
        for ev in calendar_events:
            gid, g, typ = ev.get("id", ""), ev.get("g", ""), ev.get("t", "")
            short, title = ev.get("short", ""), ev.get("title", "")
            start, end = ev.get("start", ""), ev.get("end", "")
            # 만료 기준: end 가 있으면 end, 없으면 code 유형의 start
            expiry = end or (start if typ == "code" else "")
            dd = _cal_dday(expiry, today) if expiry else None
            if dd is not None and 0 <= dd <= D7:
                entry = {"id": gid, "g": g, "t": typ, "short": short, "title": title,
                         "expires": expiry, "dday": dd, "checked": ev.get("checked", ""),
                         "src": ev.get("src", "")}
                if dd <= D3:
                    lists["calendar_expiring_d3"].append(entry)
                    add("C1", "warn", f"캘린더 {gid} — D-{dd} 종료/만료 · {short or title} (확인 {ev.get('checked', '')})",
                        g=g, id=gid, dday=dd)
                else:
                    lists["calendar_expiring_d7"].append(entry)
                    add("C1", "warn", f"캘린더 {gid} — D-{dd} 종료/만료 · {short or title} (확인 {ev.get('checked', '')})",
                        g=g, id=gid, dday=dd)
            # 예정 일정(시작 기준, 아직 안 지난 것)
            sd = _cal_dday(start, today)
            if sd is not None and 0 <= sd <= D7 and typ in ("maint", "patch", "banner", "cup", "release", "event"):
                is_expiry_row = bool(expiry) and _event_date(expiry) == _event_date(start)
                if not is_expiry_row:
                    entry = {"id": gid, "g": g, "t": typ, "short": short, "title": title,
                             "start": start, "dday": sd, "checked": ev.get("checked", "")}
                    lists["calendar_upcoming_d7"].append(entry)
                    add("C2", "info", f"캘린더 {gid} — D-{sd} 예정 · {short or title}",
                        g=g, id=gid, dday=sd)

    findings.sort(key=lambda f: (LEVEL_ORDER.get(f["level"], 9), f["rule"], f.get("g") or "", f.get("code") or f.get("id") or ""))
    summary = {"errors": sum(1 for f in findings if f["level"] == "error"),
               "warnings": sum(1 for f in findings if f["level"] == "warn"),
               "info": sum(1 for f in findings if f["level"] == "info")}
    return {
        "as_of": fmt_as_of(now),
        "as_of_date": today.isoformat(),
        "dataset": {
            "file": "site/static/js/nexa-shared-data.js",
            "verified_date": data.get("verified_date", ""),
            "verified_at": data.get("verified_at", ""),
            "active_total": len(active),
            "expired_total": len(expired),
            "active_by_state": counts,
        },
        "summary": summary,
        "lists": lists,
        "findings": findings,
    }


def exit_code(report: dict, strict: bool = False) -> int:
    """리포트 전용 기본 0. --strict 는 구조 오류(error)만 실패로 봅니다."""
    if strict and report.get("summary", {}).get("errors", 0) > 0:
        return 2
    return 0


def _md_summary(report: dict) -> str:
    ds = report["dataset"]
    sm = report["summary"]
    out = [
        f"# 쿠폰 점검 리포트 · {report['as_of']}",
        "",
        f"- SSOT: `{ds['file']}` (데이터 점검 시각 {ds['verified_at']} · 활성 {ds['active_total']} / 만료 {ds['expired_total']})",
        "- 상태: " + " · ".join(f"{cp.STATE_LABELS.get(k, k)} {v}" for k, v in ds["active_by_state"].items()),
        f"- 결과: error {sm['errors']} · warn {sm['warnings']} · info {sm['info']}",
        "",
        "## 만료 임박 (D-3)",
    ]
    rows = report["lists"]["expiring_d3"] + report["lists"]["expiring_d7"]
    if rows:
        for r in rows:
            out.append(f"- {r['g']}:{r['code']} — D-{r['dday']} · {r['date']} · {r.get('label', '')}")
    else:
        out.append("- 없음")
    out += ["", "## 판정 갈림 (만료 확인 중)"]
    out += [f"- {r['g']}:{r['code']} — {r['note'][:60]}" for r in report["lists"]["verifying_split"]] or ["- 없음"]
    out += ["", "## 미검증(제보만)"]
    out += [f"- {r['g']}:{r['code']}" for r in report["lists"]["unverified"]] or ["- 없음"]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NEXA 쿠폰 SSOT + 캘린더 만료 점검 (111-A)")
    ap.add_argument("--as-of", default=None, help="기준 시각 KST (예: '2026-12-24 22:26'); 생략 시 지금")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--md", action="store_true", help="간단 Markdown 요약 출력")
    ap.add_argument("--strict", action="store_true", help="구조 오류(error)가 있으면 exit 2")
    ap.add_argument("--no-calendar", action="store_true", help="캘린더 일정 점검 제외")
    ap.add_argument("--data", default=None, help="테스트용 nexa-shared-data.js 경로")
    args = ap.parse_args(argv)

    now = parse_as_of(args.as_of)
    data = cp.load_shared_data(Path(args.data) if args.data else None)
    events = None if args.no_calendar else load_calendar_events()
    report = audit_coupons(data, now, events)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.md:
        print(_md_summary(report), end="")
    else:
        ds = report["dataset"]
        sm = report["summary"]
        print(f"쿠폰 점검 · {report['as_of']} · 활성 {ds['active_total']} / 만료 {ds['expired_total']}")
        print("상태: " + " · ".join(f"{cp.STATE_LABELS.get(k, k)} {v}" for k, v in ds["active_by_state"].items()))
        print(f"결과: error {sm['errors']} · warn {sm['warnings']} · info {sm['info']}")
        for f in report["findings"]:
            if f["level"] == "info":
                continue
            print(f"  [{f['level']}] {f['rule']} {f['message']}")
    return exit_code(report, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
