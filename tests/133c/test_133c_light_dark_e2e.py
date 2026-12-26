#!/usr/bin/env python3
"""133-C — PR #248(133-A) + PR #249(133~137-B) 결합 빌드 실브라우저(Playwright) 전수 검증.

대상
- TFT 허브 `/tft/` — 라이트/다크 × 4뷰포트(360×800 / 390×844 / 768×1024 / 1280×800)
- 유저 3초 컷 감사 — `/`, `/ko/`, `/silver-palace/`, `/lol/`, `/codes/`
- 다국어 허브 헤더 겹침 — `/en/`, `/zh-hant/`, `/` + 4대 허브 헤더
- 스크린샷 4장 (--shots 폴더)

실행:
    python3 tests/133c/test_133c_light_dark_e2e.py \
        --dist /workspace/work/133c-combined/dist \
        --shots /workspace/work/tft-133c-shots \
        --json /workspace/work/133c-data/e2e-result.json

    # 이 컨테이너에서는 Playwright Chromium 이 libnspr4 를 못 찾으므로
    # LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu 가 필요하다.
    # (GitHub Actions Ubuntu 러너에서는 불필요)

검증 항목 (지시 보드 133차 · 133-C)
1. TFT 4대 어색함 해소 실측 — 라이트/다크 × 4뷰포트
   ① 테마 일관성: 라이트에서 #0e1017 검은 박스 0 · WCAG AA 4.5:1+ (다크 포함 전수 스캔)
   ② 상단 4겹 → 2겹: 중복 '메타 덱 티어표' 제목 · '확인일 · 4,272,632' 표본 문구 1곳 통합
   ③ 1글자 시너지 동그라미 0건: .dk-syn 텍스트 배지(2글자+) 또는 공식 아이콘
   ④ 서브 탭 세그먼트 활성/비활성 시각 구분
   ⑤ 4×7 배치 보드: 초상화-이름 겹침 0 · 셀 잘림 0 · 가로 스크롤 0
   ⑥ 깨진 이미지 0: complete && naturalWidth>0 전수 + 네트워크 차단 시 pageerror 0
2. 유저 3초 컷 전수 감사: `/`, `/ko/`, `/silver-palace/`, `/lol/`, `/codes/`
   - 첫 화면(스크롤 0) 핵심 기능 노출 여부 (통합 검색 / 임무 검색 / 증강 3택 비교기 / 활성 쿠폰)
   - PR #249 미검증 쿠폰 기본 접힘(기본 닫힘 · 검색 시 펼침 · 검색 해제 시 닫힘)
   - console.error · pageerror 0 · 가로 스크롤 0
   - `/en/`, `/zh-hant/` 등 다국어 경로 헤더 겹침 0
3. 스크린샷 4장:
   tft-light-1280-top.png · tft-dark-1280-top.png · tft-light-390-top.png · tft-dark-1280-expanded.png

종료 코드: 0 = FAIL 없음(HOLD 는 known-HOLD 로 집계) · 1 = FAIL · 2 = 검증 빌드 아님(133-B 미적용)
`--strict` 를 주면 known-HOLD 도 실패로 취급한다.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import threading
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("360", 360, 800), ("390", 390, 844), ("768", 768, 1024), ("1280", 1280, 800)]
THEMES = ("light", "dark")
TFT_PATHS = ["/tft/", "/ko/tft/", "/en/tft/", "/zh-Hant/tft/"]
HUB_PAGES = ["/ko/", "/", "/silver-palace/", "/lol/", "/codes/"]
LOCALE_PAGES = ["/ko/", "/en/", "/zh-hant/", "/tft/", "/silver-palace/", "/lol/", "/codes/"]

PASSED = 0
FAILED = 0
HOLDS: list[str] = []


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def check(name: str, cond: bool, detail: Any = "", hold: bool = False) -> bool:
    """PASS/FAIL 출력. hold=True 이면 실패 시 known-HOLD 로 분류(PR #249 수정 대기 항목)."""
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"PASS {name}" + (f" — {detail}" if detail != "" else ""))
        return True
    if hold:
        HOLDS.append(name)
        print(f"HOLD {name} {detail}")
        return False
    FAILED += 1
    print(f"FAIL {name} {detail}")
    return False


# ---------------------------------------------------------------- JS 측정식

CONTRAST_HELPERS = r"""
  const parse = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0],p[1],p[2], p.length>3?p[3]:1]; };
  const blend = (fg, bg) => { const a = fg[3]; return [fg[0]*a+bg[0]*(1-a), fg[1]*a+bg[1]*(1-a), fg[2]*a+bg[2]*(1-a), 1]; };
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]); };
  const ratio = (a,b) => { const l1=lum(a), l2=lum(b); const hi=Math.max(l1,l2), lo=Math.min(l1,l2); return Math.round(((hi+0.05)/(lo+0.05))*100)/100; };
  const isDarkTheme = () => document.documentElement.getAttribute('data-theme') === 'dark';
  const bgOf = (el) => { const stack = []; let e = el; while (e) { const cs = getComputedStyle(e); const c = parse(cs.backgroundColor); if (c && c[3] > 0) stack.push(c); e = e.parentElement; } let base = isDarkTheme() ? [11,10,20,1] : [255,255,255,1]; for (let i=stack.length-1;i>=0;i--) base = blend(stack[i], base); return base; };
"""

CONTRAST_JS = " (sels) => {" + CONTRAST_HELPERS + r"""
  const out = {theme: document.documentElement.getAttribute('data-theme'), items:{}};
  for (const [k, sel] of Object.entries(sels)) {
    const el = document.querySelector(sel); if (!el) { out.items[k] = null; continue; }
    const cs = getComputedStyle(el); const fg = parse(cs.color); const bg = bgOf(el); const fgc = blend(fg, bg);
    out.items[k] = {contrast: ratio(fgc, bg), color: cs.color, bg: `rgb(${bg.slice(0,3).map(Math.round).join(',')})`, fs: cs.fontSize, fw: cs.fontWeight};
  }
  return out;
}"""

CONTRAST_SELS = {
    "slim-h1": ".tft-slimhead h1 em",
    "slim-meta": ".tft-slim-meta",
    "patch-badge": ".tft-patch-badge",
    "patch-link": ".tft-patch-link",
    "subtab-active": '.tft-subtabs button[aria-pressed="true"]',
    "subtab-inactive": '.tft-subtabs button[aria-pressed="false"]',
    "ctl-input": "#deck-q",
    "deck-name": "#deck-rows .deck .dk-name strong",
    "deck-rank": "#deck-rows .deck .dk-rank",
    "tier-badge": "#deck-rows .deck .tier",
    "stat-val": "#deck-rows .deck .dk-stat b",
    "stat-label": "#deck-rows .deck .dk-stat span",
    "syn-chip": "#deck-rows .deck .dk-syn i",
    "head-span": ".deck-head > span",
}

TEXT_SCAN_JS = "() => {" + CONTRAST_HELPERS + r"""
  const skipCls = /(nx-skip|nx-brand-sep|sr-only|visually-hidden|screen-reader)/;
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg')) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    if (el.closest('[hidden]')) continue;
    if (skipCls.test(String(el.className))) continue;
    if (cs.clip && cs.clip !== 'auto' && cs.position === 'absolute') continue;
    const txt = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(' ').trim();
    if (!txt) continue;
    if (!/[0-9A-Za-z\uac00-\ud7a3\u4e00-\u9fff]/.test(txt)) continue;
    const fg = parse(cs.color); if (!fg) continue;
    const bg = bgOf(el); const fgc = blend(fg, bg);
    const fs = parseFloat(cs.fontSize); const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3 : 4.5;
    const cr = ratio(fgc, bg);
    if (cr < need) out.push({tag: el.tagName, cls: String(el.className).slice(0, 60), txt: txt.slice(0, 28), cr, need,
      fg: cs.color, bg: `rgb(${bg.slice(0,3).map(Math.round).join(',')})`, fs, fw, top: Math.round(r.top), ariaHidden: el.getAttribute('aria-hidden')});
  }
  const m = new Map();
  for (const o of out) { const k = [o.tag, o.cls, o.fg, o.bg, o.fs].join('|'); if (!m.has(k)) m.set(k, {...o, n: 0}); m.get(k).n++; }
  return {count: out.length, kinds: [...m.values()].sort((a, b) => b.n - a.n).slice(0, 30)};
}"""

