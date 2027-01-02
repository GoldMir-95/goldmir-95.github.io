#!/usr/bin/env python3
"""261-B Queue B: /lol/ 소환사 전적검색이 window.TIERQ_LOL_NAMES 를 소비하는지 검증.

    python3 tests/261b/test_261b_lol_names_wiring.py
    python3 -m pytest tests/261b -q

검증 범위 (node 없으면 skip)
  1) names 모듈 로드 시 매치 행 챔피언명(Ashe→애쉬)·큐명(420→솔로 랭크)·
     주력 챔피언명이 한국어로 표시된다.
  2) names 미로드 시 기존 영문 챔피언명·기존 queueName(QUEUE_NAMES) 폴백 유지.
     names 가 모르는 큐(700)는 기존 라벨(격전)로 폴백한다.
  3) configured:false 렌더는 names 로드 여부와 무관하게 바이트 동일(무회귀).
  4) 모르는 챔피언은 원문 유지, XSS 입력은 이스케이프된다.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMMONER_JS = ROOT / "site" / "static" / "js" / "tierq-251b-lol-summoner.js"
NAMES_JS = ROOT / "site" / "static" / "js" / "tierq-269a-lol-names.js"
NODE = shutil.which("node")

CONFIGURED_FALSE_HTML = (
    '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. '
    "연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>"
)

NODE_SCRIPT = r"""
global.window = {};
const summonerPath = process.argv[1];
const namesPath = process.argv[2];
require(summonerPath);
const h = window.__TIERQ250B__;
const match = { champion: "Ashe", win: true, kills: 5, deaths: 2, assists: 7,
                kda: 6, queue_id: 420, duration_min: 31 };
const summary = { games: 10, wins: 6, losses: 4, win_rate: 0.6,
                  avg_kda: 3.21, main_champion: "Ashe" };
const out = {};
// (1) names 미로드: 영문·기존 queueName 폴백
out.fallbackRow = h.matchRowHtml(match);
out.fallbackSummary = h.matchSummaryHtml(summary, 10);
out.fallbackQueue420 = h.queueName(420);
out.fallbackQueue400 = h.queueName(400);
out.configuredFalseBefore = h.resultHtml({ configured: false });
// (2) names 로드 후: 한국어 표시 (렌더 시점 동적 조회)
require(namesPath);
out.namesLoaded = typeof window.TIERQ_LOL_NAMES;
out.koRow = h.matchRowHtml(match);
out.koSummary = h.matchSummaryHtml(summary, 10);
out.koQueue420 = h.queueName(420);
out.koQueue400 = h.queueName(400);
// names 가 모르는 큐는 기존 QUEUE_NAMES 폴백 (700 격전), 둘 다 모르면 null
out.queue700 = h.queueName(700);
out.queueUnknown = h.queueName(9999);
// 모르는 챔피언 원문 유지 + XSS 이스케이프
out.unknownChampRow = h.matchRowHtml({ champion: "NewChampion2027", win: false, queue_id: 450 });
out.xssRow = h.matchRowHtml({ champion: "<img src=x onerror=alert(1)>", win: true, queue_id: 420 });
out.configuredFalseAfter = h.resultHtml({ configured: false });
out.configuredFalseMatches = h.matchSectionHtml({ configured: false, matches: [match] });
// (3) names 제거 시 다시 폴백
delete window.TIERQ_LOL_NAMES;
out.afterDeleteRow = h.matchRowHtml(match);
process.stdout.write(JSON.stringify(out));
"""


def test_lol_names_wiring_node():
    if not NODE:
        try:
            import pytest
        except ImportError:
            return
        pytest.skip("node 없음")
    env = dict(os.environ, TZ="UTC")
    r = subprocess.run(
        [NODE, "-e", NODE_SCRIPT, str(SUMMONER_JS), str(NAMES_JS)],
        capture_output=True, text=True, timeout=30, env=env,
    )
    assert r.returncode == 0, r.stderr[:800]
    d = json.loads(r.stdout)

    # (1) 미로드 폴백: 영문 챔피언명 + 기존 큐 라벨
    assert ">Ashe<" in d["fallbackRow"], d["fallbackRow"]
    assert "솔로 랭크" in d["fallbackRow"]  # 기존 QUEUE_NAMES 420
    assert "주력 챔피언 <b>Ashe</b>" in d["fallbackSummary"]
    assert d["fallbackQueue420"] == "솔로 랭크"
    assert d["fallbackQueue400"] == "일반 (드래프트)"

    # (2) 로드 후 한국어: 챔피언·큐·주력 챔피언
    assert d["namesLoaded"] == "object"
    assert ">애쉬<" in d["koRow"], d["koRow"]
    assert "Ashe" not in d["koRow"]
    assert "솔로 랭크" in d["koRow"]
    assert "주력 챔피언 <b>애쉬</b>" in d["koSummary"]
    assert d["koQueue420"] == "솔로 랭크"
    assert d["koQueue400"] == "일반 게임"  # formatQueue 우선
    assert d["queue700"] == "격전"  # formatQueue null → 기존 라벨 폴백
    assert d["queueUnknown"] is None
    assert ">NewChampion2027<" in d["unknownChampRow"]
    assert "칼바람 나락" in d["unknownChampRow"]
    assert "<img" not in d["xssRow"] and "&lt;img" in d["xssRow"]

    # (3) configured:false 바이트 호환 (로드 전/후 동일, 매치 섹션 없음)
    assert d["configuredFalseBefore"] == CONFIGURED_FALSE_HTML
    assert d["configuredFalseAfter"] == CONFIGURED_FALSE_HTML
    assert d["configuredFalseMatches"] == ""

    # (4) names 제거 시 폴백 복귀
    assert ">Ashe<" in d["afterDeleteRow"]


def test_summoner_source_contract():
    src = SUMMONER_JS.read_text(encoding="utf-8")
    assert "window.TIERQ_LOL_NAMES" in src
    assert "formatChampion" in src and "formatQueue" in src
    # 동적 스크립트 로드 같은 큰 변경 없음 (로딩은 페이지/통합 단계 몫)
    assert "createElement" not in src
    assert "tierq-269a-lol-names" not in src.replace(
        "window.TIERQ_LOL_NAMES(tierq-269a-lol-names.js)", "")


def test_segv2_four_hubs_and_lol_script():
    css = (ROOT / "site/static/css/tierq-259b-v2-controls.css").read_text(encoding="utf-8")
    assert "261-B" in css and ".nx2-segv2[hidden]" in css
    for slug in ("genshin", "starrail", "wuwa", "sts2"):
        html = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
        assert html.count("tierq-259b-v2-controls.css") == 1, slug
        assert html.count("nx2-segv2") >= 9, slug
        assert "adsbygoogle" not in html, slug
    lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
    assert lol.count("tierq-269a-lol-names.js") == 1
    assert lol.index("tierq-269a-lol-names.js") < lol.index("tierq-251b-lol-summoner.js")


def main() -> int:
    test_segv2_four_hubs_and_lol_script()
    print("PASS test_segv2_four_hubs_and_lol_script")
    if not NODE:
        print("[SKIP] node 없음 — 261b lol names wiring 은 node 환경에서 실행하세요")
        return 0
    for t in (test_lol_names_wiring_node, test_summoner_source_contract):
        t()
        print(f"PASS {t.__name__}")
    print("261b lol names wiring ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
