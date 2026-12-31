#!/usr/bin/env python3
"""257-A: TFTAcademy 9대 기능용 `/tft/` SSOT 필드 정규화기.

`data/tft/meta.json` 의 덱 11개에 아래 9개 필드를 정규화해 넣는다. 값은 **이미 저장소에 있는
검증된 데이터에서만** 가져온다(허브 `site/extra/tft/index.html` 의 `#tft-data` 덱 가이드 +
`data/tft/meta.json`). 출처가 없는 필드는 추측하지 않고 `null` 또는 `[]` 로 비워 둔다.

| 필드 | 채우는 출처 | 없을 때 |
|---|---|---|
| `playstyle` | 허브 `tempo`·`lv` + 덱 `carry` → `{tempo, leveling, carry}` | null |
| `difficulty` | (없음 — 난이도 평가 출처 없음) | **전 덱 null** |
| `when_to_play` | (없음 — 조건부 진입 지침 출처 없음. 허브 `note` 는 일반 메모라 매핑하지 않음) | **전 덱 null** |
| `leveling_steps` | 허브 `plan[]` `{s,t}` → `[{stage, text}]` | [] |
| `early_board` | 허브 `early` → `{summary, units}` (유닛 목록 출처 없음 → `units: null`) | null |
| `mid_board` | (없음 — 중반 보드 유닛 목록 출처 없음) | **전 덱 null** |
| `item_alternatives` | 허브 `units[].itemAlt`(+`note`) → `[{unit, alternatives, note}]` | [] |
| `positioning_tip` | 허브 `boardTip` | null |
| `recommended_augments` | 허브 `augs[]` `{n,w}` → `[{name, reason}]` (증강 19.1 기준 판단) | [] |

    python3 scripts/tft_academy_ssot.py --apply     # meta.json 갱신
    python3 scripts/tft_academy_ssot.py --check     # meta.json ↔ 허브·스키마 정합 검증(불일치 exit 1)
    python3 scripts/tft_academy_ssot.py --summary   # 필드별 채움 현황 JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
META_PATH = ROOT / "data" / "tft" / "meta.json"
HUB_PATH = ROOT / "site" / "extra" / "tft" / "index.html"

FIELDS = (
    "playstyle",
    "difficulty",
    "when_to_play",
    "leveling_steps",
    "early_board",
    "mid_board",
    "item_alternatives",
    "positioning_tip",
    "recommended_augments",
)

FIELD_SOURCES = {
    "playstyle": "hub:#tft-data decks[].{tempo,lv} + decks[].carry",
    "difficulty": None,
    "when_to_play": None,
    "leveling_steps": "hub:#tft-data decks[].plan[]",
    "early_board": "hub:#tft-data decks[].early (summary only · units null)",
    "mid_board": None,
    "item_alternatives": "hub:#tft-data decks[].units[].itemAlt(+note)",
    "positioning_tip": "hub:#tft-data decks[].boardTip",
    "recommended_augments": "hub:#tft-data decks[].augs[] (augment 19.1 기준)",
}

UNVERIFIED_REASONS = {
    "difficulty": "덱 난이도 평가 출처 없음 — 기존 SSOT·허브 어디에도 난이도 필드가 없다",
    "when_to_play": "조건부 진입 지침 출처 없음 — 허브 note 는 일반 메모라 when_to_play 로 매핑하지 않는다",
    "mid_board": "중반 보드 유닛 목록 출처 없음 — 허브 plan 3단계 서술은 보드 유닛 목록이 아니다",
}


class SsotError(ValueError):
    """SSOT 정규화 실패."""


def load_hub_decks(path: Path = HUB_PATH) -> dict[str, dict[str, Any]]:
    html = path.read_text(encoding="utf-8")
    match = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', html, re.S)
    if not match:
        raise SsotError(f"{path} 에서 #tft-data JSON 블록을 찾지 못했습니다")
    data = json.loads(match.group(1))
    blocks = data.get("decks")
    if not isinstance(blocks, list) or not blocks:
        raise SsotError("#tft-data decks[] 가 없습니다")
    return {d["id"]: d for d in blocks if isinstance(d, dict) and d.get("id")}


def normalize_deck(deck: dict[str, Any], hub: dict[str, Any] | None) -> dict[str, Any]:
    """덱 1개 → 9개 SSOT 필드. 허브 덱이 없으면 전부 null/[]."""
    hub = hub or {}
    tempo = hub.get("tempo") or deck.get("tempo")
    leveling = hub.get("lv")
    carry = hub.get("carry") or deck.get("carry")
    if tempo or leveling or carry:
        playstyle: dict[str, Any] | None = {
            "tempo": tempo if tempo else None,
            "leveling": leveling if leveling else None,
            "carry": carry if carry else None,
        }
    else:
        playstyle = None

    plan = hub.get("plan")
    leveling_steps = (
        [{"stage": p.get("s"), "text": p.get("t")} for p in plan if isinstance(p, dict) and p.get("t")]
        if isinstance(plan, list)
        else []
    )

    early = hub.get("early")
    early_board = {"summary": early, "units": None} if isinstance(early, str) and early.strip() else None

    alts: list[dict[str, Any]] = []
    for unit in deck.get("units", []) or hub.get("units", []):
        hub_unit = next((u for u in hub.get("units", []) if u.get("n") == unit.get("name")), None)
        if not hub_unit:
            continue
        alt_items = [str(x) for x in (hub_unit.get("itemAlt") or []) if isinstance(x, str) and x.strip()]
        if not alt_items:
            continue
        note = hub_unit.get("note")
        alts.append(
            {
                "unit": hub_unit.get("n") or unit.get("name"),
                "alternatives": alt_items,
                "note": note if isinstance(note, str) and note.strip() else None,
            }
        )

    board_tip = hub.get("boardTip")
    positioning_tip = board_tip if isinstance(board_tip, str) and board_tip.strip() else None

    augs = []
    for aug in hub.get("augs", []) or []:
        if isinstance(aug, dict) and aug.get("n"):
            augs.append({"name": aug.get("n"), "reason": aug.get("w") if aug.get("w") else None})

    return {
        "playstyle": playstyle,
        "difficulty": None,
        "when_to_play": None,
        "leveling_steps": leveling_steps,
        "early_board": early_board,
        "mid_board": None,
        "item_alternatives": alts,
        "positioning_tip": positioning_tip,
        "recommended_augments": augs,
    }


def fill_counts(fields_by_deck: dict[str, dict[str, Any]]) -> dict[str, int]:
    def non_null(v: Any) -> bool:
        return v is not None and v != [] and v != {}

    counts: dict[str, int] = {"total_decks": len(fields_by_deck)}
    for field in FIELDS:
        counts[field] = sum(1 for f in fields_by_deck.values() if non_null(f.get(field)))
    return counts


def apply_to_meta(meta: dict[str, Any], hub_decks: dict[str, dict[str, Any]]) -> dict[str, Any]:
    fields_by_deck: dict[str, dict[str, Any]] = {}
    for deck in meta.get("decks", []):
        fields = normalize_deck(deck, hub_decks.get(deck["id"]))
        fields_by_deck[deck["id"]] = fields
        deck.update(fields)
    checked_values = sorted(
        {str((hub_decks[d["id"]].get("guide") or {}).get("checked")) for d in meta.get("decks", []) if d["id"] in hub_decks}
        - {"None"}
    )
    block = meta.setdefault("tftacademy_ssot", {})
    block.update(
        {
            "schema_version": "1.0",
            "contract": "docs/257a-tftacademy-ssot-contract.md",
            "generator": "scripts/tft_academy_ssot.py",
            "source": "site/extra/tft/index.html#tft-data decks[] + data/tft/meta.json",
            "guide_checked": checked_values,
            "augment_patch": meta.get("augment_patch"),
            "fields": list(FIELDS),
            "field_sources": FIELD_SOURCES,
            "unverified_reasons": UNVERIFIED_REASONS,
            "fill_counts": fill_counts(fields_by_deck),
        }
    )
    return {"fields_by_deck": fields_by_deck, "fill_counts": block["fill_counts"]}


def validate_deck_fields(fields: dict[str, Any]) -> list[str]:
    """타입·정직성 가드: 미확인 필드는 반드시 null/[]. 날조 의심 형태 차단."""
    problems: list[str] = []
    if fields.get("difficulty") is not None:
        problems.append("difficulty 는 출처 없음 → null 이어야 함")
    if fields.get("when_to_play") is not None:
        problems.append("when_to_play 는 출처 없음 → null 이어야 함")
    if fields.get("mid_board") is not None:
        problems.append("mid_board 는 출처 없음 → null 이어야 함")
    if "playstyle" in fields:
        ps = fields["playstyle"]
        if ps is not None and not (isinstance(ps, dict) and set(ps) == {"tempo", "leveling", "carry"}):
            problems.append("playstyle 스키마 오류")
    if "leveling_steps" in fields:
        steps = fields["leveling_steps"]
        if not isinstance(steps, list) or any(not (isinstance(s, dict) and set(s) == {"stage", "text"}) for s in steps):
            problems.append("leveling_steps 스키마 오류")
    if "early_board" in fields:
        eb = fields["early_board"]
        if eb is not None and not (isinstance(eb, dict) and set(eb) == {"summary", "units"} and eb["units"] is None):
            problems.append("early_board 스키마 오류(units 는 검증 전 null)")
    if "item_alternatives" in fields:
        alts = fields["item_alternatives"]
        if not isinstance(alts, list) or any(
            not (isinstance(a, dict) and set(a) == {"unit", "alternatives", "note"} and isinstance(a["alternatives"], list))
            for a in alts
        ):
            problems.append("item_alternatives 스키마 오류")
    if "positioning_tip" in fields:
        tip = fields["positioning_tip"]
        if tip is not None and not isinstance(tip, str):
            problems.append("positioning_tip 스키마 오류")
    if "recommended_augments" in fields:
        augs = fields["recommended_augments"]
        if not isinstance(augs, list) or any(
            not (isinstance(a, dict) and set(a) == {"name", "reason"}) for a in augs
        ):
            problems.append("recommended_augments 스키마 오류")
    return problems


def check_meta(meta: dict[str, Any], hub_decks: dict[str, dict[str, Any]]) -> list[str]:
    problems: list[str] = []
    expected: dict[str, dict[str, Any]] = {}
    for deck in meta.get("decks", []):
        want = normalize_deck(deck, hub_decks.get(deck["id"]))
        expected[deck["id"]] = want
        for field in FIELDS:
            if field not in deck:
                problems.append(f"{deck['id']}: 필드 누락 {field}")
            elif deck[field] != want[field]:
                problems.append(f"{deck['id']}: {field} 불일치 — 허브 재정규화 필요")
        problems.extend(f"{deck['id']}.{p}" for p in validate_deck_fields(deck))
    block = meta.get("tftacademy_ssot")
    if not isinstance(block, dict):
        problems.append("tftacademy_ssot 블록 없음")
    else:
        if block.get("fields") != list(FIELDS):
            problems.append("tftacademy_ssot.fields 불일치")
        if block.get("field_sources") != FIELD_SOURCES:
            problems.append("tftacademy_ssot.field_sources 불일치")
        if block.get("unverified_reasons") != UNVERIFIED_REASONS:
            problems.append("tftacademy_ssot.unverified_reasons 불일치")
        if block.get("fill_counts") != fill_counts(expected):
            problems.append("tftacademy_ssot.fill_counts 불일치")
        if block.get("augment_patch") != meta.get("augment_patch"):
            problems.append("tftacademy_ssot.augment_patch 가 meta.augment_patch 와 다름")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="257-A TFTAcademy 9대 기능 SSOT 정규화")
    parser.add_argument("--apply", action="store_true", help="data/tft/meta.json 에 9개 필드 반영")
    parser.add_argument("--check", action="store_true", help="meta.json ↔ 허브·스키마 정합 검증")
    parser.add_argument("--summary", action="store_true", help="필드별 채움 현황 JSON 출력")
    parser.add_argument("--meta", type=Path, default=META_PATH)
    parser.add_argument("--hub", type=Path, default=HUB_PATH)
    args = parser.parse_args(argv)

    try:
        hub_decks = load_hub_decks(args.hub)
        meta = json.loads(args.meta.read_text(encoding="utf-8"))
    except (SsotError, OSError, json.JSONDecodeError) as exc:
        print(f"ssot error: {exc}", file=sys.stderr)
        return 1

    if args.apply:
        result = apply_to_meta(meta, hub_decks)
        args.meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result["fill_counts"], ensure_ascii=False))
        return 0

    if args.check:
        problems = check_meta(meta, hub_decks)
        if problems:
            print("ssot check failed:", file=sys.stderr)
            for p in problems:
                print(" -", p, file=sys.stderr)
            return 1
        counts = (meta.get("tftacademy_ssot") or {}).get("fill_counts") or {}
        print("ssot check ok:", json.dumps(counts, ensure_ascii=False))
        return 0

    if args.summary:
        expected = {d["id"]: normalize_deck(d, hub_decks.get(d["id"])) for d in meta.get("decks", []) if "id" in d}
        print(json.dumps({"fill_counts": fill_counts(expected), "unverified_reasons": UNVERIFIED_REASONS}, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
