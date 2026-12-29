#!/usr/bin/env python3
"""[DEPRECATED · 209-A] Generate 18 legally safe NEXA brand cover images (720x405 WebP).

⚠ 옛 NEXA 브랜드 문구('NEXA CENTER'·'MY NEXA')가 들어가는 게임 커버를 다시 씁니다.
  TIERQ 전환(208-B) 뒤 실행하면 site/static/img/games/*.webp 가 NEXA 표기로 롤백될 수 있습니다.
  → TIERQ 자산 재생성은 `python3 tests/208b/make_tierq_logo.py` 를 쓰세요.
  → 옛 NEXA 커버를 정말 다시 만들어야 할 때만 `--allow-legacy-nexa` 를 붙여 실행합니다.

Replaces generic AI-generated landscape art with unmistakable, instant-recognition
esports/studio typography + custom minimalist vector emblem + signature color glow.
No Korean text is baked in so ko/en/zh-Hant share the exact same crisp assets.
Safe zones keep top-left (fav star) and top-right (status badge) unobstructed.

Usage:
    python3 scripts/make_game_covers.py [--preview /path/to/collage.png]
"""
import argparse
import io
import pathlib
from PIL import Image
from playwright.sync_api import sync_playwright

from legacy_nexa_guard import legacy_nexa_guard

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "site" / "static" / "img" / "games"

