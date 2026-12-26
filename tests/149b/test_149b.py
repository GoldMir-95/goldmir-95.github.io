"""149-B: 공용 컴포넌트 5종+globals 토큰, 핵심 라우트 실조립 정적 계약.
대비는 globals.css 토큰에서 직접 계산(>=4.5), 터치 44px, 데이터 발명 없음."""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app" / "src" / "app"
COMP = ROOT / "nextjs-app" / "src" / "components"
OWNED = [COMP / f"{n}.tsx" for n in ("HeaderSwitcher", "GlobalSearchModal",
         "MissionSearchClient", "CouponCopyBadge", "AnalyticsOptOutToggle")] + [
    APP / "globals.css", APP / "layout.tsx", APP / "page.tsx",
    APP / "silver-palace/missions/[slug]/page.tsx", APP / "tft/page.tsx",
    APP / "lol/page.tsx", APP / "not-found.tsx"]


def read(p): return p.read_text(encoding="utf-8")


def tokens(block):
    return dict(re.findall(r"(--nx-[\w-]+):\s*(#[0-9a-fA-F]{6})", block))


def lum(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a, b):
    l1, l2 = sorted((lum(a), lum(b)), reverse=True)
    return (l1 + .05) / (l2 + .05)


def test_globals_tokens_contrast_and_touch():
    css = read(APP / "globals.css")
    light, dark = css.split('html[data-theme="dark"]')
    for name, block in (("light", light), ("dark", dark)):
        t = {**tokens(light), **tokens(block)} if name == "dark" else tokens(block)
        for fg, bg in (("--nx-text", "--nx-bg"), ("--nx-text", "--nx-surface"),
                       ("--nx-muted", "--nx-bg"), ("--nx-muted", "--nx-surface"),
                       ("--nx-on-accent", "--nx-accent"), ("--nx-accent-text", "--nx-surface"),
                       ("--nx-accent-text", "--nx-bg")):
            assert contrast(t[fg], t[bg]) >= 4.5, (name, fg, bg, contrast(t[fg], t[bg]))
    assert "--nx-touch: 44px" in css and "min-height: 44px" in css
    for cls in (".nx-chip", ".nx-card", ".nx-table", ".nx141-btn", ".nx141-input"):
        assert cls in css, cls
    assert 'import "./globals.css"' in read(APP / "layout.tsx")


def test_components_contracts():
    hs = read(COMP / "HeaderSwitcher.tsx")
    assert "hub.href" in hs and 'aria-current' in hs  # 링크/버튼 양쪽
    gm = read(COMP / "GlobalSearchModal.tsx")
    for n in ("aria-modal", "Escape", "포커스 트랩", 'role="listbox"', "onZeroResult"):
        assert n in gm, n
    ms = read(COMP / "MissionSearchClient.tsx")
    assert "검색어 지우기" in ms and 'role="status"' in ms
    cb = read(COMP / "CouponCopyBadge.tsx")
    assert "execCommand" in cb and "복사 실패" in cb and "미사용" in cb
    ao = read(COMP / "AnalyticsOptOutToggle.tsx")
    assert "aria-describedby" in ao and "minHeight: 44" in ao


def test_routes_assembly():
    home = read(APP / "page.tsx")
    for s in ("routine-bar", "pinned", "hubs", "guides", "coupons", "tools"):
        assert f'data-section="{s}"' in home, s
    assert "<h1" in home and "내 게임 고정" in home
    mission = read(APP / "silver-palace/missions/[slug]/page.tsx")
    for n in ("generateMetadata", '"HowTo"', "HowToStep", "HowToSupply",
              'data-stage={step}', "aria-current=\"page\""):
        assert n in mission, n
    assert mission.count("<Stage step=") == 4
    tft = read(APP / "tft/page.tsx")
    for n in ('key: "item"', "아이템별", "coreItems", "<caption", 'scope="col"'):
        assert n in tft, n
    lol = read(APP / "lol/page.tsx")
    assert lol.index('data-section="augment-3pick"') < lol.index('data-section="mode-3pick"')
    assert "augments.slice(0, 3)" in lol
    nf = read(APP / "not-found.tsx")
    assert "404" in nf and 'href: "/"' in nf


def test_no_hardcoded_white_on_accent_or_150b_touch():
    for p in OWNED:
        t = read(p)
        assert '"#fff"' not in t, p
        for other in ("ReportModal", "MinimalTips", "LfgBoard"):
            assert other not in t, (p, other)
