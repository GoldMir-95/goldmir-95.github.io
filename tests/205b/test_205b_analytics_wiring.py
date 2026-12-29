"""205-B 프런트 실트래픽 배선 + TFT 서브탭 딥링크 정적 계약."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
chrome = (ROOT/"site/static/js/chrome.js").read_text(encoding="utf-8")
events = (ROOT/"nextjs-app/src/components/analytics-events.ts").read_text(encoding="utf-8")
beacon = (ROOT/"nextjs-app/src/components/AnalyticsBeacon.tsx").read_text(encoding="utf-8")
modal = (ROOT/"nextjs-app/src/components/GlobalSearchModal.tsx").read_text(encoding="utf-8")
toggle = (ROOT/"nextjs-app/src/components/AnalyticsOptOutToggle.tsx").read_text(encoding="utf-8")
tft = (ROOT/"site/extra/tft/index.html").read_text(encoding="utf-8")

def test_static_pageview_once_and_endpoint():
    assert "__NEXA_API_PV_SENT__" in chrome
    assert 'postEvent("pageview"' in chrome
    assert "goldmir-95-github-io.vercel.app" in chrome
    assert "keepalive: true" in chrome

def test_static_search_submit_only():
    assert 'postEvent("search"' in chrome
    # 입력(input) 핸들러는 API 전송을 직접 호출하지 않는다
    assert chrome.count('postEvent("search"') == 1
    assert "results: results >= 0 ? results : -1" in chrome  # 모름(-1)을 0건으로 오염시키지 않음

def test_optout_dnt_gpc_and_browser_id():
    for src in (chrome, events):
        assert "nexa:analytics:optout" in src
        assert "nexa:browser-id:v1" in src
        assert "globalPrivacyControl" in src
        assert "doNotTrack" in src

def test_nextjs_wiring_mounted():
    assert "AnalyticsBeacon" in toggle  # 푸터 토글 안에 실제 마운트
    assert "/api/events/pageview" in events
    assert "/api/events/search" in events
    assert "onSubmit" in modal and "sendSearchEvent" in modal
    assert "onChange" in modal and "sendSearchEvent(q" not in modal.split("onChange")[1].split(">")[0]

def test_tft_subtab_deeplink():
    assert "tab-decks" in tft or "decks" in tft
    assert "setSubTab" in tft
    assert "hashchange" in tft
