#!/usr/bin/env python3
"""072-E/#119 홈 #games 정렬 모드 보존 — Playwright Chromium 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/072e/test_sort_modes_072e.py

PR #118 리뷰(PRR_kwDOWTwN6s8AAAABf-lGkg): nexa-homeflow.js 의 refresh → syncGamesFirst 가
genre.js 의 이름순·최신순 정렬을 덮어쓰지 않아야 합니다.
  1) 세 정렬 모드(기본 default · 최신 fresh · 이름 name) 각각 새로고침으로 열었을 때:
     저장값 · 눌린 정렬 버튼 · 실제 카드 순서 · '내 게임' 배지가 모두 일치.
  2) 탭 복귀(focus·pageshow) 후에도 순서·버튼·배지 유지 (기본만 개인화 순서, 이름/최신은 선택 순서 그대로).
  3) 즐겨찾기 변경(pokemon → pokemon+tft) 후에도 모드별 순서 규칙 유지 + 배지 즉시 갱신.
  4) 같은 페이지에서 정렬 버튼을 차례로 눌렀을 때(기본 → 이름 → 최신 → 기본) 즉시 순서·버튼 일치.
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
FAV_POKEMON = json.dumps([{"slug": "pokemon"}])
FAV_POKEMON_TFT = json.dumps([{"slug": "pokemon"}, {"slug": "tft"}])
SORT_KEY = "nexa:hub-sort:v1"

STATE_JS = r"""() => {
  const grid = document.querySelector('#games [data-genre-group="battle"] .game-grid');
  const cards = grid ? Array.from(grid.querySelectorAll('[data-genre-card]')) : [];
  const buttons = Array.from(document.querySelectorAll('[data-game-sort]'));
  return {
    stored: localStorage.getItem('nexa:hub-sort:v1'),
    pressed: buttons.filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.getAttribute('data-game-sort')),
    order: cards.map(c => c.getAttribute('data-slug')),
    cards: cards.map(c => ({
      slug: c.getAttribute('data-slug'),
      name: c.getAttribute('data-name') || '',
      updated: c.getAttribute('data-updated') || '',
      idx: Number(c.getAttribute('data-sort-idx') || c.getAttribute('data-hf-orig') || 0),
      mine: c.classList.contains('is-mine'),
      badge: (c.querySelector('.hf-card-badge') || {}).textContent || '',
      badgeKind: (c.querySelector('.hf-card-badge') || { getAttribute: () => null }).getAttribute('data-hf-card-badge'),
    })),
    favs: localStorage.getItem('nexa:favs:v1'),
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def expected_order(state: dict, mode: str, fav_slugs: list[str]) -> list[str]:
    """genre.js + nexa-homeflow.js 의 계약으로 기대 순서를 계산합니다."""
    cards = state["cards"]
    by_slug = {c["slug"]: c for c in cards}
    slugs = [c["slug"] for c in cards]
    if mode == "name":
        return sorted(slugs, key=lambda s: by_slug[s]["name"])
    if mode == "fresh":
        return sorted(slugs, key=lambda s: (-int(by_slug[s]["updated"].replace("-", "") or 0), by_slug[s]["idx"]))
    # default: 즐겨찾기 순 → 나머지는 원래(기본) 순서(data-sort-idx)
    out = [s for s in fav_slugs if s in by_slug]
    out += sorted([s for s in slugs if s not in out], key=lambda s: by_slug[s]["idx"])
    return out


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

    def open_page(browser, *, sort_mode: str | None, favs: str = FAV_POKEMON):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
        items = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": "light", "nexa:favs:v1": favs}
        if sort_mode is not None:
            items[SORT_KEY] = sort_mode
        # 첫 진입에서만 시드 — 이후 새로고침에서 바꾼 즐겨찾기·정렬값을 덮어쓰지 않는다.
        ctx.add_init_script(
            "(() => { if (localStorage.getItem('nexa:__072e_seeded__')) return;"
            " const s=%s; for (const k in s) localStorage.setItem(k, s[k]);"
            " localStorage.setItem('nexa:__072e_seeded__', '1'); })()" % json.dumps(items))
        pg = ctx.new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errors.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.goto(f"{base}/ko/", wait_until="networkidle")
        pg.wait_for_timeout(300)
        return ctx, pg, errors

    def assert_state(pg, tag: str, mode: str, fav_slugs: list[str], *, expect_badge_slugs: list[str]) -> None:
        st = pg.evaluate(STATE_JS)
        exp = expected_order(st, mode, fav_slugs)
        ok(st["stored"] == mode, f"{tag} 저장 정렬값 {st['stored']!r} ≠ {mode!r}")
        ok(st["pressed"] == [mode], f"{tag} 눌린 정렬 버튼 {st['pressed']} ≠ [{mode!r}]")
        ok(st["order"] == exp, f"{tag} 카드 순서 {st['order']} ≠ 기대 {exp}")
        for c in st["cards"]:
            should = c["slug"] in expect_badge_slugs
            ok(c["mine"] is should, f"{tag} {c['slug']} is-mine={c['mine']} (기대 {should})")
            if should:
                ok(c["badge"] == "내 게임" and c["badgeKind"] == "fav",
                   f"{tag} {c['slug']} '내 게임' 배지 오류: {c['badge']!r}/{c['badgeKind']!r}")
            else:
                ok(c["badge"] == "", f"{tag} {c['slug']} 에 불필요한 배지: {c['badge']!r}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ 1~3. 세 정렬 모드 × 새로고침·탭 복귀·즐겨찾기 변경
            for mode in ("default", "fresh", "name"):
                tag = f"[{mode}]"
                ctx, pg, errors = open_page(browser, sort_mode=mode)
                ok(not errors, f"{tag} 첫 로드 오류: {errors[:2]}")

                # 1) 새로고침으로 열었을 때
                assert_state(pg, f"{tag} 로드", mode, ["pokemon"], expect_badge_slugs=["pokemon"])

                # 2) 탭 복귀 (focus · pageshow) — refresh → syncGamesFirst 가 선택 정렬을 덮어쓰지 않는다.
                pg.evaluate("""() => {
                  window.dispatchEvent(new Event('focus'));
                  window.dispatchEvent(new Event('pageshow'));
                  document.dispatchEvent(new Event('visibilitychange'));
                }""")
                pg.wait_for_timeout(180)
                assert_state(pg, f"{tag} 탭 복귀", mode, ["pokemon"], expect_badge_slugs=["pokemon"])

                # 3) 즐겨찾기 변경: pokemon → pokemon + tft
                pg.evaluate("""(favs) => {
                  localStorage.setItem('nexa:favs:v1', favs);
                  window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:favs:v1', newValue: favs }));
                  window.dispatchEvent(new Event('nexa:favs'));
                }""", FAV_POKEMON_TFT)
                pg.wait_for_timeout(220)
                assert_state(pg, f"{tag} 즐겨찾기 변경", mode, ["pokemon", "tft"],
                             expect_badge_slugs=["pokemon", "tft"])

                # 4) 새로고침 후에도 선택 정렬과 카드 순서·배지가 그대로
                pg.reload(wait_until="networkidle")
                pg.wait_for_timeout(300)
                assert_state(pg, f"{tag} 새로고침", mode, ["pokemon", "tft"],
                             expect_badge_slugs=["pokemon", "tft"])
                ok(not errors, f"{tag} 오류: {errors[:2]}")
                ctx.close()

            # ============================================================ 4. 같은 페이지에서 정렬 버튼 차례로 누르기
            ctx, pg, errors = open_page(browser, sort_mode=None)  # 저장값 없음 → 기본 정렬
            ok(not errors, f"[click] 첫 로드 오류: {errors[:2]}")
            assert_state(pg, "[click] 초기 기본", "default", ["pokemon"], expect_badge_slugs=["pokemon"])
            for target in ("name", "fresh", "default"):
                pg.click(f'[data-game-sort="{target}"]')
                pg.wait_for_timeout(120)
                assert_state(pg, f"[click] {target} 클릭 직후", target, ["pokemon"], expect_badge_slugs=["pokemon"])
                pg.evaluate("window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('pageshow'));")
                pg.wait_for_timeout(120)
                assert_state(pg, f"[click] {target} 탭 복귀", target, ["pokemon"], expect_badge_slugs=["pokemon"])
            ok(not errors, f"[click] 오류: {errors[:2]}")
            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems[:80]))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"072-E/#119 sort-mode preservation browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
