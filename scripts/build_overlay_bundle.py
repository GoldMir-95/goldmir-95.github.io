#!/usr/bin/env python3
"""146-A: 오버레이 경량 JSON 번들 빌더 (+154-A: PR #274 요약 포함 · 50KB 유지).

인게임 오버레이 클라이언트(`/api/overlay/v1/{game}`)가 최소 네트워크 비용으로 소비하는
게임별 경량 JSON 번들을 결정론적으로 생성합니다.

    python3 scripts/build_overlay_bundle.py                 # 기본 출력: overlay-app/api/generated/
    python3 scripts/build_overlay_bundle.py --out-dir DIR   # 다른 출력 폴더
    python3 scripts/build_overlay_bundle.py --check         # 저장된 번들이 최신인지 검증(불일치 시 exit 1)
    python3 scripts/build_overlay_bundle.py --json          # 기계가 읽는 요약(크기·ETag)

입력(저장소의 단일 진실 공급원, 읽기만 함)
  - TFT: `data/tft/meta.json` + 허브 `site/extra/tft/index.html` 의 `#tft-data`(재료·완성템·증강)
  - LoL 증바람: 허브 `site/extra/lol/index.html` 의 `#lol-data`(증강 83종·챔피언 추천)
  - 실버 팰리스: `data/game-data/silver-palace/{meta,missions,characters,bosses,facts}.json`
  - 154-A 요약(PR #274 산출물 · 선택): `data/generated/meta-deltas.json` → TFT·LoL `data.meta_deltas`,
    `data/lol/daily-honey-champs.json` → LoL `data.honey_champs`. 파일이 아직 없으면(PR #274 병합 전)
    `{"available": false, "reason": "PR #274 데이터 대기 — …"}` 폴백을 넣어 source 단독에서도
    `< 50KB` 로 정상 빌드됩니다. 파일이 있는데 JSON 이 손상됐으면 BundleBuildError 로 실패합니다.

출력 계약
  - 게임별 파일 `overlay-app/api/generated/{tft,lol,silver-palace}.json`
  - 봉투(envelope): schema_version, game_slug, patch_version, updated_at, ttl_sec, etag, checksum, data
  - `etag` = `"sha256-<64 hex>"` · `checksum` = `sha256:<64 hex>`
    두 값 모두 `etag`·`checksum` 을 제외한 봉투의 정규 JSON(키 정렬·공백 없음·UTF-8)의 SHA-256 입니다.
  - 응답 크기: 비압축·gzip 모두 `< 50KB`(51,200 bytes). 초과하면 파일을 쓰지 않고 실패합니다.
  - 결정론: 같은 입력이면 바이트 단위로 같은 파일이 나옵니다(빌드 시각 등 비결정 값 미포함).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT / "overlay-app" / "api" / "generated"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
SILVER_DATA = ROOT / "data" / "game-data" / "silver-palace"
# 154-A: PR #274(149-A) 산출물 — 저장소 루트 기준 상대 경로(시뮬레이션용 root 인자와 함께 쓴다).
PR274_SUMMARY_FILES: dict[str, str] = {
    "meta_deltas": "data/generated/meta-deltas.json",
    "honey_champs": "data/lol/daily-honey-champs.json",
}

SCHEMA_VERSION = "1.0"
TTL_SEC = 60
MAX_RESPONSE_BYTES = 50 * 1024  # 51,200 bytes — "응답 < 50KB" 계약(초과 금지, 미만 허용)
SUPPORTED_GAMES: tuple[str, ...] = ("tft", "lol", "silver-palace")
KST_OFFSET = "+09:00"


class BundleBuildError(RuntimeError):
    """번들 생성 실패(크기 초과·입력 누락 등)."""


# --------------------------------------------------------------------------- #
# 공통 유틸
# --------------------------------------------------------------------------- #
def canonical_json(obj: Any) -> str:
    """키 정렬·공백 없음·UTF-8 기준의 결정론적 JSON 문자열."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_json(path: Path) -> Any:
    if not path.exists():
        raise BundleBuildError(f"입력 파일이 없습니다: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_hub_json(path: Path, script_id: str) -> dict[str, Any]:
    if not path.exists():
        raise BundleBuildError(f"허브 파일이 없습니다: {path}")
    html = path.read_text(encoding="utf-8")
    match = re.search(
        rf'<script id="{re.escape(script_id)}" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not match:
        raise BundleBuildError(f"{path} 에서 #{script_id} JSON 블록을 찾지 못했습니다")
    return json.loads(match.group(1))


def _gzip_size(raw: bytes) -> int:
    return len(gzip.compress(raw, compresslevel=9, mtime=0))


def make_bundle(game_slug: str, patch_version: str, updated_at: str, data: dict[str, Any]) -> dict[str, Any]:
    """봉투 + 데이터로 경량 번들을 만든다(etag·checksum 은 봉투의 정규 JSON 해시)."""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "game_slug": game_slug,
        "patch_version": patch_version,
        "updated_at": updated_at,
        "ttl_sec": TTL_SEC,
        "data": data,
    }
    digest = sha256_hex(canonical_json(payload))
    bundle = dict(payload)
    bundle["etag"] = f'"sha256-{digest}"'
    bundle["checksum"] = f"sha256:{digest}"
    return bundle


# --------------------------------------------------------------------------- #
# 게임별 데이터 선별
# --------------------------------------------------------------------------- #
def build_tft_data(meta: dict[str, Any], hub: dict[str, Any]) -> dict[str, Any]:
    """TFT: 메타 덱 11종(유닛·아이템·시너지) + 허브 재료 8종·완성템 36종·증강 20종."""
    decks = []
    for deck in meta.get("decks", []):
        decks.append(
            {
                "id": deck["id"],
                "name": deck["name"],
                "tier": deck.get("tier"),
                "tempo": deck.get("tempo"),
                "carry": deck.get("carry"),
                "traits": [
                    {
                        "name": trait.get("name"),
                        "short": trait.get("short_label"),
                        "count": trait.get("count"),
                        "icon": trait.get("icon_url"),
                    }
                    for trait in deck.get("traits_meta", [])
                ],
                "units": [
                    {
                        "name": unit.get("name"),
                        "cost": unit.get("cost"),
                        "star": unit.get("star"),
                        "items": unit.get("items", []),
                    }
                    for unit in deck.get("units", [])
                ],
                "stats": deck.get("stats"),
                # 259-A: 팀 플래너 코드(257-A SSOT) — 인게임 오버레이에서 바로 복사할 수 있게 싣고 내려준다.
                #   미검증 덱은 team_code=null · team_code_status="unverified" 로 정직하게 전달한다.
                "team_code": deck.get("team_code"),
                "team_code_status": deck.get("team_code_status"),
            }
        )

    components = [
        {"key": c.get("k"), "name": c.get("n"), "stat": c.get("stat"), "icon": c.get("s")}
        for c in hub.get("components", [])
    ]
    items = [
        {
            "name": i.get("n"),
            "a": i.get("a"),
            "b": i.get("b"),
            "icon": i.get("i"),
            "effect": i.get("e"),
            "why": i.get("why"),
        }
        for i in hub.get("items", [])
    ]
    augments = [
        {
            "name": a.get("n"),
            "grade": a.get("g"),
            "tier": a.get("t"),
            "effect": a.get("e"),
            "fit": a.get("fit"),
            "why": a.get("why"),
        }
        for a in hub.get("augments", [])
    ]

    return {
        "patch": {
            "current": meta.get("patch_version"),
            "augment": meta.get("augment_patch"),
            "ddragon": meta.get("ddragon_version"),
            "meta_checked": meta.get("meta_checked"),
        },
        "components": components,
        "items": items,
        "decks": decks,
        "augments": augments,
    }


def build_lol_data(lol: dict[str, Any]) -> dict[str, Any]:
    """LoL 증바람: 증강 도감 83종(3택 비교기) + 대표 챔피언 24명 추천 점수."""
    augments = [
        {
            "name": a.get("name"),
            "grade": a.get("grade"),
            "tier": a.get("tier"),
            "pick": a.get("pick"),
            "cat": a.get("cat"),
            "effect": a.get("effect"),
            "aliases": list(a.get("aliases", []))[:4],
            "why": a.get("why"),
            "when": a.get("when"),
            "active": a.get("active"),
        }
        for a in lol.get("augments", [])
    ]
    champions = [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "role": c.get("role"),
            "tier": c.get("tier"),
            "nerf": c.get("nerf"),
            "bestAug": c.get("bestAug"),
            "augScores": c.get("augScores"),
            "augWhy": c.get("augWhy"),
            "positions": c.get("positions"),
        }
        for c in lol.get("champs", [])
    ]
    checked = lol.get("dataChecked", {})
    return {
        "patch": checked.get("patch"),
        "version": lol.get("version"),
        "checked_at": checked.get("date"),
        "editorial": checked.get("editorial"),
        "augments": augments,
        "champions": champions,
    }


