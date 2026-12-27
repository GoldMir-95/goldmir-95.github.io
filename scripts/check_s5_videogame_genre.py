#!/usr/bin/env python3
"""178-A — S5 VideoGame JSON-LD genre 누락 전수 점검기 · 공식 출처 기반 genre 매핑안 제시.

    python3 scripts/check_s5_videogame_genre.py
    python3 scripts/check_s5_videogame_genre.py --json
    python3 scripts/check_s5_videogame_genre.py --strict --json
    python3 scripts/check_s5_videogame_genre.py --dist dist --out reports/178a-s5-genre.json

읽기 전용이다. 빌드 산출물(`python3 scripts/build.py --clean` 의 dist/**)만 읽고
아무것도 수정하지 않는다.

점검 범위
  · `dist/**/*.html` 전부에서 `<script type="application/ld+json">` 블록을 전수 파싱한다.
  · `@type` 이 "VideoGame" 이거나 @type 배열에 "VideoGame" 을 포함한 **모든** 노드를 찾는다.
      - top    : @graph 최상위 노드(또는 문서 루트) — 174-A audit_seo_schema_rich.py S5 가 세는 범위
      - nested : 다른 노드 안(예: Article.about)의 중첩 VideoGame — 174-A S5 는 세지 않지만
                 같은 schema.org 타입이라 검색엔진은 읽는다(178-A 실측 81개)
  · 노드마다 genre 유무 · name · url · 언어(ko/en/zh-Hant) · 파일 경로 · JSON 경로를 기록한다.
  · 언어는 파일 경로의 첫 폴더(ko/ en/ zh-hant/)로 판정한다. 경로에 언어가 없으면
    url 의 언어 세그먼트를 보고, 그것도 없으면 "unknown" 으로 남긴다(날조 금지).

매핑안 (GENRE_PROPOSALS)
  · 누락 게임 slug 별로 **공식 출처**에서 확인한 genre 값을 언어별로 제시한다.
  · 공식 출처로 확인한 값만 채운다. 확인하지 못한 언어는 null + unverified_locales 표기
    (추측 날조 0건). 어느 언어도 확인하지 못한 게임은 status="unverified" · genre=null.
  · status: verified(3개 언어 모두 확인) · partial(일부 언어만 확인) · unverified(확인 0).
  · 이 스크립트는 매핑안을 제안만 한다 — scripts/build.py · data/** 는 수정하지 않는다.

종료 코드
  0  누락 0(기본 모드에서는 누락이 있어도 리포트만 하고 0) · --strict 는 누락 있으면 1
  1  --strict 인데 S5 누락 노드 있음 · 또는 JSON-LD 파싱 실패 있음
  2  입력 오류(dist 없음 · HTML 0)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = "178a-s5-genre-1.0"
TOOL = "check_s5_videogame_genre"
DEFAULT_ORIGIN = "https://goldmir-95.github.io"
LANGUAGES = ("ko", "en", "zh-Hant")
LANG_PATH_SEGMENT = {"ko": "ko", "en": "en", "zh-hant": "zh-Hant"}

LD_SCRIPT_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
TOP_PATH_RE = re.compile(r"^@graph\[\d+\]$")

# --------------------------------------------------------------------------- #
# 공식 출처 기반 genre 매핑안 (2026-12-27 KST 확인)
#
# 규칙
#   · genre[lang] 은 공식 출처 문구에서 확인한 장르 표기만 적는다.
#   · 출처는 공식 사이트 · 공식 상점(Steam/PlayStation/Xbox/App Store/Google Play 공식
#     배급 페이지) · 공식 보도자료만 쓴다. 위키·커뮤니티·미디어는 쓰지 않는다.
#   · 확인하지 못한 언어는 None + unverified_locales 에 넣는다.
# --------------------------------------------------------------------------- #
GENRE_PROPOSALS: dict[str, dict] = {
    "ananta": {
        "genre": {"ko": "어반 오픈 월드 RPG", "en": "Urban open world RPG",
                  "zh-Hant": "都市題材開放世界 RPG"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_app_store",
             "url": "https://apps.apple.com/kr/app/%EB%AC%B4%ED%95%9C%EB%8C%80/id6776533126",
             "quote": "어반 오픈 월드 RPG"},
            {"locale": "ko", "kind": "official_site", "url": "https://www.anantagame.com/kr/",
             "quote": "〈무한대〉는 도시를 무대로 한 오픈 월드 RPG입니다"},
            {"locale": "en", "kind": "official_site", "url": "https://www.anantagame.com/",
             "quote": "Welcome to ANANTA, an Urban Open World RPG"},
            {"locale": "en", "kind": "official_store",
             "url": "https://store.steampowered.com/app/4814120/",
             "quote": "Title: ANANTA Genre: Action, Adventure, RPG, Free To Play"},
            {"locale": "zh-Hant", "kind": "official_site",
             "url": "https://www.anantagame.com/zh-cht/",
             "quote": "《無限大》都市題材開放世界RPG，2027年1月15日全球上線。"},
        ],
        "note": "공식 사이트·공식 앱스토어 표기 기준. PlayStation KR 장르 표기는 '롤플레잉 게임, 어드벤처, 액션'.",
    },
    "gta-6": {
        "genre": {"ko": "액션 어드벤처", "en": "Action Adventure", "zh-Hant": "動作與冒險"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_store",
             "url": "https://www.xbox.com/ko-kr/games/grand-theft-auto-vi",
             "quote": "장르: 액션 어드벤처"},
            {"locale": "en", "kind": "official_store",
             "url": "https://www.xbox.com/en-US/games/grand-theft-auto-vi",
             "quote": "Genre: Action Adventure"},
            {"locale": "zh-Hant", "kind": "official_store",
             "url": "https://www.xbox.com/zh-TW/games/store/grand-theft-auto-vi/9NL3WWNZLZZN",
             "quote": "Rockstar Games•動作與冒險"},
        ],
        "note": "Rockstar 공식 사이트(rockstargames.com/VI)에는 장르 표기가 없어 공식 콘솔 스토어(Xbox) 표기를 채택. "
                "PlayStation KR '액션' · PlayStation TW '動作'과도 일치.",
    },
    "dednet": {
        "genre": {"ko": "멀티플레이어 FPS, 로그라이트", "en": "Multiplayer FPS, Roguelite",
                  "zh-Hant": "多人第一人稱射擊, Roguelite"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_store",
             "url": "https://store.playstation.com/ko-kr/concept/10015274",
             "quote": "슈터 게임플레이와 런을 거듭하며 성장하는 로그라이트 요소를 결합한 새로운 멀티플레이어 FPS입니다"},
            {"locale": "en", "kind": "official_store",
             "url": "https://store.steampowered.com/app/2726580/",
             "quote": "PUBG: DED.NET is a multi-player FPS with roguelite elements set in 1990’s Cascadia."},
            {"locale": "en", "kind": "official_store",
             "url": "https://store.playstation.com/en-us/concept/10015274",
             "quote": "Genres: Action — multiplayer FPS that combines shooter gameplay with roguelite progression across runs"},
            {"locale": "zh-Hant", "kind": "official_store",
             "url": "https://store.playstation.com/zh-hant-tw/concept/10015274",
             "quote": "《PUBG: DED.NET》是一款全新的多人第一人稱射擊遊戲，結合了射擊遊戲玩法與跨局的 Roguelite 進度"},
        ],
        "note": "공식 사이트(ded.net/ko)은 '배틀로얄' 표현을 쓰고, 공식 상점의 'Genre' 필드는 Action. "
                "게임 소개 문구의 FPS + 로그라이트를 채택.",
    },
    "palworld-mobile": {
        "genre": {"ko": "액션 어드벤처", "en": "Action Adventure", "zh-Hant": "動作冒險"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_site", "url": "https://palworldm.com/ko",
             "quote": "팰과 함께하는 액션 어드벤처!"},
            {"locale": "en", "kind": "official_site", "url": "https://palworldm.com/en",
             "quote": "Action Adventure with Pals!"},
            {"locale": "zh-Hant", "kind": "official_site", "url": "https://palworldm.com/zh-tw",
             "quote": "與帕魯一同展開的動作冒險！"},
        ],
        "note": "공식 사이트 첫 문구 기준. 본문 섹션은 SURVIVAL·COMBAT·CRAFTING·TOGETHER.",
    },
    "silver-palace": {
        "genre": {"ko": "오픈월드 추리 어드벤처 ARPG", "en": "Open-world detective action RPG",
                  "zh-Hant": "開放世界 ARPG"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_press",
             "url": "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=3",
             "quote": "신작 오픈월드 추리 어드벤처 ARPG '실버 팰리스'"},
            {"locale": "en", "kind": "official_press",
             "url": "https://www.elementagames.com/en-us/newsDetail/?id=14",
             "quote": "Elementa's Unreal Engine 5-powered open-world detective action RPG, Silver Palace"},
            {"locale": "en", "kind": "official_app_store",
             "url": "https://play.google.com/store/apps/details?id=com.elementagames.silverpalace.google",
             "quote": "Silver Palace is an open-world detective action RPG."},
            {"locale": "zh-Hant", "kind": "official_site", "url": "https://www.elementagames.com/zh-tw/",
             "quote": "Elementa 精心打造的開放世界 ARPG 旗艦巨作"},
        ],
        "note": "공식 Elementa 보도자료·공식 스토어 목록 기준. zh-Hant 는 공식 사이트의 '開放世界 ARPG' 표기.",
    },
    "genshin": {
        "genre": {"ko": "오픈 월드 어드벤처 RPG", "en": "Open-world adventure RPG",
                  "zh-Hant": "開放世界冒險 RPG"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_store",
             "url": "https://store.playstation.com/ko-kr/product/EP6261-PPSA02584_00-OSRELSIEEGENSHIN",
             "quote": "<원신>은 새로운 오픈 월드 어드벤처 RPG입니다."},
            {"locale": "en", "kind": "official_store",
             "url": "https://www.playstation.com/en-us/games/genshin-impact/",
             "quote": "Genshin Impact is an open-world adventure RPG."},
            {"locale": "zh-Hant", "kind": "official_app_store",
             "url": "https://apps.apple.com/hk/app/id1517783697",
             "quote": "《原神》是一款全新的開放世界冒險RPG。"},
        ],
        "note": "COGNOSPHERE(공식 배급) PlayStation·App Store 목록 문구 기준.",
    },
    "lol": {
        "genre": {"ko": "5대5 MOBA", "en": "5v5 MOBA", "zh-Hant": "5v5 MOBA"},
        "unverified_locales": [],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_site", "url": "https://www.leagueoflegends.com/ko-kr/",
             "quote": "리그 오브 레전드는 팀끼리 전투를 펼치고 상대 넥서스를 파괴해야 하는 5대5 MOBA 게임입니다."},
            {"locale": "en", "kind": "official_site", "url": "https://www.leagueoflegends.com/en-us/",
             "quote": "League of Legends — A 5v5 MOBA where teams battle to destroy the enemy Nexus"},
            {"locale": "zh-Hant", "kind": "official_site", "url": "https://www.leagueoflegends.com/zh-tw/",
             "quote": "在這款5v5 MOBA遊戲中"},
        ],
        "note": "Riot 공식 사이트 첫 문구 기준.",
    },
    "maplestory": {
        "genre": {"ko": "2D 횡스크롤 온라인 RPG", "en": "2D side-scrolling MMORPG", "zh-Hant": None},
        "unverified_locales": ["zh-Hant"],
        "verified_at": "2026-12-27",
        "sources": [
            {"locale": "ko", "kind": "official_site",
             "url": "https://maplestory.nexon.com/guide/n23gameinformation/articles/147377",
             "quote": "메이플스토리는 PC용 클라이언트를 기반으로 즐기는 2D 횡스크롤 온라인 RPG입니다."},
            {"locale": "en", "kind": "official_site",
             "url": "https://support-maplestory.nexon.com/hc/en-us/articles/43855651499284",
             "quote": "MapleStory is an online, 2D MMORPG"},
            {"locale": "en", "kind": "official_store",
             "url": "https://store.steampowered.com/app/216150/MapleStory/",
             "quote": "the original side-scrolling MMORPG"},
        ],
        "note": "zh-Hant 는 대만 공식 사이트(maplestory.beanfun.com)에서 장르 문구를 확인하지 못해 null(unverified). "
                "추측으로 채우지 않는다.",
    },
}


# --------------------------------------------------------------------------- #
# 파싱 · 스캔
# --------------------------------------------------------------------------- #
def _type_list(node: dict) -> list[str]:
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def is_videogame(node: object) -> bool:
    return isinstance(node, dict) and "VideoGame" in _type_list(node)


def walk_videogame_nodes(value: object, path: str = "") -> list[tuple[str, dict]]:
    """JSON 값 안의 모든 VideoGame 노드를 (경로, 노드) 로 돌려준다(중첩 포함)."""
    out: list[tuple[str, dict]] = []
    if isinstance(value, dict):
        if is_videogame(value):
            out.append((path or "$", value))
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            out.extend(walk_videogame_nodes(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            out.extend(walk_videogame_nodes(child, f"{path}[{index}]"))
    return out


def scope_of(json_path: str) -> str:
    """top = @graph 최상위 노드(또는 문서 루트), nested = 다른 노드 안(예: @graph[0].about)."""
    if json_path == "$" or TOP_PATH_RE.match(json_path):
        return "top"
    return "nested"


def lang_of_file(rel: str) -> str | None:
    parts = rel.replace("\\", "/").split("/")
    if len(parts) > 1:
        return LANG_PATH_SEGMENT.get(parts[0].lower())
    return None


def lang_of_url(url: object) -> str | None:
    if not isinstance(url, str) or not url:
        return None
    path = re.sub(r"^[a-z]+://[^/]+", "", url)
    segs = [s for s in path.split("/") if s]
    if segs:
        return LANG_PATH_SEGMENT.get(segs[0].lower())
    return None


def game_slug_of_url(url: object) -> str | None:
    if not isinstance(url, str) or not url:
        return None
    path = re.sub(r"^[a-z]+://[^/]+", "", url)
    segs = [s for s in path.split("/") if s]
    if segs and segs[0].lower() in LANG_PATH_SEGMENT:
        segs = segs[1:]
    return segs[0].lower() if segs else None


def normalize_genre(value: object) -> object:
    """genre 값을 문자열 또는 비어 있지 않은 문자열 목록으로 정규화한다(없으면 None)."""
    if isinstance(value, str):
        s = value.strip()
        return s or None
    if isinstance(value, list):
        items = [x.strip() for x in value if isinstance(x, str) and x.strip()]
        return items or None
    return None


def _ld_blocks(html: str) -> list[str]:
    return LD_SCRIPT_RE.findall(html)


def scan_dist(dist_dir: Path, origin: str = DEFAULT_ORIGIN) -> dict:
    """dist/** 전체를 스캔해 노드 목록과 집계를 돌려준다(읽기 전용)."""
    dist_dir = Path(dist_dir)
    html_files = sorted(p for p in dist_dir.rglob("*.html") if p.is_file())

    nodes: list[dict] = []
    parse_failures: list[dict] = []
    blocks_total = 0
    blocks_parsed = 0

    for path in html_files:
        rel = path.relative_to(dist_dir).as_posix()
        html = path.read_text(encoding="utf-8", errors="replace")
        for index, block in enumerate(_ld_blocks(html)):
            blocks_total += 1
            try:
                doc = json.loads(block)
            except ValueError as exc:
                parse_failures.append({"file": rel, "block": index, "error": str(exc)})
                continue
            blocks_parsed += 1
            for json_path, node in walk_videogame_nodes(doc):
                url = node.get("url") if isinstance(node.get("url"), str) else None
                url_lang = lang_of_url(url if url else None)
                lang = lang_of_file(rel) or url_lang or "unknown"
                game = game_slug_of_url(url) if url else None
                if game is None and url:
                    game = game_slug_of_url(f"{origin}/{rel}")
                genre = normalize_genre(node.get("genre"))
                nodes.append({
                    "file": rel,
                    "lang": lang,
                    "scope": scope_of(json_path),
                    "json_path": json_path,
                    "game": game,
                    "name": node.get("name") if isinstance(node.get("name"), str) else None,
                    "url": url,
                    "genre": genre,
                    "has_genre": bool(genre),
                })

    nodes.sort(key=lambda n: (n["file"], n["json_path"]))

    by_game: dict[str, dict] = {}
    for node in nodes:
        slug = node["game"] or "(unknown)"
        g = by_game.setdefault(slug, {
            "total": 0, "present": 0, "missing": 0,
            "top_level_total": 0, "top_level_missing": 0,
            "nested_total": 0, "nested_missing": 0,
            "observed_languages": [],
            "missing_languages": {},
        })
        g["total"] += 1
        if node["has_genre"]:
            g["present"] += 1
        else:
            g["missing"] += 1
            g["missing_languages"][node["lang"]] = g["missing_languages"].get(node["lang"], 0) + 1
        if node["scope"] == "top":
            g["top_level_total"] += 1
            if not node["has_genre"]:
                g["top_level_missing"] += 1
        else:
            g["nested_total"] += 1
            if not node["has_genre"]:
                g["nested_missing"] += 1

    for slug, g in by_game.items():
        g["observed_languages"] = sorted({n["lang"] for n in nodes if (n["game"] or "(unknown)") == slug})
        g["missing_languages"] = dict(sorted(g["missing_languages"].items()))

    missing_nodes = [n for n in nodes if not n["has_genre"]]
    missing_games = sorted({n["game"] or "(unknown)" for n in missing_nodes})

    return {
        "html_files": [p.relative_to(dist_dir).as_posix() for p in html_files],
        "nodes": nodes,
        "missing_nodes": missing_nodes,
        "by_game": dict(sorted(by_game.items())),
        "missing_games": missing_games,
        "parse_failures": parse_failures,
        "blocks_total": blocks_total,
        "blocks_parsed": blocks_parsed,
    }


def proposal_for(slug: str, observed: dict | None = None) -> dict:
    """누락 게임 slug 의 매핑안. GENRE_PROPOSALS 에 없으면 status=unverified · genre=null."""
    entry = GENRE_PROPOSALS.get(slug)
    observed_block = None
    if observed:
        observed_block = {k: observed.get(k) for k in
                          ("total", "missing", "top_level_total", "top_level_missing",
                           "nested_total", "nested_missing", "observed_languages",
                           "missing_languages")}
    if entry is None:
        return {
            "slug": slug,
            "status": "unverified",
            "genre": {"ko": None, "en": None, "zh-Hant": None},
            "unverified_locales": list(LANGUAGES),
            "verified_at": None,
            "sources": [],
            "note": "공식 출처 미확인 — 매핑안 없음(추측 금지)",
            "observed": observed_block,
        }
    genre = {lang: entry["genre"].get(lang) for lang in LANGUAGES}
    unverified = [lang for lang in LANGUAGES if genre.get(lang) is None]
    verified_langs = [lang for lang in LANGUAGES if genre.get(lang) is not None]
    if not verified_langs:
        status = "unverified"
    elif unverified:
        status = "partial"
    else:
        status = "verified"
    return {
        "slug": slug,
        "status": status,
        "genre": genre,
        "unverified_locales": unverified,
        "verified_at": entry.get("verified_at"),
        "sources": entry.get("sources", []),
        "note": entry.get("note", ""),
        "observed": observed_block,
    }


def build_report(dist_dir: Path, *, origin: str = DEFAULT_ORIGIN, strict: bool = False,
                 dist_label: str | None = None) -> dict:
    scanned = scan_dist(dist_dir, origin=origin)
    nodes = scanned["nodes"]
    top_level = [n for n in nodes if n["scope"] == "top"]
    nested = [n for n in nodes if n["scope"] == "nested"]
    missing = scanned["missing_nodes"]
    missing_top = [n for n in missing if n["scope"] == "top"]
    missing_nested = [n for n in missing if n["scope"] == "nested"]
    parse_failures = scanned["parse_failures"]

    proposals = [proposal_for(slug, scanned["by_game"].get(slug)) for slug in scanned["missing_games"]]
    status_counts = {"verified": 0, "partial": 0, "unverified": 0}
    for p in proposals:
        status_counts[p["status"]] = status_counts.get(p["status"], 0) + 1

    findings: list[dict] = []
    for failure in parse_failures:
        findings.append({
            "rule": "S5-PARSE", "level": "error", "target": failure["file"],
            "message": f"JSON-LD 블록 #{failure['block'] + 1} 파싱 오류: {failure['error']}",
        })
    if missing:
        findings.append({
            "rule": "S5", "level": "warn", "target": None,
            "message": (f"VideoGame JSON-LD {len(missing)}개 노드(top {len(missing_top)} · "
                        f"nested {len(missing_nested)})에 genre 없음 — 누락 게임 "
                        f"{len(scanned['missing_games'])}종: {', '.join(scanned['missing_games'])}"),
        })
    for p in proposals:
        if p["status"] == "partial":
            findings.append({
                "rule": "S5-PROPOSAL", "level": "info", "target": p["slug"],
                "message": f"{p['slug']}: {', '.join(p['unverified_locales'])} 장르 공식 출처 미확인 — null(unverified)",
            })
        elif p["status"] == "unverified":
            findings.append({
                "rule": "S5-PROPOSAL", "level": "warn", "target": p["slug"],
                "message": f"{p['slug']}: 공식 출처로 확인한 genre 없음 — 매핑안 null(unverified)",
            })

    errors = len(parse_failures) + sum(1 for f in findings if f["level"] == "error")
    if not parse_failures and not missing:
        state = "pass"
    elif parse_failures:
        state = "fail"
    else:
        state = "warn"
    exit_code = 1 if (errors > 0 or (strict and len(missing) > 0)) else 0

    return {
        "schema_version": SCHEMA_VERSION,
        "tool": TOOL,
        "dist": dist_label if dist_label is not None else str(dist_dir),
        "origin": origin,
        "summary": {
            "status": state,
            "strict": bool(strict),
            "exit_code": exit_code,
            "html_files_scanned": len(scanned["html_files"]),
            "ld_blocks_total": scanned["blocks_total"],
            "ld_blocks_parsed": scanned["blocks_parsed"],
            "ld_blocks_parse_failed": len(parse_failures),
            "videogame_nodes_total": len(nodes),
            "top_level_nodes": len(top_level),
            "nested_nodes": len(nested),
            "genre_present": len(nodes) - len(missing),
            "missing_genre": len(missing),
            "top_level_missing": len(missing_top),
            "nested_missing": len(missing_nested),
            "missing_games": scanned["missing_games"],
            "proposal_status_counts": status_counts,
            "partial_proposal_games": sorted(p["slug"] for p in proposals if p["status"] == "partial"),
            "unverified_proposal_games": sorted(p["slug"] for p in proposals if p["status"] == "unverified"),
        },
        "by_game": scanned["by_game"],
        "nodes": nodes,
        "missing_nodes": missing,
        "missing_files": sorted({n["file"] for n in missing}),
        "parse_failures": parse_failures,
        "proposals": proposals,
        "findings": findings,
    }


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def render_text(report: dict) -> str:
    s = report["summary"]
    lines = [
        f"[178a-s5] {report['dist']} — HTML {s['html_files_scanned']}쪽 · "
        f"JSON-LD 블록 {s['ld_blocks_parsed']}/{s['ld_blocks_total']} 파싱"
        + (f" (실패 {s['ld_blocks_parse_failed']})" if s["ld_blocks_parse_failed"] else ""),
        f"  VideoGame 노드 {s['videogame_nodes_total']}개 "
        f"(top {s['top_level_nodes']} · nested {s['nested_nodes']}) — "
        f"genre 있음 {s['genre_present']} · 누락 {s['missing_genre']} "
        f"(top {s['top_level_missing']} · nested {s['nested_missing']})",
    ]
    parts = []
    for slug in s["missing_games"]:
        g = report["by_game"][slug]
        bits = []
        if g["top_level_missing"]:
            bits.append(f"top {g['top_level_missing']}/{g['top_level_total']}")
        if g["nested_missing"]:
            bits.append(f"nested {g['nested_missing']}/{g['nested_total']}")
        parts.append(f"{slug}({', '.join(bits)})")
    if parts:
        lines.append("  누락 게임: " + " · ".join(parts))
    counts = s["proposal_status_counts"]
    lines.append(f"  매핑안: verified {counts.get('verified', 0)} · partial {counts.get('partial', 0)} · "
                 f"unverified {counts.get('unverified', 0)}")
    for p in report["proposals"]:
        if p["status"] == "partial":
            lines.append(f"    · {p['slug']} — {', '.join(p['unverified_locales'])} 미확인(null/unverified)")
        elif p["status"] == "unverified":
            lines.append(f"    · {p['slug']} — 공식 확인 0건(null/unverified)")
    suffix = ""
    if s["status"] == "warn" and not s["strict"]:
        suffix = " — --strict 시 exit 1"
    lines.append(f"  결과: {s['status']} — 누락 {s['missing_genre']}{suffix}")
    for f in report["findings"]:
        if f["level"] == "error":
            lines.append(f"  - [error] {f['rule']} {f['message']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="178-A S5 VideoGame JSON-LD genre 누락 전수 점검기 (읽기 전용)")
    ap.add_argument("--dist", default=str(ROOT / "dist"), help="빌드 산출물 경로 (기본 <repo>/dist)")
    ap.add_argument("--origin", default=DEFAULT_ORIGIN, help="사이트 오리진 (기본 goldmir-95.github.io)")
    ap.add_argument("--json", action="store_true", help="JSON 리포트를 표준출력에 출력")
    ap.add_argument("--out", default=None, help="JSON 리포트를 이 경로에도 저장")
    ap.add_argument("--strict", action="store_true", help="S5 누락이 있으면 종료 코드 1")
    ap.add_argument("--quiet", action="store_true", help="텍스트 요약 생략(--json 과 함께)")
    args = ap.parse_args(argv)

    dist = Path(args.dist)
    if not dist.is_dir():
        msg = f"dist 디렉터리 없음: {args.dist} — python3 scripts/build.py --clean 먼저 실행"
        if args.json:
            print(json.dumps({
                "schema_version": SCHEMA_VERSION, "tool": TOOL,
                "summary": {"status": "fail", "exit_code": 2, "strict": bool(args.strict),
                            "missing_genre": 0, "issues": [msg]},
                "findings": [{"rule": "S5-DIST", "level": "error", "target": None, "message": msg}],
            }, ensure_ascii=False, indent=2))
        else:
            print(f"[178a-s5] {msg}", file=sys.stderr)
        return 2

    try:
        dist_label = dist.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        dist_label = str(args.dist)

    report = build_report(dist, origin=args.origin, strict=bool(args.strict), dist_label=dist_label)
    if report["summary"]["html_files_scanned"] == 0:
        msg = f"HTML 파일이 없습니다: {args.dist}"
        if args.json:
            print(json.dumps({"schema_version": SCHEMA_VERSION, "tool": TOOL,
                              "summary": {"status": "fail", "exit_code": 2, "strict": bool(args.strict),
                                          "html_files_scanned": 0, "issues": [msg]},
                              "findings": [{"rule": "S5-DIST", "level": "error", "target": None,
                                            "message": msg}]}, ensure_ascii=False, indent=2))
        else:
            print(f"[178a-s5] {msg}", file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif not args.quiet:
        print(render_text(report))
    return report["summary"]["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
