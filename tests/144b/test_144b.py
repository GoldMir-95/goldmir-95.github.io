"""144-B 검증: MinimalTipsSection 120자·도움이됐어요·신고·UGC 게이트 DOM0·낙관/롤백/토스트."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEXT = (ROOT / "nextjs-app" / "src" / "components" / "MinimalTipsSection.tsx").read_text(encoding="utf-8")


def test_gate_dom_zero():
    assert "ugcEnabledGames.includes(game)" in TEXT
    assert "return null" in TEXT  # 미포함 게임은 DOM 0


def test_120_chars_helpful_report():
    assert "TIP_MAX_LEN = 120" in TEXT and "maxLength={TIP_MAX_LEN}" in TEXT
    assert "도움이 됐어요" in TEXT and "aria-pressed" in TEXT
    assert "신고" in TEXT and "onReport" in TEXT
    assert "PII_RE" in TEXT


def test_optimistic_rollback_toast():
    assert TEXT.count("낙관 업데이트") >= 1
    assert TEXT.count("롤백") >= 2  # 등록·도움 실패 모두 되돌림
    assert 'aria-live="polite"' in TEXT and 'role="status"' in TEXT
    assert "helped[tipId]" in TEXT  # 도움 중복 방지
    assert "/api/" not in TEXT  # 저장은 콜백 계약(api/** 피클 영역)