# Each card: slug, title, subtitle, bg, c1 (primary glow), c2 (secondary glow),
# accent (crisp line/text tint), title_size (px @ 720x405), pattern, svg_inner (viewBox 0 0 80 80)
COVERS = [
    {
        "slug": "lol",
        "title": "LoL",
        "sub": "LEAGUE OF LEGENDS",
        "bg": "#061126",
        "c1": "#1D4ED8",
        "c2": "#D8B064",
        "accent": "#E8C97F",
        "ts": 88,
        "pat": "hex",
        "svg": """
          <path d="M40 8 L64 20 V42 C64 56 52 67 40 73 C28 67 16 56 16 42 V20 Z" fill="rgba(216,176,100,0.12)" stroke="{a}" stroke-width="3.2" stroke-linejoin="round"/>
          <path d="M29 53 L51 24 M51 53 L29 24" stroke="{a}" stroke-width="3.8" stroke-linecap="round"/>
          <circle cx="40" cy="39" r="5" fill="{c2}"/>
        """,
    },
    {
        "slug": "tft",
        "title": "TFT",
        "sub": "TEAMFIGHT TACTICS",
        "bg": "#0F0A26",
        "c1": "#6D28D9",
        "c2": "#F5B731",
        "accent": "#FCD34D",
        "ts": 88,
        "pat": "hex",
        "svg": """
          <polygon points="40,10 66,25 66,55 40,70 14,55 14,25" fill="rgba(245,183,49,0.12)" stroke="{a}" stroke-width="3.2" stroke-linejoin="round"/>
          <path d="M24 49 L29 31 L40 40 L51 31 L56 49 Z" fill="{a}" opacity="0.92"/>
          <rect x="24" y="52" width="32" height="4.5" rx="2.2" fill="{c2}"/>
        """,
    },
    {
        "slug": "pokemon",
        "title": "POKÉMON",
        "sub": "CHAMPIONS",
        "bg": "#071738",
        "c1": "#2563EB",
        "c2": "#FACC15",
        "accent": "#FDE047",
        "ts": 58,
        "pat": "rings",
        "svg": """
          <circle cx="40" cy="40" r="28" fill="rgba(239,68,68,0.14)" stroke="{a}" stroke-width="3.4"/>
          <path d="M12 40 H29 M51 40 H68" stroke="{a}" stroke-width="3.6" stroke-linecap="round"/>
          <path d="M12.5 38 A28 28 0 0 1 67.5 38 Z" fill="#EF4444" opacity="0.58"/>
          <circle cx="40" cy="40" r="10.5" fill="#071738" stroke="{a}" stroke-width="3.4"/>
          <circle cx="40" cy="40" r="4.5" fill="#FACC15"/>
        """,
    },
    {
        "slug": "silver-palace",
        "title": "SILVER PALACE",
        "sub": "OPEN WORLD RPG",
        "bg": "#110E14",
        "c1": "#991B1B",
        "c2": "#E2CFA3",
        "accent": "#EAE0C8",
        "ts": 43,
        "pat": "diag",
        "svg": """
          <polygon points="40,9 62,25 55,66 40,73 25,66 18,25" fill="rgba(226,207,163,0.1)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
          <circle cx="40" cy="34" r="9.5" fill="none" stroke="{a}" stroke-width="3.2"/>
          <path d="M36 42 L33 59 H47 L44 42" fill="{a}" opacity="0.9"/>
          <circle cx="40" cy="34" r="3" fill="#EF4444"/>
        """,
    },
    {
        "slug": "ananta",
        "title": "ANANTA",
        "sub": "URBAN OPEN WORLD",
        "bg": "#120721",
        "c1": "#FF2E63",
        "c2": "#22D3EE",
        "accent": "#FF5C8A",
        "ts": 68,
        "pat": "grid",
        "svg": """
          <path d="M14 60 V34 L25 24 V60 M32 60 V18 L47 18 V60 M54 60 V30 L66 38 V60" fill="none" stroke="#22D3EE" stroke-width="2.6" opacity="0.65" stroke-linejoin="round"/>
          <path d="M12 46 Q40 8 68 24" fill="none" stroke="#FF2E63" stroke-width="4.2" stroke-linecap="round"/>
          <circle cx="66" cy="24" r="4.5" fill="#FDE047"/>
        """,
    },
    {
        "slug": "palworld-mobile",
        "title": "PALWORLD",
        "sub": "MOBILE",
        "bg": "#061C18",
        "c1": "#16A34A",
        "c2": "#38BDF8",
        "accent": "#4ADE80",
        "ts": 62,
        "pat": "rings",
        "svg": """
          <circle cx="40" cy="40" r="27" fill="rgba(34,197,94,0.12)" stroke="{a}" stroke-width="3"/>
          <path d="M18 52 L34 26 L46 43 L54 34 L64 52 Z" fill="rgba(56,189,248,0.45)" stroke="{a}" stroke-width="2.6" stroke-linejoin="round"/>
          <circle cx="53" cy="24" r="5" fill="#38BDF8"/>
        """,
    },
    {
        "slug": "wuwa",
        "title": "WUTHERING WAVES",
        "sub": "ACTION RPG",
        "bg": "#051820",
        "c1": "#0D9488",
        "c2": "#38BDF8",
        "accent": "#5EEAD4",
        "ts": 40,
        "pat": "wave",
        "svg": """
          <path d="M10 42 C18 42 20 18 28 18 C36 18 36 62 44 62 C52 62 54 26 62 26 C66 26 68 42 72 42" fill="none" stroke="{a}" stroke-width="3.6" stroke-linecap="round"/>
          <path d="M40 9 L44 19 L54 23 L44 27 L40 37 L36 27 L26 23 L36 19 Z" fill="#E2E8F0" opacity="0.9"/>
        """,
    },
    {
        "slug": "genshin",
        "title": "GENSHIN IMPACT",
        "sub": "TEYVAT",
        "bg": "#081736",
        "c1": "#3B82F6",
        "c2": "#F6C86E",
        "accent": "#FDE68A",
        "ts": 44,
        "pat": "rings",
        "svg": """
          <circle cx="40" cy="40" r="28" fill="none" stroke="#60A5FA" stroke-width="2" opacity="0.55" stroke-dasharray="6 5"/>
          <path d="M40 9 C42 29 51 38 71 40 C51 42 42 51 40 71 C38 51 29 42 9 40 C29 38 38 29 40 9 Z" fill="rgba(246,200,110,0.22)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
          <circle cx="40" cy="40" r="5" fill="#FFFFFF"/>
        """,
    },
    {
        "slug": "starrail",
        "title": "STAR RAIL",
        "sub": "HONKAI",
        "bg": "#0B0E2E",
        "c1": "#6366F1",
        "c2": "#E8C170",
        "accent": "#FDE68A",
        "ts": 64,
        "pat": "diag",
        "svg": """
          <ellipse cx="40" cy="42" rx="30" ry="12" transform="rotate(-24 40 42)" fill="none" stroke="#818CF8" stroke-width="3" opacity="0.85"/>
          <path d="M40 12 L45 33 L66 38 L45 43 L40 64 L35 43 L14 38 L35 33 Z" fill="rgba(232,193,112,0.24)" stroke="{a}" stroke-width="2.8" stroke-linejoin="round"/>
          <circle cx="62" cy="21" r="3.2" fill="#FFFFFF"/>
        """,
    },
    {
        "slug": "gta-6",
        "title": "GTA VI",
        "sub": "VICE CITY",
        "bg": "#1A0829",
        "c1": "#F43F8E",
        "c2": "#FB923C",
        "accent": "#67E8F9",
        "ts": 78,
        "pat": "sunset",
        "svg": """
          <defs>
            <linearGradient id="gtasun" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#FDE047"/>
              <stop offset="55%" stop-color="#FB923C"/>
              <stop offset="100%" stop-color="#F43F8E"/>
            </linearGradient>
          </defs>
          <circle cx="40" cy="39" r="24" fill="url(#gtasun)" opacity="0.92"/>
          <rect x="12" y="42" width="56" height="3.2" fill="#1A0829"/>
          <rect x="12" y="49" width="56" height="3.6" fill="#1A0829"/>
          <rect x="12" y="56" width="56" height="4.2" fill="#1A0829"/>
          <path d="M22 60 Q28 40 35 28 M35 28 Q24 25 18 31 M35 28 Q30 18 22 20 M35 28 Q45 20 51 27 M35 28 Q46 31 50 38" fill="none" stroke="#11051C" stroke-width="3.6" stroke-linecap="round"/>
        """,
    },
    {
        "slug": "arc-raiders",
        "title": "ARC RAIDERS",
        "sub": "EXTRACTION SHOOTER",
        "bg": "#1A0F0A",
        "c1": "#EA580C",
        "c2": "#FDBA74",
        "accent": "#FB923C",
        "ts": 50,
        "pat": "grid",
        "svg": """
          <path d="M16 24 H64 M24 38 H56" stroke="#22D3EE" stroke-width="3.2" stroke-linecap="round" opacity="0.72"/>
          <path d="M20 50 L40 18 L60 50" fill="none" stroke="{a}" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
          <line x1="20" y1="60" x2="60" y2="60" stroke="#FDE047" stroke-width="3.2" stroke-linecap="round"/>
          <circle cx="40" cy="48" r="5" fill="{a}"/>
        """,
    },
    {
        "slug": "dednet",
        "title": "DED.NET",
        "sub": "PUBG UNIVERSE",
        "bg": "#07161E",
        "c1": "#0D9488",
        "c2": "#EAB308",
        "accent": "#2DD4BF",
        "ts": 64,
        "pat": "grid",
        "svg": """
          <rect x="16" y="16" width="48" height="48" rx="6" fill="rgba(20,184,166,0.1)" stroke="{a}" stroke-width="2.8"/>
          <circle cx="40" cy="40" r="14" fill="none" stroke="#EAB308" stroke-width="3"/>
          <path d="M40 12 V26 M40 54 V68 M12 40 H26 M54 40 H68" stroke="{a}" stroke-width="3" stroke-linecap="round"/>
          <circle cx="40" cy="40" r="3.5" fill="#EAB308"/>
        """,
    },
    {
        "slug": "maplestory",
        "title": "MAPLESTORY",
        "sub": "MMORPG",
        "bg": "#211007",
        "c1": "#F97316",
        "c2": "#FBBF24",
        "accent": "#FDBA74",
        "ts": 54,
        "pat": "diag",
        "svg": """
          <path d="M40 10 L46 25 L58 21 L54 34 L67 38 L55 47 L58 55 L43 53 V68 H37 V53 L22 55 L25 47 L13 38 L26 34 L22 21 L34 25 Z" fill="rgba(249,115,22,0.28)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
        """,
    },
    {
        "slug": "sts2",
        "title": "SLAY THE SPIRE 2",
        "sub": "ROGUELIKE DECKBUILDER",
        "bg": "#190910",
        "c1": "#BE123C",
        "c2": "#D4A359",
        "accent": "#FDA4AF",
        "ts": 41,
        "pat": "diag",
        "svg": """
          <rect x="18" y="24" width="22" height="34" rx="4" transform="rotate(-14 29 41)" fill="rgba(212,163,89,0.18)" stroke="#D4A359" stroke-width="2.6"/>
          <rect x="40" y="24" width="22" height="34" rx="4" transform="rotate(14 51 41)" fill="rgba(225,29,72,0.22)" stroke="#FB7185" stroke-width="2.6"/>
          <path d="M40 11 L52 63 H28 Z" fill="rgba(190,18,60,0.45)" stroke="#FDE68A" stroke-width="2.8" stroke-linejoin="round"/>
        """,
    },
    # Platform utility covers (4)
    {
        "slug": "codes",
        "title": "REDEEM CODES",
        "sub": "NEXA CENTER",
        "bg": "#061B1A",
        "c1": "#10B981",
        "c2": "#FBBF24",
        "accent": "#6EE7B7",
        "ts": 46,
        "pat": "grid",
        "svg": """
          <path d="M13 28 A4 4 0 0 1 17 24 H63 A4 4 0 0 1 67 28 V35 A5 5 0 0 0 67 45 V52 A4 4 0 0 1 63 56 H17 A4 4 0 0 1 13 52 V45 A5 5 0 0 0 13 35 Z" fill="rgba(16,185,129,0.16)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
          <line x1="31" y1="26" x2="31" y2="54" stroke="{a}" stroke-width="2.2" stroke-dasharray="4 4"/>
          <path d="M42 40 L48 46 L58 34" fill="none" stroke="#FBBF24" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>
        """,
    },
    {
        "slug": "calendar",
        "title": "CALENDAR",
        "sub": "PATCH & EVENTS",
        "bg": "#0A132C",
        "c1": "#3B82F6",
        "c2": "#38BDF8",
        "accent": "#93C5FD",
        "ts": 58,
        "pat": "grid",
        "svg": """
          <rect x="14" y="20" width="52" height="44" rx="7" fill="rgba(59,130,246,0.16)" stroke="{a}" stroke-width="3"/>
          <line x1="14" y1="33" x2="66" y2="33" stroke="{a}" stroke-width="2.8"/>
          <path d="M27 12 V24 M53 12 V24" stroke="{a}" stroke-width="3.4" stroke-linecap="round"/>
          <rect x="24" y="42" width="8" height="8" rx="2" fill="#38BDF8"/>
          <rect x="36" y="42" width="8" height="8" rx="2" fill="#93C5FD" opacity="0.65"/>
          <rect x="48" y="42" width="8" height="8" rx="2" fill="#93C5FD" opacity="0.4"/>
        """,
    },
    {
        "slug": "feed",
        "title": "UPDATE FEED",
        "sub": "LIVE PATCH NOTES",
        "bg": "#081C18",
        "c1": "#10B981",
        "c2": "#22D3EE",
        "accent": "#5EEAD4",
        "ts": 48,
        "pat": "wave",
        "svg": """
          <polygon points="44,12 18,44 38,44 34,68 62,34 42,34" fill="rgba(34,211,238,0.22)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
        """,
    },
    {
        "slug": "my",
        "title": "MY NEXA",
        "sub": "PERSONAL HUB",
        "bg": "#120D2B",
        "c1": "#6366F1",
        "c2": "#38BDF8",
        "accent": "#A5B4FC",
        "ts": 64,
        "pat": "rings",
        "svg": """
          <polygon points="40,12 48.5,29.5 68,32.5 54,46 57.2,65.5 40,56.2 22.8,65.5 26,46 12,32.5 31.5,29.5" fill="rgba(99,102,241,0.2)" stroke="{a}" stroke-width="3" stroke-linejoin="round"/>
          <circle cx="40" cy="40" r="5" fill="#38BDF8"/>
        """,
    },
]


