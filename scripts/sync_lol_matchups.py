#!/usr/bin/env python3
"""NEXA 165-A — LoL 챔피언 카운터·라인전 상성 SSOT 수집기.

공개 통계 사이트 LoLalytics 의 공개 JSON API(`ep=counter`)에서 *실측만* 가져와
챔피언별 카운터·라인전 상성 SSOT(`data/lol/matchup-counters.json`)를 만든다.

    python3 scripts/sync_lol_matchups.py --check
    python3 scripts/sync_lol_matchups.py --write                      # 웹에서 다시 조회해 갱신
    python3 scripts/sync_lol_matchups.py --write --cache-dir DIR      # 받아 둔 응답 재사용/저장
    python3 scripts/sync_lol_matchups.py --write --offline --cache-dir DIR  # 캐시만으로 재구성

절대 원칙 (165-A)
-----------------
* 추측 승률·표본 수를 만들지 않는다. 실측이 없는 값은 `null` 이고 `status` 는 `unverified` 다.
* 2026-12-27 KST 에 173챔피언 전부를 LoLalytics `ep=counter` 로 직접 조회했으므로
  현재 문서의 챔피언 항목은 전부 `verified` 다(조회 실패분은 수치 `null` + `unverified` 로 남는다).
* 상대 후보는 출처 응답 `counters[]` (같은 포지션, LoLalytics 자체 최소 100판 필터) 가운데
  `games >= SAMPLE_FLOOR(1,000)` 인 실측만 쓴다. LoLalytics 페이지의 기본 strong/weak 3명은
  표본 100판대(예: Draven vs Twisted Fate 121판)를 포함해 노이즈가 크므로, NEXA 는 표본 하한을
  적용해 vsWr 낮은 순(어려운 상대) / 높은 순(쉬운 상대) 상위 3명을 고른다. 이 선택 규칙은
  `selection_rule` 에 그대로 적고, 출처 기본 3명은 `source_default_rank` 에 함께 남겨 추적 가능하게 한다.
* `lane_tip` 문장은 NEXA 편집 문장이며, 문장 안의 수치는 전부 위 실측(vs_wr·games)만 인용한다.
* `data/lol/solo-snapshot.json` 은 이 스크립트가 수정하지 않는다(챔피언 기준 스냅샷으로 읽기만 함).

출처 지표 (LoLalytics 정의, 2026-12-27 조회)
------------------------------------------
* `vsWr`   = Counter Matchup Win Rate — 이 챔피언이 상대를 만났을 때의 승률(%)
* `d1`     = Delta 1 = Counter Matchup Win Rate − (100 − 상대 챔피언 전체 평균 승률)  [%p]
             양수면 그 상대를 평균 챔피언보다 더 잘 이긴다는 뜻
* `d2`     = Delta 2 = Counter Matchup Win Rate − 정규화 기대 승률  [%p]
* `allWr`  = 상대 챔피언의 전체 평균 승률(%)
* `n`      = 표본 경기 수 (LoLalytics 최소 100판 필터)
* `defaultLane` = 상대 챔피언의 주 포지션
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOLO_PATH = ROOT / "data" / "lol" / "solo-snapshot.json"
OUT_PATH = ROOT / "data" / "lol" / "matchup-counters.json"

KST = timezone(timedelta(hours=9))
UA = "nexa-sync-lol-matchups/1.0 (+https://goldmir-95.github.io/)"
API_BASE = "https://a1.lolalytics.com/mega/"
PAGE_TEMPLATE = "https://lolalytics.com/lol/{slug}/counters/?lane={lane}"

TIER_BRACKET = "emerald_plus"
QUEUE = 420
REGION = "all"
TOP_N = 3                   # hard_counters / easy_matchups 최대 수
SAMPLE_FLOOR = 1000         # 순위에 넣는 최소 표본(games)
SOURCE_MIN_GAMES = 100      # LoLalytics counters[] 자체의 최소 표본
LOW_SAMPLE_GAMES = 500      # 이 미만이면 low_sample = True (참고 플래그)

LOLALYTICS_LANE = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle",
                   "BOTTOM": "bottom", "UTILITY": "support"}
LANE_KO = {"TOP": "탑", "JUNGLE": "정글", "MIDDLE": "미드",
           "BOTTOM": "바텀", "UTILITY": "서폿"}
VALID_LANES = tuple(LOLALYTICS_LANE)
LOLALYTICS_TO_ROLE = {v: k for k, v in LOLALYTICS_LANE.items()}

# playRate 가 전부 비어 있는 신규 챔피언의 주 포지션.
# Locke(로크): 2026-12-27 LoLalytics ep=counter 응답 lanes 중 middle 82.4%(50.84% WR).
ROLE_FALLBACK = {"Locke": "MIDDLE"}

# 라인별 1줄 운영 조언(편집 문장 — 수치 없음)
LANE_ADVICE = {
    "TOP": "1~2렙엔 웨이브를 당기며 견제를 흘리고, 상대 정글 동선을 확인한 뒤 교전하세요.",
    "JUNGLE": "첫 캠프 순서로 동선을 짜고, 상대 정글과 마주치기 전에 갱 각을 먼저 보세요.",
    "MIDDLE": "로밍 전에 웨이브를 먼저 밀고, 상대 정글 위치를 확인하며 교전하세요.",
    "BOTTOM": "서폿 사거리 밖에서 CS를 챙기고, 상대 CC·갱 동선을 본 뒤 교전하세요.",
    "UTILITY": "와드 시야와 원딜 체력을 기준으로 로밍과 교전 시점을 정하세요.",
}

EXPECTED_CHAMPIONS = 173
STATUS_VALUES = ("verified", "unverified")


# --------------------------------------------------------------------------- #
# 기본 유틸
# --------------------------------------------------------------------------- #
def load_snapshot(path: Path = SOLO_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot_index(snapshot: dict) -> dict[int, dict]:
    """Riot 숫자 챔피언 ID(numId) → solo-snapshot 챔피언."""
    return {int(c["numId"]): c for c in snapshot.get("champions") or []}


def lolalytics_slug(champion_id: str) -> str:
    """Data Dragon 챔피언 ID → LoLalytics URL 슬러그 (MonkeyKing 만 wukong)."""
    if champion_id == "MonkeyKing":
        return "wukong"
    return re.sub(r"[^a-z0-9]", "", champion_id.lower())


def primary_role(champion: dict) -> str:
    """솔로 스냅샷 playRate 최대 포지션. playRate 가 전부 비면 ROLE_FALLBACK."""
    rates = champion.get("playRate") or {}
    known = {k: (v or 0) for k, v in rates.items() if (v or 0) > 0}
    if known:
        return max(known, key=lambda k: known[k])
    return ROLE_FALLBACK.get(champion["id"], "MIDDLE")


def api_url(champion_id: str, role: str, patch: str) -> str:
    slug = lolalytics_slug(champion_id)
    lane = LOLALYTICS_LANE[role]
    return (f"{API_BASE}?ep=counter&v=1&patch={patch}&c={slug}&lane={lane}"
            f"&tier={TIER_BRACKET}&queue={QUEUE}&region={REGION}")


def page_url(champion_id: str, role: str) -> str:
    return PAGE_TEMPLATE.format(slug=lolalytics_slug(champion_id), lane=LOLALYTICS_LANE[role])


def _num(value) -> float | None:
    """출처 숫자(문자열 포함) → float. 비어 있으면 None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        text = str(value).strip().rstrip("%")
        return float(text) if text else None
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# 실측 응답 → 챔피언 항목
# --------------------------------------------------------------------------- #
def select_matchups(counters: list[dict], self_cid: int, sample_floor: int = SAMPLE_FLOOR) -> tuple[list[dict], list[dict]]:
    """counters[] 에서 표본 하한 이상만 골라 (hard_counters, easy_matchups) 후보를 고른다.

    * hard_counters : vsWr 이 낮은 순(가장 어려운 상대부터) 최대 TOP_N
    * easy_matchups : vsWr 이 높은 순(가장 쉬운 상대부터) 최대 TOP_N
    * 같은 상대가 양쪽에 겹치지 않도록 hard 를 먼저 고르고 easy 에서 뺀다.
    * games 가 sample_floor 미만이거나 자기 자신이면 제외한다.
    """
    pool = [c for c in counters
            if isinstance(c, dict) and c.get("cid") is not None and c.get("cid") != self_cid
            and (_num(c.get("n")) or 0) >= sample_floor and _num(c.get("vsWr")) is not None]
    # 정렬 결정론: vsWr → games 내림차순 → cid
    hard_sorted = sorted(pool, key=lambda c: (_num(c.get("vsWr")), -(_num(c.get("n")) or 0), c["cid"]))
    hard = hard_sorted[:TOP_N]
    hard_cids = {c["cid"] for c in hard}
    easy_sorted = sorted([c for c in pool if c["cid"] not in hard_cids],
                         key=lambda c: (-_num(c.get("vsWr")), -(_num(c.get("n")) or 0), c["cid"]))
    easy = easy_sorted[:TOP_N]
    return hard, easy


