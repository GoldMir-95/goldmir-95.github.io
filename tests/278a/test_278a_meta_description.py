#!/usr/bin/env python3
"""278-A 검색 스니펫 표시 폭 개선 — meta_description() 표시 폭 절단 회귀 테스트.

    python3 -m pytest tests/278a -q
    python3 tests/278a/test_278a_meta_description.py

검증 층
  1) 표시 폭 눈금 — 전각(한글·한자·가나)=2, 영문·숫자·기호=1 (277-A 감사와 같은 단위)
  2) 한·영·중 혼합 입력 — 상한(<= 200) 안에서 문장 경계 우선, 없으면 단어 경계 + 종결부호 마감
     · 197-B 가드 유지: 말줄임(…)을 붙이지 않습니다(og:description 포함)
     · 영문 단어·한글 어절 중간 절단 0 · 띄어쓰기 없는 한자 문장은 글자 경계 사용
     · 괄호·숫자 꼬리 처리 · 결과는 멱등(md(md(x)) == md(x))
  3) 빌드된 dist/ 162 HTML 전수 — 277-A 감사 규칙(80/200폭 · 종결부호)으로 Before → After 실측
     · description_too_long   44 → 0 (단, scripts/coupon_pages.py desc_tpl 3장은 범위 밖 allowlist)
     · description_truncated  29 → 0
     · description_too_short   8 → 8 (새로 짧아진 페이지 0)
     · description_duplicate   0
"""
from __future__ import annotations

import html
import pathlib
import re
import sys
import unicodedata
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

md = builder.Site.meta_description
dw = builder.Site.desc_display_width

# 277-A 감사(scripts/audit_seo_growth.py)와 같은 눈금·같은 종결부호 목록
DESC_MIN_WIDTH = 80
DESC_MAX_WIDTH = 200
TERMINAL_PUNCT = (".", "!", "?", "…", "。", "！", "？", "”", "’", '"', "'",
                  "」", "』", "】", ")", "）", "]")

