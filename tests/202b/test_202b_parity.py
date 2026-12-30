#!/usr/bin/env python3
"""202-B 묶음3 — 5개 허브(genshin/starrail/wuwa/maplestory/sts2) 시각화 패리티 정적 검사.

실행: python3 tests/202b/test_202b_parity.py
브라우저 없이 캐스케이드 순서·토큰·대비(AA)·터치 44px·CLS 가드를 검증한다.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HUBS = ["genshin", "starrail", "wuwa", "maplestory", "sts2"]
LINK = '<link rel="stylesheet" href="{{BASE}}/assets/css/nexa-202b-parity.css?v={{BUILD_ID}}">'
fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def lum(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def main():
    fails.clear()
    css = read("site/static/css/nexa-202b-parity.css")

    # 1) 로드: 5개 허브만, 정확히 1회, </head> 직전(인라인 <style> 뒤 = 캐스케이드 우선)
    for g in HUBS:
        h = read(f"site/extra/{g}/index.html")
        chk(h.count(LINK) == 1, f"{g} parity 링크 1회")
        head = h[:h.index("</head>")]
        chk(head.rindex(LINK) > head.rindex("</style>"),
            f"{g} parity 링크가 head 마지막 </style> 뒤·</head> 앞")
        chk(h.index("nexa-chrome.css") < h.index(LINK), f"{g} chrome 뒤에 로드")
    for g in ["tft", "lol", "pokemon", "arc-raiders", "silver-palace", "codes"]:
        chk("nexa-202b-parity" not in read(f"site/extra/{g}/index.html"),
            f"{g} 는 parity 미로드(범위 밖)")

    # 2) 스코프: 모든 규칙이 5개 허브로 한정 (전역 오염 방지)
    chk(css.count("{") == css.count("}"), "CSS 중괄호 균형")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    selectors = [s.strip() for s in re.findall(r"([^{}]+)\{", body)
                 if not s.strip().startswith("@")]
    unscoped = [s for s in selectors
                if "data-nxs-game" not in s and s not in ("",)]
    chk(not unscoped, f"스코프 없는 셀렉터 0 (실제 {unscoped[:3]})")
    for g in HUBS:
        chk(f'data-nxs-game="{g}"' in css, f"CSS 스코프에 {g} 포함")

    # 3) 토큰 정합: 다크 #0B0D12/#131722, 라이트 계단, 게임 액센트는 미변경
    for tok in ["--bg: #0b0d12", "--panel: #131722", "--panel-2: #171c29",
                "--panel-3: #1d2334", "--bg: #f7f8fa", "--panel: #ffffff"]:
        chk(tok in css, f"토큰 {tok}")
    chk("--gold:" not in css, "게임별 액센트(--gold) 덮어쓰지 않음")
    chk(':not([data-theme="light"])' in css and '[data-theme="light"]' in css,
        "양테마 토큰 블록 존재")

    # 4) 대비 AA: 본문 3단계 × 바탕/패널/패널2/패널3 전 조합 4.5:1 이상
    dark_fg = ["#f1f5f9", "#b6c0d1", "#94a3b8"]
    dark_bg = ["#0b0d12", "#131722", "#171c29", "#1d2334"]
    light_fg = ["#1a2233", "#3f4c63", "#55606e"]
    light_bg = ["#f7f8fa", "#ffffff", "#f4f6f9", "#e8ecf2"]
    for fg in dark_fg + light_fg:
        chk(fg in css, f"텍스트 토큰 {fg} 사용")
    worst_dark = min(contrast(f, b) for f in dark_fg for b in dark_bg)
    worst_light = min(contrast(f, b) for f in light_fg for b in light_bg)
    chk(worst_dark >= 4.5, f"다크 최소 대비 AA {worst_dark:.2f} >= 4.5")
    chk(worst_light >= 4.5, f"라이트 최소 대비 AA {worst_light:.2f} >= 4.5")

    # 5) 시각 위계 부품: 아이콘 칩·배지·KPI·표 지브라·노트 액센트 바
    for sel in [".nx-ch", ".icon", ".nx-tag", ".gi-kpi", ".st-stat",
                "tbody tr:nth-child(even)", "border-left: 3px solid var(--gold)",
                "box-shadow: inset 3px 0 0 var(--gold)", ".nx-card:hover"]:
        chk(sel in css, f"부품 셀렉터 {sel}")

    # 6) 터치 44px + 포커스
    chk("min-height: 44px" in css, "인터랙티브 min-height 44px")
    for sel in ["button", "summary", "select", ".nx-tab", ":focus-visible"]:
        chk(sel in css, f"터치/포커스 대상 {sel}")
    chk("outline: 2px solid var(--gold)" in css, "포커스 링 액센트 2px")

    # 7) CLS 가드: 호버 transform 없음, img 고정 크기 규칙을 깨는 전역 높이 없음,
    #    애니메이션/키프레임 없음 (렌더 블로킹 head CSS 라 첫 페인트 전 적용)
    chk("transform" not in body, "transform 없음(호버 레이아웃 이동 0)")
    chk("@keyframes" not in body and "animation" not in body, "애니메이션 없음")
    chk(not re.search(r"(?<![\w-])img\s*\{[^}]*height", body),
        "전역 img height 덮어쓰기 없음(썸네일 고정 크기 보존)")
    chk("prefers-reduced-motion" in css, "reduced-motion 대응")

    print(f"\n{'전부 통과' if not fails else f'실패 {len(fails)}건'}")
    return 1 if fails else 0


def test_202b_parity():
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
