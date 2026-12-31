"""246-D: /tft/ 라이브 UI·수치 일치 마무리 패치 회귀 가드.

    python3 -m pytest tests/246d -q
    python3 tests/246d/test_246d_tft_polish.py

검증 층
  1) 정적 계약 — 덱 행 라이브 동기화 훅(TIERQ_TFT_APPLY_LIVE·TIERQ_TFT_DATA·liveOrder),
     변동 칩 덱 이름·클릭 이동, 390 헤더 레이아웃, 갱신 버튼 쿨다운 문구, LIVE 바 두 줄 문구
  2) 247-B 델타 흡수 — as_of 기준 신선도 · 빈 decks[] 차단(usableLive) · 수동 갱신 ?fresh=1
  3) Node 22 순수 함수 하네스 — 칩/통계/시각/쿨다운 문자열, liveStatMap 자릿수 반올림
  4) 246-B 계약 무회귀 — validLive(빈 decks)는 모양 검사만 유지(246b 테스트 고정값)
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")
NODE_CANDIDATES = (shutil.which("node"), "/workspace/tools/node/bin/node")


def _node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


def test_html_live_sync_hook_and_shared_data():
    # 페이지 인라인 스크립트: 라이브 decks[]를 덱 표(D)에 동기화하는 훅 + 도구와 같은 D 공유
    assert "window.TIERQ_TFT_DATA = D;" in HTML
    assert "window.TIERQ_TFT_APPLY_LIVE = function (payload)" in HTML
    assert "renderDecks();" in HTML
    # 계약 순위(평균↑→순방률↓→id) 동률 보정 — 표의 순번이 변동 배지 N위와 일치
    assert "liveOrder" in HTML and "liveOrd" in HTML
    assert "livePct(" in HTML
    # 상세 모달 출처 확인일도 라이브 확인일로
    assert "D.patch.liveChecked || D.patch.checked" in HTML


def test_html_390_header_layout():
    # 제목은 자기 줄(1~2줄), 패치 배지·확인 문구는 둘째 줄, 공식 패치 노트 링크는 390에서 숨김
    assert "flex:1 1 100%" in HTML
    assert '.tft-slimhead .tft-patch-link{display:none !important}' in HTML
    # 배지 폭 고정(패치 19.2 → 19.2b 동기화 시 폭 변화 0)
    assert "min-width:76px" in HTML
    # 확인 문구는 flex-basis 0 — 긴 문구로 줄바꿈했다가 라이브 문구에서 줄어드는 CLS 방지
    assert ".tft-slim-meta{flex:1 1 0;min-width:0;" in HTML


def test_js_live_row_sync_chips_and_cooldown():
    # 덱 행 지표·티어 동기화 경로(훅 우선 + DOM 폴백)
    for token in ("TIERQ_TFT_APPLY_LIVE", "applyDeckStatsDom", "liveStatMap", "applyHeader",
                  "tft-live-line", "data-live-deck", "focusDeckRow", "cooldownLabel",
                  "✓ 최신", "↻ 대기", "addEventListener"):
        assert token in JS, token
    # 던전 재료 도구 재렌더(같은 D 공유) — 새 리스너를 붙이는 재init 대신 setOwned로 다시 그린다
    assert "inst.setOwned(inst.getOwned())" in JS
    # LIVE 바 두 구간(390 두 줄) — 잘림 없음
    assert 'class="tft-live-line"' in JS
    # 변동 칩은 버튼(덱 행 이동)
    assert '<button type="button" class="tft-live-chip' in JS


def test_js_247b_deltas_absorbed():
    # as_of 기준 신선도(checked_age_min 은 폴백)
    body = JS.split("function ageMinutes")[1].split("function ageLabel")[0]
    assert body.index("Date.parse(data.as_of)") < body.index("data.checked_age_min")
    # 빈 decks[] 응답 차단 — usableLive가 validLive 모양 검사(246b 고정값)는 그대로 두고 거른다
    assert "function usableLive(data)" in JS
    assert "data.decks.length > 0" in JS
    assert "if (!usableLive(d)) throw new Error" in JS
    # 수동 갱신은 계약의 ?fresh=1 경로
    assert 'fetchJson(manual ? API_URL + "?fresh=1" : API_URL)' in JS
    # 동결·금지
    assert "nexa-shared-data" not in JS
    assert "op.gg" not in JS.lower() and "lolchess" not in JS.lower()


def test_css_live_bar_and_chips():
    for token in (".tft-live-text .tft-live-line", "text-wrap: balance",
                  "min-width: 56px", "#tft-live-deltas .tft-live-chip { min-height: 32px !important; }",
                  "button.tft-live-chip", "@media (max-width: 640px)"):
        assert token in CSS, token
    # 246b 테스트가 고정한 토큰 유지
    for token in (".tft-live-bar", "height: 52px", ".tft-live-deltas", "height: 40px",
                  "min-height: 44px", ".tft-delta-badge"):
        assert token in CSS, token


def test_node_pure_functions():
    node = _node()
    if not node:
        return  # node 없으면 정적 검사만
    script = r"""
