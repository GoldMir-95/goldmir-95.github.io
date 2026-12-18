#!/usr/bin/env python3
"""게임 자료 단일화(SSOT) 회귀 검사 — BUGS.md B-2 / B-5.

    python3 scripts/build.py --clean     # 먼저 빌드해야 dist 쪽 검사가 돌아갑니다
    python3 tests/verify_game_data_v1.py

검사 항목
  1. data/game-data/<slug>/ 정합성 (스키마·참조·중복·값 범위) + 검사기 자체가 오류를 잡는지(음성 테스트)
  2. dist 번들이 SSOT 와 바이트까지 같은지 (dist 수동 편집 금지, 결정적 빌드)
  3. 허브 HTML 에 자료가 다시 하드코딩되지 않았는지 · 번들을 자료 정의보다 먼저 읽는지
  4. 허브의 보스 표 행 id(boss-<row>)·속성과 bosses.json 이 같은지 (표 ↔ 파티 진단 드리프트 방지)
  5. 문장 속 숫자(캐릭터 N명·보스 N종·N속성·게이트 N종·활력 상한·천장)가 SSOT 와 같은지
  6. 대표 게임의 localStorage 키가 그대로인지 (자료를 밖으로 옮겨도 저장 데이터 호환 유지)
"""
from __future__ import annotations

import copy
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import game_data  # noqa: E402

problems: list[str] = []
notes: list[str] = []

# 자료가 밖으로 나간 뒤에도 그대로여야 하는 저장 키 (허브가 쓰는 사용자 데이터)
EXPECTED_STORAGE_KEYS = (
    "sp_favs", "sp_steps", "sp_squad", "sp_routine", "sp_board", "sp_clues", "sp_theme",
    "nexa:sp:roster:v1", "nexa:sp:party:v1", "nexa:sp:squad2:v1",
)


def check_ssot() -> list[str]:
    """1. SSOT 정합성 + 검사기 음성 테스트."""
    slugs = game_data.slugs()
    if not slugs:
        problems.append("data/game-data/ 에 게임 폴더가 하나도 없습니다")
        return []
    loaded = {}
    for slug in slugs:
        try:
            loaded[slug] = game_data.load(slug)
        except game_data.GameDataError as exc:
            problems.extend(str(exc).splitlines()[1:] or [str(exc)])
    for slug, game in loaded.items():
        facts = game_data.facts_of(game)
        notes.append(f"{slug}: 로스터 {facts['roster']['total']}명(무료 {facts['roster']['free']}·"
                     f"뽑기 {facts['roster']['banner']}·예정 {facts['roster']['soon']}) · "
                     f"속성 {facts['attributes']['count']} · 보스 표 {facts['bosses']['table_rows']}행"
                     f"(저항 항목 {facts['bosses']['resist_entries']}) · "
                     f"임무 {len((game.get('missions') or {}).get('rows') or [])}건")
    return slugs


