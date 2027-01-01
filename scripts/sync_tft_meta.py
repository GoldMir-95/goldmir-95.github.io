#!/usr/bin/env python3
"""NEXA TFT 메타 동기화 파이프라인 (126-A).

무엇을 하는가
-------------
1) 원천 수집(네트워크)
   - Riot Data Dragon 16.24.1 ko_KR
       · data/ko_KR/tft-champion.json  → TFT 전용 유닛 포함 전 챔피언의 cost·tier·공식 아이콘
       · data/ko_KR/champion.json      → 일반 챔피언 초상화(img/champion/<id>.png) 존재 확인
       · data/ko_KR/tft-item.json      → 아이템 id↔한국어 이름 확인
       · data/ko_KR/tft-trait.json     → 시너지(특성) 공식 id·한국어 이름·아이콘(133-A SSOT)
   - OP.GG TFT 추천 조합(공개 HTML)  https://op.gg/ko/tft/meta-trends/comps
       · 조합 45개: 평균 순위·픽률·승률(1등 확률)·순방률·게임 수·3성 표시·유닛
       · 페이지 머리: 분석한 소환사 보드 수·최근 업데이트·패치 라벨
2) 정규화 → data/tft/meta.json (SSOT 스냅샷)
   patch_version / augment_patch / updated_at(KST) / sample_boards /
   decks[*].stats{avg_place, top4_rate, win_rate, pick_rate, games} /
   decks[*].units[*]{cost, star, items, pos, icon} /
   decks[*].traits_meta[]{name, id, icon, icon_url, icon_source, count, count_source, short_label, provisional} /
   traits_meta{<시너지 이름>: {id, name, icon, icon_url, icon_source, decks}} (133-A)
3) 허브 반영(--update-hub) → site/extra/tft/index.html 의 #tft-data 와 표시 확인일 갱신
   214-A: --write --update-hub 시 data/tool-pages.json 의 tft-item-combiner.updated 도 meta.checked 날짜로 자동 갱신
3-B) 257-A 산출물 자동 재적용(258-A) — build_snapshot 직후 scripts/tft_team_code.py · scripts/tft_academy_ssot.py 의
   apply_to_meta 를 그대로 실행한다. 덱 객체를 허브에서 새로 조립하므로 이 단계가 없으면 team_code 11덱과
   9개 SSOT 필드가 다음 OP.GG 동기화에서 증발한다(적용 순서는 계약 §3 과 동일 — 팀 코드 → 9필드).
4) 검증(--check) → 오프라인 일관성 검사(스키마·4대 지표·좌표·아이콘 매핑·허브 일치)

안전장치
--------
- 네트워크 실패(또는 --offline)면 data/tft/sources/ 캐시로 폴백한다. 캐시도 없으면 종료 코드 2.
- 수치를 지어내지 않는다. OP.GG 와 매칭되지 않으면 기존 값을 유지하고 unverified 에 기록한다.
- 이 스크립트는 커밋·푸시·배포를 하지 않는다. 워크플로 초안(docs/126a-sync-tft-meta.workflow.yml → 설치: .github/workflows/sync-tft-meta.yml)도
  수동 workflow_dispatch 로만 돌며, 변경이 있으면 Draft PR 초안만 만든다(자동 병합·배포 금지).

사용 예
-------
  python3 scripts/sync_tft_meta.py                    # 드라이런(라이브 조회 → 무엇이 바뀔지 출력)
  python3 scripts/sync_tft_meta.py --write            # data/tft/meta.json + sources 캐시 갱신
  python3 scripts/sync_tft_meta.py --write --update-hub   # 허브 #tft-data 까지 반영
  python3 scripts/sync_tft_meta.py --offline --write  # 캐시만으로 정규화(네트워크 없음)
  python3 scripts/sync_tft_meta.py --check            # 오프라인 검증(CI·테스트용)
  python3 scripts/sync_tft_meta.py --json             # 기계 판독용 요약
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HUB = ROOT / "site" / "extra" / "tft" / "index.html"
DATA_DIR = ROOT / "data" / "tft"
META_PATH = DATA_DIR / "meta.json"
SOURCES_DIR = DATA_DIR / "sources"
PIPELINE_PATH = ROOT / "data" / "patch-pipeline.json"
TOOL_PAGES_PATH = ROOT / "data" / "tool-pages.json"

# 214-A: --write 재동기화 때 built-in 으로 다시 만들지 않는 audit 확장 키(손 감사·링크 점검 산출).
# build_snapshot 은 audit 를 새로 만들므로, 기존 meta.json 의 이 키들이 사라지지 않도록 보존한다.
REBUILT_AUDIT_KEYS = {"tier_rule", "unverified", "traits"}

KST = timezone(timedelta(hours=9))

DD_BASE = "https://ddragon.leagueoflegends.com"
DD_HOST = "ddragon.leagueoflegends.com"
OPGG_URL = "https://op.gg/ko/tft/meta-trends/comps"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36 NEXA-TFT-Sync/126A")

SCHEMA_VERSION = "1.0"

# 세트 19 프리즘 투어 공식 7코스트 4종(스미치·라칸·소나·내셔 남작). Data Dragon cost=7 이 실제 값이다.
SEVEN_COST_UNITS = {"스미치", "라칸", "소나", "내셔 남작"}
ALLOWED_COSTS = {1, 2, 3, 4, 5, 7}

# 확인일(집계 기준일) 규칙: 평균 등수가 이 값 미만이면 S, 아니면 A (2026-12-20 스냅샷과 같은 규칙).
S_TIER_AVG_LIMIT = 4.30

POS_RE = re.compile(r"^([0-3])-([0-6])$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# 허브와 동일한 TFT 전용 유닛(tft-champion 그룹) 아이콘. DDragon tft-champion.json 의 image.icon 에서 온다.
TFT_ONLY_IDS = ("Smeech", "Alune", "Kobuko")


# --------------------------------------------------------------------------- #
# 유틸
# --------------------------------------------------------------------------- #
class SyncError(RuntimeError):
    pass


def kst_now() -> datetime:
    return datetime.now(KST).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.isoformat()


def fetch_text(url: str, timeout: int = 30) -> str:
    """GET 텍스트. 실패하면 SyncError."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    raise SyncError(f"HTTP {resp.status} {url}")
                raw = resp.read()
                return raw.decode("utf-8-sig", errors="replace")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:  # noqa: PERF203
            last = exc
            time.sleep(0.8 * (attempt + 1))
    raise SyncError(f"요청 실패 {url}: {last}")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# 허브(사이트) 읽기/쓰기
# --------------------------------------------------------------------------- #
SCRIPT_RE = re.compile(
    r'(<script id="tft-data" type="application/json">)(.*?)(</script>)', re.S)


def read_hub(path: Path = HUB) -> tuple[str, dict]:
    text = path.read_text(encoding="utf-8")
    m = SCRIPT_RE.search(text)
    if not m:
        raise SyncError(f"{path}: <script id=\"tft-data\"> 블록을 찾지 못했습니다")
    return text, json.loads(m.group(2))


def dump_hub_data(data: dict) -> str:
    """허브 tft-data 블록과 같은 서식(ensure_ascii=False, indent=2)으로 직렬화."""
    return json.dumps(data, ensure_ascii=False, indent=2)


def write_hub(path: Path, text: str, data: dict) -> None:
    block = dump_hub_data(data)
    new_text, n = SCRIPT_RE.subn(lambda m: m.group(1) + block + m.group(3), text, count=1)
    if n != 1:
        raise SyncError("tft-data 블록 치환 실패")
    path.write_text(new_text, encoding="utf-8")


def hub_ddragon_version(data: dict) -> str:
    m = re.search(r"/cdn/([0-9][0-9.]+)/", str(data.get("dd") or ""))
    if not m:
        raise SyncError("허브 dd 에서 Data Dragon 버전을 찾지 못했습니다")
    return m.group(1)


def hub_item_images(html_text: str) -> dict:
    return json.JSONDecoder().raw_decode(html_text.split("var itemImages = ", 1)[1])[0]


# --------------------------------------------------------------------------- #
# 원천 1 — Data Dragon
# --------------------------------------------------------------------------- #
def fetch_ddragon(version: str) -> dict:
    tft_champ = json.loads(fetch_text(f"{DD_BASE}/cdn/{version}/data/ko_KR/tft-champion.json"))
    champs = json.loads(fetch_text(f"{DD_BASE}/cdn/{version}/data/ko_KR/champion.json"))
    items = json.loads(fetch_text(f"{DD_BASE}/cdn/{version}/data/ko_KR/tft-item.json"))
    traits = json.loads(fetch_text(f"{DD_BASE}/cdn/{version}/data/ko_KR/tft-trait.json"))
    return normalize_ddragon(version, tft_champ, champs, items, traits)