def _matchup_entry(counter: dict, rank: int, index: dict[int, dict]) -> dict:
    champ = index.get(counter["cid"]) or {}
    games = int(_num(counter.get("n")) or 0)
    return {
        "rank": rank,
        "cid": int(counter["cid"]),
        "id": champ.get("id"),
        "name": champ.get("name"),
        "lane": LOLALYTICS_TO_ROLE.get(counter.get("defaultLane"), counter.get("defaultLane")),
        "vs_wr": _num(counter.get("vsWr")),
        "delta1": _num(counter.get("d1")),
        "delta2": _num(counter.get("d2")),
        "all_wr": _num(counter.get("allWr")),
        "games": games,
        "low_sample": games < LOW_SAMPLE_GAMES,
    }


def build_lane_tip(champ_name: str, role: str, hard: list[dict], easy: list[dict]) -> str | None:
    """실측 상위 상대 + 포지션별 편집 조언으로 만든 라인전 핵심 1줄(수치 날조 없음)."""
    if not hard or not easy:
        return None
    h1, e1 = hard[0], easy[0]
    advice = LANE_ADVICE.get(role, "")
    tail = f"{e1['name']} 상대 승률은 {e1['vs_wr']}%(표본 {e1['games']:,}판)로 유리하니 주도권을 잡으세요."
    low = ""
    if h1.get("low_sample") or e1.get("low_sample"):
        low = " 표본 500판 미만 수치는 참고용입니다."
    return (f"{h1['name']} 상대 승률이 {h1['vs_wr']}%(표본 {h1['games']:,}판)로 가장 어렵습니다. "
            f"{advice} {tail}{low}").strip()