def negative_tests() -> None:
    """검사기가 실제로 나쁜 자료를 잡는지 — 통과만 하는 검사기는 의미가 없습니다."""
    slug = game_data.slugs()[0]
    base = game_data.load(slug)
    first_char = (base.get("characters", {}).get("roster") or [{"id": None}])[0]["id"]
    facts_group, facts_key = next(
        (group, key)
        for group, values in base["facts"].items()
        if isinstance(values, dict)
        for key, value in values.items()
        if isinstance(value, int) and not isinstance(value, bool)
    )
    has_bosses = bool((base.get("bosses") or {}).get("resist"))
    has_missions = bool((base.get("missions") or {}).get("rows"))

    def broken(mutate) -> list[str]:
        clone = copy.deepcopy(base)
        mutate(clone)
        return game_data.validate(clone, slug)

    cases = {
        "로스터 id 중복": lambda g: g["characters"]["roster"].append(dict(g["characters"]["roster"][0])),
        "없는 속성": lambda g: g["characters"]["roster"][0].__setitem__("attr", "plasma"),
        "없는 역할": lambda g: g["characters"]["roster"][0].__setitem__("role", "healer"),
        "해설 없는 캐릭터": lambda g: g["characters"]["guide"].pop(first_char, None),
        "로스터에 없는 해설": lambda g: g["characters"]["guide"].__setitem__("nobody", {"summary": "x"}),
        "meta slug 불일치": lambda g: g["meta"].__setitem__("slug", "other-game"),
        "facts 값 0": lambda g: g["facts"][facts_group].__setitem__(facts_key, 0),
    }
    if has_bosses:
        cases["보스 행 없음"] = lambda g: g["bosses"]["resist"][0].pop("row", None)
    if has_missions:
        cases["임무 slug 중복"] = lambda g: g["missions"]["rows"].append(dict(g["missions"]["rows"][0]))
        cases["임무 status 오타"] = lambda g: g["missions"]["rows"][0].__setitem__("status", "live")
    for label, mutate in cases.items():
        if not broken(mutate):
            problems.append(f"음성 테스트 실패 — {label} 를 검사기가 잡지 못했습니다")

    # 파생 값과 facts.json 이 어긋나면 오류여야 합니다.
    clash = copy.deepcopy(base)
    clash.setdefault("facts", {}).setdefault("roster", {})["total"] = 19
    try:
        game_data.facts_of(clash)
        problems.append("음성 테스트 실패 — facts.roster.total 이 계산값과 달라도 통과했습니다")
    except game_data.GameDataError:
        pass


def check_bundles(slugs: list[str]) -> None:
    """2. dist 번들이 SSOT 와 같은지 (결정적 빌드·dist 수동 편집 금지)."""
    if not DIST.exists():
        problems.append("dist/ 가 없습니다 — python3 scripts/build.py --clean 을 먼저 실행하세요")
        return
    index_path = DIST / "assets" / "data" / "game-data" / "index.json"
    if not index_path.exists():
        problems.append("dist/assets/data/game-data/index.json 없음")
        index = {}
    else:
        index = json.loads(index_path.read_text(encoding="utf-8")).get("games") or {}
    for slug in slugs:
        game = game_data.load(slug)
        payload = game_data.bundle_payload(game)
        expected = {
            f"{slug}.js": game_data.bundle_js(slug, payload),
            f"{slug}.json": game_data.bundle_json(payload),
        }
        for name, text in expected.items():
            path = DIST / "assets" / "data" / "game-data" / name
            if not path.exists():
                problems.append(f"dist/assets/data/game-data/{name} 없음")
            elif path.read_text(encoding="utf-8") != text:
                problems.append(f"dist/assets/data/game-data/{name} 이 SSOT 와 다릅니다 — 다시 빌드하세요")
        if slug not in index:
            problems.append(f"index.json 에 {slug} 가 없습니다")
        else:
            facts = game_data.facts_of(game)
            if index[slug].get("facts") != facts:
                problems.append(f"index.json 의 {slug} facts 가 SSOT 와 다릅니다")


def hub_html(slug: str, game: dict) -> str:
    hub_url, _ = game_data.hub_inline_guards(game)
    if not hub_url:
        return ""
    path = DIST / hub_url.strip("/") / "index.html"
    if not path.exists():
        problems.append(f"허브 HTML 없음: dist/{hub_url.strip('/')}/index.html")
        return ""
    return path.read_text(encoding="utf-8")


def check_hub(slug: str, game: dict) -> None:
    """3. 허브 HTML 에 자료 리터럴이 없는지 + 번들을 자료보다 먼저 읽는지."""
    raw = hub_html(slug, game)
    if not raw:
        return
    source = (ROOT / "site" / "extra" / slug / "index.html")
    if not source.exists():
        return
    src_text = source.read_text(encoding="utf-8")
    _, guards = game_data.hub_inline_guards(game)
    bundle_src = f"/assets/data/game-data/{slug}.js"
    for name in guards:
        pattern = rf"\b(?:const|let|var)\s+{re.escape(name)}\s*=\s*[\r\[{{]"
        if re.search(pattern, src_text):
            problems.append(f"site/extra/{slug}/index.html: {name} 리터럴이 남아 있습니다(B-2 회귀)")
        if re.search(pattern, raw):
            problems.append(f"dist/{slug}/index.html: {name} 리터럴이 남아 있습니다(B-2 회귀)")
    if bundle_src not in src_text:
        problems.append(f"site/extra/{slug}/index.html 가 {bundle_src} 를 읽지 않습니다")
    else:
        first_use = re.search(rf'\bconst\s+\w*DATA\w*\s*=\s*\(window\.NEXA_GAME_DATA', src_text)
        if first_use and src_text.index(bundle_src) > first_use.start():
            problems.append(f"site/extra/{slug}/index.html: 자료 스크립트가 자료 사용보다 뒤에 있습니다")
    for key in EXPECTED_STORAGE_KEYS:
        if key not in src_text:
            problems.append(f"site/extra/{slug}/index.html: 저장 키 {key} 가 사라졌습니다(호환성)")


