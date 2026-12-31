#!/usr/bin/env python3
"""149-A 패치 변동 델타 엔진 — TFT 덱 · LoL 증바람 챔피언의 직전 스냅샷 대비 변동 계산.

    python3 scripts/compute_meta_deltas.py            # 계산 요약 출력 (파일 쓰기 없음)
    python3 scripts/compute_meta_deltas.py --write    # data/generated/meta-deltas.json 저장
    python3 scripts/compute_meta_deltas.py --check    # 저장본 == 재계산 결과인지 확인
    python3 scripts/compute_meta_deltas.py --json     # 요약을 JSON 한 줄로 출력

입력(읽기 전용)
  · data/tft/meta.json                      TFT 덱 11종 스냅샷 (patch_version · opgg.patch_label · decks[].stats)
  · site/extra/lol/index.html #lol-data     LoL 증바람 챔피언 24명 (tier · augScores) · dataChecked
  · data/meta-snapshots/tft-*.json          직전 TFT 스냅샷 (오늘 이전 날짜 중 가장 최신 · 있을 때만 비교)
  · data/meta-snapshots/lol-*.json          직전 LoL 스냅샷 (251-A 일별 롤링 — 오늘 이전 날짜 중 가장 최신)

247-A 일별 스냅샷 롤링 (TFT) · 251-A 일별 스냅샷 롤링 (LoL)
  · 스냅샷 날짜 = 스냅샷 `snapshot_date`(기록한 날) → 없으면 `as_of`(KST) 앞 10자리 → 파일명 `<game>-YYYY-MM-DD…`.
    (251-A: LoL 은 `snapshot_date`=기록한 날과 `as_of`=데이터 기준일(dataChecked.date)이 다를 수 있어 `snapshot_date` 를 먼저 읽는다.)
  · 기준 선택: 기준 날짜(today = 가장 늦은 스냅샷 날짜와 현재 데이터 as_of 날짜 중 더 늦은 날 — 파일 내용으로만 정해져
    실행 시각과 무관하게 결정적) 이전 날짜의 스냅샷 중 가장 최신 하나. 오늘 날짜 스냅샷은 오늘자의
    기록일 뿐 비교 기준이 아니다(내일이 되면 그 날의 직전 기준이 된다 — 일별 롤링).
  · 그래서 refresh_tft_live.py 가 오늘자 `tft-YYYY-MM-DD.json` 을 저장해도, compute_meta_deltas.py --write 가
    오늘자 `lol-YYYY-MM-DD.json` 을 저장해도 그날 델타 기준은 직전 날짜 스냅샷 그대로다.
  · `delta_baseline_date` = 선택된 기준 스냅샷의 날짜(YYYY-MM-DD) · 기준이 없으면 null(추측 금지).
  · 251-A: 같은 `as_of`(데이터 기준일)라는 이유로 스냅샷을 건너뛰지 않는다 — 어제의 기록은 데이터 기준일이 같아도
    정직한 기준이다(값이 그대로면 delta 0 · trend "same").
  · `--write` 는 오늘자 LoL 일별 스냅샷 `data/meta-snapshots/lol-YYYY-MM-DD.json` 도 함께 저장한다(현재 #lol-data 에서
    그대로 옮김 · 추정 0 · 같은 날 재실행이면 그날의 최신 값으로 덮어쓰기).

출력
  data/generated/meta-deltas.json
    · hotfix_detected        패치 식별자(patch_version · patch_label · ddragon_version)가 직전과 다를 때만 true
    · meta_shift_detected    통계·티어·순위가 직전과 달라졌을 때 true (패치 변경 없이 메타만 바뀐 경우)
    · changed_items[]        변경 감지 항목 (상단 핫픽스/패치 변경 탐지 배너용 요약)
    · games.tft.items[]      덱별 trend("up"|"down"|"new"|"same") · delta_place · delta_rank · tier 변동
    · games.lol.items[]      챔피언별 trend · delta_place(null) · derived_rank · baseline_required

정직 규칙 (추측·날조 금지)
  · 직전 스냅샷이 없으면 trend="new", delta_place=null, baseline_required=true. 과거 수치를 만들지 않는다.
  · delta_place = 현재 평균 등수 − 직전 평균 등수 (음수 = 개선, 등수 숫자가 작아짐).
  · delta_rank  = 직전 순위 − 현재 순위 (양수 = 순위 상승). 순위는 평균 등수 오름차순,
    동률은 top4_rate 내림차순 → id 순.
  · LoL 증바람은 평균 등수 통계가 원본에 없다(편집 티어 S+·S·A 만). avg_place=null · delta_place=null 로 두고,
    derived_rank 만 편집 티어(S+=3 · S=2 · A=1) → 대표 증강 점수 내림차순 → 원본 순서로 매긴다.
  · LoL 직전 스냅샷이 없으면 trend="new" · baseline_required=true(추측 금지). 251-A 부터는 오늘 이전 날짜 스냅샷
    (2026-12-26 → 2026-12-31 …)이 직전 기준이 되어 파생 순위·티어 변동이 자동 계산된다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TFT_META = ROOT / "data" / "tft" / "meta.json"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
SNAPSHOT_DIR = ROOT / "data" / "meta-snapshots"
OUT_PATH = ROOT / "data" / "generated" / "meta-deltas.json"
SCHEMA_VERSION = "1.0"

KST = timezone(timedelta(hours=9))

# 사이트가 쓰는 편집 티어 점수 — /lol/ 안내 "편집 티어 점수(S+ 3 · S 2 · A 1)"
TIER_SCORE_ORDER = {"S+": 3, "S": 2, "A": 1, "B": 0}
TFT_TIER_SCORE = {"S+": 3, "S": 2, "A": 1, "B": 0}
# 평균 등수 변동 판정 임계 — 값은 소수 둘째 자리까지 기록되어 0.01 이상이면 변동으로 본다.
DELTA_PLACE_THRESHOLD = 0.01

LOL_BLOCK_RE = re.compile(
    r'<script id="lol-data"[^>]*>(.*?)</script>', re.S
)


# --------------------------------------------------------------------------- #
# 입력 읽기
# --------------------------------------------------------------------------- #
def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_lol_data(hub_html: str | None = None) -> dict:
    """허브 HTML 의 <script id="lol-data"> JSON 블록을 읽는다."""
    html = hub_html if hub_html is not None else LOL_HUB.read_text(encoding="utf-8")
    m = LOL_BLOCK_RE.search(html)
    if not m:
        raise ValueError("site/extra/lol/index.html 에서 #lol-data 블록을 찾지 못했습니다")
    return json.loads(m.group(1))


def load_tft_current() -> dict:
    """현재 TFT 스냅샷(data/tft/meta.json)을 델타 계산용으로 정규화한다."""
    meta = _read_json(TFT_META)
    opgg = meta.get("opgg") or {}
    decks = []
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
    return {
        "game": "tft",
        "as_of": meta.get("updated_at"),
        "patch_version": meta.get("patch_version"),
        "patch_label": opgg.get("patch_label"),
        "ddragon_version": meta.get("ddragon_version"),
        "meta_checked": meta.get("meta_checked"),
        "source": "data/tft/meta.json",
        "decks": decks,
    }


def load_lol_current() -> dict:
    """현재 LoL 증바람 스냅샷(#lol-data)을 델타 계산용으로 정규화한다."""
    data = read_lol_data()
    checked = data.get("dataChecked") or {}
    champs = []
    for c in data.get("champs") or []:
        tier = c.get("tier")
        aug_scores = c.get("augScores") or {}
        best = c.get("bestAug")
        champs.append({
            "id": c["id"],
            "name": c.get("name") or c["id"],
            "role": c.get("role"),
            "tier": tier,
            "tier_score": TIER_SCORE_ORDER.get(tier, 0),
            "best_augment": best,
            "best_augment_score": aug_scores.get(best) if best else None,
        })
    return {
        "game": "lol",
        "as_of": checked.get("date"),
        "patch": checked.get("patch"),
        "ddragon_version": data.get("version"),
        "source": "site/extra/lol/index.html#lol-data",
        "champs": champs,
    }


# --------------------------------------------------------------------------- #
# 251-A LoL 오늘자 일별 스냅샷 (data/meta-snapshots/lol-YYYY-MM-DD.json)
# --------------------------------------------------------------------------- #
def lol_snapshot_name(day: str) -> str:
    """오늘자 LoL 일별 스냅샷 파일명 — `lol-YYYY-MM-DD.json`."""
    return f"lol-{day}.json"


def build_lol_daily_snapshot(lol_cur: dict, day: str) -> tuple[str, dict]:
    """현재 LoL 증바람(#lol-data 를 load_lol_current 로 정규화한 것) → 오늘자 스냅샷 파일명·내용.

    · 247-A TFT 일별 스냅샷과 같은 모양 — compute_meta_deltas.py 가 직전 기준으로 읽을 수 있는 champs[] 그대로 옮긴다.
    · 원본에 없는 값은 지어내지 않는다(평균 등수 avg_place 는 #lol-data 에 없다 — 넣지 않음).
    · `snapshot_date` = 기록한 날(day, 오늘 KST) · `as_of` = 데이터 기준일(#lol-data dataChecked.date) — 다를 수 있다.
    · 같은 날 재실행하면 그날의 최신 값으로 덮어쓰고, 이 날짜가 다음 날의 델타 기준(delta_baseline_date)이 된다.
    """
    champs = lol_cur.get("champs") or []
    if not champs:
        raise ValueError("LoL #lol-data 에 champs 가 없습니다")
    as_of = lol_cur.get("as_of")
    payload = {
        "schema_version": SCHEMA_VERSION,
        "game": "lol",
        "kind": "daily-snapshot",
        "snapshot_date": day,
        "as_of": as_of,
        "as_of_kst": f"{as_of} (데이터 기준일 · hub dataChecked.date)",
        "patch": lol_cur.get("patch"),
        "ddragon_version": lol_cur.get("ddragon_version"),
        "source": "site/extra/lol/index.html#lol-data",
        "provenance": {
            "kind": "auto-daily-snapshot",
            "generated_by": "scripts/compute_meta_deltas.py",
            "source_file": "site/extra/lol/index.html#lol-data",
            "fields": "champs[].id·name·role·tier + tier_score(편집 티어 S+=3·S=2·A=1) + bestAug→best_augment + augScores[bestAug]→best_augment_score (원본 순서 유지)",
            "note": "251-A LoL 일별 스냅샷 롤링 — compute_meta_deltas.py --write 가 현재 #lol-data 에서 그대로 옮겼습니다(추정 0 · 평균 등수 avg_place 는 원본에 없어 넣지 않음). snapshot_date 는 기록한 날, as_of 는 데이터 기준일(dataChecked.date)입니다. 같은 날 재실행하면 그날의 최신 값으로 덮어쓰고, 이 날짜가 다음 날의 델타 기준(delta_baseline_date)이 됩니다.",
        },
        "champs": champs,
    }
    return lol_snapshot_name(day), payload


def write_lol_daily_snapshot(day: str) -> Path:
    """오늘자 LoL 스냅샷을 data/meta-snapshots/lol-<day>.json 으로 저장하고 경로를 돌려준다."""
    name, snapshot = build_lol_daily_snapshot(load_lol_current(), day)
    path = SNAPSHOT_DIR / name
    _write_json(path, snapshot)
    return path


DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:  # 테스트처럼 저장소 밖 임시 경로를 쓸 때
        return str(path)


def snapshot_date(snap: dict, path: Path | None = None) -> str | None:
    """스냅샷의 날짜(YYYY-MM-DD) — snapshot_date(기록한 날) → as_of(KST) → 파일명 순으로 읽는다.

    251-A: LoL 일별 스냅샷은 snapshot_date(기록한 날)와 as_of(데이터 기준일 dataChecked.date)가 다르다
    (예: lol-2026-12-31.json → snapshot_date 2026-12-31 · as_of 2026-12-26). 롤링 기준은 기록한 날이므로
    명시적 snapshot_date 를 먼저 읽는다. TFT 스냅샷은 snapshot_date 가 없거나 as_of 와 같은 날이다.
    """
    sd = snap.get("snapshot_date")
    if isinstance(sd, str) and DATE_PREFIX_RE.match(sd):
        return sd[:10]
    as_of = snap.get("as_of")
    if isinstance(as_of, str) and DATE_PREFIX_RE.match(as_of):
        return as_of[:10]
    if path is not None:
        name = path.name
        prefix = f"{snap.get('game') or ''}-"
        if prefix != "-" and name.startswith(prefix):
            name = name[len(prefix):]
        m = DATE_PREFIX_RE.match(name)
        if m:
            return m.group(1)
    return None


def find_previous(game: str, current_as_of: str | None,
                  current_date: str | None = None) -> tuple[dict | None, str | None]:
    """data/meta-snapshots/<game>-*.json 중 **오늘 이전** 날짜의 가장 최신 스냅샷 하나.

    기준 날짜(today) = 아래 둘 중 더 늦은 날짜 — 파일 내용(스냅샷 날짜·현재 데이터 as_of)으로만 정해져
    같은 파일이면 언제 돌려도 같은 기준을 고른다(실행 시각 now 에 의존하지 않음 · --check 결정성 유지).
      1) 이 게임 스냅샷 중 가장 늦은 날짜 — 오늘(또는 마지막으로) 저장된 기록
      2) 현재 데이터의 as_of 앞 10자리 (TFT: meta.updated_at · LoL: dataChecked.date)
    · current_date 를 주면 그 날짜를 today 로 쓴다(테스트·시뮬레이션용).
    · 같은 날짜(today)의 스냅샷은 기록일 뿐 비교 기준이 아니다(내일의 기준이 된다 — 일별 롤링).
    · 날짜를 알 수 없는 스냅샷은 기준으로 쓰지 않는다(추측 금지).
    · 251-A: 같은 as_of(데이터 기준일)라는 이유로 스냅샷을 건너뛰지 않는다. LoL 은 데이터 기준일
      (dataChecked.date)이 오늘보다 이전인 날이 흔하고, 그 기록은 정직한 직전 기준이다(값이 같으면 delta 0 · same).
    """
    if not SNAPSHOT_DIR.is_dir():
        return None, None
    files = sorted(SNAPSHOT_DIR.glob(f"{game}-*.json"))
    key = "decks" if game == "tft" else "champs"
    loaded: list[tuple[str, Path, dict]] = []
    for path in files:
        try:
            snap = _read_json(path)
        except (OSError, json.JSONDecodeError):
            continue
        if snap.get("game") not in (None, game):
            continue
        snap_day = snapshot_date(snap, path)
        if snap_day is None:
            continue
        loaded.append((snap_day, path, snap))
    if current_date and DATE_PREFIX_RE.match(str(current_date)):
        today = str(current_date)[:10]
    else:
        newest_snap = max((day for day, _, _ in loaded), default=None)
        as_of_day = str(current_as_of)[:10] if current_as_of and DATE_PREFIX_RE.match(str(current_as_of)) else None
        candidates = [d for d in (newest_snap, as_of_day) if d]
        today = max(candidates) if candidates else None
    if not today:
        return None, None
    for snap_day, path, snap in sorted(loaded, key=lambda item: (item[0], item[1].name), reverse=True):
        if snap_day >= today:
            continue
        if not isinstance(snap.get(key), list) or not snap[key]:
            continue
        snap = dict(snap)
        snap["_path"] = _rel(path)
        snap["_snapshot_date"] = snap_day
        return snap, snap["_path"]
    return None, None


def find_all_previous(game: str) -> list[str]:
    """스냅샷 파일 목록(문서·체크용)."""
    if not SNAPSHOT_DIR.is_dir():
        return []
    return [_rel(p) for p in sorted(SNAPSHOT_DIR.glob(f"{game}-*.json"))]


# --------------------------------------------------------------------------- #
# 순위 · 델타
# --------------------------------------------------------------------------- #
def rank_tft(decks: list[dict]) -> dict[str, int]:
    """평균 등수 오름차순(1위가 가장 좋음) · 동률은 top4_rate 내림차순 · 그다음 id."""
    ordered = sorted(
        decks,
        key=lambda d: (
            d.get("avg_place") if d.get("avg_place") is not None else 99.0,
            -(d.get("top4_rate") if d.get("top4_rate") is not None else 0.0),
            d.get("id") or "",
        ),
    )
    return {d["id"]: i + 1 for i, d in enumerate(ordered)}


def rank_lol(champs: list[dict]) -> dict[str, int]:
    """편집 티어(S+>S>A>B) → 대표 증강 점수 내림차순 → 원본 순서. 실경기 순위가 아니다."""
    indexed = list(enumerate(champs))
    indexed.sort(key=lambda pair: (
        -TIER_SCORE_ORDER.get(pair[1].get("tier"), 0),
        -(pair[1].get("best_augment_score") if pair[1].get("best_augment_score") is not None else -1),
        pair[0],
    ))
    return {c["id"]: i + 1 for i, (_, c) in enumerate(indexed)}


def _num(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    return None


def _differs(a, b) -> bool:
    """둘 다 값이 있을 때만 다름을 판정한다. 한쪽이 null 이면 비교 불가(변동 아님)."""
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return round(float(a), 4) != round(float(b), 4)
    return a != b


def _sign_word(delta_place: float) -> str:
    """평균 등수 변동 문구 — 등수가 낮아지면 ▲(개선), 높아지면 ▼(악화)."""
    if delta_place < 0:
        return f"▲{abs(delta_place):.2f}"
    if delta_place > 0:
        return f"▼{delta_place:.2f}"
    return "±0.00"


def _trend_tft(delta_place, delta_rank, delta_tier) -> str:
    if delta_place is not None and delta_place <= -DELTA_PLACE_THRESHOLD:
        return "up"
    if delta_place is not None and delta_place >= DELTA_PLACE_THRESHOLD:
        return "down"
    if delta_rank is not None and delta_rank > 0:
        return "up"
    if delta_rank is not None and delta_rank < 0:
        return "down"
    if delta_tier is not None and delta_tier > 0:
        return "up"
    if delta_tier is not None and delta_tier < 0:
        return "down"
    return "same"


def _trend_lol(delta_rank, delta_tier) -> str:
    """LoL 은 평균 등수 통계가 없어 파생 순위·티어만으로 판정한다."""
    if delta_rank is not None and delta_rank > 0:
        return "up"
    if delta_rank is not None and delta_rank < 0:
        return "down"
    if delta_tier is not None and delta_tier > 0:
        return "up"
    if delta_tier is not None and delta_tier < 0:
        return "down"
    return "same"


def _tft_item(cur: dict, prev: dict | None, cur_rank: int, prev_rank: int | None) -> dict:
    item = {
        "id": cur["id"],
        "name": cur["name"],
        "tier": cur["tier"],
        "tier_score": TFT_TIER_SCORE.get(cur["tier"], 0),
        "avg_place": cur["avg_place"],
        "top4_rate": cur["top4_rate"],
        "win_rate": cur["win_rate"],
        "pick_rate": cur["pick_rate"],
        "games": cur["games"],
        "rank": cur_rank,
        "comp_id": cur["comp_id"],
        "confidence": cur["confidence"],
        "provisional": cur["provisional"],
    }
    if prev is None:
        item.update({
            "tier_before": None,
            "avg_place_before": None,
            "rank_before": None,
            "delta_place": None,
            "delta_rank": None,
            "delta_tier": None,
            "trend": "new",
            "baseline_required": True,
            "changed": False,
            "changed_fields": [],
            "summary": "직전 스냅샷 없음 — 기준 스냅샷으로 기록",
        })
        return item

    delta_place = None
    if cur["avg_place"] is not None and prev.get("avg_place") is not None:
        delta_place = round(float(cur["avg_place"]) - float(prev["avg_place"]), 2)
    delta_rank = (prev_rank - cur_rank) if prev_rank is not None else None
    delta_tier = TFT_TIER_SCORE.get(cur["tier"], 0) - TFT_TIER_SCORE.get(prev.get("tier"), 0)

    changed_fields = []
    if delta_place is not None and abs(delta_place) >= 0.0001:
        changed_fields.append("avg_place")
    for key in ("top4_rate", "win_rate", "pick_rate"):
        if _differs(prev.get(key), cur.get(key)):
            changed_fields.append(key)
    if prev.get("tier") != cur["tier"]:
        changed_fields.append("tier")
    if delta_rank not in (None, 0):
        changed_fields.append("rank")

    trend = _trend_tft(delta_place, delta_rank, delta_tier)
    changed = bool(changed_fields) or trend != "same"

    parts = []
    if delta_place is not None:
        parts.append(f"평균 {prev['avg_place']:.2f} → {cur['avg_place']:.2f} ({_sign_word(delta_place)})")
    if delta_rank not in (None, 0):
        parts.append(f"{prev_rank}위 → {cur_rank}위")
    if prev.get("tier") != cur["tier"]:
        parts.append(f"{prev.get('tier')} → {cur['tier']}")
    if not parts:
        parts.append("변동 없음")

    item.update({
        "tier_before": prev.get("tier"),
        "avg_place_before": prev.get("avg_place"),
        "top4_rate_before": prev.get("top4_rate"),
        "win_rate_before": prev.get("win_rate"),
        "pick_rate_before": prev.get("pick_rate"),
        "rank_before": prev_rank,
        "delta_place": delta_place,
        "delta_rank": delta_rank,
        "delta_tier": delta_tier,
        "trend": trend,
        "baseline_required": False,
        "changed": changed,
        "changed_fields": changed_fields,
        "summary": " · ".join(parts),
    })
    return item


def _lol_item(cur: dict, prev: dict | None, cur_rank: int, prev_rank: int | None, as_of: str | None = None) -> dict:
    item = {
        "id": cur["id"],
        "name": cur["name"],
        "role": cur["role"],
        "tier": cur["tier"],
        "tier_score": cur["tier_score"],
        "best_augment": cur["best_augment"],
        "best_augment_score": cur["best_augment_score"],
        "derived_rank": cur_rank,
        # 증바람 평균 등수 통계는 원본(#lol-data)에 없다 — 만들지 않는다.
        "avg_place": None,
        "rank_before": prev_rank,
        "tier_before": (prev or {}).get("tier"),
        "delta_place": None,
        "delta_rank": (prev_rank - cur_rank) if prev_rank is not None else None,
        "delta_tier": (cur["tier_score"] - prev["tier_score"]) if prev is not None else None,
    }
    if prev is None:
        item.update({
            "trend": "new",
            "baseline_required": True,
            "changed": False,
            "changed_fields": [],
            "note": "이전 LoL 증바람 스냅샷이 저장소에 없습니다(26.24 데이터 기준일 %s, git 이력 전체 동일) — 추측 비교 대신 new/baseline_required 로 표기" % (as_of or "미상"),
            "summary": "기준 스냅샷 없음 — 파생 순위 %d위(편집 티어 기준)" % cur_rank,
        })
        return item

    changed_fields = []
    if prev.get("tier") != cur["tier"]:
        changed_fields.append("tier")
    if prev.get("best_augment") != cur["best_augment"]:
        changed_fields.append("best_augment")
    if item["delta_rank"] not in (None, 0):
        changed_fields.append("rank")
    trend = _trend_lol(item["delta_rank"], item["delta_tier"])
    changed = bool(changed_fields) or trend != "same"
    parts = []
    if item["delta_rank"] not in (None, 0):
        parts.append(f"{prev_rank}위 → {cur_rank}위")
    if prev.get("tier") != cur["tier"]:
        parts.append(f"{prev.get('tier')} → {cur['tier']}")
    if prev.get("best_augment") != cur["best_augment"]:
        parts.append(f"대표 증강 {prev.get('best_augment')} → {cur['best_augment']}")
    if not parts:
        parts.append("변동 없음")
    item.update({
        "trend": trend,
        "baseline_required": False,
        "changed": changed,
        "changed_fields": changed_fields,
        "note": "증바람 평균 등수 통계 없음 — 편집 티어 순서(derived_rank)로만 비교",
        "summary": " · ".join(parts),
    })
    return item


def _patch_changes(prev: dict | None, cur: dict, pairs: list[tuple[str, str]]) -> list[dict]:
    if not prev:
        return []
    out = []
    for before_key, after_key in pairs:
        b, a = prev.get(before_key), cur.get(after_key)
        if b is not None and a is not None and b != a:
            out.append({"field": after_key, "before": b, "after": a})
    return out


# --------------------------------------------------------------------------- #
# 페이로드 조립
# --------------------------------------------------------------------------- #
def build_payload(now: datetime | None = None) -> dict:
    now = now or datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    generated_at = now.astimezone(KST).isoformat(timespec="seconds")

    tft_cur = load_tft_current()
    lol_cur = load_lol_current()
    tft_prev, tft_prev_path = find_previous("tft", tft_cur["as_of"])
    lol_prev, lol_prev_path = find_previous("lol", lol_cur["as_of"])
    # 247-A: 델타 기준 날짜 — 선택된 직전 스냅샷의 날짜(YYYY-MM-DD) · 기준 없으면 null
    tft_delta_baseline_date = (tft_prev or {}).get("_snapshot_date") if tft_prev else None
    lol_delta_baseline_date = (lol_prev or {}).get("_snapshot_date") if lol_prev else None

    # --- TFT
    tft_cur_rank = rank_tft(tft_cur["decks"])
    tft_prev_by_id = {d["id"]: d for d in (tft_prev or {}).get("decks", [])}
    tft_prev_rank = rank_tft(list(tft_prev_by_id.values())) if tft_prev_by_id else {}
    tft_items = []
    for d in tft_cur["decks"]:
        prev = tft_prev_by_id.get(d["id"])
        tft_items.append(_tft_item(
            d, prev,
            tft_cur_rank[d["id"]],
            tft_prev_rank.get(d["id"]),
        ))

    # --- LoL
    lol_cur_rank = rank_lol(lol_cur["champs"])
    lol_prev_by_id = {c["id"]: c for c in (lol_prev or {}).get("champs", [])}
    lol_prev_rank = rank_lol(list(lol_prev_by_id.values())) if lol_prev_by_id else {}
    lol_items = []
    for c in lol_cur["champs"]:
        prev = lol_prev_by_id.get(c["id"])
        lol_items.append(_lol_item(
            c, prev,
            lol_cur_rank[c["id"]],
            lol_prev_rank.get(c["id"]),
            lol_cur.get("as_of"),
        ))

    # --- 패치 식별자 변경 (핫픽스/패치 탐지)
    tft_patch_changes = _patch_changes(
        tft_prev, tft_cur,
        [("patch_version", "patch_version"), ("patch_label", "patch_label"),
         ("ddragon_version", "ddragon_version")],
    )
    # LoL 은 직전 스냅샷이 있을 때만 비교한다(없으면 확인 불가 → baseline_required).
    lol_patch_changes = _patch_changes(
        lol_prev, lol_cur,
        [("patch", "patch"), ("ddragon_version", "ddragon_version")],
    ) if lol_prev else []

    patch_changes = ([{"game": "tft", **c} for c in tft_patch_changes]
                     + [{"game": "lol", **c} for c in lol_patch_changes])
    hotfix_detected = bool(patch_changes)

    # --- 변경 감지 항목 (배너 요약) — trend 가 same 이거나 변동 없는 항목은 뺀다.
    changed_items = []
    for game, items in (("tft", tft_items), ("lol", lol_items)):
        for it in items:
            if not it.get("changed"):
                continue
            changed_items.append({
                "game": game,
                "type": "deck" if game == "tft" else "champion",
                "id": it["id"],
                "name": it["name"],
                "trend": it["trend"],
                "delta_place": it["delta_place"],
                "delta_rank": it["delta_rank"],
                "tier_before": it.get("tier_before"),
                "tier_after": it["tier"],
                "rank_before": it.get("rank_before"),
                "rank_after": it.get("rank") if game == "tft" else it.get("derived_rank"),
                "avg_place_before": it.get("avg_place_before"),
                "avg_place_after": it.get("avg_place"),
                "changed_fields": list(it.get("changed_fields") or []),
                "summary": it.get("summary"),
            })
    meta_shift_detected = bool(changed_items)

    # --- 배너 요약
    up = sum(1 for i in changed_items if i["trend"] == "up")
    down = sum(1 for i in changed_items if i["trend"] == "down")
    new = sum(1 for i in changed_items if i["trend"] == "new")
    tier_swaps = [i for i in changed_items if "tier" in (i.get("changed_fields") or [])]
    tft_new_tier_swaps = [i for i in changed_items
                          if i["game"] == "tft" and i.get("tier_before") and i.get("tier_before") != i.get("tier_after")]
    if hotfix_detected:
        kind = "hotfix"
        headline = "패치/핫픽스 변경 감지 — " + ", ".join(
            f"{c['game'].upper()} {c['field']} {c['before']} → {c['after']}" for c in patch_changes[:2])
    elif meta_shift_detected:
        kind = "meta_shift"
        headline = f"메타 변동 감지 — {'TFT 덱' if any(i['game'] == 'tft' for i in changed_items) else 'LoL 챔피언'} {len(changed_items)}개 갱신"
    else:
        kind = "none"
        headline = "변동 없음"

    subline_bits = []
    if tft_prev and not tft_patch_changes:
        subline_bits.append(f"패치 {tft_cur['patch_version']}{(' ' + tft_cur['patch_label']) if tft_cur.get('patch_label') else ''} 유지")
    if changed_items:
        other = len(changed_items) - up - down - new
        subline_bits.append(f"▲{up} ▼{down}" + (f" NEW {new}" if new else "") + (f" · 기타 변동 {other}" if other else ""))
    if tft_new_tier_swaps:
        subline_bits.append("티어 변동 " + ", ".join(
            f"{i['name']} {i['tier_before']}→{i['tier_after']}" for i in tft_new_tier_swaps))
    if not lol_prev:
        subline_bits.append("LoL 증바람은 직전 스냅샷 없음(baseline_required)")

    baseline_status = {
        "tft": {
            "previous_available": tft_prev is not None,
            "baseline_required": tft_prev is None,
            "previous_as_of": (tft_prev or {}).get("as_of"),
            "previous_source": tft_prev_path,
            "previous_provenance": (tft_prev or {}).get("provenance"),
            "delta_baseline_date": tft_delta_baseline_date,
            "snapshot_files": find_all_previous("tft"),
        },
        "lol": {
            "previous_available": lol_prev is not None,
            "baseline_required": lol_prev is None,
            "previous_as_of": (lol_prev or {}).get("as_of"),
            "previous_source": lol_prev_path,
            "delta_baseline_date": lol_delta_baseline_date,
            "snapshot_files": find_all_previous("lol"),
            "reason": None if lol_prev else "LoL 증바람 데이터(패치 26.24 · 기준일 %s)는 저장소 이력 전체에서 동일해 비교 가능한 직전 스냅샷이 없습니다 — 추측 비교 대신 trend=\"new\"·baseline_required=true 로 표기" % (lol_cur.get("as_of") or "미상"),
        },
    }

    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "generator": "scripts/compute_meta_deltas.py",
        "sources": {
            "tft": tft_cur["source"],
            "lol": lol_cur["source"],
            "previous_tft": tft_prev_path,
            "previous_lol": lol_prev_path,
        },
        "rules": {
            "trend_values": ["up", "down", "new", "same"],
            "delta_place": "현재 평균 등수 − 직전 평균 등수 (음수 = 개선 · 등수 숫자가 작아짐)",
            "delta_rank": "직전 순위 − 현재 순위 (양수 = 순위 상승)",
            "delta_place_threshold": DELTA_PLACE_THRESHOLD,
            "tft_rank_order": "평균 등수 오름차순 → top4_rate 내림차순 → id 오름차순",
            "lol_rank_order": "편집 티어(S+=3 · S=2 · A=1) 내림차순 → 대표 증강 점수(augScores[bestAug]) 내림차순 → #lol-data 원본 순서 (실경기 순위 아님)",
            "trend_rule": "직전 스냅샷 없음 → new. TFT: delta_place ±0.01 이상이면 그 방향, 아니면 delta_rank → delta_tier 순. LoL: delta_rank → delta_tier 순(평균 등수 통계 없음).",
            "hotfix_detected": "패치 식별자(patch_version · patch_label · ddragon_version · LoL patch)가 직전 스냅샷과 다를 때만 true",
            "meta_shift_detected": "통계·티어·순위가 직전 스냅샷과 달라 changed_items 가 1건 이상일 때 true",
            "snapshot_baseline": "오늘(KST · 현재 데이터 as_of 날짜) 이전 날짜의 data/meta-snapshots/<game>-*.json 중 가장 최신 — 오늘 날짜 스냅샷은 기록일 뿐 기준에서 제외(247-A 일별 롤링)",
            "delta_baseline_date": "선택된 직전 스냅샷의 날짜(YYYY-MM-DD) — 기준이 없으면 null",
        },
        "hotfix_detected": hotfix_detected,
        "meta_shift_detected": meta_shift_detected,
        "patch_changes": patch_changes,
        "changed_items": changed_items,
        "banner": {
            "show": hotfix_detected or meta_shift_detected,
            "kind": kind,
            "headline": headline,
            "subline": " · ".join(subline_bits),
            "changed_count": len(changed_items),
            "up": up,
            "down": down,
            "new": new,
            "as_of": tft_cur["as_of"],
            "baseline_as_of": (tft_prev or {}).get("as_of"),
            "delta_baseline_date": tft_delta_baseline_date,
        },
        "baseline_status": baseline_status,
        "games": {
            "tft": {
                "patch_version": tft_cur["patch_version"],
                "patch_label": tft_cur["patch_label"],
                "ddragon_version": tft_cur["ddragon_version"],
                "meta_checked": tft_cur["meta_checked"],
                "as_of": tft_cur["as_of"],
                "previous_as_of": (tft_prev or {}).get("as_of"),
                "previous_source": tft_prev_path,
                "delta_baseline_date": tft_delta_baseline_date,
                "baseline_required": tft_prev is None,
                "patch_changes": tft_patch_changes,
                "item_count": len(tft_items),
                "trend_counts": _count_trends(tft_items),
                "items": tft_items,
            },
            "lol": {
                "patch": lol_cur["patch"],
                "ddragon_version": lol_cur["ddragon_version"],
                "as_of": lol_cur["as_of"],
                "previous_as_of": (lol_prev or {}).get("as_of"),
                "previous_source": lol_prev_path,
                "delta_baseline_date": lol_delta_baseline_date,
                "baseline_required": lol_prev is None,
                "patch_changes": lol_patch_changes,
                "item_count": len(lol_items),
                "trend_counts": _count_trends(lol_items),
                "items": lol_items,
            },
        },
    }
    return payload


def _count_trends(items: list[dict]) -> dict:
    out = {"up": 0, "down": 0, "new": 0, "same": 0}
    for it in items:
        t = it.get("trend")
        if t in out:
            out[t] += 1
    return out


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_check(payload: dict) -> int:
    if not OUT_PATH.exists():
        print(f"[check] FAIL — {OUT_PATH.relative_to(ROOT)} 가 없습니다 (--write 로 생성)")
        return 1
    saved = _read_json(OUT_PATH)
    # generated_at 은 실행 시각이라 비교에서 뺀다.
    a = dict(saved)
    b = dict(payload)
    a.pop("generated_at", None)
    b.pop("generated_at", None)
    if a == b:
        print("[check] OK — data/generated/meta-deltas.json 이 재계산 결과와 같습니다")
        return 0
    keys = sorted(set(a) | set(b))
    diff = [k for k in keys if a.get(k) != b.get(k)]
    print("[check] FAIL — 차이 필드: " + ", ".join(diff))
    return 1


def print_summary(payload: dict) -> None:
    g = payload["games"]
    print(f"[deltas] hotfix_detected={payload['hotfix_detected']} · meta_shift_detected={payload['meta_shift_detected']} · changed_items={len(payload['changed_items'])}")
    print(f"  banner: [{payload['banner']['kind']}] {payload['banner']['headline']}")
    if payload["banner"]["subline"]:
        print(f"          {payload['banner']['subline']}")
    for game, title in (("tft", "TFT 덱"), ("lol", "LoL 증바람")):
        info = g[game]
        print(f"  {title}: {info['item_count']}개 · trend {info['trend_counts']} · baseline_required={info['baseline_required']}")
        for it in info["items"]:
            if it.get("changed") or it.get("trend") == "same":
                print(f"    - {it['id']:10s} {it['trend']:4s}  {it.get('summary')}")
    bs = payload["baseline_status"]
    print(f"  baseline: tft previous={bs['tft']['previous_source']} · date={bs['tft'].get('delta_baseline_date')} · lol previous={bs['lol']['previous_source']} (baseline_required={bs['lol']['baseline_required']})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="149-A 패치 변동 델타 엔진 (TFT 덱 · LoL 증바람)")
    ap.add_argument("--write", action="store_true", help="data/generated/meta-deltas.json 저장")
    ap.add_argument("--check", action="store_true", help="저장본 == 재계산 결과 확인")
    ap.add_argument("--json", action="store_true", help="요약 JSON 한 줄 출력")
    ap.add_argument("--as-of", default=None, help="generated_at 기준 시각 ISO (기본: 지금 KST)")
    args = ap.parse_args(argv)

    now = None
    if args.as_of:
        now = datetime.fromisoformat(args.as_of)
        if now.tzinfo is None:
            now = now.replace(tzinfo=KST)

    try:
        snap_path = None
        if args.write:
            # 251-A: 오늘자 LoL 일별 스냅샷을 먼저 저장한다 — 이 기록이 있으면 이번 델타 기준은 직전 날짜 스냅샷이고,
            # 오늘자 스냅샷 자체는 내일의 기준이 된다(247-A TFT 일별 롤링과 같은 순서).
            today_kst = (now or datetime.now(KST)).astimezone(KST).date().isoformat()
            snap_path = write_lol_daily_snapshot(today_kst)
        payload = build_payload(now)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"[deltas] ERROR: {exc}", file=sys.stderr)
        return 2

    rc = 0
    if args.write:
        _write_json(OUT_PATH, payload)
        if snap_path is not None:
            print(f"[deltas] wrote {_rel(snap_path)} (오늘자 LoL 일별 스냅샷 · 내일의 델타 기준)")
        print(f"[deltas] wrote {_rel(OUT_PATH)}")
    if args.check:
        rc = cmd_check(payload)

    if args.json:
        summary = {
            "ok": rc == 0,
            "hotfix_detected": payload["hotfix_detected"],
            "meta_shift_detected": payload["meta_shift_detected"],
            "changed_items": len(payload["changed_items"]),
            "banner": payload["banner"],
            "tft": payload["games"]["tft"]["trend_counts"],
            "lol": payload["games"]["lol"]["trend_counts"],
            "baseline_status": {
                "tft": {k: payload["baseline_status"]["tft"][k] for k in ("previous_available", "baseline_required", "previous_source", "delta_baseline_date")},
                "lol": {k: payload["baseline_status"]["lol"][k] for k in ("previous_available", "baseline_required", "previous_source", "delta_baseline_date")},
            },
            "delta_baseline_date": payload["games"]["tft"].get("delta_baseline_date"),
        }
        print(json.dumps(summary, ensure_ascii=False))
    elif not args.write or args.check:
        print_summary(payload)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
