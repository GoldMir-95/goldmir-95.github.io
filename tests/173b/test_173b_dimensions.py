"""173-B 비PII 분석 차원(device_class·game_slug) 배선 회귀 테스트.

실행: python3 -m pytest tests/173b/ -q
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHROME = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")


class DimensionWiringTest(unittest.TestCase):
    def test_safe_keys_and_enum_validation(self):
        self.assertIn("device_class: 1, game_slug: 1", CHROME)
        self.assertIn('DEVICE_CLASSES = { mobile: 1, tablet: 1, desktop: 1, unknown: 1 }', CHROME)
        # game_slug 는 slug 형태만 통과
        self.assertIn(r"/^[a-z0-9][a-z0-9-]*$/", CHROME)

    def test_viewport_bucket_only_no_ua(self):
        self.assertIn("window.innerWidth", CHROME)
        self.assertIn('w < 768 ? "mobile" : w < 1200 ? "tablet" : "desktop"', CHROME)
        # 차원 수집에 UA·해상도 원문을 쓰지 않는다
        seg = CHROME.split("173-B 비PII 분석 차원")[1].split("한 건 기록")[0]
        for banned in ("userAgent", "screen.width", "devicePixelRatio", "platform"):
            self.assertNotIn(banned, seg)

    def test_injected_into_every_record_and_consent_pageview(self):
        self.assertIn("if (!params.device_class) params.device_class = deviceClass();", CHROME)
        self.assertIn("if (!params.game_slug) params.game_slug = gameSlug();", CHROME)
        self.assertIn("device_class: deviceClass(),", CHROME)  # onConsentGranted 보정 전송
        self.assertIn("game_slug: gameSlug(),", CHROME)

    def test_consent_gate_unchanged(self):
        # 동의·호스트 게이트는 그대로 — 차원 추가가 전송 조건을 넓히지 않는다
        self.assertIn("analyticsConsentGranted() && !window.__NEXA_ANALYTICS_REVOKED__", CHROME)
        self.assertIn('ls.getItem(CONSENT_KEY) === "granted"', CHROME)
        self.assertIn("ga4HostAllowed()", CHROME)


if __name__ == "__main__":
    unittest.main()
