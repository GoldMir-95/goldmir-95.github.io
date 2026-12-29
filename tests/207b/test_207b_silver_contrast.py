#!/usr/bin/env python3
"""207-B 묶음 B: 실버 팰리스 대비 회귀 (P1-3).

실행: python3 tests/207b/test_207b_silver_contrast.py
브라우저 없이 실제 소스 토큰을 파싱해 WCAG 상대휘도로 계산한다.

배경(실측 재현): 실버 허브는 --panel* 없이 --surface* 계열만 정의하는데
nexa-164-165b.css 의 육성 빌드 행 배경이
var(--panel-2,var(--nx-surface-muted,#f6f8fc)) 라서 --nx-surface-muted 도
미정의인 탓에 밝은 #f6f8fc 로 떨어졌고, 다크 글자 --text #e7eaf1 과
1.13:1 로 붕괴했다. --surface-2/3 폴백 + .nx164-bval 명시 색으로 수리.
라이트 .db-tag--attr 은 다크 기준 속성색(밝은 값)이 흰 카드 위
1.52~2.72:1 라 글자만 color-mix 48% 로 어둡게 해 AA 를 넘긴다.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SILVER = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
CSS164 = (ROOT / "site/static/css/nexa-164-165b.css").read_text(encoding="utf-8")
A11Y = (ROOT / "site/static/css/nexa-203b-a11y.css").read_text(encoding="utf-8")
fails = []


def chk(cond, msg):
    print(("OK  " if cond else "FAIL") + " " + msg)
    if not cond:
        fails.append(msg)


def hx(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def lum(rgb):
    def f(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def cr(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def comp(fg, alpha, bg):  # fg 를 alpha 로 bg 위에 합성
    return tuple(round(x * alpha + y * (1 - alpha)) for x, y in zip(fg, bg))


def tokens(block_re, src):
    m = re.search(block_re + r"\s*\{(.*?)\}", src, re.S)
    assert m, block_re
    return {k: v.strip() for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))}


dark = tokens(r":root", SILVER)
light = {**dark, **tokens(r'html\[data-theme="light"\]', SILVER)}
# 203-B a11y 레이어가 실버 --text-3 를 테마별로 덮어쓴다(마지막 스타일시트)
for theme, tok in (("dark", dark), ("light", light)):
    sel = (r'html\[data-nxs-game="silver-palace"\]:not\(\[data-theme="light"\]\)'
           if theme == "dark" else
           r'html\[data-nxs-game="silver-palace"\]\[data-theme="light"\]')
    tok.update(tokens(sel, A11Y))

# ---- 전제: 실버는 --panel* 미정의, --surface* 정의 (붕괴 원인 고정) ----
chk(not any(k.startswith("--panel") for k in dark),
    "실버 :root 에 --panel* 없음 (폴백 경로가 실제 경로)")
chk(all(k in dark for k in ("--surface", "--surface-2", "--surface-3")),
    "실버 --surface/2/3 정의됨")
chk("--nx-surface-muted:" not in SILVER, "--nx-surface-muted 미정의 전제 유지")

# ---- 1) 육성 빌드 요약: 폴백 체인 + 명시 글자색 ----
for sel, chain in (
    (".nx164-brow", "var(--panel-2,var(--surface-2,"),
    (".nx164-rows li", "var(--panel-2,var(--surface-2,"),
    (".nx164-pill{", "var(--panel-3,var(--surface-3,"),
    (".nx164-spico{", "var(--panel-3,var(--surface-3,"),
):
    chk(chain in CSS164, f"{sel} 배경 폴백에 --surface 계열 포함")
chk(re.search(r"\.nx164-bval\{color:var\(--text,", CSS164) is not None,
    ".nx164-bval 글자색 var(--text) 명시")
chk("color:var(--text,inherit)" in CSS164, ".nx164-pill 글자색 var(--text) 유지")

# ---- 2) 육성 빌드 요약 대비: 양테마 전 조합 AA ----
for theme, t in (("dark", dark), ("light", light)):
    text, text3 = hx(t["--text"]), hx(t["--text-3"])
    brow, pill = hx(t["--surface-2"]), hx(t["--surface-3"])
    gold2 = hx(t["--gold-2"])
    m = re.fullmatch(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", t["--gold-soft"])
    em_bg = comp(tuple(int(m.group(i)) for i in (1, 2, 3)), float(m.group(4)), pill)
    for name, fg, bg in (
        ("bval/brow", text, brow), ("pill", text, pill),
        ("blabel/brow", text3, brow), ("sep/brow", text3, brow),
        ("pill em 번호", gold2, em_bg),
        ("spico 이니셜", text3, pill),
    ):
        r = cr(fg, bg)
        chk(r >= 4.5, f"[{theme}] {name} {r:.2f}:1 >= 4.5")

# 구 붕괴값이 실제로 1.13 이었는지(원인 근거) — 정보성 고정
chk(abs(cr(hx(dark["--text"]), hx("#f6f8fc")) - 1.13) < 0.01,
    "구 폴백 #f6f8fc 위 다크 --text = 1.13:1 재현")

# ---- 3) 라이트 .db-tag--attr: 속성색 전수 AA ----
m = re.search(r'html\[data-theme="light"\] \.db-tag--attr \{\s*'
              r'color: color-mix\(in srgb, var\(--attr-color, var\(--gold\)\) (\d+)%, #000\);',
              SILVER)
chk(m is not None, "라이트 .db-tag--attr color-mix 규칙 존재")
pct = int(m.group(1)) if m else 100
attrs = sorted(set(re.findall(r"--attr-color:(#[0-9a-fA-F]{6})", SILVER)))
chk(len(attrs) == 7, f"속성색 7종 추출 ({', '.join(attrs)})")
attrs.append(light["--gold"])  # --attr-color 없을 때 폴백
chk('class="db-tag db-tag--attr"' in SILVER, "로스터 템플릿이 db-tag--attr 렌더")
surface = hx(light["--surface"])
is_in = comp(hx(light["--gold"]), 0.09, surface)  # .db-card.is-in gold-soft
worst = 99.0
for a in attrs:
    fg = tuple(round(x * pct / 100) for x in hx(a))  # color-mix % + #000
    # 배경: 흰 카드 / 선택 카드 / 카드 ::after 속성색 12% 오버레이 합성까지
    bgs = [surface, is_in, comp(hx(a), 0.12, surface), comp(hx(a), 0.12, is_in)]
    r = min(cr(fg, bg) for bg in bgs)
    worst = min(worst, r)
    chk(r >= 4.5, f"[light] db-tag--attr {a} -> {pct}% 최악 배경 {r:.2f}:1 >= 4.5")
# 다크는 원색 그대로 AA (규칙이 라이트 한정인지 포함)
for a in attrs[:-1]:
    r = cr(hx(a), hx(dark["--surface"]))
    chk(r >= 4.5, f"[dark] db-tag--attr {a} 원색 {r:.2f}:1 >= 4.5")

print(f"\n최악 라이트 db-tag--attr {worst:.2f}:1 · "
      + ("ALL PASS" if not fails else f"{len(fails)} FAIL"))
sys.exit(1 if fails else 0)
