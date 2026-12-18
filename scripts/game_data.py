#!/usr/bin/env python3
"""게임 데이터 단일 진실 공급원(SSOT) 로더 — `data/game-data/<slug>/` → dist 번들.

    python3 scripts/game_data.py --check                 # 스키마·정합성 검사만 (빌드 없이)
    python3 scripts/game_data.py --print silver-palace   # 확정 값(facts)과 요약 출력

왜 있나 (BUGS.md B-2)
  게임 허브(`site/extra/<slug>/index.html`)가 자기 안에만 들고 있던 캐릭터·보스·임무 같은
  자료를 `data/game-data/<slug>/*.json` 한 곳으로 옮겨 두고, 빌드가 이 파일들로
  `assets/data/game-data/<slug>.js`(=`window.NEXA_GAME_DATA["<slug>"]`)를 만듭니다.
  허브·가이드·검사가 모두 같은 값을 읽으므로 "가이드만 고치고 허브를 안 고쳐 숫자가
  갈라지는" 드리프트가 생길 자리가 없어집니다.

폴더 규칙 (게임 1종 = 폴더 1개)
  data/game-data/<slug>/meta.json        신원·버전·확인일·섹션 선언
  data/game-data/<slug>/characters.json  로스터·다른 표기·캐릭터 해설
  data/game-data/<slug>/attributes.json  속성·역할·공명 등 규칙 자료
  data/game-data/<slug>/bosses.json      보스 저항·표 행 매핑
  data/game-data/<slug>/missions.json    임무 시트
  data/game-data/<slug>/facts.json       문장에 숫자로 등장하는 확정 값(선택)

  `characters`·`attributes` 외 섹션은 게임마다 필요한 것만 두면 됩니다.
  meta.json 의 `sections` 에 적힌 것만 번들에 실립니다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GAME_DATA_DIR = DATA / "game-data"
SCHEMA_VERSION = 1
SOURCE_EXT = "json"

REQUIRED_SECTIONS = ("meta", "characters", "attributes")
OPTIONAL_SECTIONS = ("bosses", "missions", "facts")

OBTAIN_VALUES = ("free", "banner", "soon")
MISSION_STATUS_VALUES = ("published", "draft")


class GameDataError(SystemExit):
    """정합성 위반 — 빌드를 멈춥니다(조용히 넘어가면 화면 간 수치가 갈라집니다)."""

    def __init__(self, slug: str, problems: list[str]):
        self.slug = slug
        self.problems = problems
        body = "\n".join(f"  · {p}" for p in problems)
        super().__init__(f"[game-data] {slug}: 자료 정합성 오류 {len(problems)}건\n{body}")


def slugs() -> list[str]:
    """`data/game-data/` 아래 게임 slug 목록(정렬)."""
    if not GAME_DATA_DIR.exists():
        return []
    return sorted(p.name for p in GAME_DATA_DIR.iterdir() if p.is_dir() and (p / "meta.json").is_file())


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise GameDataError(path.parent.name, [f"{path.name}: JSON 파싱 오류 {exc}"]) from exc


def load(slug: str) -> dict:
    """게임 1종의 섹션을 모두 읽어 `{section: data}` 로 돌려줍니다(검증 포함)."""
    folder = GAME_DATA_DIR / slug
    if not folder.is_dir():
        raise GameDataError(slug, [f"폴더 없음: data/game-data/{slug}/"])
    meta = _load_json(folder / "meta.json")
    sections = tuple(meta.get("sections") or REQUIRED_SECTIONS)
    game: dict = {"meta": meta}
    problems: list[str] = []
    for section in sections:
        path = folder / f"{section}.{SOURCE_EXT}"
        if not path.is_file():
            problems.append(f"meta.sections 에 선언된 {section}.json 이 없음")
            continue
        game[section] = _load_json(path)
    if problems:
        raise GameDataError(slug, problems)
    problems = validate(game, slug)
    if problems:
        raise GameDataError(slug, problems)
    return game


def derive_facts(game: dict) -> dict:
    """데이터에서 계산되는 확정 값 — 손으로 적지 않습니다(적으면 그 순간 이중 관리)."""
    roster = game.get("characters", {}).get("roster") or []
    facts = game.get("facts") or {}
    starter = int(((facts.get("starter_pull") or {}).get("guaranteed_characters") or 0))
    counts = {key: 0 for key in OBTAIN_VALUES}
    for char in roster:
        obtain = char.get("obtain")
        if obtain in counts:
            counts[obtain] += 1
    rows: list[str] = []
    for boss in game.get("bosses", {}).get("resist") or []:
        row = boss.get("row")
        if row and row not in rows:
            rows.append(row)
    return {
        "roster": {
            "total": len(roster),
            **counts,
            "free_with_starter_pull": counts["free"] + starter,
        },
        "attributes": {"count": len(game.get("attributes", {}).get("info") or {})},
        "bosses": {
            "table_rows": len(rows),
            "resist_entries": len(game.get("bosses", {}).get("resist") or []),
        },
    }


def resolved_facts(game: dict) -> dict:
    """facts.json 의 확정 값 + 데이터에서 계산한 값. 같은 키가 양쪽에 있으면 값이 같아야 합니다."""
    declared = json.loads(json.dumps(game.get("facts") or {}))
    derived = derive_facts(game)
    for key, values in derived.items():
        merged = declared.setdefault(key, {})
        for name, value in values.items():
            if name in merged and merged[name] != value:
                raise GameDataError(game["meta"]["slug"], [
                    f"facts.{key}.{name} = {merged[name]} 인데 데이터에서 계산한 값은 {value} 입니다 — 한쪽만 고쳤습니다"])
            merged[name] = value
    return declared


def validate(game: dict, slug: str | None = None) -> list[str]:
    """섹션 사이의 참조·중복·값 범위를 확인합니다. 문제가 없으면 빈 리스트."""
    meta = game.get("meta") or {}
    slug = slug or meta.get("slug") or ""
    problems: list[str] = []
    if meta.get("schema") != SCHEMA_VERSION:
        problems.append(f"meta.schema 는 {SCHEMA_VERSION} 이어야 합니다 (현재 {meta.get('schema')!r})")
    if meta.get("slug") != slug:
        problems.append(f"meta.slug({meta.get('slug')!r}) 가 폴더 이름({slug!r})과 다릅니다")
    for section in meta.get("sections") or REQUIRED_SECTIONS:
        if section not in REQUIRED_SECTIONS + OPTIONAL_SECTIONS:
            problems.append(f"meta.sections 에 모르는 섹션 {section!r}")
    if not (meta.get("checked_at") or "").strip():
        problems.append("meta.checked_at 가 비어 있습니다")

    attrs = game.get("attributes") or {}
    attr_info = attrs.get("info") or {}
    if not attr_info:
        problems.append("attributes.info 가 비어 있습니다")
    role_order = attrs.get("roleOrder") or []
    for key in ("roleLabel", "roleTip"):
        unknown = [r for r in (attrs.get(key) or {}) if r not in role_order]
        if unknown:
            problems.append(f"attributes.{key} 에 roleOrder 에 없는 역할 {unknown}")
    for role in role_order:
        for key in ("roleLabel", "roleTip", "squadRoleKo", "squadRoleMiss"):
            if role not in (attrs.get(key) or {}):
                problems.append(f"attributes.{key} 에 역할 {role!r} 설명이 없습니다")

    chars = game.get("characters") or {}
    roster = chars.get("roster") or []
    if not roster:
        problems.append("characters.roster 가 비어 있습니다")
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    for index, char in enumerate(roster):
        where = f"characters.roster[{index}]"
        char_id = char.get("id")
        if not char_id:
            problems.append(f"{where}: id 없음")
            continue
        if char_id in seen_ids:
            problems.append(f"{where}: id 중복 {char_id!r}")
        seen_ids.add(char_id)
        name = char.get("name")
        if name in seen_names:
            problems.append(f"{where}: 표시 이름 중복 {name!r} — 파티 편성이 이름으로 찾습니다")
        seen_names.add(name)
        for field in ("name", "en", "rarity", "attr", "role", "roleLabel", "obtain", "obtainLabel"):
            if char.get(field) in (None, ""):
                problems.append(f"{where}: {field} 없음")
        if char.get("attr") not in attr_info:
            problems.append(f"{where}: attr {char.get('attr')!r} 가 attributes.info 에 없습니다")
        if char.get("role") not in role_order:
            problems.append(f"{where}: role {char.get('role')!r} 가 attributes.roleOrder 에 없습니다")
        if char.get("obtain") not in OBTAIN_VALUES:
            problems.append(f"{where}: obtain {char.get('obtain')!r} 는 {OBTAIN_VALUES} 중 하나여야 합니다")
    guide = chars.get("guide") or {}
    for char_id in guide:
        if char_id not in seen_ids:
            problems.append(f"characters.guide 의 {char_id!r} 가 로스터에 없습니다")
    for char_id in seen_ids:
        if char_id not in guide:
            problems.append(f"characters.guide 에 {char_id!r} 해설이 없습니다")
    for char_id in chars.get("aka") or {}:
        if char_id not in seen_ids:
            problems.append(f"characters.aka 의 {char_id!r} 가 로스터에 없습니다")

    bosses = game.get("bosses")
    if bosses:
        by_row: dict[str, list[str]] = {}
        for index, boss in enumerate(bosses.get("resist") or []):
            where = f"bosses.resist[{index}]"
            row = boss.get("row")
            if not row:
                problems.append(f"{where}: row 없음 — 허브 표 행 id(boss-<row>)와 이어야 합니다")
                continue
            if boss.get("attr") not in attr_info:
                problems.append(f"{where}: attr {boss.get('attr')!r} 가 attributes.info 에 없습니다")
            if not boss.get("name"):
                problems.append(f"{where}: name 없음")
            attrs_of_row = by_row.setdefault(row, [])
            if boss.get("attr") in attrs_of_row:
                problems.append(f"{where}: {row!r} 행에 같은 속성 {boss.get('attr')!r} 이 두 번 있습니다")
            attrs_of_row.append(boss.get("attr"))

    missions = game.get("missions")
    if missions:
        seen_slugs: set[str] = set()
        for index, row in enumerate(missions.get("rows") or []):
            where = f"missions.rows[{index}]"
            mission_slug = row.get("slug")
            if not mission_slug:
                problems.append(f"{where}: slug 없음")
                continue
            if mission_slug in seen_slugs:
                problems.append(f"{where}: slug 중복 {mission_slug!r}")
            seen_slugs.add(mission_slug)
            if row.get("status") not in MISSION_STATUS_VALUES:
                problems.append(f"{where}: status {row.get('status')!r} 는 {MISSION_STATUS_VALUES} 중 하나여야 합니다")
            for field in ("category", "title"):
                if not (row.get(field) or "").strip():
                    problems.append(f"{where}: {field} 없음")
            steps = row.get("steps")
            if not isinstance(steps, list) or not steps:
                problems.append(f"{where}: steps 가 비어 있습니다")

    facts = game.get("facts") or {}
    for group, values in facts.items():
        if group == "note" or not isinstance(values, dict):
            continue
        for key, value in values.items():
            if key == "note":
                continue
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                problems.append(f"facts.{group}.{key} 는 1 이상의 정수여야 합니다 (현재 {value!r})")
    return problems


def facts_of(game: dict) -> dict:
    """허브·검사가 쓰는 확정 값 묶음(= facts.json + 계산값)."""
    return resolved_facts(game)


# 문장 속 숫자가 SSOT 와 어긋나는지 보는 규칙 (BUGS.md B-2 드리프트 방지).
# 정규식은 '그 사실을 말하는 문장'만 집도록 앞말을 좁혀 두었습니다.
#   · '한정 캐릭터 1명 확정'은 천장 문장이라 제외 — 로스터 인원이 아닙니다.
#   · '게이트 보스 4종'은 게이트 보스 문장이라 제외 — 보스 표 12행이 아닙니다.
# 사실 키를 돌려주는 함수 대신 (그룹, 이름) 쌍을 적어 두고 facts_of() 결과에서 꺼냅니다.
FACT_RULES: tuple[tuple[str, str, str, str], ...] = (
    ("로스터 인원", r"(?<!한정 )캐릭터 (\d+)명", "roster", "total"),
    ("보스 표 행 수", r"(?<!게이트 )보스 (\d+)종", "bosses", "table_rows"),
    ("속성 수", r"(\d+)속성", "attributes", "count"),
    ("게이트 수", r"게이트 (\d+)종", "gates", "count"),
    ("활력 상한", r"활력 상한은 (\d+)", "vitality", "cap"),
    ("한정 천장", r"한정 캐릭터 공연은 (\d+)회", "pity", "limited"),
)


def fact_conflicts(slug: str, facts: dict, text: str, where: str) -> tuple[list[str], dict[str, int]]:
    """글 안의 숫자를 SSOT 와 대조합니다. (문제 목록, 규칙별 검사 횟수)를 돌려줍니다."""
    problems: list[str] = []
    seen: dict[str, int] = {}
    for label, pattern, group, name in FACT_RULES:
        expected = (facts.get(group) or {}).get(name)
        if expected is None:
            continue
        for match in re.finditer(pattern, text):
            found = int(match.group(1))
            seen[label] = seen.get(label, 0) + 1
            if found != expected:
                line = text.count("\n", 0, match.start()) + 1
                problems.append(
                    f"{where}:{line} — {label} '{match.group(0)}' 인데 SSOT 값은 {expected} 입니다"
                    f" (data/game-data/{slug}/)")
    return problems, seen


def hub_inline_guards(game: dict) -> tuple[str, list[str]]:
    """허브 HTML 에 다시 들어오면 안 되는 자료 이름과 허브 경로(meta.json 의 hub 절)."""
    hub = (game.get("meta") or {}).get("hub") or {}
    return hub.get("path") or "", list(hub.get("inline_guard") or [])


def bundle_payload(game: dict) -> dict:
    """번들에 실을 내용 — meta + 선언된 섹션 + 계산된 facts."""
    payload: dict = {"meta": game["meta"]}
    for section in game["meta"].get("sections") or REQUIRED_SECTIONS:
        if section in game and section != "facts":
            payload[section] = game[section]
    payload["facts"] = facts_of(game)
    return payload


def bundle_js(slug: str, payload: dict, *, source: str = "scripts/game_data.py") -> str:
    """`window.NEXA_GAME_DATA["<slug>"]` 를 정의하는 스크립트 본문(결정적 출력)."""
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    return (
        f"/* 자동 생성 — 직접 고치지 마세요. 원본: data/game-data/{slug}/*.json · 생성: {source}\n"
        f"   빌드: python3 scripts/build.py --clean · 규칙: docs/UNIFIED-GAME-DATA.md */\n"
        "window.NEXA_GAME_DATA = window.NEXA_GAME_DATA || {};\n"
        f'window.NEXA_GAME_DATA[{json.dumps(slug)}] = {body};\n'
    )


def bundle_json(payload: dict) -> str:
    """같은 내용의 순수 JSON — 테스트·도구가 그대로 읽습니다."""
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=False) + "\n"


def write_bundles(dist: Path, *, verbose: bool = True) -> int:
    """`<dist>/assets/data/game-data/` 에 게임별 번들 + 목록(index.json)을 씁니다."""
    out_dir = dist / "assets" / "data" / "game-data"
    out_dir.mkdir(parents=True, exist_ok=True)
    games: dict[str, dict] = {}
    written = 0
    for slug in slugs():
        game = load(slug)
        payload = bundle_payload(game)
        js = bundle_js(slug, payload)
        (out_dir / f"{slug}.js").write_text(js, encoding="utf-8")
        (out_dir / f"{slug}.json").write_text(bundle_json(payload), encoding="utf-8")
        written += 2
        games[slug] = {
            "checked_at": game["meta"].get("checked_at"),
            "sections": [s for s in game["meta"].get("sections") or REQUIRED_SECTIONS if s != "facts"],
            "facts": facts_of(game),
            "js_bytes": len(js.encode("utf-8")),
        }
        if verbose:
            print(f"[build]   · /assets/data/game-data/{slug}.js — {len(js.encode('utf-8')):,}바이트"
                  f" (로스터 {games[slug]['facts']['roster']['total']}명 · 보스 표 "
                  f"{games[slug]['facts']['bosses']['table_rows']}행)")
    index = {"schema": SCHEMA_VERSION, "games": games}
    (out_dir / "index.json").write_text(bundle_json(index), encoding="utf-8")
    return written + 1


def main() -> int:
    parser = argparse.ArgumentParser(description="게임 데이터 SSOT(data/game-data) 검사·출력")
    parser.add_argument("--check", action="store_true", help="모든 게임의 자료 정합성만 검사합니다")
    parser.add_argument("--print", dest="show", metavar="SLUG", help="게임 1종의 확정 값을 출력합니다")
    args = parser.parse_args()

    targets = slugs()
    if not targets:
        print("[game-data] data/game-data/ 에 게임 폴더가 없습니다")
        return 0

    if args.show:
        game = load(args.show)
        print(json.dumps(facts_of(game), ensure_ascii=False, indent=2, sort_keys=False))
        return 0

    problems = 0
    for slug in targets:
        try:
            game = load(slug)
        except GameDataError as exc:
            print(exc, file=sys.stderr)
            problems += 1
            continue
        facts = facts_of(game)
        print(f"[game-data] {slug} — 섹션 {', '.join(k for k in game if k != 'meta')} · "
              f"로스터 {facts['roster']['total']}명(무료 {facts['roster']['free']}) · "
              f"속성 {facts['attributes']['count']} · 보스 표 {facts['bosses']['table_rows']}행 · "
              f"임무 {len((game.get('missions') or {}).get('rows') or [])}건")
    if problems:
        print(f"[game-data] 오류 {problems}건", file=sys.stderr)
        return 1
    print(f"[game-data] 정합성 OK — 게임 {len(targets)}종")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
