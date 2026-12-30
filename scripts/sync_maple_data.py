#!/usr/bin/env python3
"""235-A — 메이플스토리 허브 `#maple-data` → data/maplestory/maple-data.json 자동 동기화.

`site/extra/maplestory/index.html` 의 `<script id="maple-data" type="application/json">` JSON 이
메이플 데이터의 SSOT(단일 원본)다. 이 스크립트는 그 원본을 **읽기만** 해서
`data/maplestory/maple-data.json` 사본(통합검색 11번째 소스)과 비교·동기화한다.

    python3 scripts/sync_maple_data.py --check   # 드리프트 검사만: 0=일치, 1=불일치
    python3 scripts/sync_maple_data.py           # 다르면 재추출해 저장, 같으면 무변경
    python3 scripts/sync_maple_data.py --json    # 결과를 JSON 한 줄로 출력

지키는 선
  · 허브 파일(site/extra/maplestory/index.html)은 절대 쓰지 않는다.
  · 사본이 허브에서 옮기는 필드는 bosses·jobs·patch 와 그것에서 파생한 counts 뿐이다
    (허브에만 있는 classes·routine 은 옮기지 않는다 — 사본의 기존 형태 유지).
  · schema_version·game·source·note 는 사본 소유 메타이고, extracted_at(추출일)은
    내용이 달라 다시 저장할 때만 KST 오늘로 갱신한다. 내용이 같으면 파일을 다시 쓰지 않는다.
  · 허브에 #maple-data 가 없거나 JSON 이 깨졌거나 bosses·jobs·patch 형태가 아니면 exit 2.

종료 코드: 0 = 일치(--check) 또는 저장 완료, 1 = --check 불일치, 2 = 입력 오류.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB_REL = "site/extra/maplestory/index.html"
TARGET_REL = "data/maplestory/maple-data.json"
KST = dt.timezone(dt.timedelta(hours=9))

SOURCE = "site/extra/maplestory/index.html#maple-data"
SCHEMA_VERSION = 1
GAME = "maplestory"
DEFAULT_NOTE = (
    "허브 site/extra/maplestory/index.html <script id=\"maple-data\"> 의 bosses·jobs·patch 를 "
    "그대로 옮긴 읽기 전용 사본이다. 원본이 바뀌면 scripts/sync_maple_data.py --check 와 "
    "tests/232a·tests/235a 가 불일치를 잡는다(허브 SSOT)."
)

# 사본에서 허브 값과 대조하는 필드(메타 extracted_at·note 는 제외)
COMPARED_KEYS = ("schema_version", "game", "source", "patch", "counts", "bosses", "jobs")
TARGET_KEYS = ("schema_version", "game", "source", "extracted_at", "note", "patch", "counts", "bosses", "jobs")

_MAPLE_DATA_RE = re.compile(
    r'<script\s+id="maple-data"\s+type="application/json">(.*?)</script>', re.S)


class MapleSyncError(Exception):
    """허브·사본 입력이 계약을 어길 때(exit 2)."""


def today_kst() -> str:
    return dt.datetime.now(KST).strftime("%Y-%m-%d")


def extract_hub_maple_data(hub_path: Path) -> dict:
    """허브 HTML 의 #maple-data JSON 을 읽는다(허브는 읽기 전용)."""
    try:
        html = hub_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise MapleSyncError(f"허브 파일을 읽을 수 없습니다: {hub_path}: {exc}") from exc
    match = _MAPLE_DATA_RE.search(html)
    if not match:
        raise MapleSyncError(f"{hub_path}: <script id=\"maple-data\" type=\"application/json\"> 블록이 없습니다")
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise MapleSyncError(f"{hub_path}: #maple-data JSON 문법 오류: {exc}") from exc
    if not isinstance(payload, dict):
        raise MapleSyncError(f"{hub_path}: #maple-data 최상위가 객체가 아닙니다")
    return payload