def build_silver_palace_data(data_dir: Path = SILVER_DATA) -> dict[str, Any]:
    """실버 팰리스: 공개 임무 52개(초성 검색 1줄 답변) + 로스터 20명 + 보스 속성 + 확정 수치."""
    meta = _load_json(data_dir / "meta.json")
    missions = _load_json(data_dir / "missions.json")
    characters = _load_json(data_dir / "characters.json")
    bosses = _load_json(data_dir / "bosses.json")
    facts = _load_json(data_dir / "facts.json")

    rows = [r for r in missions.get("rows", []) if r.get("status") == "published"]
    mission_items = [
        {
            "slug": r["slug"],
            "title": r["title"],
            "category": r.get("category"),
            "aliases": list(r.get("aliases", []))[:8],
            "next_action": r.get("next_action"),
            "location": r.get("location_or_requirement"),
            "game_version": r.get("game_version"),
        }
        for r in rows
    ]
    roster = [
        {
            "id": c.get("id"),
            "name": c.get("name"),
            "en": c.get("en"),
            "rarity": c.get("rarity"),
            "attr": c.get("attr"),
            "role": c.get("role"),
            "roleLabel": c.get("roleLabel"),
            "job": c.get("job"),
            "sub": c.get("sub"),
            "obtain": c.get("obtain"),
            "obtainLabel": c.get("obtainLabel"),
        }
        for c in characters.get("roster", [])
    ]
    fact_values = {k: v for k, v in facts.items() if k != "note"}
    return {
        "game_version": meta.get("game_version"),
        "checked_at": meta.get("checked_at"),
        "missions_verified_at": missions.get("verified_at"),
        "sources": {
            "missions": rows[0].get("source_url") if rows else None,
            "characters": characters.get("source"),
            "bosses": bosses.get("source"),
        },
        "missions": mission_items,
        "characters": roster,
        "boss_resist": bosses.get("resist", []),
        "facts": fact_values,
    }


