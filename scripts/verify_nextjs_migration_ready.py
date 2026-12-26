#!/usr/bin/env python3
"""140-A — Next.js + Supabase + Google Sheets 실서비스 이관 사전 게이트 (단일 명령).

    python3 scripts/verify_nextjs_migration_ready.py
    python3 scripts/verify_nextjs_migration_ready.py --json
    python3 scripts/verify_nextjs_migration_ready.py --verbose

정적 v1(goldmir-95.github.io)에서 Next.js 실서비스로 넘어가기 전에 반드시 통과해야 하는
4개 영역을 **한 명령으로** 검증합니다. 전부 오프라인(저장소 파일만 읽음 · 네트워크 없음)이며
어떤 원본 데이터도 고치지 않습니다.

  1) Google Sheets 10열 스키마 (`missions` · `ananta_missions`)
       - 실버 팰리스 `missions` 10열(109-A 운영팩) + 확장 3열, 행 검증·왕복 변환 무손실
       - ANANTA `ananta_missions` 10열 기반 + 확장 8열(18열), sample 검증·왕복 무손실
       - 두 시트의 공통 10열 이름·순서가 같아야 한다(스키마 단일 출처 대조)
  2) Supabase RLS 정책 (`search_events` · `page_events`)
       - 두 테이블 모두 RLS 활성 · anon/authenticated 전면 차단(default deny)
       - anon/authenticated × select/insert/update/delete 실효 권한 전부 false (matrix)
       - service_role 은 service_role 전용 INSERT 만 허용(page_events 는 append-only)
       - 공개 역할 대상 permissive 정책 0 · RESTRICTIVE deny 정책(using/with check false) 존재
  3) 14일 KST 재검색률 6대 경계 조건 (`scripts/kpi_report_125a.py::compute_research_rate`)
       - 당일(0일) 제외 · +1일~+14일 포함 · +15일(00:00 KST) 제외
       - 관찰 미완료 브라우저 분모 제외(first_seen > D-14) · is_test=true 제외 · results<0 제외
       - 같은 경계가 supabase/analytics.sql · analytics_reports_5.sql 에도 있는지 정적 대조
  4) PII 30+ 변형 차단 (`scripts/search_pii_guard.py`)
       - 이메일·전화·URL·주민번호·카드·긴 숫자열, 하이픈/공백/전각 변형, 80자 절단 밖 PII
       - 37개 변형 전부 차단(sanitize_query → None) + 정상 게임 검색어 16개는 통과(과차단 0)

종료 코드 0 = 4개 영역 전부 통과, 1 = 하나라도 실패.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

KST = timezone(timedelta(hours=9))

SILVER_MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
ANANTA_SCHEMA = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
ANANTA_SAMPLE = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
SUPABASE_SCHEMA = ROOT / "supabase" / "schema.sql"
ANALYTICS_SQL = ROOT / "supabase" / "analytics.sql"
ANALYTICS_REPORTS_SQL = ROOT / "supabase" / "analytics_reports_5.sql"

# 14일 KST 재검색률 기준일(고정) — 테스트와 같은 날짜를 쓴다.
REPORT_DATE = date(2026, 12, 26)


class Gate:
    """게이트 결과 수집기 — 영역(section)별 check 목록."""

    def __init__(self) -> None:
        self.sections: list[dict] = []
        self._cur: dict | None = None

    def section(self, key: str, title: str) -> None:
        self._cur = {"key": key, "title": title, "checks": []}
        self.sections.append(self._cur)

    def check(self, name: str, cond: bool, detail: str = "") -> bool:
        assert self._cur is not None, "section() 를 먼저 호출하세요"
        ok = bool(cond)
        self._cur["checks"].append({"name": name, "ok": ok, "detail": str(detail)[:300]})
        return ok

    @property
    def ok(self) -> bool:
        return all(c["ok"] for s in self.sections for c in s["checks"])

    def failures(self) -> list[str]:
        out = []
        for s in self.sections:
            for c in s["checks"]:
                if not c["ok"]:
                    out.append(f"[{s['key']}] {c['name']}" + (f" — {c['detail']}" if c["detail"] else ""))
        return out


# --------------------------------------------------------------------------- #
# 1) Google Sheets 10열 스키마 — missions · ananta_missions
# --------------------------------------------------------------------------- #
def check_sheets_schema(g: Gate) -> None:
    import validate_ananta_missions_sheet as vams
    import validate_missions_sheet as vms

    g.section("sheets", "Google Sheets 10열 스키마 (missions · ananta_missions)")

    # 공통 기반: 실버 팰리스 10열(109-A 운영팩)
    base10 = list(vms.SHEET_COLUMNS)
    g.check("missions 10열 컬럼 정의", base10 == [
        "status", "slug", "title", "aliases", "next_action",
        "location_or_requirement", "steps", "game_version", "verified_at", "source_url",
    ], ",".join(base10))

    # ananta 스키마의 base_10 이 실버 10열과 같은 이름·같은 순서인지(단일 출처 대조)
    ananta_schema = json.loads(ANANTA_SCHEMA.read_text(encoding="utf-8"))
    ananta_base10 = list((ananta_schema.get("x-nexa-columns") or {}).get("base_10") or [])
    g.check("ananta_missions base_10 == missions 10열(이름·순서)", ananta_base10 == base10,
            f"ananta={ananta_base10}")
    g.check("ananta_missions 스키마 메타(탭·검증기)",
            (ananta_schema.get("x-nexa") or {}).get("sheet_tab") == "ananta_missions"
            and (ananta_schema.get("x-nexa") or {}).get("validator") == "scripts/validate_ananta_missions_sheet.py")

    # --- 실버 팰리스 missions 시트 ---
    silver = vms.load_sheet(SILVER_MISSIONS)
    silver_summary = vms.summarize(silver)
    g.check("missions 시트 검증 오류 0", silver_summary["problems"] == [],
            "; ".join(silver_summary["problems"][:3]))
    g.check("missions 행 전체 10열 충족",
            silver_summary["rows"] > 0
            and silver_summary["rows_with_all_10_columns"] == silver_summary["rows"],
            f"{silver_summary['rows_with_all_10_columns']}/{silver_summary['rows']}")
    g.check("missions 왕복 변환 무손실(10열↔JSON)",
            bool(silver_summary["roundtrip_lossless"]))
    g.check("missions published/draft 필터",
            len(vms.published_rows(silver["rows"])) == silver_summary["published"]
            and len(vms.draft_rows(silver["rows"])) == silver_summary["draft"]
            and all(r.get("status") == "published" for r in vms.published_rows(silver["rows"])))

    # --- ANANTA ananta_missions 시트 ---
    ananta = vams.load_sheet(ANANTA_SAMPLE)
    ananta_summary = vams.summarize(ananta)
    g.check("ananta_missions 시트 검증 오류 0", ananta_summary["problems"] == [],
            "; ".join(ananta_summary["problems"][:3]))
    g.check("ananta_missions 18열(공통 10 + 확장 8)",
            ananta_summary["sheet_columns"] == list(vams.ALL_COLUMNS) and len(vams.ALL_COLUMNS) == 18
            and set(vams.EXTRA_COLUMNS) == {
                "category", "region", "district", "chapter",
                "open_world_elements", "official_source_url", "tip", "likes"},
            f"{len(vams.ALL_COLUMNS)}열")
    g.check("ananta_missions 행 전체 필수 열·10열 기반 충족",
            ananta_summary["rows"] > 0
            and ananta_summary["rows_with_all_base_10"] >= 1
            and not [
                (i, c) for i, row in enumerate(ananta["rows"])
                for c in (ananta_schema.get("x-nexa-required-columns") or [])
                if not isinstance(row, dict) or c not in row
            ],
            f"rows={ananta_summary['rows']} · 10열 충족 {ananta_summary['rows_with_all_base_10']}"
            f" · 18필드 충족 {ananta_summary['rows_with_all_18_fields']}")
    g.check("ananta_missions published 행 official_source_url 필수",
            all(r.get("official_source_url") for r in vams.published_rows(ananta["rows"])))
    g.check("ananta_missions 왕복 변환 무손실(18열↔JSON)",
            bool(ananta_summary["roundtrip_lossless"]))
    # slug 불변(같은 제목이면 slug 유지) — 같은 시트를 이전/현재로 비교해 오류 0
    g.check("ananta_missions slug 불변 규칙",
            vams.slug_stability_problems(ananta["rows"], ananta["rows"]) == []
            and vams.mission_url("sample-nova-city-downtown-explore") == "/ananta/missions/sample-nova-city-downtown-explore")
    g.check("ananta_missions published/draft 필터",
            len(vams.published_rows(ananta["rows"])) == ananta_summary["published"]
            and all(r.get("status") == "published" for r in vams.published_rows(ananta["rows"])))


# --------------------------------------------------------------------------- #
# 2) Supabase RLS 정책 — search_events · page_events
# --------------------------------------------------------------------------- #
def check_supabase_rls(g: Gate) -> None:
    import rls_policy_audit as rpa

    g.section("rls", "Supabase RLS 정책 (search_events · page_events anon/authenticated 차단)")

    sql_text = SUPABASE_SCHEMA.read_text(encoding="utf-8")
    audit = rpa.audit_schema(sql_text)
    tables = audit.get("tables") or {}
    matrix = audit.get("matrix") or {}

    g.check("RLS 정적 감사 high 소견 0", audit.get("ok") is True and audit.get("high_findings") == [],
            f"high={len(audit.get('high_findings') or [])}")
    g.check("대상 테이블 2종 존재", {"search_events", "page_events"} <= set(tables), ",".join(sorted(tables)))

    for t in ("search_events", "page_events"):
        info = tables.get(t) or {}
        g.check(f"{t}: RLS 활성(enable row level security)", info.get("rls_enabled") is True)
        deny = [p for p in info.get("policies") or []
                if p.get("permissive") is False and p.get("for") == "all"
                and {"anon", "authenticated"} <= set(p.get("roles") or [])
                and p.get("using") == "false" and p.get("with_check") == "false"]
        g.check(f"{t}: RESTRICTIVE deny 정책(using/with check false)", len(deny) >= 1)
        permissive_public = [p for p in info.get("policies") or []
                             if p.get("permissive") is True
                             and set(p.get("roles") or []) & {"anon", "authenticated", "public"}]
        g.check(f"{t}: 공개 역할 permissive 정책 0", permissive_public == [],
                json.dumps(permissive_public, ensure_ascii=False)[:200])
        m = matrix.get(t) or {}
        for role in ("anon", "authenticated"):
            ops = m.get(role) or {}
            g.check(f"{t}: {role} 전 권한 차단(select/insert/update/delete)",
                    ops == {"select": False, "insert": False, "update": False, "delete": False},
                    json.dumps(ops, ensure_ascii=False))
        svc = m.get("service_role") or {}
        g.check(f"{t}: service_role INSERT 허용", svc.get("insert") is True, json.dumps(svc, ensure_ascii=False))
        if t == "page_events":
            g.check("page_events: append-only(service_role update/delete 불가)",
                    svc.get("update") is False and svc.get("delete") is False,
                    json.dumps(svc, ensure_ascii=False))

    # SQL 원문의 기본 거부 조항 확인(감사 외 교차 확인)
    g.check("schema.sql: anon·authenticated revoke + service_role grant",
            sql_text.count("revoke all on table public.search_events from anon, authenticated") >= 1
            and sql_text.count("revoke all on table public.page_events from anon, authenticated") >= 1
            and "grant select, insert on table public.page_events to service_role" in sql_text)
    g.check("schema.sql: PII 차단 트리거(search_events_guard_pii)",
            "create trigger search_events_guard_pii_trg" in sql_text
            and "before insert or update of query_norm on public.search_events" in sql_text)


# --------------------------------------------------------------------------- #
# 3) 14일 KST 재검색률 6대 경계 조건
# --------------------------------------------------------------------------- #
def check_research_rate_boundaries(g: Gate) -> None:
    import kpi_report_125a as kpi

    g.section("research_rate_14d", "14일 KST 재검색률 6대 경계 조건")

    D = REPORT_DATE

    def ev(eid: str, sid: str, when: str, term: str, results: int, is_test: bool = False) -> dict:
        return {"id": eid, "session_id": sid, "created_at": when + "+09:00",
                "query_norm": term, "results": results, "is_test": is_test}

    # 브라우저 bA: first_seen 2026-12-01 (D-14=12-12 이전) → 관찰 완료
    seed = ev("seed", "bA", "2026-12-01 09:00:00", "시드검색", 5)

    # ① 당일(0일) 제외
    r = kpi.compute_research_rate([
        seed,
        ev("z1", "bA", "2026-12-15 10:00:00", "당일검색", 0),
        ev("r1", "bA", "2026-12-15 23:59:59", "당일검색", 3),
    ], D)
    g.check("① 당일(0일) 재검색 제외", r["zero_result_events"] == 1 and r["researched_events"] == 0
            and r["researched_rate_14d_pct"] == 0.0, json.dumps(r, ensure_ascii=False))

    # ② +1일 00:00:00 KST 포함
    r = kpi.compute_research_rate([
        seed,
        ev("z2", "bA", "2026-12-15 10:00:00", "다음날검색", 0),
        ev("r2", "bA", "2026-12-16 00:00:00", "다음날검색", 2),
    ], D)
    g.check("② +1일 00:00:00 KST 재검색 포함", r["zero_result_events"] == 1 and r["researched_events"] == 1
            and r["researched_rate_14d_pct"] == 100.0, json.dumps(r, ensure_ascii=False))

    # ③ +14일 23:59:59 KST 포함 (zero_date 12-13 → +14일 = 12-27)
    r = kpi.compute_research_rate([
        seed,
        ev("z3", "bA", "2026-12-13 00:00:00", "십사일끝", 0),
        ev("r3", "bA", "2026-12-27 23:59:59", "십사일끝", 2),
    ], D)
    g.check("③ +14일 23:59:59 KST 재검색 포함", r["zero_result_events"] == 1 and r["researched_events"] == 1
            and r["researched_rate_14d_pct"] == 100.0, json.dumps(r, ensure_ascii=False))

    # ④ +15일 00:00:00 KST 제외 (zero_date 12-14 → +15일 = 12-29 00:00:00)
    r = kpi.compute_research_rate([
        seed,
        ev("z4", "bA", "2026-12-14 09:00:00", "십오일정각", 0),
        ev("r4", "bA", "2026-12-29 00:00:00", "십오일정각", 2),
    ], D)
    g.check("④ +15일 00:00:00 KST 재검색 제외", r["zero_result_events"] == 1 and r["researched_events"] == 0
            and r["researched_rate_14d_pct"] == 0.0, json.dumps(r, ensure_ascii=False))

    # ⑤ 관찰 미완료 브라우저 분모 제외 — bNew 의 first_seen(12-20) > D-14(12-12)
    r = kpi.compute_research_rate([
        ev("z5", "bNew", "2026-12-20 10:00:00", "미완료검색", 0),
        ev("r5", "bNew", "2026-12-21 10:00:00", "미완료검색", 2),
    ], D)
    g.check("⑤ 관찰 미완료 브라우저 분모 제외",
            r["zero_result_events"] == 0 and r["excluded_incomplete_events"] == 1
            and r["incomplete_browsers"] == 1 and r["researched_rate_14d_pct"] is None,
            json.dumps(r, ensure_ascii=False))
    # 경계: first_seen = D-14(12-12) 는 관찰 완료 → 분모 포함
    r = kpi.compute_research_rate([
        ev("s5", "bEdge", "2026-12-12 23:59:59", "경계브라우저", 4),
        ev("z5b", "bEdge", "2026-12-20 10:00:00", "경계검색", 0),
        ev("r5b", "bEdge", "2026-12-21 10:00:00", "경계검색", 2),
    ], D)
    g.check("⑤b first_seen = D-14 브라우저는 관찰 완료(분모 포함)",
            r["zero_result_events"] == 1 and r["researched_events"] == 1,
            json.dumps(r, ensure_ascii=False))

    # ⑥ is_test=true 제외 (0건 이벤트·재검색 이벤트 둘 다)
    r = kpi.compute_research_rate([
        seed,
        ev("z6t", "bA", "2026-12-18 10:00:00", "테스트0건", 0, is_test=True),
        ev("z6", "bA", "2026-12-18 11:00:00", "테스트재검색", 0),
        ev("r6t", "bA", "2026-12-19 11:00:00", "테스트재검색", 2, is_test=True),
    ], D)
    g.check("⑥ is_test=true 제외(0건·재검색 모두)",
            r["zero_result_events"] == 1 and r["researched_events"] == 0
            and r["test_events_excluded"] == 2, json.dumps(r, ensure_ascii=False))

    # ⑦ results<0(unknown) 제외 — 0건 이벤트도 재검색 이벤트도 아니다
    r = kpi.compute_research_rate([
        seed,
        ev("z7", "bA", "2026-12-18 12:00:00", "음수재검색", 0),
        ev("r7", "bA", "2026-12-19 12:00:00", "음수재검색", -1),
        ev("u7", "bA", "2026-12-19 13:00:00", "로딩검색", -1),
    ], D)
    g.check("⑦ results<0 제외(분모·재검색 모두, unknown 별도 집계)",
            r["zero_result_events"] == 1 and r["researched_events"] == 0
            and r["unknown_results_events"] == 2, json.dumps(r, ensure_ascii=False))

    # 합성 시나리오 종합 — 6대 경계가 한 창 안에서 동시에 성립
    events = [
        seed,
        ev("c1z", "bA", "2026-12-15 10:00:00", "당일검색", 0),          # ① 당일 → 미재검색
        ev("c1r", "bA", "2026-12-15 23:59:59", "당일검색", 3),
        ev("c2z", "bA", "2026-12-16 12:00:00", "플러스원", 0),           # ② +1 → 재검색
        ev("c2r", "bA", "2026-12-17 00:00:00", "플러스원", 2),
        ev("c3z", "bA", "2026-12-13 00:00:00", "플러스십사", 0),         # ③ +14 → 재검색
        ev("c3r", "bA", "2026-12-27 23:59:59", "플러스십사", 2),
        ev("c4z", "bA", "2026-12-14 09:00:00", "플러스십오", 0),         # ④ +15 → 미재검색
        ev("c4r", "bA", "2026-12-29 00:00:00", "플러스십오", 2),
        ev("c5z", "bNew", "2026-12-20 10:00:00", "미완료검색", 0),       # ⑤ 미완료 → 분모 제외
        ev("c5r", "bNew", "2026-12-21 10:00:00", "미완료검색", 2),
        ev("c6zt", "bA", "2026-12-18 10:00:00", "테스트0건", 0, is_test=True),   # ⑥ is_test → 제외
        ev("c6z", "bA", "2026-12-18 11:00:00", "테스트재검색", 0),
        ev("c6rt", "bA", "2026-12-19 11:00:00", "테스트재검색", 2, is_test=True),
        ev("c7z", "bA", "2026-12-18 12:00:00", "음수재검색", 0),         # ⑦ results<0 → 제외
        ev("c7r", "bA", "2026-12-19 12:00:00", "음수재검색", -1),
        ev("c7u", "bA", "2026-12-19 13:00:00", "로딩검색", -1),
    ]
    r = kpi.compute_research_rate(events, D)
    g.check("합성 종합: 분모 6 · 재검색 2 · 33.33%",
            r["zero_result_events"] == 6 and r["researched_events"] == 2
            and r["researched_rate_14d_pct"] == 33.33, json.dumps(r, ensure_ascii=False))
    g.check("합성 종합: 제외 건수(미완료 1 · unknown 2 · is_test 2)",
            r["excluded_incomplete_events"] == 1 and r["unknown_results_events"] == 2
            and r["test_events_excluded"] == 2, json.dumps(r, ensure_ascii=False))

    # SQL 정적 대조 — 같은 경계가 analytics SQL 에도 있는지
    sql = ANALYTICS_SQL.read_text(encoding="utf-8")
    sql5 = ANALYTICS_REPORTS_SQL.read_text(encoding="utf-8")
    sql_checks = {
        "창 [D-13 00:00, D+1 00:00) KST": "(p.report_date - 13)" in sql and "(p.report_date + 1)" in sql,
        "재검색 +1일 시작(z.zero_date + 1)": "(z.zero_date + 1)" in sql,
        "재검색 +15일 미포함(z.zero_date + 15)": "(z.zero_date + 15)" in sql,
        "관찰 완료 first_seen <= report_date - 14": "report_date - 14" in sql and "report_date - 14" in sql5,
        "is_test = false 제외": "is_test = false" in sql and "is_test = false" in sql5,
        "results >= 0 · results < 0 unknown 분리": "results >= 0" in sql and "results < 0" in sql,
    }
    for name, ok in sql_checks.items():
        g.check(f"SQL 정적 대조: {name}", ok)


# --------------------------------------------------------------------------- #
# 4) PII 30+ 변형 차단
# --------------------------------------------------------------------------- #
PII_VARIANTS: tuple[tuple[str, str], ...] = (
    # 이메일 (6)
    ("hong@naver.com", "email"),
    ("HONG@NAVER.COM", "email"),
    ("test.user+tag@example.co.kr", "email"),
    ("hong＠naver.com", "email"),
    ("ｈｏｎｇ＠ｎａｖｅｒ．ｃｏｍ", "email"),
    ("메일 hong@naver.com", "email"),
    # URL (6)
    ("https://example.com", "url"),
    ("http://naver.com/x?y=1", "url"),
    ("www.naver.com", "url"),
    ("WWW.NAVER.COM", "url"),
    ("HTTPS://A.B", "url"),
    ("문의 https://cafe.naver.com/abc", "url"),
    # 전화 — 하이픈·공백·점·괄호·전각·국제 (12)
    ("010-1234-5678", "phone"),
    ("01012345678", "phone"),
    ("010 1234 5678", "phone"),
    ("010.1234.5678", "phone"),
    ("010－1234－5678", "phone"),
    ("０１０-１２３４-５６７８", "phone"),
    ("02-123-4567", "phone"),
    ("031-123-4567", "phone"),
    ("1588-1234", "phone"),
    ("+82 10-1234-5678", "phone"),
    ("+82-10-1234-5678", "phone"),
    ("+1 (415) 555-2671", "phone"),
    # 주민등록번호 — 하이픈·공백·무구분·전각 (4)
    ("900101-1234567", "rrn"),
    ("9001011234567", "rrn"),
    ("900101 1234567", "rrn"),
    ("９００１０１-１２３４５６７", "rrn"),
    # 카드번호 — 하이픈·공백·무구분·전각 (5)
    ("4111-1111-1111-1111", "card"),
    ("4111111111111111", "card"),
    ("4111 1111 1111 1111", "card"),
    ("5500-0000-0000-0004", "card"),
    ("４１１１-１１１１-１１１１-１１１１", "card"),
    # 긴 숫자열 (2)
    ("1234567890123", "long_id"),
    ("1234-5678-9012-3456", "long_id"),
    # 문장 속·80자 절단 밖 PII (2)
    ("연락처 010 1234 5678", "phone"),
    ("a" * 75 + "@example.com", "email"),
)

# 정상 통과(과차단 0) 대조군 — 게임 검색어·날짜·쿠폰 코드
PII_NORMAL_QUERIES: tuple[str, ...] = (
    "실버 팰리스", "실버팰리스", "ㅅㅂㅍㄹㅅ", "ㅍㅋㅁ", "10M1NTRNR", "LoL 26.24",
    "TFT 19.2", "증강3택", "원신 7.3", "활력240", "메이플", "보석건틀릿",
    "2026-12-25", "디아4 시즌10", "명조", "스타레일 4.8",
)


def check_pii_variants(g: Gate) -> None:
    import search_pii_guard as guard

    g.section("pii", "PII 30+ 변형 차단 (이메일·전화·URL·주민번호·카드·하이픈/공백/전각 변형)")

    blocked = 0
    leaks: list[str] = []
    for text, kind in PII_VARIANTS:
        kinds = guard.pii_kinds(text)
        hit = bool(kinds) and guard.sanitize_query(text) is None
        kind_ok = kind in kinds or (kind == "phone" and any(k.startswith("phone") for k in kinds))
        if hit and kind_ok:
            blocked += 1
        else:
            leaks.append(f"{text!r} → {kinds}")
    g.check(f"PII 변형 {len(PII_VARIANTS)}개 전부 차단(sanitize_query → None)",
            blocked == len(PII_VARIANTS), f"{blocked}/{len(PII_VARIANTS)}" + (f" leaks={leaks[:3]}" if leaks else ""))
    g.check("PII 변형 30개 이상", len(PII_VARIANTS) >= 30, str(len(PII_VARIANTS)))
    # 카테고리별 최소 커버리지
    kinds = [k for _, k in PII_VARIANTS]
    for kind in ("email", "url", "phone", "rrn", "card"):
        g.check(f"PII 카테고리 커버: {kind}", kinds.count(kind) >= 4, str(kinds.count(kind)))

    overblocked = [t for t in PII_NORMAL_QUERIES if guard.sanitize_query(t) != t or guard.contains_pii(t)]
    g.check("정상 게임 검색어 과차단 0", overblocked == [], repr(overblocked[:3]))
    # 80자 제한은 차단이 아니라 절단 — 정상 긴 검색어는 80자로 잘려 저장된다
    long_ok = "가" * 81
    out = guard.sanitize_query(long_ok)
    g.check("80자 절단 정책(차단 아님)", isinstance(out, str) and len(out) == 80)


# --------------------------------------------------------------------------- #
# 실행 · 출력
# --------------------------------------------------------------------------- #
SECTION_ORDER = ("sheets", "rls", "research_rate_14d", "pii")


def run_all() -> Gate:
    g = Gate()
    check_sheets_schema(g)
    check_supabase_rls(g)
    check_research_rate_boundaries(g)
    check_pii_variants(g)
    return g


def render_text(g: Gate, *, verbose: bool = False) -> str:
    lines = ["[140-A] Next.js 실서비스 이관 사전 게이트 — 4개 영역 단일 명령 검증"]
    for s in g.sections:
        ok_cnt = sum(1 for c in s["checks"] if c["ok"])
        total = len(s["checks"])
        mark = "PASS" if ok_cnt == total else "FAIL"
        lines.append(f"  [{mark}] {s['title']} ({ok_cnt}/{total})")
        for c in s["checks"]:
            if verbose or not c["ok"]:
                status = "✓" if c["ok"] else "✗"
                line = f"      {status} {c['name']}"
                if c["detail"] and (verbose or not c["ok"]):
                    line += f" — {c['detail']}"
                lines.append(line)
    total_checks = sum(len(s["checks"]) for s in g.sections)
    passed = sum(1 for s in g.sections for c in s["checks"] if c["ok"])
    lines.append(f"  결과: {passed}/{total_checks} 검사 통과 · {'READY(GO)' if g.ok else 'NOT READY(NO-GO)'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="140-A Next.js 실서비스 이관 사전 게이트")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    parser.add_argument("--verbose", action="store_true", help="통과한 검사도 모두 출력")
    args = parser.parse_args(argv)

    g = run_all()
    payload = {
        "task": "140-A",
        "gate": "nextjs-migration-ready",
        "ok": g.ok,
        "sections": g.sections,
        "failures": g.failures(),
        "counts": {
            s["key"]: {
                "total": len(s["checks"]),
                "passed": sum(1 for c in s["checks"] if c["ok"]),
            }
            for s in g.sections
        },
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_text(g, verbose=args.verbose))
        for failure in g.failures():
            print("  ✗", failure, file=sys.stderr)
    return 0 if g.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
