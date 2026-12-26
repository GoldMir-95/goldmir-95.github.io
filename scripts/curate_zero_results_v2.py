#!/usr/bin/env python3
"""135-A — 결과 0건 검색어 TOP 20 자동 큐레이션 엔진 v2 (129-A 고도화·결정적·읽기 전용·draft 전용).

129-A `scripts/zero_result_curator.py` 를 import 해서 그대로 재사용하고(기존 테스트·동작 무수정),
그 위에 v2 고도화 4가지를 얹는다.

  [1] 정규화 v2 — 129-A normalize/squish(공백·대소문자·NFKC·초성 복원·80자) 위에
      canonical token 접기: 한영/동의어 그룹(129a synonym_groups + 135a han_yeong_groups)과
      허브 이름·별칭(data/apps.json)을 최대 3토큰 구문까지 토큰 단위로 접는다.
      예) '명조 등급표' = '명조 티어표' = '명조 tier list' = hub:wuwa + syn:tier_list
          '롤 탱커' = 'lol 탱커' = hub:lol + 탱커
  [2] 중복 클러스터링 — 같은 term_key(129-A 중복 통합) 외에 canonical key 동일,
      초성 토큰 호환(ㅁㅈ ↔ 명조), 1토큰 오타(3~5자 1 · 6자+ 2)까지 한 클러스터로 묶는다.
      클러스터 집계: zero_count 합 · unique_browsers 최대(보수적) · researched_rate 가중평균 ·
      days_since_last_seen 최소(가장 최근) · 대표 term 은 (zero_count desc, term_key asc).
  [3] 우선순위 스코어링 v2 —
      score = zero_count*1.0 + unique_browsers*1.5 + researched_rate*10.0 + recency_bonus + hub_bonus
      recency_bonus: 최근 7일 +3.0 · 14일 +1.5 · 30일 +0.5 (last_seen 날짜 또는 days_since_last_seen)
      hub_bonus: 게임 허브 매핑 성공 시 +1.0 · 등급 경계는 129-A 와 같다(P0≥10 · P1≥6 · P2≥0).
  [4] PII 차단·draft 강제 — 129-A 와 같은 search_pii_guard.pii_kinds(80자 절단 전)로 원문 전체를
      '[PII:kind]' 로 치환하고 큐에서 제외. 산출 항목은 모두 status="draft", auto_publish=false.
      어떤 원본 파일도 수정하지 않는다(읽기 전용).

CLI 예
    python3 scripts/curate_zero_results_v2.py \\
        --input data/drafts/118a-zero-result-aliases.json \\
        --as-of "2026-12-26T15:00:00+09:00" \\
        --out-json reports/135a-curation-v2-sample.json \\
        --out-md reports/135a-curation-v2-sample.md --strict

출력 JSON: schema_version · kind · policy · status(draft) · auto_publish(false) · generated_at ·
input · index_snapshot · normalization · summary · top_clusters(상위 20) · queues 4종 · clusters ·
excluded · guardrails · limits.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter
from decimal import Decimal
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import search_pii_guard as pii_guard  # noqa: E402
import zero_result_curator as zrc  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
DEFAULT_V2_RULES_PATH = "data/policies/135a-zero-result-curation-v2-rules.json"
DEFAULT_BASE_RULES_PATH = "data/policies/129a-zero-result-curation-rules.json"
DEFAULT_PRIOR_DRAFT = zrc.DEFAULT_PRIOR_DRAFT
CLASSIFICATIONS = zrc.CLASSIFICATIONS
ACTIONABLE = zrc.ACTIONABLE
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


# --------------------------------------------------------------------------- #
# 시각·해시 도우미
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> dt.datetime:
    """'YYYY-MM-DD HH:MM' / ISO 8601 → KST aware datetime. 비면 지금 KST."""
    if not text:
        return dt.datetime.now(KST).replace(microsecond=0)
    raw = str(text).strip()
    m = DATE_RE.match(raw)
    if not m:
        raise ValueError(f"--as-of 형식 오류: {text!r} (예: '2026-12-26 15:00' 또는 ISO 8601)")
    if "T" in raw or " " in raw:
        candidate = raw
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"
        try:
            parsed = dt.datetime.fromisoformat(candidate)
        except ValueError:
            parsed = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=KST)
        return parsed.astimezone(KST).replace(microsecond=0)
    return dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=KST)


def kst_iso(value: dt.datetime) -> str:
    return value.astimezone(KST).replace(microsecond=0).isoformat()


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# 최근성 — 입력의 last_seen(날짜)·days_since_last_seen 를 term_key 별로 읽는다
# --------------------------------------------------------------------------- #
def _norm_row(row: dict) -> dict:
    out = {}
    for key, value in row.items():
        if key is None:
            continue
        out[str(key).strip().lower().replace(" ", "_").replace("-", "_")] = value
    return out


def _parse_days(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(str(value).strip())
    except ValueError:
        return None
    if num != num:
        return None
    return int(round(num))


def _parse_date(value: Any) -> dt.date | None:
    if value is None or value == "":
        return None
    m = DATE_RE.match(str(value).strip())
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def extract_recency(rows: list[dict], base_rules: dict, v2_rules: dict,
                    as_of: dt.datetime) -> dict[str, int]:
    """행에서 최근성(가장 최근 = 최소 일수)을 term_key 별로 뽑는다. 없으면 맵에 없다."""
    recency_cfg = v2_rules.get("recency") or {}
    day_fields = [str(f).lower() for f in (recency_cfg.get("days_fields") or [])]
    date_fields = [str(f).lower() for f in (recency_cfg.get("date_fields") or [])]
    clamp = bool(recency_cfg.get("clamp_negative_to_zero", True))
    out: dict[str, int] = {}
    today = as_of.astimezone(KST).date()
    for row in rows:
        if not isinstance(row, dict):
            continue
        fields = zrc._row_lookup(row, base_rules)
        raw_term = fields.get("term")
        term_display = zrc.collapse_ws(raw_term)
        if not term_display:
            continue
        if zrc.parse_bool(fields.get("is_test")):
            continue
        # 129-A preprocess 와 같은 순서: PII 검사 뒤 80자 절단 → squish
        if pii_guard.pii_kinds(term_display):
            continue
        term_display = term_display[: pii_guard.MAX_LEN].rstrip()
        key = zrc.squish(term_display)
        if not key:
            continue
        norm_row = _norm_row(row)
        days: int | None = None
        for name in day_fields:
            if name in norm_row and norm_row[name] not in (None, ""):
                days = _parse_days(norm_row[name])
                if days is not None:
                    break
        if days is None:
            for name in date_fields:
                seen = _parse_date(norm_row.get(name))
                if seen is not None:
                    days = (today - seen).days
                    break
        if days is None:
            continue
        if clamp and days < 0:
            days = 0
        prev = out.get(key)
        out[key] = days if prev is None else min(prev, days)
    return out


# --------------------------------------------------------------------------- #
# 정규화 v2 — canonical token + 클러스터 동치 판정
# --------------------------------------------------------------------------- #
class Canonicalizer:
    """토큰(최대 N토큰 구문)을 canonical token 으로 접는다.

    우선순위: 129a synonym_groups → 135a han_yeong_groups → apps.json 허브 이름·별칭 → 원문 토큰.
    """

    def __init__(self, base_rules: dict, v2_rules: dict, index: zrc.Index):
        self.lookup: dict[str, str] = {}
        self.kind_of: dict[str, str] = {}
        norm_cfg = v2_rules.get("normalization_v2") or {}
        groups: list[tuple[str, list[str], str]] = []
        for group in (base_rules.get("matching") or {}).get("synonym_groups") or []:
            groups.append((str(group.get("id") or ""), list(group.get("words") or []), "synonym"))
        for group in norm_cfg.get("han_yeong_groups") or []:
            groups.append((str(group.get("id") or ""), list(group.get("words") or []), "han_yeong"))
        for gid, words, kind in groups:
            if not gid:
                continue
            canon = f"syn:{gid}"
            for word in words:
                sq = zrc.squish(word)
                if sq and sq not in self.lookup:
                    self.lookup[sq] = canon
                    self.kind_of[canon] = kind
        for slug, target in index.hub_targets.items():
            canon = f"hub:{slug}"
            self.kind_of.setdefault(canon, "hub_alias")
            for key in [target.title] + list(target.keys):
                sq = zrc.squish(key)
                # 1자 허브 별칭도 쓴다 — apps.json 의 유일한 1자 별칭은 lol '롤'.
                if sq and sq not in self.lookup:
                    self.lookup[sq] = canon
        self.max_phrase = max(1, int(norm_cfg.get("max_phrase_tokens") or 3))

    def canonical_tokens(self, term_norm: str) -> list[dict]:
        tokens = [tok for tok in term_norm.split() if tok]
        out: list[dict] = []
        i = 0
        while i < len(tokens):
            matched: tuple[int, str, str] | None = None
            upper = min(len(tokens), i + self.max_phrase)
            for j in range(upper, i, -1):
                phrase = "".join(tokens[i:j])
                canon = self.lookup.get(phrase)
                if canon:
                    matched = (j, phrase, canon)
                    break
            if matched is not None:
                j, phrase, canon = matched
                out.append({"orig": " ".join(tokens[i:j]), "canon": canon})
                i = j
            else:
                out.append({"orig": tokens[i], "canon": tokens[i]})
                i += 1
        # 허브 이름·별칭 하나만으로 된 검색어(예: '롤', '증바람', '보석 건틀릿')는 서로 다른
        # 검색어를 hub:<slug> 하나로 뭉개지 않게 원문 토큰을 유지한다.
        if len(out) == 1 and out[0]["canon"].startswith("hub:"):
            out[0]["canon"] = "raw:" + zrc.squish(out[0]["orig"])
        return out

    @staticmethod
    def key_of(form: list[dict]) -> str:
        return "|".join(sorted(item["canon"] for item in form))

    @staticmethod
    def strip_key_of(form: list[dict]) -> str:
        """표시용 — syn:/hub: 접두사를 사람이 읽기 쉬운 토큰으로 남긴다."""
        return " ".join(sorted(item["canon"] for item in form))


def _jamo_compatible(a: str, b: str) -> bool:
    """a·b 중 하나가 초성-only 토큰이고 다른 하나의 초성이 그 초성과 같으면 호환."""
    sa, sb = zrc.squish(a), zrc.squish(b)
    if not sa or not sb or sa == sb:
        return sa == sb and bool(sa)
    a_jamo = bool(zrc.JAMO_ONLY_RE.match(sa))
    b_jamo = bool(zrc.JAMO_ONLY_RE.match(sb))
    if a_jamo and not b_jamo:
        return zrc.initials(sb) == sa
    if b_jamo and not a_jamo:
        return zrc.initials(sa) == sb
    return False


def forms_equivalent(form_a: list[dict], form_b: list[dict], matching: zrc.Matching) -> tuple[bool, str | None]:
    """두 canonical form 이 같은 클러스터인지 판정한다. (True, 근거) 또는 (False, None)."""
    ca = Counter(item["canon"] for item in form_a)
    cb = Counter(item["canon"] for item in form_b)
    if ca == cb:
        return True, "canonical_key_equal"
    rest_a = ca - cb
    rest_b = cb - ca
    if sum(rest_a.values()) != sum(rest_b.values()):
        return False, None
    if sum(rest_a.values()) == 0:
        return True, "canonical_key_equal"
    # 원문 토큰이 필요한 비교는 남은 항목만 뽑아서 한다(결정적 정렬).
    items_a = []
    seen_a = Counter()
    for item in sorted(form_a, key=lambda x: (x["canon"], x["orig"])):
        if rest_a[item["canon"]] > seen_a[item["canon"]]:
            seen_a[item["canon"]] += 1
            items_a.append(item)
    items_b = []
    seen_b = Counter()
    for item in sorted(form_b, key=lambda x: (x["canon"], x["orig"])):
        if rest_b[item["canon"]] > seen_b[item["canon"]]:
            seen_b[item["canon"]] += 1
            items_b.append(item)
    # 1) 초성 호환 — 남은 모든 쌍이 초성↔단어 대응이면 같은 클러스터
    used = [False] * len(items_b)
    jamo_ok = True
    for ia in items_a:
        found = False
        for k, ib in enumerate(items_b):
            if used[k]:
                continue
            if _jamo_compatible(ia["orig"], ib["orig"]):
                used[k] = True
                found = True
                break
        if not found:
            jamo_ok = False
            break
    if jamo_ok:
        return True, "initial_consonant_compatible"
    # 2) 1토큰 오타 — 남은 항목이 한 쌍뿐이고 비초성 3자 이상이 편집 거리 한도 안일 때
    if len(items_a) == 1 and len(items_b) == 1:
        sa = zrc.squish(items_a[0]["orig"])
        sb = zrc.squish(items_b[0]["orig"])
        if (len(sa) >= matching.min_word_len and len(sb) >= matching.min_word_len
                and not zrc.JAMO_ONLY_RE.match(sa) and not zrc.JAMO_ONLY_RE.match(sb)):
            limit = matching.typo_limit(min(len(sa), len(sb)))
            if limit > 0 and abs(len(sa) - len(sb)) <= limit and zrc.levenshtein(sa, sb, limit) <= limit:
                return True, "single_token_typo"
    return False, None


def cluster_records(records: list[dict], canonicalizer: Canonicalizer,
                    matching: zrc.Matching) -> list[dict]:
    """레코드를 결정적으로 클러스터링한다(입력 순서와 무관하게 term_key 정렬 후 병합)."""
    ordered = sorted(records, key=lambda r: r["term_key"])
    forms = {rec["term_key"]: canonicalizer.canonical_tokens(rec["term_norm"]) for rec in ordered}
    clusters: list[dict] = []
    for rec in ordered:
        form = forms[rec["term_key"]]
        target = None
        for cluster in clusters:
            for key in cluster["member_keys"]:
                ok, mode = forms_equivalent(form, forms[key], matching)
                if ok:
                    target = (cluster, mode)
                    break
            if target:
                break
        if target is None:
            clusters.append({"member_keys": [rec["term_key"]], "members": [(rec, "seed")]})
        else:
            cluster, mode = target
            cluster["member_keys"].append(rec["term_key"])
            cluster["members"].append((rec, mode))
    return [{"members": c["members"], "forms": {rec["term_key"]: forms[rec["term_key"]] for rec, _ in c["members"]}}
            for c in clusters]


def aggregate_cluster(members: list[tuple[dict, str]], forms: dict[str, list[dict]],
                      recency_map: dict[str, int]) -> dict:
    """클러스터 구성원을 하나의 레코드로 합친다."""
    recs = [rec for rec, _ in members]
    ranked = sorted(recs, key=lambda r: (-r["zero_count"], r["term_key"]))
    rep = ranked[0]
    zero_count = sum(r["zero_count"] for r in recs)
    unique_browsers = max(r["unique_browsers"] for r in recs)
    weighted = sum(r["researched_rate"] * r["zero_count"] for r in recs)
    researched_rate = (weighted / zero_count) if zero_count else 0.0
    rows = sum(r["rows"] for r in recs)
    hub = next((r["hub"] for r in ranked if r.get("hub")), None)
    game = next((r["game"] for r in ranked if r.get("game")), None)
    days_values = [recency_map[k] for k in recency_map if k in forms]
    days = min(days_values) if days_values else None
    cluster_key = Canonicalizer.key_of(forms[rep["term_key"]])
    member_terms = []
    for rec, mode in sorted(members, key=lambda m: (-m[0]["zero_count"], m[0]["term_key"])):
        member_terms.append({
            "term": rec["term"],
            "term_key": rec["term_key"],
            "zero_count": rec["zero_count"],
            "unique_browsers": rec["unique_browsers"],
            "days_since_last_seen": recency_map.get(rec["term_key"]),
            "match": mode,
        })
    return {
        "term": rep["term"],
        "term_key": rep["term_key"],
        "term_norm": rep["term_norm"],
        "zero_count": zero_count,
        "unique_browsers": unique_browsers,
        "unique_browsers_assumed": all(r["unique_browsers_assumed"] for r in recs),
        "researched_rate": researched_rate,
        "rows": rows,
        "hub": hub,
        "game": game,
        "days_since_last_seen": days,
        "cluster_id": "cl-" + _digest(cluster_key)[:8],
        "cluster_key": cluster_key,
        "cluster_display_key": Canonicalizer.strip_key_of(forms[rep["term_key"]]),
        "member_count": len(recs),
        "member_terms": member_terms,
        "merged_variants": len(recs) - 1,
    }


# --------------------------------------------------------------------------- #
# 점수 v2 — 빈도 + 최근성 + 게임 허브 매핑
# --------------------------------------------------------------------------- #
def recency_bonus(days: int | None, v2_rules: dict) -> tuple[float, str]:
    recency_cfg = v2_rules.get("recency") or {}
    if days is None:
        missing = recency_cfg.get("missing") or {}
        return float(missing.get("bonus", 0.0)), str(missing.get("label") or "최근성 정보 없음")
    for tier in recency_cfg.get("tiers") or []:
        if days <= int(tier.get("max_days")):
            return float(tier.get("bonus", 0.0)), str(tier.get("label") or f"최근 {tier.get('max_days')}일")
    missing = recency_cfg.get("missing") or {}
    return float(missing.get("bonus", 0.0)), str(missing.get("label") or "최근성 정보 없음")


def grade_for(score: float, scoring: dict) -> str:
    grade = scoring["grade_order"][-1]
    for entry in scoring.get("grades") or []:
        if score >= float(entry["min_score"]):
            grade = entry["grade"]
            break
    return grade


def score_cluster(rec: dict, v2_rules: dict, hub_mapped: bool) -> tuple[float, str, dict]:
    scoring = v2_rules["scoring"]
    weights = scoring["weights"]
    digits = int(scoring.get("round_digits", 2))
    base_value = (
        Decimal(rec["zero_count"]) * Decimal(str(weights["zero_count"]))
        + Decimal(rec["unique_browsers"]) * Decimal(str(weights["unique_browsers"]))
        + Decimal(str(round(rec["researched_rate"], 6))) * Decimal(str(weights["researched_rate"]))
    )
    base = zrc.round_half_up(base_value, digits)
    bonus, bonus_label = recency_bonus(rec.get("days_since_last_seen"), v2_rules)
    hub_bonus = float(scoring.get("hub_bonus", 0.0)) if hub_mapped else 0.0
    total = zrc.round_half_up(
        base_value + Decimal(str(bonus)) + Decimal(str(hub_bonus)), digits
    )
    grade = grade_for(total, scoring)
    breakdown = {
        "base": base,
        "recency_bonus": bonus,
        "recency_label": bonus_label,
        "recency_days": rec.get("days_since_last_seen"),
        "hub_bonus": hub_bonus,
        "hub_mapped": hub_mapped,
    }
    return total, grade, breakdown


# --------------------------------------------------------------------------- #
# 분류 v2 — 129-A 트리아지 규칙을 클러스터 레코드 + v2 점수에 적용
# --------------------------------------------------------------------------- #
def _cluster_meta(rec: dict) -> dict:
    return {
        "cluster_id": rec["cluster_id"],
        "cluster_key": rec["cluster_key"],
        "canonical_key": rec["cluster_display_key"],
        "member_count": rec["member_count"],
        "merged_variants": rec["merged_variants"],
        "member_terms": rec["member_terms"],
    }


def _base_item(rec: dict, base_rules: dict, v2_rules: dict, classification: str, score: float,
               grade: str, breakdown: dict, hub: str | None, hub_source: str,
               reason: str | None, prior: dict | None) -> dict:
    item = {
        "id": zrc._item_id(classification, rec["term_key"]),
        "classification": classification,
        "grade": grade,
        "score": score,
        "score_breakdown": breakdown,
        "term": rec["term"],
        "term_key": rec["term_key"],
        "hub": hub,
        "hub_source": hub_source,
        "zero_count": rec["zero_count"],
        "unique_browsers": rec["unique_browsers"],
        "unique_browsers_assumed": rec["unique_browsers_assumed"],
        "researched_rate": round(rec["researched_rate"], 4),
        "merged_rows": rec["rows"],
        "days_since_last_seen": rec.get("days_since_last_seen"),
        "reason": reason,
        "data_status": v2_rules["data_status"]["label"],
        "cluster": _cluster_meta(rec),
    }
    if prior:
        item["prior"] = {"rank": prior.get("rank"), "action": prior.get("action"), "status": prior.get("status")}
    return item


def classify_cluster(rec: dict, base_rules: dict, v2_rules: dict, index: zrc.Index,
                     matching: zrc.Matching, prior_map: dict[str, dict]) -> dict:
    triage = base_rules["triage"]
    prior = prior_map.get(rec["term_key"])
    prior_hub = prior.get("hub") if prior and prior.get("hub") in index.hub_targets else None

    derived_hub, hub_key = zrc.detect_hub(index, rec["term_norm"])
    if rec.get("hub") and rec["hub"] in index.hub_targets:
        hub, hub_source = rec["hub"], "input"
    elif derived_hub:
        hub, hub_source = derived_hub, "derived"
    elif prior_hub:
        hub, hub_source = prior_hub, "prior_draft"
    else:
        hub, hub_source = None, "none"

    hub_mapped = hub is not None and hub in index.hub_targets
    score, grade, breakdown = score_cluster(rec, v2_rules, hub_mapped)

    def ignore(reason: str, **extra) -> dict:
        item = _base_item(rec, base_rules, v2_rules, "ignore_or_out_of_scope", score, grade,
                          breakdown, hub, hub_source, reason, prior)
        item.update(extra)
        return item

    # 0) 이미 검색으로 해결되는 검색어 (129-A 와 같은 규칙)
    cover = zrc.find_cover(index, rec["term_norm"])
    if cover is not None:
        return ignore("already_covered",
                      covered_by={"id": cover.id, "kind": cover.kind, "title": cover.title, "url": cover.url})

    # 1) 1회성 노이즈 게이트
    noise = triage["noise_gate"]
    if rec["zero_count"] <= int(noise["max_zero_count"]) and rec["unique_browsers"] <= int(noise["max_unique_browsers"]):
        return ignore("one_off_noise")

    # 2) Stage 1 — alias_add
    if hub is not None:
        hub_toks = zrc.hub_tokens(index, rec["term_norm"], hub)
        remainder = [tok for tok in rec["term_norm"].split() if tok not in hub_toks]
    else:
        remainder = rec["term_norm"].split()
    candidate = zrc.find_alias_candidate(index, matching, hub, remainder)
    if candidate is not None:
        target, pieces = candidate
        reason = zrc.alias_reason(pieces)
        item = _base_item(rec, base_rules, v2_rules, "alias_add", score, grade, breakdown,
                          hub, hub_source, reason, prior)
        item["target"] = {"id": target.id, "kind": target.kind, "title": target.title, "url": target.url}
        item["evidence"] = {
            "matched_tokens": [{"token": tok, "kind": m["kind"], "detail": m.get("detail"), "via": m.get("via")}
                               for tok, m in pieces],
            "hub_key": hub_key,
        }
        item["proposal"] = {
            "operation": "append_if_absent",
            "file": target.proposal_file,
            "pointer": target.proposal_pointer,
            "aliases_to_add": [rec["term"]],
            "requires_human_review": True,
        }
        item["status"] = "draft"
        item["auto_publish"] = False
        return item

    # 3) Stage 2 — faq_add
    faq_pattern = matching.faq_intent(rec["term"], rec["term_norm"])
    if faq_pattern:
        faq_target: zrc.Target | None = None
        if hub is not None:
            guides = [t for t in index.targets if t.kind == "guide" and t.hub == hub]
            for guide in guides:
                if any(zrc.token_place(guide, tok) for tok in remainder):
                    faq_target = guide
                    break
            if faq_target is None:
                faq_target = index.hub_targets.get(hub)
        else:
            for guide in index.targets:
                if guide.kind == "guide" and any(zrc.token_place(guide, tok) for tok in remainder):
                    faq_target = guide
                    break
        if faq_target is not None:
            item = _base_item(rec, base_rules, v2_rules, "faq_add", score, grade, breakdown,
                              hub, hub_source, "faq_intent", prior)
            item["target"] = {"id": faq_target.id, "kind": faq_target.kind, "title": faq_target.title, "url": faq_target.url}
            item["evidence"] = {"faq_intent_pattern": faq_pattern, "matched_tokens": remainder}
            if faq_target.kind == "guide":
                prop_file, pointer = f"data/guides/{faq_target.slug}.json", "faq[]"
            else:
                prop_file, pointer = "data/seo-related.json", f"faq.{hub}"
            item["proposal"] = {
                "operation": "append_faq_draft",
                "file": prop_file,
                "pointer": pointer,
                "draft_question": rec["term"],
                "answer_lines": [],
                "answer_status": triage["stages"]["faq_add"].get("answer_status", "needs_official_source"),
                "requires_human_review": True,
            }
            item["status"] = "draft"
            item["auto_publish"] = False
            return item

    # 4) Stage 3 — new_guide_draft
    stage = triage["stages"]["new_guide_draft"]
    demand = stage["demand"]
    excluded_hubs = set(stage.get("guide_excluded_hubs") or [])
    if hub is None:
        return ignore("unrelated_keyword")
    if hub in excluded_hubs:
        return ignore("out_of_scope_hub")
    demand_ok = (
        rec["zero_count"] >= int(demand["min_zero_count"])
        and (score >= float(demand["min_score"]) or rec["researched_rate"] >= float(demand["or_min_researched_rate"]))
    )
    if not demand_ok:
        return ignore("low_demand")
    hold = bool(prior and prior.get("status") in (stage.get("hold_on_prior_statuses") or []))
    slug = f"zero-draft-{hub}-{_digest(rec['term_key'])[:8]}"
    item = _base_item(rec, base_rules, v2_rules, "new_guide_draft", score, grade, breakdown,
                      hub, hub_source, "demand_threshold_met", prior)
    item["target"] = {"id": f"new:guide:{hub}", "kind": "new_guide", "title": index.hub_names.get(hub, hub), "url": None}
    item["evidence"] = {"hub_key": hub_key, "remainder_tokens": remainder}
    item["proposal"] = {
        "operation": "create_draft",
        "file": f"data/guides/{slug}.json",
        "slug_suggestion": slug,
        "title_suggestion": {"ko": f"{rec['term']} 가이드"},
        "status": "draft",
        "auto_publish": False,
        "hold": hold,
        "hold_reason": f"prior_118a_{prior.get('status')}" if hold else None,
        "requires_human_review": True,
    }
    item["status"] = "draft"
    item["auto_publish"] = False
    return item


# --------------------------------------------------------------------------- #
# 큐레이션 실행
# --------------------------------------------------------------------------- #
def curate_v2(input_path: pathlib.Path, base_rules: dict, v2_rules: dict, index: zrc.Index,
              prior_map: dict[str, dict], fmt: str = "auto", as_of: str | None = None,
              top_n: int | None = None) -> dict:
    as_of_dt = parse_as_of(as_of)
    rows, input_kind = zrc.load_rows(input_path, fmt)
    prep = zrc.preprocess(rows, base_rules)
    records = prep["records"]
    excluded = prep["excluded"]
    matching = zrc.Matching(base_rules, index)
    recency_map = extract_recency(rows, base_rules, v2_rules, as_of_dt)
    canonicalizer = Canonicalizer(base_rules, v2_rules, index)

    raw_clusters = cluster_records(records, canonicalizer, matching)
    clusters = [aggregate_cluster(c["members"], c["forms"], recency_map) for c in raw_clusters]

    queues: dict[str, list[dict]] = {name: [] for name in CLASSIFICATIONS}
    cluster_rows: list[dict] = []
    for rec in clusters:
        item = classify_cluster(rec, base_rules, v2_rules, index, matching, prior_map)
        queues[item["classification"]].append(item)
        cluster_rows.append({
            "cluster_id": rec["cluster_id"],
            "cluster_key": rec["cluster_key"],
            "canonical_key": rec["cluster_display_key"],
            "term": rec["term"],
            "term_key": rec["term_key"],
            "hub": item.get("hub"),
            "hub_source": item.get("hub_source"),
            "zero_count": rec["zero_count"],
            "unique_browsers": rec["unique_browsers"],
            "researched_rate": round(rec["researched_rate"], 4),
            "days_since_last_seen": rec["days_since_last_seen"],
            "member_count": rec["member_count"],
            "merged_variants": rec["merged_variants"],
            "member_terms": rec["member_terms"],
            "score": item["score"],
            "score_breakdown": item["score_breakdown"],
            "grade": item["grade"],
            "classification": item["classification"],
            "reason": item.get("reason"),
            "item_id": item["id"],
        })

    grade_rank = {g: i for i, g in enumerate(v2_rules["scoring"]["grade_order"])}

    def sort_key(entry: dict):
        return (grade_rank.get(entry.get("grade"), 99), -float(entry.get("score", 0.0)), entry["term_key"])

    for name in CLASSIFICATIONS:
        queues[name].sort(key=sort_key)
    cluster_rows.sort(key=sort_key)

    limit = int(top_n if top_n is not None else v2_rules.get("top_n", 20))
    top_clusters = []
    for rank, row in enumerate(cluster_rows[:limit], start=1):
        entry = {
            "rank": rank,
            "cluster_id": row["cluster_id"],
            "term": row["term"],
            "term_key": row["term_key"],
            "hub": row["hub"],
            "zero_count": row["zero_count"],
            "unique_browsers": row["unique_browsers"],
            "days_since_last_seen": row["days_since_last_seen"],
            "member_count": row["member_count"],
            "member_terms": [m["term"] for m in row["member_terms"]],
            "score": row["score"],
            "grade": row["grade"],
            "classification": row["classification"],
            "reason": row["reason"],
        }
        if row["classification"] in ACTIONABLE:
            entry["status"] = "draft"
            entry["auto_publish"] = False
        top_clusters.append(entry)

    by_grade = {g: 0 for g in v2_rules["scoring"]["grade_order"]}
    actionable_total = 0
    for name in ACTIONABLE:
        for item in queues[name]:
            actionable_total += 1
            by_grade[item["grade"]] = by_grade.get(item["grade"], 0) + 1
    ignore_reasons: dict[str, int] = {}
    for item in queues["ignore_or_out_of_scope"]:
        ignore_reasons[item["reason"]] = ignore_reasons.get(item["reason"], 0) + 1
    merged_variants = sum(c["merged_variants"] for c in clusters)

    result = {
        "schema_version": "2.0.0",
        "kind": "nexa-zero-result-curation-queue-v2",
        "engine": {
            "name": "curate_zero_results_v2",
            "base_engine": "scripts/zero_result_curator.py (129-A)",
            "base_engine_sha256": sha256_file(SCRIPTS_DIR / "zero_result_curator.py"),
        },
        "policy": {
            "policy_id": v2_rules["policy_id"],
            "revision": v2_rules["revision"],
            "rules_path": DEFAULT_V2_RULES_PATH,
            "base_policy_id": base_rules["policy_id"],
            "base_revision": base_rules["revision"],
            "execution_mode": v2_rules["execution_mode"],
        },
        "status": "draft",
        "auto_publish": False,
        "generated_at": kst_iso(as_of_dt),
        "input": {
            "file": str(input_path.name),
            "format": input_kind,
            "rows": len(rows),
            "data_status": v2_rules["data_status"]["label"],
            "live_zero_result_raw": v2_rules["data_status"]["live_zero_result_raw"],
            "note": v2_rules["data_status"]["note"],
        },
        "index_snapshot": {
            "read_only": True,
            "counts": index.counts,
            "source_sha256": index.source_hashes,
        },
        "normalization": {
            "max_term_len": pii_guard.MAX_LEN,
            "pii_detector": "scripts/search_pii_guard.pii_kinds",
            "canonical_lookup_size": len(canonicalizer.lookup),
            "max_phrase_tokens": canonicalizer.max_phrase,
            "recency_terms": len(recency_map),
        },
        "scoring": {
            "formula": v2_rules["scoring"]["formula"],
            "weights": v2_rules["scoring"]["weights"],
            "hub_bonus": v2_rules["scoring"].get("hub_bonus", 0.0),
            "recency_tiers": (v2_rules.get("recency") or {}).get("tiers") or [],
            "grades": v2_rules["scoring"]["grades"],
            "top_n": limit,
        },
        "summary": {
            "input_rows": len(rows),
            "triage_rows": len(records),
            "clusters": len(clusters),
            "merged_variants": merged_variants,
            "top_n": limit,
            "actionable_total": actionable_total,
            "by_classification": {name: len(queues[name]) for name in CLASSIFICATIONS},
            "by_grade_actionable": by_grade,
            "ignore_reasons": ignore_reasons,
            "dropped_invalid": excluded["dropped_invalid"],
            "dropped_is_test": excluded["dropped_is_test"],
            "dropped_pii_rows": excluded["dropped_pii_rows"],
            "excluded_single_char": len(excluded["excluded_single_char"]),
            "duplicates_merged": excluded["duplicates_merged"],
        },
        "top_clusters": top_clusters,
        "queues": queues,
        "clusters": cluster_rows,
        "excluded": excluded,
        "guardrails": {
            "auto_publish": False,
            "draft_status_forced": "draft",
            "forbidden_statuses": v2_rules["guardrails"].get("forbidden_statuses") or [],
            "mutates_source_data": False,
            "forbid_raw_pii_in_output": True,
            "requires_human_review": True,
        },
        "limits": list(v2_rules.get("limits") or []),
    }
    return result


# --------------------------------------------------------------------------- #
# 가드레일 검사 — draft 강제 · PII 잔존 · 금지 status
# --------------------------------------------------------------------------- #
def _walk_statuses(node: Any, path: str = "$") -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            child = f"{path}.{key}"
            if key == "status":
                found.append((child, value))
            else:
                found.extend(_walk_statuses(value, child))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.extend(_walk_statuses(value, f"{path}[{i}]"))
    return found


def _term_texts(result: dict) -> list[tuple[str, str]]:
    """PII 잔존 검사 대상 — 검색어가 실려 나가는 필드만 모은다.

    해시(sha256)·id·경로처럼 검색어가 아닌 문자열은 제외한다(16진수 해시가 전화 패턴에
    오인되는 것을 막기 위함). 검색어 필드는 모두 PII 검사 뒤 출력되는 값이라 원문 PII 가
    새어 나오면 여기서 잡힌다.
    """
    out: list[tuple[str, str]] = []

    def add(path: str, value: Any) -> None:
        if isinstance(value, str) and value:
            out.append((path, value))

    def add_cluster(path: str, cluster: Any) -> None:
        if not isinstance(cluster, dict):
            return
        for i, member in enumerate(cluster.get("member_terms") or []):
            if isinstance(member, dict):
                add(f"{path}.member_terms[{i}].term", member.get("term"))

    for name in CLASSIFICATIONS:
        for i, item in enumerate((result.get("queues") or {}).get(name) or []):
            base = f"$.queues.{name}[{i}]"
            add(f"{base}.term", item.get("term"))
            add_cluster(base, item.get("cluster"))
            proposal = item.get("proposal") or {}
            add(f"{base}.proposal.draft_question", proposal.get("draft_question"))
            for j, alias in enumerate(proposal.get("aliases_to_add") or []):
                add(f"{base}.proposal.aliases_to_add[{j}]", alias)
            title = proposal.get("title_suggestion") or {}
            if isinstance(title, dict):
                for lang, value in title.items():
                    add(f"{base}.proposal.title_suggestion.{lang}", value)
    for i, row in enumerate(result.get("top_clusters") or []):
        add(f"$.top_clusters[{i}].term", row.get("term"))
        for j, term in enumerate(row.get("member_terms") or []):
            add(f"$.top_clusters[{i}].member_terms[{j}]", term)
    for i, row in enumerate(result.get("clusters") or []):
        add(f"$.clusters[{i}].term", row.get("term"))
        for j, member in enumerate(row.get("member_terms") or []):
            if isinstance(member, dict):
                add(f"$.clusters[{i}].member_terms[{j}].term", member.get("term"))
    excluded = result.get("excluded") or {}
    for i, entry in enumerate(excluded.get("dropped_pii") or []):
        add(f"$.excluded.dropped_pii[{i}].masked_term", entry.get("masked_term"))
    for i, entry in enumerate(excluded.get("excluded_single_char") or []):
        add(f"$.excluded.excluded_single_char[{i}].term", entry.get("term"))
    return out


def check_guardrails(result: dict) -> list[str]:
    problems: list[str] = []
    if result.get("status") != "draft":
        problems.append(f"top-level status 가 draft 가 아님: {result.get('status')!r}")
    if result.get("auto_publish") is not False:
        problems.append("top-level auto_publish 가 false 가 아님")
    forbidden = set((result.get("guardrails") or {}).get("forbidden_statuses") or [])
    for path, value in _walk_statuses(result):
        if value in forbidden:
            problems.append(f"{path}: 금지 status {value!r}")
    for name in CLASSIFICATIONS:
        for item in (result.get("queues") or {}).get(name) or []:
            if name in ACTIONABLE:
                if item.get("status") != "draft":
                    problems.append(f"{item.get('id')}: status 가 draft 가 아님({item.get('status')!r})")
                if item.get("auto_publish") is not False:
                    problems.append(f"{item.get('id')}: auto_publish 가 false 가 아님")
            if item.get("classification") in ACTIONABLE and item.get("status") != "draft":
                problems.append(f"{item.get('id')}: 실행 항목인데 status 가 draft 가 아님")
    for entry in result.get("top_clusters") or []:
        if entry.get("classification") in ACTIONABLE:
            if entry.get("status") != "draft" or entry.get("auto_publish") is not False:
                problems.append(f"top_clusters[{entry.get('rank')}]: 실행 항목인데 draft 강제가 아님")
    for path, text in _term_texts(result):
        if pii_guard.pii_kinds(text):
            problems.append(f"{path}: PII 패턴이 남음")
    return problems


# --------------------------------------------------------------------------- #
# Markdown 요약
# --------------------------------------------------------------------------- #
def _cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def markdown_summary(result: dict) -> str:
    summary = result["summary"]
    queues = result["queues"]
    lines: list[str] = []
    lines.append("# 135-A — 0건 검색어 큐레이션 엔진 v2 결과 (draft)")
    lines.append("")
    lines.append(f"- 정책: `{result['policy']['policy_id']}` rev {result['policy']['revision']} "
                 f"(base `{result['policy']['base_policy_id']}`) · 모드: **{result['policy']['execution_mode']}** · "
                 f"생성: {result['generated_at']}")
    lines.append(f"- 입력: `{result['input']['file']}` ({result['input']['format']}, {result['input']['rows']}행) · "
                 f"데이터 상태: **{result['input']['data_status']}** (실측 0건 원문 {result['input']['live_zero_result_raw']})")
    lines.append("- **자동 공개 금지** — 산출 항목은 모두 `status: draft`, `auto_publish: false`. 어떤 원본 데이터도 수정하지 않는다.")
    lines.append(f"- 스코어: `{result['scoring']['formula']}` (top {result['scoring']['top_n']})")
    lines.append("")
    lines.append("## 1. 요약")
    lines.append("")
    lines.append("| 항목 | 수 |")
    lines.append("|---|---:|")
    lines.append(f"| 입력 행 | {summary['input_rows']} |")
    lines.append(f"| 트리아지 대상(행 통합 후) | {summary['triage_rows']} |")
    lines.append(f"| 클러스터 | {summary['clusters']} (변형 병합 {summary['merged_variants']}) |")
    lines.append(f"| 실행 큐 합계 (alias+faq+guide) | {summary['actionable_total']} |")
    for name in CLASSIFICATIONS:
        lines.append(f"| `{name}` | {summary['by_classification'].get(name, 0)} |")
    lines.append(f"| 제외: is_test | {summary['dropped_is_test']} |")
    lines.append(f"| 제외: PII 마스킹 | {summary['dropped_pii_rows']} |")
    lines.append(f"| 분리: 1자 검색어 | {summary['excluded_single_char']} |")
    lines.append(f"| 통합: 중복 행 | {summary['duplicates_merged']} |")
    lines.append(f"| 폐기: 잘못된 행 | {summary['dropped_invalid']} |")
    lines.append("")
    grades = summary["by_grade_actionable"]
    lines.append("실행 큐 등급 분포: " + " · ".join(f"**{g}** {grades.get(g, 0)}" for g in ("P0", "P1", "P2")))
    lines.append("")
    lines.append(f"## 2. TOP {len(result['top_clusters'])} 클러스터")
    lines.append("")
    if not result["top_clusters"]:
        lines.append("_항목 없음_")
    else:
        lines.append("| 순위 | 등급 | 점수 | 대표 검색어 | 변형 | 빈도 | 최근성(일) | 허브 | 분류 | 사유 |")
        lines.append("|---:|---|---:|---|---:|---:|---:|---|---|---|")
        for row in result["top_clusters"]:
            lines.append(f"| {row['rank']} | {row['grade']} | {row['score']:.2f} | `{_cell(row['term'])}` | "
                         f"{row['member_count']} | {row['zero_count']} | {row['days_since_last_seen'] if row['days_since_last_seen'] is not None else '-'} | "
                         f"{row['hub'] or '-'} | {row['classification']} | {row.get('reason') or '-'} |")
    lines.append("")
    lines.append("## 3. 실행 큐")
    lines.append("")
    for name, heading in (("alias_add", "3.1 alias_add — 별칭 보강 제안"),
                          ("faq_add", "3.2 faq_add — FAQ 초안 큐"),
                          ("new_guide_draft", "3.3 new_guide_draft — 신규 가이드 초안 큐 (status=draft)")):
        lines.append(f"### {heading}")
        lines.append("")
        items = queues.get(name) or []
        if not items:
            lines.append("_해당 항목 없음_")
            lines.append("")
            continue
        lines.append("| 등급 | 점수 | 대표 검색어 | 변형 | 허브 | 사유 | 대상·제안 |")
        lines.append("|---|---:|---|---:|---|---|---|")
        for item in items:
            target = item.get("target") or {}
            proposal = item.get("proposal") or {}
            if name == "alias_add":
                detail = f"{target.get('title')} ({target.get('id')}) ← 별칭 `{_cell(item.get('term'))}`"
            elif name == "faq_add":
                detail = f"{target.get('title')} FAQ ← 문항 초안 (답변 {proposal.get('answer_status')})"
            else:
                hold = " · HOLD " + str(proposal.get("hold_reason")) if proposal.get("hold") else ""
                detail = f"초안 슬러그 `{proposal.get('slug_suggestion')}`{hold}"
            lines.append(f"| {item['grade']} | {item['score']:.2f} | `{_cell(item.get('term'))}` | "
                         f"{(item.get('cluster') or {}).get('member_count', 1)} | {item.get('hub') or '-'} | "
                         f"{item.get('reason')} | {_cell(detail)} |")
        lines.append("")
    lines.append("### 3.4 ignore_or_out_of_scope — 실행 제외")
    lines.append("")
    reasons = summary.get("ignore_reasons") or {}
    if not reasons:
        lines.append("_해당 항목 없음_")
    else:
        lines.append("| 사유 | 수 |")
        lines.append("|---|---:|")
        for reason, count in sorted(reasons.items()):
            lines.append(f"| `{reason}` | {count} |")
        lines.append("")
        lines.append("| 등급 | 점수 | 대표 검색어 | 변형 | 허브 | 사유 | 근거 |")
        lines.append("|---|---:|---|---:|---|---|---|")
        for item in queues.get("ignore_or_out_of_scope") or []:
            evidence = ""
            if item.get("covered_by"):
                cb = item["covered_by"]
                evidence = f"이미 해결: {cb.get('title')} ({cb.get('id')})"
            lines.append(f"| {item['grade']} | {item['score']:.2f} | `{_cell(item.get('term'))}` | "
                         f"{(item.get('cluster') or {}).get('member_count', 1)} | {item.get('hub') or '-'} | "
                         f"{item.get('reason')} | {_cell(evidence)} |")
    lines.append("")
    lines.append("## 4. 클러스터 병합 내역")
    lines.append("")
    merged = [c for c in result.get("clusters") or [] if c["member_count"] > 1]
    if not merged:
        lines.append("_병합된 변형 없음_")
    else:
        lines.append("| 클러스터 | 대표 검색어 | 변형 수 | 구성원 |")
        lines.append("|---|---|---:|---|")
        for c in merged:
            members = ", ".join(f"`{_cell(m['term'])}`({m['match']})" for m in c["member_terms"])
            lines.append(f"| `{c['cluster_id']}` | `{_cell(c['term'])}` | {c['member_count']} | {members} |")
    lines.append("")
    lines.append("## 5. 제외·분리 내역")
    lines.append("")
    pii_entries = result["excluded"].get("dropped_pii") or []
    lines.append(f"- is_test 제외: **{summary['dropped_is_test']}행**")
    lines.append(f"- PII 마스킹·제외: **{summary['dropped_pii_rows']}행** — 원문은 출력하지 않음"
                 + ((" · " + ", ".join(f"`{e['masked_term']}` ×{e['rows']}" for e in pii_entries)) if pii_entries else ""))
    single = result["excluded"].get("excluded_single_char") or []
    lines.append(f"- 1자 검색어 분리(트리아지 미포함): **{len(single)}건**"
                 + ((" · " + ", ".join(f"`{_cell(e['term'])}` ×{e['zero_count']}" for e in single[:20])) if single else ""))
    lines.append(f"- 중복 행 통합: **{summary['duplicates_merged']}행** · 잘못된 행 폐기: **{summary['dropped_invalid']}행**")
    lines.append("")
    lines.append("## 6. 가드레일")
    lines.append("")
    lines.append("- `auto_publish: false` · `status: draft` 강제 — 자동 공개·자동 병합 없음")
    lines.append("- 읽기 전용 — `data/apps.json` · `data/guides/*.json` · `data/tool-pages.json` · missions.json · 118-A 초안 무수정")
    lines.append("- PII — `scripts/search_pii_guard.pii_kinds` 검사(80자 절단 전) → 원문 전체를 `[PII:kind]` 로 치환하고 큐 제외")
    lines.append("")
    lines.append("## 7. 한계")
    lines.append("")
    for limit in result.get("limits") or []:
        lines.append(f"- {limit}")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NEXA 135-A 결과 0건 검색어 큐레이션 엔진 v2 (draft 전용·읽기 전용)")
    parser.add_argument("--input", required=True, help="0건 검색어 집계 JSON/CSV 또는 118-A 초안(top20)")
    parser.add_argument("--format", default="auto", choices=("auto", "json", "csv", "draft118a"),
                        help="입력 형식 (기본 auto)")
    parser.add_argument("--rules", default=None, help=f"v2 정책 JSON 경로 (기본 repo/{DEFAULT_V2_RULES_PATH})")
    parser.add_argument("--base-rules", default=None, help=f"129-A 정책 JSON 경로 (기본 repo/{DEFAULT_BASE_RULES_PATH})")
    parser.add_argument("--repo-root", default=None, help="저장소 루트 (기본: 이 스크립트의 상위 폴더)")
    parser.add_argument("--prior-draft", default=None,
                        help=f"참고용 118-A 초안 경로 (기본 repo/{DEFAULT_PRIOR_DRAFT}; 'none' 이면 사용 안 함)")
    parser.add_argument("--top", type=int, default=None, help="top_clusters 수 (기본 v2 정책 top_n=20)")
    parser.add_argument("--out-json", default=None, help="draft 큐 JSON 출력 경로")
    parser.add_argument("--out-md", default=None, help="Markdown 요약 출력 경로")
    parser.add_argument("--as-of", default=None, help="기준 시각·generated_at 고정값 (ISO 8601 / 'YYYY-MM-DD HH:MM', KST)")
    parser.add_argument("--strict", action="store_true", help="가드레일 위반 시 exit 1")
    parser.add_argument("--quiet", action="store_true", help="표준출력 요약 생략")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = pathlib.Path(args.repo_root).resolve() if args.repo_root else ROOT

    def resolve(value: str | None, default_rel: str) -> pathlib.Path:
        if value:
            path = pathlib.Path(value)
            return path if path.is_absolute() else repo_root / path
        return repo_root / default_rel

    v2_rules = json.loads(resolve(args.rules, DEFAULT_V2_RULES_PATH).read_text(encoding="utf-8"))
    base_rules = json.loads(resolve(args.base_rules, DEFAULT_BASE_RULES_PATH).read_text(encoding="utf-8"))

    input_path = pathlib.Path(args.input)
    if not input_path.is_absolute():
        cwd_candidate = pathlib.Path.cwd() / input_path
        input_path = cwd_candidate if cwd_candidate.is_file() else repo_root / input_path

    if args.prior_draft == "none":
        prior_path: pathlib.Path | None = None
    elif args.prior_draft:
        prior_path = resolve(args.prior_draft, DEFAULT_PRIOR_DRAFT)
    else:
        prior_path = repo_root / DEFAULT_PRIOR_DRAFT
    prior_map = zrc.load_prior_draft(prior_path)

    index = zrc.load_index(repo_root)
    result = curate_v2(input_path, base_rules, v2_rules, index, prior_map,
                       fmt=args.format, as_of=args.as_of, top_n=args.top)
    markdown = markdown_summary(result)

    problems = check_guardrails(result)
    if problems and args.strict:
        for problem in problems:
            print(f"[guardrail] {problem}", file=sys.stderr)
        return 1

    if args.out_json:
        out_json = pathlib.Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.out_md:
        out_md = pathlib.Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(markdown, encoding="utf-8")
    if not args.quiet and not args.out_json and not args.out_md:
        print(markdown)
    elif not args.quiet:
        s = result["summary"]
        print(f"[135a-v2] rows={s['input_rows']} triage={s['triage_rows']} clusters={s['clusters']} "
              f"merged={s['merged_variants']} actionable={s['actionable_total']} "
              f"alias={s['by_classification']['alias_add']} faq={s['by_classification']['faq_add']} "
              f"guide={s['by_classification']['new_guide_draft']} "
              f"ignore={s['by_classification']['ignore_or_out_of_scope']} "
              f"pii={s['dropped_pii_rows']} single_char={s['excluded_single_char']} dup={s['duplicates_merged']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
