#!/usr/bin/env python3
"""197-B 묶음2 — tft 19.2 중복 제거, pokemon·arc-raiders 설명 정제 검증.

- tft: title·description·og:title·og:description·JSON-LD 설명 각각
  '19.2' 1회 이하 (같은 필드 안 중복 0), 핵심 키워드 유지
- pokemon·arc-raiders: meta description 80~110자, 기존 핵심 사실 유지
실행: python3 -m pytest tests/197b/test_meta.py -q
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _head(slug):
    html = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
    return html.split("</head>")[0]


def _title(head):
    return re.search(r"<title>(.*?)</title>", head).group(1)


def _meta(head, attr, name):
    return re.search(rf'<meta {attr}="{re.escape(name)}" content="([^"]*)"', head).group(1)


def test_tft_no_duplicate_19_2_per_meta_field():
    head = _head("tft")
    fields = {
        "title": _title(head),
        "description": _meta(head, "name", "description"),
        "og:title": _meta(head, "property", "og:title"),
        "og:description": _meta(head, "property", "og:description"),
    }
    ld = json.loads(re.search(r'application/ld\+json">(.*?)</script>', head).group(1))
    fields["json-ld description"] = ld["@graph"][0]["description"]
    for name, value in fields.items():
        assert value.count("19.2") <= 1, (name, value)
        assert value == value.strip(), (name, value)
    for keyword in ["롤토체스", "19.2", "메타 덱 티어표", "아이템 조합표", "시즌 19", "프리즘 투어"]:
        assert keyword in fields["title"], keyword


def test_pokemon_description_length_and_facts():
    desc = _meta(_head("pokemon"), "name", "description")
    assert 80 <= len(desc) <= 110, (len(desc), desc)
    for fact in ["포켓몬 챔피언스", "시즌 M-9", "싱글·더블 사용률", "18타입 상성 계산기",
                 "최상위 배틀팀 4팀", "샘플 세팅", "도구 채용률", "레귤레이션 M-D", "메가진화"]:
        assert fact in desc, fact


def test_arc_raiders_description_length_and_facts():
    desc = _meta(_head("arc-raiders"), "name", "description")
    assert 80 <= len(desc) <= 110, (len(desc), desc)
    for fact in ["아크 레이더스", "2.12.0", "무기 26종 티어·비교표", "출격 로드아웃 플래너",
                 "맵 7종", "ARC 적 26종 공략", "초보·상황별 추천 로드아웃"]:
        assert fact in desc, fact
