#!/usr/bin/env python3
"""262-A: 캘린더 일정 23건 2027-01-01 실출처 재점검 가드.

    python3 -m pytest tests/262a -q
    python3 tests/262a/test_262a_calendar_recheck.py

검증 범위
  1) EVENTS 27건 전부 checked 형식 유효 · 2027-01-01 재점검 23건이 `2027-01-01 18:05 KST` 로 갱신 ·
     기준일 2027-01-01 기준 7일 초과 경고 0건 (auto_refresh.freshness_warnings_detailed 실호출)
  2) 공식 공지로 정정한 핵심 날짜·출처 (원신 7.3 종료 2027-01-26 14:59, 스타레일 4.8 공식 시각·종료,
     포켓몬 M-9/Global Challenge/GO 캠페인, LoL 27.1·시즌3, ANANTA, 실버 팰리스 등)
  3) docs/262a-calendar-recheck-2027-01-01.md 재점검 표 23행 존재
"""
from __future__ import annotations

import datetime
import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAL_PATH = ROOT / "site" / "extra" / "calendar" / "index.html"
DOC = ROOT / "docs" / "262a-calendar-recheck-2027-01-01.md"
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
KST = datetime.timezone(datetime.timedelta(hours=9))

REVIEWED_AT = "2027-01-01 18:05 KST"
REVIEWED_DATE = "2027-01-01"


def _load_auto_refresh():
    spec = importlib.util.spec_from_file_location(
        "auto_refresh_262a", ROOT / "scripts" / "auto_refresh.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _events() -> dict[str, dict]:
    cal = CAL_PATH.read_text(encoding="utf-8")
    start = cal.find("var EVENTS = [")
    end = cal.find("];", start)
    block = cal[start:end]
    out: dict[str, dict] = {}
    for m in re.finditer(r'\{ id: "([^"]+)"(.*?)(?=\n    \{ id: "|\Z)', block, re.S):
        body = m.group(2)

        def grab(key: str) -> str:
            mm = re.search(rf'{key}: "((?:[^"\\]|\\.)*)"', body)
            return mm.group(1) if mm else ""

        out[m.group(1)] = {
            "g": grab("g"), "t": grab("t"), "start": grab("start"), "end": grab("end"),
            "short": grab("short"), "title": grab("title"), "note": grab("note"),
            "src": grab("src"), "srcName": grab("srcName"), "checked": grab("checked"),
        }
    return out


def test_checked_all_fresh_after_recheck():
    ev = _events()
    assert len(ev) == 27  # 271-A: k-ny2027(checked 2027-01-02) 추가로 26 → 27
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} KST", e["checked"]) for e in ev.values())
    reviewed = [k for k, e in ev.items() if e["checked"] == REVIEWED_AT]
    assert len(reviewed) == 23, (len(reviewed), sorted(set(ev) - set(reviewed)))
    # 경고 대상 밖 3건: k-code(2027-01-01 00:00) · g-code2·g-quest(2026-12-30 00:50) 는 그대로
    assert ev["k-code"]["checked"] == "2027-01-01 00:00 KST"
    assert ev["g-code2"]["checked"] == "2026-12-30 00:50 KST"
    assert ev["g-quest"]["checked"] == "2026-12-30 00:50 KST"
    now_date = datetime.date.fromisoformat(REVIEWED_DATE)
    stale = [k for k, e in ev.items()
             if (now_date - datetime.date.fromisoformat(e["checked"][:10])).days > 7]
    assert stale == [], stale


def test_auto_refresh_calendar_warning_cleared():
    mod = _load_auto_refresh()
    now = datetime.datetime(2027, 1, 1, 18, 5, tzinfo=KST)
    # 262-A 이전 달력을 넣으면 같은 경고가 재현되는지 먼저 확인(가드가 헛돌지 않게)
    old_text = (ROOT / "site" / "extra" / "calendar" / "index.html").read_text(encoding="utf-8")
    old_like = old_text.replace(f'checked: "{REVIEWED_AT}"', 'checked: "2026-12-16 10:00 KST"')
    old_cal_path = mod.CALENDAR

    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "index.html"
        tmp.write_text(old_like, encoding="utf-8")
        mod.CALENDAR = tmp
        warns_old = mod.freshness_warnings_detailed(SHARED.read_text(encoding="utf-8"),
                                                    {}, now)
    mod.CALENDAR = old_cal_path
    assert any(w["category"] == "calendar" and "23건" in w["message"] for w in warns_old), warns_old

    warns_now = mod.freshness_warnings_detailed(
        SHARED.read_text(encoding="utf-8"), mod.current_labels(), now)
    cal_warns = [w for w in warns_now if w.get("category") == "calendar"]
    assert cal_warns == [], cal_warns