def build_champion_entry(champion: dict, payload: dict | None, index: dict[int, dict],
                         patch: str, checked_at: str,
                         sample_floor: int = SAMPLE_FLOOR) -> dict:
    """챔피언 1명의 항목. payload 가 없거나 응답이 비면 null + unverified."""
    role = primary_role(champion)
    base = {
        "id": champion["id"],
        "cid": int(champion["numId"]),
        "name": champion.get("name"),
        "slug": lolalytics_slug(champion["id"]),
        "lane": role,
        "lane_ko": LANE_KO.get(role, role),
        "lane_key": LOLALYTICS_LANE[role],
        "patch": patch,
        "status": "unverified",
        "lane_wr": None,
        "lane_avg_wr": None,
        "lane_share_pct": None,
        "hard_counters": None,
        "easy_matchups": None,
        "source_default_rank": None,
        "lane_tip": None,
        "lane_tip_status": "editorial",
        "source_url": page_url(champion["id"], role),
        "api_url": api_url(champion["id"], role, patch),
        "fetched_at": checked_at,
    }
    if not isinstance(payload, dict):
        return base
    stats = payload.get("stats")
    counters = payload.get("counters")
    if not isinstance(stats, dict) or not isinstance(counters, list):
        return base
    hard_raw, easy_raw = select_matchups(counters, int(champion["numId"]), sample_floor)
    if not hard_raw or not easy_raw:
        return base
    hard = [_matchup_entry(c, i, index) for i, c in enumerate(hard_raw, start=1)]
    easy = [_matchup_entry(c, i, index) for i, c in enumerate(easy_raw, start=1)]
    # 챔피언 id 가 스냅샷에 없는 상대가 섞이면 수치를 만들지 않고 unverified 로 남긴다.
    if any(not m.get("id") for m in hard + easy):
        return base
    src_rank = stats.get("counters") if isinstance(stats.get("counters"), dict) else {}
    lanes = stats.get("lanes") if isinstance(stats.get("lanes"), dict) else {}
    lane_key = LOLALYTICS_LANE[role]

    def _default_rank(key: str) -> list[dict]:
        out: list[dict] = []
        for cid in (src_rank.get(key) or [])[:TOP_N]:
            hit = next((c for c in counters if c.get("cid") == cid), None)
            other = index.get(int(cid)) or {}
            games = int(_num(hit.get("n")) or 0) if isinstance(hit, dict) else None
            out.append({
                "cid": int(cid),
                "id": other.get("id"),
                "name": other.get("name"),
                "vs_wr": _num(hit.get("vsWr")) if isinstance(hit, dict) else None,
                "games": games,
                "low_sample": (games is not None and games < LOW_SAMPLE_GAMES),
            })
        return out

    base.update({
        "status": "verified",
        "lane_wr": _num(stats.get("wr")),
        "lane_avg_wr": _num(stats.get("avgWr")),
        "lane_share_pct": _num(lanes.get(lane_key)),
        "hard_counters": hard,
        "easy_matchups": easy,
        "source_default_rank": {
            "easy": _default_rank("strong"),
            "hard": _default_rank("weak"),
            "note": "LoLalytics 페이지 기본 표시(표본 100판 이상 전체에서 vsWr 상위/하위 3명, 표본 하한 없음). "
                    "NEXA 순위(hard_counters·easy_matchups)는 games>=SAMPLE_FLOOR 만 쓴다.",
        },
        "lane_tip": build_lane_tip(champion.get("name") or champion["id"], role, hard, easy),
    })
    return base


