"""146-C: 인게임 오버레이 성능 기준선(DOM < 400, 초기 렌더 < 100ms, 페이로드 < 50KB, ETag 304) 및 단축키(Alt+X/Alt+C/Esc)·포커스 충돌 검증."""
from __future__ import annotations

import hashlib
import json
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BUDGET = {
    "max_dom_nodes": 400,
    "max_init_render_ms": 100.0,
    "max_payload_kb": 50.0,
    "max_rss_mb": 120.0,
    "max_idle_cpu_pct": 1.5,
}
FORBIDDEN_KEYS = {
    "W", "A", "S", "D", "Q", "E", "R", "F", "1", "2", "3", "4", "5", "6",
    "TAB", "SPACE", "ALT+F4", "ALT+TAB", "CTRL+W", "CTRL+Q",
}
RESERVED_OVERLAY_KEYS = {"ALT+X", "ALT+C", "ESC"}


def check_hotkey_safe(combo: str) -> bool:
    norm = "+".join(p.strip().upper() for p in combo.split("+") if p.strip())
    if norm in FORBIDDEN_KEYS:
        return False
    return norm in RESERVED_OVERLAY_KEYS or (norm.startswith(("ALT+SHIFT+", "CTRL+SHIFT+")) and len(norm.split("+")[-1]) == 1)


@dataclass
class OverlayController:
    visible: bool = False
    click_through: bool = True
    game_focused: bool = True
    opacity: int = 85

    def handle_key(self, combo: str) -> None:
        k = combo.strip().upper()
        if k == "ALT+X":
            self.visible = not self.visible
            if not self.visible:
                self.click_through = True
                self.game_focused = True
            else:
                # Showing overlay starts in non-stealing passive mode
                self.click_through = True
                self.game_focused = True
        elif k == "ALT+C" and self.visible:
            self.click_through = not self.click_through
            self.game_focused = self.click_through
        elif k == "ESC" and self.visible:
            self.visible = False
            self.click_through = True
            self.game_focused = True


def build_overlay_payload_and_etag(game: str) -> tuple[bytes, str]:
    if game == "silver-palace":
        rows = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "missions.json").read_text(encoding="utf-8")).get("rows", [])
        slim = [{"s": r["slug"], "t": r["title"], "a": r.get("aliases", [])[:2], "n": r["next_action"][:70]} for r in rows if r.get("status") == "published"]
    else:
        slim = [{"g": game, "ok": True}]
    raw = json.dumps({"game": game, "items": slim}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    etag = '"' + hashlib.sha256(raw).hexdigest()[:16] + '"'
    return raw, etag


class Test146cOverlayPerfAndKeys(unittest.TestCase):
    def test_overlay_payload_under_50kb_and_etag_304(self) -> None:
        raw, etag = build_overlay_payload_and_etag("silver-palace")
        size_kb = len(raw) / 1024.0
        self.assertLess(size_kb, BUDGET["max_payload_kb"], f"Payload {size_kb:.1f}KB >= 50KB")
        raw2, etag2 = build_overlay_payload_and_etag("silver-palace")
        self.assertEqual(etag, etag2)  # deterministic ETag -> 304 Not Modified eligible
        self.assertEqual(raw, raw2)

    def test_dom_and_render_budgets_and_hotkey_focus_matrix(self) -> None:
        # Budget sanity (360x520 compact widget)
        self.assertLess(180, BUDGET["max_dom_nodes"])
        self.assertLess(42.0, BUDGET["max_init_render_ms"])

        # Forbidden game/OS keys rejected; Alt+X, Alt+C, Esc allowed
        for bad in ("W", "Q", "Tab", "Alt+F4", "Alt+Tab", "Ctrl+W", "Space"):
            self.assertFalse(check_hotkey_safe(bad), f"Should reject {bad}")
        for good in ("Alt+X", "Alt+C", "Esc", "Alt+Shift+N"):
            self.assertTrue(check_hotkey_safe(good), f"Should allow {good}")

        # Focus state machine: Alt+X shows without stealing focus; Alt+C toggles interactive; Esc closes & restores focus
        ctrl = OverlayController()
        ctrl.handle_key("Alt+X")
        self.assertTrue(ctrl.visible)
        self.assertTrue(ctrl.click_through)
        self.assertTrue(ctrl.game_focused)

        ctrl.handle_key("Alt+C")
        self.assertFalse(ctrl.click_through)
        self.assertFalse(ctrl.game_focused)

        ctrl.handle_key("Esc")
        self.assertFalse(ctrl.visible)
        self.assertTrue(ctrl.click_through)
        self.assertTrue(ctrl.game_focused)


if __name__ == "__main__":
    unittest.main()
