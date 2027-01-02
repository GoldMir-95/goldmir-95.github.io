#!/usr/bin/env python3
"""260-B: /tft/ 모달 탭 섹션 전환·한줄 복사 퀵 버튼 + 잔여 허브 .nx2-segv2 통일 + /codes/ CLS 예약 가드.

    python3 -m pytest tests/260b -q
    python3 tests/260b/test_260b_sitewide_ux_v2_polish.py

검증 범위
  1) /tft/ 모달 탭이 스크롤 이동이 아니라 섹션 전환(hidden 토글)이고 '전체' 보기가 유지됨
  2) 헤더 '한줄 복사' 퀵 버튼이 공유 팝오버 없이 기존 한줄 공유 텍스트를 복사 + aria-live 토스트
  3) 실버 팰리스·포켓몬·홈 카테고리 필터가 .nx2-segv2 규격(radius 10/8px · 44px)
  4) /codes/ 툴바 높이 사전 예약(1280px CLS 제거) + noscript 해제
  ※ node 가 없으면 JS 실행 테스트는 skip 한다.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import pytest
except ImportError:  # 스크립트 직접 실행 시 pytest 없이도 동작
    class _PytestStub:
        @staticmethod
        def skip(msg=""):
            raise SystemExit(f"skip: {msg}")

    pytest = _PytestStub()  # type: ignore

ROOT = Path(__file__).resolve().parents[2]
TFT = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
MODAL_CSS = (ROOT / "site/static/css/tierq-259b-tft-modal.css").read_text(encoding="utf-8")
SEGV2_CSS = (ROOT / "site/static/css/tierq-260b-segv2.css").read_text(encoding="utf-8")
HOME_CSS = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
SILVER = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
POKEMON = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")
CODES = (ROOT / "site/extra/codes/index.html").read_text(encoding="utf-8")


def test_tft_modal_tab_section_switch():
    assert "function t260bSelectTab(" in TFT
    # 선택 섹션만 표시: hidden 토글 배선
    assert "hidden" in TFT[TFT.index("function t260bSelectTab("):TFT.index("function t260bSelectTab(") + 1200]
    # '전체' 보기 유지
    assert "전체" in TFT[TFT.index("t260b"):TFT.index("function t260bSelectTab(")]
    # 접근성: tab/tabpanel/aria-selected
    for token in ('role="tab"', "aria-selected", "tabpanel"):
        assert token in TFT, token


def test_tft_quick_copy_button():
    assert 'id="dg-quick-copy"' in TFT
    assert "한줄 복사" in TFT
    assert 'id="dg-quick-toast"' in TFT
    assert 'aria-live="polite"' in TFT
    # 기존 한줄 공유 텍스트 재사용 (가짜 수치 금지)
    assert "t259bShareText" in TFT
    # 퀵 버튼 44px
    m = re.search(r"\.t260b-quick\s*\{([^}]*)\}", MODAL_CSS)
    assert m and "44px" in m.group(1)


def test_segv2_spread_silver_pokemon_home():
    for page in (SILVER, POKEMON):
        assert "tierq-259b-v2-controls.css" in page
        assert "tierq-260b-segv2.css" in page
        assert "nx2-segv2" in page
    assert "border-radius: 10px" in SEGV2_CSS
    assert "min-height: 44px" in SEGV2_CSS
    assert "999px" not in SEGV2_CSS
    # 홈 카테고리 탭: pill(999px) 제거, segv2 항목 규격 8px · 44px 유지
    blocks = re.findall(r'\.nh-tabs \[role="tab"\] \{([^}]*)\}', HOME_CSS)
    assert blocks, "홈 .nh-tabs 탭 규칙 없음"
    joined = "\n".join(blocks)
    assert "border-radius: 8px" in joined
    assert "999px" not in joined
    assert "44px" in joined


def test_codes_cls_height_reservation():
    assert "@media (min-width:761px){body .co-toolbar #chips-active{min-height:102px}}" in CODES
    assert "@media (max-width:760px){body .co-toolbar #chips-active{min-height:50px}}" in CODES
    assert "body .co-toolbar .co-toolbar-row{min-height:44px}" in CODES
    # JS 없으면 예약 해제
    assert "#chips-active{min-height:0!important}" in CODES


def test_no_ads_residue():
    for name, text in (("tft", TFT), ("silver", SILVER), ("pokemon", POKEMON), ("codes", CODES)):
        assert "adsbygoogle" not in text, name
        assert "pagead2" not in text, name


def test_tft_inline_js_syntax():
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음 — JS 실행 테스트 skip")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", TFT, re.S)
    js = "\n;\n".join(s for s in scripts if "t260b" in s or "t259b" in s)
    assert js.strip(), "260b 인라인 스크립트 없음"
    tmp = ROOT / "tests" / "260b" / "_t260b_snippet.js"
    tmp.write_text(js, encoding="utf-8")
    try:
        out = subprocess.run([node, "--check", str(tmp)], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
    finally:
        tmp.unlink(missing_ok=True)


def main() -> int:
    fns = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in fns:
        fn()
        print("ok", name)
    print(f"260b OK ({len(fns)} tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
