#!/usr/bin/env python3
"""037-E E2E — 실브라우저(Playwright Chromium, 390×844 · 1280×800) 검증.

    python3 tests/037e/e2e_037e.py [--dist path] [--shots 폴더]
    python3 tests/037e/e2e_037e.py --dist /workspace/work/037e-before/dist   # 수정 전 실패 재현

브라우저 시계를 고정(KST)해서 세 과제를 실제 UI로 확인합니다.
  A. /calendar/ (2026-12-20 00:02) — ‘확인 …’ 기준일 배지, 확인 필요 3건(p-code 공식 링크 / g-code2·k-code 공식 링크 없음), 안내 패널
  B. /codes/    (2026-12-20 00:02) — 카드 37건 기준일 + 공식 링크 없음, 공식 링크 0건
  C. /my/       (2026-12-16 10:00) — 정렬 기준 안내, ① 마감 임박 → ② 시각 미확인(t-patch) → ③ 관심 게임 순서 → ④ 짧은 행동 순
                                      (관심 게임 [원신, 실팰, 명조]), 항목별 라벨·근거, 개요 요약·‘지금 뭐부터 할까?’ 답변
  D. /feed/     (2026-12-20 00:02) — 평소 숨김 → 검색으로 0건(필터) 표시(한 줄 + 버튼 하나로 접기/펼치기, ‘업데이트 없는 날 아님’),
                                      classifyEmpty([], []) → 0건(해당 없음) 문구
  E. /feed/     (2026-12-24 09:21) — 확인 필요 16건, 공식 링크(t-patch) / 공식 링크 없음(s-maint)
  + 가로 넘침 0px · 페이지/콘솔 오류 0(외부 광고·giscus 제외)
"""
from __future__ import annotations

# 107-A (2026-12-24): SUPERSEDED — 2026-12-17~21 시점 스냅샷입니다(코드 활성 37건·기준일 12-21 16:00·
#   일정 24건·‘확인 필요 5건’ 등). 현재 데이터(활성 38건·일정 26건·8개 게임)와 맞지 않아 폐기합니다.
#   같은 규칙은 tests/094a/ · tests/037e/verify_freshness_calendar_037e.py ·
#   tests/037e/verify_priority_my_037e.py · verify_feed_empty_037e.py 가 검증합니다.
#   원본 실행이 필요하면 --legacy-run.
import sys as _sys
if "--legacy-run" not in _sys.argv:
    print("[037-E e2e] SUPERSEDED — 107-A: 2026-12-21 스냅샷 e2e 폐기. "
          "대체: tests/094a/ · tests/037e/verify_*.py (원본 실행: --legacy-run)")
    raise SystemExit(0)

import argparse
import datetime
import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIST = ROOT / "dist"
KST = datetime.timezone(datetime.timedelta(hours=9))
VIEWPORTS = [("mobile_390", {"width": 390, "height": 844}), ("desktop_1280", {"width": 1280, "height": 800})]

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
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def favs_init(slugs):
    raw = json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)
    return "try { if (!localStorage.getItem('nexa:favs:v1')) localStorage.setItem('nexa:favs:v1', %s); } catch (e) {}" % json.dumps(raw)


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


def new_ctx(browser: Browser, vp: dict, fixed_ms: int, init_script: str | None = None):
    ctx = browser.new_context(viewport=vp, timezone_id="Asia/Seoul", locale="ko-KR")
    ctx.add_init_script(FAKE_DATE_JS.replace("__FIXED__", str(fixed_ms)))
    if init_script:
        ctx.add_init_script(init_script)
    return ctx


def shot(pg: Page, shots: Path | None, name: str) -> None:
    if shots:
        pg.screenshot(path=str(shots / f"{name}.jpg"), type="jpeg", quality=70)


