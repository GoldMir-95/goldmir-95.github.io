#!/usr/bin/env python3
"""243-A 회귀 테스트 — 잔여 12-15 가이드 마지막 4편 실출처 대조·정정 + PR #414 검수 기록.

    python3 -m pytest tests/243a -q

검증 층
  1) docs/243a-guide-recheck.md — 근거 URL·열람 일시·정정 표·PR #414 판정 기록
  2) ananta-preregistration-guide — 공식 카운터 34,313,089 · 마일스톤 보상 6단계 · Steam 언어·크로스플레이 · TBD (3언어)
  3) ananta-characters-explained · silver-palace-team-attributes-stamina · ananta-combat-damage-basics — 날짜 갱신 · 본문 유지
  4) 출처 verified_at/updated_at 2026-12-30 · source-labels.json en/zh-Hant 번역 완비
  5) docs 228a/229a 재계산(분포 0·11·3·14편 · 12-15 잔여 0편 · 12-30 14편 = 15~28순위)
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
DOC_243A = ROOT / "docs" / "243a-guide-recheck.md"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
LABELS = ROOT / "data" / "source-labels.json"

SLUG_CHAR = "ananta-characters-explained"
SLUG_PRE = "ananta-preregistration-guide"
SLUG_TEAM = "silver-palace-team-attributes-stamina"
SLUG_DMG = "ananta-combat-damage-basics"
FOUR = (SLUG_CHAR, SLUG_PRE, SLUG_TEAM, SLUG_DMG)
LANGS = ("ko", "en", "zh-Hant")
TODAY = "2026-12-30"  # 실제 열람 2026-12-31 03:29~03:40 KST(=2026-12-30 18:29~18:40 UTC), UTC build_date 게이트로 12-30 기록

URL_OFFICIAL = "https://www.anantagame.com/"
URL_PRTIMES = "https://prtimes.jp/main/html/rd/p/000000668.000071247.html"
URL_STEAM = "https://store.steampowered.com/app/4814120/"
URL_GT = "https://gamerstogether.cz/en/ananta-characters/"
URL_WIKI = "https://en.wikipedia.org/wiki/ANANTA"
URL_QUARTR = "https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd"
URL_PG = "https://www.pocketgamer.biz/ananta-sets-january-2027-launch-date-as-pre-registration-passes-17m/"
URL_SP = "https://silverpalace.elementagames.com/ko-kr/"
URL_SP_FAQ = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246"
URL_SP_NEWS = "https://silverpalace.elementagames.com/ko-kr/news"
URL_ZDNET = "https://zdnet.co.kr/view/?no=20261214165215"
URL_CALC = "https://goldmir-95.github.io/ko/ananta/tools/calculator/"


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _guide(slug: str) -> dict:
    return json.loads(_read(GUIDES / f"{slug}.json"))


def _blob(g: dict) -> str:
    return json.dumps(g, ensure_ascii=False)


def _lang_blob(g: dict, lang: str) -> str:
    """본문(sections·faq·summary)에서 해당 언어 문자열만 모은 것."""
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, list):
            for i in x:
                walk(i)
        elif isinstance(x, dict):
            for k, v in x.items():
                if k in LANGS and isinstance(v, str):
                    out.append(v)
                else:
                    walk(v)

    walk({"summary": g["summary"], "sections": g["sections"], "faq": g["faq"]})
    return "\n".join(out)


# ============================================================================ 1) 문서
def test_recheck_doc_records_evidence():
    text = _read(DOC_243A)
    assert "243-A" in text and "2026-12-30" in text
    # 실제 열람 시각(KST)과 UTC build_date 게이트로 12-30 기록한 이유를 명시
    assert "2026-12-31 03:29~03:40 KST" in text and "build_date" in text and "UTC" in text
    for url in (
        URL_OFFICIAL, URL_PRTIMES, URL_STEAM, URL_GT, URL_WIKI, URL_QUARTR, URL_PG,
        URL_SP, URL_SP_FAQ, URL_SP_NEWS, URL_ZDNET, URL_CALC,
    ):
        assert url in text, url
    for slug in FOUR:
        assert slug in text, slug
    assert "열람" in text and "228-A §3" in text
    # Queue 1 — PR #414 판정 기록
    assert "PR #414" in text and "nexa-shared-data.js" in text and "db9a197f" in text
    # 12-15 잔여 0편
    assert "2026-12-15 lastmod 잔여 0편" in text


# ============================================================================ 2) ananta-preregistration-guide
def test_preregistration_guide_corrections():
    g = _guide(SLUG_PRE)
    assert g["updated_at"] == TODAY
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    # 새 공식 카운터 값 (2026-12-31 03:31 KST = 2026-12-30 18:31 UTC)
    for blob in (ko, en, zh):
        assert "34,313,089" in blob
        assert "2026-12-31 03:31 KST" in blob or "December 31, 2026" in blob or "12 月 31 日 03:31 KST" in blob
    # 마일스톤 보상 6단계 (3언어)
    for tk in ("10K Golvent", "10 Clothing Dye", "1 Profile Card", "100 Jillion Vouchers", "Character Outfit", "1 Car Paint Selector"):
        assert tk in ko and tk in en and tk in zh, tk
    assert "골벤 코인 ×10,000" in ko and "金約幣 × 10,000" in zh
    assert "3,500만" in ko and "35 million" in en and "3,500 萬" in zh
    assert "달성" in ko and "Reached" in en and "已達成" in zh
    # Steam 지원 언어 16종 · 크로스 플랫폼 멀티플레이 · TBD
    for tk in ("16개 언어", "크로스 플랫폼 멀티플레이", "TBD"):
        assert tk in ko, tk
    for tk in ("16 supported languages", "Cross-Platform Multiplayer", "TBD"):
        assert tk in en, tk
    for tk in ("16 種語言", "跨平台多人", "TBD"):
        assert tk in zh, tk
    # 244-A: 허브도 공식 카운터 34,313,774명(2026-12-31 04:25 KST)·마일스톤 6단계로 동기화 → 11-09 값(26,450,491) 안내 문단 제거
    blob = _blob(g)
    assert "34,313,774" in ko and "허브" in ko
    assert "26,450,491" not in blob
    assert "hub" in en and "專區" in zh
    for stale in ("2,645만", "26.45 million", "2,645 萬", "945만", "9.45 million",
                  "보상 내용은 아직 공개되지 않았습니다", "The rewards are not published yet",
                  "보상 내용은 아직 공개되지", "미공개", "Not announced"):
        assert stale not in blob, stale
    # 출처: 5곳 · evergamer 제거 · anantagame.com·Steam 포함
    urls = [s["url"] for s in g["sources"]]
    assert len(g["sources"]) == 5
    assert urls[0] == URL_OFFICIAL and URL_STEAM in urls and URL_PRTIMES in urls
    assert all("evergamer" not in u for u in urls)
    assert "ananta.evergamer.com" in ko and "mgn.gg" in ko  # 리다이렉트 안내
    # FAQ 1번이 새 보상을 말한다
    faq = [f for f in g["faq"] if "사전예약하면" in f["q"]["ko"]][0]
    assert "10K Golvent" in faq["a"]["en"] and "10K Golvent" in faq["a"]["ko"] or "골벤 코인" in faq["a"]["ko"]
    assert "3,000만" in faq["a"]["ko"] and "30 million" in faq["a"]["en"]


# ============================================================================ 3) 날짜만 갱신한 3편 — 본문 유지
def test_other_three_guides_dates_only():
    char_ko = _lang_blob(_guide(SLUG_CHAR), "ko")
    for tk in ("캡틴", "태피", "잉롱", "시모어", "아이린", "빅터", "티에샨", "A.C.D.", "NCCA", "Yeet Squad"):
        assert tk in char_ko, tk
    assert "6명의 프로필" in char_ko

    team_ko = _lang_blob(_guide(SLUG_TEAM), "ko")
    for tk in ("활력 상한", "240", "자유 시간 상한", "300", "160", "100회", "80회", "50회", "Ignis", "Ferrugo"):
        assert tk in team_ko, tk

    dmg_ko = _lang_blob(_guide(SLUG_DMG), "ko")
    for tk in ("TTK", "방어 상수 K", "샘플 모드", "1000"):
        assert tk in dmg_ko, tk


# ============================================================================ 4) 출처 날짜·라벨
@pytest.mark.parametrize("slug", FOUR)
def test_sources_verified_today_and_labels_translated(slug):
    g = _guide(slug)
    assert g["updated_at"] == TODAY
    assert g["sources"]
    for s in g["sources"]:
        assert s["verified_at"] == TODAY, (slug, s)
        assert s["url"].startswith("https://")
    labels = json.loads(_read(LABELS))["labels"]
    for s in g["sources"]:
        entry = labels.get(s["label"])
        assert entry and entry.get("en") and entry.get("zh-Hant"), (slug, s["label"])


# ============================================================================ 5) 228a/229a 재계산
def test_priority_docs_recomputed():
    rows = []
    for p in sorted(GUIDES.glob("*.json")):
        d = json.loads(_read(p))
        vs = [str(s.get("verified_at") or "")[:10] for s in d.get("sources") or []]
        vs = [v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
        lm = max([str(d.get("updated_at"))[:10]] + vs)
        rows.append({"slug": d["slug"], "lastmod": lm, "minv": min(vs), "n": len(d["sources"])})
    rows.sort(key=lambda r: (r["lastmod"], r["minv"], -r["n"], r["slug"]))
    from collections import Counter
    dist = Counter(r["lastmod"] for r in rows)
    # 250-A: 12-24 마지막 3편이 12-31 로 올라 0·0·0·21·7편 (28/28편 100% 최신화)
    assert dist["2026-12-15"] == 0 and dist["2026-12-16"] == 0 and dist["2026-12-24"] == 0
    assert dist["2026-12-30"] == 21 and dist["2026-12-31"] == 7
    assert [r["slug"] for r in rows[21:]] == [
        "genshin-starrail-wuwa-stamina-routine-guide", "silver-palace-party-synergy-guide",
        "silver-palace-thinking-experiment-guide", "silver-palace-weapons-implements-guide",
        "silver-palace-reroll-tier-guide", "maplestory-weekly-boss-crystal-guide",
        "lol-aram-mayhem-augment-guide"]
    assert [r["slug"] for r in rows[:3]] == [
        "silver-palace-equipment-build-guide", "gta-6-release-map-characters-guide",
        "silver-palace-district-exploration-guide"]
    assert [r["slug"] for r in rows[17:20]] == [SLUG_CHAR, SLUG_TEAM, SLUG_DMG]
    assert sum(r["n"] for r in rows) == 265

    t229 = _read(DOC_229A)
    for tok in ("2026-12-15 0편", "2026-12-16 0편", "2026-12-24 0편", "2026-12-30 21편", "2026-12-31 7편"):
        assert tok in t229, tok
    assert "12-15 잔여 0편" in t229
    sec = t229.split("### TOP 10", 1)[1].split("\n---", 1)[0]
    tbl = [[c.strip() for c in ln.strip("|").split("|")] for ln in sec.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
    assert len(tbl) == 10
    for i, (cells, exp) in enumerate(zip(tbl, rows[:10]), 1):
        assert int(cells[0]) == i and cells[1] == f"`{exp['slug']}`" and cells[3] == exp["lastmod"]
        assert int(cells[4]) == exp["n"]

    t228 = _read(DOC_228A)
    t228_rows = [ln for ln in t228.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
    assert len(t228_rows) == 28
    assert "`lol-aram-mayhem-augment-guide`" in t228_rows[-1] and "2026-12-31" in t228_rows[-1]
    assert "`maplestory-weekly-boss-crystal-guide`" in t228_rows[-2]
    assert "`silver-palace-reroll-tier-guide`" in t228_rows[-3]
    assert "`silver-palace-weapons-implements-guide`" in t228_rows[-4]
    assert "`silver-palace-thinking-experiment-guide`" in t228_rows[-5]
    assert "`silver-palace-party-synergy-guide`" in t228_rows[-6]
    assert "`genshin-starrail-wuwa-stamina-routine-guide`" in t228_rows[-7]
    assert "`ananta-nova-city-map-guide`" in t228_rows[-8] and "2026-12-30" in t228_rows[-8]
    for ln, exp in zip(t228_rows[:10], rows[:10]):
        c = [x.strip() for x in ln.strip("|").split("|")]
        assert c[1].strip("`") == exp["slug"] and c[3] == exp["lastmod"] and int(c[5]) == exp["n"]
    heads = [ln for ln in t228.splitlines() if re.match(r"^\*\*\d+\. `", ln)]
    assert len(heads) == 28
    assert heads[0].startswith("**1. `silver-palace-equipment-build-guide`")
    assert heads[14].startswith("**15. `silver-palace-launch-platform-checklist`")
    assert heads[18].startswith(f"**19. `{SLUG_TEAM}`")
    assert heads[19].startswith(f"**20. `{SLUG_DMG}`")
    assert heads[20].startswith("**21. `ananta-nova-city-map-guide`")
    assert heads[21].startswith("**22. `genshin-starrail-wuwa-stamina-routine-guide`")
    assert heads[23].startswith("**24. `silver-palace-thinking-experiment-guide`")
    assert heads[26].startswith("**27. `maplestory-weekly-boss-crystal-guide`")
    assert heads[27].startswith("**28. `lol-aram-mayhem-augment-guide`")
    assert "243-A 갱신" in t228 and "244-A 갱신" in t228 and "245-A 갱신" in t228 and "250-A 갱신" in t228
    assert "출처 합계 265곳" in t228 and "2026-12-15: 0편" in t228 and "2026-12-24: 0편" in t228

if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