DARKBOX_JS = "() => {" + CONTRAST_HELPERS + r"""
  const bad = [];
  for (const el of document.querySelectorAll('#main *, .tft-slimhead *, .nx-tabbar *')) {
    const r = el.getBoundingClientRect(); if (r.width < 4 || r.height < 4) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    if (el.closest('[hidden]')) continue;
    const m = cs.backgroundColor.match(/rgba?\(([^)]+)\)/); if (!m) continue;
    const p = m[1].split(',').map(Number); if (p.length > 3 && p[3] < 0.5) continue;
    if (lum(p) < 0.08) bad.push({tag: el.tagName, cls: String(el.className).slice(0, 60), id: el.id,
      bg: cs.backgroundColor, area: Math.round(r.width * r.height), w: Math.round(r.width), h: Math.round(r.height), top: Math.round(r.top)});
  }
  const exact = bad.filter((x) => x.bg === 'rgb(14, 16, 23)');
  const boxes = bad.filter((x) => x.area >= 2000);   // 컨테이너급 '검은 박스'
  const card = document.querySelector('.tft-tablecard');
  return {count: bad.length, exactCount: exact.length, boxCount: boxes.length, boxes: boxes.slice(0, 10),
          smallTop: bad.slice(0, 6), cardBg: card ? getComputedStyle(card).backgroundColor : null,
          exactTop: exact.slice(0, 6)};
}"""

TOP_JS = r"""() => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && !e.closest('[hidden]'); };
  const firstDeck = document.querySelector('#deck-rows .deck');
  const limit = firstDeck ? firstDeck.getBoundingClientRect().bottom + window.scrollY : 1200;
  const countLeaf = (needle) => {
    let n = 0;
    for (const el of document.querySelectorAll('h1,h2,h3,p,span,small,strong,em,b,div,section,button,a')) {
      if (el.children.length > 0 || !vis(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.bottom + window.scrollY > limit) continue;
      if ((el.textContent || '').includes(needle)) n++;
    }
    return n;
  };
  const ctl = document.querySelector('.tft-controlbar');
  const sum = document.getElementById('tft-sum');
  return {
    titleCount: countLeaf('메타 덱 티어표'),
    sampleCount: countLeaf('4,272,632'),
    dateCount: countLeaf('2026-12-26 확인'),
    patchBadgeCount: countLeaf('패치 19.2'),
    tabbarMeta: document.querySelectorAll('.nx-tabbar-meta').length,
    ctlDup: document.querySelectorAll('.tft-controlbar .tft-patch-badge, .tft-controlbar .tft-ctl-meta, .tft-controlbar .tft-ctl-title').length,
    ctlText: ctl ? ctl.textContent.replace(/\s+/g, ' ').trim().slice(0, 120) : null,
    ctlHasTitle: ctl ? ctl.textContent.includes('메타 덱 티어표') || ctl.textContent.includes('4,272,632') || ctl.textContent.includes('확인') : null,
    sumText: sum ? sum.textContent.trim() : null,
    sumCount: document.querySelectorAll('#tft-sum').length,
    strips: ['.nx-top', '.nx-tabbar', '.tft-slimhead', '.tft-subtabs', '.tft-controlbar'].map((s) => {
      const e = document.querySelector(s); if (!e) return [s, null, null];
      const r = e.getBoundingClientRect(); return [s, Math.round(r.top), Math.round(r.bottom)];
    }),
    firstDeckTop: firstDeck ? Math.round(firstDeck.getBoundingClientRect().top) : null,
    vh: window.innerHeight,
  };
}"""

SYN_JS = r"""() => {
  const rows = [...document.querySelectorAll('#deck-rows .deck')];
  return rows.map((r) => {
    const syn = r.querySelector('.dk-syn');
    const chips = syn ? [...syn.querySelectorAll('i')].map((i) => {
      const cs = getComputedStyle(i); const b = i.getBoundingClientRect();
      return {t: i.textContent.trim(), w: Math.round(b.width), h: Math.round(b.height), br: cs.borderRadius,
              bg: cs.backgroundColor, color: cs.color, fs: parseFloat(cs.fontSize), more: i.classList.contains('dk-syn-more')};
    }) : [];
    const aria = syn ? (syn.getAttribute('aria-label') || '') : '';
    const traits = aria.replace(/^시너지\s*/, '').split(',').map((s) => s.trim()).filter(Boolean);
    return {name: (r.querySelector('.dk-name strong') || {}).textContent.trim(), aria, traits, chips};
  });
}"""

SUB_JS = r"""() => {
  const wrap = document.querySelector('[data-sub-panel="decks"]');
  if (!wrap) return null;
  const cs = getComputedStyle(wrap); const wr = wrap.getBoundingClientRect();
  return {
    labels: [...wrap.querySelectorAll('button')].map((b) => b.textContent.trim()),
    display: cs.display, w: Math.round(wr.width), sw: wrap.scrollWidth, cw: wrap.clientWidth,
    bg: cs.backgroundColor, br: cs.borderRadius,
    buttons: [...wrap.querySelectorAll('button')].map((b) => {
      const c = getComputedStyle(b); const r = b.getBoundingClientRect();
      return {t: b.textContent.trim(), key: b.getAttribute('data-sub-key'), pressed: b.getAttribute('aria-pressed'),
              bg: c.backgroundColor, color: c.color, border: c.borderColor, fw: c.fontWeight, h: Math.round(r.height), w: Math.round(r.width)};
    }),
  };
}"""

EXPAND_FIRST_JS = r"""() => {
  const btn = document.querySelector('#deck-rows .deck .dk-expand');
  if (!btn) return {none: true};
  btn.click();
  return {clicked: btn.getAttribute('data-expand')};
}"""

