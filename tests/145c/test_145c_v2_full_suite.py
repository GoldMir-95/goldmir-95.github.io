"""145-C: 종합 플랫폼 v2 풀 스위트 — LFG 등록·필터·정원 초과 방지·만료 청소·신고 숨김 · 프로필 동기화 · 보안/부하."""
from __future__ import annotations

import concurrent.futures
import re
import threading
import unittest
from dataclasses import dataclass, field

PII_RE = re.compile(r"(?i)(?:[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}|https?://|\d{3,4}-\d{2,4}-\d{4,6})")


@dataclass
class PlatformV2Service:
    posts: dict[str, dict] = field(default_factory=dict)
    reports: dict[str, set[str]] = field(default_factory=dict)
    profiles: dict[str, dict] = field(default_factory=dict)
    auto_hide_threshold: int = 3
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def create_lfg(
        self,
        *,
        post_id: str,
        host_id: str,
        game_slug: str,
        server_region: str,
        purpose_tag: str,
        mic_required: bool,
        slots_total: int,
        contact_handle: str,
        now: float,
        ttl_sec: int = 3600,
    ) -> tuple[int, dict]:
        if not (2 <= slots_total <= 8) or not (1800 <= ttl_sec <= 7200):
            return 400, {"error": "invalid_slots_or_ttl"}
        if PII_RE.search(contact_handle or ""):
            return 400, {"error": "pii_blocked"}
        row = {
            "id": post_id,
            "host_id": host_id,
            "game_slug": game_slug,
            "server_region": server_region,
            "purpose_tag": purpose_tag,
            "mic_required": bool(mic_required),
            "slots_total": slots_total,
            "slots_filled": 1,
            "members": {host_id},
            "contact_handle": contact_handle[:40],
            "expires_at": now + ttl_sec,
            "hidden": False,
        }
        with self._lock:
            self.posts[post_id] = row
        return 201, row

    def join_lfg(self, post_id: str, user_id: str, now: float) -> int:
        with self._lock:
            p = self.posts.get(post_id)
            if not p or p["hidden"] or p["expires_at"] <= now:
                return 404
            if user_id in p["members"]:
                return 409
            if p["slots_filled"] >= p["slots_total"]:
                return 409  # prevent concurrent over-capacity
            p["members"].add(user_id)
            p["slots_filled"] += 1
            return 200

    def report_lfg(self, post_id: str, reporter_id: str) -> int:
        with self._lock:
            if post_id not in self.posts:
                return 404
            s = self.reports.setdefault(post_id, set())
            s.add(reporter_id)
            if len(s) >= self.auto_hide_threshold:
                self.posts[post_id]["hidden"] = True
            return 200

    def query_lfg(self, game_slug: str, now: float, *, purpose_tag: str | None = None, mic_required: bool | None = None) -> list[dict]:
        out = []
        for p in self.posts.values():
            if p["game_slug"] != game_slug or p["hidden"] or p["expires_at"] <= now:
                continue
            if purpose_tag is not None and p["purpose_tag"] != purpose_tag:
                continue
            if mic_required is not None and p["mic_required"] != mic_required:
                continue
            out.append(p)
        return out

    def sync_profile(self, user_id: str, pinned_games: list[str], routine_done: list[str]) -> dict:
        doc = {
            "user_id": user_id,
            "pinned_games": list(dict.fromkeys(pinned_games))[:14],
            "routine_done": sorted(set(routine_done)),
        }
        self.profiles[user_id] = doc
        return doc


class Test145cV2FullSuite(unittest.TestCase):
    def test_lfg_register_filter_concurrent_slot_cap_expiry_and_report_hide(self) -> None:
        svc = PlatformV2Service()
        # PII contact blocked
        self.assertEqual(
            svc.create_lfg(
                post_id="bad", host_id="h0", game_slug="lol", server_region="KR",
                purpose_tag="증바람 파티", mic_required=False, slots_total=5,
                contact_handle="010-1234-5678", now=100,
            )[0],
            400,
        )
        st, _ = svc.create_lfg(
            post_id="p1", host_id="h1", game_slug="lol", server_region="KR",
            purpose_tag="증바람 파티", mic_required=False, slots_total=5,
            contact_handle="HideOnBush#KR1", now=100, ttl_sec=1800,
        )
        self.assertEqual(st, 201)

        # Filter checks
        self.assertEqual(len(svc.query_lfg("lol", now=200, purpose_tag="증바람 파티", mic_required=False)), 1)
        self.assertEqual(len(svc.query_lfg("lol", now=200, mic_required=True)), 0)

        # Concurrent join race: 20 users try to join 4 open slots -> exactly 4 succeed, slots_filled == 5
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            codes = list(pool.map(lambda i: svc.join_lfg("p1", f"u-{i}", now=200), range(20)))
        self.assertEqual(codes.count(200), 4)
        self.assertEqual(codes.count(409), 16)
        self.assertEqual(svc.posts["p1"]["slots_filled"], 5)

        # Expiry auto-cleans from query
        self.assertEqual(len(svc.query_lfg("lol", now=1900)), 0)

        # 3 reports auto-hide active room
        for rep in ("r1", "r2", "r3"):
            self.assertEqual(svc.report_lfg("p1", rep), 200)
        self.assertEqual(len(svc.query_lfg("lol", now=200)), 0)

    def test_cross_game_profile_sync_roundtrip(self) -> None:
        svc = PlatformV2Service()
        saved = svc.sync_profile("u1", ["silver-palace", "lol", "tft", "lol"], ["sp-daily", "genshin-resin"])
        self.assertEqual(saved["pinned_games"], ["silver-palace", "lol", "tft"])
        self.assertEqual(svc.profiles["u1"]["routine_done"], ["genshin-resin", "sp-daily"])


if __name__ == "__main__":
    unittest.main()
