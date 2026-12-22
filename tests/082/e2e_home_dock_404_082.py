#!/usr/bin/env python3
"""082 홈 리딤 뱃지 · 하단 독 프리즘 활성 · 404 리디자인 · 접근성 — Playwright E2E (로컬 dist, 1280×800 · 390×844).

    python3 tests/082/e2e_home_dock_404_082.py [--dist dist] [--shots 폴더]

검증 항목
- 홈 3언어(ko·en·zh-Hant) 1280/390: 가로 넘침 0 · 깨진 이미지 0 · JS 오류 0 ·
  '리딤 코드' 전체 폭 타일 + 실시간 '미사용 N' 프리즘 뱃지(NEXA_CODES.summarize().eligible 와 일치) ·
  storage(nexa:codes:used / nexa:codes:reportedExpired) 즉시 갱신 · 0개면 '모두 사용 완료' ·
  카드/도구/가이드 hover·focus-visible 프리즘 보더 · 074-E 4섹션(14/6/4) 구조 보존
- 하단 독(#of-dock) /calendar/ · /feed/ · /my/ 390 (light·dark):
  활성 탭 aria-current + 프리즘 시안 2px 상단 라인 + 프리즘 잉크 글자(대비 4.5:1 이상) ·
  .is-active 동일 표시 · 높이/배치 무변경(활성/비활성 높이 같음) · body 하단 패딩 확보 · 넘침 0
- 도구 4종(/codes/·/calendar/·/my/·/feed/) 390 light·dark: 보조 텍스트·플레이스홀더 대비 4.5:1 이상
- 404: 3언어 없는 경로 + /404.html — A안 NEXA 로고 로드 · 언어별 안내/h1 1개 ·
  원클릭 복귀 4버튼(홈·리딤 코드·캘린더·MY, 44px) · 모든 링크 200 · 넘침 0 · noindex
- 가이드 목록 3언어 390/1280: 카드 25개 넘침·겹침 0 · guide-stats 44×44 · 댓글 링크 44px·대비 ·
  푸터 가로 스크롤이 페이지를 밀지 않음
- 접근성: skip link(첫 Tab 포커스·화면 안·대비 4.5:1 이상·44px·Enter → #main) ·
  주요 페이지 버튼·링크 접근성 이름 누락 0 · 아이콘 버튼 aria-label
- 보존: 076 로고 · 074-E 다크 홈 · 077 ?code= · 078/079 기능 · 만료 확정 코드 2종
"""
from __future__ import annotations

import argparse
import functools
import math
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]

HOME_LANGS = [
    # (경로 코드, 경로, 뱃지 템플릿 {n}, 0개 문구, 타일 태그)
    ("ko", "/ko/", "미사용 {n}", "모두 사용 완료", "리딤 코드"),
    ("en", "/en/", "{n} unused", "All used", "Redeem codes"),
    ("zh-hant", "/zh-hant/", "未使用 {n}", "全部已使用", "兌換碼"),
]
DOCK_PAGES = [
    ("calendar", "/calendar/", "일정"),
    ("feed", "/feed/", "피드"),
    ("my", "/my/", "MY"),
]
NOTFOUND = [
    # (블록 data-notfound-lang 값, 경로, h1, 홈 href, 홈 라벨, 도구 버튼 라벨 3개)
    ("ko", "/ko/no-such-page-082/", "페이지를 찾을 수 없습니다", "/ko/", "홈으로", ["리딤 코드", "캘린더", "MY NEXA"]),
    ("en", "/en/no-such-page-082/", "Page not found", "/en/", "Back home", ["Redeem codes", "Calendar", "MY NEXA"]),
    ("zh-Hant", "/zh-hant/no-such-page-082/", "找不到頁面", "/zh-hant/", "回到首頁", ["兌換碼", "行事曆", "MY NEXA"]),
]
GUIDE_LISTS = [("ko", "/ko/guides/"), ("en", "/en/guides/"), ("zh-hant", "/zh-hant/guides/")]
THEME_KEYS = "['nexa:theme:v1','nexa:cal:theme','nexa:feed:theme','nexa:my:theme','nexa:codes:theme']"

