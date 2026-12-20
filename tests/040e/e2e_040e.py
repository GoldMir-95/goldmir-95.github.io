#!/usr/bin/env python3
"""040-E E2E — 실브라우저(Playwright Chromium) 390×844 · 1280×800, 다크/라이트 검증.

    python3 tests/040e/e2e_040e.py [--dist path] [--shots 폴더]
    python3 tests/040e/e2e_040e.py --dist /workspace/work/040e-before/dist   # 수정 전 미충족 재현

검증 범위
  calendar(2026-12-21 11:00 KST) — 날짜 그룹 헤더 sticky(110px) · 오늘/내일/이번 주 라벨 · 24시간 내 마감(p-code 14시간)
      색·배지 강조 · 지난 일정 접힘·흐림 · 필터 칩 굵기/테두리 구분 · 모바일 44px · 대비/타이포
  feed(2026-12-20 13:00 KST) — 카드 16장 아이콘·종류 배지·기준일 고정 열 정렬(아이콘 실제 로드) · 읽음/안 읽음 구분 ·
      빈 상태 ‘다음 업데이트 예정’ · 필터 칩 굵기/테두리 · 모바일 44px · 대비/타이포
  MY(2026-12-20 13:00 KST) — 즐겨찾기 카드 핵심 도구 바로가기(쿠폰·일정·허브 탭) · 이어보기(방문+최근 도구 병합) ·
      기록 없으면 숨김 · 선택 칩 굵기/테두리 · 모바일 44px · 대비/타이포
"""
from __future__ import annotations

import argparse
import datetime
import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = ROOT / "dist"
KST = datetime.timezone(datetime.timedelta(hours=9))
VIEWPORTS = [("mobile_390", {"width": 390, "height": 844}), ("desktop_1280", {"width": 1280, "height": 800})]
THEMES = ("dark", "light")
THEME_KEYS = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

FAKE_DATE_JS = """
(function () {
  var FIXED = __FIXED__;
  var RealDate = Date;
  function FakeDate(a, b, c, d, e, f, g) {
    if (!(this instanceof FakeDate)) return new RealDate(FIXED).toString();
    if (arguments.length === 0) return new RealDate(FIXED);
    if (arguments.length === 1) return new RealDate(a);
    var args = [a, b];
    for (var i = 2; i < arguments.length; i++) args.push(arguments[i]);
    return new (Function.prototype.bind.apply(RealDate, [null].concat(args)))();
  }
  FakeDate.prototype = RealDate.prototype;
  FakeDate.now = function () { return FIXED; };
  FakeDate.UTC = RealDate.UTC;
  FakeDate.parse = RealDate.parse;
  window.Date = FakeDate;
})();
"""


