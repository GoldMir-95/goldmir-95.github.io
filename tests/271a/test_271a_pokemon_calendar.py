#!/usr/bin/env python3
"""271-A: 포켓몬 챔피언스 「New Year's Campaign 2027! Mega Evolve Ampharos!」 캘린더 SSOT 등록 가드.

    python3 -m pytest tests/271a -q
    TZ=UTC python3 scripts/build.py --clean && python3 tests/271a/test_271a_pokemon_calendar.py

검증 범위
  1) calendar EVENTS 에 `k-ny2027` 존재 — g·t·start·end·src·checked · 기존 k-bp·p-banner 무수정
  2) note 정직성 — EN(10:59 KST)·JA(23:59 JST) 종료 시각 차이 · 한국어 공지 미게시로 한국 종료 시각 미확정 ·
     보상(앰파르·앰파르나이트·2,027 VP·게임 내 우편함)
  3) SSOT 드리프트 0 — calendar-events.json · /my/ EVENTS · /feed/ 레일·noscript 에 `k-ny2027` 노출
  4) /feed/ '이번 주 확인할 것' 레일 — 마감(data-until) 순 · 다일 일정은 마감일(01-14)로 표시(경과한 시작일 01-01 아님)
  5) 빌드 산출물(dist) — /calendar/ · /feed/ · /my/ 노출(빌드 전이면 생략)
  6) nexa-shared-data.js sha256 불변
  7) (node 있으면) 캘린더 EVENTS 블록 JS 파싱 · k-ny2027 필드 · /my/ EVENTS 27건
  8) 문서 docs/271a-pokemon-newyear-campaign-ssot.md 근거 커버리지
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CAL_PATH = ROOT / "site" / "extra" / "calendar" / "index.html"
MY_PATH = ROOT / "site" / "extra" / "my" / "index.html"
FEED_PATH = ROOT / "site" / "extra" / "feed" / "index.html"
EVENTS_JSON = ROOT / "data" / "generated" / "calendar-events.json"
SHARED_PATH = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
SSOT_SCRIPT = ROOT / "scripts" / "sync_calendar_ssot.py"
DOC = ROOT / "docs" / "271a-pokemon-newyear-campaign-ssot.md"
DIST = ROOT / "dist"
NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

EID = "k-ny2027"
SRC_EN = "https://champions-news.pokemon-home.com/en/page/897.html"
SRC_JA = "https://champions-news.pokemon-home.com/ja/page/897.html"
CHECKED = "2027-01-02 15:35 KST"


def _load_ssot():
    spec = importlib.util.spec_from_file_location("calendar_ssot_271a", SSOT_SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _events() -> dict[str, dict]:
    events, _ = _load_ssot().load_calendar_events()
    return {ev["id"]: ev for ev in events}


def _my_block() -> str:
    html = MY_PATH.read_text(encoding="utf-8")
    m = re.search(r"/\* calendar-ssot:start key=my-events[^*]*\*/\n(.*?)\n\s*/\* calendar-ssot:end \*/", html, re.S)
    assert m, "my/index.html my-events 마커 블록 없음"
    return m.group(1)


def _feed_block(key: str) -> str:
    html = FEED_PATH.read_text(encoding="utf-8")
    m = re.search(rf"calendar-ssot:start key={key}[^>]*-->\n(.*?)\n\s*<!-- calendar-ssot:end -->", html, re.S)
    assert m, f"feed/index.html {key} 마커 블록 없음"
    return m.group(1)


# --------------------------------------------------------------------------- #
# 1) 이벤트 등록 필드 · 기존 임박 일정 무수정
# --------------------------------------------------------------------------- #
def test_k_ny2027_registered_with_official_source():
    ev = _events()
    assert EID in ev, sorted(ev)
    e = ev[EID]
    assert e["g"] == "pokemon" and e["t"] == "event"
    assert e["short"] == "뉴이어 캠페인 종료"
    assert "New Year's Campaign 2027" in e["title"] and "Ampharos" in e["title"]
    assert e["start"] == "2027-01-01T11:00" and e["end"] == "2027-01-14T10:59"
    assert e["src"] == SRC_EN
    assert e["srcName"].startswith("포켓몬 챔피언스 공식") and "2027" in e["srcName"]
    assert e["checked"] == CHECKED
    # id 명명 규칙(k-*) · 중복 없음
    assert [k for k in ev if k == EID] == [EID]


def test_urgent_january_events_left_untouched():
    ev = _events()
    # 270-A 재확인에서 변동 없음이 확인된 기존 임박 일정 — 271-A 는 무수정 유지
    assert ev["k-bp"]["start"] == "2027-01-06T10:59" and ev["k-bp"]["checked"] == "2027-01-01 18:05 KST"
    assert ev["k-bp"]["src"] == "https://champions-news.pokemon-home.com/en/page/885.html"
    assert ev["p-banner"]["start"] == "2027-01-04T11:59" and ev["p-banner"]["checked"] == "2027-01-01 18:05 KST"
    assert ev["p-banner"]["src"] == "https://silverpalace.elementagames.com/ko-kr/news"


# --------------------------------------------------------------------------- #
# 2) note 정직성 — EN/JA 종료 시각 차이 · 한국어 미게시 · 보상
# --------------------------------------------------------------------------- #
def test_note_states_en_ja_difference_and_missing_korean_notice():
    note = _events()[EID]["note"]
    # EN 원문 시각(UTC)과 KST 환산
    assert "2027-01-01 02:00 UTC" in note and "2027-01-14 01:59 UTC" in note
    assert "01-01 11:00" in note and "10:59 KST" in note
    # JA 공지는 23:59(JST) — EN과 13시간 차이
    assert "23:59(JST)" in note and "종료 시각이 다름" in note
    # 한국어 공지가 없다는 사실과 한국 종료 시각 미확정을 숨기지 않는다
    assert "한국어 공지 미게시" in note and "소식 목록" in note
    assert "한국 종료 시각 미확정" in note
    # 보상 3종 + 수령처
    assert "앰파르" in note and "앰파르나이트" in note and "2,027 VP" in note
    assert "우편함" in note


# --------------------------------------------------------------------------- #
# 3) SSOT 생성물 노출 — calendar-events.json · /my/ · /feed/
# --------------------------------------------------------------------------- #
def test_ssot_generated_artifacts_expose_event():
    ssot = _load_ssot()
    assert ssot.check_state() == [], ssot.check_state()

    gen = json.loads(EVENTS_JSON.read_text(encoding="utf-8"))
    assert gen["count"] == 27
    row = next((e for e in gen["events"] if e["id"] == EID), None)
    assert row is not None, "calendar-events.json 에 k-ny2027 없음"
    cal = _events()[EID]
    for key in ("g", "t", "short", "title", "start", "end", "note", "src", "srcName", "checked"):
        assert row[key] == cal[key], key

    my = _my_block()
    assert f'id: "{EID}"' in my
    assert 'start: "2027-01-01T11:00", end: "2027-01-14T10:59"' in my
    assert f'checked: "{CHECKED}"' in my
    assert len(re.findall(r'id: "', my)) == 27

    rail = _feed_block("feed-rail")
    assert f'<li data-until="2027-01-14T10:59"><b>01-14</b>' in rail
    assert "포켓몬 챔피언스 · 뉴이어 캠페인 종료" in rail
    assert f"캘린더 확인 {CHECKED[:10]}" in rail

    noscript = _feed_block("feed-noscript")
    assert "01-01~01-14 포켓몬 챔피언스 · 뉴이어 캠페인 종료" in noscript
    assert "10:59 KST까지" in noscript

    # 허브 카드 일정 수 문구도 27건과 일치
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]["hub.calendar.card"]
    assert "일정 27건" in i18n["ko"] and "27 events" in i18n["en"] and "27 項" in i18n["zh-Hant"]


# --------------------------------------------------------------------------- #
# 4) 레일 정렬·표시 — 마감(data-until) 순, 다일 일정은 마감일로
# --------------------------------------------------------------------------- #
def test_feed_rail_deadline_order_and_multiday_deadline_date():
    rail = _feed_block("feed-rail")
    untils = re.findall(r'data-until="([^"]+)"', rail)
    assert len(untils) == 5, untils
    assert untils == sorted(untils), f"레일이 마감 순이 아님: {untils}"
    assert untils[-1] == "2027-01-14T10:59", untils
    # 표시 날짜는 data-until 의 날짜와 같아야 한다(경과한 시작일 01-01 이 아니라 마감일 01-14)
    for line in rail.splitlines():
        m = re.search(r'data-until="(\d{4}-\d{2}-\d{2})[^"]*"><b>(\d{2}-\d{2})</b>', line)
        if m:
            assert m.group(1)[5:] == m.group(2), line.strip()
    assert '<b>01-01</b>' not in rail

    # 다른 기준일에도 마감 순 5→4→2→0
    ssot = _load_ssot()
    html = FEED_PATH.read_text(encoding="utf-8")

    def rail_lines(out: str) -> list[str]:
        m = re.search(r"calendar-ssot:start key=feed-rail ref=\d{4}-\d{2}-\d{2}[^>]*-->\n(.*?)\n\s*<!-- calendar-ssot:end -->", out, re.S)
        return [ln for ln in m.group(1).splitlines() if "<li" in ln]

    assert len(rail_lines(html)) == 5
    d05 = rail_lines(ssot.inject_feed(html, "2027-01-05"))
    assert len(d05) == 4 and d05[-1].strip().startswith('<li data-until="2027-01-14T10:59">')
    d08 = rail_lines(ssot.inject_feed(html, "2027-01-08"))
    assert [re.search(r'data-until="([^"]+)"', ln).group(1) for ln in d08] == ["2027-01-14T10:59", "2027-01-15T23:59"]
    assert "예정된 일정이 없습니다" in ssot.inject_feed(html, "2027-01-20")


# --------------------------------------------------------------------------- #
# 5) 빌드 산출물(dist) 노출 — /calendar/ · /feed/ · /my/
# --------------------------------------------------------------------------- #
def test_dist_pages_expose_event_after_build():
    dist_cal = DIST / "calendar" / "index.html"
    dist_feed = DIST / "feed" / "index.html"
    dist_my = DIST / "my" / "index.html"
    if not (dist_cal.is_file() and dist_feed.is_file() and dist_my.is_file()):
        return  # 빌드 산출물 없으면 생략(로컬 검증은 build --clean 후 실행)

    cal = dist_cal.read_text(encoding="utf-8")
    assert f'{{ id: "{EID}"' in cal and f'src: "{SRC_EN}"' in cal
    assert "뉴이어 캠페인 종료" in cal

    feed = dist_feed.read_text(encoding="utf-8")
    m = re.search(r"calendar-ssot:start key=feed-rail [^>]*-->\n(.*?)\n\s*<!-- calendar-ssot:end -->", feed, re.S)
    assert m and '<li data-until="2027-01-14T10:59"><b>01-14</b>' in m.group(1)
    assert "뉴이어 캠페인 종료" in m.group(1)
    mn = re.search(r"calendar-ssot:start key=feed-noscript [^>]*-->\n(.*?)\n\s*<!-- calendar-ssot:end -->", feed, re.S)
    assert mn and "01-01~01-14 포켓몬 챔피언스 · 뉴이어 캠페인 종료" in mn.group(1)

    my = dist_my.read_text(encoding="utf-8")
    assert f'id: "{EID}"' in my and 'start: "2027-01-01T11:00", end: "2027-01-14T10:59"' in my

    # 허브 카드 일정 수 표기(홈 검색 색인에 실림)도 27건과 일치 — 색인 산출물이 있으면 확인
    search = DIST / "assets" / "data" / "search.json"
    if search.is_file():
        assert "일정 27건" in search.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 6) nexa-shared-data.js 불변
# --------------------------------------------------------------------------- #
def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED_PATH.read_bytes()).hexdigest() == NEXA_SHARED_SHA


# --------------------------------------------------------------------------- #
# 7) node 있으면 캘린더 EVENTS JS 파싱 · /my/ EVENTS 27건
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — 캘린더 EVENTS JS 파싱 생략")
def test_calendar_events_block_parses_with_node():
    html = CAL_PATH.read_text(encoding="utf-8")
    start = html.index("var EVENTS = [")
    end = html.index("];", start) + 2
    script = (
        html[start:end]
        + "\nvar e = EVENTS.filter(function (x) { return x.id === '"
        + EID
        + "'; })[0] || null;"
        + "\nconsole.log(JSON.stringify({ n: EVENTS.length, e: e }));"
    )
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["n"] == 27
    e = data["e"]
    assert e and e["g"] == "pokemon" and e["t"] == "event"
    assert e["start"] == "2027-01-01T11:00" and e["end"] == "2027-01-14T10:59"
    assert e["src"] == SRC_EN
    assert "한국어 공지 미게시" in e["note"]


# --------------------------------------------------------------------------- #
# 8) 문서 근거
# --------------------------------------------------------------------------- #
def test_doc_records_sources_and_honest_time_notes():
    text = DOC.read_text(encoding="utf-8")
    for needle in (SRC_EN, SRC_JA, "k-ny2027", "한국어 공지 미게시", "01-14 10:59", "23:59",
                   "2,027 VP", "앰파르나이트", "sync_calendar_ssot.py", "f42837a6"):
        assert needle in text, needle


def main() -> None:
    test_k_ny2027_registered_with_official_source()
    test_urgent_january_events_left_untouched()
    test_note_states_en_ja_difference_and_missing_korean_notice()
    test_ssot_generated_artifacts_expose_event()
    test_feed_rail_deadline_order_and_multiday_deadline_date()
    test_dist_pages_expose_event_after_build()
    test_nexa_shared_data_sha256_unchanged()
    if shutil.which("node"):
        test_calendar_events_block_parses_with_node()
    test_doc_records_sources_and_honest_time_notes()
    print("271a ok")


if __name__ == "__main__":
    main()
