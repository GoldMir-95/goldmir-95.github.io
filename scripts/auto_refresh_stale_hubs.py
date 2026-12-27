#!/usr/bin/env python3
"""174-A — 3대 주력 허브(LoL·TFT·실버 팰리스) 14일 stale 경계 감지 · 데이터 신선도 자가 치유 오케스트레이터.

    python3 scripts/auto_refresh_stale_hubs.py                       # --dry-run 기본
    python3 scripts/auto_refresh_stale_hubs.py --dry-run --json
    python3 scripts/auto_refresh_stale_hubs.py --as-of "2026-12-27 21:00"
    python3 scripts/auto_refresh_stale_hubs.py --apply               # 경계 임박·stale 일 때만 실행
    python3 scripts/auto_refresh_stale_hubs.py --apply --json
    python3 scripts/auto_refresh_stale_hubs.py --apply --force       # 신선도 무관 전체 실행

감지
  · 대상은 3대 주력 허브 `lol` · `tft` · `silver-palace` 뿐이다.
  · 기준일(checked_at)은 각 허브 원본에서 읽는다(레지스트리 값과 대조만 한다):
      - LoL       site/extra/lol/index.html #lol-data → dataChecked.date
      - TFT       site/extra/tft/index.html #tft-data → patch.checked
      - 실버 팰리스 data/game-data/silver-palace/meta.json → checked_at
  · 임계(stale_after_days)는 data/patch-pipeline.json 의 게임별 값(없으면 14일).
  · 경과 일수 age = as_of 날짜(KST) − checked_at.
      age > stale_after_days                 → stale     (due)
      age ≥ stale_after_days − warn_within   → due_soon  (경계 임박 · due)
      그 외                                   → fresh
    기본 warn_within = 7일(14일 경계까지 D-7 이내 = 쿠폰 D-7 임박 관례와 같은 폭).

파이프라인 (고정 순서 6단계)
  1. scripts/sync_lol_meta.py                 (scope lol)
  2. scripts/sync_tft_meta.py --write         (scope tft)
  3. scripts/compute_meta_deltas.py --write   (global)
  4. scripts/build_patch_digest.py --write    (global)
  5. scripts/build_overlay_bundle.py          (global)
  6. scripts/build_data_manifest.py           (global)

  · 실제 존재하지 않는 스크립트는 **not_present 로 정직하게 표기**하고 건너뛴다(빈 파일·가짜 산출물 생성 금지).
  · 2·3번의 --write 는 저장까지 해야 갱신이 의미가 있어서 붙인다(없으면 계산만 하고 파일을 쓰지 않는다).
  · hub-scoped 단계는 그 허브가 due 일 때만 실행한다. global 단계는 hub-scoped 단계가 하나라도
    실행될 때만(또는 --force) 실행한다 — 실버 팰리스는 자동 동기화 스크립트가 없어 due 여도
    'manual' 로 기록하고, 동기화 가능한 허브가 due 가 아니면 파이프라인 전체를 건너뛴다.

원복 가드 (--apply)
  · 실행 직전에 파이프라인이 바꿀 수 있는 경로를 임시 백업한다:
      WATCH_PATHS = data/ · site/static/js/lol-solo-data.js · overlay-app/api/generated/ · dist/data/
  · 어느 단계든 0 이 아닌 종료 코드·타임아웃·실행 오류면 **즉시 중단**하고 백업으로 되돌린다
    (그 사이 새로 생긴 파일은 삭제). 되돌린 뒤 status=rolled_back · exit 1.

산출
  · --json: 표준출력에 JSON 하나만(로그·자식 stdout 은 섞지 않는다). 요약은 결정적이다.
  · 종료 코드: 0 정상(dry-run · no_action_needed · manual_required · applied) · 1 rolled_back · 2 입력 오류.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))

SCHEMA_VERSION = "174a-orchestrator-1.0"
REGISTRY = "data/patch-pipeline.json"
PRIMARY_HUBS = ("lol", "tft", "silver-palace")
DEFAULT_STALE_DAYS = 14
DEFAULT_WARN_WITHIN = 7
DEFAULT_STEP_TIMEOUT = 300

# 허브별 기준일 원본(레지스트리 checked_at 과 대조만 하고, 실제 신선도는 허브 원본으로 판정한다)
HUB_SOURCES = {
    "lol": {"file": "site/extra/lol/index.html", "script_id": "lol-data", "kind": "html_json",
            "path": ("dataChecked", "date")},
    "tft": {"file": "site/extra/tft/index.html", "script_id": "tft-data", "kind": "html_json",
            "path": ("patch", "checked")},
    "silver-palace": {"file": "data/game-data/silver-palace/meta.json", "kind": "json",
                      "path": ("checked_at",)},
}
DEFAULT_LABELS = {"lol": "LoL 증바람", "tft": "TFT", "silver-palace": "실버 팰리스"}

# 고정 파이프라인 순서 — 이 순서를 바꾸지 않는다(다운스트림이 앞 단계 산출물을 읽는다).
PIPELINE = (
    {"order": 1, "script": "scripts/sync_lol_meta.py", "args": [], "scope": "lol", "sync": True},
    {"order": 2, "script": "scripts/sync_tft_meta.py", "args": ["--write"], "scope": "tft", "sync": True},
    {"order": 3, "script": "scripts/compute_meta_deltas.py", "args": ["--write"], "scope": "global", "sync": False},
    {"order": 4, "script": "scripts/build_patch_digest.py", "args": ["--write"], "scope": "global", "sync": False},
    {"order": 5, "script": "scripts/build_overlay_bundle.py", "args": [], "scope": "global", "sync": False},
    {"order": 6, "script": "scripts/build_data_manifest.py", "args": [], "scope": "global", "sync": False},
)
SYNCABLE_HUBS = tuple(step["scope"] for step in PIPELINE if step["sync"])

# 실행으로 바뀔 수 있는 경로 — 원복 가드가 임시 백업·복원하는 범위
WATCH_PATHS = (
    "data",
    "site/static/js/lol-solo-data.js",
    "overlay-app/api/generated",
    "dist/data",
)

DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


# --------------------------------------------------------------------------- #
# 기본 유틸
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO 문자열 → KST aware datetime. 생략 시 지금 KST."""
    if not text:
        return datetime.now(KST).replace(microsecond=0)
    s = str(text).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mi = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        return datetime(y, mo, d, hh, mi, ss, tzinfo=KST)
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


