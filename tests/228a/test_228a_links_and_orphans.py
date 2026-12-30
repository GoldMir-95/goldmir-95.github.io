#!/usr/bin/env python3
"""228-A — `dist/` HTML 전수 스캔: 깨진 내부 링크 0건 · 고아 페이지 허용 목록 검증.

    python3 scripts/build.py --clean
    python3 -m pytest tests/228a/test_228a_links_and_orphans.py -v

`dist/` 를 먼저 빌드하지 않았거나 저장소에 커밋된 오래된 `dist/`(미치환 `{BASE}` 자리표시자가 남은 상태)면
SkipTest 로 알리고 건너뜁니다 — 이 테스트는 항상 방금 `build.py --clean` 으로 만든 `dist/` 를 봅니다.

정의
  · HTML 페이지: dist/ 아래 `*.html` 전부(162개 · Google 소유확인 파일 포함).
  · 내부 링크: 같은 출처(config.json site_origin) 절대 URL 또는 상대 URL 의 `href`/`src`
    (a·link·img·script·source). `#`·mailto:·tel:·javascript:·data: 는 제외.
  · 대상 해석: 파일 → 그 파일, 디렉터리 → index.html, `/x` → `x/index.html` (141-C 전수 크롤과 같은 규칙).
  · 고아 페이지: 다른 HTML 페이지의 내부 링크 어디에서도 가리키지 않는 HTML 페이지.

허용 예외(고아지만 정상 — 근거 포함)
  · 404.html — 오류 상태 코드에서 서버가 직접 보여 주는 noindex 페이지(링크 대상이 아님).
  · google*.html — Google Search Console 소유 확인 파일(정적 검증 토큰).
  · dednet/index.html · gta-6/index.html · palworld-mobile/index.html — 한국어 허브가 없는 게임의
    루트 언어 리다이렉트 스텁(noindex + meta refresh → /en/<slug>/, sitemap 미등재).
  예외 목록에 없는 고아 페이지가 새로 생기면 실패한다(목록과 근거를 함께 갱신할 것).
"""
from __future__ import annotations

import json
import os
import pathlib
import unittest
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = pathlib.Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))
ORIGIN = str(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("site_origin") or "").rstrip("/")

# 고아여도 정상인 페이지 — (경로 → 근거)
ALLOWED_ORPHANS: dict[str, str] = {
    "404.html": "404 오류 페이지 — noindex, 서버가 404 상태에서 직접 렌더(링크 대상 아님)",
    "googlee88fcb860325bbc7.html": "Google Search Console 소유 확인 파일(google-site-verification 토큰)",
    "dednet/index.html": "루트 언어 리다이렉트 스텁 — noindex + meta refresh → /en/dednet/ (sitemap 미등재)",
    "gta-6/index.html": "루트 언어 리다이렉트 스텁 — noindex + meta refresh → /en/gta-6/ (sitemap 미등재)",
    "palworld-mobile/index.html": "루트 언어 리다이렉트 스텁 — noindex + meta refresh → /en/palworld-mobile/ (sitemap 미등재)",
}


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []  # (tag, url)
        self.is_noindex = False
        self.is_refresh = False
        self.refresh_url = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}
        if t == "meta":
            name = amap.get("name", "").lower()
            if name == "robots" and "noindex" in amap.get("content", "").lower():
                self.is_noindex = True
            if amap.get("http-equiv", "").lower() == "refresh":
                self.is_refresh = True
                self.refresh_url = amap.get("content", "")
        elif t in ("a", "link"):
            href = amap.get("href", "").strip()
            if href:
                self.refs.append((t, href))
        elif t in ("img", "script", "source"):
            src = amap.get("src", "").strip()
            if src:
                self.refs.append((t, src))


def resolve_internal(page_rel: str, ref: str) -> str | None:
    """내부 참조를 dist 기준 상대 경로로 해석한다. 외부·특수 스킴이면 None."""
    if not ref or ref.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return None
    if ref.startswith(("http://", "https://")):
        if not ORIGIN or not ref.startswith(ORIGIN + "/"):
            return None
        path = urlparse(ref).path
    elif ref.startswith("//"):
        return None
    else:
        path = urlparse(urljoin("/" + page_rel, ref)).path
    rel = path.lstrip("/")
    if not rel:
        return "index.html"
    cand = DIST / rel
    if cand.is_file():
        return cand.relative_to(DIST).as_posix()
    if cand.is_dir() and (cand / "index.html").is_file():
        return (cand / "index.html").relative_to(DIST).as_posix()
    if not rel.endswith("/") and (DIST / (rel + "/index.html")).is_file():
        return (DIST / (rel + "/index.html")).relative_to(DIST).as_posix()
    # 존재하지 않는 대상 — 어떤 파일과도 일치하지 않는 표식(깨진 링크 판정용).
    return "__missing__:" + ref


class LinksAndOrphansTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html_files = sorted(DIST.rglob("*.html")) if DIST.is_dir() else []
        if len(cls.html_files) < 100:
            raise unittest.SkipTest("dist/ not built — python3 scripts/build.py --clean 먼저")
        # `dist/` 는 저장소에 함께 커밋되는 정적 산출물이라 빌드 없이 checkout 만 하면 오래된 빌드가 남는다.
        # 오래된 빌드에는 미치환 `{BASE}` 자리표시자 링크가 있어 이 테스트가 빌드 결과물로 오인하지 않도록 건너뛴다.
        for f in cls.html_files:
            text = f.read_text(encoding="utf-8", errors="replace")
            if "{BASE}" in text or "{{BASE}}" in text:
                raise unittest.SkipTest(
                    f"dist/ 가 오래된 산출물({f.relative_to(DIST).as_posix()} 에 미치환 {{BASE}}) — python3 scripts/build.py --clean 먼저"
                )
        cls.parsed: dict[str, _PageParser] = {}
        cls.raw: dict[str, str] = {}
        for f in cls.html_files:
            rel = f.relative_to(DIST).as_posix()
            text = f.read_text(encoding="utf-8", errors="replace")
            cls.raw[rel] = text
            p = _PageParser()
            p.feed(text)
            cls.parsed[rel] = p
        cls.broken: list[str] = []
        cls.inbound: dict[str, set[str]] = defaultdict(set)
        existed = {p.relative_to(DIST).as_posix() for p in DIST.rglob("*") if p.is_file()}
        for rel, p in cls.parsed.items():
            for tag, ref in p.refs:
                tgt = resolve_internal(rel, ref)
                if tgt is None:
                    continue
                if tgt not in existed:
                    cls.broken.append(f"{rel} <{tag}> -> {ref}")
                elif tgt != rel:
                    cls.inbound[tgt].add(rel)
        cls.orphans = sorted(rel for rel in cls.parsed if not cls.inbound.get(rel))

    def test_zero_broken_internal_links(self) -> None:
        self.assertEqual(
            self.broken, [],
            f"깨진 내부 링크 {len(self.broken)}건: " + " | ".join(self.broken[:15]),
        )

    def test_orphans_are_only_documented_exceptions(self) -> None:
        unknown = [o for o in self.orphans if o not in ALLOWED_ORPHANS]
        self.assertEqual(
            unknown, [],
            "허용 목록에 없는 고아 페이지: " + ", ".join(unknown) + " — 근거와 함께 ALLOWED_ORPHANS 에 추가하거나 링크를 연결하세요",
        )
        # 리포트: 고아 페이지 = 허용 목록뿐임을 근거와 함께 확인한다.
        missing = [a for a in ALLOWED_ORPHANS if a not in self.parsed]
        self.assertEqual(missing, [], f"허용 목록의 페이지가 dist 에 없음: {missing}")

    def test_allowed_orphan_evidence_matches_reason(self) -> None:
        for rel in ("dednet/index.html", "gta-6/index.html", "palworld-mobile/index.html"):
            if rel not in self.parsed:
                continue
            p = self.parsed[rel]
            slug = rel.split("/")[0]
            self.assertTrue(p.is_noindex and p.is_refresh, f"{rel}: noindex+meta refresh 스텁이 아님")
            self.assertIn(f"/en/{slug}/", p.refresh_url, f"{rel}: 리다이렉트 대상이 /en/{slug}/ 가 아님")
        if "404.html" in self.parsed:
            self.assertTrue(self.parsed["404.html"].is_noindex, "404.html 은 noindex 여야 한다")
        g = self.parsed.get("googlee88fcb860325bbc7.html")
        if g is not None:
            self.assertIn("google-site-verification", self.raw["googlee88fcb860325bbc7.html"])

    def test_orphan_report_summary(self) -> None:
        # 실행 로그용 요약(실패 아님) — 허용 고아 5건과 근거를 그대로 남긴다.
        print(f"\n[228a] HTML {len(self.parsed)}개 · 깨진 내부 링크 {len(self.broken)}건 · 고아 {len(self.orphans)}건")
        for rel in self.orphans:
            print(f"[228a]   고아(허용): {rel} — {ALLOWED_ORPHANS.get(rel, '근거 없음')}")
        self.assertTrue(set(self.orphans) <= set(ALLOWED_ORPHANS))


if __name__ == "__main__":
    unittest.main()
