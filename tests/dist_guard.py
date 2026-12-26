#!/usr/bin/env python3
"""dist/ 신선도 사전 가드 — 148-A.

`dist/` 를 `.gitignore` 로 추적 해제하기 전(커밋된 12-18 dist 가 남아 있는 동안)과
추적 해제 뒤(신선한 체크아웃에 dist 자체가 없는 상태)를 구분한다.
테스트는 `dist_state(ROOT) == "fresh"` 일 때만 산출물을 검사하고, 아니면 skip 한다.

    from dist_guard import dist_state
    DIST_READY = dist_state(ROOT) == "fresh"

상태
    fresh   — `python3 scripts/build.py --clean` 이 만든 현재 빌드 산출물
    stale   — 12-18 커밋본처럼 고정 이름 `dist/assets/data/search.json` 이 없는 낡은 dist
    missing — dist/ 자체가 없음(추적 해제된 신선한 체크아웃)

CLI (사전 빌드 가드):
    python3 tests/dist_guard.py --root <repo>   # fresh 일 때만 exit 0
"""
from __future__ import annotations

import sys
from pathlib import Path

SITEMAP = Path("sitemap.xml")
ROBOTS = Path("robots.txt")
# build.py 가 만드는 "고정 이름" 검색 색인. 커밋된 12-18 dist 에는 해시 이름
# (assets/data/search-006ba23f65.json)만 있고 이 파일이 없다 → 신선도 표지.
FRESH_SENTINEL = Path("assets/data/search.json")

GUIDE = "python3 scripts/build.py --clean"


def dist_state(root: Path | str) -> str:
    dist = Path(root) / "dist"
    if not dist.is_dir() or not (dist / SITEMAP).is_file() or not (dist / ROBOTS).is_file():
        return "missing"
    if not (dist / FRESH_SENTINEL).is_file():
        return "stale"
    return "fresh"


def dist_ready(root: Path | str) -> bool:
    return dist_state(root) == "fresh"


def skip_reason(root: Path | str) -> str:
    state = dist_state(root)
    if state == "stale":
        return f"dist/ 가 낡은 커밋본입니다(search.json 없음) — {GUIDE} 먼저 실행"
    return f"dist/ not built; run {GUIDE} first"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path.cwd()
    if "--root" in args:
        root = Path(args[args.index("--root") + 1])
    state = dist_state(root)
    if state == "fresh":
        print(f"[dist_guard] fresh: {Path(root) / 'dist'}")
        return 0
    print(f"[dist_guard] {state}: {skip_reason(root)}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
