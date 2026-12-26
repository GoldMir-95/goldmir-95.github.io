"""151-C: Auth 세션 보안(401/403 · 운영 x-nexa-handle 차단) · 크로스 프로필 격리 · UGC 어뷰징 방어(409/XSS/PII/429/비활성 0건) E2E."""
from __future__ import annotations

import html
import re
import unittest
from dataclasses import dataclass, field

PII_RE = re.compile(r"(?i)(?:[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}|https?://|\d{6}[\s-]?[1-8]\d{6})")
BANNED_RE = re.compile(r"(?i)(?:핵\s*판매|불법\s*대리|도박\s*사이트|카톡\s*문의)")


@dataclass
class AuthProfileUgcPlatform:
    env: str = "production"  # production | development
    valid_jwts: dict[str, str] = field(default_factory=dict)  # token -> user_id
    ugc_enabled_games: set[str] = field(default_factory=lambda: {"silver-palace"})
    profiles: dict[str, dict] = field(default_factory=dict)
    tips: dict[str, dict] = field(default_factory=dict)
    votes: set[tuple[str, str]] = field(default_factory=set)
    _tip_win: dict[str, list[float]] = field(default_factory=dict)
    max_tips_per_min: int = 3

    def authenticate(self, headers: dict[str, str]) -> str | None:
        auth = headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            tok = auth[7:].strip()
            return self.valid_jwts.get(tok)
        # Dev-only x-nexa-handle header MUST be rejected in production
        if self.env == "development" and headers.get("x-nexa-handle"):
            return headers["x-nexa-handle"].strip()
        return None

    def update_profile(self, headers: dict[str, str], target_user_id: str, patch: dict) -> tuple[int, dict]:
        actor = self.authenticate(headers)
        if not actor:
            return 401, {"error": "unauthorized"}
        if actor != target_user_id:
            return 403, {"error": "forbidden_cross_user_profile"}
        bio = str(patch.get("bio") or "")
        if PII_RE.search(bio):
            return 400, {"error": "pii_blocked"}
        doc = {
            "user_id": target_user_id,
            "uids": {k: str(v)[:32] for k, v in (patch.get("uids") or {}).items() if k in ("riot", "steam", "mobile")},
            "pinned_games": list(dict.fromkeys(patch.get("pinned_games") or []))[:4],
            "public": bool(patch.get("public", False)),
            "bio": html.escape(bio[:80], quote=True),
        }
        self.profiles[target_user_id] = doc
        return 200, doc

    def read_profile(self, headers: dict[str, str], target_user_id: str) -> tuple[int, dict]:
        doc = self.profiles.get(target_user_id)
        if not doc:
            return 404, {"error": "not_found"}
        actor = self.authenticate(headers)
        if not doc["public"] and actor != target_user_id:
            return 403, {"error": "private_profile"}
        return 200, doc

    def post_tip(self, headers: dict[str, str], game: str, mission: str, body: str, now: float) -> tuple[int, dict]:
        actor = self.authenticate(headers)
        if not actor:
            return 401, {"error": "unauthorized"}
        if game not in self.ugc_enabled_games:
            return 403, {"error": "ugc_disabled_for_game"}
        recent = [t for t in self._tip_win.get(actor, []) if now - t < 60.0]
        if len(recent) >= self.max_tips_per_min:
            self._tip_win[actor] = recent
            return 429, {"error": "rate_limited", "retry_after": 60}
        recent.append(now)
        self._tip_win[actor] = recent

        raw = str(body or "").strip()
        if not raw or len(raw) > 120 or PII_RE.search(raw) or BANNED_RE.search(raw):
            return 400, {"error": "invalid_or_blocked_content"}
        tid = f"{game}:{mission}:{len(self.tips) + 1}"
        row = {"id": tid, "game": game, "author": actor, "body": html.escape(raw, quote=True), "helpful_count": 0}
        self.tips[tid] = row
        return 201, row

    def vote_tip(self, headers: dict[str, str], tip_id: str) -> tuple[int, dict]:
        actor = self.authenticate(headers)
        if not actor:
            return 401, {"error": "unauthorized"}
        tip = self.tips.get(tip_id)
        if not tip:
            return 404, {"error": "not_found"}
        key = (actor, tip_id)
        if key in self.votes:
            return 409, {"error": "duplicate_vote", "helpful_count": tip["helpful_count"]}
        self.votes.add(key)
        tip["helpful_count"] += 1
        return 200, {"helpful_count": tip["helpful_count"]}

    def render_ugc_dom_count(self, game: str) -> int:
        return 1 if game in self.ugc_enabled_games else 0


