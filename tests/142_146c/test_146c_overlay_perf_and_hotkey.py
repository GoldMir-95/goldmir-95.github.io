"""146-C: 인게임 초경량 오버레이 저사양 메모리/CPU 기준선 · JSON 페이로드 예산 · 단축키/포커스 충돌 검증 시나리오."""
from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 게임 핵심 입력키 / OS 위험 단축키 금지 목록
FORBIDDEN_HOTKEYS = {
    "W", "A", "S", "D", "Q", "E", "R", "F", "1", "2", "3", "4", "5", "6",
    "TAB", "SPACE", "ESC", "ALT+F4", "CTRL+W", "CTRL+Q", "ALT+TAB", "WIN",
}
SAFE_MODIFIERS = {"ALT+SHIFT", "CTRL+SHIFT", "CTRL+ALT"}

# 저사양 PC 기준선 예산
OVERLAY_BUDGET = {
    "max_rss_mb": 120.0,
    "max_idle_cpu_pct": 1.5,
    "max_active_cpu_pct": 8.0,
    "max_frame_ms": 16.6,
    "max_endpoint_kb": 64.0,
}


def validate_hotkey(combo: str) -> tuple[bool, str]:
    norm = "+".join(p.strip().upper() for p in combo.split("+") if p.strip())
    if norm in FORBIDDEN_HOTKEYS:
        return False, "forbidden_game_or_os_key"
    parts = norm.split("+")
    if len(parts) == 1 and re_is_function_key(parts[0]):
        return True, "ok_fn_key"
    if len(parts) >= 3 and "+".join(parts[:-1]) in SAFE_MODIFIERS and len(parts[-1]) == 1:
        return True, "ok_safe_modifier"
    return False, "requires_safe_modifier_or_fn_key"


def re_is_function_key(k: str) -> bool:
    return k.startswith("F") and k[1:].isdigit() and 9 <= int(k[1:]) <= 12


@dataclass
class OverlayFocusStateMachine:
    """오버레이 패시브(클릭 통과) ↔ 인터랙티브(검색 입력) 포커스 충돌 방지 상태 머신."""

    game_focused: bool = True
    overlay_visible: bool = False
    overlay_interactive: bool = False
    click_through: bool = True

    def show_passive(self) -> None:
        self.overlay_visible = True
        self.overlay_interactive = False
        self.click_through = True
        self.game_focused = True  # 게임 포커스를 빼앗지 않음

    def toggle_interactive(self) -> None:
        self.overlay_visible = True
        self.overlay_interactive = not self.overlay_interactive
        self.click_through = not self.overlay_interactive
        self.game_focused = not self.overlay_interactive

    def press_esc(self) -> None:
        if self.overlay_interactive:
            self.overlay_interactive = False
            self.click_through = True
            self.game_focused = True  # Esc 즉시 게임 포커스 복원


def check_resource_baseline(rss_mb: float, idle_cpu: float, active_cpu: float, frame_ms: float) -> list[str]:
    issues = []
    if rss_mb > OVERLAY_BUDGET["max_rss_mb"]:
        issues.append(f"rss_mb={rss_mb}>{OVERLAY_BUDGET['max_rss_mb']}")
    if idle_cpu > OVERLAY_BUDGET["max_idle_cpu_pct"]:
        issues.append(f"idle_cpu={idle_cpu}>{OVERLAY_BUDGET['max_idle_cpu_pct']}")
    if active_cpu > OVERLAY_BUDGET["max_active_cpu_pct"]:
        issues.append(f"active_cpu={active_cpu}>{OVERLAY_BUDGET['max_active_cpu_pct']}")
    if frame_ms > OVERLAY_BUDGET["max_frame_ms"]:
        issues.append(f"frame_ms={frame_ms}>{OVERLAY_BUDGET['max_frame_ms']}")
    return issues


class Test146cOverlayPerfAndHotkeys(unittest.TestCase):
    def test_hotkey_conflict_matrix_blocks_game_keys_and_allows_safe_combos(self) -> None:
        for bad in ("W", "Q", "Tab", "Alt+F4", "Alt+Tab", "Ctrl+W", "Space", "Esc", "F1"):
            with self.subTest(bad=bad):
                ok, _ = validate_hotkey(bad)
                self.assertFalse(ok, f"Should reject hotkey: {bad}")
        for good in ("Alt+Shift+N", "Ctrl+Shift+G", "Ctrl+Alt+S", "F9", "F10"):
            with self.subTest(good=good):
                ok, _ = validate_hotkey(good)
                self.assertTrue(ok, f"Should allow hotkey: {good}")

    def test_focus_state_machine_never_steals_game_focus_in_passive_mode(self) -> None:
        sm = OverlayFocusStateMachine()
        sm.show_passive()
        self.assertTrue(sm.overlay_visible)
        self.assertTrue(sm.click_through)
        self.assertTrue(sm.game_focused)

        # Enter interactive search -> steals focus cleanly, Esc restores game focus immediately
        sm.toggle_interactive()
        self.assertFalse(sm.click_through)
        self.assertFalse(sm.game_focused)
        sm.press_esc()
        self.assertTrue(sm.click_through)
        self.assertTrue(sm.game_focused)

    def test_low_spec_memory_cpu_and_lightweight_json_payload_budgets(self) -> None:
        self.assertEqual(check_resource_baseline(rss_mb=78.4, idle_cpu=0.4, active_cpu=4.2, frame_ms=8.3), [])
        bad = check_resource_baseline(rss_mb=185.0, idle_cpu=3.1, active_cpu=12.5, frame_ms=22.0)
        self.assertEqual(len(bad), 4)

        # Check slimmed overlay JSON projection of Silver Palace missions stays well under 64KB
        sp_path = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
        rows = json.loads(sp_path.read_text(encoding="utf-8")).get("rows", [])
        slim = [{"s": r["slug"], "t": r["title"], "a": r.get("aliases", [])[:3], "n": r["next_action"][:80]} for r in rows if r.get("status") == "published"]
        size_kb = len(json.dumps(slim, ensure_ascii=False).encode("utf-8")) / 1024.0
        self.assertLessEqual(size_kb, OVERLAY_BUDGET["max_endpoint_kb"], f"Overlay payload too large: {size_kb:.1f}KB")


if __name__ == "__main__":
    unittest.main()