# --------------------------------------------------------------------------- #
# 문서 조립·검증
# --------------------------------------------------------------------------- #
def build_document(snapshot: dict, responses: dict[str, dict | None], *,
                   checked_at: str | None = None, generated_at: str | None = None,
                   sample_floor: int = SAMPLE_FLOOR) -> dict:
    """solo-snapshot + 챔피언별 응답(dict: DDragon id → payload|None) → 전체 문서."""
    patch = snapshot["patch"]
    version = snapshot.get("version")
    index = snapshot_index(snapshot)
    checked_at = checked_at or datetime.now(KST).strftime("%Y-%m-%d")
    generated_at = generated_at or datetime.now(KST).isoformat(timespec="seconds")
    champions: list[dict] = []
    for champ in snapshot.get("champions") or []:
        payload = responses.get(champ["id"])
        champions.append(build_champion_entry(champ, payload, index, patch, checked_at, sample_floor))
    counts = {
        "total": len(champions),
        "verified": sum(1 for c in champions if c["status"] == "verified"),
        "unverified": sum(1 for c in champions if c["status"] == "unverified"),
        "matchups": sum(len(c.get("hard_counters") or []) + len(c.get("easy_matchups") or []) for c in champions),
        "with_3_hard": sum(1 for c in champions if len(c.get("hard_counters") or []) == TOP_N),
        "with_3_easy": sum(1 for c in champions if len(c.get("easy_matchups") or []) == TOP_N),
        "low_sample_in_ranked": sum(
            1 for c in champions for m in (c.get("hard_counters") or []) + (c.get("easy_matchups") or [])
            if m.get("low_sample")),
        "sample_floor": sample_floor,
    }
    by_lane = {lane: sum(1 for c in champions if c["lane"] == lane) for lane in VALID_LANES}
    counts["by_lane"] = by_lane
    return {
        "schema_version": "1.0",
        "game": "lol",
        "mode": "ranked-solo",
        "mode_ko": "솔로 랭크",
        "kind": "lol-matchup-counters-ssot",
        "patch": patch,
        "ddragon_version": version,
        "checked_at": checked_at,
        "generated_at": generated_at,
        "tier_bracket": TIER_BRACKET,
        "tier_bracket_ko": "에메랄드+ (전 지역)",
        "queue": QUEUE,
        "region": REGION,
        "source": {
            "name": "LoLalytics",
            "homepage": "https://lolalytics.com/",
            "api_endpoint": (f"{API_BASE}?ep=counter&v=1&patch={patch}"
                             "&c={champion}&lane={lane}&tier=emerald_plus&queue=420&region=all"),
            "page_url_template": PAGE_TEMPLATE,
            "verified_at": checked_at,
            "metrics": {
                "vs_wr": "vsWr — Counter Matchup Win Rate: 이 챔피언이 상대를 만났을 때의 승률(%)",
                "delta1": "d1 (Delta 1) — 상대전 승률 − (100 − 상대 챔피언 전체 평균 승률) [%p]. 양수면 평균보다 더 잘 이김",
                "delta2": "d2 (Delta 2) — 상대전 승률 − 정규화 기대 승률 [%p]",
                "all_wr": "allWr — 상대 챔피언의 전체 평균 승률(%)",
                "games": "n — 표본 경기 수 (LoLalytics counters[] 최소 100판 필터)",
                "lane_wr": "stats.wr — 이 챔피언의 해당 포지션 전체 승률(%)",
                "lane_avg_wr": "stats.avgWr — 에메랄드+ 전체 평균 승률(%)",
                "lane_share_pct": "stats.lanes[lane] — 이 챔피언 경기 중 해당 포지션 비중(%)",
            },
            "notes": (f"{checked_at} KST 에 lolalytics.com 공개 통계 API(ep=counter)를 챔피언 173명 × 주 포지션으로 "
                      "직접 조회한 값만 기록했다. 패치 16.24 · 에메랄드+ · 랭크 솔로/듀오(queue 420) · 전 지역(all)."),
        },
        "selection_rule": {
            "lane": "챔피언 주 포지션(솔로 스냅샷 playRate 최대, 없으면 ROLE_FALLBACK) vs 같은 포지션",
            "pool": f"LoLalytics counters[] (출처 자체 최소 {SOURCE_MIN_GAMES}판 필터) 중 games >= {sample_floor}",
            "hard_counters": f"표본 하한 이상 중 vsWr 이 낮은 순 최대 {TOP_N}명 (가장 어려운 상대부터)",
            "easy_matchups": f"표본 하한 이상 중 vsWr 이 높은 순 최대 {TOP_N}명 (가장 쉬운 상대부터, hard 와 중복 없음)",
            "source_default_rank": "LoLalytics 페이지 기본 strong/weak 3명은 표본 하한이 없어 100판대 상대가 섞인다. "
                                   "참고용으로만 source_default_rank 에 남기고 NEXA 순위에는 쓰지 않는다.",
            "tie_break": "vsWr → games 내림차순 → cid 오름차순",
            "lane_tip": "NEXA 편집 1줄. 문장 안 수치는 hard_counters[0]·easy_matchups[0] 의 실측 vs_wr·games 만 인용한다.",
        },
        "sample_floor": sample_floor,
        "counts": counts,
        "champions": champions,
        "note": ("status=verified 항목의 수치는 전부 LoLalytics 실측이다(추측 0). lane_tip 문장은 NEXA 편집이며 "
                 "인용한 수치는 같은 항목의 실측값이다. 조회 실패·후보 부족 챔피언은 hard_counters·easy_matchups·"
                 "lane_tip 을 null 로 두고 status=unverified 로 남긴다. LoLalytics ep=counter 는 같은 포지션의 "
                 "상대 챔피언만 돌려주며 defaultLane 은 상대 챔피언의 주 포지션 표시다."),
    }


