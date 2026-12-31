"""248-B 델타: /tft/ 델타 기준일(delta_baseline_date) 정직 표기 회귀 가드.

    python3 -m pytest tests/248b -q
    python3 tests/248b/test_248b_tft_baseline_label.py

248-B 본체(덱 행 통계·티어 라이브 동기화·헤더 정리·쿨다운 문구)는 PR #423(246-D)으로
이미 병합·실배포돼 중복 구현하지 않는다. 남은 델타는 계약 v1.1 선택 필드
delta_baseline_date 표기 지원뿐이다: 필드가 있을 때만 "어제 대비"/"MM-DD 대비"로
바꾸고, 없거나 깨졌으면 기존 "오늘 바뀐 메타" 문구를 유지한다(가짜 기준일 0).
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")


def test_js_baseline_label_wiring():
    assert "function baselineLabel(data)" in JS
    assert "data.delta_baseline_date" in JS
    assert "baselineLabel: baselineLabel" in JS
    # 라벨·빈 상태 문구 모두 기준일을 따르고, 없으면 기존 문구 유지
    assert 'base ? base + " 변동" : "오늘 바뀐 메타"' in JS
    assert '(base || "전일 대비") + " 변동 데이터가 아직 없어요"' in JS
    # 동결·경쟁 브랜드 금지 유지
    assert "nexa-shared-data" not in JS
    assert "op.gg" not in JS.lower() and "lolchess" not in JS.lower()


def test_node_baseline_label():
    node = shutil.which("node")
    if not node:
        return  # node 없으면 정적 검사만
    script = r"""
const l = require('./site/static/js/tierq-211b-tft.js').live246;
const out = {
  yesterday: l.baselineLabel({delta_baseline_date: '2026-12-30', as_of_kst: '2026-12-31 13:50 KST'}),
  older: l.baselineLabel({delta_baseline_date: '2026-12-26', as_of_kst: '2026-12-31 13:50 KST'}),
  sameDay: l.baselineLabel({delta_baseline_date: '2026-12-31', as_of_kst: '2026-12-31 13:50 KST'}),
  absent: l.baselineLabel({as_of_kst: '2026-12-31 13:50 KST'}),
  nullField: l.baselineLabel({delta_baseline_date: null, as_of_kst: '2026-12-31 13:50 KST'}),
  broken: l.baselineLabel({delta_baseline_date: '2026-13-40', as_of_kst: '2026-12-31 13:50 KST'}),
  garbage: l.baselineLabel({delta_baseline_date: '어제', as_of_kst: '2026-12-31 13:50 KST'}),
  yearEdge: l.baselineLabel({delta_baseline_date: '2026-12-31', as_of_kst: '2027-01-01 00:10 KST'}),
  noAsOf: l.baselineLabel({delta_baseline_date: '2026-12-26'}),
};
console.log(JSON.stringify(out));
"""
    got = json.loads(subprocess.check_output([node, "-e", script], cwd=ROOT, text=True))
    assert got == {
        "yesterday": "어제 대비",
        "older": "12-26 대비",
        "sameDay": "12-31 대비",
        "absent": "",
        "nullField": "",
        "broken": "",
        "garbage": "",
        "yearEdge": "어제 대비",
        "noAsOf": "12-26 대비",
    }, got


def main() -> None:
    test_js_baseline_label_wiring()
    test_node_baseline_label()
    print("248b ok")


if __name__ == "__main__":
    main()
