#!/usr/bin/env python3
"""245-A 회귀 테스트 — 아난타 허브 크로스플레이·지원 언어 정합 + 12-16 TOP 4 가이드 실출처 대조.

    python3 -m pytest tests/245a -q

검증 층
  1) docs/245a-guide-recheck.md — 근거 URL·열람 일시·정정 표 기록
  2) Queue 1 — ananta hub(home·game_meta) 크로스플레이·지원 언어 확인값 3언어 정합
  3) Queue 2 — characters-free / boss-gate / daily-vitality / endgame-hotel
     3언어 정정(1.0 인게임 확인 동일 저항 모델) · verified_at·updated_at 2026-12-30 · source-labels 번역 완비
  4) docs 228a/229a 재계산(분포 0·4·3·21편 · 출처 254곳 · TOP 10 1~4위 12-16)
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
ANANTA = ROOT / "data" / "games" / "ananta"
DOC_245A = ROOT / "docs" / "245a-guide-recheck.md"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
LABELS = ROOT / "data" / "source-labels.json"

SLUG_CHAR = "silver-palace-characters-free"
SLUG_GATE = "silver-palace-boss-gate-guide"
SLUG_DAILY = "silver-palace-daily-vitality-farming-guide"
SLUG_HOTEL = "silver-palace-endgame-hotel-guide"
FOUR = (SLUG_CHAR, SLUG_GATE, SLUG_DAILY, SLUG_HOTEL)
LANGS = ("ko", "en", "zh-Hant")
TODAY = "2026-12-30"  # 실제 열람 2026-12-31 05:06~05:45 KST(=2026-12-30 20:06~20:45 UTC), UTC build_date 게이트로 12-30 기록

URL_220 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220"
URL_236 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236"
URL_SP = "https://silverpalace.elementagames.com/ko-kr/"
URL_FAQ = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246"
URL_NEWS = "https://silverpalace.elementagames.com/ko-kr/news"
URL_MECH = "https://www.silverpalacemeta.com/guides/combat-mechanics"
URL_STEAM = "https://store.steampowered.com/app/4814120/"


def _read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def _guide(slug: str) -> dict:
    return json.loads(_read(GUIDES / f"{slug}.json"))


def _blob(g: dict) -> str:
    return json.dumps(g, ensure_ascii=False)


def _lang_blob(g: dict, lang: str) -> str:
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
    text = _read(DOC_245A)
    assert "245-A" in text and "2026-12-30" in text
    assert "2026-12-31 05:06~05:45 KST" in text and "2026-12-30 20:06~20:45 UTC" in text
    assert "build_date" in text and "UTC" in text and "날짜 날조 0" in text
    for url in (URL_220, URL_236, URL_SP, URL_FAQ, URL_NEWS, URL_MECH, URL_STEAM):
        assert url in text, url
    for slug in FOUR:
        assert slug in text, slug
    assert "Cross-Platform Multiplayer" in text and "16 supported languages" in text
    assert "13.6%" in text and "silverpalacemeta" in text
    assert "범위 밖 메모" in text and "silver-palace-party-synergy-guide" in text


# ============================================================================ 2) Queue 1 — ananta hub
def test_ananta_home_overview_crossplay_and_languages_confirmed():
    h = json.loads(_read(ANANTA / "home.json"))
    sec = [s for s in h["panels"][0]["sections"] if s.get("kind") == "status"][0]
    assert len(sec["rows"]) == 7  # 086c 계약 유지
    assert "확인 상태" in sec["title"]["ko"] and "확인되지 않은" not in sec["title"]["ko"]
    row = {r["item"]["ko"]: r for r in sec["rows"]}
    cp = row["크로스플레이·크로스세이브"]
    vl = row["음성·자막 지원 언어"]
    assert cp["kind"] == "ok" and vl["kind"] == "ok"
    assert cp["status"]["ko"] == "확인" and vl["status"]["ko"] == "확인"
    for lang in LANGS:
        assert ("Cross-Platform Multiplayer" in cp["value"][lang] or "크로스 플랫폼 멀티플레이" in cp["value"][lang]
                or "跨平台多人" in cp["value"][lang])
        assert "16" in vl["value"][lang]
        assert "한국어" in vl["value"]["ko"] and "Korean" in vl["value"]["en"] and "韓文" in vl["value"]["zh-Hant"]
    # 다른 5행은 그대로 미확인/미발표/샘플
    assert row["요구 사양"]["kind"] == "wait" and row["설치 용량"]["kind"] == "wait"


def test_ananta_game_meta_open_questions_and_facts():
    gm = json.loads(_read(ANANTA / "game_meta.json"))
    oq = [q["id"] for q in gm["open_questions"]]
    assert "crossplay" not in oq and "voice_languages" not in oq
    assert oq == ["system_requirements", "install_size", "launch_roster"]
    facts = {f["id"]: f for f in gm["facts"]}
    for fid in ("crossplay", "voice_languages"):
        assert fid in facts, fid
        f = facts[fid]
        assert f["source_url"] == URL_STEAM
        assert f["verified_at"] == TODAY
        assert all(f["label"][l] for l in LANGS)
    assert "Cross-Platform Multiplayer" in facts["crossplay"]["label"]["en"]
    assert "16" in facts["voice_languages"]["label"]["en"]
    assert "Korean" in facts["voice_languages"]["label"]["en"]
    assert gm["updated_at"].startswith("2026-12-30")


# ============================================================================ 3) Queue 2 — 4 guides
@pytest.mark.parametrize("slug,count", [(SLUG_CHAR, 6), (SLUG_GATE, 20), (SLUG_DAILY, 16), (SLUG_HOTEL, 14)])
def test_guides_updated_and_sources_verified(slug, count):
    g = _guide(slug)
    assert g["updated_at"] == TODAY
    assert len(g["sources"]) == count
    for s in g["sources"]:
        assert s["verified_at"] == TODAY, (slug, s)
        assert s["url"].startswith("https://")
    labels = json.loads(_read(LABELS))["labels"]
    for s in g["sources"]:
        entry = labels.get(s["label"])
        assert entry and entry.get("en") and entry.get("zh-Hant"), (slug, s["label"])


def test_characters_free_guide_corrections():
    g = _guide(SLUG_CHAR)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    blob = _blob(g)
    for stale in ("속성은 보스의 저항을 피하고", "부식 약점을 가진 보스를 상대할 때",
                  "보스의 약점 속성을 맞추는 것은 역할을 갖춘 다음 문제입니다"):
        assert stale not in blob, stale
    assert "모든 적이 일곱 속성에 같은 저항" in ko
    assert "all seven attributes" in en and "七種屬性承受相同抗性" in zh
    assert "13.6%" in ko and "13.6%" in en and "13.6%" in zh
    # FAQ 무료 캐릭터 = 본문과 같은 6명 + 알프
    faq = [f for f in g["faq"] if f["q"]["ko"] == "무료로 받는 캐릭터는 누구인가요?"][0]["a"]
    for name in ("탐정", "신시아 2세", "벤담", "코델리아", "로른", "퍼소", "알프"):
        assert name in faq["ko"], name
    assert URL_MECH in [s["url"] for s in g["sources"]]


def test_boss_gate_guide_corrections():
    g = _guide(SLUG_GATE)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    blob = _blob(g)
    for stale in ("한 속성만 40%까지 올라가", "한 속성만 40% 내성이라", "피해가 60%로 깎입니다",
                  "전격(렉스·로른) 주력은 피하세요", "약점 속성 자체가 없습니다. 모든 적이 7속성에 10% 기본 내성"):
        assert stale not in blob, stale
    assert ko.count("2026-12-30 인게임 확인") >= 1
    for l in LANGS:
        lb = _lang_blob(g, l)
        assert "13.6%" in lb, l
    assert "야외 0%" in ko and "open world 0%" in en and "野外 0%" in zh
    assert "모든 적이 일곱 속성에 같은 저항" in ko
    assert "CBT2 내성" in ko and "CBT2 resist" in en and "CBT2 抗性" in zh
    assert "No weakness, no raised resistance" not in blob  # 원문은 한국어 요약으로만
    assert "추가로 높은 저항 없음" in ko
    urls = [s["url"] for s in g["sources"]]
    assert URL_MECH in urls and URL_220 in urls and URL_236 in urls
    assert len(g["sources"]) == 20
    # 라벨 교정 확인
    assert any("속성 저항 (2026-12-14 확인)" in s["label"] for s in g["sources"] if "silverpalacemeta.com/enemies" in s["url"])
    assert any("2026-12-18 갱신" in s["label"] for s in g["sources"] if s["url"].endswith("/651064"))


def test_daily_vitality_guide_source_fix():
    g = _guide(SLUG_DAILY)
    src = g["sources"]
    assert src[2]["url"] == "https://game8.co/games/Silver-Palace/archives/648851"
    assert "초보자 가이드" in src[2]["label"] and "2026-12-29" in src[2]["label"]
    assert all(s["url"] != "https://game8.co/games/Silver-Palace/archives/651064" for s in src[:3])
    # 본문 수치 계약 유지
    ko = _lang_blob(g, "ko")
    for needle in ("활력 240", "하루 6회", "3회부터 120", "주 3회", "3,000", "리액터 결정 900"):
        assert needle in ko, needle


def test_endgame_hotel_guide_corrections():
    g = _guide(SLUG_HOTEL)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    blob = _blob(g)
    assert "40%" not in blob
    for stale in ("정화 40% 내성", "연소 40% 내성", "40% 내성에 맞춰 딜러 속성만 바꾸면 됨",
                  "사고 실험에서 내성 보고 팀 나누기", "호텔 등장 보스의 40% 내성"):
        assert stale not in blob, stale
    assert "모든 적이 일곱 속성에 같은 저항" in ko
    assert "13.6%" in ko and "13.6%" in en and "13.6%" in zh
    assert "any carry attribute can go to either boss" in en
    assert URL_MECH in [s["url"] for s in g["sources"]]
    assert len(g["sources"]) == 14


# ============================================================================ 4) docs 재계산
def test_priority_docs_recomputed():
    rows = []
    for p in sorted(GUIDES.glob("*.json")):
        d = json.loads(_read(p))
        vs = [str(s.get("verified_at") or "")[:10] for s in d.get("sources") or []]
        vs = [v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
        lm = max([str(d.get("updated_at"))[:10]] + vs)
        rows.append({"slug": d["slug"], "title": d["title"]["ko"], "lastmod": lm, "minv": min(vs), "n": len(d["sources"])})
    rows.sort(key=lambda r: (r["lastmod"], r["minv"], -r["n"], r["slug"]))
    from collections import Counter
    dist = Counter(r["lastmod"] for r in rows)
    # 250-A: 12-24 마지막 3편이 12-31 로 올라 0·0·0·21·7편, 출처 265곳
    assert dist["2026-12-15"] == 0 and dist["2026-12-16"] == 0 and dist["2026-12-24"] == 0
    assert dist["2026-12-30"] == 21 and dist["2026-12-31"] == 7
    assert sum(r["n"] for r in rows) == 265
    assert [r["slug"] for r in rows[:3]] == [
        "silver-palace-equipment-build-guide", "gta-6-release-map-characters-guide",
        "silver-palace-district-exploration-guide"]
    assert [r["slug"] for r in rows[3:7]] == [
        "new-releases-2027", "silver-palace-gacha-pity-system-guide",
        "silver-palace-reroll-banner-guide", "silver-palace-boss-gate-guide"]
    assert [r["slug"] for r in rows[21:]] == [
        "genshin-starrail-wuwa-stamina-routine-guide", "silver-palace-party-synergy-guide",
        "silver-palace-thinking-experiment-guide", "silver-palace-weapons-implements-guide",
        "silver-palace-reroll-tier-guide", "maplestory-weekly-boss-crystal-guide",
        "lol-aram-mayhem-augment-guide"]
    rank = {r["slug"]: i + 1 for i, r in enumerate(rows)}
    assert rank[SLUG_GATE] == 7 and rank[SLUG_DAILY] == 9 and rank[SLUG_HOTEL] == 10 and rank[SLUG_CHAR] == 14

    t229 = _read(DOC_229A)
    for tok in ("2026-12-15 0편", "2026-12-16 0편", "2026-12-24 0편", "2026-12-30 21편", "2026-12-31 7편", "245-A 갱신", "247-A 갱신", "250-A 갱신"):
        assert tok in t229, tok
    sec = t229.split("### TOP 10", 1)[1].split("\n---", 1)[0]
    tbl = [[c.strip() for c in ln.strip("|").split("|")] for ln in sec.splitlines() if re.match(r"^\|\s*\d+\s*\|", ln)]
    assert len(tbl) == 10
    for i, (cells, exp) in enumerate(zip(tbl, rows[:10]), 1):
        assert int(cells[0]) == i and cells[1] == f"`{exp['slug']}`" and cells[3] == exp["lastmod"]
        assert int(cells[4]) == exp["n"]

    t228 = _read(DOC_228A)
    t228_rows = [ln for ln in t228.splitlines() if re.match(r"^\|\s*\d+\s*\|\s*`", ln)]
    assert len(t228_rows) == 28
    assert "245-A 갱신" in t228 and "247-A 갱신" in t228 and "250-A 갱신" in t228 and "출처 합계 265곳" in t228 and "2026-12-16: 0편" in t228 and "2026-12-24: 0편" in t228
    for ln, exp in zip(t228_rows, rows):
        c = [x.strip() for x in ln.strip("|").split("|")]
        assert c[1].strip("`") == exp["slug"] and c[3] == exp["lastmod"] and int(c[5]) == exp["n"]
    heads = [ln for ln in t228.splitlines() if re.match(r"^\*\*\d+\. `", ln)]
    assert len(heads) == 28
    for h, exp in zip(heads, rows):
        slug = re.match(r"^\*\*\d+\. `([^`]+)`", h).group(1)
        assert slug == exp["slug"], (h, exp["slug"])
    assert heads[9].startswith("**10. `silver-palace-endgame-hotel-guide`")
    assert heads[11].startswith("**12. `silver-palace-beginner-progression-guide`")
    assert heads[12].startswith("**13. `silver-palace-combat-reactions-team-guide`")
    assert heads[13].startswith("**14. `silver-palace-characters-free`")
    assert heads[20].startswith("**21. `ananta-nova-city-map-guide`")


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
