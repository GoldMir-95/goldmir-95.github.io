#!/usr/bin/env python3
"""255-A: 무광고 클린 모드(애드센스 제거) · /tft/ H1 19.2b 정합 가드.

    python3 -m pytest tests/255a -q
    python3 tests/255a/test_255a_clean_mode.py

검증 항목
1) 소스: build.py · coupon_pages.py · templates 2종 · config.json · site/extra 13종에
   애드센스 토큰(pagead2.googlesyndication.com · google-adsense-account · adsbygoogle · ca-pub-) 0건.
2) fresh dist/ (lol/ 제외): 애드센스 스크립트·메타·외부 요청 토큰 0건 · dist/ads.txt 없음.
3) check_build.py 의 check_no_adsense_clean_mode 게이트 배선 + 임시 dist 에 주입 시 오류 검출 동작.
4) /tft/ H1 = "롤토체스 19.2b 메타 덱 티어표" (옛 "19.2 메타 덱 티어표" H1 0건).
5) docs/255a-adsense-deferral.md 존재 + 보류 사유·복구 절차·/lol/ 251-B 메모.
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
SCRIPTS = ROOT / "scripts"
DOC = ROOT / "docs/255a-adsense-deferral.md"
TFT_PAGE = SITE / "extra/tft/index.html"
LOL_PAGE = SITE / "extra/lol/index.html"

TOKENS = ("pagead2.googlesyndication.com", "google-adsense-account", "adsbygoogle", "ca-pub-")
EXTRA = ["arc-raiders", "calendar", "codes", "feed", "genshin", "maplestory",
         "my", "pokemon", "silver-palace", "starrail", "sts2", "tft", "wuwa"]


def _tokens(text: str) -> list[str]:
    return [t for t in TOKENS if t in text]


def _dist_html():
    if not DIST.is_dir():
        raise AssertionError("dist/ 가 없습니다 — python3 scripts/build.py --clean 을 먼저 실행하세요")
    return sorted(DIST.rglob("*.html"))


def _load_check_build():
    scripts = str(SCRIPTS)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import check_build  # noqa: E402
    return check_build


def test_source_has_no_adsense_tokens():
    for rel in ("scripts/build.py", "scripts/coupon_pages.py", "site/templates/base.html",
                "site/templates/coupon-page.html", "config.json"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not _tokens(text), f"{rel}: 애드센스 토큰 잔존 {_tokens(text)}"
    for slug in EXTRA:
        text = (SITE / "extra" / slug / "index.html").read_text(encoding="utf-8")
        assert not _tokens(text), f"site/extra/{slug}/index.html: 애드센스 토큰 잔존 {_tokens(text)}"


def test_config_adsense_is_deferred():
    import json
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert cfg["adsense"] == {"client": "", "enabled": False}, cfg["adsense"]
    assert "ca-pub-" not in json.dumps(cfg)


def test_build_py_adsense_code_removed():
    src = (SCRIPTS / "build.py").read_text(encoding="utf-8")
    for dead in ("def adsense_loader_snippet", "def adsense_account_meta",
                 "ADSENSE_PROD_HOST", "ADSENSE_SCRIPT_URL", "ADSENSE_META", "GOOGLE_ADS_TXT_AUTHORITY"):
        assert dead not in src, dead
    # build_ads_txt 는 CI 산출물 검사(deploy-pages.yml)가 dist/ads.txt 존재를 요구하므로 보류(주석 전용)로만 유지한다.
    assert "def build_ads_txt" in src and "무광고 클린 모드 · 보류" in src
    assert "google.com, {publisher}" not in src and "google.com, pub-" not in src
    assert "def check_no_adsense_clean_mode" in (SCRIPTS / "check_build.py").read_text(encoding="utf-8")


def test_fresh_dist_has_zero_adsense_except_lol():
    pages = _dist_html()
    non_lol = [p for p in pages if p.relative_to(DIST).as_posix() != "lol/index.html"]
    bad = []
    for p in non_lol:
        text = p.read_text(encoding="utf-8")
        toks = _tokens(text)
        if toks:
            bad.append((p.relative_to(DIST).as_posix(), toks))
    assert not bad, f"fresh dist 애드센스 잔존: {bad[:5]}"
    # 외부 요청을 만드는 애드센스 호스트/스크립트 삽입 태그도 0
    for p in non_lol:
        text = p.read_text(encoding="utf-8")
        assert "googlesyndication" not in text and "doubleclick.net" not in text, p
        assert not re.search(r"<script\b[^>]*\bsrc=[\"'][^\"']*(googlesyndication|adsbygoogle)", text), p
    # 유예: lol 은 251-B 전까지 존재(파일은 그대로, 광고 잔존은 허용)
    assert (DIST / "lol/index.html").exists()


def test_fresh_dist_ads_txt_is_deferred_comment_only():
    # CI(deploy-pages.yml)가 dist/ads.txt 존재를 요구하므로(워크플로 무수정) 보류 주석만 있는 파일을 유지한다.
    ads_txt = DIST / "ads.txt"
    assert ads_txt.exists() and ads_txt.stat().st_size > 0, "보류 ads.txt 가 없습니다"
    body = ads_txt.read_text(encoding="utf-8")
    assert "보류" in body and "255-A" in body
    assert not re.search(r"^\s*google\.com\s*,", body, re.M), body
    assert not re.search(r"pub-\d{16}", body) and "ca-pub-" not in body, body


def test_check_build_clean_mode_gate_detects_adsense():
    cb = _load_check_build()
    old_dist, old_errors = cb.DIST, cb.errors

    def gate() -> list[str]:
        cb._text_cache.clear()  # check_build.read() 캐시 — 같은 경로를 다시 쓰므로 비운다
        cb.errors = []
        cb.check_no_adsense_clean_mode()
        return list(cb.errors)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "index.html").write_text("<html><head></head><body>ok</body></html>", encoding="utf-8")
            (d / "ads.txt").write_text("# TIERQ — ads.txt (255-A 보류)\n", encoding="utf-8")
            (d / "lol").mkdir()
            (d / "lol/index.html").write_text(
                "<meta name=\"google-adsense-account\" content=\"ca-pub-1\">", encoding="utf-8")
            cb.DIST = d
            assert gate() == [], cb.errors  # lol 유예 + 깨끗한 페이지 + 보류 ads.txt → 오류 0

            (d / "ko").mkdir()
            (d / "ko/index.html").write_text(
                "<script src=\"https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js\"></script>",
                encoding="utf-8")
            errs = gate()
            assert any("255-A" in e and "ko/index.html" in e for e in errs), errs

            (d / "ko/index.html").write_text("<html><body>ok</body></html>", encoding="utf-8")
            (d / "ads.txt").write_text("google.com, pub-1, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
            errs = gate()
            assert any("ads.txt" in e for e in errs), errs

            (d / "ads.txt").write_text("# TIERQ — ads.txt (255-A 보류)\n", encoding="utf-8")
            assert gate() == [], cb.errors
            (d / "ads.txt").unlink()
            errs = gate()
            assert any("ads.txt" in e for e in errs), errs
    finally:
        cb.DIST, cb.errors = old_dist, old_errors


def test_tft_h1_is_19_2b():
    src = TFT_PAGE.read_text(encoding="utf-8")
    h1 = re.search(r"<h1>(.*?)</h1>", src, re.S)
    assert h1 is not None
    plain = re.sub(r"<[^>]+>", "", h1.group(1)).strip()
    assert plain == "롤토체스 19.2b 메타 덱 티어표", plain
    # 옛 H1 문자열은 h1 안에만 있지 않으면 된다(제목·설명 메타의 19.2 표기는 유지).
    assert "<em>19.2 메타 덱 티어표</em>" not in src
    # dist 에도 반영
    if DIST.is_dir():
        dist_tft = (DIST / "tft/index.html").read_text(encoding="utf-8")
        dh1 = re.search(r"<h1>(.*?)</h1>", dist_tft, re.S)
        assert dh1 and re.sub(r"<[^>]+>", "", dh1.group(1)).strip() == "롤토체스 19.2b 메타 덱 티어표"


def test_deferral_doc_has_reason_restore_and_lol_note():
    text = DOC.read_text(encoding="utf-8")
    assert "독립 도메인" in text and "1,000" in text
    assert "1분 복구" in text or "복구 절차" in text
    assert "lol/index.html" in text and "251-B" in text
    assert "ads.txt" in text
    # 문서가 제거 위치를 실제로 담고 있는지(대표 파일명)
    for needle in ("config.json", "site/templates/base.html", "site/templates/coupon-page.html",
                   "scripts/build.py", "scripts/check_build.py", "scripts/coupon_pages.py"):
        assert needle in text, needle


def test_lol_extra_hub_is_untouched_by_255a():
    # 251-B 독점 파일 — 255-A 는 손대지 않았다(광고 2줄 그대로).
    text = LOL_PAGE.read_text(encoding="utf-8")
    assert "google-adsense-account" in text and "pagead2.googlesyndication.com" in text


def main() -> int:
    tests = [
        test_source_has_no_adsense_tokens,
        test_config_adsense_is_deferred,
        test_build_py_adsense_code_removed,
        test_fresh_dist_has_zero_adsense_except_lol,
        test_fresh_dist_ads_txt_is_deferred_comment_only,
        test_check_build_clean_mode_gate_detects_adsense,
        test_tft_h1_is_19_2b,
        test_deferral_doc_has_reason_restore_and_lol_note,
        test_lol_extra_hub_is_untouched_by_255a,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n[255-A] {len(tests) - failed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
