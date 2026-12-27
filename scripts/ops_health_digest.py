#!/usr/bin/env python3
"""166-A: 실서비스 주간 운영 헬스 다이제스트.

    python3 scripts/ops_health_digest.py                    # 마크다운 요약을 표준 출력
    python3 scripts/ops_health_digest.py --out report.md    # 파일로도 저장
    python3 scripts/ops_health_digest.py --as-of 2026-12-27 # 기준일(KST) 지정
    python3 scripts/ops_health_digest.py --json             # 기계가 읽는 JSON 요약
    python3 scripts/ops_health_digest.py --strict           # OK 가 아닌 항목이 있으면 exit 1

점검 4종(모두 로컬 파일만 읽음 · 네트워크 없음)
  1. 3대 주력 허브(TFT · LoL 증바람 · 실버 팰리스) 데이터 신선도 — 기준일과의 경과가 14일을 넘으면 stale
  2. 외부 링크 감사 결과 — reports/134a-core-hub-link-audit.json (없으면 TFT 아이콘 감사 파일) 존재 시 요약
  3. 오버레이 3종(tft · lol · silver-palace) 번들 용량 — 비압축·gzip 모두 50KB(51,200 B) 미만
  4. i18n 패리티 — scripts/audit_i18n_parity.py 와 같은 규칙(ko/en/zh-Hant 누락·빈 문자열·플레이스홀더 불일치)

상태 표기: OK · WARN(stale·깨진 링크 등 주의) · FAIL(기준 위반) · N/A(산출물 없음)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
STALE_DAYS = 14
OVERLAY_MAX_BYTES = 50 * 1024  # 51,200 B — "응답 < 50KB" 계약
OVERLAY_GAMES = ("tft", "lol", "silver-palace")
LINK_AUDIT_REPORT = ROOT / "reports" / "134a-core-hub-link-audit.json"
TFT_LINK_AUDIT_GLOB = "data/tft/sources/link_audit_*.json"
OVERLAY_GENERATED_DIR = ROOT / "overlay-app" / "api" / "generated"
I18N_PATH = ROOT / "data" / "i18n.json"
AUDIT_SCRIPT = ROOT / "scripts" / "audit_i18n_parity.py"
OVERLAY_SCRIPT = ROOT / "scripts" / "build_overlay_bundle.py"
HUB_BLOCK_RE = re.compile(r'<script id="lol-data"[^>]*>(.*?)</script>', re.S)

# 3대 주력 허브 — 신선도 기준일을 읽는 위치(모두 저장소 SSOT)
HUB_FRESHNESS = (
    {"slug": "tft", "name": "TFT", "file": "data/tft/meta.json", "field": "meta_checked"},
    {"slug": "lol", "name": "LoL 증바람", "file": "site/extra/lol/index.html#lol-data",
     "field": "dataChecked.checked_at"},
    {"slug": "silver-palace", "name": "실버 팰리스", "file": "data/game-data/silver-palace/meta.json",
     "field": "checked_at"},
)
STATUS_ICON = {"OK": "✅ OK", "WARN": "⚠️ WARN", "FAIL": "❌ FAIL", "N/A": "➖ N/A"}


# --------------------------------------------------------------------------- #
# 공통
# --------------------------------------------------------------------------- #
def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"모듈을 로드할 수 없습니다: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def default_as_of() -> date:
    """기준일 기본값 — 오늘(KST). 테스트는 --as-of 로 고정한다."""
    return datetime.now(KST).date()


# --------------------------------------------------------------------------- #
# 1) 3대 주력 허브 데이터 신선도
# --------------------------------------------------------------------------- #
def _hub_date(hub: dict[str, Any]) -> tuple[str | None, str | None]:
    """(기준일 ISO 문자열, 오류 메시지)."""
    path = ROOT / hub["file"].split("#", 1)[0]
    if not path.is_file():
        return None, f"파일 없음: {hub['file']}"
    try:
        if hub["file"].endswith("#lol-data"):
            html = path.read_text(encoding="utf-8")
            m = HUB_BLOCK_RE.search(html)
            if not m:
                return None, "site/extra/lol/index.html 에서 #lol-data JSON 블록을 찾지 못함"
            payload = json.loads(m.group(1))
        else:
            payload = _load_json(path)
    except (OSError, ValueError) as exc:
        return None, f"읽기 실패: {exc}"
    node: Any = payload
    for part in hub["field"].split("."):
        if not isinstance(node, dict) or part not in node:
            return None, f"{hub['file']} 에 {hub['field']} 없음"
        node = node[part]
    value = str(node or "").strip()
    return (value or None), (None if value else f"{hub['field']} 값이 비어 있음")


def check_freshness(as_of: date, stale_days: int = STALE_DAYS) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for hub in HUB_FRESHNESS:
        value, err = _hub_date(hub)
        day = _parse_date(value)
        if day is None:
            rows.append({
                "slug": hub["slug"], "name": hub["name"], "file": hub["file"], "field": hub["field"],
                "as_of": value, "age_days": None, "status": "FAIL",
                "detail": err or "기준일 형식 오류",
            })
            continue
        age = (as_of - day).days
        if age < 0:
            status, detail = "FAIL", f"기준일이 미래({value})"
        elif age > stale_days:
            status, detail = "WARN", f"{age}일 경과 > {stale_days}일 stale 경계"
        else:
            status, detail = "OK", f"{age}일 경과 ≤ {stale_days}일 경계"
        rows.append({
            "slug": hub["slug"], "name": hub["name"], "file": hub["file"], "field": hub["field"],
            "as_of": value[:10], "age_days": age, "status": status, "detail": detail,
        })
    statuses = [r["status"] for r in rows]
    overall = "FAIL" if "FAIL" in statuses else ("WARN" if "WARN" in statuses else "OK")
    stale = [r["slug"] for r in rows if r["status"] == "WARN"]
    return {"status": overall, "stale_days": stale_days, "stale": stale, "rows": rows}


# --------------------------------------------------------------------------- #
# 2) 외부 링크 감사 결과(존재 시)
# --------------------------------------------------------------------------- #
def check_link_audit() -> dict[str, Any]:
    if LINK_AUDIT_REPORT.is_file():
        try:
            data = _load_json(LINK_AUDIT_REPORT)
            summary = data.get("summary") or {}
            broken = int(summary.get("broken_total", summary.get("broken", 0)) or 0)
            extra_bad = sum(int(summary.get(k, 0) or 0) for k in ("server_error", "timeout", "invalid_url"))
            bad = broken + extra_bad
            status = "WARN" if bad > 0 else "OK"
            return {
                "status": status,
                "available": True,
                "source": str(LINK_AUDIT_REPORT.relative_to(ROOT)),
                "generated_at": data.get("generated_at"),
                "total_unique_urls": summary.get("total_unique_urls"),
                "ok": summary.get("ok"),
                "redirect": summary.get("redirect"),
                "bot_blocked": summary.get("bot_blocked"),
                "prefix_dir_denied": summary.get("prefix_dir_denied"),
                "broken": broken,
                "server_error": summary.get("server_error"),
                "timeout": summary.get("timeout"),
                "invalid_url": summary.get("invalid_url"),
                "detail": f"{summary.get('total_unique_urls', '?')} URL · 깨진 링크 {broken} · 서버 오류 {summary.get('server_error', 0)}",
            }
        except (OSError, ValueError) as exc:
            return {"status": "FAIL", "available": True, "source": str(LINK_AUDIT_REPORT.relative_to(ROOT)),
                    "detail": f"링크 감사 리포트를 읽지 못함: {exc}"}
    matches = sorted(ROOT.glob(TFT_LINK_AUDIT_GLOB))
    if matches:
        try:
            data = _load_json(matches[-1])
            broken = int(data.get("broken", 0) or 0) + int(data.get("trait_broken", 0) or 0)
            return {
                "status": "WARN" if broken > 0 else "OK",
                "available": True,
                "source": str(matches[-1].relative_to(ROOT)),
                "generated_at": data.get("checked_at"),
                "total_unique_urls": data.get("total"),
                "ok": data.get("ok"),
                "broken": broken,
                "detail": f"TFT 아이콘 {data.get('total', '?')} URL · 깨진 링크 {broken}",
            }
        except (OSError, ValueError) as exc:
            return {"status": "FAIL", "available": True, "source": str(matches[-1].relative_to(ROOT)),
                    "detail": f"감사 파일을 읽지 못함: {exc}"}
    return {"status": "N/A", "available": False, "source": None, "detail": "외부 링크 감사 산출물 없음 — 점검 생략"}


# --------------------------------------------------------------------------- #
# 3) 오버레이 3종 용량
# --------------------------------------------------------------------------- #
def check_overlay(max_bytes: int = OVERLAY_MAX_BYTES) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    computed: dict[str, Any] | None = None
    error: str | None = None
    if OVERLAY_SCRIPT.is_file():
        try:
            mod = _load_module("build_overlay_bundle_digest", OVERLAY_SCRIPT)
            computed = mod.build_outputs(ROOT, max_bytes=max_bytes)
        except Exception as exc:  # BundleBuildError 포함
            error = str(exc)
    else:
        error = "scripts/build_overlay_bundle.py 없음"

    for slug in OVERLAY_GAMES:
        stored = OVERLAY_GENERATED_DIR / f"{slug}.json"
        stored_bytes = stored.stat().st_size if stored.is_file() else None
        row: dict[str, Any] = {"slug": slug, "stored_bytes": stored_bytes, "raw_bytes": None,
                               "gzip_bytes": None, "status": "FAIL", "detail": ""}
        if computed is not None and slug in computed:
            o = computed[slug]
            row["raw_bytes"], row["gzip_bytes"] = o["raw_bytes"], o["gzip_bytes"]
            if o["raw_bytes"] < max_bytes and o["gzip_bytes"] < max_bytes and (
                stored_bytes is not None and stored_bytes < max_bytes
            ):
                row["status"] = "OK"
                row["detail"] = f"재계산 {o['raw_bytes']:,} B(gzip {o['gzip_bytes']:,} B) · 저장 {stored_bytes:,} B < {max_bytes:,} B"
            else:
                row["status"] = "FAIL"
                row["detail"] = f"한도 초과 또는 저장 번들 없음 — 재계산 {o['raw_bytes']:,}/{o['gzip_bytes']:,} B · 저장 {stored_bytes}"
        elif stored_bytes is not None:
            row["status"] = "OK" if stored_bytes < max_bytes else "FAIL"
            row["detail"] = f"재계산 불가({error}) — 저장 번들 {stored_bytes:,} B"
        else:
            row["detail"] = error or "번들 파일 없음"
        rows.append(row)
    statuses = [r["status"] for r in rows]
    overall = "FAIL" if "FAIL" in statuses else "OK"
    return {"status": overall, "max_bytes": max_bytes, "rows": rows, "error": error}


# --------------------------------------------------------------------------- #
# 4) i18n 패리티
# --------------------------------------------------------------------------- #
def check_i18n(path: Path = I18N_PATH) -> dict[str, Any]:
    if not AUDIT_SCRIPT.is_file():
        return {"status": "FAIL", "detail": "scripts/audit_i18n_parity.py 없음"}
    try:
        mod = _load_module("audit_i18n_parity_digest", AUDIT_SCRIPT)
        payload = mod.load_i18n(path)
        report = mod.audit_i18n(payload)
    except Exception as exc:  # noqa: BLE001 — 다이제스트는 예외를 FAIL 로 기록
        return {"status": "FAIL", "detail": f"i18n 감사 실패: {exc}"}
    counts = report["counts"]
    return {
        "status": "OK" if report["ok"] else "FAIL",
        "total_keys": report["total_keys"],
        "languages": report["languages"],
        "present_cells": report["present_cells"],
        "expected_cells": report["expected_cells"],
        "problems_total": report["problems_total"],
        "counts": counts,
        "detail": (f"키 {report['total_keys']} · {'/'.join(report['languages'])} · "
                   f"누락 {counts['missing']} · 빈 문자열 {counts['empty']} · "
                   f"플레이스홀더 불일치 {counts['placeholder_mismatch']}"),
    }


# --------------------------------------------------------------------------- #
# 다이제스트 조립
# --------------------------------------------------------------------------- #
def build_digest(as_of: date | None = None) -> dict[str, Any]:
    day = as_of or default_as_of()
    freshness = check_freshness(day)
    links = check_link_audit()
    overlay = check_overlay()
    i18n = check_i18n()
    sections = {"freshness": freshness, "link_audit": links, "overlay": overlay, "i18n": i18n}
    statuses = [freshness["status"], links["status"], overlay["status"], i18n["status"]]
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "WARN" in statuses:
        overall = "WARN"
    else:
        overall = "OK"
    return {"as_of": day.isoformat(), "stale_days": STALE_DAYS, "overall": overall, "checks": sections}


def render_markdown(digest: dict[str, Any]) -> str:
    c = digest["checks"]
    fr, lk, ov, i18 = c["freshness"], c["link_audit"], c["overlay"], c["i18n"]
    lines: list[str] = []
    lines.append(f"# NEXA 주간 운영 헬스 다이제스트 — {digest['as_of']} (KST)")
    lines.append("")
    lines.append(f"기준일 {digest['as_of']} · 종합 {STATUS_ICON.get(digest['overall'], digest['overall'])} · "
                 f"신선도 경계 {fr['stale_days']}일 · 오버레이 한도 {ov['max_bytes']:,} B(50KB)")
    lines.append("")
    lines.append("| 점검 | 상태 | 요약 |")
    lines.append("|---|---|---|")
    fresh_ok = sum(1 for r in fr["rows"] if r["status"] == "OK")
    fresh_line = f"{fresh_ok}/{len(fr['rows'])} 허브 신선"
    if fr["stale"]:
        fresh_line += f" · stale {', '.join(fr['stale'])}"
    lines.append(f"| 3대 허브 데이터 신선도 | {STATUS_ICON[fr['status']]} | {fresh_line} |")
    lines.append(f"| 외부 링크 감사 | {STATUS_ICON[lk['status']]} | {lk.get('detail', '')} |")
    max_row = max((r for r in ov["rows"] if r["raw_bytes"] is not None),
                  key=lambda r: r["raw_bytes"], default=None)
    ov_line = (f"최대 {max_row['slug']} {max_row['raw_bytes']:,} B < {ov['max_bytes']:,} B"
               if max_row else ov.get("error") or "용량 확인 불가")
    lines.append(f"| 오버레이 3종 용량 | {STATUS_ICON[ov['status']]} | {ov_line} |")
    lines.append(f"| i18n 패리티 | {STATUS_ICON[i18['status']]} | {i18.get('detail', '')} |")
    lines.append("")
    lines.append(f"## 1. 3대 주력 허브 데이터 신선도 (stale 경계 {fr['stale_days']}일)")
    lines.append("")
    lines.append("| 허브 | 기준일 | 경과 | 상태 | 출처 |")
    lines.append("|---|---|---|---|---|")
    for r in fr["rows"]:
        age = f"{r['age_days']}일" if r["age_days"] is not None else "—"
        lines.append(f"| {r['name']} (`{r['slug']}`) | {r['as_of'] or '없음'} | {age} | "
                     f"{STATUS_ICON[r['status']]} | `{r['file']}` → `{r['field']}` |")
    lines.append("")
    lines.append(f"## 2. 외부 링크 감사")
    lines.append("")
    if lk.get("available"):
        lines.append(f"- 출처: `{lk['source']}` (기준 {lk.get('generated_at') or '미표기'})")
        lines.append(f"- 전체 {lk.get('total_unique_urls')} URL · OK {lk.get('ok')} · 리다이렉트 {lk.get('redirect')} · "
                     f"봇 차단 {lk.get('bot_blocked')} · 디렉터리 비공개 {lk.get('prefix_dir_denied') } · "
                     f"깨진 링크 {lk.get('broken')} · 서버 오류 {lk.get('server_error')} · 시간 초과 {lk.get('timeout')}")
        lines.append(f"- 상태: {STATUS_ICON[lk['status']]}")
    else:
        lines.append(f"- {lk.get('detail')}")
    lines.append("")
    lines.append("## 3. 오버레이 3종 용량 (50KB = 51,200 B 미만)")
    lines.append("")
    lines.append("| 게임 | 저장 번들 | 재계산 비압축 | gzip | 상태 |")
    lines.append("|---|---|---|---|---|")
    for r in ov["rows"]:
        stored = f"{r['stored_bytes']:,} B" if r["stored_bytes"] is not None else "—"
        raw = f"{r['raw_bytes']:,} B" if r["raw_bytes"] is not None else "—"
        gz = f"{r['gzip_bytes']:,} B" if r["gzip_bytes"] is not None else "—"
        lines.append(f"| {r['slug']} | {stored} | {raw} | {gz} | {STATUS_ICON[r['status']]} |")
    if ov.get("error"):
        lines.append("")
        lines.append(f"- 재계산 오류: {ov['error']}")
    lines.append("")
    lines.append("## 4. i18n 패리티 (ko/en/zh-Hant)")
    lines.append("")
    if i18.get("total_keys") is not None:
        cc = i18["counts"]
        lines.append(f"- 키 {i18['total_keys']} · 언어 {'/'.join(i18['languages'])} · "
                     f"셀 {i18['present_cells']}/{i18['expected_cells']} · 문제 {i18['problems_total']}건 "
                     f"(누락 {cc['missing']} · 빈 문자열 {cc['empty']} · 플레이스홀더 불일치 {cc['placeholder_mismatch']} · "
                     f"알 수 없는 언어 {cc['unknown_language']})")
        lines.append(f"- 상태: {STATUS_ICON[i18['status']]}")
    else:
        lines.append(f"- {i18.get('detail')}")
    lines.append("")
    lines.append("---")
    lines.append("생성: `scripts/ops_health_digest.py` · 로컬 저장소 파일만 읽음(네트워크 없음)")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="166-A: 실서비스 주간 운영 헬스 다이제스트")
    p.add_argument("--as-of", default=None, help="기준일 YYYY-MM-DD (기본: 오늘 KST)")
    p.add_argument("--out", type=Path, default=None, help="마크다운 요약을 이 파일에도 저장")
    p.add_argument("--json", action="store_true", help="마크다운 대신 JSON 요약 출력")
    p.add_argument("--strict", action="store_true", help="종합 상태가 OK 가 아니면 exit 1")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    as_of: date | None = None
    if args.as_of:
        as_of = _parse_date(args.as_of)
        if as_of is None:
            print(f"[ops_health_digest] --as-of 날짜 형식 오류: {args.as_of!r} (YYYY-MM-DD)", file=sys.stderr)
            return 2
    digest = build_digest(as_of)
    md = render_markdown(digest)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    if args.json:
        print(json.dumps(digest, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(md)
    if args.strict and digest["overall"] != "OK":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