def check_boss_table(slug: str, game: dict) -> None:
    """4. 허브 표 행 id·속성 ↔ bosses.json."""
    bosses = game.get("bosses")
    if not bosses:
        return
    raw = hub_html(slug, game)
    if not raw:
        return
    ssot: dict[str, set[str]] = {}
    for entry in bosses.get("resist") or []:
        ssot.setdefault(entry["row"], set()).add(entry["attr"])
    table: dict[str, set[str]] = {}
    for match in re.finditer(r'<tr\s+id="boss-([\w-]+)"[^>]*>(.*?)</tr>', raw, re.S):
        row, body = match.group(1), match.group(2)
        table.setdefault(row, set()).update(re.findall(r'href="#el-([\w-]+)"', body))
    if not table:
        problems.append(f"{slug}: 허브 보스 표(id=\"boss-…\")를 찾지 못했습니다")
        return
    for row in sorted(set(ssot) - set(table)):
        problems.append(f"{slug}: bosses.json 의 {row!r} 행이 허브 보스 표에 없습니다")
    for row in sorted(set(table) - set(ssot)):
        problems.append(f"{slug}: 허브 보스 표의 {row!r} 행이 bosses.json 에 없습니다")
    for row in sorted(set(table) & set(ssot)):
        if table[row] != ssot[row]:
            problems.append(f"{slug}: 보스 {row!r} 내성 속성이 다릅니다 — 표 {sorted(table[row])} vs "
                            f"bosses.json {sorted(ssot[row])}")
    notes.append(f"{slug}: 보스 표 {len(table)}행을 bosses.json 과 대조")


def check_fact_text(slug: str, game: dict) -> None:
    """5. 문장 속 숫자 ↔ SSOT. 검사가 한 번도 안 걸렸으면 그 자체를 경고합니다."""
    facts = game_data.facts_of(game)
    total: dict[str, int] = {}
    for guide in sorted((ROOT / "data" / "guides").glob(f"{slug}-*.json")):
        found, seen = game_data.fact_conflicts(slug, facts, guide.read_text(encoding="utf-8"),
                                               f"data/guides/{guide.name}")
        problems.extend(found)
        for key, count in seen.items():
            total[key] = total.get(key, 0) + count
    raw = hub_html(slug, game)
    if raw:
        found, seen = game_data.fact_conflicts(slug, facts, raw, f"dist/{slug}/index.html")
        problems.extend(found)
        for key, count in seen.items():
            total[key] = total.get(key, 0) + count
    if not total:
        problems.append(f"{slug}: 문장 속 사실 숫자를 하나도 찾지 못했습니다 — FACT_RULES 점검 필요")
    notes.append(f"{slug}: 문장 사실 대조 " + ", ".join(f"{k} {v}회" for k, v in sorted(total.items())))


def main() -> int:
    slugs = check_ssot()
    if slugs:
        negative_tests()
        check_bundles(slugs)
        for slug in slugs:
            game = game_data.load(slug)
            check_hub(slug, game)
            check_boss_table(slug, game)
            check_fact_text(slug, game)
    for note in notes:
        print(f"[game-data] {note}")
    if problems:
        print(f"[game-data] 오류 {len(problems)}건", file=sys.stderr)
        for problem in problems:
            print(f"[game-data] 실패: {problem}", file=sys.stderr)
        return 1
    print(f"[game-data] 게임 자료 단일화 검사 통과 — 게임 {len(slugs)}종 · 음성 테스트 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