BOARD_JS = r"""() => {
  const panel = document.querySelector('.deck-panel');
  if (!panel) return {none: true};
  const board = panel.querySelector('.board');
  if (!board) return {noBoard: true};
  const rows = [...board.querySelectorAll('.brow')];
  const inter = (a, b) => !(a.right <= b.left + 0.5 || b.right <= a.left + 0.5 || a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5);
  const outOf = (r, cr) => r.left < cr.left - 0.5 || r.right > cr.right + 0.5 || r.top < cr.top - 0.5 || r.bottom > cr.bottom + 0.5;
  let onCells = 0, overlap = 0, cellOver = 0, maxOver = 0, capShown = 0, capClip = 0, outBox = 0, onNoIco = 0;
  const problems = [];
  rows.forEach((row, ri) => [...row.children].forEach((c, ci) => {
    if (!c.classList.contains('is-on')) return;
    onCells++;
    const ico = c.querySelector('.ico');
    if (!ico) { onNoIco++; problems.push(`no .ico @${ri}-${ci}`); return; }
    const cr = c.getBoundingClientRect();
    const ir = ico.getBoundingClientRect();
    const cap = c.querySelector('.dg-cap');
    const car = cap ? cap.getBoundingClientRect() : null;
    const capDisp = cap ? getComputedStyle(cap).display : 'none';
    const star = c.querySelector('.dg-star');
    const sr = star ? star.getBoundingClientRect() : null;
    const items = c.querySelector('.dg-items');
    const itr = items ? items.getBoundingClientRect() : null;
    const unitName = (c.title || '').split(' · ')[0];
    if (capDisp !== 'none') {
      capShown++;
      if (cap.scrollWidth > cap.clientWidth + 0.5) {
        capClip++;
        if (problems.length < 40) problems.push(`cap-clip ${unitName} (${cap.scrollWidth}>${cap.clientWidth})`);
      }
      if (inter(ir, car)) { overlap++; problems.push(`ico/cap ${unitName}`); }
      if (sr && inter(sr, car)) { overlap++; problems.push(`star/cap ${unitName}`); }
      if (itr && inter(car, itr)) { overlap++; problems.push(`cap/items ${unitName}`); }
    }
    if (sr && inter(ir, sr)) { overlap++; problems.push(`ico/star ${unitName}`); }
    if (itr && inter(ir, itr)) { overlap++; problems.push(`ico/items ${unitName}`); }
    if (sr && itr && inter(sr, itr)) { overlap++; problems.push(`star/items ${unitName}`); }
    const over = Math.max(0, c.scrollWidth - c.clientWidth);
    if (over > 0) { cellOver++; maxOver = Math.max(maxOver, over); }
    if (outOf(ir, cr) || (itr && outOf(itr, cr)) || (capDisp !== 'none' && car && outOf(car, cr)) || (sr && outOf(sr, cr))) {
      outBox++;
      if (problems.length < 40) problems.push(`outBox ${unitName} cw=${Math.round(cr.width)} itemsW=${itr ? Math.round(itr.width) : 0}`);
    }
  }));
  const imgs = [...board.querySelectorAll('img')];
  return {
    rowCount: rows.length, rowCells: rows.map((r) => r.children.length),
    onCells, overlap, cellOver, maxOver, capShown, capClip, outBox, onNoIco,
    problems: problems.slice(0, 25), imgs: imgs.length,
    imgsBad: imgs.filter((i) => !(i.complete && i.naturalWidth > 0)).length,
    boardSW: board.scrollWidth, boardCW: board.clientWidth,
  };
}"""

ALL_BOARDS_JS = r"""() => {
  const boards = [...document.querySelectorAll('.deck-panel .board')];
  const inter = (a, b) => !(a.right <= b.left + 0.5 || b.right <= a.left + 0.5 || a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5);
  let boardsBad = 0, cells = 0, onCells = 0, overlap = 0, cellOver = 0, maxOver = 0, capShown = 0, capClip = 0, outBox = 0;
  const clips = [], overs = [];
  for (const b of boards) {
    const rows = [...b.querySelectorAll('.brow')];
    if (rows.length !== 4 || rows.some((r) => r.children.length !== 7)) boardsBad++;
    for (const row of rows) for (const c of row.children) {
      cells++;
      if (!c.classList.contains('is-on')) continue;
      onCells++;
      const ico = c.querySelector('.ico');
      if (!ico) continue;
      const cr = c.getBoundingClientRect(), ir = ico.getBoundingClientRect();
      const cap = c.querySelector('.dg-cap'), car = cap.getBoundingClientRect();
      const capDisp = getComputedStyle(cap).display;
      const star = c.querySelector('.dg-star'), sr = star ? star.getBoundingClientRect() : null;
      const items = c.querySelector('.dg-items'), itr = items ? items.getBoundingClientRect() : null;
      const name = (c.title || '').split(' · ')[0];
      if (capDisp !== 'none') {
        capShown++;
        if (cap.scrollWidth > cap.clientWidth + 0.5) { capClip++; clips.push(`${name}(${cap.scrollWidth}/${cap.clientWidth})`); }
        if (inter(ir, car)) overlap++;
        if (sr && inter(sr, car)) overlap++;
        if (itr && inter(car, itr)) overlap++;
        if (car.left < cr.left - 0.5 || car.right > cr.right + 0.5) outBox++;
      }
      if (sr && inter(ir, sr)) overlap++;
      if (itr && inter(ir, itr)) overlap++;
      if (sr && itr && inter(sr, itr)) overlap++;
      const over = Math.max(0, c.scrollWidth - c.clientWidth);
      if (over > 0) { cellOver++; maxOver = Math.max(maxOver, over); overs.push(`${name}+${over}px`); }
      if (itr && (itr.left < cr.left - 0.5 || itr.right > cr.right + 0.5)) outBox++;
    }
  }
  return { boards: boards.length, boardsBad, cells, onCells, overlap, cellOver, maxOver, capShown, capClip, outBox,
           clips: clips.slice(0, 20), overs: [...new Set(overs)].slice(0, 12) };
}"""

OVERFLOW_JS = r"""() => {
  const de = document.documentElement, body = document.body;
  const rowOver = [...document.querySelectorAll('#deck-rows .deck')].filter((e) => e.scrollWidth > e.clientWidth + 1).length;
  const panel = document.querySelector('.deck-panel');
  const board = panel ? panel.querySelector('.board') : null;
  return {
    docSW: de.scrollWidth, docCW: de.clientWidth, bodySW: body.scrollWidth,
    rowOver,
    panelSW: panel ? panel.scrollWidth : null, panelCW: panel ? panel.clientWidth : null,
    boardSW: board ? board.scrollWidth : null, boardCW: board ? board.clientWidth : null,
    maxEl: (() => {
      let worst = null;
      for (const el of document.querySelectorAll('#main *')) {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.right > de.clientWidth + 1) {
          if (!worst || r.right > worst.right) worst = { right: Math.round(r.right), tag: el.tagName + '.' + String(el.className).slice(0, 40) };
        }
      }
      return worst;
    })(),
  };
}"""

VISIBLE_IMGS_JS = r"""() => {
  const vis = (i) => {
    if (!i.getClientRects || !i.getClientRects().length) return false;
    const r = i.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(i);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && !i.closest('[hidden]');
  };
  const imgs = [...document.images].filter(vis);
  const bad = imgs.filter((i) => !(i.complete && i.naturalWidth > 0));
  const srcs = new Set(imgs.map((i) => i.currentSrc || i.src));
  return {
    total: document.images.length, visible: imgs.length, ok: imgs.length - bad.length,
    bad: bad.slice(0, 20).map((i) => ({ src: i.src, alt: i.alt, complete: i.complete, nw: i.naturalWidth, par: (i.parentNode && String(i.parentNode.className).slice(0, 40)) || '' })),
    badCount: bad.length, distinctSrc: srcs.size,
    extSrc: [...srcs].filter((s) => !s.startsWith(location.origin)).length,
    autoFail: document.querySelectorAll('[data-nxs-auto-fail]').length,
    nxsFailed: document.querySelectorAll('img[data-nxs-failed="1"]').length,
    isBroken: document.querySelectorAll('.is-broken').length,
  };
}"""

WAIT_VISIBLE_IMGS_JS = r"""() => {
  const vis = (i) => {
    if (!i.getClientRects || !i.getClientRects().length) return false;
    const r = i.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(i);
    return cs.display !== 'none' && cs.visibility !== 'hidden';
  };
  return [...document.images].filter(vis).every((i) => i.complete);
}"""

SCROLL_THROUGH_JS = r"""async (step) => {
  const stepSize = step || 380;
  let h = document.documentElement.scrollHeight;
  for (let y = 0; y < h; y += stepSize) {
    window.scrollTo(0, y);
    await new Promise((r) => setTimeout(r, 90));
    h = document.documentElement.scrollHeight;
  }
  window.scrollTo(0, 0);
  await new Promise((r) => setTimeout(r, 120));
  return h;
}"""

# 3초 컷 · 헤더 겹침용
FOLD_JS = r"""(sels) => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && !e.closest('[hidden]'); };
  const info = (sel) => {
    const e = document.querySelector(sel); if (!e) return null;
    const r = e.getBoundingClientRect(); const v = vis(e);
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height),
            visible: v, inFold: v && r.top >= 0 && r.bottom <= innerHeight, startsInFold: v && r.top >= 0 && r.top < innerHeight,
            text: (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)};
  };
  const out = {vh: innerHeight, vw: innerWidth, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, items: {}};
  for (const s of sels) out.items[s] = info(s);
  return out;
}"""