def test_official_corrections_and_sources():
    ev = _events()
    # 원신 7.3: 점검 공식 시각 · 종료일 정정(1-27 → 1-26 14:59 서버 시간)
    assert ev["g-maint"]["src"] == "https://genshin.hoyoverse.com/en/news/detail/168312"
    assert "2026-12-16 06:00(UTC+8)" in ev["g-maint"]["note"]
    assert ev["g-open"]["src"] == "https://genshin.hoyoverse.com/en/news/detail/168359"
    assert "2027-01-26 14:59" in ev["g-open"]["note"]
    assert "2027-01-27" not in ev["g-open"]["note"]
    assert ev["g-open"]["start"] == "2026-12-16T12:00"

    # 스타레일 4.8: 공식 업데이트 안내(168353) · 공식 시각·기간
    for eid in ("s-maint", "s-open"):
        assert ev[eid]["src"] == "https://hsr.hoyoverse.com/en-us/news/168353"
    assert "2026-12-23 06:00(UTC+8)" in ev["s-maint"]["note"]
    assert "2027-02-01 06:00(UTC+8)" in ev["s-maint"]["note"]
    assert "2027-02-01 06:00(UTC+8)" in ev["s-open"]["note"]
    assert "공식 미공지" not in ev["s-maint"]["note"]
    # 오프닝 기프트: 공식 HoYoLAB · 공식 이름 표기(단항•음월) · 05:59 UTC+8
    assert ev["s-gift"]["src"] == "https://www.hoyolab.com/article/47252072"
    assert "단항•음월" in ev["s-gift"]["title"]
    assert "05:59(UTC+8)" in ev["s-gift"]["note"]
    assert ev["s-gift"]["start"] == "2026-12-23T06:59"

    # 명조 4.0: 공식 패치 노트(6037)
    assert ev["w-maint"]["src"].startswith("https://game.naver.com/lounge/WutheringWaves/")
    assert ev["w-open"]["src"] == "https://wutheringwaves.kurogames.com/en/main/news/detail/6037"
    assert ev["w-maint"]["start"] == "2026-12-22T05:00" and ev["w-maint"]["end"] == "2026-12-22T12:00"

    # 실버 팰리스: 공식 2027-01-04 11:59:59 종료
    assert ev["p-banner"]["start"] == "2027-01-04T11:59"
    assert "2027-01-04 11:59:59" in ev["p-banner"]["note"]
    assert ev["p-code"]["start"] == "2026-12-22T00:59"
    assert "2026-12-21 23:59(UTC+8)" in ev["p-code"]["note"]

    # 포켓몬: 공식 페이지 885/887/879 · 공식에 없는 '칭호' 제거
    assert ev["k-bp"]["src"] == "https://champions-news.pokemon-home.com/en/page/885.html"
    assert "2027-01-06 01:59 UTC" in ev["k-bp"]["note"]
    assert ev["k-bp"]["start"] == "2027-01-06T10:59"
    assert ev["k-gc"]["src"] == "https://news.pokemon-home.com/en/page/887.html"
    assert "칭호" not in ev["k-gc"]["note"]
    assert "포푸니크" in ev["k-gc"]["note"]
    assert ev["k-gc"]["start"] == "2026-12-25T11:00" and ev["k-gc"]["end"] == "2026-12-28T10:59"
    assert ev["k-go"]["src"] == "https://champions-news.pokemon-home.com/en/page/879.html"
    assert "12-18 14:59 UTC" in ev["k-go"]["note"]
    assert ev["k-mc"]["src"] == "https://news.pokemon-home.com/ko/page/886.html"
    assert ev["k-mc"]["start"] == "2026-12-18T11:00" and ev["k-mc"]["end"] == "2026-12-21T10:59"

    # TFT / LoL / ANANTA
    assert ev["t-patch"]["start"] == "2026-12-16"
    assert ev["t-next"]["start"] == "2027-01-06"
    assert ev["l-next"]["start"] == "2027-01-07"
    assert "2027-01-06(PT)" in ev["l-next"]["note"]
    assert "2027-01-06 23:59" in ev["l-next"]["note"]
    assert ev["a-release"]["start"] == "2027-01-15"
    assert "2027-01-15 02:00 UTC" in ev["a-release"]["note"]

    # 지난 코드 3건 · 방송 코드 종료 시각 보강
    assert ev["past-g-code"]["start"] == "2026-12-07T13:00"
    assert "12:00(UTC+8) = 13:00 KST" in ev["past-g-code"]["note"]
    assert ev["past-w-code"]["start"] == "2026-12-14T01:00"
    assert "08:00 PT = 12-14 01:00 KST" in ev["past-w-code"]["note"]
    assert ev["past-s-code"]["start"] == "2026-12-14T01:00"
    assert "00:00(UTC+8) = 01:00 KST" in ev["past-s-code"]["note"]
    assert ev["past-p-launch"]["start"] == "2026-12-14"

    # 경고 대상 밖 g-quest: 끝난 일정의 '진행 중' 제거
    assert ev["g-quest"]["note"].startswith("종료(2026-12-31 00:59 KST)")
    assert "진행 중" not in ev["g-quest"]["note"]
    assert ev["g-quest"]["checked"] == "2026-12-30 00:50 KST"


def test_recheck_doc_has_23_rows():
    text = DOC.read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines() if re.match(r"^\| \d+ \| `", ln)]
    assert len(rows) == 23, len(rows)
    ids = set(_events())
    # 271-A: k-ny2027 은 262-A 재점검 이후(2027-01-02) 등록된 신규 일정 — 262-A 문서 범위 밖
    for eid in ids - {"k-code", "g-code2", "g-quest", "k-ny2027"}:
        assert f"`{eid}`" in text, eid
    assert "WARNINGS 1 → 0" in text
    assert "2027-01-01 18:05 KST" in text


def main() -> None:
    test_checked_all_fresh_after_recheck()
    test_auto_refresh_calendar_warning_cleared()
    test_official_corrections_and_sources()
    test_recheck_doc_has_23_rows()
    print("262a ok")


if __name__ == "__main__":
    main()