def normalize_ddragon(version: str, tft_champ: dict, champs: dict, items: dict,
                      traits: dict | None = None) -> dict:
    """Data Dragon 원문 → 캐시/정규화용 최소 구조."""
    tft_map: dict[str, dict] = {}
    duplicate_names: dict[str, list] = {}
    for cid, c in (tft_champ.get("data") or {}).items():
        name = c.get("name") or ""
        entry = {
            "id": cid,
            "name": name,
            "cost": c.get("cost"),
            "tier": c.get("tier"),
            "icon": (c.get("image") or {}).get("icon"),
        }
        duplicate_names.setdefault(name, []).append(cid)
        tft_map.setdefault(name, entry)
    dups = {k: v for k, v in duplicate_names.items() if len(v) > 1}
    # 시너지(특성) — Data Dragon tft-trait.json. 시너지 이름(한국어) 기준으로 공식 id·아이콘 파일명을 보관한다.
    trait_map: dict[str, dict] = {}
    trait_dups: dict[str, list] = {}
    for tid, t in ((traits or {}).get("data") or {}).items():
        name = t.get("name") or ""
        entry = {
            "id": tid,
            "name": name,
            "icon": (t.get("image") or {}).get("full") or (t.get("image") or {}).get("icon"),
        }
        trait_dups.setdefault(name, []).append(tid)
        trait_map.setdefault(name, entry)
    return {
        "version": version,
        "tft_champions": tft_map,
        "tft_champion_duplicates": dups,
        "champion_ids": sorted((champs.get("data") or {}).keys()),
        "tft_items": {iid: (it.get("name") or "") for iid, it in (items.get("data") or {}).items()},
        "tft_traits": trait_map,
        "tft_trait_duplicates": {k: v for k, v in trait_dups.items() if len(v) > 1},
    }


def ddragon_cache_path(version: str) -> Path:
    return SOURCES_DIR / f"ddragon_{version}.json"


def ddragon_latest_version() -> str:
    versions = json.loads(fetch_text(f"{DD_BASE}/api/versions.json"))
    if not versions:
        raise SyncError("Data Dragon versions.json 이 비어 있습니다")
    return versions[0]


# --------------------------------------------------------------------------- #
# 원천 2 — OP.GG 추천 조합 페이지 파싱
# --------------------------------------------------------------------------- #
OPGG_STAT_RE = re.compile(
    r"평균 순위 ([\d.]+) 픽률 ([\d.]+) 승률 ([\d.]+)% 순방률 ([\d.]+)% 게임 수 ([\d,]+)")
OPGG_DIFF = r"(?:쉬움|보통|어려움)"


def _text_of(seg: str) -> str:
    txt = re.sub(r"<script.*?</script>", " ", seg, flags=re.S)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return html_lib.unescape(re.sub(r"\s+", " ", txt)).strip()


def parse_opgg(html_text: str) -> dict:
    """OP.GG TFT 추천 조합 HTML → {comps, analyzed_boards, updated_text, patch_label}."""
    comps = []
    for chunk in html_text.split("<article ")[1:]:
        m = re.match(r'id="tft-comp-([0-9a-f]{32})"', chunk)
        if not m:
            continue
        end = chunk.find("<article")
        seg = chunk[:end] if end > 0 else chunk
        text = _text_of(seg)
        sm = OPGG_STAT_RE.search(text)
        if not sm:
            continue
        body = text.split(">", 1)[1].strip() if ">" in text else text
        head = body[: body.find("1st ")] if "1st " in body else body
        name = re.sub(rf"\s+\d+\s+{OPGG_DIFF}\b.*$", "", head).strip()

        blocks = seg.split('data-slot="tft-avatar" data-tft-frame="avatar"')[1:]
        units = []
        for b in blocks:
            nm = re.search(r'data-tft-frame="name"[^>]*>([^<]+)<', b)
            if not nm:
                continue
            items = re.findall(r'data-tft-frame="item focus"[^>]*aria-label="([^"]+)"', b)
            units.append({
                "name": html_lib.unescape(nm.group(1)).strip(),
                "star3": 'aria-label="★★★"' in b,
                "items": [html_lib.unescape(x) for x in items[:3]],
            })
        if not units:
            continue
        short = re.search(r'aria-label="조합 펼치기: ([^"]+)"', seg)
        traits = []
        for cnt, tr in re.findall(r'aria-label="(\d+) ([^"]{1,24})"', seg):
            if f"{cnt} {tr}" not in traits:
                traits.append(f"{cnt} {tr}")
        comps.append({
            "id": m.group(1),
            "name": name,
            "short_name": html_lib.unescape(short.group(1)) if short else name,
            "avg": float(sm.group(1)),
            "pick": float(sm.group(2)),
            "win": float(sm.group(3)),
            "top4": float(sm.group(4)),
            "games": int(sm.group(5).replace(",", "")),
            "units": units,
            "traits": traits,
        })

    page_text = _text_of(html_text)
    boards = re.search(r"분석한 소환사 보드\s*:\s*([\d,]+)", page_text)
    upd = re.search(r"최근 업데이트\s*:\s*([^ ]+(?:\s?[^ ]+)?)", page_text)
    plabel = re.search(r"추천 조합\s*\(패치\s*([0-9.]+[a-z]?)\)", page_text)
    return {
        "url": OPGG_URL,
        "patch_label": plabel.group(1) if plabel else None,
        "analyzed_boards": int(boards.group(1).replace(",", "")) if boards else None,
        "updated_text": upd.group(1).strip() if upd else None,
        "comps": comps,
    }


def opgg_cache_path(date: str) -> Path:
    return SOURCES_DIR / f"opgg_comps_{date}.json"


def latest_cached_opgg() -> Path | None:
    files = sorted(SOURCES_DIR.glob("opgg_comps_*.json"))
    return files[-1] if files else None


def latest_cached_ddragon() -> Path | None:
    files = sorted(SOURCES_DIR.glob("ddragon_*.json"))
    return files[-1] if files else None


# --------------------------------------------------------------------------- #
# 매칭 — 로컬 덱 ↔ OP.GG 조합
# --------------------------------------------------------------------------- #
def deck_carry_tokens(deck: dict) -> list[str]:
    return [t.strip() for t in str(deck.get("carry") or "").split("·") if t.strip()]


def score_comp(deck: dict, comp: dict) -> dict:
    lu = [u["n"] for u in deck.get("units") or []]
    cu = [u["name"] for u in comp.get("units") or []]
    inter = len(set(lu) & set(cu))
    union = len(set(lu) | set(cu)) or 1
    carry_tokens = deck_carry_tokens(deck)
    first = cu[0] if cu else ""
    carry_first = first in carry_tokens
    carry_any = any(t in cu for t in carry_tokens)
    return {
        "overlap": inter,
        "local_units": len(set(lu)),
        "comp_units": len(set(cu)),
        "jaccard": round(inter / union, 3),
        "carry_first": carry_first,
        "carry_any": carry_any,
    }


def confidence_of(score: dict) -> str:
    if score["jaccard"] >= 0.75 and score["carry_any"]:
        return "high"
    if score["jaccard"] >= 0.5 and score["carry_any"]:
        return "medium"
    if score["carry_any"]:
        return "low"
    return "none"


def match_deck(deck: dict, comps: list[dict], override_id: str | None = None) -> tuple[dict | None, dict]:
    """가장 잘 맞는 OP.GG 조합 1개와 점수. override_id 가 있으면 그 조합을 강제한다."""
    if not comps:
        return None, {"confidence": "none", "reason": "OP.GG 조합 목록 없음"}
    if override_id:
        for c in comps:
            if c["id"] == override_id:
                sc = score_comp(deck, c)
                sc["confidence"] = "manual"
                return c, sc
        return None, {"confidence": "none", "reason": f"override {override_id} 없음"}

    scored = []
    for c in comps:
        sc = score_comp(deck, c)
        conf = confidence_of(sc)
        scored.append((conf, sc, c))
    # high > medium > low > none, 그다음 jaccard, overlap, 게임 수(표본 큰 쪽)
    rank = {"high": 3, "medium": 2, "low": 1, "none": 0}
    scored.sort(key=lambda t: (rank[t[0]], t[1]["jaccard"], t[1]["overlap"], t[2]["games"]), reverse=True)
    conf, sc, comp = scored[0]
    sc = dict(sc)
    sc["confidence"] = conf
    if conf == "none":
        return None, sc
    # 동점(같은 로스터·같은 점수) 경쟁자가 있으면 표본이 큰 쪽을 쓰고 기록한다
    rivals = [c for (cf, s, c) in scored[1:] if cf == conf and s["jaccard"] == sc["jaccard"] and s["overlap"] == sc["overlap"]]
    if rivals:
        sc["tied_with"] = [r["id"] for r in rivals]
    return comp, sc


# --------------------------------------------------------------------------- #
# 정규화 — 스냅샷 합성
# --------------------------------------------------------------------------- #
def format_stats(stats: dict) -> dict:
    """meta 숫자 지표 → 허브 표시 문자열(기존 표기와 동일: 평균·픽률·1등 2자리, 순방률 1자리)."""
    out = {}
    if stats.get("avg_place") is not None:
        out["avg"] = f"{stats['avg_place']:.2f}"
    if stats.get("top4_rate") is not None:
        out["top4"] = f"{stats['top4_rate'] * 100:.1f}%"
    if stats.get("pick_rate") is not None:
        out["pick"] = f"{stats['pick_rate'] * 100:.2f}%"
    if stats.get("win_rate") is not None:
        out["win"] = f"{stats['win_rate'] * 100:.2f}%"
    if stats.get("games"):
        out["games"] = f"{stats['games']:,}판"
    return out


