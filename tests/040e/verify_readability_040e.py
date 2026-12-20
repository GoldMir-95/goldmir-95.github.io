#!/usr/bin/env python3
"""040-E 캘린더·피드·MY 가독성 및 동선 개선 — QuickJS 검증.

    python3 tests/040e/verify_readability_040e.py
    NEXA_ROOT=/workspace/work/040e-before python3 tests/040e/verify_readability_040e.py  # 수정 전 미충족 재현

확인 항목
  A. 공통(3페이지) — 보조 글자색 대비(다크·라이트, WCAG 4.5:1 이상) · 본문 글자 크기/줄간격
  B. 공통(3페이지) — 필터 칩 선택 상태가 font-weight(800)·테두리로도 구분, 모바일 44px 규칙 존재
  C. calendar — 날짜 그룹 헤더 sticky + 오늘/내일/이번 주 라벨, 24시간 내 마감 임박 강조·경계값,
     지난 일정 접힘·흐림, 지난 일정이 오늘 이후 일정보다 뒤에 배치
  D. feed — 카드마다 게임 아이콘·게임 배지·종류 배지·기준일이 같은 순서/자리에 정렬,
     읽음/안 읽음 시각 구분 강화, 빈 상태의 ‘다음 업데이트 예정’ 안내
  E. MY — 즐겨찾기 카드의 핵심 도구 바로가기(허브 탭 앵커 실존 확인), 이어보기(nexa:visited:v1 ·
     nexa:recent-tools:v1 병합·중복 제거·최근순·최대 4건·기록 없으면 숨김·손상 값 백업)
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def token(src: str, name: str, scope: str = "dark") -> str | None:
    if scope == "dark":
        block = re.search(r":root\s*\{([^}]*)\}", src)
    else:
        block = re.search(r"html\[data-theme=\"light\"\]\s*\{([^}]*)\}", src)
    if not block:
        return None
    m = re.search(r"--%s\s*:\s*(#[0-9a-fA-F]{6})" % re.escape(name), block.group(1))
    return m.group(1).lower() if m else None


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if cond:
            print("PASS " + msg)
        else:
            line = msg + ((" — " + str(detail)) if detail else "")
            problems.append(line)
            print("FAIL " + line)

    sources = {k: H.PAGES[k].read_text(encoding="utf-8") for k in ("calendar", "feed", "my")}
    cal_src, feed_src, my_src = sources["calendar"], sources["feed"], sources["my"]

    # ============================================================ A. 대비·타이포
    for name, src in (("calendar", cal_src), ("feed", feed_src), ("my", my_src)):
        for scope in ("dark", "light"):
            t3 = token(src, "text-3", scope)
            p2 = token(src, "panel-2", scope)
            p1 = token(src, "panel", scope)
            ok(bool(t3 and p2 and p1), f"[A] {name} {scope} 색 토큰 존재", str((t3, p2, p1)))
            if t3 and p2 and p1:
                r2, r1 = contrast(t3, p2), contrast(t3, p1)
                ok(r2 >= 4.5 and r1 >= 4.5,
                   f"[A] {name} {scope} 보조 글자 --text-3 대비 4.5:1 이상 (panel-2 {r2:.2f}, panel {r1:.2f})",
                   f"text-3={t3} panel-2={p2} panel={p1}")
            t2 = token(src, "text-2", scope)
            if t2 and p2:
                r = contrast(t2, p2)
                ok(r >= 4.5, f"[A] {name} {scope} 본문 보조 --text-2 대비 4.5:1 이상 ({r:.2f})")

    m = re.search(r"\.ev-title\s*\{[^}]*font-size:\s*([0-9.]+)px", cal_src)
    ok(bool(m) and float(m.group(1)) >= 13.5, "[A] calendar 일정 제목 13.5px 이상", m.group(0) if m else None)
    m = re.search(r"\.ev-note\s*\{[^}]*font-size:\s*([0-9.]+)px;\s*line-height:\s*([0-9.]+)", cal_src)
    ok(bool(m) and float(m.group(1)) >= 12 and float(m.group(2)) >= 1.6, "[A] calendar 일정 메모 12px·줄간격 1.6 이상", m.group(0) if m else None)
    m = re.search(r"\.fd-title\s*\{[^}]*font-size:\s*([0-9.]+)px", feed_src)
    ok(bool(m) and float(m.group(1)) >= 15, "[A] feed 카드 제목 15px", m.group(0) if m else None)
    m = re.search(r"\.fd-changes li\s*\{[^}]*font-size:\s*([0-9.]+)px;\s*line-height:\s*([0-9.]+)", feed_src)
    ok(bool(m) and float(m.group(1)) >= 13 and float(m.group(2)) >= 1.6, "[A] feed 변경 줄 13px·줄간격 1.6 이상", m.group(0) if m else None)
    m = re.search(r"\.my-game-name\s*\{[^}]*font-size:\s*([0-9.]+)px", my_src)
    ok(bool(m) and float(m.group(1)) >= 13, "[A] MY 즐겨찾기 카드 이름 13px", m.group(0) if m else None)
    ok("--text-3: #8493b5" in cal_src or token(cal_src, "text-3", "dark") != "#6d7c9b", "[A] calendar 다크 text-3 상향 반영")

    # ============================================================ B. 공통 선택 칩·44px
    for name, src, sel in (
        ("calendar", cal_src, r"\.gbtn\[aria-pressed=\"true\"\]\s*\{([^}]*)\}"),
        ("feed", feed_src, r"\.fd-chip\[aria-pressed=\"true\"\]\s*\{([^}]*)\}"),
        ("my", my_src, r"\.my-chip\[aria-pressed=\"true\"\]\s*\{([^}]*)\}"),
    ):
        m = re.search(sel, src)
        body = m.group(1) if m else ""
        ok(bool(m) and "font-weight: 800" in body and ("border-color: var(--gold)" in body or "box-shadow: inset" in body),
           f"[B] {name} 선택 칩 font-weight 800 + 테두리/링 구분", body.strip()[:140])
    for name, src in (("calendar", cal_src), ("feed", feed_src), ("my", my_src)):
        media = re.findall(r"@media\s*\(max-width:\s*(?:640|700|760)px\)\s*\{(.*?)\n  \}", src, re.S)
        joined = "\n".join(media)
        ok("min-height: 44px" in joined, f"[B] {name} 모바일 44px 터치 규칙 존재")
        ok(".nx-tab { min-height: 44px; }" in joined, f"[B] {name} 모바일 탭 44px")

    # ============================================================ C. calendar
    ok(".day-head {" in cal_src and "position: sticky;" in cal_src
       and "top: calc(var(--nx-header-h, 64px) + var(--nx-tabbar-h, 46px))" in cal_src,
       "[C] 캘린더 날짜 그룹 헤더 sticky + 헤더·탭바 아래 고정")
    ok("#panel-list > .nx-card:first-child { overflow: visible; }" in cal_src,
       "[C] sticky 가 .nx-card overflow:hidden 에 가두지 않도록 보정")
    ok(re.search(r"\.day-head \.day-rel\s*\{", cal_src) is not None, "[C] 날짜 그룹 상대 라벨(오늘/내일/이번 주) 스타일")
    ok(re.search(r"\.ev\.is-imminent\s*\{[^}]*border-color", cal_src) is not None
       and re.search(r"\.ttag--imminent\s*\{[^}]*color", cal_src) is not None,
       "[C] 24시간 내 마감 임박 색 테두리 + 배지 스타일")
    m = re.search(r"\.ev\.is-past\s*\{[^}]*opacity:\s*([0-9.]+)", cal_src)
    ok(bool(m) and float(m.group(1)) <= 0.6, "[C] 지난 일정 흐림(opacity 0.6 이하)", m.group(0) if m else None)
    ok("filter: saturate(.65)" in cal_src, "[C] 지난 일정 채도 저하")
    ok(re.search(r'<details class="nx-faq"[^>]*>\s*<summary>지난 일정 보기', cal_src) is not None
       and not re.search(r'<details class="nx-faq"[^>]*\bopen\b', cal_src),
       "[C] 지난 일정은 접힌 details 로 분리")

    ctx = H.calendar_ctx(ms(2026, 12, 21, 11, 0), {})
    upcoming = H.html_of(ctx, "upcoming")
    past = H.html_of(ctx, "past-list")
    ok('class="day-rel" data-rel="today">오늘</span>' in upcoming, "[C] 오늘 날짜 그룹에 ‘오늘’ 라벨")
    ok('class="day-rel" data-rel="tomorrow">내일</span>' in upcoming, "[C] 내일 날짜 그룹에 ‘내일’ 라벨")
    ok('class="day-rel" data-rel="week">이번 주</span>' in upcoming, "[C] 7일 안 날짜 그룹에 ‘이번 주’ 라벨")
    ok(upcoming.find("12월 21일") < upcoming.find("12월 22일") < upcoming.find("12월 23일"),
       "[C] 오늘 이후 일정이 날짜 순으로 먼저 배치")
    ok("is-past" not in re.sub(r"이미 지난 \d+건은 접힘", "", upcoming), "[C] 지난 일정은 upcoming 목록에 없음")
    ok("is-past" in past, "[C] 지난 일정은 past-list 에 분리")
    try:
        imm = json.loads(ctx.eval("JSON.stringify(window.__NEXACAL__.getImminent())"))
    except Exception:
        imm = []
    ok(imm == [{"id": "p-code", "hours": 14, "text": "마감 임박 · 14시간"}],
       "[C] 12-21 11:00 기준 24시간 내 마감은 p-code 1건(14시간)", str(imm))
    row = ""
    for mm in re.finditer(r'<li class="ev[^"]*">.*?</li>', upcoming, re.S):
        if "SILVERPALACE1214" in mm.group(0):
            row = mm.group(0)
            break
    ok("is-imminent" in row and 'data-imminent="1"' in row and "마감 임박 · 14시간" in row,
       "[C] p-code 카드에 is-imminent + 마감 임박 배지", row[:120])
    ok('class="ttag ttag--imminent"' in upcoming and upcoming.count('data-imminent="1"') == 1,
       "[C] 임박 배지는 24시간 내 항목에만 1건")
    row_w = ""
    for mm in re.finditer(r'<li class="ev[^"]*">.*?</li>', upcoming, re.S):
        if "명조 4.0 「저물어 가는 고향" in mm.group(0):
            row_w = mm.group(0)
            break
    ok(row_w and "is-imminent" not in row_w, "[C] 41시간 뒤 일정은 임박 아님")
    # 경계값: 24시간 초과 vs 이내 (p-code 마감 12-22 00:59 기준)
    ctx_over = H.calendar_ctx(ms(2026, 12, 21, 0, 30), {})
    over = json.loads(ctx_over.eval("JSON.stringify(window.__NEXACAL__.getImminent())")) if ctx_over.eval("typeof window.__NEXACAL__.getImminent") == "function" else None
    ctx_under = H.calendar_ctx(ms(2026, 12, 21, 1, 0), {})
    under = json.loads(ctx_under.eval("JSON.stringify(window.__NEXACAL__.getImminent())")) if ctx_under.eval("typeof window.__NEXACAL__.getImminent") == "function" else None
    over_ids = [x["id"] for x in (over or [])]
    under_ids = [x["id"] for x in (under or [])]
    ok("p-code" not in over_ids and "p-code" in under_ids and next(x for x in under if x["id"] == "p-code")["hours"] == 24,
       "[C] 임박 경계: 마감 24.48시간 전 아님 → 23.98시간 전 임박(24시간)", f"over={over_ids} under={under_ids}")

    # ============================================================ D. feed
    fctx = H.feed_ctx(ms(2026, 12, 20, 13, 0), {"nexa:feed:read:v1": json.dumps({"arc-2100": 1700000000000})})
    fhtml = H.html_of(fctx, "feed-groups")
    cards = re.findall(r'<article class="fd[^"]*"[^>]*data-id="([^"]+)"[^>]*>(.*?)</article>', fhtml, re.S)
    ok(len(cards) == 16, "[D] 피드 카드 16장 렌더", str(len(cards)))
    icon_ok = type_ok = base_ok = order_ok = 0
    for cid, body in cards:
        head = re.search(r'<div class="fd-top">(.*?)</div>\s*<h3 class="fd-title">', body, re.S)
        h = head.group(1) if head else ""
        if re.search(r'<span class="fd-ico" data-g="[^"]+" data-icon="[^"]*assets/img/games/[a-z0-9-]+\.webp"', h):
            icon_ok += 1
        if re.search(r'<a class="fd-g" data-g="[^"]+"', h) and re.search(r'<span class="fd-t" data-t="(patch|release|balance|event)"', h):
            type_ok += 1
        bm = re.search(r'<span class="fd-base" data-checked="[^"]+" data-stale="[01]" title="마지막 확인 시각 [^"]+">기준 \d\d-\d\d \d\d:\d\d</span>', h)
        if bm:
            base_ok += 1
        # 같은 순서: ico → g → t → flags → state
        idx = [h.find('class="fd-ico"'), h.find('class="fd-g"'), h.find('class="fd-t"'), h.find('class="fd-flags"'), h.find('class="fd-state')]
        if all(i >= 0 for i in idx) and idx == sorted(idx):
            order_ok += 1
    ok(icon_ok == 16, "[D] 모든 카드에 게임 아이콘(같은 위치·열)", f"{icon_ok}/16")
    ok(type_ok == 16, "[D] 모든 카드에 게임 배지 + 종류 배지", f"{type_ok}/16")
    ok(base_ok == 16, "[D] 모든 카드에 기준일 배지(‘기준 MM-DD HH:MM’)", f"{base_ok}/16")
    ok(order_ok == 16, "[D] 카드 상단 메타 순서(아이콘→게임→종류→기준/배지→상태)가 16장 모두 동일", f"{order_ok}/16")
    ok("기준 12-17 09:20" in fhtml and "기준 12-16 10:00" in fhtml,
       "[D] 기준일이 개별 checked 값(12-17 09:20 / 12-16 10:00)을 그대로 반영")
    ok(re.search(r'<article class="fd[^"]*\bis-read\b[^"]*" data-id="arc-2100"', fhtml) is not None
       and '<span class="fd-read-tag">읽음</span>' in fhtml,
       "[D] 읽은 카드(is-read)와 ‘읽음’ 배지 유지")
    ok(re.search(r"\.fd\.is-read\s*\{[^}]*opacity:\s*([0-9.]+)[^}]*filter:\s*saturate", feed_src) is not None
       and "border-style: dashed" in re.search(r"\.fd\.is-read\s*\{([^}]*)\}", feed_src).group(1)
       and re.search(r"\.fd\s*\{[^}]*border-left:\s*3px solid var\(--gold\)", feed_src) is not None,
       "[D] 읽음 카드 흐림·채도 저하·점선 테두리 vs 안 읽음 금색 왼쪽 띠")
    ok(".fd:not(.is-read) .fd-title::before" in feed_src, "[D] 안 읽은 카드 제목 앞 점 표시")
    ok(".fd-top {\n    display: grid; grid-template-columns: 26px 80px 58px minmax(0, 1fr) auto;" in feed_src,
       "[D] 카드 상단 메타 그리드 고정 열 정렬")

    fctx.eval("window.__NEXAFEED__.setQuery('zzzzzz');")
    empty_html = H.html_of(fctx, "feed-empty")
    quiet_hint_hidden = H.hidden_of(fctx, "feed-next-hint")
    quiet_hint_html = H.html_of(fctx, "feed-next-hint")
    ok(H.hidden_of(fctx, "feed-empty") is False, "[D] 필터 0건 빈 상태 표시")
    ok("다음 업데이트 예정" in empty_html and 'data-next-update="p-code"' in empty_html and "/silver-palace/" in empty_html,
       "[D] 빈 상태에 ‘다음 업데이트 예정’ + 게임 링크 표시", empty_html[-220:])
    ok(quiet_hint_hidden is False and "다음 업데이트 예정" in quiet_hint_html,
       "[D] 빈 상태 한 줄 블록에도 다음 업데이트 안내", quiet_hint_html[:120])
    ok(H.text_of(fctx, "feed-quiet-tag") == "필터로 0건" and "다음 업데이트 예정" in quiet_hint_html,
       "[D] 필터 0건 문구와 다음 행동 안내 공존")
    # 업데이트가 0건인 날에는 다음 업데이트 안내를 숨긴다
    script = H.inline_script(H.PAGES["feed"])
    anchor = "/* ================================================================ 날짜 도우미 */"
    if anchor in script:
        c0 = H.new_ctx(ms(2026, 12, 20, 13, 0), {}, shared=False)
        c0.eval(script.replace(anchor, "ITEMS.length = 0;\n" + anchor, 1))
        ok(H.hidden_of(c0, "feed-next-hint") is True and "다음 업데이트 예정" not in H.html_of(c0, "feed-quiet"),
           "[D] 수록 업데이트 0건이면 다음 업데이트 안내 없음")
        ok(H.text_of(c0, "feed-quiet-msg") == "등록된 업데이트가 없습니다 — 0건(해당 없음).",
           "[D] 037-E 0건 안내 문구 유지")

    # ============================================================ E. MY
    favs = [{"slug": s} for s in ("genshin", "tft", "lol", "silver-palace", "wuwa", "codes")]
    mctx = H.my_ctx(ms(2026, 12, 20, 13, 0), {"nexa:favs:v1": json.dumps(favs)})
    grid = H.html_of(mctx, "fav-grid")
    ok(grid.count('class="my-game-tools"') == 6, "[E] 모든 즐겨찾기 카드에 도구 바로가기 묶음", str(grid.count('class="my-game-tools"')))
    ok(grid.count('data-quick-tool="codes"') == 5 and grid.count('data-quick-tool="calendar"') >= 5,
       "[E] 게임 카드 5장 모두 쿠폰·일정 바로가기 존재", f"codes={grid.count('data-quick-tool=\"codes\"')}")
    ok('href="/genshin/#tab-roster"' in grid and 'href="/tft/#tab-decks"' in grid and 'href="/lol/#tab-mayhem"' in grid,
       "[E] 게임별 허브 탭 바로가기(원신 도감·TFT 메타 덱·LoL 증바람)")
    # 허브 파일에 실제로 있는 탭인지 확인
    tool_hrefs = set(re.findall(r'class="my-game-tool"[^>]*href="/([a-z0-9-]+)/#tab-([a-z0-9-]+)"', grid))
    bad = []
    for hub, tab in sorted(tool_hrefs):
        p = H.ROOT / "site" / "extra" / hub / "index.html"
        if not p.exists():
            bad.append(f"{hub} 허브 없음")
            continue
        hs = p.read_text(encoding="utf-8")
        if not (f'id="tab-{tab}"' in hs or f'data-tab="{tab}"' in hs):
            bad.append(f"{hub}#tab-{tab}")
    ok(len(tool_hrefs) >= 5 and not bad, "[E] 바로가기 탭 앵커가 각 허브에 실존", f"hrefs={sorted(tool_hrefs)} bad={bad}")
    ok("쿠폰</a>" in grid and "일정</a>" in grid, "[E] 모든 게임 카드에 ‘쿠폰·일정’ 한 번에 이동")

    def my_resume(ctx):
        try:
            if ctx.eval("typeof window.__NEXAMY__.getResume") != "function":
                return None
            return json.loads(ctx.eval("JSON.stringify(window.__NEXAMY__.getResume())"))
        except Exception:
            return None

    # 이어보기 — 기록 없음 → 숨김
    empty_my = H.my_ctx(ms(2026, 12, 20, 13, 0), {})
    ok(H.hidden_of(empty_my, "resume-card") is True and my_resume(empty_my) == [],
       "[E] 최근 본 기록이 없으면 이어보기 카드 숨김")

    now = ms(2026, 12, 20, 13, 0)
    visited = [
        {"slug": "calendar", "title": "게임 캘린더", "url": "/calendar/", "t": now - 300000},
        {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": now - 60000},
        {"slug": "feed", "title": "업데이트 피드", "url": "/feed/", "t": now - 900000},
        {"slug": "my", "title": "MY NEXA", "url": "/my/", "t": now - 1000},
        {"slug": "legacy-game", "title": "옛 게임", "url": "/legacy/", "t": now - 10},
    ]
    vctx = H.my_ctx(now, {"nexa:visited:v1": json.dumps(visited, ensure_ascii=False)})
    vres = my_resume(vctx) or []
    ok(H.hidden_of(vctx, "resume-card") is False and len(vres) == 3,
       "[E] nexa:visited:v1 기록으로 이어보기 카드 노출(자기 자신 my·옛 slug 제외)", str([x["key"] for x in vres]))
    ok([x["href"] for x in vres] == ["/genshin/", "/calendar/", "/feed/"],
       "[E] 이어보기는 최근 순으로 정렬", str([x["href"] for x in vres]))
    vhtml = H.html_of(vctx, "resume-list")
    ok('class="my-resume-link"' in vhtml and "data-resume-kind" in vhtml and "1분 전" in vhtml,
       "[E] 이어보기 항목에 링크·종류 배지·상대 시간 표시", vhtml[:180])

    # recent-tools(v1) 병합·중복 제거
    recent_tools = [
        {"tool_id": "codes", "game_slug": "genshin", "last_used_at": now - 120000, "use_count": 2},
        {"tool_id": "calendar", "game_slug": "", "last_used_at": now - 10000, "use_count": 1},
        {"tool_id": "unknown-tool", "game_slug": "", "last_used_at": now - 5000, "use_count": 1},
        {"tool_id": "my", "game_slug": "", "last_used_at": now - 1, "use_count": 1},
    ]
    rctx = H.my_ctx(now, {
        "nexa:visited:v1": json.dumps(visited, ensure_ascii=False),
        "nexa:recent-tools:v1": json.dumps(recent_tools, ensure_ascii=False),
    })
    rres = my_resume(rctx) or []
    keys = [x["key"] for x in rres]
    ok(len(rres) == 4 and keys == ["tool:calendar", "visit:genshin", "tool:codes", "visit:feed"],
       "[E] nexa:recent-tools:v1 과 방문 기록을 합쳐 최신순 정렬(최대 4건)", str(keys))
    cal_paths = [x["href"].split("#")[0] for x in rres].count("/calendar/")
    ok(cal_paths == 1 and next((x for x in rres if x["key"] == "tool:calendar"), {}).get("t") == now - 10000,
       "[E] 같은 경로(캘린더)는 중복 없이 최신 시각 1건만 남김", str(cal_paths))
    ok("unknown-tool" not in keys and "tool:my" not in keys, "[E] 허용 목록 밖 도구·자기 자신(my)은 제외")
    codes_item = next((x for x in rres if x["key"] == "tool:codes"), {})
    ok(codes_item.get("label") == "원신 · 리딤 코드 센터" and codes_item.get("href") == "/codes/",
       "[E] recent-tools 항목에 게임 이름과 도구 링크를 붙임", str(codes_item))

    # 최대 4건
    many = [{"slug": s, "title": n, "url": f"/{s}/", "t": now - i * 1000} for i, (s, n) in enumerate(
        [("genshin", "원신"), ("wuwa", "명조"), ("starrail", "스타레일"), ("tft", "TFT"), ("lol", "LoL"), ("calendar", "캘린더")])]
    mctx2 = H.my_ctx(now, {"nexa:visited:v1": json.dumps(many, ensure_ascii=False)})
    ok(len(my_resume(mctx2) or []) == 4, "[E] 이어보기는 최대 4건")

    # 손상된 recent-tools 값은 백업하고 방문 기록으로 계속 동작
    bctx = H.my_ctx(now, {"nexa:visited:v1": json.dumps(visited[:2], ensure_ascii=False),
                          "nexa:recent-tools:v1": "{broken"})
    ok(H.raw(bctx, "nexa:recent-tools:v1") == "{broken"
       and H.raw(bctx, "nexa:recent-tools:v1:backup") == "{broken"
       and len(my_resume(bctx) or []) == 2,
       "[E] 손상된 최근 도구 값은 원본 유지·백업 후 방문 기록으로 정상 동작")
    ok(".my-resume" in my_src and ".my-resume-link" in my_src and ".my-game-tools" in my_src,
       "[E] 이어보기·카드 도구 바로가기 스타일 존재")

    print(f"\n[040e] 검증 {checks}건 · 실패 {len(problems)}건")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
