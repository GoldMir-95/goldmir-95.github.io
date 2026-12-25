#!/usr/bin/env python3
"""123-A — NEXA 주력 4대 게임(LoL 증바람 · TFT · 포켓몬 챔피언스 · 아크 레이더스) 데이터 무결성 점검.

    python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26
    python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 --json
    python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 --md
    python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 --strict

설계 원칙
  · 각 허브의 인라인 JSON 한 곳만 읽습니다 — site/extra/{lol,tft,pokemon,arc-raiders}/index.html 의
    <script id="{lol,tft,pkm,arc}-data" type="application/json"> 블록. 표준 라이브러리만 사용합니다.
  · 리딤 코드는 site/static/js/nexa-shared-data.js(SSOT)의 ACTIVE/EXPIRED 중 이 4개 게임 몫만 봅니다.
    117-A 의 scripts/unverified_code_audit.py 파서·만료 계산을 그대로 재사용합니다(규칙은 별도).
  · 기본은 리포트 전용(항상 exit 0). `--strict` 도 **구조 오류(error)** 가 있을 때만 exit 2 입니다
    (기준일 해석 불가·중복 ID·필수 필드 누락·빈 값·허용값 밖·상성 배수 이상치·URL 형식 오류·만료 코드 활성 잔존).
    기준일 경과·공식 출처 부재·교차 참조 누락·D-7 임박·미검증 코드는 strict 에서도 실패로 바꾸지 않습니다.
  · 기준일은 `--as-of` 로 고정합니다(생략 시 지금 KST). CI(check_build.py · workflow)는 이 스크립트를 호출하지 않습니다.

규칙
  G1  basis_stale              기준일 경과: 14일 초과 info · 21일 초과 warn                       info/warn
  G2  basis_date_invalid       기준일 필드가 없거나 해석 불가                                       error
  G3  basis_future             기준일이 기준 시각보다 미래                                            error
  D1  duplicate_id             목록 안 중복 ID/이름(키)                                              error
  F1  required_field           레코드 필수 필드 누락                                                  error
  F2  empty_field              필수 값이 빈 문자열·빈 배열                                            error
  F3  dangling_reference       다른 목록을 가리키는 이름·ID가 대상 목록에 없음                        warn
  F4  invalid_value            허용값 밖(등급·티어·탄약·색상·숫자 시작 안 함 등)                       error
  F5  inconsistent_pair        서로 짝인 필드가 어긋남(예: LoL nerf 라벨과 mod 값)                     warn
  F6  optional_missing         수치가 원래 이중 모드인 등 '수치 없음'으로 화면에 명시된 결측             info
  T1  type_multiplier_outlier  포켓몬 상성 배수가 {0, 0.5, 1, 2} 밖                                   error
  T2  type_chart_shape         포켓몬 상성표가 18타입 정사각 행렬이 아님                                error
  C1  coupon_dday              이 4개 게임 활성 쿠폰이 D-7 이내 만료(D-3 이하 warn, 그 밖 info)       info/warn
  C2  coupon_unverified        활성 쿠폰이 s=reported(제보만) — 공식 승격 금지 안내                     info
  C3  coupon_expired_active    활성 목록인데 만료일이 지남                                            error
  C4  coupon_duplicate         같은 게임+코드가 ACTIVE/EXPIRED 전체에서 2회 이상                        error
  S1  source_url_invalid       출처 URL 형식 오류(스킴·호스트 없음, 공백 등)                            error
  S2  source_official_missing  공식 도메인 출처가 하나도 없음                                           warn
  S3  source_missing           출처 URL 이 하나도 없음                                                  error
  S4  source_legacy            레거시 저장소·경로 링크(GoldMir-95/Partner · /Partner/)                  warn
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import unverified_code_audit as coupon_rules  # noqa: E402  — 117-A 공용 파서·만료 계산 재사용

KST = timezone(timedelta(hours=9))
D7 = 7
D3 = 3
FRESH_INFO = 14
FRESH_WARN = 21
LEVEL_ORDER = {"error": 0, "warn": 1, "info": 2}

HUBS = {
    "lol": {"label": "LoL 증바람", "file": "site/extra/lol/index.html", "script": "lol-data"},
    "tft": {"label": "TFT", "file": "site/extra/tft/index.html", "script": "tft-data"},
    "pokemon": {"label": "포켓몬 챔피언스", "file": "site/extra/pokemon/index.html", "script": "pkm-data"},
    "arc-raiders": {"label": "아크 레이더스", "file": "site/extra/arc-raiders/index.html", "script": "arc-data"},
}
COUPON_GAMES = {"lol", "tft", "pokemon", "arc-raiders"}
SHARED = "site/static/js/nexa-shared-data.js"

# 공식 도메인: 게임사 공식 사이트·공식 이스포츠·공식 CDN·공식 지원
OFFICIAL_HOST = re.compile(
    r"(^|\.)(leagueoflegends\.com|lolesports\.com|riotgames\.com|pokemon-home\.com|"
    r"pokemonkorea\.co\.kr|pokemon\.com|arcraiders\.com|embark\.games)$",
    re.I,
)
LEGACY_MARKERS = ("GoldMir-95/Partner", "/Partner/")
URL_RE = re.compile(r"^https?://[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9-]+)+(?::\d+)?(?:/[^\s\"'<>]*)?$")

LOL_GRADES = {"프리즘", "골드", "실버"}
LOL_TIERS = {"S+", "S", "A", "B", "C", "D"}
LOL_AUG_REQUIRED = ["name", "grade", "effect", "pick", "tier", "cat", "active", "patch", "source"]
LOL_CHAMP_REQUIRED = ["id", "en", "name", "role", "tier", "bestAug", "mod", "square", "runes", "skillOrder", "builds"]
LOL_MOD_KEYS = {"dealt", "taken", "haste", "heal"}

TFT_DECK_REQUIRED = ["id", "name", "tier", "tempo", "lv", "carry", "traits", "stats", "units", "src"]
TFT_UNIT_REQUIRED = ["n", "cid", "c", "items", "pos"]  # star 는 2·3성 표시용 선택 · items 빈 배열 허용
TFT_STAT_KEYS = ["avg", "top4", "pick", "games"]
TFT_ITEM_REQUIRED = ["n", "a", "b", "i", "e"]
TFT_AUG_REQUIRED = ["n", "g", "t", "e"]
TFT_PATCH_REQUIRED = ["currentVersion", "sampleVersion", "since", "checked"]
DECK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
POS_RE = re.compile(r"^\d-\d$")

PKM_TYPES_COUNT = 18
PKM_MULTIPLIERS = {0, 0.5, 1, 2}
PKM_META_REQUIRED = ["season", "reg", "regPeriod", "official", "officialCount", "commRange", "commTeams", "commDoubles", "tour"]
PKM_MON_REQUIRED = ["k", "id", "en", "ko", "t", "s"]
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

ARC_AMMO = {"light", "medium", "heavy", "energy", "shotgun", "launcher"}
ARC_GRADES = {"S", "A", "B", "C"}
ARC_PVP_GRADES = {"S", "A", "B", "C", "✗"}
ARC_WEAPON_REQUIRED = ["n", "cls", "ammo", "rar", "mode", "dmg", "rpm", "mag", "head", "pvp", "pve", "slots", "note", "one"]
ARC_ARC_REQUIRED = ["n", "k", "cat", "weak", "tip", "drop", "xp"]
ARC_MAP_REQUIRED = ["n", "ko", "rounds", "dur", "tip"]
ARC_RAR = {"Common", "Uncommon", "Rare", "Epic", "Legendary"}
NUM_START = re.compile(r"^\d")


# --------------------------------------------------------------------------- #
# 시각·날짜
# --------------------------------------------------------------------------- #
def parse_as_of(text: str | None) -> datetime:
    """'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM' / ISO 문자열 → KST aware datetime. 생략 시 지금 KST."""
    return coupon_rules.parse_as_of(text)


def fmt_as_of(now: datetime) -> str:
    n = now.astimezone(KST)
    return f"{n.year:04d}-{n.month:02d}-{n.day:02d} {n.hour:02d}:{n.minute:02d} KST"


def _date_of(text: object) -> date | None:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(text or "").strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
# 로딩
# --------------------------------------------------------------------------- #
def extract_json_block(html: str, script_id: str) -> dict:
    m = re.search(
        r'<script id="' + re.escape(script_id) + r'" type="application/json">(.*?)</script>', html, re.S
    )
    if not m:
        raise ValueError(f"#{script_id} JSON 블록을 찾지 못했습니다")
    obj = json.loads(m.group(1))
    if not isinstance(obj, dict):
        raise ValueError(f"#{script_id} JSON 최상위가 객체가 아닙니다")
    return obj


def _anchor_links(html: str) -> list[str]:
    body = re.sub(r"<script\b.*?</script>", "", html, flags=re.S | re.I)
    out = []
    for m in re.finditer(r'<a\b[^>]*\bhref="(https?://[^"]+)"', body, flags=re.I):
        out.append(m.group(1).replace("&amp;", "&").strip())
    return out


def load_games(root: Path | None = None) -> dict:
    base = Path(root or ROOT)
    games: dict[str, dict] = {}
    for slug, meta in HUBS.items():
        path = base / meta["file"]
        html = path.read_text(encoding="utf-8")
        games[slug] = {"html": html, "data": extract_json_block(html, meta["script"])}
    return games


def load_coupons(root: Path | None = None) -> dict:
    base = Path(root or ROOT)
    return coupon_rules.load_shared_data(base / SHARED)


# --------------------------------------------------------------------------- #
# 공통 헬퍼
# --------------------------------------------------------------------------- #
def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_empty(v: object) -> bool:
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, (list, dict)) and len(v) == 0)


def _host(url: str) -> str:
    m = re.match(r"^https?://([^/?#:]+)", url.strip())
    return m.group(1).lower() if m else ""


def _is_official_host(host: str) -> bool:
    # wiki.leagueoflegends.com 은 리그 위키(커뮤니티)라 공식 도메인에서 뺀다.
    if host.startswith("wiki."):
        return False
    return bool(OFFICIAL_HOST.search(host))


def _source_hosts(urls: list[str]) -> set[str]:
    return {_host(u) for u in urls if _host(u)}


def _json_sources(slug: str, data: dict) -> list[str]:
    """허브 인라인 JSON 안에 적힌 출처 URL만 추출."""
    out: list[str] = []
    if slug == "lol":
        for s in (data.get("dataChecked") or {}).get("sources") or []:
            if isinstance(s, dict) and s.get("url"):
                out.append(str(s["url"]))
    elif slug == "tft":
        for d in data.get("decks") or []:
            if isinstance(d, dict) and d.get("src"):
                out.append(str(d["src"]))
    elif slug == "pokemon":
        for s in data.get("sources") or []:
            if isinstance(s, (list, tuple)) and len(s) >= 3:
                out.append(str(s[2]))
    return out


def _dedupe(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# --------------------------------------------------------------------------- #
# 게임별 점검
# --------------------------------------------------------------------------- #
def _check_required(records: list, required: list[str], add, game: str, coll: str, name_fn,
                    allow_empty: tuple[str, ...] = ()) -> None:
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            add("F1", "error", f"{coll}[{i}] 레코드가 객체가 아님", game=game, collection=coll)
            continue
        where = name_fn(rec, i)
        for key in required:
            if key not in rec or rec[key] is None:
                add("F1", "error", f"{coll} {where} — 필수 필드 누락: {key}", game=game, collection=coll, field=key, item=where)
                continue
            if key in allow_empty:
                continue
            if key in ("active", "pick", "range", "rounds", "id", "star") and isinstance(rec[key], (int, float)):
                continue
            if _is_empty(rec[key]):
                add("F2", "error", f"{coll} {where} — 필수 값이 빔: {key}", game=game, collection=coll, field=key, item=where)


def _check_duplicates(items: list[str], add, game: str, coll: str, label: str = "ID") -> None:
    seen: dict[str, int] = {}
    for x in items:
        seen[x] = seen.get(x, 0) + 1
    for x, n in seen.items():
        if n > 1:
            add("D1", "error", f"{coll} {label} 중복: '{x}' × {n}", game=game, collection=coll, item=x, count=n)


def _basis(now: datetime, basis_date: date | None, add, game: str, raw: object) -> dict:
    today = now.astimezone(KST).date()
    if basis_date is None:
        add("G2", "error", f"기준일을 해석할 수 없음: {raw!r}", game=game)
        return {"basis_date": None, "basis_age_days": None}
    age = (today - basis_date).days
    if age < 0:
        add("G3", "error", f"기준일 {basis_date.isoformat()} 이 기준 시각보다 미래", game=game, age_days=age)
    elif age > FRESH_WARN:
        add("G1", "warn", f"기준일 {basis_date.isoformat()} — {age}일 경과(>{FRESH_WARN}일)", game=game, age_days=age)
    elif age > FRESH_INFO:
        add("G1", "info", f"기준일 {basis_date.isoformat()} — {age}일 경과(>{FRESH_INFO}일)", game=game, age_days=age)
    return {"basis_date": basis_date.isoformat(), "basis_age_days": age}


def _check_sources(slug: str, html: str, data: dict, add, coupon_srcs: list[str] | None = None) -> dict:
    json_urls = _json_sources(slug, data)
    html_urls = _anchor_links(html)
    all_urls = _dedupe(json_urls + html_urls + list(coupon_srcs or []))
    for u in all_urls:
        if not URL_RE.match(u) or " " in u:
            add("S1", "error", f"출처 URL 형식 오류: {u[:120]!r}", game=slug, url=u[:200])
    if not all_urls:
        add("S3", "error", "출처 URL 이 하나도 없음", game=slug)
    hosts = _source_hosts([u for u in all_urls if URL_RE.match(u)])
    official = sorted(h for h in hosts if _is_official_host(h))
    if all_urls and not official:
        add("S2", "warn", "공식 도메인 출처가 하나도 없음(집계·커뮤니티 사이트만)", game=slug, hosts=sorted(hosts)[:8])
    legacy = [u for u in all_urls if any(mk in u for mk in LEGACY_MARKERS)]
    for u in legacy:
        add("S4", "warn", f"레거시 저장소·경로 링크: {u}", game=slug, url=u)
    return {
        "total": len(all_urls),
        "json": len(_dedupe(json_urls)),
        "html": len(_dedupe(html_urls)),
        "official_hosts": official,
        "legacy": legacy,
    }


def _check_lol(d: dict, now: datetime, add) -> dict:
    g = "lol"
    dc = d.get("dataChecked") or {}
    basis = _basis(now, _date_of(dc.get("date")), add, g, dc.get("date"))

    augs = d.get("augments") or []
    champs = d.get("champs") or []
    solo = d.get("solo") or []
    lck = d.get("lck") or []

    # 필수 필드·빈 값
    _check_required(augs, LOL_AUG_REQUIRED, add, g, "augments", lambda r, i: f"'{r.get('name') or i}'")
    _check_required(champs, LOL_CHAMP_REQUIRED, add, g, "champs", lambda r, i: f"'{r.get('id') or i}'")

    # 중복
    _check_duplicates([str(a.get("name") or "") for a in augs], add, g, "augments", "증강 이름")
    _check_duplicates([str(c.get("id") or "") for c in champs], add, g, "champs", "챔피언 id")
    _check_duplicates([str(c.get("name") or "") for c in champs], add, g, "champs", "챔피언 이름")
    _check_duplicates([str(s.get("id") or "") for s in solo], add, g, "solo", "솔로랭크 id")

    # 허용값
    grades = {"프리즘": 0, "골드": 0, "실버": 0}
    tiers = {"S": 0, "A": 0, "B": 0, "C": 0, "D": 0}
    patches = set()
    for a in augs:
        nm = a.get("name")
        if a.get("grade") not in LOL_GRADES:
            add("F4", "error", f"augments '{nm}' — 알 수 없는 등급 {a.get('grade')!r}", game=g, item=nm)
        else:
            grades[a["grade"]] += 1
        if a.get("tier") not in LOL_TIERS:
            add("F4", "error", f"augments '{nm}' — 알 수 없는 티어 {a.get('tier')!r}", game=g, item=nm)
        else:
            tiers[a["tier"]] = tiers.get(a["tier"], 0) + 1
        if not _is_num(a.get("pick")) or not (0 <= float(a["pick"]) <= 100):
            add("F4", "error", f"augments '{nm}' — 픽률이 수치(0~100)가 아님: {a.get('pick')!r}", game=g, item=nm)
        if a.get("patch"):
            patches.add(str(a["patch"]))
        if not isinstance(a.get("active"), bool):
            add("F4", "error", f"augments '{nm}' — active 가 불리언이 아님", game=g, item=nm)

    # 교차 참조·짝 필드
    aug_names = {str(a.get("name") or "") for a in augs}
    champ_ids = {str(c.get("id") or "") for c in champs}
    for c in champs:
        cid = c.get("id")
        if c.get("bestAug") and c["bestAug"] not in aug_names:
            add("F3", "warn", f"champs '{cid}' bestAug '{c['bestAug']}' 이 증강 목록에 없음", game=g, item=cid)
        for key in ("augScores", "augWhy"):
            for k in (c.get(key) or {}).keys():
                if k not in aug_names:
                    add("F3", "warn", f"champs '{cid}' {key} 참조 '{k}' 이 증강 목록에 없음", game=g, item=cid)
        for grp in ("hard", "easy"):
            for e in ((c.get("counters") or {}).get(grp) or []):
                if e.get("id") not in champ_ids:
                    add("F3", "warn", f"champs '{cid}' 카운터 {grp} '{e.get('id')}' 이 24챔피언 풀에 없음", game=g, item=cid)
    # mod 키·nerf 짝
    for c in champs:
        cid = c.get("id")
        mod = c.get("mod")
        if not isinstance(mod, dict):
            continue
        if set(mod.keys()) != LOL_MOD_KEYS:
            add("F4", "error", f"champs '{cid}' mod 키가 {sorted(LOL_MOD_KEYS)} 와 다름: {sorted(mod.keys())}", game=g, item=cid)
        has_mod = any(v is not None for v in mod.values())
        nerf = str(c.get("nerf") or "").strip()
        if nerf and not has_mod:
            add("F5", "warn", f"champs '{cid}' nerf 라벨 '{nerf}' 이 있는데 mod 값이 모두 비어 있음", game=g, item=cid)
        if not nerf and has_mod:
            add("F5", "warn", f"champs '{cid}' mod 값이 있는데 nerf 라벨이 비어 있음", game=g, item=cid)

    if patches and dc.get("patch") and patches != {str(dc["patch"])}:
        add("F5", "warn", f"증강 patch 값 {sorted(patches)} 이 dataChecked.patch {dc.get('patch')!r} 와 다름", game=g)
    if d.get("version") and d.get("cdn") and str(d["version"]) not in str(d["cdn"]):
        add("F5", "warn", f"version {d['version']!r} 이 cdn {d['cdn']!r} 과 어긋남", game=g)

    basis.update({
        "patch": dc.get("patch"),
        "version": d.get("version"),
        "counts": {
            "augments": len(augs), "champs": len(champs), "solo": len(solo), "lck": len(lck),
            "grades": grades, "aug_tiers": tiers,
            "mod_verified": sum(1 for c in champs if c.get("nerf")),
        },
    })
    return basis


def _check_tft(d: dict, now: datetime, add) -> dict:
    g = "tft"
    patch = d.get("patch") or {}
    _check_required([patch], TFT_PATCH_REQUIRED, add, g, "patch", lambda r, i: "")
    basis = _basis(now, _date_of(patch.get("checked")), add, g, patch.get("checked"))

    decks = d.get("decks") or []
    items = d.get("items") or []
    comps = d.get("components") or []
    augs = d.get("augments") or []
    augfit = d.get("augFit") or []

    _check_required(decks, TFT_DECK_REQUIRED, add, g, "decks", lambda r, i: f"'{r.get('id') or i}'")
    _check_required(items, TFT_ITEM_REQUIRED, add, g, "items", lambda r, i: f"'{r.get('n') or i}'")
    _check_required(comps, ["k", "n", "s", "stat"], add, g, "components", lambda r, i: f"'{r.get('k') or i}'")
    _check_required(augs, TFT_AUG_REQUIRED, add, g, "augments", lambda r, i: f"'{r.get('n') or i}'")

    # 중복
    _check_duplicates([str(x.get("id") or "") for x in decks], add, g, "decks", "덱 id")
    _check_duplicates([str(x.get("name") or "") for x in decks], add, g, "decks", "덱 이름")
    _check_duplicates([str(x.get("n") or "") for x in items], add, g, "items", "아이템 이름")
    _check_duplicates([str(x.get("k") or "") for x in comps], add, g, "components", "재료 key")
    _check_duplicates([str(x.get("n") or "") for x in augs], add, g, "augments", "증강 이름")

    comp_keys = {str(x.get("k") or "") for x in comps}
    item_names = {str(x.get("n") or "") for x in items}
    aug_names = {str(x.get("n") or "") for x in augs}
    deck_names = {str(x.get("name") or "") for x in decks}

    for x in decks:
        did = x.get("id")
        if not DECK_ID_RE.match(str(did or "")):
            add("F4", "error", f"decks '{did}' — id 가 슬러그 형식이 아님", game=g, item=did)
        if x.get("tier") not in {"S", "A", "B", "C", "D"}:
            add("F4", "error", f"decks '{did}' — 알 수 없는 티어 {x.get('tier')!r}", game=g, item=did)
        stats = x.get("stats") or {}
        for k in TFT_STAT_KEYS:
            if k not in stats or _is_empty(stats.get(k)):
                add("F1", "error", f"decks '{did}' stats.{k} 누락", game=g, item=did, field=f"stats.{k}")
        if not str(x.get("src") or "").startswith("http"):
            add("S1", "error", f"decks '{did}' src 가 http(s) URL 이 아님: {x.get('src')!r}", game=g, item=did)
        unit_names = []
        for u in x.get("units") or []:
            if not isinstance(u, dict):
                continue
            for k in TFT_UNIT_REQUIRED:
                if k not in u or u[k] is None:
                    add("F1", "error", f"decks '{did}' 유닛 '{u.get('n')}' — 필수 필드 누락: {k}", game=g, item=did, field=k)
                elif k != "items" and _is_empty(u[k]):
                    add("F2", "error", f"decks '{did}' 유닛 '{u.get('n')}' — 필수 값이 빔: {k}", game=g, item=did, field=k)
            if "star" in u and (not isinstance(u["star"], int) or isinstance(u["star"], bool) or not (1 <= u["star"] <= 3)):
                add("F4", "error", f"decks '{did}' 유닛 '{u.get('n')}' — star {u['star']!r} (1~3만 허용)", game=g, item=did)
            if u.get("pos") and not POS_RE.match(str(u["pos"])):
                add("F4", "error", f"decks '{did}' 유닛 '{u.get('n')}' — pos 형식 {u['pos']!r}", game=g, item=did)
            for it in (u.get("items") or []) + (u.get("itemAlt") or []):
                if it not in item_names:
                    add("F3", "warn", f"decks '{did}' 유닛 '{u.get('n')}' 아이템 '{it}' 이 아이템 목록에 없음", game=g, item=did)
            unit_names.append(str(u.get("n") or ""))
        _check_duplicates(unit_names, add, g, f"decks '{did}' units", "유닛")

    for it in items:
        for side in ("a", "b"):
            if it.get(side) not in comp_keys:
                add("F3", "warn", f"items '{it.get('n')}' {side}={it.get(side)!r} 이 재료 목록에 없음", game=g, item=it.get("n"))

    # 증강 궁합(augFit) 교차 참조
    for f in augfit:
        dk = f.get("deck")
        if dk and dk not in deck_names:
            add("F3", "warn", f"augFit 덱 '{dk}' 이 현재 덱 11종에 없음(링크 없이 표시됨)", game=g, item=dk)
        for a in f.get("augs") or []:
            if a not in aug_names:
                add("F3", "warn", f"augFit '{dk}' 증강 '{a}' 이 증강 목록(20종)에 없음", game=g, item=a)

    basis.update({
        "patch": patch.get("currentVersion"),
        "sample_version": patch.get("sampleVersion"),
        "since": patch.get("since"),
        "basis_checked": patch.get("checked"),
        "counts": {
            "decks": len(decks), "items": len(items), "components": len(comps),
            "augments": len(augs), "augFit": len(augfit),
        },
    })
    return basis


def _check_pokemon(d: dict, now: datetime, add) -> dict:
    g = "pokemon"
    meta = d.get("meta") or {}
    _check_required([meta], PKM_META_REQUIRED, add, g, "meta", lambda r, i: "")
    basis = _basis(now, _date_of(meta.get("official")), add, g, meta.get("official"))

    types = d.get("types") or []
    chart = d.get("chart") or {}
    mons = d.get("mons") or []
    sources = d.get("sources") or []

    type_names = [str(t.get("ko") or "") for t in types if isinstance(t, dict)]
    _check_duplicates(type_names, add, g, "types", "타입 이름")
    if len(types) != PKM_TYPES_COUNT:
        add("T2", "error", f"타입이 {PKM_TYPES_COUNT}종이 아님: {len(types)}", game=g)
    for t in types:
        if not COLOR_RE.match(str(t.get("color") or "")):
            add("F4", "error", f"types '{t.get('ko')}' — 색상 형식 오류 {t.get('color')!r}", game=g, item=t.get("ko"))
    tset = set(type_names)

    # 상성표 18x18 · 배수 이상치
    rows, cols = set(map(str, chart.keys())), set()
    outlier, cell_count = [], 0
    for a, row in chart.items():
        if not isinstance(row, dict):
            add("T2", "error", f"chart 행 '{a}' 이 객체가 아님", game=g)
            continue
        cols |= set(map(str, row.keys()))
        for b, v in row.items():
            cell_count += 1
            if not _is_num(v) or float(v) not in PKM_MULTIPLIERS:
                outlier.append(f"{a}→{b}={v!r}")
    if rows != tset or cols != tset or len(chart) != len(types) or cell_count != len(types) ** 2:
        add("T2", "error",
            f"상성표가 {len(types)}×{len(types)} 정사각 행렬이 아님 (행 {len(rows)} · 열 {len(cols)} · 칸 {cell_count}) "
            f"· 누락 행 {sorted(tset - rows)[:4]} · 누락 열 {sorted(tset - cols)[:4]}",
            game=g)
    for o in outlier:
        add("T1", "error", f"상성 배수 이상치: {o} (허용 0·0.5·1·2)", game=g, item=o)
    mult_hist = {"0": 0, "0.5": 0, "1": 0, "2": 0}
    for row in chart.values():
        if isinstance(row, dict):
            for v in row.values():
                if _is_num(v) and float(v) in PKM_MULTIPLIERS:
                    mult_hist[str(int(v) if float(v) == int(v) else v)] += 1

    # 몬스터
    _check_required(mons, PKM_MON_REQUIRED, add, g, "mons", lambda r, i: f"'{r.get('k') or i}'")
    _check_duplicates([str(m.get("k") or "") for m in mons], add, g, "mons", "key")
    _check_duplicates([str(m.get("id") or "") for m in mons], add, g, "mons", "도감번호")
    _check_duplicates([str(m.get("ko") or "") for m in mons], add, g, "mons", "한글 이름")
    mon_keys = {str(m.get("k") or "") for m in mons}
    for m in mons:
        k = m.get("k")
        ts = m.get("t") or []
        if not isinstance(ts, list) or not (1 <= len(ts) <= 2) or any(t not in tset for t in ts):
            add("F4", "error", f"mons '{k}' — 타입 배열이 유효하지 않음: {ts!r}", game=g, item=k)
        st = m.get("s") or []
        if not (isinstance(st, list) and len(st) == 6 and all(_is_num(x) for x in st)):
            add("F4", "error", f"mons '{k}' — 종족값 6개 수치가 아님: {st!r}", game=g, item=k)
    # singles·doubles 는 42종 도감 참조, comm·risers 는 전체 사용률 집계라 도감 밖 이름이 정상이다(검사 제외).
    for coll in ("singles", "doubles"):
        for x in d.get(coll) or []:
            if x not in mon_keys:
                add("F3", "warn", f"{coll} 참조 '{x}' 가 몬스터 목록에 없음", game=g, item=str(x))
    for x in d.get("mega") or []:
        if x and x[0] not in mon_keys:
            add("F3", "warn", f"mega 참조 '{x[0]}' 가 몬스터 목록에 없음", game=g, item=x[0])
    for x in d.get("builds") or []:
        if isinstance(x, dict) and x.get("k") not in mon_keys:
            add("F3", "warn", f"builds 참조 '{x.get('k')}' 가 몬스터 목록에 없음", game=g, item=str(x.get("k")))
    for x in d.get("items") or []:
        if x and x[0] not in mon_keys:
            add("F3", "warn", f"items 참조 '{x[0]}' 가 몬스터 목록에 없음", game=g, item=str(x[0]))
    for t in d.get("teams") or []:
        for mem in (t.get("members") or []):
            if mem and mem[0] not in mon_keys:
                add("F3", "warn", f"teams '{t.get('name')}' 멤버 '{mem[0]}' 가 몬스터 목록에 없음", game=g, item=str(mem[0]))
    for x in d.get("landscape") or []:
        if x and x[0] not in tset:
            add("F3", "warn", f"landscape 참조 '{x[0]}' 가 타입 목록에 없음", game=g, item=str(x[0]))

    # 출처 배열 형식 [이름, 설명, URL]
    for i, s in enumerate(sources):
        if not (isinstance(s, (list, tuple)) and len(s) == 3 and all(isinstance(x, str) and x.strip() for x in s)):
            add("F1", "error", f"sources[{i}] 가 [이름, 설명, URL] 3문자열이 아님", game=g, field="sources")

    basis.update({
        "season": meta.get("season"),
        "regulation": meta.get("reg"),
        "reg_period": meta.get("regPeriod"),
        "official_snapshot": meta.get("official"),
        "counts": {
            "types": len(types), "chart_cells": cell_count, "multipliers": mult_hist,
            "mons": len(mons), "singles": len(d.get("singles") or []),
            "doubles": len(d.get("doubles") or []), "comm": len(d.get("comm") or []),
            "teams": len(d.get("teams") or []), "sources": len(sources),
        },
    })
    return basis


def _check_arc(d: dict, html: str, now: datetime, add) -> dict:
    g = "arc-raiders"
    m = re.search(r"(\d+\.\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})\s*기준", html)
    raw = f"{m.group(1)} · {m.group(2)} 기준" if m else None
    basis = _basis(now, _date_of(m.group(2)) if m else None, add, g, raw)

    weapons = d.get("weapons") or []
    arcs = d.get("arc") or []
    maps = d.get("maps") or []

    _check_required(weapons, ARC_WEAPON_REQUIRED, add, g, "weapons", lambda r, i: f"'{r.get('n') or i}'",
                    allow_empty=("slots",))  # slots=[] 는 모드 슬롯 없는 무기(위키 N/A)라 정상
    _check_required(arcs, ARC_ARC_REQUIRED, add, g, "arc", lambda r, i: f"'{r.get('n') or i}'")
    _check_required(maps, ARC_MAP_REQUIRED, add, g, "maps", lambda r, i: f"'{r.get('n') or i}'")

    _check_duplicates([str(x.get("n") or "") for x in weapons], add, g, "weapons", "무기 이름")
    _check_duplicates([str(x.get("n") or "") for x in arcs], add, g, "arc", "ARC 이름")
    _check_duplicates([str(x.get("n") or "") for x in maps], add, g, "maps", "맵 이름")

    range_missing = []
    for w in weapons:
        nm = w.get("n")
        if w.get("ammo") not in ARC_AMMO:
            add("F4", "error", f"weapons '{nm}' — 알 수 없는 탄약 {w.get('ammo')!r}", game=g, item=nm)
        if w.get("rar") not in ARC_RAR:
            add("F4", "error", f"weapons '{nm}' — 알 수 없는 희귀도 {w.get('rar')!r}", game=g, item=nm)
        if w.get("pvp") not in ARC_PVP_GRADES:
            add("F4", "error", f"weapons '{nm}' — 알 수 없는 PvP 등급 {w.get('pvp')!r}", game=g, item=nm)
        if w.get("pve") not in ARC_GRADES:
            add("F4", "error", f"weapons '{nm}' — 알 수 없는 PvE 등급 {w.get('pve')!r}", game=g, item=nm)
        for k in ("dmg", "rpm", "mag", "head"):
            v = w.get(k)
            if not (isinstance(v, str) and NUM_START.match(v.strip())):
                add("F4", "error", f"weapons '{nm}' — {k} 가 숫자로 시작하지 않음: {v!r}", game=g, item=nm)
        if w.get("range") is None:
            range_missing.append(nm)
        elif not _is_num(w.get("range")) or float(w["range"]) <= 0:
            add("F4", "error", f"weapons '{nm}' — range 가 양수가 아님: {w.get('range')!r}", game=g, item=nm)
        if not isinstance(w.get("slots"), list):
            add("F4", "error", f"weapons '{nm}' — slots 가 배열이 아님", game=g, item=nm)
    for nm in range_missing:
        add("F6", "info", f"weapons '{nm}' — 사거리 수치 없음(null, 화면 '— 수치 없음')", game=g, item=nm)

    for mp in maps:
        if not isinstance(mp.get("rounds"), int) or isinstance(mp.get("rounds"), bool) or mp["rounds"] < 0:
            add("F4", "error", f"maps '{mp.get('n')}' — rounds 가 0 이상 정수가 아님: {mp.get('rounds')!r}", game=g, item=mp.get("n"))

    # 스킬 트리 데이터는 현재 허브에 없음(무기·ARC·맵만). 상태만 기록한다.
    has_skills = any(k in d for k in ("skills", "skillTree", "skill_tree"))
    if has_skills:
        add("F1", "error", "skill 트리 데이터가 생겼는데 이 점검의 검증 규칙이 아직 없음", game=g, field="skills")

    basis.update({
        "version": m.group(1) if m else None,
        "online_version": d.get("version"),
        "counts": {
            "weapons": len(weapons), "arc": len(arcs), "maps": len(maps),
            "range_missing": range_missing, "skills_present": has_skills,
        },
    })
    return basis


def _check_coupons(shared: dict, now: datetime, add, d7: int = D7) -> dict:
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    now = now.astimezone(KST)
    today = date(now.year, now.month, now.day)

    active = list(shared.get("active") or [])
    expired = list(shared.get("expired") or [])
    rows = [("active", c) for c in active if c.get("g") in COUPON_GAMES] + \
           [("expired", c) for c in expired if c.get("g") in COUPON_GAMES]

    seen: dict[tuple[str, str], list[str]] = {}
    checked, expiring, unverified = [], [], []
    for bucket, rec in rows:
        g = str(rec.get("g") or "")
        code = str(rec.get("code") or "").strip()
        norm = re.sub(r"\s+", "", code).upper()
        s = str(rec.get("s") or "").strip().lower()
        src = rec.get("src")
        seen.setdefault((g, norm), []).append(bucket)
        if not isinstance(src, str) or not URL_RE.match(src):
            add("S1", "error", f"쿠폰 {g}:{code} 출처 URL 형식 오류: {src!r}", game=g, item=code)
        if bucket == "expired":
            continue
        expiry, date_only, raw = coupon_rules.expiry_of(rec)
        dd = coupon_rules.dday_of(expiry, today)
        entry = {"g": g, "code": code, "s": s, "expiry": raw, "dday": dd}
        checked.append(entry)
        if s == "reported":
            unverified.append(entry)
            add("C2", "info", f"쿠폰 {g}:{code} — 미검증(제보만) 유지 · D-{dd} · {raw}", game=g, item=code, dday=dd)
        if expiry is not None and now > expiry:
            add("C3", "error", f"쿠폰 {g}:{code} — 만료({raw})됐는데 ACTIVE 목록에 남아 있음", game=g, item=code)
            continue
        if dd is not None and 0 <= dd <= d7:
            expiring.append(entry)
            level = "warn" if dd <= D3 else "info"
            add("C1", level, f"쿠폰 {g}:{code} — D-{dd} 만료 임박 · {raw} · s={s}", game=g, item=code, dday=dd)
    for (g, code), buckets in seen.items():
        if len(buckets) > 1:
            add("C4", "error", f"쿠폰 {g}:{code} — 중복 코드({'+'.join(buckets)})", game=g, item=code)
    return {
        "file": shared.get("file", SHARED),
        "verified_at": shared.get("verified_at", ""),
        "games": sorted(COUPON_GAMES),
        "active_total": len(checked),
        "expiring_d7": expiring,
        "unverified": unverified,
        "checked": checked,
    }


# --------------------------------------------------------------------------- #
# 점검
# --------------------------------------------------------------------------- #
def audit(games: dict, shared: dict, now: datetime, d7: int = D7) -> dict:
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    now = now.astimezone(KST)

    findings: list[dict] = []

    def add(rule: str, level: str, message: str, **extra) -> None:
        item = {"rule": rule, "level": level, "message": message}
        item.update({k: v for k, v in extra.items() if v is not None})
        findings.append(item)

    coupon_src_by_game: dict[str, list[str]] = {}
    for bucket in ("active", "expired"):
        for rec in shared.get(bucket) or []:
            if rec.get("g") in COUPON_GAMES and isinstance(rec.get("src"), str):
                coupon_src_by_game.setdefault(rec["g"], []).append(rec["src"])

    result_games: dict[str, dict] = {}
    for slug, meta in HUBS.items():
        entry = games.get(slug) or {}
        html = entry.get("html") or ""
        data = entry.get("data") or {}
        if slug == "lol":
            info = _check_lol(data, now, add)
        elif slug == "tft":
            info = _check_tft(data, now, add)
        elif slug == "pokemon":
            info = _check_pokemon(data, now, add)
        else:
            info = _check_arc(data, html, now, add)
        info["label"] = meta["label"]
        info["file"] = meta["file"]
        info["sources"] = _check_sources(slug, html, data, add, coupon_src_by_game.get(slug))
        result_games[slug] = info

    coupons = _check_coupons(shared, now, add, d7=d7)

    findings.sort(key=lambda f: (LEVEL_ORDER.get(f["level"], 9), f["rule"], f.get("game") or "", f.get("message") or ""))
    summary = {
        "errors": sum(1 for f in findings if f["level"] == "error"),
        "warnings": sum(1 for f in findings if f["level"] == "warn"),
        "info": sum(1 for f in findings if f["level"] == "info"),
    }
    return {
        "as_of": fmt_as_of(now),
        "as_of_date": now.date().isoformat(),
        "games": result_games,
        "coupons": coupons,
        "summary": summary,
        "findings": findings,
    }


def exit_code(report: dict, strict: bool = False) -> int:
    """기본 0(리포트 전용). --strict 는 구조 오류(error)만 exit 2."""
    if strict and report.get("summary", {}).get("errors", 0) > 0:
        return 2
    return 0


# --------------------------------------------------------------------------- #
# 출력
# --------------------------------------------------------------------------- #
def _basis_row(slug: str, g: dict) -> str:
    if slug == "lol":
        ver = f"패치 {g.get('patch')} · DDragon {g.get('version')}"
    elif slug == "tft":
        ver = f"패치 {g.get('patch')} (샘플 {g.get('sample_version')})"
    elif slug == "pokemon":
        ver = f"시즌 {g.get('season')} · 레귤 {g.get('regulation')}"
    else:
        ver = f"버전 {g.get('version')}"
    age = g.get("basis_age_days")
    return f"| {g.get('label')} | `{slug}` | {ver} | {g.get('basis_date')} | {age if age is not None else '—'}일 |"


def render_md(report: dict) -> str:
    out = [
        f"# 4대 게임 데이터 무결성 리포트 · {report['as_of']}",
        "",
        f"- 대상: LoL 증바람 · TFT · 포켓몬 챔피언스 · 아크 레이더스 (각 허브 인라인 JSON + 공용 리딤 코드 SSOT)",
        f"- 결과: error {report['summary']['errors']} · warn {report['summary']['warnings']} · info {report['summary']['info']}",
        "",
        "## 게임별 기준일",
        "| 게임 | slug | 패치·버전 | 기준일 | 경과 |",
        "|---|---|---|---|---|",
    ]
    for slug in HUBS:
        out.append(_basis_row(slug, report["games"][slug]))
    out += [
        "",
        "## 게임별 건수·출처",
        "| 게임 | 건수 | 출처(JSON·HTML·공식 호스트) |",
        "|---|---|---|",
    ]
    for slug in HUBS:
        g = report["games"][slug]
        c = g.get("counts") or {}
        simple = ", ".join(f"{k} {v}" for k, v in c.items() if isinstance(v, (int, float)))
        s = g.get("sources") or {}
        out.append(
            f"| {g['label']} | {simple} | {s.get('total', 0)} ({s.get('json', 0)}·{s.get('html', 0)}) · "
            f"공식 {', '.join(s.get('official_hosts') or []) or '없음'} |"
        )
    cp = report["coupons"]
    out += ["", f"## 이 4개 게임 활성 쿠폰 (SSOT {cp['file']} · {cp['verified_at']})"]
    if cp["checked"]:
        for c in cp["checked"]:
            out.append(f"- {c['g']}:{c['code']} — D-{c['dday']} · {c['expiry']} · s={c['s']}")
    else:
        out.append("- 없음")
    out += ["", "## 발견 항목"]
    if report["findings"]:
        for f in report["findings"]:
            out.append(f"- [{f['level']}] {f['rule']} {f['message']}")
    else:
        out.append("- 없음")
    return "\n".join(out) + "\n"


def render_text(report: dict) -> str:
    s = report["summary"]
    out = [f"4대 게임 데이터 무결성 점검 · {report['as_of']} · error {s['errors']} · warn {s['warnings']} · info {s['info']}"]
    for slug in HUBS:
        g = report["games"][slug]
        out.append(
            f"  {slug}: 기준일 {g.get('basis_date')} ({g.get('basis_age_days')}일 경과) · "
            f"출처 {g['sources']['total']} · 공식 {','.join(g['sources']['official_hosts']) or '없음'}"
        )
    for c in report["coupons"]["checked"]:
        out.append(f"  coupon {c['g']}:{c['code']} D-{c['dday']} {c['expiry']} s={c['s']}")
    for f in report["findings"]:
        out.append(f"  [{f['level']}] {f['rule']} {f['message']}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NEXA 4대 게임 데이터 무결성 점검 (123-A)")
    ap.add_argument("--as-of", default=None, help="기준일/시각 KST (예: '2026-12-26'); 생략 시 지금")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--md", action="store_true", help="Markdown 요약 출력")
    ap.add_argument("--strict", action="store_true", help="구조 오류(error)가 있으면 exit 2")
    ap.add_argument("--d7", type=int, default=D7, help="쿠폰 만료 임박 일수(기본 7)")
    ap.add_argument("--root", default=None, help="테스트용 저장소 루트 경로")
    args = ap.parse_args(argv)

    now = parse_as_of(args.as_of)
    root = Path(args.root) if args.root else ROOT
    games = load_games(root)
    shared = load_coupons(root)
    report = audit(games, shared, now, d7=args.d7)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.md:
        print(render_md(report), end="")
    else:
        print(render_text(report), end="")
    return exit_code(report, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
