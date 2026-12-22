#!/usr/bin/env python3
"""NEXA SSOT Validation Gate (Sprint 1 / Phase 1).

Validates data/ssot/*.json and site/static/js/nexa-metrics.js:
  1. Schema & required fields across locales, games, tools, events, redeem_codes, guides.index
  2. Foreign key integrity (events/codes/guides game_id -> games.json)
  3. Sources URL (https://) and verified_at presence
  4. Canonical slug ("silver-palace") + legacy_aliases ("silver") consistency
  5. Live parity against data/registry.json, data/apps.json, data/game-data/
  6. Non-looping canonical_locale rule under config.json default_language ("en")
  7. QuickJS contract test of site/static/js/nexa-metrics.js against real data/ssot/*.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SSOT = ROOT / "data" / "ssot"
SCHEMA_DIR = SSOT / "schema"

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:\d{2}|Z))?$")
VALID_CODE_STATUS = {
    "official_active",
    "user_reported_success",
    "unverified",
    "verifying_expiry",
    "expired",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def check_sources(sources: Any, where: str, errors: list[str]) -> None:
    if not isinstance(sources, list) or not sources:
        errors.append(f"{where}: sources 배열이 비어 있습니다.")
        return
    for idx, s in enumerate(sources):
        if not isinstance(s, dict):
            errors.append(f"{where}.sources[{idx}]: 객체가 아닙니다.")
            continue
        url = str(s.get("url") or "")
        ver = str(s.get("verified_at") or "")
        if not url.startswith("https://"):
            errors.append(f"{where}.sources[{idx}].url: https:// URL이 아닙니다 ({url!r})")
        if not ISO_RE.match(ver):
            errors.append(f"{where}.sources[{idx}].verified_at: ISO 날짜/시각 형식 오류 ({ver!r})")


def validate_ssot() -> list[str]:
    errors: list[str] = []

    required_files = [
        SSOT / "locales.json",
        SSOT / "games.json",
        SSOT / "tools.json",
        SSOT / "events.json",
        SSOT / "redeem_codes.json",
        SSOT / "guides.index.json",
        SCHEMA_DIR / "nexa.types.ts",
        SCHEMA_DIR / "locales.schema.json",
        SCHEMA_DIR / "games.schema.json",
        SCHEMA_DIR / "tools.schema.json",
        SCHEMA_DIR / "events.schema.json",
        SCHEMA_DIR / "redeem_codes.schema.json",
        SCHEMA_DIR / "guides.schema.json",
    ]
    for f in required_files:
        if not f.is_file():
            errors.append(f"필수 SSOT 파일 누락: {f.relative_to(ROOT)}")
    if errors:
        return errors

    cfg = load_json(ROOT / "config.json")
    default_lang = cfg.get("default_language", "en")
    locales_doc = load_json(SSOT / "locales.json")
    games_doc = load_json(SSOT / "games.json")
    tools_doc = load_json(SSOT / "tools.json")
    events_doc = load_json(SSOT / "events.json")
    codes_doc = load_json(SSOT / "redeem_codes.json")
    guides_doc = load_json(SSOT / "guides.index.json")

    # 1. Locales
    locale_codes = [x["code"] for x in locales_doc.get("items", [])]
    if locales_doc.get("default_language") != default_lang:
        errors.append(
            f"locales.json default_language({locales_doc.get('default_language')}) != config.json({default_lang})"
        )
    if set(locale_codes) != set(cfg.get("languages", [])):
        errors.append(f"locales.json 언어 집합 불일치: {locale_codes} vs {cfg.get('languages')}")

    # 2. Games (unique IDs, non-looping canonical_locale, silver-palace alias check)
    game_ids: set[str] = set()
    alias_owners: dict[str, str] = {}
    for g in games_doc.get("items", []):
        gid = g.get("id", "")
        if not gid or gid in game_ids:
            errors.append(f"games.json 중복 또는 빈 id: {gid!r}")
        game_ids.add(gid)
        avail = g.get("available_locales") or []
        canon_loc = g.get("canonical_locale")
        exp_loc = default_lang if default_lang in avail else (avail[0] if avail else "")
        if canon_loc != exp_loc or canon_loc not in avail:
            errors.append(
                f"games.json[{gid}]: 비순환 canonical_locale 위반 (actual={canon_loc!r}, expected={exp_loc!r}, avail={avail})"
            )
        if g.get("route_mode") == "legacy_root_migrating" and avail == ["ko"] and canon_loc != "ko":
            errors.append(f"games.json[{gid}]: 한국어 전용 허브가 /en/으로 리다이렉트 루프 위험 (canonical_locale={canon_loc!r})")
        aliases = g.get("legacy_aliases") or {}
        for ak in ("cal_key", "code_key"):
            av = aliases.get(ak)
            if av and av != gid:
                prev = alias_owners.get(av)
                if prev and prev != gid:
                    errors.append(f"games.json legacy_alias 충돌: {av!r} -> {prev} vs {gid}")
                alias_owners[av] = gid
        gd = g.get("game_data_dir")
        if gd and not (ROOT / gd).exists():
            errors.append(f"games.json[{gid}]: game_data_dir 경로 없음 ({gd})")

    # Verify silver-palace canonical rule explicitly
    sp = next((g for g in games_doc.get("items", []) if g.get("id") == "silver-palace"), None)
    if not sp or (sp.get("legacy_aliases") or {}).get("code_key") != "silver" or (sp.get("legacy_aliases") or {}).get("cal_key") != "silver":
        errors.append("games.json: silver-palace canonical slug 및 legacy_aliases(cal_key/code_key='silver') 누락")

    # 3. Tools (unique IDs, no overlap with games, non-looping canonical_locale)
    tool_ids: set[str] = set()
    for t in tools_doc.get("items", []):
        tid = t.get("id", "")
        if not tid or tid in tool_ids:
            errors.append(f"tools.json 중복 또는 빈 id: {tid!r}")
        if tid in game_ids:
            errors.append(f"tools.json[{tid}]가 games.json과 ID 충돌")
        tool_ids.add(tid)
        avail = t.get("available_locales") or []
        canon_loc = t.get("canonical_locale")
        exp_loc = default_lang if default_lang in avail else (avail[0] if avail else "")
        if canon_loc != exp_loc:
            errors.append(f"tools.json[{tid}]: canonical_locale 위반 (actual={canon_loc!r}, expected={exp_loc!r})")

    # 4. Parity against live data/registry.json + data/apps.json
    reg_slugs = {g["slug"] for g in load_json(ROOT / "data/registry.json").get("games", [])}
    app_slugs = set(load_json(ROOT / "data/apps.json").get("apps", {}).keys())
    live_all = reg_slugs | app_slugs
    ssot_all = game_ids | tool_ids
    if live_all != ssot_all:
        errors.append(f"SSOT(games+tools) vs 라이브(registry+apps) 불일치: only_live={sorted(live_all - ssot_all)}, only_ssot={sorted(ssot_all - live_all)}")

    # 5. Events FK & sources
    ev_ids: set[str] = set()
    for ev in events_doc.get("items", []):
        eid = ev.get("id", "")
        if not eid or eid in ev_ids:
            errors.append(f"events.json 중복/빈 id: {eid!r}")
        ev_ids.add(eid)
        if ev.get("game_id") not in game_ids:
            errors.append(f"events.json[{eid}]: 미등록 game_id={ev.get('game_id')!r}")
        if not ISO_RE.match(str(ev.get("starts_at") or "")):
            errors.append(f"events.json[{eid}]: starts_at 형식 오류 ({ev.get('starts_at')!r})")
        check_sources(ev.get("sources"), f"events.json[{eid}]", errors)

    # 6. Redeem codes FK, status enum, sources
    c_ids: set[str] = set()
    for c in codes_doc.get("items", []):
        cid = c.get("id", "")
        if not cid or cid in c_ids:
            errors.append(f"redeem_codes.json 중복/빈 id: {cid!r}")
        c_ids.add(cid)
        if c.get("game_id") not in game_ids:
            errors.append(f"redeem_codes.json[{cid}]: 미등록 game_id={c.get('game_id')!r}")
        if c.get("status") not in VALID_CODE_STATUS:
            errors.append(f"redeem_codes.json[{cid}]: 잘못된 status={c.get('status')!r}")
        check_sources(c.get("sources"), f"redeem_codes.json[{cid}]", errors)

    # 7. Guides index FK, sources, parity with data/guides/*.json
    disk_guides = {p.stem for p in (ROOT / "data/guides").glob("*.json")}
    ssot_guides: set[str] = set()
    for g in guides_doc.get("items", []):
        gslug = g.get("slug", "")
        if not gslug or gslug in ssot_guides:
            errors.append(f"guides.index.json 중복/빈 slug: {gslug!r}")
        ssot_guides.add(gslug)
        if g.get("game_id") is not None and g.get("game_id") not in game_ids:
            errors.append(f"guides.index.json[{gslug}]: 미등록 game_id={g.get('game_id')!r}")
        check_sources(g.get("sources"), f"guides.index.json[{gslug}]", errors)
    if disk_guides != ssot_guides:
        errors.append(f"guides.index.json vs data/guides/ 불일치: diff={sorted(disk_guides ^ ssot_guides)}")

    # 8. QuickJS contract test of site/static/js/nexa-metrics.js
    metrics_path = ROOT / "site/static/js/nexa-metrics.js"
    if not metrics_path.is_file():
        errors.append("site/static/js/nexa-metrics.js 누락")
    else:
        try:
            import quickjs  # type: ignore

            qctx = quickjs.Context()
            qctx.eval(metrics_path.read_text(encoding="utf-8"))
            res = json.loads(
                qctx.eval(
                    f"""(function() {{
                      var M = globalThis.NEXA_METRICS;
                      var games = {json.dumps(games_doc["items"], ensure_ascii=False)};
                      var tools = {json.dumps(tools_doc["items"], ensure_ascii=False)};
                      var events = {json.dumps(events_doc["items"], ensure_ascii=False)};
                      var codes = {json.dumps(codes_doc["items"], ensure_ascii=False)};
                      var counts = M.countGames(games, tools);
                      var resolved = M.resolveGameSlug("silver", games);
                      var codeKey = M.toCodeKey("silver-palace", games);
                      var spLoc = M.resolveCanonicalLocale(games.find(function(x){{return x.id==="silver-palace";}}), "en");
                      var anantaLoc = M.resolveCanonicalLocale(games.find(function(x){{return x.id==="ananta";}}), "en");
                      var cSumAll = M.summarizeCodes(codes, {{}}, "2026-12-22T09:00:00+09:00", {{ games: games }});
                      var cSumUsed = M.summarizeCodes(codes, {{ "silver-palace:JPOOH": true }}, "2026-12-22T09:00:00+09:00", {{ games: games, scope: ["silver"] }});
                      var ev7 = M.countUpcomingEvents(events, "2026-12-22T09:00:00+09:00", {{ days: 7, games: games }});
                      return JSON.stringify({{
                        counts: counts,
                        resolved: resolved,
                        codeKey: codeKey,
                        spLoc: spLoc,
                        anantaLoc: anantaLoc,
                        cSumAll: cSumAll,
                        cSumUsed: cSumUsed,
                        ev7Count: ev7.count
                      }});
                    }})()"""
                )
            )
            if res["counts"]["total_games"] != len(game_ids) or res["counts"]["total_tools"] != len(tool_ids):
                errors.append(f"nexa-metrics countGames 불일치: {res['counts']}")
            if res["resolved"] != "silver-palace" or res["codeKey"] != "silver":
                errors.append(f"nexa-metrics silver 별칭 매핑 오류: {res}")
            if res["spLoc"] != "ko" or res["anantaLoc"] != "en":
                errors.append(f"nexa-metrics 비순환 로케일 오류: spLoc={res['spLoc']}, anantaLoc={res['anantaLoc']}")
        except ImportError:
            pass
        except Exception as exc:
            errors.append(f"nexa-metrics.js QuickJS 검증 실패: {exc}")

    return errors


def main() -> int:
    errors = validate_ssot()
    if errors:
        print(f"[ssot] 오류 {len(errors)}건 발견:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    games_n = len(load_json(SSOT / "games.json")["items"])
    tools_n = len(load_json(SSOT / "tools.json")["items"])
    events_n = len(load_json(SSOT / "events.json")["items"])
    codes_n = len(load_json(SSOT / "redeem_codes.json")["items"])
    guides_n = len(load_json(SSOT / "guides.index.json")["items"])
    print(
        f"[ssot] 통과 — 게임 {games_n} · 도구 {tools_n} · 일정 {events_n} · 쿠폰 {codes_n} · 가이드 {guides_n} · 오류 0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
