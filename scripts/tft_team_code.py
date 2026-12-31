#!/usr/bin/env python3
"""257-A: Riot TFT 팀 플래너 코드(`02` + 3자리 hex × 10칸 + `TFTSet<N>`) 생성·검증기.

Riot TFT 클라이언트 팀 플래너가 공유하는 코드 형식(공식 문서 없음 · 클라이언트 예시 코드가 규격):

    "02" + 10 × (3자리 hex 12-bit team_planner_code, 빈 칸 "000") + "TFTSet<N>"

근거
  - CommunityDragon 문서 https://www.communitydragon.org/docs/games/tft#team-planner-codes
    — `02`, 3자리 hex 10칸, 빈 칸 `000`, 끝에 세트 이름(`TFTSet19`). 유닛 번호는
      CommunityDragon `cdragon/tft/teamplanner.json` 의 `team_planner_code`(문자열 `character_id` 기준).
  - 독립 교차 확인 두 가지(스냅샷 `cross_check.external_vectors`):
      ① CommunityDragon 문서 예시 `023fd3e9…TFTSet19` = Elise(3fd) + Ahri(3e9)
      ② PivotTFT 가이드의 K/DA Evelynn 리롤 코드 = Evelynn·Graves·Aurora·Ekko·K'Sante·Qiyana·Gragas·Kennen
  - Riot 자체 목록(`v1/tftchampions-teamplanner.json`)은 세트 18까지만 수록되며, 그 세트 17·18 의
    전 유닛 코드가 cdragon `teamplanner.json` 과 100% 일치한다(스냅샷 `cross_check.matches`).
    세트 19 는 Riot 목록에 없어 cdragon 값을 쓰며, 가짜 코드는 만들지 않는다:
    매핑이 1:1 로 검증되지 않는 유닛이 하나라도 있으면 그 덱은 `team_code=null`,
    `team_code_status="unverified"` 로 정직하게 비운다.

스냅샷: `data/tft/sources/teamplanner_TFTSet19.json` (94유닛 · 원본 파일 sha256 기록)

    python3 scripts/tft_team_code.py --check          # meta.json team_code 검증(불일치 시 exit 1)
    python3 scripts/tft_team_code.py --apply          # meta.json 모든 덱 team_code 갱신
    python3 scripts/tft_team_code.py --summary        # 덱별 결과 요약(JSON)
    python3 scripts/tft_team_code.py --decode CODE    # 코드 → 유닛 목록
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
SNAPSHOT_PATH = ROOT / "data" / "tft" / "sources" / "teamplanner_TFTSet19.json"

CODE_RE = re.compile(r"^02([0-9a-fA-F]{30})(TFTSet\d+)$")
MAX_SLOTS = 10


class TeamCodeError(ValueError):
    """팀 플래너 코드 생성·해석 실패."""


# --------------------------------------------------------------------------- #
# 스냅샷 · 매핑
# --------------------------------------------------------------------------- #
def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict[str, Any]:
    if not path.is_file():
        raise TeamCodeError(f"팀 플래너 스냅샷이 없습니다: {path}")
    snap = json.loads(path.read_text(encoding="utf-8"))
    if snap.get("schema_version") != "1.0" or snap.get("set") != "TFTSet19":
        raise TeamCodeError("팀 플래너 스냅샷 스키마/세트 불일치")
    units = snap.get("units")
    if not isinstance(units, list) or len(units) != snap.get("unit_count"):
        raise TeamCodeError("팀 플래너 스냅샷 units/unit_count 불일치")
    return snap


def _planner_name_key(character_id: str) -> str:
    """`DA_Ashe19` · `DA_19_Ahri` · `DA_Seraphine19_Indie` → 덱 `champion_id` 와 같은 키."""
    key = character_id
    if key.startswith("DA_"):
        key = key[3:]
    if key.startswith("19_"):
        key = key[3:]
    key = re.sub(r"19(?:_[A-Za-z0-9]+)?$", "", key)
    return key


def build_index(snap: dict[str, Any]) -> dict[str, Any]:
    """스냅샷에서 세 가지 조회표(character_id · 3자리 hex · 정규화 이름)를 만든다."""
    by_character: dict[str, dict[str, Any]] = {}
    by_hex: dict[str, dict[str, Any]] = {}
    by_key: dict[str, list[dict[str, Any]]] = {}
    for unit in snap["units"]:
        code = int(unit["team_planner_code"])
        if not 1 <= code <= 0xFFF:
            raise TeamCodeError(f"team_planner_code 범위 오류: {unit['character_id']} {code}")
        if f"{code:03x}" != unit["code_hex"]:
            raise TeamCodeError(f"code_hex 불일치: {unit['character_id']}")
        by_character[unit["character_id"]] = unit
        by_hex[unit["code_hex"]] = unit
        by_key.setdefault(_planner_name_key(unit["character_id"]), []).append(unit)
    return {"snap": snap, "by_character": by_character, "by_hex": by_hex, "by_key": by_key}


def resolve_champion(index: dict[str, Any], champion_id: str) -> tuple[dict[str, Any] | None, str]:
    """덱 유닛 `champion_id` → 팀 플래너 유닛 1개. 0개·2개 이상이면 (None, 사유)."""
    hits = index["by_key"].get(champion_id, [])
    if len(hits) == 1:
        return hits[0], "ok"
    if not hits:
        return None, "no-planner-entry"
    return None, "ambiguous-planner-entry:" + ",".join(h["character_id"] for h in hits)


# --------------------------------------------------------------------------- #
# 생성 · 검증
# --------------------------------------------------------------------------- #
def build_team_code(index: dict[str, Any], champion_ids: list[str]) -> dict[str, Any]:
    """챔피언 ID 목록(최대 10) → {team_code, status, set, slots, unresolved}.

    하나라도 매핑이 1:1 로 검증되지 않으면 team_code=None · status="unverified"(가짜 코드 금지).
    """
    snap = index["snap"]
    set_name = snap["set"]
    if len(champion_ids) > MAX_SLOTS:
        return {
            "team_code": None,
            "team_code_status": "unverified",
            "team_code_set": set_name,
            "slots": [],
            "unresolved": [{"champion_id": "*", "reason": f"units>{MAX_SLOTS}"}],
        }
    if len(set(champion_ids)) != len(champion_ids):
        return {
            "team_code": None,
            "team_code_status": "unverified",
            "team_code_set": set_name,
            "slots": [],
            "unresolved": [{"champion_id": "*", "reason": "duplicate-unit"}],
        }
    slots: list[dict[str, Any]] = []
    unresolved: list[dict[str, str]] = []
    hexes: list[str] = []
    for champion_id in champion_ids:
        unit, reason = resolve_champion(index, champion_id)
        if unit is None:
            unresolved.append({"champion_id": champion_id, "reason": reason})
            hexes.append("000")
            continue
        # 표시 이름이 있는 경우 cdragon display_name 과 다르면 교차 확인용으로 남긴다.
        slots.append(
            {
                "slot": len(slots) + 1,
                "champion_id": champion_id,
                "planner_character_id": unit["character_id"],
                "planner_display_name": unit["display_name"],
                "team_planner_code": unit["team_planner_code"],
                "hex": unit["code_hex"],
            }
        )
        hexes.append(unit["code_hex"])
    if unresolved:
        return {
            "team_code": None,
            "team_code_status": "unverified",
            "team_code_set": set_name,
            "slots": slots,
            "unresolved": unresolved,
        }
    hexes.extend(["000"] * (MAX_SLOTS - len(hexes)))
    code = "02" + "".join(hexes) + set_name
    # 생성한 코드는 반드시 자기 검증기를 통과해야 한다.
    decoded = decode_team_code(index, code)
    if [s["planner_character_id"] for s in slots] != decoded:
        raise TeamCodeError("생성한 팀 코드의 자기 검증 실패")
    return {
        "team_code": code,
        "team_code_status": "verified",
        "team_code_set": set_name,
        "slots": slots,
        "unresolved": [],
    }


def decode_team_code(index: dict[str, Any], code: str) -> list[str]:
    """`02…TFTSet19` 코드 → `character_id` 목록(빈 칸 000 제외). 잘못된 코드는 TeamCodeError."""
    if not isinstance(code, str):
        raise TeamCodeError("팀 코드가 문자열이 아닙니다")
    match = CODE_RE.fullmatch(code.strip())
    if not match:
        raise TeamCodeError(f"팀 코드 형식 오류: {code!r}")
    hexes, set_name = match.group(1).lower(), match.group(2)
    if set_name != index["snap"]["set"]:
        raise TeamCodeError(f"팀 코드 세트 불일치: {set_name} != {index['snap']['set']}")
    out: list[str] = []
    seen: set[str] = set()
    for i in range(MAX_SLOTS):
        hex_code = hexes[i * 3 : i * 3 + 3]
        if hex_code == "000":
            continue
        unit = index["by_hex"].get(hex_code)
        if unit is None:
            raise TeamCodeError(f"알 수 없는 팀 플래너 코드: {hex_code}")
        if unit["character_id"] in seen:
            raise TeamCodeError(f"중복 유닛: {unit['character_id']}")
        seen.add(unit["character_id"])
        out.append(unit["character_id"])
    if not out:
        raise TeamCodeError("빈 팀 코드")
    return out


def validate_code_for_deck(index: dict[str, Any], deck: dict[str, Any]) -> list[str]:
    """덱의 team_code 필드가 실데이터와 정합하는지 검사(문제 목록 반환)."""
    problems: list[str] = []
    deck_id = deck.get("id")
    expected = build_team_code(index, [u.get("champion_id", "") for u in deck.get("units", [])])
    code = deck.get("team_code")
    if code != expected["team_code"]:
        problems.append(f"{deck_id}: team_code 불일치 {code!r} != {expected['team_code']!r}")
    if deck.get("team_code_status") != expected["team_code_status"]:
        problems.append(f"{deck_id}: team_code_status 불일치 {deck.get('team_code_status')!r}")
    if deck.get("team_code_set") != expected["team_code_set"]:
        problems.append(f"{deck_id}: team_code_set 불일치 {deck.get('team_code_set')!r}")
    if code is not None:
        if not CODE_RE.fullmatch(code):
            problems.append(f"{deck_id}: 형식 오류 {code!r}")
        else:
            decoded = decode_team_code(index, code)
            want = [s["planner_character_id"] for s in expected["slots"]]
            if decoded != want:
                problems.append(f"{deck_id}: 디코드 결과 불일치 {decoded} != {want}")
            if set(decoded) - set(want):
                problems.append(f"{deck_id}: 덱에 없는 챔피언이 코드에 있음")
    elif expected["team_code"] is not None and deck.get("team_code_status") != "unverified":
        problems.append(f"{deck_id}: team_code=null 인데 unverified 표기가 아님")
    return problems


# --------------------------------------------------------------------------- #
# meta.json 적용 · 검사
# --------------------------------------------------------------------------- #
def apply_to_meta(meta: dict[str, Any], index: dict[str, Any]) -> dict[str, Any]:
    """모든 덱에 team_code · team_code_status · team_code_set 및 top-level 출처 기록을 기록."""
    snap = index["snap"]
    results = []
    for deck in meta.get("decks", []):
        built = build_team_code(index, [u.get("champion_id", "") for u in deck.get("units", [])])
        deck["team_code"] = built["team_code"]
        deck["team_code_status"] = built["team_code_status"]
        deck["team_code_set"] = built["team_code_set"]
        results.append(
            {
                "id": deck["id"],
                "name": deck.get("name"),
                "team_code": built["team_code"],
                "team_code_status": built["team_code_status"],
                "units": len(deck.get("units", [])),
                "slots": built["slots"],
                "unresolved": built["unresolved"],
            }
        )
    block = meta.setdefault("tftacademy_ssot", {})
    block["team_code"] = {
        "schema_version": "1.0",
        "set": snap["set"],
        "format": "02 + 10×(3-hex team_planner_code, empty=000) + TFTSet19",
        "provider": "communitydragon-teamplanner",
        "source_url": snap["source_url"],
        "source_file_sha256": snap["source_file_sha256"],
        "snapshot": "data/tft/sources/teamplanner_TFTSet19.json",
        "fetched_at": snap["fetched_at"],
        "cross_checked_against_riot_sets": ["TFTSet17", "TFTSet18"],
        "generator": "scripts/tft_team_code.py",
    }
    return {"results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="257-A Riot TFT 팀 플래너 코드 생성·검증기")
    parser.add_argument("--apply", action="store_true", help="data/tft/meta.json 덱 team_code 갱신")
    parser.add_argument("--check", action="store_true", help="meta.json team_code 검증만 수행")
    parser.add_argument("--summary", action="store_true", help="덱별 결과 JSON 출력")
    parser.add_argument("--decode", metavar="CODE", help="팀 코드를 유닛 목록으로 해석")
    parser.add_argument("--meta", type=Path, default=META_PATH)
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT_PATH)
    args = parser.parse_args(argv)

    try:
        index = build_index(load_snapshot(args.snapshot))
    except (TeamCodeError, OSError, json.JSONDecodeError) as exc:
        print(f"team code error: {exc}", file=sys.stderr)
        return 1

    if args.decode:
        try:
            decoded = decode_team_code(index, args.decode)
        except TeamCodeError as exc:
            print(f"team code error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps({"code": args.decode, "character_ids": decoded}, ensure_ascii=False))
        return 0

    meta = json.loads(args.meta.read_text(encoding="utf-8"))
    if args.apply:
        result = apply_to_meta(meta, index)
        args.meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.summary:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"applied team_code to {len(result['results'])} decks")
        return 0

    if args.check:
        problems: list[str] = []
        for deck in meta.get("decks", []):
            problems.extend(validate_code_for_deck(index, deck))
        block = (meta.get("tftacademy_ssot") or {}).get("team_code")
        if not isinstance(block, dict) or block.get("source_file_sha256") != index["snap"]["source_file_sha256"]:
            problems.append("tftacademy_ssot.team_code 출처 기록이 스냅샷과 다릅니다")
        if problems:
            print("team code check failed:", file=sys.stderr)
            for p in problems:
                print(" -", p, file=sys.stderr)
            return 1
        verified = sum(1 for d in meta["decks"] if d.get("team_code_status") == "verified")
        print(f"team code check ok: {len(meta['decks'])} decks · verified {verified} · null {len(meta['decks']) - verified}")
        return 0

    if args.summary:
        out = [
            {
                "id": d["id"],
                "name": d.get("name"),
                "team_code": d.get("team_code"),
                "team_code_status": d.get("team_code_status"),
            }
            for d in meta.get("decks", [])
        ]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
