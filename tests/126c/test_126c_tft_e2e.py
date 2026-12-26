#!/usr/bin/env python3
"""126-C TFT 전면 개편(126-B · PR #240) — 실브라우저 4뷰포트 · 이미지 · 겹침 E2E 검증.

대상: `/tft/` (NEXA 롤토체스 허브, 126-B MetaTFT식 전면 리디자인 반영 빌드)

실행:
    python3 tests/126c/test_126c_tft_e2e.py \
        --dist <126-B 결합 빌드 dist 경로> [--shots 폴더] [--json 결과.json] [--strict]

검증 항목
1. 경로: `/tft/` 200 · 브리프의 `/ko/tft/`·`/en/tft/`·`/zh-Hant/tft/` 는 빌드에 없음(404) → 단일 ko 허브임을 기록
2. 4뷰포트(360×800 / 390×844 / 768×1024 / 1280×800) 실측
   - 첫 화면(스크롤 0)에서 1티어(S) 덱 첫 행이 뷰포트 안에 온전히 노출
   - 가로 스크롤(`scrollWidth <= clientWidth`) 0건 — 문서·행·아코디언 패널·보드
   - 테이블 헤더 vs 행 열 개수·지표 라벨 일치 (126-D: 126-A win 데이터로 1등 열·정렬 노출 — 헤더·행·정렬 일관)
   - 아코디언 확장 후 4×7 배치 보드: 초상화-이름·성급·아이템 겹침 0, 셀 넘침/잘림 측정
   - 검색(일반·초성·0건) · 티어/운영/특성 필터 · 정렬 · 비교(최대 3) · 초기화
   - 모든 보이는 `<img>`: complete && naturalWidth > 0, 폴백(`data-nxs-auto-fail`, `img[data-nxs-failed]`, `.is-broken`) 0
   - console.error 0 · pageerror 0
3. 전체 탭 이미지 감사(1280): 덱 11종 전체 아코디언 확장 보드 · 아이템 4개 서브패널 · 증강 · 가이드 · 덱 상세 모달
4. CDN 차단(이미지 실패) 폴백 시나리오: 폴백 UI 동작·레이아웃 유지 + **pageerror 0** (인라인 onerror 런타임 에러 검출)
5. 스크린샷 4장(1280/390 top·expanded) 저장

종료 코드: 0 = 예상 외 실패 없음(HOLD 는 known-hold 로 집계) · 1 = 실패 · 2 = 126-B 미적용 빌드
`--strict` 를 주면 known-hold 도 실패로 취급한다(126-B 수정 후 재검증용).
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
# 브리프가 나열한 경로 + 실제 빌드 경로(+ 소문자 zh-hant 변형)
BRIEF_PATHS = ["/tft/", "/ko/tft/", "/en/tft/", "/zh-Hant/tft/", "/zh-hant/tft/"]
VIEWPORTS = [("360", 360, 800), ("390", 390, 844), ("768", 768, 1024), ("1280", 1280, 800)]

PASSED = 0
FAILED = 0
HOLDS: list[str] = []
SHOT_NAMES = {360: "360", 390: "390", 768: "768", 1280: "1280"}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def check(name: str, cond: bool, detail: Any = "", hold: bool = False, holds: list[str] | None = None) -> bool:
    """PASS/FAIL 출력. hold=True 이면 실패 시 known-HOLD 로 분류(126-B 수정 대기 항목)."""
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"PASS {name}" + (f" — {detail}" if detail != "" else ""))
        return True
    if hold:
        HOLDS.append(name)
        if holds is not None:
            holds.append(name)
        print(f"HOLD {name} {detail}")
        return False
    FAILED += 1
    print(f"FAIL {name} {detail}")
    return False


# ---------------------------------------------------------------- JS 측정식

VISIBLE_IMGS_JS = r"""() => {
  const vis = (i) => {
    if (!i.getClientRects || !i.getClientRects().length) return false;
    const r = i.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(i);
    return cs.display !== 'none' && cs.visibility !== 'hidden';
  };
  const imgs = [...document.images].filter(vis);
  const bad = imgs.filter((i) => !(i.complete && i.naturalWidth > 0));
  const srcs = new Set(imgs.map((i) => i.currentSrc || i.src));
  const ext = [...srcs].filter((s) => !s.startsWith(location.origin));
  return {
    total: document.images.length,
    visible: imgs.length,
    ok: imgs.length - bad.length,
    bad: bad.slice(0, 20).map((i) => ({
      src: i.src, alt: i.alt, complete: i.complete, nw: i.naturalWidth,
      loading: i.loading, par: (i.parentNode && i.parentNode.className) || '',
    })),
    badCount: bad.length,
    distinctSrc: srcs.size,
    extSrc: ext.length,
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

FOLD_JS = r"""() => {
  const rows = [...document.querySelectorAll('#deck-rows .deck')];
  const r0 = rows[0];
  const b = r0.getBoundingClientRect();
  const cb = document.querySelector('.tft-controlbar');
  const cbr = cb ? cb.getBoundingClientRect() : null;
  return {
    scrollY: Math.round(window.scrollY),
    vh: window.innerHeight,
    firstTop: Math.round(b.top), firstBottom: Math.round(b.bottom),
    firstTier: r0.querySelector('.tier') ? r0.querySelector('.tier').textContent.trim() : null,
    firstName: r0.querySelector('.dk-name strong') ? r0.querySelector('.dk-name strong').textContent.trim() : null,
    fullyVisible: b.top >= 0 && b.bottom <= window.innerHeight,
    visibleRows: rows.filter((r) => {
      const x = r.getBoundingClientRect();
      return x.top < window.innerHeight && x.bottom > 0;
    }).length,
    controlbarBottom: cbr ? Math.round(cbr.bottom) : null,
    rowCount: rows.length,
  };
}"""

OVERFLOW_JS = r"""() => {
  const de = document.documentElement;
  const body = document.body;
  const rowOver = [...document.querySelectorAll('#deck-rows .deck')]
    .filter((e) => e.scrollWidth > e.clientWidth + 1).length;
  const panel = document.querySelector('.deck-panel');
  const board = panel ? panel.querySelector('.board') : null;
  return {
    docSW: de.scrollWidth, docCW: de.clientWidth,
    bodySW: body.scrollWidth,
    rowOver,
    panelSW: panel ? panel.scrollWidth : null, panelCW: panel ? panel.clientWidth : null,
    boardSW: board ? board.scrollWidth : null, boardCW: board ? board.clientWidth : null,
    maxEl: (() => {
      // 문서 폭을 넘는 요소(가시) 최대치 — 진단용
      let worst = null;
      for (const el of document.querySelectorAll('#main *')) {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.right > de.clientWidth + 1) {
          if (!worst || r.right > worst.right) worst = { right: Math.round(r.right), tag: el.tagName + '.' + (el.className || '') };
        }
      }
      return worst;
    })(),
  };
}"""

HEADER_JS = r"""() => {
  const head = document.querySelector('.deck-head');
  const hs = head ? [...head.children].map((e) => getComputedStyle(e).gridArea) : [];
  const statSpans = [...document.querySelectorAll('#deck-head-stats > span')].map((s) => s.textContent.trim());
  const rows = [...document.querySelectorAll('#deck-rows .deck')];
  const r0 = rows[0];
  const rowKids = r0 ? [...r0.children].map((e) => e.className.split(' ')[0]) : [];
  const rowAreas = r0 ? [...r0.children].map((e) => getComputedStyle(e).gridArea.split(' ')[0]) : [];
  const statLabels = rows.map((r) => [...r.querySelectorAll('.dk-stat span')].map((s) => s.textContent.trim()).join('|'));
  const statCounts = rows.map((r) => r.querySelectorAll('.dk-stat').length);
  const sortOpts = [...document.querySelectorAll('#deck-sort option')].map((o) => o.value);
  const D = JSON.parse(document.getElementById('tft-data').textContent);
  const hasWin = D.decks.some((d) => d.stats && d.stats.win);
  return {
    headDisplay: head ? getComputedStyle(head).display : null,
    headCount: head ? head.children.length : 0,
    headAreas: hs,
    statSpans,
    rowCount: rows.length,
    rowKids, rowAreas,
    rowAreaCounts: rows.map((r) => r.children.length),
    statLabels: [...new Set(statLabels)],
    statCounts: [...new Set(statCounts)],
    sortOpts,
    hasWin,
    hasHeaderWin: statSpans.includes('1등') || statSpans.includes('1등률'),
    hasSortWin: sortOpts.includes('win'),
    deckDataStatsKeys: [...new Set(D.decks.flatMap((d) => Object.keys(d.stats || {})))].sort(),
    unitCostPresent: D.decks.some((d) => d.units.some((u) => u.cost !== undefined && u.cost !== null)),
  };
}"""

EXPAND_JS = r"""() => {
  const btn = document.querySelector('#deck-rows .deck .dk-expand');
  if (!btn) return { none: true };
  btn.click();
  return { clicked: btn.getAttribute('data-expand') };
}"""

BOARD_JS = r"""() => {
  const panel = document.querySelector('.deck-panel');
  if (!panel) return { none: true };
  const board = panel.querySelector('.board');
  if (!board) return { noBoard: true };
  const rows = [...board.querySelectorAll('.brow')];
  const inter = (a, b) => !(a.right <= b.left + 0.5 || b.right <= a.left + 0.5 || a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5);
  const outOf = (r, cr) => r.left < cr.left - 0.5 || r.right > cr.right + 0.5 || r.top < cr.top - 0.5 || r.bottom > cr.bottom + 0.5;
  const cells = [];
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
    cells.push({ n: unitName, cw: Math.round(cr.width), over, capDisp });
  }));
  const br = board.getBoundingClientRect();
  const imgs = [...board.querySelectorAll('img')];
  return {
    rowCount: rows.length,
    rowCells: rows.map((r) => r.children.length),
    onCells, overlap, cellOver, maxOver, capShown, capClip, outBox, onNoIco,
    problems: problems.slice(0, 25),
    imgs: imgs.length,
    imgsBad: imgs.filter((i) => !(i.complete && i.naturalWidth > 0)).length,
    boardW: Math.round(br.width), boardH: Math.round(br.height),
    boardSW: board.scrollWidth, boardCW: board.clientWidth,
    cells,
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
      if ((itr && (itr.left < cr.left - 0.5 || itr.right > cr.right + 0.5))) outBox++;
    }
  }
  return { boards: boards.length, boardsBad, cells, onCells, overlap, cellOver, maxOver, capShown, capClip, outBox,
           clips: clips.slice(0, 20), overs: [...new Set(overs)].slice(0, 12) };
}"""

INTERACT_JS = r"""() => {
  const rows = () => [...document.querySelectorAll('#deck-rows .deck')];
  const info = () => rows().map((r) => ({
    tier: r.querySelector('.tier') ? r.querySelector('.tier').textContent.trim() : '',
    name: r.querySelector('.dk-name strong') ? r.querySelector('.dk-name strong').textContent.trim() : '',
    tempo: r.querySelector('.dk-tempo') ? r.querySelector('.dk-tempo').textContent.trim() : '',
    syn: r.querySelector('.dk-syn') ? (r.querySelector('.dk-syn').getAttribute('aria-label') || '') : '',
    stats: [...r.querySelectorAll('.dk-stat b')].map((b) => b.textContent.trim()),
    cmp: r.querySelector('.dk-cmp') ? r.querySelector('.dk-cmp').getAttribute('aria-pressed') : null,
    exp: r.querySelector('.dk-expand') ? r.querySelector('.dk-expand').getAttribute('aria-expanded') : null,
  }));
  const out = {};
  const q = document.getElementById('deck-q');
  const fire = (el, type) => el.dispatchEvent(new Event(type, { bubbles: true }));

  // 1) 일반 검색
  q.value = '애쉬'; fire(q, 'input'); out.searchNormal = info();
  q.value = 'ㅇㅅ'; fire(q, 'input'); out.searchChosung = info();
  q.value = '없는덱zzz'; fire(q, 'input');
  out.searchEmpty = { rows: rows().length, empty: !!document.querySelector('#deck-rows .empty'),
                      emptyText: (document.querySelector('#deck-rows .empty') || {}).textContent || '' };
  const resetInEmpty = document.querySelector('#deck-rows .empty .deck-reset');
  if (resetInEmpty) resetInEmpty.click(); else resetDeckFilters();
  out.afterEmptyReset = rows().length;

  // 2) 티어 필터
  const sChip = document.querySelector('#tier-filters .chip[data-tier="S"]');
  if (sChip) sChip.click();
  const sChip2 = document.querySelector('#tier-filters .chip[data-tier="S"]');
  out.tierS = { rows: info(), pressed: sChip2 ? sChip2.getAttribute('aria-pressed') : null,
                count: (document.getElementById('deck-count') || {}).textContent };
  const aChip = document.querySelector('#tier-filters .chip[data-tier="A"]');
  if (aChip) aChip.click();
  out.tierA = info();
  const resetBtn = document.getElementById('deck-reset');
  out.resetVisibleDuringFilter = resetBtn ? !resetBtn.hidden : null;
  if (resetBtn) resetBtn.click();
  out.afterTierReset = rows().length;

  // 3) 운영(템포) 필터
  const tempo = document.querySelector('#tempo-filters .chip[data-tempo="리롤"]');
  if (tempo) tempo.click();
  out.tempoReroll = info();
  if (document.getElementById('deck-reset')) document.getElementById('deck-reset').click();
  out.afterTempoReset = rows().length;

  // 4) 특성 필터
  const sel = document.getElementById('trait-select');
  let trait = null;
  if (sel && sel.options.length > 1) {
    trait = sel.options[1].value;
    sel.value = trait; fire(sel, 'change');
  }
  out.trait = { trait, rows: info() };
  if (sel) { sel.value = '전체'; fire(sel, 'change'); }
  out.afterTraitReset = rows().length;

  // 5) 정렬
  const sort = document.getElementById('deck-sort');
  sort.value = 'avg'; fire(sort, 'change'); out.sortAvg = info().map((r) => r.stats[0]);
  sort.value = 'pick'; fire(sort, 'change'); out.sortPick = info().map((r) => r.stats[1]);
  sort.value = 'win'; fire(sort, 'change'); out.sortWin = info().map((r) => r.stats[2]);
  sort.value = 'top4'; fire(sort, 'change'); out.sortTop4 = info().map((r) => r.stats[3]);
  sort.value = 'tier'; fire(sort, 'change'); out.sortTier = info().map((r) => r.tier);
  out.sortOpts = [...sort.options].map((o) => o.value);

  // 6) 비교(최대 3)
  const cmpClick = (i) => { const b = document.querySelectorAll('#deck-rows .dk-cmp')[i]; if (b) b.click(); };
  cmpClick(0); cmpClick(1);
  out.cmp2 = {
    hidden: document.getElementById('deck-compare').hidden,
    th: document.querySelectorAll('#deck-compare .dc-table thead th').length,
    pressed: info().filter((r) => r.cmp === 'true').length,
    hint: (document.querySelector('#deck-compare .dc-hint') || {}).textContent || '',
  };
  cmpClick(2);
  out.cmp3 = {
    hidden: document.getElementById('deck-compare').hidden,
    th: document.querySelectorAll('#deck-compare .dc-table thead th').length,
    pressed: info().filter((r) => r.cmp === 'true').length,
    bestCells: document.querySelectorAll('#deck-compare .is-best').length,
  };
  cmpClick(3);
  out.cmp4 = {
    pressed: info().filter((r) => r.cmp === 'true').length,
    th: document.querySelectorAll('#deck-compare .dc-table thead th').length,
  };
  const clear = [...document.querySelectorAll('#deck-compare .dc-head button')].find((b) => b.textContent.includes('비우기'));
  if (clear) clear.click();
  out.cmpCleared = {
    hidden: document.getElementById('deck-compare').hidden,
    pressed: info().filter((r) => r.cmp === 'true').length,
  };
  out.finalRows = rows().length;
  return out;
}"""


CONTRAST_JS = r"""(sels) => {
  const parse = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map((x) => parseFloat(x)); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b); const hi = Math.max(l1, l2), lo = Math.min(l1, l2); return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100; };
  const bgOf = (el) => { let e = el; while (e) { const cs = getComputedStyle(e); const c = parse(cs.backgroundColor); if (c && c.a > 0.5) return c; e = e.parentElement; } return { r: 255, g: 255, b: 255, a: 1 }; };
  const out = { theme: document.documentElement.getAttribute('data-theme'), items: {} };
  for (const [k, sel] of Object.entries(sels)) {
    const el = document.querySelector(sel);
    if (!el) { out.items[k] = null; continue; }
    const cs = getComputedStyle(el); const fg = parse(cs.color); const bg = bgOf(el);
    out.items[k] = { contrast: ratio(fg, bg), color: cs.color, bg: `rgb(${bg.r},${bg.g},${bg.b})`, fs: cs.fontSize };
  }
  return out;
}"""

CONTRAST_SELS = {
    "deck-name": "#deck-rows .deck .dk-name strong",
    "deck-rank": "#deck-rows .deck .dk-rank",
    "tier-badge": "#deck-rows .deck .tier",
    "stat-val": "#deck-rows .deck .dk-stat b",
    "stat-label": "#deck-rows .deck .dk-stat span",
    "head-span": ".deck-head > span",
}

def num(v: str) -> float:
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
    return float(m.group(0)) if m else float("nan")


def scroll_through(page, step: int = 380) -> None:
    page.evaluate(SCROLL_THROUGH_JS, step)
    try:
        page.wait_for_function(WAIT_VISIBLE_IMGS_JS, timeout=8000)
    except Exception:  # noqa: BLE001 — 타임아웃 시 아래 이미지 검사에서 실패로 잡힌다
        pass
    page.wait_for_timeout(150)


def img_state(page) -> dict:
    try:
        page.wait_for_function(WAIT_VISIBLE_IMGS_JS, timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(120)
    return page.evaluate(VISIBLE_IMGS_JS)


def check_images(label: str, st: dict, holds: list[str]) -> None:
    check(f"{label}: 보이는 <img> 전부 complete && naturalWidth>0 ({st['ok']}/{st['visible']}, 고유 {st['distinctSrc']})",
          st["badCount"] == 0, st["bad"])
    check(f"{label}: 폴백으로 가려진 실패 이미지 0 (autoFail {st['autoFail']} · nxsFailed {st['nxsFailed']} · is-broken {st['isBroken']})",
          st["autoFail"] == 0 and st["nxsFailed"] == 0 and st["isBroken"] == 0,
          {"autoFail": st["autoFail"], "nxsFailed": st["nxsFailed"], "isBroken": st["isBroken"]}, hold=False)
    return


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default=str(ROOT.parent / "tft-126c-shots"))
    ap.add_argument("--json", default="")
    ap.add_argument("--strict", action="store_true", help="known-HOLD 도 실패로 취급")
    args = ap.parse_args()
    dist = Path(args.dist)
    shots = Path(args.shots)
    if not (dist / "tft" / "index.html").exists():
        print(f"[setup] dist 없음: {dist}/tft/index.html — `python3 scripts/build.py --clean` 먼저 실행")
        return 2

    summary: dict[str, Any] = {
        "dist": str(dist), "viewports": {}, "global": {}, "holds": [], "notes": {},
    }

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(dist)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            # ---------- G1/G2: 경로·빌드 상태 (브리프 경로 포함) ----------
            print("\n=== G1. 경로 존재 여부 (브리프: /ko/tft/, /en/tft/, /zh-Hant/tft/) ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            paths = {}
            for p in BRIEF_PATHS:
                r = page.request.get(base + p, max_redirects=0)
                paths[p] = r.status
            summary["global"]["paths"] = paths
            print("  path status:", json.dumps(paths, ensure_ascii=False))
            check("G1. /tft/ 200", paths.get("/tft/") == 200, paths.get("/tft/"))
            check("G2. 브리프의 /ko/tft/·/en/tft/·/zh-Hant/tft/ 는 빌드에 없음(404) — ko 단일 허브(/tft/)",
                  all(paths.get(p) == 404 for p in ["/ko/tft/", "/en/tft/", "/zh-Hant/tft/"]),
                  {p: paths.get(p) for p in ["/ko/tft/", "/en/tft/", "/zh-Hant/tft/"]})
            resp = page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(500)
            redesigned = page.evaluate("() => document.querySelectorAll('#deck-rows .deck .dk-expand').length > 0")
            ctx.close()
            if not redesigned:
                print("[setup] 이 빌드는 126-B(PR #240) 전면 개편 전 페이지입니다 — source+PR #240 결합 빌드로 다시 실행하세요.")
                return 2
            # HTML 안의 hreflang 대체 링크
            html = (dist / "tft" / "index.html").read_text(encoding="utf-8")
            alts = re.findall(r'<link rel="alternate"[^>]*hreflang="([^"]+)"', html)
            summary["global"]["hreflang"] = alts
            check("G2b. hreflang alternate 는 ko + x-default 뿐 (로컬라이즈 TFT 없음)", sorted(alts) == ["ko", "x-default"], alts)

            # ---------- 뷰포트별 실측 ----------
            for name, w, h in VIEWPORTS:
                print(f"\n=== [{name}x{h}] /tft/ ===")
                vp: dict[str, Any] = {"w": w, "h": h, "holds": []}
                holds = vp["holds"]
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                console_errors: list[str] = []
                page_errors: list[str] = []
                img_failed: list[str] = []
                img_resp: list[tuple[int, str]] = []
                page.on("console", lambda m, lst=console_errors: lst.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e, lst=page_errors: lst.append(str(e)))
                page.on("requestfailed", lambda r, lst=img_failed: lst.append(r.url) if r.resource_type == "image" else None)
                page.on("response", lambda r, lst=img_resp: lst.append((r.status, r.url)) if r.request.resource_type == "image" else None)

                resp = page.goto(base + "/tft/", wait_until="load")
                page.wait_for_timeout(600)
                check(f"[{name}] /tft/ 로드 200 · 덱 11행 렌더", (resp.status if resp else 0) == 200 and page.locator("#deck-rows .deck").count() == 11,
                      {"status": resp.status if resp else None, "rows": page.locator("#deck-rows .deck").count()})

                # 1) 첫 화면(스크롤 0) S티어 덱 노출
                fold = page.evaluate(FOLD_JS)
                vp["fold"] = fold
                check(f"[{name}] 첫 화면(스크롤 0): S티어 첫 덱 행이 뷰포트 안에 온전히 노출",
                      fold["scrollY"] == 0 and fold["fullyVisible"] and fold["firstTier"] == "S" and bool(fold["firstName"]),
                      fold)
                check(f"[{name}] 첫 화면에 컨트롤 바(검색·필터) 노출", fold["controlbarBottom"] is not None and fold["controlbarBottom"] <= h,
                      {"controlbarBottom": fold["controlbarBottom"], "vh": h})
                vp["visibleRows"] = fold["visibleRows"]

                # 2) 가로 스크롤 0 (초기)
                ov0 = page.evaluate(OVERFLOW_JS)
                vp["overflowInitial"] = ov0
                check(f"[{name}] 가로 스크롤 0 (초기): {ov0['docSW']} <= {ov0['docCW']}",
                      ov0["docSW"] <= ov0["docCW"] and ov0["bodySW"] <= ov0["docCW"] and ov0["rowOver"] == 0, ov0)

                # 3) 초기 상태 이미지 감사 (스크롤로 lazy 이미지 전부 로드)
                scroll_through(page)
                st0 = img_state(page)
                vp["imagesDecks"] = st0
                check_images(f"[{name}] 덱 목록", st0, holds)
                vp["imageResponses"] = dict(Counter(s for s, _ in img_resp))

                # 4) 테이블 헤더 vs 행 열 정합성
                hd = page.evaluate(HEADER_JS)
                vp["header"] = hd
                check(f"[{name}] 행마다 7개 셀(등급·덱·유닛·아이템·지표·비교·펼치기) 렌더", hd["rowAreaCounts"] == [7] * hd["rowCount"], hd["rowAreaCounts"])
                if w >= 1181:
                    check(f"[{name}] 테이블 헤더 표시 · 헤더 7열 == 행 7열 · 지표 라벨 일치",
                          hd["headDisplay"] != "none" and hd["headCount"] == 7 and hd["headAreas"] == hd["rowAreas"]
                          and hd["statLabels"] == ["|".join(hd["statSpans"])],
                          {"headDisplay": hd["headDisplay"], "headCount": hd["headCount"], "headAreas": hd["headAreas"],
                           "rowAreas": hd["rowAreas"], "statSpans": hd["statSpans"], "statLabels": hd["statLabels"]})
                else:
                    check(f"[{name}] 1180px 이하: 헤더는 반응형 설계로 숨김(display:none) · 지표 라벨/개수는 헤더와 동일",
                          hd["headDisplay"] == "none" and hd["statLabels"] == ["|".join(hd["statSpans"])] and hd["statCounts"] == [len(hd["statSpans"])],
                          {"headDisplay": hd["headDisplay"], "statSpans": hd["statSpans"], "statLabels": hd["statLabels"], "statCounts": hd["statCounts"]})
                check(f"[{name}] 126-A win 데이터로 4대 지표(평균 등수·픽률·1등·순방) 열·정렬 노출: hasWin=True · 헤더 4열 == 행 4지표 · 정렬 win 포함",
                      hd["hasWin"] and hd["hasHeaderWin"] and hd["hasSortWin"]
                      and hd["statSpans"] == ["평균 등수", "픽률", "1등", "순방"] and hd["statCounts"] == [4]
                      and hd["sortOpts"] == ["tier", "avg", "top4", "win", "pick"],
                      {"hasWin": hd["hasWin"], "hasHeaderWin": hd["hasHeaderWin"], "hasSortWin": hd["hasSortWin"],
                       "statSpans": hd["statSpans"], "statCounts": hd["statCounts"], "sortOpts": hd["sortOpts"],
                       "deckDataStatsKeys": hd["deckDataStatsKeys"]})
                vp["dataGaps"] = {"win": hd["hasWin"], "unitCost": hd["unitCostPresent"]}

                # 5) 아코디언 확장 → 4×7 보드
                expand = page.evaluate(EXPAND_JS)
                page.wait_for_timeout(350)
                panel_ok = page.evaluate("() => { const p = document.querySelector('.deck-panel'); if (!p) return false; return getComputedStyle(p).display !== 'none' && p.getBoundingClientRect().height > 0; }")
                bd = page.evaluate(BOARD_JS)
                vp["boardFirst"] = {k: v for k, v in bd.items() if k != "cells"}
                check(f"[{name}] 아코디언 확장 동작 · 패널 표시", expand.get("clicked") is not None and panel_ok, {"expand": expand, "panel": panel_ok})
                check(f"[{name}] 4×7 배치 보드: 4행 × 7칸", bd.get("rowCount") == 4 and bd.get("rowCells") == [7, 7, 7, 7] and bd.get("onNoIco") == 0,
                      {"rows": bd.get("rowCount"), "rowCells": bd.get("rowCells"), "onCells": bd.get("onCells"), "onNoIco": bd.get("onNoIco")})
                check(f"[{name}] 보드 초상화-이름·성급·아이템 겹침 0 (확장 덱 1: {bd.get('onCells')}칸)", bd.get("overlap") == 0,
                      {"overlap": bd.get("overlap"), "problems": bd.get("problems")})
                check(f"[{name}] 보드 셀 잘림 0 (셀 scrollWidth <= clientWidth) — 덱1: {bd.get('cellOver')}칸 넘침(max {bd.get('maxOver')}px)",
                      bd.get("cellOver") == 0 and bd.get("outBox") == 0,
                      {"cellOver": bd.get("cellOver"), "maxOver": bd.get("maxOver"), "outBox": bd.get("outBox"), "problems": bd.get("problems")},
                      hold=False)
                check(f"[{name}] 보드 초상화 이미지 로드 ok (보드 내 {bd.get('imgs')}개)", bd.get("imgsBad") == 0, {"imgs": bd.get("imgs"), "bad": bd.get("imgsBad")})

                # 확장 후 가로 넘침
                ov1 = page.evaluate(OVERFLOW_JS)
                vp["overflowExpanded"] = ov1
                check(f"[{name}] 가로 스크롤 0 (확장 후): 문서 {ov1['docSW']}/{ov1['docCW']} · 패널 {ov1['panelSW']}/{ov1['panelCW']} · 보드 {ov1['boardSW']}/{ov1['boardCW']}",
                      ov1["docSW"] <= ov1["docCW"] and ov1["panelSW"] <= ov1["panelCW"] and ov1["boardSW"] <= ov1["boardCW"], ov1)

                # 스크린샷: 1280·390 expanded 는 패널이 보이게 스크롤 후 캡처
                if w in (1280, 390) and args.shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    page.evaluate("() => { const p = document.querySelector('.deck-panel'); if (p) { const r = p.getBoundingClientRect(); window.scrollTo(0, Math.max(0, scrollY + r.top - 150)); } }")
                    page.wait_for_timeout(300)
                    page.screenshot(path=str(shots / f"tft-{ 'desktop' if w == 1280 else 'mobile' }-{SHOT_NAMES[w]}-expanded.png"))
                # 접기
                page.evaluate("() => { const b = document.querySelector('#deck-rows .deck .dk-expand[aria-expanded=\"true\"]'); if (b) b.click(); }")
                page.wait_for_timeout(200)

                # 6) 인터랙션
                it = page.evaluate(INTERACT_JS)
                vp["interact"] = {k: (v if not isinstance(v, list) or len(v) < 5 else f"list[{len(v)}]") for k, v in it.items()}
                check(f"[{name}] 검색(일반 '애쉬'): 결과 1+ · 애쉬 덱 포함",
                      len(it["searchNormal"]) >= 1 and any("애쉬" in r["name"] for r in it["searchNormal"]), it["searchNormal"][:3])
                check(f"[{name}] 검색(초성 'ㅇㅅ'): 결과 1+ · 애쉬 덱 포함",
                      len(it["searchChosung"]) >= 1 and any("애쉬" in r["name"] for r in it["searchChosung"]), it["searchChosung"][:3])
                check(f"[{name}] 검색 0건: 빈 상태 안내 + 필터 초기화 버튼 → 11덱 복원",
                      it["searchEmpty"]["rows"] == 0 and it["searchEmpty"]["empty"] and it["afterEmptyReset"] == 11, it["searchEmpty"])
                check(f"[{name}] 티어 필터 S(5덱) → A(6덱) · aria-pressed · 카운트 · 초기화",
                      len(it["tierS"]["rows"]) == 5 and all(r["tier"] == "S" for r in it["tierS"]["rows"])
                      and it["tierS"]["pressed"] == "true" and len(it["tierA"]) == 6 and all(r["tier"] == "A" for r in it["tierA"])
                      and it["resetVisibleDuringFilter"] is True and it["afterTierReset"] == 11,
                      {"tierS": len(it["tierS"]["rows"]), "tierA": len(it["tierA"]), "count": it["tierS"]["count"]})
                check(f"[{name}] 운영 필터 '리롤'(5덱): 전부 리롤 · 초기화",
                      len(it["tempoReroll"]) == 5 and all(r["tempo"] == "리롤" for r in it["tempoReroll"]) and it["afterTempoReset"] == 11,
                      {"n": len(it["tempoReroll"]), "tempos": sorted({r["tempo"] for r in it["tempoReroll"]})})
                trait = it["trait"]["trait"]
                check(f"[{name}] 특성 필터 '{trait}': 결과 1+ · 전 행에 해당 특성 포함 · 초기화",
                      bool(trait) and len(it["trait"]["rows"]) >= 1
                      and all(trait in r["syn"] for r in it["trait"]["rows"]) and it["afterTraitReset"] == 11,
                      {"trait": trait, "n": len(it["trait"]["rows"])})
                avg_vals = [num(v) for v in it["sortAvg"]]
                pick_vals = [num(v) for v in it["sortPick"]]
                top4_vals = [num(v) for v in it["sortTop4"]]
                win_vals = [num(v) for v in it["sortWin"]]
                tier_seq = it["sortTier"]
                ranks = {"S+": 0, "S": 1, "A": 2, "B": 3}
                check(f"[{name}] 정렬: avg 오름차순 · pick 내림차순 · win 내림차순 · top4 내림차순 · tier(S→A)",
                      avg_vals == sorted(avg_vals) and pick_vals == sorted(pick_vals, reverse=True)
                      and win_vals == sorted(win_vals, reverse=True)
                      and top4_vals == sorted(top4_vals, reverse=True)
                      and [ranks[t] for t in tier_seq] == sorted(ranks[t] for t in tier_seq),
                      {"avg": avg_vals, "pick": pick_vals, "win": win_vals, "top4": top4_vals, "tier": tier_seq})
                check(f"[{name}] 비교 체크박스: 2덱 표(table) · 3덱(table 4열) · 4번째 무시(최대 3) · 비우기",
                      it["cmp2"]["hidden"] is False and it["cmp2"]["th"] == 3 and it["cmp2"]["pressed"] == 2
                      and it["cmp3"]["hidden"] is False and it["cmp3"]["th"] == 4 and it["cmp3"]["pressed"] == 3
                      and it["cmp4"]["pressed"] == 3 and it["cmp4"]["th"] == 4
                      and it["cmpCleared"]["hidden"] is True and it["cmpCleared"]["pressed"] == 0 and it["finalRows"] == 11,
                      {"cmp2": it["cmp2"], "cmp3": it["cmp3"], "cmp4": it["cmp4"], "cleared": it["cmpCleared"], "final": it["finalRows"]})

                # 7) 전체 덱 아코디언 확장 보드 감사
                expand_all(page)
                page.wait_for_timeout(400)
                ab = page.evaluate(ALL_BOARDS_JS)
                vp["allBoards"] = ab
                check(f"[{name}] 전 덱({ab['boards']}개) 4×7 보드 · 초상화-이름·성급·아이템 겹침 0 ({ab['onCells']}칸)",
                      ab["boards"] == 11 and ab["boardsBad"] == 0 and ab["overlap"] == 0, ab)
                check(f"[{name}] 전 덱 보드 셀 잘림 0 ({ab['cellOver']}칸 넘침 max {ab['maxOver']}px · 셀 밖 이탈 {ab['outBox']}칸)",
                      ab["cellOver"] == 0 and ab["outBox"] == 0,
                      {"cellOver": ab["cellOver"], "maxOver": ab["maxOver"], "outBox": ab["outBox"], "overs": ab["overs"]}, hold=False)
                check(f"[{name}] 전 덱 보드 이름 텍스트 잘림 0 (ellipsis {ab['capClip']}건 / 표시 {ab['capShown']}칸)",
                      ab["capClip"] == 0, {"capShown": ab["capShown"], "capClip": ab["capClip"], "clips": ab["clips"]}, hold=False)
                # 전체 확장 상태에서 이미지 로드 (lazy 소진)
                scroll_through(page, 420)
                st1 = img_state(page)
                vp["imagesAllExpanded"] = st1
                check_images(f"[{name}] 덱 11종 전체 확장", st1, holds)
                # 전체 확장 후 가로 넘침
                ov2 = page.evaluate(OVERFLOW_JS)
                vp["overflowAllExpanded"] = ov2
                check(f"[{name}] 가로 스크롤 0 (전체 확장 후): {ov2['docSW']} <= {ov2['docCW']}", ov2["docSW"] <= ov2["docCW"])
                collapse_all(page)
                page.wait_for_timeout(300)
                page.evaluate("() => window.scrollTo(0, 0)")
                page.wait_for_timeout(200)

                # 스크린샷: 1280·390 top
                if w in (1280, 390) and args.shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(shots / f"tft-{ 'desktop' if w == 1280 else 'mobile' }-{SHOT_NAMES[w]}-top.png"))

                # 8) 콘솔 에러·페이지 에러 0 (정상 네트워크)
                vp["consoleErrors"] = console_errors
                vp["pageErrors"] = page_errors
                vp["imageRequestsFailed"] = sorted(set(img_failed))
                check(f"[{name}] console.error 0 · pageerror 0 (정상 네트워크)",
                      len(console_errors) == 0 and len(page_errors) == 0,
                      {"console": console_errors[:5], "pageerror": page_errors[:5]})
                check(f"[{name}] 이미지 요청 실패 0 · HTTP 200만 ({len(img_resp)}건)",
                      len(img_failed) == 0 and all(s == 200 for s, _ in img_resp),
                      {"failed": img_failed[:5], "non200": [(s, u) for s, u in img_resp if s != 200][:5],
                       "statuses": dict(Counter(s for s, _ in img_resp))})
                ctx.close()
                summary["viewports"][name] = vp

            # ---------- G3. 전체 탭 이미지 감사 (1280) ----------
            print("\n=== G3. 전체 탭·서브패널·모달 이미지 감사 (1280) ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            g_errs: list[str] = []
            page_errors: list[str] = []
            page.on("console", lambda m: g_errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(500)
            tabs_res: dict[str, Any] = {}
            scroll_through(page)
            tabs_res["decks"] = img_state(page)
            check_images("G3 덱 탭", tabs_res["decks"], [])
            page.locator("#tab-items").click()
            page.wait_for_timeout(250)
            for key in ("calc", "matrix", "inv", "list"):
                page.locator(f'.m1a-nav button[data-sub-key="{key}"]').click()
                page.wait_for_timeout(250)
                scroll_through(page, 320)
                st = img_state(page)
                tabs_res["items-" + key] = st
                check_images(f"G3 아이템 탭/{key}", st, [])
            page.locator("#tab-aug").click()
            page.wait_for_timeout(250)
            scroll_through(page, 320)
            tabs_res["aug"] = img_state(page)
            check_images("G3 증강 탭", tabs_res["aug"], [])
            page.locator("#tab-guide").click()
            page.wait_for_timeout(250)
            scroll_through(page, 320)
            tabs_res["guide"] = img_state(page)
            check_images("G3 초보 가이드 탭", tabs_res["guide"], [])
            page.locator("#tab-decks").click()
            page.wait_for_timeout(250)
            page.locator("#deck-rows .deck .dk-expand").first.click()
            page.wait_for_timeout(250)
            page.locator(".dp-actions button").first.click()
            page.wait_for_timeout(400)
            scroll_through(page, 320)
            tabs_res["modal"] = img_state(page)
            check_images("G3 덱 상세 모달", tabs_res["modal"], [])
            page.locator(".m-close").click()
            page.wait_for_timeout(200)
            check("G3. 탭 전환·모달 조작 중 console.error 0 · pageerror 0", len(g_errs) == 0 and len(page_errors) == 0,
                  {"console": g_errs[:5], "pageerror": page_errors[:5]})
            summary["global"]["tabs"] = {k: {kk: v[kk] for kk in ("total", "visible", "ok", "badCount", "distinctSrc", "autoFail", "nxsFailed", "isBroken")} for k, v in tabs_res.items()}
            ctx.close()

            # ---------- G5. 테마별 텍스트 대비 (기본=라이트, 다크) ----------
            print("\n=== G5. 테마별 텍스트 대비 (기본 라이트 = 첫 방문 상태) ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(450)
            light = page.evaluate(CONTRAST_JS, CONTRAST_SELS)
            page.evaluate("() => { document.documentElement.setAttribute('data-theme', 'dark'); }")
            page.wait_for_timeout(250)
            dark = page.evaluate(CONTRAST_JS, CONTRAST_SELS)
            summary["global"]["contrast"] = {"light": light, "dark": dark}
            print("  light:", json.dumps(light, ensure_ascii=False))
            print("  dark :", json.dumps(dark, ensure_ascii=False))
            check("G5. 라이트 테마(첫 방문 기본): 덱 행 텍스트 대비 ≥ 4.5 (WCAG AA) — 덱명/등급/지표값/지표라벨/헤더",
                  all(v is not None and v["contrast"] >= 4.5 for v in light["items"].values()),
                  {k: (v and v["contrast"]) for k, v in light["items"].items()}, hold=False)
            check("G5b. 다크 테마: 덱 행 텍스트 대비 ≥ 4.5",
                  all(v is not None and v["contrast"] >= 4.5 for v in dark["items"].values()),
                  {k: (v and v["contrast"]) for k, v in dark["items"].items()})
            check("G5c. 기본 라이트 테마에서도 표 카드 배경이 다크(#0e1017)로 유지",
                  light["items"]["deck-name"]["bg"] == "rgb(14,16,23)",
                  light["items"]["deck-name"]["bg"], hold=False)
            ctx.close()

            # ---------- G4. CDN 차단(이미지 실패) 폴백 시나리오 ----------
            print("\n=== G4. Data Dragon 차단 시 폴백 동작 + 런타임 에러 검출 ===")
            blocked: dict[str, Any] = {}
            for name, w, h in VIEWPORTS:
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
                page.goto(base + "/tft/", wait_until="load")
                page.wait_for_timeout(900)
                page.evaluate("async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += 400) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 90)); } window.scrollTo(0, 0); }")
                page.wait_for_timeout(1200)
                st = page.evaluate("""() => {
                  const de = document.documentElement;
                  const visImgs = [...document.images].filter(i => i.getClientRects().length && i.getBoundingClientRect().width > 0);
                  const brokenAltShown = visImgs.filter(i => !(i.complete && i.naturalWidth > 0) && (i.alt || '').trim() !== '').length;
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
                b = {"state": st, "pageErrors": len(perrs), "errKinds": dict(err_counts), "failedImgRequests": len(set(fails)),
                     "failedUrls": sorted(set(fails))[:80]}
                blocked[name] = b
                check(f"[{name}] CDN 차단: 폴백 초상 전환(autoFail>0) · 깨진 alt 노출 0 · 가로 넘침 0 · 덱 11행/보드 유지",
                      st["autoFail"] > 0 and st["brokenAltShown"] == 0 and st["docSW"] <= st["docCW"] and st["rows"] == 11, st)
                check(f"[{name}] CDN 차단(이미지 실패) 시 pageerror 0 — 인라인 onerror 런타임 에러 없음 (현재 {len(perrs)}건)",
                      len(perrs) == 0, {"pageErrors": len(perrs), "kinds": dict(err_counts)}, hold=False)
                ctx.close()
            summary["global"]["blockedCdn"] = blocked

    finally:
        srv.shutdown()

    summary["holds"] = HOLDS
    summary["passed"] = PASSED
    summary["failed"] = FAILED
    if args.json:
        Path(args.json).write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n[json] {args.json}")

    print(f"\n{PASSED} passed, {FAILED} failed, {len(HOLDS)} known-HOLD")
    if HOLDS:
        print("known-HOLD (126-B 수정 대기):")
        for x in HOLDS:
            print("  -", x)
    if args.strict:
        return 1 if (FAILED or HOLDS) else 0
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