def kst_ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def overflow(pg: Page) -> int:
    return int(pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"))


CONTRAST_JS = r"""
(scopes) => {
  function parse(c){ const m = c.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p = m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
  function lum(c){ const f=v=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4)}; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function blend(fg,bg){ const a=fg.a; return {r:fg.r*a+bg.r*(1-a), g:fg.g*a+bg.g*(1-a), b:fg.b*a+bg.b*(1-a), a:1}; }
  function bgOf(el){
    let cur=el, layers=[];
    while(cur){ const s=getComputedStyle(cur); const c=parse(s.backgroundColor); if(c && c.a>0) layers.push(c); cur=cur.parentElement; }
    const bodyBg = parse(getComputedStyle(document.body).backgroundColor) || {r:255,g:255,b:255,a:1};
    let out = {r:255,g:255,b:255,a:1}; out = blend(bodyBg, out);
    for(let i=layers.length-1;i>=0;i--) out = blend(layers[i], out);
    return out;
  }
  function skipped(el){
    let cur = el;
    while (cur && cur !== document.body) {
      if (cur.classList && (cur.classList.contains('is-past') || cur.classList.contains('is-read'))) return true;
      if (cur.getAttribute && cur.getAttribute('aria-pressed') === 'false' && cur.classList && cur.classList.contains('gbtn')) return true;
      cur = cur.parentElement;
    }
    return false;
  }
  const out = [];
  for (const scope of scopes) {
    for (const root of document.querySelectorAll(scope)) {
      for (const el of root.querySelectorAll('*')) {
        if (!el.textContent || !el.textContent.trim()) continue;
        if (el.children.length > 0) continue;
        if (skipped(el)) continue;
        const s = getComputedStyle(el);
        if (s.visibility === 'hidden' || s.display === 'none') continue;
        const r = el.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) continue;
        if (parseFloat(s.opacity) < 0.05) continue;
        const fg = parse(s.color); if (!fg) continue;
        const fs = parseFloat(s.fontSize);
        const fw = parseInt(s.fontWeight, 10) || 400;
        if (fs >= 24 || (fs >= 18.66 && fw >= 700)) continue;
        const bg = bgOf(el);
        const f = blend(fg, bg);
        const L1 = lum(f), L2 = lum(bg);
        const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
        if (ratio < 4.5) out.push({cls: String(el.className || el.tagName), text: el.textContent.trim().slice(0, 18), ratio: Math.round(ratio * 100) / 100, fs: fs, color: s.color});
      }
    }
  }
  out.sort((a, b) => a.ratio - b.ratio);
  return out.slice(0, 12);
}
"""


CLIP_JS = r"""
(selectors) => {
  const out = [];
  for (const sel of selectors) {
    for (const el of document.querySelectorAll(sel)) {
      if (el.offsetParent === null) continue;
      const s = getComputedStyle(el);
      if (s.display === 'none' || s.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      const dx = el.scrollWidth - el.clientWidth;
      const dy = el.scrollHeight - el.clientHeight;
      const nowrap = s.whiteSpace === 'nowrap' || s.whiteSpace === 'pre';
      const clipsX = dx > 1 && (s.overflowX !== 'visible' || nowrap);
      const clipsY = dy > 1 && s.overflowY !== 'visible';
      if (clipsX || clipsY) {
        out.push({sel, cls: String(el.className || el.tagName), text: (el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 28), dx, dy,
                  overflowX: s.overflowX, overflowY: s.overflowY, nowrap});
      }
    }
  }
  return out;
}
"""

CAL_CLIP_SELECTORS = ['.day-head', '.day-head h3', '.day-rel', '.dday', '.ev-title', '.ev-note', '.ev-when b', '.ev-when span',
                      '.ttag--imminent', '.gbtn', '.gbtn small']
FEED_CLIP_SELECTORS = ['.fd-top', '.fd-ico', '.fd-g', '.fd-t', '.fd-base', '.fd-state', '.fd-read-tag', '.fd-title', '.fd-changes li',
                       '.fd-read-btn', '.fd-chip', '.fd-next-hint']
MY_CLIP_SELECTORS = ['.my-resume-link', '.my-resume-kind', '.my-resume-body b', '.my-resume-body small', '.my-game-name',
                     '.my-game-tool', '.my-chips', '.my-add', '.my-star', '.my-favgrid', '.nx-reset']


def new_context(browser: Browser, vp: dict, fixed_ms: int, theme: str | None, page_key: str | None, seed: dict | None = None):
    ctx = browser.new_context(viewport=vp, timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script(FAKE_DATE_JS.replace("__FIXED__", str(fixed_ms)))
    init = ["(function(){try{"]
    if theme and page_key:
        init.append("localStorage.setItem(%s, %s);" % (json.dumps(THEME_KEYS[page_key]), json.dumps(theme)))
    for k, v in (seed or {}).items():
        init.append("localStorage.setItem(%s, %s);" % (json.dumps(k), json.dumps(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))))
    init.append("}catch(e){}})();")
    ctx.add_init_script("\n".join(init))
    return ctx


def attach_errors(pg: Page, bucket: list) -> None:
    def on_console(m):
        if m.type != "error":
            return
        t = m.text
        if any(s in t for s in ("ERR_", "giscus", "adsbygoogle", "googledomains", "Failed to load resource", "doubleclick")):
            return
        bucket.append("console: " + t)
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))


def shot(pg: Page, shots: Path | None, name: str) -> None:
    if shots:
        pg.screenshot(path=str(shots / f"{name}.jpg"), type="jpeg", quality=65)


