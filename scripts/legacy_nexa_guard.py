#!/usr/bin/env python3
"""209-A: TIERQ 전환(208-B) 뒤 옛 NEXA 로고/브랜드 자산 생성기 실행 가드.

`nexa_mark.py` · `make_og.py` · `make_brand_assets.py` · `make_share_assets.py` ·
`make_game_covers.py` 는 모두 옛 NEXA 로고/마크로 자산을 다시 씁니다.
TIERQ 전환 뒤 실수로 실행하면 `site/static/img/**` 가 NEXA 자산으로 롤백되므로,
`--allow-legacy-nexa` 없이 실행하면 안내만 남기고 즉시 exit 1 로 끝냅니다.

· import 는 막지 않습니다 — 다른 스크립트가 helper(`nexa_mark.draw_mark` 등)를 import 하는 것은
  그대로 허용하고, 각 스크립트의 `main()` 진입점에서만 가드합니다.
· TIERQ 자산 재생성은 `python3 tests/208b/make_tierq_logo.py` 를 쓰세요.
"""
from __future__ import annotations

import sys

GUIDANCE = (
    "[DEPRECATED] 옛 NEXA 로고/브랜드 자산 생성기입니다 — TIERQ 전환(208-B) 뒤 실행하면 "
    "NEXA 자산으로 롤백됩니다.\n"
    "  · TIERQ 브랜드 자산 재생성: python3 tests/208b/make_tierq_logo.py\n"
    "  · 정말 옛 NEXA 자산을 다시 만들어야 할 때만 --allow-legacy-nexa 를 붙여 실행하세요."
)


def legacy_nexa_guard(script_name: str, argv: list[str] | None = None) -> bool:
    """`--allow-legacy-nexa` 가 없으면 안내를 stderr 로 남기고 SystemExit(1). 통과하면 True."""
    args = list(sys.argv[1:] if argv is None else argv)
    if "--allow-legacy-nexa" in args:
        return True
    print(GUIDANCE, file=sys.stderr)
    print(f"  (실행 차단: scripts/{script_name})", file=sys.stderr)
    raise SystemExit(1)
