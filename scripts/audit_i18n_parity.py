#!/usr/bin/env python3
"""166-A: 3언어(ko/en/zh-Hant) i18n 키 100% 패리티 자동 감시기.

    python3 scripts/audit_i18n_parity.py                 # 요약 출력(문제 있으면 exit 1)
    python3 scripts/audit_i18n_parity.py --check         # CI 게이트용 — 문제 0건일 때만 exit 0
    python3 scripts/audit_i18n_parity.py --json          # 기계가 읽는 JSON 리포트
    python3 scripts/audit_i18n_parity.py --path data/i18n.json
    python3 scripts/audit_i18n_parity.py --prefix tft.   # 특정 접두사 키만 검사

검사 항목
  · missing              : 언어별 키 누락 (data/i18n.json languages 기준 전 언어)
  · empty                : 빈 문자열·공백만 있는 값, 문자열이 아닌 값
  · placeholder_mismatch : `{name}` 플레이스홀더 집합 불일치(기준 언어 default_language 대비)
  · unknown_language     : strings[k] 에 languages 목록 밖의 언어 키가 섞임

네트워크·외부 의존성 없음. 읽기 전용(파일을 쓰지 않음).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "data" / "i18n.json"
PLACEHOLDER_RE = re.compile(r"\{([A-Za-z0-9_][A-Za-z0-9_.-]*)\}")
PROBLEM_TYPES = ("missing", "empty", "placeholder_mismatch", "unknown_language")


def load_i18n(path: Path = DEFAULT_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def audit_i18n(payload: dict[str, Any], prefix: str | None = None) -> dict[str, Any]:
    """패리티 감사 결과 dict. problems 가 비어 있으면 ok=True."""
    languages = [str(lang) for lang in (payload.get("languages") or [])]
    default_language = str(payload.get("default_language") or (languages[1] if len(languages) > 1 else ""))
    strings = payload.get("strings")
    problems: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()

    if not isinstance(strings, dict):
        problems.append({"type": "empty", "key": "$", "language": None, "detail": "payload.strings 가 객체가 아님"})
        counts["empty"] += 1
        strings = {}
    if not languages:
        problems.append({"type": "missing", "key": "$", "language": None, "detail": "payload.languages 가 비어 있음"})
        counts["missing"] += 1
    if default_language not in languages:
        problems.append({"type": "missing", "key": "$", "language": None,
                         "detail": f"default_language {default_language!r} 가 languages 에 없음"})
        counts["missing"] += 1
    basis = default_language if default_language in languages else (languages[0] if languages else "")

    keys = sorted(strings)
    if prefix:
        keys = [k for k in keys if k.startswith(prefix)]

    present_cells = 0
    expected_cells = len(keys) * len(languages)
    missing_examples: list[str] = []
    empty_examples: list[str] = []
    placeholder_examples: list[str] = []

    for key in keys:
        entry = strings.get(key)
        if not isinstance(entry, dict):
            problems.append({"type": "empty", "key": key, "language": None,
                             "detail": f"값이 언어 객체가 아님: {type(entry).__name__}"})
            counts["empty"] += 1
            continue
        for extra in sorted(set(entry) - set(languages)):
            problems.append({"type": "unknown_language", "key": key, "language": extra,
                             "detail": f"languages {languages} 목록 밖의 언어 키 {extra!r}"})
            counts["unknown_language"] += 1
        placeholders_by_lang: dict[str, set[str]] = {}
        for lang in languages:
            if lang not in entry:
                problems.append({"type": "missing", "key": key, "language": lang,
                                 "detail": f"{lang} 번역 키 누락"})
                counts["missing"] += 1
                if len(missing_examples) < 20:
                    missing_examples.append(f"{key}.{lang}")
                continue
            value = entry.get(lang)
            if not isinstance(value, str) or not value.strip():
                problems.append({"type": "empty", "key": key, "language": lang,
                                 "detail": "빈 문자열" if isinstance(value, str) else f"문자열 아님({type(value).__name__})"})
                counts["empty"] += 1
                if len(empty_examples) < 20:
                    empty_examples.append(f"{key}.{lang}")
                continue
            present_cells += 1
            placeholders_by_lang[lang] = set(PLACEHOLDER_RE.findall(value))

        if basis in placeholders_by_lang:
            base_ph = placeholders_by_lang[basis]
            for lang in languages:
                if lang == basis or lang not in placeholders_by_lang:
                    continue
                got = placeholders_by_lang[lang]
                if got != base_ph:
                    lacking = sorted(base_ph - got)
                    extra_ph = sorted(got - base_ph)
                    detail = (f"{basis} 기준 플레이스홀더 불일치 — 누락 {lacking or '없음'} · "
                              f"추가 {extra_ph or '없음'}")
                    problems.append({"type": "placeholder_mismatch", "key": key, "language": lang, "detail": detail})
                    counts["placeholder_mismatch"] += 1
                    if len(placeholder_examples) < 20:
                        placeholder_examples.append(f"{key}.{lang}: {detail}")

    by_prefix: Counter[str] = Counter()
    for key in keys:
        by_prefix[key.split(".", 1)[0]] += 1

    key_digest = hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()[:16]
    return {
        "ok": not problems,
        "languages": languages,
        "default_language": default_language,
        "prefix": prefix,
        "total_keys": len(keys),
        "expected_cells": expected_cells,
        "present_cells": present_cells,
        "problems_total": len(problems),
        "counts": {t: counts.get(t, 0) for t in PROBLEM_TYPES},
        "problems": problems,
        "examples": {
            "missing": missing_examples,
            "empty": empty_examples,
            "placeholder_mismatch": placeholder_examples,
        },
        "by_prefix": dict(sorted(by_prefix.items())),
        "key_digest": key_digest,
    }


def format_text(report: dict[str, Any]) -> str:
    counts = report["counts"]
    langs = "/".join(report["languages"])
    if report["ok"]:
        return (
            f"[audit_i18n_parity] OK · 키 {report['total_keys']} · 언어 {langs} · "
            f"셀 {report['present_cells']}/{report['expected_cells']} · 누락 0 · 빈 문자열 0 · "
            f"플레이스홀더 불일치 0 · 알 수 없는 언어 0"
        )
    lines = [
        f"[audit_i18n_parity] 오류 {report['problems_total']}건 · 키 {report['total_keys']} · 언어 {langs} — "
        f"missing {counts['missing']} · empty {counts['empty']} · "
        f"placeholder_mismatch {counts['placeholder_mismatch']} · unknown_language {counts['unknown_language']}"
    ]
    for p in report["problems"][:80]:
        where = f"{p['key']}.{p['language']}" if p.get("language") else p["key"]
        lines.append(f"  · [{p['type']}] {where} — {p['detail']}")
    if report["problems_total"] > 80:
        lines.append(f"  … 외 {report['problems_total'] - 80}건 (전체는 --json)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="166-A: 3언어 i18n 키 100% 패리티 자동 감시기")
    p.add_argument("--check", action="store_true", help="게이트 모드 — 문제 0건이면 exit 0, 있으면 exit 1")
    p.add_argument("--json", action="store_true", help="기계가 읽는 JSON 리포트 출력")
    p.add_argument("--path", type=Path, default=DEFAULT_PATH, help="i18n JSON 경로(기본 data/i18n.json)")
    p.add_argument("--prefix", default=None, help="이 접두사로 시작하는 키만 검사(예: tft.)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        payload = load_i18n(args.path)
    except (OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "problems_total": 1, "problems": [
                {"type": "empty", "key": "$", "language": None, "detail": f"읽기 실패: {exc}"}]},
                ensure_ascii=False, indent=2))
        else:
            print(f"[audit_i18n_parity] i18n 파일을 읽지 못했습니다: {exc}", file=sys.stderr)
        return 1

    report = audit_i18n(payload, prefix=args.prefix)
    report["file"] = str(args.path)
    report["schema_version"] = payload.get("schema_version")
    report["updated_at"] = payload.get("updated_at")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_text(report))
    if args.check:
        return 0 if report["ok"] else 1
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
