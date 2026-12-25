#!/usr/bin/env python3
"""Google Sheets missions 10열 CMS — 5분(300초) TTL 캐시 · Stale 폴백 시뮬레이터 (120-A 초안).

시트(Google Sheets `missions` 10열)를 읽어 사이트에 내보내는 CMS 경로의 캐시 동작을
결정적 시계(injected `now`, 초 단위)로 재현한다. 실제 네트워크·시트 API 는 쓰지 않는다.

    python3 scripts/cms_cache_sim.py        # 자체 점검(시나리오 5종) — rc 0

동작 규칙
  · TTL = 300초(5분). 캐시 나이 age = now - fetched_at 이 `age < 300` 이면 신선 → 업스트림 호출 0.
  · age >= 300 이면 만료 → 업스트림 시도.
      - 성공: 새 행으로 교체(신선), fetched_at = now.
      - 실패(5xx·타임아웃·형식 오류 등 어떤 예외든): 캐시가 있으면 **Stale 캐시 폴백**
        (마지막 성공 행 그대로 반환, stale=True, warning='stale_cache_fallback').
        캐시가 없으면(콜드 스타트) 빈 목록 + warning='cold_start_upstream_failure' — 예외를 밖으로 던지지 않는다.
  · Stale 폴백 뒤에도 캐시의 fetched_at 은 그대로 둔다 → 다음 조회는 다시 업스트림을 시도한다.
  · 업스트림 응답은 시트 행 목록(list)이어야 한다. 아니면 실패로 본다.
  · 기본 변환: `validate_missions_sheet.from_sheet_rows` (10열 셀 → JSON 행) →
    `validate_missions_sheet.published_rows` (status == 'published' 만 노출). 115-A 10열 표준 그대로.

헬퍼 API
  SheetCmsCache(fetch_rows, ttl_seconds=300, decode=..., filter_rows=...)  ·  cache.get(now) -> CmsResult
  TTL_SECONDS=300 · WARN_STALE_FALLBACK · WARN_COLD_START_FAILURE
"""
from __future__ import annotations

import copy
import dataclasses
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_missions_sheet as _vms  # noqa: E402

TTL_SECONDS = 300
WARN_STALE_FALLBACK = "stale_cache_fallback"
WARN_COLD_START_FAILURE = "cold_start_upstream_failure"

# source 값: "fresh"(방금 업스트림 성공) · "cache"(TTL 안 캐시 히트) · "stale"(만료 후 Stale 폴백) · "empty"(콜드 스타트 실패)
SOURCE_FRESH = "fresh"
SOURCE_CACHE = "cache"
SOURCE_STALE = "stale"
SOURCE_EMPTY = "empty"


@dataclasses.dataclass
class CmsResult:
    """캐시 조회 1회의 결과."""

    rows: list[dict]              # 노출 행(기본: published 만)
    source: str                   # fresh | cache | stale | empty
    stale: bool                   # Stale 캐시 폴백 여부
    warning: str | None           # 경고 플래그(폴백·콜드 실패 때만)
    error: str | None             # 업스트림 실패 메시지(실패 때만)
    upstream_called: bool         # 이번 조회에서 업스트림을 호출했는가
    upstream_calls: int           # 지금까지의 업스트림 호출 누계
    fetched_at: float | None      # 캐시에 저장된 데이터의 조회 시각(콜드 실패면 None)
    cache_age: float | None       # now - fetched_at (콜드 실패면 None)


def _default_decode(rows: list[dict]) -> list[dict]:
    """시트 행(10열 셀) → JSON 행(13필드). 이미 JSON 행이어도 같은 함수로 통과한다."""
    return _vms.from_sheet_rows(rows)


def _default_filter(rows: list[dict]) -> list[dict]:
    return _vms.published_rows(rows)


