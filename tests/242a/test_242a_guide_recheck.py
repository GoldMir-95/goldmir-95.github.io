#!/usr/bin/env python3
"""242-A 회귀 테스트 — 잔여 12-15 가이드 최상위 3편 실출처 대조·정정.

    python3 -m pytest tests/242a -q

검증 층
  1) docs/242a-guide-recheck.md — 근거 URL·열람 일시·정정 표 기록
  2) ananta-beginner-guide — 사전 예약 달성 보상 공개 · Steam 지원 언어 16종 · Cross-Platform Multiplayer · 사양 TBD (3언어)
  3) silver-palace-launch-platform-checklist — 출시 기념 우편 지급 조건 06:59:59 KST · 수령 후 30일 · 다운로드 버튼 6종 (3언어)
  4) silver-palace-world-detective-combat — 섬광 신호 공식 매뉴얼 II · 다음 버전 「지난날의 소망과 첫눈」/Of Bygone Dreams and First Snow ·
     1.0 명칭 통일(Burned to Cinders / 焚盡灰姑娘) (3언어)
  5) 출처 verified_at/updated_at · 신규 공식 소스 · source-labels.json en/zh-Hant 번역 완비
  6) docs 228a/229a 재계산(분포 4·11·3·7·3편 · 12-31 3편 = 26~28순위)
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUIDES = ROOT / "data" / "guides"
DOC_242A = ROOT / "docs" / "242a-guide-recheck.md"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
LABELS = ROOT / "data" / "source-labels.json"

SLUG_A = "ananta-beginner-guide"
SLUG_B = "silver-palace-launch-platform-checklist"
SLUG_C = "silver-palace-world-detective-combat"
LANGS = ("ko", "en", "zh-Hant")
TODAY = "2026-12-30"  # 실제 열람 2026-12-31 02:22~02:44 KST(=2026-12-30 17:22~17:44 UTC), UTC build_date 게이트로 12-30 기록

URL_318 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=318"
URL_220 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220"
URL_236 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236"
URL_258 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=258"
URL_210 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=210"
URL_376 = "https://silverpalace.elementagames.com/en-us/newsDetail?id=376"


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
    text = _read(DOC_242A)
    assert "242-A" in text and "2026-12-30" in text
    # 실제 열람 시각(KST)과 UTC build_date 게이트로 12-30 기록한 이유를 1줄 명시
    assert "2026-12-31 02:22~02:44 KST" in text and "build_date" in text and "UTC" in text
    for url in (
        "https://www.anantagame.com/",
        "https://prtimes.jp/main/html/rd/p/000000668.000071247.html",
        "https://store.steampowered.com/app/4814120/",
        "https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd",
        "https://gamerstogether.cz/en/ananta-characters/",
        "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246",
        "https://silverpalace.elementagames.com/special/gift/",
        "https://silverpalace.elementagames.com/en-us/newsDetail?id=244",
        "https://zdnet.co.kr/view/?no=20261214165215",
        "https://biztribune.co.kr/news/articleView.html?idxno=364309",
        URL_318, URL_220, URL_236, URL_258, URL_210, URL_376,
    ):
        assert url in text, url
    for slug in (SLUG_A, SLUG_B, SLUG_C):
        assert slug in text
    assert "열람" in text and "228-A §3" in text


# ============================================================================ 2) ananta-beginner-guide
def test_ananta_beginner_guide_updates():
    g = _guide(SLUG_A)
    assert g["updated_at"] == TODAY
    for slug_lang, tokens in {
        "ko": ["사전 예약 달성 보상", "1,500만", "골벤 코인 ×10,000", "16종", "크로스 플랫폼 멀티플레이", "TBD"],
        "en": ["Pre-Registration Milestones", "10K Golvent", "16 supported languages", "Cross-Platform Multiplayer", "TBD"],
        "zh-Hant": ["預約里程碑", "金約幣 × 10,000", "16 種支援語言", "跨平台多人", "TBD"],
    }.items():
        blob = _lang_blob(g, slug_lang)
        for tk in tokens:
            assert tk in blob, (slug_lang, tk)
    blob = _blob(g)
    # 이전의 '미공개' 서술 제거
    for stale in ("보상 내용은 미공개", "the rewards are unannounced", "獎勵內容尚未公布",
                  "음성·자막 지원 언어, 크로스플레이·크로스세이브",
                  "voice and text languages, and crossplay or cross-save",
                  "語音與字幕語言、跨平台連線與存檔"):
        assert stale not in blob, stale
    # 확인되지 않은 것으로 남긴 것(사양·용량·크로스세이브)
    assert "크로스세이브" in _lang_blob(g, "ko")
    assert "cross-save" in _lang_blob(g, "en")
    assert "跨平台存檔" in _lang_blob(g, "zh-Hant")


# ============================================================================ 3) silver-palace-launch-platform-checklist
def test_launch_platform_checklist_mail_deadline_fix():
    g = _guide(SLUG_B)
    assert g["updated_at"] == TODAY
    for lang in LANGS:
        lb = _lang_blob(g, lang)
        assert "06:59:59" in lb, lang
        assert "30" in lb, lang
    assert "2027년 1월 25일 06:59:59(KST)" in _lang_blob(g, "ko")
    assert "January 25, 2027 at 06:59:59 KST" in _lang_blob(g, "en")
    assert "2027 年 1 月 25 日 06:59:59（KST）" in _lang_blob(g, "zh-Hant")
    blob = _blob(g)
    # 이전의 '수령 기한 = 1월 25일 05:59 UTC+8' 서술 제거
    for stale in ("우편 수령 기한은 2027년 1월 25일 05:59(UTC+8)",
                  "The mail claim deadline is January 25, 2027 at 05:59 (UTC+8)",
                  "郵件領取期限為 2027 年 1 月 25 日 05:59（UTC+8）"):
        assert stale not in blob, stale
    # FAQ 도 같은 기준
    for q in g["faq"]:
        if "지금 시작해도" in q["q"]["ko"]:
            assert "06:59:59" in q["a"]["ko"] and "06:59:59" in q["a"]["en"] and "06:59:59" in q["a"]["zh-Hant"]
    # 공식 다운로드 버튼 6종 안내
    assert "Google Play Games" in _lang_blob(g, "ko")
    assert "Google Play Games" in _lang_blob(g, "en")
    assert "Google Play Games" in _lang_blob(g, "zh-Hant")
    assert len(g["sources"]) == 6
    assert any(s["url"] == URL_318 for s in g["sources"])


# ============================================================================ 4) silver-palace-world-detective-combat
def test_world_detective_combat_corrections():
    g = _guide(SLUG_C)
    assert g["updated_at"] == TODAY
    blob = _blob(g)
    for stale in ("테스트·커뮤니티 기준", "based on tests and community findings", "依測試與社群基準",
                  "다음 버전의 세부 콘텐츠, 신규 캐릭터 명단, 멀티플레이 콘텐츠의 일정은 공식 공지로 확인되지 않았습니다",
                  "Ashen Cinderella", "灰燼仙蒂瑞拉", "灰燼仙履奇緣", "灰燼Cinderella",
                  "다음 버전은 2027년 1월 25일에 시작됩니다."):
        assert stale not in blob, stale
    ko, en, zh = _lang_blob(g, "ko"), _lang_blob(g, "en"), _lang_blob(g, "zh-Hant")
    # 공식 매뉴얼 II 인용
    assert "탐정 실전 매뉴얼 II" in ko and "Detective's Field Manual II" in en and "偵探實戰手冊 II" in zh
    # 다음 버전 공식 명칭·시각·기간
    assert "지난날의 소망과 첫눈" in ko and "Of Bygone Dreams and First Snow" in en and "舊願與新雪" in zh
    assert "06:59(KST)" in ko and "06:59 KST" in en and "06:59 KST" in zh
    assert "24일" in ko and "24 days" in en and "24 天" in zh
    # 01-04 중간 갱신(공식 일정표)
    assert "사랑과 낙화" in ko and "핏빛 성상에 피어난 장미" in ko
    assert "January 4" in en and "Red Rose" in en
    # 1.0 명칭 통일
    assert "Burned to Cinders" in en and "焚盡灰姑娘" in zh
    # 신규 공식 소스 5곳
    urls = {s["url"] for s in g["sources"]}
    for u in (URL_220, URL_236, URL_258, URL_210, URL_376):
        assert u in urls, u
    assert len(g["sources"]) == 10


# ============================================================================ 5) 출처 날짜·라벨
@pytest.mark.parametrize("slug", [SLUG_A, SLUG_B, SLUG_C])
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


def test_priority_docs_recomputed():
    rows = []
    for p in sorted(GUIDES.glob("*.json")):
        d = json.loads(_read(p))
        vs = [str(s.get("verified_at") or "")[:10] for s in d.get("sources") or []]
        vs = [v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
        lm = max([str(d.get("updated_at"))[:10]] + vs)
        rows.append({"slug": d["slug"], "lastmod": lm, "minv": min(vs), "n": len(d["sources"])})
    rows.sort(key=lambda r: (r["lastmod"], r["minv"], -r["n"], r["slug"]))
    # 250-A: 12-24 마지막 3편이 12-31 로 올라 분포 0·0·0·21·7편 (28/28편 100% 최신화)
    assert [r["slug"] for r in rows[-7:]] == ["genshin-starrail-wuwa-stamina-routine-guide",
                                              "silver-palace-party-synergy-guide",
                                              "silver-palace-thinking-experiment-guide",
                                              "silver-palace-weapons-implements-guide",
                                              "silver-palace-reroll-tier-guide",
                                              "maplestory-weekly-boss-crystal-guide",
                                              "lol-aram-mayhem-augment-guide"]
    from collections import Counter
    dist = Counter(r["lastmod"] for r in rows)
    assert dist["2026-12-15"] == 0 and dist["2026-12-16"] == 0 and dist["2026-12-24"] == 0
    assert dist["2026-12-30"] == 21 and dist["2026-12-31"] == 7
    assert sum(r["n"] for r in rows) == 265

    t229 = _read(DOC_229A)
    for tok in ("2026-12-15 0편", "2026-12-16 0편", "2026-12-24 0편", "2026-12-30 21편", "2026-12-31 7편"):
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
    assert "`lol-aram-mayhem-augment-guide`" in t228_rows[-1] and "2026-12-31" in t228_rows[-1]
    assert "`maplestory-weekly-boss-crystal-guide`" in t228_rows[-2] and "2026-12-31" in t228_rows[-2]
    assert "`silver-palace-reroll-tier-guide`" in t228_rows[-3] and "2026-12-31" in t228_rows[-3]
    assert "`genshin-starrail-wuwa-stamina-routine-guide`" in t228_rows[-7] and "2026-12-31" in t228_rows[-7]
    for ln, exp in zip(t228_rows[:10], rows[:10]):
        c = [x.strip() for x in ln.strip("|").split("|")]
        assert c[1].strip("`") == exp["slug"] and c[3] == exp["lastmod"] and int(c[5]) == exp["n"]
    # 상세 순서 헤더: 22=genshin · 23=party-synergy · 24=thinking-experiment · 25=weapons · 26=reroll-tier · 27=maplestory · 28=lol (250-A 현행)
    heads = [ln for ln in t228.splitlines() if re.match(r"^\*\*\d+\. `", ln)]
    assert len(heads) == 28
    assert heads[21].startswith("**22. `genshin-starrail-wuwa-stamina-routine-guide`")
    assert heads[22].startswith("**23. `silver-palace-party-synergy-guide`")
    assert heads[23].startswith("**24. `silver-palace-thinking-experiment-guide`")
    assert heads[24].startswith("**25. `silver-palace-weapons-implements-guide`")
    assert heads[25].startswith("**26. `silver-palace-reroll-tier-guide`")
    assert heads[26].startswith("**27. `maplestory-weekly-boss-crystal-guide`")
    assert heads[-1].startswith("**28. `lol-aram-mayhem-augment-guide`")
    assert "250-A 갱신" in t228

if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
