"""업무 016-A — 게임 이미지 자동 검사.

    python3 tests/verify_images.py            # 검사 (실패 시 exit 1)
    python3 tests/verify_images.py --json     # 기계용 결과만

검사 항목
 1. data/image-registry.json 스키마·필수 필드
 2. site/extra/* 허브가 레지스트리에 있고, data-nxs-game · 이미지 시스템 CSS/JS 를 포함
 3. 이미지 URL 호스트 정책 (allowed_cdn 외 외부 호스트 0건, blocked 호스트 0건)
 4. 허브의 <img> 태그: width·height·loading·decoding 명시
 5. 로컬 이미지 참조 파일 존재, 대표 이미지 720×405 webp
 6. 허가 상태와 저장 방식의 정합성 (미허가 자산은 CDN 직접 참조 금지)
 7. 집계: 실제(허용) 이미지 대상 수 / 자체 제작 대상 수 / 전체
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "data" / "image-registry.json"
EXTRA = ROOT / "site" / "extra"
STATIC = ROOT / "site" / "static"
DIST = ROOT / "dist"

IMG_URL = re.compile(r"https?://[A-Za-z0-9._~:/?#@!$&*+,;=%(‰)-]+?\.(?:png|jpe?g|webp|gif|svg|avif)", re.I)
IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)
ATTR = re.compile(r"([a-zA-Z-]+)\s*=\s*\"([^\"]*)\"")
CSS_URL = re.compile(r"url\(\s*['\"]?(/[^'\")]+\.(?:png|jpe?g|webp|svg|avif))", re.I)

errors: list[str] = []
warnings: list[str] = []
stats: dict = {}


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def load_registry() -> dict:
    if not REGISTRY.is_file():
        err("data/image-registry.json 없음")
        return {}
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        err(f"data/image-registry.json JSON 오류: {exc}")
        return {}
    for key in ("schema_version", "updated_at", "checked_at", "module", "hosts", "games"):
        if key not in data:
            err(f"레지스트리 필수 키 없음: {key}")
    return data


def check_games(reg: dict) -> None:
    games = reg.get("games", {})
    hubs = sorted(p.name for p in EXTRA.iterdir() if (p / "index.html").is_file())
    for slug in hubs:
        if slug not in games:
            err(f"허브 site/extra/{slug}/ 가 레지스트리에 없음")
    for slug, g in games.items():
        for key in ("name", "hub", "policy", "assets", "counts"):
            if key not in g:
                err(f"games.{slug}: 필수 키 없음 — {key}")
        policy = g.get("policy") or {}
        if not policy.get("checked_at"):
            err(f"games.{slug}.policy.checked_at 없음")
        for a in g.get("assets", []):
            for key in ("slot", "kind", "storage", "status"):
                if key not in a:
                    err(f"games.{slug}.assets[{a.get('slot', '?')}]: {key} 없음")
            if a.get("storage") in ("cdn_direct", "cdn") and a.get("host"):
                if a["host"] not in reg["hosts"].get("allowed_cdn", []):
                    err(f"games.{slug}.{a.get('slot')}: 허용되지 않은 CDN 호스트 {a['host']}")
            if a.get("status") in ("not_permitted", "unknown") and a.get("storage") in ("cdn_direct", "cdn"):
                err(f"games.{slug}.{a.get('slot')}: 허가 미확인 자산이 CDN 직접 참조 상태")
            f = a.get("file")
            if f and not (ROOT / f).is_file():
                err(f"games.{slug}.{a.get('slot')}: 파일 없음 — {f}")


def check_hubs(reg: dict) -> None:
    css = reg.get("module", {}).get("css", "")
    js = reg.get("module", {}).get("js", "")
    for p in sorted(EXTRA.glob("*/index.html")):
        slug = p.parent.name
        text = p.read_text(encoding="utf-8")
        if f'data-nxs-game="{slug}"' not in text:
            err(f"site/extra/{slug}/index.html: <html data-nxs-game=\"{slug}\"> 없음")
        if "nexa-image-system.css" not in text:
            err(f"site/extra/{slug}/index.html: 이미지 시스템 CSS 미포함")
        if "nexa-image-system.js" not in text:
            err(f"site/extra/{slug}/index.html: 이미지 시스템 JS 미포함")
        for tag in IMG_TAG.findall(text):
            a = {k.lower(): v for k, v in ATTR.findall(tag)}
            if "src" not in a:
                continue
            src = a.get("src", "")
            if src.startswith("{{") or "esc(" in src:
                continue
            for k in ("width", "height"):
                if k not in a:
                    err(f"site/extra/{slug}: <img> {k} 없음 — {src[:60]}")
            if a.get("loading") != "lazy":
                warn(f"site/extra/{slug}: <img> loading=lazy 아님 — {src[:60]}")
            if a.get("decoding") != "async":
                warn(f"site/extra/{slug}: <img> decoding=async 아님 — {src[:60]}")


def scan_hosts(reg: dict) -> None:
    allowed = set(reg.get("hosts", {}).get("allowed_cdn", []))
    blocked = set(reg.get("hosts", {}).get("blocked", []))
    seen: dict[str, int] = {}
    targets: list[pathlib.Path] = []
    for pat in ("site/**/*.html", "site/static/js/*.js", "site/static/css/*.css", "data/**/*.json"):
        targets += [p for p in ROOT.glob(pat) if p.is_file()]
    for p in targets:
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for line in text.splitlines():
            # 근거 페이지 링크(wiki_file_page·source_url)는 핫링크 이미지가 아니다
            # (data/image-registry.json hosts.observed_other 정책과 동일).
            if '"wiki_file_page"' in line or '"source_url"' in line:
                continue
            for url in IMG_URL.findall(line):
                host = re.sub(r"^https?://([^/]+).*$", r"\1", url)
                seen[host] = seen.get(host, 0) + 1
                if host in blocked:
                    err(f"{p.relative_to(ROOT)}: 금지 호스트 이미지 — {url[:90]}")
                elif host not in allowed:
                    err(f"{p.relative_to(ROOT)}: 허용 목록에 없는 외부 이미지 호스트 {host}")
    stats["external_image_hosts"] = seen


def check_local_refs() -> None:
    missing = []
    for pat in ("site/extra/**/*.html", "site/static/js/*.js"):
        for p in ROOT.glob(pat):
            text = p.read_text(encoding="utf-8")
            for ref in re.findall(r"(?:src|href)=\"(/(?:assets|img)/[^\"?]+)", text) + CSS_URL.findall(text):
                rel = ref.replace("/assets/", "")
                if not (STATIC / rel).is_file():
                    missing.append(f"{p.relative_to(ROOT)} → {ref}")
    for m in missing:
        err(f"로컬 이미지 참조 대상 없음: {m}")


def check_covers(reg: dict) -> None:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        warn("Pillow 없음 — 대표 이미지 픽셀 검사 생략")
        return
    covers = sorted((STATIC / "img" / "games").glob("*.webp"))
    bad = 0
    for f in covers:
        with Image.open(f) as im:
            w, h = im.size
        if (w, h) != (720, 405):
            bad += 1
            err(f"대표 이미지 규격 위반 {f.name}: {w}×{h} (720×405 아님)")
    stats["covers"] = {"count": len(covers), "wrong_ratio": bad}


def check_usage(reg: dict) -> None:
    """화면(허브)에서 실제로 쓰는 자산이 레지스트리에 선언돼 있는지 확인."""
    games = reg.get("games", {})
    lol = (EXTRA / "lol" / "index.html").read_text(encoding="utf-8")
    ddragon = len(re.findall(r"ddragon\.leagueoflegends\.com", lol))
    declared = sum(a.get("count", 0) for a in games.get("lol", {}).get("assets", []))
    stats["lol_ddragon_refs"] = ddragon
    if ddragon and not any(a.get("host") == "ddragon.leagueoflegends.com" for a in games.get("lol", {}).get("assets", [])):
        err("LoL 허브가 Data Dragon 을 쓰는데 레지스트리에 선언이 없음")
    if ddragon > declared * 4:
        warn(f"LoL Data Dragon 참조 {ddragon}건 — 선언된 자산 수 {declared}건과 차이가 큼(참조 중복)")

    real = gen = 0
    for slug, g in games.items():
        for a in g.get("assets", []):
            n = int(a.get("count") or 0)
            if a.get("storage", "").startswith("local_self_made") or a.get("status") == "self_made":
                gen += n
            elif a.get("storage") in ("cdn_direct", "cdn"):
                real += n
            else:
                gen += n
    stats["targets"] = {"real_image": real, "generated_svg": gen, "declared_total": real + gen}


def check_built() -> None:
    """dist 가 있으면 배포본에서도 호스트 정책·이미지 시스템 로딩을 확인."""
    if not DIST.is_dir():
        warn("dist 없음 — 빌드 후 배포본 검사 생략")
        return
    css = DIST / "assets" / "css" / "nexa-image-system.css"
    js = DIST / "assets" / "js" / "nexa-image-system.js"
    if not css.is_file() or not js.is_file():
        err("dist/assets 에 이미지 시스템 파일이 없음 — copy_static 확인")
    for slug in ("lol", "tft", "pokemon", "wuwa", "genshin", "starrail", "silver-palace", "maplestory", "sts2", "arc-raiders"):
        f = DIST / slug / "index.html"
        if not f.is_file():
            err(f"dist/{slug}/index.html 없음")
            continue
        text = f.read_text(encoding="utf-8")
        if "nexa-image-system.js" not in text:
            err(f"dist/{slug}/index.html: 이미지 시스템 스크립트 미포함")
        if "{{" in text:
            err(f"dist/{slug}/index.html: 치환 안 된 자리표시자 남음")


def main() -> int:
    reg = load_registry()
    if reg:
        check_games(reg)
        check_hubs(reg)
        scan_hosts(reg)
        check_local_refs()
        check_covers(reg)
        check_usage(reg)
        check_built()
    result = {
        "checked_at": "2026-12-17",
        "registry": str(REGISTRY.relative_to(ROOT)),
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
        "ok": not errors,
    }
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"[images] 허브 {len(list(EXTRA.glob('*/index.html')))}종 · 외부 이미지 호스트 "
              f"{len(stats.get('external_image_hosts', {}))}종 · "
              f"대표 이미지 {stats.get('covers', {}).get('count', 0)}장 · "
              f"오류 {len(errors)} · 경고 {len(warnings)}")
        for m in errors[:20]:
            print("  ✗", m)
        for m in warnings[:10]:
            print("  ·", m)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
