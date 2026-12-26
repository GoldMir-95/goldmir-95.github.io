#!/usr/bin/env python3
"""134-A 회귀 테스트 — 3대 주력 허브 공통 메타 스키마·출처/날짜 형식·외부 링크 감사.

    python3 -m pytest tests/134a/test_134a_core_hubs_schema_and_links.py -v
    python3 tests/134a/test_134a_core_hubs_schema_and_links.py

검증 범위 (전부 오프라인 — 네트워크 요청 없음)
  1) data/schemas/core-hub-meta.schema.json 구조와 date·url 패턴
  2) 3대 허브 메타데이터를 표준 레코드(core-hub-meta v1.0)로 투영한 결과가 스키마를 통과
     (checked_at YYYY-MM-DD · patch_version · sources URL 형식 · 허브 3종 모두 존재)
  3) 각 허브 원본 데이터의 확인일·버전·출처 필드 형식 전수 검증(TFT · 실버 팰리스 · LoL)
  4) 감사 스크립트 scripts/audit_core_hub_links.py — URL 추출·중복 제거·드라이런·분류 로직
     (200 / redirect / Cloudflare 봇 차단 / S3 디렉터리 접두사 403 / 404 / 5xx / timeout / DNS / invalid)
  5) 커밋된 실측 스냅샷 reports/134a-core-hub-link-audit.json 구조 일관성
  6) docs/134a-core-hubs-schema-and-link-audit.md 필수 섹션·핵심 수치 존재
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_core_hub_links as ach  # noqa: E402
import patch_pipeline_check as ppc  # noqa: E402

SCHEMA_PATH = ROOT / "data" / "schemas" / "core-hub-meta.schema.json"
DOC_PATH = ROOT / "docs" / "134a-core-hubs-schema-and-link-audit.md"
SCRIPT_PATH = ROOT / "scripts" / "audit_core_hub_links.py"
REPORT_PATH = ROOT / "reports" / "134a-core-hub-link-audit.json"
TFT_META = ROOT / "data" / "tft" / "meta.json"
SP_DIR = ROOT / "data" / "game-data" / "silver-palace"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
LOL_GUIDE = ROOT / "data" / "guides" / "lol-aram-mayhem-augment-guide.json"
APPS = ROOT / "data" / "apps.json"
PATCH_PIPELINE = ROOT / "data" / "patch-pipeline.json"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(
    r'^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?'
    r'(?:\.[A-Za-z0-9-]+)+(?::[0-9]+)?(?:/[^\s"<>]*)?$'
)

_CACHE: dict = {}


def _json(path: Path):
    key = str(path)
    if key not in _CACHE:
        _CACHE[key] = json.loads(path.read_text(encoding="utf-8"))
    return _CACHE[key]


def _assert_date(text: object, where: str) -> None:
    assert isinstance(text, str) and DATE_RE.match(text), f"{where}: YYYY-MM-DD 아님({text!r})"
    # 패턴을 통과해도 2026-02-31 같은 없는 날짜는 거른다.
    y, m, d = (int(x) for x in text.split("-"))
    date(y, m, d)


def _walk_url_fields(obj, path: str = ""):
    """dict/list 안에서 URL 성격의 키(url · source · source_url · source_urls · *_base · icon_url)를 찾는다."""
    url_keys = {"url", "source", "source_url", "source_urls", "icon_url",
                "champion_base", "tft_champion_base", "tft_item_base"}
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k in url_keys:
                # 140-A: URL 성격 키라도 값이 http(s) 로 시작하는 문자열(또는 목록)이 아니면
                # 텍스트 라벨(예: audit.traits.source)이므로 URL 검사 대상에서 뺀다.
                vals = v if isinstance(v, list) else [v]
                if vals and all(isinstance(x, str) and x.startswith(("http://", "https://")) for x in vals):
                    yield p, v
            elif isinstance(v, (dict, list)):
                yield from _walk_url_fields(v, p)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, (dict, list)):
                yield from _walk_url_fields(item, f"{path}[{i}]")


def _assert_url_value(value, where: str) -> int:
    """URL 값(문자열 또는 문자열 목록)이 http(s) 절대 URL 인지 확인하고 개수를 돌려준다."""
    values = value if isinstance(value, list) else [value]
    count = 0
    for v in values:
        assert isinstance(v, str), f"{where}: URL 문자열이 아님({v!r})"
        assert URL_RE.match(v), f"{where}: URL 형식 위반({v!r})"
        parts = urlsplit(v)
        assert parts.scheme in ("http", "https") and parts.netloc, f"{where}: 스킴/호스트 없음({v!r})"
        count += 1
    return count


# --------------------------------------------------------------------------- #
# 1. 스키마 구조
# --------------------------------------------------------------------------- #
def test_schema_file_is_valid_json_schema_structure():
    schema = _json(SCHEMA_PATH)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["type"] == "object"
    for key in ("schema_version", "hub", "hub_path", "name", "patch_version", "checked_at", "sources"):
        assert key in schema["required"], f"필수 필드 {key} 누락"
        assert key in schema["properties"], f"properties.{key} 정의 누락"
    assert schema["properties"]["hub"]["enum"] == ["tft", "silver-palace", "lol"]
    assert schema["properties"]["schema_version"]["const"] == "1.0"
    assert schema["additionalProperties"] is False
    assert "$defs" in schema and {"date", "version", "url", "source"} <= set(schema["$defs"])
    assert schema["x-nexa"]["task"] == "134-A"
    assert schema["x-nexa"]["applies_to"] == ["tft", "silver-palace", "lol"]


@pytest.mark.parametrize("good", ["2026-12-26", "2026-12-15", "2026-01-01", "1999-12-31"])
def test_schema_date_pattern_accepts_calendar_dates(good):
    assert re.match(_json(SCHEMA_PATH)["$defs"]["date"]["pattern"], good)


@pytest.mark.parametrize("bad", ["2026-12-26T13:20:08+09:00", "26-12-26", "2026-1-5", "2026-13-01", "2026-12-32", "2026/12/26", ""])
def test_schema_date_pattern_rejects_non_date_strings(bad):
    assert not re.match(_json(SCHEMA_PATH)["$defs"]["date"]["pattern"], bad)


@pytest.mark.parametrize("good", [
    "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/Ashe.png",
    "https://op.gg/ko/tft/meta-trends/comps",
    "https://goldmir-95.github.io/silver-palace/#tab-cipher",
    "https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments",
])
def test_schema_url_pattern_accepts_absolute_urls(good):
    assert re.match(_json(SCHEMA_PATH)["$defs"]["url"]["pattern"], good)


@pytest.mark.parametrize("bad", ["/tft/", "op.gg/ko", "ftp://example.com/x", "https://", "https://a b.com/x", "", "//example.com/x"])
def test_schema_url_pattern_rejects_non_absolute_or_malformed(bad):
    assert not re.match(_json(SCHEMA_PATH)["$defs"]["url"]["pattern"], bad)


def test_schema_validator_used_by_repo_accepts_schema_itself():
    """스키마의 모든 키워드가 저장소 최소 검증기(ppc.validate_schema) 지원 범위 안인지 확인."""
    schema = _json(SCHEMA_PATH)
    assert ppc.validate_schema(ach.normalize_core_hub_meta(ROOT)["tft"], schema, schema) == []


# --------------------------------------------------------------------------- #
# 2. 3대 허브 표준 레코드(core-hub-meta v1.0)
# --------------------------------------------------------------------------- #
def test_normalized_core_hub_meta_records_pass_schema():
    records = ach.normalize_core_hub_meta(ROOT)
    assert set(records) == {"tft", "silver-palace", "lol"}
    schema = _json(SCHEMA_PATH)
    for hub, rec in records.items():
        errors = ppc.validate_schema(rec, schema, schema)
        assert errors == [], f"{hub}: {errors}"
        assert rec["schema_version"] == "1.0"
        assert rec["hub"] == hub
        assert rec["hub_path"] == f"/{hub}/"
        for lang in ("ko", "en"):
            assert rec["name"].get(lang), f"{hub}: name.{lang} 누락"


def test_normalized_records_dates_and_versions():
    records = ach.normalize_core_hub_meta(ROOT)
    for hub, rec in records.items():
        _assert_date(rec["checked_at"], f"{hub}.checked_at")
        if "patch_since" in rec:
            _assert_date(rec["patch_since"], f"{hub}.patch_since")
        if "updated_at" in rec:
            # ISO 8601 (KST 오프셋 포함) 또는 날짜만 — datetime 으로 파싱 가능해야 한다.
            datetime.fromisoformat(rec["updated_at"].replace("Z", "+00:00"))
        assert rec["patch_version"] and isinstance(rec["patch_version"], str)
        assert re.match(r"^\d+(?:\.\d+)+[a-z]?$", rec["patch_version"])


def test_normalized_records_sources_deduped_and_valid_urls():
    records = ach.normalize_core_hub_meta(ROOT)
    for hub, rec in records.items():
        sources = rec["sources"]
        assert len(sources) >= 1, f"{hub}: sources 비어 있음"
        urls = [s["url"] for s in sources]
        assert len(urls) == len(set(urls)), f"{hub}: sources URL 중복"
        for i, src in enumerate(sources):
            _assert_url_value(src["url"], f"{hub}.sources[{i}].url")
            if "checked_at" in src:
                _assert_date(src["checked_at"], f"{hub}.sources[{i}].checked_at")
            if "kind" in src:
                assert src["kind"] in _json(SCHEMA_PATH)["$defs"]["source"]["properties"]["kind"]["enum"]
    # 허브별 출처 최소 규모 — TFT(OP.GG·DDragon·패치노트), 실버(공식+위키+퍼즐+임무), LoL(3개 도감+패치노트)
    assert len(records["tft"]["sources"]) >= 4
    assert len(records["silver-palace"]["sources"]) >= 15
    assert len(records["lol"]["sources"]) >= 4


def test_normalized_meta_maps_actual_source_fields():
    """표준 레코드 값이 각 허브 원본의 대표 필드와 일치한다(값 복제 아님·투영임을 고정)."""
    records = ach.normalize_core_hub_meta(ROOT)
    tft = _json(TFT_META)
    assert records["tft"]["patch_version"] == tft["patch_version"]
    assert records["tft"]["checked_at"] == tft["meta_checked"]
    assert records["tft"]["updated_at"] == tft["updated_at"]
    assert tft["opgg"]["url"] in [s["url"] for s in records["tft"]["sources"]]

    sp_meta = _json(SP_DIR / "meta.json")
    assert records["silver-palace"]["patch_version"] == sp_meta["game_version"]
    assert records["silver-palace"]["checked_at"] == sp_meta["checked_at"]
    sp_urls = [s["url"] for s in records["silver-palace"]["sources"]]
    assert _json(SP_DIR / "characters.json")["source"] in sp_urls
    assert _json(SP_DIR / "bosses.json")["source"] in sp_urls
    for src in _json(SP_DIR / "puzzle-guides.json")["sources"]:
        assert src["url"] in sp_urls

    lol_data = ach._extract_json_block(LOL_HUB.read_text(encoding="utf-8"), "lol-data")
    assert records["lol"]["patch_version"] == lol_data["dataChecked"]["patch"]
    assert records["lol"]["checked_at"] == lol_data["dataChecked"]["date"]
    lol_urls = [s["url"] for s in records["lol"]["sources"]]
    for src in lol_data["dataChecked"]["sources"]:
        assert src["url"] in lol_urls
    for src in _json(LOL_GUIDE)["sources"]:
        assert src["url"] in lol_urls


def test_normalize_meta_cli_offline_ok():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--meta", "--json"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-500:]
    payload = json.loads(proc.stdout)
    assert payload["schema_errors"] == []
    assert set(payload["records"]) == {"tft", "silver-palace", "lol"}


# --------------------------------------------------------------------------- #
# 3. 원본 데이터 확인일 · 버전 · 출처 형식 전수
# --------------------------------------------------------------------------- #
def test_tft_meta_dates_and_version_format():
    meta = _json(TFT_META)
    for key in ("meta_checked", "patch_since", "meta_checked_before"):
        if key in meta:
            _assert_date(meta[key], f"tft.meta.{key}")
    datetime.fromisoformat(meta["updated_at"].replace("Z", "+00:00"))
    assert re.match(r"^\d+(?:\.\d+)+[a-z]?$", meta["patch_version"])
    assert meta["game"] == "tft"
    assert meta["schema_version"] == "1.0"
    # 덱별 guide_checked · stats_source.fetched_at 형식
    for deck in meta["decks"]:
        if "guide_checked" in deck:
            _assert_date(deck["guide_checked"], f"tft.decks[{deck['id']}].guide_checked")
        ss = deck.get("stats_source") or {}
        if "fetched_at" in ss:
            datetime.fromisoformat(ss["fetched_at"].replace("Z", "+00:00"))
    if "icon_urls" in meta.get("audit", {}):
        datetime.fromisoformat(meta["audit"]["icon_urls"]["checked_at"].replace("Z", "+00:00"))


def test_tft_meta_source_urls_are_valid():
    meta = _json(TFT_META)
    checked = 0
    checked += _assert_url_value(meta["opgg"]["url"], "tft.meta.opgg.url")
    for key, value in (meta.get("ddragon") or {}).items():
        checked += _assert_url_value(value, f"tft.meta.ddragon.{key}")
    for deck in meta["decks"]:
        ss = deck.get("stats_source") or {}
        if ss.get("url"):
            checked += _assert_url_value(ss["url"], f"tft.decks[{deck['id']}].stats_source.url")
    checked += sum(1 for p, v in _walk_url_fields(meta, "tft") if _assert_url_value(v, f"tft.{p}"))
    assert checked > 0
    # 허브 HTML·소스 스냅샷도 같은 URL 규칙을 따른다
    pp = _json(PATCH_PIPELINE)["games"]["tft"]
    _assert_url_value(pp["source_url"], "patch-pipeline.games.tft.source_url")


def test_silver_palace_dates_and_sources_format():
    meta = _json(SP_DIR / "meta.json")
    _assert_date(meta["checked_at"], "sp.meta.checked_at")
    assert re.match(r"^\d+(?:\.\d+)+$", meta["game_version"])
    for name in ("characters.json", "bosses.json"):
        data = _json(SP_DIR / name)
        _assert_date(data["checked_at"], f"sp.{name}.checked_at")
        _assert_url_value(data["source"], f"sp.{name}.source")
    attributes = _json(SP_DIR / "attributes.json")
    _assert_url_value(attributes["source"], "sp.attributes.source")

    missions = _json(SP_DIR / "missions.json")
    _assert_date(missions["verified_at"], "sp.missions.verified_at")
    assert missions["rows"], "missions rows 비어 있음"
    for i, row in enumerate(missions["rows"]):
        _assert_date(row["verified_at"], f"sp.missions.rows[{i}].verified_at")
        _assert_url_value(row["source_url"], f"sp.missions.rows[{i}].source_url")

    puzzle = _json(SP_DIR / "puzzle-guides.json")
    for key in ("updated_at", "verified_at"):
        _assert_date(puzzle[key], f"sp.puzzle-guides.{key}")
    assert puzzle["sources"], "puzzle-guides sources 비어 있음"
    for i, src in enumerate(puzzle["sources"]):
        _assert_url_value(src["url"], f"sp.puzzle-guides.sources[{i}].url")
        _assert_date(src["checked_at"], f"sp.puzzle-guides.sources[{i}].checked_at")
    for i, guide in enumerate(puzzle["guides"]):
        for j, url in enumerate(guide.get("source_urls") or []):
            _assert_url_value(url, f"sp.puzzle-guides.guides[{i}].source_urls[{j}]")


def test_lol_dates_patch_and_source_urls_format():
    hub_html = LOL_HUB.read_text(encoding="utf-8")
    data = ach._extract_json_block(hub_html, "lol-data")
    checked = data["dataChecked"]
    _assert_date(checked["date"], "lol.dataChecked.date")
    assert re.match(r"^\d+(?:\.\d+)+$", checked["patch"])
    assert checked["sources"], "lol dataChecked.sources 비어 있음"
    for i, src in enumerate(checked["sources"]):
        _assert_url_value(src["url"], f"lol.dataChecked.sources[{i}].url")
        assert src.get("name"), f"lol.dataChecked.sources[{i}].name 누락"
    _assert_url_value(data["cdn"], "lol.data.cdn")

    guide = _json(LOL_GUIDE)
    for key in ("published_at", "updated_at"):
        _assert_date(guide[key], f"lol.guide.{key}")
    for i, src in enumerate(guide["sources"]):
        _assert_url_value(src["url"], f"lol.guide.sources[{i}].url")
        _assert_date(src["verified_at"], f"lol.guide.sources[{i}].verified_at")

    pp = _json(PATCH_PIPELINE)["games"]["lol"]
    _assert_url_value(pp["source_url"], "patch-pipeline.games.lol.source_url")


def test_hub_metadata_cross_reference_dates_exist_for_apps_and_pipeline():
    apps = _json(APPS)["apps"]
    for hub in ("tft", "silver-palace", "lol"):
        _assert_date(apps[hub]["updated"], f"apps.{hub}.updated")
    pipeline = _json(PATCH_PIPELINE)["games"]
    # 140-A D-9: TFT·LoL·실버 팰리스 모두 패치 파이프라인 레지스트리에 있고 날짜 형식이 맞다.
    for key in ("tft", "lol", "silver-palace"):
        _assert_date(pipeline[key]["checked_at"], f"patch-pipeline.games.{key}.checked_at")
    assert pipeline["silver-palace"]["version"] == "1.0"
    assert pipeline["silver-palace"]["checked_at"] == _json(SP_DIR / "meta.json")["checked_at"]


# --------------------------------------------------------------------------- #
# 4. 감사 스크립트 — 추출 · 드라이런 · 분류 로직
# --------------------------------------------------------------------------- #
def test_extract_urls_strips_tail_and_skips_templates():
    text = (
        'see "https://example.com/a/b?x=1". and https://example.com/a/b?x=1, '
        "then https://example.org/c); {{BASE}}/x https://example.net/d "
        'and "https://example.net/e"'
    )
    urls = ach.extract_urls_from_text(text)
    assert urls == [
        "https://example.com/a/b?x=1",
        "https://example.com/a/b?x=1",
        "https://example.org/c",
        "https://example.net/d",
        "https://example.net/e",
    ]


def test_collect_urls_dedupes_and_records_provenance():
    collected = ach.collect_urls(ROOT)
    assert collected["total_unique"] == len(collected["urls"])
    assert collected["total_unique"] > 100
    urls = [row["url"] for row in collected["urls"]]
    assert urls == sorted(urls)
    assert len(urls) == len(set(urls))
    for row in collected["urls"]:
        assert row["hubs"] and row["files"]
        assert all(h in ach.HUB_ORDER for h in row["hubs"])
        assert URL_RE.match(row["url"])
    for hub in ach.HUB_ORDER:
        assert len(collected["by_hub"][hub]) >= 50
        assert collected["files"][hub], f"{hub}: 매니페스트 파일 없음"
        # 허브별 목록의 URL 은 각각 전체 목록의 hubs 에 그 허브를 포함해야 한다.
        hub_set = set(collected["by_hub"][hub])
        assert hub_set <= set(urls)
    assert collected["files"]["tft"] and any(f.endswith("data/tft/meta.json") for f in collected["files"]["tft"])
    assert any(f.endswith("silver-palace/puzzle-guides.json") for f in collected["files"]["silver-palace"])
    assert collected["files"]["lol"] == [
        "site/extra/lol/index.html",
        "data/guides/lol-aram-mayhem-augment-guide.json",
    ]


def test_collect_urls_hub_filter():
    only_tft = ach.collect_urls(ROOT, hubs=("tft",))
    assert only_tft["total_unique"] == len(only_tft["by_hub"]["tft"])
    assert set(only_tft["by_hub"]) == {"tft"}
    assert all(row["hubs"] == ["tft"] for row in only_tft["urls"])


def test_cli_dry_run_json_offline():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--dry-run", "--json"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-500:]
    payload = json.loads(proc.stdout)
    assert payload["mode"] == "dry-run"
    assert payload["task"] == "134-A"
    collected = ach.collect_urls(ROOT)
    assert payload["total_unique"] == collected["total_unique"] == len(payload["urls"])
    assert payload["by_hub"] == {h: len(collected["by_hub"][h]) for h in ach.HUB_ORDER}
    assert "generated_at" not in payload  # 드라이런은 실측(네트워크) 결과가 아니다


def test_cli_dry_run_text_has_counts():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--dry-run"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )
    assert proc.returncode == 0
    assert "dry-run" in proc.stdout
    assert "중복 제거 후 전체 고유 URL" in proc.stdout
    assert "tft" in proc.stdout and "silver-palace" in proc.stdout and "lol" in proc.stdout


def _probe(url="https://example.com/", **overrides) -> dict:
    probe = {
        "url": url,
        "status": 200,
        "final_url": url,
        "redirect_chain": [],
        "headers": {},
        "body_snippet": "",
        "error": None,
        "error_detail": None,
    }
    probe.update(overrides)
    return probe


@pytest.mark.parametrize(
    "probe_overrides, expected",
    [
        ({"status": 200}, ("ok", "http_2xx")),
        ({"status": 204}, ("ok", "http_2xx")),
        ({"status": 200, "redirect_chain": [{"status": 301, "to": "https://example.com/final"}]}, ("redirect", "redirect_ok")),
        ({"status": 302}, ("redirect", "redirect_unresolved_302")),
        ({"status": 404}, ("broken", "http_404")),
        ({"status": 410}, ("broken", "http_410")),
        ({"status": 400}, ("broken", "http_400")),
        ({"status": 500}, ("server_error", "http_500")),
        ({"status": 503}, ("server_error", "http_503")),
        ({"status": None, "error": "timeout"}, ("timeout", "request_timeout")),
        ({"status": None, "error": "dns_error"}, ("broken", "dns_error")),
        ({"status": None, "error": "connection_error"}, ("broken", "connection_error")),
        ({"status": None, "error": "ssl_error"}, ("broken", "ssl_error")),
        ({"status": None, "error": "invalid_url"}, ("invalid_url", "malformed_url")),
        (
            {"status": 403, "headers": {"server": "cloudflare", "cf-mitigated": "challenge"},
             "body_snippet": "<title>Just a moment...</title>"},
            ("bot_blocked", "cloudflare_challenge"),
        ),
        (
            {"status": 403, "headers": {"server": "cloudflare"}, "body_snippet": "Please wait"},
            ("bot_blocked", "cloudflare_challenge"),
        ),
        (
            {"status": 403, "headers": {"server": "AmazonS3"}, "body_snippet": "<Error><Code>AccessDenied</Code></Error>"},
            ("prefix_dir_denied", "s3_directory_listing_denied"),
        ),
        ({"status": 403, "headers": {"server": "nginx"}, "body_snippet": "Forbidden"}, ("bot_blocked", "access_or_bot_blocked")),
        ({"status": 429}, ("bot_blocked", "rate_limited")),
        ({"status": 401}, ("bot_blocked", "access_or_bot_blocked")),
    ],
)
def test_classify_probe_categories(probe_overrides, expected):
    probe = _probe(**probe_overrides)
    assert ach.classify_probe(probe) == expected


def test_classify_probe_cloudflare_challenge_from_body_only():
    probe = _probe(status=403, headers={"server": "cloudflare"}, body_snippet="... challenges.cloudflare.com ...")
    assert ach.classify_probe(probe) == ("bot_blocked", "cloudflare_challenge")


def test_probe_evidence_summarizes_headers_and_body():
    probe = _probe(status=403, headers={"server": "cloudflare", "cf-mitigated": "challenge", "content-type": "text/html"},
                   body_snippet="<title>Just a moment...</title>")
    ev = ach.probe_evidence(probe)
    assert ev["server"] == "cloudflare"
    assert ev["cf_mitigated"] == "challenge"
    assert "Just a moment" in ev["body_head"]
    assert ach.probe_evidence(_probe()) is None


def test_category_labels_and_fail_categories_consistent():
    assert set(ach.CATEGORY_LABELS) == {
        "ok", "redirect", "bot_blocked", "prefix_dir_denied",
        "broken", "server_error", "timeout", "invalid_url",
    }
    assert set(ach.FAIL_CATEGORIES) <= set(ach.CATEGORY_LABELS)
    assert "ok" not in ach.FAIL_CATEGORIES and "bot_blocked" not in ach.FAIL_CATEGORIES
    assert "prefix_dir_denied" not in ach.FAIL_CATEGORIES


def test_manifest_files_all_exist_and_avoid_conflicting_paths():
    """매니페스트에 PR #248/#249/133-C 의 수정 대상 파일을 '쓰기 대상'으로 두지 않는다(읽기만)."""
    for hub in ach.HUB_ORDER:
        for rel in ach._expand_manifest_files(ROOT, hub):
            assert (ROOT / rel).is_file(), f"매니페스트 파일 없음: {rel}"
    # 감사 스크립트는 읽기만 하고 쓰기는 reports/134a-... 한 곳뿐이다.
    src = SCRIPT_PATH.read_text(encoding="utf-8")
    assert "REPORT_REL" in src and "134a-core-hub-link-audit.json" in src
    assert "write_text" in src  # 리포트 저장만 수행
    assert 'site/extra/tft/index.html' in src  # 읽기 매니페스트 포함(수정 아님)


