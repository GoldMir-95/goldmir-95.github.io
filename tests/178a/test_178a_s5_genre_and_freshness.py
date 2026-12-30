"""178-A: `scripts/check_s5_videogame_genre.py` — S5 VideoGame JSON-LD genre 전수 점검기 · 매핑안 · 문서 정합성.

    python3 -m pytest tests/178a/test_178a_s5_genre_and_freshness.py -q

검증 범위
  · 합성 dist(ko/en/zh-Hant) — top(@graph 최상위) · nested(Article.about) · @type 배열 ·
    문서 루트 단독 VideoGame · genre 문자열/목록/없음 · 파싱 실패 블록을 정확히 분류한다.
  · CLI — --json 결정적 · 기본 모드(누락 있어도 exit 0) · --strict(누락 시 exit 1, 없으면 0) ·
    dist 없음/HTML 0 → exit 2 · 파싱 실패 → exit 1 · --out 파일 저장.
  · 매핑안(GENRE_PROPOSALS) — 공식 출처 URL · 근거 문구 · 언어별 확인(미확인은 null+unverified) ·
    추측 금지(확인되지 않은 게임은 status="unverified", genre=null).
  · 실제 저장소 빌드 산출물(dist 가 fresh 일 때만) — VideoGame 102(top 21 · nested 81) 실측.
  · 문서 docs/178a-s5-genre-and-freshness.md — 필수 섹션 · 실측 수치 · 102개 전체 목록 ·
    공식 출처 · build.py 최소 diff 패치안 · 실버 팰리스 D-2 체크리스트.

외부 네트워크 0.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_s5_videogame_genre.py"
DOC = ROOT / "docs" / "178a-s5-genre-and-freshness.md"

sys.path.insert(0, str(ROOT / "tests"))
try:
    from dist_guard import dist_state  # type: ignore
except Exception:  # pragma: no cover
    dist_state = None

DIST_READY = dist_state(ROOT) == "fresh" if dist_state is not None else False

LANGS = ("ko", "en", "zh-Hant")
ALLOWED_KINDS = {"official_site", "official_store", "official_press", "official_app_store"}


def _load_module():
    spec = importlib.util.spec_from_file_location("nexa_check_s5_genre_178a", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mod():
    return _load_module()


# --------------------------------------------------------------------------- #
# 합성 dist 헬퍼
# --------------------------------------------------------------------------- #
def _ld(obj: object) -> str:
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>"


def _page(*blocks: str, lang: str = "en") -> str:
    return (
        "<!DOCTYPE html><html lang=\"" + lang + "\"><head><meta charset=\"utf-8\">"
        "<title>t</title>" + "".join(blocks) + "</head><body></body></html>"
    )


def _videogame(name: str, url: str, *, genre: object = None, extra_type: bool = False) -> dict:
    node = {"@type": ["VideoGame", "SoftwareApplication"] if extra_type else "VideoGame",
            "name": name, "url": url}
    if genre is not None:
        node["genre"] = genre
    return node


def _graph(*nodes: dict) -> dict:
    return {"@context": "https://schema.org", "@graph": list(nodes)}


def _article_about(name: str, url: str, *, genre: object = None, extra_type: bool = False) -> dict:
    about = {"@type": ["VideoGame", "Thing"] if extra_type else "VideoGame", "name": name, "url": url}
    if genre is not None:
        about["genre"] = genre
    return {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": "h", "about": about},
        {"@type": "BreadcrumbList", "itemListElement": []},
    ]}


def _write(dist: Path, rel: str, text: str) -> None:
    p = dist / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture()
def synthetic_dist(tmp_path):
    dist = tmp_path / "dist"
    # top, genre 없음 (문자열 아님 · 빈 배열도 아님)
    _write(dist, "ko/ananta/index.html",
           _page(_ld(_graph(_videogame("무한대(ANANTA)", "https://goldmir-95.github.io/ko/ananta/"))), lang="ko"))
    # top, genre 있음 (단일 문자열) → 누락 아님
    _write(dist, "en/ananta/index.html",
           _page(_ld(_graph(_videogame("ANANTA", "https://goldmir-95.github.io/en/ananta/",
                                       genre="Urban open world RPG"))), lang="en"))
    # top, @type 배열 · genre 목록 → 누락 아님
    _write(dist, "ko/dednet/index.html",
           _page(_ld(_graph(_videogame("PUBG: DED.NET", "https://goldmir-95.github.io/ko/dednet/",
                                       genre=["멀티플레이어 FPS", "로그라이트"], extra_type=True))), lang="ko"))
    # nested Article.about, genre 없음 (zh-Hant)
    _write(dist, "zh-hant/guides/gta-6-release-map-characters-guide/index.html",
           _page(_ld(_article_about("俠盜獵車手 VI", "https://goldmir-95.github.io/zh-hant/gta-6/", extra_type=True)),
                 lang="zh-hant"))
    # 문서 루트 단독 VideoGame(@graph 없음), genre 빈 문자열 → 누락
    _write(dist, "en/dednet/index.html",
           _page(_ld(_videogame("PUBG: DED.NET", "https://goldmir-95.github.io/en/dednet/", genre="  ")), lang="en"))
    return dist


# --------------------------------------------------------------------------- #
# 1. 스캔 분류
# --------------------------------------------------------------------------- #
def test_scan_classifies_top_nested_and_array_types(mod, synthetic_dist):
    scanned = mod.scan_dist(synthetic_dist)
    nodes = scanned["nodes"]
    assert len(nodes) == 5
    assert scanned["blocks_total"] == 5
    assert scanned["blocks_parsed"] == 5
    assert scanned["parse_failures"] == []

    top = [n for n in nodes if n["scope"] == "top"]
    nested = [n for n in nodes if n["scope"] == "nested"]
    assert len(top) == 4
    assert len(nested) == 1

    # nested Article.about 은 @graph[0].about 경로 · @type 배열도 VideoGame 으로 잡힘
    nested_node = nested[0]
    assert nested_node["json_path"] == "@graph[0].about"
    assert nested_node["lang"] == "zh-Hant"
    assert nested_node["game"] == "gta-6"
    assert nested_node["name"] == "俠盜獵車手 VI"

    # top: @graph[0] 3개 + 문서 루트 단독($) 1개
    paths = sorted(n["json_path"] for n in top)
    assert paths == ["$", "@graph[0]", "@graph[0]", "@graph[0]"]

    missing = scanned["missing_nodes"]
    assert len(missing) == 3
    assert {n["file"] for n in missing} == {
        "ko/ananta/index.html",
        "zh-hant/guides/gta-6-release-map-characters-guide/index.html",
        "en/dednet/index.html",
    }
    missing_scopes = sorted(n["scope"] for n in missing)
    assert missing_scopes == ["nested", "top", "top"]
    # genre 있는 노드(문자열·목록)는 has_genre True
    present = [n for n in nodes if n["has_genre"]]
    assert len(present) == 2
    assert any(n["genre"] == "Urban open world RPG" for n in present)
    assert any(n["genre"] == ["멀티플레이어 FPS", "로그라이트"] for n in present)

    assert scanned["missing_games"] == ["ananta", "dednet", "gta-6"]
    bg = scanned["by_game"]
    assert bg["ananta"]["top_level_missing"] == 1 and bg["ananta"]["top_level_total"] == 2
    assert bg["dednet"]["top_level_missing"] == 1 and bg["dednet"]["top_level_total"] == 2
    assert bg["gta-6"]["nested_missing"] == 1 and bg["gta-6"]["nested_total"] == 1
    assert bg["gta-6"]["top_level_total"] == 0


def test_scan_reports_malformed_json_as_parse_failure(mod, tmp_path):
    dist = tmp_path / "dist"
    _write(dist, "ko/ananta/index.html",
           _page(_ld(_graph(_videogame("무한대", "https://goldmir-95.github.io/ko/ananta/",
                                       genre="어반 오픈 월드 RPG"))) + "<script type=\"application/ld+json\">{oops</script>",
                 lang="ko"))
    scanned = mod.scan_dist(dist)
    assert scanned["blocks_total"] == 2
    assert scanned["blocks_parsed"] == 1
    assert len(scanned["parse_failures"]) == 1
    assert scanned["parse_failures"][0]["file"] == "ko/ananta/index.html"

    report = mod.build_report(dist)
    assert report["summary"]["status"] == "fail"
    assert report["summary"]["exit_code"] == 1
    assert any(f["rule"] == "S5-PARSE" and f["level"] == "error" for f in report["findings"])


def test_scan_language_and_slug_fallbacks(mod, tmp_path):
    # 파일 경로에 언어가 없으면 url 의 언어 세그먼트로 판정
    dist = tmp_path / "dist"
    _write(dist, "guide/index.html",
           _page(_ld(_article_about("ANANTA", "https://goldmir-95.github.io/en/ananta/")), lang="en"))
    scanned = mod.scan_dist(dist)
    node = scanned["nodes"][0]
    assert node["lang"] == "en"
    assert node["game"] == "ananta"
    # 언어도 url 도 없으면 unknown (추측하지 않음)
    dist2 = tmp_path / "dist2"
    _write(dist2, "misc/index.html", _page(_ld(_graph(_videogame("X", ""))), lang="en"))
    node2 = mod.scan_dist(dist2)["nodes"][0]
    assert node2["lang"] == "unknown"
    assert node2["game"] is None


# --------------------------------------------------------------------------- #
# 2. CLI · 종료 코드 · JSON 결정성
# --------------------------------------------------------------------------- #
def test_cli_json_deterministic_and_exit_codes(mod, synthetic_dist, tmp_path, capsys):
    assert mod.main(["--dist", str(synthetic_dist), "--json"]) == 0  # 기본 모드: 누락 있어도 0
    first = capsys.readouterr().out
    assert mod.main(["--dist", str(synthetic_dist), "--json"]) == 0
    second = capsys.readouterr().out
    assert first == second
    report = json.loads(first)
    assert report["schema_version"] == "178a-s5-genre-1.0"
    assert report["tool"] == "check_s5_videogame_genre"
    s = report["summary"]
    assert s["status"] == "warn"
    assert s["videogame_nodes_total"] == 5
    assert s["top_level_nodes"] == 4
    assert s["nested_nodes"] == 1
    assert s["missing_genre"] == 3
    assert s["top_level_missing"] == 2
    assert s["nested_missing"] == 1
    assert s["missing_games"] == ["ananta", "dednet", "gta-6"]
    assert s["ld_blocks_parse_failed"] == 0

    # --strict: 누락 있으면 exit 1 (JSON 의 exit_code 도 1)
    assert mod.main(["--dist", str(synthetic_dist), "--strict", "--json"]) == 1
    strict_report = json.loads(capsys.readouterr().out)
    assert strict_report["summary"]["strict"] is True
    assert strict_report["summary"]["exit_code"] == 1

    # --out 저장 파일 == stdout JSON · 텍스트 모드도 exit code 동일
    out = tmp_path / "out" / "report.json"
    assert mod.main(["--dist", str(synthetic_dist), "--strict", "--json", "--out", str(out)]) == 1
    stdout_json = json.loads(capsys.readouterr().out)
    assert json.loads(out.read_text(encoding="utf-8")) == stdout_json
    assert mod.main(["--dist", str(synthetic_dist), "--strict"]) == 1
    text = capsys.readouterr().out
    assert "[178a-s5]" in text and "누락 3" in text and "warn" in text


def test_cli_strict_passes_when_no_missing(mod, tmp_path, capsys):
    dist = tmp_path / "dist"
    _write(dist, "ko/ananta/index.html",
           _page(_ld(_graph(_videogame("무한대(ANANTA)", "https://goldmir-95.github.io/ko/ananta/",
                                       genre="어반 오픈 월드 RPG"))), lang="ko"))
    _write(dist, "en/guides/ananta-beginner-guide/index.html",
           _page(_ld(_article_about("ANANTA", "https://goldmir-95.github.io/en/ananta/",
                                    genre="Urban open world RPG")), lang="en"))
    assert mod.main(["--dist", str(dist), "--strict", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["status"] == "pass"
    assert report["summary"]["missing_genre"] == 0
    assert report["summary"]["genre_present"] == 2
    assert report["summary"]["missing_games"] == []
    assert report["summary"]["exit_code"] == 0
    assert report["proposals"] == []


def test_cli_dist_missing_and_empty_return_2(mod, tmp_path, capsys):
    assert mod.main(["--dist", str(tmp_path / "nope"), "--json"]) == 2
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["exit_code"] == 2
    assert data["findings"][0]["rule"] == "S5-DIST"

    empty = tmp_path / "empty_dist"
    empty.mkdir()
    assert mod.main(["--dist", str(empty), "--json"]) == 2
    data2 = json.loads(capsys.readouterr().out)
    assert data2["summary"]["exit_code"] == 2


# --------------------------------------------------------------------------- #
# 3. 매핑안(GENRE_PROPOSALS) · 추측 금지
# --------------------------------------------------------------------------- #
def test_genre_proposals_integrity(mod):
    assert set(mod.GENRE_PROPOSALS) == {
        "ananta", "gta-6", "dednet", "palworld-mobile",
        "silver-palace", "genshin", "lol", "maplestory",
    }
    for slug, entry in mod.GENRE_PROPOSALS.items():
        genre = entry["genre"]
        assert set(genre) == set(LANGS), slug
        assert entry["verified_at"] == "2026-12-27", slug
        sources = entry["sources"]
        assert isinstance(sources, list) and sources, slug
        for src in sources:
            assert src["locale"] in LANGS, (slug, src)
            assert src["kind"] in ALLOWED_KINDS, (slug, src)
            assert src["url"].startswith("https://"), (slug, src)
            assert isinstance(src["quote"], str) and src["quote"].strip(), (slug, src)
        null_langs = [lang for lang in LANGS if genre[lang] is None]
        # null 인 언어는 unverified_locales 에 정확히 그 언어만 · null 은 근거를 지어내지 않음
        assert entry["unverified_locales"] == null_langs, slug
        # null 이 아닌 언어마다 같은 언어의 공식 출처가 최소 1건 있어야 한다
        for lang in LANGS:
            if genre[lang] is not None:
                assert any(src["locale"] == lang for src in sources), (slug, lang)
                assert isinstance(genre[lang], str) and genre[lang].strip(), (slug, lang)
        # null 언어는 출처로 "확인했다" 고 주장하지 않는다
        for lang in null_langs:
            assert not any(src["locale"] == lang for src in sources), (slug, lang)
    # 알려진 미확인 항목 — maplestory zh-Hant 만 null
    assert mod.GENRE_PROPOSALS["maplestory"]["genre"]["zh-Hant"] is None
    assert mod.GENRE_PROPOSALS["maplestory"]["unverified_locales"] == ["zh-Hant"]


def test_proposal_status_semantics(mod):
    p_ok = mod.proposal_for("ananta")
    assert p_ok["status"] == "verified"
    assert p_ok["unverified_locales"] == []
    assert all(p_ok["genre"][lang] for lang in LANGS)

    p_partial = mod.proposal_for("maplestory")
    assert p_partial["status"] == "partial"
    assert p_partial["unverified_locales"] == ["zh-Hant"]
    assert p_partial["genre"]["zh-Hant"] is None
    assert p_partial["genre"]["ko"] and p_partial["genre"]["en"]

    # 공식 확인이 없는 게임 — null + status="unverified" (추측 금지)
    p_unknown = mod.proposal_for("mystery-game")
    assert p_unknown["status"] == "unverified"
    assert p_unknown["genre"] == {"ko": None, "en": None, "zh-Hant": None}
    assert p_unknown["unverified_locales"] == list(LANGS)
    assert p_unknown["sources"] == []
    assert p_unknown["verified_at"] is None


def test_report_includes_proposals_for_missing_games_only(mod, synthetic_dist):
    report = mod.build_report(synthetic_dist)
    assert [p["slug"] for p in report["proposals"]] == ["ananta", "dednet", "gta-6"]
    assert all(p["status"] == "verified" for p in report["proposals"])
    assert any(f["rule"] == "S5" and f["level"] == "warn" for f in report["findings"])

    # 매핑안이 없는 게임이 섞이면 unverified 로 표시하고 warn finding 을 남긴다
    dist = synthetic_dist
    _write(dist, "en/zzz-unknown/index.html",
           _page(_ld(_graph(_videogame("Unknown", "https://goldmir-95.github.io/en/zzz-unknown/"))), lang="en"))
    report2 = mod.build_report(dist)
    prop = {p["slug"]: p for p in report2["proposals"]}["zzz-unknown"]
    assert prop["status"] == "unverified"
    assert prop["genre"] == {"ko": None, "en": None, "zh-Hant": None}
    assert any(f["rule"] == "S5-PROPOSAL" and f["level"] == "warn" and f["target"] == "zzz-unknown"
               for f in report2["findings"])


# --------------------------------------------------------------------------- #
# 4. 실제 dist 실측 (fresh 일 때만)
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def real_report():
    if not DIST_READY:
        pytest.skip("dist not built/fresh — python3 scripts/build.py --clean 먼저 실행")
    return _load_module().build_report(ROOT / "dist")


def test_real_dist_videogame_nodes(real_report):
    s = real_report["summary"]
    assert s["ld_blocks_parse_failed"] == 0
    assert real_report["parse_failures"] == []
    assert s["html_files_scanned"] >= 162
    assert s["videogame_nodes_total"] == 102
    assert s["top_level_nodes"] == 21
    assert s["nested_nodes"] == 81
    assert s["missing_genre"] == len(real_report["missing_nodes"])
    assert s["genre_present"] + s["missing_genre"] == s["videogame_nodes_total"]
    assert s["top_level_missing"] + s["nested_missing"] == s["missing_genre"]

    nodes = real_report["nodes"]
    assert all(n["json_path"] == "@graph[0]" for n in nodes if n["scope"] == "top")
    assert all(n["json_path"].endswith(".about") for n in nodes if n["scope"] == "nested")
    assert all(n["lang"] in LANGS for n in nodes)
    # 237-A: 기본 빌드 origin 은 config.json site_origin = https://tierq.pages.dev (220-A Cloudflare Pages 전환).
    # (스크립트의 DEFAULT_ORIGIN 은 178-A 당시 goldmir-95.github.io 로 남아 있으므로 기대값은 기본 빌드 실측 origin 으로 고정한다.)
    assert all(n["url"] and n["url"].startswith("https://tierq.pages.dev/") for n in nodes)
    assert all(n["name"] for n in nodes)

    top_games = {n["game"] for n in nodes if n["scope"] == "top"}
    assert top_games == {"ananta", "dednet", "gta-6", "palworld-mobile"}
    nested_games = {n["game"] for n in nodes if n["scope"] == "nested"}
    assert nested_games == {"ananta", "genshin", "gta-6", "lol", "maplestory", "silver-palace"}
    for lang in LANGS:
        assert sum(1 for n in nodes if n["scope"] == "top" and n["lang"] == lang) == 7
        assert sum(1 for n in nodes if n["scope"] == "nested" and n["lang"] == lang) == 27

    # 누락이 남아 있는 동안에는 그 게임들이 모두 매핑안(8종) 안에 있어야 한다
    if s["missing_genre"]:
        assert set(s["missing_games"]) <= set(_load_module().GENRE_PROPOSALS)
        assert set(s["missing_games"]) == {
            "ananta", "dednet", "genshin", "gta-6", "lol", "maplestory", "palworld-mobile", "silver-palace"}
        # by_game 합계 = 전체
        bg = real_report["by_game"]
        assert sum(g["total"] for g in bg.values()) == 102
        assert sum(g["missing"] for g in bg.values()) == s["missing_genre"]
        props = {p["slug"]: p for p in real_report["proposals"]}
        assert props["maplestory"]["status"] == "partial"
        assert props["maplestory"]["genre"]["zh-Hant"] is None
        for slug in ("ananta", "gta-6", "dednet", "palworld-mobile", "silver-palace", "genshin", "lol"):
            assert props[slug]["status"] == "verified"
            assert props[slug]["sources"]


def test_real_dist_cli_exit_code_matches_missing():
    if not DIST_READY:
        pytest.skip("dist not built/fresh — python3 scripts/build.py --clean 먼저 실행")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--dist", str(ROOT / "dist"), "--strict", "--json"],
                          capture_output=True, text=True, cwd=str(ROOT), timeout=120)
    data = json.loads(proc.stdout)
    assert proc.returncode in (0, 1)
    assert proc.returncode == (1 if data["summary"]["missing_genre"] else 0)
    assert data["summary"]["videogame_nodes_total"] == 102
    assert data["summary"]["top_level_nodes"] == 21


# --------------------------------------------------------------------------- #
# 5. 문서 정합성
# --------------------------------------------------------------------------- #
def test_doc_exists_and_has_required_sections():
    assert DOC.is_file(), f"missing {DOC}"
    text = DOC.read_text(encoding="utf-8")
    assert len(text) > 5000
    for heading in (
        "## 0. 핵심 요약",
        "## 1. 점검기",
        "## 2. 실측 — VideoGame JSON-LD 전수 목록과 누락",
        "## 3. 공식 출처 기반 genre 매핑안",
        "## 4. `scripts/build.py` 반영용 최소 diff 패치안",
        "## 5. 실버 팰리스 14일 stale 경계 수동 점검 체크리스트",
        "## 6. 검증 결과",
        "## 7. 변경 파일",
        "## 8. 부록 — VideoGame JSON-LD 전체 102개 노드 목록",
        "## 9. 출처",
    ):
        assert heading in text, heading
    assert "docs/178a-s5-genre-and-freshness.md" in text
    assert "scripts/check_s5_videogame_genre.py" in text
    assert "tests/178a/test_178a_s5_genre_and_freshness.py" in text
    assert "Draft PR" in text
    assert "build.py 미수정" in text or "수정하지 않은 파일" in text


def test_doc_matches_real_scan_counts_and_lists_all_nodes():
    if not DIST_READY:
        pytest.skip("dist not built/fresh — python3 scripts/build.py --clean 먼저 실행")
    text = DOC.read_text(encoding="utf-8")
    report = _load_module().build_report(ROOT / "dist")
    s = report["summary"]
    assert f"VideoGame JSON-LD 노드는 {s['videogame_nodes_total']}개" in text
    assert f"top-level(`@graph[0]`) {s['top_level_nodes']}개 + nested(`@graph[0].about`, 가이드 Article 안) {s['nested_nodes']}개" in text
    assert s["html_files_scanned"] == 162 and "HTML 162쪽" in text
    # 전체 102개 노드 파일 경로가 부록에 모두 있어야 한다
    for node in report["nodes"]:
        assert f"`{node['file']}`" in text, node["file"]
    assert text.count(" | 없음 |") == s["videogame_nodes_total"]
    # 게임별 매핑 slug 8종이 §3 표에 모두 있다
    for slug in ("ananta", "gta-6", "dednet", "palworld-mobile",
                 "silver-palace", "genshin", "lol", "maplestory"):
        assert f"`{slug}`" in text, slug
        assert slug in _load_module().GENRE_PROPOSALS


def test_doc_genre_mapping_matches_script_proposals():
    text = DOC.read_text(encoding="utf-8")
    mod = _load_module()
    for slug, entry in mod.GENRE_PROPOSALS.items():
        for lang in LANGS:
            value = entry["genre"][lang]
            if value:
                assert value in text, (slug, lang, value)
        for src in entry["sources"]:
            assert src["url"] in text, (slug, src["url"])
    assert "null" in text and "unverified" in text
    assert "| `maplestory` |" in text and "**null**" in text and "**partial**" in text
    assert "추측" in text and "0건" in text


def test_doc_patch_section_is_proposal_only_and_mentions_key_symbols():
    text = DOC.read_text(encoding="utf-8")
    sec4 = text.split("## 4.", 1)[1].split("## 5.", 1)[0]
    assert "```diff" in sec4
    assert "VIDEOGAME_GENRE = {" in sec4
    assert "def videogame_genre(" in sec4
    assert "article[\"about\"][\"genre\"]" in sec4
    assert "video_game[\"genre\"]" in sec4
    assert "game_jsonld" in sec4 and "guide_jsonld" in sec4
    assert "build.py 미수정" in sec4
    # build.py 를 실제로 수정했다는 서술은 없어야 한다
    assert "scripts/build.py 를 수정했다" not in text
    # 패치 사본 검증 수치
    assert "누락 0" in sec4 and "rc 0" in sec4


def test_doc_freshness_checklist_covers_boundary_and_verification():
    text = DOC.read_text(encoding="utf-8")
    sec5 = text.split("## 5.", 1)[1].split("## 6.", 1)[0]
    for needle in (
        "2026-12-15", "age_days", "12", "remaining_days", "2", "due_soon",
        "2026-12-29", "2026-12-30", "stale",
        "auto_refresh_stale_hubs.py", "--dry-run", "--as-of", "--json",
        "manual_hubs", "SH6", "SH7", "fresh", "refresh_needed",
        "data/game-data/silver-palace/meta.json", "data/patch-pipeline.json",
        "patch_pipeline_check.py", "scripts/build.py --clean", "check_build.py",
        "run_js_tests.py",
        "https://silverpalace.elementagames.com/ko-kr/news",
        "https://silverpalace.elementagames.com/ko-kr/roles",
    ):
        assert needle in sec5, needle
    # 체크박스 항목 8개 이상
    assert sec5.count("- [ ]") >= 8
    # 자동 동기화가 없다는 사실(SH7/manual)을 숨기지 않는다
    assert "자동으로 갱신되지 않는다" in sec5
    # PR #318 이 머지되기 전에는 source 에 없다는 주의
    assert "#318" in sec5
