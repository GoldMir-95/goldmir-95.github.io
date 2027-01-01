#!/usr/bin/env python3
"""257-A / 264-A: TFTAcademy 9대 기능용 `/tft/` SSOT 필드 정규화기.

`data/tft/meta.json` 의 덱 11개에 아래 9개 필드를 정규화해 넣는다. 값은 **검증된 1차 출처에서만**
가져온다 — 저장소의 허브 `site/extra/tft/index.html` `#tft-data` 덱 가이드, 그리고 264-A 에서
추가한 두 스냅샷(`data/tft/sources/tftanalytics_fill_TFTSet19.json` ·
`data/tft/sources/cdragon_tft_augment_grades_ko_kr.json`)이다. 출처가 없거나 로스터가 맞지 않는
덱은 추측하지 않고 `null` / `[]` 로 비워 둔다.

| 필드 | 채우는 출처 | 없을 때 |
|---|---|---|
| `playstyle` | 허브 `tempo`·`lv` + 덱 `carry` → `{tempo, leveling, carry}` | null |
| `difficulty` | TFT Analytics 공략 `difficulty`(1/2/3 → 쉬움/보통/어려움). morde 만 TFTAcademy `set-19-pentakayle` | null |
| `when_to_play` | TFT Analytics '플레이 타이밍' 절 첫 문단 원문(한국어) | null |
| `leveling_steps` | 허브 `plan[]` `{s,t}` → `[{stage, text}]` | [] |
| `early_board` | TFT Analytics 'Stage 2' 문단 + 2스테이지 4레벨 보드(units·배치 좌표 포함). 미보강 덱은 허브 `early` | null |
| `mid_board` | TFT Analytics 'Stage 3' 문단 + 3스테이지 6레벨 보드 → `{summary, units}` | null |
| `item_alternatives` | 허브 `units[].itemAlt`(+`note`) → `[{unit, alternatives, note}]` | [] |
| `positioning_tip` | 허브 `boardTip` | null |
| `recommended_augments` | 허브 `augs[]` `{n,w}` → `[{name, reason}]` + CommunityDragon 현 세트 증강 등급 → `grade`(실버/골드/프리즘) | [] |

    python3 scripts/tft_academy_ssot.py --apply     # meta.json 갱신
    python3 scripts/tft_academy_ssot.py --check     # meta.json ↔ 허브·스냅샷·스키마 정합 검증(불일치 exit 1)
    python3 scripts/tft_academy_ssot.py --summary   # 필드별 채움 현황 JSON
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
META_PATH = ROOT / "data" / "tft" / "meta.json"
HUB_PATH = ROOT / "site" / "extra" / "tft" / "index.html"
FILL_PATH = ROOT / "data" / "tft" / "sources" / "tftanalytics_fill_TFTSet19.json"
AUGMENT_GRADES_PATH = ROOT / "data" / "tft" / "sources" / "cdragon_tft_augment_grades_ko_kr.json"

FILL_SNAPSHOT_REL = "data/tft/sources/tftanalytics_fill_TFTSet19.json"
AUGMENT_GRADES_SNAPSHOT_REL = "data/tft/sources/cdragon_tft_augment_grades_ko_kr.json"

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

DIFFICULTY_LEVELS = ("쉬움", "보통", "어려움")
AUGMENT_GRADES = ("실버", "골드", "프리즘")

FIELD_SOURCES = {
    "playstyle": "hub:#tft-data decks[].{tempo,lv} + decks[].carry",
    "difficulty": "tftanalytics_fill_TFTSet19.json decks[].difficulty (+ morde: TFT Academy set-19-pentakayle)",
    "when_to_play": "tftanalytics_fill_TFTSet19.json decks[].when_to_play (TFT Analytics '플레이 타이밍' 도입 문단 원문)",
    "leveling_steps": "hub:#tft-data decks[].plan[]",
    "early_board": "tftanalytics_fill_TFTSet19.json decks[].early_board (Stage 2 문단 + 2스테이지 4레벨 보드) · 미보강 덱은 hub:#tft-data decks[].early",
    "mid_board": "tftanalytics_fill_TFTSet19.json decks[].mid_board (Stage 3 문단 + 3스테이지 6레벨 보드)",
    "item_alternatives": "hub:#tft-data decks[].units[].itemAlt(+note)",
    "positioning_tip": "hub:#tft-data decks[].boardTip",
    "recommended_augments": "hub:#tft-data decks[].augs[] (증강 19.1 기준 편집 판단) + cdragon_tft_augment_grades_ko_kr.json (등급)",
}

UNVERIFIED_REASONS = {
    "difficulty": "qiyana 1덱만 null — 로컬 True Damage 키아나 로스터와 일치하는 1차 출처 공략이 없다(TFT Analytics bridge-429059·TFTAcademy set-19-samira-qiyana 모두 로스터 4/8 불일치). morde 는 TFTAcademy set-19-pentakayle(로스터 7/8·캐리 케일·모데카이저 일치)에서 난이도만 채웠다.",
    "when_to_play": "qiyana·morde·viego 3덱 null — qiyana·morde 는 일치하는 TFT Analytics 공략이 없고, viego 는 '플레이 타이밍' 절에 도입 문단 없이 Stage 2 문단부터 시작해(그 문단은 early_board.summary 로 기록) when_to_play 로 중복 기재하지 않았다. Stage 2~4 문단은 보드·leveling_steps 와 중복이라 넣지 않았다.",
    "early_board": "qiyana·morde 2덱 units null — 배치 좌표가 있는 2스테이지 보드 출처가 없다(TFT Academy earlyComp 는 좌표 없음). early_board.summary 는 11덱 모두 허브 원문 유지.",
    "mid_board": "qiyana·morde 2덱 null — 일치하는 TFT Analytics 3스테이지 6레벨 보드가 없다.",
}

_POS_RE = re.compile(r"^[0-3]-[0-6]$")
_FILL_CACHE: dict[str, Any] = {}
_GRADES_CACHE: dict[str, Any] = {}


class SsotError(ValueError):
    """SSOT 정규화 실패."""


def load_fill_snapshot(path: Path | None = None) -> dict[str, Any]:
    """264-A 외부 보강 스냅샷(TFT Analytics·TFTAcademy 공개 API)을 읽는다."""
    p = path or FILL_PATH
    key = str(p)
    if key not in _FILL_CACHE:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data.get("decks"), dict):
            raise SsotError(f"{p} 에 decks 객체가 없습니다")
        _FILL_CACHE[key] = data
    return _FILL_CACHE[key]


def load_augment_grades(path: Path | None = None) -> dict[str, Any]:
    """264-A CommunityDragon 증강 등급 스냅샷을 읽는다."""
    p = path or AUGMENT_GRADES_PATH
    key = str(p)
    if key not in _GRADES_CACHE:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data.get("augments"), dict):
            raise SsotError(f"{p} 에 augments 객체가 없습니다")
        _GRADES_CACHE[key] = data
    return _GRADES_CACHE[key]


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


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _augment_grade(name: Any, grades: dict[str, Any]) -> str | None:
    """264-A: 이름 완전일치 · 등급이 실버/골드/프리즘 중 하나로 확정된 항목만 인정."""
    if not isinstance(name, str):
        return None
    row = (grades.get("augments") or {}).get(name)
    if not isinstance(row, dict):
        return None
    grade = row.get("grade")
    return grade if grade in AUGMENT_GRADES else None


def _fill_for(fill: dict[str, Any], deck_id: str | None) -> dict[str, Any]:
    if not isinstance(fill, dict) or not deck_id:
        return {}
    row = (fill.get("decks") or {}).get(deck_id)
    return row if isinstance(row, dict) else {}


def normalize_deck(
    deck: dict[str, Any],
    hub: dict[str, Any] | None,
    fill: dict[str, Any] | None = None,
    grades: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """덱 1개 → 9개 SSOT 필드. 허브·스냅샷에 없으면 null/[]."""
    hub = hub or {}
    if fill is None:
        fill = load_fill_snapshot()
    if grades is None:
        grades = load_augment_grades()
    fd = _fill_for(fill, deck.get("id"))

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

    # 264-A: 난이도는 검증된 1차 출처(스냅샷)에 level 이 있을 때만 {level, reason}
    difficulty: dict[str, Any] | None = None
    diff_src = fd.get("difficulty")
    if isinstance(diff_src, dict) and diff_src.get("level") in DIFFICULTY_LEVELS:
        difficulty = {"level": diff_src["level"], "reason": None}

    when_src = fd.get("when_to_play")
    when_to_play = when_src if _is_nonempty_str(when_src) else None

    plan = hub.get("plan")
    leveling_steps = (
        [{"stage": p.get("s"), "text": p.get("t")} for p in plan if isinstance(p, dict) and p.get("t")]
        if isinstance(plan, list)
        else []
    )

    # 264-A: early_board.units — TFT Analytics 2스테이지 보드(배치 좌표 포함)만. 좌표 없으면 넣지 않는다.
    # 264-A: 보강된 덱의 summary 는 같은 보드를 설명하는 TFT Analytics 'Stage 2' 문단 원문을 쓴다(보드와 정합).
    early = hub.get("early")
    early_fill = fd.get("early_board")
    early_units: list[dict[str, Any]] | None = None
    if isinstance(early_fill, dict) and isinstance(early_fill.get("units"), list) and early_fill["units"]:
        early_units = copy.deepcopy(early_fill["units"])
    early_summary = None
    if isinstance(early_fill, dict) and _is_nonempty_str(early_fill.get("summary")):
        early_summary = early_fill["summary"]
    elif isinstance(early, str) and early.strip():
        early_summary = early
    early_board: dict[str, Any] | None = None
    if early_summary is not None or early_units:
        early_board = {"summary": early_summary, "units": early_units}

    # 264-A: mid_board — TFT Analytics 3스테이지 보드 + mid_game_local(한국어 원문)
    mid_fill = fd.get("mid_board")
    mid_board: dict[str, Any] | None = None
    if isinstance(mid_fill, dict):
        mid_summary = mid_fill.get("summary") if _is_nonempty_str(mid_fill.get("summary")) else None
        mid_units = (
            copy.deepcopy(mid_fill["units"])
            if isinstance(mid_fill.get("units"), list) and mid_fill["units"]
            else None
        )
        if mid_summary or mid_units:
            mid_board = {"summary": mid_summary, "units": mid_units}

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
            augs.append(
                {
                    "name": aug.get("n"),
                    "reason": aug.get("w") if aug.get("w") else None,
                    "grade": _augment_grade(aug.get("n"), grades),
                }
            )

    return {
        "playstyle": playstyle,
        "difficulty": difficulty,
        "when_to_play": when_to_play,
        "leveling_steps": leveling_steps,
        "early_board": early_board,
        "mid_board": mid_board,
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
    counts["early_board_units"] = sum(
        1
        for f in fields_by_deck.values()
        if isinstance(f.get("early_board"), dict) and f["early_board"].get("units")
    )
    counts["recommended_augment_grades"] = sum(
        1
        for f in fields_by_deck.values()
        for a in (f.get("recommended_augments") or [])
        if isinstance(a, dict) and a.get("grade")
    )
    return counts


def _augment_grades_block(grades: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": grades.get("schema_version"),
        "provider": grades.get("provider"),
        "source_url": grades.get("source_url"),
        "source_file_sha256": grades.get("source_file_sha256"),
        "cdragon_version": grades.get("cdragon_version"),
        "fetched_at": grades.get("fetched_at"),
        "snapshot": AUGMENT_GRADES_SNAPSHOT_REL,
        "grade_labels": grades.get("grade_labels"),
        "counts": grades.get("counts"),
        "field": "recommended_augments[].grade",
    }


def _external_fill_block(fill: dict[str, Any]) -> dict[str, Any]:
    decks: dict[str, Any] = {}
    for deck_id, fd in sorted((fill.get("decks") or {}).items()):
        if not isinstance(fd, dict):
            continue
        filled: list[str] = []
        if isinstance(fd.get("difficulty"), dict) and fd["difficulty"].get("level"):
            filled.append("difficulty")
        if _is_nonempty_str(fd.get("when_to_play")):
            filled.append("when_to_play")
        if isinstance(fd.get("early_board"), dict) and fd["early_board"].get("units"):
            filled.append("early_board.units")
        if isinstance(fd.get("mid_board"), dict):
            filled.append("mid_board")
        decks[deck_id] = {
            "source": fd.get("source"),
            "comp_slug": fd.get("comp_slug"),
            "comp_page": fd.get("comp_page"),
            "comp_updated_at": fd.get("comp_updated_at"),
            "match": fd.get("match"),
            "filled": filled,
        }
    sources = fill.get("sources") or {}
    return {
        "schema_version": fill.get("schema_version"),
        "snapshot": FILL_SNAPSHOT_REL,
        "fetched_at": fill.get("fetched_at"),
        "patch_label": fill.get("patch_label"),
        "providers": {
            key: {
                "name": (val or {}).get("name"),
                "patch": (val or {}).get("patch"),
                "api_url": (val or {}).get("api_url") or (val or {}).get("api_url_pattern"),
            }
            for key, val in sorted(sources.items())
            if isinstance(val, dict)
        },
        "decks": decks,
        "unmatched": fill.get("unmatched") or {},
    }


def apply_to_meta(
    meta: dict[str, Any],
    hub_decks: dict[str, dict[str, Any]],
    fill: dict[str, Any] | None = None,
    grades: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if fill is None:
        fill = load_fill_snapshot()
    if grades is None:
        grades = load_augment_grades()
    fields_by_deck: dict[str, dict[str, Any]] = {}
    for deck in meta.get("decks", []):
        fields = normalize_deck(deck, hub_decks.get(deck["id"]), fill=fill, grades=grades)
        fields_by_deck[deck["id"]] = fields
        deck.update(fields)
    checked_values = sorted(
        {str((hub_decks[d["id"]].get("guide") or {}).get("checked")) for d in meta.get("decks", []) if d["id"] in hub_decks}
        - {"None"}
    )
    block = meta.setdefault("tftacademy_ssot", {})
    block.update(
        {
            "schema_version": "1.1",
            "contract": "docs/257a-tftacademy-ssot-contract.md",
            "fill_contract": "docs/264a-tft-ssot-fill.md",
            "generator": "scripts/tft_academy_ssot.py",
            "source": "site/extra/tft/index.html#tft-data decks[] + data/tft/meta.json + 264-A sources/*.json",
            "guide_checked": checked_values,
            "augment_patch": meta.get("augment_patch"),
            "fields": list(FIELDS),
            "field_sources": FIELD_SOURCES,
            "unverified_reasons": UNVERIFIED_REASONS,
            "fill_counts": fill_counts(fields_by_deck),
            "augment_grades": _augment_grades_block(grades),
            "external_fill": _external_fill_block(fill),
        }
    )
    return {"fields_by_deck": fields_by_deck, "fill_counts": block["fill_counts"]}


def validate_board(value: Any, label: str) -> list[str]:
    problems: list[str] = []
    if not isinstance(value, dict) or set(value) != {"summary", "units"}:
        return [f"{label} 스키마 오류({{summary, units}} 필요)"]
    summary, units = value["summary"], value["units"]
    if summary is not None and not _is_nonempty_str(summary):
        problems.append(f"{label}.summary 는 빈 문자열일 수 없다")
    if units is None:
        if summary is None:
            problems.append(f"{label} 은 summary·units 모두 null 일 수 없다")
    elif not isinstance(units, list) or not units:
        problems.append(f"{label}.units 는 비어 있지 않은 배열이어야 한다")
    else:
        for i, u in enumerate(units):
            if not isinstance(u, dict) or set(u) != {"n", "c", "cost", "star", "items", "pos"}:
                problems.append(f"{label}.units[{i}] 스키마 오류")
                continue
            if not _is_nonempty_str(u["n"]) or not _is_nonempty_str(u["c"]):
                problems.append(f"{label}.units[{i}] 이름/champion id 누락")
            if not isinstance(u["cost"], int) or isinstance(u["cost"], bool) or not 1 <= u["cost"] <= 7:
                problems.append(f"{label}.units[{i}].cost 범위 오류")
            if not isinstance(u["star"], int) or isinstance(u["star"], bool) or not 1 <= u["star"] <= 3:
                problems.append(f"{label}.units[{i}].star 범위 오류")
            if not isinstance(u["items"], list) or any(not _is_nonempty_str(x) for x in u["items"]):
                problems.append(f"{label}.units[{i}].items 오류")
            if not isinstance(u["pos"], str) or not _POS_RE.fullmatch(u["pos"]):
                problems.append(f"{label}.units[{i}].pos 형식 오류(행-열 0~3, 0~6)")
        seen = [u.get("pos") for u in units if isinstance(u, dict)]
        if len(seen) != len(set(seen)):
            problems.append(f"{label}.units 에 배치 좌표 중복")
    return problems


def validate_deck_fields(fields: dict[str, Any]) -> list[str]:
    """타입·정직성 가드: 미확인 필드는 반드시 null/[], 빈 문자열·날조 형태 차단."""
    problems: list[str] = []
    if "difficulty" in fields:
        d = fields["difficulty"]
        if d is not None:
            if not isinstance(d, dict) or set(d) != {"level", "reason"}:
                problems.append("difficulty 스키마 오류({level, reason})")
            elif d["level"] not in DIFFICULTY_LEVELS:
                problems.append(f"difficulty.level 은 {DIFFICULTY_LEVELS} 중 하나여야 함")
            elif d["reason"] is not None and not _is_nonempty_str(d["reason"]):
                problems.append("difficulty.reason 은 빈 문자열일 수 없음")
    if "when_to_play" in fields:
        w = fields["when_to_play"]
        if w is not None and not _is_nonempty_str(w):
            problems.append("when_to_play 는 null 또는 비어 있지 않은 문자열")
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
        if eb is not None:
            problems.extend(validate_board(eb, "early_board"))
    if "mid_board" in fields:
        mb = fields["mid_board"]
        if mb is not None:
            problems.extend(validate_board(mb, "mid_board"))
    if "item_alternatives" in fields:
        alts = fields["item_alternatives"]
        if not isinstance(alts, list) or any(
            not (isinstance(a, dict) and set(a) == {"unit", "alternatives", "note"} and isinstance(a["alternatives"], list))
            for a in alts
        ):
            problems.append("item_alternatives 스키마 오류")
    if "positioning_tip" in fields:
        tip = fields["positioning_tip"]
        if tip is not None and not _is_nonempty_str(tip):
            problems.append("positioning_tip 은 null 또는 비어 있지 않은 문자열")
    if "recommended_augments" in fields:
        augs = fields["recommended_augments"]
        if not isinstance(augs, list) or any(
            not (isinstance(a, dict) and set(a) == {"name", "reason", "grade"}) for a in augs
        ):
            problems.append("recommended_augments 스키마 오류({name, reason, grade})")
        else:
            for a in augs:
                if not _is_nonempty_str(a["name"]):
                    problems.append("recommended_augments.name 빈 문자열")
                if a["reason"] is not None and not _is_nonempty_str(a["reason"]):
                    problems.append("recommended_augments.reason 빈 문자열")
                if a["grade"] is not None and a["grade"] not in AUGMENT_GRADES:
                    problems.append("recommended_augments.grade 허용값 오류")
    return problems


def check_meta(
    meta: dict[str, Any],
    hub_decks: dict[str, dict[str, Any]],
    fill: dict[str, Any] | None = None,
    grades: dict[str, Any] | None = None,
) -> list[str]:
    if fill is None:
        fill = load_fill_snapshot()
    if grades is None:
        grades = load_augment_grades()
    problems: list[str] = []
    expected: dict[str, dict[str, Any]] = {}
    for deck in meta.get("decks", []):
        want = normalize_deck(deck, hub_decks.get(deck["id"]), fill=fill, grades=grades)
        expected[deck["id"]] = want
        for field in FIELDS:
            if field not in deck:
                problems.append(f"{deck['id']}: 필드 누락 {field}")
            elif deck[field] != want[field]:
                problems.append(f"{deck['id']}: {field} 불일치 — 허브·스냅샷 재정규화 필요")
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
        if block.get("augment_grades") != _augment_grades_block(grades):
            problems.append("tftacademy_ssot.augment_grades 불일치")
        if block.get("external_fill") != _external_fill_block(fill):
            problems.append("tftacademy_ssot.external_fill 불일치")
        if block.get("fill_contract") != "docs/264a-tft-ssot-fill.md":
            problems.append("tftacademy_ssot.fill_contract 불일치")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="257-A/264-A TFTAcademy 9대 기능 SSOT 정규화")
    parser.add_argument("--apply", action="store_true", help="data/tft/meta.json 에 9개 필드 반영")
    parser.add_argument("--check", action="store_true", help="meta.json ↔ 허브·스냅샷·스키마 정합 검증")
    parser.add_argument("--summary", action="store_true", help="필드별 채움 현황 JSON 출력")
    parser.add_argument("--meta", type=Path, default=META_PATH)
    parser.add_argument("--hub", type=Path, default=HUB_PATH)
    parser.add_argument("--fill", type=Path, default=FILL_PATH)
    parser.add_argument("--grades", type=Path, default=AUGMENT_GRADES_PATH)
    args = parser.parse_args(argv)

    try:
        hub_decks = load_hub_decks(args.hub)
        meta = json.loads(args.meta.read_text(encoding="utf-8"))
        fill = load_fill_snapshot(args.fill)
        grades = load_augment_grades(args.grades)
    except (SsotError, OSError, json.JSONDecodeError) as exc:
        print(f"ssot error: {exc}", file=sys.stderr)
        return 1

    if args.apply:
        result = apply_to_meta(meta, hub_decks, fill=fill, grades=grades)
        args.meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result["fill_counts"], ensure_ascii=False))
        return 0

    if args.check:
        problems = check_meta(meta, hub_decks, fill=fill, grades=grades)
        if problems:
            print("ssot check failed:", file=sys.stderr)
            for p in problems:
                print(" -", p, file=sys.stderr)
            return 1
        counts = (meta.get("tftacademy_ssot") or {}).get("fill_counts") or {}
        print("ssot check ok:", json.dumps(counts, ensure_ascii=False))
        return 0

    if args.summary:
        expected = {
            d["id"]: normalize_deck(d, hub_decks.get(d["id"]), fill=fill, grades=grades)
            for d in meta.get("decks", [])
            if "id" in d
        }
        print(json.dumps({"fill_counts": fill_counts(expected), "unverified_reasons": UNVERIFIED_REASONS},
                         ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
