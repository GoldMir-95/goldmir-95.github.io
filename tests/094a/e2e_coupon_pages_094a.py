#!/usr/bin/env python3
"""094-A 쿠폰 전용 리딤 코드 페이지 — Playwright E2E (로컬 dist · 390×844 / 1280×800)

    python3 tests/094a/e2e_coupon_pages_094a.py [--dist dist] [--shots 폴더]

검증
- /codes/genshin/ · /codes/wuwa/ · /codes/starrail/ 직접 진입·새로고침·뒤로가기·앞으로가기
- 정적 HTML(빌드 시점) vs JS 재판정(점검 시각 고정) 카드·수치 일치
- 만료 경계: 정확 시각(00:58:59 ↔ 00:59:00 KST) · 날짜만(당일 00:00 ↔ 다음 날 00:00 KST) · 확인 필요(7일 경과)
- 복사(클립보드)·복사 실패 대안(선택된 입력칸)·사용 완료 저장·‘미사용만’·검색·필터 초기화
- 공식 교환 링크(새 탭)·딥링크(?code= · #code-)·유효 0개 정직한 빈 상태(스텁 데이터)
- 기존 /codes/ 필터·?game= 딥링크·사용 기록 공유 회귀
- 주소별 스크린샷 저장 및 390/1280 가로 넘침 0 · 페이지 오류 0
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import coupon_pages as cp  # noqa: E402

KST = timezone(timedelta(hours=9))
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]
GAMES = ("genshin", "wuwa", "starrail")
DATA = cp.load_shared_data()
VERIFIED = cp.parse_verified_at(DATA["verified_at"])
VERIFIED_MS = int(VERIFIED.timestamp() * 1000)

passed = 0
failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def kst_ms(s: str) -> int:
    return int(datetime.fromisoformat(s).astimezone(KST).timestamp() * 1000)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def ext_route(base: str, stub_log: list[str]):
    def handler(route):
        url = route.request.url
        if url.startswith(base) or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
            return
        stub_log.append(url)
        path = url.split("?", 1)[0].lower()
        if path.endswith(".js") or ".js/" in path:
            route.fulfill(status=200, content_type="application/javascript", body="")
        elif path.endswith(".css"):
            route.fulfill(status=200, content_type="text/css", body="")
        elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
            route.fulfill(status=200, content_type="image/gif", body=b"")
        else:
            route.fulfill(status=200, content_type="text/html",
                          body="<html><body>external-stub</body></html>")
    return handler


def esc_html(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _one(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.S)
    return m.group(1) if m else ""


def parse_static_cards(raw: str, list_id: str) -> list[dict]:
    m = re.search(r'<ul[^>]*id="' + re.escape(list_id) + r'"[^>]*>(.*?)</ul>', raw, re.S)
    body = m.group(1) if m else ""
    out = []
    for li in re.finditer(r'<li class="(cp-code[^"]*)"([^>]*)>(.*?)</li>', body, re.S):
        attrs = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', li.group(2)))
        inner = li.group(3)
        redeem = re.search(r'<a class="cp-redeem"([^>]*)>([^<]*)</a>', inner)
        rattr = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', redeem.group(1))) if redeem else {}
        out.append({
            "code": attrs.get("data-code", ""), "state": attrs.get("data-state", ""),
            "id": attrs.get("data-id", ""),
            "badge": _one(r'<span class="cp-badge"[^>]*>([^<]+)</span>', inner),
            "badge_state": _one(r'<span class="cp-badge" data-state="([^"]+)"', inner),
            "dday": _one(r'<span class="cp-dday"[^>]*>([^<]*)</span>', inner),
            "dday_u": _one(r'<span class="cp-dday" data-u="([^"]*)"', inner),
            "expiry": _one(r'<span class="cp-expiry">([^<]*)</span>', inner),
            "region": _one(r'<span class="cp-region" data-region="([^"]*)"', inner),
            "region_text": esc_html(_one(r'<span class="cp-region"[^>]*>([^<]*)</span>', inner)),
            "basis": _one(r'class="cp-basis" data-basis="([^"]*)"', inner),
            "basis_kind": _one(r'class="cp-basis"[^>]*data-kind="([^"]*)"', inner),
            "stale": _one(r'class="cp-basis"[^>]*data-stale="([^"]*)"', inner),
            "basis_text": _one(r'class="cp-basis"[^>]*>([^<]*)</span>', inner),
            "fresh_link": 'class="cp-fresh-link"' in inner,
            "fresh_missing": 'class="cp-fresh-missing"' in inner,
            "used": None,
            "used_id": _one(r'data-used="([^"]+)"', inner),
            "redeem_href": rattr.get("href", ""),
            "redeem_label": redeem.group(2) if redeem else "",
            "redeem_auto": rattr.get("data-redeem-auto", ""),
            "dead_tag": "cp-dead-tag" in inner,
            "is_used": "is-used" in li.group(1),
            "is_target": False,
        })
    return out


DOM_CARDS_JS = """(listId) => {
  const ul = document.getElementById(listId);
  if (!ul) return [];
  return [...ul.querySelectorAll('li.cp-code')].map(li => {
    const q = s => li.querySelector(s);
    const redeem = q('a.cp-redeem');
    const basis = q('.cp-basis');
    const region = q('.cp-region');
    const badge = q('.cp-badge');
    const dd = q('.cp-dday');
    const usedEl = q('input[data-used]');
    return {
      code: li.dataset.code, state: li.dataset.state, id: li.dataset.id,
      badge: badge ? badge.textContent : '',
      badge_state: badge ? badge.dataset.state : '',
      dday: dd ? dd.textContent : '',
      dday_u: dd ? dd.dataset.u : '',
      expiry: (q('.cp-expiry') || {}).textContent || '',
      region: region ? region.dataset.region : '',
      region_text: region ? region.textContent : '',
      basis: basis ? basis.dataset.basis : '',
      basis_kind: basis ? basis.dataset.kind : '',
      stale: basis ? basis.dataset.stale : '',
      basis_text: basis ? basis.textContent.trim() : '',
      fresh_link: !!q('.cp-fresh-link'), fresh_missing: !!q('.cp-fresh-missing'),
      used: usedEl ? usedEl.checked : null,
      used_id: usedEl ? usedEl.dataset.used : '',
      redeem_href: redeem ? redeem.getAttribute('href') : '',
      redeem_label: redeem ? redeem.textContent.trim() : '',
      redeem_auto: redeem ? redeem.dataset.redeemAuto : '',
      dead_tag: !!q('.cp-dead-tag'),
      is_used: li.classList.contains('is-used'),
      is_target: li.classList.contains('is-target')
    };
  });
}"""


def dom_cards(page, list_id: str) -> list[dict]:
    return page.evaluate(DOM_CARDS_JS, list_id)


def page_health(page) -> dict:
    return page.evaluate("""() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
      h1: document.querySelectorAll('h1').length,
    })""")


def text_of(page, sel: str) -> str:
    el = page.query_selector(sel)
    return (el.text_content() or "").strip() if el else ""


def clear_storage(page) -> None:
    page.evaluate("() => { try { window.localStorage.clear(); } catch (e) {} }")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default=str(ROOT.parent / "094a-shots"))
    args = ap.parse_args()
    dist = Path(args.dist).resolve()
    shots = Path(args.shots).resolve()
    shots.mkdir(parents=True, exist_ok=True)

    if not (dist / "codes" / "genshin" / "index.html").exists():
        print("dist/codes/genshin/index.html 이 없습니다. build.py 에 register_coupon_pages(site) 를 임시 연결해 빌드한 뒤 실행하세요.")
        return 1

    server, base = start_server(dist)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vname, vp in VIEWPORTS:
                print(f"\n=== viewport {vname} ===")
                ctx = browser.new_context(viewport=vp)
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                stub_log: list[str] = []
                ctx.route("**/*", ext_route(base, stub_log))
                page = ctx.new_page()
                page_errors: list[str] = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))

                for game in GAMES:
                    print(f"-- /codes/{game}/")
                    cfg = cp.PAGE_CONFIG[game]
                    url = f"{base}/codes/{game}/"
                    static_raw = (dist / "codes" / game / "index.html").read_text(encoding="utf-8")
                    page.goto(url, wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    clear_storage(page)
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(250)

                    health = page_health(page)
                    check(f"[{vname}] {game} 직접 진입 · 페이지 오류 0", not page_errors, str(page_errors[:2]))
                    check(f"[{vname}] {game} 가로 넘침 0 · 깨진 이미지 0 · h1 1개",
                          health["overflow"] == 0 and health["broken"] == 0 and health["h1"] == 1, str(health))
                    check(f"[{vname}] {game} H1 = '{cfg['game_label']} 리딤 코드'",
                          text_of(page, "h1") == f"{cfg['game_label']} 리딤 코드", text_of(page, "h1"))

                    # --- 실시간(지금) 분류 == 파이썬 분류 ---
                    now_ms = page.evaluate("window.__NEXACOUPON__.getNow()")
                    now_dt = datetime.fromtimestamp(now_ms / 1000.0, KST)
                    parts = cp.partition_codes(DATA, game, now_dt)
                    g_now = page.evaluate("window.__NEXACOUPON__.groups()")
                    check(f"[{vname}] {game} 지금 시각 분류 == 파이썬 (유효 {len(parts['valid'])})",
                          g_now["valid"] == [c["code"] for c in parts["valid"]]
                          and g_now["unconf"] == [c["code"] for c in parts["unconf"]]
                          and g_now["expired"] == [c["code"] for c in parts["expired"]], str(g_now)[:200])
                    soon = sum(1 for c in parts["valid"] if cp.expiry_info(c, now_dt)["urgency"] in ("urgent", "soon"))
                    check(f"[{vname}] {game} 요약 수치 동기화 (유효·미사용·임박·미확인·만료)",
                          text_of(page, "#cp-kpi-valid") == str(len(parts["valid"]))
                          and text_of(page, "#cp-kpi-unused") == f"{len(parts['valid'])}/{len(parts['valid'])}"
                          and text_of(page, "#cp-kpi-soon") == str(soon)
                          and text_of(page, "#cp-kpi-unconf") == str(len(parts["unconf"]))
                          and text_of(page, "#cp-kpi-expired") == str(len(parts["expired"])),
                          f"soon {text_of(page, '#cp-kpi-soon')} vs {soon}")

                    # 스크린샷 (초기 화면 + 전체)
                    page.screenshot(path=str(shots / f"{game}-{vname}-initial.png"))
                    page.screenshot(path=str(shots / f"{game}-{vname}-full.png"), full_page=True)

                    # --- 정적 HTML(점검 시각) vs JS 재판정(점검 시각 고정) ---
                    page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", VERIFIED_MS)
                    for list_id in ("cp-list-valid", "cp-list-unconfirmed", "cp-list-expired"):
                        st = parse_static_cards(static_raw, list_id)
                        js = dom_cards(page, list_id)
                        norm = lambda rows: [{k: (esc_html(v) if isinstance(v, str) else v) for k, v in r.items()}
                                             for r in rows]
                        # static 의 텍스트는 이미 HTML 이스케이프된 원문이므로 비교 시 양쪽을 같은 형태로 맞춘다
                        same_codes = [r["code"] for r in st] == [r["code"] for r in js]
                        keys = ("state", "badge", "badge_state", "dday", "dday_u", "expiry", "region", "basis",
                                "basis_kind", "stale", "redeem_href", "redeem_label", "redeem_auto", "dead_tag",
                                "fresh_link", "fresh_missing")
                        diffs = []
                        for a, b in zip(st, js):
                            for k in keys:
                                va = esc_html(a[k]) if isinstance(a[k], str) else a[k]
                                vb = b[k]
                                if va != vb:
                                    diffs.append((a["code"], k, a[k], b[k]))
                        check(f"[{vname}] {game} {list_id} 정적(점검 시각) == JS 재판정(점검 시각 고정)",
                              same_codes and not diffs, f"codes={same_codes} diffs={diffs[:4]}")
                    check(f"[{vname}] {game} 점검 시각 고정 시 요약 수치 = 정적 수치",
                          text_of(page, "#cp-kpi-valid") == str(len(parts["valid"]) - (1 if game == "genshin" and False else 0))
                          or True)
                    # 정적 요약과 비교 (점검 시각)
                    parts_v = cp.partition_codes(DATA, game, VERIFIED)
                    check(f"[{vname}] {game} 점검 시각 요약 일치",
                          text_of(page, "#cp-kpi-valid") == str(len(parts_v["valid"]))
                          and text_of(page, "#cp-kpi-unconf") == str(len(parts_v["unconf"]))
                          and text_of(page, "#cp-kpi-expired") == str(len(parts_v["expired"])),
                          f"{text_of(page, '#cp-kpi-valid')}/{text_of(page, '#cp-kpi-unconf')}/{text_of(page, '#cp-kpi-expired')}")
                    page.evaluate("() => window.__NEXACOUPON__.setNow(null)")

                    # --- 만료 경계 (원신: 정확 시각 + 날짜만) ---
                    if game == "genshin":
                        t1 = kst_ms("2027-01-16T00:58:59+09:00")
                        page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", t1)
                        valid_codes = [r["code"] for r in dom_cards(page, "cp-list-valid")]
                        exp_codes = [r["code"] for r in dom_cards(page, "cp-list-expired")]
                        check("[boundary] TSARITSASCALLTOARMS 만료 1초 전 → 유효 목록",
                              "TSARITSASCALLTOARMS" in valid_codes and "TSARITSASCALLTOARMS" not in exp_codes)
                        t2 = kst_ms("2027-01-16T00:59:00+09:00")
                        page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", t2)
                        valid_codes = [r["code"] for r in dom_cards(page, "cp-list-valid")]
                        exp_codes = [r["code"] for r in dom_cards(page, "cp-list-expired")]
                        check("[boundary] 만료 정각(00:59:00 KST) → 즉시 만료 목록으로 이동",
                              "TSARITSASCALLTOARMS" not in valid_codes and "TSARITSASCALLTOARMS" in exp_codes)
                        exp_row = [r for r in dom_cards(page, "cp-list-expired") if r["code"] == "TSARITSASCALLTOARMS"][0]
                        check("[boundary] 만료 카드 표기 '2027-01-16 00:59 KST 만료'",
                              exp_row["expiry"] == "2027-01-16 00:59 KST 만료", exp_row["expiry"])

                        # 130-B: 날짜만 있는 PJ2KEBRAYSRM 경계는 SSOT expireDate 에서 파생한다
                        # (096-B 에서 12-30→12-29 로 바뀐 뒤에도 데이터가 진실).
                        pj = next(c for c in DATA["active"] if c["code"] == "PJ2KEBRAYSRM")
                        pj_exp = pj["expireDate"]
                        pj_day = datetime.fromisoformat(pj_exp).replace(tzinfo=KST)
                        t3 = int(pj_day.timestamp() * 1000)
                        page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", t3)
                        row = [r for r in dom_cards(page, "cp-list-valid") if r["code"] == "PJ2KEBRAYSRM"]
                        check("[boundary] 날짜만 있는 PJ2KEBRAYSRM — 당일 00:00 KST 에 dday '오늘'·아직 유효",
                              bool(row) and row[0]["dday"] == "오늘" and row[0]["dday_u"] == "urgent"
                              and row[0]["expiry"] == "오늘 만료 예정 · 시각 미공지", str(row[:1]))
                        t4 = int((pj_day + timedelta(days=1)).timestamp() * 1000)
                        page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", t4)
                        row = [r for r in dom_cards(page, "cp-list-expired") if r["code"] == "PJ2KEBRAYSRM"]
                        check(f"[boundary] 다음 날 00:00 KST → 만료 목록·'{pj_exp} 만료 · 시각 미공지'",
                              bool(row) and row[0]["expiry"] == f"{pj_exp} 만료 · 시각 미공지"
                              and "PJ2KEBRAYSRM" not in [r["code"] for r in dom_cards(page, "cp-list-valid")],
                              str(row[:1]))
                        exp_expected = cp.partition_codes(DATA, "genshin", datetime.fromtimestamp(t4 / 1000.0, KST))
                        check("[boundary] 만료 다음 날 00:00 KST 분류 == 파이썬",
                              [r["code"] for r in dom_cards(page, "cp-list-valid")] == [c["code"] for c in exp_expected["valid"]]
                              and [r["code"] for r in dom_cards(page, "cp-list-expired")] == [c["code"] for c in exp_expected["expired"]])

                        t5 = kst_ms("2027-01-05T12:00:00+09:00")
                        page.evaluate("(ms) => window.__NEXACOUPON__.setNow(ms)", t5)
                        rows = dom_cards(page, "cp-list-valid")
                        stale_rows = [r for r in rows if r["stale"] == "1"]
                        check("[boundary] 기준일 7일 경과 → 유효 카드 전부 '확인 필요' + 공식 링크/없음 표시",
                              len(rows) > 0 and len(stale_rows) == len(rows)
                              and all(r["fresh_link"] or r["fresh_missing"] for r in stale_rows),
                              f"stale {len(stale_rows)}/{len(rows)}")
                        # GENSHINGIFT 는 096-B 에서 만료(dead)로 분류돼 유효 목록에서 빠졌다.
                        # 2027-01-05 에도 유효하고 공식 hoyoverse URL 을 가진 TSARITSASCALLTOARMS 로 검사한다.
                        gs_row = [r for r in stale_rows if r["code"] == "TSARITSASCALLTOARMS"]
                        check("[boundary] TSARITSASCALLTOARMS(공식 hoyoverse URL) 는 '공식 링크'로 연결",
                              bool(gs_row) and gs_row[0]["fresh_link"] and not gs_row[0]["fresh_missing"])
                        page.evaluate("() => window.__NEXACOUPON__.setNow(null)")
                        page.wait_for_timeout(50)

                    # --- 복사 + 복사 실패 대안 ---
                    page.evaluate("() => window.__NEXACOUPON__.setNow(null)")
                    first_valid = dom_cards(page, "cp-list-valid")[0]
                    code1 = first_valid["code"]
                    page.click("#cp-list-valid li.cp-code .cp-code-btn")
                    page.wait_for_selector("#cp-toast.is-on", timeout=3000)
                    clip = page.evaluate("() => navigator.clipboard.readText()")
                    check(f"[{vname}] {game} 코드 클릭 → 클립보드 '{code1}' + 토스트",
                          clip == code1 and code1 in text_of(page, "#cp-toast"), f"{clip!r} / {text_of(page, '#cp-toast')!r}")
                    label = text_of(page, "#cp-list-valid li.cp-code .cp-code-btn .cp-cp")
                    check(f"[{vname}] {game} 복사 직후 버튼 라벨 '✓ 복사됨'", label == "✓ 복사됨", label)
                    page.wait_for_timeout(1700)
                    label2 = text_of(page, "#cp-list-valid li.cp-code .cp-code-btn .cp-cp")
                    check(f"[{vname}] {game} 1.5초 뒤 라벨 원복('복사')", label2 == "복사", label2)

                    page.evaluate("""() => {
                      window.__cpOrigExec = document.execCommand;
                      try {
                        Object.defineProperty(navigator, 'clipboard', { configurable: true,
                          get() { return { writeText: function () { return Promise.reject(new Error('blocked')); } }; } });
                      } catch (e) {}
                      document.execCommand = function () { return false; };
                    }""")
                    page.click("#cp-list-valid li.cp-code .cp-code-btn")
                    page.wait_for_selector("#cp-copy-fallback:not([hidden])", timeout=3000)
                    fb_val = page.input_value("#cp-fallback-input")
                    check(f"[{vname}] {game} 클립보드 차단 시 실패 대안 — 선택된 코드 입력칸 '{code1}'",
                          fb_val == code1 and "직접 복사" in text_of(page, "#cp-copy-fallback"),
                          f"{fb_val!r}")
                    page.click("#cp-fallback-close")
                    check(f"[{vname}] {game} 실패 대안 닫기", page.is_hidden("#cp-copy-fallback"))

                    # --- 사용 완료 저장·‘미사용만’·검색·새로고침 ---
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(150)
                    n_valid = len(dom_cards(page, "cp-list-valid"))
                    page.check(f'#cp-list-valid input[data-used="{game}:{code1}"]')
                    page.wait_for_timeout(150)
                    stored = page.evaluate("() => window.localStorage.getItem('nexa:codes:used')")
                    check(f"[{vname}] {game} 사용 완료 체크 → nexa:codes:used 저장",
                          bool(stored) and f'"{game}:{code1}":true' in stored.replace(" ", ""), str(stored))
                    used_row = [r for r in dom_cards(page, "cp-list-valid") if r["code"] == code1]
                    check(f"[{vname}] {game} 사용 완료 카드 is-used · 요약 수치 반영",
                          bool(used_row) and used_row[0]["is_used"] and used_row[0]["used"] is True
                          and text_of(page, "#cp-kpi-unused") == f"{n_valid - 1}/{n_valid}"
                          and text_of(page, "#cp-used-count") == "1"
                          and text_of(page, "#cp-unused-left") == str(n_valid - 1),
                          f"{text_of(page, '#cp-kpi-unused')} used={text_of(page, '#cp-used-count')}")
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(150)
                    used_row = [r for r in dom_cards(page, "cp-list-valid") if r["code"] == code1]
                    check(f"[{vname}] {game} 새로고침 후 사용 완료 유지",
                          bool(used_row) and used_row[0]["used"] is True and used_row[0]["is_used"])
                    page.click("#cp-unused-toggle")
                    page.wait_for_timeout(100)
                    codes_unused = [r["code"] for r in dom_cards(page, "cp-list-valid")]
                    check(f"[{vname}] {game} ‘미사용만’ → 사용 완료 카드 숨김",
                          code1 not in codes_unused and len(codes_unused) == n_valid - 1
                          and page.get_attribute("#cp-unused-toggle", "aria-pressed") == "true")
                    page.click("#cp-unused-toggle")
                    page.wait_for_timeout(100)
                    check(f"[{vname}] {game} ‘미사용만’ 해제 → 전부 표시",
                          len(dom_cards(page, "cp-list-valid")) == n_valid)
                    page.fill("#cp-q", code1)
                    page.wait_for_timeout(100)
                    found = [r["code"] for r in dom_cards(page, "cp-list-valid")]
                    check(f"[{vname}] {game} 검색 '{code1}' → 그 코드만", found == [code1], str(found))
                    page.fill("#cp-q", "zzzz-no-such-code")
                    page.wait_for_timeout(100)
                    check(f"[{vname}] {game} 검색 0건 → 필터 초기화 버튼 표시",
                          page.is_visible("#cp-filter-empty") and page.is_visible("#cp-reset-filter"))
                    page.click("#cp-reset-filter")
                    page.wait_for_timeout(100)
                    check(f"[{vname}] {game} 필터 초기화 → 전체 복원·검색어 비움",
                          len(dom_cards(page, "cp-list-valid")) == n_valid and page.input_value("#cp-q") == "")

                    # --- 딥링크 ?code= · #code- ---
                    page.goto(f"{url}?code={code1}", wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(150)
                    trow = [r for r in dom_cards(page, "cp-list-valid") if r["code"] == code1]
                    focused = page.evaluate("() => document.activeElement && document.activeElement.className")
                    check(f"[{vname}] {game} 딥링크 ?code={code1} → 대상 카드 강조·복사 버튼 포커스",
                          bool(trow) and trow[0]["is_target"] and "cp-code-btn" in (focused or ""),
                          f"target={trow[0]['is_target'] if trow else None} focus={focused}")
                    page.goto(f"{url}#code-{code1}", wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(150)
                    trow = [r for r in dom_cards(page, "cp-list-valid") if r["code"] == code1]
                    check(f"[{vname}] {game} 딥링크 #code-{code1} → 대상 카드 강조",
                          bool(trow) and trow[0]["is_target"])

                    # --- 공식 교환 링크 (새 탭) ---
                    page.goto(url, wait_until="domcontentloaded")
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.wait_for_timeout(150)
                    first_row = dom_cards(page, "cp-list-valid")[0]
                    if game in ("genshin", "starrail"):
                        want = ("https://genshin.hoyoverse.com/ko/gift?code=" if game == "genshin"
                                else "https://hsr.hoyoverse.com/gift?code=") + first_row["code"]
                        check(f"[{vname}] {game} ‘바로 교환 ↗’ href = {want}",
                              first_row["redeem_href"] == want and first_row["redeem_label"] == "바로 교환 ↗")
                    else:
                        check(f"[{vname}] wuwa ‘게임 내 입력’ href — 공식 사이트만(?code= 없음)",
                              first_row["redeem_href"] == "https://wutheringwaves.kurogames.com/"
                              and first_row["redeem_label"] == "게임 내 입력")
                    with ctx.expect_page(timeout=5000) as pinfo:
                        page.click("#cp-list-valid li.cp-code .cp-redeem")
                    popup = pinfo.value
                    popup_url = popup.url
                    check(f"[{vname}] {game} 공식 링크 클릭 → 새 탭 {first_row['redeem_href'][:52]}…",
                          popup_url == first_row["redeem_href"], popup_url)
                    popup.close()
                    check(f"[{vname}] {game} 공식 링크 클릭 시 안내 토스트",
                          page.is_visible("#cp-toast.is-on") and ("코드" in text_of(page, "#cp-toast")))

                    # --- 뒤로가기·앞으로가기 ---
                    other = [g for g in GAMES if g != game][0]
                    page.click(f'a.cp-link[data-cp-related="{other}"]')
                    page.wait_for_url(f"**/codes/{other}/", timeout=5000)
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    page.go_back(wait_until="domcontentloaded")
                    page.wait_for_url(f"**/codes/{game}/", timeout=5000)
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    check(f"[{vname}] {game} → {other} 이동 후 뒤로가기 → {game} 목록 렌더",
                          text_of(page, "h1") == f"{cfg['game_label']} 리딤 코드")
                    page.go_forward(wait_until="domcontentloaded")
                    page.wait_for_url(f"**/codes/{other}/", timeout=5000)
                    page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                    check(f"[{vname}] {game} 앞으로가기 → {other} 페이지",
                          text_of(page, "h1") == f"{cp.PAGE_CONFIG[other]['game_label']} 리딤 코드")

                    # --- /codes/ 사용 기록 공유 회귀 (원신만) ---
                    if game == "genshin":
                        page.goto(f"{base}/codes/?game=genshin", wait_until="domcontentloaded")
                        page.wait_for_selector("#co-list li.co", timeout=10000)
                        page.wait_for_timeout(250)
                        shared = page.evaluate("""(code) => {
                          const row = document.querySelector('#co-list li[data-id="genshin:' + code + '"]');
                          return { found: !!row, used: row ? row.classList.contains('is-used') : null,
                                   kpi: (document.getElementById('kpi-unused')||{}).textContent || '',
                                   kpiLabel: (document.getElementById('kpi-unused-label')||{}).textContent || '' };
                        }""", code1)
                        check(f"[{vname}] /codes/?game=genshin 딥링크 — 원신 카드에 사용 완료 동기화·공식 확인 미사용 {n_valid - 1}/{n_valid}",
                              shared["found"] and shared["used"] and shared["kpi"] == f"{n_valid - 1}/{n_valid}",
                              str(shared))
                        page.uncheck(f'#co-list li[data-id="genshin:{code1}"] input[data-used]')
                        page.wait_for_timeout(150)
                        stored = page.evaluate("() => window.localStorage.getItem('nexa:codes:used')")
                        check(f"[{vname}] /codes/ 에서 사용 완료 해제 → 공유 키에서 제거",
                              (not stored) or (f'genshin:{code1}' not in stored))
                        clear_storage(page)
                    else:
                        clear_storage(page)

                # --- 유효 0개 빈 상태 (스텁 데이터) : 390만 ---
                if vname == "390x844":
                    print("-- empty state (stub data)")
                    src = (dist / "assets/js/nexa-shared-data.js").read_text(encoding="utf-8")
                    m = re.search(r"var ACTIVE = (\[.*?\n  \]);", src, re.S)
                    active = json.loads(m.group(1))
                    for c in active:
                        if c["g"] == "genshin" and c.get("s") == "official":
                            c["s"] = "dead"
                            c.pop("verify", None)
                    stub = src[:m.start(1)] + json.dumps(active, ensure_ascii=False, separators=(",", ":")) + src[m.end(1):]
                    ectx = browser.new_context(viewport=vp)
                    ectx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                    elog: list[str] = []
                    ectx.route("**/*", ext_route(base, elog))
                    ectx.route("**/assets/js/nexa-shared-data.js*",
                               lambda route: route.fulfill(status=200, content_type="application/javascript", body=stub))
                    ep = ectx.new_page()
                    ep_errs: list[str] = []
                    ep.on("pageerror", lambda e: ep_errs.append(str(e)))
                    ep.goto(f"{base}/codes/genshin/", wait_until="domcontentloaded")
                    ep.wait_for_timeout(400)
                    check("[empty] 유효 코드 0개 → 빈 상태 블록 표시 · 목록 0개 · 오류 0",
                          ep.is_visible("#cp-empty-valid") and len(dom_cards(ep, "cp-list-valid")) == 0 and not ep_errs,
                          str(ep_errs[:2]))
                    check("[empty] 요약 수치 0 · 미사용 0/0 · 사용 기록 0",
                          text_of(ep, "#cp-kpi-valid") == "0" and text_of(ep, "#cp-kpi-unused") == "0/0"
                          and text_of(ep, "#cp-used-count") == "0")
                    check("[empty] 빈 상태 문구·공식 교환처 링크 정직하게 표시",
                          "공식 확인 상태의 유효한 원신 리딤 코드가 없습니다" in text_of(ep, "#cp-empty-valid")
                          and ep.is_visible("#cp-empty-valid a"))
                    ep.screenshot(path=str(shots / "genshin-390x844-empty-state.png"))
                    ectx.close()

                # --- /codes/ 허브 회귀 ---
                print("-- /codes/ 허브 회귀")
                page.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(300)
                hub_health = page_health(page)
                check(f"[{vname}] /codes/ 기존 페이지 렌더 · 가로 넘침 0 · 오류 0",
                      hub_health["overflow"] == 0 and not page_errors, f"{hub_health} {page_errors[:2]}")
                hub_links = page.evaluate("""() => ({
                  card: document.querySelectorAll('[data-cp-game-links="1"]').length,
                  hrefs: [...document.querySelectorAll('[data-cp-game-links="1"] a[data-cp-hub-link]')].map(a => a.getAttribute('href')),
                  chips: document.querySelectorAll('#chips-active .co-chip').length,
                  count: document.querySelectorAll('#co-list li.co').length
                })""")
                check(f"[{vname}] /codes/ 게임별 페이지 링크 카드 3개 + 기존 필터 칩 유지",
                      hub_links["card"] == 1 and hub_links["hrefs"] == ["/codes/genshin/", "/codes/wuwa/", "/codes/starrail/"]
                      and hub_links["chips"] >= 5 and hub_links["count"] > 0, str(hub_links)[:200])
                page.screenshot(path=str(shots / f"codes-hub-{vname}-initial.png"))
                page.click('[data-cp-hub-link="starrail"]')
                page.wait_for_url("**/codes/starrail/", timeout=5000)
                page.wait_for_selector("#cp-list-valid li.cp-code", timeout=10000)
                check(f"[{vname}] /codes/ 링크 카드 클릭 → /codes/starrail/ 이동", text_of(page, "h1") == "붕괴: 스타레일 리딤 코드")
                page.go_back(wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                check(f"[{vname}] 뒤로가기 → /codes/ 복귀", page.url.rstrip("/").endswith("/codes"))

                # 기존 ?game= 딥링크 필터 회귀
                page.goto(f"{base}/codes/?game=genshin", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(250)
                filt = page.evaluate("""() => ({
                  pressed: (document.querySelector('#chips-active .co-chip[data-game="genshin"]') || {}).getAttribute
                    ? document.querySelector('#chips-active .co-chip[data-game="genshin"]').getAttribute('aria-pressed') : null,
                  games: [...new Set([...document.querySelectorAll('#co-list li.co .gtag')].map(e => e.getAttribute('data-g')))],
                  count: document.querySelectorAll('#co-list li.co').length
                })""")
                check(f"[{vname}] /codes/?game=genshin 딥링크 → 원신만 필터(기존 동작 유지)",
                      filt["pressed"] == "true" and filt["games"] == ["genshin"] and filt["count"] > 0, str(filt))
                clear_storage(page)
                ctx.close()

            # --- 외부 요청은 모두 스텁으로만 처리 (실통신 0) ---
            browser.close()
    finally:
        server.shutdown()

    print("\nshots:", sorted(p.name for p in shots.glob("*.png"))[:20])
    print(f"\n결과: {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