# 277-A 감사(2027-01-02 · base 15350dbf)의 수정 전 목록 — Before → After 회귀 가드
BEFORE_TOO_LONG = [
    "/", "/calendar/", "/codes/genshin/", "/codes/starrail/", "/codes/wuwa/", "/feed/",
    "/genshin/", "/ko/", "/ko/guides/genshin-starrail-wuwa-stamina-routine-guide/",
    "/ko/guides/gta-6-release-map-characters-guide/", "/ko/guides/lol-aram-mayhem-augment-guide/",
    "/ko/guides/maplestory-weekly-boss-crystal-guide/", "/ko/guides/silver-palace-beginner-progression-guide/",
    "/ko/guides/silver-palace-characters-free/", "/ko/guides/silver-palace-combat-reactions-team-guide/",
    "/ko/guides/silver-palace-daily-vitality-farming-guide/", "/ko/guides/silver-palace-endgame-hotel-guide/",
    "/ko/guides/silver-palace-equipment-build-guide/", "/ko/guides/silver-palace-gacha-pity-system-guide/",
    "/ko/guides/silver-palace-reroll-tier-guide/", "/ko/guides/silver-palace-thinking-experiment-guide/",
    "/ko/guides/silver-palace-weapons-implements-guide/", "/ko/guides/silver-palace-world-detective-combat/",
    "/maplestory/", "/my/", "/starrail/", "/sts2/", "/wuwa/", "/zh-hant/",
    "/zh-hant/guides/genshin-starrail-wuwa-stamina-routine-guide/",
    "/zh-hant/guides/gta-6-release-map-characters-guide/",
    "/zh-hant/guides/lol-aram-mayhem-augment-guide/",
    "/zh-hant/guides/silver-palace-boss-combat-guide/",
    "/zh-hant/guides/silver-palace-boss-gate-guide/",
    "/zh-hant/guides/silver-palace-combat-reactions-team-guide/",
    "/zh-hant/guides/silver-palace-daily-vitality-farming-guide/",
    "/zh-hant/guides/silver-palace-district-exploration-guide/",
    "/zh-hant/guides/silver-palace-endgame-hotel-guide/",
    "/zh-hant/guides/silver-palace-equipment-build-guide/",
    "/zh-hant/guides/silver-palace-gacha-pity-system-guide/",
    "/zh-hant/guides/silver-palace-reroll-banner-guide/",
    "/zh-hant/guides/silver-palace-thinking-experiment-guide/",
    "/zh-hant/guides/silver-palace-weapons-implements-guide/",
    "/zh-hant/guides/silver-palace-world-detective-combat/",
]
BEFORE_TRUNCATED = [
    "/en/", "/en/about/", "/en/gta-6/", "/en/guides/genshin-starrail-wuwa-stamina-routine-guide/",
    "/en/guides/lol-aram-mayhem-augment-guide/", "/en/guides/maplestory-weekly-boss-crystal-guide/",
    "/en/guides/silver-palace-beginner-progression-guide/", "/en/guides/silver-palace-boss-combat-guide/",
    "/en/guides/silver-palace-boss-gate-guide/", "/en/guides/silver-palace-combat-reactions-team-guide/",
    "/en/guides/silver-palace-district-exploration-guide/", "/en/guides/silver-palace-equipment-build-guide/",
    "/en/guides/silver-palace-launch-platform-checklist/", "/en/guides/silver-palace-reroll-banner-guide/",
    "/en/guides/silver-palace-reroll-tier-guide/", "/en/guides/silver-palace-team-attributes-stamina/",
    "/en/guides/silver-palace-thinking-experiment-guide/", "/en/guides/silver-palace-weapons-implements-guide/",
    "/en/guides/silver-palace-world-detective-combat/", "/en/terms/", "/feed/", "/genshin/",
    "/ko/guides/gta-6-release-map-characters-guide/", "/ko/guides/silver-palace-daily-vitality-farming-guide/",
    "/ko/guides/silver-palace-thinking-experiment-guide/", "/ko/guides/silver-palace-weapons-implements-guide/",
    "/maplestory/", "/zh-hant/guides/silver-palace-daily-vitality-farming-guide/",
    "/zh-hant/guides/silver-palace-weapons-implements-guide/",
]
BEFORE_TOO_SHORT = [
    "/zh-hant/ananta/characters/", "/zh-hant/ananta/map/", "/zh-hant/contact/",
    "/zh-hant/guides/ananta-characters-explained/", "/zh-hant/guides/ananta-combat-damage-basics/",
    "/zh-hant/guides/ananta-nova-city-map-guide/", "/zh-hant/guides/new-releases-2027/",
    "/zh-hant/terms/",
]
# 범위 밖 allowlist: scripts/coupon_pages.py 의 desc_tpl 이 자체 렌더(meta_description 미경유).
# 후속 PR 에서 이 모듈을 Site.meta_description 으로 연결하면 빈 집합이 되어도 통과한다.
OUT_OF_SCOPE_TOO_LONG = set()  # rehearsal: 279-A(#468) /codes/ 설명 해소로 범위 밖 예외 불필요


# --------------------------------------------------------------------------- #
# 유틸 — 빌드 산출물의 <meta name="description"> 수집 (277-A 감사 규칙과 동일)
# --------------------------------------------------------------------------- #
def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def norm_space(text: str) -> str:
    return " ".join((text or "").split())


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta_name: dict[str, list[str]] = {}

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        self._meta(tag, attrs)

    def handle_startendtag(self, tag, attrs):  # noqa: ANN001
        self._meta(tag, attrs)

    def _meta(self, tag, attrs):  # noqa: ANN001
        if tag.lower() != "meta":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        name = a.get("name", "").strip().lower()
        if name:
            self.meta_name.setdefault(name, []).append(a.get("content", ""))


def parse_dist_pages(dist: pathlib.Path) -> dict[str, dict]:
    pages: dict[str, dict] = {}
    for path in sorted(dist.rglob("*.html")):
        rel_raw = path.relative_to(dist).as_posix()
        if rel_raw == "index.html":
            rel = "/"
        elif rel_raw.endswith("/index.html"):
            rel = "/" + rel_raw[: -len("index.html")]
        else:
            rel = "/" + rel_raw
        if path.name.startswith("google"):  # 검색 소유확인 파일 — 감사 제외
            continue
        parser = _MetaParser()
        try:
            parser.feed(path.read_text(encoding="utf-8", errors="replace"))
            parser.close()
        except Exception:  # noqa: BLE001
            pass
        robots = " ".join(parser.meta_name.get("robots") or []).lower()
        descs = parser.meta_name.get("description") or []
        pages[rel] = {
            "desc": norm_space(descs[0]) if descs else "",
            "noindex": "noindex" in robots,
        }
    return pages


