"""272-A 가이드 외부 링크 건강도 감사 — 오프라인 테스트(네트워크 0).

검증 범위
  1. data/guides/*.json 추출기: 28편·출처 265항목·고유 URL 154(외부 148·자사 6), 구조 이슈 0
  2. URL 검증·필터링: 빈 값·http://·placeholder·형식 오류·비문자열은 rejected, 중복은 1건으로
  3. 픽스처 추출: 중복 제거·refs 병합·본문 inline URL·자사(내부) scope 분리
  4. 구조 검증 이슈: 중복 slug·파일명 불일치·sources 아님·깨진 JSON·잘못된 verified_at
  5. classify_probe 순수 분류: 200/리다이렉트/403(봇차단)/404·410/DNS/타임아웃/5xx/invalid
  6. HEAD→GET 대체 판단(405/403/400/501), User-Agent 에 제품명 없음, 제한 병렬 상한
  7. CLI --offline --json 스키마·--markdown·--strict·잘못된 --guides-dir
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
SCRIPT = SCRIPTS / "audit_guide_links.py"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import audit_guide_links as agl  # noqa: E402

RESULT_KEYS = {
    "url", "scope", "host", "guides", "files", "labels", "verified_at", "category", "reason",
    "status", "final_url", "redirect_chain", "method", "head_status", "attempts", "error", "evidence",
}
SUMMARY_KEYS = {
    "guide_count", "total_source_refs", "total_unique_urls", "external_unique_urls",
    "internal_unique_urls", "rejected_invalid_urls", "ok", "redirect", "bot_blocked", "broken",
    "server_error", "timeout", "invalid_url", "internal", "unchecked", "dead_link_total",
    "failure_total",
}


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )


def _write_guide(dirpath: Path, name: str, payload: object, *, raw: str | None = None) -> Path:
    path = dirpath / name
    if raw is not None:
        path.write_text(raw, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- #
# 1. 실제 저장소 가이드 28편 — 오프라인 추출
# --------------------------------------------------------------------------- #
def test_repo_guides_extract():
    data = agl.extract_guide_urls(ROOT)
    files = sorted((ROOT / "data" / "guides").glob("*.json"))
    assert data["guide_count"] == len(files) == 28, data["guide_count"]
    assert data["validation"]["parsed"] == 28
    assert data["validation"]["issues"] == [], data["validation"]["issues"]
    assert data["total_source_refs"] == sum(g["sources_count"] for g in data["guides"])
    assert data["total_source_refs"] == 265
    assert data["total_unique"] == data["external_unique"] + data["internal_unique"]
    assert data["total_unique"] == 154, data["total_unique"]
    assert data["external_unique"] == 148, data["external_unique"]
    assert data["internal_unique"] == 6, data["internal_unique"]
    assert data["rejected_count"] == 0, data["rejected"]

    urls = [u["url"] for u in data["urls"]]
    assert len(urls) == len(set(urls)), "중복 URL 이 남아 있다"
    for u in data["urls"]:
        assert u["url"].startswith("https://"), u["url"]
        assert u["scope"] in ("external", "internal")
        assert u["guides"] and u["files"] and u["refs"]
        for ref in u["refs"]:
            assert ref["guide"] in u["guides"]
            assert ref["origin"] in ("sources", "inline")
    internal_hosts = {u["host"] for u in data["urls"] if u["scope"] == "internal"}
    assert internal_hosts <= {"goldmir-95.github.io", "tierq.pages.dev"}, internal_hosts
    for g in data["guides"]:
        assert g["slug"] == Path(g["file"]).stem
        assert g["unique_urls"] == len(set(g["urls"]))


# --------------------------------------------------------------------------- #
# 2. URL 검증·필터링
# --------------------------------------------------------------------------- #
def test_validate_url_filters():
    good = [
        "https://www.prydwen.gg/silver-palace/guides/game-modes-guide",
        "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220",
        " https://example.com/path/ ",
        "https://example.com/a_(b)",
    ]
    for u in good:
        ok, reason, cleaned = agl.validate_url(u)
        assert ok is True, (u, reason)
        assert cleaned == u.strip().rstrip(".,;:")

    bad = {
        None: "not_a_string",
        "": "empty",
        "   ": "empty",
        "http://example.com/path": "non_https_scheme",
        "ftp://example.com/path": "missing_https_scheme",
        "example.com/path": "missing_https_scheme",
        "https://{{host}}/path": "placeholder_or_whitespace",
        "https://exa mple.com/path": "placeholder_or_whitespace",
        "https://": "malformed_url",
        "https://example": "malformed_url",
        "https://-bad.example.com/": "malformed_url",
        123: "not_a_string",
    }
    for raw, want in bad.items():
        ok, reason, _ = agl.validate_url(raw)
        assert ok is False, raw
        assert reason == want, (raw, reason, want)


def test_extract_urls_from_text_strips_tail():
    text = "참고 https://a.example.com/x, 그리고 (https://b.example.com/y). {{url}} https://c.example.com/z"
    got = agl.extract_urls_from_text(text)
    assert got == ["https://a.example.com/x", "https://b.example.com/y",
                   "https://c.example.com/z"], got


# --------------------------------------------------------------------------- #
# 3. 픽스처 추출 — 중복 제거·refs 병합·inline·internal
# --------------------------------------------------------------------------- #
def test_fixture_extract_dedupe_and_reject():
    with tempfile.TemporaryDirectory() as td:
        gdir = Path(td)
        shared = "https://shared.example.com/guide"
        _write_guide(gdir, "alpha.json", {
            "slug": "alpha",
            "title": {"ko": "알파 가이드", "en": "Alpha"},
            "published_at": "2026-12-01",
            "updated_at": "2026-12-02",
            "sections": [],
            "faq": [],
            "sources": [
                {"label": "공유 출처 A", "url": shared, "verified_at": "2026-12-20"},
                {"label": "중복", "url": shared, "verified_at": "2026-12-25"},
                {"label": "둘째", "url": "https://second.example.com/page", "verified_at": "2026-12-21"},
                {"label": "빈 값", "url": ""},
                {"label": "http", "url": "http://plain.example.com/x"},
                {"label": "placeholder", "url": "https://{{slug}}.example.com/"},
                {"label": "형식 오류", "url": "https://example"},
                {"label": "숫자", "url": 42},
                "not-an-object",
                {"label": "자사", "url": "https://goldmir-95.github.io/ko/ananta/tools/calculator/"},
            ],
            "summary": {"ko": "본문에 https://inline.example.com/page. 링크가 있다."},
        })
        _write_guide(gdir, "beta.json", {
            "slug": "beta",
            "title": {"ko": "베타 가이드"},
            "sections": [],
            "faq": [],
            "sources": [
                {"label": "공유 출처 B", "url": shared},
                {"label": "셋째", "url": "https://third.example.com/x"},
            ],
        })

        data = agl.extract_guide_urls(ROOT, guides_dir=gdir)
        assert data["guide_count"] == 2
        assert data["total_source_refs"] == 12, data["total_source_refs"]  # alpha 10 + beta 2
        urls = {u["url"]: u for u in data["urls"]}
        assert shared in urls
        assert urls[shared]["guides"] == ["alpha", "beta"]
        assert urls[shared]["verified_at"] == "2026-12-25"
        assert [r["guide"] for r in urls[shared]["refs"]].count("alpha") == 2
        assert urls[shared]["labels"] == ["공유 출처 A", "중복", "공유 출처 B"]

        inline = "https://inline.example.com/page"
        assert inline in urls, list(urls)
        assert urls[inline]["refs"][0]["origin"] == "inline"

        self_url = "https://goldmir-95.github.io/ko/ananta/tools/calculator/"
        assert urls[self_url]["scope"] == "internal"
        assert urls[shared]["scope"] == "external"
        assert data["internal_unique"] == 1
        assert data["external_unique"] == 4, data["external_unique"]  # shared, second, inline, third

        reasons = sorted(r["reason"] for r in data["rejected"])
        assert reasons == sorted([
            "empty", "non_https_scheme", "placeholder_or_whitespace", "malformed_url",
            "not_a_string", "source_not_an_object",
        ]), reasons
        assert data["rejected_count"] == 6
        # rejected 는 결과 URL 목록에 들어가지 않는다
        for rr in data["rejected"]:
            raw = rr["raw"]
            if isinstance(raw, str) and raw:
                assert raw not in urls
        assert data["validation"]["issues"] == [], data["validation"]["issues"]


# --------------------------------------------------------------------------- #
# 4. 구조 검증 이슈
# --------------------------------------------------------------------------- #
def test_validation_issues_reported():
    with tempfile.TemporaryDirectory() as td:
        gdir = Path(td)
        _write_guide(gdir, "one.json", {
            "slug": "one",
            "title": {"ko": "하나"},
            "sections": [],
            "faq": [],
            "sources": [
                {"label": "ok", "url": "https://ok.example.com/", "verified_at": "2026-12-01"},
                {"label": "bad date", "url": "https://date.example.com/", "verified_at": "2026/12/01"},
            ],
        })
        _write_guide(gdir, "two.json", {
            "slug": "one",  # 파일명 불일치 + slug 중복
            "title": {"ko": "둘"},
            "sections": [],
            "faq": [],
            "sources": "not-a-list",
        })
        _write_guide(gdir, "three.json", {"sections": [], "faq": []})  # slug·title·sources 없음
        _write_guide(gdir, "four.json", {}, raw="{not json")

        data = agl.extract_guide_urls(ROOT, guides_dir=gdir)
        assert data["guide_count"] == 3  # 깨진 JSON 1개는 parsed 에서 제외
        assert data["validation"]["guide_files"] == 4
        assert data["validation"]["parsed"] == 3
        issues = " | ".join(i["issue"] for i in data["validation"]["issues"])
        assert "json_parse_error" in issues, issues
        assert "duplicate_slug" in issues, issues
        assert "slug_filename_mismatch" in issues, issues
        assert "sources_not_a_list" in issues, issues
        assert "missing_slug" in issues, issues
        assert "bad_verified_at" in issues, issues
        # bad date 는 verified_at 으로 쓰지 않는다
        date_entry = next(u for u in data["urls"] if u["url"] == "https://date.example.com/")
        assert date_entry["verified_at"] is None


# --------------------------------------------------------------------------- #
# 5. classify_probe 순수 분류
# --------------------------------------------------------------------------- #
def test_classify_probe_categories():
    def p(**kw):
        base = {"status": None, "redirect_chain": [], "headers": {}, "body_snippet": "", "error": None}
        base.update(kw)
        return base

    cases = [
        (p(status=200), ("ok", "http_2xx")),
        (p(status=204), ("ok", "http_2xx")),
        (p(status=200, redirect_chain=[{"status": 301, "to": "https://x.example.com/"}]), ("redirect", "redirect_ok")),
        (p(status=301), ("redirect", "redirect_unresolved_301")),
        (p(status=302), ("redirect", "redirect_unresolved_302")),
        (p(status=404), ("broken", "http_404")),
        (p(status=410), ("broken", "http_410")),
        (p(status=400), ("broken", "http_400")),
        (p(status=500), ("server_error", "http_500")),
        (p(status=503), ("server_error", "http_503")),
        (p(error="dns_error"), ("broken", "dns_error")),
        (p(error="ssl_error"), ("broken", "ssl_error")),
        (p(error="connection_error"), ("broken", "connection_error")),
        (p(error="timeout"), ("timeout", "request_timeout")),
        (p(error="invalid_url"), ("invalid_url", "malformed_url")),
        (p(status=None), ("broken", "no_status")),
        (p(status=403), ("bot_blocked", "access_or_bot_blocked")),
        (p(status=403, headers={"server": "cloudflare"}, body_snippet="<title>Just a moment...</title>"),
         ("bot_blocked", "cloudflare_challenge")),
        (p(status=403, headers={"cf-mitigated": "challenge"}), ("bot_blocked", "cloudflare_challenge")),
        (p(status=429), ("bot_blocked", "rate_limited")),
        (p(status=401), ("bot_blocked", "http_401_auth_required")),
        (p(status=999), ("bot_blocked", "access_or_bot_blocked")),
    ]
    for probe, want in cases:
        got = agl.classify_probe(probe)
        assert got == want, (probe, got, want)

    # 봇 차단(403/Cloudflare)은 절대 broken 으로 분류하지 않는다
    for probe, _ in cases:
        if probe.get("status") in (401, 403, 429, 999):
            assert agl.classify_probe(probe)[0] != "broken"
    # 404/410/DNS 실패는 반드시 broken
    for probe in (p(status=404), p(status=410), p(error="dns_error")):
        assert agl.classify_probe(probe)[0] == "broken"


def test_should_fallback_to_get():
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 405, "error": None}) is True
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 403, "error": None}) is True
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 400, "error": None}) is True
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 501, "error": None}) is True
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 404, "error": None}) is False
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 200, "error": None}) is False
    assert agl.should_fallback_to_get({"method": "HEAD", "status": None, "error": "timeout"}) is False
    assert agl.should_fallback_to_get({"method": "GET", "status": 405, "error": None}) is False
    # 리다이렉트는 GET 으로 최종 목적지를 재확인한다(HEAD 전용 302 오탐 방지)
    assert agl.should_fallback_to_get({"method": "HEAD", "status": 302, "error": None}) is True
    assert agl.should_fallback_to_get(
        {"method": "HEAD", "status": 200, "error": None,
         "redirect_chain": [{"status": 302, "to": "http://se-cu.com/ndsoft/error.html"}]}) is True


def test_user_agent_and_limits():
    ua = agl.USER_AGENT
    assert isinstance(ua, str) and ua.strip()
    assert "mozilla/5.0" in ua.lower()
    assert "pickle" not in ua.lower()
    assert 1 <= agl.DEFAULT_WORKERS <= agl.MAX_WORKERS <= 12
    assert agl.FALLBACK_TO_GET_STATUSES == (400, 403, 405, 501)
    assert set(agl.CATEGORY_LABELS) >= {
        "ok", "redirect", "bot_blocked", "broken", "server_error", "timeout", "invalid_url",
        "internal", "unchecked",
    }
    assert "봇 차단" in agl.CATEGORY_LABELS["bot_blocked"]
    assert "깨진" in agl.CATEGORY_LABELS["broken"]


# --------------------------------------------------------------------------- #
# 6. CLI — --offline --json 스키마 / --markdown / --strict / 오류
# --------------------------------------------------------------------------- #
def test_cli_offline_json_schema():
    proc = _run_cli("--offline", "--json")
    assert proc.returncode == 0, proc.stderr[-500:]
    assert proc.stderr == "" or "확인" not in proc.stderr
    report = json.loads(proc.stdout)
    for key in ("schema_version", "task", "mode", "generated_at", "base_commit", "scope",
                "summary", "validation", "guides", "by_guide", "rejected", "non_ok", "broken",
                "bot_blocked", "redirects", "results"):
        assert key in report, key
    assert report["schema_version"] == "1.0"
    assert report["task"] == "272-A"
    assert report["mode"] == "offline"
    s = report["summary"]
    assert SUMMARY_KEYS <= set(s), SUMMARY_KEYS - set(s)
    assert s["guide_count"] == 28
    assert s["total_source_refs"] == 265
    assert s["total_unique_urls"] == 154
    assert s["external_unique_urls"] == 148
    assert s["internal_unique_urls"] == 6
    assert s["unchecked"] == s["external_unique_urls"] == 148
    assert s["internal"] == s["internal_unique_urls"] == 6
    for k in ("ok", "redirect", "bot_blocked", "broken", "server_error", "timeout", "invalid_url"):
        assert s[k] == 0, (k, s[k])
    assert s["dead_link_total"] == 0 and s["failure_total"] == 0
    assert len(report["guides"]) == 28
    assert len(report["by_guide"]) == 28
    assert len(report["results"]) == 154
    assert report["rejected"] == []
    assert report["non_ok"] == []
    for row in report["results"]:
        assert RESULT_KEYS <= set(row), RESULT_KEYS - set(row)
        assert row["scope"] in ("external", "internal")
        if row["scope"] == "internal":
            assert row["category"] == "internal" and row["status"] is None
        else:
            assert row["category"] == "unchecked" and row["status"] is None
            assert row["reason"] == "offline_no_network"
        assert row["url"].startswith("https://")
        assert isinstance(row["guides"], list) and row["guides"]


def test_cli_offline_markdown():
    proc = _run_cli("--offline", "--markdown")
    assert proc.returncode == 0, proc.stderr[-500:]
    md = proc.stdout
    assert "# 272-A 가이드 28편" in md
    assert "| 가이드 편수 | 28 |" in md
    assert "| 고유 URL 수 | 154 |" in md
    assert "| 봇 차단" in md and "데드링크 아님" in md
    assert "깨진 링크(404/410/DNS/연결 실패): **0건**" in md
    assert md.count("| `data/guides/") == 28


def test_cli_strict_offline_and_bad_dir():
    assert _run_cli("--offline", "--strict").returncode == 0
    bad = _run_cli("--offline", "--guides-dir", "no/such/dir")
    assert bad.returncode == 1
    assert "가이드 디렉터리가 없습니다" in bad.stderr


def test_cli_fixture_guides_dir_json():
    with tempfile.TemporaryDirectory() as td:
        gdir = Path(td)
        _write_guide(gdir, "alpha.json", {
            "slug": "alpha", "title": {"ko": "알파"}, "sections": [], "faq": [],
            "sources": [
                {"label": "ok", "url": "https://ok.example.com/a"},
                {"label": "http", "url": "http://plain.example.com/"},
                {"label": "중복", "url": "https://ok.example.com/a"},
                {"label": "자사", "url": "https://tierq.pages.dev/ko/"},
            ],
        })
        proc = _run_cli("--offline", "--json", "--guides-dir", str(gdir))
        assert proc.returncode == 0, proc.stderr[-500:]
        report = json.loads(proc.stdout)
        s = report["summary"]
        assert s["guide_count"] == 1
        assert s["total_source_refs"] == 4
        assert s["total_unique_urls"] == 2
        assert s["external_unique_urls"] == 1
        assert s["internal_unique_urls"] == 1
        assert s["rejected_invalid_urls"] == 1
        assert s["unchecked"] == 1
        assert report["rejected"][0]["reason"] == "non_https_scheme"
        assert report["scope"]["guides_dir"] != "data/guides"

        # --strict + --offline 이면 invalid_url 은 있지만 failure_total 은 invalid_url 포함 → exit 2
        strict = _run_cli("--offline", "--strict", "--json", "--guides-dir", str(gdir))
        assert strict.returncode == 2, strict.returncode
        s2 = json.loads(strict.stdout)["summary"]
        assert s2["invalid_url"] == 1 and s2["failure_total"] == 1


def test_summary_text_and_render_markdown_smoke():
    report = agl.run_audit(root=ROOT, offline=True)
    text = agl.render_summary_text(report)
    assert "[272-A]" in text and "가이드 28편" in text
    md = agl.render_markdown(report)
    assert "## 요약 집계" in md and "## 가이드별 집계" in md
    assert re.search(r"\| 가이드 편수 \| 28 \|", md)


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
