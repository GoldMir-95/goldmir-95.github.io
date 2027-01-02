#!/usr/bin/env python3
"""265-A: 캘린더 일정 단일 SSOT — `site/extra/calendar/index.html` 의 `EVENTS` 를 정본으로
`/feed/`·`/my/` 의 구형 일정 사본(정적 '이번 주 확인할 것'·noscript 핵심 일정·ITEMS `checked`·MY EVENTS)을
같은 값에서 생성·검증한다.

    python3 scripts/sync_calendar_ssot.py --write   # calendar-events.json + feed/my 생성 블록 다시 씀
    python3 scripts/sync_calendar_ssot.py --check   # 드리프트 0 검증(읽기 전용 · 불일치 exit 1)
    python3 scripts/sync_calendar_ssot.py --diff    # 무엇이 다른지 출력(--write 예정 목록)

정본(바꾸지 않는다)
  - `site/extra/calendar/index.html` `var EVENTS = [...]` (271-A 반영, 27건).
  - 이 스크립트는 calendar/index.html 을 **읽기만** 한다. 다른 파일(뮤즈 동결 영역)도 건드리지 않는다.

만드는 것
  1. `data/generated/calendar-events.json` — EVENTS 정본의 기계 판독용 사본(해시·건수·전 필드).
  2. `site/extra/my/index.html` — `/* calendar-ssot:start key=my-events */` 블록의 `var EVENTS = [...]`.
  3. `site/extra/feed/index.html`
     - `<!-- calendar-ssot:start key=feed-rail -->` : '이번 주 확인할 것' 정적 목록(다가오는 일정).
     - `<!-- calendar-ssot:start key=feed-noscript -->` : noscript '자바스크립트 없이 보는 핵심 일정'.
     - `var ITEMS` 안에서 EVENTS 와 같은 `id` 를 가진 항목의 `checked` 값을 캘린더 `checked` 로 맞춘다.

빌드 주입
  - `scripts/build.py::build_extra()` 가 빌드할 때마다 같은 함수로 `/feed/`(기준일 = 빌드일 KST) ·
    `/my/` 블록을 다시 그려 넣는다 → 라이브 산출물은 항상 캘린더 EVENTS 와 드리프트 0.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html as html_lib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAL_PATH = ROOT / "site" / "extra" / "calendar" / "index.html"
MY_PATH = ROOT / "site" / "extra" / "my" / "index.html"
FEED_PATH = ROOT / "site" / "extra" / "feed" / "index.html"
EVENTS_JSON_PATH = ROOT / "data" / "generated" / "calendar-events.json"

EVENTS_JSON_REL = "data/generated/calendar-events.json"
CAL_REL = "site/extra/calendar/index.html"

KST = datetime.timezone(datetime.timedelta(hours=9))
FIELD_ORDER = ("id", "g", "t", "short", "title", "start", "end", "note", "src", "srcName", "checked")
# /my/ EVENTS 는 표시에 쓰는 필드만 싣는다(주석·출처 원문은 캘린더·calendar-events.json 에 있다).
MY_FIELD_ORDER = ("id", "g", "t", "short", "title", "start", "end", "checked")
REQUIRED_FIELDS = ("id", "g", "t", "short", "title", "start", "checked")
CHECKED_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2} KST$")

# feed·my 표시용 게임 이름 (calendar 의 g 값 기준)
GAME_LABEL = {
    "genshin": "원신",
    "starrail": "스타레일",
    "wuwa": "명조",
    "silver": "실버 팰리스",
    "pokemon": "포켓몬 챔피언스",
    "tft": "TFT",
    "lol": "LoL",
    "ananta": "ANANTA",
    "arc-raiders": "ARC 레이더스",
    "maplestory": "메이플스토리",
    "sts2": "슬레이 더 스파이크 2",
}
GAME_ORDER = ("genshin", "starrail", "wuwa", "silver", "pokemon", "tft", "lol", "ananta")

RAIL_DAYS = 7      # '이번 주 확인할 것' 창
RAIL_FALLBACK = 4  # 창 안에 없으면 가까운 4건
NOSCRIPT_N = 6     # noscript 핵심 일정 개수

_HTML_BLOCK_RE = re.compile(
    r"(?P<indent>[ \t]*)<!-- calendar-ssot:start key=(?P<key>[a-z0-9-]+) ref=(?P<ref>\d{4}-\d{2}-\d{2})[^>]*-->"
    r".*?<!-- calendar-ssot:end -->",
    re.S,
)
_JS_BLOCK_RE = re.compile(
    r"(?P<indent>[ \t]*)/\* calendar-ssot:start key=(?P<key>[a-z0-9-]+) ref=(?P<ref>\d{4}-\d{2}-\d{2})[^*]*\*/"
    r".*?/\* calendar-ssot:end \*/",
    re.S,
)


class CalendarSsotError(RuntimeError):
    """캘린더 SSOT 추출·생성 실패."""


# --------------------------------------------------------------------------- #
# 정본 추출 — calendar/index.html 의 `var EVENTS = [...]`
# --------------------------------------------------------------------------- #
def _js_literal_to_json(raw: str) -> str:
    """JS 객체 리터럴(따옴표 없는 키) → JSON. 문자열 안은 건드리지 않는다."""
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c == '"':
            j = i + 1
            while j < n:
                if raw[j] == "\\":
                    j += 2
                    continue
                if raw[j] == '"':
                    break
                j += 1
            out.append(raw[i:j + 1])
            i = j + 1
            continue
        if c in "{,":
            out.append(c)
            k = i + 1
            while k < n and raw[k] in " \t\r\n":
                k += 1
            m = re.match(r"([A-Za-z_$][\w$]*)\s*:", raw[k:])
            if m:
                out.append(raw[i + 1:k])
                out.append('"' + m.group(1) + '":')
                i = k + m.end()
                continue
            out.append(raw[i + 1:k])
            i = k
            continue
        if c in " \t\r\n":
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    text = "".join(out)
    return re.sub(r",\s*([}\]])", r"\1", text)


def extract_events(calendar_html: str) -> list[dict]:
    """calendar/index.html 에서 EVENTS 배열을 뽑아 dict 리스트로 돌려준다(정본 그대로)."""
    start = calendar_html.find("var EVENTS = [")
    if start < 0:
        raise CalendarSsotError("calendar/index.html 에서 `var EVENTS = [` 를 찾지 못했습니다")
    k = calendar_html.index("[", start)
    depth = 0
    end = None
    in_str = False
    esc = False
    for x in range(k, len(calendar_html)):
        ch = calendar_html[x]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = x
                break
    if end is None:
        raise CalendarSsotError("EVENTS 배열의 끝 `]` 를 찾지 못했습니다")
    events = json.loads(_js_literal_to_json(calendar_html[k:end + 1]))
    if not isinstance(events, list) or not events:
        raise CalendarSsotError("EVENTS 가 비어 있거나 배열이 아닙니다")
    seen: set[str] = set()
    for ev in events:
        if not isinstance(ev, dict):
            raise CalendarSsotError("EVENTS 항목이 객체가 아닙니다")
        for f in REQUIRED_FIELDS:
            if not isinstance(ev.get(f), str) or not ev[f].strip():
                raise CalendarSsotError(f"EVENTS 항목 필수 필드 누락: {f!r} ({ev.get('id')!r})")
        if not CHECKED_RE.fullmatch(ev["checked"]):
            raise CalendarSsotError(f"EVENTS checked 형식 오류: {ev['checked']!r} ({ev['id']})")
        if ev["id"] in seen:
            raise CalendarSsotError(f"EVENTS id 중복: {ev['id']}")
        seen.add(ev["id"])
    return events


def load_calendar_events(path: Path = CAL_PATH) -> tuple[list[dict], str]:
    raw = path.read_bytes()
    return extract_events(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def project_events(events: list[dict], fields: tuple[str, ...] = FIELD_ORDER) -> list[dict]:
    """calendar-events.json·MY EVENTS 용 정규화(필드 순서 고정 · 없는 선택 필드는 생략)."""
    out: list[dict] = []
    for ev in events:
        row = {}
        for f in fields:
            if f in ev and ev[f] is not None and ev[f] != "":
                row[f] = ev[f]
        out.append(row)
    return out


def build_events_json(events: list[dict], calendar_sha: str) -> bytes:
    payload = {
        "schema_version": "1.0",
        "kind": "tierq-calendar-events",
        "source": CAL_REL + "#EVENTS",
        "source_sha256": calendar_sha,
        "count": len(events),
        "events": project_events(events),
    }
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# --------------------------------------------------------------------------- #
# 날짜 도우미
# --------------------------------------------------------------------------- #
def _has_time(value: str) -> bool:
    return isinstance(value, str) and len(value) > 10


def _day(value: str) -> datetime.date:
    return datetime.date.fromisoformat(value[:10])


def _event_last_day(ev: dict) -> str:
    return (ev.get("end") or ev["start"])[:10]


def _deadline_key(ev: dict) -> tuple[str, str]:
    """마감(종료) 시각 순 — 다일 일정은 종료 시각, 시작일만 있으면 그날 23:59 로 본다.

    271-A: 다일 일정(기간 캠페인 등)이 시작일 순서로 앞에 오면 경과한 날짜가 표시돼
    레일·noscript 목록이 마감 순서와 어긋났습니다. `_until`(data-until 과 같은 값) 기준으로 정렬합니다.
    단일 시점 일정은 `_until` = 시작 시각이므로 기존 순서와 같습니다."""
    return (_until(ev), ev["id"])


def upcoming_events(events: list[dict], today: str) -> list[dict]:
    """기준일(today, KST 날짜)에 아직 끝나지 않은 일정 — 마감 시각 순."""
    d = _day(today)
    rows = [ev for ev in events if _day(_event_last_day(ev)) >= d]
    return sorted(rows, key=_deadline_key)


def _until(ev: dict) -> str:
    """data-until — 이 시각이 지나면 정적 목록에서 숨긴다(pruneStaticWeekRail)."""
    end = ev.get("end")
    if end:
        return end if _has_time(end) else end + "T23:59"
    start = ev["start"]
    return start if _has_time(start) else start + "T23:59"


def _mmdd(day: str) -> str:
    return day[5:10]


def _time_detail(ev: dict) -> str:
    end = ev.get("end")
    if end and _has_time(end):
        return f"{end[11:16]}까지"
    if _has_time(ev["start"]):
        return f"{ev['start'][11:16]}까지"
    return "날짜만 공지"


def game_label(g: str) -> str:
    return GAME_LABEL.get(g, g)


# --------------------------------------------------------------------------- #
# 생성 블록 — feed rail / feed noscript / my EVENTS
# --------------------------------------------------------------------------- #
def rail_items(events: list[dict], today: str) -> list[str]:
    """'이번 주 확인할 것' 정적 목록 항목(HTML li, 들여쓰기 없음)."""
    up = upcoming_events(events, today)
    d = _day(today)
    week = [ev for ev in up if (_day(ev["start"]) - d).days <= RAIL_DAYS]
    picked = week or up[:RAIL_FALLBACK]
    if not picked:
        return ['<li><b>—</b><span>예정된 일정이 없습니다.</span></li>']
    lines: list[str] = []
    for ev in picked:
        label = game_label(ev["g"])
        checked_day = ev["checked"][:10]
        # 271-A: 표시 날짜는 마감일(end 또는 start) — data-until 과 같은 날짜로 맞춘다.
        lines.append(
            f'<li data-until="{_until(ev)}"><b>{_mmdd(_event_last_day(ev))}</b>'
            f'<span>{html_lib.escape(label)} · {html_lib.escape(ev["short"])}'
            f'<small>{html_lib.escape(_time_detail(ev))} · 캘린더 확인 {checked_day}</small></span></li>'
        )
    return lines


def noscript_items(events: list[dict], today: str) -> list[str]:
    up = upcoming_events(events, today)[:NOSCRIPT_N]
    if not up:
        return ["<li>예정된 일정이 없습니다.</li>"]
    lines: list[str] = []
    for ev in up:
        label = game_label(ev["g"])
        end = ev.get("end")
        if end and _day(end) != _day(ev["start"]):
            # 271-A: 여러 날 일정은 시작일만 쓰면 '종료' 문구와 시각이 그날 끝나는 것처럼 읽힌다 → 기간으로 표기.
            day_txt = f'{_mmdd(ev["start"])}~{_mmdd(end)}'
            time_txt = f" ({end[11:16]} KST까지)" if _has_time(end) else ""
        else:
            day_txt = _mmdd(ev["start"])
            time_txt = f" ({ev['start'][11:16]} KST)" if _has_time(ev["start"]) else ""
        lines.append(
            f'<li><b>{day_txt} {html_lib.escape(label)} · {html_lib.escape(ev["short"])}</b>'
            f' — {html_lib.escape(ev["title"])}{html_lib.escape(time_txt)}</li>'
        )
    return lines


def my_events_lines(events: list[dict]) -> list[str]:
    """my/index.html 의 `var EVENTS = [...]` 본문(들여쓰기 0 기준)."""
    rows = project_events(events, MY_FIELD_ORDER)
    lines = ["var EVENTS = ["]
    for i, row in enumerate(rows):
        body = ", ".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in row.items())
        lines.append("  {" + body + "}" + ("," if i < len(rows) - 1 else ""))
    lines.append("];")
    return lines


# --------------------------------------------------------------------------- #
# 블록 주입
# --------------------------------------------------------------------------- #
def _render_comment_block(indent: str, key: str, ref: str, lines: list[str], style: str) -> str:
    inner_indent = indent + "  "
    body = "\n".join((inner_indent + ln) if ln else "" for ln in lines)
    if style == "html":
        start = f'{indent}<!-- calendar-ssot:start key={key} ref={ref} — site/extra/calendar/index.html EVENTS 에서 자동 생성 · 직접 수정 금지 -->'
        end = f"{indent}<!-- calendar-ssot:end -->"
    else:
        start = f"{indent}/* calendar-ssot:start key={key} ref={ref} — site/extra/calendar/index.html EVENTS 에서 자동 생성 · 직접 수정 금지 */"
        end = f"{indent}/* calendar-ssot:end */"
    return f"{start}\n{body}\n{end}"


def inject_blocks(html_text: str, blocks: dict[str, list[str]], ref: str, style: str) -> tuple[str, dict[str, bool]]:
    """마커 블록들을 다시 그려 넣는다. 없는 키는 그대로 둔다(결과에 False)."""
    pattern = _HTML_BLOCK_RE if style == "html" else _JS_BLOCK_RE
    done: dict[str, bool] = {}

    def repl(m: re.Match) -> str:
        key = m.group("key")
        if key not in blocks:
            return m.group(0)
        done[key] = True
        return _render_comment_block(m.group("indent"), key, ref, blocks[key], style)

    new_text = pattern.sub(repl, html_text)
    for key in blocks:
        done.setdefault(key, False)
    return new_text, done


# --------------------------------------------------------------------------- #
# FEED — ITEMS checked 동기화
# --------------------------------------------------------------------------- #
def _sync_feed_checked(feed_html: str, events: list[dict]) -> tuple[str, list[str]]:
    """feed `var ITEMS` 안에서 calendar EVENTS 와 같은 id 를 가진 항목의 `checked` 를 EVENTS 값으로 맞춘다.

    - 항목 헤더 줄(`id: "...", g: "...", t: "...", date: "..."` 다음)의 기존 `checked: "..."` 는 교체하고,
      없으면 `date: "...",` 뒤에 `checked: "<EVENTS checked>",` 를 넣는다.
    - EVENTS 에 없는 id(feed 고유 뉴스)는 건드리지 않는다.
    """
    checked_by_id = {ev["id"]: ev["checked"] for ev in events}
    m = re.search(r"var ITEMS = \[\n(.*?)\n  \];", feed_html, re.S)
    if not m:
        return feed_html, ["feed ITEMS 블록을 찾지 못했습니다"]
    block = m.group(1)
    changed: list[str] = []

    def fix(match: re.Match) -> str:
        head = match.group(0)
        eid = match.group("id")
        want = checked_by_id.get(eid)
        if not want:
            return head
        lines = head.split("\n")
        # 헤더 줄(id: ..., g: ..., t: ..., date: ... 가 있는 줄)만 바꾼다
        for idx, header in enumerate(lines):
            if 'id: "' not in header:
                continue
            if re.search(r'checked: "([^"]*)"', header):
                new_header = re.sub(r'checked: "([^"]*)"', f'checked: "{want}"', header, count=1)
            elif 'date: "' in header:
                date_m = re.search(r'(date: "[^"]*",)', header)
                if not date_m:
                    return head
                new_header = header[:date_m.end()] + f' checked: "{want}",' + header[date_m.end():]
            else:
                return head
            if new_header != header:
                changed.append(eid)
                lines[idx] = new_header
            break
        return "\n".join(lines)

    new_block = re.sub(
        r'\{\n\s+id: "(?P<id>[^"]+)", g: "[^"]+", t: "[^"]+", date: "[^"]+"[^\n]*',
        fix, block,
    )
    new_feed = feed_html[:m.start(1)] + new_block + feed_html[m.end(1):]
    return new_feed, changed


def _feed_checked_drift(feed_html: str, events: list[dict]) -> list[str]:
    """feed ITEMS 와 EVENTS 공통 id 의 checked 차이 목록(사람이 읽는 형태)."""
    checked_by_id = {ev["id"]: ev["checked"] for ev in events}
    m = re.search(r"var ITEMS = \[\n(.*?)\n  \];", feed_html, re.S)
    if not m:
        return ["feed ITEMS 블록을 찾지 못했습니다"]
    drift: list[str] = []
    for mm in re.finditer(r'\{\n\s+id: "(?P<id>[^"]+)", g: "[^"]+", t: "[^"]+", date: "[^"]+"(?P<rest>[^\n]*)', m.group(1)):
        eid = mm.group("id")
        want = checked_by_id.get(eid)
        if not want:
            continue
        cm = re.search(r'checked: "([^"]*)"', mm.group("rest"))
        got = cm.group(1) if cm else None
        if got != want:
            drift.append(f"feed ITEMS {eid}: checked {got!r} ≠ calendar {want!r}")
    return drift


# --------------------------------------------------------------------------- #
# 파일 단위 생성 · 검사
# --------------------------------------------------------------------------- #
def sync_feed(feed_html: str, events: list[dict], today: str) -> tuple[str, list[str], dict[str, bool]]:
    blocks = {
        "feed-rail": rail_items(events, today),
        "feed-noscript": noscript_items(events, today),
    }
    text, done = inject_blocks(feed_html, blocks, today, "html")
    text, changed = _sync_feed_checked(text, events)
    return text, changed, done


def sync_my(my_html: str, events: list[dict], today: str) -> tuple[str, dict[str, bool]]:
    blocks = {"my-events": my_events_lines(events)}
    return inject_blocks(my_html, blocks, today, "js")


def check_state(today: str | None = None) -> list[str]:
    """정본 ↔ 생성물 드리프트 검사. 문제 목록(빈 리스트 = 드리프트 0)."""
    today = today or datetime.datetime.now(KST).strftime("%Y-%m-%d")
    problems: list[str] = []
    try:
        events, cal_sha = load_calendar_events()
    except CalendarSsotError as exc:
        return [f"정본 추출 실패: {exc}"]

    # 1) data/generated/calendar-events.json
    if not EVENTS_JSON_PATH.is_file():
        problems.append(f"{EVENTS_JSON_REL} 없음")
    else:
        want = build_events_json(events, cal_sha)
        if EVENTS_JSON_PATH.read_bytes() != want:
            problems.append(f"{EVENTS_JSON_REL} 이 calendar EVENTS 와 다름 — sync --write 필요")

    # 2) my EVENTS 블록
    my_html = MY_PATH.read_text(encoding="utf-8") if MY_PATH.is_file() else ""
    m = _JS_BLOCK_RE.search(my_html)
    if not m:
        problems.append("my/index.html 에 calendar-ssot:start key=my-events 블록 없음")
    else:
        ref = m.group("ref")
        fresh, done = sync_my(my_html, events, ref)
        if not done.get("my-events"):
            problems.append("my/index.html my-events 블록 주입 실패")
        elif fresh != my_html:
            problems.append("my/index.html EVENTS 블록이 calendar EVENTS 와 드리프트 — sync --write 필요")

    # 3) feed rail / noscript / ITEMS checked
    feed_html = FEED_PATH.read_text(encoding="utf-8") if FEED_PATH.is_file() else ""
    for key in ("feed-rail", "feed-noscript"):
        mk = next((mm for mm in _HTML_BLOCK_RE.finditer(feed_html) if mm.group("key") == key), None)
        if not mk:
            problems.append(f"feed/index.html 에 calendar-ssot:start key={key} 블록 없음")
            continue
        ref = mk.group("ref")
        blocks = {"feed-rail": rail_items(events, ref)} if key == "feed-rail" else {"feed-noscript": noscript_items(events, ref)}
        fresh, done = inject_blocks(feed_html, blocks, ref, "html")
        if not done.get(key):
            problems.append(f"feed/index.html {key} 블록 주입 실패")
        elif fresh != feed_html:
            problems.append(f"feed/index.html {key} 블록이 calendar EVENTS(ref={ref})와 드리프트 — sync --write 필요")
    problems.extend(_feed_checked_drift(feed_html, events))
    return problems


def write_all(today: str | None = None) -> dict:
    """정본에서 생성물을 다시 쓴다(변경된 파일만)."""
    today = today or datetime.datetime.now(KST).strftime("%Y-%m-%d")
    events, cal_sha = load_calendar_events()
    changed: list[str] = []

    payload = build_events_json(events, cal_sha)
    if not EVENTS_JSON_PATH.is_file() or EVENTS_JSON_PATH.read_bytes() != payload:
        EVENTS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        EVENTS_JSON_PATH.write_bytes(payload)
        changed.append(EVENTS_JSON_REL)

    my_html = MY_PATH.read_text(encoding="utf-8")
    new_my, my_done = sync_my(my_html, events, today)
    if not my_done.get("my-events"):
        raise CalendarSsotError("my/index.html 에 my-events 마커 블록이 없습니다")
    if new_my != my_html:
        MY_PATH.write_text(new_my, encoding="utf-8")
        changed.append("site/extra/my/index.html")

    feed_html = FEED_PATH.read_text(encoding="utf-8")
    new_feed, checked_changed, feed_done = sync_feed(feed_html, events, today)
    missing = [k for k, ok in feed_done.items() if not ok]
    if missing:
        raise CalendarSsotError(f"feed/index.html 에 마커 블록이 없습니다: {missing}")
    if new_feed != feed_html:
        FEED_PATH.write_text(new_feed, encoding="utf-8")
        changed.append("site/extra/feed/index.html")
    return {"today": today, "changed": changed, "feed_checked_changed": checked_changed, "count": len(events)}


# --------------------------------------------------------------------------- #
# build.py 주입 훅
# --------------------------------------------------------------------------- #
def inject_feed(html_text: str, build_date: str) -> str:
    """빌드 산출물(/feed/)에 캘린더 EVENTS 기준 정적 일정을 다시 그려 넣는다(원본 파일은 건드리지 않음)."""
    try:
        events, _ = load_calendar_events()
    except (CalendarSsotError, OSError):
        return html_text
    text, _, _ = sync_feed(html_text, events, build_date)
    return text


def inject_my(html_text: str, build_date: str) -> str:
    """빌드 산출물(/my/)의 EVENTS 블록을 캘린더 EVENTS 기준으로 다시 그려 넣는다."""
    try:
        events, _ = load_calendar_events()
    except (CalendarSsotError, OSError):
        return html_text
    text, _ = sync_my(html_text, events, build_date)
    return text


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="265-A 캘린더 일정 SSOT ↔ /feed/ · /my/ 동기화")
    ap.add_argument("--write", action="store_true", help="calendar-events.json · feed/my 블록을 정본에서 다시 씀")
    ap.add_argument("--check", action="store_true", help="드리프트 0 검증(읽기 전용)")
    ap.add_argument("--diff", action="store_true", help="--write 로 바뀔 항목만 출력")
    ap.add_argument("--json", action="store_true", help="JSON 요약")
    args = ap.parse_args(argv)

    if args.write:
        res = write_all()
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.json
              else f"[calendar-ssot] changed: {', '.join(res['changed']) or '(없음)'} · events {res['count']} · feed checked 갱신 {len(res['feed_checked_changed'])}")
        return 0
    problems = check_state()
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, ensure_ascii=False, indent=2))
    else:
        print("[calendar-ssot] check ok — 드리프트 0" if not problems else "[calendar-ssot] check 실패:")
        for p in problems:
            print("  -", p)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
