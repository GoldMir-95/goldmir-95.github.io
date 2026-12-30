"""229-D CLS 수리 회귀: /maplestory/ 390 간헐 0.150103 + /calendar/ 1280 0.6107 · 390 0.8116 → 0.

실측(로컬 fresh dist, Playwright Chromium, 3.5s 대기, Profile A/B · CPU 6x 스로틀 포함):
  전   : /maplestory/ 390 0.150103(간헐, DIV.job-head·SECTION.prerender-summary)·1280 0.003539(KPI '–'→'15')
         /calendar/   1280 0.610715 · 390 0.811611 (#panel-list·.of-today·.cal-tools·.nx-rail·.of-dock)
  후   : 두 페이지 390/1280 × 5회(A/B) + 6x 스로틀 × 5~8회 전원 0

원인: 첫 페인트의 정적 스켈레톤(빈 필터·개수·직업행 / '불러오는 중…' 오늘 카드·빈 목록·빈 독)이
      하단 인라인 스크립트의 첫 렌더로 자라며 아래 요소를 밀었다.
수리: 첫 렌더 전까지 본문(·레일·독·헤더 유틸)을 visibility:hidden 으로 두고(boot 클래스),
      렌더가 끝난 같은 스크립트에서 boot 클래스를 떼어 최종 레이아웃을 한 번에 그린다.
      + 메이플: KPI 숫자 폭 2ch 예약, .prerender-summary content-visibility:visible(ARC 225-A 패턴).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAL = (ROOT / "site/extra/calendar/index.html").read_text(encoding="utf-8")
MAPLE = (ROOT / "site/extra/maplestory/index.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------ /calendar/
def test_calendar_boot_class_and_hide_rules():
    assert '<html lang="ko" data-theme="light" data-nxs-game="calendar" class="cal-boot">' in CAL
    assert "html.cal-boot .nx-layout, html.cal-boot .of-dock { visibility: hidden; }" in CAL
    assert "html.cal-boot .nx-utils { visibility: hidden; }" in CAL
    # 규칙은 <head> 안, 본문보다 먼저
    assert CAL.index("html.cal-boot .nx-layout") < CAL.index("<body>")


def test_calendar_boot_noscript_and_failsafe():
    assert ("<noscript><style>html.cal-boot .nx-layout,html.cal-boot .of-dock,"
            "html.cal-boot .nx-utils{visibility:visible!important}</style></noscript>") in CAL
    assert ("window.addEventListener('load',function(){"
            "document.documentElement.classList.remove('cal-boot');});") in CAL


def test_calendar_boot_removed_after_first_render():
    remove_at = CAL.index('document.documentElement.classList.remove("cal-boot");')
    for call in ("renderFilters();", "renderUpcoming();", "renderNext();",
                 "renderKpi();", "renderCalendar();", "initOneFlow();"):
        assert CAL.index(call) < remove_at, call
    assert CAL.index('window.setTab("list", true);') < remove_at
    # 렌더 전 제거(빈 화면 고착) 금지 — 제거는 단 한 곳
    assert CAL.count('classList.remove("cal-boot")') == 1


def test_calendar_existing_hooks_untouched():
    for s in ('id="panel-list"', 'id="of-top"', 'class="of-card of-today"',
              'id="of-dock"', 'id="next-chip"', "function renderOneFlow()"):
        assert s in CAL, s


# ------------------------------------------------------------------ /maplestory/
def test_maple_boot_class_and_hide_rules():
    assert '<html lang="ko" data-theme="light" data-nxs-game="maplestory" class="mp-boot">' in MAPLE
    assert "html.mp-boot #main, html.mp-boot .nx-rail { visibility: hidden; }" in MAPLE
    assert MAPLE.index("html.mp-boot #main") < MAPLE.index("<body>")


def test_maple_kpi_width_and_prerender_visibility():
    # '–' → '15' 폭 변화로 계열 KPI 가 8~12px 밀던 시프트 제거
    assert "#job-count-kpi { display: inline-block; min-width: 2ch; }" in MAPLE
    # ARC 225-A 와 동일: nexa-chrome.css(뒤 로드)의 content-visibility:auto 추정 높이 덮어쓰기
    assert ('html[data-nxs-game="maplestory"] .prerender-summary '
            "{ content-visibility: visible; contain-intrinsic-size: none; }") in MAPLE


def test_maple_boot_noscript_and_failsafe():
    assert ("<noscript><style>html.mp-boot #main,html.mp-boot .nx-rail"
            "{visibility:visible!important}</style></noscript>") in MAPLE
    assert ("window.addEventListener('load',function(){"
            "document.documentElement.classList.remove('mp-boot');});") in MAPLE


def test_maple_boot_removed_after_first_render():
    remove_at = MAPLE.index('document.documentElement.classList.remove("mp-boot");')
    for call in ("renderJobFilters();", "renderJobs();", "renderBossRows();",
                 "computeBoss();", "setTab('jobs', true);"):
        assert MAPLE.index(call) < remove_at, call
    assert MAPLE.count('classList.remove("mp-boot")') == 1


def test_maple_copy_and_hooks_untouched():
    for s in ("function copyBossSummary()", 'data-225b="boss-copy"',
              'id="job-filters"', 'id="job-count"', 'id="job-rows"', 'class="job-head"'):
        assert s in MAPLE, s
