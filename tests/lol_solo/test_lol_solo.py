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
    # 추천 명시(실측으로 오인 금지)
    assert "NEXA 추천" in js


def test_position_counts_and_embedded_data():
    """스크린샷 회귀 방지: 탑 0명·포지션 9명·전부 빈칸이면 안 된다."""
    snap = json.loads((ROOT / "data/lol/solo-snapshot.json").read_text(encoding="utf-8"))
    for pos in ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"):
        n = sum(1 for c in snap["champions"] if (c["playRate"].get(pos) or 0) >= 0.5)
        assert n >= 20, (pos, n)
    data_js = (ROOT / "site/static/js/lol-solo-data.js").read_text(encoding="utf-8")
    assert "__NEXA_LOL_SOLO_DATA__" in data_js
    page = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
    assert page.index("lol-solo-data.js") < page.index("assets/js/lol-solo.js")
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    # 표에 승률·픽률·밴률 빈칸 열을 만들지 않는다(실측은 상세에서만)
    assert "<th>승률</th>" not in js and "<th>추천 등급</th>" not in js
    assert "플레이 비율순" in js and "추천순" not in js
    # 내장 데이터로 즉시 렌더(빈 표 금지)
    assert "__NEXA_LOL_SOLO_DATA__" in js


def test_stats_filters_and_official_fields():
    snap = json.loads((ROOT / "data/lol/solo-snapshot.json").read_text(encoding="utf-8"))
    c = snap["champions"][0]
    assert set(c["info"]) == {"attack", "defense", "magic", "difficulty"}
    assert c["stats"]["attackrange"] > 0 and "partype" in c
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    for label in ("역할", "사거리", "자원", "난이도", "메타 티어", "최소 비율", "필터 초기화"):
        assert label in js, label
    # 공식 기본 지표(공격/방어/마법 바)는 실사용 가치가 낮아 상세에서 제거
    assert "공식 기본 지표" not in js
    # 승률은 실측 있는 챔피언만, 없는 승률은 날조하지 않는다
    assert "승률(실측)" in js and "날조 금지" in js


def test_tier_and_winrate_sort():
    """기본 티어순·승률순 정렬과 티어 산정 근거 표기."""
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    assert "sort: 'tier'" in js, "기본 정렬은 현 메타 티어순"
    for label in ("티어순", "승률순", "메타 티어", "승률 자체는 아닙니다"):
        assert label in js, label
    # 승률순: 실측 챔피언 먼저, 나머지는 티어순
    assert "winOf(a)" in js and "metaOf(b).score" in js
    # 티어 밴드 S/A/B/C/D
    for band in ("'S'", "'A'", "'B'", "'C'", "'D'"):
        assert band in js


def test_deeplink_tier_dist_and_rank():
    """딥링크 공유·티어 분포·포지션 내 순위."""
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    for label in ("#tab-solo", "링크 복사", "티어 분포", "명 중", "포지션 평균",
                  "syncHash", "applyHash"):
        assert label in js, label
    css = (ROOT / "site/static/css/lol-solo.css").read_text(encoding="utf-8")
    assert "position:sticky" in css and "lsx-dist" in css


def test_champion_detail_page_and_search():
    """클릭·검색 시 인라인 확장이 아닌 챔피언 상세 페이지로 진입한다."""
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    for label in ("lsx-detail-page", "챔피언 목록", "data-lsx-suggest", "openDetail",
                  "자주 만나는 상대", "비슷한 챔피언", "추천 룬", "스킬"):
        assert label in js, label
    # 인라인 상세 행은 더 이상 만들지 않는다
    assert "lsx-detail-row" not in js
    css = (ROOT / "site/static/css/lol-solo.css").read_text(encoding="utf-8")
    assert "lsx-suggest" in css and "lsx-detail-grid" in css


def test_detail_history_back_and_share_link_robustness():
    """상세 딥링크: 뒤로가기 히스토리·정확 복원·소문자/한글 champ 링크."""
    js = (ROOT / "site/static/js/lol-solo.js").read_text(encoding="utf-8")
    # 상세 진입·목록 복귀는 pushState로 쌓아 브라우저 뒤로가기가 동작한다
    assert "history.pushState" in js
    assert js.count("syncHash(true)") == 2, "openDetail·목록 복귀만 push"
    # 해시에 champ가 없으면 상세를 닫고 pos·sort를 기본값으로 복원한다
    assert "state.pos = 'all'; state.sort = 'tier'; state.detailId = null;" in js
    # 공유 링크 champ=ahri(소문자)·champ=아리(한글명)도 연다
    assert "resolveChampRef" in js and "c.id.toLowerCase() === q" in js
    # 옛 공유 형식 pos-jungle/sort-win 호환
    assert "pos-" in js and "sort-" in js
    # 상세에서는 문서 제목에 챔피언명을 넣어 북마크·히스토리에서 구분된다
    assert "document.title = detail ?" in js
    assert "data-lsx-detail-title" in js and "data-lsx-list-title" in js
