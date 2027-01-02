#!/usr/bin/env python3
"""280-A 글로벌 허브 다국어 블루프린트 · 성장 계측 롤아웃 맵 자동 검증.

    python3 -m pytest tests/280a -q
    python3 tests/280a/test_280a_blueprint.py
    python3 tests/280a/test_280a_blueprint.py --measure     # 문서 수치 재측정(같은 함수)

검증 층
  1) 경로 — 두 문서가 인용한 저장소 경로가 기준 커밋에 실제로 존재(신규 제안·PR #466 산출물은 예외 목록).
  2) 줄번호 — `파일:줄` 인용이 파일 행 수 안이고, 문서가 말한 앵커(id·class·함수·상수)가 파일에 실존.
  3) 계측 맵 — 표 §2.1 이 정확히 25행, 이벤트가 277-A 허용 8종 안, props 키가 개인정보 금지 키에 걸리지 않고
     값이 열거형(`[a-z0-9_]+`)이며 48자 이하 · `@`/`/`/`?`/9자리 숫자열 없음.
  4) 문서 구조 — 블루프린트(§0~§7 · PR1~PR3 · sitemap/hreflang 수치)와 맵(1-PR 스위치 · KPI 3쿼리)의 필수 절.
  5) 실측 재현 — `--measure` 는 `docs/280a-global-hubs-i18n-blueprint.md` §2.2 수치를 만든 같은 함수를 돌린다.

기준: origin/source 15350dbf86a557402b442f6c2de75245364dc450 (2027-01-02 스냅샷). 새 PR #466(277-A) 산출물
4종은 기준 커밋에 없으므로 존재를 요구하지 않는다.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
BLUEPRINT = ROOT / "docs" / "280a-global-hubs-i18n-blueprint.md"
TRACKING = ROOT / "docs" / "280a-growth-tracking-rollout-map.md"

# 277-A `site/static/js/tierq-277a-events.js` ALLOWED 와 같은 8종 (PR #466)
ALLOWED_EVENTS = {
    "quick_copy", "share_click", "coupon_copy", "team_code_copy",
    "summoner_search", "calc_use", "outbound_click", "tab_switch",
}
# 모듈 PII_KEY 정규식(PR #466)과 같은 차단 키 — 이 맵의 props 키는 하나도 걸리면 안 된다.
PII_KEY = re.compile(
    r"(email|e_mail|mail|phone|tel|mobile|name|user|uid|summoner|nick|handle|account|address|addr|"
    r"birth|ssn|rrn|card|pass|pwd|secret|token|auth|cookie|session|device|^ip$|^ip_|_ip$|query|"
    r"keyword|search|text|content|message|msg|note|comment|title|code|^q$)"
)
MAP_PROP_KEYS = {"game", "tab", "tool", "surface"}

# 기준 커밋에 없는 것이 정상인 경로(신규 제안 · PR #466 산출물 · 빌드 산출물)
PROPOSED_PREFIXES = (
    "data/hubs/",
    "scripts/hub_i18n.py",
    "functions/api/events/",
    "nextjs-app/src/app/api/events/growth/",
    "supabase/growth_events.sql",
    "site/static/js/tierq-277a-events.js",
    "scripts/audit_seo_growth.py",
    "docs/277a-",
    "tests/277a",
    "tests/280a/test_280a_hub_i18n.py",
    "tests/280a/test_280a_tracking_map.py",
    "dist/",
)
PR466_ONLY = (
    "site/static/js/tierq-277a-events.js",
    "scripts/audit_seo_growth.py",
    "docs/277a-growth-events-and-seo-audit.md",
)

PATH_RE = re.compile(
    r"(?<![\w/.\-])((?:scripts|site|data|docs|tests|nextjs-app|supabase|functions)/[A-Za-z0-9_./\-\[\]]+)"
)
LINE_RE = re.compile(r"^(.+?):(\d+)")

# 문서가 근거로 인용한 앵커(파일 → 파일에 실존해야 하는 부분 문자열).
BLUEPRINT_ANCHORS: list[tuple[str, str]] = [
    ("scripts/build.py", "EXTRA_APPS = {"),
    ("scripts/build.py", '    "lol": {'),
    ("scripts/build.py", '    "tft": {'),
    ("scripts/build.py", '    "genshin": {'),
    ("scripts/build.py", "def build_extra"),
    ("scripts/build.py", "def unify_extra_chrome"),
    ("scripts/build.py", "def extra_lang_urls"),
    ("scripts/build.py", "def game_href"),
    ("scripts/build.py", "def hreflang_links"),
    ("scripts/build.py", "def build_sitemap"),
    ("scripts/build.py", "def extra_app_urls"),
    ("scripts/build.py", "def extra_app_href"),
    ("scripts/build.py", "def sitemap_image"),
    ("scripts/build.py", "def url_groups"),
    ("scripts/build.py", "def prerender_summary"),
    ("scripts/build.py", "def extra_seo_block"),
    ("scripts/build.py", "def build_tft_meta_light"),
    ("scripts/build.py", "def copy_tft_meta_light_json"),
    ("scripts/build.py", "def copy_tft_meta_json"),
    ("scripts/build.py", "def copy_tft_live_meta_json"),
    ("scripts/build.py", "def externalize_lol_hub"),
    ("scripts/build.py", "def extra_seo_inject"),
    ("scripts/build.py", "def inject_search_api_meta"),
    ("scripts/build.py", "def events_api_meta"),
    ("scripts/build.py", "def lang_switch"),
    ("scripts/build.py", "def nav"),
    ("scripts/build.py", "def extra_game_card"),
    ("scripts/build.py", "def kr_badge"),
    ("scripts/build.py", "def switcher_badge"),
    ("scripts/build.py", "def build_pages"),
    ("scripts/build.py", "def build_static_pages"),
    ("scripts/build.py", "def render_page"),
    ("scripts/build.py", "def site_url"),
    ("scripts/build.py", "OG_LOCALES"),
    ("scripts/build.py", "HTML_LANGS"),
    ("scripts/build.py", "SEARCH_API_META_NAME"),
    ("scripts/build.py", "EVENTS_API_META_NAME"),
    ("scripts/build.py", "PRERENDER_PLACEHOLDER"),
    ("scripts/build.py", "EVENTS_API_PROD_ORIGIN"),
    # 허브 3종 원본
    ("site/extra/lol/index.html", 'id="lol-data"'),
    ("site/extra/lol/index.html", 'id="tab-mayhem"'),
    ("site/extra/lol/index.html", "{{NAV}}"),
    ("site/extra/lol/index.html", "<!--PRERENDER:SUMMARY-->"),
    ("site/extra/lol/index.html", '<header class="nx-top">'),
    ("site/extra/lol/index.html", '<footer class="foot">'),
    ("site/extra/lol/index.html", 'href="{{BASE}}/ko/"'),
    ("site/extra/lol/index.html", "<h1 id=\"hero-title\">"),
    ("site/extra/tft/index.html", 'id="tft-data"'),
    ("site/extra/tft/index.html", 'id="tab-decks"'),
    ("site/extra/tft/index.html", 'id="tab-guide"'),
    ("site/extra/tft/index.html", "fetch('/assets/data/tft/meta-light.json'"),
    ("site/extra/tft/index.html", "{{NAV}}"),
    ("site/extra/tft/index.html", "<!--PRERENDER:SUMMARY-->"),
    ("site/extra/genshin/index.html", 'id="genshin-data"'),
    ("site/extra/genshin/index.html", "var ROSTER = ["),
    ("site/extra/genshin/index.html", "var ROUTINE = ["),
    ("site/extra/genshin/index.html", "var PRESETS = ["),
    ("site/extra/genshin/index.html", "var EL = {"),
    ("site/extra/genshin/index.html", "var WP = {"),
    ("site/extra/genshin/index.html", "var ROLE = {"),
    ("site/extra/genshin/index.html", 'id="tab-codes"'),
    ("site/extra/genshin/index.html", "{{NAV}}"),
    ("site/extra/codes/index.html", 'id="tab-expired"'),
    # 데이터·설정·문서 앵커
    ("data/i18n.json", "hub.tft.card"),
    ("data/i18n.json", "hub.lol.card"),
    ("data/i18n.json", "hub.genshin.card"),
    ("data/apps.json", "Teamfight Tactics"),
    ("data/apps.json", "聯盟戰棋"),
    ("data/tool-pages.json", "tft-item-combiner"),
    ("data/tool-pages.json", "lol-aram-augment-tier"),
    ("data/tool-pages.json", "genshin-resin-calculator"),
    ("data/seo-related.json", '"tft"'),
    ("config.json", '"default_language": "en"'),
    ("config.json", '"lang_slugs"'),
    ("scripts/check_build.py", "def check_extra_apps"),
    ("tests/113a/test_113a_migration_map.py", "(156, 560, 20)"),
    ("site/templates/base.html", "nexa-168-169b.js"),
    ("site/templates/base.html", "{{SCRIPTS}}"),
    ("site/static/js/chrome.js", "eventsApiOriginMeta"),
    ("site/static/js/chrome.js", "nexa-events-api"),
    ("site/static/js/tierq-251b-lol-summoner.js", "tierq-251b"),
    ("nextjs-app/src/app/api/events/pageview/route.ts", "CORS_ALLOWED_ORIGINS"),
    ("nextjs-app/src/lib/analytics.ts", "recordPageView"),
    ("nextjs-app/src/lib/analytics.ts", "insertPageView"),
    ("docs/240a-root-hreflang-decision.md", "x-default"),
]

# 계측 맵 표 §2.1 의 25행을 소스에서 뒷받침하는 앵커(파일 → 부분 문자열).
TRACKING_ANCHORS: list[tuple[str, str]] = [
    ("site/extra/tft/index.html", 'id="tab-decks"'),
    ("site/extra/tft/index.html", 'id="tab-items"'),
    ("site/extra/tft/index.html", 'id="tab-aug"'),
    ("site/extra/tft/index.html", 'id="tab-guide"'),
    ("site/extra/tft/index.html", 'id="m1a-share-calc"'),
    ("site/extra/tft/index.html", 'class="t257-copy" data-t257-copy="'),
    ("site/extra/tft/index.html", 'id="dg-quick-copy"'),
    ("site/extra/tft/index.html", 'id="dg-share"'),
    ("site/extra/tft/index.html", 'id="dg-share-copy"'),
    ("site/extra/tft/index.html", 'class="combo" data-n="'),
    ("site/extra/tft/index.html", 'class="comp-btn" data-k="'),
    ("site/extra/tft/index.html", "m1aShareCompare(this)"),
    ("site/extra/lol/index.html", 'id="tab-mayhem"'),
    ("site/extra/lol/index.html", 'id="tab-solo"'),
    ("site/extra/lol/index.html", 'id="tab-roster"'),
    ("site/extra/lol/index.html", 'id="tab-lck"'),
    ("site/extra/lol/index.html", 'class="t251b-submit"'),
    ("site/extra/lol/index.html", 'id="tierq-251b-summoner"'),
    ("site/extra/lol/index.html", 'name="riotId"'),
    ("site/extra/lol/index.html", "copyCompareSummary()"),
    ("site/extra/lol/index.html", "shareCompare()"),
    ("site/extra/lol/index.html", 'data-c074-seg="team"'),
    ("site/extra/lol/index.html", 'data-c074-seg="flex"'),
    ("site/extra/lol/index.html", 'data-solo-pos="top"'),
    ("site/extra/lol/index.html", 'data-solo-pos="support"'),
    ("site/extra/genshin/index.html", 'id="tab-roster"'),
    ("site/extra/genshin/index.html", 'id="tab-guide"'),
    ("site/extra/genshin/index.html", 'id="tab-reactions"'),
    ("site/extra/genshin/index.html", 'id="tab-codes"'),
    ("site/extra/genshin/index.html", "copyParty()"),
    ("site/extra/genshin/index.html", "copyPartyLink()"),
    ("site/extra/genshin/index.html", "shareParty()"),
    ("site/extra/genshin/index.html", "copyAllCodes()"),
    ("site/extra/codes/index.html", 'id="tab-active"'),
    ("site/extra/codes/index.html", 'id="tab-expired"'),
    ("site/extra/codes/index.html", 'id="tab-howto"'),
    ("site/extra/codes/index.html", 'class="code-btn" data-copy='),
    ("scripts/coupon_pages.py", 'class="cp-code-btn" data-copy='),
    ("scripts/coupon_pages.py", 'class="cp-redeem"'),
    ("scripts/tool_content.py", 'data-tc-maple-preset="ex13"'),
    ("scripts/tool_content.py", 'data-tc-maple-preset="top12"'),
    ("scripts/tool_content.py", 'data-tc-maple-preset="clear"'),
    ("scripts/tool_content.py", "data-tc-maple-boss"),
    ("scripts/tool_content.py", "data-tc-maple-weekly"),
    # 자동 outbound_click 예시
    ("site/extra/lol/index.html", "https://jeungba.gg"),
    ("site/extra/tft/index.html", "https://op.gg"),
    ("site/extra/tft/index.html", "https://teamfighttactics.leagueoflegends.com"),
    # 1-PR 스위치 파일·앵커
    ("site/templates/base.html", "{{BASE}}/assets/js/nexa-168-169b.js"),
    ("scripts/build.py", "ga4_snippet"),
    ("scripts/build.py", "events_api_meta"),
    ("nextjs-app/src/app/api/events/pageview/route.ts", "export async function POST"),
    ("nextjs-app/src/lib/analytics.ts", "recordPageView"),
]


def _read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def _doc_paths() -> set[str]:
    out: set[str] = set()
    for doc in (BLUEPRINT, TRACKING):
        for m in PATH_RE.finditer(_read(doc)):
            p = m.group(1).rstrip(".,;:)]")
            if p:
                out.add(p)
    return out


def _is_proposed(p: str) -> bool:
    return any(p == x or p.startswith(x) for x in PROPOSED_PREFIXES)


# --------------------------------------------------------------------------- #
# 1. 경로·줄번호
# --------------------------------------------------------------------------- #
def test_docs_exist_and_bilingual_not_needed() -> None:
    assert BLUEPRINT.is_file(), BLUEPRINT
    assert TRACKING.is_file(), TRACKING
    for doc in (BLUEPRINT, TRACKING):
        text = _read(doc)
        assert "15350dbf" in text, f"{doc.name}: 기준 커밋 표기 누락"
        assert "280-A" in text


def test_referenced_paths_exist() -> None:
    missing: list[str] = []
    checked = 0
    for p in sorted(_doc_paths()):
        if _is_proposed(p):
            continue
        if "<" in p or "{" in p or "*" in p:
            continue
        target = ROOT / p
        if not target.exists():
            missing.append(p)
        checked += 1
    assert checked >= 30, f"경로 참조가 너무 적다: {checked}"
    assert not missing, "문서가 인용했지만 저장소에 없는 경로: " + ", ".join(missing)


def test_line_refs_within_file_bounds() -> None:
    bad: list[str] = []
    for doc in (BLUEPRINT, TRACKING):
        for raw in PATH_RE.finditer(_read(doc)):
            token = raw.group(1)
            tail = _read(doc)[raw.end():raw.end() + 8]
            if not tail.startswith(":"):
                continue
            m = re.match(r":(\d+)", tail)
            if not m:
                continue
            path = token.rstrip(".,;:)]")
            if _is_proposed(path) or not (ROOT / path).is_file():
                continue
            line = int(m.group(1))
            total = len(_read(ROOT / path).splitlines())
            if line < 1 or line > total:
                bad.append(f"{doc.name}: {path}:{line} (파일 {total}행)")
    assert not bad, "줄번호가 파일 범위 밖: " + "; ".join(bad)


def test_blueprint_anchors_exist() -> None:
    missing = []
    for rel, needle in BLUEPRINT_ANCHORS:
        f = ROOT / rel
        if not f.is_file() or needle not in _read(f):
            missing.append(f"{rel} :: {needle}")
    assert not missing, "블루프린트 앵커 누락: " + "; ".join(missing)


def test_blueprint_mentions_its_anchors() -> None:
    """문서가 말하는 함수·상수 이름이 실제로 문서 본문에 등장해야(앵커 목록과 문서의 짝)."""
    text = _read(BLUEPRINT)
    for needle in ("build_extra", "unify_extra_chrome", "extra_lang_urls", "hreflang_links",
                   "build_sitemap", "prerender_summary", "externalize_lol_hub",
                   "build_tft_meta_light", "OG_LOCALES", "HTML_LANGS"):
        assert needle in text, f"블루프린트 본문에 {needle} 없음"


def test_blueprint_line_citations_point_at_anchor_text() -> None:
    """`scripts/build.py:7670` 처럼 함수·상수 줄을 인용한 곳은 그 줄에 해당 텍스트가 있어야 한다."""
    text = _read(BLUEPRINT) + _read(TRACKING)
    triples = [
        (7670, "scripts/build.py", "def build_extra"),
        (2401, "scripts/build.py", "def extra_lang_urls"),
        (2411, "scripts/build.py", "def hreflang_links"),
        (6172, "scripts/build.py", "def build_sitemap"),
        (7569, "scripts/build.py", "def unify_extra_chrome"),
        (7193, "scripts/build.py", "def prerender_summary"),
        (7759, "scripts/build.py", "def externalize_lol_hub"),
        (1328, "scripts/build.py", "def build_tft_meta_light"),
        (205, "scripts/build.py", "EVENTS_API_META_NAME"),
        (707, "scripts/build.py", "OG_LOCALES"),
        (708, "scripts/build.py", "HTML_LANGS"),
        (2274, "scripts/build.py", "def nav"),
        (2021, "scripts/build.py", "def game_href"),
        (6732, "scripts/build.py", "def extra_app_href"),
        (6720, "scripts/build.py", "def extra_app_urls"),
        (6154, "scripts/build.py", "def sitemap_image"),
        (6127, "scripts/build.py", "def url_groups"),
        (7329, "scripts/build.py", "def extra_seo_block"),
        (7385, "scripts/build.py", "def extra_seo_inject"),
        (2693, "scripts/build.py", "def events_api_meta"),
        (2699, "scripts/build.py", "def inject_search_api_meta"),
        (1862, "site/extra/tft/index.html", 'id="tft-data"'),
        (2381, "site/extra/lol/index.html", 'id="lol-data"'),
        (1597, "site/extra/genshin/index.html", 'id="genshin-data"'),
        (780, "scripts/coupon_pages.py", 'class="cp-code-btn"'),
        (1351, "scripts/tool_content.py", "data-tc-maple-boss"),
        (1412, "scripts/tool_content.py", 'data-tc-maple-preset="ex13"'),
        (443, "tests/113a/test_113a_migration_map.py", "240-A"),
    ]
    for line, rel, needle in triples:
        assert str(line) in text, f"문서가 {line} 줄을 인용하지 않음 ({rel})"
        lines = _read(ROOT / rel).splitlines()
        assert 0 < line <= len(lines), f"{rel}:{line} 범위 밖"
        assert needle in lines[line - 1], f"{rel}:{line} 에 {needle!r} 없음 (실제: {lines[line-1][:80]!r})"


def test_pr466_artifacts_are_marked_proposed_not_required() -> None:
    """PR #466 산출물은 'PR #466' 표시가 있고 기준 커밋에 없어도 된다(있으면 있어도 통과)."""
    for doc in (BLUEPRINT, TRACKING):
        text = _read(doc)
        assert "#466" in text or "PR #466" in text, doc.name
    for rel in PR466_ONLY:
        assert any(rel == p or p.startswith(rel) for p in PROPOSED_PREFIXES) or \
            any(rel.startswith(x) for x in PROPOSED_PREFIXES), rel
    assert "PR #466" in _read(TRACKING)