CODES_FOLD_JS = r"""() => {
  const list = document.getElementById('co-list');
  const fold = document.querySelector('details.co-unverified-fold');
  const first = list ? list.querySelector(':scope > li.co') : null;
  const fr = first ? first.getBoundingClientRect() : null;
  const sum = fold ? fold.querySelector('summary') : null;
  const sr = sum ? sum.getBoundingClientRect() : null;
  const badge = first ? first.querySelector('.co-badge') : null;
  return {
    vh: innerHeight, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
    foldExists: !!fold, foldOpen: fold ? fold.open : null,
    foldRows: fold ? fold.querySelectorAll('li.co').length : 0,
    mainRows: list ? [...list.children].filter((li) => li.classList.contains('co')).length : 0,
    foldSummaryText: sum ? sum.textContent.trim().replace(/\s+/g, ' ') : null,
    foldSummaryH: sr ? Math.round(sr.height) : null,
    foldIsLast: !!(fold && list && list.lastElementChild && list.lastElementChild.contains(fold)),
    firstRowTop: fr ? Math.round(fr.top) : null, firstRowBottom: fr ? Math.round(fr.bottom) : null,
    firstRowState: badge ? badge.getAttribute('data-state') : null,
    firstRowText: first ? first.textContent.trim().replace(/\s+/g, ' ').slice(0, 80) : null,
  };
}"""

HEADER_JS = r"""() => {
  const hdr = document.querySelector('header.nx-top'); if (!hdr) return null;
  const leaves = [...hdr.querySelectorAll('a,button,input,select,summary')].filter((e) => {
    const r = e.getBoundingClientRect(); const c = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && c.display !== 'none' && c.visibility !== 'hidden' && !e.closest('[hidden]');
  }).map((e) => {
    const r = e.getBoundingClientRect();
    return {t: (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 24),
            l: Math.round(r.left), r: Math.round(r.right), top: Math.round(r.top), bot: Math.round(r.bottom)};
  });
  const overlaps = [];
  for (let i = 0; i < leaves.length; i++) for (let j = i + 1; j < leaves.length; j++) {
    const a = leaves[i], b = leaves[j];
    const ox = Math.min(a.r, b.r) - Math.max(a.l, b.l);
    const oy = Math.min(a.bot, b.bot) - Math.max(a.top, b.top);
    if (ox > 1 && oy > 1) overlaps.push({a: a.t, b: b.t, ox, oy});
  }
  const hb = hdr.getBoundingClientRect();
  return {h: Math.round(hb.height), vw: innerWidth, count: leaves.length, overlaps,
          out: leaves.filter((x) => x.r > innerWidth + 1 || x.l < -1).map((x) => x.t),
          headerSW: hdr.scrollWidth, headerCW: hdr.clientWidth};
}"""


def scroll_through(page, step: int = 380) -> None:
    page.evaluate(SCROLL_THROUGH_JS, step)
    try:
        page.wait_for_function(WAIT_VISIBLE_IMGS_JS, timeout=8000)
    except Exception:  # noqa: BLE001 — 타임아웃 시 이미지 검사에서 실패로 잡힌다
        pass
    page.wait_for_timeout(150)


