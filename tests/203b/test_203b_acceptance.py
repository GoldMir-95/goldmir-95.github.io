#!/usr/bin/env python3
"""203-B 수용 기준 회귀 테스트 (묶음 C, 정적 계약).

실행: python3 tests/203b/test_203b_acceptance.py
브라우저 없이 아래 4개 수용 기준을 검증한다. 다른 묶음이 병렬 구현 중이라
기대 파일/마커가 아직 없으면 해당 항목이 FAIL 로 찍히는 게 정상이다 —
FAIL 메시지가 통합 시 맞춰야 할 파일/마커를 그대로 적어 준다.

기대 계약 (통합 시 이 이름으로 맞출 것):
  (1) 홈 복귀 동선: 10개 허브 각각 헤더 안에 정확히 1개의
      <a data-nx-home-return href="{{BASE}}/ko/" ...>홈…</a>
      (접근 가능한 이름에 '홈' 포함). 기존 .nx-brand 홈 링크도 유지.
  (2) a11y CSS: site/static/css/nexa-203b-a11y.css 를 10개 허브가
      <link rel="stylesheet" href="{{BASE}}/assets/css/nexa-203b-a11y.css?v={{BUILD_ID}}">
      로 정확히 1회, <head> 안 마지막 스타일시트로 로드.
      안에 터치 44px(button·a·summary·select·input·[role="button"]·홈 복귀),
      :focus-visible 링, prefers-reduced-motion 규칙 포함.
  (3) 대비: nexa-chrome.css 양테마 토큰(본문 3단계 × 바탕 5단계) 전부
      >= 4.5:1. a11y CSS 가 같은 토큰을 덮어쓰면 덮어쓴 값으로 재계산.
  (4) 표기: 10개 허브 화면 표기(주석·출처 URL 제외)에 경쟁 브랜드 전면
      표기 0, '미확인'/플레이스홀더류 표기 0.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HUBS = ["genshin", "starrail", "wuwa", "maplestory", "sts2",
        "tft", "lol", "pokemon", "arc-raiders", "silver-palace"]
A11Y_REL = "site/static/css/nexa-203b-a11y.css"
A11Y_LINK = ('<link rel="stylesheet" '
             'href="{{BASE}}/assets/css/nexa-203b-a11y.css?v={{BUILD_ID}}">')
HOME_MARKER = "data-nx-home-return"
fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def read(p):
    f = ROOT / p
    return f.read_text(encoding="utf-8") if f.exists() else None


def lum(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


hub_html = {}
for g in HUBS:
    h = read(f"site/extra/{g}/index.html")
    chk(h is not None, f"{g} 허브 파일 존재 site/extra/{g}/index.html")
    hub_html[g] = h or ""
    chk(f'data-nxs-game="{g}"' in hub_html[g],
        f"{g} <html data-nxs-game=\"{g}\"> 스코프 마커")

# ---------------------------------------------------------------- (1) 홈 복귀
for g in HUBS:
    h = hub_html[g]
    anchors = re.findall(r"<a\b[^>]*>.*?</a>", h, flags=re.S)
    home = [a for a in anchors if HOME_MARKER in a.split(">", 1)[0]]
    chk(len(home) == 1,
        f"{g} 홈 복귀 마커 <a {HOME_MARKER}> 정확히 1개 (실제 {len(home)})")
    if home:
        tag, inner = home[0].split(">", 1)
        chk('href="{{BASE}}/ko/"' in tag,
            f"{g} 홈 복귀 href=\"{{{{BASE}}}}/ko/\" (실제 {tag.strip()[:120]})")
        name = re.search(r'aria-label="([^"]*)"', tag)
        label = (name.group(1) if name else "") + re.sub(r"<[^>]+>", "", inner)
        chk("홈" in label, f"{g} 홈 복귀 접근 이름에 '홈' 포함 (실제 {label.strip()!r})")
        chk(h.index(home[0]) < h.index("</header>"),
            f"{g} 홈 복귀 동선이 헤더 안(첫 화면 도달 가능)")
    brand = [a for a in anchors
             if 'class="nx-brand"' in a.split(">", 1)[0]
             and 'href="{{BASE}}/ko/"' in a.split(">", 1)[0]]
    chk(len(brand) == 1, f"{g} 기존 .nx-brand 홈 링크 유지 1개 (실제 {len(brand)})")

# ---------------------------------------------------------------- (2) a11y CSS
css = read(A11Y_REL)
chk(css is not None, f"a11y CSS 파일 존재 {A11Y_REL}")
for g in HUBS:
    h = hub_html[g]
    head = h[:h.index("</head>")] if "</head>" in h else h
    chk(h.count(A11Y_LINK) == 1,
        f"{g} a11y 링크 1회: {A11Y_LINK} (실제 {h.count(A11Y_LINK)})")
    sheets = re.findall(r'assets/css/([\w.-]+\.css)', head)
    chk(bool(sheets) and sheets[-1] == "nexa-203b-a11y.css",
        f"{g} a11y 가 <head> 마지막 스타일시트 (실제 순서 {sheets})")
    chk("nexa-chrome.css" in sheets, f"{g} chrome CSS 로드 유지")

if css is not None:
    chk(css.count("{") == css.count("}"), "a11y CSS 중괄호 균형")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    # 스코프: 허브별 slug 명시 또는 data-nxs-game 공통 스코프 중 하나
    generic = bool(re.search(r"\[data-nxs-game\]", body))
    for g in HUBS:
        chk(generic or f'data-nxs-game="{g}"' in body,
            f"a11y CSS 스코프에 {g} 포함(또는 [data-nxs-game] 공통)")
    # 규칙 단위 파싱 (미디어쿼리 안쪽 규칙도 잡힘)
    rules = [(s.strip(), d) for s, d in re.findall(r"([^{}]+)\{([^{}]*)\}", body)
             if not s.strip().startswith("@")]
    touch = [s for s, d in rules
             if re.search(r"min-height:\s*(44px|var\(--nx-touch\))", d)]
    touch_sel = " , ".join(touch)
    chk(bool(touch), "a11y CSS 터치 min-height 44px(또는 var(--nx-touch)) 규칙 존재")
    for name, pat in [("button", r"(?<![\w.-])button(?![\w-])"),
                      ("a", r"(?<![\w.-])a(?![\w-])"),
                      ("summary", r"(?<![\w.-])summary(?![\w-])"),
                      ("select", r"(?<![\w.-])select(?![\w-])"),
                      ("input", r"(?<![\w.-])input(?![\w-])"),
                      ('[role="button"]', r"\[role=[\"']?button[\"']?\]"),
                      (f"[{HOME_MARKER}]", re.escape(HOME_MARKER))]:
        chk(bool(re.search(pat, touch_sel)),
            f"터치 44px 대상에 {name} 포함")
    chk(any(":focus-visible" in s and "outline" in d for s, d in rules),
        ":focus-visible 아웃라인 링 규칙")
    # reduced-motion: 블록 안에 animation/transition 무효화
    m = re.search(r"@media[^{]*prefers-reduced-motion:\s*reduce[^{]*\{", body)
    chk(m is not None, "@media (prefers-reduced-motion: reduce) 블록 존재")
    if m:
        depth, i = 1, m.end()
        while i < len(body) and depth:
            depth += {"{": 1, "}": -1}.get(body[i], 0)
            i += 1
        block = body[m.end():i]
        chk(bool(re.search(r"animation:\s*none", block)),
            "reduced-motion: animation: none")
        chk(bool(re.search(r"transition:\s*none", block)),
            "reduced-motion: transition: none")
else:
    print(f"SKIP a11y CSS 내부 검사 — {A11Y_REL} 없음 (위 FAIL 참조)")

# ---------------------------------------------------------------- (3) 대비 토큰
chrome = read("site/static/css/nexa-chrome.css") or ""
FG = ["--nx-text", "--nx-muted", "--nx-muted-2"]
BG = ["--nx-bg", "--nx-bg-soft", "--nx-surface", "--nx-surface-2", "--nx-surface-3"]


def token_block(src, selector_pat):
    m = re.search(selector_pat + r"\s*\{([^{}]*)\}", src)
    if not m:
        return {}
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})\b", m.group(1)))


themes = {"다크": token_block(chrome, r":root"),
          "라이트": token_block(chrome, r'html\[data-theme="light"\]')}
# a11y CSS 가 같은 토큰을 덮어쓰면 그 값으로 교체해 재계산
if css is not None:
    cbody = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for sel, decl in re.findall(r"([^{}]+)\{([^{}]*)\}", cbody):
        over = {k: v for k, v in
                re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})\b", decl)
                if k in FG + BG}
        if over:
            themes["라이트" if 'data-theme="light"' in sel else "다크"].update(over)
for theme, toks in themes.items():
    missing = [t for t in FG + BG if t not in toks]
    chk(not missing, f"{theme} 대비 토큰 전부 정의 (누락 {missing})")
    if not missing:
        pairs = [(contrast(toks[f], toks[b]), f, b) for f in FG for b in BG]
        worst = min(pairs)
        chk(worst[0] >= 4.5,
            f"{theme} 본문×바탕 최소 대비 {worst[0]:.2f} >= 4.5 "
            f"({worst[1]} {toks[worst[1]]} on {worst[2]} {toks[worst[2]]})")
        bad = [(round(r, 2), f, b) for r, f, b in pairs if r < 4.5]
        chk(not bad, f"{theme} 4.5 미만 조합 0 (실제 {bad})")

# ---------------------------------------------------------------- (4) 표기
BRANDS = [r"lol\.ps", r"op\.gg", r"lolchess", r"metatft", r"u\.gg",
          r"blitz\.gg", r"mobalytics", r"dak\.gg", r"fow\.kr",
          r"porofessor", r"(?<![A-Za-z])PS순", r"롤체지지"]
PLACEHOLDERS = [r"미확인", r"준비\s?중", r"플레이스홀더",
                r"coming\s+soon", r"lorem\s+ipsum", r"\bTBD\b"]


def visible(h):
    """화면 표기만 남긴다: 주석·출처 URL(href/src·본문 링크)은 작은 출처
    링크로 허용되므로 제거. JS 문자열은 렌더되므로 그대로 검사한다."""
    s = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"(?m)^\s*//.*$", "", s)
    s = re.sub(r'(?:href|src)="[^"]*"', "", s)
    s = re.sub(r"https?://[^\s\"'<>]+", "", s)
    return s


for g in HUBS:
    v = visible(hub_html[g])
    for pat in BRANDS:
        hits = re.findall(pat, v, flags=re.I)
        chk(not hits, f"{g} 경쟁 브랜드 전면 표기 {pat} 0건 (실제 {len(hits)})")
    for pat in PLACEHOLDERS:
        hits = list(re.finditer(pat, v, flags=re.I))
        ctx = ""
        if hits:
            m = hits[0]
            ctx = " 예: " + re.sub(r"\s+", " ", v[max(0, m.start() - 30):m.end() + 15])
        chk(not hits, f"{g} 미확인/플레이스홀더 표기 /{pat}/ 0건 (실제 {len(hits)}){ctx}")

print(f"\n{'전부 통과' if not fails else f'실패 {len(fails)}건'}")
sys.exit(1 if fails else 0)