# --------------------------------------------------------------------------- #
# 2. 계측 맵 표 25행 · 이벤트 · props
# --------------------------------------------------------------------------- #
ROW_RE = re.compile(r"^\|\s*([TLGCPM]\d)\s*\|(.+)\|\s*$")


def _map_rows() -> list[dict]:
    rows = []
    for line in _read(TRACKING).splitlines():
        m = ROW_RE.match(line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        # | # | 페이지 | 셀렉터 | 소스 | 이벤트 | data-tq-prop | 부착 |
        assert len(cells) == 7, f"표 열 수({len(cells)}) != 7: {line[:80]}"
        rows.append({
            "id": cells[0], "page": cells[1], "selector": cells[2], "source": cells[3],
            "event": cells[4], "prop": cells[5], "how": cells[6],
        })
    return rows


def test_tracking_map_has_exactly_25_places() -> None:
    rows = _map_rows()
    assert len(rows) == 25, f"부착 지점 {len(rows)}행 != 25"
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == 25, "행 id 중복"
    assert "25곳" in _read(TRACKING)
    by_prefix: dict[str, int] = {}
    for r in rows:
        by_prefix[r["id"][0]] = by_prefix.get(r["id"][0], 0) + 1
    assert by_prefix == {"T": 9, "L": 6, "G": 5, "C": 2, "P": 1, "M": 2}, by_prefix
    # 부착 방식 분포도 문서 요약(§0)과 같아야 한다.
    how: dict[str, int] = {}
    for r in rows:
        how[r["how"]] = how.get(r["how"], 0) + 1
    assert how == {"정적": 14, "JS 템플릿": 8, "생성 템플릿": 3}, how
    doc = _read(TRACKING)
    assert "정적 HTML 14 · JS 템플릿 문자열 8 · 생성 페이지 템플릿(파이썬) 3" in doc


def test_map_events_are_allowed_eight() -> None:
    for r in _map_rows():
        ev = r["event"].strip("`").strip()
        assert ev in ALLOWED_EVENTS, f"{r['id']}: 허용 밖 이벤트 {ev!r}"
    used = {r["event"].strip("`").strip() for r in _map_rows()}
    assert used <= ALLOWED_EVENTS and len(used) >= 6, used


def _prop_tokens(cell: str) -> list[str]:
    """셀에서 백틱으로 감싼 `k=v;k=v` 조각만 꺼낸다."""
    out: list[str] = []
    for m in re.finditer(r"`([^`]+)`", cell):
        chunk = m.group(1)
        # `k=v;k=v` 축약형만 — `tab=` 같은 빈 값·단독 토큰은 거른다.
        if re.match(r"^[a-z_]+=[^;\s]", chunk) and not chunk.startswith("data-"):
            out.append(chunk)
    return out


def test_map_props_are_privacy_safe_enums() -> None:
    checked = 0
    for r in _map_rows():
        props = _prop_tokens(r["prop"])
        assert props, f"{r['id']}: data-tq-prop 값이 백틱으로 없다"
        for chunk in props:
            for kv in chunk.split(";"):
                kv = kv.strip()
                if not kv or "=" not in kv:
                    continue
                k, v = kv.split("=", 1)
                k = k.strip()
                v = v.strip()
                # `<g>` 같은 플레이스홀더만 예외
                if v.startswith("<") and v.endswith(">"):
                    checked += 1
                    assert k in MAP_PROP_KEYS
                    continue
                assert k in MAP_PROP_KEYS, f"{r['id']}: prop 키 {k!r} 가 허용 열거형 키가 아님"
                assert not PII_KEY.search(k), f"{r['id']}: prop 키 {k!r} 가 PII_KEY 에 걸림"
                assert re.fullmatch(r"[a-z0-9_]+", v), f"{r['id']}: prop 값 {v!r} 이 열거형이 아님"
                assert len(v) <= 48
                assert "@" not in v and "/" not in v and "?" not in v
                assert not re.search(r"\d{9,}", v), f"{r['id']}: 숫자 9자리 이상"
                checked += 1
    assert checked >= 40, f"검사한 prop 이 너무 적다: {checked}"


def test_map_forbids_personal_values_in_doc() -> None:
    """맵 문서는 소환사명·검색어·코드 값을 prop 으로 넣지 말라는 문구와 금지 예가 있어야 한다."""
    text = _read(TRACKING)
    for needle in ("riotId", "소환사명", "금지", "data-tq-skip", "summoner_form", "game=<g>"):
        assert needle in text, needle
    # 금지 예시에 실제 개인정보가 들어가면 안 된다(예시는 Hide on bush#KR1 로만 등장)
    assert "Hide on bush#KR1" in text


def test_tracking_anchors_exist_in_source() -> None:
    missing = []
    for rel, needle in TRACKING_ANCHORS:
        f = ROOT / rel
        if not f.is_file() or needle not in _read(f):
            missing.append(f"{rel} :: {needle}")
    assert not missing, "계측 맵 앵커 누락: " + "; ".join(missing)


def test_tracking_selectors_are_quoted_in_doc() -> None:
    text = _read(TRACKING)
    for r in _map_rows():
        for tok in re.findall(r"`([^`]+)`", r["selector"]):
            # 표 셀렉터는 소스 앵커 그대로 백틱 안에 들어 있다(id/class/attr/onclick 호출).
            assert tok in text
    for needle in ("data-tq-event", "data-tq-prop", "data-tq-skip",
                   "POST /api/events/growth", "growth_events", "nexa-events-api"):
        assert needle in text, needle


# --------------------------------------------------------------------------- #
# 3. 문서 구조
# --------------------------------------------------------------------------- #
def test_blueprint_required_sections() -> None:
    t = _read(BLUEPRINT)
    for needle in (
        "## 0. 결론 요약", "## 1. 지금 코드가 허브 언어를 다루는 방식", "## 2. 허브별 실측 규모",
        "## 3. 동적 JSON 분리 전략", "## 4. `sitemap.xml` · hreflang 3언어 클러스터",
        "## 5. MVP `/en/tft/`", "## 6. 리스크 · 가드레일", "## 7. 검증 · 재현",
        "PR1", "PR2", "PR3", "multilingual_gap", "x-default",
        "156→162", "560→590", "156→172", "560→640",
        "1,987", "1,061", "972", "2,400", "1,291",
        "site/extra/tft/index.html", "site/extra/lol/index.html", "site/extra/genshin/index.html",
        "`#tft-data`", "`#lol-data`", "`#genshin-data`",
    ):
        assert needle in t, f"블루프린트 필수 표기 누락: {needle}"


def test_tracking_required_sections() -> None:
    t = _read(TRACKING)
    for needle in (
        "## 1. 1-PR 스위치 ON", "## 2. 부착 맵 25곳", "## 3. 개인정보 가드",
        "## 4. 수집: `POST /api/events/growth`", "## 5. 최소 일일 KPI 대시보드 쿼리 3개",
        "### Q1", "### Q2", "### Q3",
        "site/templates/base.html", "scripts/build.py", "nextjs-app/src/app/api/events/growth/route.ts",
        "nextjs-app/src/lib/analytics.ts", "supabase/growth_events.sql",
        "page_views", "browser_id", "Asia/Seoul", "is_test",
        "outbound_click", "team_code_copy", "coupon_copy", "summoner_search", "calc_use", "share_click", "quick_copy", "tab_switch",
    ):
        assert needle in t, f"맵 필수 표기 누락: {needle}"


# --------------------------------------------------------------------------- #
# 4. 실측 재현 (--measure)
# --------------------------------------------------------------------------- #
_HANGUL = re.compile(r"[\uac00-\ud7a3]")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _lits(src: str) -> list[str]:
    out = []
    for m in re.finditer(r'"([^"\n]*)"|\'([^\'\n]*)\'|`([^`]*?)`', src, re.S):
        s = _norm(m.group(1) or m.group(2) or m.group(3) or "")
        if _HANGUL.search(s):
            out.append(s)
    return out


def measure_hub(slug: str) -> dict:
    """블루프린트 §2.2 수치를 만든 함수 — 이벤트 모듈(PR #466)에 의존하지 않는다."""
    raw = _read(ROOT / "site" / "extra" / slug / "index.html")
    spans, pos = [], 0
    for m in re.finditer(r"<(script|style)\b[^>]*>.*?</\1>", raw, re.S):
        spans.append((pos, m.start()))
        pos = m.end()
    spans.append((pos, len(raw)))
    markup = "".join(raw[a:b] for a, b in spans)
    txt = [_norm(x.group(1)) for x in re.finditer(r">([^<>]+)<", markup) if _HANGUL.search(x.group(1))]
    attrs = []
    for m in re.finditer(r"<[^>]+>", markup):
        for am in re.finditer(r'=\s*"([^"]*)"', m.group(0)):
            if _HANGUL.search(am.group(1)):
                attrs.append(_norm(am.group(1)))
    jsons, ld, js = [], [], []
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", raw, re.S):
        a, b = m.group(1), m.group(2)
        found = [_norm(s) for s in re.findall(r'"([^"]*)"', b) if _HANGUL.search(s)]
        if "ld+json" in a:
            ld += found
        elif "application/json" in a:
            jsons += found
        elif "src=" not in a and b.strip():
            js += _lits(b)
    ts, as_, js_s, jss, ld_s = set(txt), set(attrs), set(jsons), set(js), set(ld)
    union = ts | as_ | js_s | jss | ld_s
    return {
        "slug": slug,
        "bytes": len(raw.encode("utf-8")),
        "lines": raw.count("\n") + 1,
        "static_text": len(ts),
        "static_attr": len(as_),
        "static_total": len(ts) + len(as_),
        "inline_json_data": len(js_s),
        "inline_jsonld": len(ld_s),
        "inline_json": len(js_s | ld_s),
        "inline_js": len(jss),
        "union_inline": len(union),
        "long25": sum(1 for x in union if len(x) >= 25),
        "hangul_static": sum(len(_HANGUL.findall(x)) for x in txt) + sum(len(_HANGUL.findall(x)) for x in attrs),
        "hangul_json": sum(len(_HANGUL.findall(x)) for x in jsons) + sum(len(_HANGUL.findall(x)) for x in ld),
        "hangul_js": sum(len(_HANGUL.findall(x)) for x in js),
    }


def measure_all() -> dict:
    return {slug: measure_hub(slug) for slug in ("lol", "tft", "genshin")}


def test_measure_snapshot_still_matches_source_shape() -> None:
    """수치가 커밋 스냅샷과 달라졌으면 이 테스트가 알려 준다(문서 §2.2 갱신 신호)."""
    m = measure_all()
    snap = {
        "lol": (581880, 6617, 348, 72, 864, 825, 1987),
        "tft": (368456, 7409, 191, 35, 558, 341, 1061),
        "genshin": (248587, 4154, 366, 23, 92, 566, 972),
    }
    drift = []
    for slug, exp in snap.items():
        got = (m[slug]["bytes"], m[slug]["lines"], m[slug]["static_text"], m[slug]["static_attr"],
               m[slug]["inline_json"], m[slug]["inline_js"], m[slug]["union_inline"])
        if got != exp:
            drift.append(f"{slug}: 기대 {exp} · 실측 {got}")
    assert not drift, (
        "기준 커밋 15350dbf 스냅샷과 다름 — site/extra/<hub>/index.html 이 바뀌었다면 "
        "`docs/280a-global-hubs-i18n-blueprint.md` §2.2 를 --measure 로 다시 재고 이 스냅샷을 갱신하라: "
        + " | ".join(drift))


def _main() -> int:
    if "--measure" in sys.argv:
        print(json.dumps(measure_all(), ensure_ascii=False, indent=1))
        return 0
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:  # noqa: PERF203
            failed += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"280a {'ok' if not failed else 'FAILED'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