def unit_icon_url(unit_name: str, champion_id: str, dd: dict) -> tuple[str | None, str]:
    """(아이콘 URL, 근거). champion/<id>.png 가 없으면 tft-champion/<icon>.png."""
    base_champ = f"{DD_BASE}/cdn/{dd['version']}/img/champion/"
    base_tft = f"{DD_BASE}/cdn/{dd['version']}/img/tft-champion/"
    if champion_id in set(dd.get("champion_ids") or []):
        return base_champ + champion_id + ".png", "ddragon-champion"
    entry = (dd.get("tft_champions") or {}).get(unit_name)
    if entry and entry.get("icon"):
        return base_tft + entry["icon"], "ddragon-tft-champion"
    return None, "none"


# --------------------------------------------------------------------------- #
# 시너지(특성) SSOT — Data Dragon tft-trait.json (133-A)
# --------------------------------------------------------------------------- #
TRAIT_COUNT_RE = re.compile(r"^(\d+)\s+(.+)$")


def trait_icon_url(trait_name: str, dd: dict) -> tuple[str | None, str]:
    """(아이콘 URL, 근거). Data Dragon tft-trait.json 에 없는 시너지는 지어내지 않고 (None, 'none')."""
    entry = (dd.get("tft_traits") or {}).get(trait_name)
    if entry and entry.get("icon"):
        return f"{DD_BASE}/cdn/{dd['version']}/img/tft-trait/{entry['icon']}", "ddragon-tft-trait"
    return None, "none"


def trait_counts_from_comp(comp: dict | None) -> dict[str, int]:
    """OP.GG 조합 특성 표기('4 전쟁기계') → {'전쟁기계': 4}. 표기가 깨진 항목은 버린다."""
    out: dict[str, int] = {}
    for raw in (comp or {}).get("traits") or []:
        s = html_lib.unescape(str(raw)).strip()
        m = TRAIT_COUNT_RE.match(s)
        if not m:
            continue
        name = m.group(2).strip()
        if name and name not in out:
            out[name] = int(m.group(1))
    return out


def build_traits_meta(deck_traits: list[str], comp: dict | None, confidence: str, dd: dict) -> list[dict]:
    """덱 시너지 목록 → 아이콘·개수·짧은 라벨이 붙은 목록(deck.traits 와 같은 순서·길이).

    - 개수는 매칭된 OP.GG 조합의 특성 표기에서만 가져온다. 조합에 없는 로컬 특성은 count=None,
      short_label 은 시너지 이름 그대로(1글자 배지 대신 이름으로 식별).
    - 아이콘은 Data Dragon tft-trait.json 공식 값만 쓴다. 없으면 icon_url=None + 텍스트 라벨 폴백.
    - provisional: 신뢰도 low(잠정) 덱이면 True — 133-B 가 배지·툴팁에 그대로 쓸 수 있다.
    """
    counts = trait_counts_from_comp(comp) if comp is not None else {}
    provisional = confidence == "low"
    out: list[dict] = []
    for name in deck_traits:
        url, src = trait_icon_url(name, dd)
        entry = (dd.get("tft_traits") or {}).get(name) or {}
        count = counts.get(name)
        out.append({
            "name": name,
            "id": entry.get("id"),
            "icon": entry.get("icon"),
            "icon_url": url,
            "icon_source": src,
            "count": count,
            "count_source": "opgg-comp" if count is not None else "none",
            "short_label": f"{count}{name}" if count is not None else name,
            "provisional": provisional,
        })
    return out


def build_trait_catalog(decks_out: list[dict], dd: dict) -> dict:
    """허브 내 모든 덱이 쓰는 시너지 전체의 SSOT 표(이름 → 공식 id·아이콘·사용 덱)."""
    catalog: dict[str, dict] = {}
    for d in decks_out:
        for t in d.get("traits") or []:
            ent = catalog.get(t)
            if ent is None:
                entry = (dd.get("tft_traits") or {}).get(t) or {}
                url, src = trait_icon_url(t, dd)
                ent = {
                    "name": t,
                    "id": entry.get("id"),
                    "icon": entry.get("icon"),
                    "icon_url": url,
                    "icon_source": src,
                    "decks": [],
                }
                catalog[t] = ent
            if d["id"] not in ent["decks"]:
                ent["decks"].append(d["id"])
    return catalog


