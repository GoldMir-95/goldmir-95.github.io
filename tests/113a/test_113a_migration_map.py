#!/usr/bin/env python3
"""113-A — PR #195+#196 결합 정합성 점검 · Next.js·Supabase·시트 CMS 이관 매핑 구조 검증 테스트.

    python3 tests/113a/test_113a_migration_map.py

검증 범위 (docs/113a-pr195-196-and-migration-map.md)
  1) 문서 — 필수 절·기록(결합 점검·미해소 이슈·이관 매핑 3종·제안 표기)
  2) 결합 점검 스냅샷 — 문서 `<!-- 113A-AUDIT -->` JSON 의 SHA·파일 수·충돌 0·누락 선행분·FAIL 근거
  3) missions 매핑 — `data/game-data/silver-palace/missions.json` 실측 == 문서 `<!-- 113A-MISSIONS -->` JSON
     + 로더/허브 검증 규칙 토큰 + Google Sheets 연동 코드 0건
  4) Supabase/PostgreSQL 제안 — repo 내 SQL·Supabase 정의 0건(미정의) 확인, `<!-- 113A-SQL -->` JSON,
     KST 반열린 창 경계·PII 금지 CHECK·RLS·results<0 제외·squish·session anchor 토큰,
     chrome.js 가 검색어 원문 q 를 GA4 로 보내지 않음
  5) Next.js 이관 매핑 — `<!-- 113A-MIGRATION -->` JSON == 저장소·dist 실측(HTML·search.json·허브·도구·
     /codes/·/feed/·i18n 3언어·sitemap), N1~N18 갭 체크리스트

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
DOC_PATH = ROOT / "docs/113a-pr195-196-and-migration-map.md"
DOC_TEXT = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
CHROME_JS = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
GAME_DATA_PY = (ROOT / "scripts/game_data.py").read_text(encoding="utf-8")
SP_HUB = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")

KST = timezone(timedelta(hours=9))
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
PHONE_RE = re.compile(r"\+?\d[\d\s-]{7,}\d")

passed = 0
failed = 0
skipped = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("PASS " + name)
    else:
        failed += 1
        print("FAIL " + name + (" " + detail if detail else ""))


def skip(name, why):
    global skipped
    skipped += 1
    print("SKIP " + name + " — " + why)


def json_block(text, marker):
    at = text.find(marker)
    if at < 0:
        return None
    start = text.find("```json", at)
    if start < 0:
        return None
    end = text.find("```", start + 7)
    try:
        return json.loads(text[start + 7:end].strip())
    except Exception:
        return None


# ============================================================================ 1. 문서
check("문서 존재", DOC_PATH.exists() and len(DOC_TEXT) > 10000, "len=%d" % len(DOC_TEXT))
check("문서에 충돌 표식 없음", "<<<<<<<" not in DOC_TEXT and ">>>>>>>" not in DOC_TEXT)
for token, label in [
    ("## 0.", "0장"), ("## 1.", "1장"), ("## 2.", "2장"), ("## 3.", "3장"),
    ("## 4.", "4장"), ("## 5.", "5장"), ("## 6.", "6장"), ("## 7.", "7장"),
    ("## 8.", "8장"), ("## 9.", "9장"), ("## 10.", "10장"), ("## 11.", "11장"),
    ("#195", "PR #195"), ("#196", "PR #196"), ("#185", "PR #185"), ("#187", "PR #187"),
    ("#189", "PR #189"), ("#190", "PR #190"), ("#191", "PR #191"), ("#194", "PR #194"),
    ("교집합", "파일 교집합"), ("충돌 0", "충돌 0"), ("merge-tree", "merge-tree"),
    ("work/113a-merge-check", "임시 워크트리"), ("worktree remove", "워크트리 정리"),
    ("tests/109a/test_109a_readiness.py", "109-A 테스트"),
    ("241~242행", "109-A 241~242행"),
]:
    check("문서: " + label, token in DOC_TEXT)

check("문서: 109-A 131 passed · 1 failed", "131 passed · 1 failed" in DOC_TEXT)
check("문서: 109-A FAIL 문구", "운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)" in DOC_TEXT)
check("문서: #185·#187 미포함 기록", "#185·#187" in DOC_TEXT and "미포함" in DOC_TEXT)
check("문서: /feed 배지 원신 허브·스타레일 허브", "원신 허브" in DOC_TEXT and "스타레일 허브" in DOC_TEXT)
check("문서: 7.3·4.8 목표", "7.3" in DOC_TEXT and "4.8" in DOC_TEXT)
check("문서: 시트 CMS 매핑 절", "Google Sheets" in DOC_TEXT and "missions" in DOC_TEXT and "10열" in DOC_TEXT)
check("문서: 시트 연동 미구현", "sheets.googleapis.com" in DOC_TEXT and "미구현" in DOC_TEXT)
check("문서: 제안 10열 표준안 명시", "제안 10열 표준안" in DOC_TEXT and "제안" in DOC_TEXT)
check("문서: 미정의(repo 내 부재) 표기", "미정의" in DOC_TEXT and "부재" in DOC_TEXT)
check("문서: Supabase·PostgreSQL 제안", "Supabase" in DOC_TEXT and "PostgreSQL" in DOC_TEXT and "search_events" in DOC_TEXT)
check("문서: KST 반열린 창", "[D−13 00:00:00 KST, D+1 00:00:00 KST)" in DOC_TEXT)
check("문서: UTC 환산 창", "[D−14 15:00:00Z, D 15:00:00Z)" in DOC_TEXT)
check("문서: session anchor·squish·results<0·PII", "session_start" in DOC_TEXT and "squish" in DOC_TEXT
      and "results < 0" in DOC_TEXT and "PII" in DOC_TEXT)
check("문서: RLS·Asia/Seoul", "enable row level security" in DOC_TEXT and "Asia/Seoul" in DOC_TEXT)
check("문서: Next.js 이관 절", "Next.js" in DOC_TEXT and "search.json" in DOC_TEXT
      and "i18n 3언어" in DOC_TEXT and "/codes/" in DOC_TEXT and "/feed/" in DOC_TEXT)
check("문서: 허브·도구 산출물", "독립 허브" in DOC_TEXT and "독립 도구" in DOC_TEXT)
for i in range(1, 19):
    check("문서: 갭 체크리스트 N%d" % i, ("| N%d |" % i) in DOC_TEXT)
check("문서: 코드·데이터 수정 0건 표기", "수정 0건" in DOC_TEXT)
check("문서: 113-B 범위 제외 표기", "113-B" in DOC_TEXT)

# ============================================================================ 2. 결합 점검 스냅샷
AUDIT = json_block(DOC_TEXT, "<!-- 113A-AUDIT -->")
check("문서 <!-- 113A-AUDIT --> JSON 파싱", isinstance(AUDIT, dict))
if isinstance(AUDIT, dict):
    check("AUDIT: source HEAD", AUDIT.get("source_head") == "4a7389f62a09511ebd1393aa850c6cc98f063689")
    check("AUDIT: PR #195 HEAD·파일 2·+1568/-0",
          AUDIT.get("pr195_head") == "839d169f4dd665e2ce0b6a21d15ac632351ca7cb"
          and AUDIT.get("pr195_files") == 2 and AUDIT.get("pr195_add") == 1568 and AUDIT.get("pr195_del") == 0)
    check("AUDIT: PR #196 HEAD·파일 31·+2930/-34",
          AUDIT.get("pr196_head") == "760823eee4851739fb183174762c550db550c6"
          and AUDIT.get("pr196_files") == 31 and AUDIT.get("pr196_add") == 2930 and AUDIT.get("pr196_del") == 34)
    check("AUDIT: 파일 교집합 0", AUDIT.get("intersection_files") == [])
    mt = AUDIT.get("merge_tree") or {}
    check("AUDIT: merge-tree source×#195 tree", mt.get("source_x_195") == "62f039b29f7204240ce14dd9dca94f70862c20c2")
    check("AUDIT: merge-tree source×#196 tree (= #196 tree)", mt.get("source_x_196") == "7e11560e456270c538b293a768f1e716b07e0d69")
    check("AUDIT: merge-tree #195×#196 = 결합 트리", mt.get("195_x_196") == "1907dc5367ba6a81eb1b225d8db76cca0bdca4f4")
    check("AUDIT: #185·#187 쌍별 충돌 0",
          set(AUDIT.get("pairs_zero_conflict") or []) == {"185x196", "187x196", "185x195", "187x195", "185x187"})
    mw = AUDIT.get("merged_worktree") or {}
    check("AUDIT: 병합 워크트리 head·tree", mw.get("path") == "work/113a-merge-check"
          and mw.get("head") == "a4d173aa8c9fc5ca8de85332f2ce195ae257e8ac"
          and mw.get("tree") == "1907dc5367ba6a81eb1b225d8db76cca0bdca4f4")
    check("AUDIT: B 누적 결합본 tree", AUDIT.get("b_cumulative_tree") == "68f850302f4a77bae844e9999f151a648090b454")
    check("AUDIT: #196 vs B 차이 4파일",
          sorted(AUDIT.get("pr196_vs_b_diff_files") or []) == [
              "docs/112b-release-candidate.md", "site/static/css/tool-pages.css",
              "site/static/js/tool-pages.js", "tests/112b/test_112b.py"])
    mf = AUDIT.get("missing_from_196") or {}
    check("AUDIT: #185·#187 미포함(15파일)",
          mf.get("pr185_files") == 14 and mf.get("pr187_files") == 1 and mf.get("total") == 15
          and mf.get("pr185_in_196") is False and mf.get("pr187_in_196") is False
          and mf.get("pr185_in_source") is False and mf.get("pr187_in_source") is False)
    t = AUDIT.get("test109a") or {}
    check("AUDIT: 109a 미해소 FAIL 131/1",
          t.get("file") == "tests/109a/test_109a_readiness.py" and t.get("lines") == "241-242"
          and t.get("fixed_in_196") is False and (t.get("passed"), t.get("failed"), t.get("skipped")) == (131, 1, 0)
          and t.get("fail_text") == "dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)")
    fb = AUDIT.get("feed_badges") or {}
    check("AUDIT: /feed/ 배지 미반영(1147 원신 7.2 · 1149 스타레일 4.7)",
          fb.get("genshin_line") == 1147 and fb.get("genshin") == "7.2" and fb.get("genshin_target") == "7.3"
          and fb.get("starrail_line") == 1149 and fb.get("starrail") == "4.7" and fb.get("starrail_target") == "4.8"
          and fb.get("reflected_in_196") is False)
    v = AUDIT.get("validation") or {}
    check("AUDIT: 검증 요약값",
          v.get("build_exit") == 0 and (v.get("check_content_pages"), v.get("check_html")) == (123, 162)
          and (v.get("check_errors"), v.get("check_warnings")) == (0, 0) and v.get("run_js_tests_exit") == 0
          and v.get("verify_images_hubs") == 14
          and (v.get("verify_images_errors"), v.get("verify_images_warnings")) == (0, 0))
    vt = v.get("tests") or {}
    check("AUDIT: 결합 테스트 결과", vt.get("094a") == "172 passed · 0 failed" and vt.get("109a") == "131 passed · 1 failed"
          and vt.get("110b") == "12/12" and vt.get("112a") == "180 passed · 0 failed" and vt.get("112b") == "ok")

# ============================================================================ 3. missions 매핑
MISSIONS = json_block(DOC_TEXT, "<!-- 113A-MISSIONS -->")
check("문서 <!-- 113A-MISSIONS --> JSON 파싱", isinstance(MISSIONS, dict))
MJ_PATH = ROOT / "data/game-data/silver-palace/missions.json"
mj = json.loads(MJ_PATH.read_text(encoding="utf-8"))
rows = mj["rows"]


def kind_of(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return type(v).__name__


field_order = list(rows[0].keys())
all_same_keys = all(list(r.keys()) == field_order for r in rows)
field_counts = {k: sum(1 for r in rows if k in r) for k in field_order}
types = {}
for k in field_order:
    base = kind_of(next(r[k] for r in rows if k in r))
    if k == "verified_at":
        base = "string(date)"
    if k == "source_url":
        base = "string(url)"
    types[k] = base
computed_missions = {
    "source": "data/game-data/silver-palace/missions.json",
    "rows": len(rows),
    "top_level_keys": list(mj.keys()),
    "columns_109a_10": ["status", "slug", "title", "aliases", "next_action", "location_or_requirement",
                        "steps", "game_version", "verified_at", "source_url"],
    "actual_fields": field_order,
    "extra_fields": [k for k in field_order if k not in
                     ["status", "slug", "title", "aliases", "next_action", "location_or_requirement",
                      "steps", "game_version", "verified_at", "source_url"]],
    "field_counts": field_counts,
    "types": types,
    "status_counts": {s: sum(1 for r in rows if r.get("status") == s) for s in sorted({r["status"] for r in rows})},
    "verified_at_values": sorted({r["verified_at"] for r in rows}),
    "game_version_values": sorted({r["game_version"] for r in rows}),
    "categories": sorted({r["category"] for r in rows}),
    "unique_slugs": len({r["slug"] for r in rows}),
    "alias_len": [min(len(r["aliases"]) for r in rows), max(len(r["aliases"]) for r in rows)],
    "steps_len": [min(len(r["steps"]) for r in rows), max(len(r["steps"]) for r in rows)],
    "likes_values": sorted({r["likes"] for r in rows}),
    "source_url_unique": len({r["source_url"] for r in rows}),
    "loader_required": ["slug", "status", "category", "title", "steps"],
    "hub_required": ["slug", "title", "next_action", "location_or_requirement", "game_version", "verified_at"],
    "sheet_sync_refs": 0,
    "proposed_10": ["status", "slug", "title", "category", "aliases", "next_action",
                    "location_or_requirement", "steps", "game_version", "verified_at"],
    "proposed_extra": ["source_url", "tip", "likes"],
}
check("missions: 모든 행이 같은 13필드 순서", all_same_keys and len(field_order) == 13)
check("missions: 52행", len(rows) == 52)
check("missions: 109-A 10열 모두 존재",
      all(c in field_order for c in computed_missions["columns_109a_10"]))
check("missions: 10열 밖 3열 = category·likes·tip",
      sorted(computed_missions["extra_fields"]) == ["category", "likes", "tip"])
# 156-A 환경 호환 — missions.json 최상위 키 기준선(실측)
#   source 단독(7fa6f398): ["verified_at", "status", "note", "rows"]
#   통합 스택(PR #268 140-D 병합 후): ["verified_at", "checked_at", "sources", "status", "note", "rows"] (행 52 · 13필드 유지)
MISSIONS_TOP_LEVEL_KEY_BASES = {
    "source-7fa6f398": ["verified_at", "status", "note", "rows"],
    "stack-140d": ["verified_at", "checked_at", "sources", "status", "note", "rows"],
}
expected_missions_keys = (MISSIONS_TOP_LEVEL_KEY_BASES["stack-140d"] if "checked_at" in mj
                          else MISSIONS_TOP_LEVEL_KEY_BASES["source-7fa6f398"])
check("missions: top_level_keys 기준선(환경 호환 — source 4키 / 140-D 6키)",
      list(mj.keys()) == expected_missions_keys, str(list(mj.keys())))
_mis_cmp = dict(computed_missions); _mis_doc = dict(MISSIONS or {})
_mis_cmp.pop("top_level_keys", None); _mis_doc.pop("top_level_keys", None)
check("missions: 문서 <!-- 113A-MISSIONS --> JSON == 실측 완전 일치(top_level_keys 제외: 기준선 허용)",
      isinstance(MISSIONS, dict) and _mis_doc == _mis_cmp
      and list((MISSIONS or {}).get("top_level_keys") or []) in list(MISSIONS_TOP_LEVEL_KEY_BASES.values()),
      "diff=" + ",".join(k for k in _mis_cmp if _mis_doc.get(k) != _mis_cmp[k]))

# 저장소 전체에서 Google Sheets 연동 코드 0건 (우리 문서·테스트 제외)
sheet_refs = 0
for rel in ("scripts", "site", "data"):
    for p in (ROOT / rel).rglob("*"):
        if p.is_file() and p.suffix in (".py", ".js", ".html", ".json"):
            try:
                if "sheets.googleapis" in p.read_text(encoding="utf-8", errors="ignore"):
                    sheet_refs += 1
            except Exception:
                pass
check("missions: repo 코드에 Google Sheets API 참조 0건", sheet_refs == 0, "refs=%d" % sheet_refs)

check("loader: slug 필수·중복 검사", "if not mission_slug:" in GAME_DATA_PY and "mission_slug in seen_slugs" in GAME_DATA_PY)
check("loader: status 열거 검증", "if row.get(\"status\") not in MISSION_STATUS_VALUES:" in GAME_DATA_PY)
check("loader: category·title 필수", 'for field in ("category", "title"):' in GAME_DATA_PY)
check("loader: steps 비어 있지 않은 배열", "if not isinstance(steps, list) or not steps:" in GAME_DATA_PY)
check("허브: getPublishedMissions status==published", "getPublishedMissions" in SP_HUB and 'r.status !== "published"' in SP_HUB)
check("허브: 필수 6필드 필터",
      "!r.slug || !r.title || !r.next_action || !r.location_or_requirement || !r.game_version || !r.verified_at" in SP_HUB)

# ============================================================================ 4. Supabase/PostgreSQL 제안
SQL_SNAP = json_block(DOC_TEXT, "<!-- 113A-SQL -->")
check("문서 <!-- 113A-SQL --> JSON 파싱", isinstance(SQL_SNAP, dict))
sql_files = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.sql"))
# 151-A(PR #275) 허용 규칙 + 153-A 통합 고정: 116-A/122-A 정본 3개 유지 + nextjs-app/supabase/·supabase/migrations/ 신규 SQL 허용.
# 153-A 기준 실제: 정본 3 + nextjs-app/supabase/migrations/001_init_production.sql(149-A) + 003(144-A) + 004(152-A) + 005(151-A) + analytics_daily_ops(151-A).
# (supabase/migrations/143a_ugc_tips.sql 은 PR #262 가 추가하는 허용 접두사 — 병합 스택에서도 통과)
core_sql = [f for f in sql_files if f in ("supabase/analytics.sql", "supabase/analytics_reports_5.sql", "supabase/schema.sql")]
extra_sql = [f for f in sql_files if f not in core_sql]
# 156-A 환경 호환: source 단독(7fa6f398)은 정본 3개뿐(extra_sql == []) · 통합 스택은 nextjs-app/supabase/·supabase/migrations/ 신규 SQL 허용
# (151-A analytics_daily_ops·005_gamer_identity_cards 포함). 그 외 경로의 SQL 이 늘면 FAIL.
# 170-A 환경 호환 — 160-A(PR #294) 1일차 운영 킷 docs/160a-day1-ops-kit/analytics_day1.sql(docs 경로 허용 예외 1개).
#   source 단독: 파일 없음(extra_sql 에 없음) · 통합 스택(#294 병합 후): 이 1개가 추가돼 SQL 10개.
STACK_EXTRA_SQL_DOCS = ("docs/160a-day1-ops-kit/analytics_day1.sql",)
extra_sql_allowed = (
    all(f.startswith("nextjs-app/supabase/") or f.startswith("supabase/migrations/")
        or f in STACK_EXTRA_SQL_DOCS for f in extra_sql)
    and (
        extra_sql == []
        or ("nextjs-app/supabase/analytics_daily_ops.sql" in extra_sql
            and "nextjs-app/supabase/migrations/005_gamer_identity_cards.sql" in extra_sql)
    )
)
check("repo: *.sql — 116-A/122-A 정본 3개 유지 + nextjs-app/supabase/·supabase/migrations/ + 160-A docs 운영 SQL 1개 허용(170-A)",
      core_sql == ["supabase/analytics.sql", "supabase/analytics_reports_5.sql", "supabase/schema.sql"]
      and extra_sql_allowed, "files=%s" % sql_files)
supa_files = []
for rel in ("scripts", "site", "data"):
    for p in (ROOT / rel).rglob("*"):
        if p.is_file() and p.suffix in (".py", ".js", ".html", ".json", ".md"):
            try:
                if re.search(r"\bsupabase\b|\bpostgres(?:ql)?\b", p.read_text(encoding="utf-8", errors="ignore"), re.I):
                    supa_files.append(str(p.relative_to(ROOT)).replace("\\", "/"))
            except Exception:
                pass
for extra in ("config.json", "README.md", "ARCHITECTURE.md"):
    p = ROOT / extra
    if p.exists() and re.search(r"\bsupabase\b|\bpostgres(?:ql)?\b", p.read_text(encoding="utf-8", errors="ignore"), re.I):
        supa_files.append(extra)
supa_files = sorted(supa_files)
supa_refs = len(supa_files)
# 156-A 환경 호환 — supabase/postgres 참조 기준선(실측)
#   source 단독(7fa6f398): 1건 — scripts/search_pii_guard.py (116-A PR #204)
#   통합 스택(PR #260·#273·#271·#265·#262): 6건 — 위 + 아래 5파일
SUPABASE_REF_BASE = {"scripts/search_pii_guard.py"}
SUPABASE_REF_STACK_OPTIONAL = {
    "scripts/run_zero_result_curation_pipeline.py",
    "scripts/lfg_ops_maintenance.py",
    "scripts/verify_nextjs_migration_ready.py",
    "scripts/lfg_safety_and_cleanup.py",
    "scripts/ugc_moderation_guard.py",
    # 170-A 환경 호환 — 165-A(PR #303) 실배포 스모크 · 169-A(PR #306) 장애 복구 검증기(둘 다 supabase 단어 언급)
    "scripts/verify_live_deployment.py",
    "scripts/test_disaster_recovery.py",
}
expected_supa = SUPABASE_REF_BASE | {f for f in SUPABASE_REF_STACK_OPTIONAL if (ROOT / f).is_file()}
check("repo: supabase/postgres 참조 — 116-A search_pii_guard.py + 통합 스택 허용 7파일 실존 시 최대 8건",
      set(supa_files) == expected_supa, "refs=%d files=%s" % (supa_refs, supa_files))

if isinstance(SQL_SNAP, dict):
    cols = SQL_SNAP.get("columns") or []
    check("SQL: 테이블 search_events · 10열", SQL_SNAP.get("table") == "search_events" and len(cols) == 10)
    forbidden = SQL_SNAP.get("pii_forbidden_columns") or []
    check("SQL: PII 금지 컬럼이 스키마 컬럼에 없음",
          all(f not in cols for f in forbidden) and len(forbidden) >= 5)
    check("SQL: PII 검사 대상 컬럼 term_key·term_display",
          SQL_SNAP.get("pii_check_columns") == ["term_key", "term_display"])
    check("SQL: 인덱스 4종",
          SQL_SNAP.get("indexes") == ["search_events_occurred_idx", "search_events_term_time_idx",
                                      "search_events_device_time_idx", "search_events_session_idx"])
    check("SQL: RLS · results>=-1 · results<0 제외",
          SQL_SNAP.get("rls_enabled") is True and SQL_SNAP.get("results_min_check") == -1
          and SQL_SNAP.get("exclude_results_lt_zero_from_metrics") is True)
    check("SQL: session anchor 1,800,000ms", SQL_SNAP.get("session_anchor_ms") == 1800000)
    check("SQL: repo_sql_files 2 · repo_supabase_refs 1(116-A PR #204 반영)",
          SQL_SNAP.get("repo_sql_files") == 2 and SQL_SNAP.get("repo_supabase_refs") == 1)
    check("SQL: GA4 raw q 미전송", SQL_SNAP.get("ga4_sends_raw_q") is False)

# KST 반열린 창 경계 — 112-A 확정과 동일
d = date(2026, 12, 24)
s_kst = datetime(d.year, d.month, d.day, tzinfo=KST) - timedelta(days=13)
e_kst = datetime(d.year, d.month, d.day, tzinfo=KST) + timedelta(days=1)
check("KST 창: [2026-12-11 00:00:00+09:00, 2026-12-25 00:00:00+09:00)",
      s_kst.isoformat() == "2026-12-11T00:00:00+09:00" and e_kst.isoformat() == "2026-12-25T00:00:00+09:00")
check("KST→UTC: [2026-12-10T15:00:00Z, 2026-12-24T15:00:00Z)",
      s_kst.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-12-10T15:00:00Z"
      and e_kst.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == "2026-12-24T15:00:00Z")
if isinstance(SQL_SNAP, dict):
    check("SQL: 문서 창 경계 JSON == 계산값",
          SQL_SNAP.get("window_kst") == [s_kst.isoformat(), e_kst.isoformat()]
          and SQL_SNAP.get("window_utc") == [
              s_kst.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              e_kst.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])

doc_low = DOC_TEXT.lower()
for token, label in [
    ("create table public.search_events", "DDL create table"),
    ("occurred_at   timestamptz not null", "occurred_at timestamptz"),
    ("session_id    uuid not null", "session_id uuid"),
    ("device_id     uuid not null", "device_id uuid"),
    ("check (results >= -1)", "results >= -1 CHECK"),
    ("where results >= 0", "쿼리 results >= 0 제외"),
    ("at time zone 'asia/seoul'", "Asia/Seoul 시간대 경계"),
    ("count(distinct session_id)", "세션 수 DISTINCT"),
    ("char_length(term_key) = 1", "기타(1자) 묶음"),
    ('term_key collate "c" asc', "동률 키 코드포인트 정렬"),
    ("!~", "PII 정규식 CHECK"),
    ("enable row level security", "RLS"),
    ("search_no_result", "0건 이벤트"),
    ("unknown_results_events", "results<0 별도 건수"),
    ("round(", "반올림"),
]:
    check("SQL 문서: " + label, token in doc_low)

check("SQL 문서: 이메일·전화 PII 패턴", "search_events_no_email" in DOC_TEXT and "search_events_no_phone" in DOC_TEXT
      and "[^[:space:]@]+@[^[:space:]@]+" in DOC_TEXT and "[0-9[:space:]-]{7,}" in DOC_TEXT)

safe_start = CHROME_JS.find("var SAFE_KEYS = {")
safe_block = CHROME_JS[safe_start:CHROME_JS.find("};", safe_start) + 2] if safe_start >= 0 else ""
check("chrome.js: SAFE_KEYS 에 q 없음(원문 미전송)", bool(safe_block) and not re.search(r"\bq\s*:", safe_block)
      and "results: 1" in safe_block and "lang: 1" in safe_block)
check("chrome.js: q → has_q·q_len", 'out["has_" + key]' in CHROME_JS and 'out[key + "_len"] = lenBucket(value);' in CHROME_JS)
check("chrome.js: scrubPII 이메일·전화 패턴",
      r"/[^\s@]+@[^\s@]+\.[^\s@]+/" in CHROME_JS and r"/\+?\d[\d\s-]{7,}\d/" in CHROME_JS)
check("chrome.js: session anchor 규칙(>)", "if (!store.session_start || now - store.session_start > SESSION_GAP) {" in CHROME_JS)

# ============================================================================ 5. Next.js 이관 매핑
MIGRATION = json_block(DOC_TEXT, "<!-- 113A-MIGRATION -->")
check("문서 <!-- 113A-MIGRATION --> JSON 파싱", isinstance(MIGRATION, dict))

hubs = sorted(p.name for p in (ROOT / "site/extra").iterdir() if p.is_dir())
tp = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
i18n = json.loads((ROOT / "data/i18n.json").read_text(encoding="utf-8"))
reg = json.loads((ROOT / "data/registry.json").read_text(encoding="utf-8"))
gd_games = sorted(p.name for p in (ROOT / "data/game-data").iterdir() if p.is_dir())
guides = list((ROOT / "data/guides").glob("*.json"))

ls_keys = set()
for base in ("site/static/js", "site/extra"):
    for p in (ROOT / base).rglob("*"):
        if p.is_file() and p.suffix in (".js", ".html"):
            t = p.read_text(encoding="utf-8", errors="ignore")
            for m in re.findall(r"[\"']((?:nexa:[A-Za-z0-9:_-]+|gmeta:[A-Za-z0-9:_-]+|sp_theme|gi_theme|nexa:check:))[\"']", t):
                ls_keys.add(m)

# 156-A/158-A 환경 호환 — i18n·허브·localStorage·fetch 기준선(실측)
#   source 단독(7fa6f398): i18n 741키 · 허브 14 · localStorage 85키 · fetch 1건
#   통합 스택(PR #268·#266·#270·#275·#280 …): i18n 743키(#280 hub.ananta.card/desc) · 허브 15(#266 site/extra/ananta/)
#     · localStorage 87키(#268 site/static/js/nexa-132b.js 의 nexa:home-banner-dismiss:v1 · #266 site/extra/lol/index.html 의
#       nexa:patch-banner:lol:) · fetch 2건(#268 nexa-132b.js 에 추가된 fetch)
#   158-A 최신 source(d6fb7c82 · PR #285 LoL 솔로 랭크 개편 편입): site/static/js/lol-solo.js 가
#     localStorage 키 3종(nexa:lol-favs · nexa:lol-recent · nexa:lol-solo:v3) · fetch 4건 추가 → 각각 90키 · 6건
_i18n_strings_map = i18n.get("strings") or {}
_ananta_i18n_both = ("hub.ananta.card" in _i18n_strings_map) and ("hub.ananta.desc" in _i18n_strings_map)
_has_banner_dismiss = "nexa:home-banner-dismiss:v1" in ls_keys
_has_lol_patch_banner = "nexa:patch-banner:lol:" in ls_keys
LOL_SOLO_LS_KEYS = ("nexa:lol-favs", "nexa:lol-recent", "nexa:lol-solo:v3")
_lol_solo_ls = sum(1 for _k in LOL_SOLO_LS_KEYS if _k in ls_keys)
_nexa132b = ROOT / "site/static/js/nexa-132b.js"
_nexa132b_fetch = _nexa132b.is_file() and bool(re.search(r"\bfetch\s*\(",
                                                          _nexa132b.read_text(encoding="utf-8", errors="ignore")))
_lol_solo_js = ROOT / "site/static/js/lol-solo.js"
_lol_solo_fetch = (len(re.findall(r"\bfetch\s*\(", _lol_solo_js.read_text(encoding="utf-8", errors="ignore")))
                   if _lol_solo_js.is_file() else 0)
# 170-A 환경 호환 — 166-A(PR #305) 3언어 i18n +79키(743 → 822, ko/en/zh-Hant · 셀 2466/2466).
#   31 lol(lol.duo.*·lol.counter.*) · 20 silver · 11 patch · 17 tft — 전부 신규 키(기존 743키·순서는 그대로).
#   전부 존재할 때만 +79, 하나도 없으면 +0(부분 추가는 실패로 잡히게 기대값을 기본값으로 둔다).
I18N_166A_KEYS = (
    "lol.duo.title", "lol.duo.sub", "lol.duo.pick", "lol.duo.search", "lol.duo.win_rate", "lol.duo.delta",
    "lol.duo.games", "lol.duo.tip", "lol.duo.counter_duos", "lol.duo.pair.bot_duo", "lol.duo.pair.jg_mid",
    "lol.duo.pair.top_jg", "lol.duo.tier.op", "lol.duo.tier.1", "lol.duo.tier.2", "lol.duo.tier.3",
    "lol.duo.no_result", "lol.duo.tier_note", "lol.duo.verified", "lol.duo.unverified",
    "lol.counter.title", "lol.counter.sub", "lol.counter.lane", "lol.counter.hard", "lol.counter.easy",
    "lol.counter.vs_win_rate", "lol.counter.games", "lol.counter.tip", "lol.counter.patch", "lol.counter.empty",
    "lol.counter.unverified",
    "silver.optimizer.title", "silver.optimizer.sub", "silver.optimizer.owned", "silver.optimizer.party",
    "silver.optimizer.score", "silver.optimizer.missing_role", "silver.optimizer.vitality",
    "silver.optimizer.stage.early", "silver.optimizer.stage.mid", "silver.optimizer.stage.end",
    "silver.optimizer.editorial", "silver.build.title", "silver.build.sub", "silver.build.relics",
    "silver.build.main_stats", "silver.build.f2p_weapon", "silver.build.skill_priority",
    "silver.build.verified", "silver.build.unverified", "silver.build.conflict",
    "patch.digest.title", "patch.digest.sub", "patch.digest.as_of", "patch.digest.buff", "patch.digest.nerf",
    "patch.digest.adjust", "patch.digest.counts", "patch.digest.more", "patch.digest.unverified",
    "patch.digest.source", "patch.digest.next_patch",
    "tft.pivot.title", "tft.pivot.sub", "tft.pivot.augments", "tft.pivot.components", "tft.pivot.rank",
    "tft.pivot.fit", "tft.pivot.editorial", "tft.pivot.silver_note", "tft.buildup.title", "tft.buildup.level",
    "tft.buildup.units", "tft.buildup.carousel", "tft.buildup.carousel_first", "tft.buildup.verified",
    "tft.buildup.unverified", "tft.buildup.carousel_verified", "tft.buildup.carousel_unverified",
)
_i18n_166a_hits = sum(1 for _k in I18N_166A_KEYS if _k in _i18n_strings_map)
_i18n_166a_all = _i18n_166a_hits == len(I18N_166A_KEYS)
expected_extra_hubs = 14 + (1 if (ROOT / "site/extra/ananta").is_dir() else 0)
expected_i18n_strings = (743 if _ananta_i18n_both else 741) + (len(I18N_166A_KEYS) if _i18n_166a_all else 0)
expected_merged_localstorage = (87 if (_has_banner_dismiss and _has_lol_patch_banner) else 79) + _lol_solo_ls
expected_localstorage = (85 + (1 if _has_banner_dismiss else 0) + (1 if _has_lol_patch_banner else 0)
                         + _lol_solo_ls)
expected_fetch = 1 + (1 if _nexa132b_fetch else 0) + _lol_solo_fetch

computed_migration = {
    "html_total": None,
    "html_per_lang": None,
    "html_non_lang": None,
    "search_entries": None,
    "search_build_id": None,
    "search_kinds": None,
    "search_langs": None,
    "i18n_languages": i18n.get("languages"),
    "i18n_default": i18n.get("default_language"),
    "i18n_strings": len(i18n.get("strings") or {}),
    "extra_hubs": len(hubs),
    "tool_pages_total": len(tp.get("tools") or []),
    "tool_pages_published": sum(1 for t in tp.get("tools") or [] if t.get("status") == "published"),
    "codes_html": None,
    "feed_html": None,
    "guides": len(guides),
    "registry_games": [g.get("slug") for g in reg.get("games") or []],
    "game_data_games": gd_games,
    "sitemap_urls": None,
    "sitemap_hreflang": None,
    "feed_items": None,
    "localstorage_key_literals": len(ls_keys),
    "merged_i18n_strings": expected_i18n_strings,
    "merged_search_build_id": "b3cd426ae4",
    "merged_localstorage_key_literals": expected_merged_localstorage,
    "gap_ids": ["N%d" % i for i in range(1, 19)],
}

if DIST.exists() and (DIST / "assets/data/search.json").exists():
    htmls = list(DIST.rglob("*.html"))
    per_lang = {lang: len(list((DIST / lang).rglob("*.html"))) for lang in ("ko", "en", "zh-hant")}
    non_lang = sum(1 for p in htmls if p.relative_to(DIST).parts[0] not in ("ko", "en", "zh-hant"))
    sj = json.loads((DIST / "assets/data/search.json").read_text(encoding="utf-8"))
    entries = sj.get("entries") or []
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    fx = (DIST / "feed.xml").read_text(encoding="utf-8")
    # 170-A 환경 호환 — 162-A 마무리(PR #299) data/apps.json 1줄로 ANANTA 가 EXTRA_APPS 에 편입되면
    #   dist 에 루트 https://goldmir-95.github.io/ananta/ 랜딩이 생겨 search.json +6(game 3·tool 3 · ko/en/zh-Hant 각 2)
    #   · sitemap +1 URL · hreflang +2(ko·x-default). 편입 전(source d6fb7c82 단독)은 399 / 155 / 556 그대로.
    _ananta_extra_app = "<loc>https://goldmir-95.github.io/ananta/</loc>" in sm
    _KINDS_BASE = {"character": 48, "game": 54, "guide": 84, "hub": 3, "page": 24, "tool": 186}
    _KINDS_ANANTA = {"character": 48, "game": 57, "guide": 84, "hub": 3, "page": 24, "tool": 189}
    _LANGS_BASE = {"en": 127, "ko": 145, "zh-Hant": 127}
    _LANGS_ANANTA = {"en": 129, "ko": 147, "zh-Hant": 129}
    expected_search_entries = 405 if _ananta_extra_app else 399
    expected_search_kinds = _KINDS_ANANTA if _ananta_extra_app else _KINDS_BASE
    expected_search_langs = _LANGS_ANANTA if _ananta_extra_app else _LANGS_BASE
    expected_sitemap_urls = 156 if _ananta_extra_app else 155
    expected_sitemap_hreflang = 558 if _ananta_extra_app else 556
    computed_migration.update({
        "html_total": len(htmls),
        "html_per_lang": per_lang,
        "html_non_lang": non_lang,
        "search_entries": len(entries),
        "search_build_id": sj.get("build_id"),
        "search_kinds": dict(sorted(__import__("collections").Counter(e.get("kind") for e in entries).items())),
        "search_langs": dict(sorted(__import__("collections").Counter(e.get("lang") for e in entries).items())),
        "codes_html": len(list((DIST / "codes").rglob("*.html"))),
        "feed_html": 1 if (DIST / "feed/index.html").exists() else 0,
        "sitemap_urls": len(re.findall(r"<loc>", sm)),
        "sitemap_hreflang": len(re.findall(r"hreflang=", sm)),
        "feed_items": len(re.findall(r"<item>", fx)),
    })
    check("dist: HTML 162 · ko/en/zh-hant 41×3 · 비언어 39",
          (computed_migration["html_total"], per_lang, non_lang) == (162, {"ko": 41, "en": 41, "zh-hant": 41}, 39),
          str((computed_migration["html_total"], per_lang, non_lang)))
    # 114-B: build_id는 자산 내용 해시라 리터럴 고정이 결합본마다 깨짐 — 형식(10 hex)만 검증
    # 170-A: ANANTA EXTRA_APPS 편입(#299) 전후로 399/405 · kind · lang · sitemap 이 갈린다 — 실측 마커로 기대값을 산정.
    check("dist: search.json 399(source)/405(통합 #299 +ANANTA 6)항목 · build_id 형식",
          computed_migration["search_entries"] == expected_search_entries
          and bool(re.fullmatch(r"[0-9a-f]{10}", computed_migration["search_build_id"] or "")),
          "entries=%s expected=%s" % (computed_migration["search_entries"], expected_search_entries))
    check("dist: 색인 kind 분포 — 170-A 기준선(ANANTA 편입 전 game 54·tool 186 / 편입 후 57·189)",
          computed_migration["search_kinds"] == expected_search_kinds,
          "kinds=%s expected=%s" % (computed_migration["search_kinds"], expected_search_kinds))
    check("dist: 색인 lang 분포 — 170-A 기준선(en 127/ko 145/zh-Hant 127 또는 +2)",
          computed_migration["search_langs"] == expected_search_langs,
          "langs=%s expected=%s" % (computed_migration["search_langs"], expected_search_langs))
    check("dist: /codes/ 4쪽 · /feed/ 1쪽", computed_migration["codes_html"] == 4 and computed_migration["feed_html"] == 1)
    check("dist: sitemap 155(source)/156(통합 #299) URL · hreflang 556/558 · feed 20 item",
          (computed_migration["sitemap_urls"], computed_migration["sitemap_hreflang"], computed_migration["feed_items"])
          == (expected_sitemap_urls, expected_sitemap_hreflang, 20),
          str((computed_migration["sitemap_urls"], computed_migration["sitemap_hreflang"], computed_migration["feed_items"])))
    # 114-B: search_build_id(자산 해시)는 문서 스냅샷과 비교 제외, 나머지 완전 일치 유지
    # 156-A/170-A: 환경 의존 10필드(i18n 수·허브 수·localStorage 수·search/sitemap 수)는 문서가 source 기준선이든
    #        통합 기준선이든 허용하되, 계산값은 실측 마커로 새로 구한 기대값과 정확히 일치해야 한다(가짜 수치 금지).
    MIGRATION_ENV_FIELDS = ("i18n_strings", "extra_hubs", "localstorage_key_literals",
                            "merged_i18n_strings", "merged_localstorage_key_literals",
                            "search_entries", "search_kinds", "search_langs",
                            "sitemap_urls", "sitemap_hreflang")
    MIGRATION_DOC_ALLOWED = {
        "i18n_strings": [741, 743, 822],        # 822 = 743 + #305(166-A) +79키
        "extra_hubs": [14, 15],
        "localstorage_key_literals": [79, 85, 87, 90],
        "merged_i18n_strings": [741, 743, 822],
        "merged_localstorage_key_literals": [79, 85, 87, 90],
        "search_entries": [399, 405],
        "search_kinds": [_KINDS_BASE, _KINDS_ANANTA],
        "search_langs": [_LANGS_BASE, _LANGS_ANANTA],
        "sitemap_urls": [155, 156],
        "sitemap_hreflang": [556, 558],
    }
    _mig = dict(MIGRATION or {}); _comp = dict(computed_migration)
    _mig.pop("search_build_id", None); _comp.pop("search_build_id", None)
    for _k in MIGRATION_ENV_FIELDS:
        _mig.pop(_k, None); _comp.pop(_k, None)
    _env_ok = (isinstance(MIGRATION, dict)
               and all(MIGRATION.get(k) in MIGRATION_DOC_ALLOWED[k] for k in MIGRATION_ENV_FIELDS)
               and computed_migration["i18n_strings"] == expected_i18n_strings
               and computed_migration["extra_hubs"] == expected_extra_hubs
               and computed_migration["localstorage_key_literals"] == expected_localstorage
               and computed_migration["merged_i18n_strings"] == expected_i18n_strings
               and computed_migration["merged_localstorage_key_literals"] == expected_merged_localstorage
               and computed_migration["search_entries"] == expected_search_entries
               and computed_migration["search_kinds"] == expected_search_kinds
               and computed_migration["search_langs"] == expected_search_langs
               and computed_migration["sitemap_urls"] == expected_sitemap_urls
               and computed_migration["sitemap_hreflang"] == expected_sitemap_hreflang)
    check("MIGRATION: 문서 JSON == 실측 완전 일치(build_id 제외 · 환경 의존 10필드는 기준선 허용 + 실측 일치)",
          isinstance(MIGRATION, dict) and _mig == _comp and _env_ok,
          "diff=" + ",".join(k for k in _comp if _mig.get(k) != _comp[k]) + (" env_mismatch" if not _env_ok else ""))
else:
    skip("MIGRATION dist 실측", "dist/assets/data/search.json 없음(빌드 전)")

check("저장소: 허브 14(source)/15(통합 #266 ananta) · 도구 15(published 15) · 가이드 28 · 게임 4 · 게임 자료 1",
      len(hubs) == expected_extra_hubs and len(tp.get("tools") or []) == 15 and computed_migration["tool_pages_published"] == 15
      and len(guides) == 28 and computed_migration["registry_games"] == ["ananta", "palworld-mobile", "dednet", "gta-6"]
      and gd_games == ["silver-palace"],
      "hubs=%d expected=%d" % (len(hubs), expected_extra_hubs))
check("저장소: i18n 3언어(ko/en/zh-Hant) · 기본 en · 741(source)/743(통합 #280)/822(통합 #305 +79키 · 170-A)",
      computed_migration["i18n_languages"] == ["ko", "en", "zh-Hant"]
      and computed_migration["i18n_default"] == "en"
      and computed_migration["i18n_strings"] == expected_i18n_strings,
      "strings=%d expected=%d (166A keys %d/%d)" % (computed_migration["i18n_strings"], expected_i18n_strings,
                                                    _i18n_166a_hits, len(I18N_166A_KEYS)))
check("저장소: localStorage 키 리터럴 85(source)/87(통합 #268+#266)/90(158-A +LoL 솔로 3키) — 실측 마커 일치",
      len(ls_keys) == expected_localstorage,
      "got=%d expected=%d" % (len(ls_keys), expected_localstorage))
_fetch_total = sum(len(re.findall(r"\bfetch\s*\(", p.read_text(encoding="utf-8", errors="ignore")))
                   for p in (ROOT / "site/static/js").glob("*.js"))
check("저장소: 네트워크 fetch 는 검색 색인 1개(+통합 #268 nexa-132b.js · 158-A lol-solo.js 4건) — 실측 마커 일치",
      _fetch_total == expected_fetch
      and "fetch(" in (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
      and 'credentials: "same-origin"' in (ROOT / "site/static/js/nexa-132b.js").read_text(encoding="utf-8"),
      "got=%d expected=%d" % (_fetch_total, expected_fetch))

print(f"\n[113-A migration map] {passed} passed · {failed} failed · {skipped} skipped")
if failed:
    sys.exit(1)
print("[113-A migration map] 통과 — PR #195+#196 결합 점검 · 시트/Supabase/Next.js 이관 매핑 구조 OK")
