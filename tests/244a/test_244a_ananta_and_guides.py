#!/usr/bin/env python3
"""244-A 회귀 테스트 — 아난타 허브 사전예약 동기화 + 12-16 TOP 3 가이드 실출처 대조.

    python3 -m pytest tests/244a -q

검증 층
  1) docs/244a-guide-recheck.md — 근거 URL·열람 일시·정정 표 기록
  2) Queue 1 — ananta hub(game_meta·home·updates) 34,313,774명·마일스톤 6단계·공식 URL 동기화,
     ananta-preregistration-guide 허브 안내 문단 교체
  3) Queue 2 — boss-combat-guide / beginner-progression-guide / combat-reactions-team-guide
     3언어 정정 · verified_at·updated_at 2026-12-30 · source-labels 번역 완비
  4) docs 228a/229a 재계산(분포 0·8·3·17편 · 출처 251곳 · TOP 10 1~8위 12-16)
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
ANANTA = ROOT / "data" / "games" / "ananta"
DOC_244A = ROOT / "docs" / "244a-guide-recheck.md"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
LABELS = ROOT / "data" / "source-labels.json"

SLUG_BOSS = "silver-palace-boss-combat-guide"
SLUG_BEGIN = "silver-palace-beginner-progression-guide"
SLUG_REACT = "silver-palace-combat-reactions-team-guide"
SLUG_PRE = "ananta-preregistration-guide"
THREE = (SLUG_BOSS, SLUG_BEGIN, SLUG_REACT)
LANGS = ("ko", "en", "zh-Hant")
TODAY = "2026-12-30"  # 실제 열람 2026-12-31 04:24~04:38 KST(=2026-12-30 19:24~19:38 UTC), UTC build_date 게이트로 12-30 기록
COUNT = "34,313,774"
OLD_COUNT = "26,450,491"

URL_220 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220"
URL_236 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236"
URL_SP = "https://silverpalace.elementagames.com/ko-kr/"
URL_FAQ = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246"
URL_META_COMBAT = "https://www.silverpalacemeta.com/guides/combat"
URL_META_MECH = "https://www.silverpalacemeta.com/guides/combat-mechanics"
URL_META_TE = "https://www.silverpalacemeta.com/guides/thought-experiment"
URL_OFFICIAL_ANANTA = "https://www.anantagame.com/"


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
    text = _read(DOC_244A)
    assert "244-A" in text and "2026-12-30" in text
    assert "2026-12-31 04:24~04:38 KST" in text and "2026-12-30 19:24~19:38 UTC" in text
    assert "build_date" in text and "UTC" in text and "날짜 날조 0" in text
    for url in (URL_220, URL_236, URL_SP, URL_FAQ, URL_META_COMBAT, URL_META_MECH,
                URL_META_TE, URL_OFFICIAL_ANANTA):
        assert url in text, url
    for slug in (SLUG_BOSS, SLUG_BEGIN, SLUG_REACT, SLUG_PRE):
        assert slug in text, slug
    assert "34,313,774" in text and "Pre-Registration Milestones" in text
    assert "2180" not in text  # sanity: no stray placeholder
    assert "범위 밖 메모" in text


# ============================================================================ 2) Queue 1 — ananta hub
def test_ananta_game_meta_prereg_synced():
    gm = json.loads(_read(ANANTA / "game_meta.json"))
    pr = gm["preregistration"]
    assert pr["count"] == 34313774
    assert pr["as_of"] == "2026-12-30T19:25:00Z"
    assert pr["source_url"] == URL_OFFICIAL_ANANTA
    assert "evergamer" not in pr["source_url"]
    assert pr["status"] == "confirmed"
    ms = pr["milestones"]
    assert len(ms) == 6
    reg = [(m["target"], m["reached"], m["rewards"]) for m in ms if m.get("kind") != "social_followers"]
    assert reg == [
        (15000000, True, "10K Golvent"),
        (20000000, True, "10 Clothing Dye"),
        (25000000, True, "1 Profile Card"),
        (30000000, True, "100 Jillion Vouchers"),
        (35000000, False, "Character Outfit"),
    ]
    social = [m for m in ms if m.get("kind") == "social_followers"][0]
    assert social["target"] == 7000000 and social["rewards"] == "1 Car Paint Selector"
    assert all(m.get("rewards") != "not_announced" for m in ms)
    assert "not_announced" not in json.dumps(pr)
    # history: 17M + 26,450,491 (이전 카운터) 보존
    hist = {h["count"] for h in pr["history"]}
    assert {17000000, 26450491} <= hist
    assert gm["updated_at"].startswith("2026-12-30")
    fact = [f for f in gm["facts"] if f["id"] == "prereg"][0]
    assert COUNT in fact["label"]["ko"] and COUNT in fact["label"]["en"] and COUNT in fact["label"]["zh-Hant"]
    assert fact["source_url"] == URL_OFFICIAL_ANANTA and fact["verified_at"] == TODAY
    assert OLD_COUNT not in json.dumps(fact, ensure_ascii=False)


def test_ananta_home_prereg_synced():
    h = json.loads(_read(ANANTA / "home.json"))
    assert h["updated_at"] == TODAY
    spec = [s for s in h["hero"]["specs"] if s["id"] == "prereg"][0]
    for l in LANGS:
        assert spec["value"][l] == COUNT, l
    assert "04:25" in spec["note"]["ko"] and "2026-12-31" in spec["note"]["ko"]
    rail_urls = [l["url"] for l in h["rail"]["links"]]
    assert all("evergamer" not in u for u in rail_urls)
    assert URL_OFFICIAL_ANANTA in rail_urls
    prep = [p for p in h["panels"] if p["id"] == "prep"][0]
    item = [it for grp in prep["groups"] for it in grp["items"] if it["id"] == "prereg"][0]
    for l in LANGS:
        assert COUNT in item["detail"][l], l
    assert "3,000만" in item["detail"]["ko"] and "3,500만" in item["detail"]["ko"]
    assert OLD_COUNT not in json.dumps(h, ensure_ascii=False)
    assert "11월 9일" not in json.dumps(h, ensure_ascii=False)


def test_ananta_updates_editorial_added():
    u = json.loads(_read(ANANTA / "updates.json"))
    assert u["items"][0]["id"].startswith("steam_news:")  # 121a items[0] 계약 유지
    hit = [it for it in u["items"] if it["id"] == "editorial:2026-12-31-prereg-milestones"]
    assert len(hit) == 1
    it = hit[0]
    assert it["published_at"] == "2026-12-30T19:25:00Z"
    assert COUNT in it["summary"]["ko"] and COUNT in it["summary"]["en"] and COUNT in it["summary"]["zh-Hant"]
    assert "3,000만" in it["summary"]["ko"]


def test_prereg_guide_hub_note_now_matches_hub():
    g = _guide(SLUG_PRE)
    ko = _lang_blob(g, "ko")
    en = _lang_blob(g, "en")
    zh = _lang_blob(g, "zh-Hant")
    assert COUNT in ko and COUNT in en and COUNT in zh
    assert "허브" in ko and "hub" in en and "專區" in zh
    assert OLD_COUNT not in _blob(g)
    # 본문의 03:31 KST 값은 그대로(관측 기록 유지)
    assert "34,313,089" in ko


# ============================================================================ 3) Queue 2 — 3 guides dates & corrections
@pytest.mark.parametrize("slug", THREE)
def test_guides_updated_and_sources_verified(slug):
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


def test_boss_combat_guide_corrections():
    g = _guide(SLUG_BOSS)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    blob = _blob(g)
    # 처형 파티 버프 없음 · 약화는 호텔 전용
    for blob_l, needle in ((ko, "파티 전체 피해 증가 버프를 주지 않으며"), (ko, "힐베르트 호텔 전용"),
                           (en, "does not grant a party-wide damage buff"), (en, "Hilbert's Hotel"),
                           (zh, "不會給予全隊傷害增益"), (zh, "Hilbert's Hotel")):
        assert needle in blob_l, needle
    for stale in ("파티 전체 피해 증가 버프와 실버드립을 주고", "파티 버프는 누가 넣든 똑같이 붙습니다",
                  "약화 상태에서는 방어력이 낮아지고", "4. 약화", "방어력이 낮고 공명이 빨리 차는 구간"):
        assert stale not in blob, stale
    # 1.0 전 속성 동일 저항
    assert "2026-12-30 인게임 확인" in ko and ("모든 속성이 같은 저항" in ko or "속성 저항이 모두 같아" in ko)
    assert "13.6%" in ko and "13.6%" in en and "13.6%" in zh
    assert "13.6%" in json.dumps(g, ensure_ascii=False)
    for stale in ("연소 40% 내성이라", "전격 40% 내성이라", "정화 40% 내성이라", "40% 내성 속성만 피하는",
                  "보스마다 40% 내성 속성 하나", "40% 내성 속성을 주력으로 데려가기"):
        assert stale not in blob, stale
    # 사고 실험 해금 정정
    assert "2막 3절 「모두 밝혀지다」" in ko and "All Becomes Clear" in en and "All Becomes Clear" in zh
    assert "2막 2장" not in ko and "치안대" not in ko
    # 출처: 16곳 · 전투 시스템 소스 추가 · 라벨 이름
    urls = [s["url"] for s in g["sources"]]
    assert len(urls) == 16 and URL_META_COMBAT in urls and URL_220 in urls and URL_236 in urls
    assert "CBT2 내성" in ko and "CBT2 resist" in en and "CBT2 抗性" in zh


def test_beginner_progression_guide_corrections():
    g = _guide(SLUG_BEGIN)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    # 활력 리필 1~2회 60 · 3회부터 120 · 하루 6회
    assert "하루 6회" in ko and "3회차부터는 120" in ko
    assert "six times a day" in en and "120" in en
    assert "六次" in zh
    # 도시 순찰 과제 10행
    daily = [s for s in g["sections"] if s["id"] == "daily-100-steps"][0]
    table = [b for b in daily["blocks"] if b.get("type") == "table"][0]
    assert len(table["rows"]) == 10
    labels = [r[0]["ko"] for r in table["rows"]]
    assert "재료 3개 수집" in labels and "소모품 1회 사용" in labels
    # 해결된 open-question 삭제·100스텝 보상 참고값
    oq = [s for s in g["sections"] if s["id"] == "open-questions"][0]
    oq_text = json.dumps(oq, ensure_ascii=False)
    assert "활력 리필 가격이 같은 날 몇 번까지" not in oq_text
    assert "리액터 결정 50개" in oq_text and "1,500" in oq_text
    # 기존 계약 문구 유지(149a)
    for needle in ("「정신 돌파」 승급 시험", "접속 20 + 활력 150 소모 60 + 궁극기 3회 20"):
        assert needle in ko, needle
    assert len(g["sources"]) == 8


def test_combat_reactions_guide_corrections():
    g = _guide(SLUG_REACT)
    ko, en, zh = (_lang_blob(g, l) for l in LANGS)
    blob = _blob(g)
    # 처형 파티 버프 없음 · 약화 → 처형 뒤 교대
    assert "파티 전체 버프가 없습니다" in ko and "no party-wide buff" in en and "不會給予全隊增益" in zh
    assert "4. 처형 뒤 교대" in ko and "Swap after the Execution" in en and "處決後換人" in zh
    for stale in ("파티 전체 피해 증가와 실버드립", "파티 전체 피해 증가는 누가 넣어도",
                  "4. 약화", "약화 구간에 궁극기", "반쯤 찬 게이지는 아무 효과도"):
        assert stale not in blob, stale
    # 공명 게이지 비감소
    assert "게이지는 줄어들지 않으니" in ko and "do not drain" in en and "不會衰減" in zh
    # 저항 차등 없음
    assert "모든 적이 일곱 속성에 같은 저항" in ko and "13.6%" in ko
    assert "all seven attributes equally" in en and "13.6%" in zh
    # 매뉴얼 이름 교정
    assert "탐정의 현장 매뉴얼" not in blob
    assert "「탐정 실전 매뉴얼 I」" in ko
    # 출처 8곳 · 라벨 교정 · 전투 메커니즘 신규
    urls = [s["url"] for s in g["sources"]]
    assert len(urls) == 8 and URL_META_MECH in urls and URL_META_COMBAT in urls
    combat_src = [s for s in g["sources"] if s["url"] == URL_META_COMBAT][0]
    assert "2026-12-30 인게임 확인" in combat_src["label"] and "공식" not in combat_src["label"]


def test_new_source_labels_translated():
    labels = json.loads(_read(LABELS))["labels"]
    for key in ("Silver Palace Meta 전투 시스템 — 스턴·처형·공명 (2026-12-30 인게임 확인)",
                "Silver Palace Meta 전투 메커니즘 — 상태 효과 (2026-12-30 인게임 확인)"):
        e = labels.get(key)
        assert e and e.get("en") and e.get("zh-Hant"), key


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
    assert dist["2026-12-15"] == 0 and dist["2026-12-16"] == 8 and dist["2026-12-24"] == 3
    assert dist["2026-12-30"] == 17 and "2026-12-31" not in dist
    assert sum(r["n"] for r in rows) == 251
    assert [r["slug"] for r in rows[:8]] == [
        "silver-palace-characters-free", "silver-palace-boss-gate-guide",
        "silver-palace-daily-vitality-farming-guide", "silver-palace-endgame-hotel-guide",
        "silver-palace-thinking-experiment-guide", "silver-palace-party-synergy-guide",
        "silver-palace-reroll-tier-guide", "silver-palace-weapons-implements-guide"]
    assert [r["slug"] for r in rows[8:11]] == [
        "genshin-starrail-wuwa-stamina-routine-guide", "maplestory-weekly-boss-crystal-guide",
        "lol-aram-mayhem-augment-guide"]
    rank = {r["slug"]: i for i, r in enumerate(rows)}
    assert rank[SLUG_BOSS] == 17 and rank[SLUG_BEGIN] == 19 and rank[SLUG_REACT] == 20

    t229 = _read(DOC_229A)
    for tok in ("2026-12-15 0편", "2026-12-16 8편", "2026-12-24 3편", "2026-12-30 17편", "244-A 갱신"):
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
    assert "244-A 갱신" in t228 and "출처 합계 251곳" in t228
    for ln, exp in zip(t228_rows, rows):
        c = [x.strip() for x in ln.strip("|").split("|")]
        assert c[1].strip("`") == exp["slug"] and c[3] == exp["lastmod"] and int(c[5]) == exp["n"]
    heads = [ln for ln in t228.splitlines() if re.match(r"^\*\*\d+\. `", ln)]
    assert len(heads) == 28
    for h, exp in zip(heads, rows):
        slug = re.match(r"^\*\*\d+\. `([^`]+)`", h).group(1)
        assert slug == exp["slug"], (h, exp["slug"])
    assert heads[17].startswith("**18. `silver-palace-boss-combat-guide`")
    assert heads[19].startswith("**20. `silver-palace-beginner-progression-guide`")
    assert heads[20].startswith("**21. `silver-palace-combat-reactions-team-guide`")


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