def pattern_bg(pat: str, c2: str) -> str:
    if pat == "hex":
        return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
          <defs><pattern id="h" width="60" height="52" patternUnits="userSpaceOnUse">
            <polygon points="30,1 58,14 58,38 30,51 2,38 2,14" fill="none" stroke="{c2}" stroke-opacity="0.09" stroke-width="1"/>
          </pattern></defs>
          <rect width="720" height="405" fill="url(#h)"/>
        </svg>"""
    if pat == "rings":
        return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
          <circle cx="360" cy="186" r="145" fill="none" stroke="{c2}" stroke-opacity="0.11" stroke-width="1.2"/>
          <circle cx="360" cy="186" r="225" fill="none" stroke="{c2}" stroke-opacity="0.07" stroke-width="1" stroke-dasharray="10 10"/>
          <circle cx="360" cy="186" r="310" fill="none" stroke="{c2}" stroke-opacity="0.05" stroke-width="1"/>
        </svg>"""
    if pat == "diag":
        return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
          <line x1="-60" y1="360" x2="360" y2="-60" stroke="{c2}" stroke-opacity="0.08" stroke-width="2"/>
          <line x1="20" y1="440" x2="460" y2="0" stroke="{c2}" stroke-opacity="0.05" stroke-width="1.2"/>
          <line x1="360" y1="440" x2="780" y2="20" stroke="{c2}" stroke-opacity="0.09" stroke-width="2"/>
          <line x1="440" y1="440" x2="820" y2="60" stroke="{c2}" stroke-opacity="0.05" stroke-width="1"/>
        </svg>"""
    if pat == "sunset":
        return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
          <g stroke="{c2}" stroke-opacity="0.16" stroke-width="1">
            <line x1="0" y1="310" x2="720" y2="310"/>
            <line x1="0" y1="340" x2="720" y2="340"/>
            <line x1="0" y1="378" x2="720" y2="378"/>
            <line x1="360" y1="290" x2="40" y2="405"/>
            <line x1="360" y1="290" x2="220" y2="405"/>
            <line x1="360" y1="290" x2="500" y2="405"/>
            <line x1="360" y1="290" x2="680" y2="405"/>
          </g>
        </svg>"""
    if pat == "wave":
        return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
          <path d="M-20 260 Q140 160 360 250 T740 210" fill="none" stroke="{c2}" stroke-opacity="0.11" stroke-width="2"/>
          <path d="M-20 305 Q180 215 380 295 T740 260" fill="none" stroke="{c2}" stroke-opacity="0.07" stroke-width="1.5"/>
        </svg>"""
    return f"""<svg class="pat" viewBox="0 0 720 405" xmlns="http://www.w3.org/2000/svg">
      <defs><pattern id="g" width="48" height="48" patternUnits="userSpaceOnUse">
        <path d="M48 0 L0 0 0 48" fill="none" stroke="{c2}" stroke-opacity="0.08" stroke-width="1"/>
      </pattern></defs>
      <rect width="720" height="405" fill="url(#g)"/>
    </svg>"""


def render_html(c: dict) -> str:
    svg_body = c["svg"].format(a=c["accent"], c1=c["c1"], c2=c["c2"])
    pat = pattern_bg(c["pat"], c["c2"])
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 720px; height: 405px; overflow: hidden;
    background: {c['bg']};
    font-family: "Noto Sans CJK KR", "Liberation Sans", "DejaVu Sans", sans-serif;
  }}
  .card {{
    position: relative; width: 720px; height: 405px;
    background:
      radial-gradient(ellipse 68% 72% at 22% 28%, {c['c1']}66 0%, transparent 66%),
      radial-gradient(ellipse 64% 68% at 84% 78%, {c['c2']}4A 0%, transparent 64%),
      linear-gradient(155deg, {c['bg']} 0%, #070A12 100%);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 46px 42px 34px;
  }}
  .pat {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }}
  .vignette {{
    position: absolute; inset: 0;
    background: radial-gradient(ellipse 88% 82% at 50% 48%, transparent 50%, rgba(4,6,12,0.52) 100%);
    pointer-events: none;
  }}
  .corner-bl, .corner-br {{
    position: absolute; bottom: 20px; width: 22px; height: 22px;
    border-bottom: 2px solid {c['accent']}55;
  }}
  .corner-bl {{ left: 22px; border-left: 2px solid {c['accent']}55; }}
  .corner-br {{ right: 22px; border-right: 2px solid {c['accent']}55; }}
  .emblem {{
    position: relative; z-index: 2; width: 108px; height: 108px;
    display: grid; place-items: center; margin-bottom: 18px;
    filter: drop-shadow(0 12px 28px {c['c1']}66);
  }}
  .emblem svg {{ width: 104px; height: 104px; }}
  .title {{
    position: relative; z-index: 2;
    font-size: {c['ts']}px; font-weight: 900; line-height: 1.02;
    letter-spacing: 0.045em; text-align: center;
    color: #F8FAFC;
    text-shadow: 0 6px 26px rgba(0,0,0,0.68), 0 0 36px {c['c1']}55;
    white-space: nowrap;
  }}
  .divider {{
    position: relative; z-index: 2;
    width: 84px; height: 3px; border-radius: 2px; margin: 14px 0 11px;
    background: linear-gradient(90deg, transparent, {c['accent']}, transparent);
  }}
  .sub {{
    position: relative; z-index: 2;
    font-size: 16px; font-weight: 700; letter-spacing: 0.28em;
    color: {c['accent']}; text-transform: uppercase;
    opacity: 0.92; white-space: nowrap;
  }}
  .accent-bar {{
    position: absolute; bottom: 0; left: 0; right: 0; height: 4px;
    background: linear-gradient(90deg, transparent 8%, {c['c1']} 36%, {c['accent']} 50%, {c['c2']} 64%, transparent 92%);
    opacity: 0.85;
  }}
</style>
</head>
<body>
  <div class="card">
    {pat}
    <div class="vignette"></div>
    <span class="corner-bl"></span><span class="corner-br"></span>
    <div class="emblem"><svg viewBox="0 0 80 80" xmlns="http://www.w3.org/2000/svg">{svg_body}</svg></div>
    <div class="title">{c['title']}</div>
    <div class="divider"></div>
    <div class="sub">{c['sub']}</div>
    <div class="accent-bar"></div>
  </div>
</body>
</html>"""


