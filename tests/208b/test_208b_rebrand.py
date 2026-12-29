#!/usr/bin/env python3
"""208-B 리브랜딩 회귀 테스트 (묶음 C, 소스 정적 계약 — 빌드 불필요).

실행: python3 tests/208b/test_208b_rebrand.py

다른 묶음(로고 교체·문구 치환)이 병렬 작업 중이라 통합 전에는 ②가
FAIL 로 찍히는 게 정상이다. FAIL 줄이 파일·건수·첫 예를 그대로 적어 준다.

검증 축:
  ① 로고 파일: site/static/img/brand/ 세트가 존재하고, 해상도·비율이
     076 기준(가로 로고 293x96, 마크 256x256, 파비콘 32/64) 그대로이며,
     투명 RGBA 이고, 파일 크기 상한(076 의 60KB 등)을 넘지 않는다.
     WebP 짝도 같은 해상도여야 한다.
  ② 사용자 노출 NEXA 하드코딩 잔여 0:
     대상은 site/templates/**, site/extra/**, site/static/css/*.css 의
     텍스트 파일(.html/.css). 제목·본문·메타·aria-label·JS 문자열
     (공유 제목, JSON-LD, .ics 등 렌더/내보내지는 문자열)은 전부 검사한다.
     site/extra·css 의 독립 단어 NEXA 는 build.py brandify(site_name)가
     빌드 시 치환하므로(#365에서 site_name=TIERQ) 같은 규칙으로 먼저
     시뮬레이션한다. brandify가 못 잡는 잔여(templates, 이스케이프
     뒤 NEXA 등)만 소스에서 0건이어야 한다.
     아래는 사용자 노출이 아니므로 제외한다(제외 규칙):
       - 주석: HTML <!-- -->, CSS/JS /* */, 줄머리 // 주석
       - URL·경로: https?://... 본문 링크, href/src/action 속성값, CSS url(...)
       - 내부 식별자: nexa-* (파일명·클래스·CSS 변수·data-nexa-*),
         nexa:* (localStorage 키, AGENTS.md 상 이름 변경 금지),
         대문자 JS 전역 NEXA_* / __NEXA*__ (예: window.NEXA_CODES)
       - camelCase JS 식별자(NexaSync, nexaModal 등)는 대문자 브랜드
         표기가 아니므로 검사 대상이 아니다. 단독 단어 Nexa 는 검사한다.
  ③ 내부 식별자 보존: ②에서 제외한 식별자를 리브랜딩이 같이 갈아엎지
     않았는지 대표 샘플(로고 파일명 참조, nexa:* 키, JS 전역, nx-brand
     클래스)과 전체 개수 하한으로 확인한다. 이게 깨지면 저장된 사용자
     데이터·동기화가 끊긴다.
"""
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def read(rel):
    f = ROOT / rel
    return f.read_text(encoding="utf-8") if f.exists() else None


# ------------------------------------------------------------------ ① 로고
BRAND = ROOT / "site/static/img/brand"
# (파일명, 기대 해상도, 크기 상한 bytes) — 해상도는 076 세트 기준 유지
LOGOS = [
    ("nexa-logo-light.png", (293, 96), 60_000),
    ("nexa-logo-dark.png", (293, 96), 60_000),
    ("nexa-logo-light.webp", (293, 96), 30_000),
    ("nexa-logo-dark.webp", (293, 96), 30_000),
    ("nexa-mark.png", (256, 256), 120_000),
    ("nexa-mark.webp", (256, 256), 60_000),
    ("favicon-32.png", (32, 32), 16_000),
    ("favicon-64.png", (64, 64), 16_000),
]