# --------------------------------------------------------------------------- #
# 1) 표시 폭 눈금
# --------------------------------------------------------------------------- #
def test_display_width_ascii_vs_fullwidth():
    assert dw("abc 123") == 7
    assert dw("게임") == 4          # 한글 = 2
    assert dw("原神") == 4          # 한자 = 2
    assert dw("ゲーム") == 6        # 가나 = 2
    assert dw("가a1") == 4          # 혼합 = 2 + 1 + 1
    assert dw("") == 0


# --------------------------------------------------------------------------- #
# 2) 한·영·중 혼합 절단 규칙
# --------------------------------------------------------------------------- #
KO_LONG = ("원신 7.3 「그녀가 사랑한 세상」(2026-12-16 적용) 공략 허브. 티어·육성 수치는 7.2 기준으로 분리 표기하며, "
           "캐릭터 50명의 원소·무기·역할·티어와 추천 무기·성유물·목표 스탯, 7원소 반응 배율(증발·융해·촉진·만개·별 초전도), "
           "4인 파티 빌더와 원소 공명, 리딤 코드와 퓨어 레진 계산기를 한 페이지에.")
EN_LONG = ("Which of the three augments shown each round should you take? This guide sorts 83 augments by grade "
           "(Prism, Gold, Silver), reference tier (S to D) and pick rate in patch 26.24, adds three-choice examples "
           "for 10 champions, and lists the nine augments changed by the official 26.24 patch notes. Scores are "
           "NEXA recommendations, not measured win rates.")
ZH_LONG = ("《白銀之城》每種公演的保底不同，且只有同類型公演之間會繼承次數。限定角色 100 抽、限定 Motif 80 抽、常駐 80 抽、"
           "新手 50 抽，5 星基礎機率 0.8%、UP 0.4%，以及「歪了也不會重置 UP 計數」的規則，全部整理成表。")


def _check_common_shape(src: str, out: str, limit: int) -> None:
    assert out, "결과가 비었습니다"
    assert dw(out) <= limit, (dw(out), limit, out)
    assert out == " ".join(out.split()), "공백이 정리되지 않았습니다"
    assert out.endswith(TERMINAL_PUNCT), (out[-20:], out)
    assert "…" not in out, "197-B 가드: 말줄임(…) 금지"


def test_mixed_language_outputs_fit_and_end_cleanly():
    for src in (KO_LONG, EN_LONG, ZH_LONG):
        assert dw(src) > 160
        out = md(src)
        _check_common_shape(src, out, 160)
        assert dw(out) >= DESC_MIN_WIDTH, (dw(out), out)
        assert src.startswith(out.rstrip("。.")), "원문 앞부분이 그대로 유지되지 않았습니다"


def test_sentence_boundary_is_preferred_and_not_padded():
    # 160폭 안에 80폭 이상인 문장 끝이 있으면 그 문장에서 정확히 끝난다(종결부호 추가 없음).
    first = "첫 문장은 여기서 끝나고 검색 스니펫 표시 폭 예산 안에 충분히 들어오도록 길게 씁니다."
    assert 80 <= dw(first) <= 160, dw(first)
    text = first + " " + " ".join(["두번째 문장은 아주 길어서 예산을 넘어갑니다"] * 8) + "."
    out = md(text)
    assert out == first, out


def test_no_mid_word_cut_english_and_korean():
    en = md(EN_LONG)
    body = en.rstrip(".")
    assert EN_LONG.startswith(body) and EN_LONG[len(body)] == " ", "영문 단어 중간에서 잘렸습니다"
    assert en.endswith(".") and " " in en
    ko = md(KO_LONG)
    body_ko = ko.rstrip(".")
    assert KO_LONG.startswith(body_ko), "한글 어절 중간에서 잘렸습니다"
    assert KO_LONG[len(body_ko)] in " .", (KO_LONG[len(body_ko) - 1:len(body_ko) + 2],)
    # 붙어 있는 글자 사이가 아니라 공백으로 나뉜 토큰 경계에서 끝난다
    mixed = "게임 정보 " * 40 + "끝."
    out = md(mixed)
    assert dw(out) <= 160 and out.endswith("."), out
    assert out[:-1].endswith(("게임", "정보")), out[-12:]
    assert mixed.startswith(out[:-1]) and mixed[len(out) - 1] == " ", mixed[len(out) - 3:len(out) + 2]


