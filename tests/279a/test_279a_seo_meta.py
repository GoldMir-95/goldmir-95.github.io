#!/usr/bin/env python3
"""279-A SEO 잔여 메타 경고 해소 회귀 테스트 — codes 설명 폭 · title_too_long · title_too_short · desc_too_short.

    python3 -m pytest tests/279a -q
    python3 tests/279a/test_279a_seo_meta.py

검증 층
  1) scripts/coupon_pages.py — 표시 폭 눈금(전각 2 · 그 밖 1) · _fit_desc_width 안전 절단 ·
     /codes/{genshin,starrail,wuwa}/ 레코드 설명이 80~180폭(277-A 감사 200폭 이하)에서 문장부호로 닫힘 ·
     코드 개수가 늘어도 180폭을 넘지 않음(방어 절단)
  2) 빌드된 dist/ — 277-A 감사 규칙(표시 폭 · 종결부호)으로 Before → After 실측
     · /codes/* 설명 212·217·222폭 → 168·173·178폭 (200폭 초과 3 → 0)
     · title_too_long 3 → 0 (/en/gta-6/, /maplestory/boss-crystal-calculator/, /sts2/card-character-tier/)
     · title_too_short 9 → 0 (about·contact·privacy·terms)
     · description_too_short 8 → 4 (남은 4장은 data/guides/*.json 동결 파일의 zh-Hant 원문 — 이번 범위 밖)
  3) 데이터 소스 정합 — data/tool-pages.json · docs 선언 블록 · data/games/gta-6/i18n.json ·
     data/pages.json · data/games/ananta/i18n.json 이 dist 렌더링과 일치
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
import unicodedata
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import coupon_pages as cp  # noqa: E402

# 277-A 감사(scripts/audit_seo_growth.py)와 같은 눈금·같은 임계값
TITLE_MIN_WIDTH = 20
TITLE_MAX_WIDTH = 90
TITLE_SHORT_FIXED_MAX = 60          # 279-A 가 다듬은 짧은 제목의 목표 상한
DESC_MIN_WIDTH = 80
DESC_MAX_WIDTH = 200
COUPON_DESC_TARGET = 180            # coupon_pages.DESC_DISPLAY_MAX 와 같은 값(200폭 안 20폭 여유)
TERMINAL_PUNCT = (".", "!", "?", "…", "。", "！", "？", "”", "’", '"', "'",
                  "」", "』", "】", ")", "）", "]")

# 277-A 감사(2027-01-02 · base 15350dbf · 278-A 병합 후)의 수정 전 목록
CODES_PAGES = ("/codes/genshin/", "/codes/starrail/", "/codes/wuwa/")
BEFORE_TITLE_TOO_LONG = ["/en/gta-6/", "/maplestory/boss-crystal-calculator/", "/sts2/card-character-tier/"]
BEFORE_TITLE_TOO_SHORT = ["/en/about/", "/en/contact/", "/ko/about/", "/ko/contact/", "/ko/terms/",
                          "/zh-hant/about/", "/zh-hant/contact/", "/zh-hant/privacy/", "/zh-hant/terms/"]
BEFORE_DESC_TOO_SHORT = [
    "/zh-hant/ananta/characters/", "/zh-hant/ananta/map/", "/zh-hant/contact/",
    "/zh-hant/guides/ananta-characters-explained/", "/zh-hant/guides/ananta-combat-damage-basics/",
    "/zh-hant/guides/ananta-nova-city-map-guide/", "/zh-hant/guides/new-releases-2027/",
    "/zh-hant/terms/",
]
# 남은 too_short — data/guides/*.json(동결 · #461 충돌)의 zh-Hant summary 원문이 짧다. 이번 PR 범위 밖.
FROZEN_GUIDE_TOO_SHORT = {
    "/zh-hant/guides/ananta-characters-explained/",
    "/zh-hant/guides/ananta-combat-damage-basics/",
    "/zh-hant/guides/ananta-nova-city-map-guide/",
    "/zh-hant/guides/new-releases-2027/",
}


# --------------------------------------------------------------------------- #
# 유틸 — dist 산출물 파서 (277-A 감사 규칙과 동일한 표시 폭)
# --------------------------------------------------------------------------- #
def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def norm_space(text: str) -> str:
    return " ".join((text or "").split())


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta_name: dict[str, list[str]] = {}
        self._in_title = False
        self.title_parts: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        self._tag(tag, attrs, void=False)

    def handle_startendtag(self, tag, attrs):  # noqa: ANN001
        self._tag(tag, attrs, void=True)

    def _tag(self, tag, attrs, void: bool):  # noqa: ANN001
        t = tag.lower()
        if t == "title" and not void:
            self._in_title = True
        elif t == "meta":
            a = {k.lower(): (v or "") for k, v in attrs}
            name = a.get("name", "").strip().lower()
            if name:
                self.meta_name.setdefault(name, []).append(a.get("content", ""))

    def handle_data(self, data):  # noqa: ANN001
        if self._in_title:
            self.title_parts.append(data)

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag.lower() == "title":
            self._in_title = False


def parse_dist_pages(dist: pathlib.Path = DIST) -> dict[str, dict]:
    pages: dict[str, dict] = {}
    for path in sorted(dist.rglob("*.html")):
        rel_raw = path.relative_to(dist).as_posix()
        if path.name.startswith("google"):  # 검색 소유확인 파일 — 감사 제외
            continue
        if rel_raw == "index.html":
            rel = "/"
        elif rel_raw.endswith("/index.html"):
            rel = "/" + rel_raw[: -len("index.html")]
        else:
            rel = "/" + rel_raw
        parser = _PageParser()
        try:
            parser.feed(path.read_text(encoding="utf-8", errors="replace"))
            parser.close()
        except Exception:  # noqa: BLE001
            pass
        robots = " ".join(parser.meta_name.get("robots") or []).lower()
        descs = parser.meta_name.get("description") or []
        pages[rel] = {
            "title": norm_space(html.unescape("".join(parser.title_parts))),
            "desc": norm_space(descs[0]) if descs else "",
            "noindex": "noindex" in robots,
        }
    return pages


def _dist_available() -> bool:
    return DIST.is_dir() and any(DIST.rglob("*.html"))


def _tool_title(tool_id: str) -> dict:
    tools = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))["tools"]
    return next(t for t in tools if t["id"] == tool_id)


# --------------------------------------------------------------------------- #
# 1) coupon_pages 표시 폭 도우미
# --------------------------------------------------------------------------- #
def test_display_width_ruler_matches_audit():
    assert cp.DESC_DISPLAY_MAX == COUPON_DESC_TARGET
    assert cp._display_width("가나다") == 6          # 한글 전각 = 2
    assert cp._display_width("abc") == 3             # 영문 = 1
    assert cp._display_width("。") == 2              # CJK 문장부호 = 전각
    assert cp._display_width("9개·미확인") == 1 + 2 + 1 + 6
    sample = "원신 리딤 코드를 2027-01-01 기준 공식 확인 9개·미확인 8개·만료 20개로 정리했습니다."
    assert cp._display_width(sample) == display_width(sample)


def test_fit_desc_width_keeps_short_text_and_cuts_long_at_sentence():
    short = "짧은 설명입니다."
    assert cp._fit_desc_width(short) == short
    long_text = (
        "첫 문장은 스무 폭이 넘도록 충분히 깁니다 그리고 길게 이어집니다. "
        "둘째 문장도 꽤 깁니다 여기서 내용이 계속 이어지며 조금 더 설명합니다. "
        "셋째 문장은 상한을 넘기도록 아주 길게 이어집니다 " + "추가 설명 " * 30 + "끝."
    )
    out = cp._fit_desc_width(long_text, COUPON_DESC_TARGET)
    assert display_width(out) <= COUPON_DESC_TARGET, (display_width(out), out)
    assert out.endswith(TERMINAL_PUNCT), out
    assert "…" not in out                      # 197-B: 말줄임 금지
    assert display_width(out) >= DESC_MIN_WIDTH, (display_width(out), out)
    # 문장 경계에서 잘려야 한다(문장 중간 X)
    assert out.endswith("설명합니다.") or out.endswith("이어집니다."), out


def test_fit_desc_width_fallbacks_without_sentence_boundary():
    # 띄어쓰기 없는 한자 문장 → 글자 경계, 상한 이하 + 종결부호
    cjk = "第一句很長" * 40
    out = cp._fit_desc_width(cjk, COUPON_DESC_TARGET)
    assert display_width(out) <= COUPON_DESC_TARGET, display_width(out)
    assert out.endswith(TERMINAL_PUNCT), out[-10:]
    # 영문 단어 경계 — 단어 중간에서 자르지 않는다
    en = "This is a long English description without terminal punctuation " * 6
    out_en = cp._fit_desc_width(en, COUPON_DESC_TARGET)
    assert display_width(out_en) <= COUPON_DESC_TARGET
    assert out_en.endswith(".") and " ." not in out_en
    words = set(en.split())
    assert out_en.rstrip(".").rsplit(" ", 1)[-1] in words, out_en[-30:]
    # 멱등
    assert cp._fit_desc_width(out_en, COUPON_DESC_TARGET) == out_en


# --------------------------------------------------------------------------- #
# 2) coupon_page_records — /codes/* 설명 폭
# --------------------------------------------------------------------------- #
class _DummySite:
    site_name = "TIERQ"


def test_coupon_records_description_range_and_sentence_end():
    records = cp.coupon_page_records(_DummySite())
    assert [r["game"] for r in records] == list(cp.COUPON_GAMES)
    assert len({r["description"] for r in records}) == 3
    for rec in records:
        d = rec["description"]
        w = display_width(d)
        assert DESC_MIN_WIDTH <= w <= COUPON_DESC_TARGET, (rec["game"], w, d)
        assert w <= DESC_MAX_WIDTH, (rec["game"], w)
        assert d.endswith(TERMINAL_PUNCT), (rec["game"], d[-20:])
        assert "…" not in d, rec["game"]
        # 094-A D2c 미러 — 글자 수 상한도 유지
        assert 8 < len(d) <= 180, (rec["game"], len(d))
        # 핵심 키워드·기준일이 스니펫에 남아 있다
        assert "리딤 코드" in d and "기준" in d and "공식 확인" in d, rec["game"]


def test_coupon_description_stays_under_limit_when_counts_grow():
    """코드 개수가 늘어 템플릿이 180폭을 넘어도 방어 절단으로 180폭 이하를 지킨다."""
    for game in cp.COUPON_GAMES:
        tpl = cp.PAGE_CONFIG[game]["desc_tpl"]
        grown = tpl.format(valid=99, unconf=99, expired=999, verified="2027-01-01 03:00 KST",
                           date="2027-01-01")
        fitted = cp._fit_desc_width(grown, COUPON_DESC_TARGET)
        assert display_width(fitted) <= COUPON_DESC_TARGET, (game, display_width(fitted), fitted)
        assert display_width(fitted) >= DESC_MIN_WIDTH, (game, display_width(fitted), fitted)
        assert fitted.endswith(TERMINAL_PUNCT), (game, fitted[-25:])


# --------------------------------------------------------------------------- #
# 3) 빌드된 dist — Before → After
# --------------------------------------------------------------------------- #
def test_dist_codes_meta_description_within_200():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — codes 설명 검사 skip (python3 scripts/build.py --clean 후 재실행)")
        return
    pages = parse_dist_pages()
    for rel in CODES_PAGES:
        page = pages.get(rel)
        assert page, f"페이지 없음: {rel}"
        d = page["desc"]
        w = display_width(d)
        assert w <= DESC_MAX_WIDTH, (rel, w, d)      # 277-A 감사 상한
        assert w <= COUPON_DESC_TARGET, (rel, w, d)  # 279-A 목표 상한
        assert w >= DESC_MIN_WIDTH, (rel, w, d)
        assert d.endswith(TERMINAL_PUNCT), (rel, d[-20:])
        assert "…" not in d, rel


def test_dist_titles_all_within_audit_range():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — 제목 범위 검사 skip")
        return
    pages = parse_dist_pages()
    assert len(pages) >= 161, len(pages)
    # 277-A 감사와 같은 범위: 색인 가능(noindex 아님) 페이지의 제목만 검사
    indexable = {rel: p for rel, p in pages.items() if not p["noindex"]}
    too_long = {rel: display_width(p["title"]) for rel, p in indexable.items()
                if display_width(p["title"]) > TITLE_MAX_WIDTH}
    too_short = {rel: display_width(p["title"]) for rel, p in indexable.items()
                 if display_width(p["title"]) < TITLE_MIN_WIDTH}
    assert too_long == {}, f"title_too_long(>90폭): {too_long}"
    assert too_short == {}, f"title_too_short(<20폭): {too_short}"
    # 279-A Before 목록 3장 — 이제 90폭 이하
    for rel in BEFORE_TITLE_TOO_LONG:
        t = pages[rel]["title"]
        assert display_width(t) <= TITLE_MAX_WIDTH, (rel, display_width(t), t)
        assert display_width(t) >= TITLE_MIN_WIDTH, (rel, display_width(t), t)


def test_dist_title_too_short_before_list_now_in_range():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — 짧은 제목 검사 skip")
        return
    pages = parse_dist_pages()
    seen: dict[str, str] = {}
    for rel in BEFORE_TITLE_TOO_SHORT:
        page = pages.get(rel)
        assert page, f"페이지 없음: {rel}"
        t = page["title"]
        w = display_width(t)
        assert TITLE_MIN_WIDTH <= w <= TITLE_MAX_WIDTH, (rel, w, t)
        assert w <= TITLE_SHORT_FIXED_MAX, (rel, w, t)  # 다듬은 제목은 60폭 이내
        assert rel not in seen and t not in seen.values(), (rel, t, seen.get(t))
        seen[rel] = t


def test_dist_description_too_short_reduced_to_frozen_guides_only():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — 짧은 설명 검사 skip")
        return
    pages = parse_dist_pages()
    indexable = {rel: p for rel, p in pages.items() if p["desc"] and not p["noindex"]}
    too_short = {rel for rel, p in indexable.items() if display_width(p["desc"]) < DESC_MIN_WIDTH}
    assert too_short <= FROZEN_GUIDE_TOO_SHORT, \
        f"동결 가이드 외 짧은 설명: {sorted(too_short - FROZEN_GUIDE_TOO_SHORT)}"
    # 이번 PR 로 고친 4장은 80폭 이상 + 문장부호로 닫힘
    for rel in set(BEFORE_DESC_TOO_SHORT) - FROZEN_GUIDE_TOO_SHORT:
        d = indexable[rel]["desc"]
        w = display_width(d)
        assert DESC_MIN_WIDTH <= w <= DESC_MAX_WIDTH, (rel, w, d)
        assert d.endswith(TERMINAL_PUNCT), (rel, d[-20:])


# --------------------------------------------------------------------------- #
# 4) 데이터 소스 ↔ dist 정합
# --------------------------------------------------------------------------- #
def test_tool_page_titles_data_matches_dist():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — 도구 제목 정합 검사 skip")
        return
    pages = parse_dist_pages()
    labels = {"maplestory": "메이플스토리", "sts2": "슬레이 더 스파이어 2"}
    for tid in ("maplestory-boss-crystal-calculator", "sts2-card-character-tier"):
        tool = _tool_title(tid)
        hub = tool["hub"]
        rel = f"/{hub}/{tool['slug']}/"
        expected = f"{tool['title']['ko']} · {labels[hub]} · TIERQ"
        assert pages[rel]["title"] == expected, (rel, pages[rel]["title"], expected)
        assert display_width(expected) <= TITLE_MAX_WIDTH, (rel, display_width(expected))
        # 243-B 의 글자 수 60 제약도 유지
        assert len(expected) <= 60, (rel, len(expected))


def test_gta6_en_title_data_matches_dist():
    if not _dist_available():
        print("[279a] dist/ 미빌드 — gta-6 제목 정합 검사 skip")
        return
    pages = parse_dist_pages()
    strings = json.loads((ROOT / "data/games/gta-6/i18n.json").read_text(encoding="utf-8"))["strings"]
    en = strings["meta.game.home.title"]["en"]
    assert pages["/en/gta-6/"]["title"] == f"{en} · TIERQ"
    assert display_width(pages["/en/gta-6/"]["title"]) <= TITLE_MAX_WIDTH
    # 다른 언어 제목도 감사 범위 안 — 데이터가 아니라 dist 기준으로 확인
    for rel in ("/gta-6/", "/zh-hant/gta-6/"):
        assert TITLE_MIN_WIDTH <= display_width(pages[rel]["title"]) <= TITLE_MAX_WIDTH, rel


def test_static_page_meta_sources_in_range():
    """data/pages.json · data/games/ananta/i18n.json 값 자체가 감사 범위 안(빌드 전에도 검증)."""
    pages = json.loads((ROOT / "data/pages.json").read_text(encoding="utf-8"))["pages"]
    assert set(pages) == {"about", "contact", "privacy", "terms"}
    for page_id, entry in pages.items():
        for lang in ("ko", "en", "zh-Hant"):
            t = entry["title"][lang]
            rendered = f"{t} · TIERQ"
            w = display_width(rendered)
            assert TITLE_MIN_WIDTH <= w <= TITLE_SHORT_FIXED_MAX, (page_id, lang, w, rendered)
    # 279-A 가 직접 고친 짧은 설명 2건(zh-Hant contact·terms)
    for page_id in ("contact", "terms"):
        d = pages[page_id]["description"]["zh-Hant"]
        w = display_width(d)
        assert DESC_MIN_WIDTH <= w <= DESC_MAX_WIDTH, (page_id, w)
        assert d.endswith(TERMINAL_PUNCT), (page_id, d[-12:])
    ananta = json.loads((ROOT / "data/games/ananta/i18n.json").read_text(encoding="utf-8"))["strings"]
    for key in ("meta.game.characters.desc", "meta.game.map.desc"):
        for lang in ("ko", "en", "zh-Hant"):
            d = ananta[key][lang]
            w = display_width(d)
            assert DESC_MIN_WIDTH <= w <= DESC_MAX_WIDTH, (key, lang, w)
            assert d.endswith(TERMINAL_PUNCT), (key, lang, d[-12:])


def main() -> int:
    tests = [
        test_display_width_ruler_matches_audit,
        test_fit_desc_width_keeps_short_text_and_cuts_long_at_sentence,
        test_fit_desc_width_fallbacks_without_sentence_boundary,
        test_coupon_records_description_range_and_sentence_end,
        test_coupon_description_stays_under_limit_when_counts_grow,
        test_dist_codes_meta_description_within_200,
        test_dist_titles_all_within_audit_range,
        test_dist_title_too_short_before_list_now_in_range,
        test_dist_description_too_short_reduced_to_frozen_guides_only,
        test_tool_page_titles_data_matches_dist,
        test_gta6_en_title_data_matches_dist,
        test_static_page_meta_sources_in_range,
    ]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"279a {'ok' if not failed else 'FAILED'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
