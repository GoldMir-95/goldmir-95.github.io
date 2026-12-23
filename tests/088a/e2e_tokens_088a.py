#!/usr/bin/env python3
"""088-A 디자인 토큰·theme-color·의미 배지 — Playwright E2E (로컬 dist).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/088a/e2e_tokens_088a.py [--dist dist] [--shots work/uxui-088a-shots]

검증 요약
- 대상: 홈 `/ko/` · `/ko/ananta/` · `/ko/gta-6/` · `/my/`
- 390×844 · 1280×800, light / dark (총 16칸)
- theme-color 메타: 홈(다크 고정)=#0b0d12 · 서브 페이지 light #f7f8fa / dark #0b0d12 ·
  서브 페이지 헤더 토글 클릭 시 메타 실시간 전환(라이트↔다크) · /my/ 게임 틴트 유지
- `--nx-*` 토큰 해석값(--nx-bg / 의미색)이 테마에 맞게 계산됨
- 의미 배지(.nx-tag--official·--reported·--unannounced·--upcoming / .badge.*)가
  두 클래스 계열 모두 같은 토큰 색·미발표 점선으로 렌더됨
- 076e A안 로고 표시 · 086-A crumb 12px/lede 3줄 · 086-B 모바일 H1 불변
- 가로 넘침 0 · 깨진 이미지 0 · pageerror 0, 스크린샷 16장 저장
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
    ("home", "/ko/", "hub"),
    ("ananta", "/ko/ananta/", "base"),
    ("gta-6", "/ko/gta-6/", "base"),
    ("my", "/my/", "my"),
]
CONFIGS = [("m-light", 390, 844, "light"), ("m-dark", 390, 844, "dark"),
           ("d-light", 1280, 800, "light"), ("d-dark", 1280, 800, "dark")]

# 테마별 기대값(hex는 토큰 정의와 동일)
EXPECT = {
    "light": {"bg": "#f7f8fa", "ok": "#047857", "info": "#0369a1", "warn": "#92400e", "muted2": "#5f6b7a"},
    "dark": {"bg": "#0b0d12", "ok": "#34d399", "info": "#4cc9f0", "warn": "#ffd166", "muted2": "#8a95ad"},
}

JS = r"""
() => {
  const hex = (v) => (v || '').trim().toLowerCase();
  const tok = (n) => hex(getComputedStyle(document.documentElement).getPropertyValue(n));
  const meta = document.querySelector('meta[name="theme-color"]');
  const de = document.documentElement;
  const body = getComputedStyle(document.body);

  // 의미 배지 실측 — 임시 노드를 붙여 계산값을 읽고 바로 제거
  const probe = document.createElement('div');
  probe.style.position = 'absolute';
  probe.style.left = '-9999px';
  probe.style.top = '0';
  probe.innerHTML =
    '<span class="nx-tag nx-tag--official">공식</span>' +
    '<span class="nx-tag nx-tag--reported">보도</span>' +
    '<span class="nx-tag nx-tag--unannounced">미발표</span>' +
    '<span class="nx-tag nx-tag--upcoming">예정</span>' +
    '<span class="badge official">공식</span>' +
    '<span class="badge reported">보도</span>' +
    '<span class="badge unannounced">미발표</span>' +
    '<span class="badge upcoming">예정</span>';
  document.body.appendChild(probe);
  const badges = {};
  for (const el of probe.children) {
    const cs = getComputedStyle(el);
    const cls = [...el.classList].find(c => c !== 'nx-tag' && c !== 'badge');
    const key = (el.classList.contains('nx-tag') ? 'tag:' : 'badge:') + cls.replace('nx-tag--', '');
    badges[key] = { color: cs.color, borderStyle: cs.borderTopStyle, bg: cs.backgroundColor };
  }
  probe.remove();

  const logo = (() => {
    const dark = document.querySelector('.nx-brand-logo--dark');
    const light = document.querySelector('.nx-brand-logo--light');
    const vis = (el) => !!el && getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().width > 0;
    return { dark: vis(dark), light: vis(light), darkOk: !!dark && dark.complete && dark.naturalWidth > 0,
             lightOk: !!light && light.complete && light.naturalWidth > 0 };
  })();

  const crumb = document.querySelector('.nx-crumb');
  const lede = document.querySelector('.nx-lede');
  const h1 = document.querySelector('main h1, .nx-main h1, h1');
  const mq640 = window.matchMedia('(max-width: 640px)').matches;

  return {
    title: document.title,
    dataTheme: de.getAttribute('data-theme'),
    fixed: de.getAttribute('data-theme-fixed'),
    themeColor: meta ? meta.getAttribute('content') : null,
    tokens: { bg: tok('--nx-bg'), ok: tok('--nx-ok'), info: tok('--nx-info'), warn: tok('--nx-warn'),
              muted2: tok('--nx-muted-2'), touch: hex(getComputedStyle(de).getPropertyValue('--nx-touch')) },
    badges,
    logo,
    overflowX: de.scrollWidth - de.clientWidth,
    // lazy·화면 밖 이미지는 아직 안 받았을 수 있어(naturalWidth 0) 제외
    broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0
      && i.getAttribute('loading') !== 'lazy' && i.getBoundingClientRect().width > 0).length,
    crumbFs: crumb ? getComputedStyle(crumb).fontSize : null,
    crumbAlign: crumb ? getComputedStyle(crumb).alignItems : null,
    ledeClamp: lede ? getComputedStyle(lede).webkitLineClamp : null,
    h1: h1 ? { text: (h1.textContent || '').trim().slice(0, 30), fs: getComputedStyle(h1).fontSize,
               rectW: Math.round(h1.getBoundingClientRect().width), mq640 } : null,
    toggleExists: !!document.querySelector('[data-theme-toggle]'),
  };
}
"""

# 서브 페이지(헤더 토글 있음)에서 클릭 → data-theme · meta 변화 확인
TOGGLE_JS = r"""
() => {
  const meta = document.querySelector('meta[name="theme-color"]');
  const btn = document.querySelector('[data-theme-toggle]');
  if (!btn) return { clickable: false };
  const before = { theme: document.documentElement.getAttribute('data-theme'), meta: meta ? meta.getAttribute('content') : null };
  btn.click();
  const after = { theme: document.documentElement.getAttribute('data-theme'), meta: meta ? meta.getAttribute('content') : null };
  btn.click();
  const back = { theme: document.documentElement.getAttribute('data-theme'), meta: meta ? meta.getAttribute('content') : null };
  return { clickable: true, before, after, back };
}
"""

passed = failed = 0
failures: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        failures.append(name)
        print(f"FAIL {name}" + (f"  -- {detail}" if detail else ""))


def rgb(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    return "rgb({}, {}, {})".format(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default="/workspace/work/uxui-088a-shots")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    dist = Path(args.dist)
    shots = Path(args.shots)
    shots.mkdir(parents=True, exist_ok=True)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for slug, path, kind in PAGES:
            out[slug] = {}
            for cname, w, h, theme in CONFIGS:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                # 테마 저장값 — base.html 페이지는 nexa:theme:v1, /my/는 nexa:my:theme
                key = "nexa:my:theme" if kind == "my" else "nexa:theme:v1"
                ctx.add_init_script(f"try{{localStorage.setItem('{key}', '{theme}');}}catch(e){{}}")
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:160]))
                page.route("**/*", lambda r: r.continue_() if (r.request.url.startswith(base) or r.request.url.startswith("data:") or r.request.url.startswith("blob:")) else r.abort())
                page.goto(base + path, wait_until="load", timeout=30000)
                page.wait_for_timeout(700)

                d = page.evaluate(JS)
                d["pageerrors"] = errs
                d["toggle"] = page.evaluate(TOGGLE_JS) if kind == "base" else None
                out[slug][cname] = d

                tag = f"{slug}/{cname}"
                # 홈은 data-theme-fixed="dark" — 저장값과 무관하게 다크 토큰이 계산된다
                eff = "dark" if kind == "hub" else theme
                exp = EXPECT[eff]
                # 테마·토큰 기대값
                if kind == "my":
                    exp_meta = "#f5f3fb"     # 게임 틴트 — 허브 메타 동기화는 후속
                    exp_bg = exp["bg"]
                elif kind == "hub":
                    exp_meta = "#0b0d12"     # 홈은 다크 고정
                    exp_bg = "#0b0d12"
                else:
                    exp_meta = exp["bg"]
                    exp_bg = exp["bg"]

                check(f"{tag} 가로 넘침 0", d["overflowX"] == 0, str(d["overflowX"]))
                check(f"{tag} 깨진 이미지 0", d["broken"] == 0, str(d["broken"]))
                check(f"{tag} pageerror 0", len(errs) == 0, "; ".join(errs))
                check(f"{tag} theme-color = {exp_meta}", (d["themeColor"] or "").lower() == exp_meta, str(d["themeColor"]))
                check(f"{tag} --nx-bg = {exp_bg}", d["tokens"]["bg"] == exp_bg, d["tokens"]["bg"])
                check(f"{tag} 의미 토큰(--nx-ok/info/warn/muted-2) = 테마 값",
                      d["tokens"]["ok"] == exp["ok"] and d["tokens"]["info"] == exp["info"]
                      and d["tokens"]["warn"] == exp["warn"] and d["tokens"]["muted2"] == exp["muted2"],
                      json.dumps(d["tokens"], ensure_ascii=False))
                check(f"{tag} --nx-touch = 44px", d["tokens"]["touch"] == "44px", d["tokens"]["touch"])

                # 의미 배지 렌더: 두 계열 모두 같은 토큰 색 · 미발표는 점선
                b = d["badges"]
                check(f"{tag} .nx-tag--official = ok 색", b["tag:official"]["color"] == rgb(exp["ok"]), b["tag:official"]["color"])
                check(f"{tag} .badge.official = ok 색", b["badge:official"]["color"] == rgb(exp["ok"]), b["badge:official"]["color"])
                check(f"{tag} .nx-tag--reported = info 색", b["tag:reported"]["color"] == rgb(exp["info"]), b["tag:reported"]["color"])
                check(f"{tag} .badge.reported = info 색", b["badge:reported"]["color"] == rgb(exp["info"]), b["badge:reported"]["color"])
                check(f"{tag} .nx-tag--upcoming = warn 색", b["tag:upcoming"]["color"] == rgb(exp["warn"]), b["tag:upcoming"]["color"])
                check(f"{tag} .badge.upcoming = warn 색", b["badge:upcoming"]["color"] == rgb(exp["warn"]), b["badge:upcoming"]["color"])
                check(f"{tag} .nx-tag--unannounced 점선 + muted-2",
                      b["tag:unannounced"]["borderStyle"] == "dashed" and b["tag:unannounced"]["color"] == rgb(exp["muted2"]),
                      json.dumps(b["tag:unannounced"]))
                check(f"{tag} .badge.unannounced 점선 + muted-2",
                      b["badge:unannounced"]["borderStyle"] == "dashed" and b["badge:unannounced"]["color"] == rgb(exp["muted2"]),
                      json.dumps(b["badge:unannounced"]))
                check(f"{tag} .nx-tag--unannounced 투명 배경", b["tag:unannounced"]["bg"] == "rgba(0, 0, 0, 0)", b["tag:unannounced"]["bg"])

                # 076e A안 로고 — 현재 테마 로고만 보이고 이미지 로드됨
                lg = d["logo"]
                if eff == "dark":
                    check(f"{tag} 076e A안 다크 로고 표시", lg["dark"] and lg["darkOk"] and not lg["light"], json.dumps(lg))
                else:
                    check(f"{tag} 076e A안 라이트 로고 표시", lg["light"] and lg["lightOk"] and not lg["dark"], json.dumps(lg))

                # 086-A: crumb 12px/정렬, lede 3줄 (GTA 6 g6-crumb는 자체 12.5px 규칙)
                if d["crumbFs"] is not None:
                    if slug == "gta-6":
                        check(f"{tag} gta-6 g6-crumb 12.5px 규칙 불변", d["crumbFs"] == "12.5px", str(d["crumbFs"]))
                    else:
                        check(f"{tag} 086-A crumb 12px", d["crumbFs"] == "12px", str(d["crumbFs"]))
                        check(f"{tag} 086-A crumb align-items center", d["crumbAlign"] == "center", str(d["crumbAlign"]))
                if d["ledeClamp"] is not None:
                    check(f"{tag} 086-A lede 3줄 클램프", d["ledeClamp"] == "3", str(d["ledeClamp"]))

                # 086-B: 모바일 H1 — oneflow 페이지(/my/)는 19px 1줄 규칙, 서브 페이지는 ≥20px 유지
                if d["h1"] and w <= 640:
                    fs = float(d["h1"]["fs"].replace("px", ""))
                    if slug == "my":
                        check(f"{tag} 086-B 모바일 H1 19px 규칙 유지", abs(fs - 19) < 0.6, d["h1"]["fs"])
                    elif slug in ("ananta", "gta-6"):
                        check(f"{tag} 모바일 H1 노출(≥20px)", fs >= 20.0, d["h1"]["fs"])

                # 서브 페이지: 헤더 토글 클릭 시 theme-color 실시간 전환
                if kind == "base":
                    tg = d["toggle"]
                    check(f"{tag} 헤더 테마 토글 존재", tg and tg.get("clickable"), json.dumps(tg, ensure_ascii=False))
                    if tg and tg.get("clickable"):
                        other_meta = "#0b0d12" if theme == "light" else "#f7f8fa"
                        check(f"{tag} 토글 클릭 → theme-color {other_meta}",
                              (tg["after"]["meta"] or "").lower() == other_meta, json.dumps(tg["after"]))
                        check(f"{tag} 토글 재클릭 → theme-color 원복",
                              (tg["back"]["meta"] or "").lower() == exp_meta, json.dumps(tg["back"]))
                        check(f"{tag} 토글 클릭 → data-theme 전환",
                              tg["before"]["theme"] != tg["after"]["theme"] and tg["before"]["theme"] == tg["back"]["theme"],
                              json.dumps(tg, ensure_ascii=False))

                # 스크린샷 (토글 왕복 후 원래 테마로 돌아온 상태)
                shot = shots / f"088a-{slug}-{w}-{theme}.jpg"
                page.screenshot(path=str(shot), type="jpeg", quality=80)
                print(f"  · shot {shot.name} theme-color={d['themeColor']} overflowX={d['overflowX']}")
                ctx.close()
        browser.close()

    if args.json:
        Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{passed} passed, {failed} failed")
    if failures:
        print("failed:", "; ".join(failures[:20]))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
