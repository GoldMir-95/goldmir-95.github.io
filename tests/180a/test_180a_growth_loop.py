#!/usr/bin/env python3
"""180-A 회귀 테스트 — GSC·네이버 색인 우선순위 추출기 · 0건 커버리지 자동 필터 · Day 14 KPI 플레이북.

    python3 -m pytest tests/180a/ -v

검증 범위
  1) scripts/export_gsc_indexing_urls.py
     — 우선순위 정렬(신선도 + 주력/고검색량 허브 가중치 + 페이지 유형 + 언어) · `--limit` · P1/P2 구간
     — draft / unverified / noindex / 404 / missing_in_dist 제외
     — canonical 자기참조 · 도메인 불일치 · 누락 검출(경고 기본 exit 0 · `--strict` exit 1)
     — TSV 13열 · JSON 스키마 · 결정성 · data 공개 허브 14종·도구 15종 합집합
     — 실제 `dist/sitemap.xml` 스모크(저장소 커밋 dist 기준)
  2) scripts/audit_zero_query_coverage.py
     — 초성(`ㅅㄱㅌ`) · 띄어쓰기(`시계 탑`) · 별칭 · 접두 · 접미 기존 커버리지 분리
     — 신규 항목만 PII 74 패턴 재검증(원문 비노출) · TSV 10열 · `status=draft` 강제
     — 미병합 파일(`data/lol/duo-synergy.json`) missing/present 모두 graceful 처리
     — 가드레일 · 결정성 · 실제 저장소 데이터 스모크
  3) docs/180a-day14-kpi-decision-playbook.md — KPI 임계치·달성/미달 분기·공개 UI 노출 0건 명시
"""
from __future__ import annotations

import copy
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import audit_zero_query_coverage as audit  # noqa: E402
import export_gsc_indexing_urls as gsc  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

EXPORT_SCRIPT = ROOT / "scripts" / "export_gsc_indexing_urls.py"
AUDIT_SCRIPT = ROOT / "scripts" / "audit_zero_query_coverage.py"
DOC_PATH = ROOT / "docs" / "180a-day14-kpi-decision-playbook.md"
REAL_DIST = ROOT / "dist"

ORIGIN = "https://example.test"