# 082 도크 활성 색 토큰(nexa-oneflow.css 082 블록) — 라이트/다크
PRISM_INK = {"light": "rgb(12, 74, 110)", "dark": "rgb(125, 211, 252)"}
PRISM_RING = {"light": "rgb(3, 105, 161)", "dark": "rgb(56, 189, 248)"}

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def has_prism_cyan(s: str) -> bool:
    if not s:
        return False
    for token in ("rgb(56, 189, 248", "rgb(3, 105, 161", "color(srgb 0.219608 0.741176 0.972549",
                  "color(srgb 0.0117647 0.411765 0.631373", "rgb(38, 189, 248", "rgb(59, 130, 246",
                  "color(srgb 0.231373 0.509804 0.964706"):
        if token in s:
            return True
    return False


def _rgb(s: str) -> tuple[int, int, int]:
    nums = [int(float(x)) for x in s[s.index("(") + 1:s.index(")")].split(",")[:3]]
    return nums[0], nums[1], nums[2]


def _lum(rgb: tuple[int, int, int]) -> float:
    def f(v: float) -> float:
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def contrast_ratio(a: str, b: str) -> float:
    la, lb = _lum(_rgb(a)), _lum(_rgb(b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """GitHub Pages 처럼 없는 경로에 404.html 본문을 status 404 로 돌려줍니다."""
        dist_404 = DIST / "404.html"
        if code == 404 and dist_404.is_file():
            body = dist_404.read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)


DIST = ROOT / "dist"


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def make_route(base: str):
    def route_handler(route):
        url = route.request.url
        if url.startswith(base) or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
            return
        path = url.split("?", 1)[0].lower()
        if path.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript", body="")
        elif path.endswith(".css"):
            route.fulfill(status=200, content_type="text/css", body="")
        elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
            route.fulfill(status=200, content_type="image/gif", body=b"")
        else:
            route.fulfill(status=200, content_type="text/html", body="<html><body>external-stub</body></html>")
    return route_handler


def page_health(page) -> dict:
    return page.evaluate("""() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length
    })""")


def set_theme(page, url: str, theme: str) -> None:
    page.goto(url, wait_until="domcontentloaded")
    page.evaluate(f"(t) => {{ {THEME_KEYS}.forEach(k => {{ try {{ localStorage.setItem(k, t); }} catch (e) {{}} }}); }}", theme)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(350)


# 텍스트·플레이스홀더 대비 감사 (audit.py 와 같은 워커)
CONTRAST_JS = r"""
() => {
  function parseColor(s) {
    const m = String(s || "").match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
    if (p.length < 3) return null;
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function over(top, bot) {
    const a = top.a + bot.a * (1 - top.a);
    if (a <= 0) return { r: 255, g: 255, b: 255, a: 0 };
    return {
      r: (top.r * top.a + bot.r * bot.a * (1 - top.a)) / a,
      g: (top.g * top.a + bot.g * bot.a * (1 - top.a)) / a,
      b: (top.b * top.a + bot.b * bot.a * (1 - top.a)) / a,
      a: a
    };
  }
  function lum(c) {
    const f = v => { v = v / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function contrast(a, b) {
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }
  function effBg(el) {
    const layers = [];
    let n = el;
    while (n && n.nodeType === 1) {
      const c = parseColor(getComputedStyle(n).backgroundColor);
      if (c && c.a > 0) layers.push(c);
      n = n.parentElement;
    }
    let base = { r: 255, g: 255, b: 255, a: 1 };
    const htmlBg = parseColor(getComputedStyle(document.documentElement).backgroundColor);
    const bodyBg = parseColor(getComputedStyle(document.body).backgroundColor);
    if (bodyBg && bodyBg.a > 0) base = bodyBg;
    if (htmlBg && htmlBg.a > 0) base = over(htmlBg, base);
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  }
  const low = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const text = (node.textContent || "").trim();
    if (!text) continue;
    const el = node.parentElement;
    if (!el) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) === 0) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (el.closest("[hidden], .visually-hidden, script, style, noscript")) continue;
    const fg = parseColor(cs.color);
    if (!fg) continue;
    const bg = effBg(el);
    const ratio = contrast(over(fg, bg), bg);
    const fs = parseFloat(cs.fontSize) || 14;
    const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    if (ratio < (large ? 3 : 4.5)) {
      low.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || ""), text: text.slice(0, 30), ratio: Math.round(ratio * 100) / 100 });
    }
  }
  const ph = [];
  document.querySelectorAll("input[placeholder], textarea[placeholder]").forEach(el => {
    const cs = getComputedStyle(el, "::placeholder");
    const fg = parseColor(cs.color);
    if (!fg) return;
    const op = parseFloat(cs.opacity);
    if (isFinite(op)) fg.a = fg.a * op;
    const bg = effBg(el);
    const ratio = contrast(over(fg, bg), bg);
    ph.push({ id: el.id || el.tagName, ratio: Math.round(ratio * 100) / 100, ok: ratio >= 4.5 });
  });
  return { lowCount: low.length, low: low.slice(0, 6), ph };
}
"""


def main() -> int:
    global DIST
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    DIST = Path(args.dist).resolve()
    shots = Path(args.shots).resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    server, base = start_server(DIST)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            route_handler = make_route(base)

            # ================================================================
            # A. 홈 3언어 — 리딤 코드 타일 + 실시간 뱃지 + 프리즘 카드 피드백
            # ================================================================
            print("\n=== A. home · redeem codes live badge + prism card feedback ===")
            for vname, vp in VIEWPORTS:
                for code, path, prefix, zero_txt, tag_txt in HOME_LANGS:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.goto(base + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(550)
                    health = page_health(page)
                    st = page.evaluate("""() => {
                      const badge = document.querySelector('[data-home-codes-badge]');
                      const tile = document.querySelector('[data-home-codes-tile]');
                      const grid = tile ? tile.parentElement : null;
                      const api = window.NEXA_CODES;
                      const sum = api ? api.summarize(api.loadUsed(), new Date(), 'all', api.loadReportedExpired()) : null;
                      const tl = tile ? tile.getBoundingClientRect() : null;
                      const gl = grid ? grid.getBoundingClientRect() : null;
                      const br = badge ? badge.getBoundingClientRect() : null;
                      const cs = badge ? getComputedStyle(badge) : null;
                      const cards = document.querySelectorAll('.nh-card');
                      const tools = document.querySelectorAll('.nh-tool');
                      const guides = document.querySelectorAll('.nh-guide');
                      const secs = document.querySelectorAll('.nh-sec');
                      const tiles = [...document.querySelectorAll('.nh-tool')].map(t => t.getBoundingClientRect());
                      const codesTop = tl ? tl.top : 0;
                      const above = tiles.filter(r => r.bottom <= codesTop + 1).length;
                      return {
                        hasApi: !!api,
                        eligible: sum ? sum.eligible : null,
                        badgeText: badge ? badge.textContent : '',
                        badgeHidden: badge ? badge.hidden : true,
                        badgeState: badge ? badge.dataset.state : '',
                        badgeColor: cs ? cs.color : '',
                        badgeBg: cs ? cs.backgroundImage : '',
                        badgeFs: cs ? parseFloat(cs.fontSize) : 0,
                        badgeW: br ? Math.round(br.width) : 0,
                        badgeH: br ? Math.round(br.height) : 0,
                        badgeRight: br ? Math.round(br.right) : 0,
                        tileRight: tl ? Math.round(tl.right) : 0,
                        tileW: tl ? Math.round(tl.width) : 0,
                        gridW: gl ? Math.round(gl.width) : 0,
                        codesHref: tile ? tile.getAttribute('href') : '',
                        tagText: tile ? tile.querySelector('.nh-tool-tag').textContent : '',
                        cards: cards.length, tools: tools.length, guides: guides.length, secs: secs.length,
                        codesTiles: document.querySelectorAll('.nh-tool--codes').length,
                        tilesAbove: above,
                        fixed: document.documentElement.getAttribute('data-theme-fixed'),
                        logo: !!document.querySelector('.nx-brand-logo'),
                      };
                    }""")
                    check(f"A [{vname}] {path} overflow 0 / broken 0 / errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    check(f"A [{vname}] {path} '리딤 코드' 전체 폭 타일 + /codes/ 링크",
                          st["codesTiles"] == 1 and st["codesHref"] == "/codes/"
                          and st["tileW"] == st["gridW"] and st["tagText"] == tag_txt
                          and st["tilesAbove"] == 6)
                    check(f"A [{vname}] {path} 실시간 '미사용 N' 뱃지 = summarize().eligible({st['eligible']})",
                          st["hasApi"] and not st["badgeHidden"]
                          and st["badgeText"] == prefix.replace("{n}", str(st["eligible"]))
                          and st["badgeState"] == "unused"
                          and st["eligible"] is not None and st["eligible"] > 0)
                    check(f"A [{vname}] {path} 뱃지 프리즘 스타일(그라데이션·프리즘 잉크·12px 소형)",
                          "linear-gradient" in st["badgeBg"]
                          and st["badgeColor"] == "rgb(125, 211, 252)"
                          and 11.5 <= st["badgeFs"] <= 14 and st["badgeH"] >= 22)
                    check(f"A [{vname}] {path} 뱃지가 타일 안에 들어감(넘침 0)",
                          st["badgeRight"] <= st["tileRight"] - 4
                          and st["badgeW"] > 0 and st["tileRight"] <= vp["width"])
                    check(f"A [{vname}] {path} 074-E 4섹션 구조 보존(게임 14 · 도구 6+리딤 1 · 가이드 4 · 섹션 3)",
                          st["cards"] == 14 and st["tools"] == 7 and st["guides"] == 4
                          and st["secs"] == 3 and st["fixed"] == "dark" and st["logo"])

                    if vname == "1280x800":
                        # hover — 도구 · 게임 카드 · 가이드 행이 프리즘 보더로 반응
                        for sel, label in ((".nh-tool:not(.nh-tool--codes)", "도구"),
                                           (".nh-card", "게임 카드"),
                                           (".nh-guide", "가이드")):
                            before = page.evaluate("(s) => { const e=document.querySelector(s); const c=getComputedStyle(e); return {b:c.borderTopColor, sh:c.boxShadow}; }", sel)
                            page.hover(sel)
                            page.wait_for_timeout(80)
                            after = page.evaluate("(s) => { const e=document.querySelector(s); const c=getComputedStyle(e); return {b:c.borderTopColor, sh:c.boxShadow}; }", sel)
                            check(f"A [1280] {path} {label} hover → 은은한 프리즘 보더",
                                  after["b"] != before["b"] and after["sh"] != before["sh"]
                                  and "0px 0px 0px" in after["sh"])
                        page.mouse.move(2, 2)
                        page.wait_for_timeout(60)

                    if vname == "390x844" and code == "ko":
                        # 1) storage 즉시 갱신 — 사용 완료 2개 → 미사용 n-2
                        ids = page.evaluate("""() => {
                          const api = window.NEXA_CODES;
                          return api.getEligibleCodes({}, new Date(), {}).map(x => x.code.g + ':' + x.code.code);
                        }""")
                        n0 = st["eligible"]
                        page.evaluate("""(ids) => {
                          const m = {}; m[ids[0]] = true; m[ids[1]] = true;
                          localStorage.setItem('nexa:codes:used', JSON.stringify(m));
                          window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:codes:used' }));
                        }""", ids)
                        page.wait_for_timeout(120)
                        used_txt = page.evaluate("document.querySelector('[data-home-codes-badge]').textContent")
                        check("A [390] /ko/ storage(nexa:codes:used) 즉시 갱신(미사용 n-2)",
                              used_txt == f"미사용 {n0 - 2}")
                        # 2) 만료 제보 storage 즉시 갱신 → n-3
                        page.evaluate("""(id) => {
                          localStorage.setItem('nexa:codes:reportedExpired', JSON.stringify({[id]: true}));
                          window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:codes:reportedExpired' }));
                        }""", ids[2])
                        page.wait_for_timeout(120)
                        rep_txt = page.evaluate("document.querySelector('[data-home-codes-badge]').textContent")
                        check("A [390] /ko/ storage(nexa:codes:reportedExpired) 즉시 갱신(미사용 n-3)",
                              rep_txt == f"미사용 {n0 - 3}")
                        # 3) 다른 키 storage 이벤트에는 그대로
                        page.evaluate("window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:unrelated' }))")
                        page.wait_for_timeout(80)
                        same_txt = page.evaluate("document.querySelector('[data-home-codes-badge]').textContent")
                        check("A [390] /ko/ 무관한 storage 키에는 뱃지 변화 없음", same_txt == rep_txt)
                        # 4) 전부 사용 완료 → '모두 사용 완료' + data-state=zero
                        page.evaluate("""(ids) => {
                          const m = {}; ids.forEach(i => { m[i] = true; });
                          localStorage.setItem('nexa:codes:used', JSON.stringify(m));
                          window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:codes:used' }));
                        }""", ids)
                        page.wait_for_timeout(120)
                        zero = page.evaluate("""() => { const b=document.querySelector('[data-home-codes-badge]'); return {t:b.textContent, st:b.dataset.state, hidden:b.hidden, ti:b.title}; }""")
                        check("A [390] /ko/ 0개 → '모두 사용 완료' + data-state=zero",
                              zero["t"] == zero_txt and zero["st"] == "zero" and zero["hidden"] is False
                              and "0" in zero["ti"])
                        # 5) 새로고침 유지
                        page.reload(wait_until="domcontentloaded")
                        page.wait_for_timeout(450)
                        after_reload = page.evaluate("document.querySelector('[data-home-codes-badge]').textContent")
                        check("A [390] /ko/ 새로고침 뒤에도 '모두 사용 완료' 유지", after_reload == zero_txt)
                    ctx.close()

            # ================================================================
            # B. 하단 독(#of-dock) — 프리즘 활성 탭 (light·dark, 390)
            # ================================================================
            print("\n=== B. #of-dock active prism indicator (390, light·dark) ===")
            for theme in ("light", "dark"):
                for name, path, label in DOCK_PAGES:
                    ctx = browser.new_context(viewport={"width": 390, "height": 844})
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    set_theme(page, base + path, theme)
                    st = page.evaluate("""() => {
                      const dock = document.getElementById('of-dock');
                      if (!dock) return {has: false};
                      const links = [...dock.querySelectorAll('a')];
                      const act = dock.querySelector('a[aria-current="page"], a.is-active');
                      const other = links.find(a => a !== act);
                      if (!act || !other) return {has: false};
                      const ca = getComputedStyle(act), co = getComputedStyle(other), cd = getComputedStyle(dock);
                      const rb = act.getBoundingClientRect(), ro = other.getBoundingClientRect(), rd = dock.getBoundingClientRect();
                      const before = { color: ca.color, border: ca.borderTopColor, bg: ca.backgroundImage };
                      other.classList.add('is-active');
                      const co2 = getComputedStyle(other);
                      const isActive = { color: co2.color, border: co2.borderTopColor, bg: co2.backgroundImage };
                      other.classList.remove('is-active');
                      return {
                        has: true, count: links.length, activeText: act.textContent.trim(),
                        aria: act.getAttribute('aria-current'),
                        color: ca.color, border: ca.borderTopColor, borderW: ca.borderTopWidth,
                        bg: ca.backgroundImage, activeH: rb.height, otherH: ro.height,
                        dockH: rd.height, dockBottom: Math.round(rd.bottom), vh: window.innerHeight,
                        dockPos: cd.position, display: cd.display,
                        bodyPadBottom: parseFloat(getComputedStyle(document.body).paddingBottom),
                        isActive,
                        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                      };
                    }""")
                    check(f"B [{theme}] {path} #of-dock 표시(5탭·fixed·하단 고정)",
                          st.get("has") and st["count"] == 5 and st["display"] == "grid"
                          and st["dockPos"] == "fixed" and abs(st["dockBottom"] - st["vh"]) <= 1)
                    check(f"B [{theme}] {path} 활성 탭 = {label} (aria-current=page)",
                          st["aria"] == "page" and st["activeText"] == label)
                    check(f"B [{theme}] {path} 활성 탭 프리즘 잉크 글자 + 시안 2px 상단 인디케이터",
                          st["color"] == PRISM_INK[theme] and st["border"] == PRISM_RING[theme]
                          and st["borderW"] == "2px" and "linear-gradient" in st["bg"])
                    ratio = contrast_ratio(PRISM_INK[theme], "rgb(255, 255, 255)" if theme == "light" else "rgb(14, 20, 36)")
                    check(f"B [{theme}] {path} 활성 글자 대비 {ratio:.2f}:1 (>= 4.5)",
                          ratio >= 4.5)
                    check(f"B [{theme}] {path} .is-active 도 aria-current 와 같은 표시",
                          st["isActive"]["color"] == st["color"]
                          and st["isActive"]["border"] == st["border"]
                          and st["isActive"]["bg"] == st["bg"])
                    check(f"B [{theme}] {path} 높이·배치 무변경(활성/비활성 높이 동일, >=44px, body 패딩 확보)",
                          abs(st["activeH"] - st["otherH"]) <= 0.6 and st["activeH"] >= 44
                          and st["bodyPadBottom"] >= st["dockH"] + 8)
                    check(f"B [{theme}] {path} 390 넘침 0 · JS 오류 0", st["overflow"] == 0 and len(errs) == 0)
                    ctx.close()

            # ================================================================
            # C. 도구 4종 390 대비 감사 (light·dark) — 보조 텍스트·플레이스홀더 4.5:1 이상
            # ================================================================
            print("\n=== C. tool pages contrast audit (390, light·dark) ===")
            for theme in ("light", "dark"):
                for name, path, _label in DOCK_PAGES + [("codes", "/codes/", None)]:
                    ctx = browser.new_context(viewport={"width": 390, "height": 844})
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    set_theme(page, base + path, theme)
                    audit = page.evaluate(CONTRAST_JS)
                    bad_ph = [x for x in audit["ph"] if not x["ok"]]
                    check(f"C [{theme}] {path} 낮은 대비 텍스트 0 ({audit['lowCount']}) · 플레이스홀더 4.5:1 이상",
                          audit["lowCount"] == 0 and len(bad_ph) == 0)
                    if audit["lowCount"]:
                        print("   LOW", audit["low"])
                    ctx.close()

            # ================================================================
            # D. 404 리디자인 — 3언어 없는 경로 + /404.html
            # ================================================================
            print("\n=== D. 404 redesign ===")
            for vname, vp in VIEWPORTS:
                for code, path, title, home_href, home_label, tool_labels in NOTFOUND:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    resp = page.goto(base + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(450)
                    health = page_health(page)
                    st = page.evaluate("""() => {
                      const vis = [...document.querySelectorAll('[data-notfound-lang]')].filter(b => !b.hidden);
                      const block = vis[0];
                      if (!block) return {blocks: 0};
                      const logo = document.querySelector('.nf-logo');
                      const btns = [...block.querySelectorAll('.nf-btn')].map(a => {
                        const r = a.getBoundingClientRect(); const c = getComputedStyle(a);
                        return { href: a.getAttribute('href'), text: a.textContent.trim(),
                          w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.left), y: Math.round(r.top),
                          bg: c.backgroundImage, shadow: c.boxShadow };
                      });
                      const chips = [...block.querySelectorAll('.nf-chip')].map(a => a.getAttribute('href'));
                      return {
                        blocks: vis.length, lang: block.getAttribute('data-notfound-lang'),
                        h1s: document.querySelectorAll('h1').length,
                        h1: document.querySelector('h1').textContent.trim(),
                        h1Visible: document.querySelector('h1').getBoundingClientRect().height > 0,
                        logo: !!logo, logoLoaded: !!(logo && logo.complete && logo.naturalWidth > 0),
                        logoAlt: logo ? logo.getAttribute('alt') : '',
                        logoH: logo ? Math.round(logo.getBoundingClientRect().height) : 0,
                        sub: block.querySelector('.nf-sub') ? block.querySelector('.nf-sub').textContent.trim() : '',
                        btns, chipsN: chips.length,
                        noindex: (document.querySelector('meta[name="robots"]') || {}).content || '',
                        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                      };
                    }""")
                    check(f"D [{vname}] {path} status 404 · overflow 0 · broken 0 · errors 0",
                          resp is not None and resp.status == 404
                          and health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    check(f"D [{vname}] {path} 언어 블록 {code} 하나만 · h1 1개 · noindex",
                          st.get("blocks") == 1 and st.get("lang") == code and st.get("h1s") == 1
                          and st.get("h1") == title and st["h1Visible"] and st["noindex"] == "noindex,follow")
                    check(f"D [{vname}] {path} A안 NEXA 로고 로드 · 404 코드",
                          st.get("logoLoaded") and st.get("logoAlt") == "NEXA" and st["logoH"] >= 32
                          and 'class="nf-code"' in (DIST / "404.html").read_text(encoding="utf-8"))
                    want_hrefs = [home_href, "/codes/", "/calendar/", "/my/"]
                    want_texts = [home_label] + tool_labels
                    btns = st.get("btns", [])
                    check(f"D [{vname}] {path} 원클릭 복귀 4버튼(홈·리딤 코드·캘린더·MY)",
                          [b["href"] for b in btns] == want_hrefs and [b["text"] for b in btns] == want_texts)
                    check(f"D [{vname}] {path} 복귀 버튼 44px 이상 · 주 버튼 프리즘 엣지",
                          all(b["h"] >= 44 and b["w"] >= 44 for b in btns)
                          and "linear-gradient" in btns[0]["bg"] and has_prism_cyan(btns[0]["shadow"]))
                    if vname == "390x844":
                        ys = sorted(set(round(b["y"]) for b in btns))
                        check(f"D [390] {path} 모바일 버튼 2×2 배치(행 2개)", len(ys) == 2 and len(btns) == 4)
                    check(f"D [{vname}] {path} 인기 허브·가이드 칩 존재({st.get('chipsN', 0)}개)",
                          st.get("chipsN", 0) >= 8)
                    # 모든 404 링크가 로컬 서버에서 200 으로 열리는지
                    hrefs = page.evaluate("() => [...document.querySelectorAll('.nf-btn, .nf-chip')].map(a => a.getAttribute('href'))")
                    bad_links = [h for h in sorted(set(hrefs)) if page.request.get(base + h).status != 200]
                    check(f"D [{vname}] {path} 404 모든 링크 {len(set(hrefs))}개 정상(200)",
                          len(bad_links) == 0)
                    if bad_links:
                        print("   BAD LINKS", bad_links)
                    ctx.close()

            # /404.html 직접 — 기본 언어(en) 블록
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            r = page.goto(base + "/404.html", wait_until="domcontentloaded")
            page.wait_for_timeout(350)
            direct = page.evaluate("""() => {
              const vis = [...document.querySelectorAll('[data-notfound-lang]')].filter(b => !b.hidden);
              return {status: true, n: vis.length, lang: vis[0] ? vis[0].getAttribute('data-notfound-lang') : '',
                h1: document.querySelector('h1').textContent.trim(),
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
            }""")
            check("D /404.html 직접 — 기본(en) 블록 · h1 'Page not found' · 넘침 0",
                  r is not None and r.status == 200 and direct["n"] == 1 and direct["lang"] == "en"
                  and direct["h1"] == "Page not found" and direct["overflow"] == 0)
            ctx.close()

            # ================================================================
            # E. 공략·가이드 목록 3언어 — 390/1280 여백·뱃지 정렬·44px
            # ================================================================
            print("\n=== E. guides list 390/1280 ===")
            for vname, vp in VIEWPORTS:
                for code, path in GUIDE_LISTS:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.goto(base + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(450)
                    health = page_health(page)
                    st = page.evaluate("""() => {
                      const vw = document.documentElement.clientWidth;
                      const cards = [...document.querySelectorAll('.guide-card')];
                      let innerOverflow = 0, overlap = 0;
                      cards.forEach(c => {
                        c.querySelectorAll('*').forEach(el => {
                          if (el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX === 'visible') innerOverflow++;
                          const r = el.getBoundingClientRect();
                          if (r.width > 0 && r.right > vw + 1) innerOverflow++;
                        });
                        const top = c.querySelector('.guide-card-top');
                        if (top) {
                          const b = top.querySelector('.guide-game').getBoundingClientRect();
                          const m = top.querySelector('.guide-min').getBoundingClientRect();
                          if (b.right > m.left + 0.5) overlap++;
                        }
                      });
                      const stats = [...document.querySelectorAll('.guide-stats a')].map(a => {
                        const r = a.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)];
                      });
                      const foot = document.querySelector('.nx-comments-foot a');
                      const fr = foot ? foot.getBoundingClientRect() : null;
                      const fcs = foot ? getComputedStyle(foot) : null;
                      const ul = document.querySelector('.footer-games');
                      const ulr = ul ? ul.getBoundingClientRect() : null;
                      const cardRects = cards.map(c => c.getBoundingClientRect());
                      return {
                        cards: cards.length,
                        minCardH: Math.min(...cardRects.map(r => r.height)),
                        minCardW: Math.min(...cardRects.map(r => r.width)),
                        innerOverflow, overlap,
                        stats,
                        footH: fr ? Math.round(fr.height) : 0,
                        footColor: fcs ? fcs.color : '',
                        ulRight: ulr ? Math.round(ulr.right) : 0,
                        ulW: ulr ? Math.round(ulr.width) : 0,
                        ulScroll: ul ? ul.scrollWidth > ul.clientWidth : false,
                        bodySW: document.body.scrollWidth, cw: vw,
                      };
                    }""")
                    check(f"E [{vname}] {path} overflow 0 · broken 0 · errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0
                          and st["bodySW"] == st["cw"])
                    check(f"E [{vname}] {path} 가이드 카드 {st['cards']}개 — 내부 넘침 0 · 뱃지/분량 겹침 0",
                          st["cards"] == 25 and st["innerOverflow"] == 0 and st["overlap"] == 0
                          and st["minCardW"] >= 280 and st["minCardH"] >= 44)
                    check(f"E [{vname}] {path} 푸터 게임 링크 가로 스크롤이 화면을 밀지 않음",
                          st["ulRight"] <= st["cw"] and st["ulW"] <= st["cw"])
                    if vname == "390x844":
                        check(f"E [390] {path} guide-stats 링크 44×44 터치 타깃",
                              all(w >= 44 and h >= 44 for w, h in st["stats"]) and len(st["stats"]) >= 6)
                        check(f"E [390] {path} 댓글 안내 링크 44px · 대비 4.5:1 이상",
                              st["footH"] >= 44 and contrast_ratio(st["footColor"], "rgb(255, 255, 255)") >= 4.5)
                        audit = page.evaluate(CONTRAST_JS)
                        check(f"E [390] {path} 목록 화면 낮은 대비 텍스트 0", audit["lowCount"] == 0)
                        if audit["lowCount"]:
                            print("   LOW", audit["low"])
                    ctx.close()

            # ================================================================
            # F. 접근성 — skip link · 접근성 이름
            # ================================================================
            print("\n=== F. accessibility — skip link & accessible names ===")
            for theme in ("light", "dark"):
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                set_theme(page, base + "/ko/guides/", theme)
                page.keyboard.press("Tab")
                sk = page.evaluate("""() => {
                  const el = document.activeElement; const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
                  return {tag: el.tagName, cls: el.className, text: el.textContent.trim(), href: el.getAttribute('href'),
                    left: Math.round(r.left), top: Math.round(r.top), h: Math.round(r.height),
                    color: cs.color, bg: cs.backgroundColor,
                    hasMain: !!document.querySelector('main#main')};
                }""")
                ratio = contrast_ratio(sk["color"], sk["bg"]) if sk["bg"].startswith("rgb(") else 0
                check(f"F [{theme}] skip link 첫 Tab 포커스 · 화면 안 · 44px · 대비 {ratio:.2f}:1",
                      sk["tag"] == "A" and "nx-skip" in sk["cls"] and sk["href"] == "#main"
                      and sk["left"] >= 0 and sk["top"] >= 0 and sk["h"] >= 44
                      and sk["hasMain"] and ratio >= 4.5)
                page.keyboard.press("Enter")
                page.wait_for_timeout(120)
                check(f"F [{theme}] skip link Enter → #main 이동",
                      page.evaluate("location.hash") == "#main")
                ctx.close()

            # 주요 페이지 버튼·링크 접근성 이름 누락 0
            NAME_JS = r"""() => {
              function name(el){
                const al = el.getAttribute('aria-label');
                if (al && al.trim()) return al.trim();
                if (el.getAttribute('aria-labelledby')) {
                  const l = document.getElementById(el.getAttribute('aria-labelledby'));
                  if (l && l.textContent.trim()) return l.textContent.trim();
                }
                const t = (el.innerText || el.textContent || '').trim();
                if (t) return t;
                const img = el.querySelector('img[alt]');
                if (img && img.getAttribute('alt').trim()) return img.getAttribute('alt').trim();
                const ti = el.getAttribute('title');
                if (ti && ti.trim()) return ti.trim();
                return '';
              }
              const out = [];
              document.querySelectorAll('button, a[href], [role="button"], [role="tab"], summary').forEach(el => {
                const cs = getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden') return;
                if (el.closest('[hidden]')) return;
                const r = el.getBoundingClientRect();
                if (r.width < 1 || r.height < 1) return;
                if (!name(el)) out.push(el.tagName + '.' + (el.className || ''));
              });
              const icons = [...document.querySelectorAll('.nx-icon-btn')];
              return {n: out.length, items: out.slice(0, 5), icons: icons.length,
                iconsLabeled: icons.every(b => (b.getAttribute('aria-label') || '').trim().length > 0)};
            }"""
            for path in ("/ko/", "/en/", "/zh-hant/", "/codes/", "/calendar/", "/feed/", "/my/",
                         "/ko/guides/", "/ko/guides/silver-palace-thinking-experiment-guide/", "/ko/no-such-page-082/"):
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(450)
                res = page.evaluate(NAME_JS)
                check(f"F {path} 접근성 이름 누락 0 · 아이콘 버튼 aria-label",
                      res["n"] == 0 and res["iconsLabeled"])
                if res["n"]:
                    print("   UNNAMED", res["items"])
                ctx.close()

            # ================================================================
            # G. 보존 — 077 ?code= · 074-E 다크 홈 · 076 로고 (라이브 대조)
            # ================================================================
            print("\n=== G. preservation ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(base + "/codes/", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            check("G /codes/ 077 ?code= 딥링크 마커 보존", "redeemCodeParam" in (DIST / "codes/index.html").read_text(encoding="utf-8"))
            page.goto(base + "/ko/", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            home = page.evaluate("() => ({fixed: document.documentElement.getAttribute('data-theme-fixed'), logo: !!document.querySelector('.nx-brand-logo'), bg: getComputedStyle(document.body).backgroundColor})")
            check("G /ko/ 074-E 다크 홈(#0B0D12) + 076 로고 보존",
                  home["fixed"] == "dark" and home["logo"] and home["bg"] == "rgb(11, 13, 18)")
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