def test_sentence_boundary_too_short_falls_back_to_word_boundary():
    # 첫 문장이 80폭 미만이면 그 문장만 쓰지 않고 단어 경계까지 채운 뒤 종결부호로 마감.
    text = "짧은 문장. " + " ".join(["이어지는 아주 긴 문장 조각입니다"] * 10) + "."
    out = md(text)
    _check_common_shape(text, out, 160)
    assert dw(out) >= DESC_MIN_WIDTH, (dw(out), out)
    assert out.startswith("짧은 문장. ")


def test_cjk_without_spaces_uses_char_boundary_not_short_token_cut():
    zh = ("比較《原神》原粹樹脂（上限 200、每 8 分鐘 1 點）、《崩壞：星穹鐵道》開拓力（上限 300、每 6 分鐘 1 點）、"
          "《鳴潮》結晶波片（上限 240、每 6 分鐘 1 點）的回復速度、回滿時間、每日回復量與滿溢後的處理（停止、後備開拓力、結晶）。"
          "也整理一天需登入幾次才不吃虧，以及各內容的消耗。")
    out = md(zh)
    _check_common_shape(zh, out, 160)
    assert dw(out) >= DESC_MIN_WIDTH, (dw(out), out)
    assert out.endswith("。")
    # 닫히지 않은 괄호가 남지 않습니다.
    assert out.count("（") == out.count("）") and out.count("(") == out.count(")")


def test_numeric_tail_does_not_dangle_in_cjk():
    zh = ("每回合出現的三個強化符文該選哪一個？本文依 26.24 版本整理 83 種強化符文的等級（稜彩、黃金、白銀）、"
          "參考階級（S 至 D）與選取率，附上 10 位英雄的三選一範例，以及 26.24 官方改版說明調整的 9 種強化。"
          "分數為 TIERQ 推薦推薦，並非實際對戰勝率。")
    out = md(zh)
    _check_common_shape(zh, out, 160)
    assert not re.search(r"\s\d+。$", out), f"숫자만 남고 명사가 잘렸습니다: {out[-14:]!r}"


def test_limit_is_display_width_and_no_ellipsis_guard():
    long_no_sentence = " ".join(["긴설명"] * 60)
    out110 = md(long_no_sentence, 110)
    assert dw(out110) <= 110 and "…" not in out110
    assert out110.endswith("."), out110
    out160 = md(long_no_sentence)
    assert dw(out160) <= 160 and "…" not in out160
    # 글자 수 상한(071-F check_build: 160자)도 지킨다 — 표시 폭 160 ≤ 글자 수 160
    assert len(out160) <= 160
    # 짧은 입력은 그대로
    assert md("짧은 설명입니다.") == "짧은 설명입니다."
    assert md("Short description.") == "Short description."


def test_tool_pages_use_200_width_allowance():
    # data/tool-pages.json 의 수기 도구 설명(최대 193폭)은 235-A 가 원문 일치를 요구 → 그대로 보존
    src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert '200 if page == "tool" else 160' in src
    tool = ("아크 레이더스 무기 26종의 PvP·PvE 티어와 DPS, 장갑 관통, 탄약 무게 한도를 비교합니다. "
            "증강·방패 호환과 120발 탄약 무게를 계산하는 로드아웃 플래너를 함께 담았습니다. 2.12.0 기준.")
    assert md(tool, 200) == tool
    assert dw(md(tool, 200)) > 160  # 기본 160폭으로는 잘렸을 길이


def test_idempotent():
    for src in (KO_LONG, EN_LONG, ZH_LONG, " ".join(["긴설명"] * 60)):
        once = md(src)
        assert md(once) == once
        assert md(md(once, 110)) == md(once, 110)


# --------------------------------------------------------------------------- #
# 3) 빌드된 dist/ 전수 측정 — 277-A 감사 규칙(80/200폭 · 종결부호)
# --------------------------------------------------------------------------- #
def _dist_available() -> bool:
    return DIST.is_dir() and (DIST / "sitemap.xml").is_file() and (DIST / "assets/data/search.json").is_file()


def _measure_dist() -> dict:
    pages = parse_dist_pages(DIST)
    indexable = {rel: p for rel, p in pages.items() if p["desc"] and not p["noindex"]}
    too_long = sorted(r for r, p in indexable.items() if display_width(p["desc"]) > DESC_MAX_WIDTH)
    too_short = sorted(r for r, p in indexable.items() if display_width(p["desc"]) < DESC_MIN_WIDTH)
    truncated = sorted(r for r, p in indexable.items() if not p["desc"].endswith(TERMINAL_PUNCT))
    seen: dict[str, str] = {}
    dup: list[str] = []
    for rel, p in sorted(indexable.items()):
        if p["desc"] in seen:
            dup.append(rel)
        else:
            seen[p["desc"]] = rel
    return {"pages": pages, "indexable": indexable, "too_long": too_long,
            "too_short": too_short, "truncated": truncated, "duplicate": sorted(dup)}