# --------------------------------------------------------------------------- #
# 154-A: PR #274(149-A) 요약 — 패치 변동 델타 · 오늘의 꿀챔
# --------------------------------------------------------------------------- #
TFT_DELTA_ITEM_FIELDS = ("id", "tier", "rank", "delta_place", "delta_rank", "trend", "summary")
LOL_DELTA_ITEM_FIELDS = ("id", "tier", "derived_rank", "tier_before", "delta_rank", "delta_tier", "trend")
HONEY_ITEM_FIELDS = ("rank", "id", "name", "role", "tier", "best_augment", "best_augment_score", "score")
BANNER_FIELDS = ("show", "kind", "headline", "subline", "changed_count", "up", "down", "new")


def waiting_summary(rel: str) -> dict[str, Any]:
    """PR #274 데이터가 아직 없을 때의 안내 폴백(빌드 실패 아님)."""
    return {"available": False, "reason": f"PR #274 데이터 대기 — {rel} 없음"}


def _load_pr274_json(root: Path, rel: str) -> Any:
    """PR #274 산출물을 읽는다 — 없으면 None, 손상됐으면 BundleBuildError."""
    path = root / rel
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleBuildError(f"PR #274 데이터 JSON 오류 — {rel}: {exc}") from exc


def build_tft_meta_deltas_summary(deltas: dict[str, Any] | None) -> dict[str, Any]:
    rel = PR274_SUMMARY_FILES["meta_deltas"]
    if deltas is None:
        return waiting_summary(rel)
    tft = (deltas.get("games") or {}).get("tft")
    if not isinstance(tft, dict) or not isinstance(tft.get("items"), list):
        raise BundleBuildError(f"PR #274 데이터 스키마 오류 — {rel}: games.tft.items[] 없음")
    banner = deltas.get("banner") or {}
    return {
        "available": True,
        "source": rel,
        "as_of": tft.get("as_of"),
        "previous_as_of": tft.get("previous_as_of"),
        "baseline_required": tft.get("baseline_required"),
        "hotfix_detected": deltas.get("hotfix_detected"),
        "meta_shift_detected": deltas.get("meta_shift_detected"),
        "trend_counts": tft.get("trend_counts"),
        "banner": {k: banner.get(k) for k in BANNER_FIELDS},
        "items": [{k: it.get(k) for k in TFT_DELTA_ITEM_FIELDS} for it in tft["items"]],
    }