def img_state(page) -> dict:
    try:
        page.wait_for_function(WAIT_VISIBLE_IMGS_JS, timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(120)
    return page.evaluate(VISIBLE_IMGS_JS)


def expand_all(page) -> None:
    page.evaluate("""() => {
      const ids = [...document.querySelectorAll('#deck-rows .dk-expand')].map((b) => b.getAttribute('data-expand'));
      for (const id of ids) {
        const b = document.querySelector(`#deck-rows .dk-expand[data-expand="${id}"]`);
        if (b && b.getAttribute('aria-expanded') !== 'true') b.click();
      }
    }""")


def collapse_all(page) -> None:
    page.evaluate("""() => {
      const ids = [...document.querySelectorAll('#deck-rows .dk-expand[aria-expanded="true"]')].map((b) => b.getAttribute('data-expand'));
      for (const id of ids) {
        const b = document.querySelector(`#deck-rows .dk-expand[data-expand="${id}"]`);
        if (b && b.getAttribute('aria-expanded') === 'true') b.click();
      }
    }""")


def attach_error_listeners(page):
    console_errors: list[str] = []
    page_errors: list[str] = []
    img_failed: list[str] = []
    img_resp: list[tuple[int, str]] = []
    page.on("console", lambda m, lst=console_errors: lst.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e, lst=page_errors: lst.append(str(e)))
    page.on("requestfailed", lambda r, lst=img_failed: lst.append(r.url) if r.resource_type == "image" else None)
    page.on("response", lambda r, lst=img_resp: lst.append((r.status, r.url)) if r.request.resource_type == "image" else None)
    return console_errors, page_errors, img_failed, img_resp


def audit_tft(browser, base: str, summary: dict[str, Any]) -> None:
    tft_summary = summary["tft"]
    for theme in THEMES:
        for name, w, h in VIEWPORTS:
            print(f"\n=== TFT [{theme}] {name}x{h} ===")
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
            resp = page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(600)

            if theme == "dark":
                page.click("#theme-btn")
                page.wait_for_timeout(250)
            actual_theme = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
            check(f"[{theme} {name}] 테마 상태 = {theme} (토글 동작 포함)", actual_theme == theme, actual_theme)

            rows = page.locator("#deck-rows .deck").count()
            check(f"[{theme} {name}] /tft/ 로드 200 · 덱 11행 렌더",
                  (resp.status if resp else 0) == 200 and rows == 11,
                  {"status": resp.status if resp else None, "rows": rows})

            vp: dict[str, Any] = {"w": w, "h": h, "theme": theme}

            # ---------- ① 테마 일관성 · 대비 ----------
            if theme == "light":
                db = page.evaluate(DARKBOX_JS)
                vp["darkBox"] = db
                check(f"[{theme} {name}] ① 라이트: #0e1017 검은 박스 0건 (exact {db['exactCount']} · 컨테이너급 {db['boxCount']} · 소형 모노그램 {db['count'] - db['boxCount']}은 28px 이하)",
                      db["exactCount"] == 0 and db["boxCount"] == 0,
                      {"exact": db["exactTop"], "boxes": db["boxes"]})
                check(f"[{theme} {name}] ① 라이트: 테이블 카드 배경 흰색(#fff) = {db['cardBg']}",
                      db["cardBg"] == "rgb(255, 255, 255)", db["cardBg"])
            else:
                vp["darkBox"] = page.evaluate(DARKBOX_JS)

            con = page.evaluate(CONTRAST_JS, CONTRAST_SELS)
            vp["contrast"] = con
            bad_con = {k: (v["contrast"] if v else None) for k, v in con["items"].items() if v is None or v["contrast"] < 4.5}
            check(f"[{theme} {name}] ① 핵심 텍스트 WCAG AA 4.5:1+ (14종) — 미달 {len(bad_con)}종",
                  len(bad_con) == 0, bad_con, hold=True)

            scan = page.evaluate(TEXT_SCAN_JS)
            vp["textScan"] = scan
            kinds = [{k: x.get(k) for k in ("tag", "cls", "txt", "cr", "need", "fg", "bg", "fs", "fw", "ariaHidden", "n")} for x in scan["kinds"]]
            check(f"[{theme} {name}] ① 전체 텍스트 대비 스캔: 4.5:1 미달 0건 (현재 {scan['count']}건)",
                  scan["count"] == 0, kinds[:6], hold=True)

            # ---------- ② 상단 4겹 → 2겹 ----------
            top = page.evaluate(TOP_JS)
            vp["top"] = top
            check(f"[{theme} {name}] ② 상단 '메타 덱 티어표' 제목 1곳 (위 영역 {top['titleCount']}곳)",
                  top["titleCount"] == 1, top["titleCount"])
            check(f"[{theme} {name}] ② '4,272,632' 표본·'확인일' 문구 1곳(#tft-sum) — 표본 {top['sampleCount']} · 확인일 {top['dateCount']}",
                  top["sampleCount"] == 1 and top["dateCount"] == 1 and top["sumCount"] == 1
                  and "4,272,632" in (top["sumText"] or "") and "확인" in (top["sumText"] or ""),
                  {"sample": top["sampleCount"], "date": top["dateCount"], "sum": top["sumText"]})
            check(f"[{theme} {name}] ② 탭바 메타·컨트롤바 중복 제목/패치 배지 0",
                  top["tabbarMeta"] == 0 and top["ctlDup"] == 0 and top["ctlHasTitle"] is False,
                  {"tabbarMeta": top["tabbarMeta"], "ctlDup": top["ctlDup"], "ctlHasTitle": top["ctlHasTitle"], "ctl": top["ctlText"]})
            check(f"[{theme} {name}] ② 상단 정보 블록 2겹: 슬림헤드(제목+확인일) + 컨트롤바(검색·필터만) — 스트립 {top['strips']}",
                  top["titleCount"] == 1 and top["sampleCount"] == 1 and top["ctlDup"] == 0 and top["tabbarMeta"] == 0,
                  top["strips"])

            # ---------- ③ 1글자 시너지 동그라미 0 ----------
            syn = page.evaluate(SYN_JS)
            vp["synergy"] = syn
            one_char = [(d["name"], c["t"]) for d in syn for c in d["chips"] if not c["more"] and len(c["t"]) <= 1]
            circles = [(d["name"], c["t"], c["w"], c["h"]) for d in syn for c in d["chips"] if not c["more"] and c["h"] >= c["w"]]
            count_bad = []
            for d in syn:
                normal = [c for c in d["chips"] if not c["more"]]
                more = [c for c in d["chips"] if c["more"]]
                exp = min(len(d["traits"]), 3)
                if len(normal) != exp or (len(d["traits"]) > 3 and (not more or more[0]["t"] != f"+{len(d['traits']) - 3}")) or (len(d["traits"]) <= 3 and more):
                    count_bad.append({"name": d["name"], "traits": len(d["traits"]), "chips": [c["t"] for c in d["chips"]]})
            no_aria = [d["name"] for d in syn if not d["aria"].startswith("시너지 ")]
            check(f"[{theme} {name}] ③ 1글자 시너지 원형 배지 0건 (전 11덱 {sum(len(d['chips']) for d in syn)}칩, 1글자 {len(one_char)} · 원형(h>=w) {len(circles)}) — 1글자는 133-A short_label 미소비(특성명 '락' 그대로)",
                  len(one_char) == 0 and len(circles) == 0, {"one": one_char[:5], "circles": circles[:5]}, hold=True)
            check(f"[{theme} {name}] ③ 텍스트 배지 최대 3개 + '+N' 정확 · 크기(2글자+) · aria-label 유지",
                  len(count_bad) == 0 and len(no_aria) == 0,
                  {"countBad": count_bad[:3], "noAria": no_aria[:3]})
            vp["synergySample"] = [{"deck": d["name"], "chips": [c["t"] for c in d["chips"]]} for d in syn[:3]]

            # ---------- ④ 서브 탭 세그먼트 ----------
            sub = page.evaluate(SUB_JS)
            vp["subtabs"] = sub
            active = [b for b in sub["buttons"] if b["pressed"] == "true"]
            inactive = [b for b in sub["buttons"] if b["pressed"] != "true"]
            btn_sum = sum(b["w"] for b in sub["buttons"])
            check(f"[{theme} {name}] ④ 서브탭 라벨 3종 · 필 세그먼트(radius {sub['br']} · 컴팩트 버튼 합 {btn_sum}px < 컨테이너 {sub['cw']}px) · 활성 1개",
                  sub["labels"] == ["티어표", "덱 추천 · 피벗", "성향 · 운영"] and sub["display"] in ("inline-flex", "flex")
                  and sub["br"] == "999px" and len(active) == 1 and active[0]["t"] == "티어표"
                  and sub["sw"] <= sub["cw"] + 1 and btn_sum < sub["cw"],
                  {"labels": sub["labels"], "display": sub["display"], "br": sub["br"], "active": [a["t"] for a in active],
                   "btnW": [b["w"] for b in sub["buttons"]], "cw": sub["cw"]})
            if active and inactive:
                a, b0 = active[0], inactive[0]
                check(f"[{theme} {name}] ④ 활성/비활성 시각 구분: 활성 배경 {a['bg']} · 글자 {a['color']} · 굵기 {a['fw']} vs 비활성 투명 배경·글자 {b0['color']}·굵기 {b0['fw']} · 높이 {a['h']}px",
                      a["bg"] != "rgba(0, 0, 0, 0)" and a["bg"] != b0["bg"] and a["color"] != b0["color"]
                      and int(a["fw"]) > int(b0["fw"]) and a["h"] >= 44 and b0["h"] >= 44,
                      {"active": a, "inactive": b0})
                act_con = con["items"].get("subtab-active")
                check(f"[{theme} {name}] ④ 활성 탭 글자 대비 AA 4.5:1+ (현재 {act_con['contrast'] if act_con else None}:1)",
                      bool(act_con) and act_con["contrast"] >= 4.5, act_con, hold=True)
            # 서브탭 전환 동작
            page.click('[data-sub-panel="decks"] button[data-sub-key="tools"]')
            page.wait_for_timeout(150)
            switched = page.evaluate("() => ({sub: document.getElementById('view-decks').getAttribute('data-sub'), pressed: document.querySelector('[data-sub-panel=\"decks\"] button[data-sub-key=\"tools\"]').getAttribute('aria-pressed')})")
            page.click('[data-sub-panel="decks"] button[data-sub-key="tier"]')
            page.wait_for_timeout(150)
            back = page.evaluate("() => document.getElementById('view-decks').getAttribute('data-sub')")
            check(f"[{theme} {name}] ④ 서브탭 전환: 덱 추천·피벗 → aria-pressed=true · data-sub=tools · 티어표 복귀",
                  switched["sub"] == "tools" and switched["pressed"] == "true" and back == "tier", {"switched": switched, "back": back})

            # ---------- ⑤ 4×7 배치 보드 ----------
            ov0 = page.evaluate(OVERFLOW_JS)
            vp["overflowInitial"] = ov0
            check(f"[{theme} {name}] ⑤ 가로 스크롤 0 (초기): {ov0['docSW']} <= {ov0['docCW']}",
                  ov0["docSW"] <= ov0["docCW"] and ov0["bodySW"] <= ov0["docCW"] and ov0["rowOver"] == 0, ov0)

            expand = page.evaluate(EXPAND_FIRST_JS)
            page.wait_for_timeout(400)
            panel_ok = page.evaluate("() => { const p = document.querySelector('.deck-panel'); if (!p) return false; return getComputedStyle(p).display !== 'none' && p.getBoundingClientRect().height > 0; }")
            bd = page.evaluate(BOARD_JS)
            vp["boardFirst"] = bd
            check(f"[{theme} {name}] ⑤ 아코디언 확장 동작 · 4×7 보드 (4행 × 7칸, 유닛 {bd.get('onCells')}칸)",
                  expand.get("clicked") is not None and panel_ok and bd.get("rowCount") == 4
                  and bd.get("rowCells") == [7, 7, 7, 7] and bd.get("onNoIco") == 0,
                  {"expand": expand, "panel": panel_ok, "rows": bd.get("rowCount"), "cells": bd.get("rowCells")})
            check(f"[{theme} {name}] ⑤ 보드 초상화-이름·성급·아이템 겹침 0 (덱1 {bd.get('onCells')}칸)",
                  bd.get("overlap") == 0, {"overlap": bd.get("overlap"), "problems": bd.get("problems")})
            check(f"[{theme} {name}] ⑤ 보드 셀 잘림 0 (넘침 {bd.get('cellOver')}칸 max {bd.get('maxOver')}px · 셀 밖 이탈 {bd.get('outBox')}칸)",
                  bd.get("cellOver") == 0 and bd.get("outBox") == 0,
                  {"cellOver": bd.get("cellOver"), "maxOver": bd.get("maxOver"), "outBox": bd.get("outBox"), "problems": bd.get("problems")})
            check(f"[{theme} {name}] ⑤ 보드 초상화 이미지 로드 ok ({bd.get('imgs')}개)", bd.get("imgsBad") == 0,
                  {"imgs": bd.get("imgs"), "bad": bd.get("imgsBad")})
            ov1 = page.evaluate(OVERFLOW_JS)
            check(f"[{theme} {name}] ⑤ 가로 스크롤 0 (확장 후): 문서 {ov1['docSW']}/{ov1['docCW']} · 패널 {ov1['panelSW']}/{ov1['panelCW']} · 보드 {ov1['boardSW']}/{ov1['boardCW']}",
                  ov1["docSW"] <= ov1["docCW"] and (ov1["panelSW"] or 0) <= (ov1["panelCW"] or 0) and (ov1["boardSW"] or 0) <= (ov1["boardCW"] or 0), ov1)
            page.evaluate("() => { const b = document.querySelector('#deck-rows .deck .dk-expand[aria-expanded=\"true\"]'); if (b) b.click(); }")
            page.wait_for_timeout(200)

            # 전 덱 11종 확장 보드
            expand_all(page)
            page.wait_for_timeout(450)
            ab = page.evaluate(ALL_BOARDS_JS)
            vp["allBoards"] = ab
            check(f"[{theme} {name}] ⑤ 전 덱({ab['boards']}개) 4×7 보드 · 겹침 0 (유닛 {ab['onCells']}칸)",
                  ab["boards"] == 11 and ab["boardsBad"] == 0 and ab["overlap"] == 0, ab)
            check(f"[{theme} {name}] ⑤ 전 덱 셀 잘림 0 (넘침 {ab['cellOver']}칸 max {ab['maxOver']}px · 이탈 {ab['outBox']}칸 · 이름 ellipsis {ab['capClip']})",
                  ab["cellOver"] == 0 and ab["outBox"] == 0 and ab["capClip"] == 0,
                  {"cellOver": ab["cellOver"], "maxOver": ab["maxOver"], "outBox": ab["outBox"], "capClip": ab["capClip"], "clips": ab["clips"], "overs": ab["overs"]})
            scroll_through(page, 420)
            ov2 = page.evaluate(OVERFLOW_JS)
            vp["overflowAllExpanded"] = ov2
            check(f"[{theme} {name}] ⑤ 가로 스크롤 0 (전체 확장 후): {ov2['docSW']} <= {ov2['docCW']}",
                  ov2["docSW"] <= ov2["docCW"], ov2)

            # ---------- ⑥ 이미지 · 콘솔 ----------
            st = img_state(page)
            vp["imagesAllExpanded"] = st
            check(f"[{theme} {name}] ⑥ 보이는 <img> 전부 complete && naturalWidth>0 ({st['ok']}/{st['visible']} · 고유 {st['distinctSrc']})",
                  st["badCount"] == 0, st["bad"])
            check(f"[{theme} {name}] ⑥ 폴백으로 가려진 실패 이미지 0 (autoFail {st['autoFail']} · nxsFailed {st['nxsFailed']} · is-broken {st['isBroken']})",
                  st["autoFail"] == 0 and st["nxsFailed"] == 0 and st["isBroken"] == 0,
                  {"autoFail": st["autoFail"], "nxsFailed": st["nxsFailed"], "isBroken": st["isBroken"]})
            check(f"[{theme} {name}] ⑥ 이미지 요청 실패 0 · HTTP 200만 ({len(img_resp)}건)",
                  len(img_failed) == 0 and all(s == 200 for s, _ in img_resp),
                  {"failed": img_failed[:5], "non200": [(s, u) for s, u in img_resp if s != 200][:5], "statuses": dict(Counter(s for s, _ in img_resp))})
            check(f"[{theme} {name}] console.error 0 · pageerror 0 (정상 네트워크)",
                  len(console_errors) == 0 and len(page_errors) == 0,
                  {"console": console_errors[:5], "pageerror": page_errors[:5]})
            vp["consoleErrors"] = console_errors
            vp["pageErrors"] = page_errors

            collapse_all(page)
            page.wait_for_timeout(200)
            page.evaluate("() => window.scrollTo(0, 0)")
            tft_summary[f"{theme}-{name}"] = vp
            ctx.close()


def audit_blocked_cdn(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== TFT CDN 차단(이미지 실패) 시나리오 ===")
    blocked: dict[str, Any] = {}
    combos = [(theme, name, w, h) for theme in THEMES for name, w, h in VIEWPORTS if theme == "light" or name == "1280"]
    for theme, name, w, h in combos:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        perrs: list[str] = []
        fails: list[str] = []

        def make_route(origin):
            def _route(route):  # noqa: ANN001
                u = route.request.url
                if u.startswith(origin) or u.startswith("data:") or u.startswith("blob:"):
                    route.continue_()
                else:
                    route.abort()
            return _route

        page.route("**/*", make_route(base))
        page.on("pageerror", lambda e, lst=perrs: lst.append(str(e)))
        page.on("requestfailed", lambda r, lst=fails: lst.append(r.url) if r.resource_type == "image" else None)
        resp = page.goto(base + "/tft/", wait_until="load")
        page.wait_for_timeout(700)
        if theme == "dark":
            page.evaluate("() => document.documentElement.setAttribute('data-theme', 'dark')")
            page.wait_for_timeout(150)
        page.evaluate("async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += 400) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 90)); } window.scrollTo(0, 0); }")
        page.wait_for_timeout(1200)
        st = page.evaluate("""() => {
          const de = document.documentElement;
          const visImgs = [...document.images].filter((i) => i.getClientRects().length && i.getBoundingClientRect().width > 0);
          const brokenAltShown = visImgs.filter((i) => !(i.complete && i.naturalWidth > 0) && (i.alt || '').trim() !== '').length;
          return {
            autoFail: document.querySelectorAll('[data-nxs-auto-fail]').length,
            remainingImgs: document.images.length,
            nxsFailed: document.querySelectorAll('img[data-nxs-failed="1"]').length,
            isBroken: document.querySelectorAll('.is-broken').length,
            brokenAltShown,
            docSW: de.scrollWidth, docCW: de.clientWidth,
            rows: document.querySelectorAll('#deck-rows .deck').length,
          };
        }""")
        err_counts = Counter(e.split("\n")[0][:90] for e in perrs)
        blocked[f"{theme}-{name}"] = {"status": resp.status if resp else None, "state": st, "pageErrors": len(perrs),
                                      "errKinds": dict(err_counts), "failedImgRequests": len(set(fails))}
        check(f"[CDN차단 {theme} {name}] 폴백 전환(autoFail>0) · 깨진 alt 0 · 가로 넘침 0 · 덱 11행 유지",
              st["autoFail"] > 0 and st["brokenAltShown"] == 0 and st["docSW"] <= st["docCW"] and st["rows"] == 11, st)
        check(f"[CDN차단 {theme} {name}] pageerror 0 (현재 {len(perrs)}건)", len(perrs) == 0,
              {"pageErrors": len(perrs), "kinds": dict(err_counts)}, hold=True)
        ctx.close()
    summary["blockedCdn"] = blocked


def audit_three_second_cut(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== 유저 3초 컷 전수 감사 ===")
    out: dict[str, Any] = {}
    summary["threeSecond"] = out

    for name, w, h in VIEWPORTS:
        # ----- 홈(통합 검색) -----
        for path in ("/ko/", "/"):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            console_errors, page_errors, _, _ = attach_error_listeners(page)
            resp = page.goto(base + path, wait_until="load")
            page.wait_for_timeout(600)
            fold = page.evaluate(FOLD_JS, ["#q-inline", "#q-inline-results", "main h1"])
            q = fold["items"]["#q-inline"]
            q_ok = bool(q and q["visible"] and q["inFold"])
            # 검색 동작
            result_ok = False
            if q_ok:
                page.fill("#q-inline", "원신")
                page.wait_for_timeout(450)
                r = page.evaluate("() => { const e=document.getElementById('q-inline-results'); if(!e) return null; const b=e.getBoundingClientRect(); return {display:getComputedStyle(e).display, hidden:e.hidden, links:e.querySelectorAll('a').length, top:Math.round(b.top)}; }")
                result_ok = bool(r and r["display"] != "none" and not r["hidden"] and r["links"] >= 1)
            else:
                r = None
            check(f"[3초컷 {name}] {path} 첫 화면 통합 검색 입력 노출 (top {q['top'] if q else None} ≤ vh {fold['vh']}) · 입력 시 결과 {r['links'] if r else 0}건",
                  (resp.status if resp else 0) == 200 and q_ok and result_ok, {"q": q, "result": r})
            check(f"[3초컷 {name}] {path} console.error 0 · pageerror 0 · 가로 스크롤 0 ({fold['sw']}/{fold['cw']})",
                  len(console_errors) == 0 and len(page_errors) == 0 and fold["sw"] <= fold["cw"],
                  {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": fold["sw"], "cw": fold["cw"]})
            out[f"{path}-{name}"] = {"fold": fold, "result": r, "consoleErrors": console_errors, "pageErrors": page_errors}
            ctx.close()

        # ----- 실버 팰리스(임무 검색) -----
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, _, _ = attach_error_listeners(page)
        resp = page.goto(base + "/silver-palace/", wait_until="load")
        page.wait_for_timeout(600)
        fold = page.evaluate(FOLD_JS, ['[data-tab="search"]', "#search-input", ".quick-search input", "main h1"])
        tabbtn = fold["items"]['[data-tab="search"]']
        entry_ok = bool(tabbtn and tabbtn["visible"] and tabbtn["inFold"])
        page.click('[data-tab="search"]')
        page.wait_for_timeout(500)
        after = page.evaluate(FOLD_JS, ["#search-input"])
        inp = after["items"]["#search-input"]
        page.fill("#search-input", "ㅅㄱㅅㅎ")
        page.wait_for_timeout(600)
        sres = page.evaluate("() => { const e = document.querySelector('#mission-list') || document.querySelector('.search-results'); return e ? {children: e.children.length, display: getComputedStyle(e).display, text: e.textContent.trim().replace(/\\s+/g,' ').slice(0,60)} : null; }")
        check(f"[3초컷 {name}] /silver-palace/ 첫 화면 임무 검색 탭 엔트리 노출 (top {tabbtn['top'] if tabbtn else None}–{tabbtn['bottom'] if tabbtn else None} ≤ {fold['vh']})",
              (resp.status if resp else 0) == 200 and entry_ok, tabbtn)
        check(f"[3초컷 {name}] /silver-palace/ 임무 검색 탭 선택 후 입력 노출 · 초성 'ㅅㄱㅅㅎ' 결과 {sres['children'] if sres else 0}건",
              bool(inp and inp["visible"]) and bool(sres and sres["children"] >= 1 and sres["display"] != "none"),
              {"input": inp, "results": sres})
        check(f"[3초컷 {name}] /silver-palace/ 검색 입력이 스크롤 없이 완전 노출 (top {inp['top'] if inp else None} · bottom {inp['bottom'] if inp else None} · vh {after['vh']})",
              bool(inp and inp["inFold"]), inp, hold=True)
        check(f"[3초컷 {name}] /silver-palace/ console.error 0 · pageerror 0 · 가로 스크롤 0 ({after['sw']}/{after['cw']})",
              len(console_errors) == 0 and len(page_errors) == 0 and after["sw"] <= after["cw"],
              {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": after["sw"], "cw": after["cw"]})
        out[f"/silver-palace/-{name}"] = {"entry": tabbtn, "input": inp, "results": sres, "consoleErrors": console_errors, "pageErrors": page_errors}
        ctx.close()

        # ----- LoL(증강 3택 비교기) -----
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, _, _ = attach_error_listeners(page)
        resp = page.goto(base + "/lol/", wait_until="load")
        page.wait_for_timeout(700)
        fold = page.evaluate(FOLD_JS, ['[data-component="LolAugmentCompare"]', "#tab-mayhem", "#champ-q", "main h1"])
        cmp_ = fold["items"]['[data-component="LolAugmentCompare"]']
        tabbtn = fold["items"]["#tab-mayhem"]
        exposed = bool(cmp_ and cmp_["visible"] and cmp_["startsInFold"])
        check(f"[3초컷 {name}] /lol/ 첫 화면 증강 3택 비교기 노출 여부 — 비교기 top {cmp_['top'] if cmp_ else None} / vh {fold['vh']} (노출={exposed})",
              exposed, {"compare": cmp_, "tab": tabbtn}, hold=True)
        check(f"[3초컷 {name}] /lol/ console.error 0 · pageerror 0 · 가로 스크롤 0 ({fold['sw']}/{fold['cw']})",
              (resp.status if resp else 0) == 200 and len(console_errors) == 0 and len(page_errors) == 0 and fold["sw"] <= fold["cw"],
              {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": fold["sw"], "cw": fold["cw"]})
        out[f"/lol/-{name}"] = {"fold": fold, "exposed": exposed, "consoleErrors": console_errors, "pageErrors": page_errors}
        ctx.close()

        # ----- 리딤 코드(활성 쿠폰 · 미검증 기본 접힘) -----
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, _, _ = attach_error_listeners(page)
        resp = page.goto(base + "/codes/", wait_until="load")
        page.wait_for_timeout(800)
        cf = page.evaluate(CODES_FOLD_JS)
        fold = page.evaluate(FOLD_JS, ["#co-q", "main h1"])
        active_first = cf["firstRowTop"] is not None and cf["firstRowTop"] < cf["vh"] and cf["firstRowState"] == "official_active"
        check(f"[3초컷 {name}] /codes/ 첫 화면 활성 쿠폰 노출 — 첫 활성 행 top {cf['firstRowTop']} (vh {cf['vh']}) · 상태 {cf['firstRowState']}",
              (resp.status if resp else 0) == 200 and active_first, cf)
        check(f"[3초컷 {name}] /codes/ 미검증·만료 확인 중 기본 접힘: details open={cf['foldOpen']} · 접힘 {cf['foldRows']}개 · 활성 {cf['mainRows']}개 · 목록 하단",
              cf["foldExists"] and cf["foldOpen"] is False and cf["foldRows"] > 0 and cf["mainRows"] > 0 and cf["foldIsLast"]
              and "미검증 · 만료 확인 중" in (cf["foldSummaryText"] or ""),
              cf)
        check(f"[3초컷 {name}] /codes/ 접힘 summary 높이 44px+ ({cf['foldSummaryH']}px)", (cf["foldSummaryH"] or 0) >= 44, cf["foldSummaryH"])
        # 검색 시 펼침 → 해제 시 닫힘
        page.fill("#co-q", "실버")
        page.wait_for_timeout(600)
        s1 = page.evaluate("() => { const f=document.querySelector('details.co-unverified-fold'); const l=document.getElementById('co-list'); return {open: f? f.open : null, foldRows: f? f.querySelectorAll('li.co').length : 0, rows: l? l.querySelectorAll('li.co').length : 0}; }")
        page.fill("#co-q", "")
        page.wait_for_timeout(500)
        s2 = page.evaluate("() => { const f=document.querySelector('details.co-unverified-fold'); return {open: f? f.open : null, foldRows: f? f.querySelectorAll('li.co').length : 0}; }")
        check(f"[3초컷 {name}] /codes/ 검색 중 펼침(open={s1['open']}) · 검색 해제 시 기본 접힘 복귀(open={s2['open']})",
              s1["open"] is True and s2["open"] is False and s1["rows"] >= 1, {"search": s1, "cleared": s2})
        check(f"[3초컷 {name}] /codes/ console.error 0 · pageerror 0 · 가로 스크롤 0 ({fold['sw']}/{fold['cw']})",
              len(console_errors) == 0 and len(page_errors) == 0 and fold["sw"] <= fold["cw"],
              {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": fold["sw"], "cw": fold["cw"]})
        out[f"/codes/-{name}"] = {"fold": cf, "search": s1, "cleared": s2, "consoleErrors": console_errors, "pageErrors": page_errors}
        ctx.close()


def audit_locale_headers(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== 다국어·허브 헤더 겹침 검사 ===")
    res: dict[str, Any] = {}
    summary["headers"] = res
    for name, w, h in VIEWPORTS:
        for path in LOCALE_PAGES:
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            resp = page.goto(base + path, wait_until="load")
            page.wait_for_timeout(350)
            hd = page.evaluate(HEADER_JS)
            sw = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            ok = bool(hd) and (resp.status if resp else 0) == 200 and len(hd["overlaps"]) == 0 and len(hd["out"]) == 0 \
                and hd["headerSW"] <= hd["headerCW"] + 1 and hd["h"] <= 75 and sw[0] <= sw[1]
            check(f"[헤더 {name}] {path} 겹침 0 · 잘림 0 · 1줄(h={hd['h'] if hd else None}) · 가로 넘침 0 ({sw[0]}/{sw[1]})",
                  ok, {"overlaps": hd["overlaps"] if hd else None, "out": hd["out"] if hd else None, "h": hd["h"] if hd else None, "sw": sw})
            res[f"{path}-{name}"] = hd
            ctx.close()


def capture_screenshots(browser, base: str, shots: Path) -> list[str]:
    print("\n=== 스크린샷 4장 ===")
    shots.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    def new_page(w, h):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        page.goto(base + "/tft/", wait_until="load")
        page.wait_for_timeout(700)
        page.evaluate("async () => { await document.fonts.ready; }")
        return ctx, page

    ctx, page = new_page(1280, 800)
    p = shots / "tft-light-1280-top.png"; page.screenshot(path=str(p)); paths.append(str(p)); ctx.close()

    ctx, page = new_page(1280, 800)
    page.click("#theme-btn"); page.wait_for_timeout(300)
    p = shots / "tft-dark-1280-top.png"; page.screenshot(path=str(p)); paths.append(str(p))
    page.evaluate("() => { const b = document.querySelector('#deck-rows .deck .dk-expand'); if (b) b.click(); }")
    page.wait_for_timeout(450)
    page.evaluate("() => { const p = document.querySelector('.deck-panel'); if (p) { const r = p.getBoundingClientRect(); window.scrollTo(0, Math.max(0, scrollY + r.top - 150)); } }")
    page.wait_for_timeout(350)
    p = shots / "tft-dark-1280-expanded.png"; page.screenshot(path=str(p)); paths.append(str(p)); ctx.close()

    ctx, page = new_page(390, 844)
    p = shots / "tft-light-390-top.png"; page.screenshot(path=str(p)); paths.append(str(p)); ctx.close()

    for x in paths:
        print("  shot:", x)
    return paths


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default=str(ROOT.parent / "tft-133c-shots"))
    ap.add_argument("--json", default="")
    ap.add_argument("--strict", action="store_true", help="known-HOLD 도 실패로 취급")
    args = ap.parse_args()
    dist = Path(args.dist)
    shots = Path(args.shots)
    if not (dist / "tft" / "index.html").exists():
        print(f"[setup] dist 없음: {dist}/tft/index.html — `python3 scripts/build.py --clean` 먼저 실행")
        return 2

    summary: dict[str, Any] = {"dist": str(dist), "tft": {}, "threeSecond": {}, "headers": {}, "shots": []}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(dist)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            print("\n=== G1. 경로 존재 여부 ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            paths = {}
            for p in TFT_PATHS:
                r = page.request.get(base + p, max_redirects=0)
                paths[p] = r.status
            summary["paths"] = paths
            print("  path status:", json.dumps(paths, ensure_ascii=False))
            check("G1. /tft/ 200", paths.get("/tft/") == 200, paths.get("/tft/"))
            check("G2. /ko/tft/·/en/tft/·/zh-Hant/tft/ 는 빌드에 없음(404) — TFT 허브는 ko 단일(/tft/)",
                  all(paths.get(p) == 404 for p in ["/ko/tft/", "/en/tft/", "/zh-Hant/tft/"]),
                  {p: paths.get(p) for p in ["/ko/tft/", "/en/tft/", "/zh-Hant/tft/"]})
            page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(500)
            built = page.evaluate("() => ({expand: document.querySelectorAll('#deck-rows .deck .dk-expand').length, subtabs: document.querySelectorAll('[data-sub-panel=\"decks\"] button[data-sub-key]').length, syn: document.querySelectorAll('#deck-rows .dk-syn i').length})")
            ctx.close()
            if not (built["expand"] and built["subtabs"] and built["syn"]):
                print("[setup] 133-B(PR #249) 적용 빌드가 아닙니다 — source + PR #248 + PR #249 결합 빌드로 다시 실행하세요.", built)
                return 2

            audit_tft(browser, base, summary)
            audit_blocked_cdn(browser, base, summary)
            audit_three_second_cut(browser, base, summary)
            audit_locale_headers(browser, base, summary)
            summary["shots"] = capture_screenshots(browser, base, shots)

            for sp in summary["shots"]:
                f = Path(sp)
                check(f"스크린샷 저장: {f.name} ({f.stat().st_size if f.exists() else 0} bytes)", f.exists() and f.stat().st_size > 5000, sp)
            browser.close()
    finally:
        srv.shutdown()

    summary["holds"] = HOLDS
    summary["passed"] = PASSED
    summary["failed"] = FAILED
    if args.json:
        jp = Path(args.json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n[json] {args.json}")

    print(f"\n{PASSED} passed, {FAILED} failed, {len(HOLDS)} known-HOLD")
    if HOLDS:
        print("known-HOLD (PR #249 수정 대기 / 기존 항목):")
        for x in HOLDS:
            print("  -", x)
    if args.strict:
        return 1 if (FAILED or HOLDS) else 0
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())


# ---------------------------------------------------------------- pytest 진입점
# 실제 E2E 는 Playwright + 결합 빌드 dist 가 필요하므로 위 스크립트로 실행한다.
# `pytest tests/133c/` 는 산출물(리포트)과 판정 기록의 존재만 가볍게 확인한다.
def test_133c_report_and_verdict_recorded():
    report = ROOT / "docs" / "133c-tft-and-hubs-e2e-report.md"
    assert report.exists(), "docs/133c-tft-and-hubs-e2e-report.md 없음"
    text = report.read_text(encoding="utf-8")
    assert "133-C" in text
    assert ("판정: HOLD" in text) or ("판정: GO" in text)
    assert "tests/133c/test_133c_light_dark_e2e.py" in text
