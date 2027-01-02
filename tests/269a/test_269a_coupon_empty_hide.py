#!/usr/bin/env python3
"""269-A Queue 1: 빈 쿠폰 그룹 / soft 라벨 숨김 렌더 자동 가드 (Playwright · 로컬 dist).

    TZ=UTC python3 scripts/build.py --clean
    PATH=/workspace/tools/node/bin:$PATH python3 -m pytest tests/269a -q
    PATH=/workspace/tools/node/bin:$PATH python3 tests/269a/test_269a_coupon_empty_hide.py

검증 범위 (실제 브라우저 DOM 렌더 결과)
  1) genshin — NEXA_CODES 의 '사용 성공 제보'(user_reported_success) 그룹이 0건일 때
     #code-confirmed 본문과 직전 H3('사용 성공 제보')가 모두 hidden.
     (미검증·만료 확인 중 그룹도 비면 본문·H3 숨김.)
  2) starrail · wuwa — soft(미검증·만료 확인 중) 그룹이 0건일 때
     #code-soft-label.hidden === true 이고 빈 컨테이너(#code-soft)가 화면에 노출되지 않음
     (자식 0 · 높이 0 · Playwright is_visible false).
  3) 현행 nexa-shared-data.js 실데이터 회귀 — 각 상태 개수만큼 행이 렌더되고,
     0건 그룹만 숨겨지며, 데이터가 있는 그룹은 정상 표시.
  4) 추가 양성 검증 — genshin 에 reported+success 코드가 있는 스텁에서는
     #code-confirmed 와 직전 H3 가 다시 보이고 1행이 렌더됨.

환경 메모
  · Playwright chromium 은 LD_LIBRARY_PATH=/workspace/.cache/debs/root/usr/lib/x86_64-linux-gnu 가 필요할 수 있다.
  · node(=/workspace/tools/node/bin) 는 실데이터 상태 개수 교차 계산에 쓰며, 없으면 skip.
  · dist 에 252-B 쿠폰 SSOT 렌더(#code-confirmed)가 없으면 먼저 build.py --clean 이 필요하다.
"""
from __future__ import annotations

import functools
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SHARED_SRC = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
NODE = shutil.which("node")
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

GAMES = ("genshin", "starrail", "wuwa")


class CheckLog:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[tuple[str, str]] = []

    def check(self, name: str, cond: bool, detail: str = "") -> None:
        if cond:
            self.passed += 1
            print(f"PASS {name}")
        else:
            self.failed.append((name, detail))
            print(f"FAIL {name} {detail}")


def _skip_reason() -> str | None:
    if not NODE:
        return "node 없음 (PATH=/workspace/tools/node/bin:$PATH 필요)"
    if not HAS_PLAYWRIGHT:
        return "playwright 미설치"
    for slug in GAMES:
        page = DIST / slug / "index.html"
        if not page.exists():
            return f"dist/{slug}/index.html 없음 — build.py --clean 먼저 실행"
        html = page.read_text(encoding="utf-8")
        required = ('id="code-confirmed"',) if slug == "genshin" else ('id="code-soft-label"',)
        if any(tok not in html for tok in required) or "nexa-shared-data" not in html:
            return f"dist/{slug}/index.html 가 오래됨 — build.py --clean 먼저 실행"
    if not (DIST / "assets" / "js" / "nexa-shared-data.js").exists():
        return "dist/assets/js/nexa-shared-data.js 없음 — build.py --clean 먼저 실행"
    return None


