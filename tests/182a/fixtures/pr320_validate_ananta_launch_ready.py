#!/usr/bin/env python3
"""176-A — ANANTA 정식 출시 대비 원샷 검증기 (`--json`, `--strict`).

    python3 scripts/validate_ananta_launch_ready.py
    python3 scripts/validate_ananta_launch_ready.py --json
    python3 scripts/validate_ananta_launch_ready.py --strict     # PENDING/UNVERIFIED 도 exit 1

무엇을 한 번에 검증하나 (읽기 전용 · 네트워크 0)
  1. `ananta_missions` 10열 시트 시드/계약 — 실제로 저장소에 있는 파일만 기준으로 대조
       · data/schemas/ananta-missions.schema.json  x-nexa-columns(10열 + ANANTA 확장 8열 = 18열)
       · scripts/validate_missions_sheet.py SHEET_COLUMNS(공통 10열 · 115-A)
       · scripts/validate_ananta_missions_sheet.py 상수 · data/schemas/ananta-missions.sample.json
       · packages/nexa-next-migration/src/sheets/columns.ts · nextjs-app/src/lib/sheets.ts
       · 실제 `ananta_missions` 시트 시드/응답 파일 · 연결 환경변수(이름만) → 없으면 PENDING (합성 샘플만)
  2. `hub.ananta.*` 3언어 i18n — data/i18n.json 의 hub.ananta.card·desc + ANANTA 관련 키 전부,
     data/games/ananta/i18n.json 전 키의 ko/en/zh-Hant 비어 있지 않음
  3. `/ananta/` SEO·크롬 계약 — scripts/build.py `extra_app_contract_missing("ananta")` 그대로 +
     site/extra/ananta/index.html 직접 검사 + data/apps.json pending_apps.ananta + registry/game_meta 정합.
     계약 미충족은 실패가 아니라 **PENDING**(미병합 PR #295·#299 대기)으로 구분합니다.
  4. `draft`→`published` 전환 시 사이트맵 반영 — 실제 build.Site.build_sitemap() 을 임시 dist 에 실행:
       · 현재(예약·미편입) → sitemap 에 /ananta/ 없음
       · 계약을 모두 채운 임시 페이지 + #tab- 앵커 → build.register_ready_extra_apps() 가 편입 →
         sitemap 에 <loc>{origin}/ananta/</loc> + hreflang ko/x-default + lastmod
       · data/tool-pages.json 도구 status draft → sitemap 제외, published → 포함 (실측)
  5. 미존재/미병합 항목은 정직하게 PENDING/UNVERIFIED 로 요약 (추측 수치·통과 날조 0건).

종료 코드
  0 = FAIL 없음 (PENDING/UNVERIFIED 는 출시 전 정상 상태로 보고)
  1 = FAIL 1건 이상 · 또는 --strict 에서 PASS 가 아닌 항목(PENDING/UNVERIFIED/FAIL) 존재

이 스크립트는 저장소 파일을 고치지 않습니다(임시 디렉터리·메모리 패치만 사용, 끝나면 원복).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

PASS = "PASS"
PENDING = "PENDING"
UNVERIFIED = "UNVERIFIED"
FAIL = "FAIL"
STATUSES = (PASS, PENDING, UNVERIFIED, FAIL)

SCHEMA = "nexa.ananta-launch-ready.v1"
TASK = "176-A"

BASE_10_EXPECTED = (
    "status", "slug", "title", "aliases", "next_action",
    "location_or_requirement", "steps", "game_version", "verified_at", "source_url",
)
ANANTA_EXTENSION_EXPECTED = (
    "category", "region", "district", "chapter", "open_world_elements",
    "official_source_url", "tip", "likes",
)
SHEET_ORDER_EXPECTED = BASE_10_EXPECTED + ANANTA_EXTENSION_EXPECTED
LIST_SEPARATORS_EXPECTED = {"aliases": "|", "steps": "\n", "open_world_elements": "|"}
REQUIRED_EXPECTED = (
    "status", "slug", "title", "next_action", "location_or_requirement",
    "steps", "game_version", "verified_at", "category", "region",
)
LANGS = ("ko", "en", "zh-Hant")

# 147-A 예약 허브 계약이 요구하는 ANANTA 관련 i18n 키 (data/i18n.json)
HUB_ANANTA_KEYS = ("hub.ananta.card", "hub.ananta.desc")
RELATED_ANANTA_KEYS = (
    "nav.ananta", "nav.short.ananta", "hub.pop.feat.ananta",
    "hub.tool.ananta-calc.tag", "hub.tool.ananta-calc.title",
    "hub.tool.ananta-calc.desc", "hub.tool.ananta-calc.short",
    "hub.tool.ananta-map.tag", "hub.tool.ananta-map.title",
    "hub.tool.ananta-map.desc", "hub.tool.ananta-map.short",
    "hub.tool.ananta-chars.tag", "hub.tool.ananta-chars.title",
    "hub.tool.ananta-chars.desc", "hub.tool.ananta-chars.short",
)

# 미병합 PR 참조 — 저장소 증거에서 확인되는 선행 작업 (외부 API 조회 없음)
PENDING_PR_NOTES = {
    "PR #295": "site/extra/ananta/index.html ANANTA SEO·크롬 계약 보강 (158~159-B)",
    "PR #299": "data/apps.json pending_apps.ananta.tools[0].href → #tab-calc (162-A 마무리)",
    "PR #305": "166-A 전역 3언어 i18n 패리티 감사(scripts/audit_i18n_parity.py)",
}

SHEET_SEED_CANDIDATES = (
    "data/game-data/ananta/missions.json",
    "data/game-data/ananta/ananta_missions.json",
    "data/schemas/ananta-missions.seed.json",
    "data/schemas/ananta_missions.seed.json",
    "data/drafts/ananta-missions.sheet.json",
)
SHEET_ENV_NAMES = (
    "NEXA_ANANTA_SHEET_ID",
    "GOOGLE_SERVICE_ACCOUNT_EMAIL",
    "GOOGLE_PRIVATE_KEY",
)

# 147-A 완성 계약 페이지 최소 픽스처 (시뮬레이션 전용 — 저장소 파일이 아님)
_COMPLETE_HUB_HTML = (
    '<!doctype html><html lang="ko" data-theme="light" data-nxs-game="ananta"><head>'
    '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>ANANTA(무한대) 허브 | NEXA</title>'
    '<meta name="description" content="ANANTA(무한대) 계산기·지도·캐릭터 허브.">'
    '<meta name="google-adsense-account" content="ca-pub-5619557886268899">'
    '<link rel="canonical" href="{{ORIGIN}}{{BASE}}/ananta/">'
    '<link rel="alternate" hreflang="ko" href="{{ORIGIN}}{{BASE}}/ananta/">'
    '<link rel="alternate" hreflang="x-default" href="{{ORIGIN}}{{BASE}}/ananta/">'
    '<meta property="og:title" content="ANANTA(무한대) 허브 | NEXA">'
    '<meta property="og:image" content="{{ORIGIN}}{{BASE}}/assets/img/og/og-default.png">'
    '<meta property="og:image:alt" content="NEXA ANANTA 허브">'
    '<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebApplication",'
    '"name":"NEXA ANANTA(무한대) 허브","url":"{{ORIGIN}}{{BASE}}/ananta/","dateModified":"2026-12-26"}</script>'
    '</head><body><header class="nx-top">{{NAV}}<button data-nx-nav-toggle>메뉴</button></header>'
    '<main><a href="{{BASE}}/">NEXA 홈</a>'
    '<a id="tab-calc" href="#tab-calc">계산기</a>'
    '<a id="tab-map" href="#tab-map">지도</a>'
    '<a id="tab-chars" href="#tab-chars">캐릭터</a></main></body></html>'
)


def _check(cid: str, title: str, status: str, details=None, evidence=None) -> dict:
    assert status in STATUSES, status
    return {
        "id": cid,
        "title": title,
        "status": status,
        "details": list(details or []),
        "evidence": list(evidence or []),
    }


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _ts_string_array(text: str, name: str, _seen=None) -> list[str] | None:
    """`export const NAME = [ ... ]` 에서 문자열 리터럴과 `...다른배열` 스프레드를 순서대로 푼다."""
    m = re.search(r"export\s+const\s+" + re.escape(name) + r"\s*=\s*\[(.*?)\]", text, re.S)
    if not m:
        return None
    seen = set(_seen or ())
    if name in seen:
        return None
    seen.add(name)
    out: list[str] = []
    body = m.group(1)
    for tok in re.finditer(r'\.\.\.([A-Za-z_][A-Za-z0-9_]*)|["\']([^"\']+)["\']', body):
        if tok.group(1):
            sub = _ts_string_array(text, tok.group(1), seen)
            if sub is None:
                return None
            out.extend(sub)
        else:
            out.append(tok.group(2))
    return out


def _ts_object_string_map(text: str, name: str) -> dict[str, str] | None:
    m = re.search(r"export\s+const\s+" + re.escape(name) + r"\s*=\s*\{(.*?)\}", text, re.S)
    if not m:
        return None
    return dict(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*:\s*\"((?:[^\"\\]|\\.)*)\"", m.group(1)))


def _unescape_js(s: str) -> str:
    return s.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\\\", "\\")


# --------------------------------------------------------------------------- 1. ananta_missions 계약
def check_missions_contract(root: Path) -> list[dict]:
    checks: list[dict] = []
    schema_path = root / "data" / "schemas" / "ananta-missions.schema.json"
    if not schema_path.is_file():
        return [_check("ananta_missions.schema_contract", "ananta_missions 10열 시트 스키마 계약",
                       FAIL, [f"스키마 파일 없음: data/schemas/ananta-missions.schema.json"])]
    schema = _load_json(schema_path)
    problems: list[str] = []
    cols = schema.get("x-nexa-columns") or {}
    base_10 = tuple(cols.get("base_10") or [])
    ext = tuple(cols.get("ananta_extension") or [])
    sheet_order = tuple(cols.get("sheet_order") or [])
    if base_10 != BASE_10_EXPECTED:
        problems.append(f"base_10 이 공통 10열과 다릅니다: {list(base_10)}")
    if ext != ANANTA_EXTENSION_EXPECTED:
        problems.append(f"ananta_extension 이 8열과 다릅니다: {list(ext)}")
    if sheet_order != SHEET_ORDER_EXPECTED:
        problems.append(f"sheet_order 가 base_10+extension(18열)과 다릅니다: {list(sheet_order)}")
    if len(set(sheet_order)) != len(sheet_order):
        problems.append("sheet_order 에 중복 열이 있습니다")
    # 공통 10열은 115-A 실버 팰리스 표준과 같은 이름·같은 순서
    try:
        import validate_missions_sheet as vms
        if tuple(vms.SHEET_COLUMNS) != base_10:
            problems.append(
                f"validate_missions_sheet.SHEET_COLUMNS(115-A 10열)와 어긋납니다: {list(vms.SHEET_COLUMNS)}")
        list_cols = {k: str(v.get("separator")) for k, v in (schema.get("x-nexa-list-columns") or {}).items()}
        if list_cols != LIST_SEPARATORS_EXPECTED:
            problems.append(f"목록 열 구분자가 115-A 규칙과 다릅니다: {list_cols}")
        if dict(vms.LIST_COLUMNS) != {k: v for k, v in LIST_SEPARATORS_EXPECTED.items() if k in vms.LIST_COLUMNS}:
            problems.append(f"validate_missions_sheet.LIST_COLUMNS 와 다릅니다: {dict(vms.LIST_COLUMNS)}")
    except Exception as exc:  # pragma: no cover - import 방어
        problems.append(f"validate_missions_sheet import 실패: {exc}")
    if tuple(schema.get("x-nexa-required-columns") or []) != REQUIRED_EXPECTED:
        problems.append(f"x-nexa-required-columns 가 기대(10필수열)와 다릅니다: {schema.get('x-nexa-required-columns')}")
    wired = (schema.get("x-nexa") or {}).get("wired_into_build")
    if wired is not False:
        problems.append(f"x-nexa.wired_into_build 는 false(사이트 빌드 미연결 초안)여야 합니다: {wired!r}")

    # Python 검증기 상수 (스키마에서 읽어온 값과 동일해야 함)
    try:
        import validate_ananta_missions_sheet as vam
        if tuple(vam.BASE_COLUMNS) != base_10:
            problems.append("validate_ananta_missions_sheet.BASE_COLUMNS 가 스키마 base_10 과 다릅니다")
        if tuple(vam.EXTRA_COLUMNS) != ext:
            problems.append("validate_ananta_missions_sheet.EXTRA_COLUMNS 가 스키마 extension 과 다릅니다")
        if tuple(vam.ALL_COLUMNS) != sheet_order:
            problems.append("validate_ananta_missions_sheet.ALL_COLUMNS 가 sheet_order 와 다릅니다")
        if dict(vam.LIST_COLUMNS) != LIST_SEPARATORS_EXPECTED:
            problems.append(f"validate_ananta_missions_sheet.LIST_COLUMNS 가 다릅니다: {dict(vam.LIST_COLUMNS)}")
        if tuple(vam.REQUIRED_COLUMNS) != REQUIRED_EXPECTED:
            problems.append("validate_ananta_missions_sheet.REQUIRED_COLUMNS 가 기대와 다릅니다")
    except Exception as exc:  # pragma: no cover
        problems.append(f"validate_ananta_missions_sheet import 실패: {exc}")

    # TypeScript 계약 (141-A 이관 패키지 · nextjs-app)
    ts_files = (
        root / "packages" / "nexa-next-migration" / "src" / "sheets" / "columns.ts",
        root / "nextjs-app" / "src" / "lib" / "sheets.ts",
    )
    ts_checked = 0
    for ts in ts_files:
        if not ts.is_file():
            problems.append(f"TS 열 계약 파일 없음: {_rel(ts, root)}")
            continue
        ts_checked += 1
        text = ts.read_text(encoding="utf-8")
        for name, expected in (("BASE_SHEET_COLUMNS", BASE_10_EXPECTED),
                               ("ANANTA_EXTRA_COLUMNS", ANANTA_EXTENSION_EXPECTED),
                               ("ANANTA_SHEET_COLUMNS", SHEET_ORDER_EXPECTED),
                               ("ANANTA_REQUIRED_COLUMNS", REQUIRED_EXPECTED)):
            got = _ts_string_array(text, name)
            if got is None:
                problems.append(f"{_rel(ts, root)}: {name} 를 찾지 못했습니다")
            elif tuple(got) != expected:
                problems.append(f"{_rel(ts, root)}: {name} 불일치 {got}")
        list_map = _ts_object_string_map(text, "LIST_COLUMNS")
        if list_map is None:
            problems.append(f"{_rel(ts, root)}: LIST_COLUMNS 를 찾지 못했습니다")
        else:
            norm = {k: _unescape_js(v) for k, v in list_map.items()}
            if norm != LIST_SEPARATORS_EXPECTED:
                problems.append(f"{_rel(ts, root)}: LIST_COLUMNS 불일치 {norm}")

    checks.append(_check(
        "ananta_missions.schema_contract",
        "ananta_missions 10열 시트 스키마 계약 (schema · Python 검증기 · TS 열 계약)",
        FAIL if problems else PASS,
        problems or [
            f"공통 10열: {', '.join(base_10)}",
            f"ANANTA 확장 8열: {', '.join(ext)}",
            f"시트 순서 18열 · 목록 구분자 aliases/steps/open_world_elements = | / \\n / |",
            f"TS 열 계약 {ts_checked}파일 대조 일치 · x-nexa.wired_into_build=false(초안)",
        ],
        ["data/schemas/ananta-missions.schema.json",
         "scripts/validate_missions_sheet.py",
         "scripts/validate_ananta_missions_sheet.py",
         "packages/nexa-next-migration/src/sheets/columns.ts?ref=source",
         "nextjs-app/src/lib/sheets.ts"],
    ))

    # 샘플(합성) 시드로 검증기 동작 확인
    sample_path = root / "data" / "schemas" / "ananta-missions.sample.json"
    if not sample_path.is_file():
        checks.append(_check("ananta_missions.sample_contract", "ananta_missions 합성 샘플 계약 검증",
                             FAIL, ["샘플 파일 없음: data/schemas/ananta-missions.sample.json"]))
    else:
        try:
            import validate_ananta_missions_sheet as vam
            sheet = _load_json(sample_path)
            summary = vam.summarize(sheet)
            sprob = list(summary.get("problems") or [])
            if not summary.get("roundtrip_lossless"):
                sprob.append("18필드 ↔ 18열 왕복 변환이 손실 없음이 아닙니다")
            rows = sheet.get("rows") or []
            pub = vam.published_rows(rows)
            if any(r.get("status") != "published" for r in pub):
                sprob.append("published_rows() 에 draft 행이 섞였습니다")
            if len(pub) + len(vam.draft_rows(rows)) != len(rows):
                sprob.append("published + draft 행 수가 전체와 다릅니다")
            if summary.get("rows_with_all_base_10", 0) > summary.get("rows", 0):
                sprob.append("10열 충족 행 수가 전체보다 많습니다")
            # 10열 의무인 8필수열 + category·region 은 모든 행에 있어야 한다
            for i, r in enumerate(rows):
                if not isinstance(r, dict):
                    sprob.append(f"rows[{i}] 가 객체가 아닙니다")
                    continue
                missing_req = [c for c in REQUIRED_EXPECTED if c not in r or r.get(c) in (None, "")]
                if missing_req:
                    sprob.append(f"rows[{i}] 필수 열 누락: {missing_req}")
            if any(str(r.get("status")) == "published" and not r.get("official_source_url") for r in rows):
                sprob.append("published 행에 official_source_url 이 없습니다")
            opt_missing = [i for i, r in enumerate(rows) if "source_url" not in r]
            checks.append(_check(
                "ananta_missions.sample_contract",
                "ananta_missions 합성 샘플 계약 검증 (18열 왕복 · published 필터)",
                FAIL if sprob else PASS,
                sprob or [
                    f"샘플 행 {summary['rows']}개(published {summary['published']} · draft {summary['draft']})",
                    "10열 충족 %d/%d · 18필드 충족 %d/%d · 왕복 변환 손실 없음"
                    % (summary["rows_with_all_base_10"], summary["rows"],
                       summary["rows_with_all_18_fields"], summary["rows"]),
                    f"선택 열(source_url) 생략 행: {len(opt_missing)}개 — 계약상 선택 열은 없어도 통과(115-A)",
                    "합성 샘플입니다(실제 게임 임무 수치 아님 · status=draft)",
                ],
                ["data/schemas/ananta-missions.sample.json",
                 "scripts/validate_ananta_missions_sheet.py"],
            ))
        except Exception as exc:
            checks.append(_check("ananta_missions.sample_contract", "ananta_missions 합성 샘플 계약 검증",
                                 FAIL, [f"샘플 검증 실패: {exc}"]))

    # 실제 시트 시드/응답 파일 — 있으면 검증, 없으면 정직하게 PENDING
    found = [root / p for p in SHEET_SEED_CANDIDATES if (root / p).is_file()]
    extra_hits: list[Path] = []
    for base in (root / "data", root / "docs"):
        if base.is_dir():
            for cand in base.rglob("*ananta*mission*"):
                if cand.is_file() and cand.name not in ("ananta-missions.schema.json", "ananta-missions.sample.json"):
                    if cand.suffix in (".json", ".tsv", ".csv"):
                        extra_hits.append(cand)
    seed_files = sorted(set(found + extra_hits))
    env_present = {name: bool(os.environ.get(name)) for name in SHEET_ENV_NAMES}
    if not seed_files:
        checks.append(_check(
            "ananta_missions.real_seed",
            "ananta_missions 실제 시트 시드/응답 파일",
            PENDING,
            [
                "실제 ananta_missions 시트 시드/응답 파일이 source 에 없습니다 — 합성 샘플(data/schemas/ananta-missions.sample.json)만 존재",
                "120-A: x-nexa.wired_into_build=false · /ananta/missions/[slug] 라우트·사이트맵 미연결",
                "연결 환경변수(값은 읽지 않음): " + ", ".join(f"{k}={'설정됨' if v else '없음'}" for k, v in env_present.items()),
                "실제 시트 채우기·연결은 저장소 밖 작업(시트 ID·서비스 계정 필요) → PENDING",
            ],
            ["scripts/ananta_sheet_connector_check.py",
             "data/schemas/ananta-missions.sample.json"],
        ))
    else:
        try:
            import validate_ananta_missions_sheet as vam
            seeds = [p for p in seed_files if p.suffix == ".json"]
            probs: list[str] = []
            if not seeds:
                checks.append(_check(
                    "ananta_missions.real_seed", "ananta_missions 실제 시트 시드/응답 파일", PENDING,
                    ["JSON 시드가 아니므로 계약 검증은 ananta_sheet_connector_check.py --input 으로",
                     *[_rel(p, root) for p in seed_files]],
                ))
            else:
                for seed in seeds[:10]:
                    try:
                        summary = vam.summarize(_load_json(seed))
                        if summary.get("problems") or not summary.get("roundtrip_lossless"):
                            probs.append(f"{_rel(seed, root)}: {summary.get('problems') or '왕복 손실'}")
                    except Exception as exc:
                        probs.append(f"{_rel(seed, root)}: {exc}")
                checks.append(_check(
                    "ananta_missions.real_seed",
                    "ananta_missions 실제 시트 시드/응답 파일",
                    FAIL if probs else PASS,
                    probs or [f"실제 시트 시드 {len(seed_files)}개 검증 통과: "
                              + ", ".join(_rel(p, root) for p in seed_files)],
                ))
        except Exception as exc:
            checks.append(_check("ananta_missions.real_seed", "ananta_missions 실제 시트 시드/응답 파일",
                                 FAIL, [f"시드 검증 실패: {exc}"]))
    return checks


# --------------------------------------------------------------------------- 2. i18n
def check_i18n(root: Path) -> list[dict]:
    problems: list[str] = []
    i18n_path = root / "data" / "i18n.json"
    strings: dict = {}
    if not i18n_path.is_file():
        problems.append("data/i18n.json 없음")
    else:
        payload = _load_json(i18n_path)
        strings = payload.get("strings") or {}
        for key in HUB_ANANTA_KEYS:
            if key not in strings:
                problems.append(f"data/i18n.json: {key} 없음")
                continue
            val = strings.get(key)
            if not isinstance(val, dict):
                problems.append(f"data/i18n.json: {key} 는 언어 객체여야 합니다")
                continue
            for lang in LANGS:
                if not str(val.get(lang) or "").strip():
                    problems.append(f"data/i18n.json: {key}.{lang} 비어 있음")
        # hub.ananta.* 로 시작하는 모든 키가 3언어를 갖는지
        hub_keys = sorted(k for k in strings if k.startswith("hub.ananta."))
        for key in hub_keys:
            val = strings.get(key)
            if not isinstance(val, dict):
                problems.append(f"data/i18n.json: {key} 는 언어 객체여야 합니다")
                continue
            for lang in LANGS:
                if not str(val.get(lang) or "").strip():
                    problems.append(f"data/i18n.json: {key}.{lang} 비어 있음")
        # ANANTA 관련 내비·도구 키 전부
        for key in RELATED_ANANTA_KEYS:
            if key not in strings:
                problems.append(f"data/i18n.json: 관련 키 {key} 없음")
                continue
            val = strings.get(key)
            if not isinstance(val, dict) or any(not str(val.get(lang) or "").strip() for lang in LANGS):
                problems.append(f"data/i18n.json: 관련 키 {key} 3언어 누락")
        # ananta 가 이름에 들어가는 모든 키 3언어 완전성
        ananta_keys = sorted(k for k in strings if "ananta" in k.lower())
        incomplete = [k for k in ananta_keys
                      if not isinstance(strings.get(k), dict)
                      or any(not str(strings[k].get(lang) or "").strip() for lang in LANGS)]
        for key in incomplete:
            problems.append(f"data/i18n.json: ANANTA 관련 키 {key} 3언어 누락")

    # 게임 전용 i18n
    game_i18n_path = root / "data" / "games" / "ananta" / "i18n.json"
    game_keys = 0
    if not game_i18n_path.is_file():
        problems.append("data/games/ananta/i18n.json 없음")
    else:
        gi = _load_json(game_i18n_path)
        if list(gi.get("languages") or []) != list(LANGS):
            problems.append(f"data/games/ananta/i18n.json languages 가 {list(LANGS)} 와 다릅니다: {gi.get('languages')}")
        gs = gi.get("strings") or {}
        game_keys = len(gs)
        if not gs:
            problems.append("data/games/ananta/i18n.json strings 가 비어 있습니다")
        for key, val in gs.items():
            if not isinstance(val, dict):
                problems.append(f"data/games/ananta/i18n.json: {key} 는 언어 객체여야 합니다")
                continue
            for lang in LANGS:
                if not str(val.get(lang) or "").strip():
                    problems.append(f"data/games/ananta/i18n.json: {key}.{lang} 비어 있음")

    return [_check(
        "i18n.hub_ananta_3lang",
        "hub.ananta.* 3언어 i18n (플랫폼 공통 + 게임 전용)",
        FAIL if problems else PASS,
        problems or [
            f"data/i18n.json: hub.ananta.* {len([k for k in strings if k.startswith('hub.ananta.')])}키 · "
            f"ANANTA 관련 키 {len([k for k in strings if 'ananta' in k.lower()])}개 전부 ko/en/zh-Hant 채움",
            f"data/games/ananta/i18n.json: {game_keys}키 전부 ko/en/zh-Hant 채움 · languages={list(LANGS)}",
            "허브 라벨(nav.ananta)과 독립 도구 3종(hub.tool.ananta-calc/map/chars) 포함",
        ],
        ["data/i18n.json", "data/games/ananta/i18n.json"],
    )]


# --------------------------------------------------------------------------- 3. /ananta/ SEO·크롬 계약
def _placeholder_problems(html: str) -> list[str]:
    known = {"ORIGIN", "BASE", "SITE_NAME", "BUILD_DATE", "BUILD_ID", "NAV"}
    unknown = sorted(set(re.findall(r"\{\{([A-Za-z_]+)\}\}", html)) - known)
    return [f"미지의 자리표시자: {{{{{n}}}}}" for n in unknown]


def check_ananta_hub(root: Path, build_mod, config: dict) -> list[dict]:
    checks: list[dict] = []
    html_path = root / "site" / "extra" / "ananta" / "index.html"
    apps_path = root / "data" / "apps.json"
    registry_path = root / "data" / "registry.json"
    gm_path = root / "data" / "games" / "ananta" / "game_meta.json"

    payload = _load_json(apps_path) if apps_path.is_file() else {}
    pending_meta = (payload.get("pending_apps") or {}).get("ananta") or {}
    strings = (_load_json(root / "data" / "i18n.json") or {}).get("strings") or {}
    registry = (_load_json(registry_path) or {}) if registry_path.is_file() else {}
    game_meta = _load_json(gm_path) if gm_path.is_file() else {}
    reg_entry = next((g for g in registry.get("games") or [] if g.get("slug") == "ananta"), {})

    # --- 3a. build.py 계약 가드 (단일 기준)
    missing = list(build_mod.extra_app_contract_missing("ananta"))
    activated = "ananta" in build_mod.EXTRA_APPS
    if activated and not missing:
        checks.append(_check(
            "ananta_hub.seo_chrome_contract", "/ananta/ SEO·크롬 계약 (build.extra_app_contract_missing)",
            PASS,
            ["extra_app_contract_missing('ananta') == [] · EXTRA_APPS 에 편입(활성)"],
            ["scripts/build.py extra_app_contract_missing / register_ready_extra_apps"],
        ))
    elif missing:
        checks.append(_check(
            "ananta_hub.seo_chrome_contract", "/ananta/ SEO·크롬 계약 (build.extra_app_contract_missing)",
            PENDING,
            ["미충족 계약 %d건 (147-A 예약 허브 — EXTRA_APPS 미편입):" % len(missing)]
            + [f"· {m}" for m in missing]
            + ["원인: PR #295(site/extra/ananta/index.html SEO·크롬) · PR #299(#tab- 앵커 href) 미병합"],
            ["scripts/build.py EXTRA_APP_PENDING_CONTRACT",
             "site/extra/ananta/index.html", "data/apps.json pending_apps.ananta"],
        ))
    else:
        checks.append(_check(
            "ananta_hub.seo_chrome_contract", "/ananta/ SEO·크롬 계약 (build.extra_app_contract_missing)",
            FAIL, ["계약 누락은 없는데 EXTRA_APPS 에 ananta 가 없습니다 — 등록 상태 불일치"],
        ))

    # --- 3b. /ananta/ HTML 직접 검사 — 이미 있는 것과 아직 없는(계약) 것을 구분
    if not html_path.is_file():
        checks.append(_check("ananta_hub.html_basics", "/ananta/ 허브 HTML 기본 계약", FAIL,
                             ["site/extra/ananta/index.html 없음"]))
    else:
        html = html_path.read_text(encoding="utf-8")
        probs: list[str] = []
        pend: list[str] = []
        if not re.search(r"<title>[^<]*ANANTA[^<]*</title>", html):
            probs.append("<title> 에 ANANTA 없음")
        m_desc = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html)
        if not m_desc or not m_desc.group(1).strip():
            probs.append("meta description 없음/빈 값")
        if not re.search(r'<html[^>]*\blang="ko"', html):
            probs.append('<html lang="ko"> 없음')
        if not re.search(r'<html[^>]*\bdata-nxs-game="ananta"', html):
            probs.append('data-nxs-game="ananta" 없음')
        if re.search(r'name="robots"\s+content="[^"]*noindex', html):
            probs.append("noindex 가 걸려 있습니다")
        probs.extend(_placeholder_problems(html))
        if "{{NAV}}" not in html:
            probs.append("{{NAV}} (공통 내비) 없음")
        if not re.search(r'href="\{\{BASE\}\}/ko/"', html):
            probs.append("NEXA 홈 링크({{BASE}}/ko/) 없음")
        if "anantagame.com" not in html:
            probs.append("ANANTA 공식 사이트 출처 링크 없음")
        # 이미 있는 것: 허브 바로가기 3개 카드
        cards = len(re.findall(r'<a\s+class="card"', html))
        if cards < 3:
            probs.append(f"허브 바로가기 카드가 3개 미만입니다: {cards}")
        # 계약 항목 중 아직 없는 것 → PENDING 세부
        for label, pattern in (
            ("canonical", r'<link rel="canonical"'),
            ("og:title", r'<meta property="og:title"'),
            ("og:image", r'<meta property="og:image"'),
            ("hreflang", r'hreflang="ko"'),
            ("JSON-LD dateModified", r'"dateModified"'),
            ("AdSense 소유확인 메타", r'<meta name="google-adsense-account"'),
            ("탭 앵커 id=\"tab-…\"", r'id="tab-[A-Za-z0-9_-]+"'),
        ):
            if not re.search(pattern, html):
                pend.append(f"계약 표지 없음: {label} (PR #295 대기)")
        # og:image:alt vs og:title 불일치(169-A·170-A 런북이 지적한 선수정 항목)
        m_title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
        m_alt = re.search(r'<meta property="og:image:alt" content="([^"]*)"', html)
        if m_title and m_alt:
            t, a = m_title.group(1).strip(), m_alt.group(1).strip()
            if t and a and not (a in t or t in a):
                probs.append(f"og:image:alt({a!r}) 와 og:title({t!r}) 불일치 — check_build 오류 위험")
        elif m_title and not m_alt:
            pend.append("og:image:alt 없음 (PR #295 병합 전 선수정 필요)")
        status = FAIL if probs else (PENDING if pend else PASS)
        checks.append(_check(
            "ananta_hub.html_basics", "/ananta/ 허브 HTML 기본 계약 (현재 source 상태)",
            status,
            probs + pend + ([] if probs or pend else ["기본 메타·공통 내비·공식 출처·바로가기 카드 3개 확인"]),
            ["site/extra/ananta/index.html"],
        ))

    # --- 3c. apps.json pending_apps.ananta 메타 + registry/game_meta 정합
    probs = []
    pend = []
    if not pending_meta:
        probs.append("data/apps.json pending_apps.ananta 없음")
    else:
        if pending_meta.get("status") not in ("upcoming", "prereg"):
            probs.append(f"pending_apps.ananta.status 이상: {pending_meta.get('status')!r}")
        if pending_meta.get("states") != {"game": "upcoming", "data": "preview"}:
            probs.append(f"pending_apps.ananta.states 불일치: {pending_meta.get('states')}")
        name = pending_meta.get("name") or {}
        if any(not str(name.get(lang) or "").strip() for lang in LANGS):
            probs.append("pending_apps.ananta.name 3언어 누락")
        image = str(pending_meta.get("image") or "")
        if not image or not (root / "site" / "static" / image).is_file():
            probs.append(f"pending_apps.ananta.image 파일 없음: {image}")
        rel_date = str(pending_meta.get("release_date") or "")
        gm_date = str(game_meta.get("release_date") or "")[:10]
        if gm_date and rel_date and rel_date != gm_date:
            probs.append(f"release_date 불일치: apps.json {rel_date} vs game_meta {gm_date}")
        tools = pending_meta.get("tools") or []
        if len(tools) < 1:
            probs.append("pending_apps.ananta.tools 비어 있음")
        for tool in tools:
            label = tool.get("label") or {}
            if any(not str(label.get(lang) or "").strip() for lang in LANGS):
                probs.append(f"pending_apps.ananta.tools label 3언어 누락: {tool.get('href')}")
            href = str(tool.get("href") or "")
            if not (href.startswith("#tab-") or href.startswith("/ko/ananta/")):
                probs.append(f"pending_apps.ananta.tools href 형식 이상: {href!r}")
        if not any(str(t.get("href") or "").startswith("#tab-") for t in tools):
            pend.append("pending_apps.ananta.tools: #tab- 앵커 도구 없음 (PR #299 대기 — href 3개 모두 /ko/ananta/… 직행)")
        if "EXTRA_APPS" not in str(pending_meta.get("pending_reason") or ""):
            probs.append("pending_reason 에 EXTRA_APPS 안내 없음")
    # registry ↔ game_meta
    if not reg_entry:
        probs.append("data/registry.json 에 ananta 게임 없음")
    if game_meta.get("slug") != "ananta":
        probs.append("data/games/ananta/game_meta.json slug 이상")
    if game_meta.get("status") not in ("active",):
        probs.append(f"game_meta.status: {game_meta.get('status')!r}")
    states = game_meta.get("states") or {}
    if states.get("game") not in ("prereg", "upcoming") or states.get("data") != "preview":
        probs.append(f"game_meta.states 이상: {states}")
    if not game_meta.get("official_links"):
        probs.append("game_meta.official_links 없음")
    for f in ("home.json", "characters.json", "locations.json", "game_meta.json", "i18n.json"):
        p = root / "data" / "games" / "ananta" / f
        if not p.is_file():
            probs.append(f"data/games/ananta/{f} 없음")
        else:
            try:
                _load_json(p)
            except Exception as exc:
                probs.append(f"data/games/ananta/{f} JSON 오류: {exc}")
    checks.append(_check(
        "ananta_hub.data_contract",
        "ANANTA 데이터 계약 (apps.json pending_apps · registry · game_meta · games/ananta JSON)",
        FAIL if probs else (PENDING if pend else PASS),
        probs + pend + ([] if probs or pend else [
            f"pending_apps.ananta: status={pending_meta.get('status')} · release_date={pending_meta.get('release_date')} · "
            f"tools {len(pending_meta.get('tools') or [])}개 · image 실재",
            f"registry: ananta {reg_entry.get('status') if reg_entry else '?'} · game_meta states={states}",
        ]),
        ["data/apps.json", "data/registry.json", "data/games/ananta/game_meta.json"],
    ))
    return checks


# --------------------------------------------------------------------------- 4. 사이트맵 전환
def _loc_set(xml: str) -> set[str]:
    return set(re.findall(r"<loc>([^<]+)</loc>", xml))


@contextlib.contextmanager
def _patched(obj, **attrs):
    old = {k: getattr(obj, k) for k in attrs}
    try:
        for k, v in attrs.items():
            setattr(obj, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


def _build_sitemap_in_temp(build_mod, origin: str, tmp_dist: Path, tool_pages_override: Path | None = None) -> str:
    """현재 build 모듈 전역 상태 그대로 Site 를 만들어 임시 dist 에 sitemap.xml 만 쓴다."""
    old_env = os.environ.get("NEXA_TOOL_PAGES_FILE")
    if tool_pages_override is not None:
        os.environ["NEXA_TOOL_PAGES_FILE"] = str(tool_pages_override)
    try:
        with _patched(build_mod, DIST=tmp_dist):
            site = build_mod.Site(origin)
            site.build_sitemap()
            return (tmp_dist / "sitemap.xml").read_text(encoding="utf-8")
    finally:
        if old_env is None:
            os.environ.pop("NEXA_TOOL_PAGES_FILE", None)
        else:
            os.environ["NEXA_TOOL_PAGES_FILE"] = old_env


def check_sitemap_transitions(root: Path, build_mod, config: dict) -> list[dict]:
    checks: list[dict] = []
    origin = str(config.get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
    base = str(config.get("base_path") or "").rstrip("/")
    ananta_loc = f"{origin}/ananta/"

    # 4a. 현재 상태 — 예약(미편입)이면 sitemap 에 없어야 하고, 편입됐으면 있어야 한다
    try:
        with tempfile.TemporaryDirectory() as tmp:
            xml = _build_sitemap_in_temp(build_mod, origin, Path(tmp) / "dist")
        locs = _loc_set(xml)
        activated = "ananta" in build_mod.EXTRA_APPS
        probs = []
        if activated and ananta_loc not in locs:
            probs.append("EXTRA_APPS 에 편입됐는데 sitemap 에 /ananta/ 가 없습니다")
        if not activated and ananta_loc in locs:
            probs.append("EXTRA_APPS 미편입(예약)인데 sitemap 에 /ananta/ 가 있습니다")
        # published 도구는 모두 sitemap 에, draft 도구는 없어야 한다
        tp = _load_json(root / "data" / "tool-pages.json")
        pub_ids = [t for t in tp.get("tools", []) if t.get("status") == "published"]
        draft_ids = [t for t in tp.get("tools", []) if t.get("status") != "published"]
        for t in pub_ids:
            url = f"{origin}{base}/{t['hub']}/{t.get('slug', t['id'])}/"
            if url not in locs:
                probs.append(f"published 도구가 sitemap 에 없습니다: {url}")
        for t in draft_ids:
            url = f"{origin}{base}/{t['hub']}/{t.get('slug', t['id'])}/"
            if url in locs:
                probs.append(f"draft 도구가 sitemap 에 있습니다: {url}")
        checks.append(_check(
            "sitemap.current_state",
            "현재 사이트맵 상태 (예약 허브 미편입 · published 도구 반영)",
            FAIL if probs else PASS,
            probs or [
                f"sitemap URL {len(locs)}개 · /ananta/ {'포함(편입됨)' if ananta_loc in locs else '미포함(예약 상태 — 정상)'}",
                f"published 도구 {len(pub_ids)}개 전부 sitemap 포함 · draft 도구 {len(draft_ids)}개 제외",
            ],
            ["scripts/build.py build_sitemap / extra_app_urls / tool_pages_published"],
        ))
    except Exception as exc:
        checks.append(_check("sitemap.current_state", "현재 사이트맵 상태", FAIL, [f"sitemap 생성 실패: {exc}"]))

    # 4b. 예약 허브 전환 시뮬레이션: 계약 미충족 → 미편입 / 계약 충족 → 편입 → sitemap /ananta/ 반영
    sim_probs: list[str] = []
    sim_details: list[str] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data_dir = tmp_path / "data"
            extra_dir = tmp_path / "extra"
            dist_dir = tmp_path / "dist"
            data_dir.mkdir()
            (extra_dir / "ananta").mkdir(parents=True)
            # 미충족: 현재 source 의 페이지 그대로 (계약 표지 없음)
            src_html = root / "site" / "extra" / "ananta" / "index.html"
            html_now = src_html.read_text(encoding="utf-8") if src_html.is_file() else "<!doctype html><html><body></body></html>"
            (extra_dir / "ananta" / "index.html").write_text(html_now, encoding="utf-8")
            apps = _load_json(root / "data" / "apps.json")
            i18n = _load_json(root / "data" / "i18n.json")
            (data_dir / "apps.json").write_text(json.dumps(apps, ensure_ascii=False), encoding="utf-8")
            (data_dir / "i18n.json").write_text(json.dumps(i18n, ensure_ascii=False), encoding="utf-8")
            orig_extra = dict(build_mod.EXTRA_APPS)
            orig_dist = build_mod.DIST
            try:
                with _patched(build_mod, EXTRA_DIR=extra_dir, DATA=data_dir,
                              EXTRA_APPS={k: v for k, v in orig_extra.items() if k != "ananta"}):
                    before = build_mod.extra_app_contract_missing("ananta")
                    activated_before = build_mod.register_ready_extra_apps()
                if not before:
                    sim_probs.append("현재 페이지가 이미 계약을 충족해 '미충족→편입' 전환을 구분할 수 없습니다")
                if "ananta" in activated_before:
                    sim_probs.append("현재 페이지가 편입돼 버렸습니다(계약 미충족이어야 함)")
                # 계약 충족 픽스처 + #tab- 앵커 href
                (extra_dir / "ananta" / "index.html").write_text(_COMPLETE_HUB_HTML, encoding="utf-8")
                apps2 = json.loads(json.dumps(apps))
                apps2["pending_apps"]["ananta"]["tools"][0]["href"] = "#tab-calc"
                (data_dir / "apps.json").write_text(json.dumps(apps2, ensure_ascii=False), encoding="utf-8")
                with _patched(build_mod, EXTRA_DIR=extra_dir, DATA=data_dir,
                              EXTRA_APPS={k: v for k, v in orig_extra.items() if k != "ananta"}):
                    after = build_mod.extra_app_contract_missing("ananta")
                    if after:
                        sim_probs.append(f"계약 충족 픽스처인데 누락이 남습니다: {after}")
                    activated_after = build_mod.register_ready_extra_apps()
                    added_meta = build_mod.EXTRA_APPS.get("ananta")
                    if "ananta" not in activated_after or added_meta is None:
                        sim_probs.append("계약 충족 픽스처가 EXTRA_APPS 에 편입되지 않았습니다")
                # 편입 결과를 메모리 EXTRA_APPS 에 반영한 채 실제 DATA(root/data) 로 Site → sitemap 생성
                if added_meta is not None:
                    build_mod.EXTRA_APPS["ananta"] = added_meta
                with _patched(build_mod, DIST=dist_dir):
                    site = build_mod.Site(origin)
                    site.build_sitemap()
                    xml = (dist_dir / "sitemap.xml").read_text(encoding="utf-8")
                locs = _loc_set(xml)
                if ananta_loc not in locs:
                    sim_probs.append(f"편입 후 sitemap 에 {ananta_loc} 없음")
                if f'<xhtml:link rel="alternate" hreflang="ko" href="{ananta_loc}"/>' not in xml:
                    sim_probs.append("편입 후 sitemap 에 hreflang ko alternate 없음")
                if f'<xhtml:link rel="alternate" hreflang="x-default" href="{ananta_loc}"/>' not in xml:
                    sim_probs.append("편입 후 sitemap 에 hreflang x-default 없음")
                m_block = re.search(r"<loc>" + re.escape(ananta_loc) + r"</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
                if not m_block or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m_block.group(1)):
                    sim_probs.append("편입 후 sitemap /ananta/ 항목의 lastmod 가 없거나 날짜 형식이 아닙니다")
                sim_details = [
                    f"전환 전(현재 source 페이지): 계약 누락 {len(before)}건 → 편입하지 않음(정상)",
                    "전환 후(계약 충족 픽스처 + tools[0].href=#tab-calc): 계약 누락 0건 → register_ready_extra_apps() = "
                    + json.dumps(activated_after, ensure_ascii=False),
                    f"sitemap 에 <loc>{ananta_loc}</loc> + hreflang ko/x-default + lastmod 반영 확인",
                ]
            finally:
                build_mod.EXTRA_APPS.clear()
                build_mod.EXTRA_APPS.update(orig_extra)
                build_mod.DIST = orig_dist
        checks.append(_check(
            "sitemap.ananta_transition",
            "예약 허브 → 편입(게시) 전환 시 사이트맵 반영 (build.py 실측 시뮬레이션)",
            FAIL if sim_probs else PASS,
            sim_probs or sim_details,
            ["scripts/build.py register_ready_extra_apps / build_sitemap"],
        ))
    except Exception as exc:
        checks.append(_check("sitemap.ananta_transition",
                             "예약 허브 → 편입(게시) 전환 시 사이트맵 반영", FAIL, [f"시뮬레이션 실패: {exc}"]))

    # 4c. 도구 페이지 status draft → published 전환 시 사이트맵 반영 (실제 공개 도구 1종으로 실측)
    tp_probs: list[str] = []
    tp_details: list[str] = []
    try:
        tp = _load_json(root / "data" / "tool-pages.json")
        pub = [t for t in tp.get("tools", []) if t.get("status") == "published"]
        if not pub:
            tp_details = ["published 도구가 0개라 전환 실험 대상 없음 — skip"]
        else:
            sample = pub[0]
            url = f"{origin}{base}/{sample['hub']}/{sample.get('slug', sample['id'])}/"
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                draft_payload = json.loads(json.dumps(tp))
                for t in draft_payload["tools"]:
                    if t["id"] == sample["id"]:
                        t["status"] = "draft"
                draft_file = tmp_path / "tool-pages-draft.json"
                draft_file.write_text(json.dumps(draft_payload, ensure_ascii=False), encoding="utf-8")
                xml_draft = _build_sitemap_in_temp(build_mod, origin, tmp_path / "dist_draft", draft_file)
                if url in _loc_set(xml_draft):
                    tp_probs.append(f"draft 로 바꾼 도구 {url} 가 sitemap 에 남아 있습니다")
                # published 원본으로 같은 임시 위치
                pub_file = tmp_path / "tool-pages-pub.json"
                pub_file.write_text(json.dumps(tp, ensure_ascii=False), encoding="utf-8")
                xml_pub = _build_sitemap_in_temp(build_mod, origin, tmp_path / "dist_pub", pub_file)
                if url not in _loc_set(xml_pub):
                    tp_probs.append(f"published 도구 {url} 가 sitemap 에 없습니다")
                tp_details = [
                    f"대상: {sample['id']} ({url})",
                    "status=draft → sitemap 제외 확인 · status=published → sitemap 포함 확인",
                ]
        checks.append(_check(
            "sitemap.tool_draft_to_published",
            "도구 페이지 draft → published 전환 시 사이트맵 반영 (data/tool-pages.json status)",
            FAIL if tp_probs else PASS,
            tp_probs or tp_details,
            ["scripts/build.py resolve_tool_pages / tool_pages_published / build_sitemap"],
        ))
    except Exception as exc:
        checks.append(_check("sitemap.tool_draft_to_published",
                             "도구 페이지 draft → published 전환 시 사이트맵 반영", FAIL, [f"실패: {exc}"]))
    return checks


# --------------------------------------------------------------------------- 5. 미병합 항목 요약
def check_pending_merges(root: Path, build_mod, checks_so_far: list[dict]) -> dict:
    """미병합 PR(저장소 증거 기준) — 상태만 정직하게 모은다."""
    by_id = {c["id"]: c for c in checks_so_far}
    items: list[dict] = []
    hub = by_id.get("ananta_hub.seo_chrome_contract", {})
    if hub.get("status") == PENDING:
        items.append({"ref": "PR #295", "what": PENDING_PR_NOTES["PR #295"],
                      "evidence": "extra_app_contract_missing('ananta') != []", "status": PENDING})
    data_c = by_id.get("ananta_hub.data_contract", {})
    if any("#tab- 앵커" in d for d in data_c.get("details", [])):
        items.append({"ref": "PR #299", "what": PENDING_PR_NOTES["PR #299"],
                      "evidence": "pending_apps.ananta.tools 모두 /ko/ananta/… 직행 href", "status": PENDING})
    parity = root / "scripts" / "audit_i18n_parity.py"
    if not parity.is_file():
        items.append({"ref": "PR #305", "what": PENDING_PR_NOTES["PR #305"],
                      "evidence": "scripts/audit_i18n_parity.py 없음 (166-A 미병합)", "status": PENDING})
    seed = by_id.get("ananta_missions.real_seed", {})
    if seed.get("status") == PENDING:
        items.append({"ref": "data", "what": "실제 ananta_missions 시트 시드/연결",
                      "evidence": "합성 샘플만 존재 · wired_into_build=false", "status": PENDING})
    return {
        "id": "pending_merges",
        "title": "미병합·미존재 항목 (정직한 PENDING/UNVERIFIED)",
        "status": PENDING if items else PASS,
        "details": [f"{i['ref']} — {i['what']} ({i['evidence']})" for i in items] or ["미병합 의존 항목 없음"],
        "items": items,
    }


# --------------------------------------------------------------------------- 실행
def run(root: Path = ROOT) -> dict:
    root = Path(root).resolve()
    if str(root / "scripts") not in sys.path:
        sys.path.insert(0, str(root / "scripts"))
    import build as build_mod  # noqa: E402  (import 시 register_ready_extra_apps 실행 — 읽기 전용)

    config_path = root / "config.json"
    config = _load_json(config_path) if config_path.is_file() else {}

    checks: list[dict] = []
    checks.extend(check_missions_contract(root))
    checks.extend(check_i18n(root))
    checks.extend(check_ananta_hub(root, build_mod, config))
    checks.extend(check_sitemap_transitions(root, build_mod, config))
    pending = check_pending_merges(root, build_mod, checks)
    checks.append(pending)

    counts = {s: sum(1 for c in checks if c["status"] == s) for s in STATUSES}
    if counts[FAIL]:
        overall = "BLOCKED"
    elif counts[PENDING] or counts[UNVERIFIED]:
        overall = "PENDING"
    else:
        overall = "READY"
    return {
        "schema": SCHEMA,
        "task": TASK,
        "root": str(root),
        "overall": overall,
        "summary": {
            "total": len(checks),
            "pass": counts[PASS],
            "pending": counts[PENDING],
            "unverified": counts[UNVERIFIED],
            "fail": counts[FAIL],
        },
        "checks": checks,
        "pending_merges": pending["items"],
        "notes": [
            "검증은 저장소 파일(기준 source)만 읽습니다 — 네트워크·GitHub API 미사용.",
            "PENDING 은 출시 전 정상 대기(미병합 PR·미입력 시트)이고, FAIL 만 실제 계약 위반입니다.",
        ],
    }


def exit_code(report: dict, strict: bool = False) -> int:
    if report["summary"]["fail"]:
        return 1
    if strict and (report["summary"]["pending"] or report["summary"]["unverified"]):
        return 1
    return 0


def _print_text(report: dict) -> None:
    print(f"[176-A ANANTA launch-ready] {report['overall']} — PASS {report['summary']['pass']} · "
          f"PENDING {report['summary']['pending']} · UNVERIFIED {report['summary']['unverified']} · "
          f"FAIL {report['summary']['fail']} (총 {report['summary']['total']})")
    for c in report["checks"]:
        mark = {"PASS": "✅", "PENDING": "⏳", "UNVERIFIED": "❓", "FAIL": "❌"}.get(c["status"], "·")
        print(f"  {mark} [{c['status']}] {c['id']} — {c['title']}")
        for d in c.get("details", []):
            print(f"       · {d}")
    print(f"[176-A] 판정: {report['overall']} (PENDING 은 미병합 PR 대기 — FAIL 아님)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ANANTA 정식 출시 대비 원샷 검증기 (176-A)")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--strict", action="store_true",
                    help="PASS 가 아닌 항목(PENDING/UNVERIFIED/FAIL)이 있으면 exit 1")
    ap.add_argument("--root", default=None, help="검증 루트(기본: 저장소 루트)")
    args = ap.parse_args(argv)
    report = run(Path(args.root) if args.root else ROOT)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    return exit_code(report, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
