#!/usr/bin/env python3
"""039-E E2E — 실브라우저(Playwright Chromium, 390×844 · 1280×800) 검증.

    python3 tests/039e/e2e_039e.py [--dist path] [--shots 폴더]
    python3 tests/039e/e2e_039e.py --dist /workspace/work/039e-before/dist   # 수정 전 실패 재현

브라우저 시계는 실제 시각(호스트 2026-12-20 KST)을 사용합니다.
검증 범위
  A. 네 페이지 공통 로드 — 039-E 영역·API 존재, 가로 넘침 0px, 페이지/콘솔 오류 0
  B. 최근 도구 이어하기 — 열람만으로 기록 없음, 코드 복사·사용 토글/캘린더 필터/피드 읽음·필터/MY 숙제·즐겨찾기 기록,
     저장 4필드 제한, MY ‘오늘 이어서 할 일’ 4개 표시·삭제+되돌리기·선택 삭제, 8/4/30/90 경계
  C. 정정 접수 UI — 항목별 버튼 자동 맥락, 유효 접수·중복 병합·스팸 격리·짧은 내용 거부, 공개 이력 정직한 빈 상태
  D. 정보에서 커뮤니티로 — 유형 3종·맥락 선택·초안·‘정보 정정’→정정 양식, giscus 실제 설정, 가짜 게시글 수 없음
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = ROOT / "dist"
VIEWPORTS = [("mobile_390", {"width": 390, "height": 844}), ("desktop_1280", {"width": 1280, "height": 800})]
RT_KEY = "nexa:recent-tools:v1"
CORR_KEY = "nexa:corrections:queue:v1"
SPAM_KEY = "nexa:corrections:spam:v1"
DAY = 86400000


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def attach_errors(pg: Page, bucket: list) -> None:
    def on_console(m):
        if m.type != "error":
            return
        txt = m.text
        if any(s in txt for s in ("ERR_", "giscus", "adsbygoogle", "googledomains", "Failed to load resource", "doubleclick")):
            return
        bucket.append("console: " + txt)
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))


def overflow(pg: Page) -> int:
    return int(pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def shot(pg: Page, shots: Path | None, name: str) -> None:
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(shots / f"{name}.jpg"), type="jpeg", quality=70)


def recent_items(pg: Page) -> list:
    raw = pg.evaluate("localStorage.getItem(%s)" % json.dumps(RT_KEY))
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return v if isinstance(v, list) else []
    except Exception:
        return []


def set_local(pg: Page, key: str, value) -> None:
    pg.evaluate("([k, v]) => localStorage.setItem(k, v)", [key, value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)])


MAIN_SELECTORS = {
    "codes": "#co-list li.co",
    "calendar": "#upcoming li.ev",
    "feed": "#feed-groups article.fd",
    "my": "#tab-overview",
}


def run_viewport(browser: Browser, base: str, vp_name: str, vp: dict, shots: Path | None) -> tuple[list[str], list[str], list[str]]:
    checks: list[str] = []
    problems: list[str] = []
    errors: list[str] = []

    def ok(cond: bool, name: str, detail: str = "") -> None:
        if cond:
            checks.append(name)
        else:
            problems.append(name + ((" — " + str(detail)) if detail else ""))

    # ============================================================ A. 페이지 공통 로드
    for path in ("codes", "calendar", "feed", "my"):
        ctx = browser.new_context(viewport=vp, timezone_id="Asia/Seoul", locale="ko-KR")
        pg = ctx.new_page()
        attach_errors(pg, errors)
        pg.goto(f"{base}/{path}/", wait_until="domcontentloaded")
        try:
            pg.wait_for_selector(MAIN_SELECTORS[path], timeout=12000)
        except Exception:
            pass
        pg.wait_for_timeout(350)
        info = pg.evaluate("""() => ({
          api: typeof window.__NEXA039__ === 'object',
          page: (window.__NEXA039__ && window.__NEXA039__.page) || '',
          corr: !!document.getElementById('corr-card'),
          comm: !!document.getElementById('comm-card'),
          giscus: !!document.querySelector('#nx-giscus script[src*="giscus.app/client.js"]'),
          corrOpen: !!document.querySelector('[data-corr-open]'),
          corrItem: document.querySelectorAll('[data-corr-item]').length,
          commOpts: document.querySelectorAll('#comm-target option').length,
          types: document.querySelectorAll('#comm-types [data-comm-type]').length,
          history: (document.getElementById('corr-history-list') || {}).innerText || '',
          rtCard: !!document.getElementById('recent-tools-card'),
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
        })""")
        ok(info["api"] and info["page"] == path, f"[A][{path}] 039-E API 로드", str(info["api"]))
        ok(info["corr"] and info["comm"] and info["giscus"], f"[A][{path}] 정정 제보 카드·커뮤니티 카드·giscus 존재")
        ok(info["corrOpen"] and (info["corrItem"] > 0 if path in ("codes", "calendar", "feed") else True),
           f"[A][{path}] 정정 제보 버튼 존재(항목별 포함)", str(info["corrItem"]))
        ok(info["commOpts"] >= 2 and info["types"] == 3, f"[A][{path}] 유형 3종 버튼·현재 맥락 선택지", f"{info['types']} / {info['commOpts']}")
        ok("검증 완료된 공개 정정 이력이 아직 없습니다" in info["history"], f"[A][{path}] 공개 정정 이력 정직한 빈 상태")
        ok(info["rtCard"] == (path == "my"), f"[A][{path}] ‘오늘 이어서 할 일’ 카드는 MY에만")
        ok(info["overflow"] == 0, f"[A][{path}] 가로 넘침 0px", str(info["overflow"]))
        if info["corrOpen"]:
            pg.locator("[data-corr-open]").first.click()
            pg.wait_for_timeout(120)
            opened = pg.evaluate("""() => ({
              visible: !!(document.getElementById('corr-form') && !document.getElementById('corr-form').hidden),
              line: (document.getElementById('corr-context-line') || {}).textContent || ''
            })""")
            ok(opened["visible"] and f"페이지 /{path}/" in opened["line"], f"[A][{path}] ‘정정 제보’ 클릭 시 양식 열림 + 현재 페이지 자동 맥락",
               opened["line"][:80])
            pg.locator("[data-corr-cancel]").first.click()
            pg.wait_for_timeout(80)
        shot(pg, shots, f"{vp_name}_{path}_community")

        # 055-B 밝은 기본 테마 전환 뒤에도 039-E 정정 제보·커뮤니티·(MY) 최근 도구가 두 테마 모두에서 보이는지 확인
        def theme_visible(tag: str) -> None:
            vis = pg.evaluate("""() => {
              const ids = ['corr-card', 'comm-card', 'recent-tools-card'];
              const out = { theme: document.documentElement.dataset.theme || '' };
              for (const id of ids) {
                const el = document.getElementById(id);
                if (!el) { out[id] = null; continue; }
                const r = el.getBoundingClientRect();
                const cs = getComputedStyle(el);
                out[id] = {
                  w: r.width, h: r.height, display: cs.display,
                  visibility: cs.visibility, opacity: cs.opacity,
                  color: cs.color, bg: cs.backgroundColor,
                  hidden: !!el.hidden || !!el.closest('[hidden]') || !!el.closest('[aria-hidden="true"]')
                };
              }
              return out;
            }""")
            ok(vis["theme"] == tag, f"[A][{path}] {tag} 테마 적용", str(vis.get("theme")))
            for el_id in (("corr-card", "comm-card", "recent-tools-card") if path == "my" else ("corr-card", "comm-card")):
                v = vis.get(el_id)
                ok(bool(v) and v["w"] > 0 and v["h"] > 0 and v["display"] != "none"
                   and v["visibility"] == "visible" and float(v["opacity"] or 1) > 0 and not v["hidden"],
                   f"[A][{path}] {tag} 테마에서 {el_id} 가시", str(v))
        t0 = pg.evaluate("document.documentElement.dataset.theme || ''")
        ok(t0 in ("light", "dark"), f"[A][{path}] 기본 테마 지정", t0)
        theme_visible(t0)
        pg.locator("#theme-btn").first.click()
        pg.wait_for_timeout(120)
        t1 = pg.evaluate("document.documentElement.dataset.theme || ''")
        ok(t1 in ("light", "dark") and t1 != t0, f"[A][{path}] 테마 전환 동작", f"{t0}->{t1}")
        theme_visible(t1)
        ctx.close()

    # ============================================================ B. 최근 도구 이어하기 (4페이지 가로지르기)
    ctx = browser.new_context(viewport=vp, timezone_id="Asia/Seoul", locale="ko-KR", permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page()
    attach_errors(pg, errors)

    # B1. MY 첫 열람 — 기록 없음(스크롤만으로도 기록 금지)
    pg.goto(f"{base}/my/", wait_until="domcontentloaded")
    pg.wait_for_timeout(350)
    pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    pg.wait_for_timeout(250)
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(150)
    empty0 = pg.evaluate("""() => ({
      card: !!document.getElementById('recent-tools-card'),
      count: (document.getElementById('recent-tools-count') || {}).textContent || '',
      emptyHidden: document.getElementById('recent-tools-empty') ? document.getElementById('recent-tools-empty').hidden : null,
      guide: (document.getElementById('recent-tools-guide') || {}).textContent || '',
      stored: localStorage.getItem('nexa:recent-tools:v1')
    })""")
    ok(empty0["card"] and empty0["count"] == "0 / 4", "[B] MY 최초 진입 카운트 0 / 4", empty0["count"])
    ok(empty0["stored"] is None, "[B] MY 열람·스크롤만으로는 최근 도구를 기록하지 않음", str(empty0["stored"]))
    ok(empty0["emptyHidden"] is False, "[B] 최근 도구 없음 정직한 빈 상태 표시")
    ok(all(k in empty0["guide"] for k in ("tool_id", "game_slug", "last_used_at", "use_count", "검색어·URL·메모·계정 ID·쿠폰 코드", "최대 8개", "30일 이내", "90일 경과 자동 삭제")),
       "[B] 기록 기준·저장 필드·보관 수명 안내 표시", empty0["guide"][:80])

    # B2. 코드센터: 복사 → 사용 토글
    pg.goto(f"{base}/codes/", wait_until="domcontentloaded")
    try:
        pg.wait_for_selector("#co-list li.co", timeout=12000)
    except Exception:
        pass
    has_codes = pg.locator("#co-list li.co .code-btn").count() > 0
    ok(has_codes, "[B] 코드센터 카드 로드")
    if has_codes:
        code_text = pg.locator("#co-list li.co .code-btn").first.get_attribute("data-copy") or ""
        first_id = pg.locator("#co-list li.co").first.get_attribute("data-id") or ""
        pg.locator("#co-list li.co .code-btn").first.click()
        pg.wait_for_timeout(200)
        after_copy = recent_items(pg)
        ok(len(after_copy) == 1 and after_copy[0].get("tool_id") == "codes" and after_copy[0].get("game_slug") == "silver-palace",
           "[B] 코드 복사 시점에만 codes/silver-palace 기록", str(after_copy)[:120])
        ok(len(after_copy) == 1 and set(after_copy[0].keys()) == {"tool_id", "game_slug", "last_used_at", "use_count"},
           "[B] 저장 항목은 네 필드뿐", str(list(after_copy[0].keys()) if after_copy else None))
        raw_after_copy = pg.evaluate("localStorage.getItem('nexa:recent-tools:v1') || ''")
        ok(code_text not in raw_after_copy and "GENSHINGIFT" not in raw_after_copy and "http" not in raw_after_copy,
           "[B] 쿠폰 코드·URL 은 최근 도구 저장소에 저장되지 않음", raw_after_copy[:120])
        # 사용 토글(다른 카드)
        if pg.locator("#co-list li.co input[data-used]").count() > 1:
            used_input = pg.locator("#co-list li.co input[data-used]").nth(1)
            used_id = used_input.get_attribute("data-used") or ""
            used_input.check()
            pg.wait_for_timeout(200)
            after_used = recent_items(pg)
            ok(len(after_used) == 2 and after_used[0]["tool_id"] == "codes" and after_used[0]["game_slug"] == "genshin",
               "[B] 코드 사용 완료 토글 시 codes/genshin 기록", str(after_used)[:140])
            ok(used_id.split(":")[1] not in (pg.evaluate("localStorage.getItem('nexa:recent-tools:v1') || ''")),
               "[B] 사용 토글에서도 코드 값은 저장하지 않음")

    # B3. 캘린더: 게임 필터 적용
    pg.goto(f"{base}/calendar/", wait_until="domcontentloaded")
    try:
        pg.wait_for_selector("#upcoming li.ev", timeout=12000)
    except Exception:
        pass
    if pg.locator("#filter-list .gbtn[data-g='genshin']").count():
        pg.locator("#filter-list .gbtn[data-g='genshin']").click()
        pg.wait_for_timeout(200)
        after_cal = recent_items(pg)
        ok(after_cal and after_cal[0]["tool_id"] == "calendar" and after_cal[0]["game_slug"] == "genshin",
           "[B] 캘린더 게임 보기 필터 적용 시 calendar/genshin 기록", str(after_cal[:1])[:120])
    else:
        ok(False, "[B] 캘린더 필터 버튼 로드")
    if pg.locator("#game-checks input[data-game='wuwa']").count():
        pg.locator("#game-checks input[data-game='wuwa']").uncheck()
        pg.wait_for_timeout(200)
        after_cal2 = recent_items(pg)
        ok(after_cal2 and after_cal2[0]["tool_id"] == "calendar" and after_cal2[0]["game_slug"] == "wuwa",
           "[B] 캘린더 게임 체크 변경 시 calendar/wuwa 기록", str(after_cal2[:1])[:120])

    # B4. 피드: 게임 칩 필터 → 읽음 표시
    pg.goto(f"{base}/feed/", wait_until="domcontentloaded")
    try:
        pg.wait_for_selector("#feed-groups article.fd", timeout=12000)
    except Exception:
        pass
    if pg.locator("#chips-game .fd-chip[data-g='genshin']").count():
        pg.locator("#chips-game .fd-chip[data-g='genshin']").click()
        pg.wait_for_timeout(200)
        after_feed = recent_items(pg)
        ok(after_feed and after_feed[0]["tool_id"] == "feed" and after_feed[0]["game_slug"] == "genshin",
           "[B] 피드 게임 필터 조작 시 feed/genshin 기록", str(after_feed[:1])[:120])
    else:
        ok(False, "[B] 피드 게임 칩 로드")
    if pg.locator("#feed-groups article.fd .fd-read-btn").count():
        card_g = pg.locator("#feed-groups article.fd").first.get_attribute("data-g") or ""
        pg.locator("#feed-groups article.fd .fd-read-btn").first.click()
        pg.wait_for_timeout(200)
        after_read = recent_items(pg)
        top = after_read[0] if after_read else {}
        ok(top.get("tool_id") == "feed" and top.get("game_slug") == card_g and top.get("use_count", 0) >= 2,
           "[B] 피드 읽음 표시 시 feed 기록·같은 도구·게임이면 사용 횟수 증가", str(top)[:140])
    # 검색어 입력은 기록하지 않으며 검색어 값도 저장소에 없음
    if pg.locator("#feed-q").count():
        pg.fill("#feed-q", "시크릿검색어-039e")
        pg.wait_for_timeout(250)
        ok("시크릿검색어-039e" not in (pg.evaluate("localStorage.getItem('nexa:recent-tools:v1') || ''")),
           "[B] 검색어 입력은 최근 도구에 기록·저장하지 않음")

    # B5. MY: 숙제 체크·즐겨찾기 기록 + 카드 4개 표시 + 삭제/되돌리기
    pg.goto(f"{base}/my/", wait_until="domcontentloaded")
    pg.wait_for_timeout(350)
    if pg.locator("#tab-overview").count():
        pg.click("#tab-overview")
        pg.wait_for_timeout(150)
    card_info = pg.evaluate("""() => ({
      count: (document.getElementById('recent-tools-count') || {}).textContent || '',
      rows: document.querySelectorAll('#recent-tools-list .rt-item').length,
      first: (document.querySelector('#recent-tools-list .rt-item') || {}).innerText || '',
      storedN: (() => { try { return JSON.parse(localStorage.getItem('nexa:recent-tools:v1') || '[]').length; } catch(e) { return -1; } })(),
      links: Array.from(document.querySelectorAll('#recent-tools-list .rt-item a')).map(a => a.getAttribute('href')),
      keysOk: (() => { try { return JSON.parse(localStorage.getItem('nexa:recent-tools:v1') || '[]').every(x => Object.keys(x).sort().join(',') === 'game_slug,last_used_at,tool_id,use_count'); } catch(e) { return false; } })()
    })""")
    ok(card_info["rows"] == 4 and card_info["count"] == "4 / 4", "[B] MY ‘오늘 이어서 할 일’에 최근 도구 4개 표시", f"{card_info['rows']} {card_info['count']}")
    ok(card_info["links"] and all(h and ("/codes/" in h or "/calendar/" in h or "/feed/" in h or "/my/" in h) for h in card_info["links"]),
       "[B] 최근 도구마다 ‘이어 하기’ 링크 제공", str(card_info["links"]))
    ok(card_info["keysOk"] and card_info["storedN"] <= 8, "[B] 저장소 항목은 네 필드·8개 이하 유지", f"n={card_info['storedN']}")
    # 삭제 + 되돌리기
    if pg.locator("#recent-tools-list [data-rt-delete]").count():
        n_before = len(recent_items(pg))
        pg.locator("#recent-tools-list [data-rt-delete]").first.click()
        pg.wait_for_timeout(200)
        n_del = len(recent_items(pg))
        undo_visible = pg.locator("#recent-tools-undo").is_visible()
        ok(n_del == n_before - 1 and undo_visible, "[B] 개별 삭제 후 저장소 1건 감소 + 되돌리기 안내 표시", f"{n_before}->{n_del} undo={undo_visible}")
        pg.locator("#recent-tools-undo-btn").click()
        pg.wait_for_timeout(200)
        ok(len(recent_items(pg)) == n_before and pg.locator("#recent-tools-undo").is_hidden(),
           "[B] 되돌리기로 삭제 전 항목 복원")
    # 선택 삭제 + 되돌리기
    if pg.locator("#recent-tools-select-toggle").count():
        pg.locator("#recent-tools-select-toggle").click()
        pg.wait_for_timeout(150)
        if pg.locator("#recent-tools-list input[data-rt-check]").count():
            n_before2 = len(recent_items(pg))
            pg.locator("#recent-tools-list input[data-rt-check]").first.check()
            pg.wait_for_timeout(120)
            sel_txt = pg.locator("#recent-tools-selected-count").inner_text()
            pg.locator("#recent-tools-delete-selected").click()
            pg.wait_for_timeout(200)
            n_del2 = len(recent_items(pg))
            ok(sel_txt == "1개 선택" and n_del2 == n_before2 - 1, "[B] 선택 삭제 동작(1개 선택 → 삭제)", f"{sel_txt} {n_before2}->{n_del2}")
            pg.locator("#recent-tools-undo-btn").click()
            pg.wait_for_timeout(200)
            ok(len(recent_items(pg)) == n_before2, "[B] 선택 삭제 되돌리기 복원")
    shot(pg, shots, f"{vp_name}_my_recent_tools")

    # 공간 확보용 실제 MY 삭제 버튼이 미복구 재시도 대상을 덮어쓰지 않는지 (리뷰 #2 반영)
    now_s = int(pg.evaluate("Date.now()"))
    set_local(pg, RT_KEY, [{"tool_id": "calendar", "game_slug": "genshin", "last_used_at": now_s - 5000, "use_count": 2}])
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(350)
    if pg.locator("#tab-overview").count():
        pg.click("#tab-overview")
        pg.wait_for_timeout(150)
    pg.locator("#recent-tools-list [data-rt-delete]").first.click()
    pg.wait_for_timeout(200)
    ok(len(recent_items(pg)) == 0 and pg.locator("#recent-tools-undo").is_visible(),
       "[B] 최근 도구 단건 삭제 후 저장소 빈 목록 + 되돌리기 안내 표시")
    fill_base = int(pg.evaluate("Date.now()"))
    other_games = ["lol", "pokemon", "tft", "silver-palace", "wuwa", "starrail", "maplestory", "sts2"]
    pg.evaluate("""([games, base]) => {
      for (let i = 0; i < games.length; i++) {
        window.__NEXA039__.rt.record('feed', games[i], base - 3000 + i * 100);
      }
    }""", [other_games, fill_base])
    pg.wait_for_timeout(150)
    ok(len(recent_items(pg)) == 8, "[B] 다른 탭이 피드 게임 필터 8개로 상한을 채움", str(len(recent_items(pg))))
    pg.locator("#recent-tools-undo-btn").click()
    pg.wait_for_timeout(200)
    note_short = pg.locator("#recent-tools-undo-note").inner_text()
    ok(pg.locator("#recent-tools-undo").is_visible() and "공간 부족" in note_short and
       pg.locator("#recent-tools-undo-btn").inner_text() == "다시 시도",
       "[B] 상한이 가득 차면 공간 부족 안내 + ‘다시 시도’ 표시", note_short)
    freed_key = pg.locator("#recent-tools-list .rt-item").first.get_attribute("data-key")
    pg.locator("#recent-tools-list [data-rt-delete]").first.click()
    pg.wait_for_timeout(200)
    after_free = recent_items(pg)
    ok(len(after_free) == 7 and freed_key not in [x["tool_id"] + "|" + x["game_slug"] for x in after_free],
       "[B] 같은 MY 화면의 실제 삭제 버튼으로 공간 확보(저장 7건)", f"{freed_key} {len(after_free)}")
    ok(pg.locator("#recent-tools-undo").is_visible() and "공간 부족" in pg.locator("#recent-tools-undo-note").inner_text() and
       pg.locator("#recent-tools-undo-btn").inner_text() == "다시 시도",
       "[B] 공간 확보용 삭제 후에도 원래 미복구 항목의 ‘다시 시도’ 유지",
       pg.locator("#recent-tools-undo-note").inner_text() + " / " + pg.locator("#recent-tools-undo-btn").inner_text())
    pg.locator("#recent-tools-undo-btn").click()
    pg.wait_for_timeout(200)
    after_retry = recent_items(pg)
    keys_retry = [x["tool_id"] + "|" + x["game_slug"] for x in after_retry]
    ok(len(after_retry) == 8 and len(set(keys_retry)) == 8 and
       any(x["tool_id"] == "calendar" and x["game_slug"] == "genshin" and x["use_count"] == 2 for x in after_retry),
       "[B] ‘다시 시도’로 원래 미복구 항목 복구(8건·중복 없음)", str(keys_retry))
    ok(freed_key not in keys_retry,
       "[B] 공간 확보용으로 지운 항목은 복구 목록에서 빠지고 8개 상한 유지", f"{freed_key} {keys_retry}")
    ok(pg.locator("#recent-tools-undo").is_hidden(), "[B] 원래 미복구 항목 복구 후 되돌리기 안내 숨김")

    # MY 숙제 체크 기록
    pg.click("#tab-tasks")
    pg.wait_for_timeout(200)
    if pg.locator("#task-games [data-task-game]").count():
        first_game_btn = pg.locator("#task-games [data-task-game]").first
        game_slug = first_game_btn.get_attribute("data-task-game") or ""
        first_game_btn.click()
        pg.wait_for_timeout(200)
        after_tg = recent_items(pg)
        ok(after_tg and after_tg[0]["tool_id"] == "my" and after_tg[0]["game_slug"] == game_slug,
           "[B] MY 숙제 게임 선택 시 my/<game> 기록", str(after_tg[:1])[:120])
        if pg.locator("#task-body input[data-task-kind]").count():
            pg.locator("#task-body input[data-task-kind]").first.check()
            pg.wait_for_timeout(200)
            after_task = recent_items(pg)
            ok(after_task and after_task[0]["tool_id"] == "my" and after_task[0]["game_slug"] == game_slug,
               "[B] MY 오늘 숙제 체크 시 my/<game> 기록·횟수 갱신", str(after_task[:1])[:120])

    # B6. 8개 보관 · 4개 표시 · 30일/90일 경계 (저장소 직접 시드 후 재로드)
    now_ms = int(pg.evaluate("Date.now()"))
    seed = []
    for i in range(8):
        seed.append({"tool_id": ["codes", "calendar", "feed", "my"][i % 4],
                     "game_slug": ["genshin", "wuwa", "starrail", "silver-palace", "lol", "tft", "pokemon", "genshin"][i],
                     "last_used_at": now_ms - (i + 1) * 60000, "use_count": 1})
    seed.append({"tool_id": "codes", "game_slug": "ananta", "last_used_at": now_ms - 31 * DAY, "use_count": 1})
    seed.append({"tool_id": "feed", "game_slug": "ananta", "last_used_at": now_ms - 91 * DAY, "use_count": 1})
    set_local(pg, RT_KEY, seed)
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(350)
    after_seed = pg.evaluate("""() => { try { return JSON.parse(localStorage.getItem('nexa:recent-tools:v1') || '[]'); } catch(e) { return []; } }""")
    ok(len(after_seed) == 8 and all(x["game_slug"] != "ananta" for x in after_seed),
       "[B] 8개 초과·91일 경과 항목은 자동 정리(저장 8개, 91일 항목 삭제)", str(len(after_seed)))
    vis_info = pg.evaluate("""() => ({
      count: (document.getElementById('recent-tools-count') || {}).textContent || '',
      rows: document.querySelectorAll('#recent-tools-list .rt-item').length
    })""")
    ok(vis_info["rows"] == 4 and vis_info["count"] == "4 / 4", "[B] 보관 8개 중 실브라우저 표시는 4개", str(vis_info))
    # 30일 경계 (시드 직전 시각을 새로 읽어 경계가 지나가지 않게 함)
    edge30 = [{"tool_id": "codes", "game_slug": "genshin", "last_used_at": int(pg.evaluate("Date.now()")) - 30 * DAY + 5000, "use_count": 1}]
    set_local(pg, RT_KEY, edge30)
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelectorAll('#recent-tools-list .rt-item').length") == 1,
       "[B] 30일 이내(경계 직전) 항목은 표시")
    edge30b = [{"tool_id": "codes", "game_slug": "genshin", "last_used_at": int(pg.evaluate("Date.now()")) - 30 * DAY - 5000, "use_count": 1}]
    set_local(pg, RT_KEY, edge30b)
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(300)
    e30b = pg.evaluate("""() => ({
      rows: document.querySelectorAll('#recent-tools-list .rt-item').length,
      emptyHidden: document.getElementById('recent-tools-empty') ? document.getElementById('recent-tools-empty').hidden : null,
      stored: JSON.parse(localStorage.getItem('nexa:recent-tools:v1') || '[]').length
    })""")
    ok(e30b["rows"] == 0 and e30b["emptyHidden"] is False and e30b["stored"] == 1,
       "[B] 30일 경과(경계 직후) 항목은 숨김(보관은 유지)", str(e30b))
    edge90b = [{"tool_id": "codes", "game_slug": "genshin", "last_used_at": int(pg.evaluate("Date.now()")) - 90 * DAY - 60000, "use_count": 1}]
    set_local(pg, RT_KEY, edge90b)
    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(300)
    e90b = pg.evaluate("""() => ({ stored: JSON.parse(localStorage.getItem('nexa:recent-tools:v1') || '[]').length })""")
    ok(e90b["stored"] == 0, "[B] 90일 경과 항목은 자동 삭제", str(e90b))
    pg.evaluate("localStorage.removeItem('nexa:recent-tools:v1')")
    ctx.close()

    # ============================================================ C. 정정 접수 UI + D. 커뮤니티 (codes 페이지)
    ctx = browser.new_context(viewport=vp, timezone_id="Asia/Seoul", locale="ko-KR", permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/codes/", wait_until="domcontentloaded")
    try:
        pg.wait_for_selector("#co-list li.co", timeout=12000)
    except Exception:
        pass
    has_corr = pg.locator("#co-list li.co [data-corr-item]").count() > 0
    ok(has_corr, "[C] 코드 카드에 항목별 ‘정정 제보’ 버튼")
    if has_corr:
        first_id = pg.locator("#co-list li.co").first.get_attribute("data-id") or ""
        pg.locator("#co-list li.co [data-corr-item]").first.click()
        pg.wait_for_timeout(180)
        form_state = pg.evaluate("""() => ({
          visible: document.getElementById('corr-form') && !document.getElementById('corr-form').hidden,
          line: (document.getElementById('corr-context-line') || {}).textContent || '',
          target: (document.querySelector('#corr-target option:checked') || {}).textContent || '',
          rules: (document.getElementById('corr-rules') || {}).textContent || '',
          history: (document.getElementById('corr-history-list') || {}).innerText || ''
        })""")
        ok(form_state["visible"] and "/codes/" in form_state["line"] and first_id in form_state["line"],
           "[C] 항목별 정정 버튼 → 양식 열림 + 현재 페이지·항목 ID 자동 맥락", form_state["line"][:90])
        ok(form_state["target"] != "" and "페이지 전체" not in form_state["target"],
           "[C] 선택한 항목이 대상 항목으로 자동 선택됨", form_state["target"])
        ok(all(k in form_state["rules"] for k in ("5자 미만", "500자 초과", "URL 2개 이상", "10분 안에 새 제보 3건", "30분 안에", "20건", ":backup")),
           "[C] 스팸 격리·중복 병합 기준·보관 상한이 화면에 정의됨", form_state["rules"][:60])
        ok("검증 완료된 공개 정정 이력이 아직 없습니다" in form_state["history"] and "게시글" not in form_state["history"],
           "[C] 공개 정정 이력 — 가짜 이력 없는 정직한 빈 상태")
        # 유효 접수
        pg.select_option("#corr-kind", "link")
        pg.fill("#corr-message", "공식 링크가 잘못된 것 같습니다. 공지 URL을 다시 확인해 주세요.")
        pg.click("#corr-submit")
        pg.wait_for_timeout(220)
        st1 = pg.locator("#corr-status").inner_text()
        sum1 = pg.locator("#corr-queue-summary").inner_text()
        q_raw = pg.evaluate("localStorage.getItem('nexa:corrections:queue:v1') || '[]'")
        q_arr = json.loads(q_raw)
        ok("비공개 로컬 큐에 접수" in st1 and len(q_arr) == 1 and "대기 1건" in sum1 and "격리 0건" in sum1,
           "[C] 유효 제보 접수 → 비공개 로컬 큐 저장·대기 1건", f"{st1[:40]} | {sum1[:50]}")
        ok(len(q_arr) == 1 and q_arr[0]["page"] == "/codes/" and q_arr[0]["item_id"] == first_id and q_arr[0]["kind"] == "link" and q_arr[0]["status"] == "queued",
           "[C] 큐 항목에 page·item_id·kind·status 저장", str(q_arr[0])[:140] if q_arr else "")
        payload = pg.evaluate("window.__NEXA039__.corr.buildPayload(window.__NEXA039__.corr.queue().items[0])")
        ok(payload["schema"] == "nexa.correction.v1" and payload["created_at"].endswith("Z") and payload["target"] == "private-queue",
           "[C] 정규화 페이로드(nexa.correction.v1) 생성")
        # 중복 → 병합
        pg.fill("#corr-message", "같은 항목 같은 유형이라 한 번 더 제출합니다.")
        pg.click("#corr-submit")
        pg.wait_for_timeout(220)
        st2 = pg.locator("#corr-status").inner_text()
        q_arr2 = json.loads(pg.evaluate("localStorage.getItem('nexa:corrections:queue:v1') || '[]'"))
        ok("합침 2건" in st2 and len(q_arr2) == 1 and q_arr2[0]["merge_count"] == 2,
           "[C] 같은 항목·유형 30분 이내 중복 → 병합(합침 2건)", f"{st2[:40]} len={len(q_arr2)}")
        # 스팸 URL 도배 → 격리
        pg.fill("#corr-message", "여기 링크 https://a.example.com 그리고 https://b.example.com 둘 다 보세요")
        pg.click("#corr-submit")
        pg.wait_for_timeout(220)
        st3 = pg.locator("#corr-status").inner_text()
        sum3 = pg.locator("#corr-queue-summary").inner_text()
        sp_arr = json.loads(pg.evaluate("localStorage.getItem('nexa:corrections:spam:v1') || '[]'"))
        q_arr3 = json.loads(pg.evaluate("localStorage.getItem('nexa:corrections:queue:v1') || '[]'"))
        ok("격리" in st3 and len(sp_arr) == 1 and sp_arr[0]["reason"] == "url_flood" and len(q_arr3) == 1 and "격리 1건" in sum3,
           "[C] URL 도배 제보 → 대기 큐가 아닌 격리 큐(격리 1건)", f"{st3[:40]} | {sum3[:50]}")
        # 짧은 내용 거부
        pg.fill("#corr-message", "짧음")
        pg.click("#corr-submit")
        pg.wait_for_timeout(200)
        st4 = pg.locator("#corr-status").inner_text()
        q_arr4 = json.loads(pg.evaluate("localStorage.getItem('nexa:corrections:queue:v1') || '[]'"))
        ok("5자 이상" in st4 and len(q_arr4) == 1, "[C] 5자 미만 제보 거부", st4[:50])
        # 정규 페이로드 복사
        if pg.locator("[data-corr-payload]").count():
            pg.locator("[data-corr-payload]").first.click()
            pg.wait_for_timeout(150)
            ok("정규 페이로드" in pg.locator("#corr-status").inner_text(), "[C] 정규 페이로드 복사 버튼 동작")
        # 공개 이력은 여전히 빈 상태(가짜 이력 없음)
        ok("검증 완료된 공개 정정 이력이 아직 없습니다" in pg.locator("#corr-history-list").inner_text(),
           "[C] 접수 후에도 공개 정정 이력은 검증 완료 전까지 비어 있음(가짜 이력 없음)")
        shot(pg, shots, f"{vp_name}_codes_correction")

        # D. 정보에서 커뮤니티로
        pg.locator("#comm-card").scroll_into_view_if_needed()
        pg.wait_for_timeout(150)
        d0 = pg.evaluate("""() => ({
          types: Array.from(document.querySelectorAll('#comm-types [data-comm-type]')).map(b => ({k:b.getAttribute('data-comm-type'), t:b.textContent.trim()})),
          text: (document.getElementById('comm-card') || {}).innerText || '',
          opts: document.querySelectorAll('#comm-target option').length,
          toCorrHiddenBefore: (document.getElementById('comm-to-corr') || {}).hidden
        })""")
        ok([x["k"] for x in d0["types"]] == ["question", "correction", "tip"] and [x["t"] for x in d0["types"]] == ["질문", "정보 정정", "한 줄 팁"],
           "[D] 커뮤니티 유형 3종 버튼(질문/정보 정정/한 줄 팁)", str(d0["types"]))
        fake_patterns = [r"댓글\s*\d+\s*(개|건)?", r"\d+\s*(개|건)?의?\s*댓글", r"게시글\s*\d+\s*(개|건)", r"작성자\s*[:：]", r"조회\s*\d+"]
        ok(not any(re.search(p, d0["text"]) for p in fake_patterns) and "지어내지 않습니다" in d0["text"],
           "[D] 맥락 카드에 가짜 게시글·댓글 수·작성자 없음")
        ok(d0["opts"] >= 2 and "현재 맥락" in d0["text"], "[D] 현재 맥락 선택지 제공")
        # 질문 초안
        pg.locator("#comm-types [data-comm-type='question']").click()
        pg.select_option("#comm-target", "1")
        pg.fill("#comm-text", "방금 코드를 넣었는데 이미 사용된 코드라고 나와요.")
        pg.click("#comm-build")
        pg.wait_for_timeout(150)
        draft = pg.locator("#comm-draft").inner_text()
        ok("[질문]" in draft and "페이지: /codes/" in draft and "대상 항목:" in draft and "이미 사용된 코드" in draft,
           "[D] ‘질문’ 초안에 유형·페이지·항목 맥락·내용 포함", draft[:90].replace("\n", " | "))
        # 정보 정정 유형 → 정정 제보로 접수 전환
        pg.locator("#comm-types [data-comm-type='correction']").click()
        pg.wait_for_timeout(120)
        ok(pg.locator("#comm-to-corr").is_visible(), "[D] ‘정보 정정’ 유형 선택 시 ‘정정 제보로 접수’ 버튼 표시")
        pg.click("#comm-to-corr")
        pg.wait_for_timeout(180)
        conv = pg.evaluate("""() => ({
          form: !!(document.getElementById('corr-form') && !document.getElementById('corr-form').hidden),
          msg: (document.getElementById('corr-message') || {}).value || '',
          target: (document.querySelector('#corr-target option:checked') || {}).textContent || ''
        })""")
        ok(conv["form"] and "이미 사용된 코드" in conv["msg"] and "대상 항목" not in conv["target"] and conv["target"] != "",
           "[D] ‘정보 정정’ → 비공개 정정 제보 양식으로 내용·맥락 전달", str(conv)[:140])
        # giscus 실제 설정
        gis = pg.evaluate("""() => {
          const s = document.querySelector('#nx-giscus script[src*="giscus.app/client.js"]');
          if (!s) return null;
          return { repo: s.getAttribute('data-repo'), repoId: s.getAttribute('data-repo-id'), category: s.getAttribute('data-category'),
                   categoryId: s.getAttribute('data-category-id'), mapping: s.getAttribute('data-mapping'), lang: s.getAttribute('data-lang') };
        }""")
        ok(gis and gis["repo"] == "GoldMir-95/goldmir-95.github.io" and gis["repoId"] == "R_kgDOWTwN6g" and
           gis["category"] == "General" and gis["categoryId"] == "DIC_kwDOWTwN6s4DNiDc" and gis["mapping"] == "pathname",
           "[D] giscus 실제 저장소·Discussions 설정과 일치", str(gis))
        ok(pg.locator("#comm-giscus-jump").get_attribute("href") == "#nx-giscus" and pg.locator("#nx-giscus").count() == 1,
           "[D] ‘커뮤니티 댓글로 이동’ 앵커와 giscus 섹션 연결")
        pg.locator("#comm-card").scroll_into_view_if_needed()
        shot(pg, shots, f"{vp_name}_codes_community")

    # ============================================================ E. 나머지 페이지 항목별 정정 버튼·커뮤니티 UI 점검
    for path, sel in (("calendar", "#upcoming li.ev [data-corr-item]"), ("feed", "#feed-groups article.fd [data-corr-item]")):
        pg.goto(f"{base}/{path}/", wait_until="domcontentloaded")
        try:
            pg.wait_for_selector(MAIN_SELECTORS[path], timeout=12000)
        except Exception:
            pass
        if pg.locator(sel).count():
            pg.locator(sel).first.click()
            pg.wait_for_timeout(160)
            opened = pg.evaluate("""() => ({
              vis: !!(document.getElementById('corr-form') && !document.getElementById('corr-form').hidden),
              line: (document.getElementById('corr-context-line') || {}).textContent || '',
              target: (document.querySelector('#corr-target option:checked') || {}).textContent || ''
            })""")
            ok(opened["vis"] and f"페이지 /{path}/" in opened["line"] and "항목" in opened["line"] and opened["target"] != "",
               f"[C][{path}] 항목별 정정 버튼 → 페이지·항목 자동 맥락 양식", opened["line"][:80])
        else:
            ok(False, f"[C][{path}] 항목별 정정 제보 버튼 표시")
        comm_ok = pg.evaluate("""() => {
          const card = document.getElementById('comm-card');
          return !!card && card.innerText.includes('이 정보, 내 상황에선?') && document.querySelectorAll('#comm-types [data-comm-type]').length === 3;
        }""")
        ok(comm_ok, f"[D][{path}] ‘이 정보, 내 상황에선?’ 맥락 카드·유형 3종")
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.wait_for_timeout(120)
        ok(overflow(pg) == 0, f"[A][{path}] 커뮤니티 영역 포함 가로 넘침 0px", str(overflow(pg)))
    ctx.close()

    return checks, problems, errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(DEFAULT_DIST))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    dist = Path(args.dist).resolve()
    shots = Path(args.shots).resolve() if args.shots else None
    server, base = start_server(dist)
    all_checks: list[str] = []
    all_problems: list[str] = []
    all_errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vp_name, vp in VIEWPORTS:
                checks, problems, errors = run_viewport(browser, base, vp_name, vp, shots)
                all_checks.extend(f"[{vp_name}] {c}" for c in checks)
                all_problems.extend(f"[{vp_name}] {x}" for x in problems)
                all_errors.extend(f"[{vp_name}] {x}" for x in errors)
            browser.close()
    finally:
        server.shutdown()
    print(f"[039-E E2E] 통과 {len(all_checks)}건 · 실패 {len(all_problems)}건 · 콘솔/페이지 오류 {len(all_errors)}건")
    for x in all_problems:
        print("FAIL " + x)
    for x in all_errors:
        print("ERROR " + x)
    if all_problems or all_errors:
        return 1
    print("[039-E E2E] 390×844 · 1280×800 — 최근 도구 이어하기 · 정정 접수 · 커뮤니티 맥락 카드 모두 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