def _real_counts() -> dict:
    """현행 nexa-shared-data.js 를 Node 로 읽어 게임·상태별 개수."""
    js = (
        "const C=require(process.argv[1]); const now=new Date();"
        "const sp=C.splitCodes(now); const out={};"
        "for(const c of sp.active){const st=C.classifyCodeStatus(c,now);"
        "out[c.g]=out[c.g]||{}; out[c.g][st]=(out[c.g][st]||0)+1;}"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", js, str(SHARED_SRC)], capture_output=True, text=True, timeout=30)
    if res.returncode != 0:
        raise RuntimeError(f"node nexa-shared-data 실패: {res.stderr[:400]}")
    return json.loads(res.stdout)


def _stub_from_shared(active: list[dict]) -> str:
    src = (DIST / "assets" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
    m = re.search(r"var ACTIVE = (\[.*?\n  \]);", src, re.S)
    if not m:
        raise RuntimeError("nexa-shared-data.js 에서 ACTIVE 배열을 찾지 못했습니다")
    return src[:m.start(1)] + json.dumps(active, ensure_ascii=False, separators=(",", ":")) + src[m.end(1):]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def _start_server(directory: Path):
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(directory))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _open_coupon_tab(browser, base: str, slug: str, stub_body: str | None):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")

    def route(r):
        url = r.request.url
        if not url.startswith(base):
            return r.abort()
        if stub_body is not None and "nexa-shared-data.js" in url:
            return r.fulfill(status=200, content_type="application/javascript", body=stub_body)
        return r.continue_()

    ctx.route("**/*", route)
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/{slug}/", wait_until="domcontentloaded")
    btn = page.wait_for_selector("button[onclick*=\"switchTab('codes')\"]", timeout=8000)
    btn.click()
    page.wait_for_selector("#panel-codes", timeout=5000)
    page.wait_for_timeout(250)
    return ctx, page, errors


def _state(page) -> dict:
    return page.evaluate(
        """() => {
          const box = (id) => {
            const e = document.getElementById(id);
            if (!e) return null;
            const r = e.getBoundingClientRect();
            const cs = getComputedStyle(e);
            return {
              hidden: e.hidden === true,
              rows: e.children.length,
              height: Math.round(r.height),
              width: Math.round(r.width),
              display: cs.display,
              text: (e.textContent || '').trim(),
              prevHidden: e.previousElementSibling ? e.previousElementSibling.hidden === true : null,
              prevText: e.previousElementSibling ? (e.previousElementSibling.textContent || '').trim() : ''
            };
          };
          const visible = (id) => {
            const e = document.getElementById(id);
            if (!e) return null;
            const r = e.getBoundingClientRect();
            return r.height > 0 && r.width > 0 && getComputedStyle(e).visibility !== 'hidden';
          };
          return {
            confirmed: box('code-confirmed'), checking: box('code-checking'),
            soft: box('code-soft'), official: box('code-official'), active: box('code-active'),
            softLabel: box('code-soft-label'),
            visibleSoft: visible('code-soft'), visibleSoftLabel: visible('code-soft-label'),
            visibleConfirmed: visible('code-confirmed'),
          };
        }"""
    )


def _expected(counts: dict, game: str) -> dict:
    c = counts.get(game) or {}
    return {
        "official": c.get("official_active", 0),
        "confirmed": c.get("user_reported_success", 0),
        "checking": c.get("verifying_expiry", 0),
        "unverified": c.get("unverified", 0),
    }


def run_all() -> CheckLog:
    from playwright.sync_api import sync_playwright

    log = CheckLog()
    server, base = _start_server(DIST)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            # ------------------------------------------------------------ #
            # 1) 모두 빈 스텁 (ACTIVE = [])
            # ------------------------------------------------------------ #
            empty_stub = _stub_from_shared([])
            for slug in GAMES:
                ctx, page, errs = _open_coupon_tab(browser, base, slug, empty_stub)
                s = _state(page)
                log.check(f"[empty:{slug}] 페이지 오류 0", not errs, str(errs[:2]))
                if slug == "genshin":
                    log.check("[empty:genshin] 사용 성공 제보 본문 hidden",
                              s["confirmed"]["hidden"] is True, str(s["confirmed"]))
                    log.check("[empty:genshin] 직전 H3('사용 성공 제보') hidden",
                              s["confirmed"]["prevHidden"] is True and "사용 성공 제보" in s["confirmed"]["prevText"],
                              str(s["confirmed"]))
                    log.check("[empty:genshin] 미검증(제보만) 본문·H3 hidden",
                              s["soft"]["hidden"] is True and s["soft"]["prevHidden"] is True,
                              str(s["soft"]))
                    log.check("[empty:genshin] 만료 확인 중 본문·H3 hidden",
                              s["checking"]["hidden"] is True and s["checking"]["prevHidden"] is True,
                              str(s["checking"]))
                    log.check("[empty:genshin] 공식 코드 0건 빈 안내 표시",
                              "공식 확인 코드가 없습니다" in s["official"]["text"], s["official"]["text"][:80])
                else:
                    log.check(f"[empty:{slug}] soft 라벨 hidden === true",
                              s["softLabel"] is not None and s["softLabel"]["hidden"] is True,
                              str(s["softLabel"]))
                    log.check(f"[empty:{slug}] 빈 soft 컨테이너 비노출",
                              s["soft"]["rows"] == 0 and s["soft"]["text"] == ""
                              and s["soft"]["height"] == 0 and s["visibleSoft"] is False,
                              str(s["soft"]) + f" vis={s['visibleSoft']}")
                    log.check(f"[empty:{slug}] 활성 0건 빈 안내 표시",
                              "없습니다" in s["active"]["text"], s["active"]["text"][:80])
                ctx.close()

            # ------------------------------------------------------------ #
            # 2) 공식 코드만 있는 스텁 — 제보/soft 그룹이 0건인 실제 공백 시나리오
            # ------------------------------------------------------------ #
            official_only = [
                {"g": "genshin", "label": "원신", "code": "TESTGIFT", "reward": "테스트 보상",
                 "s": "official", "ends": "", "note": "스텁 · 공식 확인", "src": ""},
                {"g": "starrail", "label": "스타레일", "code": "TESTSR", "reward": "테스트 보상",
                 "s": "official", "ends": "", "note": "스텁 · 공식 확인", "src": ""},
                {"g": "wuwa", "label": "명조", "code": "TESTWW", "reward": "테스트 보상",
                 "s": "official", "ends": "", "note": "스텁 · 공식 확인", "src": ""},
            ]
            only_stub = _stub_from_shared(official_only)
            for slug in GAMES:
                ctx, page, errs = _open_coupon_tab(browser, base, slug, only_stub)
                s = _state(page)
                log.check(f"[official-only:{slug}] 페이지 오류 0", not errs, str(errs[:2]))
                if slug == "genshin":
                    log.check("[official-only:genshin] 공식 1행 정상 표시",
                              s["official"]["rows"] == 1 and s["official"]["hidden"] is False
                              and "TESTGIFT" in s["official"]["text"], str(s["official"]))
                    log.check("[official-only:genshin] 제보 그룹 0건 → 본문·H3 hidden",
                              s["confirmed"]["rows"] == 0 and s["confirmed"]["hidden"] is True
                              and s["confirmed"]["prevHidden"] is True, str(s["confirmed"]))
                    log.check("[official-only:genshin] 미검증·확인 중 그룹도 hidden",
                              s["soft"]["hidden"] is True and s["checking"]["hidden"] is True,
                              str(s["soft"]) + str(s["checking"]))
                else:
                    want_code = "TESTSR" if slug == "starrail" else "TESTWW"
                    log.check(f"[official-only:{slug}] 공식 1행 정상 표시",
                              s["active"]["rows"] == 1 and want_code in s["active"]["text"],
                              str(s["active"])[:200])
                    log.check(f"[official-only:{slug}] soft 라벨 hidden === true",
                              s["softLabel"]["hidden"] is True and s["visibleSoftLabel"] is False,
                              str(s["softLabel"]))
                    log.check(f"[official-only:{slug}] 빈 soft 컨테이너 비노출",
                              s["soft"]["rows"] == 0 and s["soft"]["height"] == 0
                              and s["visibleSoft"] is False, str(s["soft"]))
                ctx.close()

            # ------------------------------------------------------------ #
            # 3) genshin 사용 성공 제보 양성 케이스
            # ------------------------------------------------------------ #
            confirmed_stub = _stub_from_shared([
                {"g": "genshin", "label": "원신", "code": "TESTREPORT", "reward": "테스트 보상",
                 "s": "reported", "report": "success", "ends": "", "note": "스텁 · 사용 성공 제보", "src": ""},
                {"g": "genshin", "label": "원신", "code": "TESTGIFT2", "reward": "테스트 보상",
                 "s": "official", "ends": "", "note": "스텁 · 공식", "src": ""},
            ])
            ctx, page, errs = _open_coupon_tab(browser, base, "genshin", confirmed_stub)
            s = _state(page)
            log.check("[confirmed:genshin] 제보 1건 → 본문·H3 표시 · 1행",
                      s["confirmed"]["rows"] == 1 and s["confirmed"]["hidden"] is False
                      and s["confirmed"]["prevHidden"] is False and s["visibleConfirmed"] is True
                      and "TESTREPORT" in s["confirmed"]["text"], str(s["confirmed"]))
            log.check("[confirmed:genshin] 공식 1건 정상 표시 · 페이지 오류 0",
                      s["official"]["rows"] == 1 and not errs, str(errs[:2]))
            ctx.close()

            # ------------------------------------------------------------ #
            # 4) 현행 실데이터 회귀
            # ------------------------------------------------------------ #
            counts = _real_counts()
            for slug in GAMES:
                ctx, page, errs = _open_coupon_tab(browser, base, slug, None)
                s = _state(page)
                exp = _expected(counts, slug)
                log.check(f"[real:{slug}] 페이지 오류 0", not errs, str(errs[:2]))
                if slug == "genshin":
                    log.check("[real:genshin] 공식 코드 행 수 = SSOT official_active",
                              s["official"]["rows"] == exp["official"],
                              f"dom={s['official']['rows']} exp={exp}")
                    conf_zero = exp["confirmed"] == 0
                    log.check("[real:genshin] 사용 성공 제보 그룹 hidden 여부 = 0건 여부",
                              s["confirmed"]["hidden"] is conf_zero
                              and s["confirmed"]["prevHidden"] is conf_zero
                              and s["confirmed"]["rows"] == exp["confirmed"],
                              f"dom={s['confirmed']} exp={exp}")
                    chk_zero = exp["checking"] == 0
                    log.check("[real:genshin] 만료 확인 중 그룹 표시/hidden 정합",
                              s["checking"]["hidden"] is chk_zero
                              and s["checking"]["prevHidden"] is chk_zero
                              and s["checking"]["rows"] == exp["checking"],
                              f"dom={s['checking']} exp={exp}")
                    soft_zero = exp["unverified"] == 0
                    log.check("[real:genshin] 제보만(미검증) 그룹 표시/hidden 정합",
                              s["soft"]["hidden"] is soft_zero
                              and s["soft"]["prevHidden"] is soft_zero
                              and s["soft"]["rows"] == exp["unverified"],
                              f"dom={s['soft']} exp={exp}")
                else:
                    active_exp = exp["official"] + exp["confirmed"]
                    soft_exp = exp["unverified"] + exp["checking"]
                    log.check(f"[real:{slug}] 활성 행 수 = official+reported_success",
                              s["active"]["rows"] == active_exp,
                              f"dom={s['active']['rows']} exp={exp}")
                    log.check(f"[real:{slug}] soft 행 수 = unverified+verifying_expiry",
                              s["soft"]["rows"] == soft_exp,
                              f"dom={s['soft']['rows']} exp={exp}")
                    if soft_exp == 0:
                        log.check(f"[real:{slug}] soft 0건 → 라벨 hidden · 컨테이너 비노출",
                                  s["softLabel"]["hidden"] is True and s["visibleSoft"] is False,
                                  str(s["softLabel"]) + str(s["soft"]))
                    else:
                        log.check(f"[real:{slug}] soft 존재 → 라벨·컨테이너 정상 표시",
                                  s["softLabel"]["hidden"] is False and s["visibleSoftLabel"] is True
                                  and s["visibleSoft"] is True and s["soft"]["height"] > 0,
                                  str(s["softLabel"]) + str(s["soft"])[:120])
                ctx.close()
            browser.close()
    finally:
        server.shutdown()
    return log


def test_coupon_empty_hide_playwright():
    import pytest

    reason = _skip_reason()
    if reason:
        pytest.skip(reason)
    log = run_all()
    assert not log.failed, "; ".join(f"{n}: {d}" for n, d in log.failed)


def main() -> int:
    reason = _skip_reason()
    if reason:
        print(f"SKIP {reason}")
        return 0
    log = run_all()
    print(f"\n269a coupon empty-hide: {log.passed} passed, {len(log.failed)} failed")
    return 0 if not log.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
