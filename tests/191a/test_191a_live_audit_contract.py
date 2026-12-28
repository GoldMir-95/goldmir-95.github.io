"""191-A — Vercel NEXT_PUBLIC_SITE_URL 실서버 검증 기록의 정적 계약 테스트.

실서버 실행은 이미 완료(2026-12-28 17:43 KST · Issue #32 comment 8144660538)되어 이 테스트는
네트워크 요청을 하지 않는다. 문서(docs/191a-vercel-site-url-live-audit.md)에 기록된 실측 사실이
빠지거나, 비밀값이 섞이거나, "재실행"으로 읽히지 않는지와 Next.js 소스 계약(202 PII 폴백 등)을
정적으로 대조한다.
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "191a-vercel-site-url-live-audit.md"
NEXT = ROOT / "nextjs-app"

ISSUE_COMMENT_URL = (
    "https://github.com/GoldMir-95/goldmir-95.github.io/issues/32#issuecomment-8144660538"
)
VERCEL_ORIGIN = "https://goldmir-95-github-io.vercel.app"

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"\bsb_(?:secret|publishable)_[A-Za-z0-9_-]{10,}"),
    re.compile(r"\bvcp_[A-Za-z0-9]{10,}"),
]


def _doc() -> str:
    assert DOC.exists(), f"missing doc: {DOC}"
    return DOC.read_text(encoding="utf-8")


def test_doc_exists_and_is_korean_audit_note():
    text = _doc()
    assert "191-A" in text
    assert "Vercel" in text and "NEXT_PUBLIC_SITE_URL" in text
    assert "재실행 금지" in text
    assert ISSUE_COMMENT_URL in text


def test_recorded_env_and_health_facts_present():
    text = _doc()
    # 실행 사실
    assert "17:43 KST" in text
    assert "Use existing Build Cache" in text or "Build Cache" in text
    assert "Production" in text and "`Config`" in text
    # /api/health 실측값
    for needle in (
        "HTTP 200",
        "`ok` | `true`",
        "`site.url_configured` | `true`",
        VERCEL_ORIGIN,
        "`sheets.missions.cache.rows_published` | **52**",
        "`sheets.missions.cache.upstream_calls` | `1`",
        '`sheets.missions.cache.last_event` | `"upstream_refresh_ok"`',
        "`sheets.missions.cache.last_error_code` | `null`",
        '`sheets.missions.cache.source` | `"cache"`',
        "`sheets.missions.cache.initialized` | `true`",
    ):
        assert needle in text, f"missing health fact: {needle!r}"
    # env.present 7/7 핵심 이름(값 아님)
    for name in (
        "GOOGLE_SERVICE_ACCOUNT_EMAIL",
        "GOOGLE_PRIVATE_KEY",
        "NEXA_MISSIONS_SHEET_ID",
        "NEXT_PUBLIC_SUPABASE_URL",
        "NEXT_PUBLIC_SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "NEXT_PUBLIC_SITE_URL",
    ):
        assert name in text, f"missing env name: {name}"
    assert "7/7" in text


def test_recorded_sitemap_robots_pii_and_search_facts_present():
    text = _doc()
    # sitemap / robots
    assert "총 55 URL" in text
    assert "`localhost:3000` **0건**" in text
    assert "`vercel.app` **55건**" in text
    assert "/silver-palace/missions/*` **52건**" in text
    assert f"Host: {VERCEL_ORIGIN}" in text
    assert f"Sitemap: {VERCEL_ORIGIN}/sitemap.xml" in text
    # PII 3종 → 202
    for probe in ("test@example.com", "010-1234-5678", "https://evil.example/token"):
        assert probe in text
    assert "`pii_blocked: true`" in text
    assert "`stored: false`" in text
    assert '`storage: "skipped"`' in text
    assert "**HTTP 202**" in text
    # unified search 부분 성공
    assert "/api/search/unified?q=ㅅㄱㅌ" in text
    assert "7.35ms" in text
    assert "`sources: missing`" in text


def test_doc_records_no_rerun_and_no_secrets():
    text = _doc()
    assert "다시 하지 않았" in text or "재실행하지 않았" in text
    assert "비밀값·키 원문은" in text
    for pat in SECRET_PATTERNS:
        assert not pat.search(text), f"secret-like pattern leaked in doc: {pat.pattern}"


def test_memo_for_190c_pii_202_allowed_status():
    text = _doc()
    assert "tests/190c/test_190c_vercel_live_audit.py" in text
    assert "(200, 202, 400, 422)" in text
    assert "pii_blocked" in text
    assert "PR #339" in text


def test_nextjs_source_supports_recorded_202_and_site_health_contract():
    """문서가 인용한 Next.js 계약(202 PII 폴백 · site.url_configured · DEFAULT_SITE_URL)을 소스에서 확인."""
    route = (NEXT / "src" / "app" / "api" / "events" / "search" / "route.ts").read_text(encoding="utf-8")
    assert "pii_blocked" in route or "piiBlocked" in route
    assert "status: 202" in route
    assert 'storage: "skipped"' in route
    assert "5xx" in route  # 절대 5xx 를 돌려주지 않는다는 계약 주석

    health = (NEXT / "src" / "app" / "api" / "health" / "route.ts").read_text(encoding="utf-8")
    assert "url_configured" in health
    assert "resolveSiteUrl" in health

    env_ts = (NEXT / "src" / "lib" / "env.ts").read_text(encoding="utf-8")
    assert 'DEFAULT_SITE_URL = "https://goldmir-95.github.io"' in env_ts
    assert 'siteUrl: "NEXT_PUBLIC_SITE_URL"' in env_ts