# --------------------------------------------------------------------------- #
# 5. 커밋된 실측 스냅샷 구조
# --------------------------------------------------------------------------- #
def test_committed_link_audit_report_is_consistent():
    assert REPORT_PATH.is_file(), "실측 스냅샷 reports/134a-core-hub-link-audit.json 없음"
    report = _json(REPORT_PATH)
    assert report["task"] == "134-A"
    assert report["schema_version"] == "1.0"
    summary = report["summary"]
    cats = {k: summary[k] for k in ach.CATEGORY_LABELS}
    assert sum(cats.values()) == summary["total_unique_urls"] == len(report["results"])
    for k in ach.FAIL_CATEGORIES:
        assert summary[k] >= 0
    assert summary["broken_total"] == sum(summary[k] for k in ach.FAIL_CATEGORIES)
    assert len(report["broken"]) == summary["broken_total"]
    assert len(report["non_ok"]) == summary["total_unique_urls"] - summary["ok"]
    for hub in ach.HUB_ORDER:
        hs = report["by_hub"][hub]
        assert sum(hs[k] for k in ach.CATEGORY_LABELS) == hs["unique_urls"]
        assert hs["unique_urls"] >= 50
    # 비-200 은 전부 사유· 허브·근거를 남긴다.
    for row in report["non_ok"]:
        assert row["category"] != "ok"
        assert row["reason"]
        assert row["hubs"]
    for row in report["results"]:
        assert row["category"] in ach.CATEGORY_LABELS
        if row["category"] == "ok":
            assert row["status"] == 200
    # 이번 실측의 핵심 결론: 진짜 깨진 링크 0건
    assert summary["broken"] == 0
    assert summary["server_error"] == 0
    assert summary["timeout"] == 0
    assert summary["invalid_url"] == 0
    assert summary["bot_blocked"] >= 1 and summary["prefix_dir_denied"] >= 1


# --------------------------------------------------------------------------- #
# 6. 문서
# --------------------------------------------------------------------------- #
def test_doc_has_required_sections_and_facts():
    assert DOC_PATH.is_file()
    text = DOC_PATH.read_text(encoding="utf-8")
    for needle in [
        "134-A",
        "data/schemas/core-hub-meta.schema.json",
        "scripts/audit_core_hub_links.py",
        "tests/134a/test_134a_core_hubs_schema_and_links.py",
        "reports/134a-core-hub-link-audit.json",
        "## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.",
        "checked_at", "patch_version", "sources",
        "meta_checked", "dataChecked.date", "verified_at", "game_version",
        "PR #248", "PR #249",
    ]:
        assert needle in text, f"문서에 '{needle}' 누락"
    # 실측 핵심 수치
    for needle in ["450", "436", "bot_blocked", "prefix_dir_denied", "깨진 링크 0"]:
        assert needle in text, f"문서에 실측 수치/용어 '{needle}' 누락"
    # 불일치 항목(표기 형식·누락 출처·날짜 차이)이 명시돼야 한다.
    for needle in ["표기 형식", "누락", "날짜 차이"]:
        assert needle in text