def fmt_as_of(now: datetime) -> str:
    return now.astimezone(KST).isoformat(timespec="seconds")


def parse_ymd(value: object) -> date | None:
    m = DATE_RE.match(str(value or "").strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_json_block(html: str, script_id: str) -> dict:
    """허브 인라인 JSON 블록(`<script id="..." type="application/json">`)을 읽는다."""
    m = re.search(r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>',
                  html, re.S)
    if not m:
        raise ValueError(f"#{script_id} JSON 블록을 찾지 못했습니다")
    obj = json.loads(m.group(1))
    if not isinstance(obj, dict):
        raise ValueError(f"#{script_id} JSON 최상위가 객체가 아닙니다")
    return obj


def _dig(obj: object, path: tuple[str, ...]) -> object:
    cur: object = obj
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def hub_checked_at(slug: str, root: Path) -> tuple[str | None, str | None]:
    """(checked_at, error) — 허브 원본에서 기준일을 읽는다. 없으면 (None, 사유)."""
    src = HUB_SOURCES.get(slug)
    if not src:
        return None, f"{slug}: 기준일 원본 정의 없음"
    path = root / src["file"]
    if not path.is_file():
        return None, f"{slug}: 허브 파일 {src['file']} 없음"
    try:
        text = path.read_text(encoding="utf-8")
        if src["kind"] == "html_json":
            data = extract_json_block(text, src["script_id"])
        else:
            data = json.loads(text)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return None, f"{slug}: {src['file']} 읽기 실패 — {exc}"
    val = _dig(data, src["path"])
    d = parse_ymd(val)
    if d is None:
        return None, f"{slug}: {src['file']} 에 기준일({'.'.join(src['path'])}) 형식 값이 없음 ({val!r})"
    return d.isoformat(), None


def load_registry(root: Path) -> tuple[dict | None, str | None]:
    path = root / REGISTRY
    if not path.is_file():
        return None, f"레지스트리 {REGISTRY} 없음"
    try:
        obj = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return None, f"레지스트리 {REGISTRY} 읽기 실패 — {exc}"
    if not isinstance(obj, dict):
        return None, f"레지스트리 {REGISTRY} 최상위가 객체가 아님"
    return obj, None


# --------------------------------------------------------------------------- #
# 감지
# --------------------------------------------------------------------------- #
def detect_hubs(root: Path, as_of: datetime, warn_within: int = DEFAULT_WARN_WITHIN) -> tuple[list[dict], list[dict]]:
    """허브 3종의 신선도 상태를 계산한다. (hubs, findings)"""
    as_of_date = as_of.astimezone(KST).date()
    registry, reg_err = load_registry(root)
    findings: list[dict] = []

    def add(rule: str, level: str, message: str, game: str | None = None) -> None:
        f: dict = {"rule": rule, "level": level, "message": message}
        if game:
            f["game"] = game
        findings.append(f)

    if reg_err:
        add("SH1", "error", reg_err)
    reg_games = (registry or {}).get("games") if isinstance(registry, dict) else {}
    if not isinstance(reg_games, dict):
        reg_games = {}

    hubs: list[dict] = []
    for slug in PRIMARY_HUBS:
        meta = reg_games.get(slug) if isinstance(reg_games.get(slug), dict) else {}
        label = meta.get("label") or DEFAULT_LABELS[slug]
        reg_checked_raw = meta.get("checked_at")
        reg_checked = parse_ymd(reg_checked_raw)
        actual_raw, err = hub_checked_at(slug, root)
        actual = parse_ymd(actual_raw)

        if err:
            add("SH9", "warn", f"허브 기준일 원본을 읽지 못했습니다 — {err}", slug)
        checked = actual or reg_checked
        source = "hub" if actual else ("registry" if reg_checked else "none")

        if checked and reg_checked and actual and actual != reg_checked:
            add("SH3", "warn",
                f"{label}: 허브 기준일 {actual.isoformat()} ≠ 레지스트리 {reg_checked.isoformat()}", slug)

        stale_days = meta.get("stale_after_days", DEFAULT_STALE_DAYS)
        if not isinstance(stale_days, int) or isinstance(stale_days, bool) or not (1 <= stale_days <= 60):
            add("SH10", "warn",
                f"{label}: stale_after_days 가 1~60 정수 아님({stale_days!r}) — 기본 {DEFAULT_STALE_DAYS}일 사용", slug)
            stale_days = DEFAULT_STALE_DAYS

        hub: dict = {
            "slug": slug,
            "label": label,
            "source": HUB_SOURCES[slug]["file"],
            "checked_at": checked.isoformat() if checked else None,
            "checked_at_source": source,
            "registry_checked_at": reg_checked.isoformat() if reg_checked else None,
            "checked_at_matches_registry": (
                None if (actual is None or reg_checked is None) else actual == reg_checked
            ),
            "stale_after_days": stale_days,
            "age_days": None,
            "remaining_days": None,
            "state": "unknown",
            "due": False,
            "stale": False,
        }
        if checked is None:
            add("SH2", "error", f"{label}: 기준일을 허브·레지스트리 어디에서도 읽지 못했습니다", slug)
            hubs.append(hub)
            continue

        age = (as_of_date - checked).days
        remaining = stale_days - age
        hub["age_days"] = age
        hub["remaining_days"] = remaining
        if age < 0:
            hub["state"] = "future"
            add("SH4", "error", f"{label}: 기준일 {checked.isoformat()} 이 기준일(as_of {as_of_date.isoformat()})보다 미래", slug)
        elif age > stale_days:
            hub["state"] = "stale"
            hub["stale"] = True
            hub["due"] = True
            add("SH5", "warn",
                f"{label}: 기준일 {checked.isoformat()} 경과 {age}일 > 임계 {stale_days}일 — stale (재확인 필요)", slug)
        elif age >= stale_days - warn_within:
            hub["state"] = "due_soon"
            hub["due"] = True
            add("SH6", "warn",
                f"{label}: 기준일 {checked.isoformat()} 경과 {age}일 — {stale_days}일 경계까지 {remaining}일 남음 (경계 임박)",
                slug)
        else:
            hub["state"] = "fresh"
        hubs.append(hub)
    return hubs, findings


# --------------------------------------------------------------------------- #
# 파이프라인 계획 · 실행
# --------------------------------------------------------------------------- #
def script_present(root: Path, script: str) -> bool:
    p = root / script
    return p.is_file() and p.stat().st_size > 0


def command_of(step: dict) -> str:
    return "python3 " + " ".join([step["script"], *step["args"]])


def build_plan(root: Path, hubs: list[dict], *, force: bool, findings: list[dict]) -> tuple[list[dict], bool]:
    """단계별 상태 계획. 반환: (plan steps, refresh_needed)"""
    by_slug = {h["slug"]: h for h in hubs}
    due_slugs = [h["slug"] for h in hubs if h["due"]]
    refresh_needed = bool(due_slugs) or force

    plan: list[dict] = []
    for step in PIPELINE:
        present = script_present(root, step["script"])
        if not present:
            findings.append({"rule": "SH8", "level": "warn",
                             "message": f"{step['script']} 없음 — not_present (건너뜀 · 대체 산출물을 지어내지 않음)"})
        plan.append({
            "order": step["order"],
            "script": step["script"],
            "args": list(step["args"]),
            "scope": step["scope"],
            "command": command_of(step),
            "present": present,
            "status": None,
            "returncode": None,
            "stdout_tail": "",
            "stderr_tail": "",
            "error": None,
        })

    # hub-scoped 단계 결정
    for row in plan:
        if row["scope"] == "global":
            continue
        hub = by_slug.get(row["scope"]) or {}
        if not row["present"]:
            row["status"] = "not_present"
        elif not refresh_needed:
            row["status"] = "skipped_not_due"
        elif force or hub.get("due"):
            row["status"] = "would_run"
        else:
            row["status"] = "skipped_hub_fresh"

    upstream_active = any(r["status"] == "would_run" for r in plan if r["scope"] != "global")
    for row in plan:
        if row["scope"] != "global":
            continue
        if not row["present"]:
            row["status"] = "not_present"
        elif not refresh_needed:
            row["status"] = "skipped_not_due"
        elif force or upstream_active:
            row["status"] = "would_run"
        else:
            # 경계 임박 허브가 동기화 불가(실버 팰리스 등)뿐 — 앞 단계가 하나도 안 돌므로 전역 단계도 돌리지 않는다
            row["status"] = "skipped_no_upstream_refresh"
    return plan, refresh_needed


def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy_snapshot(root: Path, rel_paths: tuple[str, ...], snap_dir: Path) -> tuple[list[dict], dict]:
    """백업 복사본을 만들고 (snap_items, hashes before) 반환."""
    items: list[dict] = []
    hashes: dict[str, str] = {}
    for idx, rel in enumerate(rel_paths):
        path = root / rel
        if not path.exists():
            items.append({"rel": rel, "existed": False, "kind": None, "backup": None})
            continue
        kind = "dir" if path.is_dir() else "file"
        backup_name = f"item-{idx}"
        backup_path = snap_dir / backup_name
        if kind == "dir":
            shutil.copytree(path, backup_path, symlinks=True)
            for f in sorted(path.rglob("*")):
                if f.is_file():
                    hashes[f.relative_to(root).as_posix()] = _hash_file(f)
        else:
            shutil.copy2(path, backup_path)
            hashes[rel] = _hash_file(path)
        items.append({"rel": rel, "existed": True, "kind": kind, "backup": backup_name})
    return items, hashes


def _hash_tree(root: Path, rel_paths: tuple[str, ...]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in rel_paths:
        path = root / rel
        if path.is_dir():
            for f in sorted(path.rglob("*")):
                if f.is_file():
                    hashes[f.relative_to(root).as_posix()] = _hash_file(f)
        elif path.is_file():
            hashes[rel] = _hash_file(path)
    return hashes


def diff_hashes(before: dict[str, str], after: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    for key in sorted(set(before) | set(after)):
        b, a = before.get(key), after.get(key)
        if b is None and a is not None:
            out.append({"path": key, "change": "added"})
        elif b is not None and a is None:
            out.append({"path": key, "change": "removed"})
        elif b != a:
            out.append({"path": key, "change": "modified"})
    return out


def restore_snapshot(root: Path, items: list[dict], snap_dir: Path) -> dict:
    """백업에서 WATCH_PATHS 를 정확히 실행 전 상태로 되돌린다."""
    restored_files = 0
    removed_files = 0
    for item in items:
        path = root / item["rel"]
        if path.exists() or path.is_symlink():
            if path.is_dir() and not path.is_symlink():
                removed_files += sum(1 for f in path.rglob("*") if f.is_file())
                shutil.rmtree(path)
            else:
                removed_files += 1
                path.unlink()
        if item["existed"]:
            backup_path = snap_dir / item["backup"]
            if item["kind"] == "dir":
                shutil.copytree(backup_path, path, symlinks=True)
                restored_files += sum(1 for f in path.rglob("*") if f.is_file())
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_path, path)
                restored_files += 1
    return {"restored_files": restored_files, "removed_new_files": removed_files}


def _tail(text: str | None, limit: int = 800) -> str:
    if not text:
        return ""
    t = text.strip()
    return t[-limit:]


def run_step(root: Path, row: dict, timeout: int) -> tuple[bool, str | None]:
    cmd = [sys.executable, str(root / row["script"]), *row["args"]]
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    try:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        row["returncode"] = None
        row["stdout_tail"] = _tail(exc.stdout if isinstance(exc.stdout, str) else "")
        row["stderr_tail"] = _tail(exc.stderr if isinstance(exc.stderr, str) else "")
        row["error"] = f"timeout after {timeout}s"
        return False, row["error"]
    except OSError as exc:
        row["error"] = f"spawn failed: {exc}"
        return False, row["error"]
    row["returncode"] = proc.returncode
    row["stdout_tail"] = _tail(proc.stdout)
    row["stderr_tail"] = _tail(proc.stderr)
    if proc.returncode != 0:
        row["error"] = f"exit code {proc.returncode}"
        return False, row["error"]
    return True, None


# --------------------------------------------------------------------------- #
# 요약
# --------------------------------------------------------------------------- #
def trigger_summary(hubs: list[dict]) -> dict:
    due = [h["slug"] for h in hubs if h["due"]]
    syncable = [s for s in due if s in SYNCABLE_HUBS]
    manual = [s for s in due if s not in SYNCABLE_HUBS]
    return {"refresh_needed": bool(due), "hubs": due, "syncable_hubs": syncable, "manual_hubs": manual}


def orchestrate(root: Path, *, as_of: datetime, apply: bool, force: bool,
                warn_within: int, timeout: int) -> tuple[dict, int]:
    hubs, findings = detect_hubs(root, as_of, warn_within=warn_within)
    plan, refresh_needed = build_plan(root, hubs, force=force, findings=findings)
    trig = trigger_summary(hubs)

    for slug in trig["manual_hubs"]:
        label = next((h["label"] for h in hubs if h["slug"] == slug), slug)
        findings.append({"rule": "SH7", "level": "warn",
                         "message": f"{label}: 자동 동기화 스크립트 없음 — due 상태({slug})라 수동 기준일 확인·갱신이 필요합니다",
                         "game": slug})

    summary: dict = {
        "schema_version": SCHEMA_VERSION,
        "tool": "auto_refresh_stale_hubs",
        "mode": "apply" if apply else "dry-run",
        "as_of": fmt_as_of(as_of),
        "as_of_date": as_of.astimezone(KST).date().isoformat(),
        "thresholds": {"stale_after_days": DEFAULT_STALE_DAYS, "warn_within_days": warn_within},
        "hubs": hubs,
        "trigger": {**trig, "force": bool(force)},
        "pipeline_order": [s["script"] for s in PIPELINE],
        "pipeline": plan,
        "findings": findings,
        "changed_files": [],
        "backup": None,
        "status": "dry_run",
        "incomplete": False,
        "exit_code": 0,
    }

    executed = False
    exit_code = 0
    failed_row: dict | None = None

    if apply:
        if not refresh_needed:
            summary["status"] = "no_action_needed"
        else:
            runnable = [r for r in plan if r["status"] == "would_run"]
            if not runnable:
                summary["status"] = "manual_required"
                summary["incomplete"] = True
            else:
                executed = True
                snap_dir = Path(tempfile.mkdtemp(prefix="nexa-174a-backup-"))
                try:
                    items, before = _copy_snapshot(root, WATCH_PATHS, snap_dir)
                    summary["backup"] = {
                        "watched": list(WATCH_PATHS),
                        "files_backed_up": len(before),
                        "restored": False,
                    }
                    ok = True
                    for row in runnable:
                        row["status"] = "would_run"
                    for row in runnable:
                        step_ok, _err = run_step(root, row, timeout)
                        if step_ok:
                            row["status"] = "ran"
                            continue
                        row["status"] = "failed"
                        ok = False
                        failed_row = row
                        break
                    if not ok:
                        for row in runnable:
                            if row["status"] == "would_run":
                                row["status"] = "not_run_after_failure"
                        restore = restore_snapshot(root, items, snap_dir)
                        after = _hash_tree(root, WATCH_PATHS)
                        summary["backup"].update(restore)
                        summary["backup"]["restored"] = True
                        summary["changed_files"] = diff_hashes(before, after)
                        summary["status"] = "rolled_back"
                        summary["exit_code"] = 1
                        exit_code = 1
                    else:
                        after = _hash_tree(root, WATCH_PATHS)
                        summary["changed_files"] = diff_hashes(before, after)
                        summary["status"] = "applied"
                        if any(r["status"] == "not_present" for r in plan):
                            summary["incomplete"] = True
                finally:
                    shutil.rmtree(snap_dir, ignore_errors=True)

    if failed_row is not None:
        findings.append({"rule": "SH11", "level": "error",
                         "message": f"step {failed_row['order']} {failed_row['script']} 실패({failed_row['error']}) — 즉시 중단·원복 완료"})
    summary["ok"] = exit_code == 0
    summary["exit_code"] = exit_code
    return summary, exit_code


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def _fmt_val(v: object) -> str:
    return "—" if v is None else str(v)


def render_text(summary: dict) -> str:
    lines: list[str] = []
    lines.append(f"[174a] 모드 {summary['mode']} · 기준 {summary['as_of']} · 상태 {summary['status']}")
    lines.append("허브:")
    for h in summary["hubs"]:
        lines.append(
            f"  - {h['label']}({h['slug']}): 기준일 {_fmt_val(h['checked_at'])} · 경과 {_fmt_val(h['age_days'])}일 · "
            f"남은 {_fmt_val(h['remaining_days'])}일 / {h['stale_after_days']}일 → {h['state']}"
            + (" (due)" if h["due"] else "")
        )
    lines.append("파이프라인:")
    for row in summary["pipeline"]:
        lines.append(f"  {row['order']}. {row['command']} [{row['scope']}] → {row['status']}")
    if summary["findings"]:
        lines.append("발견:")
        for f in summary["findings"]:
            lines.append(f"  - [{f['level']}] {f['rule']} {f['message']}")
    if summary["mode"] == "apply":
        ch = summary["changed_files"]
        lines.append(f"변경 파일 {len(ch)}개" + (": " + ", ".join(f"{c['path']}({c['change']})" for c in ch[:12]) if ch else ""))
        if summary["backup"]:
            b = summary["backup"]
            lines.append(f"백업 {b['files_backed_up']}파일 · 복원여부 {b['restored']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="174-A 3대 주력 허브 14일 stale 경계 감지 · 데이터 신선도 오케스트레이터 (기본 --dry-run)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="감지·계획만 하고 아무것도 실행/수정하지 않는다 (기본)")
    mode.add_argument("--apply", action="store_true", help="due 허브가 있으면 파이프라인을 순차 실행(실패 시 원복)")
    ap.add_argument("--force", action="store_true", help="신선도와 무관하게 실행(--apply 와 함께 쓸 때 실제 실행)")
    ap.add_argument("--json", action="store_true", help="표준출력에 JSON 요약 하나만 출력")
    ap.add_argument("--as-of", default=None, help="기준 시각 YYYY-MM-DD[ HH:MM] (KST). 생략 시 지금")
    ap.add_argument("--root", default=None, help="저장소 루트 대신 읽을 디렉터리 (테스트용)")
    ap.add_argument("--warn-within", type=int, default=DEFAULT_WARN_WITHIN,
                    help=f"stale 경계 임박 창(일, 기본 {DEFAULT_WARN_WITHIN}) — age ≥ stale_after_days − 이 값이면 due_soon")
    ap.add_argument("--step-timeout", type=int, default=DEFAULT_STEP_TIMEOUT,
                    help=f"단계당 제한 시간(초, 기본 {DEFAULT_STEP_TIMEOUT})")
    args = ap.parse_args(argv)

    if args.warn_within < 0 or args.warn_within > 60:
        print("[174a] --warn-within 은 0~60 정수여야 합니다", file=sys.stderr)
        return 2
    if args.step_timeout <= 0:
        print("[174a] --step-timeout 은 양수여야 합니다", file=sys.stderr)
        return 2
    try:
        as_of = parse_as_of(args.as_of)
    except ValueError as exc:
        print(f"[174a] --as-of 형식 오류: {exc}", file=sys.stderr)
        return 2
    root = Path(args.root).resolve() if args.root else ROOT
    if not root.is_dir():
        print(f"[174a] --root 디렉터리 없음: {root}", file=sys.stderr)
        return 2

    summary, exit_code = orchestrate(
        root, as_of=as_of, apply=bool(args.apply), force=bool(args.force),
        warn_within=args.warn_within, timeout=args.step_timeout)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=False))
    else:
        print(render_text(summary))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