def main():
    legacy_nexa_guard("make_game_covers.py")
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-legacy-nexa", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--preview", default="")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rendered = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True, executable_path="/usr/bin/google-chrome")
        ctx = browser.new_context(viewport={"width": 720, "height": 405}, device_scale_factor=2)
        page = ctx.new_page()
        for c in COVERS:
            page.set_content(render_html(c), wait_until="load")
            png_bytes = page.screenshot(type="png")
            img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
            img = img.resize((720, 405), Image.Resampling.LANCZOS)
            out_path = OUT_DIR / f"{c['slug']}.webp"
            img.save(out_path, format="WEBP", quality=92, method=6)
            rendered.append((c["slug"], out_path, img))
            print(f"[cover] {out_path.name} ({out_path.stat().st_size:,} B)")
        ctx.close()
        browser.close()

    total = sum(p.stat().st_size for _, p, _ in rendered)
    print(f"TOTAL_COVERS={len(rendered)} TOTAL_BYTES={total:,}")

    if args.preview:
        cols = 4
        rows = (len(rendered) + cols - 1) // cols
        tw, th, pad = 360, 202, 12
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (10, 12, 18))
        for i, (_, _, img) in enumerate(rendered):
            r, col = divmod(i, cols)
            thumb = img.resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (pad + col * (tw + pad), pad + r * (th + pad)))
        pathlib.Path(args.preview).parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.preview, format="PNG")
        print(f"PREVIEW={args.preview}")


if __name__ == "__main__":
    main()
