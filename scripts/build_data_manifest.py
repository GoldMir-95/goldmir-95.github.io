#!/usr/bin/env python3
"""168-A — 정적 데이터 번들 매니페스트 생성기 (`dist/data/manifest.json`).

`dist/data/**/*.json` (모든 정적 JSON 번들)의 SHA-256 · 바이트 크기 · 최종 갱신일 ·
스키마 버전을 한 장의 매니페스트로 모아 `dist/data/manifest.json` 에 쓴다.
`--check` 모드는 현재 파일과 매니페스트를 대조해 변경·누락·사라진 파일을 오류로 돌려준다.

    python3 scripts/build_data_manifest.py                 # dist/data/manifest.json 생성
    python3 scripts/build_data_manifest.py --check         # 대조(변경 없음 → 0)
    python3 scripts/build_data_manifest.py --out-dir /tmp/data --as-of 2026-12-27T18:00:00+09:00
    python3 scripts/build_data_manifest.py --check --json

항목 필드
  · path          — 스캔 루트 기준 상대 경로(posix)
  · sha256        — 파일 바이트의 SHA-256 64-hex
  · bytes         — 파일 바이트 크기
  · updated       — 최종 갱신일 YYYY-MM-DD (내용의 날짜 필드 → git 마지막 커밋 날짜 → mtime 순)
  · updated_source— 위 값의 출처 (content:<key> · git · mtime · unknown)
  · schema_version— 내용의 schema_version/schemaVersion (없으면 null)

이 파일은 읽기 전용 스캐너이고 `manifest.json` 하나만 새로 쓴다(다른 파일 무수정).
`scripts/build.py` 배선은 docs/168a-api-ratelimit-cluster-manifest.md §3 의 1줄을 참고한다.
종료 코드: 0 성공 · 1 --check 불일치 · 2 입력·스캔 오류.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent

KST = dt.timezone(dt.timedelta(hours=9))
MANIFEST_NAME = "manifest.json"
MANIFEST_KIND = "nexa-data-manifest"
MANIFEST_SCHEMA_VERSION = "1.0"
DEFAULT_OUT_DIR = ROOT / "dist" / "data"
DEFAULT_SOURCE_ROOT = ROOT / "data"
ALGORITHM = "sha256"

DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
UPDATED_KEYS: tuple[str, ...] = (
    "generated_at", "updated_at", "updated", "as_of", "data_checked", "verified_at",
    "patch_checked_at", "last_updated", "generated", "reference_date_kst", "date",
)
SCHEMA_KEYS: tuple[str, ...] = ("schema_version", "schemaVersion")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _iso_date(value: Any) -> str | None:
    """ISO 날짜/일시 문자열 → YYYY-MM-DD (실제 달력 날짜일 때만)."""
    if not isinstance(value, str):
        return None
    match = DATE_RE.match(value.strip())
    if not match:
        return None
    try:
        dt.date.fromisoformat(match.group(1))
    except ValueError:
        return None
    return match.group(1)


def _content_date(parsed: Any) -> tuple[str | None, str | None]:
    if not isinstance(parsed, dict):
        return None, None
    for key in UPDATED_KEYS:
        date = _iso_date(parsed.get(key))
        if date:
            return date, f"content:{key}"
    return None, None


def _schema_version(parsed: Any) -> str | None:
    if not isinstance(parsed, dict):
        return None
    for key in SCHEMA_KEYS:
        value = parsed.get(key)
        if value is None or isinstance(value, bool):
            continue
        if isinstance(value, (str, int, float)):
            text = str(value).strip()
            if text:
                return text
    return None


def _git_last_date(repo_root: pathlib.Path, rel_to_source: str) -> str | None:
    """`data/<rel>` 의 마지막 커밋 날짜(YYYY-MM-DD). git 저장소가 아니면 None."""
    if not (repo_root / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "log", "-1", "--format=%cs", "--", rel_to_source],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    date = _iso_date(proc.stdout.strip())
    return date


def _mtime_date(path: pathlib.Path) -> str:
    return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc).date().isoformat()


def discover_json_files(data_dir: pathlib.Path) -> list[pathlib.Path]:
    """스캔 루트 아래 모든 *.json — 루트의 manifest.json 자신만 제외한다."""
    manifest_path = (data_dir / MANIFEST_NAME).resolve()
    files = [
        p for p in data_dir.rglob("*.json")
        if p.is_file() and p.resolve() != manifest_path
    ]
    return sorted(files, key=lambda p: p.relative_to(data_dir).as_posix())


def build_entry(
    path: pathlib.Path,
    data_dir: pathlib.Path,
    *,
    repo_root: pathlib.Path = ROOT,
    source_root: pathlib.Path | None = DEFAULT_SOURCE_ROOT,
    use_git: bool = True,
) -> dict[str, Any]:
    raw = path.read_bytes()
    rel = path.relative_to(data_dir).as_posix()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON 파싱 실패 — {rel}: {exc}") from exc

    updated, updated_source = _content_date(parsed)
    if updated is None and use_git and source_root is not None:
        git_date = _git_last_date(repo_root, f"{source_root.name}/{rel}")
        if git_date:
            updated, updated_source = git_date, "git"
    if updated is None:
        updated, updated_source = _mtime_date(path), "mtime"

    return {
        "path": rel,
        "sha256": sha256_bytes(raw),
        "bytes": len(raw),
        "updated": updated,
        "updated_source": updated_source,
        "schema_version": _schema_version(parsed),
    }


def build_manifest(
    data_dir: pathlib.Path,
    *,
    as_of: str | None = None,
    repo_root: pathlib.Path = ROOT,
    source_root: pathlib.Path | None = DEFAULT_SOURCE_ROOT,
    use_git: bool = True,
) -> dict[str, Any]:
    """스캔 루트의 모든 JSON 으로 매니페스트 객체를 만든다(파일 쓰기는 하지 않는다)."""
    data_dir = pathlib.Path(data_dir)
    if not data_dir.is_dir():
        raise FileNotFoundError(f"스캔 디렉터리 없음: {data_dir}")
    files = discover_json_files(data_dir)
    entries = [
        build_entry(p, data_dir, repo_root=repo_root, source_root=source_root, use_git=use_git)
        for p in files
    ]
    generated_at = as_of or dt.datetime.now(KST).replace(microsecond=0).isoformat()
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "kind": MANIFEST_KIND,
        "generated_at": generated_at,
        "generator": "scripts/build_data_manifest.py",
        "algorithm": ALGORITHM,
        "count": len(entries),
        "total_bytes": sum(int(e["bytes"]) for e in entries),
        "files": entries,
    }


def write_manifest(
    data_dir: pathlib.Path = DEFAULT_OUT_DIR,
    *,
    manifest_path: pathlib.Path | None = None,
    as_of: str | None = None,
    repo_root: pathlib.Path = ROOT,
    source_root: pathlib.Path | None = DEFAULT_SOURCE_ROOT,
    use_git: bool = True,
) -> dict[str, Any]:
    """매니페스트를 만들어 manifest.json 으로 쓰고 그 객체를 돌려준다.

    `scripts/build.py` 의 1줄 배선용 진입점:
        import build_data_manifest; build_data_manifest.write_manifest()
    """
    manifest = build_manifest(
        data_dir, as_of=as_of, repo_root=repo_root, source_root=source_root, use_git=use_git,
    )
    target = pathlib.Path(manifest_path) if manifest_path else pathlib.Path(data_dir) / MANIFEST_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def check_manifest(
    data_dir: pathlib.Path,
    *,
    manifest_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """현재 스캔 루트와 매니페스트를 대조한다. 반환: {ok, errors, ...}."""
    data_dir = pathlib.Path(data_dir)
    target = pathlib.Path(manifest_path) if manifest_path else data_dir / MANIFEST_NAME
    result: dict[str, Any] = {
        "ok": False, "manifest": str(target), "count": 0, "checked": 0,
        "errors": [], "missing": [], "extra": [], "changed": [],
    }
    if not target.is_file():
        result["errors"].append(f"매니페스트 없음: {target}")
        return result
    try:
        manifest = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        result["errors"].append(f"매니페스트 JSON 파싱 실패: {exc}")
        return result
    if not isinstance(manifest, dict):
        result["errors"].append("매니페스트 최상위가 객체가 아닙니다")
        return result
    if manifest.get("kind") != MANIFEST_KIND:
        result["errors"].append(f"kind 불일치: {manifest.get('kind')!r} (기대 {MANIFEST_KIND!r})")
    if str(manifest.get("schema_version")) != MANIFEST_SCHEMA_VERSION:
        result["errors"].append(
            f"schema_version 불일치: {manifest.get('schema_version')!r} (기대 {MANIFEST_SCHEMA_VERSION!r})")
    entries = manifest.get("files")
    if not isinstance(entries, list):
        result["errors"].append("files 가 배열이 아닙니다")
        return result

    by_path: dict[str, dict[str, Any]] = {}
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            result["errors"].append(f"files[{idx}] 가 객체가 아닙니다")
            continue
        rel = entry.get("path")
        if not isinstance(rel, str) or not rel:
            result["errors"].append(f"files[{idx}] path 누락")
            continue
        if rel in by_path:
            result["errors"].append(f"files[{idx}] path 중복: {rel}")
            continue
        for required in ("sha256", "bytes"):
            if required not in entry:
                result["errors"].append(f"files[{idx}] ({rel}) {required} 누락")
        by_path[rel] = entry

    if data_dir.is_dir():
        current_files = discover_json_files(data_dir)
    else:
        result["errors"].append(f"스캔 디렉터리 없음: {data_dir}")
        current_files = []

    current_paths: set[str] = set()
    for path in current_files:
        rel = path.relative_to(data_dir).as_posix()
        current_paths.add(rel)
        entry = by_path.get(rel)
        if entry is None:
            result["missing"].append(rel)
            continue
        raw = path.read_bytes()
        digest = sha256_bytes(raw)
        if entry.get("sha256") != digest or entry.get("bytes") != len(raw):
            result["changed"].append({
                "path": rel,
                "manifest_sha256": entry.get("sha256"),
                "actual_sha256": digest,
                "manifest_bytes": entry.get("bytes"),
                "actual_bytes": len(raw),
            })
    for rel in by_path:
        if rel not in current_paths:
            result["extra"].append(rel)

    result["count"] = len(entries)
    result["checked"] = len(current_paths)
    if manifest.get("count") != len(entries):
        result["errors"].append(f"count 불일치: 매니페스트 {manifest.get('count')!r} ≠ files {len(entries)}")
    total = sum(int(e.get("bytes") or 0) for e in entries if isinstance(e, dict) and isinstance(e.get("bytes"), int))
    if manifest.get("total_bytes") != total:
        result["errors"].append(
            f"total_bytes 불일치: 매니페스트 {manifest.get('total_bytes')!r} ≠ files 합 {total}")
    for rel in result["missing"]:
        result["errors"].append(f"미등재 JSON: {rel}")
    for rel in result["extra"]:
        result["errors"].append(f"사라진 파일(매니페스트에만 있음): {rel}")
    for item in result["changed"]:
        result["errors"].append(
            f"변경됨: {item['path']} (sha256 {str(item['manifest_sha256'])[:12]}… → {item['actual_sha256'][:12]}…)")

    result["ok"] = not result["errors"]
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="168-A 정적 데이터 번들 매니페스트(dist/data/manifest.json)")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="스캔·출력 디렉터리 (기본 dist/data)")
    parser.add_argument("--manifest", default=None, help="매니페스트 경로 (기본 <out-dir>/manifest.json)")
    parser.add_argument("--check", action="store_true", help="생성하지 않고 현재 파일과 대조만 한다")
    parser.add_argument("--as-of", default=None, help="generated_at 고정값 ISO8601 (기본 지금 KST)")
    parser.add_argument("--no-git", action="store_true", help="git 커밋 날짜 조회를 하지 않는다(날짜는 content→mtime)")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    data_dir = pathlib.Path(args.out_dir)
    manifest_path = pathlib.Path(args.manifest) if args.manifest else None

    if args.check:
        report = check_manifest(data_dir, manifest_path=manifest_path)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        elif report["ok"]:
            print(f"[168a-manifest] OK — {report['checked']}개 JSON 일치 (manifest {report['count']}항목)")
        else:
            print(f"[168a-manifest] 불일치 {len(report['errors'])}건 — {data_dir}")
            for error in report["errors"]:
                print(f"  · {error}")
        return 0 if report["ok"] else 1

    if not data_dir.is_dir():
        print(f"[168a-manifest] 스캔 디렉터리 없음: {data_dir}", file=sys.stderr)
        return 2
    try:
        manifest = write_manifest(
            data_dir, manifest_path=manifest_path, as_of=args.as_of,
            use_git=not args.no_git,
        )
    except FileNotFoundError as exc:
        print(f"[168a-manifest] {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"[168a-manifest] {exc}", file=sys.stderr)
        return 2
    target = manifest_path or (data_dir / MANIFEST_NAME)
    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        print(f"[168a-manifest] {target} — {manifest['count']}개 JSON · {manifest['total_bytes']:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
