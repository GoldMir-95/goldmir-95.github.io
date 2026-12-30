"""174-A: `scripts/audit_seo_schema_rich.py` — 리치 결과(JSON-LD) · canonical · hreflang · OG 정합성 단일 명령 감사.

    python3 -m pytest tests/174a/test_174a_seo_schema_rich.py -q

검증 범위
  · 합성 dist(ko/en/zh-Hant 3언어 클러스터 + 단일 언어 허브 + 404 noindex + 소유확인 파일)에서 위반별 오류를 정확히 잡는다.
  · JSON-LD: 구문(S1) · HowTo(S2) · FAQPage(S3) · WebSite(S4) · VideoGame genre 경고(S5) · 색인 가능 페이지 존재(S6).
  · canonical: 누락·오리진 밖·자기 URL 아님·대상 없음·중복, noindex/리다이렉트 스텁/404 는 제외.
  · hreflang: 상호 대칭성·대상 없음·일부 언어 누락·x-default·알 수 없는 코드, ko+x-default 단일 언어는 info.
  · OG: 필수 필드·빈 값·og:url ≠ canonical·og:image:alt ≠ og:title·og:image 파일 없음·길이 경고.
  · --json 은 결정적 · --strict 는 경고만 있어도 종료 코드 1 · 없으면 --strict-warnings 동일.
  · 실제 저장소의 빌드 산출물(dist 가 fresh 일 때만) 실측: HTML 162+ · 오류 0 · 필수 집계.

외부 네트워크 0.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "audit_seo_schema_rich.py"
ORIGIN = "https://goldmir-95.github.io"

sys.path.insert(0, str(ROOT / "tests"))
try:
    from dist_guard import dist_state  # type: ignore
except Exception:  # pragma: no cover
    dist_state = None


def _load_module():
    spec = importlib.util.spec_from_file_location("nexa_audit_seo_rich_174a", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mod():
    return _load_module()


# --------------------------------------------------------------------------- #
# 합성 dist 만들기
# --------------------------------------------------------------------------- #
def _ld(obj: object) -> str:
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>"


def _howto(name: str = "챔피언 티어 확인 방법") -> dict:
    return {"@context": "https://schema.org", "@type": "HowTo", "name": name,
            "step": [{"@type": "HowToStep", "name": "허브 열기", "text": "허브 페이지에서 티어표를 연다."},
                     {"@type": "HowToStep", "text": "필터를 고른다."}]}


def _faq() -> dict:
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": "티어표는 어떻게 보나요?",
         "acceptedAnswer": {"@type": "Answer", "text": "허브의 티어 필터를 고르면 됩니다."}},
        {"@type": "Question", "name": "데이터 기준일은?",
         "acceptedAnswer": {"@type": "Answer", "text": "표 상단의 기준일을 확인하세요."}},
    ]}


def _website(canonical: str) -> dict:
    return {"@context": "https://schema.org", "@type": "WebSite", "name": "NEXA",
            "url": canonical,
            "potentialAction": {"@type": "SearchAction",
                                "target": {"@type": "EntryPoint", "urlTemplate": ORIGIN + "/search?q={query}"}}}


def _video_game(canonical: str, *, genre: bool = True) -> dict:
    node = {"@context": "https://schema.org", "@type": "VideoGame", "name": "LoL 증바람",
            "url": canonical, "description": "리그 오브 레전드 증바람 허브.", "applicationCategory": "Game"}
    if genre:
        node["genre"] = "MOBA"
    return node


def _page(*, lang: str, canonical: str, alternates: dict[str, str] | None, title: str,
          og_title: str | None = None, og_desc: str = "리그 오브 레전드 허브 설명입니다.",
          og_image: str = ORIGIN + "/assets/og/x.png", og_url: str | None = None,
          og_image_alt: str | None = None, og_type: str = "website",
          og_locale: dict[str, str] | None = None, ld: list[dict] | None = None,
          robots: str | None = None, twitter: bool = True) -> str:
    og_title = title if og_title is None else og_title
    og_url = canonical if og_url is None else og_url
    og_image_alt = title if og_image_alt is None else og_image_alt
    og_locale = (og_locale or {"ko": "ko_KR", "en": "en_US", "zh-Hant": "zh_TW"})[lang]
    head = [f'<html lang="{lang}">', "<head>", '<meta charset="utf-8">',
            f"<title>{title}</title>",
            f'<meta name="description" content="{og_desc}">']
    if robots:
        head.append(f'<meta name="robots" content="{robots}">')
    head += [f'<link rel="canonical" href="{canonical}">']
    for code, href in (alternates or {}).items():
        head.append(f'<link rel="alternate" hreflang="{code}" href="{href}">')
    head += [
        f'<meta property="og:title" content="{og_title}">',
        f'<meta property="og:description" content="{og_desc}">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:url" content="{og_url}">',
        f'<meta property="og:image" content="{og_image}">',
        f'<meta property="og:image:alt" content="{og_image_alt}">',
        f'<meta property="og:locale" content="{og_locale}">',
    ]
    if twitter:
        head += [f'<meta name="twitter:card" content="summary_large_image">',
                 f'<meta name="twitter:title" content="{og_title}">',
                 f'<meta name="twitter:image:alt" content="{og_image_alt}">']
    for node in (ld or []):
        head.append(_ld(node))
    head += ["</head>", "<body><h1>" + title + "</h1></body></html>"]
    return "\n".join(head) + "\n"


def _make_fixture(tmp_path: Path) -> Path:
    base = tmp_path / "fixture"
    dist = base / "dist"
    (base / "config.json").parent.mkdir(parents=True, exist_ok=True)
    (base / "config.json").write_text(json.dumps({"site_origin": ORIGIN}), encoding="utf-8")

    ko = ORIGIN + "/ko/"
    en = ORIGIN + "/en/"
    zh = ORIGIN + "/zh-hant/"
    trio = {"ko": ko, "en": en, "zh-Hant": zh, "x-default": en}
    files = {
        "ko/index.html": _page(lang="ko", canonical=ko, alternates=trio,
                               title="NEXA 한국어 홈",
                               ld=[_website(ko), _faq(), _howto()]),
        "en/index.html": _page(lang="en", canonical=en, alternates=trio,
                               title="NEXA English Home", ld=[_faq()]),
        "zh-hant/index.html": _page(lang="zh-Hant", canonical=zh, alternates=trio,
                                    title="NEXA 繁體中文首頁", ld=[_faq()]),
        # 단일 언어 허브(ko + x-default 만) — info 로만 집계돼야 한다
        "lol/index.html": _page(lang="ko", canonical=ORIGIN + "/lol/",
                                alternates={"ko": ORIGIN + "/lol/", "x-default": ORIGIN + "/lol/"},
                                title="LoL 챔피언 티어표",
                                ld=[_faq(), _video_game(ORIGIN + "/lol/")]),
        # noindex 404 — canonical 이 자기 URL 이 아니고 JSON-LD 도 없지만 제외 대상
        "404.html": _page(lang="en", canonical=en, alternates=trio, title="404 · NEXA",
                          robots="noindex,follow", ld=[]),
        # 검색엔진 소유확인 파일 — HTML 페이지가 아니다
        "googleabcd1234.html": "google-site-verification: googleabcd1234.html\n",
    }
    for rel, text in files.items():
        p = dist / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    og = dist / "assets" / "og" / "x.png"
    og.parent.mkdir(parents=True, exist_ok=True)
    og.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    return base


def _edit(dist: Path, rel: str, old: str, new: str) -> None:
    p = dist / rel
    text = p.read_text(encoding="utf-8")
    assert old in text, f"{rel} 에서 교체 대상 문자열이 없음: {old[:60]!r}"
    p.write_text(text.replace(old, new, 1), encoding="utf-8")


def _audit(mod, base: Path, min_pages: int = 0) -> dict:
    return mod.audit_dist(base / "dist", base, min_html_pages=min_pages)


def _rules(report: dict, level: str | None = None) -> list[str]:
    return [f["rule"] for f in report["findings"] if level is None or f["level"] == level]


# --------------------------------------------------------------------------- #
# 1. 기준선
# --------------------------------------------------------------------------- #
def test_clean_fixture_has_zero_errors_and_counts(mod, tmp_path):
    base = _make_fixture(tmp_path)
    rep = _audit(mod, base)
    assert rep["summary"]["errors"] == 0, [f for f in rep["findings"] if f["level"] == "error"]
    assert rep["summary"]["warnings"] == 0, [f for f in rep["findings"] if f["level"] == "warn"]
    assert rep["pages"]["total_html"] == 6
    assert rep["pages"]["audited"] == 5               # 소유확인 파일 제외
    assert rep["pages"]["verification_files"] == ["googleabcd1234.html"]
    assert rep["pages"]["indexable"] == 4             # ko/en/zh-hant/lol
    assert rep["pages"]["noindex"] == 1               # 404.html
    sc = rep["schema"]
    assert sc["pages_with"]["HowTo"] == 1
    assert sc["pages_with"]["FAQPage"] == 4
    assert sc["pages_with"]["WebSite"] == 1
    assert sc["faqpage_questions"] == 8
    assert sc["blocks_total"] == 7 and sc["blocks_valid"] == 7
    assert rep["canonical"]["self_ok"] == 4 and rep["canonical"]["failed"] == 0
    assert rep["hreflang"]["trio_pages"] == 3 and rep["hreflang"]["single_language_pages"] == 1
    assert rep["hreflang"]["failed_pages"] == 0
    assert rep["og"]["ok"] == 4 and rep["og"]["failed"] == 0
    assert "H9" in _rules(rep, "info")                # 단일 언어 페이지는 info 로 정직 기록
    assert rep["summary"]["status"] == "pass"


def test_clean_fixture_exit_codes_default_and_strict(mod, tmp_path, capsys):
    base = _make_fixture(tmp_path)
    argv = ["--dist", str(base / "dist"), "--repo-root", str(base), "--min-html-pages", "0", "--json"]
    assert mod.main(argv) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["strict"] is False
    assert mod.main(argv + ["--strict"]) == 0
    capsys.readouterr()
    assert mod.main(argv + ["--strict-warnings"]) == 0   # 별칭


def test_json_output_deterministic(mod, tmp_path):
    base = _make_fixture(tmp_path)
    a = json.dumps(_audit(mod, base), ensure_ascii=False, sort_keys=True)
    b = json.dumps(_audit(mod, base), ensure_ascii=False, sort_keys=True)
    assert a == b


def test_min_html_pages_guard(mod, tmp_path):
    base = _make_fixture(tmp_path)
    rep = _audit(mod, base, min_pages=162)
    assert rep["summary"]["errors"] == 1
    assert "B1" in _rules(rep, "error")


def test_out_file_written(mod, tmp_path, capsys):
    base = _make_fixture(tmp_path)
    out = tmp_path / "out" / "report.json"
    rc = mod.main(["--dist", str(base / "dist"), "--repo-root", str(base),
                   "--min-html-pages", "0", "--json", "--out", str(out)])
    capsys.readouterr()
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["tool"] == "audit_seo_schema_rich"


def test_missing_dist_exits_1(mod, tmp_path, capsys):
    rc = mod.main(["--dist", str(tmp_path / "nope"), "--repo-root", str(tmp_path), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["findings"][0]["rule"] == "B0"


# --------------------------------------------------------------------------- #
# 2. JSON-LD
# --------------------------------------------------------------------------- #
def test_s1_invalid_jsonld_is_error(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html",
          '<script type="application/ld+json">', '<script type="application/ld+json">{broken')
    rep = _audit(mod, base)
    assert rep["schema"]["blocks_valid"] == 6 and rep["schema"]["blocks_total"] == 7
    assert "S1" in _rules(rep, "error")


def test_s1_wrong_context_is_error(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", '"@context": "https://schema.org"', '"@context": "https://example.com"')
    rep = _audit(mod, base)
    assert "S1" in _rules(rep, "error")


def test_s2_howto_structure_violation(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", '"step": [', '"step": [], "unused": [')
    rep = _audit(mod, base)
    assert "S2" in _rules(rep, "error")


def test_s3_faqpage_missing_answer_is_error(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", '"acceptedAnswer": {"@type": "Answer", "text": "표 상단의 기준일을 확인하세요."}',
          '"unanswered": true')
    rep = _audit(mod, base)
    assert "S3" in _rules(rep, "error")


def test_s3_faqpage_duplicate_question_is_warn(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", '"name": "데이터 기준일은?"', '"name": "티어표는 어떻게 보나요?"')
    rep = _audit(mod, base)
    assert "S3" in _rules(rep, "warn")
    assert rep["summary"]["errors"] == 0


def test_s4_website_url_must_match_canonical(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", '"url": "https://goldmir-95.github.io/ko/"',
          '"url": "https://goldmir-95.github.io/en/"')
    rep = _audit(mod, base)
    assert "S4" in _rules(rep, "error")


def test_s5_videogame_missing_genre_warns_and_strict_fails(mod, tmp_path, capsys):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "lol/index.html", ', "genre": "MOBA"', "")
    rep = _audit(mod, base)
    assert rep["summary"]["errors"] == 0
    assert "S5" in _rules(rep, "warn")
    argv = ["--dist", str(base / "dist"), "--repo-root", str(base), "--min-html-pages", "0", "--json"]
    assert mod.main(argv) == 0
    capsys.readouterr()
    assert mod.main(argv + ["--strict"]) == 1
    capsys.readouterr()


def test_s6_indexable_page_without_jsonld(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", _ld(_faq()), "")
    rep = _audit(mod, base)
    assert "S6" in _rules(rep, "error")


def test_s7_howto_absent_recorded_honestly_as_info(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", _ld(_howto()), "")
    rep = _audit(mod, base)
    assert rep["schema"]["pages_with"]["HowTo"] == 0
    assert rep["summary"]["errors"] == 0
    info = [f for f in rep["findings"] if f["rule"] == "S7"]
    assert len(info) == 1 and info[0]["level"] == "info"
    assert "0개" in info[0]["message"]


# --------------------------------------------------------------------------- #
# 3. canonical
# --------------------------------------------------------------------------- #
def test_c1_canonical_missing(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", f'<link rel="canonical" href="{ORIGIN}/en/">', "")
    rep = _audit(mod, base)
    assert "C1" in _rules(rep, "error")


def test_c3_canonical_not_self(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", f'<link rel="canonical" href="{ORIGIN}/ko/">',
          f'<link rel="canonical" href="{ORIGIN}/en/">')
    rep = _audit(mod, base)
    assert "C3" in _rules(rep, "error")
    assert "C5" in _rules(rep, "error")  # 색인 가능 두 페이지가 같은 canonical


def test_c2_canonical_outside_origin(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", f'<link rel="canonical" href="{ORIGIN}/ko/">',
          '<link rel="canonical" href="https://other.example/ko/">')
    rep = _audit(mod, base)
    assert "C2" in _rules(rep, "error")


def test_noindex_and_verification_files_are_excluded(mod, tmp_path):
    base = _make_fixture(tmp_path)
    # 404.html 은 canonical=/en/ · JSON-LD 없음 — 그래도 오류이면 안 된다(기준선에 포함돼 있다)
    rep = _audit(mod, base)
    errs = [f for f in rep["findings"] if f["level"] == "error" and f.get("target") in ("404.html", "googleabcd1234.html")]
    assert errs == []
    assert "404.html" in rep["pages"]["redirect_stubs_or_404"]
    assert "404.html" in rep["pages"]["noindex_without_jsonld"]


# --------------------------------------------------------------------------- #
# 4. hreflang
# --------------------------------------------------------------------------- #
def test_h1_hreflang_missing(mod, tmp_path):
    base = _make_fixture(tmp_path)
    for code in ("ko", "en", "zh-Hant", "x-default"):
        href = {"ko": ORIGIN + "/ko/", "en": ORIGIN + "/en/", "zh-Hant": ORIGIN + "/zh-hant/",
                "x-default": ORIGIN + "/en/"}[code]
        _edit(base / "dist", "en/index.html", f'<link rel="alternate" hreflang="{code}" href="{href}">', "")
    rep = _audit(mod, base)
    assert "H1" in _rules(rep, "error")


def test_h6_reciprocal_broken(mod, tmp_path):
    base = _make_fixture(tmp_path)
    # en 페이지에서 ko 링크를 뺀다 → ko/en/zh 모두 상호 대칭성 깨짐
    _edit(base / "dist", "en/index.html", f'<link rel="alternate" hreflang="ko" href="{ORIGIN}/ko/">', "")
    rep = _audit(mod, base)
    assert "H6" in _rules(rep, "error")
    assert rep["hreflang"]["failed_pages"] >= 2


def test_h5_target_missing_on_disk(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", f'hreflang="zh-Hant" href="{ORIGIN}/zh-hant/"',
          f'hreflang="zh-Hant" href="{ORIGIN}/zh-hant/missing/"')
    rep = _audit(mod, base)
    assert "H5" in _rules(rep, "error")


def test_h8_partial_trio(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "ko/index.html", f'<link rel="alternate" hreflang="zh-Hant" href="{ORIGIN}/zh-hant/">', "")
    rep = _audit(mod, base)
    assert "H8" in _rules(rep, "error")


def test_h4_x_default_missing(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", f'<link rel="alternate" hreflang="x-default" href="{ORIGIN}/en/">', "")
    rep = _audit(mod, base)
    assert "H4" in _rules(rep, "error")


def test_h7_unknown_hreflang_code(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", '<link rel="alternate" hreflang="x-default"',
          f'<link rel="alternate" hreflang="jp" href="{ORIGIN}/jp/"><link rel="alternate" hreflang="x-default"')
    rep = _audit(mod, base)
    assert "H7" in _rules(rep, "error")


def test_h3_self_language_mismatch(mod, tmp_path):
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", f'hreflang="en" href="{ORIGIN}/en/"',
          f'hreflang="en" href="{ORIGIN}/en/other/"')
    rep = _audit(mod, base)
    assert "H3" in _rules(rep, "error")


def test_single_language_page_is_info_not_error(mod, tmp_path):
    base = _make_fixture(tmp_path)
    rep = _audit(mod, base)
    assert rep["hreflang"]["single_language_pages"] == 1
    assert rep["summary"]["errors"] == 0


def test_root_portal_hreflang_is_info_not_error(mod, tmp_path):
    """238-A: 실제 빌드의 루트 `/`(220-A 포털)는 <html lang="ko"> · canonical `/` 이면서 hreflang 은
    언어 허브 3종(/ko/·/en/·/zh-hant/) + x-default=`/` 로 보낸다. 언어 허브 묶음(x-default=/en/)과
    대칭이 아니지만 235-A audit_seo_indexing 처럼 오류가 아닌 info(H10)로만 기록해야 한다."""
    base = _make_fixture(tmp_path)
    dist = base / "dist"
    (dist / "index.html").write_text(_page(
        lang="ko", canonical=ORIGIN + "/",
        alternates={"ko": ORIGIN + "/ko/", "en": ORIGIN + "/en/", "zh-Hant": ORIGIN + "/zh-hant/",
                    "x-default": ORIGIN + "/"},
        title="NEXA — 게임 정보 포털", ld=[_website(ORIGIN + "/")]), encoding="utf-8")
    rep = _audit(mod, base)
    errs = [f for f in rep["findings"] if f["level"] == "error"]
    assert errs == [], errs[:5]
    assert rep["hreflang"]["failed_pages"] == 0
    assert rep["summary"]["errors"] == 0
    h10 = [f for f in rep["findings"] if f["rule"] == "H10"]
    assert len(h10) == 1 and h10[0]["level"] == "info" and h10[0]["target"] == "index.html"
    assert "H3" in h10[0]["message"] and "H6" in h10[0]["message"]


def test_root_portal_other_hreflang_errors_still_fail(mod, tmp_path):
    """루트 포털 예외는 H3·H6 만이다 — x-default 누락(H4)·대상 없음(H5) 등은 루트에서도 오류다."""
    base = _make_fixture(tmp_path)
    dist = base / "dist"
    (dist / "index.html").write_text(_page(
        lang="ko", canonical=ORIGIN + "/",
        alternates={"ko": ORIGIN + "/ko/", "en": ORIGIN + "/en/", "zh-Hant": ORIGIN + "/zh-hant/"},
        title="NEXA — 게임 정보 포털", ld=[_website(ORIGIN + "/")]), encoding="utf-8")
    rep = _audit(mod, base)
    assert "H4" in _rules(rep, "error")


# --------------------------------------------------------------------------- #
# 5. OG
# --------------------------------------------------------------------------- #
def _run_og_case(mod, tmp_path, old, new) -> dict:
    base = _make_fixture(tmp_path)
    _edit(base / "dist", "en/index.html", old, new)
    return _audit(mod, base)


def test_o1_og_required_missing(mod, tmp_path):
    rep = _run_og_case(mod, tmp_path, '<meta property="og:description" content="리그 오브 레전드 허브 설명입니다.">', "")
    assert "O1" in _rules(rep, "error")


def test_o2_og_empty_value(mod, tmp_path):
    rep = _run_og_case(mod, tmp_path, '<meta property="og:image:alt" content="NEXA English Home">',
                       '<meta property="og:image:alt" content="">')
    # 알트가 비면 빈 값(O2) + og:image:alt ≠ og:title(O4) 둘 다 — O2 만 확인
    assert "O2" in _rules(rep, "error")


def test_o3_og_url_not_canonical(mod, tmp_path):
    rep = _run_og_case(mod, tmp_path, f'<meta property="og:url" content="{ORIGIN}/en/">',
                       f'<meta property="og:url" content="{ORIGIN}/en/other/">')
    assert "O3" in _rules(rep, "error")


def test_o4_og_image_alt_not_title(mod, tmp_path):
    rep = _run_og_case(mod, tmp_path, '<meta property="og:image:alt" content="NEXA English Home">',
                       '<meta property="og:image:alt" content="전혀 다른 제목">')
    assert "O4" in _rules(rep, "error")


def test_o5_og_image_file_missing(mod, tmp_path):
    base = _make_fixture(tmp_path)
    (base / "dist" / "assets" / "og" / "x.png").unlink()
    rep = _audit(mod, base)
    assert "O5" in _rules(rep, "error")


def test_o6_og_description_too_long_warns(mod, tmp_path):
    long_desc = "가" * 161
    rep = _run_og_case(mod, tmp_path,
                       '<meta property="og:description" content="리그 오브 레전드 허브 설명입니다.">',
                       f'<meta property="og:description" content="{long_desc}">')
    assert "O6" in _rules(rep, "warn")
    assert rep["summary"]["errors"] == 0


def test_o8_twitter_title_mismatch_warns(mod, tmp_path):
    rep = _run_og_case(mod, tmp_path, '<meta name="twitter:title" content="NEXA English Home">',
                       '<meta name="twitter:title" content="다른 트위터 제목">')
    assert "O8" in _rules(rep, "warn")


# --------------------------------------------------------------------------- #
# 6. 실제 저장소 dist 실측 (fresh 일 때만)
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(dist_state is None or dist_state(ROOT) != "fresh",
                    reason="dist/ 가 fresh 가 아님 — python3 scripts/build.py --clean 먼저 실행")
def test_real_dist_audit_passes_with_honest_counts():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--json", "--dist", str(ROOT / "dist"), "--repo-root", str(ROOT)],
        capture_output=True, text=True, cwd=str(ROOT), timeout=120)
    # 238-A: 220-A 루트 포털 `/` 의 hreflang(H3·H6)은 오류가 아닌 info(H10)로 기록되므로 실빌드는 오류 0 · exit 0 이다.
    # 예외는 루트 index.html 의 H3·H6 뿐이다 — 다른 페이지·다른 규칙의 오류가 하나라도 있으면 실패한다.
    assert proc.returncode == 0, proc.stderr or proc.stdout[:2000]
    rep = json.loads(proc.stdout)
    assert rep["tool"] == "audit_seo_schema_rich"
    assert rep["pages"]["total_html"] >= 162
    assert rep["pages"]["indexable"] >= 150
    assert rep["summary"]["errors"] == 0, [f for f in rep["findings"] if f["level"] == "error"][:5]
    assert rep["schema"]["blocks_total"] == rep["schema"]["blocks_valid"]
    assert rep["schema"]["pages_with"]["FAQPage"] >= 100
    assert rep["schema"]["pages_with"]["WebSite"] >= 1
    # HowTo 는 현재 0 이어도 숨기지 않고 pages_with 와 info 로 기록된다
    assert isinstance(rep["schema"]["pages_with"]["HowTo"], int)
    assert rep["canonical"]["failed"] == 0
    assert rep["hreflang"]["failed_pages"] == 0
    assert rep["og"]["failed"] == 0
    # 루트 포털 hreflang 예외는 숨기지 않고 info 로 남는다(숨기면 여기서 잡힌다)
    infos = [f for f in rep["findings"] if f["level"] == "info"]
    assert any(f["rule"] == "H10" and f.get("target") == "index.html" for f in infos)
    # 결정적 — 두 번 실행해도 같은 JSON
    proc2 = subprocess.run(
        [sys.executable, str(SCRIPT), "--json", "--dist", str(ROOT / "dist"), "--repo-root", str(ROOT)],
        capture_output=True, text=True, cwd=str(ROOT), timeout=120)
    assert proc2.stdout == proc.stdout