const l = require('./site/static/js/tierq-211b-tft.js').live246;
const out = {
  clock1: l.clockKst({as_of_kst: '2026-12-31 13:24 KST'}),
  clock2: l.clockKst({as_of: '2026-12-31T04:24:03Z'}),
  date1: l.dateKst({as_of_kst: '2026-12-31 13:24 KST'}),
  date2: l.dateKst({as_of: '2026-12-31T04:24:03Z'}),
  parts1: l.liveTextParts({patch: '19.2b', as_of_kst: '2026-12-31 13:24 KST', checked_age_min: 0, boards: 5483560}),
  parts2: l.liveTextParts({patch: '19.2b', as_of_kst: '2026-12-31 13:24 KST', checked_age_min: 37, boards: null}),
  stats1: l.liveStatMap({avg: 4.22, pick_rate: 0.0004, win_rate: 0.1119, top4_rate: 0.5612}),
  stats2: l.liveStatMap({avg: 4.15, pick_rate: 0.0021, win_rate: 0.0948, top4_rate: 0.5845}),
  chip1: l.deltaChipText({id: 'qiyana', summary: 's'}, {prev_tier: 'S', tier: 'S', delta_rank: 3, prev_avg: 4.27, avg: 4.12}, '키아나'),
  chip2: l.deltaChipText({id: 'jhin', summary: 's'}, {prev_tier: 'S', tier: 'A', delta_rank: -5, prev_avg: 4.25, avg: 4.39}, '클래식 진'),
  chip3: l.deltaChipText({id: 'viego', summary: '평균 4.35 → 4.35 (±0.00)'}, {prev_tier: 'A', tier: 'A', delta_rank: 0, prev_avg: 4.35, avg: 4.35}, '비에고'),
  name1: l.shortDeckName({name_ko: 'True Damage 키아나 리롤'}, {carry: '키아나'}),
  name2: l.shortDeckName({name_ko: '클래식 진'}, {carry: '진'}),
  name3: l.shortDeckName({name_ko: '펜타킬 모데카이저 패스트 8'}, {carry: '모데카이저 · 케일'}),
  cool1: l.cooldownLabel(30, true),
  cool2: l.cooldownLabel(25, true),
  cool3: l.cooldownLabel(25, false),
  usableEmpty: l.usableLive({decks: [], patch: '19.2', as_of: '2026-12-31T12:03:00+09:00'}),
  usableOk: l.usableLive({decks: [{id: 'ashe'}], patch: '19.2', as_of: '2026-12-31T12:03:00+09:00'}),
  shapeEmpty: l.validLive({decks: [], patch: '19.2', as_of: '2026-12-31T12:03:00+09:00'}),
  ageAsOf: l.ageMinutes({as_of: new Date(Date.now() - 30 * 60000).toISOString(), checked_age_min: 0}, Date.now()),
  ageFallback: l.ageMinutes({checked_age_min: 12}, Date.now()),
};
console.log(JSON.stringify(out));
"""
    raw = subprocess.check_output([node, "-e", script], cwd=ROOT, text=True)
    got = json.loads(raw)
    assert got == {
        "clock1": "13:24 KST",
        "clock2": "13:24 KST",
        "date1": "2026-12-31",
        "date2": "2026-12-31",
        "parts1": {"a": "패치 19.2b · 방금 갱신", "b": "13:24 KST · 분석 보드 5,483,560건"},
        "parts2": {"a": "패치 19.2b · 37분 전 갱신", "b": "13:24 KST"},
        "stats1": {"평균 등수": "4.22", "픽률": "0.04%", "1등": "11.19%", "순방": "56.1%"},
        "stats2": {"평균 등수": "4.15", "픽률": "0.21%", "1등": "9.48%", "순방": "58.5%"},
        "chip1": "키아나 ▲3위 · 4.27→4.12",
        "chip2": "클래식 진 S→A · ▼5위 · 4.25→4.39",
        "chip3": "비에고 평균 4.35 → 4.35 (±0.00)",
        "name1": "키아나",
        "name2": "클래식 진",
        "name3": "모데카이저",
        "cool1": "✓ 최신 (30초)",
        "cool2": "✓ 최신 (25초)",
        "cool3": "↻ 대기 (25초)",
        "usableEmpty": False,
        "usableOk": True,
        "shapeEmpty": True,
        "ageAsOf": 30,
        "ageFallback": 12,
    }, got


def main():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("PASS", fn.__name__)
    print(f"{len(fns)} passed")


if __name__ == "__main__":
    main()
