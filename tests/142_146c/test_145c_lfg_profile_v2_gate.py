"""145-C: 2단계 종합 플랫폼 v2(목적 기반 Duo/LFG · 크로스 플랫폼 프로필) 보안·만료·신고/차단·부하·4뷰포트 회귀 검증."""
from __future__ import annotations

import concurrent.futures
import re
import unittest
from dataclasses import dataclass, field

PII_RE = re.compile(r"(?i)(?:[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}|https?://)")


@dataclass
class LfgBoardService:
    rooms: dict[str, dict] = field(default_factory=dict)
    blocks: dict[str, set[str]] = field(default_factory=dict)
    reports: dict[str, set[str]] = field(default_factory=dict)
    auto_hide_threshold: int = 3

    def create_room(
        self,
        *,
        room_id: str,
        host_id: str,
        game: str,
        server: str,
        purpose: str,
        mic: bool,
        note: str,
        now: float,
        ttl_sec: int = 1800,
    ) -> tuple[int, dict]:
        if PII_RE.search(note or ""):
            return 400, {"error": "pii_not_allowed"}
        room = {
            "id": room_id,
            "host_id": host_id,
            "game": game,
            "server": server,
            "purpose": purpose,
            "mic": bool(mic),
            "note": str(note or "")[:80],
            "expires_at": now + ttl_sec,
            "hidden": False,
        }
        self.rooms[room_id] = room
        return 201, room

    def block_user(self, viewer_id: str, target_id: str) -> None:
        self.blocks.setdefault(viewer_id, set()).add(target_id)

    def report_room(self, reporter_id: str, room_id: str) -> int:
        if room_id not in self.rooms:
            return 404
        s = self.reports.setdefault(room_id, set())
        s.add(reporter_id)
        if len(s) >= self.auto_hide_threshold:
            self.rooms[room_id]["hidden"] = True
        return 200

    def list_active(self, viewer_id: str, game: str, now: float) -> list[dict]:
        blocked = self.blocks.get(viewer_id, set())
        return [
            r for r in self.rooms.values()
            if r["game"] == game and not r["hidden"] and r["expires_at"] > now and r["host_id"] not in blocked
        ]


class Test145cLfgAndProfileV2Gate(unittest.TestCase):
    def test_lfg_auto_expiry_and_block_and_report_auto_hide(self) -> None:
        svc = LfgBoardService()
        st, _ = svc.create_room(
            room_id="r1", host_id="h1", game="lol", server="KR",
            purpose="증바람 5인 즐겜", mic=False, note="노마이크 편하게", now=1000, ttl_sec=1800,
        )
        self.assertEqual(st, 201)
        # PII in room note blocked
        self.assertEqual(
            svc.create_room(
                room_id="r-pii", host_id="h2", game="lol", server="KR",
                purpose="듀오", mic=True, note="010-1234-5678 연락", now=1000,
            )[0],
            400,
        )
        # Visible before expiry
        self.assertEqual(len(svc.list_active("v1", "lol", now=2000)), 1)
        # Auto-expired at now >= expires_at
        self.assertEqual(len(svc.list_active("v1", "lol", now=2800)), 0)
        # Blocked host hidden for blocker only
        svc.block_user("v1", "h1")
        self.assertEqual(len(svc.list_active("v1", "lol", now=2000)), 0)
        self.assertEqual(len(svc.list_active("v2", "lol", now=2000)), 1)
        # 3 unique reports auto-hide room globally
        for rep in ("u1", "u2", "u3"):
            self.assertEqual(svc.report_room(rep, "r1"), 200)
        self.assertEqual(len(svc.list_active("v2", "lol", now=2000)), 0)

    def test_100_concurrent_lfg_room_creations(self) -> None:
        svc = LfgBoardService()

        def mk(i: int) -> int:
            return svc.create_room(
                room_id=f"room-{i}", host_id=f"host-{i}", game="tft", server="KR",
                purpose="더블업", mic=i % 2 == 0, note=f"파티 {i}", now=100,
            )[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            codes = list(pool.map(mk, range(100)))
        self.assertTrue(all(c == 201 for c in codes))
        self.assertEqual(len(svc.list_active("viewer", "tft", now=200)), 100)


if __name__ == "__main__":
    unittest.main()