def build_lol_meta_deltas_summary(deltas: dict[str, Any] | None) -> dict[str, Any]:
    rel = PR274_SUMMARY_FILES["meta_deltas"]
    if deltas is None:
        return waiting_summary(rel)
    lol = (deltas.get("games") or {}).get("lol")
    if not isinstance(lol, dict) or not isinstance(lol.get("items"), list):
        raise BundleBuildError(f"PR #274 데이터 스키마 오류 — {rel}: games.lol.items[] 없음")
    return {
        "available": True,
        "source": rel,
        "patch": lol.get("patch"),
        "as_of": lol.get("as_of"),
        "previous_as_of": lol.get("previous_as_of"),
        "baseline_required": lol.get("baseline_required"),
        "trend_counts": lol.get("trend_counts"),
        "items": [{k: it.get(k) for k in LOL_DELTA_ITEM_FIELDS} for it in lol["items"]],
    }


def build_lol_honey_summary(honey: dict[str, Any] | None) -> dict[str, Any]:
    rel = PR274_SUMMARY_FILES["honey_champs"]
    if honey is None:
        return waiting_summary(rel)
    today = honey.get("today")
    if not isinstance(today, list):
        raise BundleBuildError(f"PR #274 데이터 스키마 오류 — {rel}: today[] 없음")
    return {
        "available": True,
        "source": rel,
        "patch": honey.get("patch"),
        "data_checked": honey.get("data_checked"),
        "basis_date": honey.get("basis_date"),
        "editorial": honey.get("editorial"),
        "status": honey.get("status"),
        "today": [{k: it.get(k) for k in HONEY_ITEM_FIELDS} for it in today],
        "alternates": [{k: it.get(k) for k in HONEY_ITEM_FIELDS} for it in (honey.get("alternates") or [])],
    }