def build_snapshot(hub_data: dict, dd: dict, opgg: dict, now: datetime,
                   overrides: dict | None = None,
                   hub_checked_before: str | None = None) -> tuple[dict, list[str]]:
    """허브 데이터 + Data Dragon + OP.GG → meta.json 스냅샷."""
    overrides = overrides or {}
    comps = opgg.get("comps") or []
    problems: list[str] = []
    meta_checked = now.strftime("%Y-%m-%d")

    decks_out = []
    boards_out = []
    for deck in hub_data.get("decks") or []:
        comp, sc = match_deck(deck, comps, overrides.get(deck["id"]))
        conf = sc.get("confidence", "none")
        units_out = []
        star3_names = {u["name"] for u in (comp or {}).get("units", []) if u.get("star3")}
        for u in deck.get("units") or []:
            name = u["n"]
            tft_entry = (dd.get("tft_champions") or {}).get(name)
            if not tft_entry:
                problems.append(f"{deck['id']} 유닛 '{name}': Data Dragon tft-champion 에 없음")
            cost = tft_entry.get("cost") if tft_entry else None
            # star: OP.GG 3성 표시 → 3. 매칭이 없으면 허브 기존 star 값 유지. 그 밖은 최종 보드 관례상 2성.
            if conf in ("high", "medium", "manual") and comp is not None:
                if name in star3_names:
                    star, star_src = 3, "opgg-3star"
                else:
                    star, star_src = 2, "default-2star"
            elif u.get("star") == 3:
                star, star_src = 3, "hub-3star"
            else:
                star, star_src = 2, "default-2star"
            url, url_src = unit_icon_url(name, u.get("c") or "", dd)
            if not url:
                problems.append(f"{deck['id']} 유닛 '{name}': 아이콘 URL 을 찾지 못함")
            units_out.append({
                "name": name,
                "champion_id": u.get("c") or "",
                "cost": cost,
                "star": star,
                "star_source": star_src,
                "items": list(u.get("items") or [])[:3],
                "pos": u.get("pos") or "",
                "pos_estimated": bool(u.get("posEstimated")),
                "icon": url,
                "icon_source": url_src,
            })

        if comp is not None:
            stats = {
                "avg_place": round(comp["avg"], 2),
                "top4_rate": round(comp["top4"] / 100.0, 4),
                "win_rate": round(comp["win"] / 100.0, 4),
                "pick_rate": round(comp["pick"] / 100.0, 4),
                "games": int(comp["games"]),
            }
            src = {
                "provider": "op.gg",
                "url": OPGG_URL,
                "comp_id": comp["id"],
                "comp_name": comp["name"],
                "match": {
                    "roster_overlap": f"{sc['overlap']}/{sc['local_units']}",
                    "jaccard": sc["jaccard"],
                    "carry_first": sc["carry_first"],
                    "confidence": conf,
                    "provisional": conf == "low",
                    **({"tied_with": sc["tied_with"]} if sc.get("tied_with") else {}),
                },
                "fetched_at": iso(now),
            }
        else:
            # 매칭 실패 — 기존 허브 수치를 보존하고 win_rate 는 미확인으로 남긴다(날조 금지).
            legacy = deck.get("stats") or {}
            stats = {
                "avg_place": float(str(legacy.get("avg") or "0").replace("%", "") or 0) or None,
                "top4_rate": _parse_pct(legacy.get("top4")),
                "win_rate": None,
                "pick_rate": _parse_pct(legacy.get("pick")),
                "games": None,
            }
            src = {"provider": "legacy", "note": "OP.GG 매칭 실패 — 2026-12-20 스냅샷 보존", "match": sc}

        decks_out.append({
            "id": deck["id"],
            "name": deck["name"],
            "tier": tier_for(stats["avg_place"]),
            "tier_before": deck.get("tier"),
            "tempo": deck.get("tempo"),
            "carry": deck.get("carry"),
            "traits": list(deck.get("traits") or []),
            "traits_meta": build_traits_meta(list(deck.get("traits") or []),
                                             comp if conf in ("high", "medium", "low", "manual") else None,
                                             conf, dd),
            "stats": stats,
            "stats_source": src,
            "guide_checked": meta_checked,
            "units": units_out,
        })
        boards_out.append(board_of(deck, units_out))

    drop = _diff_summary(hub_data, decks_out)
    traits_meta = build_trait_catalog(decks_out, dd)
    meta = {
        "schema_version": SCHEMA_VERSION,
        "game": "tft",
        "patch_version": (hub_data.get("patch") or {}).get("currentVersion"),
        "patch_since": (hub_data.get("patch") or {}).get("since"),
        "augment_patch": "19.1",
        "augment_patch_note": (
            "증강 20종 S/A 등급은 19.1 기준 편집 판단을 유지합니다(130-B: 19.2 등급을 판정할 공개 출처 없음). "
            "19.2 공식 패치 노트에서 '복제 생성' 등 일부 증강 조정이 확인돼 19.1 등급을 19.2 라고 표기하지 않습니다."
        ),
        "updated_at": iso(now),
        # 140-A: core-hub-meta v1.0 표준 필드 — 표준 `checked_at` 을 `meta_checked` 와 함께 둔다.
        # (D-2: 표시용 `updated_at_kst` 문자열은 파생 표시로만 쓰고 저장하지 않는다.)
        "checked_at": meta_checked,
        "meta_checked": meta_checked,
        "meta_checked_before": hub_checked_before,
        "ddragon_version": dd["version"],
        "ddragon": {
            "champion_base": f"{DD_BASE}/cdn/{dd['version']}/img/champion/",
            "tft_champion_base": f"{DD_BASE}/cdn/{dd['version']}/img/tft-champion/",
            "tft_item_base": f"{DD_BASE}/cdn/{dd['version']}/img/tft-item/",
            "tft_trait_base": f"{DD_BASE}/cdn/{dd['version']}/img/tft-trait/",
        },
        # 140-A D-5: 상위 sources[] — core-hub-meta v1.0 표준 출처 목록(URL 기준 중복 제거).
        "sources": _standard_sources(meta_checked, dd["version"], opgg.get("url") or OPGG_URL),
        "tft_only_icons": {
            cid: {
                "icon": (dd.get("tft_champions") or {}).get(name, {}).get("icon"),
                "url": f"{DD_BASE}/cdn/{dd['version']}/img/tft-champion/{(dd.get('tft_champions') or {}).get(name, {}).get('icon') or ''}",
            }
            for cid, name in (("Smeech", "스미치"), ("Alune", "알룬"), ("Kobuko", "코부코"))
        },
        "opgg": {
            "url": opgg.get("url") or OPGG_URL,
            "patch_label": opgg.get("patch_label"),
            "analyzed_boards": opgg.get("analyzed_boards"),
            "updated_text": opgg.get("updated_text"),
            "comps_parsed": len(comps),
            "games_sum": sum(c["games"] for c in comps),
        },
        "decks": decks_out,
        "traits_meta": traits_meta,
        "sample_boards": boards_out,
        "audit": {
            "tier_rule": f"avg_place < {S_TIER_AVG_LIMIT:.2f} → S, 그 외 A",
            "unverified": [
                "augment_patch: 19.1 유지(19.2 증강 등급 판정 출처 없음)",
                "star_source='default-2star': OP.GG 는 3성만 표시 — 3성 미표시 유닛은 최종 보드 관례상 2성으로 기록",
                "pos/pos_estimated: 기존 허브 배치(출처 미확인 칸은 pos_estimated=true) 보존",
                "items: 허브 편집 목록(OP.GG 표시에는 상징 엠블럼이 섞여 있어 덮어쓰지 않음)",
                "traits_meta.count: 매칭된 OP.GG 조합의 특성 표기('4 전쟁기계')에서 개수를 가져옴 — 조합에 표기가 없는 로컬 특성은 count=null, short_label 은 이름 폴백",
            ] + [
                f"{d['id']}: OP.GG '{d['stats_source']['comp_name']}' 와 로스터 {d['stats_source']['match']['roster_overlap']} 일치(jaccard {d['stats_source']['match']['jaccard']}) — "
                "신뢰도 low, OP.GG 수치를 잠정 적용. 로컬 보드는 별도 변형이며 사람 판단 필요"
                for d in decks_out
                if (d.get("stats_source") or {}).get("match", {}).get("confidence") == "low"
            ] + [
                f"{d['id']}: 시너지 '{t['name']}' 은 매칭된 OP.GG 조합에 표기가 없어 개수 미확인(count=null) — 짧은 라벨은 이름 그대로 사용"
                for d in decks_out
                for t in d.get("traits_meta") or []
                if t.get("count") is None
            ] + [
                f"시너지 '{name}': Data Dragon tft-trait.json 에 없어 아이콘 없음(icon_url=null) — 텍스트 라벨 폴백"
                for name, t in traits_meta.items()
                if not t.get("icon_url")
            ],
            "traits": {
                "source": f"Data Dragon {dd['version']} tft-trait.json (ko_KR)",
                "total": len(traits_meta),
                "icon_urls": sum(1 for t in traits_meta.values() if t.get("icon_url")),
                "unmatched": [name for name, t in traits_meta.items() if not t.get("icon_url")],
                "count_source": "opgg-comp(매칭된 OP.GG 조합 특성 표기)",
            },
        },
        "diff": drop,
    }
    # 214-A: 기존 meta.json 의 audit 확장 키(icon_urls · trust_audit_189a · traits_count_reverified …)를 보존한다.
    try:
        prev_meta = read_json(META_PATH)
    except (OSError, ValueError):
        prev_meta = None
    for key, value in preserved_audit_extras(prev_meta).items():
        meta["audit"].setdefault(key, value)
    return meta, problems


def preserved_audit_extras(prev_meta: dict | None) -> dict:
    """214-A: 이전 meta.json 의 audit 에서 재생성 대상(tier_rule·unverified·traits)이 아닌 키를 보존용으로 꺼낸다."""
    if not isinstance(prev_meta, dict):
        return {}
    audit = prev_meta.get("audit")
    if not isinstance(audit, dict):
        return {}
    return {k: v for k, v in audit.items() if k not in REBUILT_AUDIT_KEYS}


def update_tool_pages_updated(checked_date: str, path: Path | None = None) -> str | None:
    """214-A: --write --update-hub 실행 시 data/tool-pages.json 의 tft-item-combiner.updated 를 checked 날짜로 갱신한다."""
    path = path or TOOL_PAGES_PATH
    try:
        manifest = read_json(path)
    except (OSError, ValueError):
        return None
    tools = manifest.get("tools") if isinstance(manifest, dict) else None
    if not isinstance(tools, list):
        return None
    for tool in tools:
        if isinstance(tool, dict) and tool.get("id") == "tft-item-combiner":
            tool["updated"] = checked_date
            write_json(path, manifest)
            return checked_date
    return None


def _tft_patch_notes_url() -> str | None:
    """data/patch-pipeline.json games.tft.source_url (공식 패치 노트)."""
    try:
        games = json.loads(PIPELINE_PATH.read_text(encoding="utf-8")).get("games") or {}
        url = (games.get("tft") or {}).get("source_url")
        return url if isinstance(url, str) and url.startswith("https://") else None
    except (OSError, ValueError):
        return None


def _standard_sources(checked: str, ddversion: str, opgg_url: str) -> list[dict]:
    """core-hub-meta v1.0 `sources[]` — OP.GG · Data Dragon base 4종 · TFT 패치 노트."""
    items = [
        {"url": opgg_url, "name": "OP.GG TFT 메타 트렌드", "kind": "stats", "checked_at": checked},
        {"url": f"{DD_BASE}/cdn/{ddversion}/img/champion/", "name": f"Data Dragon {ddversion} champion 아이콘", "kind": "data-cdn"},
        {"url": f"{DD_BASE}/cdn/{ddversion}/img/tft-champion/", "name": f"Data Dragon {ddversion} tft-champion 아이콘", "kind": "data-cdn"},
        {"url": f"{DD_BASE}/cdn/{ddversion}/img/tft-item/", "name": f"Data Dragon {ddversion} tft-item 아이콘", "kind": "data-cdn"},
        {"url": f"{DD_BASE}/cdn/{ddversion}/img/tft-trait/", "name": f"Data Dragon {ddversion} tft-trait 아이콘", "kind": "data-cdn"},
    ]
    patch_url = _tft_patch_notes_url()
    if patch_url:
        items.append({"url": patch_url, "name": "TFT 패치 노트 (공식)", "kind": "patch-notes"})
    seen: set[str] = set()
    out: list[dict] = []
    for item in items:
        if item["url"] in seen:
            continue
        seen.add(item["url"])
        out.append(item)
    return out


def _parse_pct(v) -> float | None:
    s = str(v or "").replace("%", "").strip()
    try:
        return round(float(s) / 100.0, 4)
    except ValueError:
        return None


def tier_for(avg_place: float | None) -> str:
    if avg_place is not None and avg_place < S_TIER_AVG_LIMIT:
        return "S"
    return "A"


def board_of(deck: dict, units_out: list[dict]) -> dict:
    rows = []
    seen = set()
    for u in units_out:
        m = POS_RE.match(str(u.get("pos") or ""))
        if not m:
            continue
        key = u["pos"]
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "name": u["name"],
            "pos": key,
            "row": int(m.group(1)),
            "col": int(m.group(2)),
            "star": u["star"],
            "cost": u["cost"],
            "items": list(u["items"]),
        })
    rows.sort(key=lambda r: (r["row"], r["col"]))
    return {
        "deck_id": deck["id"],
        "deck_name": deck["name"],
        "rows": 4,
        "cols": 7,
        "units": rows,
    }


