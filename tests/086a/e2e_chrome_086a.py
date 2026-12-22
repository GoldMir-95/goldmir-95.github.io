#!/usr/bin/env python3
"""086-A nexa-chrome.css lede·crumb 정렬 — Playwright E2E (로컬 dist).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/086a/e2e_chrome_086a.py [--dist dist]

검증 요약
- 390×844(light/dark) · 1280×800(light)
- .nx-crumb: 링크 글자와 구분자/현재 페이지 글자의 세로 위치 일치(textTopDiff ≤ 1px),
  12px 하한, 모바일 한 줄 고정(scrollWidth ≤ clientWidth, 글자 줄바꿈 없음)
- .nx-lede: 1줄 클램프 해소 — 2줄→2줄, 3줄→3줄 온전히 노출(clip=False),
  가장 긴 ananta는 최대 3줄까지만 표시(line-clamp 3)
- 대표 허브 5종(ananta·dednet·palworld-mobile·genshin·gta-6) + 영향/회귀 허브
  (tft·pokemon·maplestory·sts2·arc-raiders·codes·calendar·feed·my): 가로 넘침 0,
  깨진 이미지 0, pageerror 0, GTA 6 자체 빵부스러기 규칙(12.5px) 불변
"""
from __future__ import annotations

import argparse
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

PAGES = [
    ("ananta", "/ko/ananta/"),
    ("dednet", "/ko/dednet/"),
    ("palworld-mobile", "/ko/palworld-mobile/"),
    ("genshin", "/genshin/"),
    ("gta-6", "/ko/gta-6/"),
    ("tft", "/tft/"),
    ("pokemon", "/pokemon/"),
    ("maplestory", "/maplestory/"),
    ("sts2", "/sts2/"),
    ("arc-raiders", "/arc-raiders/"),
    ("codes", "/codes/"),
    ("calendar", "/calendar/"),
    ("feed", "/feed/"),
    ("my", "/my/"),
]
CONFIGS = [("m-light", 390, 844, "light"), ("m-dark", 390, 844, "dark"), ("d-light", 1280, 800, "light")]
FULL_LEDE_PAGES = {"tft", "pokemon", "maplestory", "sts2", "arc-raiders"}  # 086-A로 온전히 노출돼야 하는 허브
THEME_KEYS = ["nexa:theme:v1", "gi_theme", "sr_theme", "wu_theme", "sp_theme", "nexa:lol:theme",
              "nexa:tft:theme", "nexa:pkm:theme", "nexa:maple:theme", "nexa:sts2:theme", "nexa:arc:theme",
              "nexa:calendar:theme", "nexa:codes:theme", "nexa:feed:theme", "nexa:my:theme"]

JS = r"""
() => {
  const textRect = el => {
    if (!el) return null;
    const tn = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
    if (!tn.length) return null;
    const r = document.createRange();
    r.setStart(tn[0], 0); r.setEnd(tn[0], tn[0].textContent.length);
    const b = r.getBoundingClientRect();
    return {top: Math.round(b.top + window.scrollY), bottom: Math.round(b.bottom + window.scrollY), h: Math.round(b.height)};
  };
  const cr = document.querySelector('.nx-crumb');
  let crumb = null;
  if (cr) {
    const kids = [...cr.children];
    crumb = {
      fontSize: getComputedStyle(cr).fontSize,
      align: getComputedStyle(cr).alignItems,
      wrap: getComputedStyle(cr).flexWrap,
      height: Math.round(cr.getBoundingClientRect().height),
      scrollW: cr.scrollWidth, clientW: cr.clientWidth,
      children: kids.map(k => ({tag: k.tagName, cur: k.getAttribute('aria-current'), fs: getComputedStyle(k).fontSize,
        text: textRect(k), curOverflow: k.getAttribute('aria-current') ? getComputedStyle(k).overflow : '', curEllipsis: k.getAttribute('aria-current') ? getComputedStyle(k).textOverflow : ''})),
    };
  }
  const les = [...document.querySelectorAll('.nx-lede')].map(el => {
    const cs = getComputedStyle(el);
    const lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.5);
    return {fs: cs.fontSize, clamp: cs.webkitLineClamp, clientH: el.clientHeight, scrollH: el.scrollHeight,
      linesShown: Math.round(el.clientHeight / lh), fullLines: Math.round(el.scrollHeight / lh),
      clipped: el.scrollHeight > el.clientHeight + 1};
  });
  const de = document.documentElement;
  return {overflowX: de.scrollWidth - de.clientWidth, broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length, crumb, ledes: les};
}
"""

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    dist = Path(args.dist)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for slug, path in PAGES:
            out[slug] = {}
            for cname, w, h, theme in CONFIGS:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                ctx.add_init_script("try{" + "".join(f"localStorage.setItem('{k}', '{theme}');" for k in THEME_KEYS) + "}catch(e){}")
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:160]))
                page.route("**/*", lambda r: r.continue_() if (r.request.url.startswith(base) or r.request.url.startswith("data:") or r.request.url.startswith("blob:")) else r.abort())
                page.goto(base + path, wait_until="load", timeout=30000)
                page.wait_for_timeout(700)
                d = page.evaluate(JS)
                d["pageerrors"] = errs
                out[slug][cname] = d
                tag = f"{slug}/{cname}"
                check(f"{tag} 가로 넘침 0", d["overflowX"] == 0)
                check(f"{tag} 깨진 이미지 0", d["broken"] == 0)
                check(f"{tag} pageerror 0", len(errs) == 0)

                cr = d.get("crumb")
                if cr:
                    texts = [k["text"] for k in cr["children"] if k["text"]]
                    tops = [t["top"] for t in texts]
                    diff = (max(tops) - min(tops)) if tops else 0
                    check(f"{tag} crumb 글자 세로 정렬(차 {diff}px ≤ 1)", diff <= 1)
                    check(f"{tag} crumb 모든 글자 12px 하한", all(float(k["fs"].rstrip("px")) >= 12.0 for k in cr["children"]))
                    if slug != "gta-6":
                        check(f"{tag} crumb align-items center", cr["align"] == "center")
                        if w <= 640:
                            check(f"{tag} 모바일 crumb 한 줄(넘침 없음)", cr["scrollW"] <= cr["clientW"] + 1 and cr["wrap"] == "nowrap")
                            cur = [k for k in cr["children"] if k["cur"]]
                            check(f"{tag} 모바일 현재 페이지 말줄임 준비", bool(cur) and cur[0]["curEllipsis"] == "ellipsis" and cur[0]["curOverflow"] == "hidden")
                    else:
                        check(f"{tag} GTA 6 g6-crumb 12.5px 규칙 불변", all(k["fs"] == "12.5px" for k in cr["children"]))

                les = d.get("ledes") or []
                check(f"{tag} nx-lede 1줄 강제 클램프 없음", all(l["clamp"] != "1" for l in les))
                if slug in FULL_LEDE_PAGES:
                    check(f"{tag} nx-lede 온전히 노출(clip=False)", bool(les) and all(not l["clipped"] for l in les))
                if slug == "ananta":
                    check(f"{tag} ananta nx-lede 최대 3줄", bool(les) and all(l["clamp"] == "3" and l["linesShown"] == 3 for l in les))
                if les:
                    print(f"  · {tag} lede fs={les[0]['fs']} clamp={les[0]['clamp']} lines={les[0]['linesShown']}/{les[0]['fullLines']} clip={les[0]['clipped']}")
                ctx.close()
        browser.close()
    if args.json:
        Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