# --------------------------------------------------------------------------- #
# 게임별 번들 조립
# --------------------------------------------------------------------------- #
def _date_only_to_datetime(value: str) -> str:
    """`YYYY-MM-DD` 날짜만 있는 출처 값을 KST 자정 RFC 3339 로 바꾼다."""
    value = (value or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return f"{value}T00:00:00{KST_OFFSET}"
    return value


def build_bundles(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    """3개 게임의 번들 dict 를 결정론적으로 조립한다."""
    tft_meta = _load_json(root / "data" / "tft" / "meta.json")
    tft_hub = _load_hub_json(root / "site" / "extra" / "tft" / "index.html", "tft-data")
    lol_data = _load_hub_json(root / "site" / "extra" / "lol" / "index.html", "lol-data")

    sp_data = build_silver_palace_data(root / "data" / "game-data" / "silver-palace")
    sp_meta = _load_json(root / "data" / "game-data" / "silver-palace" / "meta.json")
    lol_checked = lol_data.get("dataChecked", {})

    # 154-A: PR #274(149-A) 산출물 요약 — 없으면 안내 폴백(source 단독·병합 전에도 정상 빌드).
    deltas = _load_pr274_json(root, PR274_SUMMARY_FILES["meta_deltas"])
    honey = _load_pr274_json(root, PR274_SUMMARY_FILES["honey_champs"])
    tft_payload = build_tft_data(tft_meta, tft_hub)
    tft_payload["meta_deltas"] = build_tft_meta_deltas_summary(deltas)
    lol_payload = build_lol_data(lol_data)
    lol_payload["meta_deltas"] = build_lol_meta_deltas_summary(deltas)
    lol_payload["honey_champs"] = build_lol_honey_summary(honey)

    bundles = {
        "tft": make_bundle(
            "tft",
            str(tft_meta.get("patch_version") or ""),
            str(tft_meta.get("updated_at") or ""),
            tft_payload,
        ),
        "lol": make_bundle(
            "lol",
            str(lol_checked.get("patch") or ""),
            _date_only_to_datetime(str(lol_checked.get("date") or "")),
            lol_payload,
        ),
        "silver-palace": make_bundle(
            "silver-palace",
            str(sp_meta.get("game_version") or ""),
            _date_only_to_datetime(str(sp_meta.get("checked_at") or "")),
            sp_data,
        ),
    }
    return bundles


def serialize_bundle(bundle: dict[str, Any]) -> bytes:
    """디스크에 쓰는 바이트(정규 JSON + 마지막 개행)."""
    return (canonical_json(bundle) + "\n").encode("utf-8")


def build_outputs(root: Path = ROOT, max_bytes: int = MAX_RESPONSE_BYTES) -> dict[str, dict[str, Any]]:
    """게임별 직렬화 결과와 실측 크기·해시를 돌려준다(크기 초과 시 예외)."""
    bundles = build_bundles(root)
    outputs: dict[str, dict[str, Any]] = {}
    for slug in SUPPORTED_GAMES:
        bundle = bundles[slug]
        raw = serialize_bundle(bundle)
        gz = _gzip_size(raw)
        if len(raw) >= max_bytes:
            raise BundleBuildError(
                f"{slug}: 비압축 크기 {len(raw):,} bytes 가 한도 {max_bytes:,} bytes(< 50KB) 이상입니다"
            )
        if gz >= max_bytes:
            raise BundleBuildError(
                f"{slug}: gzip 크기 {gz:,} bytes 가 한도 {max_bytes:,} bytes 이상입니다"
            )
        data_block = bundle.get("data") or {}
        outputs[slug] = {
            "slug": slug,
            "bytes": raw,
            "raw_bytes": len(raw),
            "gzip_bytes": gz,
            "etag": bundle["etag"],
            "checksum": bundle["checksum"],
            "patch_version": bundle["patch_version"],
            "updated_at": bundle["updated_at"],
            "max_bytes": max_bytes,
            # 154-A: PR #274 요약 포함 여부(폴백이면 False).
            "pr274_summaries": {
                key: bool((data_block.get(key) or {}).get("available"))
                for key in ("meta_deltas", "honey_champs")
                if key in data_block
            },
        }
    return outputs


def write_outputs(outputs: dict[str, dict[str, Any]], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for slug in SUPPORTED_GAMES:
        path = out_dir / f"{slug}.json"
        path.write_bytes(outputs[slug]["bytes"])
        written.append(path)
    return written


def check_outputs(outputs: dict[str, dict[str, Any]], out_dir: Path) -> list[str]:
    problems: list[str] = []
    for slug in SUPPORTED_GAMES:
        path = out_dir / f"{slug}.json"
        if not path.exists():
            problems.append(f"누락: {path}")
            continue
        existing = path.read_bytes()
        if existing != outputs[slug]["bytes"]:
            problems.append(
                f"불일치: {path} ({len(existing):,} bytes != 기대 {outputs[slug]['raw_bytes']:,} bytes) — "
                "`python3 scripts/build_overlay_bundle.py` 로 재생성하세요"
            )
    return problems


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="146-A 오버레이 경량 JSON 번들 빌더")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="출력 폴더(기본: overlay-app/api/generated)")
    parser.add_argument("--check", action="store_true", help="저장된 번들이 최신인지만 검증(파일 쓰지 않음)")
    parser.add_argument("--json", action="store_true", help="기계가 읽는 JSON 요약 출력")
    parser.add_argument("--max-bytes", type=int, default=MAX_RESPONSE_BYTES, help="게임별 최대 허용 바이트(기본 51200)")
    args = parser.parse_args(argv)

    try:
        outputs = build_outputs(ROOT, max_bytes=args.max_bytes)
    except BundleBuildError as exc:
        print(f"overlay bundle build failed: {exc}", file=sys.stderr)
        return 1

    summary = {
        "schema_version": SCHEMA_VERSION,
        "ttl_sec": TTL_SEC,
        "max_bytes": args.max_bytes,
        "out_dir": str(args.out_dir),
        "games": [
            {
                "slug": o["slug"],
                "raw_bytes": o["raw_bytes"],
                "gzip_bytes": o["gzip_bytes"],
                "etag": o["etag"],
                "checksum": o["checksum"],
                "patch_version": o["patch_version"],
                "updated_at": o["updated_at"],
                "pr274_summaries": o["pr274_summaries"],
                "under_limit": o["raw_bytes"] < args.max_bytes and o["gzip_bytes"] < args.max_bytes,
            }
            for o in (outputs[s] for s in SUPPORTED_GAMES)
        ],
    }

    if args.check:
        problems = check_outputs(outputs, args.out_dir)
        summary["check"] = "ok" if not problems else "mismatch"
        summary["problems"] = problems
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        elif problems:
            for p in problems:
                print(p, file=sys.stderr)
        else:
            print("overlay bundles up to date: " + ", ".join(f"{s}.json" for s in SUPPORTED_GAMES))
        return 0 if not problems else 1

    write_outputs(outputs, args.out_dir)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        for game in summary["games"]:
            print(
                f"{game['slug']:>13}: raw {game['raw_bytes']:,} bytes · gzip {game['gzip_bytes']:,} bytes · "
                f"etag {game['etag']}"
            )
        print(f"written -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
