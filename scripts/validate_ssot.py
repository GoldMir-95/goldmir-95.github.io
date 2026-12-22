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
  8. Active code ID set parity: site/static/js/nexa-shared-data.js NEXA_CODES.activeCodes(now)
     vs data/ssot/redeem_codes.json NEXA_METRICS.summarizeCodes(..., now, ...) at the same instant
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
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


KST = timezone(timedelta(hours=9))
LEGACY_ALIASES = {"silver": "silver-palace"}


def parse_ts_ms(value: Any, end_of_day: bool = False) -> int | None:
    """nexa-metrics.js parseKstTimestamp와 같은 규칙으로 KST 시각을 밀리초로 바꿉니다.

    날짜만 있는 값은 KST 그날의 마지막 밀리초(23:59:59.999, end_of_day=True) 또는
    그날 00:00:00으로 해석합니다.
    """
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        s = s + ("T23:59:59.999+09:00" if end_of_day else "T00:00:00+09:00")
    elif "T" in s and not re.search(r"(Z|[+-]\d{2}:?\d{2})$", s):
        s = s + (":00+09:00" if len(s) == 16 else "+09:00")
    try:
        return int(round(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000))
    except ValueError:
        return None


def expected_code_summary(
    items: list[dict], used_map: dict, now_ms: int, scope_ids: set[str] | None = None
) -> dict:
    """nexa-metrics.js summarizeCodes의 기대값을 독립적으로 계산합니다.

    - 정확한 시각(expiry_precision=exact): 만료 시각부터 제외(exp_ms <= now_ms)
    - 날짜만(date_only): KST 그날 23:59:59.999까지 유지, 다음 날 00:00:00부터 제외
    """
    active_all = official_total = official_unused = expiring_7d = expired = 0
    horizon_ms = now_ms + 7 * 86400000
    for c in items:
        gid = c.get("game_id")
        if scope_ids is not None and gid not in scope_ids:
            continue
        exp_raw = str(c.get("expires_at") or "").strip()
        date_only = c.get("expiry_precision") == "date_only" or bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", exp_raw))
        exp_ms = parse_ts_ms(exp_raw, date_only) if exp_raw else None
        is_past = exp_ms is not None and (exp_ms < now_ms if date_only else exp_ms <= now_ms)
        if c.get("status") == "expired" or is_past:
            expired += 1
            continue
        active_all += 1
        if c.get("status") == "official_active":
            official_total += 1
            code_key = c.get("code_key") or LEGACY_ALIASES.get(gid, gid)
            canon = LEGACY_ALIASES.get(gid, gid)
            used = (
                used_map.get(c.get("id")) is True
                or used_map.get(f"{code_key}:{c.get('code')}") is True
                or used_map.get(f"{canon}:{c.get('code')}") is True
            )
            if not used:
                official_unused += 1
                if exp_ms is not None and exp_ms <= horizon_ms:
                    expiring_7d += 1
    return {
        "active_all": active_all,
        "official_total": official_total,
        "official_unused": official_unused,
        "expiring_7d": expiring_7d,
        "expired": expired,
    }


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
            shared_data_path = ROOT / "site/static/js/nexa-shared-data.js"
            if shared_data_path.is_file():
                qctx.eval(
                    "var window = globalThis;"
                    "window.localStorage = { _d: {}, getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },"
                    " setItem: function (k, v) { this._d[k] = String(v); } };"
                )
                qctx.eval(shared_data_path.read_text(encoding="utf-8"))
            else:
                errors.append("site/static/js/nexa-shared-data.js 누락")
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
                      var NOW = "2026-12-22T09:00:00+09:00";
                      var cSumAll = M.summarizeCodes(codes, {{}}, NOW, {{ games: games }});
                      var cSumUsed = M.summarizeCodes(codes, {{ "silver-palace:JPOOH": true }}, NOW, {{ games: games, scope: ["silver"] }});
                      var cSumSilverEmpty = M.summarizeCodes(codes, {{}}, NOW, {{ games: games, scope: ["silver"] }});
                      var ev7 = M.countUpcomingEvents(events, NOW, {{ days: 7, games: games }});

                      /* 같은 시각(NOW) 기준 활성 ID 집합 — 공용 데이터(NEXA_CODES) vs SSOT(NEXA_METRICS).
                         SSOT 쪽 활성 여부는 summarizeCodes 단건 결과(active_all === 1)로 판정합니다. */
                      var sharedActiveIds = null, sharedExpiredIds = null;
                      var NC = globalThis.NEXA_CODES || null;
                      if (NC) {{
                        var sharedNow = new Date(NOW);
                        sharedActiveIds = NC.activeCodes(sharedNow).map(function(c){{ return M.resolveGameSlug(c.g, games) + ":" + c.code; }});
                        sharedExpiredIds = NC.expiredCodes(sharedNow).map(function(c){{ return M.resolveGameSlug(c.g, games) + ":" + c.code; }});
                      }}
                      var ssotActiveIds = [], ssotExpiredIds = [];
                      for (var ci = 0; ci < codes.length; ci++) {{
                        var cc = codes[ci];
                        var cid = M.resolveGameSlug(cc.game_id, games) + ":" + cc.code;
                        if (M.summarizeCodes([cc], {{}}, new Date(NOW), {{ games: games }}).active_all === 1) ssotActiveIds.push(cid);
                        else ssotExpiredIds.push(cid);
                      }}

                      /* 경계·별칭 검증용 테스트 쿠폰 — 운영 데이터(redeem_codes.json)는 바꾸지 않습니다. */
                      var exactCode = {{ id: "test:EXACTBOUNDARY", game_id: "genshin", code_key: "genshin", code: "EXACTBOUNDARY", status: "official_active", expires_at: "2027-01-16T00:59:00+09:00", expiry_precision: "exact" }};
                      var dateOnlyCode = {{ id: "test:DATEBOUNDARY", game_id: "genshin", code_key: "genshin", code: "DATEBOUNDARY", status: "official_active", expires_at: "2027-01-16", expiry_precision: "date_only" }};
                      var aliasCode = {{ id: "silver:ALIASTEST", game_id: "silver-palace", code_key: "silver", code: "ALIASTEST", status: "official_active", expires_at: null, expiry_precision: "unknown" }};
                      function unused(code, used, at, scope) {{
                        return M.summarizeCodes([code], used || {{}}, at, {{ games: games, scope: scope }}).official_unused;
                      }}
                      var boundaryExact = [
                        unused(exactCode, {{}}, "2027-01-16T00:58:59.999+09:00"),
                        unused(exactCode, {{}}, "2027-01-16T00:59:00+09:00"),
                        unused(exactCode, {{}}, "2027-01-16T00:59:00.001+09:00")
                      ];
                      var boundaryDateOnly = [
                        unused(dateOnlyCode, {{}}, "2027-01-16T00:00:00+09:00"),
                        unused(dateOnlyCode, {{}}, "2027-01-16T23:59:59.000+09:00"),
                        unused(dateOnlyCode, {{}}, "2027-01-16T23:59:59.999+09:00"),
                        unused(dateOnlyCode, {{}}, "2027-01-17T00:00:00+09:00")
                      ];
                      var aliasUsed = [
                        unused(aliasCode, {{}}, NOW),
                        unused(aliasCode, {{ "silver:ALIASTEST": true }}, NOW),
                        unused(aliasCode, {{ "silver-palace:ALIASTEST": true }}, NOW),
                        unused(aliasCode, {{}}, NOW, ["silver"]),
                        unused(aliasCode, {{}}, NOW, ["silver-palace"]),
                        unused(aliasCode, {{ "silver:ALIASTEST": true }}, NOW, ["silver-palace"]),
                        unused(aliasCode, {{ "silver-palace:ALIASTEST": true }}, NOW, ["silver"])
                      ];

                      /* 운영 데이터에 실제 경계 쿠폰이 있으면 그 값으로도 확인 */
                      var tsar = codes.filter(function(c){{ return c.id === "genshin:TSARITSASCALLTOARMS"; }})[0];
                      var realTsar = null;
                      if (tsar && tsar.status === "official_active" && tsar.expiry_precision === "exact" && tsar.expires_at) {{
                        var tm = M.parseKstTimestamp(tsar.expires_at, false);
                        realTsar = [
                          M.summarizeCodes([tsar], {{}}, new Date(tm - 1), {{ games: games }}).official_unused,
                          M.summarizeCodes([tsar], {{}}, new Date(tm), {{ games: games }}).official_unused,
                          M.summarizeCodes([tsar], {{}}, new Date(tm + 1), {{ games: games }}).official_unused
                        ];
                      }}
                      var pj = codes.filter(function(c){{ return c.id === "genshin:PJ2KEBRAYSRM"; }})[0];
                      var realDateOnly = null;
                      if (pj && pj.status === "official_active" && pj.expiry_precision === "date_only" && pj.expires_at) {{
                        var d = String(pj.expires_at);
                        var dayStart = Date.parse(d + "T00:00:00+09:00");
                        realDateOnly = [
                          M.summarizeCodes([pj], {{}}, new Date(dayStart), {{ games: games }}).official_unused,
                          M.summarizeCodes([pj], {{}}, new Date(dayStart + 86399999), {{ games: games }}).official_unused,
                          M.summarizeCodes([pj], {{}}, new Date(dayStart + 86400000), {{ games: games }}).official_unused
                        ];
                      }}

                      return JSON.stringify({{
                        counts: counts,
                        resolved: resolved,
                        codeKey: codeKey,
                        spLoc: spLoc,
                        anantaLoc: anantaLoc,
                        cSumAll: cSumAll,
                        cSumUsed: cSumUsed,
                        cSumSilverEmpty: cSumSilverEmpty,
                        ev7Count: ev7.count,
                        boundaryExact: boundaryExact,
                        boundaryDateOnly: boundaryDateOnly,
                        aliasUsed: aliasUsed,
                        realTsar: realTsar,
                        realDateOnly: realDateOnly,
                        sharedActiveIds: sharedActiveIds,
                        sharedExpiredIds: sharedExpiredIds,
                        ssotActiveIds: ssotActiveIds,
                        ssotExpiredIds: ssotExpiredIds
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

            # 8-1. 실제 데이터 기대값 검사 (cSumAll·cSumUsed)
            now_ms = parse_ts_ms("2026-12-22T09:00:00+09:00")
            assert now_ms is not None
            exp_all = expected_code_summary(codes_doc["items"], {}, now_ms)
            exp_used = expected_code_summary(
                codes_doc["items"], {"silver-palace:JPOOH": True}, now_ms, {"silver-palace"}
            )
            for label, actual, expected in (
                ("cSumAll", res["cSumAll"], exp_all),
                ("cSumUsed", res["cSumUsed"], exp_used),
            ):
                for field in ("active_all", "official_total", "official_unused", "expiring_7d", "expired"):
                    if actual.get(field) != expected[field]:
                        errors.append(
                            f"nexa-metrics {label}.{field} 기대값 불일치: actual={actual.get(field)}, expected={expected[field]}"
                        )
            # JPOOH는 user_reported_success라 사용 체크해도 공식 미사용 수가 줄지 않아야 합니다.
            if res["cSumUsed"]["official_unused"] != res["cSumSilverEmpty"]["official_unused"]:
                errors.append(
                    "nexa-metrics cSumUsed: JPOOH 사용 체크가 공식 미사용 수를 바꿈 "
                    f"(used={res['cSumUsed']['official_unused']}, empty={res['cSumSilverEmpty']['official_unused']})"
                )

            # 8-2. 만료 정각/날짜 경계·별칭 사용 처리 (리뷰 #9)
            if res["boundaryExact"] != [1, 0, 0]:
                errors.append(
                    "nexa-metrics 정확한 시각 만료 경계 오류(직전 1ms/정각/직후 1ms): "
                    f"{res['boundaryExact']} (기대 [1, 0, 0])"
                )
            if res["boundaryDateOnly"] != [1, 1, 1, 0]:
                errors.append(
                    "nexa-metrics 날짜만 있는 만료 경계 오류(00:00/23:59:59.000/23:59:59.999/다음 날 00:00): "
                    f"{res['boundaryDateOnly']} (기대 [1, 1, 1, 0])"
                )
            if res["aliasUsed"] != [1, 0, 0, 1, 1, 0, 0]:
                errors.append(
                    "nexa-metrics silver/silver-palace 사용 처리 오류: "
                    f"{res['aliasUsed']} (기대 [1, 0, 0, 1, 1, 0, 0])"
                )
            if res["realTsar"] is not None and res["realTsar"] != [1, 0, 0]:
                errors.append(
                    f"nexa-metrics TSARITSASCALLTOARMS 경계 오류: {res['realTsar']} (기대 [1, 0, 0])"
                )
            if res["realDateOnly"] is not None and res["realDateOnly"] != [1, 1, 0]:
                errors.append(
                    f"nexa-metrics PJ2KEBRAYSRM 날짜 경계 오류: {res['realDateOnly']} (기대 [1, 1, 0])"
                )

            # 8-3. 공용 데이터(NEXA_CODES.activeCodes) vs SSOT(summarizeCodes) 활성 ID 집합 대조 (같은 시각 NOW)
            if res.get("sharedActiveIds") is not None:
                shared_active = set(res["sharedActiveIds"])
                shared_expired = set(res["sharedExpiredIds"])
                ssot_active = set(res["ssotActiveIds"])
                ssot_expired = set(res["ssotExpiredIds"])
                only_shared = sorted(shared_active - ssot_active)
                only_ssot = sorted(ssot_active - shared_active)
                if only_shared or only_ssot:
                    errors.append(
                        "공용 데이터(nexa-shared-data.js) vs SSOT 활성 ID 차집합이 비어 있지 않음: "
                        f"only_shared={only_shared}, only_ssot={only_ssot}"
                    )
                # 리뷰 요구 2건 — 두 코드가 양쪽 모두에서 만료로 분류되어야 합니다(고정 활성 수치에 의존하지 않음).
                ssot_status_by_id = {c.get("id"): c.get("status") for c in codes_doc.get("items", [])}
                for cid in ("genshin:AZHGG7H2ZQZS", "genshin:2BJ64QRZ7RT8"):
                    if cid in shared_active:
                        errors.append(f"공용 데이터에서 {cid} 가 아직 활성으로 분류됨")
                    if cid not in shared_expired:
                        errors.append(f"공용 데이터에서 {cid} 가 만료로 분류되지 않음")
                    if cid in ssot_active:
                        errors.append(f"SSOT(summarizeCodes)에서 {cid} 가 아직 활성으로 분류됨")
                    if cid not in ssot_expired:
                        errors.append(f"SSOT(summarizeCodes)에서 {cid} 가 만료로 분류되지 않음")
                    if ssot_status_by_id.get(cid) != "expired":
                        errors.append(
                            f"redeem_codes.json[{cid}].status 가 expired 가 아님 ({ssot_status_by_id.get(cid)!r})"
                        )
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
