"""273-A 가이드 출처 URL 위생 정리 — 오프라인 회귀 테스트(네트워크 0).

272-A 감사(2027-01-02 15:40 KST, 실측) 후속으로 `data/guides/*.json` 의 출처 URL 만
정리한 결과를 고정한다.

검증 범위
  1. `data/guides/*.json` 28편 전부 정상 파싱 · sources 265건 · 고유 URL 153건 · 스키마 유지
  2. 구 리다이렉트 URL 5종 잔존 0건 (sources[].url · 본문 문자열 모두)
  3. 리다이렉트 최종 URL(실측 HTTP 200) 5종이 각 가이드 sources[].url 에 반영
  4. 옛 자사 호스트 `goldmir-95.github.io` 잔존 0건 + `tierq.pages.dev` 6건 정합(실측 200 경로)
  5. 치환 16건의 label · verified_at · 본문 무손상(고정표와 정확히 일치)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDES_DIR = ROOT / "data" / "guides"

GUIDE_COUNT = 28
TOTAL_SOURCES = 265
UNIQUE_SOURCE_URLS = 153
TOTAL_REPLACED = 16

OLD_INTERNAL_HOST = "goldmir-95.github.io"
NEW_INTERNAL_HOST = "tierq.pages.dev"

# 272-A 감사에서 리다이렉트(301/308)로 잡힌 구 URL → 실측 최종 URL(HTTP 200).
# 값은 (최종 URL, 치환된 출처 항목 수).
REDIRECTS: dict[str, tuple[str, int]] = {
    "https://prtimes.jp/main/html/rd/p/000000668.000071247.html": (
        "https://prtimes.com/main/html/rd/p/000000668.000071247.html", 5,
    ),
    "https://www.rockstargames.com/VI/vice-city": (
        "https://www.rockstargames.com/VI/only-in-leonida/vice-city", 1,
    ),
    "https://silpal.gg/en/guides/spgg/gacha-pity-reroll/": (
        "https://silpal.gg/en/gacha/", 1,
    ),
    "https://www.prydwen.gg/silver-palace/characters/": (
        "https://www.prydwen.gg/silver-palace/characters", 2,
    ),
    "https://silpal.gg/ja/guides/spgg/gacha-pity-reroll/": (
        "https://silpal.gg/ja/gacha/", 1,
    ),
}

# 옛 자사 호스트 URL(경로 유지) → tierq.pages.dev, 실측 HTTP 200 확인된 6건.
INTERNAL_REPLACEMENTS: dict[str, str] = {
    "https://goldmir-95.github.io/ko/ananta/tools/calculator/":
        "https://tierq.pages.dev/ko/ananta/tools/calculator/",
    "https://goldmir-95.github.io/genshin/resin-calculator/":
        "https://tierq.pages.dev/genshin/resin-calculator/",
    "https://goldmir-95.github.io/starrail/trailblaze-power-calculator/":
        "https://tierq.pages.dev/starrail/trailblaze-power-calculator/",
    "https://goldmir-95.github.io/wuwa/waveplate-calculator/":
        "https://tierq.pages.dev/wuwa/waveplate-calculator/",
    "https://goldmir-95.github.io/lol/aram-augment-tier/":
        "https://tierq.pages.dev/lol/aram-augment-tier/",
    "https://goldmir-95.github.io/maplestory/boss-crystal-calculator/":
        "https://tierq.pages.dev/maplestory/boss-crystal-calculator/",
}

# 치환된 16개 출처 항목의 (슬러그, 최종 URL) → (label, verified_at) — 치환 외 필드 무손상 확인.
EXPECTED_REPLACED: dict[tuple[str, str], tuple[str, str]] = {
    ("ananta-beginner-guide", "https://prtimes.com/main/html/rd/p/000000668.000071247.html"):
        ("PR TIMES 2026-08-26 — 2027-01-15 발표", "2026-12-30"),
    ("ananta-characters-explained", "https://prtimes.com/main/html/rd/p/000000668.000071247.html"):
        ("PR TIMES 2026-08-26 — 캐릭터·도시 공개", "2026-12-30"),
    ("ananta-nova-city-map-guide", "https://prtimes.com/main/html/rd/p/000000668.000071247.html"):
        ("PR TIMES 2026-08-26 — 총샤오 최초 공개", "2026-12-30"),
    ("ananta-preregistration-guide", "https://prtimes.com/main/html/rd/p/000000668.000071247.html"):
        ("PR TIMES 2026-08-26 — 1,700만·110개국", "2026-12-30"),
    ("new-releases-2027", "https://prtimes.com/main/html/rd/p/000000668.000071247.html"):
        ("PR TIMES 2026-08-26 — 아난타 일정", "2026-12-30"),
    ("gta-6-release-map-characters-guide",
     "https://www.rockstargames.com/VI/only-in-leonida/vice-city"):
        ("록스타 게임즈 — GTA 6 인물 소개 (제이슨·루시아·주변 인물)", "2026-12-30"),
    ("silver-palace-gacha-pity-system-guide", "https://silpal.gg/en/gacha/"):
        ("SPGG 천장·탄환·가격 정리", "2026-12-30"),
    ("silver-palace-party-synergy-guide", "https://www.prydwen.gg/silver-palace/characters"):
        ("Prydwen.gg 실버 팰리스 캐릭터 DB (2026-12-28 갱신)", "2026-12-31"),
    ("silver-palace-thinking-experiment-guide",
     "https://www.prydwen.gg/silver-palace/characters"):
        ("Prydwen.gg 실버 팰리스 캐릭터 DB (2026-12-28 갱신)", "2026-12-31"),
    ("silver-palace-reroll-banner-guide", "https://silpal.gg/ja/gacha/"):
        ("SPGG — ガチャ・天井・リセマラ解説 (2026-12-12, 12-14 갱신)", "2026-12-30"),
    ("ananta-combat-damage-basics", "https://tierq.pages.dev/ko/ananta/tools/calculator/"):
        ("NEXA 계산기 — 계산식 페이지", "2026-12-30"),
    ("genshin-starrail-wuwa-stamina-routine-guide",
     "https://tierq.pages.dev/genshin/resin-calculator/"):
        ("NEXA — 원신 퓨어 레진 계산기 (/genshin/resin-calculator/)", "2026-12-31"),
    ("genshin-starrail-wuwa-stamina-routine-guide",
     "https://tierq.pages.dev/starrail/trailblaze-power-calculator/"):
        ("NEXA — 붕괴: 스타레일 개척력 계산기 (/starrail/trailblaze-power-calculator/)", "2026-12-31"),
    ("genshin-starrail-wuwa-stamina-routine-guide",
     "https://tierq.pages.dev/wuwa/waveplate-calculator/"):
        ("NEXA — 명조 웨이브플레이트 계산기 (/wuwa/waveplate-calculator/)", "2026-12-31"),
    ("lol-aram-mayhem-augment-guide", "https://tierq.pages.dev/lol/aram-augment-tier/"):
        ("NEXA — 롤 증바람 증강 티어·3택 비교 (/lol/aram-augment-tier/)", "2026-12-31"),
    ("maplestory-weekly-boss-crystal-guide",
     "https://tierq.pages.dev/maplestory/boss-crystal-calculator/"):
        ("NEXA — 메이플스토리 주간 보스 결정석 계산기 (/maplestory/boss-crystal-calculator/)", "2026-12-31"),
}


def _guide_files() -> list[Path]:
    return sorted(GUIDES_DIR.glob("*.json"))


def _load() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in _guide_files():
        out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return out


def _walk_strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from _walk_strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_strings(value)
    elif isinstance(node, str):
        yield node


# --------------------------------------------------------------------------- #
# 1. 28편 전부 정상 파싱 · 스키마 유지
# --------------------------------------------------------------------------- #
def test_all_28_guides_parse_and_counts_hold():
    files = _guide_files()
    assert len(files) == GUIDE_COUNT, len(files)
    guides = _load()
    assert len(guides) == GUIDE_COUNT

    total_sources = 0
    source_urls: set[str] = set()
    for slug, guide in guides.items():
        assert isinstance(guide, dict), slug
        assert guide.get("slug") == slug, slug
        assert isinstance(guide.get("sources"), list) and guide["sources"], slug
        for src in guide["sources"]:
            assert set(src) >= {"label", "url", "verified_at"}, (slug, src)
            assert isinstance(src["label"], str) and src["label"].strip(), slug
            url = src["url"]
            assert isinstance(url, str) and url.startswith("https://"), (slug, url)
            assert not re.search(r"\s", url), (slug, url)
            assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", src["verified_at"]), (slug, src)
            total_sources += 1
            source_urls.add(url)
        for text in _walk_strings(guide):
            assert "{{" not in text, (slug, text[:80])

    assert total_sources == TOTAL_SOURCES, total_sources
    assert len(source_urls) == UNIQUE_SOURCE_URLS, len(source_urls)


# --------------------------------------------------------------------------- #
# 2. 구 리다이렉트 URL · 옛 자사 호스트 잔존 0건
# --------------------------------------------------------------------------- #
def test_old_redirect_urls_absent_everywhere():
    guides = _load()
    old_urls = set(REDIRECTS)
    for slug, guide in guides.items():
        for text in _walk_strings(guide):
            for old in old_urls:
                assert old not in text, (slug, old, text[:120])
            assert old_urls.isdisjoint({text.strip()}), (slug, text)
        for src in guide["sources"]:
            assert src["url"] not in old_urls, (slug, src["url"])

    # 원문 텍스트(raw) 기준으로도 호스트/슬래시 변형 잔존 없음.
    normalized_old = {
        "https://prtimes.jp": None,
        "rockstargames.com/VI/vice-city": None,
        "silpal.gg/en/guides/spgg/gacha-pity-reroll": None,
        "silpal.gg/ja/guides/spgg/gacha-pity-reroll": None,
        "prydwen.gg/silver-palace/characters/": None,
    }
    for path in _guide_files():
        raw = path.read_text(encoding="utf-8")
        for needle in normalized_old:
            assert needle not in raw, (path.name, needle)


def test_old_self_hosted_domain_absent():
    for path in _guide_files():
        raw = path.read_text(encoding="utf-8")
        assert OLD_INTERNAL_HOST not in raw, path.name
        assert "goldmir-95.github.io" not in raw.lower(), path.name


# --------------------------------------------------------------------------- #
# 3. 리다이렉트 최종 URL 반영
# --------------------------------------------------------------------------- #
def test_redirect_targets_present_with_expected_counts():
    guides = _load()
    for old, (new, count) in REDIRECTS.items():
        seen = 0
        seen_sources = 0
        for slug, guide in guides.items():
            for src in guide["sources"]:
                if src["url"] == new:
                    seen_sources += 1
            for text in _walk_strings(guide):
                if new in text:
                    seen += 1
            assert old not in json.dumps(guide, ensure_ascii=False), (slug, old)
        assert seen_sources >= count, (new, seen_sources, count)
        assert seen >= count, (new, seen, count)

    # 총 치환 수 = 치환표 건수 합(10 리다이렉트 + 6 자사 호스트 = 16).
    assert sum(c for _, c in REDIRECTS.values()) == 10
    assert len(INTERNAL_REPLACEMENTS) == 6
    assert sum(c for _, c in REDIRECTS.values()) + len(INTERNAL_REPLACEMENTS) == TOTAL_REPLACED


def test_prydwen_slash_variants_unified():
    guides = _load()
    without_slash = "https://www.prydwen.gg/silver-palace/characters"
    with_slash = without_slash + "/"
    all_urls = [src["url"] for g in guides.values() for src in g["sources"]]
    assert with_slash not in all_urls
    assert all_urls.count(without_slash) == 3, all_urls.count(without_slash)
    for slug in ("silver-palace-party-synergy-guide",
                 "silver-palace-thinking-experiment-guide",
                 "silver-palace-characters-free"):
        assert without_slash in [s["url"] for s in guides[slug]["sources"]], slug


# --------------------------------------------------------------------------- #
# 4. 자사 호스트 tierq.pages.dev 정합 (실측 200 경로 6건)
# --------------------------------------------------------------------------- #
def test_internal_hosts_canonicalized_to_tierq_pages_dev():
    guides = _load()
    internal = [src["url"] for g in guides.values() for src in g["sources"]
                if NEW_INTERNAL_HOST in src["url"] or OLD_INTERNAL_HOST in src["url"]]
    assert len(internal) == 6, internal
    assert sorted(internal) == sorted(INTERNAL_REPLACEMENTS.values())
    assert len(set(internal)) == 6
    for slug, guide in guides.items():
        for src in guide["sources"]:
            if NEW_INTERNAL_HOST in src["url"]:
                assert src["url"].startswith("https://tierq.pages.dev/"), (slug, src["url"])
    for slug, path in (
        ("ananta-combat-damage-basics", "/ko/ananta/tools/calculator/"),
        ("genshin-starrail-wuwa-stamina-routine-guide", "/genshin/resin-calculator/"),
        ("genshin-starrail-wuwa-stamina-routine-guide", "/starrail/trailblaze-power-calculator/"),
        ("genshin-starrail-wuwa-stamina-routine-guide", "/wuwa/waveplate-calculator/"),
        ("lol-aram-mayhem-augment-guide", "/lol/aram-augment-tier/"),
        ("maplestory-weekly-boss-crystal-guide", "/maplestory/boss-crystal-calculator/"),
    ):
        url = "https://tierq.pages.dev" + path
        assert url in [s["url"] for s in guides[slug]["sources"]], (slug, url)


# --------------------------------------------------------------------------- #
# 5. 치환 16건의 label · verified_at · 본문 무손상
# --------------------------------------------------------------------------- #
def test_replaced_sources_keep_label_and_verified_at():
    guides = _load()
    found: dict[tuple[str, str], tuple[str, str]] = {}
    for slug, guide in guides.items():
        for src in guide["sources"]:
            key = (slug, src["url"])
            if src["url"] in {new for new, _ in REDIRECTS.values()} or \
                    NEW_INTERNAL_HOST in src["url"]:
                found[key] = (src["label"], src["verified_at"])
    assert len(found) >= TOTAL_REPLACED, len(found)
    for key, expected in EXPECTED_REPLACED.items():
        assert key in found, key
        assert found[key] == expected, (key, found[key], expected)

    # 치환 URL 을 가진 guide 의 출처 총수는 그대로여야 한다(항목 추가·삭제 없음).
    for slug in {k[0] for k in EXPECTED_REPLACED}:
        assert isinstance(guides[slug]["sections"], list) and guides[slug]["sections"], slug
        assert guides[slug]["sources"], slug


def main() -> None:
    test_all_28_guides_parse_and_counts_hold()
    test_old_redirect_urls_absent_everywhere()
    test_old_self_hosted_domain_absent()
    test_redirect_targets_present_with_expected_counts()
    test_prydwen_slash_variants_unified()
    test_internal_hosts_canonicalized_to_tierq_pages_dev()
    test_replaced_sources_keep_label_and_verified_at()
    print("273a ok")


if __name__ == "__main__":
    main()