def png_size(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 26:
        return None
    return struct.unpack(">II", data[16:24])


def webp_size(data):
    """VP8X/VP8L/VP8 헤더에서 해상도를 읽는다(외부 라이브러리 없이)."""
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    kind = data[12:16]
    if kind == b"VP8X":  # 캔버스 크기-1 이 24bit LE 두 개
        w = int.from_bytes(data[24:27], "little") + 1
        h = int.from_bytes(data[27:30], "little") + 1
        return (w, h)
    if kind == b"VP8L":  # 0x2f 서명 뒤 14bit 씩 (크기-1)
        if data[20] != 0x2F:
            return None
        bits = int.from_bytes(data[21:25], "little")
        return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if kind == b"VP8 ":  # 프레임 태그 3B + 매직 3B 뒤 14bit 크기 두 개
        if data[23:26] != b"\x9d\x01\x2a":
            return None
        w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
        return (w, h)
    return None


sizes = {}
for name, want, cap in LOGOS:
    p = BRAND / name
    chk(p.is_file(), f"① brand/{name} 존재")
    if not p.is_file():
        continue
    data = p.read_bytes()
    got = png_size(data) if name.endswith(".png") else webp_size(data)
    sizes[name] = got
    chk(got == want, f"① brand/{name} 해상도 {want} 유지 (실제 {got})")
    chk(500 < len(data) <= cap,
        f"① brand/{name} 크기 500B 초과·상한 {cap:,}B 이하 (실제 {len(data):,}B)")
    if name.endswith(".png"):
        chk(data[25] == 6, f"① brand/{name} 투명 RGBA(color type 6, 실제 {data[25]})")

if sizes.get("nexa-logo-light.png") and sizes.get("nexa-logo-dark.png"):
    chk(sizes["nexa-logo-light.png"] == sizes["nexa-logo-dark.png"],
        "① 라이트/다크 로고 해상도 동일")
    w, h = sizes["nexa-logo-light.png"]
    chk(abs(w / h - 293 / 96) < 0.01,
        f"① 가로 로고 비율 293:96 유지 (실제 {w}:{h}={w / h:.3f})")
for stem in ("nexa-logo-light", "nexa-logo-dark", "nexa-mark"):
    if sizes.get(stem + ".png") and sizes.get(stem + ".webp"):
        chk(sizes[stem + ".png"] == sizes[stem + ".webp"],
            f"① {stem} png/webp 해상도 일치")

# 템플릿이 로고 파일을 실제로 참조하는지 (파일만 있고 안 쓰면 무의미)
for rel in ("site/templates/base.html", "site/templates/coupon-page.html"):
    src = read(rel) or ""
    for name in ("nexa-logo-light.png", "nexa-logo-dark.png"):
        chk(name in src, f"① {rel} 가 {name} 참조")

# ------------------------------------------------- ② 사용자 노출 NEXA 잔여
SCOPES = ["site/templates", "site/extra", "site/static/css"]


def _blank(m):
    """제외 구간을 공백으로 지우되 줄바꿈은 남겨 줄 번호를 보존한다."""
    return "".join("\n" if c == "\n" else " " for c in m.group(0))


EXCLUSIONS = [
    r"<!--.*?-->",                                  # HTML 주석
    r"/\*.*?\*/",                                   # CSS/JS 블록 주석
    r"(?m)^[ \t]*//.*$",                            # 줄머리 JS 주석
    r"""(?:href|src|action)\s*=\s*"[^"]*" """.strip(),  # 경로 속성값
    r"""(?:href|src|action)\s*=\s*'[^']*'""",
    r"url\([^)]*\)",                                # CSS url(...)
    r"https?://[^\s\"'<>]+",                        # 본문 URL
    r"nexa-[a-z0-9][a-z0-9-]*",                     # 내부 식별자 nexa-*
    r"nexa:[a-z0-9][a-z0-9:_-]*",                   # 내부 식별자 nexa:*
    r"__NEXA[A-Z0-9_]*__",                          # JS 전역 __NEXA*__
    r"\bNEXA_[A-Z0-9_]+\b",                         # JS 전역 NEXA_*
]
BRAND_RE = re.compile(r"NEXA|\bNexa\b")


def visible(src):
    s = src
    for pat in EXCLUSIONS:
        s = re.sub(pat, _blank, s, flags=re.S)
    return s


# 제외 규칙 자기검사: 합성 샘플로 규칙이 의도대로 동작하는지 먼저 확인한다.
# (다른 묶음 작업 여부와 무관하게 이 항목들은 항상 통과해야 한다)
KEEP = ["<title>허브 | NEXA</title>", "MY NEXA", 'aria-label="NEXA 홈"',
        "title: 'NEXA 공유'", '"name":"NEXA"', "Nexa 단독 표기"]
DROP = ["<!-- NEXA 애드센스 -->", "/* NEXA 공통 크롬 */",
        '<link href="/assets/css/nexa-chrome.css">',
        '<img src="/assets/img/brand/nexa-logo-light.png">',
        "<code>nexa:codes:used</code>", "window.NEXA_CODES",
        "window.__NEXACOUPON__ = {}", "https://example.com/NEXA",
        ".nexa-thing { color: red }", "window.NexaSync.emit(k)"]
for sample in KEEP:
    chk(bool(BRAND_RE.search(visible(sample))),
        f"② 자기검사 잔여로 잡아야 함: {sample!r}")
for sample in DROP:
    chk(not BRAND_RE.search(visible(sample)),
        f"② 자기검사 제외돼야 함: {sample!r}")

total_hits = 0
for scope in SCOPES:
    scope_hits = 0
    files = sorted(p for p in (ROOT / scope).rglob("*")
                   if p.is_file() and p.suffix in (".html", ".css"))
    chk(bool(files), f"② {scope} 검사 대상 파일 존재 ({len(files)}개)")
    for p in files:
        v = visible(p.read_text(encoding="utf-8", errors="ignore"))
        if scope != "site/templates":  # brandify 시뮬레이션 (#365 site_name=TIERQ 전제)
            v = re.sub(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])", "TIERQ", v)
        hits = list(BRAND_RE.finditer(v))
        if not hits:
            continue
        scope_hits += len(hits)
        m = hits[0]
        line = v.count("\n", 0, m.start()) + 1
        ctx = re.sub(r"\s+", " ", v[max(0, m.start() - 30):m.end() + 30]).strip()
        chk(False, f"② {p.relative_to(ROOT)} 사용자 노출 NEXA {len(hits)}건 "
                   f"(첫 예 L{line}: …{ctx}…)")
    total_hits += scope_hits
    chk(scope_hits == 0, f"② {scope} 사용자 노출 NEXA 잔여 0건 (실제 {scope_hits}건)")
