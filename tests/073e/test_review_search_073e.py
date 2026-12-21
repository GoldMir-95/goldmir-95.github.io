#!/usr/bin/env python3
"""PR #122 리뷰 반영 회귀 검사 — PC 초성 검색 × 최근 방문 배지 × 갱신일 × 강조 × Alt+1~9 바로 열기.

072-A(초성 매칭 강조 · Alt 키 칩 · Esc 2단계)와 073-E/069-E(최근 방문 배지 · 검색 결과 카드)와
071-A(고정 검색어)가 한 행 렌더링(resultHtml)에서 함께 맞는지 PC(1280×800)에서 확인한다.

  1) 최근 방문 이력이 있고 갱신일이 있는 게임(원신)을 PC에서 초성 "ㅇㅅ"으로 검색하면
     첫 행에 최근 방문 배지 · 갱신일 · <mark>원신</mark> 강조 · Alt+1 번호가 함께 붙는다.
  2) 모든 행의 Alt+1~9 번호가 행 순서와 일치하고 10번째 이후 행에는 번호가 없다.
  3) Alt+1 을 누르면 표시된 첫 행(/genshin/), Alt+3 을 누르면 표시된 세 번째 행이 열린다.
  4) 고정 검색어(nexa:pinned-search:v1)는 그대로 보존되고, 모바일 오버레이 검색도 기존처럼 연다.

실행:
  LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
    python3 tests/073e/test_review_search_073e.py
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"

VISITED = json.dumps([{"slug": "genshin", "title": "원신", "url": "/genshin/", "t": 1797840000000}],
                     ensure_ascii=False)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed_script(items: dict[str, str]) -> str:
    return (
        "(() => { if (localStorage.getItem('nexa:__r122_seed__')) return;"
        " const s=%s; for (const k in s) localStorage.setItem(k, s[k]);"
        " localStorage.setItem('nexa:__r122_seed__', '1'); })()" % json.dumps(items)
    )


ROWS_JS = r"""() => {
  const box = document.querySelector('.quick-search--inline');
  if (!box) return { panelHidden: true, value: '', rows: [], pins: [] };
  const panel = box.querySelector('[data-search-panel]');
  const input = box.querySelector('[data-search-input]');
  const txt = (el) => el ? (el.textContent || '').trim() : null;
  const rows = Array.from(box.querySelectorAll('.quick-result')).map((a) => {
    const titleEl = a.querySelector('.quick-result-title');
    const mark = titleEl ? titleEl.querySelector('mark') : null;
    const upd = a.querySelector('.quick-result-updated');
    return {
      href: a.getAttribute('href'),
      title: txt(titleEl),
      titleHtml: titleEl ? titleEl.innerHTML : '',
      mark: mark ? mark.textContent : null,
      visited: txt(a.querySelector('.quick-result-visited')),
      updated: txt(upd),
      updatedTitle: upd ? upd.getAttribute('title') : null,
      key: txt(a.querySelector('.quick-result-key')),
      dataVisited: a.getAttribute('data-visited'),
      dataMine: a.getAttribute('data-mine'),
    };
  });
  const pins = Array.from(box.querySelectorAll('[data-search-chips] .quick-chip-wrap.is-pinned [data-search-chip]'))
    .map((b) => (b.getAttribute('data-search-chip') || b.textContent || '').trim());
  const home = Array.from(document.querySelectorAll('[data-home-recent-chip]'))
    .map((b) => (b.getAttribute('data-home-recent-chip') || b.textContent || '').trim());
  return { panelHidden: !!(panel && panel.hidden), value: input ? input.value : '', rows, pins, home };
}"""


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

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ 1. PC 초성 검색 × 최근 방문 × 갱신일 × 강조 × Alt
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR",
                                      timezone_id="Asia/Seoul")
            ctx.add_init_script(seed_script({
                "nexa:onboarded:v1": json.dumps({"v": 1}),
                "nexa:theme:v1": "light",
                "nexa:visited:v1": VISITED,
                "nexa:pinned-search:v1": json.dumps(["원신"], ensure_ascii=False),
                "nexa:recent-search:v1": json.dumps(["LoL", "원신"], ensure_ascii=False),
            }))
            pg = ctx.new_page()
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errors.append("console:" + m.text)
                  if m.type == "error" and "Failed to load resource" not in m.text else None)
            pg.goto(f"{base}/ko/", wait_until="networkidle")
            pg.wait_for_timeout(300)

            # 고정 검색어 보존 — 패널을 열면 고정어(원신)가 최근 검색보다 앞에 그대로 남아 있다.
            pg.click(".quick-search--inline [data-search-input]")
            pg.wait_for_timeout(400)
            st = pg.evaluate(ROWS_JS)
            ok(st["panelHidden"] is False, "PC: 검색 패널이 열리지 않음")
            ok(st["pins"] == ["원신"], f"PC: 고정 검색어 칩 보존 실패 pins={st['pins']}")
            ok(st["home"] == ["원신", "LoL"], f"PC: 홈 최근 검색 칩(고정 우선) 불일치 home={st['home']}")

            # 초성 "ㅇㅅ" 검색 — 초성 매칭 강조 + 최근 방문 배지 + 갱신일 + Alt 번호
            pg.fill(".quick-search--inline [data-search-input]", "ㅇㅅ")
            pg.wait_for_timeout(500)
            st = pg.evaluate(ROWS_JS)
            rows = st["rows"]
            ok(st["panelHidden"] is False and st["value"] == "ㅇㅅ",
               f"PC: 초성 검색 입력/패널 상태 오류 value={st['value']} hidden={st['panelHidden']}")
            ok(len(rows) >= 9, f"PC: 초성 ㅇㅅ 결과 행 부족 {len(rows)}")
            if rows:
                first = rows[0]
                ok(first["href"] == "/genshin/" and first["title"] == "원신",
                   f"PC: 첫 행이 원신이 아님 {first}")
                ok(first["mark"] == "원신" and "<mark>원신</mark>" in first["titleHtml"],
                   f"PC: 초성 강조(<mark>원신</mark>) 누락 titleHtml={first['titleHtml']!r}")
                ok(first["visited"] == "최근 방문" and first["dataVisited"] == "1",
                   f"PC: 첫 행 최근 방문 배지 누락 visited={first['visited']} dataVisited={first['dataVisited']}")
                ok(first["updated"] and "12-20" in first["updated"]
                   and first["updatedTitle"] and "2026-12-20" in first["updatedTitle"],
                   f"PC: 첫 행 갱신일 칩 오류 updated={first['updated']} title={first['updatedTitle']}")
                ok(first["key"] == "Alt+1", f"PC: 첫 행 Alt 번호 오류 key={first['key']}")
                ok(first["dataMine"] is None, f"PC: 즐겨찾기 없는 방문 게임에 mine 배지 {first['dataMine']}")
            # 최근 방문 이력이 없는 게임은 방문 배지를 받지 않는다(원신 도구 4행은 같은 slug 로 방문 표시).
            if len(rows) >= 5:
                ok(rows[1]["visited"] == "최근 방문", f"PC: 원신 도구 행 방문 배지 누락 {rows[1]}")
                ok(rows[4]["visited"] is None and rows[4]["dataVisited"] is None,
                   f"PC: 미방문 게임에 방문 배지 {rows[4]}")
                ok(rows[4]["updated"] and "12-15" in rows[4]["updated"],
                   f"PC: 미방문 게임 갱신일 칩 오류 {rows[4]}")
            # Alt+1~9 번호는 행 순서와 일치, 10번째 행부터는 번호 없음
            for i, r in enumerate(rows):
                want = f"Alt+{i + 1}" if i < 9 else None
                ok(r["key"] == want, f"PC: {i + 1}번째 행 Alt 번호 {r['key']!r} ≠ {want!r}")
            ok(not errors, f"PC: 콘솔 오류 {errors[:2]}")

            # Alt+1 = 표시된 첫 행(/genshin/) 열기
            pg.focus(".quick-search--inline [data-search-input]")
            pg.keyboard.press("Alt+1")
            pg.wait_for_timeout(700)
            ok(urlparse(pg.url).path == "/genshin/", f"PC: Alt+1 이 첫 행(/genshin/)을 열지 않음 url={pg.url}")
            recent_after = pg.evaluate("JSON.parse(localStorage.getItem('nexa:recent-search:v1') || '[]')")
            ok(recent_after == ["원신", "ㅇㅅ", "LoL"],
               f"PC: Alt+1 이동 시 최근 검색 저장(고정어 우선 유지) 오류 {recent_after}")
            ok(pg.evaluate("JSON.parse(localStorage.getItem('nexa:pinned-search:v1') || '[]')") == ["원신"],
               "PC: Alt+1 이동 뒤 고정 검색어가 바뀜")

            # Alt+3 = 표시된 세 번째 행 열기 (행 번호와 실제 이동 대상 일치 확인)
            pg.goto(f"{base}/ko/", wait_until="networkidle")
            pg.wait_for_timeout(300)
            pg.fill(".quick-search--inline [data-search-input]", "ㅇㅅ")
            pg.wait_for_timeout(500)
            st2 = pg.evaluate(ROWS_JS)
            rows2 = st2["rows"]
            ok(len(rows2) >= 3 and rows2[2]["key"] == "Alt+3",
               f"PC: 재검색 3번째 행 Alt 번호 상태 {rows2[2] if len(rows2) >= 3 else rows2}")
            if len(rows2) >= 3:
                target = rows2[2]["href"]
                pg.focus(".quick-search--inline [data-search-input]")
                pg.keyboard.press("Alt+3")
                pg.wait_for_timeout(700)
                got = urlparse(pg.url)
                ok((got.path + (("#" + got.fragment) if got.fragment else "")) == target,
                   f"PC: Alt+3 이 표시된 세 번째 행({target})이 아닌 곳을 열음 url={pg.url}")
            ok(not errors, f"PC: 콘솔 오류(2) {errors[:2]}")
            ctx.close()

            # ============================================================ 2. 모바일 검색(오버레이) 기존 동작
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                       timezone_id="Asia/Seoul")
            mctx.add_init_script(seed_script({
                "nexa:onboarded:v1": json.dumps({"v": 1}),
                "nexa:theme:v1": "light",
                "nexa:visited:v1": VISITED,
            }))
            mpg = mctx.new_page()
            merrors: list[str] = []
            mpg.on("pageerror", lambda e: merrors.append("pageerror:" + str(e)))
            mpg.on("console", lambda m: merrors.append("console:" + m.text)
                   if m.type == "error" and "Failed to load resource" not in m.text else None)
            mpg.goto(f"{base}/ko/", wait_until="networkidle")
            mpg.wait_for_timeout(300)
            mpg.evaluate("window.scrollTo(0, 420)")
            mpg.wait_for_timeout(250)
            mpg.click(".nx-search-btn")
            mpg.wait_for_timeout(300)
            ov = mpg.evaluate(r"""() => {
              const o = document.querySelector('.quick-search--overlay');
              return { hidden: !o || !o.closest('[data-search-overlay]') ? true : o.closest('[data-search-overlay]').hidden,
                       visible: !!(o && o.querySelector('[data-search-input]') && o.querySelector('[data-search-input]').offsetParent !== null) };
            }""")
            ok(ov["hidden"] is False and ov["visible"] is True, f"모바일: 오버레이 검색이 열리지 않음 {ov}")
            mpg.fill(".quick-search--overlay [data-search-input]", "원신")
            mpg.wait_for_timeout(500)
            mrow = mpg.evaluate(r"""() => {
              const o = document.querySelector('.quick-search--overlay');
              const rows = Array.from(o.querySelectorAll('.quick-result'));
              const first = rows[0];
              return { count: rows.length, href: first ? first.getAttribute('href') : null,
                       title: first ? (first.querySelector('.quick-result-title') || {}).textContent || '' : '',
                       mark: !!(first && first.querySelector('.quick-result-title mark')) };
            }""")
            ok(mrow["count"] > 0 and "원신" in mrow["title"] and mrow["href"] == "/genshin/",
               f"모바일: 오버레이 초성/검색 결과 오류 {mrow}")
            ok(mrow["mark"] is True, f"모바일: 검색 결과 강조 누락 {mrow}")
            mpg.keyboard.press("Enter")
            mpg.wait_for_timeout(700)
            ok(urlparse(mpg.url).path == "/genshin/", f"모바일: Enter 로 첫 결과를 열지 못함 url={mpg.url}")
            ok(not merrors, f"모바일: 콘솔 오류 {merrors[:2]}")
            mctx.close()

            browser.close()
    finally:
        srv.shutdown()

    print(f"PR #122 review search regression — {checks} checks, {len(problems)} problems")
    for pr in problems:
        print(" - " + pr)
    if problems:
        return 1
    print("PR #122 review search regression OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
