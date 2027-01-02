#!/usr/bin/env python3
"""265-A: TFT SSOT 보강 스냅샷(264-A) 원커맨드 자동 갱신 파이프라인.

264-A 에서 손으로 모았던 두 스냅샷
  · data/tft/sources/tftanalytics_fill_TFTSet19.json   (TFT Analytics 한국어 공략 API + TFTAcademy 난이도 1건)
  · data/tft/sources/cdragon_tft_augment_grades_ko_kr.json (CommunityDragon 증강 등급)
을 **한 명령**으로 다시 받아 검증하고 `scripts/tft_academy_ssot.py --apply` 까지 원자적으로 실행한다.

    python3 scripts/refresh_tft_ssot_fill.py                 # 네트워크 재수집 → 검증 → 적용 (원자적)
    python3 scripts/refresh_tft_ssot_fill.py --dry-run       # 재수집·검증만, 파일 쓰기 없음
    python3 scripts/refresh_tft_ssot_fill.py --raw-dir DIR   # 받은 원본 응답을 DIR 에 캐시(다음 --offline 용)
    python3 scripts/refresh_tft_ssot_fill.py --offline       # 네트워크 없이: raw 캐시가 있으면 재구축, 없으면 커밋 스냅샷 재검증·재적용
    python3 scripts/refresh_tft_ssot_fill.py --check         # 읽기 전용 정합 검사(스냅샷 ↔ meta ↔ meta-light 50KB 가드)

원자성(atomic)
  - 새 스냅샷·meta.json 은 임시 디렉터리에서 만들고 검증(`tft_academy_ssot.py --apply` → `--check`,
    스냅샷 스키마, meta-light.json < 50,000B, team_code 11/11)을 **모두 통과한 뒤에만** os.replace 로 바꿔 쓴다.
  - 수집·검증·적용 중 어느 단계에서든 실패하면 기존 스냅샷·meta.json 을 그대로 둔다(부분 기록 없음).
  - 쓰기 도중 예외가 나면 원본 바이트로 되돌린다.

데이터 원칙(264-A 계승 — 추측·날조 0건)
  - 값은 1차 출처 응답에서만 나온다. 로스터가 겹치지 않거나(겹침 < 7) 캐리가 다른 공략은 쓰지 않고 null 로 남긴다.
  - TFT Analytics 에 일치 공략이 없으면 TFTAcademy 공략 목록에서 로스터 겹침 ≥ 7 · 캐리 일치 후보의 **난이도만** 쓴다.
  - 좌표 없는 보드(TFTAcademy earlyComp)는 units 를 채우지 않는다. 빈 문자열·플레이스홀더를 만들지 않는다.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "tft" / "sources"
FILL_PATH = SOURCES / "tftanalytics_fill_TFTSet19.json"
GRADES_PATH = SOURCES / "cdragon_tft_augment_grades_ko_kr.json"
META_PATH = ROOT / "data" / "tft" / "meta.json"
TEAMPLANNER_PATH = SOURCES / "teamplanner_TFTSet19.json"
HUB_PATH = ROOT / "site" / "extra" / "tft" / "index.html"
SSOT_SCRIPT = ROOT / "scripts" / "tft_academy_ssot.py"
BUILD_SCRIPT = ROOT / "scripts" / "build.py"

FILL_SNAPSHOT_REL = "data/tft/sources/tftanalytics_fill_TFTSet19.json"
GRADES_SNAPSHOT_REL = "data/tft/sources/cdragon_tft_augment_grades_ko_kr.json"

# 1차 출처 (264-A 와 같은 주소)
TA_API_BASE = "https://api.tftanalytics.com"
TA_COMPS_LIST_URL = "https://api.tftanalytics.com/comps?lang=ko"
TA_ITEMS_URL = "https://api.tftanalytics.com/items?lang=ko"
TA_COMP_URL = "https://api.tftanalytics.com/comps/{slug}?lang=ko"
TA_COMP_PAGE = "https://tftanalytics.com/ko/comps/{slug}"
TFA_COMPS_URL = "https://tftacademy.com/api/tierlist/comps?set=19"
TFA_COMP_PAGE = "https://tftacademy.com/tierlist/comps/{slug}"
CDRAGON_KO_URL = "https://raw.communitydragon.org/latest/cdragon/tft/ko_kr.json"
CDRAGON_META_URL = "https://raw.communitydragon.org/latest/content-metadata.json"
USER_AGENT = "tierq-ssot-refresh/1.0 (+https://tierq.pages.dev)"

SET = "TFTSet19"
SET_NUMBER = "19"
PATCH_LABEL = "19.2b"
TA_PATCH = "19.2"
TFA_PATCH = "19.2b"
DIFF_LABELS = {1: "쉬움", 2: "보통", 3: "어려움"}
TFA_DIFF_LABELS = {"EASY": "쉬움", "MEDIUM": "보통", "HARD": "어려움"}
GRADE_LABELS = {"Silver": "실버", "Gold": "골드", "Prismatic": "프리즘"}

# 매칭 규칙 (264-A §2 와 동일)
MIN_OVERLAP = 7
MAX_META_LIGHT_BYTES = 50_000  # 264-A: meta-light.json < 50KB(50,000B) · < 50×1024 가드
TEAM_CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
_POS_RE = re.compile(r"^[0-3]-[0-6]$")
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_BLANK_TOKENS = ("TODO", "TBD", "N/A", "미정", "추정", "placeholder", "lorem")

# raw 캐시 파일 이름
RAW_TA_COMPS = "ta_comps_list.json"
RAW_TA_ITEMS = "ta_items.json"
RAW_TFA_COMPS = "tftacademy_comps.json"
RAW_CDRAGON = "cdragon_ko_kr.json"
RAW_CDRAGON_META = "content-metadata.json"
RAW_CDRAGON_HEADERS = "cdragon_headers.json"

KST = datetime.timezone(datetime.timedelta(hours=9))


class RefreshError(RuntimeError):
    """수집·검증·적용 실패(기존 스냅샷 보존)."""


# --------------------------------------------------------------------------- #
# 유틸
# --------------------------------------------------------------------------- #
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def kst_now_iso() -> str:
    return datetime.datetime.now(KST).isoformat(timespec="seconds")


def _dump_json(obj: Any) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RefreshError(f"모듈을 불러올 수 없습니다: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------- #
# HTTP 수집
# --------------------------------------------------------------------------- #
def http_get(url: str, timeout: int = 90, retries: int = 2) -> tuple[bytes, dict[str, str]]:
    """GET → (bytes, 소문자 헤더 dict). 2xx 가 아니면 RefreshError."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/plain, */*",
            })
            with urllib.request.urlopen(req, timeout=timeout) as res:  # noqa: S310 - 공개 https 1차 출처
                status = getattr(res, "status", 200)
                body = res.read()
                headers = {k.lower(): v for k, v in res.headers.items()}
            if status != 200:
                raise RefreshError(f"HTTP {status} — {url}")
            if not body:
                raise RefreshError(f"빈 응답 — {url}")
            return body, headers
        except (urllib.error.URLError, TimeoutError, OSError, RefreshError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RefreshError(f"수집 실패 — {url}: {last}")


def fetch_raw(raw_dir: Path, log=print) -> dict[str, bytes]:
    """네트워크에서 4개 1차 출처를 받아 raw_dir 에 캐시하고 바이트를 돌려준다."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, bytes] = {}

    def grab(name: str, url: str, extra_headers: bool = False) -> bytes:
        body, headers = http_get(url)
        (raw_dir / name).write_bytes(body)
        out[name] = body
        if extra_headers:
            keep = {"last-modified": headers.get("last-modified", ""), "etag": headers.get("etag", ""),
                    "date": headers.get("date", "")}
            (raw_dir / RAW_CDRAGON_HEADERS).write_text(json.dumps(keep, ensure_ascii=False, indent=2) + "\n",
                                                       encoding="utf-8")
        log(f"[refresh] 수집 {name}: {len(body):,}B ← {url}")
        return body

    grab(RAW_TA_COMPS, TA_COMPS_LIST_URL)
    grab(RAW_TA_ITEMS, TA_ITEMS_URL)
    grab(RAW_TFA_COMPS, TFA_COMPS_URL)
    grab(RAW_CDRAGON, CDRAGON_KO_URL, extra_headers=True)
    grab(RAW_CDRAGON_META, CDRAGON_META_URL)
    return out


def load_raw(raw_dir: Path) -> dict[str, bytes]:
    """로컬 raw 캐시를 읽는다. 하나라도 없으면 None."""
    names = [RAW_TA_COMPS, RAW_TA_ITEMS, RAW_TFA_COMPS, RAW_CDRAGON, RAW_CDRAGON_META]
    if not all((raw_dir / n).is_file() for n in names):
        return None
    return {n: (raw_dir / n).read_bytes() for n in names}


# --------------------------------------------------------------------------- #
# 이름 해석 (264-A §1-A 와 동일 규칙)
# --------------------------------------------------------------------------- #
def normalize_champion_id(api_name: str) -> str:
    return re.sub(r"19(_[A-Za-z0-9]+)?$", "", re.sub(r"^DA_(19_)?", "", api_name))


def resolve_champions(cdragon: dict, teamplanner: dict) -> dict[str, dict]:
    """teamplanner display_name(영문) → {n: 한국어 name, c: 정규화 champion_id, cost}."""
    champs = {c["apiName"]: c for c in cdragon["sets"][SET_NUMBER]["champions"]}
    en2: dict[str, dict] = {}
    for unit in teamplanner.get("units", []):
        cd = champs.get(unit["character_id"])
        if not cd:
            continue
        en2[unit["display_name"]] = {
            "n": cd["name"],
            "c": normalize_champion_id(unit["character_id"]),
            "cost": cd["cost"],
        }
    return en2


def _deck_carry(en2: dict[str, dict], deck: dict) -> str | None:
    first = str(deck.get("carry") or "").split(" · ")[0].strip()
    for unit in deck.get("units", []):
        if unit.get("name") == first:
            return unit.get("champion_id")
    return None


def _deck_carry_en(en2: dict[str, dict], deck: dict) -> str | None:
    cid = _deck_carry(en2, deck)
    for en, v in en2.items():
        if v["c"] == cid:
            return en
    return None


# --------------------------------------------------------------------------- #
# TFT Analytics 매칭
# --------------------------------------------------------------------------- #
def match_tftanalytics(meta: dict, comps: list[dict], en2: dict[str, dict]) -> tuple[dict[str, dict], dict, list[str]]:
    """덱별 TFT Analytics 공략 매칭 — 겹침 ≥ 7 · main_carry == 우리 캐리.

    반환: ({deck_id: {"comp": comp, "overlap": int, "jaccard": float, "ours": set, "comp_set": set}},
           {deck_id: [candidate, ...]}, unresolved 생략 로그)
    """
    matched: dict[str, dict] = {}
    candidates: dict[str, list[dict]] = {}
    skipped: list[str] = []
    for deck in meta.get("decks", []):
        did = deck["id"]
        ours = {u["champion_id"] for u in deck.get("units", [])}
        carry_en = _deck_carry_en(en2, deck)
        rows: list[dict] = []
        for comp in comps:
            names = [u.get("champion_name") for u in comp.get("board_layout", [])]
            if not names or any(n not in en2 for n in names):
                # 로스터 이름을 해석할 수 없는 공략은 로스터 검증 불가 → 채택하지 않는다.
                continue
            comp_set = {en2[n]["c"] for n in names}
            inter = ours & comp_set
            overlap = len(inter)
            union = ours | comp_set
            jaccard = round(overlap / len(union), 4) if union else 0.0
            rows.append({
                "source": "tftanalytics", "comp_slug": comp.get("slug"), "comp_name": comp.get("name"),
                "overlap": overlap, "our_units": len(ours), "comp_units": len(comp_set),
                "jaccard": jaccard, "our_only": sorted(ours - comp_set), "comp_only": sorted(comp_set - ours),
                "carry": comp.get("main_carry"), "carry_match": bool(carry_en and comp.get("main_carry") == carry_en),
                "_comp_set": comp_set,
            })
        good = [r for r in rows if r["overlap"] >= MIN_OVERLAP and r["carry_match"]]
        good.sort(key=lambda r: (-r["overlap"], -r["jaccard"], str(r["comp_slug"])))
        if good:
            best = good[0]
            comp = next(c for c in comps if c.get("slug") == best["comp_slug"])
            matched[did] = {"comp": comp, "overlap": best["overlap"], "jaccard": best["jaccard"],
                            "ours": ours, "comp_set": best["_comp_set"], "row": best}
        else:
            top = sorted(rows, key=lambda r: (-r["overlap"], -r["jaccard"], str(r["comp_slug"])))
            candidates[did] = [{k: v for k, v in r.items() if not k.startswith("_")} for r in top[:3]]
    if unresolved := [d for d in candidates if not candidates[d]]:
        skipped.append(f"해석 가능한 공략 후보 없음: {unresolved}")
    return matched, candidates, skipped


# --------------------------------------------------------------------------- #
# TFTAcademy fallback (난이도만) — morde
# --------------------------------------------------------------------------- #
def _tfa_cid(api: str, champs: dict) -> str | None:
    if api not in champs:
        return None
    return normalize_champion_id(api)


def match_tftacademy(meta: dict, guides: list[dict], cdragon: dict, en2: dict[str, dict]) -> dict[str, dict]:
    """TFT Analytics 매칭이 없는 덱에 대해 TFTAcademy 후보(겹침 ≥ 7 · 캐리 이름 일치)를 찾는다."""
    champs = {c["apiName"]: c for c in cdragon["sets"][SET_NUMBER]["champions"]}
    out: dict[str, dict] = {}
    for deck in meta.get("decks", []):
        did = deck["id"]
        ours = {u["champion_id"] for u in deck.get("units", [])}
        carry_names = [t.strip() for t in str(deck.get("carry") or "").split(" · ") if t.strip()]
        rows: list[dict] = []
        for guide in guides:
            comp_set = {_tfa_cid(u.get("apiName", ""), champs) for u in (guide.get("finalComp") or [])}
            comp_set.discard(None)
            if not comp_set:
                continue
            inter = ours & comp_set
            union = ours | comp_set
            mc_api = (guide.get("mainChampion") or {}).get("apiName")
            mc_cid = _tfa_cid(mc_api, champs) if mc_api else None
            mc_ko = next((v["n"] for v in en2.values() if v["c"] == mc_cid), None)
            rows.append({
                "source": "tftacademy", "comp_slug": guide.get("compSlug"),
                "comp_name": guide.get("metaTitle") or guide.get("title"),
                "overlap": len(inter), "our_units": len(ours), "comp_units": len(comp_set),
                "jaccard": round(len(inter) / len(union), 4) if union else 0.0,
                "our_only": sorted(ours - comp_set), "comp_only": sorted(comp_set - ours),
                "carry": mc_api, "carry_match": bool(mc_ko and mc_ko in carry_names),
                "_guide": guide, "_comp_set": comp_set,
            })
        good = [r for r in rows if r["overlap"] >= MIN_OVERLAP and r["carry_match"]]
        good.sort(key=lambda r: (-r["overlap"], -r["jaccard"], str(r["comp_slug"])))
        if good:
            best = good[0]
            out[did] = {"guide": best["_guide"], "row": best, "ours": ours, "comp_set": best["_comp_set"],
                        "best": {k: v for k, v in best.items() if not k.startswith("_")}}
    return out


# --------------------------------------------------------------------------- #
# 스냅샷 생성 — CommunityDragon 증강 등급
# --------------------------------------------------------------------------- #
def build_augment_grades_snapshot(cdragon_bytes: bytes, cdragon: dict, content_meta: dict,
                                  headers: dict[str, str], fetched_at: str, meta: dict) -> tuple[dict, list[str]]:
    problems: list[str] = []
    items = cdragon.get("items")
    if not isinstance(items, list):
        raise RefreshError("cdragon ko_kr.json 에 items[] 가 없습니다")
    augs = [x for x in items
            if x.get("isAugment") and str(x.get("apiName") or "").startswith("DA_") and x.get("tier")]
    by: dict[str, list[dict]] = {}
    for x in augs:
        by.setdefault(x.get("name"), []).append(x)
    aug_snap: dict[str, dict] = {}
    ambiguous: list[dict] = []
    for name, rows in sorted(by.items()):
        if not isinstance(name, str) or not name.strip():
            problems.append("증강 이름이 비어 있는 항목")
            continue
        tiers = {r["tier"] for r in rows}
        if len(tiers) != 1 or next(iter(tiers)) not in GRADE_LABELS:
            ambiguous.append({"name": name, "tiers": sorted(str(t) for t in tiers)})
            continue
        tier = next(iter(tiers))
        aug_snap[name] = {
            "grade": GRADE_LABELS[tier],
            "cdragon_tier": tier,
            "api_names": sorted(str(r["apiName"]) for r in rows),
        }
    hub_names = sorted({a["name"] for d in meta.get("decks", []) for a in (d.get("recommended_augments") or [])
                        if isinstance(a, dict) and a.get("name")})
    matched = [n for n in hub_names if n in aug_snap]
    unmatched = [n for n in hub_names if n not in aug_snap]
    last_mod_raw = headers.get("last-modified") or ""
    try:
        last_mod = datetime.datetime.strptime(last_mod_raw, "%a, %d %b %Y %H:%M:%S %Z").strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        last_mod = last_mod_raw or None
    snapshot = {
        "schema_version": "1.0",
        "kind": "tft-augment-grades",
        "provider": "communitydragon",
        "source_url": CDRAGON_KO_URL,
        "source_file_sha256": sha256_bytes(cdragon_bytes),
        "source_file_bytes": len(cdragon_bytes),
        "source_last_modified": last_mod,
        "cdragon_version": content_meta.get("version"),
        "content_metadata_url": CDRAGON_META_URL,
        "fetched_at": fetched_at,
        "locale": "ko_kr",
        "method": (
            "cdragon tft/ko_kr.json items[] 에서 isAugment=true · apiName 이 DA_ 로 시작하는 현 세트 증강 중 "
            "tier(Silver/Gold/Prismatic)가 있는 항목만 추렸다. 이름당 매칭 tier 가 정확히 1개일 때만 등급을 확정하고, "
            "0개 또는 2개 이상이면 미확인(null)으로 둔다. 한글 이름 완전일치만 사용한다."
        ),
        "grade_labels": dict(GRADE_LABELS),
        "counts": {
            "set19_tiered_augments": len(augs),
            "names": len(aug_snap),
            "ambiguous_names": len(ambiguous),
            "hub_recommended_unique": len(hub_names),
            "hub_matched": len(matched),
            "hub_unmatched": len(unmatched),
        },
        "augments": aug_snap,
    }
    return snapshot, problems


# --------------------------------------------------------------------------- #
# 스냅샷 생성 — TFT Analytics / TFTAcademy 외부 보강
# --------------------------------------------------------------------------- #
def _unit_obj(u: dict, en2: dict[str, dict], id2riot: dict[int, str], ta_ko: dict[int, str],
              cditems: dict[str, str]) -> dict:
    name = u.get("champion_name")
    if name not in en2:
        raise RefreshError(f"챔피언 이름 해석 실패: {name!r}")
    ch = en2[name]
    items: list[str] = []
    for iid in u.get("items") or []:
        riot = id2riot.get(iid)
        kor = cditems.get(riot) if riot else None
        if not kor:
            raise RefreshError(f"아이템 해석 실패: id={iid}")
        if ta_ko.get(iid) != kor:
            raise RefreshError(f"아이템 이름 불일치: id={iid} TFT Analytics={ta_ko.get(iid)!r} cdragon={kor!r}")
        items.append(kor)
    pos = str(u.get("position") or "")
    if not _POS_RE.fullmatch(pos):
        raise RefreshError(f"배치 좌표 형식 오류: {pos!r}")
    return {"n": ch["n"], "c": ch["c"], "cost": ch["cost"], "star": int(u.get("star_level") or 0),
            "items": items, "pos": pos}


def _paragraphs(text: str) -> tuple[str | None, str, str]:
    paras = [p.strip() for p in str(text or "").split("\n") if p.strip()]
    intro = [p for p in paras if not p.startswith("Stage ")]
    s2 = next((p for p in paras if p.startswith("Stage 2:")), "")
    s3 = next((p for p in paras if p.startswith("Stage 3:")), "")
    return (intro[0] if intro else None), s2, s3


def build_fill_snapshot(meta: dict, raw: dict[str, bytes], ta_matched: dict[str, dict],
                        tfa_matched: dict[str, dict], ta_all_candidates: dict[str, list[dict]],
                        fetched_at: str) -> tuple[dict, list[str]]:
    problems: list[str] = []
    cdragon = json.loads(raw[RAW_CDRAGON].decode("utf-8"))
    teamplanner = json.loads(TEAMPLANNER_PATH.read_text(encoding="utf-8"))
    ta_items = json.loads(raw[RAW_TA_ITEMS].decode("utf-8"))
    en2 = resolve_champions(cdragon, teamplanner)
    id2riot = {it["id"]: it["riot_id"] for it in ta_items if it.get("id") is not None and it.get("riot_id")}
    ta_ko = {it["id"]: it.get("name_local") for it in ta_items}
    cditems = {x["apiName"]: x["name"] for x in cdragon.get("items", [])
               if not x.get("isAugment") and x.get("apiName")}

    decks_fill: dict[str, dict] = {}
    for deck in meta.get("decks", []):
        did = deck["id"]
        if did not in ta_matched:
            continue
        m = ta_matched[did]
        comp = m["comp"]
        slug = comp["slug"]
        api_url = TA_COMP_URL.format(slug=slug)
        body = raw.get(f"ta_comp_{slug}.json")
        if body is None:
            raise RefreshError(f"공략 API 응답 없음: {slug}")
        d = json.loads(body.decode("utf-8"))
        if d.get("slug") != slug:
            raise RefreshError(f"공략 응답 slug 불일치: 요청 {slug} 응답 {d.get('slug')}")
        sb = {str(b.get("stage")): b for b in (d.get("stage_boards") or [])}
        if "2" not in sb or "3" not in sb:
            raise RefreshError(f"{did}: stage_boards 에 2·3 스테이지가 없습니다")
        for st in ("2", "3"):
            if sb[st].get("derived") is not False:
                raise RefreshError(f"{did}: {st}스테이지 보드가 derived={sb[st].get('derived')!r} — 편집 보드가 아님")
        early_units = [_unit_obj(u, en2, id2riot, ta_ko, cditems) for u in sb["2"].get("units", [])]
        mid_units = [_unit_obj(u, en2, id2riot, ta_ko, cditems) for u in sb["3"].get("units", [])]
        intro, s2, s3 = _paragraphs(d.get("when_to_play_local", ""))
        if not s2 or not s3:
            problems.append(f"{did}: when_to_play_local 에 Stage 2/3 문단이 없습니다")
            continue
        if d.get("difficulty") not in DIFF_LABELS:
            problems.append(f"{did}: difficulty 값이 1/2/3 이 아닙니다: {d.get('difficulty')!r}")
            continue
        inter = m["ours"] & m["comp_set"]
        decks_fill[did] = {
            "source": "tftanalytics",
            "comp_slug": slug,
            "comp_name": d.get("name") or comp.get("name"),
            "comp_page": TA_COMP_PAGE.format(slug=slug),
            "api_url": api_url,
            "api_sha256": sha256_bytes(body),
            "comp_updated_at": d.get("updated_at"),
            "match": {
                "overlap": len(inter),
                "our_units": len(m["ours"]),
                "comp_units": len(m["comp_set"]),
                "jaccard": round(len(inter) / len(m["ours"] | m["comp_set"]), 4),
                "our_only": sorted(m["ours"] - m["comp_set"]),
                "comp_only": sorted(m["comp_set"] - m["ours"]),
                "carry": d.get("main_carry"),
            },
            "difficulty": {"raw": d["difficulty"], "level": DIFF_LABELS[d["difficulty"]]},
            "when_to_play": intro,
            "early_board": {
                "stage": "2", "level": sb["2"].get("level"), "derived": False,
                "summary": s2, "units": early_units,
            },
            "mid_board": {
                "stage": "3", "level": sb["3"].get("level"), "derived": False,
                "summary": s3, "units": mid_units,
            },
        }

    # TFTAcademy — TFT Analytics 에서 매칭되지 않은 덱의 난이도만
    tfa_raw = raw[RAW_TFA_COMPS]
    for did, m in tfa_matched.items():
        if did in decks_fill:
            continue
        guide = m["guide"]
        level = TFA_DIFF_LABELS.get(guide.get("difficulty"))
        if not level:
            problems.append(f"{did}: TFTAcademy difficulty 값 해석 불가: {guide.get('difficulty')!r}")
            continue
        ours = m["ours"]
        cs = m["comp_set"]
        inter = ours & cs
        decks_fill[did] = {
            "source": "tftacademy",
            "comp_slug": guide.get("compSlug"),
            "comp_name": guide.get("title"),
            "comp_title": guide.get("metaTitle"),
            "comp_page": TFA_COMP_PAGE.format(slug=guide.get("compSlug")),
            "api_url": TFA_COMPS_URL,
            "api_sha256": sha256_bytes(tfa_raw),
            "comp_updated_at": guide.get("updated"),
            "match": {
                "overlap": len(inter),
                "our_units": len(ours),
                "comp_units": len(cs),
                "jaccard": round(len(inter) / len(ours | cs), 4),
                "our_only": sorted(ours - cs),
                "comp_only": sorted(cs - ours),
                "carry": (guide.get("mainChampion") or {}).get("apiName"),
            },
            "difficulty": {"raw": guide.get("difficulty"), "level": level},
            "when_to_play": None,
            "early_board": None,
            "mid_board": None,
            "note": (
                f"TFTAcademy '{guide.get('title')}' — 최종 보드 챔피언 {len(cs)}명 중 {len(inter)}명이 로컬 덱과 일치하고 "
                f"캐리가 같아 난이도만 채택했다. TFTAcademy API 는 earlyComp 에 배치 좌표(pos)가 없어 early_board.units 를 "
                f"채우지 않았고, mid 보드 필드도 없다. TFT Analytics 에는 로스터 겹침 ≥ {MIN_OVERLAP} · 캐리 일치 공략이 없었다."
            ),
        }

    # 매칭 안 된 덱 — 후보 증거(unmatched)
    unmatched: dict[str, dict] = {}
    guides = json.loads(tfa_raw.decode("utf-8")).get("guides") or []
    for deck in meta.get("decks", []):
        did = deck["id"]
        if did in decks_fill:
            continue
        cands = list(ta_all_candidates.get(did) or [])
        # TFTAcademy 후보(겹침 상위)도 증거로 남긴다
        champs = {c["apiName"]: c for c in cdragon["sets"][SET_NUMBER]["champions"]}
        ours = {u["champion_id"] for u in deck.get("units", [])}
        tfa_c: list[dict] = []
        for guide in guides:
            cs = {_tfa_cid(u.get("apiName", ""), champs) for u in (guide.get("finalComp") or [])}
            cs.discard(None)
            inter = ours & cs
            if inter:
                tfa_c.append({
                    "source": "tftacademy", "comp_slug": guide.get("compSlug"),
                    "comp_name": guide.get("metaTitle") or guide.get("title"),
                    "overlap": len(inter), "our_units": len(ours), "comp_units": len(cs),
                    "our_only": sorted(ours - cs), "comp_only": sorted(cs - ours),
                })
        tfa_c.sort(key=lambda r: (-r["overlap"], -r["jaccard"] if "jaccard" in r else 0, str(r["comp_slug"])))
        top_tfa = [c for c in tfa_c if c["overlap"] >= 4][:2]
        ta_top = [c for c in cands if c["overlap"] >= 4][:2]
        orig_keys = ("source", "comp_slug", "comp_name", "overlap", "our_units", "comp_units", "our_only", "comp_only")
        cand_list = [{k: c[k] for k in orig_keys if k in c} for c in (ta_top + top_tfa)]
        ov_txt = ", ".join(f"{c['source']} '{c['comp_slug']}' {c['overlap']}/{c['our_units']}" for c in cand_list) or "후보 없음"
        unmatched[did] = {
            "reason": (
                f"로컬 '{deck.get('name')}' 덱과 최종 로스터가 일치(겹침 ≥ {MIN_OVERLAP} · 캐리 일치)하는 1차 출처 공략이 없다. "
                f"상위 후보: {ov_txt} — 다른 변형으로 판단해 difficulty·when_to_play·early_board.units·mid_board 를 모두 null 로 남겼다."
            ),
            "candidates": cand_list,
        }

    fill_snapshot = {
        "schema_version": "1.0",
        "kind": "tft-ssot-external-fill",
        "set": SET,
        "fetched_at": fetched_at,
        "patch_label": PATCH_LABEL,
        "sources": {
            "tftanalytics": {
                "name": "TFT Analytics (한국어 공개 덱 공략)",
                "page_url_pattern": TA_COMP_PAGE,
                "api_url_pattern": TA_COMP_URL,
                "items_url": TA_ITEMS_URL,
                "comps_list_url": TA_COMPS_LIST_URL,
                "patch": TA_PATCH,
                "difficulty_labels": {str(k): v for k, v in DIFF_LABELS.items()},
                "difficulty_source": "각 공략 페이지 머리말의 '난이도: 쉬움/보통/어려움' 문구 = API difficulty 1/2/3 (페이지 실측 확인)",
                "name_resolution": (
                    "챔피언: API champion_name(영문) → data/tft/sources/teamplanner_TFTSet19.json display_name 완전일치 → "
                    "cdragon sets[19].champions apiName → 한국어 name·cost, champion_id 는 team planner 정규화 id. "
                    "item: API 의 숫자 item id → /items 의 riot_id → cdragon items[].apiName → 한국어 name "
                    "(같은 id 에 대해 /items name_local 과 cdragon 한국어 name 완전일치만 채택)."
                ),
                "match_rule": "최종 로스터(board_layout) 겹침 ≥ 7 · main_carry == 로컬 덱 캐리인 공략만 채택(추측 0건).",
            },
            "tftacademy": {
                "name": "TFTAcademy (공개 덱 목록 API)",
                "page_url_pattern": TFA_COMP_PAGE,
                "api_url": TFA_COMPS_URL,
                "patch": TFA_PATCH,
                "difficulty_labels": dict(TFA_DIFF_LABELS),
                "note": "TFT Analytics 에 일치 공략이 없는 덱의 난이도 1건에만 사용(로스터 겹침 ≥ 7 · 캐리 일치).",
            },
        },
        "paragraph_mapping": {
            "when_to_play": "when_to_play_local 에서 'Stage N:' 으로 시작하지 않는 도입 문단(있을 때만). Stage 2/3/4 문단은 보드 설명·leveling_steps 와 중복이라 넣지 않는다. 도입 문단이 없으면 when_to_play=null.",
            "early_board.summary": "when_to_play_local 의 'Stage 2:' 문단 = early_board.units(2스테이지 4레벨 보드)를 그대로 설명하는 원문.",
            "mid_board.summary": "when_to_play_local 의 'Stage 3:' 문단 = mid_board.units(3스테이지 6레벨 보드)를 설명하는 원문.",
        },
        "decks": decks_fill,
        "unmatched": unmatched,
    }
    return fill_snapshot, problems


# --------------------------------------------------------------------------- #
# 스냅샷 자체 검증 (커밋본·신규본 모두에 적용)
# --------------------------------------------------------------------------- #
def _strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def validate_fill_snapshot(fill: dict, meta: dict) -> list[str]:
    problems: list[str] = []
    if not isinstance(fill, dict) or fill.get("kind") != "tft-ssot-external-fill":
        return ["fill 스냅샷 kind 오류"]
    if fill.get("set") != SET:
        problems.append(f"fill.set 이 {SET} 이 아님")
    decks = fill.get("decks")
    if not isinstance(decks, dict):
        return problems + ["fill.decks 객체 없음"]
    meta_ids = [d["id"] for d in meta.get("decks", [])]
    for did, fd in decks.items():
        if did not in meta_ids:
            problems.append(f"fill.decks.{did}: meta 에 없는 덱")
            continue
        if not isinstance(fd, dict):
            problems.append(f"fill.decks.{did}: 객체 아님")
            continue
        if not fd.get("comp_slug") or not fd.get("api_url") or not fd.get("comp_page"):
            problems.append(f"fill.decks.{did}: comp_slug/api_url/comp_page 누락")
        if not isinstance(fd.get("api_sha256"), str) or not _SHA_RE.fullmatch(fd["api_sha256"]):
            problems.append(f"fill.decks.{did}: api_sha256 형식 오류")
        d = fd.get("difficulty")
        if d is not None:
            if not isinstance(d, dict) or d.get("level") not in ("쉬움", "보통", "어려움"):
                problems.append(f"fill.decks.{did}: difficulty.level 오류")
            if d.get("raw") not in (1, 2, 3, "EASY", "MEDIUM", "HARD"):
                problems.append(f"fill.decks.{did}: difficulty.raw 오류")
        if fd.get("when_to_play") is not None and not (isinstance(fd["when_to_play"], str) and fd["when_to_play"].strip()):
            problems.append(f"fill.decks.{did}: when_to_play 빈 문자열")
        for key, stage, level, n_units in (("early_board", "2", 4, 4), ("mid_board", "3", 6, 6)):
            b = fd.get(key)
            if b is None:
                continue
            if not isinstance(b, dict):
                problems.append(f"fill.decks.{did}: {key} 객체 아님")
                continue
            if b.get("stage") != stage or b.get("derived") is not False:
                problems.append(f"fill.decks.{did}: {key} stage/derived 오류")
            if b.get("level") != level:
                problems.append(f"fill.decks.{did}: {key}.level 이 {level} 이 아님")
            if not (isinstance(b.get("summary"), str) and b["summary"].strip()):
                problems.append(f"fill.decks.{did}: {key}.summary 없음")
            units = b.get("units")
            if not isinstance(units, list) or not units:
                problems.append(f"fill.decks.{did}: {key}.units 없음")
                continue
            if len(units) != n_units:
                problems.append(f"fill.decks.{did}: {key}.units {len(units)}기(기대 {n_units})")
            positions = []
            for u in units:
                if not isinstance(u, dict) or set(u) != {"n", "c", "cost", "star", "items", "pos"}:
                    problems.append(f"fill.decks.{did}: {key} 유닛 스키마 오류")
                    continue
                positions.append(u["pos"])
                if not _POS_RE.fullmatch(str(u["pos"])):
                    problems.append(f"fill.decks.{did}: {key} 좌표 오류 {u['pos']!r}")
                if not (isinstance(u["cost"], int) and 1 <= u["cost"] <= 7):
                    problems.append(f"fill.decks.{did}: {key} cost 오류")
                if not (isinstance(u["star"], int) and 1 <= u["star"] <= 3):
                    problems.append(f"fill.decks.{did}: {key} star 오류")
            if len(positions) != len(set(positions)):
                problems.append(f"fill.decks.{did}: {key} 좌표 중복")
        if fd.get("source") == "tftacademy":
            if fd.get("early_board") is not None or fd.get("mid_board") is not None:
                problems.append(f"fill.decks.{did}: TFTAcademy 출처인데 보드가 채워짐")
            if fd.get("when_to_play") is not None:
                problems.append(f"fill.decks.{did}: TFTAcademy 출처인데 when_to_play 가 채워짐")
    # 금지 문자열
    for s in _strings(fill):
        if not s.strip() or s != s.strip():
            problems.append(f"fill 스냅샷 빈 문자열/공백: {s!r}")
            break
        low = s.lower()
        if any(bad.lower() in low for bad in _BLANK_TOKENS):
            problems.append(f"fill 스냅샷 플레이스홀더 의심: {s[:60]!r}")
            break
    # meta 쪽 값과의 대응(스냅샷만 있고 meta 가 비거나 반대면 불일치)
    meta_by = {d["id"]: d for d in meta.get("decks", [])}
    for did, fd in decks.items():
        deck = meta_by.get(did)
        if not deck:
            continue
        if fd.get("difficulty") and (deck.get("difficulty") or {}).get("level") != fd["difficulty"]["level"]:
            problems.append(f"meta.{did}.difficulty 가 스냅샷과 다름")
    return problems


def validate_grades_snapshot(grades: dict, meta: dict) -> list[str]:
    problems: list[str] = []
    if not isinstance(grades, dict) or grades.get("kind") != "tft-augment-grades":
        return ["grades 스냅샷 kind 오류"]
    if grades.get("provider") != "communitydragon" or not str(grades.get("source_url", "")).endswith("/cdragon/tft/ko_kr.json"):
        problems.append("grades provider/source_url 오류")
    if not _SHA_RE.fullmatch(str(grades.get("source_file_sha256") or "")):
        problems.append("grades.source_file_sha256 형식 오류")
    augs = grades.get("augments")
    if not isinstance(augs, dict) or not augs:
        return problems + ["grades.augments 없음"]
    for name, row in augs.items():
        if not isinstance(row, dict) or row.get("grade") not in ("실버", "골드", "프리즘"):
            problems.append(f"grades.augments[{name!r}] grade 오류")
            break
        if row.get("cdragon_tier") not in GRADE_LABELS or GRADE_LABELS[row["cdragon_tier"]] != row.get("grade"):
            problems.append(f"grades.augments[{name!r}] tier-grade 불일치")
            break
        if not row.get("api_names") or any(not str(a).startswith("DA_") for a in row["api_names"]):
            problems.append(f"grades.augments[{name!r}] api_names 오류")
            break
    counts = grades.get("counts") or {}
    if counts.get("ambiguous_names") != 0:
        problems.append("grades.counts.ambiguous_names 가 0 이 아님")
    if counts.get("names") != len(augs):
        problems.append("grades.counts.names 가 augments 수와 다름")
    if counts.get("hub_matched") != counts.get("hub_recommended_unique"):
        problems.append("grades.counts: 허브 추천 증강이 전부 매칭되지 않음")
    # meta 추천 증강 등급 재대조
    for deck in meta.get("decks", []):
        for a in deck.get("recommended_augments") or []:
            row = augs.get(a.get("name"))
            if not row or row.get("grade") != a.get("grade"):
                problems.append(f"meta.{deck['id']} 증강 {a.get('name')!r} 등급 불일치")
                break
    return problems


# --------------------------------------------------------------------------- #
# meta-light 50KB 가드 · team_code 확인
# --------------------------------------------------------------------------- #
def meta_light_bytes(meta: dict) -> int:
    build = _load_module(BUILD_SCRIPT, "_tierq_build_265a")
    light = build.build_tft_meta_light(meta)
    return len(json.dumps(light, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + 1


def team_code_status(meta: dict) -> tuple[int, int]:
    decks = meta.get("decks", [])
    verified = sum(1 for d in decks if d.get("team_code_status") == "verified"
                   and TEAM_CODE_RE.fullmatch(str(d.get("team_code") or "")))
    return verified, len(decks)


# --------------------------------------------------------------------------- #
# 스테이징 적용(tft_academy_ssot.py --apply → --check) + 가드
# --------------------------------------------------------------------------- #
def stage_and_apply(fill_bytes: bytes, grades_bytes: bytes, meta_bytes: bytes,
                    workdir: Path, log=print) -> tuple[bytes, int]:
    """임시 디렉터리에서 스냅샷·meta 를 검증·적용한다. 성공 시 (새 meta 바이트, meta-light 바이트 수)."""
    fill_p = workdir / "fill.json"
    grades_p = workdir / "grades.json"
    meta_p = workdir / "meta.json"
    fill_p.write_bytes(fill_bytes)
    grades_p.write_bytes(grades_bytes)
    meta_p.write_bytes(meta_bytes)

    for cmd in (
        [sys.executable, str(SSOT_SCRIPT), "--apply", "--meta", str(meta_p), "--fill", str(fill_p), "--grades", str(grades_p)],
        [sys.executable, str(SSOT_SCRIPT), "--check", "--meta", str(meta_p), "--fill", str(fill_p), "--grades", str(grades_p)],
    ):
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if res.returncode != 0:
            raise RefreshError(f"tft_academy_ssot 실패({cmd[2]}): {res.stderr.strip()[:2000]}")
        if res.stdout.strip():
            log(f"[refresh] {res.stdout.strip().splitlines()[-1]}")
    new_meta_bytes = meta_p.read_bytes()
    meta = json.loads(new_meta_bytes.decode("utf-8"))
    light_bytes = meta_light_bytes(meta)
    if light_bytes >= MAX_META_LIGHT_BYTES:
        raise RefreshError(f"meta-light.json 가드 실패: {light_bytes:,}B ≥ {MAX_META_LIGHT_BYTES:,}B")
    verified, total = team_code_status(meta)
    if total != 11 or verified != total:
        raise RefreshError(f"team_code 가드 실패: verified {verified}/{total}")
    return new_meta_bytes, light_bytes


def validate_staged(new_fill_bytes: bytes, new_grades_bytes: bytes, new_meta_bytes: bytes) -> list[str]:
    fill = json.loads(new_fill_bytes.decode("utf-8"))
    grades = json.loads(new_grades_bytes.decode("utf-8"))
    meta = json.loads(new_meta_bytes.decode("utf-8"))
    problems = validate_fill_snapshot(fill, meta) + validate_grades_snapshot(grades, meta)
    return problems


# --------------------------------------------------------------------------- #
# 원자적 쓰기
# --------------------------------------------------------------------------- #
def atomic_write_many(items: list[tuple[Path, bytes]], log=print) -> list[Path]:
    """여러 파일을 한 번에 바꿔 쓴다. 중간에 실패하면 원본 바이트로 되돌린다."""
    originals: dict[Path, bytes | None] = {p: (p.read_bytes() if p.exists() else None) for p, _ in items}
    temps: dict[Path, Path] = {}
    done: list[Path] = []
    try:
        for path, data in items:
            if originals[path] == data:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            temps[path] = Path(tmp_name)
        for path, tmp in list(temps.items()):
            os.replace(tmp, path)
            done.append(path)
            del temps[path]
        return done
    except Exception:
        # 쓰다 만 파일을 원본으로 되돌린다
        for path, tmp in list(temps.items()):
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        for path in done:
            old = originals.get(path)
            if old is None:
                continue
            try:
                path.write_bytes(old)
            except OSError:
                pass
        # os.replace 는 성공했는데 뒤에서 예외가 난 경우까지 포함해 원본과 다른 파일을 모두 복원
        for path, old in originals.items():
            if old is None or path in done:
                continue
            try:
                if path.exists() and path.read_bytes() != old:
                    path.write_bytes(old)
            except OSError:
                pass
        raise


# --------------------------------------------------------------------------- #
# 모드: refresh / offline / check
# --------------------------------------------------------------------------- #
def _summary(mode: str, ok: bool, *, fill_sha: str | None = None, grades_sha: str | None = None,
             changed: list[str] | None = None, meta_light: int | None = None,
             fill_counts: dict | None = None, problems: list[str] | None = None,
             matched: dict | None = None) -> dict:
    return {
        "mode": mode, "ok": ok,
        "fill_sha256": fill_sha, "grades_sha256": grades_sha,
        "changed_files": changed or [], "meta_light_bytes": meta_light,
        "fill_counts": fill_counts, "decks_matched": matched or {},
        "problems": problems or [],
    }


def _print_summary(summary: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return
    print(f"[refresh] mode={summary['mode']} ok={summary['ok']}")
    if summary.get("fill_counts"):
        print("[refresh] fill_counts:", json.dumps(summary["fill_counts"], ensure_ascii=False))
    if summary.get("decks_matched"):
        print("[refresh] decks_matched:", json.dumps(summary["decks_matched"], ensure_ascii=False))
    if summary.get("meta_light_bytes") is not None:
        print(f"[refresh] meta-light.json: {summary['meta_light_bytes']:,}B (< {MAX_META_LIGHT_BYTES:,}B)")
    if summary["mode"] != "check":
        print("[refresh] changed:", ", ".join(summary["changed_files"]) or "(없음 — 바이트 동일)")
    for p in summary.get("problems", []):
        print("  - 문제:", p, file=sys.stderr)


def run_refresh(args, log=print, as_json=False) -> int:
    """네트워크(또는 raw 캐시)로 스냅샷을 다시 만들고 검증·적용한다."""
    raw_dir = Path(args.raw_dir).resolve() if args.raw_dir else None
    mode = "offline" if args.offline else ("dry-run" if args.dry_run else "refresh")
    try:
        orig_fill = FILL_PATH.read_bytes()
        orig_grades = GRADES_PATH.read_bytes()
        orig_meta = META_PATH.read_bytes()

        raw: dict[str, bytes] | None = None
        if args.offline:
            if raw_dir and raw_dir.is_dir():
                raw = load_raw(raw_dir)
        else:
            if args.dry_run and raw_dir and load_raw(raw_dir):
                raw = load_raw(raw_dir)
            else:
                raw = fetch_raw(raw_dir or Path(tempfile.mkdtemp(prefix="tft-raw-")), log=log)

        meta_for_match = json.loads(orig_meta.decode("utf-8"))
        cdragon = json.loads(raw[RAW_CDRAGON].decode("utf-8")) if raw else None
        teamplanner = json.loads(TEAMPLANNER_PATH.read_text(encoding="utf-8"))

        if raw is not None:
            fetched_at = kst_now_iso()
            # 1) TFT Analytics 후보 매칭 (목록 API) → 매칭된 공략만 상세 API 재수집
            en2 = resolve_champions(cdragon, teamplanner)
            comps = json.loads(raw[RAW_TA_COMPS].decode("utf-8"))
            if not isinstance(comps, list):
                raise RefreshError("TFT Analytics 공략 목록이 배열이 아닙니다")
            ta_matched, ta_cands, notes = match_tftanalytics(meta_for_match, comps, en2)
            for n in notes:
                log(f"[refresh] 안내: {n}")
            raw = dict(raw)
            for did, m in sorted(ta_matched.items()):
                slug = m["comp"]["slug"]
                key = f"ta_comp_{slug}.json"
                cached = raw_dir / key if raw_dir else None
                if (args.offline or args.dry_run) and cached and cached.is_file():
                    raw[key] = cached.read_bytes()
                else:
                    if args.offline:
                        raise RefreshError(f"--offline raw 캐시에 {key} 가 없습니다 ({raw_dir})")
                    body, _ = http_get(TA_COMP_URL.format(slug=slug))
                    raw[key] = body
                    if raw_dir:
                        (raw_dir / key).write_bytes(body)
                    log(f"[refresh] 수집 {key}: {len(body):,}B ← {TA_COMP_URL.format(slug=slug)}")
            guides = (json.loads(raw[RAW_TFA_COMPS].decode("utf-8")) or {}).get("guides") or []
            # 2) TFTAcademy 는 TFT Analytics 에서 매칭되지 않은 덱만 (난이도 전용 fallback)
            tfa_all = match_tftacademy(meta_for_match, guides, cdragon, en2)
            tfa_matched = {k: v for k, v in tfa_all.items() if k not in ta_matched}

            headers = {}
            if raw_dir and (raw_dir / RAW_CDRAGON_HEADERS).is_file():
                headers = json.loads((raw_dir / RAW_CDRAGON_HEADERS).read_text(encoding="utf-8"))
            content_meta = json.loads(raw[RAW_CDRAGON_META].decode("utf-8"))

            new_grades, gp = build_augment_grades_snapshot(
                raw[RAW_CDRAGON], cdragon, content_meta, headers, fetched_at, meta_for_match)
            new_fill, fp = build_fill_snapshot(
                meta_for_match, raw, ta_matched, tfa_matched, ta_cands, fetched_at)
            pre_problems = [p for p in (gp + fp) if p]
            if pre_problems:
                raise RefreshError("스냅샷 생성 검증 실패: " + " | ".join(pre_problems[:5]))
            fill_bytes = _dump_json(new_fill)
            grades_bytes = _dump_json(new_grades)
            matched_meta = {did: {"source": new_fill["decks"][did]["source"], "comp_slug": new_fill["decks"][did]["comp_slug"]}
                            for did in sorted(new_fill["decks"])}
        else:
            # raw 캐시 없음 → 커밋된 스냅샷을 그대로 재검증·재적용
            log("[refresh] raw 캐시가 없어 커밋된 스냅샷으로 재검증·재적용합니다(--offline)")
            fill_bytes, grades_bytes = orig_fill, orig_grades
            matched_meta = {}

        graded_pre = validate_fill_snapshot(json.loads(fill_bytes.decode("utf-8")), meta_for_match)
        graded_pre += validate_grades_snapshot(json.loads(grades_bytes.decode("utf-8")), meta_for_match)
        if graded_pre:
            raise RefreshError("스냅샷 사전 검증 실패: " + " | ".join(graded_pre[:5]))

        with tempfile.TemporaryDirectory(prefix="tft-stage-") as td:
            new_meta_bytes, light_b = stage_and_apply(fill_bytes, grades_bytes, orig_meta, Path(td), log=log)
            staged_problems = validate_staged(fill_bytes, grades_bytes, new_meta_bytes)
            if staged_problems:
                raise RefreshError("스테이징 검증 실패: " + " | ".join(staged_problems[:5]))
            new_meta = json.loads(new_meta_bytes.decode("utf-8"))
            fill_counts = (new_meta.get("tftacademy_ssot") or {}).get("fill_counts") or {}

        if args.dry_run:
            changed = [str(p.relative_to(ROOT)) for p, b in (
                (FILL_PATH, fill_bytes), (GRADES_PATH, grades_bytes), (META_PATH, new_meta_bytes))
                if p.read_bytes() != b]
            summary = _summary(mode, True, fill_sha=sha256_bytes(fill_bytes), grades_sha=sha256_bytes(grades_bytes),
                               changed=changed, meta_light=light_b, fill_counts=fill_counts, matched=matched_meta)
            _print_summary(summary, as_json)
            return 0

        changed = atomic_write_many([(FILL_PATH, fill_bytes), (GRADES_PATH, grades_bytes), (META_PATH, new_meta_bytes)])
        changed_rel = [str(p.relative_to(ROOT)) for p in changed]
        summary = _summary(mode, True, fill_sha=sha256_bytes(fill_bytes), grades_sha=sha256_bytes(grades_bytes),
                           changed=changed_rel, meta_light=light_b, fill_counts=fill_counts, matched=matched_meta)
        _print_summary(summary, as_json)
        return 0
    except RefreshError as exc:
        summary = _summary(mode, False, problems=[str(exc)])
        _print_summary(summary, as_json)
        print(f"[refresh] 실패 — 기존 스냅샷·meta.json 보존: {exc}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, KeyError, TypeError, ValueError, OSError) as exc:
        # 예상 밖 응답·파손된 캐시도 '실패 + 기존 파일 보존' 으로 끝낸다(부분 기록 없음).
        msg = f"{type(exc).__name__}: {exc}"
        summary = _summary(mode, False, problems=[msg])
        _print_summary(summary, as_json)
        print(f"[refresh] 실패 — 기존 스냅샷·meta.json 보존: {msg}", file=sys.stderr)
        return 1


def run_check(log=print, as_json=False) -> int:
    """읽기 전용 정합 검사 — 스냅샷 스키마 · meta ↔ 스냅샷 · meta-light 50KB · team_code 11/11."""
    problems: list[str] = []
    try:
        fill = json.loads(FILL_PATH.read_text(encoding="utf-8"))
        grades = json.loads(GRADES_PATH.read_text(encoding="utf-8"))
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        summary = _summary("check", False, problems=[f"스냅샷/meta 읽기 실패: {exc}"])
        _print_summary(summary, as_json)
        return 1

    problems += validate_fill_snapshot(fill, meta)
    problems += validate_grades_snapshot(grades, meta)

    # tft_academy_ssot.py --check (meta ↔ 허브·스냅샷 재정규화)
    res = subprocess.run([sys.executable, str(SSOT_SCRIPT), "--check"], cwd=ROOT, capture_output=True, text=True)
    if res.returncode != 0:
        problems.append("tft_academy_ssot.py --check 실패: " + res.stderr.strip()[:800])

    # meta-light 50KB 가드
    try:
        light_b = meta_light_bytes(meta)
        if light_b >= MAX_META_LIGHT_BYTES:
            problems.append(f"meta-light.json {light_b:,}B ≥ {MAX_META_LIGHT_BYTES:,}B")
    except Exception as exc:  # noqa: BLE001
        light_b = None
        problems.append(f"meta-light 계산 실패: {exc}")

    # team_code 11/11
    verified, total = team_code_status(meta)
    if total != 11 or verified != total:
        problems.append(f"team_code verified {verified}/{total}")

    # 스냅샷 ↔ meta 외부 블록 추적
    block = meta.get("tftacademy_ssot") or {}
    ext = block.get("external_fill") or {}
    if ext.get("fetched_at") != fill.get("fetched_at"):
        problems.append("meta.tftacademy_ssot.external_fill.fetched_at 이 fill 스냅샷과 다름")
    ag = block.get("augment_grades") or {}
    if ag.get("source_file_sha256") != grades.get("source_file_sha256"):
        problems.append("meta.tftacademy_ssot.augment_grades.source_file_sha256 이 grades 스냅샷과 다름")
    if set((ext.get("decks") or {})) != set(fill.get("decks") or {}):
        problems.append("meta.external_fill.decks 와 fill 스냅샷 decks 불일치")

    fill_counts = block.get("fill_counts") or {}
    summary = _summary("check", not problems, fill_sha=sha256_file(FILL_PATH), grades_sha=sha256_file(GRADES_PATH),
                       changed=[], meta_light=light_b, fill_counts=fill_counts, problems=problems)
    _print_summary(summary, as_json)
    return 0 if not problems else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="265-A: TFT SSOT 보강 스냅샷 원커맨드 자동 갱신 파이프라인")
    ap.add_argument("--check", action="store_true", help="읽기 전용 정합 검사(네트워크·쓰기 없음)")
    ap.add_argument("--offline", action="store_true", help="네트워크 없이 raw 캐시(또는 커밋 스냅샷)로 재검증·재적용")
    ap.add_argument("--dry-run", action="store_true", help="수집·검증만, 파일 쓰기 없음")
    ap.add_argument("--raw-dir", default=None, help="1차 출처 원본 응답 캐시 디렉터리(--offline 입력)")
    ap.add_argument("--json", action="store_true", help="요약을 JSON 으로 출력")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.check and (args.offline or args.dry_run):
        print("--check 는 --offline/--dry-run 과 함께 쓰지 않습니다", file=sys.stderr)
        return 2
    if args.check:
        return run_check(as_json=args.json)
    log = (lambda msg: print(msg, file=sys.stderr)) if args.json else print
    return run_refresh(args, log=log, as_json=args.json)


if __name__ == "__main__":
    raise SystemExit(main())
