#!/usr/bin/env python3
"""237-A 회귀 테스트 — 실버 팰리스 실버니아 탐험 가이드 수치 재집계(tooltip.gg 2026-12-30) + 동반 ripple
+ Queue 1 잔여 테스트 정합(151a 허용목록 분기 · 175a 콜드/웜 분리 · 178a 기본 origin).

    python3 -m pytest tests/237a -q

검증 층
  1) guide JSON — updated_at 2026-12-30 · tooltip.gg 3곳 verified_at 2026-12-30(나머지 6곳 12-15 유지) ·
     구역 표 13행 값(2026-12-30 실측) · 합계 1,037/6,645/7,145 · 퍼즐 182·1,490 · 금고 34 · 3언어 동일 수치 ·
     옛 수치(1,044·7,045·6,545·금고 35·180) 잔존 0.
  2) ripple — missions.json 4행 · district-time-clues(재정렬·버킷 2/2/1·합계) · overlay bundle · 150a 템플릿/부록 A ·
     docs/228a(28행·12-30 재확인 4편=25~28순위) · docs/229a(분포 10·11·3·4편, TOP10 = 실측) · 193a/196a/113a 스냅샷.
  3) Queue 1 정합 — 178a 는 기본 빌드 origin(tierq.pages.dev) · 175a 콜드<300ms/웜<100ms 분리 · 151a 허용목록 분기.
  4) 문서 — docs/237a-silver-palace-recount.md · docs/237a-followup.md.
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDE = ROOT / "data" / "guides" / "silver-palace-district-exploration-guide.json"
MISSIONS = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
DISTRICT_CLUES = ROOT / "data" / "game-data" / "silver-palace" / "district-time-clues.json"
OVERLAY = ROOT / "overlay-app" / "api" / "generated" / "silver-palace.json"
TPL_150A = ROOT / "docs" / "templates" / "150a-missions-sheet-10col.tsv"
RUNBOOK_150A = ROOT / "docs" / "150a-launch-runbook.md"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
DOC_237A = ROOT / "docs" / "237a-silver-palace-recount.md"
DOC_FOLLOW = ROOT / "docs" / "237a-followup.md"
T151 = ROOT / "tests" / "151a" / "test_151a_ops_auth_profile.py"
T175 = ROOT / "tests" / "175a" / "test_175a_unified_search_and_alerts.py"
T178 = ROOT / "tests" / "178a" / "test_178a_s5_genre_and_freshness.py"
CONFIG = ROOT / "config.json"
GUIDES_DIR = ROOT / "data" / "guides"

# 2026-12-30 tooltip.gg 실측(구역별 결정·상자·퍼즐·전투·유실물) — 표 순서(결정 내림차순, 하수도 마지막)
EXPECTED_TABLE = [
    ("센트럴 토로이드", "630", "44", "20", "7", "15"),
    ("노스 처치 쿼터", "575", "43", "16", "8", "18"),
    ("퍼스트 크라운", "570", "46", "13", "9", "10"),
    ("펠릭스", "550", "36", "15", "9", "15"),
    ("메도우", "545", "37", "13", "6", "11"),
    ("사우스 처치 쿼터", "510", "42", "14", "5", "12"),
    ("브리지헤드", "495", "32", "12", "5", "8"),
    ("리버사이드", "495", "37", "13", "4", "16"),
    ("파이낸스 쿼터", "390", "25", "13", "12", "10"),
    ("센티널", "385", "28", "10", "3", "10"),
    ("UMI 지부", "365", "27", "12", "6", "10"),
    ("부티크", "355", "24", "10", "4", "10"),
    ("하수도", "780", "59", "21", "9", "3"),
]
EXPECTED_PUZZLES = {
    "월본 미로": "38", "그리드 셧다운": "34", "도전자의 금고": "31", "전력 게이트 해제": "26",
    "거리 복원": "17", "스피노트로드 재가동": "16", "조명 재교정": "13", "폐허 복원": "7",
}
EXPECTED_CHESTS = {
    "일반 상자": "193", "고급 상자": "125", "호화 상자": "34", "우편함": "64",
    "축제 상자": "30", "금고": "34", "유실물": "148", "코그니토 핀": "35", "회화·축음기": "21·16",
}


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def guide() -> dict:
    return json.loads(_read(GUIDE))


@pytest.fixture(scope="module")
def missions() -> dict:
    return {r["slug"]: r for r in json.loads(_read(MISSIONS))["rows"]}


@pytest.fixture(scope="module")
def clues() -> dict:
    return json.loads(_read(DISTRICT_CLUES))


def _section(guide: dict, sec_id: str) -> dict:
    return next(s for s in guide["sections"] if s["id"] == sec_id)


def _guide_table(guide: dict) -> list:
    for block in _section(guide, "what-exploration-pays")["blocks"]:
        if block.get("type") == "table":
            return block["rows"]
    raise AssertionError("district table missing")


# ============================================================================ 1) 가이드 본문
class TestGuideRecount:
    def test_dates_and_sources(self, guide):
        assert guide["published_at"] == "2026-12-15"
        assert guide["updated_at"] == "2026-12-30"
        by_url = {s["url"]: s["verified_at"] for s in guide["sources"]}
        for url in ("https://tooltip.gg/silver-palace/map/districts/",
                    "https://tooltip.gg/silver-palace/puzzles/",
                    "https://tooltip.gg/silver-palace/map/chests/"):
            assert by_url[url] == "2026-12-30", url
        # 이번에 열지 않은 6곳은 12-15 유지(날짜만 올리지 않는다)
        assert sum(1 for v in by_url.values() if v == "2026-12-15") == 6
        assert len(by_url) == 9

    def test_summary_three_languages(self, guide):
        s = guide["summary"]
        assert "1,037개 지점" in s["ko"] and "7,145개" in s["ko"]
        assert "1,037 points" in s["en"] and "7,145 Reactor Crystals" in s["en"]
        assert "1,037 個點位" in s["zh-Hant"] and "7,145 反應爐結晶" in s["zh-Hant"]
        for lang in ("ko", "en", "zh-Hant"):
            assert "1,044" not in s[lang] and "7,045" not in s[lang]

    def test_district_table_matches_tooltip_2026_12_30(self, guide):
        rows = _guide_table(guide)
        got = [(r[0]["ko"], r[1], r[2], r[3], r[4], r[5]) for r in rows]
        assert got == EXPECTED_TABLE
        # 결정 내림차순(하수도 마지막 관례)
        crystals = [int(r[1]) for r in rows[:-1]]
        assert crystals == sorted(crystals, reverse=True)
        assert rows[-1][0]["ko"] == "하수도"
        # 합계 교차검증
        assert sum(int(r[1]) for r in rows) == 6645
        assert sum(int(r[1]) for r in rows) + 500 == 7145
        assert sum(int(r[2]) for r in rows) == 480
        assert sum(int(r[3]) for r in rows) == 182
        assert sum(int(r[4]) for r in rows) == 87
        assert sum(int(r[5]) for r in rows) == 148

    def test_first_section_totals_three_languages(self, guide):
        sec = _section(guide, "what-exploration-pays")
        assert "7,145개" in sec["title"]["ko"]
        p = sec["blocks"][0]["text"]
        assert "1,037개 지점" in p["ko"] and "6,645개" in p["ko"] and "7,145개" in p["ko"]
        assert "1,037 points" in p["en"] and "6,645 Reactor Crystals" in p["en"] and "7,145 in total" in p["en"]
        assert "1,037 個點位" in p["zh-Hant"] and "6,645 顆結晶" in p["zh-Hant"] and "7,145 顆" in p["zh-Hant"]
        note = sec["blocks"][2]["text"]
        assert "2026-12-30" in note["ko"] and "6,645" in note["ko"] and "7,145" in note["ko"]
        assert "30 December 2026" in note["en"] and "6,645" in note["en"] and "7,145" in note["en"]
        assert "2026-12-30" in note["zh-Hant"] and "6,645" in note["zh-Hant"] and "7,145" in note["zh-Hant"]

    def test_route_order_and_faq_follow_new_ranking(self, guide):
        items = _section(guide, "route-order")["blocks"][0]["items"]
        assert "센트럴 토로이드(630) → 노스 처치 쿼터(575) → 퍼스트 크라운(570) → 펠릭스(550) → 메도우(545)" in items[1]["ko"]
        assert "355~385개" in items[4]["ko"]
        for lang in ("en", "zh-Hant"):
            assert "630" in items[1][lang] and "575" in items[1][lang] and "385" in items[4][lang]
        faq = guide["faq"]
        assert "7,145개" in faq[0]["a"]["ko"] and "6,645개" in faq[0]["a"]["ko"]
        assert "7,145" in faq[0]["a"]["en"] and "6,645" in faq[0]["a"]["en"]
        assert "7,145" in faq[0]["a"]["zh-Hant"] and "6,645" in faq[0]["a"]["zh-Hant"]
        assert "센트럴 토로이드(630) → 노스 처치 쿼터(575) → 퍼스트 크라운(570) → 펠릭스(550)" in faq[1]["a"]["ko"]
        assert "630" in faq[1]["a"]["en"] and "575" in faq[1]["a"]["en"]
        assert "630" in faq[1]["a"]["zh-Hant"] and "575" in faq[1]["a"]["zh-Hant"]

    def test_chest_kinds_and_safes(self, guide):
        rows = _section(guide, "what-to-find")["blocks"][0]["rows"]
        got = {r[0]["ko"].split(" (")[0]: r[1] for r in rows}
        assert got == EXPECTED_CHESTS
        safe = next(r for r in rows if r[0]["ko"].startswith("금고"))
        assert "금고 34개와" in safe[2]["ko"] and "31개" in safe[2]["ko"]
        assert "Thirty-four" in safe[2]["en"]
        assert "34 個可直接打開" in safe[2]["zh-Hant"]

    def test_puzzles_total_and_kinds(self, guide):
        sec = _section(guide, "puzzles")
        p = sec["blocks"][0]["text"]
        assert "퍼즐이 182개" in p["ko"] and "1,490개" in p["ko"]
        assert "182 puzzles" in p["en"] and "1,490" in p["en"]
        assert "182 個謎題" in p["zh-Hant"] and "1,490" in p["zh-Hant"]
        rows = sec["blocks"][1]["rows"]
        got = {r[0]["ko"].split(" (")[0]: r[1] for r in rows}
        assert got == EXPECTED_PUZZLES
        assert sum(int(v) for v in got.values()) == 182
        gate = next(r for r in rows if "전력 게이트 해제" in r[0]["ko"])
        assert "하수도에 12개" in gate[3]["ko"]

    def test_no_stale_numbers_left(self, guide):
        raw = _read(GUIDE)
        for stale in ("1,044", "7,045", "6,545", "금고 35", "금고 35개", "퍼즐이 180개", "180 puzzles", "180 個謎題"):
            assert stale not in raw, stale
        assert "2026-12-14 확인된" not in raw
        assert "2026년 12월 15일 확인한" not in raw and "as of 15 December 2026" not in raw


# ============================================================================ 2) ripple
class TestRippleSync:
    def test_missions_four_rows_synced(self, missions, guide):
        r = missions["silvernia-district-index"]
        assert r["title"] == "실버니아 12구역 결정 순위 — 1,037곳·7,145개"
        assert r["next_action"] == "결정이 많은 구역부터 한 곳씩 완전히 비우세요. 센트럴 토로이드 630 → 노스 처치 쿼터 575 → 퍼스트 크라운 570 순입니다."
        assert r["location_or_requirement"] == "실버니아 12개 구역 + 하수도 · 상자·퍼즐·전투·의뢰 6,645개 + 유실물 500개"
        assert r["steps"][0] == "센트럴 토로이드 630 · 노스 처치 쿼터 575 · 퍼스트 크라운 570 · 펠릭스 550 · 메도우 545"
        assert r["steps"][2] == "센티널 385 · UMI 지부 365 · 부티크 355 · 하수도 780"
        assert "355~385개" in r["steps"][4]
        assert r["verified_at"] == "2026-12-30"
        # steps[0] 앞 5개 == 가이드 표 상위 5개(허브 전술 맵·district-time-clues 와 같은 계약)
        top5 = [p.strip().rsplit(" ", 1) for p in r["steps"][0].split("·")]
        table_top5 = [(row[0]["ko"], row[1]) for row in _guide_table(guide)[:5]]
        assert [(n, c) for n, c in top5] == table_top5
        ct = missions["chest-types"]
        assert ct["title"] == "상자·우편함·유실물 — 종류별 1,037곳" and "금고 34" in ct["location_or_requirement"]
        assert ct["steps"][5].startswith("금고 34 —")
        pt = missions["puzzle-types"]
        assert pt["title"] == "퍼즐 8종 기믹 — 182곳·리액터 크리스탈 1,490개" and "퍼즐 182곳" in pt["location_or_requirement"]
        assert "(Mislocked Electric Gate Override) 26곳" in pt["steps"][3]
        assert missions["safe-code-index"]["tip"].startswith("코드가 있는 금고는 31곳, 일반 금고는 34곳입니다.")
        for slug in ("safe-code-index", "silvernia-district-index", "chest-types", "puzzle-types"):
            assert missions[slug]["verified_at"] == "2026-12-30", slug
        # 최상위 메타는 불변(149a·140a·189a 가 2026-12-15 고정)
        meta = json.loads(_read(MISSIONS))
        assert meta["verified_at"] == meta["checked_at"] == "2026-12-15"
        assert len(meta["rows"]) == 52

    def test_district_time_clues_reordered_and_bucketed(self, clues, guide):
        d = {x["id"]: x for x in clues["districts"]}
        assert [x["id"] for x in clues["districts"]] == ["central-toroid", "north-church", "first-crown", "felix", "meadow"]
        assert [(x["rank"], x["crystals"]) for x in clues["districts"]] == [(1, 630), (2, 575), (3, 570), (4, 550), (5, 545)]
        slots = {s["id"]: s for s in clues["time_slots"]}
        assert slots["day"]["districts"] == ["central-toroid", "north-church"]
        assert slots["dusk"]["districts"] == ["first-crown", "felix"]
        assert slots["night"]["districts"] == ["meadow"]
        assert (slots["day"]["crystals"], slots["dusk"]["crystals"], slots["night"]["crystals"]) == (1205, 1120, 545)
        assert (slots["day"]["chests"], slots["dusk"]["chests"], slots["night"]["chests"]) == (87, 82, 37)
        assert d["north-church"]["time_slot"] == "day" and d["first-crown"]["time_slot"] == "dusk"
        assert d["north-church"]["times"]["day"]["is_default_slot"] is True
        assert d["first-crown"]["times"]["dusk"]["is_default_slot"] is True
        # 가이드 표와 구역 값 일치
        table = {r[0]["ko"]: r for r in _guide_table(guide)}
        for x in clues["districts"]:
            row = table[x["name"]]
            assert [x["crystals"], x["chests"], x["puzzles"], x["fights"], x["lost_packages"]] == [int(v) for v in row[1:6]]
        # shared_missions 미러
        sm = {m["slug"]: m for m in clues["shared_missions"]}
        for slug in ("safe-code-index", "silvernia-district-index", "chest-types", "puzzle-types"):
            assert sm[slug]["title"] == json.loads(_read(MISSIONS))["rows"][[r["slug"] for r in json.loads(_read(MISSIONS))["rows"]].index(slug)]["title"]
        assert "2026-12-14 지도 집계" not in clues["note"]

    def test_overlay_bundle_carries_new_text(self):
        b = json.loads(_read(OVERLAY))
        assert b["data"]["missions_verified_at"] == "2026-12-15"  # 최상위 메타 불변
        m = {r["slug"]: r for r in b["data"]["missions"]}
        assert m["silvernia-district-index"]["title"] == "실버니아 12구역 결정 순위 — 1,037곳·7,145개"
        assert "1,037" in m["chest-types"]["title"]

    def test_150a_template_matches_missions(self):
        import csv, io, sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import validate_missions_sheet as vms
        recs = list(csv.reader(io.StringIO(_read(TPL_150A)), delimiter="\t", quotechar='"'))
        header, body = recs[0], recs[1:]
        assert header == list(vms.SHEET_COLUMNS) and len(body) == 52
        rows = json.loads(_read(MISSIONS))["rows"]
        rebuilt = [vms.from_sheet_row(dict(zip(header, r))) for r in body]
        for i, (got, want) in enumerate(zip(rebuilt, rows)):
            for col in vms.SHEET_COLUMNS:
                expected = want.get(col)
                if col in ("aliases", "steps"):
                    assert got[col] == (expected if expected is not None else []), (i, col)
                elif col == "source_url" and (expected is None or expected == ""):
                    assert col not in got, (i, col)
                else:
                    assert got[col] == str(expected), (i, col)
        # 부록 A 3열도 현재값
        runbook = _read(RUNBOOK_150A)
        m = re.search(r"```tsv\n(category\ttip\tlikes\n.*?)\n```", runbook, re.S)
        ext = list(csv.reader(io.StringIO(m.group(1)), delimiter="\t", quotechar='"'))
        assert len(ext) == 53
        ext_rows = [dict(zip(ext[0], r)) for r in ext[1:]]
        assert ext_rows == [{k: str(r[k]) for k in ("category", "tip", "likes")} for r in rows]

    def test_docs_228a_229a_recomputed(self):
        # 가이드 실데이터에서 TOP 10 재계산
        rows = []
        for p in sorted(GUIDES_DIR.glob("*.json")):
            d = json.loads(_read(p))
            vs = [str(s.get("verified_at") or "")[:10] for s in d.get("sources") or []]
            vs = [v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
            lm = max([str(d.get("updated_at"))[:10]] + vs)
            rows.append({"slug": d["slug"], "title": d["title"]["ko"], "lastmod": lm,
                         "minv": min(vs), "n": len(d["sources"])})
        rows.sort(key=lambda r: (r["lastmod"], r["minv"], -r["n"], r["slug"]))
        top10 = rows[:10]
        text229 = _read(DOC_229A)
        sec = text229.split("### TOP 10", 1)[1].split("\n---", 1)[0]
        tbl = [[c.strip() for c in ln.strip("|").split("|")] for ln in sec.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
        assert len(tbl) == 10
        for i, (cells, exp) in enumerate(zip(tbl, top10), 1):
            assert int(cells[0]) == i and cells[1] == f"`{exp['slug']}`" and cells[3] == exp["lastmod"]
            assert int(cells[4]) == exp["n"]
        assert top10[-1]["slug"] == "silver-palace-endgame-hotel-guide"
        # 분포 토큰 (250-A: 12-24 마지막 3편을 12-31 로 올려 0·0·0·21·7편 · 28/28편 100% 최신화)
        assert "2026-12-15 0편" in text229 and "2026-12-16 0편" in text229 and "2026-12-24 0편" in text229
        assert "2026-12-30 21편" in text229 and "2026-12-31 7편" in text229
        # 228a — 28행 · 12-30 재확인 21편이 8~28순위(8=장비, 9=gta, 10=탐험, 11=new-releases,
        # 12=뽑기, 13=리세마라, 14=보스 12종·게이트, 15=보스전 공략, 16=일일·주간 루틴, 17=엔드게임 호텔,
        # 18=세계관·전투, 19=초반 육성, 20=공명 반응·파티, 21=캐릭터 20명, 22=출시·플랫폼,
        # 23=아난타 초보자 가이드, 24=사전예약, 25=캐릭터 정리, 26=실버 팰리스 속성, 27=전투 수치, 28=노바시티 지도),
        # 상위 10행 = 실측 TOP10
        text228 = _read(DOC_228A)
        t228 = [ln for ln in text228.splitlines() if re.match(r"^\|\s*\d+\s*\|\s*`", ln)]
        assert len(t228) == 28
        tail_expect = [
            "lol-aram-mayhem-augment-guide",          # -1  (28) 250-A
            "maplestory-weekly-boss-crystal-guide",   # -2  (27) 250-A
            "silver-palace-reroll-tier-guide",        # -3  (26)
            "silver-palace-weapons-implements-guide", # -4  (25)
            "silver-palace-thinking-experiment-guide",# -5  (24)
            "silver-palace-party-synergy-guide",      # -6  (23)
            "genshin-starrail-wuwa-stamina-routine-guide",  # -7 (22) 250-A
            "ananta-nova-city-map-guide",             # -8  (21)
            "ananta-combat-damage-basics",            # -9  (20)
            "silver-palace-team-attributes-stamina",  # -10 (19)
            "ananta-characters-explained",            # -11 (18)
            "ananta-preregistration-guide",           # -12 (17)
            "ananta-beginner-guide",                  # -13 (16)
            "silver-palace-launch-platform-checklist",# -14 (15)
            "silver-palace-characters-free",          # -15 (14)
            "silver-palace-combat-reactions-team-guide",  # -16 (13)
            "silver-palace-beginner-progression-guide",   # -17 (12)
            "silver-palace-world-detective-combat",   # -18 (11)
            "silver-palace-endgame-hotel-guide",      # -19 (10)
            "silver-palace-daily-vitality-farming-guide", # -20 (9)
            "silver-palace-boss-combat-guide",        # -21 (8)
            "silver-palace-boss-gate-guide",          # -22 (7)
            "silver-palace-reroll-banner-guide",      # -23 (6)
            "silver-palace-gacha-pity-system-guide",  # -24 (5)
            "new-releases-2027",                      # -25 (4)
            "silver-palace-district-exploration-guide",  # -26 (3)
            "gta-6-release-map-characters-guide",     # -27 (2)
            "silver-palace-equipment-build-guide",    # -28 (1)
        ]
        for k, slug in enumerate(tail_expect, 1):
            want_day = "2026-12-31" if k <= 7 else "2026-12-30"   # 250-A: 12-31 갱신 7편이 22~28순위
            assert f"`{slug}`" in t228[-k] and want_day in t228[-k], (k, slug, want_day)
        for ln, exp in zip(t228[:10], top10):
            c = [x.strip() for x in ln.strip("|").split("|")]
            assert c[1].strip("`") == exp["slug"] and c[3] == exp["lastmod"] and int(c[5]) == exp["n"]
        # 250-A: 28번 lol · 24번 thinking-experiment · 22번 genshin (상세 헤더)
        heads = [ln for ln in text228.splitlines() if re.match(r"^\*\*\d+\. `", ln)]
        assert len(heads) == 28 and heads[-1].startswith("**28. `lol-aram-mayhem-augment-guide`")
        assert re.search(r"^\*\*28\. `lol-aram-mayhem-augment-guide`.*lastmod 2026-12-31", heads[-1])
        assert heads[-5].startswith("**24. `silver-palace-thinking-experiment-guide`")
        assert re.search(r"^\*\*24\. `silver-palace-thinking-experiment-guide`.*lastmod 2026-12-31", heads[-5])
        assert heads[-7].startswith("**22. `genshin-starrail-wuwa-stamina-routine-guide`")
        assert heads[0].startswith("**1. `silver-palace-equipment-build-guide`")
        assert heads[13].startswith("**14. `silver-palace-characters-free`")
        assert heads[15].startswith("**16. `ananta-beginner-guide`")
        assert heads[16].startswith("**17. `ananta-preregistration-guide`")
        assert heads[20].startswith("**21. `ananta-nova-city-map-guide`")

    def test_193a_196a_113a_snapshots_synced(self):
        # 196a TSV 스냅샷 == docs TSV
        a = (ROOT / "docs" / "193a-missions-aliases-patch.tsv").read_bytes()
        b = (ROOT / "tests" / "196a" / "193a-missions-aliases-patch.tsv").read_bytes()
        assert a == b
        fx = json.loads(_read(ROOT / "tests" / "196a" / "expected_193a_aliases.json"))
        import hashlib
        sha = hashlib.sha256(a).hexdigest()
        assert fx["tsv_sha256"] == sha
        assert sha in _read(ROOT / "tests" / "196a" / "test_196a_aliases_sync_and_coupon_patch.py")
        assert sha in _read(ROOT / "docs" / "196a-missions-json-aliases-sync.md")
        # 113a 스냅샷
        doc113 = _read(ROOT / "docs" / "113a-pr195-196-and-migration-map.md")
        m = re.search(r"<!-- 113A-MISSIONS -->\n```json\n(.*?)\n```", doc113, re.S)
        assert json.loads(m.group(1))["verified_at_values"] == ["2026-12-15", "2026-12-16", "2026-12-30"]
        # 193a 제목 3건 현행
        doc193 = _read(ROOT / "docs" / "193a-sheets-search-quality.md")
        assert "실버니아 12구역 결정 순위 — 1,037곳·7,145개" in doc193
        assert "상자·우편함·유실물 — 종류별 1,037곳" in doc193
        assert "퍼즐 8종 기믹 — 182곳·리액터 크리스탈 1,490개" in doc193


# ============================================================================ 3) Queue 1 정합
class TestQueue1Deltas:
    def test_178a_expects_default_build_origin(self):
        cfg = json.loads(_read(CONFIG))
        assert cfg["site_origin"] == "https://tierq.pages.dev"
        t = _read(T178)
        assert 'n["url"].startswith("https://tierq.pages.dev/")' in t
        assert 'n["url"].startswith("https://goldmir-95.github.io/")' not in t

    def test_175a_separates_cold_and_warm_thresholds(self):
        t = _read(T175)
        assert "cold index build (11 sources) < 300ms" in t
        assert "200 cold took_ms < 300" in t
        assert "200 warm after cold < 100ms" in t
        assert "warm faster than cold" in t
        # 기존 웜 25회 루프 < 100ms 기준 유지
        assert t.count('took_ms < 100 #') >= 1
        # 라우트 하네스에 「200 took_ms < 100」 구식 콜드 단정이 없어야 한다
        assert 'ok("200 took_ms < 100"' not in t
        # 문서 문구
        doc = _read(ROOT / "docs" / "175a-unified-search-and-alerts.md")
        assert "`< 300ms`" in doc and "`< 100ms`" in doc

    def test_151a_allowlist_is_fixed_zero_after_407(self):
        # 238-A: PR #409 로 #407(235-A)이 병합된 뒤 docs/237a-followup.md §1 의 2줄 정리를 반영했다 —
        # 빌드 산출물 분기(root_in_sitemap)를 제거하고 허용 목록을 0으로 고정(오류 0건 요구).
        t = _read(T151)
        assert "allow_root_gap = 0" in t
        assert "allow_root_gap" in t and t.count("allow_root_gap") >= 5
        assert "root_in_sitemap" not in t
        assert "allow_root_gap = 1" not in t
        build = _read(ROOT / "scripts" / "build.py")
        assert 'x-default' in build  # 원문 보존 확인용(무수정)


# ============================================================================ 4) 문서
class TestDocs237A:
    def test_recount_doc_sections(self):
        text = _read(DOC_237A)
        for needle in (
            "237-A", "2026-12-30", "tooltip.gg", "1,037", "7,145", "6,645", "182", "1,490",
            "금고 34", "전력 게이트 해제", "https://tooltip.gg/silver-palace/map/districts/",
            "https://tooltip.gg/silver-palace/puzzles/", "https://tooltip.gg/silver-palace/map/chests/",
            "PR #407", "237-B", "Prydwen", "Game8", "tests/151a", "tests/175a", "tests/178a",
            "dist/**", "Draft PR", "2026-12-15", "234a-guides-top3-recheck",
        ):
            assert needle in text, needle

    def test_followup_doc_has_2line_diff(self):
        text = _read(DOC_FOLLOW)
        for needle in (
            "PR #407", "tests/151a/test_151a_ops_auth_profile.py",
            "-        allow_root_gap = 1 if not root_in_sitemap else 0",
            "+        allow_root_gap = 0",
            "root_in_sitemap", "errors 0", "silver-palace-equipment-build-guide",
        ):
            assert needle in text, needle

    def test_build_does_not_commit_dist(self):
        # 이 테스트는 소스 트리만 본다 — dist 변경 여부는 제출 전 git status 로 확인(문서 §6)
        assert DOC_237A.exists() and DOC_FOLLOW.exists()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
