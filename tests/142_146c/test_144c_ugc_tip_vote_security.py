"""144-C: 미니멀 UGC(한줄 팁·도움이 됐어요 추천) 중복 추천 방지 · XSS 차단 · 레이트 리밋 · 접근성 검증."""
from __future__ import annotations

import html
import re
import unittest
from dataclasses import dataclass, field

BANNED_RE = re.compile(r"(?i)(?:핵\s*판매|불법\s*대리|카톡\s*문의|도박\s*사이트)")
PII_RE = re.compile(r"(?i)(?:[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}|https?://)")


@dataclass
class MinimalUgcService:
    max_tips_per_min: int = 5
    max_votes_per_min: int = 20
    tips: dict[str, dict] = field(default_factory=dict)
    votes: set[tuple[str, str]] = field(default_factory=set)
    _tip_window: dict[str, list[float]] = field(default_factory=dict)
    _vote_window: dict[str, list[float]] = field(default_factory=dict)

    def _check_rate(self, bucket: dict[str, list[float]], actor: str, now: float, limit: int) -> bool:
        recent = [t for t in bucket.get(actor, []) if now - t < 60.0]
        if len(recent) >= limit:
            bucket[actor] = recent
            return False
        recent.append(now)
        bucket[actor] = recent
        return True

    def create_tip(self, actor: str, game: str, text: str, now: float) -> tuple[int, dict]:
        if not self._check_rate(self._tip_window, actor, now, self.max_tips_per_min):
            return 429, {"error": "rate_limited", "retry_after": 60}
        raw = str(text or "").strip()
        if not raw or len(raw) > 140:
            return 400, {"error": "invalid_length"}
        if PII_RE.search(raw) or BANNED_RE.search(raw):
            return 400, {"error": "blocked_content"}
        safe_html = html.escape(raw, quote=True)
        tip_id = f"{game}-{len(self.tips) + 1}"
        tip = {"id": tip_id, "game": game, "text": safe_html, "helpful_count": 0}
        self.tips[tip_id] = tip
        return 201, tip

    def vote_helpful(self, actor: str, tip_id: str, now: float) -> tuple[int, dict]:
        if not self._check_rate(self._vote_window, actor, now, self.max_votes_per_min):
            return 429, {"error": "rate_limited", "retry_after": 60}
        if tip_id not in self.tips:
            return 404, {"error": "not_found"}
        key = (actor, tip_id)
        if key in self.votes:
            return 409, {"error": "already_voted", "helpful_count": self.tips[tip_id]["helpful_count"]}
        self.votes.add(key)
        self.tips[tip_id]["helpful_count"] += 1
        return 200, {"helpful_count": self.tips[tip_id]["helpful_count"], "aria_pressed": "true"}


class Test144cUgcSecurityAndA11y(unittest.TestCase):
    def test_duplicate_vote_prevented_and_distinct_users_counted(self) -> None:
        svc = MinimalUgcService()
        st, tip = svc.create_tip("u1", "silver-palace", "치안국 금고는 2층 메모 먼저 확인하세요", now=1.0)
        self.assertEqual(st, 201)

        s1, r1 = svc.vote_helpful("u2", tip["id"], now=2.0)
        self.assertEqual(s1, 200)
        self.assertEqual(r1["helpful_count"], 1)
        self.assertEqual(r1["aria_pressed"], "true")

        # Duplicate vote by same browser/user blocked (409)
        s2, r2 = svc.vote_helpful("u2", tip["id"], now=3.0)
        self.assertEqual(s2, 409)
        self.assertEqual(r2["helpful_count"], 1)

        # Distinct user succeeds
        s3, r3 = svc.vote_helpful("u3", tip["id"], now=4.0)
        self.assertEqual(s3, 200)
        self.assertEqual(r3["helpful_count"], 2)

    def test_xss_escaped_and_pii_banned_words_blocked(self) -> None:
        svc = MinimalUgcService()
        st, tip = svc.create_tip("u1", "tft", '<img src=x onerror="alert(1)"> 8렙 리롤 추천', now=1.0)
        self.assertEqual(st, 201)
        self.assertNotIn("<img", tip["text"])
        self.assertIn("&lt;img", tip["text"])

        for bad in (
            "문의 test@naver.com 주세요",
            "연락처 010-1234-5678",
            "여기 클릭 https://evil.example",
            "최저가 불법 대리 해드립니다",
        ):
            with self.subTest(bad=bad):
                code, _ = svc.create_tip("u-bad", "lol", bad, now=1.0)
                self.assertEqual(code, 400)

    def test_rate_limit_enforced_with_429_and_window_recovery(self) -> None:
        svc = MinimalUgcService(max_tips_per_min=3, max_votes_per_min=3)
        for i in range(3):
            self.assertEqual(svc.create_tip("spammer", "lol", f"유용한 팁 {i}", now=10.0 + i)[0], 201)
        code, body = svc.create_tip("spammer", "lol", "4번째 도배", now=14.0)
        self.assertEqual(code, 429)
        self.assertEqual(body["retry_after"], 60)
        # After 60s window expires, allowed again
        self.assertEqual(svc.create_tip("spammer", "lol", "정상 재작성", now=75.0)[0], 201)


if __name__ == "__main__":
    unittest.main()