def validate_document(doc: dict, snapshot: dict) -> list[str]:
    """matchup-counters.json 무결성 검사. 문제가 없으면 빈 리스트."""
    problems: list[str] = []
    if not isinstance(doc, dict):
        return ["문서 최상위가 객체가 아닙니다"]

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    champs_in_snap = snapshot.get("champions") or []
    index = snapshot_index(snapshot)
    need(doc.get("schema_version") == "1.0", f"schema_version != 1.0: {doc.get('schema_version')!r}")
    need(doc.get("game") == "lol", f"game != lol: {doc.get('game')!r}")
    need(doc.get("mode") == "ranked-solo", "mode != ranked-solo")
    need(doc.get("kind") == "lol-matchup-counters-ssot", "kind != lol-matchup-counters-ssot")
    need(doc.get("patch") == snapshot.get("patch"), f"patch {doc.get('patch')!r} != 스냅샷 {snapshot.get('patch')!r}")
    need(doc.get("ddragon_version") == snapshot.get("version"), "ddragon_version 이 스냅샷 version 과 다름")
    need(bool(str(doc.get("checked_at") or "").strip()), "checked_at 누락")
    need(doc.get("tier_bracket") == TIER_BRACKET and doc.get("queue") == QUEUE and doc.get("region") == REGION,
         "tier_bracket/queue/region 이 기준(emerald_plus/420/all)과 다름")
    src = doc.get("source") if isinstance(doc.get("source"), dict) else {}
    need("ep=counter" in str(src.get("api_endpoint") or ""), "source.api_endpoint 에 ep=counter 가 없음")
    need(isinstance(src.get("metrics"), dict) and len(src.get("metrics") or {}) >= 5, "source.metrics 누락")
    rule = doc.get("selection_rule") if isinstance(doc.get("selection_rule"), dict) else {}
    need(rule.get("pool") and rule.get("hard_counters") and rule.get("easy_matchups"), "selection_rule 누락")
    floor = doc.get("sample_floor")
    need(isinstance(floor, int) and floor >= SOURCE_MIN_GAMES,
         f"sample_floor {floor!r} 가 출처 최소 표본 {SOURCE_MIN_GAMES} 미만/비정수")

    champs = doc.get("champions")
    need(isinstance(champs, list) and len(champs) == len(champs_in_snap) == EXPECTED_CHAMPIONS,
         f"champions 수 {len(champs) if isinstance(champs, list) else None} != {EXPECTED_CHAMPIONS}")
    if not isinstance(champs, list):
        return problems
    ids = [c.get("id") for c in champs if isinstance(c, dict)]
    need(len(ids) == len(set(ids)), "champions id 중복")
    need(set(ids) == {c["id"] for c in champs_in_snap}, "champions id 집합이 solo-snapshot 과 다름")

    by_id = {c["id"]: c for c in champs_in_snap if isinstance(c, dict)}
    valid_cids = set(index)
    total_matchups = 0
    low_count = 0
    for entry in champs:
        if not isinstance(entry, dict):
            problems.append("champions 항목이 객체가 아님")
            continue
        cid = entry.get("id")
        snap = by_id.get(cid)
        if snap is None:
            continue
        tag = f"{cid}"
        role = primary_role(snap)
        need(entry.get("cid") == int(snap["numId"]), f"{tag}: cid 가 스냅샷 numId 와 다름")
        need(entry.get("name") == snap.get("name"), f"{tag}: name 이 스냅샷과 다름")
        need(entry.get("lane") == role, f"{tag}: lane {entry.get('lane')!r} != 주 포지션 {role}")
        need(entry.get("lane_ko") == LANE_KO.get(role), f"{tag}: lane_ko 불일치")
        need(entry.get("patch") == snapshot.get("patch"), f"{tag}: patch 불일치")
        need(entry.get("status") in STATUS_VALUES, f"{tag}: status 값이 이상함 {entry.get('status')!r}")
        need(entry.get("source_url") == page_url(cid, role), f"{tag}: source_url 불일치")
        need(entry.get("api_url") == api_url(cid, role, snapshot["patch"]), f"{tag}: api_url 불일치")
        hard, easy = entry.get("hard_counters"), entry.get("easy_matchups")
        if entry.get("status") == "unverified":
            # 미실측은 수치를 만들지 않는다.
            need(hard is None and easy is None, f"{tag}: unverified 인데 카운터 목록이 null 이 아님")
            need(entry.get("lane_wr") is None and entry.get("lane_avg_wr") is None,
                 f"{tag}: unverified 인데 승률 수치가 있음")
            need(entry.get("lane_tip") is None, f"{tag}: unverified 인데 lane_tip 이 있음")
            continue
        need(isinstance(hard, list) and 1 <= len(hard) <= TOP_N, f"{tag}: hard_counters 길이 오류")
        need(isinstance(easy, list) and 1 <= len(easy) <= TOP_N, f"{tag}: easy_matchups 길이 오류")
        need(isinstance(entry.get("lane_wr"), (int, float)), f"{tag}: lane_wr 누락")
        need(isinstance(entry.get("lane_avg_wr"), (int, float)), f"{tag}: lane_avg_wr 누락")
        need(isinstance(entry.get("lane_tip"), str) and len(entry.get("lane_tip") or "") >= 20,
             f"{tag}: lane_tip 누락/너무 짧음")
        seen_cids = set()
        for label, lst in (("hard_counters", hard), ("easy_matchups", easy)):
            if not isinstance(lst, list):
                continue
            for i, m in enumerate(lst, start=1):
                if not isinstance(m, dict):
                    problems.append(f"{tag}.{label}[{i}]: 객체가 아님")
                    continue
                total_matchups += 1
                need(m.get("rank") == i, f"{tag}.{label}[{i}]: rank 불일치")
                mc = m.get("cid")
                need(mc in valid_cids, f"{tag}.{label}[{i}]: 스냅샷에 없는 cid {mc!r}")
                need(mc != entry.get("cid"), f"{tag}.{label}[{i}]: 자기 자신이 상대에 있음")
                if mc in index:
                    need(m.get("id") == index[mc]["id"], f"{tag}.{label}[{i}]: id 가 cid 와 다름")
                    need(m.get("name") == index[mc]["name"], f"{tag}.{label}[{i}]: name 이 스냅샷과 다름")
                need(mc not in seen_cids, f"{tag}: 같은 상대가 hard/easy 에 중복 ({mc})")
                seen_cids.add(mc)
                vs_wr = m.get("vs_wr")
                need(isinstance(vs_wr, (int, float)) and 0 <= vs_wr <= 100,
                     f"{tag}.{label}[{i}]: vs_wr 범위 오류 {vs_wr!r}")
                games = m.get("games")
                need(isinstance(games, int) and games >= floor,
                     f"{tag}.{label}[{i}]: games {games!r} 가 표본 하한 {floor} 미만")
                for k in ("delta1", "delta2", "all_wr"):
                    v = m.get(k)
                    need(v is None or isinstance(v, (int, float)), f"{tag}.{label}[{i}].{k} 타입 오류")
                need(isinstance(m.get("low_sample"), bool), f"{tag}.{label}[{i}].low_sample 누락")
                if m.get("low_sample"):
                    low_count += 1
            wrs = [m.get("vs_wr") for m in lst if isinstance(m, dict) and isinstance(m.get("vs_wr"), (int, float))]
            if label == "hard_counters":
                need(wrs == sorted(wrs), f"{tag}: hard_counters 가 vs_wr 오름차순이 아님 {wrs}")
            else:
                need(wrs == sorted(wrs, reverse=True), f"{tag}: easy_matchups 가 vs_wr 내림차순이 아님 {wrs}")
        # hard 최악 < easy 최선 이어야 한다(뒤집히면 선택 규칙 위반)
        if isinstance(hard, list) and isinstance(easy, list) and hard and easy:
            hw = hard[0].get("vs_wr") if isinstance(hard[0], dict) else None
            ew = easy[-1].get("vs_wr") if isinstance(easy[-1], dict) else None
            need(isinstance(hw, (int, float)) and isinstance(ew, (int, float)) and hw <= ew,
                 f"{tag}: hard 최악({hw})이 easy 최선({ew})보다 높음")
        # lane_tip 에 인용한 수치는 실측값과 일치해야 한다
        if isinstance(hard, list) and isinstance(easy, list) and hard and easy and isinstance(entry.get("lane_tip"), str):
            tip = entry["lane_tip"]
            need(f"{hard[0]['name']} 상대 승률이 {hard[0]['vs_wr']}%" in tip,
                 f"{tag}: lane_tip 의 hard[0] 수치가 실측과 다름")
            need(f"{easy[0]['name']} 상대 승률은 {easy[0]['vs_wr']}%" in tip,
                 f"{tag}: lane_tip 의 easy[0] 수치가 실측과 다름")
        sd = entry.get("source_default_rank")
        if isinstance(sd, dict):
            for key in ("easy", "hard"):
                need(isinstance(sd.get(key), list), f"{tag}: source_default_rank.{key} 누락")
                for it in sd.get(key) or []:
                    need(isinstance(it, dict) and it.get("cid") in valid_cids,
                         f"{tag}: source_default_rank.{key} 에 알 수 없는 cid")
        else:
            problems.append(f"{tag}: source_default_rank 누락")

    counts = doc.get("counts") if isinstance(doc.get("counts"), dict) else {}
    verified = sum(1 for c in champs if isinstance(c, dict) and c.get("status") == "verified")
    unverified = sum(1 for c in champs if isinstance(c, dict) and c.get("status") == "unverified")
    need(counts.get("total") == len(champs), "counts.total 불일치")
    need(counts.get("verified") == verified, "counts.verified 불일치")
    need(counts.get("unverified") == unverified, "counts.unverified 불일치")
    need(counts.get("matchups") == total_matchups, f"counts.matchups {counts.get('matchups')} != {total_matchups}")
    need(counts.get("low_sample_in_ranked") == low_count, "counts.low_sample_in_ranked 불일치")
    need(counts.get("sample_floor") == floor, "counts.sample_floor 불일치")
    return problems


