"""솔로 랭크 개편 정적 검증: 전체 챔피언·자동 갱신·룬 상세·날조 금지 표기."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_lol_meta  # noqa: E402


def test_snapshot_all_champions():
    snap = json.loads((ROOT / "data/lol/solo-snapshot.json").read_text(encoding="utf-8"))
    assert snap["champion_count"] == len(snap["champions"]) >= 170
    assert snap["keystones"], "핵심 룬 목록 필요"
    # 승률 등 실측 없는 수치는 스냅샷에 없어야 한다
    assert "win" not in json.dumps(snap["champions"][0])


def test_build_snapshot_fixture():
    snap = sync_lol_meta.build_snapshot(
        ["16.24.1"],
        {"data": {"Ahri": {"id": "Ahri", "key": "103", "name": "아리",
                           "title": "구미호", "tags": ["Mage"]}}},
        [{"name": "지배", "slots": [{"runes": [
            {"name": "감전", "icon": "x.png"}]}]}],
        {"patch": "16.3", "data": {"103": {"MIDDLE": {"playRate": 3.7}}}},
        "2026-12-26")
    assert snap["champions"][0]["playRate"]["MIDDLE"] == 3.7
    assert snap["keystones"][0]["name"] == "감전"


def test_page_hooks_and_no_competitor_branding():
    page = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
    assert "assets/js/lol-solo.js" in page
    assert "assets/css/lol-solo.css" in page
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    # 자동 갱신: 최신 버전 조회 + 캐시 만료
    assert "versions.json" in js and "CACHE_MS" in js
    # 전체 챔피언 표 + 룬 상세
    assert "lsx-table" in js and "추천 룬" in js and "runesReforged" in js
    # 경쟁 브랜드 전면 표기 금지(작은 출처 링크만 허용)
    visible = re.sub(r'href="[^"]*"', "", js)
    assert "LOL.PS" not in visible and "PS 점수" not in visible and "PS순" not in visible
    # 편집 추천 명시(실측으로 오인 금지)
    assert "NEXA 편집 추천" in js
