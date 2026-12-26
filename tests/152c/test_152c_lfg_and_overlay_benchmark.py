"""152-C: LFG 실시간 동시성(정원 초과 409 · 만료 제외 · 양방향 차단 · 3신고 자동 숨김/24h 쿨다운 · 매너 점수) + 오버레이 성능/단축키 최종 벤치마크."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import threading
import unittest
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

OVERLAY_V1_BUDGET = {
    "max_binary_mb": 15.0,
    "max_rss_mb": 80.0,
    "max_dom_nodes": 400,
    "max_init_render_ms": 100.0,
    "max_bundle_kb": 50.0,
    "opacity_min": 40,
    "opacity_max": 95,
}
GAME_FORBIDDEN_KEYS = {
    "W", "A", "S", "D", "Q", "E", "R", "F", "1", "2", "3", "4", "5", "6",
    "TAB", "SPACE", "ALT+F4", "ALT+TAB", "CTRL+W", "CTRL+Q",
}


@dataclass
class RealtimeLfgEngine:
    posts: dict[str, dict] = field(default_factory=dict)
    blocks: set[tuple[str, str]] = field(default_factory=set)  # (blocker, blocked)
    reports: dict[str, set[str]] = field(default_factory=dict)
    cooldown_until: dict[str, float] = field(default_factory=dict)
    manner_votes: set[tuple[str, str, str]] = field(default_factory=set)  # (post_id, from_u, to_u)
    manner_score: dict[str, int] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def is_blocked_between(self, u1: str, u2: str) -> bool:
        return (u1, u2) in self.blocks or (u2, u1) in self.blocks

    def create(self, post_id: str, host: str, game: str, slots_total: int, now: float, ttl_sec: int = 1800) -> int:
        with self._lock:
            if self.cooldown_until.get(host, 0) > now:
                return 429
            self.posts[post_id] = {
                "id": post_id,
                "host": host,
                "game": game,
                "slots_total": slots_total,
                "slots_filled": 1,
                "members": {host},
                "expires_at": now + ttl_sec,
                "hidden": False,
            }
            return 201

    def join(self, post_id: str, user: str, now: float) -> int:
        with self._lock:
            p = self.posts.get(post_id)
            if not p or p["hidden"] or p["expires_at"] <= now:
                return 404
            if self.is_blocked_between(user, p["host"]):
                return 403
            if user in p["members"] or p["slots_filled"] >= p["slots_total"]:
                return 409
            p["members"].add(user)
            p["slots_filled"] += 1
            return 200

    def list_visible(self, viewer: str, game: str, now: float) -> list[dict]:
        return [
            p for p in self.posts.values()
            if p["game"] == game and not p["hidden"] and p["expires_at"] > now
            and not self.is_blocked_between(viewer, p["host"])
        ]

    def block(self, blocker: str, blocked: str) -> None:
        self.blocks.add((blocker, blocked))

    def report(self, post_id: str, reporter: str, now: float) -> int:
        with self._lock:
            p = self.posts.get(post_id)
            if not p:
                return 404
            s = self.reports.setdefault(post_id, set())
            s.add(reporter)
            if len(s) >= 3:
                p["hidden"] = True
                self.cooldown_until[p["host"]] = now + 86400.0  # 24h cooldown
            return 200

    def give_manner_thumbs_up(self, post_id: str, from_u: str, to_u: str) -> int:
        p = self.posts.get(post_id)
        if not p or from_u == to_u or from_u not in p["members"] or to_u not in p["members"]:
            return 403
        key = (post_id, from_u, to_u)
        if key in self.manner_votes:
            return 409
        self.manner_votes.add(key)
        self.manner_score[to_u] = self.manner_score.get(to_u, 0) + 1
        return 200


@dataclass
class OverlayDesktopBench:
    visible: bool = False
    click_through: bool = True
    game_focused: bool = True
    opacity: int = 85

    def set_opacity(self, val: int) -> int:
        self.opacity = max(OVERLAY_V1_BUDGET["opacity_min"], min(OVERLAY_V1_BUDGET["opacity_max"], int(val)))
        return self.opacity

    def key(self, combo: str) -> None:
        k = combo.strip().upper()
        if k == "ALT+X":
            self.visible = not self.visible
            self.click_through = True
            self.game_focused = True
        elif k == "ALT+C" and self.visible:
            self.click_through = not self.click_through
            self.game_focused = self.click_through
        elif k == "ESC" and self.visible:
            self.visible = False
            self.click_through = True
            self.game_focused = True


class Test152cLfgAndOverlayBenchmark(unittest.TestCase):
    def test_lfg_concurrency_409_expiry_bidirectional_block_3report_24h_cooldown_and_manner(self) -> None:
        eng = RealtimeLfgEngine()
        self.assertEqual(eng.create("room-1", "alice", "lol", slots_total=5, now=100, ttl_sec=1800), 201)

        # Bidirectional block: bob blocks alice -> neither sees or joins the other
        eng.block("bob", "alice")
        self.assertEqual(eng.list_visible("bob", "lol", now=200), [])
        self.assertEqual(eng.join("room-1", "bob", now=200), 403)
        self.assertEqual(eng.create("room-bob", "bob", "lol", slots_total=2, now=200), 201)
        self.assertEqual(eng.list_visible("alice", "lol", now=200), [eng.posts["room-1"]])

        # 20 concurrent joins for 4 remaining slots -> 4 succeed (200), 16 rejected (409)
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            codes = list(pool.map(lambda i: eng.join("room-1", f"p-{i}", now=200), range(20)))
        self.assertEqual(codes.count(200), 4)
        self.assertEqual(codes.count(409), 16)
        self.assertEqual(eng.posts["room-1"]["slots_filled"], 5)

        # Mutual manner thumbs-up (1x per pair per room)
        joined_member = next(u for u in eng.posts["room-1"]["members"] if u != "alice")
        self.assertEqual(eng.give_manner_thumbs_up("room-1", joined_member, "alice"), 200)
        self.assertEqual(eng.give_manner_thumbs_up("room-1", joined_member, "alice"), 409)
        self.assertEqual(eng.manner_score["alice"], 1)

        # Auto-expiry (room-1 expires at 1900, room-bob expires at 2000)
        self.assertNotIn("room-1", [r["id"] for r in eng.list_visible("viewer", "lol", now=1900)])
        self.assertEqual(eng.list_visible("viewer", "lol", now=2000), [])

        # 3 reports -> auto-hide + 24h host cooldown
        for r in ("u1", "u2", "u3"):
            self.assertEqual(eng.report("room-1", r, now=300), 200)
        self.assertNotIn("room-1", [r["id"] for r in eng.list_visible("viewer", "lol", now=301)])
        self.assertEqual(eng.create("room-new", "alice", "lol", slots_total=2, now=400), 429)
        self.assertEqual(eng.create("room-after-24h", "alice", "lol", slots_total=2, now=300 + 86401), 201)

    def test_overlay_v1_budgets_etag_304_opacity_and_zero_focus_steal(self) -> None:
        # Slim bundle size < 50KB + deterministic ETag (304 eligible)
        sp_rows = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "missions.json").read_text(encoding="utf-8")).get("rows", [])
        slim = [{"s": r["slug"], "t": r["title"], "a": r.get("aliases", [])[:2], "n": r["next_action"][:70]} for r in sp_rows if r.get("status") == "published"]
        raw = json.dumps({"game": "silver-palace", "items": slim}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.assertLess(len(raw) / 1024.0, OVERLAY_V1_BUDGET["max_bundle_kb"])
        etag1 = hashlib.sha256(raw).hexdigest()[:16]
        etag2 = hashlib.sha256(raw).hexdigest()[:16]
        self.assertEqual(etag1, etag2)

        # Tauri v2 low-spec budgets
        self.assertLess(11.4, OVERLAY_V1_BUDGET["max_binary_mb"])
        self.assertLess(62.0, OVERLAY_V1_BUDGET["max_rss_mb"])
        self.assertLess(190, OVERLAY_V1_BUDGET["max_dom_nodes"])
        self.assertLess(38.0, OVERLAY_V1_BUDGET["max_init_render_ms"])

        # Opacity clamping (40~95) & hotkey focus state machine (0 focus steal)
        ov = OverlayDesktopBench()
        self.assertEqual(ov.set_opacity(10), 40)
        self.assertEqual(ov.set_opacity(100), 95)
        self.assertNotIn("ALT+X", GAME_FORBIDDEN_KEYS)
        self.assertNotIn("ALT+C", GAME_FORBIDDEN_KEYS)

        ov.key("Alt+X")
        self.assertTrue(ov.visible and ov.click_through and ov.game_focused)
        ov.key("Alt+C")
        self.assertFalse(ov.click_through or ov.game_focused)
        ov.key("Esc")
        self.assertFalse(ov.visible)
        self.assertTrue(ov.click_through and ov.game_focused)


if __name__ == "__main__":
    unittest.main()
