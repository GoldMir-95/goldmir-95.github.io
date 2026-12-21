#!/usr/bin/env python3
"""PR #121 리뷰 반영 — #120(장르 '내 게임만'·고정 검색어) × 072-E(정렬 보존·홈 최근 검색) 충돌 해소 조합 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/072e/test_review_combos_072e.py

A) site/static/js/genre.js — select(genre, scroll) + #120 '★ 내 게임만' 조합
  1) 장르 탭을 직접 누르면 URL(?genre=)에 저장 · 탭을 scrollIntoView · 그 장르만 표시.
  2) '★ 내 게임만' 토글은 자동 스크롤 없이 장르 ∩ 즐겨찾기 교집합을 표시하고 nexa:hub-mine:v1 에 저장.
  3) 새로고침(저장된 ?genre= 복원) 시 scrollIntoView 호출 0 · scrollY 0 · 장르 ∩ 내 게임만 교집합 유지.
  4) 즐겨찾기를 바꾸면(nexa:favs/storage) 자동 스크롤 없이 교집합과 개수만 갱신.
  5) ?genre= 직접 진입도 자동 스크롤 없이 그 장르로 열림.

B) site/static/js/search.js — 최근 검색 저장·삭제 × 고정 검색어(071-A) × 홈 최근 검색 칩(069-E) 조합
  1) 고정 A + 일반 B: 패널에서 A 를 고정하면 홈·패널 표시가 같은 탭에서 즉시 [A, B] 로 일치, 새로고침 후에도 유지.
  2) 패널에서 전체 삭제 → A(고정)만 남고 홈·패널 즉시 일치 · 새로고침 후에도 [A].
  3) 홈에서 전체 삭제 → A(고정)만 남고 홈·패널 즉시 일치.
  4) 홈에서 A 개별 삭제 → 고정 해제 · 홈·패널 즉시 [B] · 새로고침 후에도 [B].
  5) 패널에서 A 개별 삭제 → 고정 해제 · 홈·패널 즉시 [B] · 새로고침 후에도 [B].

C) quickjs 순수 검사 — recent.save/remove/clear 가 고정어 규칙(capRecent·전체삭제 유지·개별삭제 고정해제)대로 저장.
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"

FAVS_A = json.dumps([{"slug": "genshin"}, {"slug": "lol"}])  # genshin=rpg, lol=battle
FAVS_A2 = json.dumps([{"slug": "genshin"}, {"slug": "lol"}, {"slug": "wuwa"}])  # + wuwa(rpg)

STATE_GENRE_JS = r"""() => {
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const visible = qa('#games [data-genre-card]').filter(c => !c.hidden);
  const mine = document.querySelector('[data-game-mine]');
  const empty = document.querySelector('[data-game-mine-empty]');
  const sel = qa('[data-genre-filter]').filter(t => t.getAttribute('aria-selected') === 'true')
    .map(t => t.getAttribute('data-genre-filter'));
  return {
    scrollY: Math.round(window.scrollY),
    scrollCalls: (window.__genreTabScrolls || []).slice(),
    search: location.search,
    selected: sel,
    visible: visible.map(c => c.getAttribute('data-slug')),
    visibleGenres: Array.from(new Set(visible.map(c => c.getAttribute('data-genre')))),
    mineHidden: mine ? !!mine.hidden : null,
    minePressed: mine ? mine.getAttribute('aria-pressed') : null,
    mineCount: mine && mine.querySelector ? (mine.querySelector('[data-game-mine-count]') || {}).textContent || '' : '',
    mineStore: localStorage.getItem('nexa:hub-mine:v1'),
    emptyHidden: empty ? !!empty.hidden : null,
  };
}"""

SEARCH_STATE_JS = r"""() => {
  const box = document.querySelector('.quick-search--inline');
  const homeWrap = document.querySelector('[data-home-recent]');
  const home = Array.from(document.querySelectorAll('[data-home-recent-chip]'))
    .map(b => b.getAttribute('data-home-recent-chip'));
  const panel = box ? box.querySelector('[data-search-panel]') : null;
  const chipsRoot = box ? box.querySelector('[data-search-chips]') : null;
  const recentChips = chipsRoot ? Array.from(chipsRoot.querySelectorAll('[data-search-chip][data-recent="1"]')) : [];
  const chips = recentChips.map(b => b.getAttribute('data-search-chip'));
  const wraps = chipsRoot ? Array.from(chipsRoot.querySelectorAll('.quick-chip-wrap')) : [];
  const pinned = wraps.filter(w => w.classList.contains('is-pinned')).map(w => {
    const c = w.querySelector('[data-search-chip][data-recent="1"]');
    return c ? c.getAttribute('data-search-chip') : '';
  }).filter(Boolean);
  const pins = {};
  if (chipsRoot) chipsRoot.querySelectorAll('[data-search-pin]').forEach(b => {
    pins[b.getAttribute('data-search-pin')] = b.getAttribute('aria-pressed');
  });
  const parse = (k) => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } };
  return {
    home: home, homeHidden: !!(homeWrap && homeWrap.hidden),
    panelHidden: panel ? !!panel.hidden : true,
    chips: chips, pinned: pinned, pins: pins,
    recent: parse('nexa:recent-search:v1'), pinnedStore: parse('nexa:pinned-search:v1'),
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed_script(items: dict[str, str]) -> str:
    return (
        "(() => { if (localStorage.getItem('nexa:__r121_seed__')) return;"
        " const s=%s; for (const k in s) localStorage.setItem(k, s[k]);"
        " localStorage.setItem('nexa:__r121_seed__', '1'); })()" % json.dumps(items)
    )


SCROLL_HOOK = r"""
(() => {
  window.__genreTabScrolls = [];
  try {
    const orig = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = function () {
      try {
        if (this && this.hasAttribute && this.hasAttribute('data-genre-filter')) {
          window.__genreTabScrolls.push(this.getAttribute('data-genre-filter'));
        }
      } catch (e) {}
      return orig.apply(this, arguments);
    };
  } catch (e) {}
})()
"""


def quickjs_checks(search_js: str, check) -> None:
    """C) search.js 최근 검색×고정어 순수 동작 — localStorage 스텁 위에서 실제 함수를 돌립니다."""
    try:
        import quickjs
    except ImportError:
        check(False, "[C] quickjs 미설치")
        return
    stub = r"""
    var window = globalThis;
    var __ls = {};
    window.localStorage = {
      getItem: function (k) { return Object.prototype.hasOwnProperty.call(__ls, k) ? __ls[k] : null; },
      setItem: function (k, v) { __ls[k] = String(v); },
      removeItem: function (k) { delete __ls[k]; }
    };
    window.addEventListener = function () {};
    window.matchMedia = function () { return { matches: false }; };
    var document = {
      querySelector: function () { return null; },
      querySelectorAll: function () { return []; },
      documentElement: { getAttribute: function () { return "ko"; } },
      addEventListener: function () {}, hidden: false, activeElement: null
    };
    var location = { search: "", href: "https://goldmir-95.github.io/ko/" };
    """
    ctx = quickjs.Context()
    ctx.eval(stub)
    ctx.eval(search_js)

    def read(key):
        return json.loads(ctx.eval(f"JSON.stringify(JSON.parse(localStorage.getItem('{key}') || 'null'))"))

    # 최근 [A, B] · 고정 [A] 에서 전체 삭제 → A 만 남고 고정도 남는다
    ctx.eval("localStorage.setItem('nexa:recent-search:v1', JSON.stringify(['A','B']));"
             "localStorage.setItem('nexa:pinned-search:v1', JSON.stringify(['A']));"
             "__MIRSEARCH__.recent.clear();")
    check(read("nexa:recent-search:v1") == ["A"], "[C] 전체삭제 후 고정 A 만 남음")
    check(read("nexa:pinned-search:v1") == ["A"], "[C] 전체삭제 후 고정 유지")

    # 고정 A 를 개별 삭제 → 최근에서도, 고정에서도 사라진다
    ctx.eval("__MIRSEARCH__.recent.remove('A');")
    check(read("nexa:recent-search:v1") is None, "[C] 고정 A 개별삭제 → 최근 키 제거")
    check(read("nexa:pinned-search:v1") is None, "[C] 고정 A 개별삭제 → 고정 해제")

    # 고정 [A] 상태에서 새 검색어를 7개 저장 → 고정 A 가 맨 앞에 남고 최근은 6개로 제한
    ctx.eval("localStorage.setItem('nexa:pinned-search:v1', JSON.stringify(['A']));"
             "localStorage.setItem('nexa:recent-search:v1', JSON.stringify(['A']));")
    for i in range(1, 8):
        ctx.eval(f"__MIRSEARCH__.recent.save('{i}');")
    capped = read("nexa:recent-search:v1")
    check(capped and capped[0] == "A" and len(capped) == 6 and "2" not in capped,
          f"[C] 저장 상한에서도 고정 A 유지: {capped}")

    # 일반 검색어 B 저장 → 고정 A 가 앞, B 는 최근 첫 자리
    ctx.eval("__MIRSEARCH__.recent.save('B');")
    after_b = read("nexa:recent-search:v1")
    check(after_b and after_b[0] == "A" and after_b[1] == "B",
          f"[C] 일반 B 저장 시 고정 A 앞·B 다음: {after_b}")

    # 일반 B 개별 삭제 → 고정 A 는 유지
    ctx.eval("__MIRSEARCH__.recent.remove('B');")
    check(read("nexa:recent-search:v1") == ["A"] or "B" not in (read("nexa:recent-search:v1") or []),
          "[C] 일반 B 개별삭제 후 B 사라짐")
    check(read("nexa:pinned-search:v1") == ["A"], "[C] 일반 B 개별삭제는 고정 A 유지")


def main() -> int:
    if not DIST.exists():
        print("dist/ 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
        return 1
    srv, base = serve()
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str) -> None:
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    def pair(sh, where: str, tag: str) -> None:
        """홈 최근 검색 칩과 검색 패널 최근 검색 칩의 표시가 일치."""
        ok(sh["home"] == sh["chips"], f"[B] {tag} {where} 홈 {sh['home']} ≠ 패널 {sh['chips']}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ==================================================== A. genre.js × '내 게임만'
            ctx = browser.new_context(viewport={"width": 390, "height": 600}, locale="ko-KR",
                                      timezone_id="Asia/Seoul")
            ctx.add_init_script(SCROLL_HOOK)
            ctx.add_init_script(seed_script({
                "nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": "light",
                "nexa:favs:v1": FAVS_A,
            }))
            pg = ctx.new_page()
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errors.append("console:" + m.text)
                  if m.type == "error" and "Failed to load resource" not in m.text else None)
            pg.goto(f"{base}/ko/", wait_until="networkidle")
            pg.wait_for_timeout(300)

            st = pg.evaluate(STATE_GENRE_JS)
            ok(not errors, f"[A] 첫 로드 오류: {errors[:2]}")
            ok(st["scrollY"] == 0 and st["scrollCalls"] == [], f"[A] 첫 로드 자동 스크롤: {st['scrollY']} / {st['scrollCalls']}")
            ok(st["selected"] == ["all"], f"[A] 첫 선택 탭 {st['selected']}")
            ok(st["mineHidden"] is False and st["minePressed"] == "false" and st["mineCount"] == "2",
               f"[A] 내 게임만 버튼 초기 상태: hidden={st['mineHidden']} pressed={st['minePressed']} count={st['mineCount']!r}")

            # 1) 장르 탭 직접 선택 → 저장(?genre=) · 탭 스크롤 · 그 장르만
            pg.evaluate("window.__genreTabScrolls = []")
            pg.click('[data-genre-filter="battle"]')
            pg.wait_for_timeout(200)
            st = pg.evaluate(STATE_GENRE_JS)
            ok("genre=battle" in st["search"], f"[A] 탭 선택 후 URL 저장 실패: {st['search']}")
            ok("battle" in st["scrollCalls"], f"[A] 직접 선택 시 탭 스크롤 없음: {st['scrollCalls']}")
            ok(st["selected"] == ["battle"], f"[A] 선택 탭 {st['selected']}")
            ok(sorted(st["visible"]) == ["lol", "pokemon", "tft"] and st["visibleGenres"] == ["battle"],
               f"[A] battle 필터 결과 {st['visible']} {st['visibleGenres']}")

            # 2) 내 게임만 토글 → 자동 스크롤 없이 battle ∩ favs = [lol]
            before = pg.evaluate("window.__genreTabScrolls.slice()")
            pg.click('[data-game-mine]')
            pg.wait_for_timeout(200)
            st = pg.evaluate(STATE_GENRE_JS)
            ok(st["scrollCalls"] == before, f"[A] 내 게임만 토글 시 자동 스크롤: {before} → {st['scrollCalls']}")
            ok(st["minePressed"] == "true" and st["mineStore"] == "1", f"[A] 내 게임만 저장 실패: {st['minePressed']}/{st['mineStore']}")
            ok(st["visible"] == ["lol"], f"[A] battle ∩ 내 게임만 = {st['visible']} (기대 ['lol'])")
            ok(st["emptyHidden"] is True, f"[A] 결과 있는데 빈 상태 표시: {st['emptyHidden']}")

            # 3) 장르 탭 직접 선택(rpg) → rpg ∩ 내 게임만 = [genshin], 직접 선택이므로 스크롤
            before = pg.evaluate("window.__genreTabScrolls.slice()")
            pg.click('[data-genre-filter="rpg"]')
            pg.wait_for_timeout(200)
            st = pg.evaluate(STATE_GENRE_JS)
            ok(len(st["scrollCalls"]) > len(before) and "rpg" in st["scrollCalls"],
               f"[A] rpg 직접 선택 시 탭 스크롤 없음: {before} → {st['scrollCalls']}")
            ok(st["visible"] == ["genshin"], f"[A] rpg ∩ 내 게임만 = {st['visible']} (기대 ['genshin'])")
            ok("genre=rpg" in st["search"], f"[A] rpg URL 저장 실패: {st['search']}")

            # 4) 새로고침(저장된 ?genre=rpg 복원) → 자동 스크롤 0 · 교집합 유지
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(350)
            st = pg.evaluate(STATE_GENRE_JS)
            ok(st["scrollY"] == 0, f"[A] 새로고침 시 자동 스크롤 실행: scrollY={st['scrollY']}")
            ok(st["scrollCalls"] == [], f"[A] 새로고침 시 장르 탭 scrollIntoView 호출: {st['scrollCalls']}")
            ok(st["selected"] == ["rpg"], f"[A] 새로고침 후 선택 탭 {st['selected']}")
            ok(st["minePressed"] == "true" and st["mineStore"] == "1", f"[A] 새로고침 후 내 게임만 상태 {st['minePressed']}/{st['mineStore']}")
            ok(st["visible"] == ["genshin"], f"[A] 새로고침 후 rpg ∩ 내 게임만 = {st['visible']}")

            # 5) 즐겨찾기 변경 → 자동 스크롤 없이 교집합 갱신 (genshin, wuwa; lol 은 battle 이라 제외)
            pg.evaluate("""(favs) => {
              localStorage.setItem('nexa:favs:v1', favs);
              window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:favs:v1', newValue: favs }));
              window.dispatchEvent(new Event('nexa:favs'));
            }""", FAVS_A2)
            pg.wait_for_timeout(250)
            st = pg.evaluate(STATE_GENRE_JS)
            ok(st["scrollCalls"] == [], f"[A] 즐겨찾기 변경 시 자동 스크롤: {st['scrollCalls']}")
            ok(sorted(st["visible"]) == ["genshin", "wuwa"], f"[A] rpg ∩ 새 즐겨찾기 = {st['visible']} (기대 genshin·wuwa)")
            ok(st["visibleGenres"] == ["rpg"], f"[A] 즐겨찾기 변경 후 다른 장르 노출: {st['visibleGenres']}")
            ok(st["mineCount"] == "3", f"[A] 즐겨찾기 변경 후 개수 {st['mineCount']!r}")
            ok(not errors, f"[A] 콘솔 오류: {errors[:2]}")
            ctx.close()

            # 5b) ?genre= 직접 진입 → 자동 스크롤 없음, 즐겨찾기·내 게임만 없이 그 장르만
            ctx = browser.new_context(viewport={"width": 390, "height": 600}, locale="ko-KR",
                                      timezone_id="Asia/Seoul")
            ctx.add_init_script(SCROLL_HOOK)
            ctx.add_init_script(seed_script({
                "nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": "light",
            }))
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errors.append("console:" + m.text)
                  if m.type == "error" and "Failed to load resource" not in m.text else None)
            pg.goto(f"{base}/ko/?genre=shooter", wait_until="networkidle")
            pg.wait_for_timeout(350)
            st = pg.evaluate(STATE_GENRE_JS)
            ok(st["scrollY"] == 0 and st["scrollCalls"] == [],
               f"[A] ?genre= 직접 진입 자동 스크롤: {st['scrollY']} / {st['scrollCalls']}")
            ok(st["selected"] == ["shooter"] and sorted(st["visible"]) == ["arc-raiders", "gta-6"],
               f"[A] ?genre=shooter 결과 {st['selected']} {st['visible']}")
            ok(st["mineHidden"] is True, f"[A] 즐겨찾기 0인데 내 게임만 버튼 표시: {st['mineHidden']}")
            # 직접 탭 선택은 스크롤
            pg.evaluate("window.__genreTabScrolls = []")
            pg.click('[data-genre-filter="roguelike"]')
            pg.wait_for_timeout(200)
            st = pg.evaluate(STATE_GENRE_JS)
            ok("roguelike" in st["scrollCalls"], f"[A] 직접 선택 스크롤 없음: {st['scrollCalls']}")
            ok(sorted(st["visible"]) == ["dednet", "maplestory", "sts2"], f"[A] roguelike 결과 {st['visible']}")
            ok(not errors, f"[A] 직접 진입 콘솔 오류: {errors[:2]}")
            ctx.close()

            # ==================================================== B. search.js × 고정 검색어
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                      timezone_id="Asia/Seoul")
            ctx.add_init_script(seed_script({
                "nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": "light",
                "nexa:favs:v1": FAVS_A,
                "nexa:recent-search:v1": json.dumps(["LoL", "원신"], ensure_ascii=False),
            }))
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errors.append("console:" + m.text)
                  if m.type == "error" and "Failed to load resource" not in m.text else None)

            def open_panel():
                pg.click(".quick-search--inline [data-search-input]")
                pg.wait_for_timeout(450)

            def seed_reload(recent, pinned):
                pg.evaluate("""([r, p]) => {
                  if (r === null) localStorage.removeItem('nexa:recent-search:v1');
                  else localStorage.setItem('nexa:recent-search:v1', JSON.stringify(r));
                  if (p === null) localStorage.removeItem('nexa:pinned-search:v1');
                  else localStorage.setItem('nexa:pinned-search:v1', JSON.stringify(p));
                }""", [recent, pinned])
                pg.reload(wait_until="networkidle")
                pg.wait_for_timeout(300)

            pg.goto(f"{base}/ko/", wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(not errors, f"[B] 첫 로드 오류: {errors[:2]}")
            ok(sh["home"] == ["LoL", "원신"] and sh["homeHidden"] is False,
               f"[B] 초기 홈 최근 검색 {sh['home']} hidden={sh['homeHidden']}")
            ok(sh["panelHidden"] is True, f"[B] 초기 패널이 열려 있음")

            # 1) 패널에서 A(원신) 고정 → 홈·패널 즉시 [원신, LoL] 일치
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["panelHidden"] is False and sh["chips"] == ["LoL", "원신"],
               f"[B] 패널 초기 칩 {sh['chips']} hidden={sh['panelHidden']}")
            pair(sh, "초기", "1")
            pg.click('.quick-search--inline [data-search-pin="원신"]')
            pg.wait_for_timeout(200)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["원신", "LoL"] and sh["pinned"] == ["원신"],
               f"[B] 고정 직후 패널 {sh['chips']} pinned={sh['pinned']}")
            ok(sh["pins"].get("원신") == "true" and sh["pins"].get("LoL") == "false",
               f"[B] 고정 직후 핀 버튼 {sh['pins']}")
            ok(sh["home"] == ["원신", "LoL"], f"[B] 고정 직후 홈 즉시 일치 실패: {sh['home']}")
            pair(sh, "고정 직후", "1")
            ok(sh["recent"] == ["LoL", "원신"] and sh["pinnedStore"] == ["원신"],
               f"[B] 고정 저장값 recent={sh['recent']} pinned={sh['pinnedStore']}")

            # 새로고침 후에도 유지
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["원신", "LoL"], f"[B] 고정 새로고침 후 홈 {sh['home']}")
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["원신", "LoL"] and sh["pinned"] == ["원신"] and sh["pins"].get("원신") == "true",
               f"[B] 고정 새로고침 후 패널 {sh['chips']} pinned={sh['pinned']} pins={sh['pins']}")
            pair(sh, "고정 새로고침", "1")

            # 2) 패널에서 전체 삭제 → A(원신)만 남고 홈·패널 즉시 일치
            pg.click(".quick-search--inline [data-search-clear-recent]")
            pg.wait_for_timeout(200)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["원신"] and sh["pinned"] == ["원신"],
               f"[B] 패널 전체삭제 후 패널 {sh['chips']} pinned={sh['pinned']}")
            ok(sh["home"] == ["원신"], f"[B] 패널 전체삭제 후 홈 즉시 일치 실패: {sh['home']}")
            pair(sh, "패널 전체삭제", "2")
            ok(sh["recent"] == ["원신"] and sh["pinnedStore"] == ["원신"],
               f"[B] 패널 전체삭제 저장값 recent={sh['recent']} pinned={sh['pinnedStore']}")
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["원신"], f"[B] 패널 전체삭제 새로고침 후 홈 {sh['home']}")
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["원신"] and sh["pinned"] == ["원신"],
               f"[B] 패널 전체삭제 새로고침 후 패널 {sh['chips']} pinned={sh['pinned']}")
            pair(sh, "패널 전체삭제 새로고침", "2")

            # 3) 홈에서 전체 삭제 — A(고정) + B(일반) 상태, 패널을 연 채 홈 전체삭제 → 양쪽 즉시 [원신]
            seed_reload(["원신", "LoL"], ["원신"])
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["원신", "LoL"] and sh["chips"] == ["원신", "LoL"],
               f"[B] 홈 전체삭제 준비 상태 홈={sh['home']} 패널={sh['chips']}")
            pg.evaluate("document.querySelector('[data-home-recent-clear]').click()")
            pg.wait_for_timeout(250)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["원신"], f"[B] 홈 전체삭제 후 홈 {sh['home']}")
            ok(sh["chips"] == ["원신"] and sh["pinned"] == ["원신"],
               f"[B] 홈 전체삭제 후 패널 즉시 일치 실패 {sh['chips']} pinned={sh['pinned']}")
            pair(sh, "홈 전체삭제", "3")
            ok(sh["recent"] == ["원신"] and sh["pinnedStore"] == ["원신"],
               f"[B] 홈 전체삭제 저장값 recent={sh['recent']} pinned={sh['pinnedStore']}")
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["원신"], f"[B] 홈 전체삭제 새로고침 후 홈 {sh['home']}")
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["원신"] and sh["pinned"] == ["원신"],
               f"[B] 홈 전체삭제 새로고침 후 패널 {sh['chips']} pinned={sh['pinned']}")
            pair(sh, "홈 전체삭제 새로고침", "3")

            # 4) 홈에서 A(고정 원신) 개별 삭제 → 고정 해제 · 홈·패널 즉시 [LoL]
            seed_reload(["원신", "LoL"], ["원신"])
            open_panel()
            pg.evaluate("document.querySelector('[data-home-recent-remove=\"원신\"]').click()")
            pg.wait_for_timeout(250)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["LoL"], f"[B] 홈 A 개별삭제 후 홈 {sh['home']}")
            ok(sh["chips"] == ["LoL"] and sh["pinned"] == [],
               f"[B] 홈 A 개별삭제 후 패널 {sh['chips']} pinned={sh['pinned']}")
            pair(sh, "홈 A 개별삭제", "4")
            ok(sh["recent"] == ["LoL"] and sh["pinnedStore"] is None,
               f"[B] 홈 A 개별삭제 후 저장값 recent={sh['recent']} pinned={sh['pinnedStore']}")
            ok(sh["pins"].get("LoL") == "false", f"[B] 홈 A 개별삭제 후 LoL 핀 상태 {sh['pins']}")
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["LoL"], f"[B] 홈 A 개별삭제 새로고침 후 홈 {sh['home']}")
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["LoL"] and sh["pinned"] == [] and sh["pinnedStore"] is None,
               f"[B] 홈 A 개별삭제 새로고침 후 패널 {sh['chips']} pinned={sh['pinned']} store={sh['pinnedStore']}")
            pair(sh, "홈 A 개별삭제 새로고침", "4")

            # 5) 패널에서 A(고정 원신) 개별 삭제 → 고정 해제 · 홈·패널 즉시 [LoL]
            seed_reload(["원신", "LoL"], ["원신"])
            open_panel()
            pg.click('.quick-search--inline [data-search-remove-recent="원신"]')
            pg.wait_for_timeout(200)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["LoL"] and sh["pinned"] == [],
               f"[B] 패널 A 개별삭제 후 패널 {sh['chips']} pinned={sh['pinned']}")
            ok(sh["home"] == ["LoL"], f"[B] 패널 A 개별삭제 후 홈 즉시 일치 실패 {sh['home']}")
            pair(sh, "패널 A 개별삭제", "5")
            ok(sh["recent"] == ["LoL"] and sh["pinnedStore"] is None,
               f"[B] 패널 A 개별삭제 후 저장값 recent={sh['recent']} pinned={sh['pinnedStore']}")
            pg.reload(wait_until="networkidle")
            pg.wait_for_timeout(300)
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["home"] == ["LoL"], f"[B] 패널 A 개별삭제 새로고침 후 홈 {sh['home']}")
            open_panel()
            sh = pg.evaluate(SEARCH_STATE_JS)
            ok(sh["chips"] == ["LoL"] and sh["pinned"] == [] and sh["pinnedStore"] is None,
               f"[B] 패널 A 개별삭제 새로고침 후 패널 {sh['chips']} pinned={sh['pinned']} store={sh['pinnedStore']}")
            pair(sh, "패널 A 개별삭제 새로고침", "5")
            ok(not errors, f"[B] 콘솔 오류: {errors[:2]}")
            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    # ==================================================== C. quickjs 순수 검사
    search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
    quickjs_checks(search_js, ok)

    if problems:
        print("\n".join("FAIL " + x for x in problems[:80]))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"PR #121 review combo browser+JS tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
