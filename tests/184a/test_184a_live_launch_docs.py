#!/usr/bin/env python3
"""184-A — 실배포 최소 병합 리스트 · 15분 라이브 오픈 가이드 정합성 회귀 테스트.

    python3 -m pytest tests/184a/ -q

검증 범위 (네트워크 0 · 저장소 파일과 실측 스냅샷만 읽는다)
  1) 두 문서 존재 · 필수 섹션 · 충돌 표식 없음 · 실행 없음(무병합·무배포·무close) 고지
  2) 실측 머리말 — 기준 source SHA · 실측 시각 · 열린 PR 101건 · 3묶음 11 + 5 + 85 = 101
  3) ① 최소 병합 11건 — 순서 · head SHA · 브랜치가 스냅샷과 일치 · 복사-붙여넣기 명령
  4) ② 선행 조건 5건 — #331(184-C 3파일 5줄 CLS) · #332(185-C 11-PR 실측) · #295+#299 · #330(007 롤백 5단계·validate_ananta 패치) ·
     #327 결합 소견 5종(#307×#316 route.ts · #319 패치 4종 · 149a 007 1줄 패치 · 007 역순 롤백 · validate_ananta {{BASE}}/)
  5) ③ close 85건 — A 32 / B 22 / C 1 / D 30 · gh pr close 명령
  6) 인용된 모든 PR 번호가 실측 열린 PR(101) 또는 이력 PR 목록에 존재
  7) 인용된 모든 파일 경로가 실제 저장소 파일이거나, ①·② PR 의 변경 파일 목록과 일치
  8) 마이그레이션 001 → 143a → 003 → 004 → 005 → 006 → 007 (002 결번 확인)
  9) 환경변수 키가 nextjs-app/.env.example · env.ts 기준 키 이름과 일치
 10) 가이드 5단계 — Google Sheets 10열+확장 3열 · Supabase · Vercel(운영 가드) · 검색엔진(GSC/네이버·상위 20) ·
     Day 1~14(0건 검색어·analytics_weekly_executive.sql·200 / 15.0%·내부 KPI 노출 0)
 11) 비밀값·토큰 형태 문자열 0건
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MINIMAL = ROOT / "docs" / "184a-minimal-merge-list.md"
GUIDE = ROOT / "docs" / "184a-live-launch-guide.md"
SNAP_PATH = HERE / "snapshot_184a.json"

SNAP = json.loads(SNAP_PATH.read_text(encoding="utf-8"))
MIN_TXT = MINIMAL.read_text(encoding="utf-8") if MINIMAL.exists() else ""
GUIDE_TXT = GUIDE.read_text(encoding="utf-8") if GUIDE.exists() else ""
BOTH = MIN_TXT + "\n" + GUIDE_TXT

MINIMAL_ORDER = SNAP["minimal_order"]
PREREQ = SNAP["prereq"]
CLOSE = SNAP["close"]
CLOSE_ALL = SNAP["close_all"]

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".next", ".venv", "venv"}


# --------------------------------------------------------------------------- helpers
def _repo_paths() -> set[str]:
    """현재 체크아웃의 파일 상대경로 (dist 는 빌드 산출물이라 제외)."""
    out: set[str] = set()
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        head = rel.split("/", 1)[0]
        if head in SKIP_DIRS or head == "dist":
            continue
        out.add(rel)
    return out


def _known_paths() -> set[str]:
    paths = _repo_paths()
    for group in ("minimal_files", "prereq_files"):
        for files in SNAP.get(group, {}).values():
            paths.update(files)
    paths.update(SNAP.get("generated_outputs", []))
    return paths


def _strip_fences(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def _inline_code(text: str) -> list[str]:
    return re.findall(r"`([^`\n]+)`", _strip_fences(text))


PATH_ROOTS = (
    "docs/",
    "tests/",
    "scripts/",
    "site/",
    "data/",
    "nextjs-app/",
    "overlay-app/",
    "supabase/",
    ".github/",
    "packages/",
    "prototypes/",
)
LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")


def _cited_paths(text: str) -> set[str]:
    out: set[str] = set()
    for span in _inline_code(text):
        cand = span.strip()
        if not cand.startswith(PATH_ROOTS):
            continue
        if "*" in cand or cand.endswith("/") or " " in cand:
            continue
        cand = LINE_SUFFIX.sub("", cand)
        out.add(cand)
    return out


def _exists(path: str, known: set[str]) -> bool:
    if path in known:
        return True
    prefix = path + "/"
    return any(k.startswith(prefix) for k in known)


# --------------------------------------------------------------------------- 1) 문서 존재·섹션
def test_documents_exist_and_complete():
    assert MINIMAL.exists(), "docs/184a-minimal-merge-list.md 없음"
    assert GUIDE.exists(), "docs/184a-live-launch-guide.md 없음"
    assert len(MIN_TXT) > 8000, f"최소 병합 리스트가 너무 짧다: {len(MIN_TXT)}"
    assert len(GUIDE_TXT) > 4000, f"라이브 가이드가 너무 짧다: {len(GUIDE_TXT)}"
    for text in (MIN_TXT, GUIDE_TXT):
        assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", text, re.M) is None
    for heading in (
        "## 0. 한눈에",
        "## 1. ① 실서비스 1단계 런칭 필수 최소 병합",
        "## 2. ② 선행 필수 조건",
        "## 3. ③ close 대상",
        "## 4. 이번 작업(184-A) 변경 요약",
    ):
        assert heading in MIN_TXT, f"최소 병합 리스트 섹션 누락: {heading}"
    for step in ("## 1단계", "## 2단계", "## 3단계", "## 4단계", "## 5단계"):
        assert step in GUIDE_TXT, f"가이드 단계 누락: {step}"
    assert "### 한 장 요약" in GUIDE_TXT


def test_no_merge_close_deploy_executed_disclaimer():
    assert "하나도 실행하지 않았다" in MIN_TXT
    assert "운영자 명시 승인 후에만" in MIN_TXT
    assert "Draft PR 유지 · 무단 병합/배포/close 금지" in MIN_TXT
    assert "이 문서는 안내서다" in GUIDE_TXT
    assert "변경 0건" in GUIDE_TXT


# --------------------------------------------------------------------------- 2) 실측 머리말
def test_header_measurements():
    assert SNAP["base_source"] == "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662"
    assert SNAP["base_source"] in MIN_TXT
    assert SNAP["measured_at_kst"] in MIN_TXT, "실측 시각이 문서에 없다"
    assert SNAP["measured_at_kst"] in GUIDE_TXT
    assert SNAP["open_pr_total"] == 101
    assert len(SNAP["open_prs"]) == 101
    assert "열린 PR **101**" in MIN_TXT or "열린 PR 101" in MIN_TXT
    assert "11 + 5 + 85 = 101" in MIN_TXT
    # 분류 합계 검산
    assert len(MINIMAL_ORDER) == 11
    assert len(PREREQ) == 5
    assert len(CLOSE_ALL) == 85
    assert sorted(MINIMAL_ORDER + PREREQ + CLOSE_ALL) == sorted(SNAP["open_prs"])
    assert len(set(MINIMAL_ORDER) & set(PREREQ)) == 0
    assert len(set(MINIMAL_ORDER) & set(CLOSE_ALL)) == 0
    assert len(set(PREREQ) & set(CLOSE_ALL)) == 0
    # A+B+C+D
    assert (len(CLOSE["A"]), len(CLOSE["B"]), len(CLOSE["C"]), len(CLOSE["D"])) == (32, 22, 1, 30)
    assert sorted(CLOSE["A"] + CLOSE["B"] + CLOSE["C"] + CLOSE["D"]) == sorted(CLOSE_ALL)
    for token in ("A 32", "B 22", "C 1", "D 30", "MERGEABLE·CLEAN 61", "CONFLICTING·DIRTY 39"):
        assert token in MIN_TXT, f"실측 통계 표기 누락: {token}"


# --------------------------------------------------------------------------- 3) ① 최소 병합 11건
def test_minimal_order_and_heads():
    assert MINIMAL_ORDER == [314, 316, 319, 321, 318, 320, 324, 326, 327, 328, 311]
    # 순서 루프가 문서에 그대로 있다
    loop = "for n in " + " ".join(str(n) for n in MINIMAL_ORDER) + "; do"
    assert loop in MIN_TXT, "최소 병합 순서 루프가 문서에 없다"
    assert MIN_TXT.count(loop) >= 2, "head 재확인 루프·병합 루프 둘 다 있어야 한다"
    assert "gh pr ready" in MIN_TXT and "gh pr merge" in MIN_TXT
    for n in MINIMAL_ORDER:
        short = SNAP["heads"][str(n)][:8]
        assert f"`#{n}`" in MIN_TXT, f"최소 병합 표에 #{n} 없음"
        assert short in MIN_TXT, f"#{n} head SHA {short} 가 문서에 없다"
        assert SNAP["branches"][str(n)] in MIN_TXT, f"#{n} 브랜치 이름이 문서에 없다"
    # 결합 트리 실측 수치
    for token in ("11/11 성공 · 충돌 0", "55쌍", "오류 0 · 경고 0", "279 passed · 1 skipped",
                  "61 passed · 2 skipped", "콘텐츠 페이지 123개 · HTML 162개"):
        assert token in MIN_TXT, f"결합 트리 실측 표기 누락: {token}"
    # 149a 007 1줄 패치 적용 명령
    patch = "tests/177a/patches/149a_allow_007_alert_subscriptions.patch"
    assert patch in MIN_TXT
    assert "git apply" in MIN_TXT


# --------------------------------------------------------------------------- 4) ② 선행 조건 5건
def test_prereq_group_and_latest_state():
    assert PREREQ == [295, 299, 330, 331, 332]
    for n in PREREQ:
        assert f"`#{n}`" in MIN_TXT or f"#{n}" in MIN_TXT, f"선행 조건 표에 #{n} 없음"
    # 최신 반영(스티어링): 184-C #331 · 185-C #332 · 182-A #330 · #314 4204418/2bbf4287
    assert "184-C" in MIN_TXT and "185-C" in MIN_TXT and "182-A" in MIN_TXT
    assert "4204418" in MIN_TXT and "2bbf4287" in MIN_TXT
    assert SNAP["heads"]["331"][:12] in MIN_TXT or "7acd732e" in MIN_TXT
    assert "000894c8" in MIN_TXT
    assert "684b0da5" in MIN_TXT


def test_mobile_cls_attribution_3files_5lines():
    for path in (
        "site/static/js/nexa-172b.js:216-217",
        "site/static/js/nexa-164-165b.js:155-156",
        "site/static/js/nexa-175-176b.js:376",
        "site/extra/lol/index.html:1675",
    ):
        assert path in MIN_TXT, f"184-C 원인 줄 누락: {path}"
    for token in ("appendChild", "0.7802", "1.1411", "0.6966", "1.0426", "1.0406", "0.7341",
                  "0.0003", "0.0114", "0.0000", "CLS < 0.05", "UNCONDITIONAL GO"):
        assert token in MIN_TXT, f"CLS 실측 표기 누락: {token}"
    for doc in ("docs/184c-mobile-cls-root-cause.md", "docs/184c-final-live-go.md",
                "docs/185c-mobile-cls-root-cause.md", "docs/185c-final-live-go.md"):
        assert doc in MIN_TXT, f"CLS 리포트 경로 누락: {doc}"


def test_og_image_alt_and_ananta_condition():
    assert "og:image:alt" in MIN_TXT and "og:title" in MIN_TXT
    assert "NEXA ANANTA 허브" in MIN_TXT and "ANANTA(무한대) 허브 | NEXA" in MIN_TXT
    assert "071-F" in MIN_TXT and "check_build.py" in MIN_TXT
    assert "site/extra/ananta/index.html" in MIN_TXT
    assert "data/apps.json" in MIN_TXT and "EXTRA_APPS" in MIN_TXT
    assert "CONFLICT" in MIN_TXT


def test_pr327_combine_findings_5_items():
    # ① #307×#316 route.ts
    assert "`#307`×`#316`" in MIN_TXT or "#307×#316" in MIN_TXT
    assert "nextjs-app/src/app/api/events/search/route.ts" in MIN_TXT
    assert "enforceRateLimit" in MIN_TXT and "readGameSlug" in MIN_TXT
    # ② #319 패치 4종
    for p in (
        "tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch",
        "tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch",
        "tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch",
        "tests/173a_part2/patches/173a_316_node_harness_307_imports.patch",
    ):
        assert p in MIN_TXT, f"#319 패치 누락: {p}"
    # ③ tests/149a 007 1줄 패치
    assert "tests/149a/test_149a_nextjs_backend.py" in MIN_TXT
    assert "007_alert_subscriptions.sql" in MIN_TXT
    # ④ 007 역순 롤백 5단계
    for stmt in (
        "drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions;",
        "drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions;",
        "drop table if exists public.alert_subscriptions;",
        "drop function if exists public.alert_subscriptions_guard();",
    ):
        assert stmt in MIN_TXT, f"007 롤백 문장 누락: {stmt}"
    for idx in ("alert_subscriptions_auth_game_uidx", "alert_subscriptions_browser_game_uidx",
                "alert_subscriptions_game_updated_idx"):
        assert idx in MIN_TXT, f"007 롤백 인덱스 누락: {idx}"
    # ⑤ validate_ananta {{BASE}}/ 호환 패치
    assert "tests/182a/patches/176a_ananta_home_link_compat.patch" in MIN_TXT
    assert "{{BASE}}/" in MIN_TXT and "scripts/validate_ananta_launch_ready.py" in MIN_TXT


# --------------------------------------------------------------------------- 5) ③ close 85건
def test_close_groups_and_commands():
    a, b, c, d = CLOSE["A"], CLOSE["B"], CLOSE["C"], CLOSE["D"]
    assert CLOSE_ALL == sorted(set(CLOSE_ALL))
    assert "$(seq 252 281) 284 286" in MIN_TXT, "A군 close 루프 누락"
    assert " ".join(str(n) for n in b) in MIN_TXT, "B군 close 목록 누락"
    assert "gh pr close 283" in MIN_TXT, "C군 close 명령 누락"
    assert " ".join(str(n) for n in d) in MIN_TXT, "D군 close 목록 누락"
    assert "gh pr close" in MIN_TXT
    # close 85건이 문서 3장 안에 모두 등장 (A군은 252~281 범위 표기 + 284·286)
    sec3 = MIN_TXT.split("## 3. ③ close 대상", 1)[1].split("## 4.", 1)[0]
    cited = {int(x) for x in re.findall(r"\b(\d{2,3})\b", sec3)}
    assert "`252`~`281`(30)" in sec3, "A군 범위 표기 누락"
    assert "`284`" in sec3 and "`286`" in sec3
    missing = sorted((set(CLOSE_ALL) - set(range(252, 282)) - {284, 286}) - cited)
    assert not missing, f"close 85건 중 문서 3장에 없는 번호: {missing}"
    # D군 표 행 수 = 30 (한 줄에 2개씩 15행 + 헤더)
    for n in d:
        assert f"`{n}`" in sec3, f"D군 표에 {n} 없음"


# --------------------------------------------------------------------------- 6) 인용 PR 번호
def test_cited_pr_numbers_exist_in_measurement():
    allowed = set(SNAP["open_prs"]) | set(SNAP.get("historical_prs", []))
    for text in (MIN_TXT, GUIDE_TXT):
        nums = {int(x) for x in re.findall(r"#(\d{2,3})", text)}
        missing = sorted(nums - allowed)
        assert not missing, f"실측에 없는 PR 번호 인용: {missing}"
    # 이력 PR(#282)도 실재해야 한다(스냅샷에 명시)
    assert 282 in SNAP["historical_prs"]


# --------------------------------------------------------------------------- 7) 인용 파일 경로
def test_cited_paths_match_repo_or_measurement():
    known = _known_paths()
    for text, name in ((MIN_TXT, "minimal"), (GUIDE_TXT, "guide")):
        cited = _cited_paths(text)
        assert cited, f"{name} 문서에서 인용 경로를 하나도 못 찾았다"
        missing = sorted(p for p in cited if not _exists(p, known))
        assert not missing, f"{name} 문서에 실재하지 않는 경로 인용: {missing}"
    # 최소 11건 파일 목록이 스냅샷에 있다
    for n in map(str, MINIMAL_ORDER):
        assert SNAP["minimal_files"].get(n), f"스냅샷 minimal_files[{n}] 비어 있음"
    assert "nextjs-app/supabase/migrations/006_analytics_dimensions.sql" in SNAP["minimal_files"]["316"]
    assert "nextjs-app/supabase/migrations/007_alert_subscriptions.sql" in SNAP["minimal_files"]["321"]
    assert "nextjs-app/supabase/analytics_weekly_executive.sql" in SNAP["minimal_files"]["311"]
    assert "scripts/export_gsc_indexing_urls.py" in SNAP["minimal_files"]["328"]
    assert "scripts/prelaunch_preflight_final.py" in SNAP["minimal_files"]["326"]


# --------------------------------------------------------------------------- 8) 마이그레이션
def test_migration_order_001_to_007():
    order = "001 → 143a → 003 → 004 → 005 → 006 → 007"
    assert order in MIN_TXT, "최소 리스트에 마이그레이션 순서 누락"
    assert order in GUIDE_TXT, "가이드에 마이그레이션 순서 누락"
    assert "002" in GUIDE_TXT and "결번" in GUIDE_TXT
    assert SNAP["migrations_order"] == ["001", "143a", "003", "004", "005", "006", "007"]
    known = _known_paths()
    for key, path in SNAP["migrations_files"].items():
        assert path in known, f"마이그레이션 {key} 파일 경로가 실재하지 않는다: {path}"
        assert path in GUIDE_TXT, f"가이드에 {key} 경로 누락"
    # 002 는 저장소 어디에도 없다(의도된 결번)
    assert not [p for p in known if re.search(r"(^|/)002_[^/]*\.sql$", p)], "002 마이그레이션 파일이 존재"


# --------------------------------------------------------------------------- 9) 환경변수 키
def test_env_keys_match_env_example():
    snapshot_keys = set(SNAP["env_keys"])
    assert {m.group(1) for m in re.finditer(r"^([A-Z][A-Z0-9_]*)=", (ROOT / "nextjs-app" / ".env.example").read_text(encoding="utf-8"), re.M)} == snapshot_keys
    assert len(snapshot_keys) == 18
    allowed = snapshot_keys | set(SNAP["env_guard"]) | set(SNAP["env_extra_aliases"]) | set(SNAP["non_env_tokens"])
    for text, name in ((MIN_TXT, "minimal"), (GUIDE_TXT, "guide")):
        toks = set(re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", text))
        missing = sorted(toks - allowed)
        assert not missing, f"{name} 문서에 실재하지 않는 환경변수/토큰: {missing}"
    # 가이드 필수 키 · 운영 가드
    for key in ("NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "NEXA_MISSIONS_SHEET_ID",
                "GOOGLE_SERVICE_ACCOUNT_EMAIL", "GOOGLE_PRIVATE_KEY", "NEXT_PUBLIC_SITE_URL"):
        assert key in GUIDE_TXT, f"가이드 필수 env 누락: {key}"
    assert "USE_DEV_SAMPLE_DATA=false" in GUIDE_TXT
    assert "ANALYTICS_IS_TEST=false" in GUIDE_TXT


# --------------------------------------------------------------------------- 10) 가이드 5단계
def test_guide_step1_sheets():
    for col in SNAP["sheets_columns"]:
        assert col in GUIDE_TXT, f"missions 10열 헤더 누락: {col}"
    for col in SNAP["sheets_extension"]:
        assert col in GUIDE_TXT, f"확장 3열 누락: {col}"
    assert "K1:M1" in GUIDE_TXT
    assert "docs/templates/150a-missions-sheet-10col.tsv" in GUIDE_TXT
    assert "data/game-data/silver-palace/missions.json" in GUIDE_TXT
    assert "A1:M53" in GUIDE_TXT
    assert "보기 전용" in GUIDE_TXT
    assert "실버 팰리스" in GUIDE_TXT
    assert "constabulary-safe" in GUIDE_TXT and "강당 금고 비밀번호 — 1209" in GUIDE_TXT


def test_guide_step2_supabase():
    for key in ("NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "NEXT_PUBLIC_SUPABASE_ANON_KEY"):
        assert key in GUIDE_TXT
    assert "has_table_privilege" in GUIDE_TXT
    assert "set local role anon" in GUIDE_TXT
    assert "alert_subscriptions" in GUIDE_TXT
    assert "docs/174a-supabase-backup-and-rollback.md" in GUIDE_TXT
    assert "docs/182a-007-rollback-and-ananta-patch.md" in GUIDE_TXT


def test_guide_step3_vercel():
    assert "nextjs-app" in GUIDE_TXT and "Root Directory" in GUIDE_TXT
    assert "npm ci" in GUIDE_TXT and "next build" in GUIDE_TXT
    assert "prelaunch_preflight_final.py" in GUIDE_TXT
    assert "/api/health" in GUIDE_TXT
    assert "docs/150a-launch-runbook.md" in GUIDE_TXT
    assert "ugc_enabled_games" in GUIDE_TXT
    assert "NEXT_PUBLIC_" in GUIDE_TXT


def test_guide_step4_search_engines():
    assert "Google Search Console" in GUIDE_TXT
    assert "네이버 서치어드바이저" in GUIDE_TXT
    assert "sitemap.xml" in GUIDE_TXT
    assert "scripts/export_gsc_indexing_urls.py" in GUIDE_TXT
    assert "--limit 20" in GUIDE_TXT
    assert "상위 20" in GUIDE_TXT or "상위 20개" in GUIDE_TXT
    assert "nextjs-app/src/app/sitemap.ts" in GUIDE_TXT


def test_guide_step5_day1_14_routine():
    assert "nextjs-app/supabase/analytics_daily_ops.sql" in GUIDE_TXT
    assert "0건 검색어" in GUIDE_TXT
    assert "scripts/auto_refresh_stale_hubs.py" in GUIDE_TXT
    assert "nextjs-app/supabase/analytics_weekly_executive.sql" in GUIDE_TXT
    assert "first_search_browsers" in GUIDE_TXT
    assert "research_rate_14d_pct" in GUIDE_TXT
    assert "200 이상" in GUIDE_TXT and "15.0% 이상" in GUIDE_TXT
    assert "14일차" in GUIDE_TXT and "14일 KST 재검색률" in GUIDE_TXT
    assert "내부 KPI 공개 UI 미노출" in GUIDE_TXT
    assert "docs/180a-day14-kpi-decision-playbook.md" in GUIDE_TXT
    assert "2026-12-29" in GUIDE_TXT  # 실버 팰리스 14일 경계 실측


# --------------------------------------------------------------------------- 11) 비밀값 없음
def test_no_secret_or_token_shaped_strings():
    patterns = (
        r"eyJ[A-Za-z0-9_-]{20,}",
        r"sk-[A-Za-z0-9_-]{12,}",
        r"AIza[0-9A-Za-z_-]{20,}",
        r"gh[pousr]_[A-Za-z0-9]{16,}",
        r"github_pat_[A-Za-z0-9_]{16,}",
        r"xox[baprs]-[A-Za-z0-9-]{10,}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    )
    for pat in patterns:
        assert re.search(pat, BOTH) is None, f"비밀값 형태 문자열 발견: {pat}"