def test_dist_162_pages_after_state():
    if not _dist_available():
        print("[278a] dist/ 미빌드 — skip dist 전수 검사 (python3 scripts/build.py --clean 후 재실행)")
        return
    m = _measure_dist()
    pages, indexable = m["pages"], m["indexable"]
    assert len(pages) >= 161, len(pages)            # 162 HTML − 검색 소유확인 1
    assert len(indexable) >= 155, len(indexable)    # 색인 가능 156
    # 상한·하한·종결부호
    assert m["truncated"] == [], f"description_truncated 잔여: {m['truncated']}"
    assert m["too_long"] == sorted(OUT_OF_SCOPE_TOO_LONG & set(indexable)), \
        f"범위 밖(/codes/) 외 200폭 초과: {sorted(set(m['too_long']) - OUT_OF_SCOPE_TOO_LONG)}"
    assert m["duplicate"] == [], f"description_duplicate: {m['duplicate']}"
    # 277-A Before 목록 중 남은 것 0 (범위 밖 /codes/ 제외)
    still_long = sorted((set(BEFORE_TOO_LONG) - OUT_OF_SCOPE_TOO_LONG) & set(m["too_long"]))
    assert still_long == [], f"Before too_long 잔여: {still_long}"
    still_trunc = sorted(set(BEFORE_TRUNCATED) & set(m["truncated"]))
    assert still_trunc == [], f"Before truncated 잔여: {still_trunc}"
    # 새로 짧아진 페이지 0 — 80폭 미만은 Before 목록의 부분집합
    assert set(m["too_short"]) <= set(BEFORE_TOO_SHORT), \
        f"새 too_short: {sorted(set(m['too_short']) - set(BEFORE_TOO_SHORT))}"
    # 071-F check_build 상한(글자 수 160)도 전 페이지 만족
    over_chars = [(r, len(p["desc"])) for r, p in indexable.items() if len(p["desc"]) > 160]
    assert over_chars == [], over_chars


def test_dist_representative_snippets_ko_en_zh():
    if not _dist_available():
        print("[278a] dist/ 미빌드 — 대표 스니펫 검사 skip")
        return
    m = _measure_dist()
    # 277-A 가 꼽은 대표 사례 3개: 한(원신 허브) · 영(롤 아수라장 증강 가이드) · 중(백은지성 가챠 천장)
    for rel in ("/genshin/", "/en/guides/lol-aram-mayhem-augment-guide/",
                "/zh-hant/guides/silver-palace-gacha-pity-system-guide/"):
        p = m["indexable"].get(rel)
        assert p, f"페이지 없음: {rel}"
        d = p["desc"]
        assert dw(d) <= DESC_MAX_WIDTH and d.endswith(TERMINAL_PUNCT), (rel, dw(d), d)
        assert dw(d) >= DESC_MIN_WIDTH, (rel, dw(d), d)
    # Before 에서 잘려 있던 영문 가이드가 이제 문장부호로 끝난다
    en = m["indexable"]["/en/guides/lol-aram-mayhem-augment-guide/"]["desc"]
    assert en.endswith(".") and "…" not in en, en
    ko = m["indexable"]["/genshin/"]["desc"]
    assert ko.endswith(".") and dw(ko) <= 200, (dw(ko), ko)


def main() -> int:
    tests = [
        test_display_width_ascii_vs_fullwidth,
        test_mixed_language_outputs_fit_and_end_cleanly,
        test_sentence_boundary_is_preferred_and_not_padded,
        test_no_mid_word_cut_english_and_korean,
        test_sentence_boundary_too_short_falls_back_to_word_boundary,
        test_cjk_without_spaces_uses_char_boundary_not_short_token_cut,
        test_numeric_tail_does_not_dangle_in_cjk,
        test_limit_is_display_width_and_no_ellipsis_guard,
        test_tool_pages_use_200_width_allowance,
        test_idempotent,
        test_dist_162_pages_after_state,
        test_dist_representative_snippets_ko_en_zh,
    ]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"278a {'ok' if not failed else 'FAILED'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
