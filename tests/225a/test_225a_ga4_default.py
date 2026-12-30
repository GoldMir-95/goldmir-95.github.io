"""225-A: Cloudflare Pages 프로덕션 빌드의 GA4 기본 활성화(G-5X58P1V2B0) · 명시 비활성/미리보기/로컬 기본 OFF.

배경: 220-A 실측 — Cloudflare Pages 빌드에는 NEXA_ANALYTICS_ENABLED/NEXA_GA4_ID 가 없어
tierq.pages.dev 에 GA4 로더가 0건이었다. Cloudflare Pages 가 자동 제공하는 CF_PAGES=1 ·
CF_PAGES_BRANCH=source(프로덕션 브랜치)일 때만 기본 측정 ID 로 켜고,
NEXA_ANALYTICS_ENABLED=false 는 명시 끔, 미리보기 브랜치·로컬·CI·테스트는 기본 OFF 를 유지한다.
"""
import contextlib
import io
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

DEFAULT_ID = "G-5X58P1V2B0"
ORIGIN = "https://tierq.pages.dev"
ENV_KEYS = ("CF_PAGES", "CF_PAGES_BRANCH", "NEXA_ANALYTICS_ENABLED", "NEXA_GA4_ID")


@contextlib.contextmanager
def env(**kw):
    old = {k: os.environ.get(k) for k in ENV_KEYS}
    try:
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        for k, v in kw.items():
            if v is not None:
                os.environ[k] = v
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_225a_default_off_without_cf_pages():
    with env():
        site = builder.Site(ORIGIN)
        assert site.ga4_snippet() == ""
        assert "googletagmanager" not in site.analytics_snippet()
        assert site.config["analytics"]["enabled"] is False
        assert site.config["analytics"]["ga4_id"] == ""


def test_225a_cf_production_default_on():
    with env(CF_PAGES="1", CF_PAGES_BRANCH="source"):
        site = builder.Site(ORIGIN)
        snip = site.ga4_snippet()
        assert DEFAULT_ID in snip
        assert "https://www.googletagmanager.com/gtag/js?id=" + DEFAULT_ID in snip
        assert "tierq.pages.dev" in snip
        assert "nexa:analytics:consent" in snip and "nexa:analytics:optout" in snip
        assert "send_page_view:false" in snip and "page_referrer:''" in snip
        assert "nx-consent-allow" in snip and "nx-consent-deny" in snip
        assert snip.count("__NEXA_ANALYTICS_HOST__") == 1
        # 동의 전에는 gtag.js 정적 로드 없음(동적 주입만)
        assert "<script async src=" not in snip
        assert site.config["analytics"]["enabled"] is True
        assert site.config["analytics"]["ga4_id"] == DEFAULT_ID


def test_225a_cf_production_explicit_false_turns_off():
    with env(CF_PAGES="1", CF_PAGES_BRANCH="source", NEXA_ANALYTICS_ENABLED="false"):
        site = builder.Site(ORIGIN)
        assert site.ga4_snippet() == ""
        assert site.config["analytics"]["enabled"] is False


def test_225a_cf_preview_branch_stays_off():
    with env(CF_PAGES="1", CF_PAGES_BRANCH="feat/some-preview"):
        site = builder.Site(ORIGIN)
        assert site.ga4_snippet() == ""
        assert site.config["analytics"]["enabled"] is False


def test_225a_cf_production_env_ga4_id_wins():
    with env(CF_PAGES="1", CF_PAGES_BRANCH="source", NEXA_GA4_ID="G-TEST225A"):
        site = builder.Site(ORIGIN)
        snip = site.ga4_snippet()
        assert "G-TEST225A" in snip and DEFAULT_ID not in snip


def test_225a_gh_actions_explicit_true_still_requires_id():
    with env(NEXA_ANALYTICS_ENABLED="true"):
        buf = io.StringIO()
        try:
            with contextlib.redirect_stderr(buf):
                builder.Site(ORIGIN)
        except SystemExit:
            pass
        else:
            raise AssertionError("NEXA_ANALYTICS_ENABLED=true 인데 ID 가 없으면 종료해야 한다")
    with env(NEXA_ANALYTICS_ENABLED="true", NEXA_GA4_ID="G-TEST225B"):
        site = builder.Site(ORIGIN)
        assert "G-TEST225B" in site.ga4_snippet()


def test_225a_build_py_constants_and_guard_gate():
    src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert f'PRODUCTION_DEFAULT_GA4_ID = "{DEFAULT_ID}"' in src
    assert "def is_cloudflare_pages_production() -> bool:" in src
    assert 'os.environ.get("CF_PAGES", "").strip() == "1"' in src
    assert 'os.environ.get("CF_PAGES_BRANCH", "").strip() == "source"' in src
    # config.json 기본값은 여전히 비활성(저장소 기본 OFF 유지)
    import json
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert cfg["analytics"]["enabled"] is False and cfg["analytics"]["ga4_id"] == ""