def validate_hub_payload(hub: dict) -> None:
    """사본으로 옮길 bosses·jobs·patch 형태 검사."""
    for key in ("bosses", "jobs", "patch"):
        if key not in hub:
            raise MapleSyncError(f"허브 #maple-data 에 {key!r} 가 없습니다")
    if not isinstance(hub["bosses"], list) or not hub["bosses"]:
        raise MapleSyncError("허브 #maple-data.bosses 가 비어 있거나 배열이 아닙니다")
    if not isinstance(hub["jobs"], list) or not hub["jobs"]:
        raise MapleSyncError("허브 #maple-data.jobs 가 비어 있거나 배열이 아닙니다")
    if not isinstance(hub["patch"], dict) or not str(hub["patch"].get("current") or "").strip():
        raise MapleSyncError("허브 #maple-data.patch 에 current 가 없습니다")
    seen_boss: set[tuple[str, str]] = set()
    for i, boss in enumerate(hub["bosses"]):
        if not isinstance(boss, dict) or not str(boss.get("n") or "").strip() or not str(boss.get("d") or "").strip():
            raise MapleSyncError(f"허브 #maple-data.bosses[{i}] 에 n·d 가 없습니다")
        pair = (str(boss["n"]), str(boss["d"]))
        if pair in seen_boss:
            raise MapleSyncError(f"허브 #maple-data.bosses 에 (보스, 난이도) 중복: {pair}")
        seen_boss.add(pair)
    seen_job: set[str] = set()
    for i, job in enumerate(hub["jobs"]):
        if not isinstance(job, dict) or not str(job.get("id") or "").strip() or not str(job.get("n") or "").strip():
            raise MapleSyncError(f"허브 #maple-data.jobs[{i}] 에 id·n 이 없습니다")
        jid = str(job["id"])
        if jid in seen_job:
            raise MapleSyncError(f"허브 #maple-data.jobs 에 id 중복: {jid}")
        seen_job.add(jid)


