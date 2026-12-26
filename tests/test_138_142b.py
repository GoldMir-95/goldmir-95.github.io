"""138~142-B: 시너지 실연동·피벗·루틴·공유·og·게이트 정적 검증."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def tft_data():
    h = read("site/extra/tft/index.html")
    return h, json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', h, re.S).group(1))


def test_138_tft_traits_meta_wired():
    h, d = tft_data()
    meta = json.loads(read("data/tft/meta.json"))
    assert d["traits_meta"] == meta["traits_meta"]
    by = {x["id"]: x for x in meta["decks"]}
    for deck in d["decks"]:
        assert deck["traits_meta"] == by[deck["id"]]["traits_meta"]
        assert [m["name"] for m in deck["traits_meta"]] == deck["traits"]
    assert "traitChips(d, 3)" in h and "traitChips(d)" in h  # 테이블·모달/패널
    assert 'onerror="this.remove()"' in h  # 이미지 실패 시 텍스트 폴백
    assert "short_label" in h and "syn-n" in h


def test_138_141_shared_features():
    js = read("site/static/js/nexa-132b.js")
    for marker in ["GamerRoutineStrip", "TftItemPivot", "SilverResumeChip",
                   "LolFavQuickPick", "LolBuildSwitch", "ArcLoadoutSummary",
                   "ReportDraftSheet", "nexa:resume:v1", "nexa:report-draft:v1"]:
        assert marker in js, marker
    assert "diff <= 7" in js  # D-7 이하만
    assert "picked.length < 3" in js  # 피벗 최대 3개
    # 140-B 홈 배너 GET 1건만 허용, 제보 등 외부 전송 없음
    assert js.count("fetch(") == 1 and "home-alerts-banner.json" in js


def test_141_og_delta():
    assert "og:image:secure_url" in read("site/templates/base.html")
    build = read("scripts/build.py")
    assert "og:image:secure_url" in build and "twitter:url" in build


def test_140_142_docs_gate():
    doc = read("docs/138-142b-routine-pivot-gates.md")
    assert "운영 미노출" in doc and "PENDING" in doc and "노출 0" in doc
    # 게이트 UI는 hidden 계약 유지, 진입 버튼 렌더 코드 없음
    assert "[data-community-gate][hidden]" in read("site/static/css/nexa-132b.css")
    assert "data-community-gate" not in read("site/static/js/nexa-132b.js")