# --------------------------------------------------------------------------- #
# LoLalytics 조회 (ep=counter)
# --------------------------------------------------------------------------- #
def fetch_counter(champion_id: str, role: str, patch: str, timeout: int = 30) -> dict:
    """LoLalytics ep=counter 응답 1건(챔피언×주 포지션)을 조회한다."""
    req = urllib.request.Request(
        api_url(champion_id, role, patch),
        headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Referer": page_url(champion_id, role),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("stats"), dict) or not isinstance(payload.get("counters"), list):
        raise ValueError(f"LoLalytics ep=counter 응답에 stats/counters 가 없습니다: {champion_id}/{role}")
    return payload


def load_responses(snapshot: dict, *, cache_dir: Path | None = None, online: bool = True,
                   delay: float = 0.2, timeout: int = 30) -> tuple[dict[str, dict | None], list[dict]]:
    """챔피언별 주 포지션 응답을 모은다. cache_dir 가 있으면 읽고/저장한다.

    반환: (responses: {DDragon id: payload|None}, failures: [{"id","lane","error"}])
    """
    patch = snapshot["patch"]
    responses: dict[str, dict | None] = {}
    failures: list[dict] = []
    for idx, champ in enumerate(snapshot["champions"], 1):
        cid = champ["id"]
        role = primary_role(champ)
        cache_path = (cache_dir / f"{cid}.json") if cache_dir else None
        cached = None
        if cache_path and cache_path.is_file():
            try:
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(payload, dict) and isinstance(payload.get("stats"), dict) and isinstance(payload.get("counters"), list):
                    cached = payload
            except (OSError, ValueError):
                cached = None
        if cached is not None:
            responses[cid] = cached
            continue
        if not online:
            responses[cid] = None
            failures.append({"id": cid, "lane": role, "error": "offline: 캐시 없음"})
            continue
        try:
            payload = fetch_counter(cid, role, patch, timeout=timeout)
            responses[cid] = payload
            if cache_path:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError) as exc:
            responses[cid] = None
            failures.append({"id": cid, "lane": role, "error": str(exc)[:200]})
        if delay:
            time.sleep(delay)
    return responses, failures


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="165-A LoL 카운터·라인전 상성 SSOT 수집기/검증기")
    p.add_argument("--check", action="store_true", help="data/lol/matchup-counters.json 무결성 검사만")
    p.add_argument("--write", action="store_true", help="LoLalytics 에서 조회해 data/lol/matchup-counters.json 갱신")
    p.add_argument("--out", type=Path, default=OUT_PATH, help="출력 문서 경로")
    p.add_argument("--cache-dir", type=Path, default=None, help="원본 응답 JSON 캐시 폴더")
    p.add_argument("--offline", action="store_true", help="캐시만 사용(네트워크 호출 안 함)")
    p.add_argument("--delay", type=float, default=0.2, help="요청 간 대기(초)")
    p.add_argument("--timeout", type=int, default=30, help="요청 타임아웃(초)")
    p.add_argument("--sample-floor", type=int, default=SAMPLE_FLOOR, help="순위에 넣는 최소 표본(games)")
    p.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (args.check or args.write):
        args.check = True

    if args.check and not args.write:
        try:
            doc = json.loads(args.out.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"[sync_lol_matchups] 문서를 읽지 못했습니다 — {args.out}: {exc}", file=sys.stderr)
            return 1
        snapshot = load_snapshot()
        problems = validate_document(doc, snapshot)
        if args.json:
            print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False, indent=2))
        elif problems:
            print(f"[sync_lol_matchups] 오류 {len(problems)}건")
            for p in problems[:50]:
                print(f"  · {p}")
        else:
            c = doc.get("counts") or {}
            print(f"[sync_lol_matchups] OK · 오류 0건 — 챔피언 {c.get('total')} "
                  f"(verified {c.get('verified')} · unverified {c.get('unverified')}) · "
                  f"매치업 {c.get('matchups')}건 · 표본 하한 {doc.get('sample_floor')}판 · 패치 {doc.get('patch')}")
        return 1 if problems else 0

    # --write
    snapshot = load_snapshot()
    if args.sample_floor < SOURCE_MIN_GAMES:
        print(f"[sync_lol_matchups] --sample-floor 는 {SOURCE_MIN_GAMES} 이상이어야 합니다", file=sys.stderr)
        return 2
    responses, failures = load_responses(snapshot, cache_dir=args.cache_dir, online=not args.offline,
                                         delay=args.delay, timeout=args.timeout)
    doc = build_document(snapshot, responses, sample_floor=args.sample_floor)
    problems = validate_document(doc, snapshot)
    if problems:
        print(f"[sync_lol_matchups] 생성 문서 검증 실패 {len(problems)}건 — 쓰지 않습니다", file=sys.stderr)
        for p in problems[:30]:
            print(f"  · {p}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    c = doc["counts"]
    if args.json:
        print(json.dumps({"ok": True, "path": str(args.out), "counts": c, "failures": failures},
                         ensure_ascii=False, indent=2))
    else:
        print(f"[sync_lol_matchups] 작성 완료 — {args.out} ({args.out.stat().st_size:,}바이트)")
        print(f"  챔피언 {c['total']} · verified {c['verified']} · unverified {c['unverified']} · "
              f"매치업 {c['matchups']}건 · 조회 실패 {len(failures)}건")
        for f in failures[:20]:
            print(f"  · 실패 {f['id']}/{f['lane']}: {f['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