def load_target(target_path: Path) -> dict | None:
    if not target_path.is_file():
        return None
    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MapleSyncError(f"사본을 읽을 수 없습니다: {target_path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise MapleSyncError(f"{target_path}: 사본 최상위가 객체가 아닙니다")
    return payload


def project(hub: dict, existing: dict | None, today: str) -> dict:
    """허브 SSOT 에서 사본 형태(고정 키 순서)를 만든다. 메타 extracted_at·note 는 사본 소유."""
    existing = existing or {}
    extracted_at = str(existing.get("extracted_at") or "").strip() or today
    note = str(existing.get("note") or "").strip() or DEFAULT_NOTE
    return {
        "schema_version": SCHEMA_VERSION,
        "game": GAME,
        "source": SOURCE,
        "extracted_at": extracted_at,
        "note": note,
        "patch": hub["patch"],
        "counts": {"bosses": len(hub["bosses"]), "jobs": len(hub["jobs"])},
        "bosses": hub["bosses"],
        "jobs": hub["jobs"],
    }


def _view(payload: dict | None) -> dict:
    payload = payload or {}
    return {key: payload.get(key) for key in COMPARED_KEYS}


def diff_fields(existing: dict | None, desired: dict) -> list[str]:
    """허브 파생 필드 중 사본과 다른 항목 이름 목록."""
    old, new = _view(existing), _view(desired)
    return [key for key in COMPARED_KEYS if old.get(key) != new.get(key)]


def _names(items: object, keys: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                out.append("-".join(str(item.get(k, "")) for k in keys))
    return out


def describe_diff(existing: dict | None, desired: dict) -> list[str]:
    """사람이 읽는 차이 요약(보스·직업은 추가/삭제/변경 건수와 앞선 몇 건)."""
    existing = existing or {}
    lines: list[str] = []
    for key in diff_fields(existing, desired):
        if key == "bosses":
            old = _names(existing.get("bosses"), ("n", "d"))
            new = _names(desired.get("bosses"), ("n", "d"))
            added = [x for x in new if x not in old]
            removed = [x for x in old if x not in new]
            lines.append(f"bosses: {len(old)} → {len(new)} (추가 {len(added)} · 삭제 {len(removed)})"
                         + (f" 추가 예: {added[:3]}" if added else "")
                         + (f" 삭제 예: {removed[:3]}" if removed else ""))
        elif key == "jobs":
            old = _names(existing.get("jobs"), ("id",))
            new = _names(desired.get("jobs"), ("id",))
            added = [x for x in new if x not in old]
            removed = [x for x in old if x not in new]
            lines.append(f"jobs: {len(old)} → {len(new)} (추가 {len(added)} · 삭제 {len(removed)})"
                         + (f" 추가 예: {added[:3]}" if added else "")
                         + (f" 삭제 예: {removed[:3]}" if removed else ""))
        elif key == "patch":
            old_patch = existing.get("patch") if isinstance(existing.get("patch"), dict) else {}
            new_patch = desired.get("patch") if isinstance(desired.get("patch"), dict) else {}
            changed = [k for k in sorted(set(old_patch) | set(new_patch))
                       if old_patch.get(k) != new_patch.get(k)]
            lines.append(f"patch: {len(changed)}개 키 변경 {changed[:5]}")
        else:
            lines.append(f"{key}: 사본 값과 다름")
    return lines


def sync(hub_path: Path = ROOT / HUB_REL, target_path: Path = ROOT / TARGET_REL,
         *, check: bool = False, today: str | None = None) -> dict:
    """허브 → 사본 비교·동기화. 결과 dict: status=ok|drift|updated, diffs, extracted_at 등."""
    today = today or today_kst()
    hub = extract_hub_maple_data(hub_path)
    validate_hub_payload(hub)
    existing = load_target(target_path)
    desired = project(hub, existing, today)
    diffs = diff_fields(existing, desired)
    info = {
        "hub": str(hub_path),
        "target": str(target_path),
        "patch": desired["patch"].get("current"),
        "counts": desired["counts"],
        "diffs": diffs,
        "detail": describe_diff(existing, desired),
        "extracted_at": desired["extracted_at"],
    }
    if existing is not None and not diffs:
        info["status"] = "ok"
        return info
    if check:
        info["status"] = "drift"
        return info
    target_path.parent.mkdir(parents=True, exist_ok=True)
    # 내용이 달라졌을 때만 extracted_at(KST 오늘)을 갱신해 저장한다.
    desired["extracted_at"] = today
    info["extracted_at"] = today
    target_path.write_text(json.dumps(desired, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    info["status"] = "updated"
    return info


def _print_result(result: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
        return
    counts = result.get("counts") or {}
    head = f"[maple-sync] patch {result.get('patch')} · bosses {counts.get('bosses')} · jobs {counts.get('jobs')}"
    status = result["status"]
    if status == "ok":
        print(f"{head} — {TARGET_REL} 사본이 허브 #maple-data SSOT 와 일치합니다.")
    elif status == "drift":
        print(f"{head} — {TARGET_REL} 사본이 허브 #maple-data SSOT 와 다릅니다: {', '.join(result.get('diffs') or [])}")
        for line in result.get("detail") or []:
            print(f"  - {line}")
        print("  → python3 scripts/sync_maple_data.py 로 재추출하세요.")
    else:
        print(f"{head} — {TARGET_REL} 사본을 허브 #maple-data SSOT 에 맞춰 갱신했습니다 "
              f"(extracted_at {result.get('extracted_at')}).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="메이플스토리 허브 #maple-data(SSOT) → data/maplestory/maple-data.json 사본 비교·동기화")
    parser.add_argument("--check", action="store_true", help="쓰지 않고 사본과 비교만 한다(불일치면 exit 1)")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 한 줄로 출력한다")
    parser.add_argument("--hub", default=str(ROOT / HUB_REL), help=f"허브 HTML 경로(기본 {HUB_REL}, 읽기 전용)")
    parser.add_argument("--target", default=str(ROOT / TARGET_REL), help=f"사본 JSON 경로(기본 {TARGET_REL})")
    args = parser.parse_args(argv)
    try:
        result = sync(Path(args.hub), Path(args.target), check=args.check)
    except MapleSyncError as exc:
        print(f"[maple-sync] 오류: {exc}", file=sys.stderr)
        return 2
    _print_result(result, args.json)
    if result["status"] == "drift":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