# --------------------------------------------------------------------------- #
# 공용 픽스처 작성 도우미
# --------------------------------------------------------------------------- #
def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: pathlib.Path, payload) -> None:
    _write(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _html(canonical: str | None = None, *, noindex: bool = False, title: str = "t") -> str:
    head = [f"<title>{title}</title>"]
    if canonical is not None:
        head.append(f'<link rel="canonical" href="{canonical}">')
    if noindex:
        head.append('<meta name="robots" content="noindex,follow">')
    return "<!DOCTYPE html><html><head>" + "".join(head) + "</head><body>x</body></html>\n"


def _sitemap(urls: list[tuple[str, str]]) -> str:
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod in urls:
        parts.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>")
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def _base_config() -> dict:
    return {
        "site_name": "NEXA",
        "site_origin": ORIGIN,
        "base_path": "",
        "default_language": "en",
        "languages": ["ko", "en", "zh-Hant"],
        "lang_slugs": {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"},
    }


def make_export_fixture(root: pathlib.Path, *, with_issues: bool = False) -> tuple[pathlib.Path, pathlib.Path]:
    """작은 가짜 저장소 + dist 를 만든다. with_issues=True 면 canonical·draft·sitemap 문제를 심는다."""
    repo = root / "repo"
    dist = repo / "dist"
    _write_json(repo / "config.json", _base_config())

    _write_json(repo / "data" / "apps.json", {
        "schema_version": "1.0.0",
        "apps": {
            "lol": {"name": {"ko": "리그 오브 레전드", "en": "League of Legends"}, "updated": "2026-12-22",
                    "aliases": ["롤", "lol"], "tools": []},
            "tft": {"name": {"ko": "롤토체스", "en": "TFT"}, "updated": "2026-12-10",
                    "aliases": ["tft"], "tools": []},
            "silver-palace": {"name": {"ko": "실버 팰리스", "en": "Silver Palace"}, "updated": "2026-12-26",
                              "aliases": ["실버팰리스", "시계탑"], "tools": []},
            "genshin": {"name": {"ko": "원신", "en": "Genshin"}, "updated": "2026-12-26",
                        "aliases": ["원신"], "tools": []},
            "wuwa": {"name": {"ko": "명조", "en": "Wuthering Waves"}, "updated": "2026-12-01",
                     "aliases": ["명조"], "tools": []},
        },
        "pending_apps": {
            "ananta": {"name": {"ko": "무한대(ANANTA)"}, "updated": "2026-12-26", "aliases": ["아난타"]},
        },
    })
    _write_json(repo / "data" / "tool-pages.json", {
        "schema_version": 1,
        "tools": [
            {"id": "tft-item-combiner", "hub": "tft", "slug": "item-combiner", "status": "published",
             "lang": "ko", "updated": "2026-12-26", "title": {"ko": "아이템 조합 계산기"}},
            {"id": "lol-aram-augment-tier", "hub": "lol", "slug": "aram-augment-tier", "status": "published",
             "lang": "ko", "updated": "2026-12-20", "title": {"ko": "증바람 증강 티어"}},
            {"id": "wuwa-draft-tool", "hub": "wuwa", "slug": "draft-tool", "status": "draft",
             "lang": "ko", "updated": "2026-12-26", "title": {"ko": "초안 도구"}},
            # data 는 공개(published) 라고 하는데 dist 에 HTML 이 없는 도구 → missing_in_dist(info)
            {"id": "genshin-not-built", "hub": "genshin", "slug": "not-built", "status": "published",
             "lang": "ko", "updated": "2026-12-26", "title": {"ko": "빌드 전 도구"}},
        ],
    })
    _write_json(repo / "data" / "registry.json", {
        "schema_version": "2.0.0",
        "games": [{"slug": "ananta", "status": "active", "modules": ["home"], "order": 1}],
    })
    _write_json(repo / "data" / "pages.json", {
        "pages": {"about": {"title": {"ko": "소개"}, "updated_at": "2026-12-22"}},
    })
    _write_json(repo / "data" / "guides" / "silver-palace-new-guide.json", {
        "slug": "silver-palace-new-guide", "game": None, "updated_at": "2026-12-26",
        "tags": ["silver-palace", "boss"], "title": {"ko": "새 가이드", "en": "New guide"},
    })
    _write_json(repo / "data" / "drafts" / "100a-x.json", {
        "guides": [{"slug": "draft-guide-x", "status": "draft", "title": {"ko": "초안"}}],
    })

    # --- dist ---------------------------------------------------------------
    sitemap_entries = [
        (f"{ORIGIN}/lol/", "2026-12-22"),
        (f"{ORIGIN}/tft/", "2026-12-10"),
        (f"{ORIGIN}/silver-palace/", "2026-12-26"),
        (f"{ORIGIN}/genshin/", "2026-12-26"),
        (f"{ORIGIN}/tft/item-combiner/", "2026-12-26"),
        (f"{ORIGIN}/lol/aram-augment-tier/", "2026-12-20"),
        (f"{ORIGIN}/ko/guides/silver-palace-new-guide/", "2026-12-26"),
        (f"{ORIGIN}/ko/about/", "2026-12-22"),
        (f"{ORIGIN}/legacy/", "2025-01-01"),
    ]
    pages = {
        "/lol/": _html(f"{ORIGIN}/lol/"),
        "/tft/": _html(f"{ORIGIN}/tft/"),
        "/silver-palace/": _html(f"{ORIGIN}/silver-palace/"),
        "/genshin/": _html(f"{ORIGIN}/genshin/"),
        "/tft/item-combiner/": _html(f"{ORIGIN}/tft/item-combiner/"),
        "/lol/aram-augment-tier/": _html(f"{ORIGIN}/lol/aram-augment-tier/"),
        "/ko/guides/silver-palace-new-guide/": _html(f"{ORIGIN}/ko/guides/silver-palace-new-guide/"),
        "/ko/about/": _html(f"{ORIGIN}/ko/about/"),
        "/legacy/": _html(f"{ORIGIN}/legacy/"),
        # 404 · noindex — 우선순위 목록에서 빠져야 한다
        "/404.html": _html(f"{ORIGIN}/en/", title="404"),
    }
    dist.mkdir(parents=True, exist_ok=True)
    _write(dist / "404.html", pages["/404.html"])
    for p, html in pages.items():
        if p == "/404.html":
            continue
        rel = p.strip("/") + "/index.html"
        _write(dist / rel, html)
    # noindex 페이지(dist 에만 있고 sitemap 에는 없음)
    _write(dist / "noindex-page" / "index.html", _html(f"{ORIGIN}/noindex-page/", noindex=True))

    if with_issues:
        # canonical 자기참조 아님 · 도메인 불일치 · canonical 없음 → 경고
        _write(dist / "bad-canonical" / "index.html", _html(f"{ORIGIN}/other/"))
        _write(dist / "wrong-domain" / "index.html", _html("https://evil.test/wrong-domain/"))
        _write(dist / "missing-canon" / "index.html", _html(None))
        # sitemap 에 draft slug · noindex 페이지 · 없는 페이지를 심는다
        sitemap_entries += [
            (f"{ORIGIN}/ko/guides/draft-guide-x/", "2026-12-26"),
            (f"{ORIGIN}/noindex-page/", "2026-12-26"),
            (f"{ORIGIN}/ghost-page/", "2026-12-26"),
        ]
        _write(dist / "ko" / "guides" / "draft-guide-x" / "index.html",
               _html(f"{ORIGIN}/ko/guides/draft-guide-x/"))

    _write(dist / "sitemap.xml", _sitemap(sitemap_entries))
    return repo, dist


# --------------------------------------------------------------------------- #
# 1) export_gsc_indexing_urls.py — 우선순위·제외·canonical
# --------------------------------------------------------------------------- #
def test_export_priority_order_and_exclusions(tmp_path):
    repo, dist = make_export_fixture(tmp_path)
    report = gsc.build_priority_report(repo, dist, as_of="2026-12-27")

    urls = report["urls"]
    by_path = {u["path"]: u for u in urls}

    # 점수 내림차순 · rank 1..n 연속 · priority 구간
    scores = [u["score"] for u in urls]
    assert scores == sorted(scores, reverse=True)
    assert [u["rank"] for u in urls] == list(range(1, len(urls) + 1))
    assert all(u["priority"] == gsc.priority_label(u["rank"]) for u in urls)

    # 신선도: 같은 주력 허브 안에서 최근 갱신이 먼저 (silver-palace 12-26 > lol 12-24 > tft 12-10)
    assert by_path["/silver-palace/"]["score"] > by_path["/lol/"]["score"] > by_path["/tft/"]["score"]
    # 주력 허브 가중치: 주력 허브(tft, 오래됨)가 비주력 허브(genshin, 최신)보다 높다
    assert by_path["/tft/"]["hub_weight"] == 120
    assert by_path["/genshin/"]["hub_weight"] == 88
    assert by_path["/tft/"]["score"] > by_path["/genshin/"]["score"]
    # 도구 페이지가 같은 허브의 일반 가이드보다 먼저
    assert by_path["/tft/item-combiner/"]["page_type"] == "tool"
    assert by_path["/tft/item-combiner/"]["score"] > by_path["/ko/guides/silver-palace-new-guide/"]["score"]
    # 최신(silver-palace 허브 12-26)이 최고점
    assert urls[0]["path"] == "/silver-palace/"
    assert urls[0]["is_new"] is True and urls[0]["age_days"] == 1
    # 오래된 페이지는 신선도 보너스 0
    assert by_path["/legacy/"]["freshness_bonus"] == 0
    # 가이드 허브는 guide JSON / slug 접두로 추론
    assert by_path["/ko/guides/silver-palace-new-guide/"]["hub"] == "silver-palace"

    # 제외: 404 · noindex · draft 도구 · pending 앱 · 빌드 전 도구
    excluded = {e["path"]: e for e in report["excluded"]}
    assert excluded["/404.html"]["reason"] == "not_found_404"
    assert excluded["/noindex-page/"]["reason"] == "noindex_meta"
    assert excluded["/wuwa/draft-tool/"]["reason"] == "draft"
    assert excluded["/ananta/"]["reason"] == "draft"  # pending_apps
    assert excluded["/genshin/not-built/"]["reason"] == "missing_in_dist"
    for path in ("/404.html", "/noindex-page/", "/wuwa/draft-tool/", "/ananta/", "/genshin/not-built/"):
        assert path not in by_path

    # sitemap URL 수 · data 선언 수 요약
    assert report["inputs"]["sitemap_urls"] == 9
    assert report["inputs"]["data_hubs"] == 5
    assert report["inputs"]["data_tools_published"] == 3
    assert report["inputs"]["data_tools_draft"] == 1
    assert report["summary"]["canonical_ok"] == report["summary"]["canonical_checked"]
    assert report["summary"]["errors"] == 0

    # canonical: 모든 출력 URL 이 ok · 자기참조 href
    assert all(u["canonical"] == "ok" for u in urls)
    assert all(u["canonical_href"] == u["url"] for u in urls)
    # 빌드 전 도구는 정보(info)로만
    info_codes = [i["code"] for i in report["issues"] if i["severity"] == "info"]
    assert "data_public_missing_in_dist" in info_codes
    # 정상 픽스처는 경고 0
    assert [i for i in report["issues"] if i["severity"] == "warning"] == []


def test_export_limit_and_tsv_columns(tmp_path):
    repo, dist = make_export_fixture(tmp_path)
    report = gsc.build_priority_report(repo, dist, as_of="2026-12-27", limit=3)
    assert len(report["urls"]) == 3
    assert [u["rank"] for u in report["urls"]] == [1, 2, 3]
    assert report["summary"]["returned"] == 3
    assert report["summary"]["eligible"] > 3  # limit 는 자르기만, 후보 수는 그대로

    tsv = gsc.render_tsv(report)
    lines = [l for l in tsv.splitlines() if l]
    assert lines[0].split("\t") == list(gsc.TSV_COLUMNS)
    assert len(lines) == 1 + 3
    for line in lines[1:]:
        cols = line.split("\t")
        assert len(cols) == len(gsc.TSV_COLUMNS)
        assert cols[3].startswith(ORIGIN + "/")
        assert cols[10] == "gsc;naver"
        assert cols[9] == "ok"


def test_export_canonical_and_draft_issue_detection(tmp_path):
    repo, dist = make_export_fixture(tmp_path, with_issues=True)
    report = gsc.build_priority_report(repo, dist, as_of="2026-12-27")

    codes = {i["code"] for i in report["issues"] if i["severity"] == "warning"}
    assert "canonical_mismatch" in codes          # 자기참조 아님
    assert "canonical_domain_mismatch" in codes   # 도메인 불일치
    assert "canonical_missing" in codes           # canonical 없음
    assert "sitemap_includes_noindex" in codes    # sitemap 에 noindex
    assert "draft_page_public" in codes           # draft slug 가 sitemap/dist 에 노출
    assert "sitemap_url_missing_in_dist" in codes # sitemap URL 인데 dist HTML 없음

    issue_urls = {i["url"] for i in report["canonical_issues"]}
    assert f"{ORIGIN}/bad-canonical/" in issue_urls
    assert f"{ORIGIN}/wrong-domain/" in issue_urls
    assert f"{ORIGIN}/missing-canon/" in issue_urls

    # canonical 이 깨진 URL 은 목록에 남되 canonical 컬럼이 mismatch 로 표시된다
    by_path = {u["path"]: u for u in report["urls"]}
    assert by_path["/bad-canonical/"]["canonical"] == "mismatch"
    assert by_path["/wrong-domain/"]["canonical"] == "mismatch"
    assert by_path["/missing-canon/"]["canonical"] == "missing"

    # 제외: draft slug · noindex · ghost
    excluded = {e["path"]: e for e in report["excluded"]}
    assert excluded["/ko/guides/draft-guide-x/"]["reason"] == "draft"
    assert excluded["/noindex-page/"]["reason"] == "noindex_meta"
    assert excluded["/ghost-page/"]["reason"] == "missing_in_dist"
    assert "/ko/guides/draft-guide-x/" not in by_path
    assert "/noindex-page/" not in by_path

    # 기본은 경고만(exit 0), --strict 면 경고가 있어 exit 1
    rc_default = gsc.main(["--repo-root", str(repo), "--dist", str(dist), "--as-of", "2026-12-27",
                           "--format", "json", "--out", str(tmp_path / "out.json"), "--quiet"])
    assert rc_default == 0
    rc_strict = gsc.main(["--repo-root", str(repo), "--dist", str(dist), "--as-of", "2026-12-27",
                          "--format", "json", "--out", str(tmp_path / "out.json"), "--strict", "--quiet"])
    assert rc_strict == 1


def test_export_cli_tsv_and_determinism(tmp_path):
    repo, dist = make_export_fixture(tmp_path)
    out_tsv = tmp_path / "priority.tsv"
    rc = gsc.main(["--repo-root", str(repo), "--dist", str(dist), "--as-of", "2026-12-27",
                   "--limit", "4", "--out", str(out_tsv), "--quiet"])
    assert rc == 0
    text = out_tsv.read_text(encoding="utf-8")
    lines = [l for l in text.splitlines() if l]
    assert lines[0].split("\t") == list(gsc.TSV_COLUMNS)
    assert len(lines) == 5

    # 두 번 돌려도 URL 순서·점수가 같다(결정적)
    r1 = gsc.build_priority_report(repo, dist, as_of="2026-12-27")
    r2 = gsc.build_priority_report(repo, dist, as_of="2026-12-27")
    assert [(u["url"], u["score"], u["rank"]) for u in r1["urls"]] == \
           [(u["url"], u["score"], u["rank"]) for u in r2["urls"]]

    # 입력 오류 → exit 2
    rc2 = gsc.main(["--repo-root", str(repo), "--dist", str(tmp_path / "nope"), "--quiet"])
    assert rc2 == 2


def test_export_missing_sitemap_raises_or_exit2(tmp_path):
    repo, dist = make_export_fixture(tmp_path)
    (dist / "sitemap.xml").unlink()
    rc = gsc.main(["--repo-root", str(repo), "--dist", str(dist), "--quiet"])
    assert rc == 2


# --------------------------------------------------------------------------- #
# 1-b) 실제 dist/sitemap.xml 스모크
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not (REAL_DIST / "sitemap.xml").is_file(), reason="커밋된 dist/sitemap.xml 없음")
def test_export_real_sitemap_smoke():
    sitemap_entries = gsc.parse_sitemap(REAL_DIST / "sitemap.xml")
    assert len(sitemap_entries) > 0

    report = gsc.build_priority_report(ROOT, REAL_DIST, as_of="2026-12-27")
    assert report["schema_version"] == gsc.SCHEMA_VERSION
    assert report["kind"] == gsc.SCHEMA
    assert report["task"] == "180-A"
    assert report["inputs"]["sitemap_urls"] == len(sitemap_entries)

    urls = report["urls"]
    assert len(urls) > 0
    # 배포 도메인 하드코딩 금지 — config.json site_origin 에서 동적으로 파생한다(217-A).
    site_origin = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"].rstrip("/")
    assert all(u["url"].startswith(site_origin + "/") for u in urls), site_origin
    # 우선순위 정렬이 실제로 내림차순
    assert [u["score"] for u in urls] == sorted((u["score"] for u in urls), reverse=True)
    # 모든 출력 URL 의 canonical 자기참조·도메인 일치
    assert report["summary"]["canonical_issue_urls"] == 0
    assert all(u["canonical"] == "ok" for u in urls)
    assert all(u["canonical_href"] == u["url"] for u in urls)
    # 220-A: 루트(`/`)는 noindex 를 걷어낸 색인 가능한 페이지라 목록에 포함되고, 404 는 빠진다.
    paths = {u["path"] for u in urls}
    assert "/" in paths and "/404.html" not in paths
    root_rec = next(u for u in urls if u["path"] == "/")
    assert root_rec["canonical"] == "ok" and root_rec["in_dist"] is True
    excluded = {e["path"]: e for e in report["excluded"]}
    assert excluded["/404.html"]["reason"] == "not_found_404"
    assert any(e["reason"] == "noindex_meta" for e in report["excluded"])
    for e in report["excluded"]:
        if e["reason"] in ("noindex_meta", "not_found_404", "draft", "unverified"):
            assert e["path"] not in paths
    # sitemap URL 은 모두 요청 목록에 있거나 제외 사유가 기록돼 있다
    sitemap_paths = {gsc.urlparse(e["loc"]).path for e in sitemap_entries}
    known = paths | set(excluded)
    assert sitemap_paths <= known
    # 3대 주력 허브는 목록 상위권(P1)에 있다
    rank_by_path = {u["path"]: u["rank"] for u in urls}
    for hub_path in ("/lol/", "/tft/", "/silver-palace/"):
        assert rank_by_path[hub_path] <= 20
    # 경고 0 — 현재 커밋 dist 기준(빌드 전 도구는 info 로만)
    assert report["summary"]["warnings"] == 0
    # CLI --strict 도 통과(경고 0)
    proc = subprocess.run(
        [sys.executable, str(EXPORT_SCRIPT), "--repo-root", str(ROOT), "--dist", str(REAL_DIST),
         "--as-of", "2026-12-27", "--format", "json", "--quiet", "--strict"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    cli_report = json.loads(proc.stdout)
    assert cli_report["summary"]["eligible"] == report["summary"]["eligible"]
    assert cli_report["urls"][0]["url"] == urls[0]["url"]


# --------------------------------------------------------------------------- #
# 2) audit_zero_query_coverage.py — 커버리지 분리 · PII · TSV
# --------------------------------------------------------------------------- #
def make_audit_fixture(root: pathlib.Path, *, with_duo: bool = False) -> pathlib.Path:
    repo = root / "repo"
    _write_json(repo / "data" / "apps.json", {
        "apps": {
            "silver-palace": {"name": {"ko": "실버 팰리스", "en": "Silver Palace"},
                              "aliases": ["실버팰리스", "시계탑"]},
            "genshin": {"name": {"ko": "원신", "en": "Genshin"}, "aliases": ["원신", "ㅇㅅ"]},
            "pokemon": {"name": {"ko": "포켓몬 챔피언스", "en": "Pokémon Champions"}, "aliases": []},
            "lol": {"name": {"ko": "리그 오브 레전드"}, "aliases": ["롤", "lol"]},
            "wuwa": {"name": {"ko": "명조"}, "aliases": ["명조"]},
        },
    })
    _write_json(repo / "data" / "game-data" / "silver-palace" / "missions.json", {
        "rows": [
            {"slug": "constabulary-safe", "status": "published", "category": "자물쇠",
             "title": "강당 금고 비밀번호 — 1209", "aliases": ["금고", "비밀번호", "콘스터블러리"]},
            {"slug": "hidden-draft-mission", "status": "draft", "category": "자물쇠",
             "title": "초안 미션 제목", "aliases": ["초안전용별칭"]},
        ],
    })
    _write_json(repo / "data" / "game-data" / "silver-palace" / "characters.json", {
        "roster": [{"id": "detective", "name": "탐정", "en": "Detective", "job": "탐정"}],
        "aka": {"detective": "Hugin(남) · Munin(여) — 고른 성별에 따라 이름이 달라집니다"},
    })
    _write_json(repo / "data" / "tool-pages.json", {
        "schema_version": 1,
        "tools": [{"id": "tft-item-combiner", "hub": "tft", "slug": "item-combiner", "status": "published",
                   "title": {"ko": "롤토체스 아이템 조합 계산기"}, "keywords": ["아이템 조합", "조합표"],
                   "aliases": ["템 조합"]}],
    })
    _write_json(repo / "data" / "games" / "ananta" / "game_meta.json", {
        "slug": "ananta", "titles": {"ko": "무한대(ANANTA)", "en": "ANANTA"}, "former_title": "Project Mugen",
    })
    if with_duo:
        _write_json(repo / "data" / "lol" / "duo-synergy.json", {
            "schema_version": "1.0.0",
            "pairs": [{"champion": "애쉬", "partner": "룰루", "synergy_score": 91,
                       "name": "애쉬 룰루 듀오"}],
        })
    return repo


def test_audit_coverage_matching_and_separation(tmp_path):
    repo = make_audit_fixture(tmp_path)
    clusters = [
        {"term": "시계 탑", "total": 9, "hub": "silver-palace",
         "variants": [{"term": "시계탑"}, {"term": "ㅅㄱㅌ"}, {"term": "시계 탑"}]},
        {"term": "ㅅㄱㅌ", "total": 2, "hub": "silver-palace"},
        {"term": "ㅅㄱㅌ 공략", "total": 3, "hub": "silver-palace"},
        {"term": "시계탑 공략", "total": 1, "hub": "silver-palace"},     # 접미어(공략) → 커버
        {"term": "포켓몬챔피언", "total": 6, "hub": "pokemon"},          # 접두 → 커버
        {"term": "금고", "total": 4, "hub": "silver-palace"},           # 미션 별칭 → 커버
        {"term": "초안전용별칭", "total": 1, "hub": "silver-palace"},   # draft 미션은 커버 아님
        {"term": "완전새검색어", "total": 5, "hub": "silver-palace"},   # 신규
        {"term": "아이템 조합", "total": 2, "hub": "tft"},              # 공개 도구 키워드 → 커버
    ]
    report = audit.build_audit(clusters, repo_root=repo, as_of="2026-12-27")

    by_term = {c["term"]: c for c in report["covered"]}
    needs = {c["term"]: c for c in report["needs_new_guide"]}

    assert "시계 탑" in by_term and by_term["시계 탑"]["best_match"] in ("spacing", "exact")
    assert by_term["ㅅㄱㅌ"]["best_match"] == "choseong"
    assert by_term["ㅅㄱㅌ 공략"]["best_match"] == "choseong"
    assert by_term["시계탑 공략"]["best_match"] == "suffix"
    assert by_term["포켓몬챔피언"]["best_match"] == "prefix"
    assert by_term["금고"]["best_match"] == "exact"
    assert by_term["아이템 조합"]["best_match"] in ("exact", "token")

    assert "완전새검색어" in needs and needs["완전새검색어"]["hub"] == "silver-palace"
    # draft 상태 미션은 커버리지로 치지 않는다
    assert "초안전용별칭" in needs

    # 커버 증거가 기록된다
    ev = by_term["ㅅㄱㅌ"]["evidence"][0]
    assert ev["source"].startswith("data/") and ev["value"]
    # 요약
    s = report["summary"]
    assert s["clusters_total"] == len(clusters)
    assert s["covered"] + s["needs_new_guide"] + s["pii_blocked"] == len(clusters)
    assert s["draft_rows"] == s["needs_new_guide"]
    assert report["guardrails"]["ok"] is True
    assert report["guardrails"]["auto_publish"] is False
    assert report["guardrails"]["draft_status_only"] is True


def test_audit_pii_74_patterns_block_and_no_raw_leak(tmp_path):
    repo = make_audit_fixture(tmp_path)
    assert audit.PII_PATTERN_COUNT >= 74
    assert len(set(audit.PII_PATTERN_NAMES)) == audit.PII_PATTERN_COUNT

    pii_terms = [
        "user@example.com",
        "010-1234-5678 연락",
        "생일 1995-01-06",
        "주민번호 900101-1234567",
        "https://evil.example.com/x?token=abc123",
        "계좌 110-123-456789",
    ]
    clusters = [{"term": t, "total": 3} for t in pii_terms]
    clusters.append({"term": "완전새검색어", "total": 1, "hub": "silver-palace"})
    report = audit.build_audit(clusters, repo_root=repo, as_of="2026-12-27")

    assert report["summary"]["pii_blocked"] == len(pii_terms)
    assert report["summary"]["needs_new_guide"] == 1
    assert report["summary"]["draft_rows"] == 1
    blocked = report["pii_blocked"]
    assert all("term" not in b and "term_sha1" in b for b in blocked)
    assert all(b["kinds"] for b in blocked)
    kinds = report["pii"]["kinds"]
    assert kinds.get("email", 0) >= 1 and kinds.get("phone", 0) >= 1
    # 원문이 리포트·TSV 어디에도 없다
    dump = json.dumps(report, ensure_ascii=False)
    for t in pii_terms:
        assert t not in dump
    tsv = audit.render_tsv(report["drafts"])
    for t in pii_terms:
        assert t not in tsv


def test_audit_tsv_10_columns_status_draft_enforced(tmp_path):
    repo = make_audit_fixture(tmp_path)
    clusters = [
        {"term": "완전새검색어", "total": 5, "hub": "silver-palace",
         "variants": [{"term": "완전새검색어2"}, {"term": "완전새검색어"}]},
        {"term": "다른신규항목", "total": 2},  # hub 없음 → q-<hash> slug
        # 입력에 status=published 가 와도 무시하고 draft 로 강제
        {"term": "세번째신규", "total": 1, "status": "published", "hub": "wuwa"},
    ]
    report = audit.build_audit(clusters, repo_root=repo, as_of="2026-12-27")
    assert report["summary"]["draft_rows"] == 3
    assert all(d["status"] == "draft" for d in report["drafts"])
    assert all(set(d.keys()) == set(vms.SHEET_COLUMNS) for d in report["drafts"])

    tsv = audit.render_tsv(report["drafts"])
    rows = audit.parse_tsv(tsv)
    assert list(rows[0].keys()) == list(vms.SHEET_COLUMNS)
    assert len(rows) == 3
    assert all(r["status"] == "draft" for r in rows)
    assert len(vms.SHEET_COLUMNS) == 10
    # 10열 → 시트 행 왕복 검증기 통과 · source_url 은 비어 있다
    for i, r in enumerate(rows):
        assert vms.validate_row(vms.from_sheet_row(r), i) == []
        assert r["source_url"] == ""
        assert r["verified_at"] == "2026-12-27"
    # slug 형식 · hub 접두
    slugs = [r["slug"] for r in rows]
    assert len(set(slugs)) == 3
    assert all(s.startswith("zero-audit-") for s in slugs)
    assert any(s.startswith("zero-audit-silver-palace-") for s in slugs)
    assert any(s.startswith("zero-audit-q-") for s in slugs)
    # 가짜 사실 0 — 실제 수치·버전을 채우지 않는다
    assert all(r["game_version"] == "미정" for r in rows)


def test_audit_optional_duo_synergy_missing_and_present(tmp_path):
    # 1) 미병합(missing) — 크래시 없이 missing 표기
    repo_missing = make_audit_fixture(tmp_path / "a", with_duo=False)
    r1 = audit.build_audit([{"term": "애쉬 룰루 듀오", "total": 4, "hub": "lol"}],
                          repo_root=repo_missing, as_of="2026-12-27")
    opt1 = r1["existing_sources"]["optional_files"]
    assert opt1["data/lol/duo-synergy.json"] == "missing"
    assert "data/lol/duo-synergy.json" in r1["existing_sources"]["missing"]
    assert r1["summary"]["needs_new_guide"] == 1  # duo-synergy 가 없으니 신규

    # 2) 존재(present) — 색인에 편입돼 커버로 잡힌다
    repo_present = make_audit_fixture(tmp_path / "b", with_duo=True)
    r2 = audit.build_audit([{"term": "애쉬 룰루 듀오", "total": 4, "hub": "lol"}],
                          repo_root=repo_present, as_of="2026-12-27")
    opt2 = r2["existing_sources"]["optional_files"]
    assert opt2["data/lol/duo-synergy.json"] == "present"
    assert r2["summary"]["covered"] == 1
    assert r2["covered"][0]["evidence"][0]["source"] == "data/lol/duo-synergy.json"
    assert r2["summary"]["needs_new_guide"] == 0
    assert r2["drafts"] == []


def test_audit_cli_json_and_tsv_outputs(tmp_path):
    repo = make_audit_fixture(tmp_path)
    in_path = tmp_path / "clusters.json"
    _write_json(in_path, {
        "kind": "nexa-zero-query-clusters",
        "as_of_date": "2026-12-27",
        "top": [
            {"term": "ㅅㄱㅌ", "total": 2, "hub": "silver-palace", "variants": []},
            {"term": "완전새검색어", "total": 5, "hub": "silver-palace",
             "variants": [{"term": "완전새검색어2"}]},
        ],
    })
    out_tsv = tmp_path / "new.tsv"
    out_json = tmp_path / "audit.json"
    rc = audit.main(["--input", str(in_path), "--repo-root", str(repo), "--json",
                     "--out-json", str(out_json), "--out-tsv", str(out_tsv),
                     "--as-of", "2026-12-27", "--strict", "--quiet"])
    assert rc == 0
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["summary"]["covered"] == 1
    assert report["summary"]["draft_rows"] == 1
    rows = audit.parse_tsv(out_tsv.read_text(encoding="utf-8"))
    assert len(rows) == 1 and rows[0]["status"] == "draft"
    # 결정성(생성 시각 제외)
    r1 = audit.build_audit(json.loads(in_path.read_text(encoding="utf-8")), repo_root=repo, as_of="2026-12-27")
    r2 = audit.build_audit(json.loads(in_path.read_text(encoding="utf-8")), repo_root=repo, as_of="2026-12-27")
    for r in (r1, r2):
        r.pop("generated_at", None)
    assert r1 == r2


def test_audit_input_error_exit2(tmp_path):
    rc = audit.main(["--input", str(tmp_path / "missing.json"), "--quiet"])
    assert rc == 2
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    rc2 = audit.main(["--input", str(bad), "--quiet"])
    assert rc2 == 2


# --------------------------------------------------------------------------- #
# 2-b) 실제 저장소 데이터 스모크
# --------------------------------------------------------------------------- #
def test_audit_real_repo_data_smoke():
    clusters = [
        {"term": "시계 탑", "total": 9, "hub": "silver-palace",
         "variants": [{"term": "시계탑"}, {"term": "시계 탑"}]},
        {"term": "ㅅㄱㅌ", "total": 2, "hub": "silver-palace"},
        {"term": "180a 존재하지 않는 신규 검색어", "total": 3, "hub": "silver-palace"},
    ]
    report = audit.build_audit(clusters, repo_root=ROOT, as_of="2026-12-27")
    assert report["existing_sources"]["entries"] > 100
    opt = report["existing_sources"]["optional_files"]
    assert opt["data/lol/duo-synergy.json"] in ("present", "missing")
    by_term = {c["term"]: c for c in report["covered"]}
    needs = {c["term"] for c in report["needs_new_guide"]}
    assert "시계 탑" in by_term
    assert "ㅅㄱㅌ" in by_term
    assert "180a 존재하지 않는 신규 검색어" in needs
    assert report["guardrails"]["ok"] is True
    # 실제 미션 시트의 published 항목이 커버리지 색인에 들어 있다
    missions = json.loads((ROOT / "data" / "game-data" / "silver-palace" / "missions.json").read_text(encoding="utf-8"))
    first = next(r for r in missions["rows"] if r.get("status") == "published" and r.get("aliases"))
    alias = first["aliases"][0]
    r2 = audit.build_audit([{"term": alias, "total": 1}], repo_root=ROOT, as_of="2026-12-27")
    assert r2["summary"]["covered"] == 1
    assert any("missions.json" in e["source"] for e in r2["covered"][0]["evidence"])


# --------------------------------------------------------------------------- #
# 3) 문서 — Day 14 KPI 의사결정 플레이북
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not DOC_PATH.is_file(), reason="docs/180a-day14-kpi-decision-playbook.md 없음")
def test_playbook_document_contract():
    text = DOC_PATH.read_text(encoding="utf-8")
    # 1차 KPI 두 축과 임계치·경계
    assert "200" in text and "15" in text
    assert "first_search_browsers" in text
    assert "research_rate_14d_pct" in text
    assert "14일" in text and "KST" in text
    assert "199" in text and "14.9" in text  # 경계(199 FAIL / 200 PASS · 14.9 FAIL / 15.0 PASS)
    assert "PENDING_DATA" in text
    # 달성 시 — PASS 게임 한정 ugc_enabled_games · 한줄 팁 · LFG 점진 활성화
    assert "ugc_enabled_games" in text
    assert "toggle_ugc_flag.py" in text
    assert "evaluate_kpi_gate.py" in text
    assert "한줄 팁" in text or "한 줄 팁" in text
    assert "LFG" in text
    assert "PASS" in text and "FAIL" in text
    # 미달 시 — 유입경로 · 0건 검색어 · 모바일 UX 원인 분해 + 다음 14일 실험 루프
    assert "유입" in text and "0건 검색어" in text and "모바일" in text
    assert "14일" in text and ("실험" in text)
    assert "audit_zero_query_coverage.py" in text or "export_gsc_indexing_urls.py" in text
    # 내부 KPI·수익화 조건은 사용자 공개 UI 노출 0건
    assert "공개 UI" in text and ("0건" in text or "0 회" in text or "노출 0" in text)
    assert "site_visible" in text or "내부" in text
    # 금지: 운영 배포·병합 안 함 명시
    assert "Draft PR" in text or "병합" in text
