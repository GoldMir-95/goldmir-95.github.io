#!/usr/bin/env python3
"""246-A TFT 실시간 메타 갱신 파이프라인 — 수집 → 검증 → 델타 → `tft-live-meta.json` 원자적 갱신.

무엇을 하는가 (순서 고정)
-------------------------
1) 수집  `scripts/sync_tft_meta.py --write`            Data Dragon + OP.GG 라이브 수집 → data/tft/meta.json
     · `--update-hub` 는 **절대 쓰지 않는다**(site/extra/tft/index.html 은 뮤즈 246-B 독점).
     · `--offline` 이면 캐시만으로 재정규화한다(네트워크 없음).
2) 델타  `scripts/compute_meta_deltas.py --write`       data/generated/meta-deltas.json 재계산
3) 정규화 `build_live_meta_payload()`                  data/generated/tft-live-meta.json (공통 JSON 계약 v1.0)
4) 검증  `validate_live_meta_payload()`                계약 스키마·타입·정직 규칙(추측 0건)
5) 원자적 쓰기 `atomic_write_json()`                    같은 디렉터리 임시 파일 → fsync → os.replace

안전장치 (원자성)
-----------------
- 1)~4) 중 어느 단계든 실패하면 **시작 전에 백업한 세 파일을 그대로 되돌린다** —
  data/tft/meta.json · data/generated/meta-deltas.json · data/generated/tft-live-meta.json.
  즉 실패 시 "기존 파일 무훼손 유지" 이고 종료 코드는 2 다.
- 수치를 지어내지 않는다. OP.GG 와 매칭되지 않아 sync 가 problems 를 내면 실패로 간주하고 되돌린다.
- static 스냅샷은 `source: "static-snapshot"`, `is_live: false`, `stale_fallback: false` 로 기록한다.
- 이 스크립트는 커밋·푸시·배포를 하지 않는다(3시간 주기 워크플로는 패치 파일 참고).

사용 예
-------
  python3 scripts/refresh_tft_live.py            # 라이브 수집 → 전부 갱신
  python3 scripts/refresh_tft_live.py --json     # 기계 판독용 요약 1줄
  python3 scripts/refresh_tft_live.py --offline  # 캐시만(네트워크 없음 · CI/테스트)
  python3 scripts/refresh_tft_live.py --build-only  # 수집 없이 현재 meta·deltas 로 live-meta 만 재생성
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META_PATH = ROOT / "data" / "tft" / "meta.json"
DELTAS_PATH = ROOT / "data" / "generated" / "meta-deltas.json"
LIVE_PATH = ROOT / "data" / "generated" / "tft-live-meta.json"
SYNC_SCRIPT = ROOT / "scripts" / "sync_tft_meta.py"
DELTAS_SCRIPT = ROOT / "scripts" / "compute_meta_deltas.py"

KST = timezone(timedelta(hours=9))
SCHEMA_VERSION = "1.0"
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
        "boards": int(boards) if isinstance(boards, (int, float)) and not isinstance(boards, bool) else None,
        "tier_counts": tier_counts,
        "decks": decks,
        "deltas": deltas_out,
        "meta_checked_note": note,
    }
    return payload


# --------------------------------------------------------------------------- #
# 공통 JSON 계약 v1.0 — 검증기
# --------------------------------------------------------------------------- #
REQUIRED_TOP_KEYS = (
    "schema_version", "source", "is_live", "stale_fallback", "is_stale", "patch",
    "data_dragon_version", "region_tier", "as_of", "as_of_kst", "checked_age_min",
    "boards", "tier_counts", "decks", "deltas", "meta_checked_note",
)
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

    for key in REQUIRED_TOP_KEYS:
        need(key in payload, f"최상위 필수 키 누락: {key}")

    need(payload.get("schema_version") == SCHEMA_VERSION, f"schema_version != {SCHEMA_VERSION}")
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
            run=_run) -> dict:
    """수집→검증→델타→live-meta 원자적 갱신. 실패 시 RefreshError(기존 파일 복원 완료 상태)."""
    now = now or kst_now()
    targets = [META_PATH, DELTAS_PATH, LIVE_PATH]
    backups = {p: (p.read_bytes() if p.exists() else None) for p in targets}
    notes: list[str] = []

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
            proc2 = run([sys.executable, str(DELTAS_SCRIPT), "--write"])
            if proc2.returncode != 0:
                raise RefreshError(f"compute_meta_deltas 실패 rc={proc2.returncode}: {(proc2.stdout or proc2.stderr)[:400]}")
            notes.append("deltas: data/generated/meta-deltas.json 재계산")
        else:
            notes.append("build-only: 수집·델타 재계산 생략")

        meta = _read_json(META_PATH)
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
    return {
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
        "changed_files": changed,
        "notes": notes,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TIERQ TFT 실시간 메타 갱신 파이프라인 (246-A)")
    ap.add_argument("--offline", action="store_true", help="네트워크 없이 캐시만으로 재정규화")
    ap.add_argument("--build-only", action="store_true", help="수집 없이 현재 meta·deltas 로 live-meta 만 재생성")
    ap.add_argument("--json", action="store_true", help="요약을 JSON 한 줄로 출력")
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
        summary = refresh(offline=args.offline, build_only=args.build_only, now=now)
    except RefreshError as exc:
        print(f"[live] ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"[live] OK — {summary['as_of_kst']} · patch {summary['patch']} · 덱 {summary['decks']} · "
              f"보드 {summary['boards']} · tier {summary['tier_counts']} · deltas {summary['deltas']}")
        for n in summary["notes"]:
            print(f"  · {n}")
        print(f"  · 변경 파일: {', '.join(summary['changed_files']) or '없음'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