def _diff_summary(hub_data: dict, decks_out: list[dict]) -> dict:
    """허브 현재 값 대비 변경 요약(드라이런 출력·PR 본문용)."""
    by_id = {d["id"]: d for d in decks_out}
    changes = []
    for d in hub_data.get("decks") or []:
        nd = by_id.get(d["id"])
        if not nd:
            continue
        st = d.get("stats") or {}
        new_stats = format_stats(nd["stats"])
        for key in ("avg", "top4", "pick", "win", "games"):
            cur = st.get(key)
            new = new_stats.get(key)
            if (cur or None) != (new or None):
                changes.append({"deck": d["id"], "field": f"stats.{key}", "before": cur, "after": new})
        if d.get("tier") != nd["tier"]:
            changes.append({"deck": d["id"], "field": "tier", "before": d.get("tier"), "after": nd["tier"]})
    return {"stats_changes": changes, "decks_changed": sorted({c["deck"] for c in changes})}


# --------------------------------------------------------------------------- #
# 허브 반영
# --------------------------------------------------------------------------- #
def apply_to_hub(html_text: str, hub_data: dict, meta: dict) -> tuple[str, dict, list[str]]:
    """meta 를 허브 #tft-data 와 표시 확인일에 반영한 새 텍스트/데이터를 돌려준다."""
    notes: list[str] = []
    decks_meta = {d["id"]: d for d in meta["decks"]}
    old_checked = (hub_data.get("patch") or {}).get("checked")
    new_checked = meta["meta_checked"]

    for d in hub_data.get("decks") or []:
        m = decks_meta.get(d["id"])
        if not m:
            continue
        u_by_name = {u["name"]: u for u in m["units"]}
        for u in d.get("units") or []:
            mu = u_by_name.get(u["n"])
            if not mu:
                continue
            if mu.get("cost") is not None:
                u["cost"] = mu["cost"]
            u["star"] = mu["star"]
        st = d.setdefault("stats", {})
        st.update(format_stats(m["stats"]))
        d["tier"] = m["tier"]
        g = d.get("guide")
        if isinstance(g, dict) and "checked" in g:
            g["checked"] = new_checked
    hub_data.setdefault("patch", {})["checked"] = new_checked
    block = dump_hub_data(hub_data)
    new_html, n = SCRIPT_RE.subn(lambda m: m.group(1) + block + m.group(3), html_text, count=1)
    if n != 1:
        raise SyncError("tft-data 블록 치환 실패")

    # 표시 확인일 치환(허브 HTML 의 모든 스냅샷 날짜 표기 — JSON 블록은 위에서 이미 새 날짜)
    if old_checked and old_checked != new_checked:
        n_date = new_html.count(old_checked)
        new_html = new_html.replace(old_checked, new_checked)
        oy, om, od = old_checked.split("-")
        ny, nm, nd = new_checked.split("-")
        old_ko = f"{oy}년 {int(om)}월 {int(od)}일"
        new_ko = f"{ny}년 {int(nm)}월 {int(nd)}일"
        n_ko = new_html.count(old_ko)
        new_html = new_html.replace(old_ko, new_ko)
        notes.append(f"확인일 치환 {old_checked}→{new_checked} ({n_date}곳) · {old_ko}→{new_ko} ({n_ko}곳)")
    boards = (meta.get("opgg") or {}).get("analyzed_boards")
    if boards:
        m = re.search(r"분석 보드 ([\d,]+)개", new_html)
        if m and m.group(1) != f"{boards:,}":
            new_html = new_html.replace(m.group(1), f"{boards:,}")
            notes.append(f"분석 보드 수 {m.group(1)} → {boards:,}")
    return new_html, hub_data, notes


