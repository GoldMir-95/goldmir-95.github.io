#!/usr/bin/env python3
"""174-A — 빌드된 전 페이지 리치 결과(JSON-LD) · canonical · hreflang · OG 정합성 단일 명령 감사.

    python3 scripts/audit_seo_schema_rich.py
    python3 scripts/audit_seo_schema_rich.py --json
    python3 scripts/audit_seo_schema_rich.py --strict --json
    python3 scripts/audit_seo_schema_rich.py --dist dist --min-html-pages 162 --out reports/174a-seo.json

읽기 전용이다. dist/ 산출물(`python3 scripts/build.py --clean` 결과)만 읽고 아무것도 수정하지 않는다.

감사 항목
  S. JSON-LD 리치 결과
     S1 구문 — 모든 `<script type="application/ld+json">` 블록이 JSON 객체이고 @context 가 schema.org 인지.
     S2 HowTo — name · step[](비어 있지 않은 HowToStep: text 또는 name) 구조.
     S3 FAQPage — mainEntity[](Question: name + acceptedAnswer Answer.text 비어 있지 않음) · 같은 페이지 중복 질문.
     S4 WebSite — name · url(사이트 오리진 · canonical 과 일치) · SearchAction target(있으면).
     S5 VideoGame — 권장 필드 genre 누락(경고).
     S6 색인 가능 페이지 JSON-LD 존재 여부.
     S7 HowTo 커버리지 — 0개면 info 로 정직하게 기록(날조 금지).
  C. canonical 자기참조 (색인 가능 페이지만; noindex·리다이렉트 스텁·404 는 제외)
     C1 누락 · C2 오리진 밖 · C3 자기 URL 아님 · C4 hreflang 값 안에 canonical 없음 · C5 색인 가능 페이지 canonical 중복.
  H. ko/en/zh-Hant hreflang 상호 대칭성 (색인 가능 페이지만)
     H1 누락 · H2 중복 코드 · H3 자기 언어(self) 없음 · H4 x-default 없음/대체 URL 밖 ·
     H5 대상 페이지 없음 · H6 상호 참조(reciprocal) 불일치/대체 집합 불일치 · H7 알 수 없는 언어 코드 ·
     H8 3개 언어 중 일부만 선언 · H9 단일 언어(ko+x-default) 페이지는 info 로 집계.
  O. OG 메타 정합성 (색인 가능 페이지만)
     O1 필수 필드 누락 · O2 빈 값 · O3 og:url ≠ canonical · O4 og:image:alt ≠ og:title ·
     O5 og:image 파일 없음 · O6 og:description 160자 초과 · O7 og:title 60자 초과 ·
     O8 twitter:title/twitter:image:alt ≠ og:title · O9 og:locale ↔ html lang 불일치.

제외
  · `google<hex>.html` 검색엔진 소유확인 파일은 페이지가 아니므로 검사 대상에서 뺀다.
  · noindex 페이지(404.html · 루트 리다이렉트 스텁)는 canonical 자기참조·hreflang·OG 필수 검사에서 뺀다.
    (JSON-LD 가 있으면 구문 검사만 한다.)

종료 코드
  기본: 오류(error) 0 → 0 · 오류 있음 → 1.  `--strict`: 경고(warn)도 있으면 1.
  (`--strict-warnings` 는 `--strict` 의 별칭 — 저장소 기존 감사기와 같은 이름)
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORIGIN = "https://goldmir-95.github.io"
DEFAULT_MIN_HTML_PAGES = 162
SCHEMA_VERSION = "174a-seo-schema-rich-1.0"

VERIFICATION_FILE_RE = re.compile(r"^google[0-9a-f]+\.html$", re.I)
ALLOWED_HREFLANG = ("ko", "en", "zh-Hant")
KNOWN_HREFLANG = set(ALLOWED_HREFLANG) | {"x-default"}
OG_LOCALE_BY_LANG = {"ko": "ko_KR", "en": "en_US", "zh-Hant": "zh_TW"}


# --------------------------------------------------------------------------- #
# 파싱 헬퍼
# --------------------------------------------------------------------------- #
def _meta_property(head: str, prop: str) -> str | None:
    m = re.search(r'<meta[^>]*property="' + re.escape(prop) + r'"[^>]*content="([^"]*)"', head)
    return html_lib.unescape(m.group(1)).strip() if m else None


def _meta_name(head: str, name: str) -> str | None:
    m = re.search(r'<meta[^>]*name="' + re.escape(name) + r'"[^>]*content="([^"]*)"', head)
    return html_lib.unescape(m.group(1)).strip() if m else None


def _head_of(raw: str) -> str:
    m = re.search(r"</head\s*>", raw, re.I)
    return raw[: m.start()] if m else raw


def _ld_blocks(raw: str) -> list[str]:
    return re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', raw, re.S | re.I)


def _walk_nodes(node: object):
    """@graph 안이든 중첩(IsPartOf 등)이든 모든 dict 노드를 돈다."""
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_nodes(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_nodes(v)


def _top_nodes(doc: dict) -> list[dict]:
    """그래프 최상위 노드만(@graph 최상위 항목 또는 루트 자체)."""
    graph = doc.get("@graph")
    if isinstance(graph, list):
        return [n for n in graph if isinstance(n, dict)]
    return [doc]


def _type_of(node: dict) -> str | None:
    t = node.get("@type")
    if isinstance(t, list):
        return t[0] if t and isinstance(t[0], str) else None
    return t if isinstance(t, str) else None


def expected_url(rel: str, origin: str, base_path: str = "") -> str:
    rel = rel.replace("\\", "/")
    if rel == "index.html":
        path = "/"
    elif rel.endswith("/index.html"):
        path = "/" + rel[: -len("index.html")]
    else:
        path = "/" + rel
    base = base_path.rstrip("/")
    return origin + base + path


def _is_pii_safe_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _url_to_dist_file(url: str, origin: str, dist: Path) -> Path | None:
    if not isinstance(url, str) or not url.startswith(origin):
        return None
    rel = url[len(origin):].split("#", 1)[0].split("?", 1)[0].lstrip("/")
    p = dist / rel
    if url.endswith("/") or rel == "":
        p = p / "index.html"
    return p


# --------------------------------------------------------------------------- #
# 감사
# --------------------------------------------------------------------------- #
def load_origin(root: Path) -> tuple[str, str]:
    cfg = root / "config.json"
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            origin = str(data.get("site_origin") or DEFAULT_ORIGIN).rstrip("/")
            base = str(data.get("base_path") or "")
            return origin, base
        except (OSError, ValueError):
            pass
    return DEFAULT_ORIGIN, ""


def audit_dist(dist: Path, root: Path, *, min_html_pages: int = DEFAULT_MIN_HTML_PAGES) -> dict:
    origin, base = load_origin(root)
    findings: list[dict] = []
    checks: dict[str, dict] = {}

    def add(rule: str, level: str, target: str | None, message: str) -> None:
        f: dict = {"rule": rule, "level": level, "message": message}
        if target:
            f["target"] = target
        findings.append(f)

    def check(cid: str, name: str, ok_count: int, fail_count: int, note: str = "") -> None:
        checks[cid] = {"name": name, "ok": ok_count, "failed": fail_count,
                       "status": "pass" if fail_count == 0 else "fail"}

    all_html = sorted(dist.rglob("*.html")) if dist.is_dir() else []
    verification_files: list[str] = []
    pages: dict[str, dict] = {}  # rel → page info
    for f in all_html:
        rel = f.relative_to(dist).as_posix()
        if VERIFICATION_FILE_RE.match(f.name):
            verification_files.append(rel)
            continue
        pages[rel] = {"path": f, "rel": rel}
    pages = dict(sorted(pages.items()))

    # ---- 1차 파싱 ---- #
    for rel, p in pages.items():
        try:
            raw = p["path"].read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            add("S0", "error", rel, f"파일 읽기 실패: {exc}")
            raw = ""
        head = _head_of(raw)
        html_lang_m = re.search(r'<html[^>]*\blang="([^"]+)"', head, re.I)
        robots = _meta_name(head, "robots") or ""
        canonical_m = re.search(r'<link[^>]*rel="canonical"[^>]*href="([^"]+)"', head, re.I)
        # 헤드의 <link rel="alternate" hreflang=...> 만 읽는다(본문 <a hreflang> 내비게이션 링크는 제외)
        alt_links = re.findall(r"<link\b[^>]*>", head, re.I)
        hreflang_pairs: list[tuple[str, str]] = []
        for tag in alt_links:
            if 'rel="alternate"' not in tag and "rel='alternate'" not in tag:
                continue
            hm = re.search(r'hreflang="([^"]+)"', tag, re.I)
            if not hm:
                continue
            href = re.search(r'href="([^"]+)"', tag, re.I)
            hreflang_pairs.append((hm.group(1), html_lib.unescape(href.group(1)) if href else ""))
        title_m = re.search(r"<title[^>]*>(.*?)</title>", head, re.S | re.I)
        p.update({
            "raw": raw,
            "head": head,
            "noindex": "noindex" in robots.lower(),
            "html_lang": html_lang_m.group(1) if html_lang_m else None,
            "canonical": html_lib.unescape(canonical_m.group(1)) if canonical_m else None,
            "hreflang": hreflang_pairs,
            "title": html_lib.unescape(title_m.group(1)).strip() if title_m else None,
            "og_title": _meta_property(head, "og:title"),
            "og_description": _meta_property(head, "og:description"),
            "og_image": _meta_property(head, "og:image"),
            "og_image_alt": _meta_property(head, "og:image:alt"),
            "og_url": _meta_property(head, "og:url"),
            "og_type": _meta_property(head, "og:type"),
            "og_locale": _meta_property(head, "og:locale"),
            "twitter_title": _meta_name(head, "twitter:title"),
            "twitter_image_alt": _meta_name(head, "twitter:image:alt"),
            "meta_description": _meta_name(head, "description"),
            "ld_blocks": _ld_blocks(raw),
            "expected_url": expected_url(rel, origin, base),
        })

    indexable = {rel: p for rel, p in pages.items() if not p["noindex"]}
    noindex = {rel: p for rel, p in pages.items() if p["noindex"]}

    # ---- S. JSON-LD ---- #
    schema_counts: Counter = Counter()          # 최상위 노드 @type 별
    schema_type_pages: dict[str, set] = defaultdict(set)
    blocks_total = 0
    blocks_valid = 0
    s_parse_fail = 0
    s_struct_fail = 0
    s_faq_dup = 0
    s_videogame_genre_missing = 0
    pages_without_jsonld_indexable: list[str] = []

    def validate_howto(node: dict) -> list[str]:
        errs: list[str] = []
        if not _is_pii_safe_text(node.get("name")):
            errs.append("HowTo.name 없음")
        steps = node.get("step")
        if not isinstance(steps, list) or not steps:
            errs.append("HowTo.step 비어 있음")
        else:
            for i, st in enumerate(steps):
                if not isinstance(st, dict):
                    errs.append(f"HowTo.step[{i}] 객체 아님")
                    continue
                t = _type_of(st)
                if t not in ("HowToStep", "HowToSection"):
                    errs.append(f"HowTo.step[{i}] @type 부적절({t!r})")
                if t == "HowToStep" and not (_is_pii_safe_text(st.get("text")) or _is_pii_safe_text(st.get("name"))):
                    errs.append(f"HowTo.step[{i}] text/name 없음")
                if t == "HowToSection" and not isinstance(st.get("itemListElement"), list):
                    errs.append(f"HowTo.step[{i}] itemListElement 없음")
        return errs

    def validate_faqpage(node: dict) -> tuple[list[str], int, int]:
        errs: list[str] = []
        quests = node.get("mainEntity")
        dup = 0
        qcount = 0
        if not isinstance(quests, list) or not quests:
            return ["FAQPage.mainEntity 비어 있음"], 0, 0
        seen: set[str] = set()
        for i, q in enumerate(quests):
            if not isinstance(q, dict) or _type_of(q) != "Question":
                errs.append(f"FAQPage.mainEntity[{i}] 가 Question 이 아님")
                continue
            qcount += 1
            name = q.get("name")
            if not _is_pii_safe_text(name):
                errs.append(f"FAQPage.mainEntity[{i}].name 없음")
            else:
                key = " ".join(name.split()).lower()
                if key in seen:
                    dup += 1
                seen.add(key)
            ans = q.get("acceptedAnswer")
            if not isinstance(ans, dict) or _type_of(ans) != "Answer":
                errs.append(f"FAQPage.mainEntity[{i}].acceptedAnswer 없음")
            elif not _is_pii_safe_text(ans.get("text")):
                errs.append(f"FAQPage.mainEntity[{i}].acceptedAnswer.text 비어 있음")
        return errs, qcount, dup

    def validate_website(node: dict, canonical: str | None) -> list[str]:
        errs: list[str] = []
        if not _is_pii_safe_text(node.get("name")):
            errs.append("WebSite.name 없음")
        url = node.get("url")
        if not _is_pii_safe_text(url):
            errs.append("WebSite.url 없음")
        elif not str(url).startswith(origin):
            errs.append(f"WebSite.url 이 사이트 오리진 밖({url})")
        elif canonical and url != canonical:
            errs.append(f"WebSite.url ≠ canonical ({url} ≠ {canonical})")
        pa = node.get("potentialAction")
        if isinstance(pa, dict) and _type_of(pa) == "SearchAction":
            tgt = pa.get("target")
            tgt_str = tgt if isinstance(tgt, str) else (tgt.get("urlTemplate") if isinstance(tgt, dict) else None)
            if not _is_pii_safe_text(tgt_str):
                errs.append("WebSite.potentialAction.target 없음")
        return errs

    for rel, p in pages.items():
        blocks = p["ld_blocks"]
        if not blocks:
            if rel in indexable:
                pages_without_jsonld_indexable.append(rel)
            continue
        page_types: set[str] = set()
        for bi, block in enumerate(blocks):
            blocks_total += 1
            try:
                doc = json.loads(block)
            except ValueError as exc:
                s_parse_fail += 1
                add("S1", "error", rel, f"JSON-LD 블록 #{bi + 1} 파싱 오류: {exc}")
                continue
            if not isinstance(doc, dict):
                s_parse_fail += 1
                add("S1", "error", rel, f"JSON-LD 블록 #{bi + 1} 최상위가 객체가 아님")
                continue
            blocks_valid += 1
            ctx = doc.get("@context")
            if not (isinstance(ctx, str) and "schema.org" in ctx):
                add("S1", "error", rel, f"JSON-LD 블록 #{bi + 1} @context 가 schema.org 가 아님({ctx!r})")
            for node in _top_nodes(doc):
                t = _type_of(node)
                if not t:
                    continue
                schema_counts[t] += 1
                schema_type_pages[t].add(rel)
                page_types.add(t)
                errs: list[str] = []
                if t == "HowTo":
                    errs = validate_howto(node)
                elif t == "FAQPage":
                    errs, _q, dup = validate_faqpage(node)
                    if dup:
                        s_faq_dup += dup
                        add("S3", "warn", rel, f"FAQPage 중복 질문 {dup}건")
                elif t == "WebSite":
                    errs = validate_website(node, p["canonical"])
                elif t == "VideoGame":
                    if not node.get("genre"):
                        s_videogame_genre_missing += 1
                for e in errs:
                    s_struct_fail += 1
                    rule = {"HowTo": "S2", "FAQPage": "S3", "WebSite": "S4"}.get(t, "S1")
                    add(rule, "error", rel, f"{t}: {e}")
        p["jsonld_types"] = page_types

    for rel in pages_without_jsonld_indexable:
        add("S6", "error", rel, "색인 가능 페이지에 JSON-LD 가 없음")
    check("S1", "JSON-LD 구문(@context 포함)", blocks_valid, s_parse_fail)
    check("S2", "HowTo 구조", schema_counts.get("HowTo", 0), sum(1 for f in findings if f["rule"] == "S2"))
    check("S3", "FAQPage 구조", schema_counts.get("FAQPage", 0), sum(1 for f in findings if f["rule"] == "S3" and f["level"] == "error"))
    check("S4", "WebSite 구조", schema_counts.get("WebSite", 0), sum(1 for f in findings if f["rule"] == "S4"))
    check("S6", "색인 가능 페이지 JSON-LD 존재", len(indexable) - len(pages_without_jsonld_indexable), len(pages_without_jsonld_indexable))
    if s_videogame_genre_missing:
        add("S5", "warn", None, f"VideoGame JSON-LD {s_videogame_genre_missing}개 노드에 권장 필드 genre 없음")
    howto_pages = len(schema_type_pages.get("HowTo", set()))
    if howto_pages == 0:
        add("S7", "info", None,
            f"HowTo JSON-LD 는 색인 가능 페이지 {len(indexable)}개 중 0개 — 구조화 데이터 미적용(사실 그대로 기록)")

    # ---- C. canonical ---- #
    canon_to_pages: dict[str, list[str]] = defaultdict(list)
    c_ok = 0
    c_fail = 0
    for rel, p in indexable.items():
        can = p["canonical"]
        problems: list[str] = []
        if not can:
            problems.append("canonical 누락")
        else:
            canon_to_pages[can].append(rel)
            if not can.startswith(origin):
                problems.append(f"canonical 이 사이트 오리진 밖({can})")
            if can != p["expected_url"]:
                problems.append(f"canonical 이 자기 URL 이 아님({can} ≠ {p['expected_url']})")
            alt_urls = {href for _lang, href in p["hreflang"]}
            if p["hreflang"] and can not in alt_urls:
                problems.append("canonical 이 hreflang 대체 URL 값 안에 없음")
        if problems:
            c_fail += 1
            rule = "C1" if not can else ("C2" if not can.startswith(origin) else ("C3" if can != p["expected_url"] else "C4"))
            for msg in problems:
                add(rule, "error", rel, f"canonical: {msg}")
        else:
            c_ok += 1
    c_dup = 0
    for can, rels in sorted(canon_to_pages.items()):
        if len(rels) > 1:
            c_dup += len(rels) - 1
            add("C5", "error", rels[0], f"색인 가능 페이지 {len(rels)}개가 같은 canonical 공유: {can} ← {rels}")
    check("C1-C4", "canonical 자기참조(색인 가능)", c_ok, c_fail)
    check("C5", "색인 가능 canonical 유일", len(canon_to_pages), c_dup)

    # ---- H. hreflang ---- #
    url_to_rel = {p["expected_url"]: rel for rel, p in pages.items()}
    url_to_rel.update({p["canonical"]: rel for rel, p in pages.items() if p["canonical"] and p["canonical"] not in url_to_rel})
    h_checked = 0
    h_fail_pages = 0
    h_dup = 0
    h_target_missing = 0
    h_reciprocal_fail = 0
    h_partial = 0
    single_lang_pages: list[str] = []
    trio_pages = 0
    # 238-A: 220-A 루트 포털 `/`(index.html)는 <html lang="ko"> · canonical `/` 이면서 hreflang 은
    # 언어 허브(/ko/·/en/·/zh-hant/)와 자기 자신(x-default)으로 보내는 단일 포털이다. 언어 허브 3종은
    # 220-A 대로 x-default=/en/ 인 허브끼리의 대칭 묶음이라(235-A audit_seo_indexing 이 루트→허브 링크를
    # info 로 기록) 루트에는 H3(자기 언어 hreflang ≠ canonical) · H6(대체 집합 불일치)이 구조적으로 남는다.
    # 이 둘은 오류로 세지 않고 info(H10)로 정직하게 기록한다. 루트의 H1·H2·H4·H5·H7·H8 검사는 그대로다.
    root_portal_url = f"{origin}{base}/"
    h_portal_notes: list[str] = []
    for rel, p in indexable.items():
        h_checked += 1
        pairs = p["hreflang"]
        can = p["canonical"]
        is_root_portal = rel == "index.html" and can == root_portal_url
        problems: list[tuple[str, str]] = []
        if not pairs:
            problems.append(("H1", "hreflang 대체 링크 없음"))
        codes = [c for c, _ in pairs]
        dup_codes = [c for c, n in Counter(codes).items() if n > 1]
        if dup_codes:
            h_dup += len(dup_codes)
            add("H2", "error", rel, f"hreflang 코드 중복: {dup_codes}")
        hl_map = {}
        for code, href in pairs:
            if code not in KNOWN_HREFLANG:
                add("H7", "error", rel, f"알 수 없는 hreflang 코드: {code}")
            hl_map[code] = href
        lang = p["html_lang"]
        if lang not in ALLOWED_HREFLANG:
            add("H7", "error", rel, f"html lang 이 ko/en/zh-Hant 밖: {lang!r}")
        elif hl_map.get(lang) != can:
            msg = f"자기 언어 hreflang({lang}) 이 canonical 과 다름({hl_map.get(lang)} ≠ {can})"
            if is_root_portal:
                h_portal_notes.append(f"H3 {msg}")
            else:
                problems.append(("H3", msg))
        if "x-default" not in hl_map:
            problems.append(("H4", "hreflang x-default 없음"))
        elif hl_map["x-default"] not in set(hl_map.values()):
            problems.append(("H4", "x-default 가 선언된 대체 URL 안에 없음"))
        declared = {c for c in hl_map if c in ALLOWED_HREFLANG}
        if len(declared) > 1 and declared != set(ALLOWED_HREFLANG):
            h_partial += 1
            problems.append(("H8", f"3개 언어 중 일부만 선언: {sorted(declared)}"))
        if len(declared) == 1 and declared == {"ko"} and set(hl_map) <= {"ko", "x-default"}:
            single_lang_pages.append(rel)
        if declared == set(ALLOWED_HREFLANG):
            trio_pages += 1
        # 모든 대체 대상의 존재 + 상호 대칭성
        page_reciprocal_bad = False
        for code, href in sorted(hl_map.items()):
            if code == "x-default":
                continue
            target_rel = url_to_rel.get(href)
            if target_rel is None:
                h_target_missing += 1
                problems.append(("H5", f"hreflang {code} 대상 페이지가 빌드 산출물에 없음({href})"))
                continue
            target = pages.get(target_rel) or {}
            t_map = dict(target.get("hreflang") or [])
            if t_map.get(code) != href or target.get("canonical") != href:
                if target.get("noindex"):
                    continue  # noindex 대상은 상호 선언 검사에서 제외
                msg = f"hreflang {code} 대상({target_rel})이 이 페이지를 되가리키지 않음"
                if is_root_portal:
                    h_portal_notes.append(f"H6 {msg}")
                else:
                    page_reciprocal_bad = True
                    problems.append(("H6", msg))
            elif dict(pairs) != t_map:
                msg = f"hreflang 대체 집합이 {target_rel} 와 다름"
                if is_root_portal:
                    h_portal_notes.append(f"H6 {msg}")
                else:
                    page_reciprocal_bad = True
                    problems.append(("H6", msg))
        if page_reciprocal_bad:
            h_reciprocal_fail += 1
        if problems:
            h_fail_pages += 1
            for rule, msg in problems:
                add(rule, "error", rel, f"hreflang: {msg}")
    if h_portal_notes:
        add("H10", "info", "index.html",
            "hreflang: 루트 포털 `/` 예외(220-A 포털 구조 · 오류 아님 · 235-A audit_seo_indexing 과 같은 처리) — "
            + " / ".join(h_portal_notes))
    check("H", "hreflang 상호 대칭성(색인 가능)", h_checked - h_fail_pages, h_fail_pages)
    if single_lang_pages:
        add("H9", "info", None,
            f"단일 언어(ko + x-default) 페이지 {len(single_lang_pages)}개 — en/zh-Hant 대체 없음 (독립 허브·단일 언어 도구 페이지)")
    h_clusters: dict[frozenset, list[str]] = defaultdict(list)
    for rel, p in indexable.items():
        if p["hreflang"]:
            h_clusters[frozenset(p["hreflang"])].append(rel)

    # ---- O. OG ---- #
    og_required = ("og_title", "og_description", "og_image", "og_image_alt", "og_url", "og_type")
    og_ok = 0
    og_fail = 0
    og_long_desc = 0
    og_long_title = 0
    og_diff_desc = 0
    for rel, p in indexable.items():
        problems: list[str] = []
        missing = [k for k in og_required if p.get(k) is None]
        if missing:
            problems.append("필수 OG 필드 누락: " + ", ".join(missing))
        for k in ("og_title", "og_description", "og_image_alt"):
            v = p.get(k)
            if v is not None and not str(v).strip():
                problems.append(f"{k} 빈 값")
        if p.get("og_url") and p.get("canonical") and p["og_url"] != p["canonical"]:
            problems.append(f"og:url ≠ canonical ({p['og_url']} ≠ {p['canonical']})")
        if p.get("og_image_alt") and p.get("og_title") and p["og_image_alt"] != p["og_title"]:
            problems.append("og:image:alt ≠ og:title")
        img = p.get("og_image")
        if img and img.startswith(origin):
            ip = _url_to_dist_file(img, origin, dist)
            if ip is not None and not ip.is_file():
                problems.append(f"og:image 파일 없음({img})")
        elif img:
            problems.append(f"og:image 가 사이트 오리진 밖({img})")
        if p.get("og_description") and len(p["og_description"]) > 160:
            og_long_desc += 1
            add("O6", "warn", rel, f"og:description {len(p['og_description'])}자 > 160자")
        if p.get("og_title") and len(p["og_title"]) > 60:
            og_long_title += 1
            add("O7", "warn", rel, f"og:title {len(p['og_title'])}자 > 60자")
        if p.get("twitter_title") and p.get("og_title") and p["twitter_title"] != p["og_title"]:
            add("O8", "warn", rel, "twitter:title ≠ og:title")
        if p.get("twitter_image_alt") and p.get("og_title") and p["twitter_image_alt"] != p["og_title"]:
            add("O8", "warn", rel, "twitter:image:alt ≠ og:title")
        exp_locale = OG_LOCALE_BY_LANG.get(p.get("html_lang") or "")
        if p.get("og_locale") and exp_locale and p["og_locale"] != exp_locale:
            add("O9", "warn", rel, f"og:locale {p['og_locale']} ≠ html lang 기대값 {exp_locale}")
        if p.get("meta_description") and p.get("og_description") and p["meta_description"] != p["og_description"]:
            og_diff_desc += 1
        if problems:
            og_fail += 1
            for msg in problems:
                rule = "O1" if "누락" in msg else ("O2" if "빈 값" in msg else ("O3" if "og:url" in msg else ("O4" if "og:image:alt" in msg else "O5")))
                add(rule, "error", rel, f"OG: {msg}")
        else:
            og_ok += 1
    check("O", "OG 메타 정합성(색인 가능)", og_ok, og_fail)

    # ---- B. 빌드 페이지 수 ---- #
    b_fail = 0
    if len(all_html) < min_html_pages:
        b_fail = 1
        add("B1", "error", None, f"전체 HTML {len(all_html)}개 < 기준 {min_html_pages}개 — 빌드 누락 의심")
    check("B1", f"전체 HTML ≥ {min_html_pages}", len(all_html), b_fail)

    errors = sum(1 for f in findings if f["level"] == "error")
    warnings = sum(1 for f in findings if f["level"] == "warn")
    infos = sum(1 for f in findings if f["level"] == "info")

    report = {
        "schema_version": SCHEMA_VERSION,
        "tool": "audit_seo_schema_rich",
        "dist": _rel_path(dist, root),
        "site_origin": origin,
        "pages": {
            "total_html": len(all_html),
            "audited": len(pages),
            "indexable": len(indexable),
            "noindex": len(noindex),
            "redirect_stubs_or_404": sorted(noindex),
            "verification_files": verification_files,
            "noindex_without_jsonld": sorted(r for r, p in noindex.items() if not p["ld_blocks"]),
        },
        "schema": {
            "blocks_total": blocks_total,
            "blocks_valid": blocks_valid,
            "top_level_nodes": dict(sorted(schema_counts.items())),
            "pages_with": {t: len(schema_type_pages.get(t, set()))
                           for t in ("HowTo", "FAQPage", "WebSite", "VideoGame", "Article", "WebApplication")},
            "faqpage_questions": sum(
                1 for p in pages.values() for b in p["ld_blocks"]
                for n in _safe_top_nodes(b) if _type_of(n) == "FAQPage"
                for q in (n.get("mainEntity") if isinstance(n.get("mainEntity"), list) else [])
            ),
        },
        "canonical": {"checked": len(indexable), "self_ok": c_ok, "failed": c_fail, "duplicate": c_dup},
        "hreflang": {
            "checked": h_checked,
            "failed_pages": h_fail_pages,
            "trio_pages": trio_pages,
            "single_language_pages": len(single_lang_pages),
            "duplicate_codes": h_dup,
            "target_missing": h_target_missing,
            "reciprocal_failed_pages": h_reciprocal_fail,
            "partial_trio": h_partial,
            "clusters": len(h_clusters),
        },
        "og": {
            "checked": len(indexable),
            "ok": og_ok,
            "failed": og_fail,
            "description_over_160": og_long_desc,
            "title_over_60": og_long_title,
            "description_differs_from_meta_description": og_diff_desc,
        },
        "checks": checks,
        "findings": findings,
        "summary": {
            "status": "fail" if errors else ("warn" if warnings else "pass"),
            "errors": errors,
            "warnings": warnings,
            "infos": infos,
            "min_html_pages": min_html_pages,
        },
    }
    return report


def _safe_top_nodes(block: str) -> list[dict]:
    try:
        doc = json.loads(block)
    except ValueError:
        return []
    if not isinstance(doc, dict):
        return []
    return _top_nodes(doc)


def _rel_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def render_text(report: dict) -> str:
    s = report["summary"]
    p = report["pages"]
    sc = report["schema"]
    lines = [
        f"[174a-seo] {report['dist']} · HTML {p['total_html']} (검사 {p['audited']} · 색인 가능 {p['indexable']} · noindex {p['noindex']} · 소유확인 {len(p['verification_files'])})",
        f"  JSON-LD: HowTo {sc['pages_with']['HowTo']}쪽 · FAQPage {sc['pages_with']['FAQPage']}쪽 · WebSite {sc['pages_with']['WebSite']}쪽 "
        f"(블록 {sc['blocks_valid']}/{sc['blocks_total']} 유효 · 질문 {sc['faqpage_questions']}개)",
        f"  canonical 자기참조 {report['canonical']['self_ok']}/{report['canonical']['checked']} · "
        f"hreflang 3언어 {report['hreflang']['trio_pages']}쪽/단일언어 {report['hreflang']['single_language_pages']}쪽/실패 {report['hreflang']['failed_pages']}쪽 · "
        f"OG 정상 {report['og']['ok']}/{report['og']['checked']}",
        f"  결과: {s['status']} — 오류 {s['errors']} · 경고 {s['warnings']} · 정보 {s['infos']}",
    ]
    for f in report["findings"]:
        if f["level"] == "info":
            continue
        tgt = f" [{f['target']}]" if f.get("target") else ""
        lines.append(f"  - [{f['level']}] {f['rule']}{tgt} {f['message']}")
    for f in report["findings"]:
        if f["level"] == "info":
            tgt = f" [{f['target']}]" if f.get("target") else ""
            lines.append(f"  - [info] {f['rule']}{tgt} {f['message']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="174-A 리치 결과(JSON-LD) · canonical · hreflang · OG 정합성 감사 (읽기 전용)")
    ap.add_argument("--dist", default=str(ROOT / "dist"), help="빌드 산출물 경로 (기본 <repo>/dist)")
    ap.add_argument("--repo-root", default=str(ROOT), help="저장소 루트(config.json site_origin 읽기용)")
    ap.add_argument("--min-html-pages", type=int, default=DEFAULT_MIN_HTML_PAGES,
                    help=f"최소 HTML 페이지 수 (기본 {DEFAULT_MIN_HTML_PAGES})")
    ap.add_argument("--json", action="store_true", help="JSON 리포트를 표준출력에 출력")
    ap.add_argument("--out", default=None, help="JSON 리포트를 이 경로에도 저장")
    ap.add_argument("--strict", action="store_true", help="경고(warn)가 있어도 종료 코드 1")
    ap.add_argument("--strict-warnings", action="store_true", help="--strict 와 같은 뜻(기존 감사기 이름)")
    ap.add_argument("--quiet", action="store_true", help="텍스트 요약 생략(--json 과 함께)")
    args = ap.parse_args(argv)

    dist = Path(args.dist).resolve()
    root = Path(args.repo_root).resolve()
    if not dist.is_dir():
        msg = f"dist 디렉터리 없음: {args.dist} — python3 scripts/build.py --clean 먼저 실행"
        if args.json:
            print(json.dumps({"schema_version": SCHEMA_VERSION, "tool": "audit_seo_schema_rich",
                              "summary": {"status": "fail", "errors": 1, "warnings": 0, "infos": 0},
                              "findings": [{"rule": "B0", "level": "error", "message": msg}]},
                             ensure_ascii=False, indent=2))
        else:
            print(f"[174a-seo] {msg}", file=sys.stderr)
        return 1

    report = audit_dist(dist, root, min_html_pages=args.min_html_pages)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    strict = bool(args.strict or args.strict_warnings)
    errors = report["summary"]["errors"]
    warnings = report["summary"]["warnings"]
    exit_code = 1 if (errors > 0 or (strict and warnings > 0)) else 0
    report["summary"]["strict"] = strict
    report["summary"]["exit_code"] = exit_code

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif not args.quiet:
        print(render_text(report))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