class SheetCmsCache:
    """TTL 300초 캐시 + Stale 폴백. 시계는 호출자가 `now`(초)로 넣는다."""

    def __init__(self, fetch_rows: Callable[[float], list],
                 *, ttl_seconds: int = TTL_SECONDS,
                 decode: Callable[[list], list] | None = None,
                 filter_rows: Callable[[list], list] | None = None):
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds 는 1 이상이어야 합니다")
        self.fetch_rows = fetch_rows
        self.ttl_seconds = int(ttl_seconds)
        self.decode = decode or _default_decode
        self.filter_rows = filter_rows or _default_filter
        self.upstream_calls = 0
        self._rows: list[dict] | None = None
        self._fetched_at: float | None = None

    # ------------------------------------------------------------------ 내부
    def _has_cache(self) -> bool:
        return self._rows is not None and self._fetched_at is not None

    def _is_fresh(self, now: float) -> bool:
        return self._has_cache() and (now - float(self._fetched_at)) < self.ttl_seconds

    def _serve_cache(self, now: float, *, source: str, stale: bool,
                     warning: str | None, error: str | None) -> CmsResult:
        age = now - float(self._fetched_at)
        return CmsResult(
            rows=copy.deepcopy(self._rows or []),
            source=source,
            stale=stale,
            warning=warning,
            error=error,
            upstream_called=False,
            upstream_calls=self.upstream_calls,
            fetched_at=self._fetched_at,
            cache_age=age,
        )

    # ------------------------------------------------------------------ 조회
    def get(self, now: float) -> CmsResult:
        """now(초) 기준으로 캐시 조회. 만료면 업스트림 시도(성공 갱신 · 실패 시 Stale 폴백)."""
        now = float(now)
        if self._is_fresh(now):
            return self._serve_cache(now, source=SOURCE_CACHE, stale=False, warning=None, error=None)

        self.upstream_calls += 1
        try:
            raw = self.fetch_rows(now)
            if not isinstance(raw, list):
                raise ValueError(f"업스트림 응답이 목록이 아닙니다: {type(raw).__name__}")
            rows = self.filter_rows(self.decode(copy.deepcopy(raw)))
            if not isinstance(rows, list):
                rows = list(rows)
            self._rows = copy.deepcopy(rows)
            self._fetched_at = now
            return CmsResult(
                rows=copy.deepcopy(rows),
                source=SOURCE_FRESH,
                stale=False,
                warning=None,
                error=None,
                upstream_called=True,
                upstream_calls=self.upstream_calls,
                fetched_at=now,
                cache_age=0.0,
            )
        except Exception as exc:  # noqa: BLE001 — 5xx·타임아웃·형식 오류 모두 같은 폴백 경로
            error = f"{type(exc).__name__}: {exc}"
            if self._has_cache():
                result = self._serve_cache(now, source=SOURCE_STALE, stale=True,
                                           warning=WARN_STALE_FALLBACK, error=error)
                result.upstream_called = True
                return result
            return CmsResult(
                rows=[],
                source=SOURCE_EMPTY,
                stale=False,
                warning=WARN_COLD_START_FAILURE,
                error=error,
                upstream_called=True,
                upstream_calls=self.upstream_calls,
                fetched_at=None,
                cache_age=None,
            )


# --------------------------------------------------------------------------- 자체 점검
def _selftest() -> int:
    sheet_v1 = [
        {"status": "published", "slug": "a-mission", "title": "임무 A", "aliases": "에이",
         "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계\n2단계",
         "game_version": "1.0", "verified_at": "2026-12-25", "source_url": "https://example.com/a"},
        {"status": "draft", "slug": "b-mission", "title": "임무 B", "aliases": "",
         "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계",
         "game_version": "1.0", "verified_at": "2026-12-25", "source_url": ""},
    ]
    sheet_v2 = [dict(sheet_v1[0], title="임무 A — 제목 수정")]

    state = {"version": 1, "fail": None}

    def fetch(now: float):
        if state["fail"]:
            raise state["fail"]
        return sheet_v1 if state["version"] == 1 else sheet_v2

    cache = SheetCmsCache(fetch)
    r0 = cache.get(0)
    assert r0.source == "fresh" and r0.upstream_calls == 1 and [r["slug"] for r in r0.rows] == ["a-mission"]
    r299 = cache.get(299)
    assert r299.source == "cache" and not r299.upstream_called and r299.upstream_calls == 1
    state["version"] = 2
    r301 = cache.get(301)
    assert r301.source == "fresh" and r301.upstream_calls == 2 and r301.rows[0]["title"] == "임무 A — 제목 수정"
    assert r301.rows[0]["slug"] == "a-mission"  # 제목이 바뀌어도 slug 유지
    state["fail"] = TimeoutError("upstream timeout")
    r601 = cache.get(601)
    assert r601.source == "stale" and r601.stale and r601.warning == WARN_STALE_FALLBACK
    assert [r["slug"] for r in r601.rows] == ["a-mission"]
    cold = SheetCmsCache(lambda now: (_ for _ in ()).throw(RuntimeError("503")))
    rcold = cold.get(0)
    assert rcold.rows == [] and rcold.warning == WARN_COLD_START_FAILURE and not rcold.stale

    print("[cms-cache-sim] 자체 점검 5종 OK — TTL 300초 · 신선 1 · 캐시 히트 0회 · 갱신 · Stale 폴백 · 콜드 스타트 실패")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