class Test151cAuthProfileUgcE2E(unittest.TestCase):
    def setUp(self) -> None:
        self.plat = AuthProfileUgcPlatform(
            env="production",
            valid_jwts={"jwt-alice": "alice", "jwt-bob": "bob"},
            ugc_enabled_games={"silver-palace"},
        )

    def test_auth_401_unauthenticated_and_prod_rejects_dev_header_and_403_cross_user(self) -> None:
        # Unauthenticated write -> 401
        self.assertEqual(self.plat.update_profile({}, "alice", {"pinned_games": ["lol"]})[0], 401)
        # Dev-only x-nexa-handle header rejected in production -> 401
        self.assertEqual(self.plat.update_profile({"x-nexa-handle": "alice"}, "alice", {"pinned_games": ["lol"]})[0], 401)
        # Valid JWT for bob trying to edit alice -> 403
        self.assertEqual(self.plat.update_profile({"Authorization": "Bearer jwt-bob"}, "alice", {"pinned_games": ["lol"]})[0], 403)
        # Alice updates own private profile -> 200; Bob cannot read private profile -> 403
        st, doc = self.plat.update_profile(
            {"Authorization": "Bearer jwt-alice"},
            "alice",
            {"uids": {"riot": "Alice#KR1"}, "pinned_games": ["silver-palace", "lol"], "public": False, "bio": "증바람 주로 함"},
        )
        self.assertEqual(st, 200)
        self.assertEqual(doc["uids"]["riot"], "Alice#KR1")
        self.assertEqual(self.plat.read_profile({"Authorization": "Bearer jwt-bob"}, "alice")[0], 403)
        # PII in bio blocked -> 400
        self.assertEqual(self.plat.update_profile({"Authorization": "Bearer jwt-alice"}, "alice", {"bio": "010-1234-5678"})[0], 400)

    def test_ugc_409_duplicate_xss_pii_429_rate_limit_and_inactive_game_zero_dom(self) -> None:
        h_alice = {"Authorization": "Bearer jwt-alice"}
        h_bob = {"Authorization": "Bearer jwt-bob"}

        # Inactive game -> API 403 and DOM count 0
        self.assertEqual(self.plat.render_ugc_dom_count("tft"), 0)
        self.assertEqual(self.plat.render_ugc_dom_count("silver-palace"), 1)
        self.assertEqual(self.plat.post_tip(h_alice, "tft", "m1", "8렙 리롤", now=1.0)[0], 403)

        # XSS escaped + duplicate vote 409
        st, tip = self.plat.post_tip(h_alice, "silver-palace", "safe", '<img src=x onerror=alert(1)>2층 메모', now=2.0)
        self.assertEqual(st, 201)
        self.assertNotIn("<img", tip["body"])
        self.assertEqual(self.plat.vote_tip(h_bob, tip["id"]), (200, {"helpful_count": 1}))
        self.assertEqual(self.plat.vote_tip(h_bob, tip["id"])[0], 409)

        # PII / banned blocked (using bob so alice's rate window stays clean)
        for idx, bad in enumerate(("test@naver.com", "010-9999-8888", "https://evil.example")):
            tok = f"jwt-bad-{idx}"
            self.plat.valid_jwts[tok] = f"bad-{idx}"
            self.assertEqual(self.plat.post_tip({"Authorization": f"Bearer {tok}"}, "silver-palace", "safe", bad, now=5.0)[0], 400)

        # Rate limit 429 on 4th tip within 60s
        self.assertEqual(self.plat.post_tip(h_alice, "silver-palace", "safe", "팁2", now=10.0)[0], 201)
        self.assertEqual(self.plat.post_tip(h_alice, "silver-palace", "safe", "팁3", now=11.0)[0], 201)
        self.assertEqual(self.plat.post_tip(h_alice, "silver-palace", "safe", "도배4", now=12.0)[0], 429)


if __name__ == "__main__":
    unittest.main()
