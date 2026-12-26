"""144-C: UGC 보안(XSS/PII/금칙어) · 120자 제한 · ugc_enabled_games 미통과 게임 403 차단 · 중복 추천 409 · 429 레이트 리밋 E2E."""
from __future__ import annotations

import html
import re
import unittest
from dataclasses import dataclass, field

BANNED_RE = re.compile(r"(?i)(?:핵\s*판매|불법\s*대리|카톡\s*문의|도박\s*사이트)")
PII_RE = re.compile(r"(?i)(?:[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}|https?://|\d{6}[\s-]?[1-8]\d{6})")


@dataclass
class Phase1KpiGate:
    min_first_search_browsers: int = 200
    min_retention_14d_pct: float = 15.0

    def enabled_games(self, cohorts: dict[str, tuple[int, float]]) -> set[str]:
        return {
            g for g, (browsers, ret_pct) in cohorts.items()
            if browsers >= self.min_first_search_browsers and ret_pct >= self.min_retention_14d_pct
        }


@dataclass
class MinimalTipsApi:
    ugc_enabled_games: set[str]
    max_tips_per_min: int = 5
    max_votes_per_min: int = 20
    tips: dict[str, dict] = field(default_factory=dict)
    votes: set[tuple[str, str]] = field(default_factory=set)
    _tip_win: dict[str, list[float]] = field(default_factory=dict)
    _vote_win: dict[str, list[float]] = field(default_factory=dict)

    def _rate_ok(self, win: dict[str, list[float]], actor: str, now: float, limit: int) -> bool:
        recent = [t for t in win.get(actor, []) if now - t < 60.0]
        if len(recent) >= limit:
            win[actor] = recent
            return False
        recent.append(now)
        win[actor] = recent
        return True

    def post_tip(self, actor: str, game: str, mission: str, body: str, now: float) -> tuple[int, dict]:
        if game not in self.ugc_enabled_games:
            return 403, {"error": "ugc_not_enabled_for_game"}
        if not self._rate_ok(self._tip_win, actor, now, self.max_tips_per_min):
            return 429, {"error": "rate_limited", "retry_after": 60}
        raw = str(body or "").strip()
        if not raw or len(raw) > 120:
            return 400, {"error": "invalid_length_max_120"}
        if PII_RE.search(raw) or BANNED_RE.search(raw):
            return 400, {"error": "blocked_content"}
        tid = f"{game}:{mission}:{len(self.tips) + 1}"
        row = {"id": tid, "game_slug": game, "mission_slug": mission, "body": html.escape(raw, quote=True), "helpful_count": 0}
        self.tips[tid] = row
        return 201, row

    def post_helpful(self, actor: str, tip_id: str, now: float) -> tuple[int, dict]:
        if not self._rate_ok(self._vote_win, actor, now, self.max_votes_per_min):
            return 429, {"error": "rate_limited", "retry_after": 60}
        tip = self.tips.get(tip_id)
        if not tip:
            return 404, {"error": "not_found"}
        if tip["game_slug"] not in self.ugc_enabled_games:
            return 403, {"error": "ugc_not_enabled_for_game"}
        key = (actor, tip_id)
        if key in self.votes:
            return 409, {"error": "duplicate_vote", "helpful_count": tip["helpful_count"]}
        self.votes.add(key)
        tip["helpful_count"] += 1
        return 200, {"helpful_count": tip["helpful_count"], "aria_pressed": "true"}

    def should_render_ui(self, game: str) -> bool:
        return game in self.ugc_enabled_games


class Test144cUgcSecurityE2E(unittest.TestCase):
    def test_kpi_gate_enables_only_qualified_games_and_blocks_others_with_403(self) -> None:
        gate = Phase1KpiGate()
        enabled = gate.enabled_games({
            "silver-palace": (240, 18.5),
            "tft": (199, 22.0),  # browsers < 200 -> fail
            "lol": (310, 14.9),  # retention < 15% -> fail
        })
        self.assertEqual(enabled, {"silver-palace"})
        api = MinimalTipsApi(ugc_enabled_games=enabled)
        self.assertTrue(api.should_render_ui("silver-palace"))
        self.assertFalse(api.should_render_ui("tft"))
        self.assertEqual(api.post_tip("u1", "tft", "m1", "8렙 리롤 팁", now=1.0)[0], 403)
        self.assertEqual(api.post_tip("u1", "lol", "m1", "증강 팁", now=1.0)[0], 403)

    def test_full_e2e_tip_vote_duplicate_block_xss_pii_120_limit_and_429(self) -> None:
        api = MinimalTipsApi(ugc_enabled_games={"silver-palace"}, max_tips_per_min=3, max_votes_per_min=5)
        # 121 chars rejected
        self.assertEqual(api.post_tip("u1", "silver-palace", "safe", "가" * 121, now=1.0)[0], 400)
        # XSS escaped
        st, tip = api.post_tip("u1", "silver-palace", "safe", '<script>alert(1)</script>2층 메모 확인', now=2.0)
        self.assertEqual(st, 201)
        self.assertNotIn("<script>", tip["body"])
        self.assertIn("&lt;script&gt;", tip["body"])
        # Helpful vote & duplicate block
        self.assertEqual(api.post_helpful("u2", tip["id"], now=3.0), (200, {"helpful_count": 1, "aria_pressed": "true"}))
        self.assertEqual(api.post_helpful("u2", tip["id"], now=4.0)[0], 409)
        # PII & banned words rejected
        for i, bad in enumerate(("user@naver.com", "010-1234-5678", "https://evil.com", "900101-1234567", "핵 판매 합니다")):
            self.assertEqual(api.post_tip(f"u-bad-{i}", "silver-palace", "safe", bad, now=5.0)[0], 400)
        # Rate limit 429
        for k in range(3):
            self.assertEqual(api.post_tip("u-rate", "silver-palace", "safe", f"팁{k}", now=10.0 + k)[0], 201)
        self.assertEqual(api.post_tip("u-rate", "silver-palace", "safe", "도배4", now=14.0)[0], 429)


if __name__ == "__main__":
    unittest.main()
