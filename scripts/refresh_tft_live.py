#!/usr/bin/env python3
"""246-A TFT 실시간 메타 갱신 파이프라인 — 수집 → 검증 → 델타 → `tft-live-meta.json` 원자적 갱신.

무엇을 하는가 (순서 고정)
-------------------------
1) 수집  `scripts/sync_tft_meta.py --write`            Data Dragon + OP.GG 라이브 수집 → data/tft/meta.json
     · `--update-hub` 는 **절대 쓰지 않는다**(site/extra/tft/index.html 은 뮤즈 246-B 독점).
     · `--offline` 이면 캐시만으로 재정규화한다(네트워크 없음).
2) 델타  `scripts/compute_meta_deltas.py --write`       data/generated/meta-deltas.json 재계산
2.5) 스냅샷 `data/meta-snapshots/tft-YYYY-MM-DD.json` 247-A — 오늘자 일별 스냅샷 자동 저장
     · 오늘(KST) 날짜 스냅샷이 비교 기준은 아니다 — compute_meta_deltas 는 "오늘 이전 날짜의 가장 최신" 스냅샷을 기준으로 삼는다.
       그래서 오늘 저장된 이 파일은 내일부터 직전 기준이 된다(일별 롤링).
3) 정규화 `build_live_meta_payload()`                  data/generated/tft-live-meta.json (공통 JSON 계약 v1.1)
4) 검증  `validate_live_meta_payload()`                계약 스키마·타입·정직 규칙(추측 0건) — v1.0 응답도 하위 호환으로 통과
5) 원자적 쓰기 `atomic_write_json()`                    같은 디렉터리 임시 파일 → fsync → os.replace

안전장치 (원자성)
-----------------
- 1)~4) 중 어느 단계든 실패하면 **시작 전에 백업한 파일들을 그대로 되돌린다** —
  data/tft/meta.json · data/generated/meta-deltas.json · data/generated/tft-live-meta.json · 오늘자 스냅샷(있으면).
  즉 실패 시 "기존 파일 무훼손 유지" 이고 종료 코드는 2 다.
- 수치를 지어내지 않는다. OP.GG 와 매칭되지 않아 sync 가 problems 를 내면 실패로 간주하고 되돌린다.
- static 스냅샷은 `source: "static-snapshot"`, `is_live: false`, `stale_fallback: false` 로 기록한다.
- 이 스크립트는 커밋·푸시·배포를 하지 않는다(3시간 주기 워크플로는 패치 파일 참고).

사용 예
-------
  python3 scripts/refresh_tft_live.py            # 라이브 수집 → 전부 갱신
  python3 scripts/refresh_tft_live.py --with-ssot-fill  # 267-A: 수집 직후 265-A SSOT 보강도 같은 흐름으로
  python3 scripts/refresh_tft_live.py --json     # 기계 판독용 요약 1줄
  python3 scripts/refresh_tft_live.py --offline  # 캐시만(네트워크 없음 · CI/테스트)
  python3 scripts/refresh_tft_live.py --build-only  # 수집 없이 현재 meta·deltas 로 live-meta 만 재생성
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META_PATH = ROOT / "data" / "tft" / "meta.json"
DELTAS_PATH = ROOT / "data" / "generated" / "meta-deltas.json"
LIVE_PATH = ROOT / "data" / "generated" / "tft-live-meta.json"
SNAPSHOT_DIR = ROOT / "data" / "meta-snapshots"
SYNC_SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"
DELTAS_SCRIPT = ROOT / "scripts" / "compute_meta_deltas.py"
# 267-A: --with-ssot-fill 로 265-A SSOT 보강 파이프라인을 같은 흐름에 연결한다.
SSOT_SCRIPT = ROOT / "scripts" / "refresh_tft_ssot_fill.py"
SSOT_FILL_PATH = ROOT / "data" / "tft" / "sources" / "tftanalytics_fill_TFTSet19.json"
SSOT_GRADES_PATH = ROOT / "data" / "tft" / "sources" / "cdragon_tft_augment_grades_ko_kr.json"

KST = timezone(timedelta(hours=9))
# 247-A: 계약 v1.1 = v1.0 + delta_baseline_date("YYYY-MM-DD" | null). v1.0 응답 읽기·검증은 그대로 허용(하위 호환 100%).
SCHEMA_VERSION = "1.1"
SCHEMA_VERSIONS_SUPPORTED = ("1.0", "1.1")
SNAPSHOT_SCHEMA_VERSION = "1.0"
SOURCES = ("riot-api", "opgg-live", "static-snapshot")
CONFIDENCE_VALUES = ("high", "low")
DELTA_KINDS = ("avg_up", "avg_down", "tier_up", "tier_down", "new")
# OP.GG TFT 추천 조합 페이지 기준 — 지역 KR · 플래티넘+ (최근 72시간 집계)
REGION_TIER = "KR/PL+"
# 24시간 이상 지난 스냅샷은 지연(is_stale)으로 표시한다(마스터 246차 "지연(24h+) 배지").
STALE_AFTER_MIN = 24 * 60

SCHEMA_VERSION_OUT = SCHEMA_VERSION


class RefreshError(RuntimeError):
    pass


def kst_now() -> datetime:
    return datetime.now(KST).replace(microsecond=0)


def _parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt


def as_of_kst(as_of: str) -> str:
    """"2026-12-31T12:47:48+09:00" → "2026-12-31 12:47 KST"."""
    return _parse_iso(as_of).astimezone(KST).strftime("%Y-%m-%d %H:%M") + " KST"


def checked_age_min(as_of: str, now: datetime | None = None) -> int:
    now = now or kst_now()
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    delta = (now - _parse_iso(as_of)).total_seconds()
    return max(0, int(round(delta / 60)))


# --------------------------------------------------------------------------- #
# 공통 JSON 계약 v1.0 — 빌더
# --------------------------------------------------------------------------- #
def _delta_kind(item: dict) -> str:
    """compute_meta_deltas 의 TFT 항목 → 계약 kind.

    · new        직전 스냅샷 없음(기준 스냅샷)
    · tier_up    티어 상승 (delta_tier > 0) · tier_down  티어 하락 (delta_tier < 0)
    · avg_up     덱 상승 — 평균 등수 개선(delta_avg < 0, 숫자가 작아짐)
    · avg_down   덱 하락 — 평균 등수 악화(delta_avg > 0, 숫자가 커짐)
    """
    if item.get("trend") == "new" or item.get("baseline_required"):
        return "new"
    dt = item.get("delta_tier")
    if isinstance(dt, (int, float)) and not isinstance(dt, bool):
        if dt > 0:
            return "tier_up"
        if dt < 0:
            return "tier_down"
    dp = item.get("delta_place")
    if isinstance(dp, (int, float)) and not isinstance(dp, bool) and dp != 0:
        return "avg_up" if dp < 0 else "avg_down"
    dr = item.get("delta_rank")
    if isinstance(dr, (int, float)) and not isinstance(dr, bool) and dr != 0:
        return "avg_up" if dr > 0 else "avg_down"
    return "avg_up" if item.get("trend") == "up" else "avg_down"


def build_live_meta_payload(
    meta: dict,
    deltas: dict,
    *,
    now: datetime | None = None,
    source: str = "static-snapshot",
    is_live: bool = False,
    stale_fallback: bool = False,
) -> dict:
    """data/tft/meta.json + data/generated/meta-deltas.json → 계약 v1.0 페이로드."""
    now = now or kst_now()
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    tft = (deltas.get("games") or {}).get("tft") or {}
    delta_items = tft.get("items") or []
    delta_by_id = {it["id"]: it for it in delta_items if isinstance(it, dict) and it.get("id")}

    opgg = meta.get("opgg") or {}
    as_of = str(meta.get("updated_at") or "")
    if not as_of:
        raise RefreshError("data/tft/meta.json 에 updated_at 이 없습니다")
    patch_label = opgg.get("patch_label")
    patch = str(patch_label) if patch_label else str(meta.get("patch_version") or "")
    age = checked_age_min(as_of, now)

    decks: list[dict] = []
    for d in meta.get("decks") or []:
        st = d.get("stats") or {}
        it = delta_by_id.get(d["id"], {})
        match = ((d.get("stats_source") or {}).get("match") or {})
        items: list[str] = []
        for u in d.get("units") or []:
            for name in u.get("items") or []:
                if name not in items:
                    items.append(name)
        decks.append({
            "id": d["id"],
            "name_ko": d.get("name") or d["id"],
            "tier": d.get("tier"),
            "prev_tier": it.get("tier_before", d.get("tier_before")),
            "avg": st.get("avg_place"),
            "prev_avg": it.get("avg_place_before"),
            "delta_avg": it.get("delta_place"),
            "delta_rank": it.get("delta_rank"),
            "games": st.get("games"),
            "pick_rate": st.get("pick_rate"),
            "top4_rate": st.get("top4_rate"),
            "win_rate": st.get("win_rate"),
            "units": [u["name"] for u in d.get("units") or [] if u.get("name")],
            "traits": list(d.get("traits") or []),
            "items": items,
            "confidence": match.get("confidence") or "high",
            "is_new": bool(it.get("trend") == "new" or it.get("baseline_required")),
            # 부가 필드(계약 필수 아님) — 서버사이드 OP.GG 라이브 병합 시 덱↔조합 매칭 키.
            "comp_id": (d.get("stats_source") or {}).get("comp_id"),
            # 259-A: 257-A 팀 플래너 코드 SSOT — 오버레이·실시간 메타 소비자가 바로 쓸 수 있게 전달(미검증은 null·unverified).
            "team_code": d.get("team_code"),
            "team_code_status": d.get("team_code_status"),
        })

    tier_counts: dict[str, int] = {}
    for d in decks:
        tier = str(d.get("tier") or "")
        if tier:
            tier_counts[tier] = tier_counts.get(tier, 0) + 1

    deltas_out: list[dict] = []
    for it in delta_items:
        if not it.get("changed"):
            continue
        deltas_out.append({
            "id": it["id"],
            "name_ko": it.get("name") or it["id"],
            "kind": _delta_kind(it),
            "summary": it.get("summary") or "",
        })

    dd = str(meta.get("ddragon_version") or "")
    patch_desc = str(patch_label) if patch_label else str(meta.get("patch_version") or "")
    note = (
        f"실측 출처 기준 · OP.GG TFT 메타 트렌드 · Data Dragon {dd} · "
        f"패치 {patch_desc} · "
        f"지역/티어 {REGION_TIER} · 미제공 지표는 null(추정치 0)"
    )

    boards = opgg.get("analyzed_boards")
    # 247-A: 델타 기준 날짜 — compute_meta_deltas 가 고른 직전 스냅샷의 날짜(YYYY-MM-DD). 기준 없으면 null.
    tft_meta = deltas.get("games", {}).get("tft") or {}
    if tft_meta.get("delta_baseline_date") is not None:
        delta_baseline_date = tft_meta.get("delta_baseline_date")
    elif isinstance(tft_meta.get("previous_as_of"), str) and len(tft_meta["previous_as_of"]) >= 10:
        delta_baseline_date = tft_meta["previous_as_of"][:10]
    else:
        delta_baseline_date = None
    payload = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "is_live": bool(is_live),
        "stale_fallback": bool(stale_fallback),
        "is_stale": age >= STALE_AFTER_MIN,
        "patch": patch,
        "data_dragon_version": dd,
        "region_tier": REGION_TIER,
        "as_of": as_of,
        "as_of_kst": as_of_kst(as_of),
        "checked_age_min": age,
        "delta_baseline_date": delta_baseline_date,
        "boards": int(boards) if isinstance(boards, (int, float)) and not isinstance(boards, bool) else None,
        "tier_counts": tier_counts,
        "decks": decks,
        "deltas": deltas_out,
        "meta_checked_note": note,
    }
    return payload


# --------------------------------------------------------------------------- #
# 247-A 오늘자 일별 스냅샷 (data/meta-snapshots/tft-YYYY-MM-DD.json)
# --------------------------------------------------------------------------- #
def snapshot_date_of(as_of: str) -> str:
    """"2026-12-31T12:57:10+09:00" → "2026-12-31" (KST 날짜)."""
    return _parse_iso(as_of).astimezone(KST).strftime("%Y-%m-%d")


def build_daily_snapshot(meta: dict) -> tuple[str, dict]:
    """data/tft/meta.json → 오늘자 스냅샷 파일명(tft-YYYY-MM-DD.json)과 내용.

    · compute_meta_deltas.py 가 직전 기준으로 읽을 수 있는 모양(decks[].avg_place·top4_rate·tier …) 그대로 옮긴다.
    · 원본에 없는 값은 지어내지 않는다 — stats 에 없는 값은 None.
    """
    as_of = str(meta.get("updated_at") or "")
    if not as_of:
        raise RefreshError("data/tft/meta.json 에 updated_at 이 없습니다")
    day = snapshot_date_of(as_of)
    opgg = meta.get("opgg") or {}
    decks: list[dict] = []
    for d in meta.get("decks") or []:
        st = d.get("stats") or {}
        src = d.get("stats_source") or {}
        decks.append({
            "id": d["id"],
            "name": d.get("name") or d["id"],
            "tier": d.get("tier"),
            "avg_place": st.get("avg_place"),
            "top4_rate": st.get("top4_rate"),
            "win_rate": st.get("win_rate"),
            "pick_rate": st.get("pick_rate"),
            "games": st.get("games"),
            "comp_id": src.get("comp_id"),
            "confidence": (src.get("match") or {}).get("confidence"),
            "provisional": bool((src.get("match") or {}).get("provisional")),
        })
    if not decks:
        raise RefreshError("data/tft/meta.json 에 decks 가 없습니다")
    payload = {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "game": "tft",
        "kind": "daily-snapshot",
        "snapshot_date": day,
        "as_of": as_of,
        "as_of_kst": as_of_kst(as_of),
        "patch_version": meta.get("patch_version"),
        "patch_label": opgg.get("patch_label"),
        "ddragon_version": meta.get("ddragon_version"),
        "meta_checked": meta.get("meta_checked"),
        "source": "data/tft/meta.json",
        "provenance": {
            "kind": "auto-daily-snapshot",
            "generated_by": "scripts/refresh_tft_live.py",
            "source_file": "data/tft/meta.json",
            "note": "247-A 일별 스냅샷 롤링 — refresh_tft_live.py 가 data/tft/meta.json 에서 그대로 옮겼습니다(추정 0). 같은 날 재실행하면 그날의 최신 값으로 덮어쓰고, 이 날짜가 다음 날의 델타 기준(delta_baseline_date)이 됩니다.",
        },
        "decks": decks,
    }
    return f"tft-{day}.json", payload


# --------------------------------------------------------------------------- #
# 공통 JSON 계약 v1.0 — 검증기
# --------------------------------------------------------------------------- #
REQUIRED_TOP_KEYS = (
    "schema_version", "source", "is_live", "stale_fallback", "is_stale", "patch",
    "data_dragon_version", "region_tier", "as_of", "as_of_kst", "checked_age_min",
    "boards", "tier_counts", "decks", "deltas", "meta_checked_note",
)
# 247-A 계약 v1.1 = v1.0 + delta_baseline_date. v1.0 페이로드는 이 필드가 없어도 유효(하위 호환 100%).
REQUIRED_TOP_KEYS_V11 = REQUIRED_TOP_KEYS + ("delta_baseline_date",)
DATE_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# 259-A: Riot TFT 팀 플래너 코드 형식("02" + 10×3자리 hex + "TFTSet19") — scripts/tft_team_code.py 와 동일 규격.
TEAM_CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
REQUIRED_DECK_KEYS = (
    "id", "name_ko", "tier", "prev_tier", "avg", "prev_avg", "delta_avg", "delta_rank",
    "games", "pick_rate", "top4_rate", "win_rate", "units", "traits", "items",
    "confidence", "is_new",
)
REQUIRED_DELTA_KEYS = ("id", "name_ko", "kind", "summary")


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_live_meta_payload(payload: dict) -> list[str]:
    """계약 위반 목록을 돌려준다(빈 목록 = 통과). 추측·가짜 수치를 잡는다."""
    errs: list[str] = []
    if not isinstance(payload, dict):
        return ["페이로드가 JSON 객체가 아닙니다"]

    def need(cond: bool, msg: str) -> None:
        if not cond:
            errs.append(msg)

    schema_version = payload.get("schema_version")
    need(schema_version in SCHEMA_VERSIONS_SUPPORTED, f"schema_version 이 허용값이 아님: {schema_version!r}")
    top_keys = REQUIRED_TOP_KEYS_V11 if schema_version == "1.1" else REQUIRED_TOP_KEYS
    for key in top_keys:
        need(key in payload, f"최상위 필수 키 누락: {key}")
    if "delta_baseline_date" in payload:
        dbd = payload.get("delta_baseline_date")
        need(dbd is None or (isinstance(dbd, str) and bool(DATE_ISO_RE.match(dbd))),
             f"delta_baseline_date 는 YYYY-MM-DD 또는 null 이어야 함: {dbd!r}")
        if dbd == "":
            errs.append("delta_baseline_date 빈 문자열은 허용되지 않음(null 사용)")
    source = payload.get("source")
    need(source in SOURCES, f"source 가 허용값이 아님: {source!r}")
    for key in ("is_live", "stale_fallback", "is_stale"):
        need(isinstance(payload.get(key), bool), f"{key} 는 bool 이어야 함")
    if source == "static-snapshot":
        need(payload.get("is_live") is False, "static-snapshot 인데 is_live 가 true")
    if source == "opgg-live":
        need(payload.get("is_live") is True, "opgg-live 인데 is_live 가 false")
    need(isinstance(payload.get("patch"), str) and bool(payload.get("patch")), "patch 누락")
    need(isinstance(payload.get("data_dragon_version"), str) and bool(payload.get("data_dragon_version")),
         "data_dragon_version 누락")
    need(isinstance(payload.get("region_tier"), str) and bool(payload.get("region_tier")), "region_tier 누락")
    as_of = payload.get("as_of")
    need(isinstance(as_of, str) and str(as_of).endswith("+09:00"), f"as_of 가 KST ISO 가 아님: {as_of!r}")
    need(isinstance(payload.get("as_of_kst"), str) and str(payload.get("as_of_kst")).endswith("KST"),
         "as_of_kst 형식 오류")
    age = payload.get("checked_age_min")
    need(isinstance(age, int) and not isinstance(age, bool) and age >= 0, "checked_age_min 형식 오류")
    boards = payload.get("boards")
    need(boards is None or (isinstance(boards, int) and not isinstance(boards, bool) and boards >= 0),
         "boards 형식 오류")
    tc = payload.get("tier_counts")
    need(isinstance(tc, dict) and bool(tc), "tier_counts 누락")
    if isinstance(tc, dict):
        for k, v in tc.items():
            need(isinstance(v, int) and not isinstance(v, bool) and v >= 0, f"tier_counts[{k!r}] 형식 오류")
    need(isinstance(payload.get("meta_checked_note"), str) and bool(payload.get("meta_checked_note")),
         "meta_checked_note 누락")

    decks = payload.get("decks")
    need(isinstance(decks, list) and len(decks) > 0, "decks 가 비어 있음")
    ids: list[str] = []
    for i, d in enumerate(decks if isinstance(decks, list) else []):
        if not isinstance(d, dict):
            errs.append(f"decks[{i}] 가 객체가 아님")
            continue
        tag = d.get("id") or f"decks[{i}]"
        for key in REQUIRED_DECK_KEYS:
            need(key in d, f"{tag}: 필수 키 누락 {key}")
        ids.append(str(d.get("id")))
        need(isinstance(d.get("id"), str) and bool(d.get("id")), f"{tag}: id 형식 오류")
        need(isinstance(d.get("name_ko"), str) and bool(d.get("name_ko")), f"{tag}: name_ko 형식 오류")
        need(d.get("tier") in ("S", "A"), f"{tag}: tier 값 오류 {d.get('tier')!r}")
        need(d.get("prev_tier") is None or d.get("prev_tier") in ("S", "A"), f"{tag}: prev_tier 값 오류")
        avg, prev_avg = d.get("avg"), d.get("prev_avg")
        need(avg is None or (_is_num(avg) and 1.0 <= float(avg) <= 8.0), f"{tag}: avg 범위/형식 오류 {avg!r}")
        need(prev_avg is None or (_is_num(prev_avg) and 1.0 <= float(prev_avg) <= 8.0),
             f"{tag}: prev_avg 범위/형식 오류 {prev_avg!r}")
        da = d.get("delta_avg")
        need(da is None or _is_num(da), f"{tag}: delta_avg 형식 오류")
        if _is_num(avg) and _is_num(prev_avg) and _is_num(da):
            need(abs((float(avg) - float(prev_avg)) - float(da)) <= 0.005,
                 f"{tag}: delta_avg({da}) != avg({avg}) - prev_avg({prev_avg})")
        if avg is None or prev_avg is None:
            need(da is None, f"{tag}: 비교 불가인데 delta_avg 가 있음(추측 금지)")
        dr = d.get("delta_rank")
        need(dr is None or (isinstance(dr, int) and not isinstance(dr, bool)), f"{tag}: delta_rank 형식 오류")
        games = d.get("games")
        need(games is None or (isinstance(games, int) and not isinstance(games, bool) and games >= 0),
             f"{tag}: games 형식 오류")
        for key in ("pick_rate", "top4_rate", "win_rate"):
            v = d.get(key)
            need(v is None or (_is_num(v) and 0.0 <= float(v) <= 1.0), f"{tag}: {key} 는 0~1 소수 또는 null")
        if _is_num(d.get("win_rate")) and _is_num(d.get("top4_rate")):
            need(float(d["win_rate"]) <= float(d["top4_rate"]), f"{tag}: win_rate > top4_rate")
        for key in ("units", "traits", "items"):
            v = d.get(key)
            need(isinstance(v, list) and all(isinstance(x, str) for x in v), f"{tag}: {key} 는 문자열 배열")
        need(d.get("confidence") in CONFIDENCE_VALUES, f"{tag}: confidence 값 오류 {d.get('confidence')!r}")
        need(isinstance(d.get("is_new"), bool), f"{tag}: is_new 는 bool")
        need("comp_id" not in d or d.get("comp_id") is None or isinstance(d.get("comp_id"), str),
             f"{tag}: comp_id 형식 오류")
        # 259-A: 부가 필드 team_code·team_code_status — 있으면 형식을 검사한다(없는 옛 페이로드도 하위 호환 통과).
        if "team_code" in d:
            tc = d.get("team_code")
            need(tc is None or (isinstance(tc, str) and bool(TEAM_CODE_RE.match(tc))),
                 f"{tag}: team_code 형식 오류 {tc!r}")
            if tc is not None:
                need(d.get("team_code_status") == "verified", f"{tag}: team_code 가 있는데 status 가 verified 가 아님")
            else:
                need(d.get("team_code_status") in (None, "unverified"),
                     f"{tag}: team_code=null 인데 status 가 unverified 표기가 아님")
        if "team_code_status" in d:
            need(d.get("team_code_status") in (None, "verified", "unverified"),
                 f"{tag}: team_code_status 값 오류 {d.get('team_code_status')!r}")
    need(len(ids) == len(set(ids)), "decks id 중복")

    # tier_counts 는 decks 실제 tier 집계와 같아야 한다
    actual: dict[str, int] = {}
    for d in decks if isinstance(decks, list) else []:
        if isinstance(d, dict) and d.get("tier"):
            actual[str(d["tier"])] = actual.get(str(d["tier"]), 0) + 1
    if isinstance(tc, dict) and decks:
        need(tc == actual, f"tier_counts {tc} != decks 실제 집계 {actual}")

    deltas = payload.get("deltas")
    need(isinstance(deltas, list), "deltas 는 배열")
    for i, it in enumerate(deltas if isinstance(deltas, list) else []):
        if not isinstance(it, dict):
            errs.append(f"deltas[{i}] 가 객체가 아님")
            continue
        tag = it.get("id") or f"deltas[{i}]"
        for key in REQUIRED_DELTA_KEYS:
            need(key in it, f"deltas {tag}: 필수 키 누락 {key}")
        need(it.get("kind") in DELTA_KINDS, f"deltas {tag}: kind 값 오류 {it.get('kind')!r}")
        need(isinstance(it.get("summary"), str), f"deltas {tag}: summary 형식 오류")
    return errs


# --------------------------------------------------------------------------- #
# 원자적 쓰기
# --------------------------------------------------------------------------- #
def atomic_write_json(path: Path, payload: dict) -> None:
    """같은 디렉터리 임시 파일에 쓰고 fsync 후 os.replace — 중간에 죽어도 반쪽 파일이 남지 않는다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        # mkstemp 는 0600 — 커밋되는 데이터 파일이라 보통 파일 권한(0644)으로 맞춘다.
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------- #
# 파이프라인
# --------------------------------------------------------------------------- #
def _run(cmd: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=300)


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def refresh(*, offline: bool = False, build_only: bool = False, now: datetime | None = None,
            with_ssot_fill: bool = False, run=_run) -> dict:
    """수집→(선택)SSOT 보강→델타→오늘자 스냅샷→live-meta 원자적 갱신. 실패 시 RefreshError(기존 파일 복원 완료 상태).

    247-A: 같은 날 재실행하면 오늘자 스냅샷 `data/meta-snapshots/tft-YYYY-MM-DD.json` 을 그날의 최신 값으로 덮어쓴다.
    이 스냅샷은 오늘 덴타 기준이 아니라 **내일의 기준**이다(compute_meta_deltas 는 오늘 이전 날짜 스냅샷만 기준으로 고름).
    267-A: with_ssot_fill=True 면 수집 직후 `scripts/refresh_tft_ssot_fill.py --json`(offline 이면 --offline)을
    실행한다. 실패하면 이 실행에서 바뀔 수 있는 파일(meta·deltas·live-meta·오늘자 스냅샷·SSOT 스냅샷)을
    시작 전 바이트로 모두 되돌린다 — 옵션 기본값 False 로 기존 호출과 100% 호환.
    """
    now = now or kst_now()
    targets = [META_PATH, DELTAS_PATH, LIVE_PATH]
    backups = {p: (p.read_bytes() if p.exists() else None) for p in targets}
    notes: list[str] = []
    snap_path: Path | None = None
    ssot_summary: dict | None = None

    def remember(path: Path) -> None:
        """새 파일을 원본성 추적 대상에 포함(실패 시 이 파일도 시작 전 상태로 복원)."""
        if path not in backups:
            targets.append(path)
            backups[path] = path.read_bytes() if path.exists() else None

    def restore() -> None:
        for p, raw in backups.items():
            try:
                if raw is None:
                    if p.exists():
                        p.unlink()
                else:
                    p.write_bytes(raw)
            except OSError:
                pass

    try:
        if not build_only:
            sync_cmd = [sys.executable, str(SYNC_SCRIPT), "--write", "--json"]
            if offline:
                sync_cmd.append("--offline")
            proc = run(sync_cmd)
            if proc.returncode != 0:
                raise RefreshError(f"sync_tft_meta 실패 rc={proc.returncode}: {(proc.stdout or proc.stderr)[:400]}")
            try:
                sync_summary = json.loads(proc.stdout)
            except json.JSONDecodeError:
                sync_summary = {}
            notes.append(
                f"sync: patch {sync_summary.get('patch_version')} · 덱 {sync_summary.get('decks')} · "
                f"OP.GG 조합 {sync_summary.get('opgg_comps')} · 보드 {sync_summary.get('opgg_analyzed_boards')}"
            )

        # 267-A: 265-A SSOT 보강(난이도·추천 증강 등급 등)을 같은 흐름에 연결.
        # 수집된 meta 를 입력으로 쓰므로 스냅샷·델타·live-meta 보다 먼저 돈다.
        if with_ssot_fill and not build_only:
            remember(SSOT_FILL_PATH)
            remember(SSOT_GRADES_PATH)
            ssot_cmd = [sys.executable, str(SSOT_SCRIPT), "--json"]
            if offline:
                ssot_cmd.append("--offline")
            proc_ssot = run(ssot_cmd)
            if proc_ssot.returncode != 0:
                detail = (proc_ssot.stdout or proc_ssot.stderr or "").strip().replace("\n", " ")[:400]
                raise RefreshError(
                    f"refresh_tft_ssot_fill 실패 rc={proc_ssot.returncode}: {detail}")
            try:
                ssot_summary = json.loads(proc_ssot.stdout)
            except json.JSONDecodeError as exc:
                raise RefreshError(f"refresh_tft_ssot_fill JSON 출력 파싱 실패: {exc}") from exc
            if not isinstance(ssot_summary, dict) or not ssot_summary.get("ok"):
                problems = ssot_summary.get("problems") if isinstance(ssot_summary, dict) else None
                raise RefreshError(
                    "refresh_tft_ssot_fill ok=false: "
                    + "; ".join(str(p) for p in (problems or []))[:400])
            notes.append(
                "ssot-fill: ok · mode "
                f"{ssot_summary.get('mode')} · meta-light {ssot_summary.get('meta_light_bytes')}B"
                f" · changed {len(ssot_summary.get('changed_files') or [])}건")
        elif with_ssot_fill and build_only:
            notes.append("build-only: ssot-fill 생략")

        # 247-A: 오늘자 일별 스냅샷을 먼저 저장한다 — compute_meta_deltas 는 오늘 날짜 스냅샷을 기준에서 제외하므로
        # (오늘 이전 날짜 중 가장 최신이 기준) 델타“가 이 스냅샷을 “직전”으로 잘못 삼지 않는다.
        meta = _read_json(META_PATH)
        snap_name, snap_payload = build_daily_snapshot(meta)
        snap_path = SNAPSHOT_DIR / snap_name
        remember(snap_path)
        atomic_write_json(snap_path, snap_payload)
        notes.append(f"snapshot: data/meta-snapshots/{snap_name} (오늘자 일별 스냅샷 · 내일의 델타 기준)")

        if not build_only:
            proc2 = run([sys.executable, str(DELTAS_SCRIPT), "--write"])
            if proc2.returncode != 0:
                raise RefreshError(f"compute_meta_deltas 실패 rc={proc2.returncode}: {(proc2.stdout or proc2.stderr)[:400]}")
            notes.append("deltas: data/generated/meta-deltas.json 재계산")
        else:
            notes.append("build-only: 수집·델타 재계산 생략")

        deltas = _read_json(DELTAS_PATH)
        payload = build_live_meta_payload(meta, deltas, now=now)
        errs = validate_live_meta_payload(payload)
        if errs:
            raise RefreshError("live-meta 계약 검증 실패: " + "; ".join(errs[:6]))
        atomic_write_json(LIVE_PATH, payload)
        notes.append("write: data/generated/tft-live-meta.json (원자적 교체)")
    except Exception as exc:  # noqa: BLE001 — 어떤 실패든 원복 후 재던짐
        restore()
        if isinstance(exc, RefreshError):
            raise
        raise RefreshError(f"{type(exc).__name__}: {exc}") from exc

    changed = []
    for p in targets:
        before = backups.get(p)
        after = p.read_bytes() if p.exists() else None
        if before != after:
            try:
                rel = str(p.relative_to(ROOT)).replace("\\", "/")
            except ValueError:  # 테스트처럼 저장소 밖 임시 경로를 쓸 때
                rel = str(p)
            changed.append(rel)
    snapshot_rel = None
    if snap_path is not None:
        try:
            snapshot_rel = str(snap_path.relative_to(ROOT)).replace("\\", "/")
        except ValueError:
            snapshot_rel = str(snap_path)
    summary = {
        "ok": True,
        "as_of": payload["as_of"],
        "as_of_kst": payload["as_of_kst"],
        "patch": payload["patch"],
        "source": payload["source"],
        "is_live": payload["is_live"],
        "is_stale": payload["is_stale"],
        "decks": len(payload["decks"]),
        "boards": payload["boards"],
        "tier_counts": payload["tier_counts"],
        "deltas": len(payload["deltas"]),
        "schema_version": payload["schema_version"],
        "delta_baseline_date": payload.get("delta_baseline_date"),
        "snapshot": snapshot_rel,
        "changed_files": changed,
        "notes": notes,
    }
    if ssot_summary is not None:
        summary["ssot_fill"] = {
            "ok": bool(ssot_summary.get("ok")),
            "mode": ssot_summary.get("mode"),
            "changed_files": ssot_summary.get("changed_files") or [],
            "meta_light_bytes": ssot_summary.get("meta_light_bytes"),
            "problems": ssot_summary.get("problems") or [],
        }
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TIERQ TFT 실시간 메타 갱신 파이프라인 (246-A · 247-A 일별 스냅샷 롤링)")
    ap.add_argument("--offline", action="store_true", help="네트워크 없이 캐시만으로 재정규화")
    ap.add_argument("--build-only", action="store_true", help="수집 없이 현재 meta·deltas 로 live-meta 만 재생성")
    ap.add_argument("--json", action="store_true", help="요약을 JSON 한 줄로 출력")
    ap.add_argument("--with-ssot-fill", action="store_true",
                    help="267-A: 수집 직후 refresh_tft_ssot_fill.py --json 을 같은 흐름에서 실행(실패 시 전체 원복)")
    ap.add_argument("--as-of", default=None, help="checked_age_min 기준 시각 ISO(기본: 지금 KST)")
    ap.add_argument("--check-payload", action="store_true", help="저장된 tft-live-meta.json 계약 검증만 수행")
    args = ap.parse_args(argv)

    if args.check_payload:
        try:
            saved = _read_json(LIVE_PATH)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[live] FAIL — {exc}")
            return 1
        errs = validate_live_meta_payload(saved)
        if args.json:
            print(json.dumps({"ok": not errs, "errors": errs}, ensure_ascii=False))
        else:
            for e in errs:
                print(f"[live] ERROR: {e}")
            print(f"[live] {'OK' if not errs else 'FAIL'} — 오류 {len(errs)}건")
        return 0 if not errs else 1

    now = None
    if args.as_of:
        now = _parse_iso(args.as_of)
    try:
        summary = refresh(offline=args.offline, build_only=args.build_only, now=now,
                          with_ssot_fill=args.with_ssot_fill)
    except RefreshError as exc:
        print(f"[live] ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"[live] OK — {summary['as_of_kst']} · patch {summary['patch']} · 덱 {summary['decks']} · "
              f"보드 {summary['boards']} · tier {summary['tier_counts']} · deltas {summary['deltas']} · "
              f"계약 v{summary.get('schema_version')} · 기준일 {summary.get('delta_baseline_date')}")
        for n in summary["notes"]:
            print(f"  · {n}")
        print(f"  · 변경 파일: {', '.join(summary['changed_files']) or '없음'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
