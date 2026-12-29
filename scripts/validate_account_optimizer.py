#!/usr/bin/env python3
"""163-A: 실버 팰리스 계정 최적화 데이터 검증 · 결정론적 추천 엔진 + TFT 증강·재료 복합 피벗 검증.

    python3 scripts/validate_account_optimizer.py --check
        data/game-data/silver-palace/account-optimizer.json 스키마·무결성 검사.
        characters.json · attributes.json · facts.json 과 대조합니다.

    python3 scripts/validate_account_optimizer.py --owned detective,lorin,firtho,cynthia-2 --stage early
        보유 캐릭터 ID 집합(중복·공백 허용)으로
          ① 지금 계정으로 짤 수 있는 최적 4인 파티 TOP 3 (3+1 공명·격파·생존 점수 + 부족 포지션 1줄 안내)
          ② 오늘 활력 240 최적 소모 루트
        를 계산합니다. --json 으로 기계가 읽는 JSON 을 받을 수 있습니다.

    python3 scripts/validate_account_optimizer.py --tft-check
        data/tft/meta.json 의 덱별 aug_tags · core_augments 와 aug_pivot 매핑이
        허브 #tft-data 의 증강 20종 · 재료 8종 · 덱 11종만 참조하는지 검사합니다(없는 ID 0건).
        166-A 확장: 전 덱 buildup_levels(4→5→6→7레벨) 유닛 ID 가 Data Dragon tft-champion id
        (data/tft/sources/ddragon_<버전>.json tft_champions[].id)만 쓰는지 · carousel_priority
        재료 아이콘 ID 가 허브 components[].s 만 쓰는지 · status 와 표본 증거가 표본 기준과 맞는지 ·
        오버레이 3종(tft·lol·silver-palace) 번들이 비압축·gzip 모두 50KB(51,200 B) 미만인지 검사합니다.

    python3 scripts/validate_account_optimizer.py --builds-check
        165-A: data/game-data/silver-palace/character-builds.json (20인 육성 빌드 SSOT)를
        account-optimizer.json 의 characters 20명과 1:1(id·순서·name·en·rarity·attr·role)로
        교차 검증하고, 저장소 가이드(장비 가이드 역할별 세트 · 무기·임플리먼트 가이드 스킬
        우선순위)와 대조합니다. 미확인 필드(sub_stats·붉은 장미)는 null/unverified 여야 합니다.

    python3 scripts/validate_account_optimizer.py --tft-fit --augments "복제 생성" --components bf --json
        보유 증강 + 재료 아이템 선택 시 추천 덱 적합도 가중치를 계산합니다(편집 가중치).

설계 원칙
  · 캐릭터·속성·역할·활력 비용은 저장소 SSOT(characters.json · attributes.json · facts.json · 가이드)만 씁니다.
  · 점수 가중치와 초반/중반/엔드 구분은 NEXA 편집 규칙이며, 게임 확률·승률로 표기하지 않습니다(status=editorial).
  · 증강 이름은 허브 증강 카탈로그에 실제로 존재하는 이름만 참조합니다. 실버 등급 증강은 저장소에 데이터가
    없으므로 core_augments.silver 는 전 덱 빈 배열입니다(지어내지 않음).
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
SP_DIR = ROOT / "data" / "game-data" / "silver-palace"
OPT_PATH = SP_DIR / "account-optimizer.json"
BUILDS_PATH = SP_DIR / "character-builds.json"
EQUIPMENT_GUIDE_PATH = ROOT / "data" / "guides" / "silver-palace-equipment-build-guide.json"
WEAPONS_GUIDE_PATH = ROOT / "data" / "guides" / "silver-palace-weapons-implements-guide.json"
TFT_META_PATH = ROOT / "data" / "tft" / "meta.json"
TFT_HUB_PATH = ROOT / "site" / "extra" / "tft" / "index.html"

# --- 165-A: 캐릭터 육성 빌드 교차 검증 상수 ---
BUILD_FIELDS = ("recommended_relics", "main_stats", "sub_stats", "f2p_weapon", "skill_priority")
BUILD_STATUS_VALUES = ("verified", "partial", "unverified")
FIELD_STATUS_VALUES = ("verified", "unverified")
SKILL_ORDER_VOCAB = ("Skill", "Ultimate", "Basic Attack", "Tactical Assault")
SKILL_KO = {"Skill": "스킬", "Ultimate": "필살기", "Basic Attack": "일반 공격", "Tactical Assault": "기습기"}
MAIN_STAT_SLOTS = ("Head", "Neck", "Secondary Weapon", "Accessory")
SLOT_KO = {"Head": "머리", "Neck": "목", "Secondary Weapon": "보조무기", "Accessory": "장신구"}
PIECE_LEVELS = ("Lv20", "Lv40", "Lv60", "Lv70")
# 저장소 장비 가이드의 한국어 표기 → 로스터 id (가이드가 로스터와 다르게 쓰는 이름만)
GUIDE_KO_ALIAS = {"스킹크": "skink", "틴즐리": "tinsley"}
# 저장소 장비 가이드 한국어 세트 이름 → Prydwen 영문 세트 이름
SET_KO_TO_EN = {
    "엠버스 앤 플레임": "Embers and Flame", "코그스 오브 더 시티": "Cogs of the City",
    "투 서브 앤 프로텍트": "To Serve and Protect", "엘리티즘": "Elitism",
    "퀸즈 디바인 라이트": "Queen's Divine Right", "일루전 오브 라이프": "Illusion of Life",
    "시티 그라임 얼라이언스": "City Grime Alliance", "리테이너스 코드": "Retainer's Code",
    "더 프리-아전트 라이트": "The Pre-Argent Light", "히포크라틱 오스": "Hippocratic Oath",
    "센추리스 오브 위즈덤": "Centuries of Wisdom", "세앙스 위스퍼스": "Séance Whispers",
    "본 위드 어 실버 스푼": "Born With a Silver Spoon", "헤이 잭": "Hey, Jack",
    "사냥꾼과 사냥감": "The Hunter and the Hunted", "플로라 앤 페이트": "Flora and Fate",
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

STAGES = ("early", "mid", "end")
GRADE_KEYS = ("prism", "gold", "silver")
GRADE_KO = {"prism": "프리즘", "gold": "골드", "silver": "실버"}
RESONANCE_WEIGHT_KEYS = ("all_same_4", "three_plus_one", "two", "one")
TFT_HUB_BLOCK_RE = re.compile(r'<script id="tft-data"[^>]*>(.*?)</script>', re.S)

# --- 166-A: TFT 4→5→6→7레벨 빌드업 · 초밥 재료 우선순위 · 오버레이 50KB 검증 상수 ---
BUILDUP_LEVELS = ("4", "5", "6", "7")
BUILDUP_STATUS_VALUES = ("verified", "unverified")
CAROUSEL_STATUS_VALUES = ("verified", "unverified")
CAROUSEL_BASIS_VALUES = ("hub-guide-itemOrder", "deck-item-demand")
# 허브 itemOrder 문구의 짧은 재료 이름 → 허브 components[].k
CAROUSEL_KO_ALIAS = {
    "대검": "bf", "곡궁": "bow", "지팡이": "rod", "눈물": "tear",
    "조끼": "vest", "망토": "cloak", "허리띠": "belt", "장갑": "glove",
}
CAROUSEL_GUIDE_PRIORITY_RE = re.compile(r"재료 우선순위는\s*([^\s.]+)")
OVERLAY_MAX_BYTES = 50 * 1024  # 51,200 bytes — 오버레이 3종 응답 크기 상한(< 50KB)
OVERLAY_GAMES = ("tft", "lol", "silver-palace")
OVERLAY_SCRIPT_PATH = ROOT / "scripts" / "build_overlay_bundle.py"
OVERLAY_GENERATED_DIR = ROOT / "overlay-app" / "api" / "generated"
TFT_DD_SOURCE_RE = "ddragon_{version}.json"


# --------------------------------------------------------------------------- #
# 읽기 유틸
# --------------------------------------------------------------------------- #
def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_optimizer(path: Path = OPT_PATH) -> dict:
    return _load_json(path)


def load_sp_sources(sp_dir: Path = SP_DIR) -> dict:
    return {
        "characters": _load_json(sp_dir / "characters.json"),
        "attributes": _load_json(sp_dir / "attributes.json"),
        "facts": _load_json(sp_dir / "facts.json"),
    }


def load_tft_hub(path: Path = TFT_HUB_PATH) -> dict:
    html = path.read_text(encoding="utf-8")
    m = TFT_HUB_BLOCK_RE.search(html)
    if not m:
        raise ValueError(f"{path} 에서 #tft-data JSON 블록을 찾지 못했습니다")
    return json.loads(m.group(1))


def load_tft_sources(meta_path: Path = TFT_META_PATH, hub_path: Path = TFT_HUB_PATH) -> tuple[dict, dict]:
    return _load_json(meta_path), load_tft_hub(hub_path)


def load_tft_ddragon(meta: dict, sources_dir: Path | None = None) -> dict:
    """meta.ddragon_version 과 같은 판본의 Data Dragon 스냅샷(data/tft/sources/ddragon_*.json)."""
    base = sources_dir or (ROOT / "data" / "tft" / "sources")
    path = base / TFT_DD_SOURCE_RE.format(version=str(meta.get("ddragon_version") or ""))
    if not path.is_file():
        raise FileNotFoundError(f"Data Dragon 스냅샷이 없습니다: {path}")
    return _load_json(path)


# --------------------------------------------------------------------------- #
# 1) 실버 팰리스 계정 최적화 데이터 검증
# --------------------------------------------------------------------------- #
def validate_optimizer_data(data: dict, sources: dict | None = None) -> list[str]:
    """account-optimizer.json 스키마·무결성 검사. 문제가 없으면 빈 리스트."""
    src = sources or load_sp_sources()
    chars = src["characters"]
    attrs = src["attributes"]
    facts = src["facts"]
    roster = chars.get("roster") or []
    guide = chars.get("guide") or {}
    attr_info = attrs.get("info") or {}
    role_order = list(attrs.get("roleOrder") or [])
    problems: list[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    # --- 기본 신원 ---
    need(data.get("schema_version") == "1.0", f"schema_version != 1.0: {data.get('schema_version')!r}")
    need(data.get("game") == "silver-palace", f"game != silver-palace: {data.get('game')!r}")
    need(data.get("status") == "normalized", f"status != normalized: {data.get('status')!r}")
    need(bool(str(data.get("checked_at") or "").strip()), "checked_at 누락")
    need(bool(str(data.get("note") or "").strip()), "note 누락")
    need(isinstance(data.get("sources"), dict) and bool(data.get("sources")), "sources 누락")

    # --- 확정 사실(facts) ---
    df = data.get("facts") or {}
    need(df.get("roster_total") == len(roster), f"facts.roster_total {df.get('roster_total')} != 로스터 {len(roster)}")
    need(df.get("attribute_count") == len(attr_info), f"facts.attribute_count {df.get('attribute_count')} != {len(attr_info)}")
    need(df.get("role_count") == len(role_order), f"facts.role_count {df.get('role_count')} != {len(role_order)}")
    need(df.get("vitality_cap") == facts["vitality"]["cap"], "facts.vitality_cap != facts.json vitality.cap")
    need(df.get("vitality_recovery_minutes") == facts["vitality"]["recovery_minutes"], "facts.vitality_recovery_minutes 불일치")
    need(df.get("free_time_cap") == facts["vitality"]["free_time_cap"], "facts.free_time_cap 불일치")
    need(df.get("gate_vitality_cost") == 30, "facts.gate_vitality_cost 는 30 이어야 함(1.0 입장 화면 표시)")
    need(df.get("case_review_vitality_cost") == 60, "facts.case_review_vitality_cost 는 60 이어야 함")
    need(df.get("case_review_weekly_limit") == 3, "facts.case_review_weekly_limit 는 3 이어야 함")
    need(df.get("case_review_weekly_vitality_budget") == 180, "facts.case_review_weekly_vitality_budget 은 60×3=180")
    need(df.get("hotel_checkin_vitality_cost") == 60, "facts.hotel_checkin_vitality_cost 는 60 이어야 함")
    need(df.get("boss_stun_gauge") == 8000 and df.get("stun_per_break_hit") == 600 and df.get("hits_to_break") == 14,
         "보스 스턴 8,000 · 경직 600 · 14회 값이 attributes.json 과 다름")
    free_count = sum(1 for r in roster if r.get("obtain") == "free")
    need(df.get("free_obtain_count") == free_count, f"facts.free_obtain_count {df.get('free_obtain_count')} != {free_count}")
    need(df.get("starter_pull_guaranteed") == "alf", "facts.starter_pull_guaranteed 는 alf 여야 함")

    # --- 속성·역할 ---
    out_attrs = data.get("attributes") or {}
    need(list(out_attrs) == list(attr_info), "attributes 키/순서가 attributes.json info 와 다름")
    need(data.get("attr_order") == list(attr_info), "attr_order 가 attributes.json info 순서와 다름")
    for key, info in attr_info.items():
        got = out_attrs.get(key) or {}
        need(got.get("ko") == info["ko"] and got.get("lat") == info["lat"] and got.get("color") == info["color"],
             f"attributes.{key} 표기가 attributes.json 과 다름")
        need((got.get("resonance") or {}) == attrs["resonance"][key], f"attributes.{key}.resonance 가 attributes.json 과 다름")
    need(data.get("role_order") == role_order, "role_order 가 attributes.json roleOrder 와 다름")
    roles = data.get("roles") or {}
    need(set(roles) == set(role_order), "roles 키 집합이 roleOrder 와 다름")
    for r in role_order:
        got = roles.get(r) or {}
        need(got.get("label") == attrs["roleLabel"][r], f"roles.{r}.label 불일치")
        need(got.get("squad_label") == attrs["squadRoleKo"][r], f"roles.{r}.squad_label 불일치")
        need(got.get("missing_tip") == attrs["squadRoleMiss"][r], f"roles.{r}.missing_tip 불일치")
        need(got.get("tip") == attrs["roleTip"][r], f"roles.{r}.tip 불일치")

    # --- 캐릭터 정규화 테이블 ---
    out_chars = data.get("characters") or []
    need(len(out_chars) == len(roster) == 20, f"characters 수 {len(out_chars)} != 20")
    ids = [c.get("id") for c in out_chars]
    need(len(ids) == len(set(ids)), "characters id 중복")
    need(ids == [r["id"] for r in roster], "characters id/순서가 characters.json roster 와 다름")
    name_to_id = {r["name"]: r["id"] for r in roster}
    reverse_index: dict[str, list[str]] = {r["id"]: [] for r in roster}
    for r in roster:
        for pname in guide[r["id"]]["partners"]:
            pid = name_to_id.get(pname)
            if pid:
                reverse_index[pid].append(r["id"])
    for got, src_char in zip(out_chars, roster):
        cid = src_char["id"]
        for field in ("name", "en", "rarity", "attr", "role", "roleLabel", "job", "sub", "obtain", "obtainLabel"):
            need(got.get(field) == src_char.get(field), f"characters[{cid}].{field} {got.get(field)!r} != {src_char.get(field)!r}")
        res = attrs["resonance"][src_char["attr"]]
        need(got.get("resonance") == {"attr": src_char["attr"], **res}, f"characters[{cid}].resonance 불일치")
        want_partners = [name_to_id[n] for n in guide[cid]["partners"]]
        need(got.get("guide_partners") == want_partners, f"characters[{cid}].guide_partners 불일치")
        need(got.get("listed_by_guide_count") == len(reverse_index[cid]),
             f"characters[{cid}].listed_by_guide_count {got.get('listed_by_guide_count')} != {len(reverse_index[cid])}")
        f2p = src_char["obtain"] == "free" or cid == "alf"
        need(got.get("f2p_access") is f2p, f"characters[{cid}].f2p_access 불일치")
        need(got.get("starter_guaranteed") is (cid == "alf"), f"characters[{cid}].starter_guaranteed 불일치")
        tags = got.get("synergy_tags") or []
        need(isinstance(tags, list) and len(tags) == len(set(tags)), f"characters[{cid}].synergy_tags 중복/형식 오류")
        for prefix, expect in (("role:", src_char["role"]), ("attr:", src_char["attr"]),
                               ("rarity:", str(src_char["rarity"])), ("obtain:", src_char["obtain"])):
            need(f"{prefix}{expect}" in tags, f"characters[{cid}].synergy_tags 에 {prefix}{expect} 없음")

    # --- 파티 규칙 ---
    pr = data.get("party_rules") or {}
    need(pr.get("size") == 4, "party_rules.size != 4")
    need(pr.get("roles_required") == role_order, "party_rules.roles_required 불일치")
    res_rule = pr.get("resonance") or {}
    need("three_plus_one" in res_rule and bool(res_rule["three_plus_one"].get("definition")),
         "party_rules.resonance.three_plus_one 누락")
    stun = pr.get("stun_cycle") or {}
    need((stun.get("gauge"), stun.get("per_break_hit"), stun.get("hits_to_break")) == (8000, 600, 14),
         "party_rules.stun_cycle 값 불일치")

    # --- 점수 가중치(편집 가중치) ---
    scoring = data.get("scoring") or {}
    need(scoring.get("status") == "editorial", "scoring.status 는 editorial 이어야 함")
    need("편집" in str(scoring.get("note") or ""), "scoring.note 에 편집 가중치 명시 없음")
    w = scoring.get("weights") or {}
    role_cov = w.get("role_covered") or {}
    need(set(role_cov) == set(role_order), "scoring.weights.role_covered 역할 키 불일치")
    for k, v in list(role_cov.items()) + [(k, w.get(k)) for k in (
            "role_balance_bonus", "role_duplicate", "breaker_bonus", "breaker_attr_match",
            "sustain_bonus", "sustain_attr_match", "partner_pair", "guide_trio_complete", "rarity_5", "f2p")]:
        need(isinstance(v, int) and not isinstance(v, bool) and v >= 0, f"scoring.weights.{k} 는 0 이상 정수여야 함")
    resw = w.get("resonance") or {}
    need(set(resw) == set(RESONANCE_WEIGHT_KEYS), "scoring.weights.resonance 키가 부족")
    for k, v in resw.items():
        need(isinstance(v, int) and not isinstance(v, bool) and v >= 0, f"scoring.weights.resonance.{k} 정수 아님")
    need(isinstance(scoring.get("tiebreak"), list) and bool(scoring.get("tiebreak")), "scoring.tiebreak 누락")

    # --- 활력 240 규칙·소모처·3구간 ---
    vit = data.get("vitality") or {}
    need(vit.get("cap") == 240, "vitality.cap != 240")
    need(vit.get("recovery_minutes") == 6, "vitality.recovery_minutes != 6")
    need(vit.get("free_time_cap") == facts["vitality"]["free_time_cap"], "vitality.free_time_cap 불일치")
    rules = vit.get("rules") or []
    need(isinstance(rules, list) and bool(rules), "vitality.rules 누락")
    for i, rule in enumerate(rules):
        need(bool(rule.get("id")) and bool(rule.get("rule")) and bool(rule.get("status")),
             f"vitality.rules[{i}] 필드 누락")
    contents = vit.get("contents") or []
    content_by_id: dict[str, dict] = {}
    for c in contents:
        cid = c.get("id")
        need(bool(cid), "vitality.contents 에 id 없는 항목")
        need(cid not in content_by_id, f"vitality.contents id 중복: {cid}")
        cost = c.get("cost")
        need(isinstance(cost, int) and cost > 0 and cost % 30 == 0,
             f"vitality.contents[{cid}].cost {cost!r} 는 30의 배수여야 함")
        need(bool(c.get("name")) and bool(c.get("status")), f"vitality.contents[{cid}] name/status 누락")
        content_by_id[cid] = c
    for cid, expect in (("implement-gate", 30), ("case-review", 60), ("hotel-checkin", 60),
                        ("combat-training", 30), ("gold-farming", 30), ("potential-search", 30),
                        ("method-practice", 30)):
        need(cid in content_by_id, f"vitality.contents 에 {cid} 없음")
        if cid in content_by_id:
            need(content_by_id[cid]["cost"] == expect, f"vitality.contents[{cid}].cost != {expect}")
    stages = vit.get("stages") or {}
    need(set(stages) == set(STAGES), f"vitality.stages 키가 {sorted(STAGES)} 와 다름")
    for stage_key in STAGES:
        st = stages.get(stage_key) or {}
        need(bool(st.get("label")) and bool(st.get("goal")), f"vitality.stages.{stage_key} label/goal 누락")
        route = st.get("route") or []
        need(isinstance(route, list) and bool(route), f"vitality.stages.{stage_key}.route 누락")
        seen_cids: set[str] = set()
        running = 0
        for i, entry in enumerate(route):
            cid = entry.get("content_id")
            need(cid in content_by_id, f"vitality.stages.{stage_key}.route[{i}] 모르는 content_id {cid!r}")
            need(cid not in seen_cids, f"vitality.stages.{stage_key}.route[{i}] content_id 중복 {cid!r}")
            seen_cids.add(cid)
            count = entry.get("count")
            need(isinstance(count, int) and count >= 1, f"vitality.stages.{stage_key}.route[{i}].count 형식 오류")
            if cid in content_by_id and isinstance(count, int):
                running += content_by_id[cid]["cost"] * count
                need(running <= 240, f"vitality.stages.{stage_key} 누적 활력 {running} > 240")
        need(running == 240, f"vitality.stages.{stage_key} 합계 {running} != 240")
        need(isinstance(st.get("tips"), list) and st["tips"], f"vitality.stages.{stage_key}.tips 누락")
        need(isinstance(st.get("alternatives"), list), f"vitality.stages.{stage_key}.alternatives 누락")

    need(isinstance(data.get("unverified"), list) and bool(data.get("unverified")), "unverified 목록 누락")
    return problems


# --------------------------------------------------------------------------- #
# 2) 실버 팰리스 결정론적 추천 엔진
# --------------------------------------------------------------------------- #
def _parse_tokens(raw: str | Iterable[str] | None) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [t for t in re.split(r"[\s,]+", raw.strip()) if t]
    out: list[str] = []
    for item in raw:
        out.extend(t for t in re.split(r"[\s,]+", str(item).strip()) if t)
    return out


def _parse_augment_tokens(raw: str | Iterable[str] | None) -> list[str]:
    """증강 이름은 공백을 포함한다('복제 생성') — 쉼표·줄바꿈·슬래시로만 구분한다."""
    if raw is None:
        return []
    if isinstance(raw, str):
        return [t.strip() for t in re.split(r"[,;\n/]+", raw) if t.strip()]
    out: list[str] = []
    for item in raw:
        out.extend(t.strip() for t in re.split(r"[,;\n/]+", str(item)) if t.strip())
    return out


def normalize_owned(owned_raw: str | Iterable[str] | None, data: dict) -> tuple[list[str], list[str], list[str]]:
    """보유 ID 문자열을 정규화 — 유효 ID(로스터 순서), 알 수 없는 ID, 중복 ID."""
    valid_ids = [c["id"] for c in data["characters"]]
    valid_set = set(valid_ids)
    tokens = [t.strip().lower() for t in _parse_tokens(owned_raw)]
    chosen: set[str] = set()
    unknown: list[str] = []
    duplicates: list[str] = []
    for tok in tokens:
        if not tok:
            continue
        if tok not in valid_set:
            if tok not in unknown:
                unknown.append(tok)
            continue
        if tok in chosen:
            if tok not in duplicates:
                duplicates.append(tok)
            continue
        chosen.add(tok)
    ordered = [cid for cid in valid_ids if cid in chosen]
    return ordered, unknown, duplicates


def _char_map(data: dict) -> dict[str, dict]:
    return {c["id"]: c for c in data["characters"]}


def score_party(member_ids: Iterable[str], data: dict) -> dict:
    """4인 파티 편집 점수(편집 가중치) — 역할·3+1 공명·격파·생존·시너지·희귀도·무과금 접근성."""
    chars = _char_map(data)
    ids = list(member_ids)
    members = [chars[i] for i in ids]
    role_order = data["role_order"]
    attr_order = data["attr_order"]
    w = data["scoring"]["weights"]
    roles_meta = data["roles"]
    attrs_meta = data["attributes"]

    role_counts = {r: 0 for r in role_order}
    for m in members:
        role_counts[m["role"]] = role_counts.get(m["role"], 0) + 1

    role_score = sum(w["role_covered"][r] for r in role_order if role_counts[r] >= 1)
    if all(role_counts[r] >= 1 for r in role_order):
        role_score += w["role_balance_bonus"]
    role_score += sum(w["role_duplicate"] * max(0, n - 1) for n in role_counts.values())

    attr_counts: dict[str, int] = {}
    for m in members:
        attr_counts[m["attr"]] = attr_counts.get(m["attr"], 0) + 1
    top_attr = sorted(attr_counts, key=lambda a: (-attr_counts[a], attr_order.index(a)))[0]
    top_n = attr_counts[top_attr]
    if top_n == 4:
        pattern = "all_same_4"
    elif top_n == 3:
        pattern = "three_plus_one"
    elif top_n == 2:
        pattern = "two"
    else:
        pattern = "one"
    resonance_score = w["resonance"][pattern]
    res_meta = attrs_meta[top_attr]["resonance"]

    breakers = [m for m in members if m["role"] == "breaker"]
    breaker_attr_match = any(m["attr"] == top_attr for m in breakers)
    breaker_score = (w["breaker_bonus"] if breakers else 0) + (w["breaker_attr_match"] if breakers and breaker_attr_match else 0)

    sustains = [m for m in members if m["role"] == "sustain"]
    sustain_attr_match = any(m["attr"] == top_attr for m in sustains)
    sustain_score = (w["sustain_bonus"] if sustains else 0) + (w["sustain_attr_match"] if sustains and sustain_attr_match else 0)

    pair_set = set(ids)
    pairs: list[tuple[str, str]] = []
    for a, b in itertools.combinations(members, 2):
        if b["id"] in a["guide_partners"] or a["id"] in b["guide_partners"]:
            pairs.append(tuple(sorted((a["id"], b["id"]))))
    trios = [m["id"] for m in members if set(m["guide_partners"]) <= pair_set]
    synergy_score = len(pairs) * w["partner_pair"] + len(trios) * w["guide_trio_complete"]

    rarity_score = sum(w["rarity_5"] for m in members if m["rarity"] == 5)
    access_score = sum(w["f2p"] for m in members if m["f2p_access"])

    missing_roles = [r for r in role_order if role_counts[r] == 0]
    total = role_score + resonance_score + breaker_score + sustain_score + synergy_score + rarity_score + access_score

    return {
        "member_ids": ids,
        "members": [
            {
                "id": m["id"], "name": m["name"], "rarity": m["rarity"], "attr": m["attr"],
                "attr_ko": attrs_meta[m["attr"]]["ko"], "role": m["role"],
                "role_ko": roles_meta[m["role"]]["squad_label"], "obtain": m["obtain"],
                "f2p_access": m["f2p_access"],
            }
            for m in members
        ],
        "role_counts": role_counts,
        "resonance": {
            "attr": top_attr, "attr_ko": attrs_meta[top_attr]["ko"], "count": top_n,
            "pattern": pattern, "name": res_meta["name"], "effect": res_meta["effect"],
        },
        "breaker": {"present": bool(breakers), "count": len(breakers), "attr_match": breaker_attr_match},
        "sustain": {"present": bool(sustains), "count": len(sustains), "attr_match": sustain_attr_match},
        "partner_pairs": [list(p) for p in pairs],
        "guide_trios": trios,
        "missing_roles": missing_roles,
        "score": {
            "role_score": role_score,
            "resonance_score": resonance_score,
            "breaker_score": breaker_score,
            "sustain_score": sustain_score,
            "synergy_score": synergy_score,
            "rarity_score": rarity_score,
            "access_score": access_score,
            "total_score": total,
        },
    }


def _substitute_candidates(missing_role: str, party_ids: set[str], data: dict, top_attr: str) -> list[dict]:
    roster = data["characters"]
    pool = [c for c in roster if c["role"] == missing_role and c["id"] not in party_ids]
    ranked = sorted(
        pool,
        key=lambda c: (
            0 if c["obtain"] == "free" else (1 if c["starter_guaranteed"] else (2 if c["obtain"] == "banner" else 3)),
            0 if c["attr"] == top_attr else 1,
            roster.index(c),
        ),
    )
    return ranked[:2]


def _missing_role_tip(missing_roles: list[str], party_ids: set[str], top_attr: str, data: dict) -> str:
    roles_meta = data["roles"]
    attrs_meta = data["attributes"]
    if not missing_roles:
        labels = "·".join(roles_meta[r]["squad_label"] for r in data["role_order"])
        return f"4역할({labels}) 모두 충족 — 지금 구성 그대로 역할 자리가 갖춰집니다."
    parts: list[str] = []
    for r in missing_roles:
        cands = _substitute_candidates(r, party_ids, data, top_attr)
        cand_txt = " / ".join(
            f"{c['name']}({attrs_meta[c['attr']]['ko']} {c['rarity']}★·{c['obtainLabel']})" for c in cands
        ) or "같은 역할 후보 없음"
        parts.append(f"{roles_meta[r]['squad_label']} 자리 비었음 — {roles_meta[r]['missing_tip']} 보충 후보: {cand_txt}")
    return " ".join(parts)


def recommend_parties(owned_raw: str | Iterable[str] | None, data: dict, limit: int = 3) -> dict:
    """보유 캐릭터 ID → 최적 4인 파티 TOP limit (결정론적 정렬)."""
    valid, unknown, duplicates = normalize_owned(owned_raw, data)
    chars = _char_map(data)
    warnings: list[str] = []
    if unknown:
        warnings.append(f"알 수 없는 캐릭터 ID {len(unknown)}개는 무시했습니다: {', '.join(unknown)}")
    if duplicates:
        warnings.append(f"중복 ID {len(duplicates)}개는 한 번만 반영했습니다: {', '.join(duplicates)}")

    if len(valid) < 4:
        roster = data["characters"]
        free_owned = {c["id"] for c in roster if c["f2p_access"]} & set(valid)
        fill = [c for c in roster if c["id"] not in valid and c["f2p_access"] and c["obtain"] != "soon"][: max(0, 4 - len(valid))]
        fill_txt = ", ".join(f"{c['name']}({c['id']}·{data['attributes'][c['attr']]['ko']} {data['roles'][c['role']]['squad_label']}·{c['obtainLabel']})" for c in fill)
        message = (
            f"보유 캐릭터가 {len(valid)}명으로 4인 파티에 부족합니다 — 무료 확보 후보로 {4 - len(valid)}명을 먼저 채우세요: {fill_txt}"
            if fill else f"보유 캐릭터가 {len(valid)}명으로 4인 파티에 부족합니다."
        )
        return {
            "owned": valid, "owned_count": len(valid), "unknown_ids": unknown, "duplicate_ids": duplicates,
            "warnings": warnings, "combination_count": 0, "parties": [],
            "message": message, "fill_candidate_ids": [c["id"] for c in fill],
        }

    combos = list(itertools.combinations(valid, 4))
    scored = [score_party(list(c), data) for c in combos]
    scored.sort(key=lambda p: (
        -p["score"]["total_score"], -p["score"]["role_score"], -p["score"]["resonance_score"],
        -p["score"]["rarity_score"], -p["score"]["access_score"], tuple(sorted(p["member_ids"])),
    ))
    parties = []
    for rank, p in enumerate(scored[:limit], start=1):
        item = dict(p)
        item["rank"] = rank
        item["missing_role_tip"] = _missing_role_tip(p["missing_roles"], set(p["member_ids"]), p["resonance"]["attr"], data)
        parties.append(item)
    return {
        "owned": valid, "owned_count": len(valid), "unknown_ids": unknown, "duplicate_ids": duplicates,
        "warnings": warnings, "combination_count": len(combos), "parties": parties,
        "message": ("가능한 4인 조합 중 상위 TOP 3 입니다." if len(scored) > limit else
                    f"가능한 4인 조합 {len(scored)}개 전체를 점수순으로 정렬했습니다."),
    }


def build_vitality_route(data: dict, stage: str = "early", available: int | None = None) -> dict:
    """구간별 오늘 활력 240 소모 루트. available 을 주면 그 값 이하로 우선순위대로 잘라 씁니다."""
    stages = data["vitality"]["stages"]
    if stage not in stages:
        raise ValueError(f"모르는 stage: {stage!r} (허용 {STAGES})")
    cap = data["vitality"]["cap"]
    avail = cap if available is None else int(available)
    if avail < 0 or avail > cap:
        raise ValueError(f"활력은 0~{cap} 사이 정수여야 합니다: {available!r}")
    contents = {c["id"]: c for c in data["vitality"]["contents"]}
    st = stages[stage]
    items: list[dict] = []
    spent = 0
    for entry in st["route"]:
        cid = entry["content_id"]
        c = contents[cid]
        take = 0
        for _ in range(int(entry["count"])):
            if spent + c["cost"] <= avail:
                spent += c["cost"]
                take += 1
            else:
                break
        if take:
            items.append({
                "order": len(items) + 1,
                "content_id": cid,
                "name": c["name"],
                "cost": c["cost"],
                "count": take,
                "subtotal": c["cost"] * take,
                "drops": c.get("drops", ""),
                "note": entry.get("note", ""),
            })
    required = data["facts"]["daily_100_steps_vitality_spend"]
    return {
        "stage": stage,
        "stage_label": st["label"],
        "goal": st["goal"],
        "cap": cap,
        "available": avail,
        "items": items,
        "total_cost": spent,
        "remaining": avail - spent,
        "daily_100_steps": {"required_vitality_spend": required, "spent": spent, "satisfied": spent >= required},
        "tips": list(st.get("tips") or []),
        "alternatives": list(st.get("alternatives") or []),
    }


# --------------------------------------------------------------------------- #
# 3) TFT 증강 + 재료 아이템 복합 피벗 매핑 검증·적합도 계산
# --------------------------------------------------------------------------- #
def validate_tft_pivot(meta: dict, hub: dict) -> list[str]:
    """data/tft/meta.json aug_tags/core_augments/aug_pivot 참조 무결성. 문제가 없으면 빈 리스트."""
    problems: list[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    catalog = hub.get("augments") or []
    comps = hub.get("components") or []
    items = hub.get("items") or []
    aug_grade = {a["n"]: a.get("g") for a in catalog}
    catalog_names = [a["n"] for a in catalog]
    comp_keys = [c["k"] for c in comps]
    item_names = {i["n"] for i in items}

    need(len(catalog_names) == 20 and len(set(catalog_names)) == 20, f"허브 증강 카탈로그가 20종 고유가 아님: {len(catalog_names)}")
    need(len(comp_keys) == 8 and len(set(comp_keys)) == 8, f"허브 재료가 8종 고유가 아님: {len(comp_keys)}")
    need(all(aug_grade[n] in ("골드", "프리즘") for n in catalog_names),
         "허브 증강 카탈로그에 골드·프리즘 외 등급이 섞여 있음 — 실버 처리 규칙 재검토 필요")

    pivot = meta.get("aug_pivot")
    need(isinstance(pivot, dict), "meta.aug_pivot 누락")
    if not isinstance(pivot, dict):
        return problems
    need(pivot.get("schema_version") == "1.0", "aug_pivot.schema_version != 1.0")
    need(pivot.get("status") == "editorial", "aug_pivot.status 는 editorial 이어야 함")
    need("실버" in str(pivot.get("note") or ""), "aug_pivot.note 에 실버 등급 미보유 설명 없음")
    vocab = pivot.get("tag_vocabulary") or {}
    need(isinstance(vocab, dict) and bool(vocab), "aug_pivot.tag_vocabulary 누락")
    need(all(isinstance(k, str) and k and isinstance(v, str) and v for k, v in vocab.items()),
         "aug_pivot.tag_vocabulary 항목 형식 오류")

    need(pivot.get("grade_status") == {"prism": "catalog", "gold": "catalog", "silver": "not_in_catalog"},
         "aug_pivot.grade_status 불일치")
    need(pivot.get("grades") == {"prism": "프리즘", "gold": "골드", "silver": "실버"},
         "aug_pivot.grades 불일치")

    aug_tags_map = pivot.get("augment_tags") or {}
    need(set(aug_tags_map) == set(catalog_names),
         f"aug_pivot.augment_tags 키가 허브 증강 20종과 다름(누락 {sorted(set(catalog_names) - set(aug_tags_map))}, 초과 {sorted(set(aug_tags_map) - set(catalog_names))})")
    for name, tags in aug_tags_map.items():
        need(isinstance(tags, list) and bool(tags) and len(tags) == len(set(tags)),
             f"aug_pivot.augment_tags[{name}] 형식/중복 오류")
        for t in tags or []:
            need(t in vocab, f"aug_pivot.augment_tags[{name}] 모르는 태그 {t!r}")

    comp_tags = pivot.get("component_tags") or {}
    need(set(comp_tags) == set(comp_keys),
         f"aug_pivot.component_tags 키가 허브 재료 8종과 다름: {sorted(set(comp_tags) ^ set(comp_keys))}")
    for ck, tags in comp_tags.items():
        need(isinstance(tags, list) and bool(tags) and len(tags) == len(set(tags)),
             f"aug_pivot.component_tags[{ck}] 형식/중복 오류")
        for t in tags or []:
            need(t in vocab, f"aug_pivot.component_tags[{ck}] 모르는 태그 {t!r}")
    labels = pivot.get("component_labels") or {}
    hub_labels = {c["k"]: c["n"] for c in comps}
    need(labels == hub_labels, "aug_pivot.component_labels 가 허브 재료 이름과 다름")

    weights = pivot.get("weights") or {}
    for key in ("core_augment", "tag_match", "tag_match_cap", "universal", "component_item",
                "component_item_cap", "component_tag"):
        v = weights.get(key)
        need(isinstance(v, int) and not isinstance(v, bool) and v >= 0, f"aug_pivot.weights.{key} 정수 아님")
    tier_w = weights.get("deck_tier") or {}
    need(set(tier_w) == {"S", "A"} and all(isinstance(v, int) and v >= 0 for v in tier_w.values()),
         "aug_pivot.weights.deck_tier 는 S/A 정수 매핑이어야 함")

    decks = meta.get("decks") or []
    deck_ids = [d.get("id") for d in decks]
    need(len(decks) == 11 and len(set(deck_ids)) == 11, f"meta.decks 가 11개 고유가 아님: {len(decks)}")
    evidence = pivot.get("core_evidence") or {}
    need(set(evidence) == set(deck_ids), "aug_pivot.core_evidence 덱 키 집합 불일치")

    for d in decks:
        did = d.get("id")
        tags = d.get("aug_tags")
        need(isinstance(tags, list) and bool(tags), f"{did}.aug_tags 누락/빈 배열")
        if isinstance(tags, list):
            need(len(tags) == len(set(tags)), f"{did}.aug_tags 중복")
            for t in tags:
                need(t in vocab, f"{did}.aug_tags 모르는 태그 {t!r}")
        core = d.get("core_augments")
        need(isinstance(core, dict) and set(core) == set(GRADE_KEYS), f"{did}.core_augments 키가 {GRADE_KEYS} 와 다름")
        if not isinstance(core, dict):
            continue
        core_names: list[str] = []
        for g in GRADE_KEYS:
            names = core.get(g)
            need(isinstance(names, list) and 0 <= len(names) <= 2, f"{did}.core_augments.{g} 는 0~2개 배열이어야 함")
            if not isinstance(names, list):
                continue
            need(len(names) == len(set(names)), f"{did}.core_augments.{g} 중복")
            for n in names:
                need(n in aug_grade, f"{did}.core_augments.{g} '{n}' 은 허브 증강 카탈로그에 없는 증강")
                if n in aug_grade:
                    need(aug_grade[n] == GRADE_KO[g], f"{did}.core_augments.{g} '{n}' 등급 불일치(허브 {aug_grade[n]})")
                    core_names.append(n)
            if g == "silver":
                need(not names, f"{did}.core_augments.silver 는 비어 있어야 함(허브에 실버 증강 데이터 없음): {names}")
        for g in ("prism", "gold"):
            need(isinstance(core.get(g), list) and 1 <= len(core.get(g)) <= 2, f"{did}.core_augments.{g} 는 1~2개여야 함")
        expected_tags = sorted({t for n in core_names for t in aug_tags_map.get(n, [])})
        if isinstance(tags, list):
            need(sorted(tags) == expected_tags, f"{did}.aug_tags {sorted(tags)} != core_augments 태그 합집합 {expected_tags}")
        ev = evidence.get(did) or {}
        need(isinstance(ev, dict) and set(ev) == set(core_names), f"aug_pivot.core_evidence[{did}] 키가 core_augments 와 다름")
        for n in core_names:
            need(bool(str(ev.get(n) or "").strip()), f"aug_pivot.core_evidence[{did}][{n}] 근거 누락")
        for u in d.get("units") or []:
            for it in u.get("items") or []:
                need(it in item_names, f"{did} 유닛 '{u.get('name')}' 아이템 '{it}' 이 허브 items 36종에 없음")

    unv = ((meta.get("audit") or {}).get("unverified") or [])
    need(any("core_augments" in u and "실버" in u for u in unv), "audit.unverified 에 core_augments 실버 미보유 기록 없음")
    need(any("aug_pivot.weights" in u and "편집" in u for u in unv), "audit.unverified 에 aug_pivot.weights 편집 가중치 기록 없음")
    return problems


def _item_component_demand(hub: dict, decks: list[dict]) -> dict[str, dict[str, int]]:
    """덱별 유닛 아이템이 쓰는 재료 개수 — 허브 items(a,b) 기준."""
    recipes = {i["n"]: (i.get("a"), i.get("b")) for i in hub.get("items") or []}
    out: dict[str, dict[str, int]] = {}
    for d in decks:
        counts: dict[str, int] = {}
        for u in d.get("units") or []:
            for it in u.get("items") or []:
                pair = recipes.get(it)
                if not pair:
                    continue
                for comp in pair:
                    if comp:
                        counts[comp] = counts.get(comp, 0) + 1
        out[d["id"]] = counts
    return out


def score_tft_pivot(meta: dict, hub: dict, augments: str | Iterable[str] | None = None,
                    components: str | Iterable[str] | None = None) -> dict:
    """보유 증강 + 재료 아이템 → 11개 덱 적합도 가중치(편집 가중치, 결정론적 정렬)."""
    pivot = meta["aug_pivot"]
    w = pivot["weights"]
    aug_tags_map = pivot["augment_tags"]
    comp_tags = pivot["component_tags"]
    catalog = {a["n"]: a for a in hub["augments"]}
    comp_names = {c["k"]: c["n"] for c in hub["components"]}

    aug_input = _parse_augment_tokens(augments)
    comp_input = [t.lower() for t in _parse_tokens(components)]
    valid_augs: list[str] = []
    unknown_augs: list[str] = []
    for a in aug_input:
        if a in catalog:
            if a not in valid_augs:
                valid_augs.append(a)
        elif a not in unknown_augs:
            unknown_augs.append(a)
    valid_comps: list[str] = []
    unknown_comps: list[str] = []
    for c in comp_input:
        if c in comp_names:
            if c not in valid_comps:
                valid_comps.append(c)
        elif c not in unknown_comps:
            unknown_comps.append(c)
    # 입력 순서와 무관한 결정론 출력 — 허브 카탈로그 순서로 정렬
    valid_augs = [n for n in catalog if n in set(valid_augs)]
    valid_comps = [c["k"] for c in hub["components"] if c["k"] in set(valid_comps)]

    demand = _item_component_demand(hub, meta["decks"])
    ranked: list[dict] = []
    for idx, d in enumerate(meta["decks"]):
        did = d["id"]
        deck_tags = set(d.get("aug_tags") or [])
        core_names = {n for g in GRADE_KEYS for n in (d.get("core_augments") or {}).get(g) or []}
        breakdown = {"augment_score": 0, "component_score": 0, "tier_score": 0}
        reasons: list[dict] = []
        for a in valid_augs:
            tags = set(aug_tags_map.get(a) or [])
            if a in core_names:
                breakdown["augment_score"] += w["core_augment"]
                reasons.append({"type": "core_augment", "augment": a, "points": w["core_augment"]})
                continue
            shared = tags & deck_tags - {"universal"}
            pts = 0
            if shared:
                hit = min(len(shared), w["tag_match_cap"])
                pts += w["tag_match"] * hit
                reasons.append({"type": "augment_tag", "augment": a, "tags": sorted(shared), "points": w["tag_match"] * hit})
            if "universal" in tags:
                pts += w["universal"]
                reasons.append({"type": "universal_augment", "augment": a, "points": w["universal"]})
            breakdown["augment_score"] += pts
        for c in valid_comps:
            count = int(demand.get(did, {}).get(c, 0))
            if count > 0:
                hit = min(count, w["component_item_cap"])
                pts = w["component_item"] * hit
                breakdown["component_score"] += pts
                reasons.append({"type": "component_item", "component": c, "hits": count, "points": pts})
            shared = set(comp_tags.get(c) or []) & (deck_tags - {"universal"})
            if shared:
                pts = w["component_tag"]
                breakdown["component_score"] += pts
                reasons.append({"type": "component_tag", "component": c, "tags": sorted(shared), "points": pts})
        tier_pts = int((w.get("deck_tier") or {}).get(d.get("tier"), 0))
        breakdown["tier_score"] = tier_pts
        total = breakdown["augment_score"] + breakdown["component_score"] + tier_pts
        ranked.append({
            "deck_id": did, "deck_name": d.get("name"), "tier": d.get("tier"),
            "total": total, "breakdown": breakdown, "reasons": reasons, "_idx": idx,
        })
    ranked.sort(key=lambda x: (-x["total"], x["_idx"]))
    for i, row in enumerate(ranked, start=1):
        row["rank"] = i
        row.pop("_idx", None)
    return {
        "augments": valid_augs,
        "components": valid_comps,
        "unknown_augments": unknown_augs,
        "unknown_components": unknown_comps,
        "weights": w,
        "ranked": ranked,
    }


# --------------------------------------------------------------------------- #
# 166-A: TFT 4→5→6→7레벨 빌드업 · 초밥(carousel) 재료 우선순위 · 오버레이 50KB 검증
# --------------------------------------------------------------------------- #
def _deck_carousel_demand_order(deck: dict, hub: dict) -> list[str]:
    """덱 최종 아이템의 재료 수요 내림차순(동률 허브 components 순) → 허브 components[].s 아이콘 ID 배열."""
    comps = hub.get("components") or []
    icon = {c["k"]: c.get("s") for c in comps}
    order = [c["k"] for c in comps]
    recipes = {i["n"]: (i.get("a"), i.get("b")) for i in hub.get("items") or []}
    counts: dict[str, int] = {}
    for u in deck.get("units") or []:
        for it in u.get("items") or []:
            pair = recipes.get(it)
            if not pair:
                continue
            for comp in pair:
                if comp:
                    counts[comp] = counts.get(comp, 0) + 1
    ranked = sorted((c for c in counts if counts[c] > 0), key=lambda c: (-counts[c], order.index(c)))
    return [icon[c] for c in ranked]


def _deck_carousel_guide_order(deck: dict, hub: dict) -> list[str] | None:
    """허브 덱 상세 itemOrder 문구의 '재료 우선순위는 A>B>C>D' → 허브 components[].s 아이콘 ID 배열(없으면 None)."""
    html = TFT_HUB_PATH.read_text(encoding="utf-8")
    m = TFT_HUB_BLOCK_RE.search(html)
    if not m:
        return None
    hub_decks = {d.get("id"): d for d in json.loads(m.group(1)).get("decks") or []}
    text = str((hub_decks.get(deck.get("id")) or {}).get("itemOrder") or "")
    hit = CAROUSEL_GUIDE_PRIORITY_RE.search(text)
    if not hit:
        return None
    icon = {c["k"]: c.get("s") for c in hub.get("components") or []}
    out: list[str] = []
    for token in hit.group(1).split(">"):
        key = CAROUSEL_KO_ALIAS.get(token)
        if not key or key not in icon:
            return None
        out.append(icon[key])
    return out


def validate_tft_buildup(meta: dict, hub: dict, dd: dict | None = None) -> list[str]:
    """166-A: 덱별 buildup_levels(4~7) · carousel_priority 참조·형식·정합 검증. 문제가 없으면 빈 리스트.

    · 유닛 ID 는 Data Dragon tft-champion id(ddragon_16.24.1.json tft_champions[].id)만 허용합니다.
    · 재료 아이콘 ID 는 허브 #tft-data components[].s 만 허용합니다.
    · status 는 verified/unverified 이며, 표본 200판 기준(buildup.sample_threshold)과 증거가 일치해야 합니다.
    """
    problems: list[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    if dd is None:
        try:
            dd = load_tft_ddragon(meta)
        except (OSError, ValueError) as exc:
            return [f"Data Dragon 스냅샷을 읽지 못해 빌드업을 검증할 수 없음: {exc}"]

    dd_ids = {str(v.get("id")) for v in (dd.get("tft_champions") or {}).values() if v.get("id")}
    need(len(dd_ids) >= 90, f"Data Dragon tft_champions 유닛 ID 가 너무 적음: {len(dd_ids)}")
    comps = hub.get("components") or []
    comp_icons = {str(c.get("s")) for c in comps if c.get("s")}
    need(len(comp_icons) == 8, f"허브 재료 아이콘 ID 가 8종 고유가 아님: {sorted(comp_icons)}")

    block = meta.get("buildup")
    need(isinstance(block, dict), "meta.buildup 누락")
    if not isinstance(block, dict):
        return problems
    need(block.get("schema_version") == "1.0", "buildup.schema_version != 1.0")
    threshold = block.get("sample_threshold")
    need(isinstance(threshold, int) and not isinstance(threshold, bool) and threshold > 0,
         f"buildup.sample_threshold 는 양의 정수여야 함: {threshold!r}")
    vocab = block.get("status_vocabulary") or {}
    need(set(vocab) == set(BUILDUP_STATUS_VALUES) and all(str(v).strip() for v in vocab.values()),
         "buildup.status_vocabulary 는 verified/unverified 설명을 모두 가져야 함")
    basis_vocab = block.get("carousel_basis") or {}
    need(set(basis_vocab) == set(CAROUSEL_BASIS_VALUES),
         f"buildup.carousel_basis 키가 {CAROUSEL_BASIS_VALUES} 와 다름")
    src = block.get("source") or {}
    need(src.get("provider") == "op.gg", "buildup.source.provider 는 op.gg 여야 함")
    need(str(src.get("url_template") or "").startswith("https://op.gg/ko/tft/"), "buildup.source.url_template 오류")
    need(src.get("patch_version") == "19.2b" and src.get("region") == "global" and src.get("tier") == "ALL",
         "buildup.source 기준(패치 19.2b · global · ALL) 불일치")
    need(DATE_RE.match(str(src.get("fetched_at") or "")) is not None, "buildup.source.fetched_at 날짜 형식 오류")

    decks = meta.get("decks") or []
    need(len(decks) == 11, f"meta.decks 가 11개가 아님: {len(decks)}")
    ver_levels = unv_levels = car_ver = car_unv = dropped_total = remapped_total = 0
    for d in decks:
        did = d.get("id")
        levels = d.get("buildup_levels")
        need(isinstance(levels, dict) and set(levels) == set(BUILDUP_LEVELS),
             f"{did}.buildup_levels 키가 {list(BUILDUP_LEVELS)} 와 다름")
        status = d.get("buildup_status")
        need(isinstance(status, dict) and set(status) == set(BUILDUP_LEVELS),
             f"{did}.buildup_status 키가 {list(BUILDUP_LEVELS)} 와 다름")
        ev = d.get("buildup_evidence")
        need(isinstance(ev, dict), f"{did}.buildup_evidence 누락")
        ev_levels = (ev or {}).get("levels") if isinstance(ev, dict) else None
        if isinstance(ev, dict):
            need(ev.get("provider") == "op.gg", f"{did}.buildup_evidence.provider 는 op.gg 여야 함")
            need(str(ev.get("url") or "").startswith("https://op.gg/ko/tft/meta-trends/comps/"),
                 f"{did}.buildup_evidence.url 오류")
            need(bool(str(ev.get("opgg_comp_name") or "").strip()), f"{did}.buildup_evidence.opgg_comp_name 누락")
            stats_src = d.get("stats_source") or {}
            need(ev.get("opgg_comp_id") == stats_src.get("comp_id"),
                 f"{did}.buildup_evidence.opgg_comp_id 가 stats_source.comp_id 와 다름")
            need(isinstance(ev.get("dropped_units"), list) and isinstance(ev.get("remapped_units"), list),
                 f"{did}.buildup_evidence.dropped_units/remapped_units 는 배열이어야 함")
            dropped_total += len(ev.get("dropped_units") or [])
            remapped_total += len(ev.get("remapped_units") or [])
            for item in ev.get("remapped_units") or []:
                need(isinstance(item, dict) and item.get("to") in dd_ids,
                     f"{did}.buildup_evidence.remapped_units.to 가 Data Dragon 유닛 ID 가 아님: {item!r}")
        if not (isinstance(levels, dict) and isinstance(status, dict)):
            continue
        for lv in BUILDUP_LEVELS:
            units = levels.get(lv)
            need(isinstance(units, list) and bool(units), f"{did}.buildup_levels[{lv}] 누락/빈 배열")
            st = status.get(lv)
            need(st in BUILDUP_STATUS_VALUES, f"{did}.buildup_status[{lv}] 값 오류: {st!r}")
            if not isinstance(units, list):
                continue
            need(len(units) == int(lv), f"{did}.buildup_levels[{lv}] 는 {lv}명이어야 함: {len(units)}명")
            need(len(units) == len(set(units)), f"{did}.buildup_levels[{lv}] 중복 유닛 ID")
            for uid in units:
                need(isinstance(uid, str) and uid in dd_ids,
                     f"{did}.buildup_levels[{lv}] '{uid}' 는 Data Dragon tft-champions 에 없는 유닛 ID")
            sample = ((ev_levels or {}).get(lv) if isinstance(ev_levels, dict) else None) or {}
            play = sample.get("play") if isinstance(sample, dict) else None
            need(isinstance(play, int) and not isinstance(play, bool) and play >= 0,
                 f"{did}.buildup_evidence.levels[{lv}].play 누락")
            if isinstance(play, int) and isinstance(threshold, int) and st in BUILDUP_STATUS_VALUES:
                expected = "verified" if play >= threshold else "unverified"
                need(st == expected,
                     f"{did}.buildup_status[{lv}]={st} 가 표본 {play}판(기준 {threshold})과 불일치(기대 {expected})")
            if st == "verified":
                ver_levels += 1
            elif st == "unverified":
                unv_levels += 1

        car = d.get("carousel_priority")
        car_st = d.get("carousel_status")
        car_basis = d.get("carousel_basis")
        need(isinstance(car, list) and bool(car), f"{did}.carousel_priority 누락/빈 배열")
        need(car_st in CAROUSEL_STATUS_VALUES, f"{did}.carousel_status 값 오류: {car_st!r}")
        need(car_basis in CAROUSEL_BASIS_VALUES, f"{did}.carousel_basis 값 오류: {car_basis!r}")
        if isinstance(car, list):
            need(len(car) == len(set(car)), f"{did}.carousel_priority 중복")
            need(len(car) <= 8, f"{did}.carousel_priority 8종 초과")
            for icon_id in car:
                need(isinstance(icon_id, str) and icon_id in comp_icons,
                     f"{did}.carousel_priority '{icon_id}' 는 허브 components[].s 아이콘 ID 가 아님")
        guide_order = _deck_carousel_guide_order(d, hub)
        if guide_order is not None:
            need(car_basis == "hub-guide-itemOrder" and car_st == "verified",
                 f"{did}: 허브 itemOrder 에 재료 우선순위가 있으므로 basis=hub-guide-itemOrder · status=verified 여야 함")
            need(car == guide_order, f"{did}.carousel_priority 가 허브 itemOrder 문구 순서 {guide_order} 와 다름")
        elif car_basis == "hub-guide-itemOrder":
            need(False, f"{did}: 허브 itemOrder 에 재료 우선순위 문구가 없는데 basis=hub-guide-itemOrder")
        if car_basis == "deck-item-demand":
            need(car_st == "unverified", f"{did}: deck-item-demand 유도 우선순위는 status=unverified 여야 함")
            need(car == _deck_carousel_demand_order(d, hub),
                 f"{did}.carousel_priority 가 최종 아이템 재료 수요 순서와 다름")
        if car_st == "verified":
            car_ver += 1
        elif car_st == "unverified":
            car_unv += 1

    counts = block.get("counts") or {}
    need(counts == {
        "decks": len(decks), "verified_levels": ver_levels, "unverified_levels": unv_levels,
        "carousel_verified": car_ver, "carousel_unverified": car_unv,
        "dropped_special_units": dropped_total, "remapped_units": remapped_total,
    } or (isinstance(counts, dict) and all(counts.get(k) == v for k, v in {
        "decks": len(decks), "verified_levels": ver_levels, "unverified_levels": unv_levels,
        "carousel_verified": car_ver, "carousel_unverified": car_unv,
        "dropped_special_units": dropped_total, "remapped_units": remapped_total,
    }.items())), f"buildup.counts 가 실측과 다름: {counts!r}")

    unv = ((meta.get("audit") or {}).get("unverified") or [])
    need(any("buildup_levels" in u and "unverified" in u for u in unv),
         "audit.unverified 에 buildup_levels 표본 기준 미확인 기록 없음")
    need(any("carousel_priority" in u and "unverified" in u for u in unv),
         "audit.unverified 에 carousel_priority 편집 유도 기록 없음")
    return problems


def validate_overlay_sizes(root: Path = ROOT, max_bytes: int = OVERLAY_MAX_BYTES) -> tuple[list[str], list[dict]]:
    """166-A: 오버레이 3종(tft·lol·silver-palace) 번들 응답 크기 < 50KB(51,200 B) 검증.

    build_overlay_bundle.build_outputs() 로 현재 SSOT 에서 결정론적으로 다시 조립해 비압축·gzip 크기를
    재고, 저장된 overlay-app/api/generated/*.json 파일의 실측 크기도 함께 확인합니다(파일 쓰기는 하지 않음).
    반환: (problems, rows).
    """
    problems: list[str] = []
    rows: list[dict] = []
    if not OVERLAY_SCRIPT_PATH.is_file():
        return [f"오버레이 번들 빌더가 없습니다: {OVERLAY_SCRIPT_PATH}"], rows
    import importlib.util

    spec = importlib.util.spec_from_file_location("build_overlay_bundle_166a", OVERLAY_SCRIPT_PATH)
    if spec is None or spec.loader is None:
        return ["build_overlay_bundle.py 를 로드할 수 없습니다"], rows
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        outputs = mod.build_outputs(root, max_bytes=max_bytes)
    except Exception as exc:  # BundleBuildError 포함 — 크기 초과·입력 누락
        return [f"오버레이 번들 조립 실패: {exc}"], rows
    for slug in OVERLAY_GAMES:
        o = outputs.get(slug)
        if not o:
            problems.append(f"오버레이 번들 누락: {slug}")
            continue
        if o["raw_bytes"] >= max_bytes:
            problems.append(f"오버레이 {slug}: 비압축 {o['raw_bytes']:,} B ≥ {max_bytes:,} B(50KB)")
        if o["gzip_bytes"] >= max_bytes:
            problems.append(f"오버레이 {slug}: gzip {o['gzip_bytes']:,} B ≥ {max_bytes:,} B(50KB)")
        stored = OVERLAY_GENERATED_DIR / f"{slug}.json"
        stored_bytes = stored.stat().st_size if stored.is_file() else None
        if stored_bytes is None:
            problems.append(f"오버레이 저장 번들 누락: {stored}")
        elif stored_bytes >= max_bytes:
            problems.append(f"오버레이 저장 번들 {slug}.json: {stored_bytes:,} B ≥ {max_bytes:,} B(50KB)")
        rows.append({
            "slug": slug, "raw_bytes": o["raw_bytes"], "gzip_bytes": o["gzip_bytes"],
            "stored_bytes": stored_bytes, "max_bytes": max_bytes,
            "under_limit": o["raw_bytes"] < max_bytes and o["gzip_bytes"] < max_bytes
            and (stored_bytes is not None and stored_bytes < max_bytes),
        })
    return problems, rows


def tft_buildup_summary(meta: dict) -> dict:
    """--tft-check 출력용 요약(검증 실패와 무관하게 현재 값 집계)."""
    decks = meta.get("decks") or []
    ver = unv = cver = cunv = 0
    for d in decks:
        for lv in BUILDUP_LEVELS:
            st = (d.get("buildup_status") or {}).get(lv)
            if st == "verified":
                ver += 1
            elif st == "unverified":
                unv += 1
        cst = d.get("carousel_status")
        if cst == "verified":
            cver += 1
        elif cst == "unverified":
            cunv += 1
    return {"decks": len(decks), "levels": len(decks) * len(BUILDUP_LEVELS),
            "verified_levels": ver, "unverified_levels": unv,
            "carousel_verified": cver, "carousel_unverified": cunv}


# --------------------------------------------------------------------------- #
# 165-A: 실버 팰리스 20인 캐릭터 육성 빌드 SSOT(character-builds.json) 교차 검증
# --------------------------------------------------------------------------- #
def load_builds(path: Path = BUILDS_PATH) -> dict:
    return _load_json(path)


def _guide_rows(guide: dict, title_has: str | None = None) -> list[list[str]]:
    """가이드 JSON sections[].blocks[].rows 를 한국어 셀 문자열 2차원 배열로 편다."""
    rows: list[list[str]] = []
    for sec in guide.get("sections") or []:
        title = sec.get("title")
        if isinstance(title, dict):
            title = title.get("ko")
        if title_has and title_has not in str(title):
            continue
        for block in sec.get("blocks") or []:
            for row in block.get("rows") or []:
                cells = []
                for cell in row:
                    cells.append(str(cell.get("ko")) if isinstance(cell, dict) else str(cell))
                rows.append(cells)
    return rows


def guide_skill_priorities(guide: dict, roster: list[dict] | None = None) -> dict[str, list[str]]:
    """무기·임플리먼트 가이드의 '캐릭터 20명 스킬 우선순위' 표 → {char_id: [스킬, 필살기, ...]}."""
    chars = roster if roster is not None else load_sp_sources()["characters"]["roster"]
    en_to_id = {(c.get("en") or ""): c["id"] for c in chars}
    out: dict[str, list[str]] = {}
    for row in _guide_rows(guide, "스킬 우선순위"):
        if len(row) < 3:
            continue
        cid = en_to_id.get(row[0].strip())
        if not cid:
            continue
        out[cid] = [part.strip() for part in row[2].split("→") if part.strip()]
    return out


def guide_role_sets(guide: dict, roster: list[dict] | None = None) -> dict[str, dict]:
    """장비 가이드의 '역할별 정답' 표 → {char_id: {set, set_ko, role_group}}.

    '서포트 전반'처럼 캐릭터 이름이 아닌 행은 제외한다(이름이 직접 적힌 캐릭터만).
    """
    chars = roster if roster is not None else load_sp_sources()["characters"]["roster"]
    ko_to_id = {c["name"]: c["id"] for c in chars}
    ko_to_id.update(GUIDE_KO_ALIAS)
    out: dict[str, dict] = {}
    for row in _guide_rows(guide, "역할별 정답"):
        if len(row) < 4 or row[1] not in SET_KO_TO_EN:
            continue
        for name in [x.strip() for x in row[3].split(",")]:
            cid = ko_to_id.get(name)
            if cid:
                out[cid] = {"set": SET_KO_TO_EN[row[1]], "set_ko": row[1], "role_group": row[0]}
    return out


def _valid_ties(ties, length: int) -> bool:
    if not isinstance(ties, list):
        return False
    for pair in ties:
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(i, int) for i in pair)):
            return False
        a, b = pair
        if not (0 <= a < length and 0 <= b < length) or b != a + 1:
            return False
    return True


def validate_character_builds(builds: dict, optimizer: dict | None = None, *,
                              sources: dict | None = None,
                              equipment_guide: dict | None = None,
                              weapons_guide: dict | None = None) -> list[str]:
    """character-builds.json 을 account-optimizer.json·저장소 가이드와 1:1 교차 검증한다."""
    src = sources if sources is not None else load_sp_sources()
    opt = optimizer if optimizer is not None else load_optimizer()
    roster = src["characters"].get("roster") or []
    eq = equipment_guide if equipment_guide is not None else _load_json(EQUIPMENT_GUIDE_PATH)
    wp = weapons_guide if weapons_guide is not None else _load_json(WEAPONS_GUIDE_PATH)
    g_skills = guide_skill_priorities(wp, roster)
    g_sets = guide_role_sets(eq, roster)
    opt_chars = opt.get("characters") or []
    problems: list[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    need(isinstance(builds, dict), "builds 최상위가 객체가 아님")
    if not isinstance(builds, dict):
        return problems
    need(builds.get("schema_version") == "1.0", f"schema_version != 1.0: {builds.get('schema_version')!r}")
    need(builds.get("game") == "silver-palace", f"game != silver-palace: {builds.get('game')!r}")
    need(builds.get("game_version") == opt.get("game_version"), "game_version 이 account-optimizer.json 과 다름")
    need(builds.get("status") == "normalized", f"status != normalized: {builds.get('status')!r}")
    need(builds.get("kind") == "silver-palace-character-builds-ssot", "kind != silver-palace-character-builds-ssot")
    need(bool(str(builds.get("checked_at") or "").strip()), "checked_at 누락")
    need(bool(str(builds.get("note") or "").strip()), "note 누락")
    need(isinstance(builds.get("sources"), dict) and bool(builds.get("sources")), "sources 누락")
    fdefs = builds.get("field_definitions") if isinstance(builds.get("field_definitions"), dict) else {}
    for f in BUILD_FIELDS:
        need(bool(str(fdefs.get(f) or "").strip()), f"field_definitions.{f} 누락")

    chars = builds.get("characters")
    need(isinstance(chars, list) and len(chars) == len(opt_chars) == len(roster) == 20,
         f"characters 수 {len(chars) if isinstance(chars, list) else None} != account-optimizer 20")
    if not isinstance(chars, list):
        return problems
    # 1:1 매핑 — id 와 순서까지 같아야 한다
    need([c.get("id") for c in chars] == [c.get("id") for c in opt_chars],
         "characters id/순서가 account-optimizer.json 과 1:1 이 아님")
    opt_by_id = {c["id"]: c for c in opt_chars}

    field_verified = {f: 0 for f in BUILD_FIELDS}
    field_unverified = {f: 0 for f in BUILD_FIELDS}
    relic_conflicts: list[str] = []
    skill_conflicts: list[str] = []
    f2p_4star = 0
    notes_total = 0
    for c in chars:
        cid = c.get("id")
        tag = str(cid)
        oc = opt_by_id.get(cid)
        if oc is None:
            continue
        for k in ("name", "en", "rarity", "attr", "role"):
            need(c.get(k) == oc.get(k), f"{tag}: {k} {c.get(k)!r} 가 account-optimizer {oc.get(k)!r} 와 다름")
        need(c.get("build_status") in BUILD_STATUS_VALUES, f"{tag}: build_status 값 오류 {c.get('build_status')!r}")
        fs = c.get("field_status") if isinstance(c.get("field_status"), dict) else {}
        need(set(fs) == set(BUILD_FIELDS), f"{tag}: field_status 키가 {BUILD_FIELDS} 와 다름")
        for f in BUILD_FIELDS:
            need(fs.get(f) in FIELD_STATUS_VALUES, f"{tag}: field_status.{f} 값 오류 {fs.get(f)!r}")
            if fs.get(f) == "verified":
                field_verified[f] += 1
            elif fs.get(f) == "unverified":
                field_unverified[f] += 1
        notes = c.get("unverified_notes")
        need(isinstance(notes, list), f"{tag}: unverified_notes 누락")
        if isinstance(notes, list):
            notes_total += len(notes)
            if any(fs.get(f) == "unverified" for f in BUILD_FIELDS):
                need(len(notes) >= 1, f"{tag}: unverified 필드가 있는데 unverified_notes 가 비어 있음")
        if any(fs.get(f) == "verified" for f in BUILD_FIELDS):
            need(isinstance(c.get("source_url"), str)
                 and c["source_url"].startswith("https://www.prydwen.gg/silver-palace/characters/"),
                 f"{tag}: source_url 이 Prydwen 캐릭터 URL 이 아님")
            need(isinstance(c.get("source_updated"), str) and DATE_RE.fullmatch(c["source_updated"]) is not None,
                 f"{tag}: source_updated(YYYY-MM-DD) 오류 {c.get('source_updated')!r}")
        # --- recommended_relics (성유물 자리 = 임플리먼트 4세트) ---
        relics = c.get("recommended_relics")
        if fs.get("recommended_relics") == "verified":
            need(isinstance(relics, list) and len(relics) >= 1, f"{tag}: recommended_relics 가 비었는데 verified")
            if isinstance(relics, list) and relics:
                need([r.get("rank") for r in relics] == list(range(1, len(relics) + 1)),
                     f"{tag}: recommended_relics rank 가 1부터 연속이 아님")
                for i, r in enumerate(relics, start=1):
                    need(isinstance(r.get("set"), str) and r.get("set").strip() != "", f"{tag}: relics[{i}].set 누락")
                    need(r.get("set_ko") is None or isinstance(r.get("set_ko"), str), f"{tag}: relics[{i}].set_ko 타입")
                    sc = r.get("score_pct")
                    need(sc is None or (isinstance(sc, (int, float)) and 0 < sc <= 150),
                         f"{tag}: relics[{i}].score_pct 범위 오류 {sc!r}")
                    need(isinstance(r.get("url"), str) and r["url"].startswith("https://www.prydwen.gg/silver-palace/implements/"),
                         f"{tag}: relics[{i}].url 이 Prydwen 임플리먼트 URL 이 아님")
                    need(r.get("status") == "verified", f"{tag}: relics[{i}].status != verified")
                scores = [r.get("score_pct") for r in relics if isinstance(r.get("score_pct"), (int, float))]
                need(scores == sorted(scores, reverse=True), f"{tag}: recommended_relics score_pct 가 내림차순이 아님")
                # Prydwen 순위는 1순위를 100으로 두는 캐릭터도, 기준 세트를 100으로 두고 1순위가 100을 넘는 캐릭터도 있다(예: 101.67%).
        else:
            need(relics is None, f"{tag}: recommended_relics 가 unverified 인데 null 이 아님")
        # 저장소 장비 가이드와 대조
        gr = c.get("guide_relic")
        g = g_sets.get(cid)
        if g:
            need(isinstance(gr, dict) and gr.get("set") == g["set"] and gr.get("set_ko") == g["set_ko"]
                 and gr.get("role_group") == g["role_group"],
                 f"{tag}: guide_relic 이 장비 가이드({g['set_ko']} · {g['role_group']})와 다름")
            if isinstance(gr, dict):
                need(gr.get("source") == "data/guides/silver-palace-equipment-build-guide.json",
                     f"{tag}: guide_relic.source 경로 오류")
        else:
            need(gr is None, f"{tag}: 장비 가이드 역할 표에 이름이 없는데 guide_relic 이 있음")
        if isinstance(relics, list) and relics and g:
            expect_match = (relics[0].get("set") == g["set"])
            need(c.get("relic_source_match") is expect_match,
                 f"{tag}: relic_source_match {c.get('relic_source_match')!r} != 실제 대조 {expect_match}")
            if not expect_match:
                relic_conflicts.append(cid)
        else:
            need(c.get("relic_source_match") is None, f"{tag}: relic_source_match 가 None 이어야 함")
        # --- main_stats (부위별 고정 주능력치 + Stat Priority) ---
        ms = c.get("main_stats")
        sp = c.get("stat_priority")
        if fs.get("main_stats") == "verified":
            need(isinstance(ms, dict), f"{tag}: main_stats 가 객체가 아님")
            if isinstance(ms, dict):
                need(isinstance(relics, list) and relics and ms.get("set") == relics[0].get("set"),
                     f"{tag}: main_stats.set 이 1순위 recommended_relics 와 다름")
                need(ms.get("piece_level") in PIECE_LEVELS, f"{tag}: main_stats.piece_level 오류 {ms.get('piece_level')!r}")
                need(isinstance(ms.get("source_url"), str) and ms["source_url"].startswith("https://www.prydwen.gg/silver-palace/implements/"),
                     f"{tag}: main_stats.source_url 오류")
                need(ms.get("status") == "verified", f"{tag}: main_stats.status != verified")
                slots = ms.get("slots")
                need(isinstance(slots, list) and [s.get("slot") for s in slots] == list(MAIN_STAT_SLOTS),
                     f"{tag}: main_stats.slots 가 {MAIN_STAT_SLOTS} 순서와 다름")
                for s in slots if isinstance(slots, list) else []:
                    need(s.get("slot_ko") == SLOT_KO.get(s.get("slot")), f"{tag}: main_stats.slots.{s.get('slot')}.slot_ko 오류")
                    stats = s.get("stats")
                    need(isinstance(stats, list) and len(stats) == 2, f"{tag}: main_stats.slots.{s.get('slot')} stats 수 오류")
                    for st in stats if isinstance(stats, list) else []:
                        need(isinstance(st.get("name"), str) and st.get("name").strip() != "", f"{tag}: main_stats stat name 누락")
                        v = st.get("value")
                        need(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0,
                             f"{tag}: main_stats.{s.get('slot')}.{st.get('name')} 값 오류 {v!r}")
        else:
            need(ms is None, f"{tag}: main_stats 가 unverified 인데 null 이 아님")
        if isinstance(sp, dict) and sp.get("status") == "verified":
            order = sp.get("order")
            need(isinstance(order, list) and len(order) >= 1 and all(isinstance(x, str) and x.strip() for x in order),
                 f"{tag}: stat_priority.order 오류")
            if isinstance(order, list):
                need(sp.get("text") == " > ".join(order), f"{tag}: stat_priority.text 불일치")
                need(_valid_ties(sp.get("ties"), len(order)), f"{tag}: stat_priority.ties 오류")
            need(c.get("main_stats") is not None, f"{tag}: stat_priority 가 verified 인데 main_stats 가 없음")
        elif sp is not None:
            problems.append(f"{tag}: stat_priority 가 이상한 형태/상태")
        # --- sub_stats: 게임에 랜덤 부옵션이 없어 null/unverified ---
        need(c.get("sub_stats") is None, f"{tag}: sub_stats 는 null 이어야 함(게임에 랜덤 부옵션 없음)")
        need(fs.get("sub_stats") == "unverified", f"{tag}: field_status.sub_stats 는 unverified 여야 함")
        # --- f2p_weapon (4성 이하 모티브 중 최상위) ---
        fw = c.get("f2p_weapon")
        if fs.get("f2p_weapon") == "verified":
            need(isinstance(fw, dict), f"{tag}: f2p_weapon 이 객체가 아님")
            if isinstance(fw, dict):
                need(isinstance(fw.get("name"), str) and fw["name"].strip() != "", f"{tag}: f2p_weapon.name 누락")
                need(isinstance(fw.get("rarity"), int) and 3 <= fw["rarity"] <= 4,
                     f"{tag}: f2p_weapon.rarity 는 3~4 여야 함 {fw.get('rarity')!r}")
                need(isinstance(fw.get("refinement"), str) and re.fullmatch(r"R[1-5]", fw["refinement"] or "") is not None,
                     f"{tag}: f2p_weapon.refinement 오류 {fw.get('refinement')!r}")
                need(isinstance(fw.get("rank"), int) and fw["rank"] >= 1, f"{tag}: f2p_weapon.rank 오류")
                sc = fw.get("score_pct")
                need(sc is None or (isinstance(sc, (int, float)) and 0 < sc <= 150), f"{tag}: f2p_weapon.score_pct 오류")
                need(isinstance(fw.get("url"), str) and fw["url"].startswith("https://www.prydwen.gg/silver-palace/motives/"),
                     f"{tag}: f2p_weapon.url 이 Prydwen 모티브 URL 이 아님")
                need(fw.get("status") == "verified", f"{tag}: f2p_weapon.status != verified")
                if fw.get("rarity") == 4:
                    f2p_4star += 1
        else:
            need(fw is None, f"{tag}: f2p_weapon 이 unverified 인데 null 이 아님")
        # --- skill_priority + 저장소 가이드 대조 ---
        sk = c.get("skill_priority")
        gk = c.get("guide_skill_priority_ko")
        expect_g = g_skills.get(cid)
        if expect_g is not None:
            need(gk == expect_g, f"{tag}: guide_skill_priority_ko 가 무기 가이드({expect_g})와 다름")
        else:
            need(gk is None, f"{tag}: 가이드에 스킬 순서가 없는데 guide_skill_priority_ko 가 있음")
        if fs.get("skill_priority") == "verified":
            need(isinstance(sk, dict), f"{tag}: skill_priority 가 객체가 아님")
            if isinstance(sk, dict):
                order = sk.get("order")
                order_ko = sk.get("order_ko")
                need(isinstance(order, list) and sorted(order) == sorted(SKILL_ORDER_VOCAB),
                     f"{tag}: skill_priority.order 가 4개 스킬 자리의 순열이 아님 {order}")
                need(isinstance(order_ko, list) and order_ko == [SKILL_KO.get(x) for x in order or []],
                     f"{tag}: skill_priority.order_ko 가 order 와 1:1 이 아님")
                need(_valid_ties(sk.get("ties"), len(order or [])), f"{tag}: skill_priority.ties 오류")
                need(sk.get("status") == "verified", f"{tag}: skill_priority.status != verified")
                if isinstance(order_ko, list):
                    need(sk.get("text_ko") == " > ".join(order_ko), f"{tag}: skill_priority.text_ko 불일치")
            if expect_g is not None:
                expect_match = (sk.get("order_ko") == expect_g)
                need(c.get("skill_priority_source_match") is expect_match,
                     f"{tag}: skill_priority_source_match {c.get('skill_priority_source_match')!r} != 실제 대조 {expect_match}")
                if not expect_match:
                    skill_conflicts.append(cid)
            else:
                need(c.get("skill_priority_source_match") is None,
                     f"{tag}: 가이드 순서가 없으면 skill_priority_source_match 는 None 이어야 함")
        else:
            need(sk is None, f"{tag}: skill_priority 가 unverified 인데 null 이 아님")
            need(c.get("skill_priority_source_match") is None, f"{tag}: skill_priority unverified 인데 대조 결과가 있음")

    # --- counts·unverified·conflicts 합계 일치 ---
    counts = builds.get("counts") if isinstance(builds.get("counts"), dict) else {}
    need(counts.get("total") == len(chars), "counts.total 불일치")
    bv = sum(1 for c in chars if c.get("build_status") == "verified")
    bp = sum(1 for c in chars if c.get("build_status") == "partial")
    bu = sum(1 for c in chars if c.get("build_status") == "unverified")
    need(counts.get("build_verified") == bv and counts.get("partial") == bp and counts.get("unverified") == bu,
         f"counts.build_* 불일치 ({counts.get('build_verified')}/{counts.get('partial')}/{counts.get('unverified')} vs {bv}/{bp}/{bu})")
    need(counts.get("field_verified") == field_verified, f"counts.field_verified 불일치 {counts.get('field_verified')} vs {field_verified}")
    need(counts.get("field_unverified") == field_unverified, f"counts.field_unverified 불일치")
    need(counts.get("relic_guide_conflicts") == relic_conflicts, "counts.relic_guide_conflicts 불일치")
    need(counts.get("skill_priority_guide_conflicts") == skill_conflicts, "counts.skill_priority_guide_conflicts 불일치")
    need(counts.get("f2p_weapon_4star") == f2p_4star, "counts.f2p_weapon_4star 불일치")
    unv = builds.get("unverified")
    need(isinstance(unv, list) and len(unv) == notes_total, f"unverified 목록 {len(unv) if isinstance(unv, list) else None} != {notes_total}")
    for it in unv if isinstance(unv, list) else []:
        need(isinstance(it, dict) and it.get("id") in opt_by_id and bool(str(it.get("reason") or "").strip()),
             "unverified 항목 형식 오류")
    conf = builds.get("conflicts")
    need(isinstance(conf, list) and len(conf) == len(relic_conflicts) + len(skill_conflicts),
         f"conflicts 수 {len(conf) if isinstance(conf, list) else None} != {len(relic_conflicts) + len(skill_conflicts)}")
    for it in conf if isinstance(conf, list) else []:
        need(isinstance(it, dict) and it.get("id") in opt_by_id and it.get("field") in ("recommended_relics", "skill_priority"),
             "conflicts 항목 형식 오류")
    return problems


# --------------------------------------------------------------------------- #
# CLI 출력·진입점
# --------------------------------------------------------------------------- #
def _format_recommendation(reco: dict, route: dict) -> str:
    lines: list[str] = []
    lines.append(f"[실버 팰리스 계정 최적화] stage={route['stage']} ({route['stage_label']})")
    lines.append(f"보유 {reco['owned_count']}명: {', '.join(reco['owned']) or '없음'}")
    for wmsg in reco.get("warnings") or []:
        lines.append(f"  ⚠ {wmsg}")
    lines.append("")
    lines.append("1) 추천 4인 파티 TOP 3")
    if not reco["parties"]:
        lines.append(f"  {reco['message']}")
    else:
        for p in reco["parties"]:
            s = p["score"]
            mem = " · ".join(f"{m['name']}({m['attr_ko']}·{m['role_ko']})" for m in p["members"])
            lines.append(
                f"  #{p['rank']} {mem} — 총점 {s['total_score']} "
                f"(역할 {s['role_score']} · 공명 {s['resonance_score']} · 격파 {s['breaker_score']} · 생존 {s['sustain_score']} "
                f"· 시너지 {s['synergy_score']} · 희귀 {s['rarity_score']} · 접근성 {s['access_score']})"
            )
            r = p["resonance"]
            lines.append(f"      공명: {r['attr_ko']} {r['count']}명 ({r['pattern']}) → {r['name']} — {r['effect']}")
            lines.append(f"      부족 포지션: {p['missing_role_tip']}")
        lines.append(f"  ({reco['message']})")
    lines.append("")
    lines.append(f"2) 오늘 활력 {route['cap']} 소모 루트 — {route['stage_label']}")
    if not route["items"]:
        lines.append("  소모 가능한 활력이 없습니다.")
    for it in route["items"]:
        lines.append(f"  {it['order']}. {it['name']} ×{it['count']} = {it['subtotal']} (1판 {it['cost']}) — {it['note']}")
    steps = route["daily_100_steps"]
    lines.append(
        f"  합계 {route['total_cost']} / {route['available']} · 잔여 {route['remaining']} · "
        f"도시 순찰 100스텝(활력 {steps['required_vitality_spend']} 소모) {'충족' if steps['satisfied'] else '미충족'}"
    )
    for tip in route.get("tips") or []:
        lines.append(f"  · {tip}")
    return "\n".join(lines)


def _format_tft_fit(result: dict) -> str:
    lines = [f"[TFT 복합 피벗] 증강={', '.join(result['augments']) or '없음'} · 재료={', '.join(result['components']) or '없음'}"]
    if result["unknown_augments"]:
        lines.append(f"  ⚠ 알 수 없는 증강(무시): {', '.join(result['unknown_augments'])}")
    if result["unknown_components"]:
        lines.append(f"  ⚠ 알 수 없는 재료(무시): {', '.join(result['unknown_components'])}")
    for row in result["ranked"]:
        b = row["breakdown"]
        lines.append(
            f"  #{row['rank']:2} {row['deck_id']:9} {row['deck_name']} ({row['tier']}) — {row['total']} "
            f"[증강 {b['augment_score']} · 재료 {b['component_score']} · 티어 {b['tier_score']}]"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="163-A 실버 팰리스 계정 최적화·TFT 증강 피벗 검증/추천 엔진")
    p.add_argument("--check", action="store_true", help="account-optimizer.json 스키마·무결성 검사")
    p.add_argument("--owned", help="보유 캐릭터 ID(쉼표·공백 구분)")
    p.add_argument("--stage", choices=STAGES, default="early", help="활력 루트 구간(early|mid|end)")
    p.add_argument("--vitality", type=int, default=None, help="사용 가능 활력(기본 상한 240)")
    p.add_argument("--optimizer", type=Path, default=OPT_PATH, help="account-optimizer.json 경로")
    p.add_argument("--tft-check", action="store_true", help="TFT aug_tags/core_augments 참조 무결성 검사")
    p.add_argument("--tft-fit", action="store_true", help="보유 증강+재료로 덱 적합도 계산")
    p.add_argument("--builds-check", action="store_true", help="165-A: character-builds.json 20인 육성 빌드 1:1 교차 검증")
    p.add_argument("--builds", type=Path, default=BUILDS_PATH, help="character-builds.json 경로")
    p.add_argument("--augments", default="", help="보유 증강 이름(쉼표 구분)")
    p.add_argument("--components", default="", help="보유 재료 아이템 키(쉼표 구분: bf,bow,rod,tear,vest,cloak,belt,glove)")
    p.add_argument("--json", action="store_true", help="JSON 출력")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    did_something = False

    if args.builds_check:
        did_something = True
        optimizer = load_optimizer(args.optimizer)
        problems = validate_optimizer_data(optimizer)
        try:
            builds = load_builds(args.builds)
        except (OSError, ValueError) as exc:
            print(f"[validate_character_builds] character-builds.json 을 읽지 못했습니다: {exc}", file=sys.stderr)
            return 1
        problems = problems + validate_character_builds(builds, optimizer)
        if args.json:
            print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False, indent=2))
        elif problems:
            print(f"[validate_character_builds] 오류 {len(problems)}건")
            for p in problems[:60]:
                print(f"  · {p}")
        else:
            c = builds.get("counts") or {}
            print(f"[validate_character_builds] OK · 오류 0건 — 캐릭터 {c.get('total')}명 · "
                  f"빌드 verified {c.get('build_verified')} · unverified {c.get('unverified')} · "
                  f"필드 verified {sum((c.get('field_verified') or {}).values())} · "
                  f"가이드 대조 충돌 {len(c.get('relic_guide_conflicts') or []) + len(c.get('skill_priority_guide_conflicts') or [])}건")
        if problems:
            return 1

    if args.check or not (args.owned or args.tft_check or args.tft_fit or args.builds_check):
        did_something = True
        data = load_optimizer(args.optimizer)
        problems = validate_optimizer_data(data)
        if args.json:
            print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False, indent=2))
        else:
            if problems:
                print(f"[validate_account_optimizer] 오류 {len(problems)}건")
                for p in problems:
                    print(f"  · {p}")
            else:
                print(
                    f"[validate_account_optimizer] OK · 오류 0건 — 캐릭터 {len(data['characters'])}명 · "
                    f"속성 {len(data['attributes'])} · 활력 {data['vitality']['cap']} · 구간 {len(data['vitality']['stages'])}"
                )
        if problems:
            return 1

    if args.tft_check:
        did_something = True
        meta, hub = load_tft_sources()
        problems = validate_tft_pivot(meta, hub)
        # 166-A: 빌드업 유닛 ID · 초밥 재료 ID 정합성 + 오버레이 3종 50KB 미만 유지
        problems += validate_tft_buildup(meta, hub)
        overlay_problems, overlay_rows = validate_overlay_sizes()
        problems += overlay_problems
        if args.json and not args.owned:
            print(json.dumps({
                "ok": not problems, "problems": problems,
                "buildup": tft_buildup_summary(meta), "overlay": overlay_rows,
            }, ensure_ascii=False, indent=2))
        elif not args.json:
            if problems:
                print(f"[validate_tft_pivot] 오류 {len(problems)}건")
                for p in problems:
                    print(f"  · {p}")
            else:
                bs = tft_buildup_summary(meta)
                ov = ", ".join(f"{r['slug']} {r['raw_bytes']:,} B" for r in overlay_rows)
                print(
                    f"[validate_tft_pivot] OK · 오류 0건 — 덱 {len(meta['decks'])} · "
                    f"증강 {len(meta['aug_pivot']['augment_tags'])} · 재료 {len(meta['aug_pivot']['component_tags'])} · "
                    f"실버 등급 {meta['aug_pivot']['grade_status']['silver']} · "
                    f"빌드업 레벨 {bs['levels']}(verified {bs['verified_levels']} · unverified {bs['unverified_levels']}) · "
                    f"초밥 우선순위 {bs['decks']}(verified {bs['carousel_verified']} · unverified {bs['carousel_unverified']}) · "
                    f"오버레이 3종 < 50KB ({ov})"
                )
        if problems:
            return 1

    if args.tft_fit:
        did_something = True
        meta, hub = load_tft_sources()
        problems = validate_tft_pivot(meta, hub)
        if problems:
            print(f"[validate_tft_pivot] 오류 {len(problems)}건 — 피벗 계산 중단", file=sys.stderr)
            for p in problems:
                print(f"  · {p}", file=sys.stderr)
            return 1
        result = score_tft_pivot(meta, hub, args.augments, args.components)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(_format_tft_fit(result))

    if args.owned:
        did_something = True
        data = load_optimizer(args.optimizer)
        problems = validate_optimizer_data(data)
        if problems:
            print(f"[validate_account_optimizer] 오류 {len(problems)}건 — 추천 중단", file=sys.stderr)
            for p in problems:
                print(f"  · {p}", file=sys.stderr)
            return 1
        reco = recommend_parties(args.owned, data)
        route = build_vitality_route(data, args.stage, args.vitality)
        if args.json:
            print(json.dumps({"stage": args.stage, "recommendation": reco, "vitality_route": route},
                             ensure_ascii=False, indent=2))
        else:
            print(_format_recommendation(reco, route))

    return 0


if __name__ == "__main__":
    sys.exit(main())
