#!/usr/bin/env python3
"""167-A — 서브 허브(포켓몬·아크 레이더스·6대 가챠/재화 계산기) SSOT 검증기.

    python3 scripts/validate_subhub_data.py --check
    python3 scripts/validate_subhub_data.py --check --json

오프라인으로 저장소 안의 SSOT 만 대조합니다(네트워크 호출 없음).
  A. data/games/pokemon/type-chart.json      — 18×18 방어 상성 매트릭스 수학적 무결성
  B. data/games/pokemon/singles-top10.json   — 싱글 TOP 10 필드 정규화(미확인 수치 null)
  C. data/games/arc-raiders/weapons-loadouts-maps-v3.json — 무기 DPS·탄창 딜·관통력·사거리 + 3대 맵 좌표/구역/추출 스키마
  D. tests/167a/gacha_constants_ssot.json    — 6대 가챠/재화 계산기 천장·소프트 피티·재화 단가·출처 URL

종료 코드: 0 = 오류 0, 1 = 오류 있음, 2 = 인자 오류.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- #
# 상수 — 포켓몬 18타입 정본 방어 상성 (PokeAPI type 18종 · 2026-12-27 대조)
# --------------------------------------------------------------------------- #
TYPES = ["노말", "불꽃", "물", "전기", "풀", "얼음", "격투", "독", "땅", "비행",
         "에스퍼", "벌레", "바위", "고스트", "드래곤", "악", "강철", "페어리"]
TYPE_EN = ["normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison",
           "ground", "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark",
           "steel", "fairy"]
# 방어 타입(행) → {공격 타입: 배율} — 1.0 은 생략. 324칸 전수.
CANONICAL_DEFENSIVE = {
    "노말": {"격투": 2.0, "고스트": 0.0},
    "불꽃": {"불꽃": 0.5, "물": 2.0, "풀": 0.5, "얼음": 0.5, "땅": 2.0, "벌레": 0.5, "바위": 2.0, "강철": 0.5, "페어리": 0.5},
    "물": {"불꽃": 0.5, "물": 0.5, "전기": 2.0, "풀": 2.0, "얼음": 0.5, "강철": 0.5},
    "전기": {"전기": 0.5, "땅": 2.0, "비행": 0.5, "강철": 0.5},
    "풀": {"불꽃": 2.0, "물": 0.5, "전기": 0.5, "풀": 0.5, "얼음": 2.0, "독": 2.0, "땅": 0.5, "비행": 2.0, "벌레": 2.0},
    "얼음": {"불꽃": 2.0, "얼음": 0.5, "격투": 2.0, "바위": 2.0, "강철": 2.0},
    "격투": {"비행": 2.0, "에스퍼": 2.0, "벌레": 0.5, "바위": 0.5, "악": 0.5, "페어리": 2.0},
    "독": {"풀": 0.5, "격투": 0.5, "독": 0.5, "땅": 2.0, "에스퍼": 2.0, "벌레": 0.5, "페어리": 0.5},
    "땅": {"물": 2.0, "전기": 0.0, "풀": 2.0, "얼음": 2.0, "독": 0.5, "바위": 0.5},
    "비행": {"전기": 2.0, "풀": 0.5, "얼음": 2.0, "격투": 0.5, "땅": 0.0, "벌레": 0.5, "바위": 2.0},
    "에스퍼": {"격투": 0.5, "에스퍼": 0.5, "벌레": 2.0, "고스트": 2.0, "악": 2.0},
    "벌레": {"불꽃": 2.0, "풀": 0.5, "격투": 0.5, "땅": 0.5, "비행": 2.0, "바위": 2.0},
    "바위": {"노말": 0.5, "불꽃": 0.5, "물": 2.0, "풀": 2.0, "격투": 2.0, "독": 0.5, "땅": 2.0, "비행": 0.5, "강철": 2.0},
    "고스트": {"노말": 0.0, "격투": 0.0, "독": 0.5, "벌레": 0.5, "고스트": 2.0, "악": 2.0},
    "드래곤": {"불꽃": 0.5, "물": 0.5, "전기": 0.5, "풀": 0.5, "얼음": 2.0, "드래곤": 2.0, "페어리": 2.0},
    "악": {"격투": 2.0, "에스퍼": 0.0, "벌레": 2.0, "고스트": 0.5, "악": 0.5, "페어리": 2.0},
    "강철": {"노말": 0.5, "불꽃": 2.0, "풀": 0.5, "얼음": 0.5, "격투": 2.0, "독": 0.0, "땅": 2.0, "비행": 0.5,
             "에스퍼": 0.5, "벌레": 0.5, "바위": 0.5, "드래곤": 0.5, "강철": 0.5, "페어리": 0.5},
    "페어리": {"격투": 0.5, "독": 2.0, "벌레": 0.5, "드래곤": 0.0, "악": 0.5, "강철": 2.0},
}
ALLOWED_SINGLE = {0.0, 0.5, 1.0, 2.0}
ALLOWED_DUAL = {0.0, 0.25, 0.5, 1.0, 2.0, 4.0}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(
    r"^https://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9-]+)+(?::\d+)?(?:/[^\s\"'<>]*)?$")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

AMMO_LABELS_EXPECTED = {"hi": "장갑에 매우 효과적", "mid": "장갑에 다소 효과적", "lo": "장갑에 약함"}
CROSSCHECK_STATUSES = {"match", "annotated_match", "wiki_missing", "verified_reference_only",
                       "numeric_conflict", "unit_mismatch_candidate", "conflict"}
CONFLICT_STATUSES = {"numeric_conflict", "unit_mismatch_candidate", "conflict"}
GACHA_IDS = ["silver-palace-pity", "genshin-pity-calculator", "starrail-warp-calculator",
             "wuwa-convene-calculator", "maplestory-starforce-calculator",
             "maplestory-boss-crystal-calculator"]
FOCUS_MAPS = ["dam-battlegrounds", "spaceport", "buried-city"]


# --------------------------------------------------------------------------- #
# 공용 헬퍼
# --------------------------------------------------------------------------- #
class Checker:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.checks = 0
        self.verified = 0
        self.unverified = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.errors.append(msg)
            return False
        self.verified += 1
        return True

    def warn(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.warnings.append(msg)
            return False
        self.verified += 1
        return True

    def mark_unverified(self, n: int = 1) -> None:
        self.unverified += n


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def hub_json(root: Path, hub: str, block_id: str) -> dict:
    html = (root / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    m = re.search(
        r'<script id="' + re.escape(block_id) + r'" type="application/json">(.*?)</script>',
        html, re.S)
    if not m:
        raise ValueError(f"<script id={block_id!r}> JSON 블록이 {hub} 허브에 없습니다")
    return json.loads(m.group(1))


def hub_html(root: Path, hub: str) -> str:
    return (root / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")


def is_valid_date(s) -> bool:
    if not isinstance(s, str) or not DATE_RE.match(s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def is_valid_https(url) -> bool:
    if not isinstance(url, str) or not URL_RE.fullmatch(url) or "{{" in url:
        return False
    p = urlparse(url)
    return p.scheme == "https" and bool(p.netloc) and "." in p.netloc


def first_num(v):
    m = re.search(r"[0-9]+(\.[0-9]+)?", str(v if v is not None else ""))
    return float(m.group(0)) if m else None


def split_name_pct(s):
    m = re.match(r"^(.*?)\s+([0-9]+(?:\.[0-9]+)?)\s*%?$", str(s).strip())
    if not m:
        return {"name": str(s).strip(), "usage_pct": None}
    return {"name": m.group(1).strip(), "usage_pct": float(m.group(2))}


def split_pairs(pairs):
    return [{"name": n, "usage_pct": float(p)} for n, p in (pairs or [])]


def split_ev(raw):
    if not raw:
        return None
    m = re.match(r"^(.*?)\s+([0-9]+(?:\.[0-9]+)?)\s*%$", raw.strip())
    if not m:
        return {"raw": raw.strip(), "usage_pct": None}
    return {"raw": m.group(1).strip(), "usage_pct": float(m.group(2))}


def defensive_profile(chart: dict, types: list[str]) -> dict:
    prof: dict[str, list[str]] = {}
    for atk in chart:
        v = 1.0
        for t in types:
            v *= float(chart[t][atk])
        if abs(v - 1.0) > 1e-9:
            prof.setdefault(str(round(v, 4)), []).append(atk)
    return {
        "weak_4x": prof.get("4.0", []),
        "weak_2x": prof.get("2.0", []),
        "resist_0_5x": prof.get("0.5", []),
        "resist_0_25x": prof.get("0.25", []),
        "immune": prof.get("0.0", []),
    }


def collect_urls(node) -> list[str]:
    out: list[str] = []
    if isinstance(node, dict):
        for v in node.values():
            out += collect_urls(v)
    elif isinstance(node, list):
        for v in node:
            out += collect_urls(v)
    elif isinstance(node, str) and node.startswith("http"):
        out.append(node)
    return out


def _lenient_member(v: float, seq, tol: float = 1e-9) -> bool:
    return any(abs(float(v) - float(x)) < tol for x in seq)


# --------------------------------------------------------------------------- #
# A. 포켓몬 18타입 방어 상성 매트릭스
# --------------------------------------------------------------------------- #
def validate_pokemon_type_chart(root: Path, ck: Checker) -> dict:
    path = root / "data" / "games" / "pokemon" / "type-chart.json"
    if not ck.check(path.is_file(), f"포켓몬 타입 상성 SSOT 파일 없음: {path.relative_to(root)}"):
        return {"ok": False}
    doc = load_json(path)
    ck.check(doc.get("schema_version") == "1.0", "type-chart: schema_version 1.0")
    ck.check(doc.get("id") == "pokemon-champions-type-chart", "type-chart: id")
    o = doc.get("orientation") or {}
    ck.check(o.get("rows") == "defender" and o.get("cols") == "attacker", "type-chart: 방향(defender 행 × attacker 열)")
    ck.check(doc.get("single_type_scale") == [0.0, 0.5, 1.0, 2.0], "type-chart: single_type_scale")
    ck.check(doc.get("multiplier_scale") == [0.0, 0.25, 0.5, 1.0, 2.0, 4.0], "type-chart: multiplier_scale")
    ck.check(is_valid_date(doc.get("checked_at")), "type-chart: checked_at 날짜")
    for s in doc.get("sources") or []:
        if s.get("url"):
            ck.check(is_valid_https(s["url"]), f"type-chart: 출처 URL {s['url']}")
        ck.check(is_valid_date(s.get("verified_at")), "type-chart: 출처 verified_at")

    types = doc.get("types") or []
    ck.check(len(types) == 18, f"type-chart: 타입 18종 (지금 {len(types)})")
    ck.check([t.get("ko") for t in types] == TYPES, "type-chart: 타입 ko 순서")
    ck.check([t.get("en") for t in types] == TYPE_EN, "type-chart: 타입 en 순서")
    ck.check(all(HEX_RE.match(str(t.get("color", ""))) for t in types), "type-chart: 타입 color hex")
    ck.check(len({t.get("ko") for t in types}) == 18, "type-chart: 타입 ko 중복")

    chart = doc.get("chart") or {}
    ck.check(set(chart) == set(TYPES), "type-chart: chart 행 = 18타입")
    cells = 0
    canonical_diff = 0
    for d in TYPES:
        row = chart.get(d) or {}
        if set(row) != set(TYPES):
            ck.check(False, f"type-chart: {d} 행 열 키 불일치")
            continue
        for a in TYPES:
            cells += 1
            v = row[a]
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                ck.check(False, f"type-chart: {d}←{a} 수치 아님 {v!r}")
                continue
            if float(v) not in ALLOWED_SINGLE:
                ck.check(False, f"type-chart: {d}←{a}={v} 허용 배율 밖")
            expected = CANONICAL_DEFENSIVE.get(d, {}).get(a, 1.0)
            if abs(float(v) - expected) > 1e-9:
                canonical_diff += 1
    ck.check(cells == 324, f"type-chart: 18×18=324칸 (지금 {cells})")
    ck.check(canonical_diff == 0, f"type-chart: 공식 타입표 대조 오류 {canonical_diff}칸")

    # 허브 #pkm-data 와 324칸 일치
    pkm = hub_json(root, "pokemon", "pkm-data")
    hub_chart = pkm.get("chart") or {}
    hub_diff = 0
    for d in TYPES:
        for a in TYPES:
            try:
                if abs(float(hub_chart[d][a]) - float(chart[d][a])) > 1e-9:
                    hub_diff += 1
            except (KeyError, TypeError, ValueError):
                hub_diff += 1
    ck.check(hub_diff == 0, f"type-chart: 허브 #pkm-data 와 불일치 {hub_diff}칸")

    # 이중 타입 수학 무결성 — 18 단일 + 153 이중 = 171조합 × 18 = 3078칸
    single_counts = Counter(float(chart[d][a]) for d in TYPES for a in TYPES)
    dual_counts: Counter = Counter()
    combos = 0
    four_weak = 0
    bad_dual = 0
    for i, t1 in enumerate(TYPES):
        for t2 in TYPES[i:]:
            combos += 1
            has4 = False
            for a in TYPES:
                v = round(float(chart[t1][a]) * (float(chart[t2][a]) if t2 != t1 else 1.0), 4)
                if v not in ALLOWED_DUAL:
                    bad_dual += 1
                dual_counts[v] += 1
                if v == 4.0:
                    has4 = True
            four_weak += 1 if has4 else 0
    ck.check(combos == 171, f"type-chart: 이중 타입 조합 171 (지금 {combos})")
    ck.check(sum(dual_counts.values()) == 3078, "type-chart: 이중 타입 셀 3078")
    ck.check(bad_dual == 0, f"type-chart: 이중 타입 배율이 {{0,0.25,0.5,1,2,4}} 밖 {bad_dual}칸")
    ck.check(set(dual_counts) <= ALLOWED_DUAL, "type-chart: 이중 타입 배율 집합")

    stats = doc.get("stats") or {}
    ck.check(stats.get("cells") == 324, "type-chart: stats.cells 324")
    ck.check(stats.get("single_cell_counts") == {str(k): v for k, v in sorted(single_counts.items())},
             "type-chart: stats.single_cell_counts 재계산 불일치")
    ck.check(stats.get("dual_type_combos") == 171, "type-chart: stats.dual_type_combos 171")
    ck.check(stats.get("dual_cells") == 3078, "type-chart: stats.dual_cells 3078")
    ck.check(stats.get("dual_cell_counts") == {str(k): v for k, v in sorted(dual_counts.items())},
             "type-chart: stats.dual_cell_counts 재계산 불일치")
    ck.check(stats.get("combos_with_4x_weakness") == four_weak == 53,
             f"type-chart: 4배 약점 조합 {four_weak} (기대 53)")
    # 대표 관계 — 무효 8쌍 · 대표 4배
    zeros = {(d, a) for d in TYPES for a in TYPES if float(chart[d][a]) == 0.0}
    ck.check(zeros == {("노말", "고스트"), ("땅", "전기"), ("비행", "땅"), ("고스트", "격투"),
                       ("강철", "독"), ("악", "에스퍼"), ("고스트", "노말"), ("페어리", "드래곤")},
             f"type-chart: 무효(0배) 관계 8쌍 불일치 {sorted(zeros)}")
    ck.check(float(chart["드래곤"]["얼음"]) * float(chart["땅"]["얼음"]) == 4.0, "type-chart: 드래곤×땅 ← 얼음 = 4.0")
    ck.check(float(chart["불꽃"]["땅"]) * float(chart["강철"]["땅"]) == 4.0, "type-chart: 불꽃×강철 ← 땅 = 4.0")

    return {"ok": True, "cells": cells, "canonical_diff": canonical_diff, "hub_diff": hub_diff,
            "dual_combos": combos, "dual_cells": sum(dual_counts.values()),
            "combos_with_4x_weakness": four_weak}


# --------------------------------------------------------------------------- #
# B. 포켓몬 싱글 TOP 10 정규화
# --------------------------------------------------------------------------- #
def validate_pokemon_top10(root: Path, ck: Checker, chart_doc: dict) -> dict:
    path = root / "data" / "games" / "pokemon" / "singles-top10.json"
    if not ck.check(path.is_file(), f"포켓몬 싱글 TOP 10 SSOT 파일 없음: {path.relative_to(root)}"):
        return {"ok": False}
    doc = load_json(path)
    pkm = hub_json(root, "pokemon", "pkm-data")
    meta = pkm["meta"]
    mons = {m["k"]: m for m in pkm["mons"]}
    chart = (chart_doc or {}).get("chart") or {}
    ck.check(doc.get("schema_version") == "1.0", "top10: schema_version 1.0")
    ck.check(doc.get("id") == "pokemon-champions-singles-top10", "top10: id")
    ck.check((doc.get("season"), doc.get("regulation"), doc.get("regulation_period"))
             == (meta["season"], meta["reg"], meta["regPeriod"]), "top10: 시즌·레규레이션 메타 ↔ 허브")
    rb = doc.get("ranking_basis") or {}
    ck.check(rb.get("official_updated_at") == meta["official"], "top10: 공식 갱신 시각 ↔ 허브")
    ck.check(rb.get("official_ranked_total") == meta["officialCount"], "top10: 공식 순위 284종 ↔ 허브")
    ck.check(is_valid_https((rb.get("ranking_source") or {}).get("url")), "top10: 랭킹 출처 URL")
    ev = doc.get("external_verification") or {}
    ck.check(ev.get("api") == "PokeAPI" and is_valid_date(ev.get("verified_at")),
             "top10: 외부 검증(PokeAPI) 메타")
    ck.check(all(is_valid_https(u) for u in ev.get("urls") or []), "top10: PokeAPI URL")
    ck.check(doc.get("snapshot", {}).get("ref") == "site/extra/pokemon/index.html#pkm-data",
             "top10: 스냅샷 출처")

    top = doc.get("top10") or []
    ck.check(len(top) == 10, f"top10: 10명 (지금 {len(top)})")
    ck.check([t.get("rank") for t in top] == list(range(1, 11)), "top10: rank 1..10")
    ck.check([t.get("key") for t in top] == pkm["singles"][:10], "top10: 싱글 TOP 10 순서 ↔ 허브 singles")
    ck.check(len({t.get("key") for t in top}) == 10, "top10: key 중복")

    stat_keys = ["hp", "attack", "defense", "sp_attack", "sp_defense", "speed"]
    null_total = 0
    for e in top:
        k = e.get("key")
        m = mons.get(k)
        if not ck.check(m is not None, f"top10: {k} 가 허브 mons 에 없음"):
            continue
        p = f"top10[{k}]"
        ck.check(e.get("rank") == m.get("sr"), f"{p}: rank == 허브 sr")
        ck.check(e.get("dex_id") == m["id"], f"{p}: dex_id ↔ 허브")
        ck.check(e.get("en") == m["en"] and e.get("ko") == m["ko"], f"{p}: en/ko ↔ 허브")
        ck.check(e.get("types") == m["t"] and len(e["types"]) in (1, 2) and set(e["types"]) <= set(TYPES),
                 f"{p}: types ↔ 허브")
        ck.check(e.get("base_stats") == dict(zip(stat_keys, m["s"])), f"{p}: base_stats ↔ 허브 종족값")
        ck.check(e.get("base_stat_total") == sum(m["s"]), f"{p}: base_stat_total")
        ck.check(isinstance(e.get("role"), str) and e["role"] == m["role"] and e.get("role_status") == "editorial",
                 f"{p}: role ↔ 허브 · editorial")
        if chart:
            ck.check(e.get("defensive_profile") == defensive_profile(chart, m["t"]),
                     f"{p}: defensive_profile 재계산 불일치")
        ck.check(e.get("ability") == split_name_pct(m["ab"]), f"{p}: ability ↔ 허브")
        ck.check(e.get("nature") == split_name_pct(m["nat"]), f"{p}: nature ↔ 허브")
        ck.check(e.get("recommended_moves") == split_pairs(m["mv"]), f"{p}: recommended_moves ↔ 허브")
        ck.check(e.get("recommended_items") == split_pairs(m["it"]), f"{p}: recommended_items ↔ 허브")
        for list_name in ("recommended_moves", "recommended_items"):
            for it in e.get(list_name) or []:
                ck.check(0 < it["usage_pct"] <= 100, f"{p}: {list_name} 사용률 범위 {it}")
        ev_spread = split_ev(m.get("ev"))
        ck.check(e.get("ev_spread") == ev_spread, f"{p}: ev_spread ↔ 허브")
        dbl = e.get("doubles") or {}
        ck.check(dbl.get("hub_listed") == (k in pkm["doubles"]), f"{p}: doubles.hub_listed")
        want_rank = (pkm["doubles"].index(k) + 1) if k in pkm["doubles"] else None
        ck.check(dbl.get("hub_list_rank") == want_rank, f"{p}: doubles.hub_list_rank")
        ck.check(dbl.get("community_usage_pct") == m.get("sp"), f"{p}: doubles.community_usage_pct")
        ck.check(dbl.get("community_rank") == m.get("dr"), f"{p}: doubles.community_rank")
        ck.check(dbl.get("community_pick_pct") == m.get("dp"), f"{p}: doubles.community_pick_pct")
        ck.check(dbl.get("tournament_usage_pct") == m.get("tp"), f"{p}: doubles.tournament_usage_pct")
        ck.check(dbl.get("ability") == (split_name_pct(m["dab"]) if m.get("dab") else None), f"{p}: doubles.ability")
        ck.check(dbl.get("recommended_moves") == (split_pairs(m["dmv"]) if m.get("dmv") else None),
                 f"{p}: doubles.recommended_moves")
        ck.check(dbl.get("recommended_items") == (split_pairs(m["dit"]) if m.get("dit") else None),
                 f"{p}: doubles.recommended_items")

        ver = e.get("verification") or {}
        for f in ("dex_id", "en_ko", "types", "base_stats"):
            ck.check(ver.get(f) == "verified_external", f"{p}: verification.{f}")
        ck.check(ver.get("defensive_profile") == "derived_from_type_chart", f"{p}: verification.defensive_profile")
        ck.check(ver.get("role") == "editorial", f"{p}: verification.role")
        ck.check(ver.get("ev_spread") == ("hub_snapshot" if ev_spread else "unverified"), f"{p}: verification.ev_spread")
        ck.check(ver.get("doubles") == ("hub_snapshot" if k in pkm["doubles"] else "hub_snapshot_partial"),
                 f"{p}: verification.doubles")

        # 미확인/결측 필드 null 규칙 — null_fields 에 있으면 실제 null, 없으면 값 있음
        nf = set(e.get("null_fields") or [])
        null_total += len(nf)
        lookup = {
            "ev_spread": e.get("ev_spread"),
            "doubles.ability": dbl.get("ability"),
            "doubles.recommended_moves": dbl.get("recommended_moves"),
            "doubles.recommended_items": dbl.get("recommended_items"),
            "doubles.community_rank": dbl.get("community_rank"),
            "doubles.community_pick_pct": dbl.get("community_pick_pct"),
            "doubles.hub_list_rank": dbl.get("hub_list_rank"),
        }
        ck.check(nf <= set(lookup), f"{p}: null_fields 알 수 없는 키 {nf - set(lookup)}")
        for fname, val in lookup.items():
            if fname in nf:
                ck.check(val is None, f"{p}: null_fields '{fname}' 인데 값이 null 이 아님")
            else:
                ck.check(val is not None, f"{p}: '{fname}' 값이 있는데 null_fields 에 없음")
        ck.mark_unverified(len(nf))

    summary = doc.get("summary") or {}
    ck.check(summary.get("count") == 10, "top10: summary.count 10")
    ck.check(summary.get("verified_external_fields") == 50, "top10: summary.verified_external_fields 50")
    ck.check(summary.get("null_or_partial_fields") == null_total,
             f"top10: summary.null_or_partial_fields 재계산 불일치 ({null_total})")
    return {"ok": True, "count": len(top), "null_fields": null_total}


# --------------------------------------------------------------------------- #
# C. 아크 레이더스 v3
# --------------------------------------------------------------------------- #
def webp_dims(b: bytes):
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        raise ValueError("not webp")
    ck = b[12:16]
    if ck == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if ck == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if ck == b"VP8 ":
        w = struct.unpack("<H", b[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", b[28:30])[0] & 0x3FFF
        return w, h
    raise ValueError(f"unknown webp chunk {ck!r}")


def parse_hub_ammo(html: str) -> tuple[dict, dict]:
    m = re.search(r"var AMMO = \{(.*?)\n  \};", html, re.S)
    if not m:
        raise ValueError("허브 AMMO 상수를 찾지 못했습니다")
    ammo = {}
    for mm in re.finditer(
            r"(\w+):\s*\{ label: '([^']+)', pen: '([^']+)', armor: '([^']+)', w: ([\d.]+), stack: (\d+) \}",
            m.group(1)):
        ammo[mm.group(1)] = {"label": mm.group(2), "pen": mm.group(3), "armor": mm.group(4),
                             "weight_per_round": float(mm.group(5)), "stack": int(mm.group(6))}
    ma = re.search(r"var ARMOR_LABEL = \{([^}]+)\};", html)
    if not ma:
        raise ValueError("허브 ARMOR_LABEL 상수를 찾지 못했습니다")
    labels = dict(re.findall(r"(\w+):\s*'([^']+)'", ma.group(1)))
    return ammo, labels


def load_arc_images(root: Path) -> dict:
    js = (root / "site" / "static" / "js" / "arc-hub-images.js").read_text(encoding="utf-8")
    marker = "window.ARC_HUB_IMAGES="
    i = js.find(marker)
    if i < 0:
        raise ValueError("window.ARC_HUB_IMAGES 를 찾지 못했습니다")
    return json.JSONDecoder().raw_decode(js[i + len(marker):].strip())[0]


# ---- 맵 좌표·구역·추출 지점 스키마 검증 (테스트에서 픽스처로도 호출) ----
def _coord_errors(coord, status: str, source_url, verified_at, label: str) -> list[str]:
    errs: list[str] = []
    if status == "unverified":
        if coord is not None:
            errs.append(f"{label}: status=unverified 인데 coordinates 가 null 이 아님(수치 금지)")
        if source_url not in (None, ""):
            errs.append(f"{label}: status=unverified 인데 source_url 이 있음")
        if verified_at not in (None, ""):
            errs.append(f"{label}: status=unverified 인데 verified_at 이 있음")
        return errs
    if status != "verified":
        errs.append(f"{label}: status 는 verified|unverified 여야 함 ({status!r})")
        return errs
    if not isinstance(coord, dict):
        errs.append(f"{label}: status=verified 이면 coordinates {{x,y}} 필요")
        return errs
    for axis in ("x", "y"):
        v = coord.get(axis)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0.0 <= float(v) <= 1.0):
            errs.append(f"{label}: coordinates.{axis} 는 0~1 실수여야 함 ({v!r})")
    extra = set(coord) - {"x", "y"}
    if extra:
        errs.append(f"{label}: coordinates 에 알 수 없는 키 {sorted(extra)}")
    if not is_valid_https(source_url):
        errs.append(f"{label}: status=verified 이면 https source_url 필수")
    if not is_valid_date(verified_at):
        errs.append(f"{label}: status=verified 이면 verified_at(YYYY-MM-DD) 필수")
    return errs


def map_overlay_errors(kind: str, items, schema: dict) -> list[str]:
    """kind = 'key_zones' | 'extraction_points'. items 가 None 이면 unverified 로 간주."""
    errs: list[str] = []
    spec_key = "key_zone_item" if kind == "key_zones" else "extraction_point_item"
    spec = (schema or {}).get(spec_key) or {}
    required = list(spec.get("required") or [])
    optional = list(spec.get("optional") or [])
    kind_enum = list(spec.get("kind_enum") or [])
    if not required:
        return [f"schema.{spec_key}.required 가 비어 있음"]
    if items is None:
        return []
    if not isinstance(items, list):
        return [f"{kind}: 리스트 또는 null 이어야 함"]
    seen: set[str] = set()
    for i, it in enumerate(items):
        label = f"{kind}[{i}]"
        if not isinstance(it, dict):
            errs.append(f"{label}: 객체여야 함")
            continue
        for r in required:
            if r not in it:
                errs.append(f"{label}: 필수 키 '{r}' 없음")
        extra = set(it) - set(required) - set(optional)
        if extra:
            errs.append(f"{label}: 알 수 없는 키 {sorted(extra)}")
        if "id" in it:
            if not isinstance(it["id"], str) or not it["id"].strip():
                errs.append(f"{label}: id 가 빈 문자열")
            elif it["id"] in seen:
                errs.append(f"{label}: id 중복 {it['id']!r}")
            else:
                seen.add(it["id"])
        if "name" in it and (not isinstance(it["name"], str) or not it["name"].strip()):
            errs.append(f"{label}: name 이 빈 문자열")
        if "kind" in it:
            if kind == "key_zones" or it["kind"] is not None:
                if it["kind"] not in kind_enum:
                    errs.append(f"{label}: kind {it['kind']!r} 가 enum {kind_enum} 밖")
        errs += _coord_errors(it.get("coordinates"), it.get("status"), it.get("source_url"),
                              it.get("verified_at"), label)
    return errs


def map_entry_overlay_errors(entry: dict, schema: dict) -> list[str]:
    """맵 1개(v3 SSOT 항목)의 coordinates·key_zones·extraction_points 상태 일관성."""
    errs: list[str] = []
    mname = entry.get("id")
    errs += _coord_errors(entry.get("coordinates"), entry.get("coordinates_status"),
                          entry.get("source_url"), entry.get("verified_at"), f"maps[{mname}].coordinates")
    for kind, fields in (("key_zones", ("key_zones", "key_zones_status")),
                         ("extraction_points", ("extraction_points", "extraction_points_status"))):
        items = entry.get(fields[0])
        status = entry.get(fields[1])
        if status not in ("verified", "unverified"):
            errs.append(f"maps[{mname}].{fields[1]} 는 verified|unverified 여야 함")
            continue
        if status == "unverified" and items is not None:
            errs.append(f"maps[{mname}].{fields[0]} 는 status=unverified 인데 null 이 아님")
        if status == "verified" and (not isinstance(items, list) or not items):
            errs.append(f"maps[{mname}].{fields[0]} 는 status=verified 인데 비어 있음")
        if isinstance(items, list):
            errs += map_overlay_errors(kind, items, schema)
    return errs


def validate_arc_raiders(root: Path, ck: Checker) -> dict:
    path = root / "data" / "games" / "arc-raiders" / "weapons-loadouts-maps-v3.json"
    if not ck.check(path.is_file(), f"아크 v3 SSOT 파일 없음: {path.relative_to(root)}"):
        return {"ok": False}
    doc = load_json(path)
    v2 = load_json(root / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json")
    hub = hub_json(root, "arc-raiders", "arc-data")
    html = hub_html(root, "arc-raiders")
    images = load_arc_images(root)

    ck.check(doc.get("schema_version") == "3.0", "arc v3: schema_version 3.0")
    ck.check(doc.get("id") == "arc-raiders-weapons-loadouts-maps-v3", "arc v3: id")
    ck.check(doc.get("game") == "arc-raiders", "arc v3: game")
    ck.check(doc.get("patch_version") == v2.get("patch_version") == "2.11.0", "arc v3: patch_version ↔ v2")
    ck.check(doc.get("patch_checked_at") == v2.get("patch_checked_at") == "2026-12-22", "arc v3: patch_checked_at ↔ v2")
    ck.check("2.11.0" in html and "2026-12-22 기준" in html, "arc v3: 허브 패치 문구 ↔ 2.11.0 · 2026-12-22")

    # AMMO 상수·ARMOR_LABEL ↔ SSOT
    hub_ammo, hub_labels = parse_hub_ammo(html)
    ck.check(hub_labels == AMMO_LABELS_EXPECTED, "arc v3: 허브 ARMOR_LABEL 3종")
    at = doc.get("ammo_table") or {}
    ck.check(set(at) == set(hub_ammo) == {"light", "shotgun", "medium", "heavy", "energy", "launcher"},
             f"arc v3: ammo_table 6종 (지금 {sorted(at)})")
    for code, hv in hub_ammo.items():
        sv = at.get(code) or {}
        ck.check(sv.get("label") == hv["label"] and sv.get("pen") == hv["pen"] and sv.get("armor") == hv["armor"]
                 and abs(float(sv.get("weight_per_round", -1)) - hv["weight_per_round"]) < 1e-12
                 and sv.get("stack") == hv["stack"],
                 f"arc v3: ammo_table.{code} ↔ 허브 AMMO")
        ck.check(sv.get("armor_label") == hub_labels.get(hv["armor"]), f"arc v3: ammo_table.{code}.armor_label")

    # ---- 무기 26종 ----
    weapons = doc.get("weapons") or []
    hub_w = hub["weapons"]
    v2w = {w["name"]: w for w in v2["weapons"]}
    ck.check(len(weapons) == 26 == len(hub_w), f"arc v3: 무기 26종 (지금 {len(weapons)})")
    ck.check([w.get("name") for w in weapons] == [w["n"] for w in hub_w], "arc v3: 무기 이름·순서 ↔ 허브 #arc-data")
    ck.check(len({w.get("name") for w in weapons}) == 26, "arc v3: 무기 이름 중복")

    field_counts: Counter = Counter()
    conflict_weapons: set[str] = set()
    null_range: list[str] = []
    unverified_total = 0
    for w in weapons:
        n = w.get("name")
        hw = next((x for x in hub_w if x["n"] == n), None)
        if not ck.check(hw is not None, f"arc v3: {n} 허브에 없음"):
            continue
        p = f"arc[{n}]"
        vw = v2w.get(n, {})
        ck.check(w.get("class") == hw["cls"], f"{p}: class ↔ 허브")
        ck.check(w.get("ammo") == hw["ammo"], f"{p}: ammo ↔ 허브")
        ck.check(w.get("rarity") == hw["rar"], f"{p}: rarity ↔ 허브")
        ck.check(w.get("mode") == hw["mode"], f"{p}: mode ↔ 허브")
        ck.check(w.get("dmg") == first_num(hw["dmg"]), f"{p}: dmg ↔ 허브")
        ck.check(w.get("rpm") == first_num(hw["rpm"]), f"{p}: rpm ↔ 허브")
        ck.check(float(w.get("mag")) == first_num(hw["mag"]), f"{p}: mag ↔ 허브")
        ck.check(w.get("head") == first_num(hw["head"]), f"{p}: head ↔ 허브")
        ck.check(w.get("range") == hw.get("range"), f"{p}: range ↔ 허브")
        ck.check(w.get("dmg_raw") == str(hw["dmg"]) and w.get("rpm_raw") == str(hw["rpm"])
                 and w.get("mag_raw") == str(hw["mag"]) and w.get("head_raw") == str(hw["head"]),
                 f"{p}: *_raw ↔ 허브 원문")
        ck.check(w.get("slots") == hw["slots"] and w.get("slot_count") == len(hw["slots"]), f"{p}: slots ↔ 허브")
        ck.check(w.get("pvp") == hw["pvp"] and w.get("pve") == hw["pve"], f"{p}: pvp/pve 등급 ↔ 허브")
        ck.check(w.get("pvp_score") == vw.get("pvp_score") and w.get("pve_score") == vw.get("pve_score"),
                 f"{p}: pvp_score/pve_score ↔ v2")
        ck.check(w.get("conditional") == bool(vw.get("conditional")), f"{p}: conditional ↔ v2")

        # 관통력 — 탄약 코드 → AMMO(pen·armor) 매핑 일치
        pen = w.get("penetration") or {}
        am = at.get(w.get("ammo")) or {}
        ck.check(pen.get("ammo_code") == w.get("ammo") == pen.get("ammo_code"), f"{p}: penetration.ammo_code")
        ck.check(pen.get("ammo_label") == am.get("label") and pen.get("pen_label") == am.get("pen")
                 and pen.get("armor") == am.get("armor") and pen.get("armor_label") == am.get("armor_label")
                 and pen.get("weight_per_round") == am.get("weight_per_round") and pen.get("stack") == am.get("stack"),
                 f"{p}: penetration ↔ ammo_table")
        ck.check(isinstance(pen.get("wiki_pen"), str) and len(pen["wiki_pen"]) > 0, f"{p}: penetration.wiki_pen 기록")
        ck.check(pen.get("wiki_pen_multiplier") is None or isinstance(pen["wiki_pen_multiplier"], (int, float)),
                 f"{p}: penetration.wiki_pen_multiplier")

        # DPS·탄창 딜 — 허브 dpsOf()/magDmgOf() 와 같은 식 재계산
        d, r, m_, h = w["dmg"], w["rpm"], w["mag"], w["head"]
        ck.check(w["derived"]["cycle_dps"] == round(d * r / 60 * 10) / 10, f"{p}: cycle_dps 재계산")
        ck.check(w["derived"]["mag_damage"] == round(d * m_ * 10) / 10, f"{p}: mag_damage 재계산")
        ck.check(w["derived"]["head_cycle_dps"] == round(h * r / 60 * 10) / 10, f"{p}: head_cycle_dps 재계산")
        ck.check(vw.get("derived", {}).get("cycle_dps") == w["derived"]["cycle_dps"]
                 and vw.get("derived", {}).get("mag_damage") == w["derived"]["mag_damage"]
                 and vw.get("derived", {}).get("head_cycle_dps") == w["derived"]["head_cycle_dps"],
                 f"{p}: derived ↔ v2")

        # 사거리 결측 규칙 — null 은 힙/ADS 이중 모드(Dolabra)만
        if w.get("range") is None:
            null_range.append(n)
            ck.check("힙" in hw["mode"] and "ADS" in hw["mode"], f"{p}: range null 인데 이중 모드 표기가 아님")
            rd = w.get("range_dual") or {}
            ck.check(rd.get("hip") == 20.0 and rd.get("ads") == 100.0 and rd.get("unit") == "m"
                     and is_valid_https(rd.get("source_url")) and is_valid_date(rd.get("verified_at"))
                     and "arcraiders.wiki" in rd.get("source_url", ""),
                     f"{p}: range_dual(위키 20/100m) 형식")
        else:
            ck.check(w.get("range_dual") is None, f"{p}: 단일 range 인데 range_dual 있음")

        # 위키 교차검증 상태
        cc = w.get("crosscheck") or {}
        ck.check(is_valid_https(cc.get("source_url")) and "arcraiders.wiki" in cc.get("source_url", ""),
                 f"{p}: crosscheck.source_url")
        ck.check(is_valid_date(cc.get("checked_at")), f"{p}: crosscheck.checked_at")
        fields = cc.get("fields") or {}
        ck.check(set(fields) == {"ammo", "mag", "dmg", "head", "rpm", "range"}, f"{p}: crosscheck.fields 6종")
        for fk, fv in fields.items():
            ck.check(fv in CROSSCHECK_STATUSES, f"{p}: crosscheck.fields.{fk} 상태 {fv!r}")
            field_counts[fv] += 1
        has_conflict = any(v in CONFLICT_STATUSES for v in fields.values())
        has_partial = any(v in ("wiki_missing", "verified_reference_only") for v in fields.values())
        want_status = "verified_with_conflict" if has_conflict else ("verified_partial" if has_partial else "verified")
        ck.check(w.get("status") == want_status, f"{p}: status {w.get('status')!r} ≠ 계산 {want_status!r}")
        if has_conflict:
            conflict_weapons.add(n)
        want_unv = sorted([f for f in ("head", "range") if fields.get(f) == "wiki_missing"])
        ck.check(sorted(w.get("unverified_fields") or []) == want_unv, f"{p}: unverified_fields {want_unv}")
        unverified_total += len(w.get("unverified_fields") or [])

    ck.check(null_range == ["Dolabra"], f"arc v3: range null 은 Dolabra 뿐 (지금 {null_range})")

    # 교차검증 요약
    cs = doc.get("crosscheck_summary") or {}
    ck.check(cs.get("weapons") == 26, "arc v3: crosscheck_summary.weapons 26")
    ck.check(cs.get("field_counts") == dict(field_counts), "arc v3: crosscheck_summary.field_counts 재계산 불일치")
    ck.check(cs.get("field_total") == 26 * 6 == sum(field_counts.values()), "arc v3: field_total 156")
    conflicts = cs.get("conflicts") or []
    ck.check({c.get("weapon") for c in conflicts} == conflict_weapons,
             "arc v3: crosscheck_summary.conflicts ↔ 무기별 충돌 상태")
    ck.check(cs.get("conflict_weapons") == sorted(conflict_weapons), "arc v3: conflict_weapons 목록")
    for c in conflicts:
        ck.check(c.get("field") in ("ammo", "mag", "dmg", "head", "rpm", "range"), f"arc v3: conflict field {c}")
        ck.check(isinstance(c.get("hub"), (int, float)) and c.get("wiki") is not None, f"arc v3: conflict 양쪽 값 {c}")
        ck.check(c.get("classification") in CONFLICT_STATUSES, f"arc v3: conflict classification {c}")
    ck.mark_unverified(unverified_total + 3)  # maps 좌표 계열 3종(맵별 아님) 대표

    # ---- 로드아웃 6종 (v2 그대로) ----
    loads = doc.get("loadouts") or []
    ck.check(loads == v2["loadouts"], "arc v3: loadouts == v2 loadouts(6)")
    ck.check(len(loads) == 6 and len({x.get("id") for x in loads}) == 6, "arc v3: loadout id 6종")

    # ---- 맵 7종 ----
    schema = doc.get("map_coordinate_schema") or {}
    ck.check(schema.get("crs") == "normalized-0-1", "arc v3: map schema.crs normalized-0-1")
    ck.check(schema.get("x_axis") == "west→east" and schema.get("y_axis") == "north→south", "arc v3: map schema 축")
    ck.check(bool(schema.get("key_zone_item", {}).get("required"))
             and bool(schema.get("extraction_point_item", {}).get("required")),
             "arc v3: map schema item required 정의")
    ck.check(doc.get("focus_maps") == FOCUS_MAPS, "arc v3: focus_maps 3대 맵")

    maps = doc.get("maps") or []
    ck.check(len(maps) == 7 == len(v2["maps"]), f"arc v3: 맵 7종 (지금 {len(maps)})")
    ck.check([m.get("id") for m in maps] == [m["id"] for m in v2["maps"]], "arc v3: 맵 id·순서 ↔ v2")
    ck.check(sorted(m["id"] for m in maps if m.get("focus_map")) == sorted(FOCUS_MAPS),
             "arc v3: focus_map 플래그 3종")
    hub_maps = {m["n"]: m for m in hub["maps"]}
    for m in maps:
        mid = m.get("id")
        p = f"arc.map[{mid}]"
        hm = hub_maps.get(m.get("name"))
        if not ck.check(hm is not None, f"{p}: 허브 maps 에 없음"):
            continue
        ck.check(m.get("ko") == hm["ko"] and m.get("unlock_after_rounds") == hm["rounds"]
                 and m.get("duration") == hm["dur"] and m.get("alt") == hm["alt"] and m.get("tip") == hm["tip"],
                 f"{p}: 허브 maps 필드 ↔ SSOT")
        ir = m.get("image_resource") or {}
        key = ir.get("key")
        data_uri = (images.get("maps") or {}).get(key)
        if ck.check(isinstance(data_uri, str) and data_uri.startswith("data:image/webp;base64,"),
                    f"{p}: ARC_HUB_IMAGES.maps.{key} 없음"):
            raw = base64.b64decode(data_uri.split(",", 1)[1])
            ck.check(ir.get("decoded_bytes") == len(raw), f"{p}: image_resource.decoded_bytes 재계산 불일치")
            w_, h_ = webp_dims(raw)
            ck.check((ir.get("decoded_width"), ir.get("decoded_height")) == (w_, h_),
                     f"{p}: image_resource 디코드 크기 ↔ 실제 헤더({w_}×{h_})")
            ck.check(ir.get("format") == "webp" and ir.get("present") is True and ir.get("encoding") == "data-uri",
                     f"{p}: image_resource 형식")
            ck.check(ir.get("source") == f"site/static/js/arc-hub-images.js#ARC_HUB_IMAGES.maps.{key}",
                     f"{p}: image_resource.source")
            ck.check(is_valid_https(ir.get("wiki_file_page")), f"{p}: wiki_file_page URL")
        # 좌표·구역·추출 — 출처 없음 → null + unverified (수치 날조 0)
        ck.check(m.get("coordinates") is None and m.get("coordinates_status") == "unverified",
                 f"{p}: coordinates null + unverified")
        ck.check(m.get("key_zones") is None and m.get("key_zones_status") == "unverified",
                 f"{p}: key_zones null + unverified")
        ck.check(m.get("extraction_points") is None and m.get("extraction_points_status") == "unverified",
                 f"{p}: extraction_points null + unverified")
        errs = map_entry_overlay_errors(m, schema)
        ck.check(not errs, f"{p}: map overlay schema 오류 {errs[:3]}")

    unv_fields = {u.get("field") for u in (doc.get("unverified") or [])}
    for need in ("maps[].coordinates", "maps[].key_zones", "maps[].extraction_points", "skills"):
        ck.check(need in unv_fields, f"arc v3: unverified 목록에 {need}")

    summary = doc.get("summary") or {}
    ck.check(summary.get("weapons") == 26 and summary.get("loadouts") == 6 and summary.get("maps") == 7, "arc v3: summary 건수")
    ck.check(summary.get("weapons_verified_no_conflict") == sum(1 for w in weapons if w.get("status") == "verified"),
             "arc v3: summary.weapons_verified_no_conflict")
    ck.check(summary.get("weapons_verified_with_conflict") == sum(1 for w in weapons if w.get("status") == "verified_with_conflict"),
             "arc v3: summary.weapons_verified_with_conflict")
    ck.check(summary.get("weapons_verified_partial") == sum(1 for w in weapons if w.get("status") == "verified_partial"),
             "arc v3: summary.weapons_verified_partial")
    ck.check(summary.get("conflict_count") == len(conflicts), "arc v3: summary.conflict_count")
    ck.check(summary.get("maps_with_coordinates") == 0 and summary.get("maps_with_key_zones") == 0
             and summary.get("maps_with_extraction_points") == 0, "arc v3: summary maps_with_* 0")
    ck.check(summary.get("maps_with_verified_image_resource") == 7, "arc v3: summary.maps_with_verified_image_resource 7")

    return {"ok": True, "weapons": len(weapons), "maps": len(maps), "conflicts": len(conflicts),
            "conflict_weapons": sorted(conflict_weapons), "field_counts": dict(field_counts)}


# --------------------------------------------------------------------------- #
# D. 6대 가챠/재화 계산기 상수 SSOT
# --------------------------------------------------------------------------- #
def _doc_blocks(root: Path, rel: str) -> dict:
    text = (root / rel).read_text(encoding="utf-8")
    out = {}
    for b in re.findall(r"```json\s*(.*?)```", text, re.S):
        try:
            d = json.loads(b)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("id"):
            out[d["id"]] = d
    return out


def _fact_value(block: dict, key: str):
    node = (block.get("facts") or {}).get(key)
    if isinstance(node, dict) and "value" in node:
        return node["value"], node
    return None, None


def validate_gacha(root: Path, ck: Checker) -> dict:
    path = root / "tests" / "167a" / "gacha_constants_ssot.json"
    if not ck.check(path.is_file(), f"가챠 상수 SSOT 파일 없음: {path.relative_to(root)}"):
        return {"ok": False}
    doc = load_json(path)
    ck.check(doc.get("schema_version") == "1.0", "gacha: schema_version 1.0")
    ck.check(doc.get("calculator_count") == 6, "gacha: calculator_count 6")
    ck.check(is_valid_date(doc.get("checked_at")), "gacha: checked_at 날짜")
    calcs = doc.get("calculators") or []
    ck.check([c.get("id") for c in calcs] == GACHA_IDS, f"gacha: 계산기 6종 id·순서 (지금 {[c.get('id') for c in calcs]})")

    # 문서 블록 · 허브 소스
    b101 = _doc_blocks(root, "docs/101a-next-seo-data.md")
    b105 = _doc_blocks(root, "docs/105b-starforce-convene-data.md")
    b099 = _doc_blocks(root, "docs/099a-next-seo-data.md")
    silver_html = hub_html(root, "silver-palace")
    silver_facts = load_json(root / "data" / "game-data" / "silver-palace" / "facts.json")
    silver_guide = load_json(root / "data" / "guides" / "silver-palace-gacha-pity-system-guide.json")
    maple_hub = hub_json(root, "maplestory", "maple-data")
    tool_pages = load_json(root / "data" / "tool-pages.json")
    tools_by_id = {t["id"]: t for t in tool_pages["tools"]}
    tc_src = (root / "scripts" / "tool_content.py").read_text(encoding="utf-8")

    url_total = 0
    url_status_ok = 0
    by_id = {c.get("id"): c for c in calcs}

    for c in calcs:
        cid = c.get("id")
        p = f"gacha[{cid}]"
        for key in ("game", "name", "kind", "where", "checked_at", "currency", "source_refs", "sources"):
            ck.check(key in c and c[key] not in (None, "", []), f"{p}: 필드 {key}")
        ck.check(c.get("kind") in ("pity", "currency"), f"{p}: kind")
        ck.check(is_valid_date(c.get("checked_at")), f"{p}: checked_at")
        srcs = c.get("sources") or []
        ck.check(len(srcs) >= 1, f"{p}: 출처 1개 이상")
        for s in srcs:
            url_total += 1
            u = s.get("url")
            ck.check(is_valid_https(u), f"{p}: 출처 URL 형식 {u!r}")
            ck.check(is_valid_date(s.get("verified_at")) or is_valid_date(c.get("checked_at")),
                     f"{p}: 출처 확인일 {u}")
            st = s.get("http_status_2026_12_27")
            ck.check(isinstance(st, int) and st in (200, 403),
                     f"{p}: 출처 HTTP 확인 기록(200/403) {u} → {st!r}")
            if st in (200, 403):
                url_status_ok += 1

        # 공통 상수 규칙
        hp = c.get("hard_pity")
        sp = c.get("soft_pity_start")
        sps = c.get("soft_pity_status")
        cost = c.get("per_pull_cost")
        if c.get("kind") == "pity":
            ck.check(isinstance(hp, int) and hp > 0, f"{p}: hard_pity 양의 정수")
            ck.check(isinstance(c.get("hard_pity_by_banner"), dict) and hp in c["hard_pity_by_banner"].values(),
                     f"{p}: hard_pity_by_banner 에 hard_pity 포함")
            ck.check(isinstance(cost, int) and cost > 0, f"{p}: per_pull_cost 양의 정수")
            if c.get("per_pull_cost_official") is None:
                ck.check(bool(str(c.get("per_pull_cost_note") or "").strip()),
                         f"{p}: per_pull_cost_official null 이면 note 필요")
                ck.mark_unverified()
            else:
                ck.check(isinstance(c.get("per_pull_cost_official"), bool), f"{p}: per_pull_cost_official bool")
            if sp is None:
                ck.check(sps in ("unverified", "not_applicable"), f"{p}: soft_pity_start null 이면 상태 unverified")
                ck.mark_unverified()
            else:
                ck.check(isinstance(sp, int) and 0 < sp < hp, f"{p}: soft_pity_start 범위")
                ck.check(isinstance(c.get("soft_pity_official"), bool), f"{p}: soft_pity_official bool")
                ck.check(sps == ("official" if c.get("soft_pity_official") else "estimate"), f"{p}: soft_pity_status")
        else:
            ck.check(hp is None and cost is None and sp is None, f"{p}: 재화 계산기는 hard_pity/soft_pity/per_pull_cost null")
            ck.check(sps == "not_applicable", f"{p}: soft_pity_status not_applicable")

    # ---- 1) 실버 팰리스 천장 (허브 인라인 + facts + 가이드) ----
    c = by_id["silver-palace-pity"]
    fp = silver_facts["pity"]
    ck.check(c["hard_pity_by_banner"] == {"limited": fp["limited"], "standard": fp["standard"],
                                           "motive": fp["motive"], "beginner": fp["beginner"]},
             "gacha[silver]: hard_pity_by_banner ↔ facts.pity")
    ck.check(c["hard_pity"] == fp["limited"] == 100, "gacha[silver]: hard_pity 100(한정 캐릭터)")
    ck.check(c["per_pull_cost"] == fp["cost"] == 160, "gacha[silver]: per_pull_cost 160 ↔ facts.pity.cost")
    ck.check("1회 160 결정" in silver_html and "Math.floor(crystals / 160)" in silver_html,
             "gacha[silver]: 허브 '1회 160 결정' · crystals/160")
    sel = re.search(r'<select id="pity-banner"[^>]*>(.*?)</select>', silver_html, re.S)
    opts = [int(v) for v, _ in re.findall(r'<option value="(\d+)">([^<]+)</option>', sel.group(1))] if sel else []
    ck.check(opts == [fp["limited"], fp["standard"], fp["motive"], fp["beginner"]],
             "gacha[silver]: 허브 select#pity-banner 옵션 ↔ hard_pity_by_banner")
    ck.check("한정 캐릭터 공연은 100회, 상설 공연과 한정 모티브 공연은 80회, 초보자 공연은 50회" in silver_html,
             "gacha[silver]: 허브 FAQ 문장 ↔ 천장 100/80/80/50")
    ck.check("5성 기본 확률 0.8%" in silver_guide["summary"]["ko"] and "픽업 0.4%" in silver_guide["summary"]["ko"],
             "gacha[silver]: 가이드 요약 ↔ 0.8% / 0.4%")
    ck.check("5성 기본 확률 0.8%, 픽업 5성 0.4%, 4성 6%" in json.dumps(silver_guide, ensure_ascii=False),
             "gacha[silver]: 가이드 표 ↔ 4성 6%")
    ck.check(c["constants"]["five_star_base_rate_pct"] == 0.8 and c["constants"]["five_star_featured_rate_pct"] == 0.4,
             "gacha[silver]: constants 0.8 / 0.4")
    ck.check(c["soft_pity_start"] is None and c["soft_pity_status"] == "unverified",
             "gacha[silver]: soft_pity_start null + unverified")
    gurls = {s["url"] for s in silver_guide["sources"]}
    ck.check({s["url"] for s in c["sources"]} == gurls, "gacha[silver]: 출처 URL ↔ 가이드 sources")

    # ---- 2) 원신 기원 ----
    gb = b101["genshin-pity-calculator"]
    c = by_id["genshin-pity-calculator"]
    gm = gb["data_meta"]
    ck.check(c["hard_pity_by_banner"] == gm["hard_pity"], "gacha[genshin]: hard_pity_by_banner ↔ docs 101a data_meta.hard_pity")
    ck.check(c["hard_pity"] == gm["hard_pity"]["character_event"] == 90, "gacha[genshin]: hard_pity 90")
    ck.check(c["per_pull_cost"] == gm["primogems_per_wish"] == _fact_value(gb, "wish_cost_primogems")[0] == 160,
             "gacha[genshin]: per_pull_cost 160 ↔ 101a")
    ck.check(c["per_pull_cost_official"] == _fact_value(gb, "wish_cost_primogems")[1]["official"] is False,
             "gacha[genshin]: per_pull_cost_official ↔ 101a fact")
    soft = gb["soft_pity_model"]
    ck.check(c["soft_pity_start"] == _fact_value(gb, "soft_pity_character_start")[0]
             == soft["character_event"]["soft_start"] == 74, "gacha[genshin]: soft_pity_start 74 ↔ 101a")
    ck.check(c["soft_pity_by_banner"] == {"character_event": soft["character_event"]["soft_start"],
                                           "weapon_event": soft["weapon_event"]["soft_start"]},
             "gacha[genshin]: soft_pity_by_banner ↔ 101a soft_pity_model")
    ck.check(c["soft_pity_official"] is False and c["soft_pity_status"] == "estimate", "gacha[genshin]: soft pity 추정 구분")
    for fk, ck_key in (("character_event_5star_base_rate_pct", "five_star_base_rate_pct"),
                       ("character_event_5star_consolidated_rate_pct", "five_star_consolidated_rate_pct"),
                       ("weapon_event_5star_base_rate_pct", "weapon_5star_base_rate_pct"),
                       ("weapon_event_5star_consolidated_rate_pct", "weapon_5star_consolidated_rate_pct"),
                       ("character_event_featured_base_pct", "featured_pct"),
                       ("weapon_event_featured_pct", "weapon_featured_pct"),
                       ("character_event_4star_base_rate_pct", "four_star_base_rate_pct"),
                       ("character_event_4star_hard_pity", "four_star_hard_pity"),
                       ("capturing_radiance_base_rate_pct", "capturing_radiance_base_rate_pct"),
                       ("capturing_radiance_featured_consolidated_pct", "capturing_radiance_featured_consolidated_pct")):
        ck.check(c["constants"][ck_key] == _fact_value(gb, fk)[0], f"gacha[genshin]: constants.{ck_key} ↔ 101a facts.{fk}")
    ck.check({s["url"] for s in c["sources"]} == {u for u in collect_urls(gb) if u.startswith("https://")},
             "gacha[genshin]: 출처 URL ↔ 101a 블록")
    ck.check('"character_event":(90,"캐릭터 이벤트 기원"' in tc_src and '"weapon_event":(80,"무기 이벤트 기원"' in tc_src,
             "gacha[genshin]: tool_content.py 천장 90/80 상수")
    ck.check(tools_by_id["genshin-pity-calculator"]["status"] == "published"
             and tools_by_id["genshin-pity-calculator"]["content"]["renderer"] == "genshin-pity-calculator",
             "gacha[genshin]: tool-pages 등록")

    # ---- 3) 스타레일 워프 ----
    sb = b101["starrail-warp-calculator"]
    c = by_id["starrail-warp-calculator"]
    sm = sb["data_meta"]
    ck.check(c["hard_pity_by_banner"] == sm["hard_pity"], "gacha[starrail]: hard_pity_by_banner ↔ 101a")
    ck.check(c["hard_pity"] == sm["hard_pity"]["character_event"] == 90, "gacha[starrail]: hard_pity 90")
    ck.check(c["per_pull_cost"] == sm["stellar_jade_per_warp"]
             == _fact_value(sb, "stellar_jade_per_warp")[0] == 160, "gacha[starrail]: per_pull_cost 160 ↔ 101a")
    ck.check(c["per_pull_cost_official"] is False, "gacha[starrail]: per_pull_cost_official false")
    ssoft = sb["soft_pity_model"]
    ck.check(c["soft_pity_start"] == _fact_value(sb, "soft_pity_character_start")[0]
             == ssoft["character_event"]["soft_start"] == 74, "gacha[starrail]: soft_pity_start 74")
    ck.check(c["soft_pity_by_banner"] == {"character_event": ssoft["character_event"]["soft_start"],
                                           "light_cone_event": ssoft["light_cone_event"]["soft_start"]} ==
             {"character_event": 74, "light_cone_event": 66}, "gacha[starrail]: soft_pity_by_banner 74/66")
    for fk, ck_key in (("character_event_5star_base_rate_pct", "five_star_base_rate_pct"),
                       ("character_event_5star_consolidated_rate_pct", "five_star_consolidated_rate_pct"),
                       ("light_cone_event_5star_base_rate_pct", "light_cone_5star_base_rate_pct"),
                       ("light_cone_event_5star_consolidated_rate_pct", "light_cone_5star_consolidated_rate_pct"),
                       ("character_event_featured_pct", "featured_pct"),
                       ("light_cone_event_featured_pct", "light_cone_featured_pct"),
                       ("character_event_4star_base_rate_pct", "four_star_base_rate_pct"),
                       ("character_event_4star_hard_pity", "four_star_hard_pity")):
        ck.check(c["constants"][ck_key] == _fact_value(sb, fk)[0], f"gacha[starrail]: constants.{ck_key} ↔ 101a facts.{fk}")
    ck.check({s["url"] for s in c["sources"]} == {u for u in collect_urls(sb) if u.startswith("https://")},
             "gacha[starrail]: 출처 URL ↔ 101a 블록")
    ck.check('"light_cone_event":(80,"광추 이벤트 워프"' in tc_src, "gacha[starrail]: tool_content.py 광추 80 상수")
    ck.check(tools_by_id["starrail-warp-calculator"]["status"] == "published", "gacha[starrail]: tool-pages 등록")

    # ---- 4) 명조 튜닝 ----
    wb = b105["wuwa-convene-calculator"]
    c = by_id["wuwa-convene-calculator"]
    ck.check(c["hard_pity"] == _fact_value(wb, "five_star_hard_pity")[0] == wb["data_meta"]["official_hard_pity"] == 80,
             "gacha[wuwa]: hard_pity 80 ↔ 105b")
    ck.check(set(c["hard_pity_by_banner"].values()) == {80} and len(c["hard_pity_by_banner"]) == 4,
             "gacha[wuwa]: 모든 배너 천장 80")
    ck.check(c["per_pull_cost"] == _fact_value(wb, "astrite_per_pull_160")[0] == 160
             and c["per_pull_cost_official"] == _fact_value(wb, "astrite_per_pull_160")[1]["official"] is False,
             "gacha[wuwa]: per_pull_cost 160 · 공식 아님 ↔ 105b")
    ck.check(c["soft_pity_start"] == _fact_value(wb, "soft_pity_start_around_66")[0] == 66
             and c["soft_pity_official"] is False, "gacha[wuwa]: soft_pity_start 66 추정")
    for fk, ck_key in (("five_star_base_rate", "five_star_base_rate_pct"),
                       ("five_star_average_rate", "five_star_average_rate_pct"),
                       ("three_star_base_rate", "three_star_base_rate_pct")):
        ck.check(c["constants"][ck_key] == _fact_value(wb, fk)[0], f"gacha[wuwa]: constants.{ck_key} ↔ 105b facts.{fk}")
    ck.check(c["constants"]["featured_resonator_share_pct"] == 50 and c["constants"]["featured_weapon_share_pct"] == 100,
             "gacha[wuwa]: 캐릭터 50/50 · 무기 100% 확정")
    ck.check({s["url"] for s in c["sources"]} == {u for u in collect_urls(wb) if u.startswith("https://")},
             "gacha[wuwa]: 출처 URL ↔ 105b 블록")
    ck.check("hard_pity: int = 80" in tc_src and "astrite_per_pull: int = 160" in tc_src,
             "gacha[wuwa]: tool_content.py convene_calc 기본값 80/160")
    ck.check(tools_by_id["wuwa-convene-calculator"]["status"] == "published", "gacha[wuwa]: tool-pages 등록")

    # ---- 5) 메이플 스타포스 ----
    fb = b105["maplestory-starforce-calculator"]
    c = by_id["maplestory-starforce-calculator"]
    rows = fb["starforce_table"]
    ck.check(c["constants"]["starforce_table_stars"] == [r["from"] for r in rows] == list(range(10, 30)),
             "gacha[starforce]: 확률표 10~29성 20행 ↔ 105b")
    ck.check((c["constants"]["official_rate_rows_from"], c["constants"]["official_rate_rows_to"]) == (15, 29) ==
             (min(r["from"] for r in rows if r["official"]), max(r["from"] for r in rows if r["official"])),
             "gacha[starforce]: 공식 15~29성 범위")
    ck.check(all(abs(r["success_pct"] + r["maintain_pct"] + r["destroy_pct"] - 100) < 1e-9 for r in rows),
             "gacha[starforce]: 확률 합 100")
    ck.check(c["constants"]["cost_divisors"] == fb["cost_divisors"], "gacha[starforce]: cost_divisors ↔ 105b")
    ck.check(c["constants"]["star_catch_success_multiplier"] == _fact_value(fb, "star_catch_success_1_05x")[0] == 1.05,
             "gacha[starforce]: 스타캐치 1.05배")
    ck.check(c["constants"]["max_star"] == _fact_value(fb, "max_star_30")[0] == 30, "gacha[starforce]: 최대 30성")
    # 예시 재계산 (tool_content.starforce_calc 그대로 호출)
    sys.path.insert(0, str(root / "scripts"))
    import tool_content as tc  # noqa: E402
    table = {r["from"]: (r["success_pct"], r["maintain_pct"], r["destroy_pct"]) for r in rows}
    divisors = {int(k): v for k, v in fb["cost_divisors"].items() if k != "default"}
    divisors["default"] = fb["cost_divisors"].get("default", 200)
    for ex in (fb.get("rules") or {}).get("examples") or []:
        calc = tc.starforce_calc(table, divisors, ex["level"], ex["from"], ex["to"], ex.get("options") or {})
        ck.check(round(calc["cost"]) == ex["expected_cost_meso"]
                 and round(calc["destroy"], 2) == ex["expected_destroy"]
                 and round(calc["tries"]) == ex["expected_tries"]
                 and round(calc["safe_pct"], 1) == ex["reach_without_destroy_pct"],
                 f"gacha[starforce]: 예시 '{ex.get('scenario')}' 재계산 일치")
    ck.check({s["url"] for s in c["sources"]} == {u for u in collect_urls(fb) if u.startswith("https://")},
             "gacha[starforce]: 출처 URL ↔ 105b 블록")
    ck.check(tools_by_id["maplestory-starforce-calculator"]["status"] == "published", "gacha[starforce]: tool-pages 등록")

    # ---- 6) 메이플 보스 결정석 ----
    bb = b099["maplestory-boss-crystal-calculator"]
    c = by_id["maplestory-boss-crystal-calculator"]
    bm = bb["data_meta"]
    ck.check(c["constants"]["boss_total"] == bm["boss_total"] == len(maple_hub["bosses"]) == 56,
             "gacha[boss]: 보스 56종 ↔ 099a · #maple-data")
    ck.check(c["constants"]["weekly_counted_top"] == bm["weekly_counted_top"] == 12, "gacha[boss]: 주간 상위 12종")
    ck.check(c["constants"]["party_options"] == bm["party_options"] == [1, 2, 4, 6], "gacha[boss]: 파티 옵션")
    ck.check(c["constants"]["official_price_count"] == bm["official_price_count"] == 48
             and c["constants"]["community_only_price_count"] == bm["community_only_price_count"] == 8,
             "gacha[boss]: 공식 48 · 커뮤니티 8 가격")
    prices = bb["prices"]
    merged = {**prices["official_9_17"], **prices["official_10_22"], **prices["community_only"]}
    hub_prices = {f"{b['n']}|{b['d']}": b["v"] for b in maple_hub["bosses"]}
    ck.check(len(hub_prices) == 56 and merged == hub_prices, "gacha[boss]: 문서 가격표 ↔ #maple-data 56종")
    ck.check(c["constants"]["weekly_sale_limit_per_mapleid"] == _fact_value(bb, "weekly_sale_limit_per_mapleid_90")[0] == 90,
             "gacha[boss]: 주간 판매 90")
    ck.check({s["url"] for s in c["sources"]} == {u for u in collect_urls(bb) if u.startswith("https://")},
             "gacha[boss]: 출처 URL ↔ 099a 블록")
    ck.check(tools_by_id["maplestory-boss-crystal-calculator"]["status"] == "published", "gacha[boss]: tool-pages 등록")

    # URL 확인 요약
    uc = doc.get("url_check") or {}
    ck.check(uc.get("total") == url_total, f"gacha: url_check.total {uc.get('total')} ↔ 출처 URL {url_total}개")
    ck.check(uc.get("status_counts") == {"200": 26, "403": 11}, "gacha: url_check.status_counts 200 26 · 403 11")
    ck.check(url_status_ok == url_total, f"gacha: 모든 출처 URL HTTP 기록 200/403 ({url_status_ok}/{url_total})")

    return {"ok": True, "calculators": len(calcs), "url_total": url_total, "url_status_ok": url_status_ok}


# --------------------------------------------------------------------------- #
# 전체 검증
# --------------------------------------------------------------------------- #
def check_all(root: Path = ROOT) -> dict:
    ck = Checker()
    sections = {}
    try:
        chart_doc = validate_pokemon_type_chart(root, ck)
        sections["pokemon_type_chart"] = chart_doc
        sections["pokemon_singles_top10"] = validate_pokemon_top10(root, ck, chart_doc)
        sections["arc_raiders_v3"] = validate_arc_raiders(root, ck)
        sections["gacha_calculators"] = validate_gacha(root, ck)
    except Exception as exc:  # 검증기 내부 오류도 오류로 보고
        ck.errors.append(f"validator exception: {type(exc).__name__}: {exc}")
    report = {
        "ok": len(ck.errors) == 0,
        "command": "validate_subhub_data --check",
        "errors": ck.errors,
        "warnings": ck.warnings,
        "sections": sections,
        "summary": {
            "errors": len(ck.errors),
            "warnings": len(ck.warnings),
            "checks": ck.checks,
            "verified": ck.verified,
            "unverified": ck.unverified,
        },
    }
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="167-A 서브 허브 SSOT 검증기 (포켓몬·아크·6대 가챠)")
    ap.add_argument("--check", action="store_true", help="SSOT 무결성 검사(기본)")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--root", default=str(ROOT), help="저장소 루트")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    report = check_all(root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        s = report["summary"]
        print(f"[167-A validate_subhub_data] {'OK' if report['ok'] else 'FAIL'} — checks {s['checks']} · verified {s['verified']} · unverified {s['unverified']} · errors {s['errors']} · warnings {s['warnings']}")
        for name, sec in report["sections"].items():
            print(f"  - {name}: {json.dumps(sec, ensure_ascii=False)}")
        for e in report["errors"][:50]:
            print("  ERROR:", e)
        for w in report["warnings"][:20]:
            print("  WARN:", w)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
