"""246-B: /tft/ 실시간 메타 하이드레이션 계약 회귀 (API→정적→SSR 3단 폴백)."""
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")


def run_checks():
    # 신선도 바 슬롯 + SSR 폴백 문구(빈 화면 0)
    for token in ('id="tft-live"', 'id="tft-live-badge"', 'id="tft-live-text"',
                  'id="tft-live-refresh"', 'id="tft-live-deltas"',
                  "패치 19.2 · 2026-12-29 확인 · 분석 보드 5,264,538건",
                  'aria-live="polite"'):
        assert token in HTML, token
    # 고정 높이 예약(CLS 0) + 44px 터치
    for token in (".tft-live-bar", "height: 52px", ".tft-live-deltas", "height: 40px",
                  "min-height: 44px", ".tft-delta-badge"):
        assert token in CSS, token
    # 3단 폴백 순서·타임아웃·쿨다운·탭 복귀
    assert JS.index("https://tierq-api.vercel.app/api/tft/meta") < JS.index("/assets/data/tft/live-meta.json")
    for token in ("TIMEOUT_MS = 4500", "COOLDOWN_MS = 30000", "visibilitychange",
                  "VISIBILITY_REFETCH_MS = 5 * 60 * 1000", "AbortController",
                  "applyFailure", "MutationObserver"):
        assert token in JS, token
    # 브라우저 직접 외부 집계 호출 금지(서버 API 계약)
    assert "op.gg" not in JS.lower() and "lolchess" not in JS.lower()
    # 변동은 실데이터 있을 때만(가짜 변동 0)
    assert "전일 대비 변동 데이터가 아직 없어요" in JS
    assert "실시간 변동은 아직 확인되지 않았어요" in JS
    node = shutil.which("node")
    if node:
        script = (
            "const l=require('./site/static/js/tierq-211b-tft.js').live246;"
            "console.log(JSON.stringify([l.ageLabel(0),l.ageLabel(37),l.ageLabel(1500),"
            "l.badgeFor({is_live:true,checked_age_min:5}).text,"
            "l.badgeFor({is_live:false,checked_age_min:5}).text,"
            "l.badgeFor({is_live:true,checked_age_min:2000}).text,"
            "l.deltaBadgeText({prev_tier:'A',tier:'S',delta_rank:3,prev_avg:4.27,avg:4.15}),"
            "l.deltaBadgeText({tier:'S'}),l.deltaBadgeText({is_new:true}),"
            "l.validLive({decks:[],patch:'19.2',as_of:'2026-12-31T12:03:00+09:00'}),"
            "l.validLive({decks:[]})]))"
        )
        out = subprocess.check_output([node, "-e", script], cwd=ROOT, text=True)
        got = json.loads(out)
        assert got == ["방금 갱신", "37분 전 갱신", "1일 전 갱신", "LIVE", "스냅샷",
                       "지연", "A→S · ▲3위 · 평균 4.27→4.15", "", "NEW", True, False], got
    print("246b ok")


def main():
    run_checks()


if __name__ == "__main__":
    main()