chk(total_hits == 0, f"② 전체 사용자 노출 NEXA 잔여 0건 (실제 {total_hits}건)")

# ------------------------------------------------------- ③ 내부 식별자 보존
# (파일, 보존돼야 할 식별자) — 리브랜딩이 같이 바꾸면 데이터/동기화가 끊긴다
SAMPLES = [
    ("site/templates/base.html", "nexa-logo-light.png"),
    ("site/templates/base.html", "nexa-logo-dark.png"),
    ("site/templates/base.html", "nexa-chrome.css"),
    ("site/templates/base.html", "nexa:favs:v1"),
    ("site/templates/base.html", "nx-brand-logo--light"),
    ("site/templates/base.html", "nx-brand-logo--dark"),
    ("site/templates/coupon-page.html", "nexa:codes:used"),
    ("site/templates/coupon-page.html", "window.NEXA_CODES"),
    ("site/templates/coupon-page.html", "window.__NEXACOUPON__"),
    ("site/extra/codes/index.html", "nexa:codes:used"),
    ("site/extra/codes/index.html", "window.NEXA_CODES"),
    ("site/extra/codes/index.html", "window.NexaSync"),
    ("site/extra/my/index.html", "nexa:favs:v1"),
    ("site/extra/calendar/index.html", "nexa:cal:games"),
    ("site/extra/calendar/index.html", "window.NEXA_ONEFLOW"),
    ("site/extra/lol/index.html", "__NEXA_LOL_SOLO_TOP_META__"),
    ("site/static/css/nexa-chrome.css", ".nx-brand-logo"),
    ("site/static/css/nexa-chrome.css", ".nx-brand-logo--light"),
    ("site/static/css/nexa-chrome.css", ".nx-brand-logo--dark"),
]
for rel, needle in SAMPLES:
    src = read(rel)
    chk(src is not None and needle in src, f"③ {rel} 내부 식별자 보존: {needle}")

# 전체 개수 하한: 샘플만 남기고 나머지를 갈아엎는 대량 개명을 잡는다.
# 기준선(2de6d3b): nexa-* 164건, nexa:* 167건, nx-brand-logo 21건.
corpus = "\n".join(
    p.read_text(encoding="utf-8", errors="ignore")
    for scope in SCOPES for p in sorted((ROOT / scope).rglob("*"))
    if p.is_file() and p.suffix in (".html", ".css"))
for pat, floor in [(r"nexa-[a-z0-9][a-z0-9-]*", 100),
                   (r"nexa:[a-z0-9][a-z0-9:_-]*", 100),
                   (r"\bnx-brand-logo\b", 10)]:
    n = len(re.findall(pat, corpus))
    chk(n >= floor, f"③ 내부 식별자 /{pat}/ 개수 하한 {floor} (실제 {n}건)")

print(f"\n{'전부 통과' if not fails else f'실패 {len(fails)}건'}")
sys.exit(1 if fails else 0)