def run_viewport(browser: Browser, base: str, vp_name: str, vp: dict, shots: Path | None) -> dict:
    checks: list[str] = []
    problems: list[str] = []
    errors: list[str] = []

    def ok(cond: bool, name: str, detail: str = "") -> None:
        if cond:
            checks.append(name)
        else:
            problems.append(name + ((" — " + str(detail)) if detail else ""))

    # ---------------- A. 캘린더 신선도 ----------------
    ctx = new_ctx(browser, vp, kst_ms(2026, 12, 20, 0, 2))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/calendar/", wait_until="domcontentloaded")
    pg.wait_for_selector("#upcoming .ev", timeout=15000)
    cal = pg.evaluate("""() => {
      const rows = Array.from(document.querySelectorAll('#upcoming li.ev')).map(li => ({
        title: (li.querySelector('.ev-title') || {}).textContent || '',
        cls: li.className,
        text: (li.innerText || '').replace(/\\s+/g, ' '),
        badge: (li.querySelector('.fresh') || {}).textContent || '',
        official: (li.querySelector('a[data-stale="1"]') || {}).href || '',
        missing: !!li.querySelector('[data-official="missing"]')
      }));
      const info = (document.querySelector('#panel-info') || {}).innerText || '';
      return {
        n: rows.length,
        freshBadges: document.querySelectorAll('#upcoming .fresh').length,
        has1717: (document.getElementById('upcoming').innerText || '').includes('확인 2026-12-21 14:12'),
        has1616: (document.getElementById('upcoming').innerText || '').includes('확인 2026-12-16 10:00'),
        rows,
        infoHasRule: info.includes('신선도(기준일) 표시') && info.includes('공식 링크 없음(확인 필요)'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    ok(cal["n"] >= 10 and cal["freshBadges"] == cal["n"], "[calendar] 모든 일정 카드에 기준일 배지", str(cal["freshBadges"]))
    ok(cal["has1717"] and cal["has1616"], "[calendar] 확인 시각(12-17 09:20 · 12-16 10:00) 표시")
    stale = [r for r in cal["rows"] if "is-stale" in r["cls"]]
    ok(len(stale) == 2, "[calendar] 확인 필요 2건(진행 예정, p-code 12-20 재확인)", str([r["title"][:20] for r in stale]))
    p_code = next((r for r in cal["rows"] if "SILVERPALACE1214" in r["title"]), None)
    g2 = next((r for r in cal["rows"] if "PJ2KEBRAYSRM" in r["title"]), None)
    kc = next((r for r in cal["rows"] if "10M1NTRNR" in r["title"]), None)
    ok(p_code and "확인 필요" not in p_code["text"] and "2026-12-20" in p_code["text"],
       "[calendar] p-code 12-20 재확인 신선 표시", str(p_code and p_code["text"][:80]))
    ok(g2 and "공식 링크 없음(확인 필요)" in g2["text"] and not g2["official"] and g2["missing"],
       "[calendar] g-code2 공식 링크 없음 정직 표기", str(g2 and g2["text"][:80]))
    ok(kc and "공식 링크 없음(확인 필요)" in kc["text"] and not kc["official"],
       "[calendar] k-code 공식 링크 없음 정직 표기")
    ok(cal["infoHasRule"], "[calendar] 안내 패널에 신선도 규칙")
    ok(cal["overflow"] == 0, "[calendar] 가로 넘침 0px", str(cal["overflow"]))
    if pg.locator("#upcoming li.ev.is-stale").count():
        pg.locator("#upcoming li.ev.is-stale").first.scroll_into_view_if_needed()
        pg.wait_for_timeout(120)
    shot(pg, shots, f"{vp_name}_calendar")
    ctx.close()

    # ---------------- B. 코드센터 신선도 ----------------
    ctx = new_ctx(browser, vp, kst_ms(2026, 12, 20, 0, 2))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/codes/", wait_until="domcontentloaded")
    pg.wait_for_selector("#co-list li.co", timeout=15000)
    codes = pg.evaluate("""() => {
      const cards = Array.from(document.querySelectorAll('#co-list li.co'));
      const fresh = cards.map(c => ({
        id: c.getAttribute('data-id'),
        stale: (c.querySelector('.co-fresh') || {getAttribute: () => ''}).getAttribute('data-stale'),
        text: (c.innerText || '').replace(/\\s+/g, ' '),
        hasLink: !!c.querySelector('a.fresh-link'),
        basis: (c.querySelector('.fresh') || {}).getAttribute ? c.querySelector('.fresh').getAttribute('data-basis') : ''
      }));
      return {
        n: cards.length,
        freshCount: document.querySelectorAll('#co-list .co-fresh .fresh').length,
        staleCount: fresh.filter(x => x.stale === '1').length,
        staleMissing: fresh.filter(x => x.stale === '1' && x.text.includes('공식 링크 없음(확인 필요)')).length,
        staleLinks: fresh.filter(x => x.stale === '1' && x.hasLink).length,
        hasBasisText: cards.length > 0 && cards[0].innerText.includes('기준일'),
        checked: (cards[0].querySelector('.fresh') || {getAttribute: () => ''}).getAttribute('data-checked'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    ok(codes["n"] == 37 and codes["freshCount"] == 37, "[codes] 활성 카드 37건 모두 기준일 배지", f"{codes['n']}/{codes['freshCount']}")
    ok(codes["hasBasisText"], "[codes] 카드에 기준일 표시")
    ok(codes["checked"] == "2026-12-21 14:12 KST", "[codes] 전체 점검 시각 데이터 속성", str(codes["checked"]))
    ok(codes["staleCount"] == 5, "[codes] 확인 필요 5건", str(codes["staleCount"]))
    ok(codes["staleMissing"] == 5 and codes["staleLinks"] == 0, "[codes] 공식 링크 없음(확인 필요) 정직 표기",
       f"missing={codes['staleMissing']} links={codes['staleLinks']}")
    ok(codes["overflow"] == 0, "[codes] 가로 넘침 0px", str(codes["overflow"]))
    if pg.locator("#co-list .co-fresh[data-stale=\"1\"]").count():
        pg.locator("#co-list .co-fresh[data-stale=\"1\"]").first.scroll_into_view_if_needed()
        pg.wait_for_timeout(120)
    shot(pg, shots, f"{vp_name}_codes")
    ctx.close()

    # ---------------- C. MY 마감 우선순위 ----------------
    ctx = new_ctx(browser, vp, kst_ms(2026, 12, 16, 10, 0), favs_init(["genshin", "silver-palace", "wuwa"]))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/my/", wait_until="domcontentloaded")
    pg.wait_for_selector("#adv-actions .my-adv-act", state="attached", timeout=15000)
    pg.click("#tab-advisor")
    pg.wait_for_timeout(180)
    my = pg.evaluate("""() => {
      const items = Array.from(document.querySelectorAll('#adv-actions .my-adv-act')).map(li => ({
        tier: li.getAttribute('data-tier'), key: li.getAttribute('data-key'),
        title: (li.querySelector('.my-adv-title') || {}).textContent || '',
        prio: (li.querySelector('.my-prio') || {}).textContent || '',
        why: (li.querySelector('.my-adv-prio-why') || {}).textContent || '',
        badge: (li.querySelector('.my-dday') || {}).textContent || '',
        urgentAttr: (li.querySelector('.my-dday') || {getAttribute: () => ''}).getAttribute('data-u')
      }));
      const guide = document.getElementById('adv-prio-guide');
      const ovGuide = document.getElementById('adv-ov-guide');
      return {
        items,
        guideText: guide ? guide.textContent : '',
        guideVisible: !!(guide && guide.offsetParent !== null),
        ovGuideText: ovGuide ? ovGuide.textContent : '',
        ovPrios: document.querySelectorAll('#adv-ov-list em.my-prio').length,
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    keys = [i["key"] for i in my["items"]]
    tiers = [i["tier"] for i in my["items"]]
    ok(keys == ["daily:genshin", "daily:silver-palace", "daily:wuwa", "code:starrail",
                "dateonly:t-patch", "weekly:genshin"], "[my] ① 마감 임박 → ② 시각 미확인 → ③ 관심 게임 순서", str(keys))
    ok(tiers == ["1", "1", "1", "1", "2", "3"], "[my] 단계 배지 1,1,1,1,2,3", str(tiers))
    ok(my["guideVisible"] and all(k in my["guideText"] for k in ("마감 임박", "시각 미확인", "관심 게임", "짧은 행동")),
       "[my] 정렬 기준 안내 표시", my["guideText"][:80])
    ok(all(i["prio"] for i in my["items"]) and all("우선순위 근거" in i["why"] for i in my["items"]),
       "[my] 모든 항목에 우선순위 라벨·근거")
    ok(my["items"][0]["prio"] == "마감 임박" and "① 마감 임박" in my["items"][0]["why"], "[my] 마감 임박 라벨/근거", my["items"][0]["why"][:60])
    d = my["items"][4]
    ok(d["badge"] == "시각 미확인" and d["urgentAttr"] == "" and "② 날짜만 있는 일정" in d["why"],
       "[my] 날짜만 있는 일정 — 시각 미확인 배지·근거", json.dumps(d, ensure_ascii=False)[:160])
    ok(all(k in my["ovGuideText"] for k in ("마감 임박", "시각 미확인", "관심 게임", "짧은 행동")) and my["ovPrios"] == 3,
       "[my] 개요 비서 카드에 정렬 기준·우선순위 라벨", f"{my['ovPrios']} {my['ovGuideText'][:50]}")
    pg.locator("#adv-prio-guide").scroll_into_view_if_needed()
    pg.wait_for_timeout(120)
    shot(pg, shots, f"{vp_name}_my_advisor")
    pg.click("#tab-overview")
    pg.wait_for_timeout(150)
    shot(pg, shots, f"{vp_name}_my_overview")
    pg.click("#tab-advisor")
    pg.wait_for_timeout(150)
    # ‘지금 뭐부터 할까?’ 답변
    pg.evaluate("document.querySelector('[data-adv-chip=\"now\"]').click()")
    pg.wait_for_timeout(200)
    ans = pg.evaluate("""() => {
      const b = document.getElementById('adv-answer-body');
      return { text: b ? b.innerText : '', prios: b ? b.querySelectorAll('em.my-prio').length : 0 };
    }""")
    ok("정렬 기준: ① 마감 임박" in ans["text"] and "④ 짧은 행동" in ans["text"] and ans["prios"] == 3,
       "[my] ‘지금 뭐부터 할까?’ 답변에 정렬 기준·라벨", ans["text"][:90])
    ok(my["overflow"] == 0, "[my] 가로 넘침 0px", str(my["overflow"]))
    shot(pg, shots, f"{vp_name}_my")
    ctx.close()

    # ---------------- D. 피드 — 평소/필터 0건 ----------------
    ctx = new_ctx(browser, vp, kst_ms(2026, 12, 20, 0, 2))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/feed/", wait_until="domcontentloaded")
    pg.wait_for_selector("#feed-groups article.fd", timeout=15000)
    normal = pg.evaluate("""() => {
      const q = document.getElementById('feed-quiet');
      return {
        cards: document.querySelectorAll('#feed-groups article.fd').length,
        quietHidden: q ? q.hidden : null,
        emptyHidden: document.getElementById('feed-empty').hidden
      };
    }""")
    ok(normal["cards"] == 16 and normal["quietHidden"] is True and normal["emptyHidden"] is True, "[feed] 평소 조용한 날 블록 숨김", str(normal))
    pg.fill("#feed-q", "zzzzzz")
    pg.wait_for_timeout(250)
    f1 = pg.evaluate("""() => {
      const q = document.getElementById('feed-quiet');
      const d = document.getElementById('feed-quiet-detail');
      const b = document.getElementById('feed-quiet-toggle');
      const tag = document.getElementById('feed-quiet-tag');
      const msg = document.getElementById('feed-quiet-msg');
      return {
        exists: !!q,
        hidden: q ? q.hidden : null, kind: q ? q.getAttribute('data-kind') : '',
        tag: tag ? tag.textContent : '',
        msg: msg ? msg.textContent : '',
        detailHidden: d ? d.hidden : null, btn: b ? b.textContent : '', expanded: b ? b.getAttribute('aria-expanded') : null,
        emptyHidden: document.getElementById('feed-empty').hidden,
        buttons: q ? q.querySelectorAll('button').length : 0,
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    ok(f1["exists"] and f1["hidden"] is False and f1["kind"] == "filtered" and f1["tag"] == "필터로 0건", "[feed] 필터 0건 구분 표시", str(f1["msg"]))
    ok("필터 때문에" in f1["msg"] and "업데이트가 없는 날이 아닙니다" in f1["msg"], "[feed] ‘업데이트 없는 날 아님’ 문구", f1["msg"])
    ok(f1["detailHidden"] is True and f1["btn"] == "펼치기" and f1["expanded"] == "false" and f1["buttons"] == 1,
       "[feed] 한 줄 + 버튼 하나로 접힘", str((f1["btn"], f1["expanded"], f1["buttons"])))
    ok(not f1["emptyHidden"], "[feed] 필터 초기화 안내도 함께 표시")
    if f1["exists"]:
        pg.locator("#feed-quiet").scroll_into_view_if_needed()
        pg.wait_for_timeout(120)
        shot(pg, shots, f"{vp_name}_feed_filtered")
        pg.click("#feed-quiet-toggle")
        pg.wait_for_timeout(120)
    f2 = pg.evaluate("""() => {
      const d = document.getElementById('feed-quiet-detail');
      const b = document.getElementById('feed-quiet-toggle');
      return {
        detailHidden: d ? d.hidden : null,
        btn: b ? b.textContent : '',
        expanded: b ? b.getAttribute('aria-expanded') : null,
        detail: d ? d.innerText : ''
      };
    }""")
    ok(f2["detailHidden"] is False and f2["btn"] == "접기" and f2["expanded"] == "true", "[feed] 버튼 하나로 펼치기(접기)", str(f2["btn"]))
    ok(all(k in f2["detail"] for k in ("진행 중", "예정", "종료", "적용 완료", "패치", "출시", "밸런스", "이벤트", "적용 중인 필터")),
       "[feed] 상세에 4범주 0건·적용 필터 안내", f2["detail"][:80])
    pg.click("#feed-quiet-toggle")
    pg.wait_for_timeout(120)
    f3 = pg.evaluate("""() => {
      const d = document.getElementById('feed-quiet-detail');
      const b = document.getElementById('feed-quiet-toggle');
      return {
        detailHidden: d ? d.hidden : null,
        btn: b ? b.textContent : ''
      };
    }""")
    ok(f3["detailHidden"] is True and f3["btn"] == "펼치기", "[feed] 다시 접기", str(f3["btn"]))
    pg.evaluate("window.resetFilters(true)")
    pg.wait_for_timeout(150)
    quiet_pure = pg.evaluate("() => (window.__NEXAFEED__ && window.__NEXAFEED__.classifyEmpty) ? window.__NEXAFEED__.classifyEmpty([], []) : {}")
    ok(quiet_pure.get("kind") == "quiet" and "0건(해당 없음)" in quiet_pure.get("msg", ""),
       "[feed] 0건(해당 없음) 분류 문구", str(quiet_pure.get("msg")))
    ok(f1["overflow"] == 0, "[feed] 가로 넘침 0px", str(f1["overflow"]))
    ctx.close()

    # ---------------- E. 피드 신선도 (12-24 09:21) ----------------
    ctx = new_ctx(browser, vp, kst_ms(2026, 12, 24, 9, 21))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{base}/feed/", wait_until="domcontentloaded")
    pg.wait_for_selector("#feed-groups article.fd", timeout=15000)
    fr = pg.evaluate("""() => {
      const cards = Array.from(document.querySelectorAll('#feed-groups article.fd'));
      function byId(id) { return cards.find(c => c.getAttribute('data-id') === id); }
      function officialHref(id) { const c = byId(id); const a = c && c.querySelector('.fd-official'); return a ? a.href : ''; }
      return {
        cards: cards.length,
        staleBadges: document.querySelectorAll('#feed-groups .fd-stale').length,
        staleAttr: cards.filter(c => c.getAttribute('data-stale') === '1').length,
        tpOfficial: officialHref('t-patch'),
        tpMissing: !!(byId('t-patch') && byId('t-patch').querySelector('.fd-stale-missing')),
        smMissing: !!(byId('s-maint') && byId('s-maint').querySelector('.fd-stale-missing')),
        smOfficial: officialHref('s-maint'),
        smText: byId('s-maint') ? byId('s-maint').innerText : '',
        arOfficial: officialHref('a-release'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
      };
    }""")
    ok(fr["cards"] == 16 and fr["staleBadges"] == 16 and fr["staleAttr"] == 16, "[feed 12-24] 모든 카드 확인 필요 배지",
       f"{fr['staleAttr']}/{fr['staleBadges']}")
    ok(fr["tpOfficial"].startswith("https://teamfighttactics.leagueoflegends.com") and not fr["tpMissing"],
       "[feed 12-24] t-patch 공식 링크", fr["tpOfficial"])
    ok(fr["smMissing"] and not fr["smOfficial"] and "공식 링크 없음(확인 필요)" in fr["smText"],
       "[feed 12-24] s-maint 공식 링크 없음 정직 표기", fr["smText"][:80])
    ok(fr["arOfficial"].startswith("https://blog.ko.playstation.com"),
       "[feed 12-24] a-release 데이터에 있는 공식 발표 링크", fr["arOfficial"])
    ok(fr["overflow"] == 0, "[feed 12-24] 가로 넘침 0px", str(fr["overflow"]))
    shot(pg, shots, f"{vp_name}_feed_stale")
    ctx.close()

    return {"viewport": vp_name, "checks": checks, "problems": problems, "errors": errors}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None)
    ap.add_argument("--dist", default=None)
    ap.add_argument("--shots", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    server = None
    base = args.url
    if not base:
        dist = Path(args.dist) if args.dist else DEFAULT_DIST
        if not (dist / "index.html").exists():
            print("dist 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
            return 2
        server, base = start_server(dist)

    results = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for name, vp in VIEWPORTS:
                results.append(run_viewport(browser, base, name, vp, shots))
            browser.close()
    finally:
        if server:
            server.shutdown()

    total = sum(len(r["checks"]) for r in results)
    failed = sum(len(r["problems"]) for r in results)
    errs = sum(len(r["errors"]) for r in results)
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if failed or errs:
        print(f"[037-E e2e] 실패 — 검사 {total}건 · 실패 {failed}건 · 오류 {errs}건")
        for r in results:
            for p in r["problems"]:
                print("  - [" + r["viewport"] + "] " + p)
            for e in r["errors"]:
                print("  ! [" + r["viewport"] + "] " + e)
        return 1
    print(f"[037-E e2e] 통과 — 2개 뷰포트(390×844 · 1280×800) · 검사 {total}건 · 실패 0 · 콘솔/페이지 오류 0")
    for r in results:
        print(f"  · {r['viewport']}: 검사 {len(r['checks'])}건 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