def run_viewport(browser: Browser, base: str, vp_name: str, vp: dict, shots: Path | None, facts: dict) -> tuple[list, list]:
    checks: list[str] = []
    problems: list[str] = []

    def ok(cond: bool, name: str, detail="") -> None:
        if cond:
            checks.append(name)
        else:
            problems.append(f"[{vp_name}] " + name + ((" — " + str(detail)) if detail != "" else ""))

    mobile = vp["width"] <= 400

    for theme in THEMES:
        tag = f"{vp_name}-{theme}"

        # ============================================================ CALENDAR
        ctx = new_context(browser, vp, kst_ms(2026, 12, 21, 11, 0), theme, "calendar")
        pg = ctx.new_page()
        errs: list[str] = []
        attach_errors(pg, errs)
        pg.goto(base + "/calendar/", wait_until="load")
        pg.wait_for_timeout(350)

        cal = pg.evaluate("""() => {
          const rect = e => { const r = e.getBoundingClientRect(); return {w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; };
          const head = document.querySelector('.day-head');
          const hs = head ? getComputedStyle(head) : null;
          const rels = Array.from(document.querySelectorAll('.day-head .day-rel')).map(e => ({r: e.getAttribute('data-rel'), t: e.textContent.trim()}));
          const imm = Array.from(document.querySelectorAll('#upcoming li.ev.is-imminent')).map(e => e.textContent.replace(/\\s+/g,' ').trim().slice(0, 90));
          const immBadge = document.querySelector('#upcoming .ttag--imminent');
          const wRow = Array.from(document.querySelectorAll('#upcoming li.ev')).find(li => li.textContent.includes('명조 4.0 「저물어 가는 고향'));
          const pRow = Array.from(document.querySelectorAll('#upcoming li.ev')).find(li => li.textContent.includes('SILVERPALACE1214'));
          const pastRow = document.querySelector('#past-list li.ev');
          const det = document.querySelector('details.nx-faq');
          const title = document.querySelector('.ev-title'), note = document.querySelector('.ev-note');
          const pressed = document.querySelector('.gbtn[aria-pressed="true"]');
          const pressedCss = pressed ? {fw: getComputedStyle(pressed).fontWeight, bc: getComputedStyle(pressed).borderColor, bs: getComputedStyle(pressed).boxShadow.slice(0, 44)} : null;
          const btnSizes = Array.from(document.querySelectorAll('.gbtn, a.mini-btn, .cal-fav-btn, .nx-tab, .nx-icon-btn, .nx-reset, summary')).filter(e => e.offsetParent !== null).map(e => ({cls: e.className || e.tagName, ...rect(e)}));
          return {
            position: hs ? hs.position : null, top: hs ? hs.top : null, stickyTop: head ? Math.round(head.getBoundingClientRect().top*10)/10 : null,
            scrollY: window.scrollY, rels, imm, immBadge: immBadge ? immBadge.textContent.trim() : null,
            immStyle: pRow ? {cls: pRow.className, shadow: getComputedStyle(pRow).boxShadow.slice(0, 50), border: getComputedStyle(pRow).borderColor} : null,
            wImminent: wRow ? wRow.classList.contains('is-imminent') : null,
            pastInUpcoming: document.querySelectorAll('#upcoming li.is-past').length,
            pastOpacity: pastRow ? getComputedStyle(pastRow).opacity : null, pastFilter: pastRow ? getComputedStyle(pastRow).filter : null,
            detailsOpen: det ? det.open : null, pastInDetails: !!det,
            pressedCss, titleFs: title ? parseFloat(getComputedStyle(title).fontSize) : null,
            noteFs: note ? parseFloat(getComputedStyle(note).fontSize) : null,
            noteRatio: note ? parseFloat(getComputedStyle(note).lineHeight) / parseFloat(getComputedStyle(note).fontSize) : null,
            bodyRatio: parseFloat(getComputedStyle(document.body).lineHeight) / parseFloat(getComputedStyle(document.body).fontSize),
            btnSizes
          };
        }""")
        # sticky: scroll so the first group's head passes the top bar
        sticky = pg.evaluate("""() => {
          const h = document.querySelector('.day-head');
          if (!h) return {top: null};
          const abs = h.getBoundingClientRect().top + window.scrollY;
          window.scrollTo(0, abs - 110 + 60);
          const top = h.getBoundingClientRect().top;
          return {top: Math.round(top * 10) / 10, scrollY: window.scrollY, pos: getComputedStyle(h).position};
        }""")
        pg.evaluate("window.scrollTo(0, 0)")
        low = pg.evaluate(CONTRAST_JS, ["#main", ".nx-rail", ".nx-tabbar"])
        cal_clip = pg.evaluate(CLIP_JS, CAL_CLIP_SELECTORS)
        cal_ratio = pg.evaluate("""() => {
          const el = document.querySelector('.ev-note'); if (!el) return null;
          const s = getComputedStyle(el); const m = s.color.match(/rgba?\\(([^)]+)\\)/); const p = m[1].split(',').map(Number);
          function l(c){const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);}
          const bg = [18,26,46]; // panel-2 dark fallback; for light theme computed from card
          const card = el.closest('.ev'); const bc = getComputedStyle(card).backgroundColor;
          const bm = bc.match(/rgba?\\(([^)]+)\\)/); const b = bm ? bm[1].split(',').map(Number).slice(0,3) : bg;
          const L1=l(p), L2=l(b); return Math.round(((Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05))*100)/100;
        }""")
        shot(pg, shots, f"cal-{tag}")

        ok(cal["position"] == "sticky" and cal["top"] == "110px", f"calendar {theme} 날짜 그룹 헤더 sticky·top 110px", cal["position"] + "/" + cal["top"])
        ok(abs(sticky["top"] - 110) <= 2, f"calendar {theme} 스크롤 후 헤더가 상단 110px에 고정", sticky)
        ok({"today", "tomorrow", "week"} <= {x["r"] for x in cal["rels"]}, f"calendar {theme} 오늘/내일/이번 주 라벨", cal["rels"][:6])
        ok(len(cal["imm"]) >= 1 and cal["immBadge"] == "마감 임박 · 14시간", f"calendar {theme} 24시간 내 마감 강조(p-code 14시간)", (len(cal["imm"]), cal["immBadge"]))
        ok(cal["immStyle"] and "inset" in cal["immStyle"]["shadow"], f"calendar {theme} 임박 일정 색 테두리·왼쪽 띠", cal["immStyle"])
        ok(cal["wImminent"] is False, f"calendar {theme} 25시간 뒤 일정은 임박 아님")
        ok(cal["pastInUpcoming"] == 0 and cal["pastInDetails"] and cal["detailsOpen"] is False, f"calendar {theme} 지난 일정은 접힌 details로 분리", (cal["pastInUpcoming"], cal["detailsOpen"]))
        ok(cal["pastOpacity"] is not None and float(cal["pastOpacity"]) <= 0.6, f"calendar {theme} 지난 일정 흐림(opacity≤0.6)", cal["pastOpacity"])
        ok(cal["pressedCss"] and cal["pressedCss"]["fw"] == "800" and "inset" in cal["pressedCss"]["bs"],
           f"calendar {theme} 필터 칩 선택: 굵기 800 + 테두리 링", cal["pressedCss"])
        ok(cal["titleFs"] is not None and cal["titleFs"] >= 13.5, f"calendar {theme} 일정 제목 13.5px 이상", cal["titleFs"])
        ok(cal["noteFs"] is not None and cal["noteFs"] >= 12 and cal["noteRatio"] >= 1.6, f"calendar {theme} 일정 메모 12px·줄간격 1.6 이상", (cal["noteFs"], round(cal["noteRatio"] or 0, 2)))
        ok(cal["bodyRatio"] >= 1.5, f"calendar {theme} 본문 줄간격 1.5 이상", round(cal["bodyRatio"], 2))
        ok(not low, f"calendar {theme} 본문 대비 4.5:1 이상", low[:3])
        ok(not cal_clip, f"calendar {theme} 040-E 요소 잘림 없음", cal_clip[:4])
        ok(overflow(pg) == 0, f"calendar {theme} 가로 넘침 0px", overflow(pg))
        ok(not errs, f"calendar {theme} 콘솔·페이지 오류 0", errs[:2])
        facts[f"cal-{tag}"] = {"stickyTop": sticky["top"], "evNoteContrast": cal_ratio, "titleFs": cal["titleFs"], "noteFs": cal["noteFs"], "noteRatio": round(cal["noteRatio"] or 0, 2),
                               "lowContrast": low[:3], "clipped": cal_clip[:3], "imminent": cal["immBadge"], "relLabels": [x["t"] for x in cal["rels"]][:4]}

        # 필터 칩을 꺼서 비선택 상태와 비교 (굵기·테두리)
        toggled = pg.evaluate("""() => {
          const btn = document.querySelector('.gbtn[data-g="genshin"]');
          if (!btn) return null;
          btn.click();
          const off = document.querySelector('.gbtn[data-g="genshin"]');
          const res = off ? {pressed: off.getAttribute('aria-pressed'), fw: getComputedStyle(off).fontWeight, bc: getComputedStyle(off).borderColor, bs: getComputedStyle(off).boxShadow} : null;
          if (off) off.click();
          return res;
        }""")
        ok(bool(toggled) and toggled["pressed"] == "false" and toggled["fw"] == "600" and cal["pressedCss"] and cal["pressedCss"]["bc"] != toggled["bc"],
           f"calendar {theme} 비선택 칩과 굵기(600 vs 800)·테두리 색 구분", toggled)

        if mobile:
            bad = [b for b in cal["btnSizes"] if b["h"] < 44]
            ok(not bad, f"calendar {theme} 모바일 390 터치 영역 44px 이상(버튼·칩·액션 링크)", bad[:4])
            facts[f"cal-mobile-{theme}"] = {"minBtnHeight": min([b["h"] for b in cal["btnSizes"]] or [0]), "count": len(cal["btnSizes"])}
            pg.evaluate("document.getElementById('tab-month').click()")
            pg.wait_for_timeout(120)
            month = pg.evaluate("""() => Array.from(document.querySelectorAll('.nav-btn, .cal-cell')).filter(e => e.offsetParent !== null).map(e => { const r = e.getBoundingClientRect(); return {cls: e.className, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; })""")
            shot(pg, shots, f"cal-month-{tag}")
            badm = [b for b in month if b["h"] < 44 or b["w"] < 44]
            ok(not badm, f"calendar {theme} 모바일 월간 달력 버튼·칸 44px 이상", badm[:3])
        ctx.close()

        # ============================================================ FEED
        read_seed = {"nexa:feed:read:v1": {"arc-2100": 1700000000000}}
        ctx = new_context(browser, vp, kst_ms(2026, 12, 20, 13, 0), theme, "feed", read_seed)
        pg = ctx.new_page()
        errs = []
        attach_errors(pg, errs)
        pg.goto(base + "/feed/", wait_until="load")
        pg.wait_for_timeout(400)
        # lazy 아이콘까지 모두 로드되도록 카드를 차례로 화면에 넣었다가 맨 위로 돌아온다.
        total_h = int(pg.evaluate("document.body.scrollHeight"))
        for y in range(0, total_h + 1, 480):
            pg.evaluate(f"window.scrollTo(0, {y})")
            pg.wait_for_timeout(90)
        pg.wait_for_timeout(300)
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        feed = pg.evaluate("""() => {
          const cards = Array.from(document.querySelectorAll('#feed-groups article.fd'));
          const rect = e => { const r = e.getBoundingClientRect(); return {x: Math.round(r.left*10)/10, w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; };
          const cells = cards.slice(0, 8).map(c => {
            const q = s => c.querySelector(s);
            const ico = q('.fd-ico'), img = ico ? ico.querySelector('img') : null;
            const g = q('.fd-g'), t = q('.fd-t'), b = q('.fd-base'), st = q('.fd-state');
            return {id: c.getAttribute('data-id'),
              ico: ico ? rect(ico) : null, g: g ? rect(g) : null, t: t ? rect(t) : null, base: b ? rect(b) : null, state: st ? rect(st) : null,
              imgLoaded: !!(img && img.complete && img.naturalWidth > 0), imgSrc: img ? img.getAttribute('src') : null,
              baseText: b ? b.textContent.trim() : null, typeText: t ? t.textContent.trim() : null};
          });
          const read = cards.find(c => c.classList.contains('is-read'));
          const unread = cards.find(c => !c.classList.contains('is-read'));
          const cs = e => e ? getComputedStyle(e) : null;
          const rs = cs(read), us = cs(unread);
          const pressed = document.querySelector('.fd-chip[aria-pressed="true"]');
          const unpressed = document.querySelector('.fd-chip[aria-pressed="false"]');
          const sizes = Array.from(document.querySelectorAll('.fd-chip, .fd-fav, .fd-search input, .fd-read-btn, .nx-tab, .nx-icon-btn, .nx-reset'))
            .filter(e => e.offsetParent !== null).map(e => { const r = e.getBoundingClientRect(); return {cls: String(e.className), w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; });
          const title = cards[0] && cards[0].querySelector('.fd-title');
          const line = cards[0] && cards[0].querySelector('.fd-changes li');
          const icons = cards.map(c => { const img = c.querySelector('.fd-ico img'); return {id: c.getAttribute('data-id'), loaded: !!(img && img.complete && img.naturalWidth > 0), src: img ? img.getAttribute('src') : null}; });
          return {
            count: cards.length, cells, icons,
            read: read ? {opacity: parseFloat(rs.opacity), filter: rs.filter, borderStyle: rs.borderStyle, borderLeft: rs.borderLeftColor, bg: rs.backgroundColor,
                          titleColor: cs(read.querySelector('.fd-title')).color, tag: !!read.querySelector('.fd-read-tag'), lineColor: cs(read.querySelector('.fd-changes li')).color} : null,
            unread: unread ? {opacity: parseFloat(us.opacity), filter: us.filter, borderStyle: us.borderStyle, borderLeft: us.borderLeftColor, bg: us.backgroundColor,
                              titleColor: cs(unread.querySelector('.fd-title')).color, dot: cs(unread.querySelector('.fd-title')).getPropertyValue('content'), dotContent: window.getComputedStyle(unread.querySelector('.fd-title'), '::before').content} : null,
            pressed: pressed ? {fw: cs(pressed).fontWeight, bc: cs(pressed).borderColor, bs: cs(pressed).boxShadow.slice(0, 44)} : null,
            unpressed: unpressed ? {fw: cs(unpressed).fontWeight, bc: cs(unpressed).borderColor, bs: cs(unpressed).boxShadow.slice(0, 44)} : null,
            sizes, titleFs: title ? parseFloat(cs(title).fontSize) : null,
            lineFs: line ? parseFloat(cs(line).fontSize) : null, lineRatio: line ? parseFloat(cs(line).lineHeight) / parseFloat(cs(line).fontSize) : null
          };
        }""")
        low = pg.evaluate(CONTRAST_JS, ["#main", ".nx-rail", ".nx-tabbar"])
        feed_clip = pg.evaluate(CLIP_JS, FEED_CLIP_SELECTORS)
        shot(pg, shots, f"feed-{tag}")

        ok(feed["count"] == 16, f"feed {theme} 카드 16장", feed["count"])
        icons_ok = sum(1 for c in feed["icons"] if c["loaded"] and "/assets/img/games/" in (c["src"] or ""))
        ok(icons_ok == len(feed["icons"]) and len(feed["icons"]) == 16, f"feed {theme} 모든 카드에 게임 아이콘 실제 로드", f"{icons_ok}/{len(feed['icons'])}")
        ok(all(c["typeText"] in ("패치", "출시", "밸런스", "이벤트") for c in feed["cells"]) and all(c["baseText"] and c["baseText"].startswith("기준 ") for c in feed["cells"]),
           f"feed {theme} 모든 카드에 종류 배지·기준일 배지", feed["cells"][0]["typeText"] + " / " + str(feed["cells"][0]["baseText"]))
        def uniq(key):
            vals = sorted({round(c[key]["x"]) for c in feed["cells"] if c[key]})
            return len(vals) <= 1
        ok(uniq("ico") and uniq("g") and uniq("t") and uniq("base"), f"feed {theme} 아이콘·게임·종류·기준일이 카드마다 같은 위치", {k: sorted({round(c[k]["x"]) for c in feed["cells"] if c[k]}) for k in ("ico", "g", "t", "base")})
        st_right = sorted({round(c["state"]["x"] + c["state"]["w"]) for c in feed["cells"] if c["state"]})
        ok(len(st_right) <= 1, f"feed {theme} 상태 텍스트 오른쪽 정렬 일관", st_right)
        ok(feed["read"] and feed["unread"] and feed["read"]["opacity"] < feed["unread"]["opacity"] and feed["read"]["borderStyle"].startswith("dashed")
           and feed["read"]["filter"] != "none" and feed["read"]["tag"] and feed["unread"]["borderStyle"] == "solid"
           and feed["read"]["bg"] != feed["unread"]["bg"] and (feed["unread"]["dotContent"] or "none") != "none",
           f"feed {theme} 읽음/안 읽음 시각 구분 강화(흐림·채도·점선·배경·제목 앞 점)", {"read": feed["read"], "unread": feed["unread"]})
        ok(feed["pressed"] and feed["unpressed"] and feed["pressed"]["fw"] == "800" and feed["unpressed"]["fw"] == "600"
           and "inset" in feed["pressed"]["bs"] and feed["pressed"]["bc"] != feed["unpressed"]["bc"],
           f"feed {theme} 필터 칩 선택: 굵기 800 vs 600 + 테두리 링", {"p": feed["pressed"], "u": feed["unpressed"]})
        ok(feed["titleFs"] and feed["titleFs"] >= 15, f"feed {theme} 카드 제목 15px", feed["titleFs"])
        ok(feed["lineFs"] and feed["lineFs"] >= 13 and feed["lineRatio"] >= 1.6, f"feed {theme} 변경 줄 13px·줄간격 1.6 이상", (feed["lineFs"], round(feed["lineRatio"] or 0, 2)))
        ok(not low, f"feed {theme} 본문 대비 4.5:1 이상", low[:3])
        ok(not feed_clip, f"feed {theme} 040-E 요소 잘림 없음", feed_clip[:4])
        ok(overflow(pg) == 0, f"feed {theme} 가로 넘침 0px", overflow(pg))
        ok(not errs, f"feed {theme} 콘솔·페이지 오류 0", errs[:2])
        facts[f"feed-{tag}"] = {"iconsLoaded": f"{icons_ok}/{len(feed['icons'])}", "readOpacity": feed["read"]["opacity"] if feed["read"] else None,
                                "readBorder": feed["read"]["borderStyle"] if feed["read"] else None, "unreadLeft": feed["unread"]["borderLeft"] if feed["unread"] else None,
                                "titleFs": feed["titleFs"], "lineFs": feed["lineFs"], "chipFont": (feed["pressed"]["fw"], feed["unpressed"]["fw"]), "lowContrast": low[:3], "clipped": feed_clip[:3]}

        # 빈 상태 — 다음 업데이트 예정
        pg.evaluate("window.__NEXAFEED__.setQuery('zzzzzz')")
        pg.wait_for_timeout(120)
        empty = pg.evaluate("""() => {
          const e = document.querySelector('#feed-empty'), n = document.querySelector('#feed-next-hint');
          const sizes = Array.from(document.querySelectorAll('#feed-empty .fd-empty-actions button, #feed-empty .fd-empty-actions a, #feed-quiet-toggle'))
            .filter(x => x && x.offsetParent !== null).map(x => { const r = x.getBoundingClientRect(); return {cls: String(x.className || x.tagName), w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; });
          const nu = e ? e.querySelector('[data-next-update]') : null;
          return {hidden: e ? e.hidden : null, text: e ? e.textContent.replace(/\\s+/g, ' ').trim() : '',
                  hasLink: !!(e && e.querySelector('a[href*="/silver-palace/"]')), nextId: nu ? nu.getAttribute('data-next-update') : null,
                  hintHidden: n ? n.hidden : null, hintText: n ? n.textContent.replace(/\\s+/g, ' ').trim() : '', sizes};
        }""")
        shot(pg, shots, f"feed-empty-{tag}")
        ok(empty["hidden"] is False and "다음 업데이트 예정" in empty["text"] and empty["hasLink"],
           f"feed {theme} 빈 상태에 ‘다음 업데이트 예정’+게임 링크", empty["text"][-140:])
        ok(empty["hintHidden"] is False and "다음 업데이트 예정" in empty["hintText"], f"feed {theme} 빈 상태 한 줄 블록에도 다음 업데이트 안내", empty["hintText"][:90])
        if mobile:
            bad = [b for b in (feed["sizes"] + empty["sizes"]) if b["h"] < 44]
            ok(not bad, f"feed {theme} 모바일 390 터치 영역 44px 이상(칩·검색·읽음·빈 상태 버튼)", bad[:4])
            facts[f"feed-mobile-{theme}"] = {"minControlHeight": min([b["h"] for b in (feed["sizes"] + empty["sizes"])] or [0]), "count": len(feed["sizes"]) + len(empty["sizes"])}
        ctx.close()

        # ============================================================ MY
        now = kst_ms(2026, 12, 20, 13, 0)
        seed = {
            "nexa:favs:v1": [{"slug": "genshin", "name": "원신"}, {"slug": "tft", "name": "전략적 팀 전투"}, {"slug": "lol", "name": "리그 오브 레전드"}, {"slug": "codes", "name": "리딤 코드 센터"}],
            "nexa:visited:v1": [
                {"slug": "calendar", "title": "게임 캘린더", "url": "/calendar/", "t": now - 300000},
                {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": now - 60000},
                {"slug": "feed", "title": "업데이트 피드", "url": "/feed/", "t": now - 900000},
            ],
            "nexa:recent-tools:v1": [
                {"tool_id": "codes", "game_slug": "genshin", "last_used_at": now - 120000, "use_count": 2},
                {"tool_id": "calendar", "game_slug": "", "last_used_at": now - 10000, "use_count": 1},
            ],
        }
        ctx = new_context(browser, vp, now, theme, "my", seed)
        pg = ctx.new_page()
        errs = []
        attach_errors(pg, errs)
        pg.goto(base + "/my/", wait_until="load")
        pg.wait_for_timeout(450)
        my = pg.evaluate("""() => {
          const rect = e => { const r = e.getBoundingClientRect(); return {w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; };
          const card = document.querySelector('#resume-card');
          const items = Array.from(document.querySelectorAll('#resume-list .my-resume-link')).map(a => ({text: a.textContent.replace(/\\s+/g, ' ').trim(), href: a.getAttribute('href'), kind: a.getAttribute('data-resume-kind')}));
          const fcards = Array.from(document.querySelectorAll('#fav-grid article.my-game')).map(c => ({slug: c.getAttribute('data-fav-slug'), tools: Array.from(c.querySelectorAll('.my-game-tool')).map(a => ({t: a.textContent.trim(), href: a.getAttribute('href')}))}));
          const pressedAdd = document.querySelector('.my-add[aria-pressed="true"]');
          const unpressedAdd = document.querySelector('.my-add[aria-pressed="false"]');
          const cs = e => e ? getComputedStyle(e) : null;
          const sizes = Array.from(document.querySelectorAll('.my-add, .my-game-tool, .my-star, .my-resume-link, .nx-tab, .nx-icon-btn, .nx-reset'))
            .filter(e => e.offsetParent !== null).map(e => { const r = e.getBoundingClientRect(); return {cls: String(e.className), w: Math.round(r.width*10)/10, h: Math.round(r.height*10)/10}; });
          const gname = document.querySelector('.my-game-name');
          const rname = document.querySelector('.my-resume-body b');
          return {
            resumeHidden: card ? card.hidden : null, resumeCount: card ? card.getAttribute('data-resume-count') : null,
            items, fcards,
            addPressed: pressedAdd ? {fw: cs(pressedAdd).fontWeight, bc: cs(pressedAdd).borderColor, bs: cs(pressedAdd).boxShadow.slice(0, 44)} : null,
            addUnpressed: unpressedAdd ? {fw: cs(unpressedAdd).fontWeight, bc: cs(unpressedAdd).borderColor, bs: cs(unpressedAdd).boxShadow.slice(0, 44)} : null,
            sizes, gameNameFs: gname ? parseFloat(cs(gname).fontSize) : null, resumeFs: rname ? parseFloat(cs(rname).fontSize) : null
          };
        }""")
        low = pg.evaluate(CONTRAST_JS, ["#main", ".nx-rail", ".nx-tabbar"])
        my_clip = pg.evaluate(CLIP_JS, MY_CLIP_SELECTORS)
        shot(pg, shots, f"my-{tag}")

        ok(my["resumeHidden"] is False and my["resumeCount"] == "4" and len(my["items"]) == 4,
           f"MY {theme} 이어보기 카드 상단 노출(방문+최근 도구 병합 4건)", (my["resumeHidden"], my["resumeCount"], len(my["items"])))
        ok([x["href"] for x in my["items"]] == ["/calendar/", "/genshin/", "/codes/", "/feed/"],
           f"MY {theme} 이어보기 최신순·중복 제거(캘린더 1건)", [x["href"] for x in my["items"]])
        ok(any("원신 · 리딤 코드 센터" in x["text"] for x in my["items"]) and any(x["kind"] == "tool" for x in my["items"]) and any(x["kind"] == "game" for x in my["items"]),
           f"MY {theme} 이어보기에 도구·게임 종류 구분과 게임명 결합", [x["text"] for x in my["items"]])
        ok(len(my["fcards"]) == 4 and all(len(c["tools"]) >= 2 for c in my["fcards"]), f"MY {theme} 즐겨찾기 카드마다 핵심 도구 바로가기", [(c["slug"], len(c["tools"])) for c in my["fcards"]])
        gm = {c["slug"]: c["tools"] for c in my["fcards"] if c["slug"]}
        ok(all(any(t["href"] == "/codes/" for t in gm.get(s, [])) and any(t["href"] == "/calendar/" for t in gm.get(s, [])) for s in ("genshin", "tft", "lol")),
           f"MY {theme} 게임 카드에서 쿠폰·일정으로 한 번에 이동")
        ok(any(t["href"] == "/genshin/#tab-roster" for t in gm.get("genshin", [])) and any(t["href"] == "/tft/#tab-decks" for t in gm.get("tft", []))
           and any(t["href"] == "/lol/#tab-mayhem" for t in gm.get("lol", [])),
           f"MY {theme} 게임별 허브 핵심 도구 탭 바로가기", gm.get("genshin"))
        ok(my["addPressed"] and my["addUnpressed"] and my["addPressed"]["fw"] == "800" and my["addUnpressed"]["fw"] == "600"
           and "inset" in my["addPressed"]["bs"] and my["addPressed"]["bc"] != my["addUnpressed"]["bc"],
           f"MY {theme} 선택 칩(게임 추가) 굵기 800 vs 600 + 테두리 링", {"p": my["addPressed"], "u": my["addUnpressed"]})
        ok(my["gameNameFs"] and my["gameNameFs"] >= 13, f"MY {theme} 즐겨찾기 카드 이름 13px 이상", my["gameNameFs"])
        ok(my["resumeFs"] and my["resumeFs"] >= 13, f"MY {theme} 이어보기 제목 13px 이상", my["resumeFs"])
        ok(not low, f"MY {theme} 본문 대비 4.5:1 이상", low[:3])
        ok(not my_clip, f"MY {theme} 040-E 요소 잘림 없음", my_clip[:4])
        ok(overflow(pg) == 0, f"MY {theme} 가로 넘침 0px", overflow(pg))
        ok(not errs, f"MY {theme} 콘솔·페이지 오류 0", errs[:2])
        facts[f"my-{tag}"] = {"resumeCount": my["resumeCount"], "resumeHrefs": [x["href"] for x in my["items"]], "toolsPerCard": {c["slug"]: len(c["tools"]) for c in my["fcards"]},
                              "gameNameFs": my["gameNameFs"], "resumeFs": my["resumeFs"], "lowContrast": low[:3], "clipped": my_clip[:3]}
        if mobile:
            bad = [b for b in my["sizes"] if b["h"] < 44]
            ok(not bad, f"MY {theme} 모바일 390 터치 영역 44px 이상(추가 칩·도구·별·이어보기·탭)", bad[:4])
            facts[f"my-mobile-{theme}"] = {"minControlHeight": min([b["h"] for b in my["sizes"]] or [0]), "count": len(my["sizes"])}
        ctx.close()

    # 기록 없음 → 이어보기 숨김 (두 테마 공통, 모바일/데스크톱 각 1회)
    ctx = new_context(browser, vp, kst_ms(2026, 12, 20, 13, 0), "dark", "my")
    pg = ctx.new_page()
    pg.goto(base + "/my/", wait_until="load")
    pg.wait_for_timeout(300)
    hidden = pg.evaluate("() => { const c = document.querySelector('#resume-card'); return c ? {hidden: c.hidden, count: c.getAttribute('data-resume-count')} : null; }")
    ok(hidden is not None and hidden["hidden"] is True, f"MY 기록 없을 때 이어보기 카드 숨김", hidden)
    ctx.close()

    return checks, problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(DEFAULT_DIST))
    ap.add_argument("--shots", default=None)
    args = ap.parse_args()
    dist = Path(args.dist)
    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    server, base = start_server(dist)
    facts: dict = {}
    all_checks: list[str] = []
    all_problems: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for vp_name, vp in VIEWPORTS:
                c, p = run_viewport(browser, base, vp_name, vp, shots, facts)
                all_checks += c
                all_problems += p
            browser.close()
    finally:
        server.shutdown()
    print("\n===== 040-E E2E 결과 =====")
    print(f"통과 {len(all_checks)}건 · 실패 {len(all_problems)}건")
    if all_problems:
        print("\n--- 실패 목록 ---")
        for p in all_problems:
            print("FAIL " + p)
    facts_path = Path("/workspace/work/040e-e2e-facts.json")
    try:
        facts_path.write_text(json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n측정값 저장: {facts_path}")
    except Exception:
        pass
    return 1 if all_problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