# --------------------------------------------------------------------------- #
# 검증(--check)
# --------------------------------------------------------------------------- #
def validate(meta: dict, hub_data: dict, html_text: str, dd: dict | None, opgg: dict | None,
             check_hub: bool = True) -> list[str]:
    """meta 정합 검증. check_hub=False 면 정적 허브(#tft-data) 일치 검사만 생략한다.

    246-A: 라이브 메타(data/tft/meta.json · tft-live-meta.json · /api/tft/meta)는 허브 독점 담당(뮤즈 246-B)
    과 별개로 3시간마다 먼저 갱신되므로, meta 가 허브보다 최신인 상태를 정상으로 본다.
    허브 반영(--update-hub) 시에는 check_hub=True 로 허브 일치까지 검증한다.
    """
    errs: list[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            errs.append(msg)

    need(meta.get("schema_version") == SCHEMA_VERSION, f"schema_version != {SCHEMA_VERSION}")
    need(meta.get("game") == "tft", "game != tft")
    need(bool(meta.get("patch_version")), "patch_version 누락")
    need(bool(meta.get("augment_patch")), "augment_patch 누락")
    up = str(meta.get("updated_at") or "")
    need(up.endswith("+09:00"), f"updated_at 이 KST(+09:00) ISO 가 아님: {up!r}")
    need(DATE_RE.match(str(meta.get("meta_checked") or "")) is not None, "meta_checked 날짜 형식 오류")
    need(re.match(r"^\d+\.\d+\.\d+$", str(meta.get("ddragon_version") or "")) is not None, "ddragon_version 오류")

    decks = meta.get("decks") or []
    need(len(decks) == len(hub_data.get("decks") or []), "decks 수가 허브와 다름")
    ids = [d["id"] for d in decks]
    need(len(ids) == len(set(ids)), "decks id 중복")

    for d in decks:
        st = d.get("stats") or {}
        for k in ("avg_place", "top4_rate", "win_rate", "pick_rate", "games"):
            need(st.get(k) is not None, f"{d['id']} stats.{k} 누락")
        if st.get("avg_place") is not None:
            need(1.0 <= st["avg_place"] <= 8.0, f"{d['id']} avg_place 범위 밖")
        for k in ("top4_rate", "win_rate", "pick_rate"):
            v = st.get(k)
            if v is not None:
                need(0.0 <= v <= 1.0, f"{d['id']} {k} 가 0~1 밖: {v}")
        if st.get("win_rate") is not None and st.get("top4_rate") is not None:
            need(st["win_rate"] <= st["top4_rate"], f"{d['id']} win_rate > top4_rate")
        units = d.get("units") or []
        need(len(units) >= 7, f"{d['id']} 유닛 수 {len(units)} < 7")
        names = [u["name"] for u in units]
        need(len(names) == len(set(names)), f"{d['id']} 유닛 이름 중복")
        for u in units:
            need(u.get("cost") in ALLOWED_COSTS, f"{d['id']} '{u['name']}' cost {u.get('cost')!r} (허용 {sorted(ALLOWED_COSTS)})")
            if u.get("cost") == 7:
                need(u["name"] in SEVEN_COST_UNITS, f"{d['id']} '{u['name']}' cost 7 은 세트19 공식 7코스트 4종만 허용")
            need(isinstance(u.get("star"), int) and 1 <= u["star"] <= 3, f"{d['id']} '{u['name']}' star 범위 밖: {u.get('star')!r}")
            need(isinstance(u.get("items"), list) and len(u["items"]) <= 3, f"{d['id']} '{u['name']}' items 3개 초과")
            need(POS_RE.match(str(u.get("pos") or "")) is not None, f"{d['id']} '{u['name']}' pos 형식 오류: {u.get('pos')!r}")
            need(bool(u.get("icon")), f"{d['id']} '{u['name']}' icon URL 없음")
            if u.get("champion_id") in TFT_ONLY_IDS:
                need("/img/tft-champion/" in str(u.get("icon") or ""),
                     f"{d['id']} '{u['name']}' TFT 전용 유닛이 tft-champion 아이콘이 아님: {u.get('icon')}")
            if dd is not None and u.get("champion_id") in set(dd.get("champion_ids") or []):
                need(str(u.get("icon") or "").endswith(f"/img/champion/{u['champion_id']}.png"),
                     f"{d['id']} '{u['name']}' 일반 챔피언 아이콘 경로 불일치")

    boards = meta.get("sample_boards") or []
    need(len(boards) == len(decks), "sample_boards 수가 decks 와 다름")
    board_by = {b.get("deck_id"): b for b in boards}
    for d in decks:
        b = board_by.get(d["id"])
        need(b is not None, f"{d['id']} sample_board 없음")
        if not b:
            continue
        need((b.get("rows"), b.get("cols")) == (4, 7), f"{d['id']} 보드 크기 != 4x7")
        coords = [(u["row"], u["col"]) for u in b.get("units") or []]
        need(len(coords) == len(set(coords)), f"{d['id']} 보드 좌표 중복")
        need(all(0 <= r <= 3 and 0 <= c <= 6 for r, c in coords), f"{d['id']} 보드 좌표 범위 이탈")
        deck_units = {u["name"]: u for u in d["units"]}
        for u in b.get("units") or []:
            need(u["name"] in deck_units, f"{d['id']} 보드 유닛 '{u['name']}' 이 덱 구성원에 없음")
            if u["name"] in deck_units:
                need(u["pos"] == deck_units[u["name"]]["pos"], f"{d['id']} '{u['name']}' 보드 좌표 != 덱 pos")
                need(u["pos"] == f"{u['row']}-{u['col']}", f"{d['id']} '{u['name']}' 보드 row/col != pos {u['pos']}")
                need(u.get("star") == deck_units[u["name"]].get("star"), f"{d['id']} '{u['name']}' 보드 star 불일치")
        # 덱의 모든 (pos 있는) 유닛이 보드에 있어야 한다
        need(len(b.get("units") or []) == sum(1 for u in d["units"] if u.get("pos")),
             f"{d['id']} 보드 유닛 수 != 덱 pos 유닛 수")

    # 허브 일치 (246-A: 라이브 meta 는 허브보다 먼저 갱신될 수 있어 check_hub=True 일 때만 검사)
    if check_hub:
        hd = {d["id"]: d for d in hub_data.get("decks") or []}
        for d in decks:
            h = hd.get(d["id"])
            if not h:
                errs.append(f"허브에 덱 {d['id']} 없음")
                continue
            hs = h.get("stats") or {}
            expect = format_stats(d["stats"])
            for k, v in expect.items():
                need(str(hs.get(k)) == str(v), f"허브 {d['id']} stats.{k} '{hs.get(k)}' != meta '{v}'")
            need(str(h.get("tier")) == d["tier"], f"허브 {d['id']} tier {h.get('tier')} != {d['tier']}")
            hu = {u["n"]: u for u in h.get("units") or []}
            for u in d["units"]:
                x = hu.get(u["name"])
                if not x:
                    errs.append(f"허브 {d['id']} 유닛 '{u['name']}' 없음")
                    continue
                need(x.get("cost") == u["cost"], f"허브 {d['id']} '{u['name']}' cost {x.get('cost')} != {u['cost']}")
                need(x.get("star") == u["star"], f"허브 {d['id']} '{u['name']}' star {x.get('star')} != {u['star']}")

    # 133-A) 시너지 SSOT — traits_meta(전역) ↔ decks[*].traits_meta ↔ Data Dragon tft-trait.json
    traits_meta = meta.get("traits_meta")
    need(isinstance(traits_meta, dict) and len(traits_meta) > 0, "traits_meta 누락")
    traits_meta = traits_meta if isinstance(traits_meta, dict) else {}
    dd_traits = (dd or {}).get("tft_traits") or None
    trait_base = (meta.get("ddragon") or {}).get("tft_trait_base") or ""
    need(bool(trait_base), "ddragon.tft_trait_base 누락")
    used_traits: list[str] = []
    comp_by_id = {c["id"]: c for c in (opgg or {}).get("comps") or []}
    for d in decks:
        tlist = d.get("traits") or []
        tmeta = d.get("traits_meta")
        need(isinstance(tmeta, list), f"{d['id']} traits_meta 누락")
        if not isinstance(tmeta, list):
            continue
        need([t.get("name") for t in tmeta] == tlist, f"{d['id']} traits_meta 이름/순서가 traits 와 다름")
        conf = ((d.get("stats_source") or {}).get("match") or {}).get("confidence")
        comp = comp_by_id.get((d.get("stats_source") or {}).get("comp_id"))
        comp_counts = trait_counts_from_comp(comp) if comp else {}
        for t in tmeta:
            name = t.get("name") or ""
            if name not in used_traits:
                used_traits.append(name)
            short = str(t.get("short_label") or "")
            need(len(short.replace(" ", "")) >= 2, f"{d['id']} 시너지 '{name}' short_label 이 1글자 이하: {short!r}")
            need(bool(name) and name in short, f"{d['id']} 시너지 '{name}' short_label 에 시너지 이름이 없음: {short!r}")
            cnt = t.get("count")
            if cnt is None:
                need(short == name, f"{d['id']} 시너지 '{name}' count=null 이면 short_label 은 이름이어야 함: {short!r}")
                need(t.get("count_source") == "none", f"{d['id']} 시너지 '{name}' count_source {t.get('count_source')!r}")
            else:
                need(isinstance(cnt, int) and 1 <= cnt <= 12, f"{d['id']} 시너지 '{name}' count 범위 밖: {cnt!r}")
                need(short == f"{cnt}{name}", f"{d['id']} 시너지 '{name}' short_label {short!r} != '{cnt}{name}'")
                need(t.get("count_source") == "opgg-comp", f"{d['id']} 시너지 '{name}' count_source {t.get('count_source')!r}")
                if comp is not None:
                    need(comp_counts.get(name) == cnt, f"{d['id']} 시너지 '{name}' count {cnt} != OP.GG 조합 표기 {comp_counts.get(name)!r}")
            need(t.get("provisional") == (conf == "low"), f"{d['id']} 시너지 '{name}' provisional 불일치")
            if t.get("icon_url"):
                need(str(t["icon_url"]).startswith(trait_base) and str(t["icon_url"]).endswith(".png"),
                     f"{d['id']} 시너지 '{name}' icon_url 형식 오류: {t['icon_url']!r}")
                cat = traits_meta.get(name) or {}
                need(cat.get("icon_url") == t["icon_url"], f"traits_meta['{name}'].icon_url 이 덱 항목과 다름")
            if dd is not None and dd_traits is not None:
                if name in dd_traits:
                    url, _src = trait_icon_url(name, dd)
                    need(t.get("id") == dd_traits[name]["id"], f"{d['id']} 시너지 '{name}' id {t.get('id')!r} != {dd_traits[name]['id']!r}")
                    need(t.get("icon_url") == url and t.get("icon_source") == "ddragon-tft-trait",
                         f"{d['id']} 시너지 '{name}' 아이콘이 Data Dragon tft-trait 과 다름: {t.get('icon_url')!r}")
                else:
                    need(t.get("icon_url") is None and t.get("icon_source") == "none",
                         f"{d['id']} 시너지 '{name}' 은 Data Dragon 에 없음 — icon_url=null 이어야 함")
    need(set(traits_meta) == set(used_traits), "traits_meta 키 집합이 덱 시너지 전체와 다름")
    for name, cat in traits_meta.items():
        need(cat.get("name") == name, f"traits_meta['{name}'].name 불일치")
        need(isinstance(cat.get("decks"), list) and bool(cat.get("decks")), f"traits_meta['{name}'].decks 비어 있음")
        expect_decks = sorted({d["id"] for d in decks if name in (d.get("traits") or [])})
        need(sorted(cat.get("decks") or []) == expect_decks, f"traits_meta['{name}'].decks 가 덱 사용 목록과 다름")
        if dd is not None and dd_traits is not None:
            if name in dd_traits:
                url, _src = trait_icon_url(name, dd)
                need(cat.get("id") == dd_traits[name]["id"] and cat.get("icon_url") == url,
                     f"traits_meta['{name}'] 이 Data Dragon tft-trait 과 다름")
            else:
                need(cat.get("icon_url") is None and cat.get("icon_source") == "none",
                     f"traits_meta['{name}'] 은 Data Dragon 에 없음 — icon_url=null 이어야 함")

    if check_hub:
        need((hub_data.get("patch") or {}).get("checked") == meta.get("meta_checked"),
             f"허브 patch.checked {hub_data.get('patch', {}).get('checked')} != meta_checked {meta.get('meta_checked')}")
        need(str(meta.get("meta_checked")) in html_text, "허브 HTML 에 확인일 표기 없음")
        old = meta.get("meta_checked_before")
        if old and old != meta.get("meta_checked"):
            need(old not in html_text, f"허브 HTML 에 옛 확인일 {old} 잔존")
    return errs


# --------------------------------------------------------------------------- #
# 아이콘 링크 전수 검사(--audit-links) — 실제 HTTP 상태
# --------------------------------------------------------------------------- #
def _http_status(url: str, timeout: int = 20) -> int | str:
    """HEAD → 200 이 아니면 GET 으로 재확인. 상태 코드 또는 오류 문자열."""
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if method == "HEAD":
                    code = resp.status
                else:
                    resp.read(64)
                    code = resp.status
            if code == 200 or method == "GET":
                return code
        except urllib.error.HTTPError as exc:
            if method == "GET":
                return exc.code
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if method == "GET":
                return f"ERR {exc}"
    return "ERR"


def collect_icon_urls(meta: dict, hub_html: str) -> list[dict]:
    """검사 대상: 유닛 아이콘(전 덱) · TFT 전용 아이콘 · 아이템 아이콘(허브 itemImages 44개) ·
    시너지 아이콘(meta.traits_meta — Data Dragon tft-trait, 133-A)."""
    out: dict[str, dict] = {}
    for d in meta["decks"]:
        for u in d["units"]:
            if u.get("icon"):
                out.setdefault(u["icon"], {"url": u["icon"], "kind": u.get("icon_source") or "unit", "used_by": []})
                if u["name"] not in out[u["icon"]]["used_by"]:
                    out[u["icon"]]["used_by"].append(u["name"])
    for cid, info in (meta.get("tft_only_icons") or {}).items():
        if info.get("url"):
            out.setdefault(info["url"], {"url": info["url"], "kind": "ddragon-tft-champion", "used_by": []})
            if cid not in out[info["url"]]["used_by"]:
                out[info["url"]]["used_by"].append(cid)
    base_item = (meta.get("ddragon") or {}).get("tft_item_base") or ""
    for name, iid in hub_item_images(hub_html).items():
        url = base_item + iid + ".png"
        out.setdefault(url, {"url": url, "kind": "ddragon-tft-item", "used_by": []})
        out[url]["used_by"].append(name)
    # 시너지(특성) — Data Dragon tft-trait 아이콘. icon_url 이 null 인 항목(미매핑)은 검사 대상에서 빠진다.
    for name, info in (meta.get("traits_meta") or {}).items():
        url = info.get("icon_url")
        if not url:
            continue
        out.setdefault(url, {"url": url, "kind": "ddragon-tft-trait", "used_by": []})
        if name not in out[url]["used_by"]:
            out[url]["used_by"].append(name)
    return list(out.values())


def cmd_audit_links(args) -> int:
    hub_text, hub_data = read_hub()
    meta = read_json(META_PATH)
    dd = read_json(ddragon_cache_path(meta["ddragon_version"]))
    targets = collect_icon_urls(meta, hub_text)
    with ThreadPoolExecutor(max_workers=8) as ex:
        statuses = list(ex.map(lambda t: _http_status(t["url"]), targets))
    results = [{**t, "status": s} for t, s in zip(targets, statuses)]
    broken = [r for r in results if r["status"] != 200]

    # 이름↔id 정합(캐시된 Data Dragon 기준, 오프라인)
    icons = hub_item_images(hub_text)
    item_mismatch = [n for n, iid in icons.items() if dd["tft_items"].get(iid) != n]
    unit_mismatch = []
    for d in meta["decks"]:
        for u in d["units"]:
            if u.get("champion_id") in dd["champion_ids"]:
                if not str(u.get("icon")).endswith(f"/champion/{u['champion_id']}.png"):
                    unit_mismatch.append(u["name"])
            else:
                ent = dd["tft_champions"].get(u["name"])
                if not ent or not str(u.get("icon")).endswith("/tft-champion/" + ent["icon"]):
                    unit_mismatch.append(u["name"])
    trait_mismatch = []
    traits_meta = meta.get("traits_meta") or {}
    for name, info in traits_meta.items():
        ent = (dd.get("tft_traits") or {}).get(name)
        if ent:
            if info.get("id") != ent["id"] or not str(info.get("icon_url") or "").endswith("/img/tft-trait/" + ent["icon"]):
                trait_mismatch.append(name)
        elif info.get("icon_url"):
            trait_mismatch.append(name)
    trait_results = [r for r in results if r["kind"] == "ddragon-tft-trait"]
    trait_broken = [r for r in trait_results if r["status"] != 200]
    unmatched_traits = [n for n, i in traits_meta.items() if not i.get("icon_url")]
    audit = {
        "checked_at": iso(kst_now()),
        "total": len(results),
        "ok": len(results) - len(broken),
        "broken": len(broken),
        "item_name_mismatch": len(item_mismatch),
        "unit_icon_mismatch": len(unit_mismatch),
        "trait_icon_mismatch": len(trait_mismatch),
        "trait_total": len(trait_results),
        "trait_ok": len(trait_results) - len(trait_broken),
        "trait_broken": len(trait_broken),
        "trait_unmatched": unmatched_traits,
        "results": results,
    }
    if args.write:
        write_json(SOURCES_DIR / f"link_audit_{meta['meta_checked']}.json", audit)
        meta.setdefault("audit", {})["icon_urls"] = {
            "checked_at": audit["checked_at"], "total": audit["total"], "ok": audit["ok"],
            "broken": audit["broken"], "item_name_mismatch": audit["item_name_mismatch"],
            "unit_icon_mismatch": audit["unit_icon_mismatch"],
            "trait_icon_mismatch": audit["trait_icon_mismatch"],
            "trait_icons": {"total": audit["trait_total"], "ok": audit["trait_ok"],
                            "broken": audit["trait_broken"], "unmatched": unmatched_traits},
            "synergy_icons": f"{audit['trait_ok']}/{audit['trait_total']}개 200 OK — Data Dragon tft-trait 아이콘 전수 실측",
            "link_audit_file": f"data/tft/sources/link_audit_{meta['meta_checked']}.json",
        }
        write_json(META_PATH, meta)
    summary = {k: audit[k] for k in ("checked_at", "total", "ok", "broken", "item_name_mismatch", "unit_icon_mismatch",
                                     "trait_icon_mismatch", "trait_total", "trait_ok", "trait_broken", "trait_unmatched")}
    if args.json:
        print(json.dumps({**summary, "broken_urls": [r["url"] for r in broken]}, ensure_ascii=False))
    else:
        print(f"[audit-links] {summary['total']}개 URL · 200 OK {summary['ok']} · 깨짐 {summary['broken']} · "
              f"아이템 이름 불일치 {summary['item_name_mismatch']} · 유닛 아이콘 불일치 {summary['unit_icon_mismatch']} · "
              f"시너지 아이콘 {summary['trait_ok']}/{summary['trait_total']} · 시너지 매핑 불일치 {summary['trait_icon_mismatch']}")
        for r in broken:
            print(f"  ✗ {r['status']} {r['url']}")
    return 0 if not broken and not item_mismatch and not unit_mismatch and not trait_mismatch else 5


# --------------------------------------------------------------------------- #
# 메인
# --------------------------------------------------------------------------- #
def load_overrides(path: Path | None) -> dict:
    if not path or not path.exists():
        return {}
    raw = read_json(path)
    return dict(raw.get("map") or raw)


def gather(args) -> tuple[dict, dict, dict, list[str]]:
    """(hub_text, hub_data, sources, notes) — 소스는 dd, opgg."""
    hub_text, hub_data = read_hub()
    dd_version = hub_ddragon_version(hub_data)
    notes: list[str] = []
    dd = opgg = None

    if not args.offline:
        try:
            latest = ddragon_latest_version()
            if latest != dd_version:
                notes.append(f"Data Dragon 최신 {latest} ≠ 허브 고정 {dd_version} — 허브 아이콘·아이템 경로는 {dd_version} 기준이라 그대로 사용")
            dd = fetch_ddragon(dd_version)
            notes.append(f"Data Dragon {dd_version} 라이브 수집")
        except (SyncError, ValueError, KeyError) as exc:
            notes.append(f"Data Dragon 라이브 실패 → 캐시 폴백: {exc}")
            dd = None
        try:
            page = fetch_text(OPGG_URL, timeout=45)
            opgg = parse_opgg(page)
            opgg["fetched_at"] = iso(kst_now())
            notes.append(f"OP.GG 라이브 수집 — 조합 {len(opgg['comps'])}개")
        except (SyncError, ValueError, KeyError) as exc:
            notes.append(f"OP.GG 라이브 실패 → 캐시 폴백: {exc}")
            opgg = None

    if dd is None:
        cache = ddragon_cache_path(dd_version) if ddragon_cache_path(dd_version).exists() else latest_cached_ddragon()
        if cache is None:
            raise SyncError("Data Dragon 캐시가 없습니다 — 네트워크에서 한 번 받아야 합니다")
        dd = read_json(cache)
        dd["version"] = dd.get("version") or dd_version
        notes.append(f"Data Dragon 캐시 사용: {cache.name}")
    if opgg is None:
        cache = latest_cached_opgg()
        if cache is None:
            raise SyncError("OP.GG 캐시가 없습니다 — 네트워크에서 한 번 받아야 합니다")
        opgg = read_json(cache)
        notes.append(f"OP.GG 캐시 사용: {cache.name}")
    return hub_text, hub_data, {"dd": dd, "opgg": opgg}, notes


def cmd_check(args) -> int:
    try:
        hub_text, hub_data = read_hub()
        meta = read_json(META_PATH)
    except (SyncError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"[check] FAIL: {exc}")
        return 1
    dd = opgg = None
    try:
        dd = read_json(ddragon_cache_path(meta.get("ddragon_version") or hub_ddragon_version(hub_data)))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    c = latest_cached_opgg()
    if c:
        try:
            opgg = read_json(c)
        except json.JSONDecodeError:
            opgg = None
    # 246-A: 기본은 meta 자체 검증만(허브 #tft-data 는 뮤즈 독점·별도 갱신). --with-hub 를 주면 허브 일치까지 검사.
    errs = validate(meta, hub_data, hub_text, dd, opgg, check_hub=bool(getattr(args, "with_hub", False)))
    if args.json:
        print(json.dumps({"ok": not errs, "errors": errs}, ensure_ascii=False))
    else:
        for e in errs:
            print(f"[check] ERROR: {e}")
        print(f"[check] {'OK' if not errs else 'FAIL'} — 오류 {len(errs)}건")
    return 0 if not errs else 1


def _load_sibling_module(filename: str, modname: str):
    """scripts/ 형제 스크립트를 모듈로 읽는다(같은 이름 충돌을 피하려고 modname 을 따로 받는다)."""
    import importlib.util

    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(modname, path)
    if spec is None or spec.loader is None:
        raise SyncError(f"{filename} 모듈을 불러올 수 없습니다")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def apply_257a_ssot(meta: dict, hub_path: Path | None = None) -> dict:
    """258-A: 새로 조립한 meta 에 257-A 산출물(팀 코드 · 9필드 SSOT)을 자동 재적용한다.

    `scripts/tft_team_code.py --apply` → `scripts/tft_academy_ssot.py --apply` 순서(계약 §3)와 같은
    apply_to_meta 를 직접 호출해, `--write` 로 data/tft/meta.json 을 다시 쓸 때도
    · 덱 11개 team_code · team_code_status · team_code_set
    · 덱 9개 필드(playstyle … recommended_augments) + meta.tftacademy_ssot 블록
    이 증발하지 않게 한다. 스냅샷·허브가 없거나 형식이 깨지면 SyncError 로 멈춘다(부분 저장 금지).
    260-A: `--update-hub` 가 허브 #tft-data 를 갱신한 뒤에는 그 허브를 기준으로 다시 적용해야
    하므로 호출자가 갱신된 허브 경로(기본 HUB)를 넘긴다.
    """
    try:
        team_code = _load_sibling_module("tft_team_code.py", "_tft_team_code_258a")
        index = team_code.build_index(team_code.load_snapshot())
        tc = team_code.apply_to_meta(meta, index)
        results = tc["results"]
        verified = sum(1 for r in results if r.get("team_code_status") == "verified")
        ssot = _load_sibling_module("tft_academy_ssot.py", "_tft_academy_ssot_258a")
        hub_decks = ssot.load_hub_decks(hub_path if hub_path is not None else HUB)
        applied = ssot.apply_to_meta(meta, hub_decks)
    except (SyncError, OSError, ValueError, KeyError) as exc:
        raise SyncError(f"257-A SSOT 재적용 실패: {exc}") from exc

    counts = applied["fill_counts"]
    notes = [
        f"257-A 자동 재적용: tft_team_code {len(results)}덱 · verified {verified} · null {len(results) - verified}",
        "257-A 자동 재적용: tft_academy_ssot 9필드 · "
        + " ".join(f"{k} {counts[k]}" for k in ("playstyle", "leveling_steps", "early_board", "item_alternatives",
                                                  "positioning_tip", "recommended_augments")),
    ]
    return {
        "applied": ["scripts/tft_team_code.py", "scripts/tft_academy_ssot.py"],
        "team_code_total": len(results),
        "team_code_verified": verified,
        "team_code_null": len(results) - verified,
        "fill_counts": counts,
        "notes": notes,
    }


def cmd_sync(args) -> int:
    hub_text, hub_data, sources, notes = gather(args)
    dd, opgg = sources["dd"], sources["opgg"]
    now = kst_now()
    if args.as_of:
        now = datetime.fromisoformat(args.as_of)
        if now.tzinfo is None:
            now = now.replace(tzinfo=KST)
    overrides = load_overrides(Path(args.map) if args.map else DATA_DIR / "deck_map.json")
    before_checked = (hub_data.get("patch") or {}).get("checked")

    meta, problems = build_snapshot(hub_data, dd, opgg, now, overrides, before_checked)

    # 258-A: build_snapshot 직후 257-A 산출물(팀 코드 11덱 · 9필드 SSOT)을 자동 재적용한다.
    #   드라이런·--write 모두 같은 meta 를 쓰므로, 요약의 ssot_applied 로 적용 결과를 확인할 수 있다.
    ssot_applied = apply_257a_ssot(meta)
    notes.extend(ssot_applied["notes"])

    # --write: sources 캐시 + meta.json → (--update-hub) 허브 반영 → 저장 후 재검증
    validation_errors: list[str] = []
    opgg_out = dict(opgg)
    opgg_out.setdefault("fetched_at", iso(now))
    date_key = str(opgg_out.get("fetched_at", ""))[:10] or now.strftime("%Y-%m-%d")
    if args.write:
        write_json(ddragon_cache_path(dd["version"]), dd)
        write_json(opgg_cache_path(date_key), opgg_out)
        if args.update_hub:
            new_html, new_data, hnotes = apply_to_hub(hub_text, hub_data, meta)
            notes.extend(hnotes)
            HUB.write_text(new_html, encoding="utf-8")
            notes.append("쓰기: site/extra/tft/index.html #tft-data + 확인일")
            # 214-A: data/tool-pages.json 의 tft-item-combiner.updated 자동 갱신
            tool_updated = update_tool_pages_updated(meta["meta_checked"])
            if tool_updated:
                notes.append(f"쓰기: data/tool-pages.json tft-item-combiner.updated → {tool_updated}")
            # 260-A: 허브 반영 뒤 257-A SSOT(팀 코드·9필드)를 갱신된 허브 기준으로 다시 적용한다.
            #   허브 #tft-data 반영이 덮어쓴 값이 있으면 여기서 되돌려, meta.json 에 저장되는 값이
            #   항상 "갱신된 허브 + 팀 코드 11덱 + 9필드" 가 되게 보장한다(적용 순서 계약 §3 동일).
            ssot_applied = apply_257a_ssot(meta, HUB)
            notes.extend(ssot_applied["notes"])
        write_json(META_PATH, meta)
        notes.append(f"쓰기: data/tft/meta.json · sources/ddragon_{dd['version']}.json · sources/opgg_comps_{date_key}.json")
        chk_text, chk_data = read_hub()
        # 246-A: --update-hub 로 허브에 반영했을 때만 허브 일치까지 검증한다(미반영 라이브 갱신은 허브보다 앞설 수 있음).
        validation_errors = validate(meta, chk_data, chk_text, dd, opgg, check_hub=bool(args.update_hub))
    elif args.update_hub:
        notes.append("(--update-hub 는 --write 와 함께여야 실제로 저장됩니다 — 드라이런)")

    summary = {
        "ok": True,
        "mode": "write" if args.write else "dry-run",
        "updated_at": meta["updated_at"],
        "meta_checked": meta["meta_checked"],
        "patch_version": meta["patch_version"],
        "augment_patch": meta["augment_patch"],
        "decks": len(meta["decks"]),
        "boards": len(meta["sample_boards"]),
        "opgg_comps": meta["opgg"]["comps_parsed"],
        "opgg_analyzed_boards": meta["opgg"]["analyzed_boards"],
        "match_confidence": {d["id"]: d["stats_source"].get("match", {}).get("confidence") for d in meta["decks"]},
        "stats_changes": meta["diff"]["stats_changes"],
        "notes": notes,
        "problems": problems,
        "validation_errors": validation_errors,
        "hub_updated": bool(args.write and args.update_hub),
        "meta_written": bool(args.write),
        "ssot_applied": {**{k: v for k, v in ssot_applied.items() if k != "notes"},
                         "reapplied_after_hub": bool(args.write and args.update_hub)},
    }
    if validation_errors:
        summary["ok"] = False
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"[sync] {'WRITE' if args.write else 'DRY-RUN'} — patch {meta['patch_version']} · checked {meta['meta_checked']} · "
              f"덱 {len(meta['decks'])} · 보드 {len(meta['sample_boards'])} · OP.GG 조합 {meta['opgg']['comps_parsed']}")
        for n in notes:
            print(f"  · {n}")
        for c in meta["diff"]["stats_changes"]:
            print(f"  ~ {c['deck']} {c['field']}: {c['before']} → {c['after']}")
        for p in problems:
            print(f"  ! {p}")
        for e in validation_errors:
            print(f"  ✗ {e}")
        print(f"[sync] 매칭 신뢰도: {json.dumps(summary['match_confidence'], ensure_ascii=False)}")
    if validation_errors:
        return 4
    return 0 if not problems else 3


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="NEXA TFT 메타 동기화 파이프라인 (126-A)")
    ap.add_argument("--check", action="store_true", help="오프라인 검증만 수행(data/tft/meta.json)")
    ap.add_argument("--with-hub", action="store_true", help="--check 에서 정적 허브 #tft-data 와의 일치까지 검사(246-A)")
    ap.add_argument("--audit-links", action="store_true", help="아이콘 URL 전수 HTTP 검사(data/tft/sources/link_audit_*.json)")
    ap.add_argument("--write", action="store_true", help="data/tft/meta.json(+sources 캐시) 저장")
    ap.add_argument("--update-hub", action="store_true", help="허브 #tft-data·확인일 갱신(--write 필요)")
    ap.add_argument("--offline", action="store_true", help="네트워크 대신 data/tft/sources 캐시만 사용")
    ap.add_argument("--json", action="store_true", help="JSON 요약 출력")
    ap.add_argument("--as-of", default=None, help="updated_at 기준 시각 ISO(기본: 지금 KST)")
    ap.add_argument("--map", default=None, help="덱↔OP.GG 조합 수동 매핑 JSON(기본 data/tft/deck_map.json)")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.check:
        return cmd_check(args)
    if args.audit_links:
        return cmd_audit_links(args)
    try:
        return cmd_sync(args)
    except SyncError as exc:
        print(f"[sync] ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
