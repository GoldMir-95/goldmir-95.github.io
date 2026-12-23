#!/usr/bin/env python3
"""088-A 디자인 토큰·theme-color·의미 배지·DESIGN.md — 정적 검증 (빌드 후 실행).

검증
1. nexa-chrome.css `--nx-*` 단일 출처 토큰(다크=홈 #0b0d12 기준, 라이트 #f7f8fa)
   - :root / html[data-theme="light"] 에서 같은 --nx-* 를 다른 값으로 재정의하지 않음
   - 다크 색은 nexa-home-dark.css 팔레트, 라이트 색은 style.css 라이트와 같은 값
2. app.js 가 테마 토글·로드 시 <meta name="theme-color"> 를 #f7f8fa↔#0b0d12 로 동기화
   (quickjs 로 실제 실행해 확인)
3. 의미 배지(공식/확정, 보도, 미발표 점선, 예정) 통일 스타일이 `.nx-tag--*` 와 `.badge.*` 양쪽에 존재
4. DESIGN.md 에 토큰·의미 배지·터치 44px 규칙 문서화
5. 절대 제약(보호 파일 불변) · 회귀 금지(076e A안 로고 · 086-A crumb/lede · 086-B 모바일 H1) 가드

실행: python3 tests/088a/test_tokens_088a.py   (종료 코드 0 = 전부 통과)
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "site" / "static" / "css"
SRC_DIR = ROOT / "site" / "static" / "js"

CHROME = (CSS / "nexa-chrome.css").read_text(encoding="utf-8")
APP_JS = (SRC_DIR / "app.js").read_text(encoding="utf-8")
DESIGN = (ROOT / "DESIGN.md").read_text(encoding="utf-8")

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


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def token_blocks(css: str):
    """최상위 :root / html[data-theme="light"] / html[data-theme="dark"] 블록의 (선택자, {토큰: 값})."""
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", strip_comments(css)):
        sel = " ".join(sel.split())
        if sel in (":root", 'html[data-theme="light"]', 'html[data-theme="dark"]'):
            out.append((sel, dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))))
    return out


blocks = token_blocks(CHROME)
root_all = [v for s, v in blocks if s == ":root"]
light_all = [v for s, v in blocks if s == 'html[data-theme="light"]']
root_tokens = {}
for v in root_all:
    root_tokens.update({k: " ".join(val.split()).lower() for k, val in v.items()})
light_tokens = {}
for v in light_all:
    light_tokens.update({k: " ".join(val.split()).lower() for k, val in v.items()})

# --- 1. 통합 토큰 -------------------------------------------------------------
dark_expected = {
    "--nx-bg": "#0b0d12", "--nx-bg-soft": "#0e1119",
    "--nx-surface": "#131722", "--nx-surface-2": "#171c29", "--nx-surface-3": "#1d2334",
    "--nx-border-solid": "#22283a", "--nx-border-strong-solid": "#2c3450",
    "--nx-text": "#f1f5f9", "--nx-muted": "#94a3b8", "--nx-muted-2": "#8a95ad",
    "--nx-accent": "#ff2e63",
    "--nx-ok": "#34d399", "--nx-info": "#4cc9f0", "--nx-warn": "#ffd166",
    "--nx-violet": "#a78bfa", "--nx-danger": "#ff6b8a",
}
for k, want in dark_expected.items():
    check(f"다크 토큰 {k} = {want}", root_tokens.get(k) == want, f"got={root_tokens.get(k)}")

light_expected = {
    "--nx-bg": "#f7f8fa", "--nx-bg-soft": "#eef0f4",
    "--nx-surface": "#ffffff", "--nx-surface-2": "#f4f6f9", "--nx-surface-3": "#e8ecf2",
    "--nx-border-solid": "#dde3ec", "--nx-border-strong-solid": "#c3ccd9",
    "--nx-text": "#1a2233", "--nx-muted": "#55606e", "--nx-muted-2": "#5f6b7a",
    "--nx-accent": "#c9184a",
    "--nx-ok": "#047857", "--nx-info": "#0369a1", "--nx-warn": "#92400e",
    "--nx-violet": "#7c3aed", "--nx-danger": "#be123c",
}
for k, want in light_expected.items():
    check(f"라이트 토큰 {k} = {want}", light_tokens.get(k) == want, f"got={light_tokens.get(k)}")

check("다크 토큰은 홈 다크 팔레트 기준(#0b0d12)",
      root_tokens.get("--nx-bg") == "#0b0d12"
      and root_tokens.get("--nx-surface") == "#131722"
      and root_tokens.get("--nx-border-solid") == "#22283a")
check("--nx-* 의미색 soft 쌍 존재(다크·라이트)",
      all(x in root_tokens for x in ("--nx-ok-soft", "--nx-info-soft", "--nx-warn-soft",
                                     "--nx-violet-soft", "--nx-danger-soft"))
      and all(x in light_tokens for x in ("--nx-ok-soft", "--nx-info-soft", "--nx-warn-soft",
                                           "--nx-violet-soft", "--nx-danger-soft")))
check("레이아웃·터치·배지 토큰 존재",
      root_tokens.get("--nx-touch") == "44px"
      and root_tokens.get("--nx-badge-pad") == "2px 9px"
      and "--nx-badge-radius" in root_tokens and "--nx-badge-font" in root_tokens
      and all(x in root_tokens for x in ("--nx-shell", "--nx-gutter", "--nx-header-h",
                                          "--nx-tabbar-h", "--nx-rail", "--nx-gap",
                                          "--nx-radius", "--nx-radius-sm")))

# 같은 토큰을 :root 블록에서 서로 다른 값으로 재정의하면 어느 값이 이기는지 파일 순서에 달린다.
conflicts = []
seen: dict[str, str] = {}
for v in root_all:
    for k, val in v.items():
        if not k.startswith("--nx-"):
            continue
        val = " ".join(val.split()).lower()
        if k in seen and seen[k] != val:
            conflicts.append(f"{k}: {seen[k]} vs {val}")
        seen[k] = val
check("nexa-chrome.css :root --nx-* 충돌 재정의 없음", not conflicts, "; ".join(conflicts))
lconflicts = []
seen_l: dict[str, str] = {}
for v in light_all:
    for k, val in v.items():
        val = " ".join(val.split()).lower()
        if k in seen_l and seen_l[k] != val:
            lconflicts.append(f"{k}: {seen_l[k]} vs {val}")
        seen_l[k] = val
check("nexa-chrome.css html[data-theme=light] 토큰 충돌 없음", not lconflicts, "; ".join(lconflicts))

# 다크 토큰이 홈 실제 팔레트(nexa-home-dark.css)와 일치
home_css = (CSS / "nexa-home-dark.css").read_text(encoding="utf-8")
home_bg = re.search(r"--nh-bg:\s*(#[0-9a-fA-F]{6})", home_css)
check("nexa-home-dark.css 바탕 = --nx-bg 다크 (#0b0d12)",
      bool(home_bg) and home_bg.group(1).lower() == "#0b0d12")
# 라이트 토큰이 style.css 라이트 값과 일치
style_css = (CSS / "style.css").read_text(encoding="utf-8")
m_light = re.search(r'html\[data-theme="light"\]\s*\{([^}]*)\}', strip_comments(style_css))
style_light = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m_light.group(1))) if m_light else {}
for style_key, nx_key in (("--bg", "--nx-bg"), ("--surface", "--nx-surface"),
                          ("--text", "--nx-text"), ("--muted", "--nx-muted"),
                          ("--accent", "--nx-accent")):
    sv = " ".join(style_light.get(style_key, "").split()).lower()
    check(f"라이트 {nx_key} == style.css {style_key}", sv == light_tokens.get(nx_key),
          f"style={sv!r} nx={light_tokens.get(nx_key)!r}")

# --- 2. app.js theme-color 동기화 ---------------------------------------------
check("app.js 가 meta[name=theme-color] 를 갱신",
      'meta[name="theme-color"]' in APP_JS and "metaTheme" in APP_JS
      and "#f7f8fa" in APP_JS and "#0b0d12" in APP_JS)
apply_body = re.search(r"function applyTheme\(next\)\s*\{(.*?)\n  \}", APP_JS, re.S)
check("applyTheme 안에서 테마별 theme-color 값을 설정",
      bool(apply_body) and "theme-color" in apply_body.group(1)
      and "#0b0d12" in apply_body.group(1) and "#f7f8fa" in apply_body.group(1))

try:
    import quickjs
except ImportError:  # pragma: no cover
    quickjs = None
    print("SKIP quickjs 없음 — app.js 실행 검증 생략")

THEME_HARNESS = r"""
var window = globalThis;
var __store = %s;
window.localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var __rootAttrs = {};
var __fixed = %s;
var __metaAttrs = { content: "#f7f8fa" };
var __meta = {
  setAttribute: function (k, v) { __metaAttrs[k] = String(v); },
  getAttribute: function (k) { return __metaAttrs[k] === undefined ? null : __metaAttrs[k]; }
};
var __btnListeners = {};
var __btn = {
  _attrs: {},
  setAttribute: function (k, v) { this._attrs[k] = String(v); },
  getAttribute: function (k) { return this._attrs[k] || null; },
  addEventListener: function (ev, fn) { (__btnListeners[ev] = __btnListeners[ev] || []).push(fn); }
};
var document = {
  documentElement: {
    setAttribute: function (k, v) { __rootAttrs[k] = String(v); },
    getAttribute: function (k) { return k === "data-theme-fixed" ? __fixed : (__rootAttrs[k] || null); },
    removeAttribute: function (k) { delete __rootAttrs[k]; }
  },
  body: null,
  getElementById: function () { return null; },
  querySelector: function (sel) {
    if (sel === 'meta[name="theme-color"]') return __meta;
    if (sel === "[data-theme-toggle]") return __btn;
    return null;
  },
  querySelectorAll: function (sel) { return sel === "[data-theme-toggle]" ? [__btn] : []; },
  addEventListener: function () {}
};
window.addEventListener = function () {};
"""

if quickjs is not None:
    def run_app(store: str, fixed: str) -> "quickjs.Context":
        ctx = quickjs.Context()
        ctx.eval(THEME_HARNESS % (store, fixed))
        ctx.eval(APP_JS)
        return ctx

    # 기본(저장값 없음): 라이트 → meta #f7f8fa
    ctx = run_app("{}", "null")
    check("로드 기본(라이트) theme-color = #f7f8fa",
          ctx.eval('__metaAttrs.content') == "#f7f8fa", ctx.eval('__metaAttrs.content'))
    # 토글 1회 → 다크 → meta #0b0d12
    ctx.eval('(__btnListeners.click || []).forEach(function (fn) { fn(); });')
    check("라이트→다크 토글 theme-color = #0b0d12",
          ctx.eval('__metaAttrs.content') == "#0b0d12", ctx.eval('__metaAttrs.content'))
    check("다크 토글 시 data-theme 속성 제거(기존 동작 유지)",
          ctx.eval('__rootAttrs["data-theme"] === undefined'))
    # 토글 재클릭 → 라이트 → meta #f7f8fa
    ctx.eval('(__btnListeners.click || []).forEach(function (fn) { fn(); });')
    check("다크→라이트 토글 theme-color = #f7f8fa",
          ctx.eval('__metaAttrs.content') == "#f7f8fa", ctx.eval('__metaAttrs.content'))

    # 저장값이 다크: 로드 직후 meta #0b0d12
    ctx_dark = run_app('{"nexa:theme:v1":"dark"}', "null")
    check("저장값 다크 로드 직후 theme-color = #0b0d12",
          ctx_dark.eval('__metaAttrs.content') == "#0b0d12", ctx_dark.eval('__metaAttrs.content'))

    # 홈(data-theme-fixed="dark"): 토글 없음, 로드 즉시 meta #0b0d12
    ctx_home = run_app('{}', '"dark"')
    check("홈(data-theme-fixed=dark) 로드 즉시 theme-color = #0b0d12",
          ctx_home.eval('__metaAttrs.content') == "#0b0d12", ctx_home.eval('__metaAttrs.content'))
    ctx_home.eval('(__btnListeners.click || []).forEach(function (fn) { fn(); });')
    check("홈은 테마 고정 — 토글 클릭해도 theme-color 유지",
          ctx_home.eval('__metaAttrs.content') == "#0b0d12")

# --- 3. 의미 배지 통일 스타일 --------------------------------------------------
chrome_plain = strip_comments(CHROME)
badge_needles = [
    (".nx-tag--official, .nx-tag--confirmed", "--nx-ok"),
    (".nx-tag--reported, .nx-tag--info", "--nx-info"),
    (".nx-tag--wait, .nx-tag--upcoming, .nx-tag--sample", "--nx-warn"),
    (".nx-tag--mute, .nx-tag--unannounced, .nx-tag--unconfirmed", "border-style: dashed"),
    (".badge.official, .badge.confirmed, .badge.active", "--nx-ok"),
    (".badge.reported, .badge.info", "--nx-info"),
    (".badge.upcoming, .badge.sample", "--nx-warn"),
    (".badge.unannounced, .badge.unconfirmed", "border-style: dashed"),
]
for selector, token in badge_needles:
    check(f"의미 배지 규칙 {selector} → {token}",
          selector in chrome_plain and token in chrome_plain)

dashed_rule = re.search(r"\.nx-tag--mute,\s*\.nx-tag--unannounced,\s*\.nx-tag--unconfirmed,[^{]*\{([^}]*)\}", chrome_plain)
check("미발표 배지: 점선 + 투명 배경 + --nx-muted-2",
      bool(dashed_rule) and "dashed" in dashed_rule.group(1)
      and "transparent" in dashed_rule.group(1) and "var(--nx-muted-2)" in dashed_rule.group(1))
check("배지 공통 치수 토큰 소비 (.nx-tag)",
      "var(--nx-badge-pad)" in chrome_plain and "var(--nx-badge-radius)" in chrome_plain
      and "var(--nx-badge-font)" in chrome_plain)
hard_badge_colors = []
for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", chrome_plain):
    if ("nx-tag--" in sel or "badge." in sel) and re.search(r"\bcolor:\s*(?:#[0-9a-fA-F]{3,8}|rgba)", body):
        hard_badge_colors.append(sel.strip()[:60])
check("의미 배지 규칙은 --nx-* 토큰 사용 (하드코딩 색 제거)",
      all(s not in chrome_plain for s in ("#b45309", "#6ee7b7", "#fbbf24"))
      and not hard_badge_colors, "; ".join(hard_badge_colors))
check("라이트 테마 의미 배지 우선 규칙 존재",
      'html[data-theme="light"] .nx-tag.nx-tag--ok' in chrome_plain
      and 'html[data-theme="light"] .badge.official' in chrome_plain
      and 'html[data-theme="light"] .nx-tag.nx-tag--mute' in chrome_plain)

# --- 4. DESIGN.md 문서화 ------------------------------------------------------
for needle in ("--nx-bg", "#0b0d12", "#f7f8fa", "theme-color", "--nx-touch", "44px",
               "의미 배지", ".badge.unannounced", ".nx-tag--unannounced", "점선"):
    check(f"DESIGN.md 문서화: {needle}", needle in DESIGN)
check("DESIGN.md 가 통합 토큰 단일 출처를 명시",
      "--nx-*" in DESIGN and "단일 출처" in DESIGN and "nexa-chrome.css" in DESIGN)
check("DESIGN.md 브랜드 244px A안 로고 규칙 유지(076e 회귀 금지)",
      "244px" in DESIGN and "nexa-logo-light.png" in DESIGN)

# --- 5. 절대 제약·회귀 가드 ----------------------------------------------------
PROTECTED = {
    "scripts/build.py": "351b8ec79192b891e9435d8ce478092a1174ec8df8749bd038addf881d8bc9a9",
    "site/templates/base.html": "27cc6388b5fa2f10402e7abb2cfd930c6511d88ba0b53d86d3aa6939d4e7ca72",
    "site/static/css/nexa-home-dark.css": "adab03a8388acd44497ee1a259d0317bf0f699648951ffd0703876ef31c23fe6",
    "site/static/css/nexa-oneflow.css": "2b91fd3105f59ee2eebb49ae5689764841c0394bcf65daa15823906c425a119f",
    "site/static/css/style.css": "22b623f7d9b86fb765f0641dc4048c22fa4f861c117b462e85843796ea34f964",
    "site/static/css/gta6-hub.css": "34449483f80a6a9afda30c56d8d65fc9a1aaf49ae7b0e1ffe368458c097f30b5",
}
for rel, want in PROTECTED.items():
    got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    check(f"보호 파일 불변: {rel}", got == want, f"sha256={got[:12]}…")

# 076e A안 「프리즘 넥서스」 가로 로고
for needle in (".nx-brand-logo--dark { display: block; }",
               'html[data-theme="light"] .nx-brand-logo--light { display: block; }',
               ".nx-brand-logo + .nx-brand-site { display: none; }",
               ".nx-brand { display: inline-flex; align-items: center; gap: 8px; flex: none; width: 244px;"):
    check(f"076e A안 로고 규칙 보존: {needle[:38]}", needle in chrome_plain)

# 086-A: .nx-crumb 12px/정렬 · .nx-lede 3줄
crumb = re.search(r"\.nx-crumb\s*\{([^}]*)\}", chrome_plain)
check("086-A .nx-crumb 12px/수직 정렬 보존",
      bool(crumb) and "align-items: center" in crumb.group(1)
      and "font-size: 12px" in crumb.group(1))
check("086-A .nx-lede 3줄 클램프 보존",
      bool(re.search(r"\.nx-lede\s*\{[^}]*-webkit-line-clamp:\s*3;", chrome_plain))
      and not re.search(r"\.nx-lede\s*\{[^}]*-webkit-line-clamp:\s*[12];", chrome_plain))
check("086-A 모바일 crumb 한 줄 고정 규칙 보존",
      ".nx-crumb:not(.g6-crumb) { flex-wrap: nowrap;" in chrome_plain)
check("086-A 모바일 900px nx-strip-inner minmax(0,1fr) 보존",
      ".nx-strip-inner { grid-template-columns: minmax(0, 1fr); gap: 14px; }" in chrome_plain)

# 086-B: 모바일 H1 (nexa-oneflow.css) — 파일 불변은 위 해시로 보장, 핵심 규칙도 확인
oneflow = (CSS / "nexa-oneflow.css").read_text(encoding="utf-8")
check("086-B 모바일 H1 규칙 존재(oneflow 불변)", "h1" in oneflow and "@media" in oneflow)

# dist 반영(빌드 후)
dist_css = ROOT / "dist" / "assets" / "css" / "nexa-chrome.css"
dist_js = ROOT / "dist" / "assets" / "js" / "app.js"
if dist_css.exists():
    check("dist/assets/css/nexa-chrome.css == 원본", dist_css.read_text(encoding="utf-8") == CHROME)
    check("dist/assets/js/app.js == 원본", dist_js.read_text(encoding="utf-8") == APP_JS)
else:
    print("SKIP dist 없음 — build.py 먼저 실행하면 dist 반영도 검사")

print(f"\n{passed} passed, {failed} failed")
if failures:
    print("failed:", "; ".join(failures))
raise SystemExit(0 if failed == 0 else 1)
