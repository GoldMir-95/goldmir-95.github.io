#!/usr/bin/env python3
"""LoL 솔로 랭크 데이터 동기화.

페이지(lol-solo.js)는 런타임에 최신 데이터를 직접 조회해 자동 갱신되고,
이 스크립트는 같은 소스를 스냅샷(data/lol/solo-snapshot.json)으로 남겨
오프라인 폴백·변경 감지·검증에 쓴다. auto_refresh와 함께 매일 돌릴 수 있다.

소스(전부 공개 JSON, 수치 날조 없음):
  - Riot Data Dragon versions.json + champion.json(ko_KR) + runesReforged.json(ko_KR)
  - 공개 포지션 플레이 비율(championrates.json)
승률·픽률·밴률은 이 소스들에 없으므로 스냅샷에 넣지 않는다.
실측 집계가 확보된 챔피언만 페이지 내장 데이터로 표시한다.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "lol" / "solo-snapshot.json"
DATA_JS = ROOT / "site" / "static" / "js" / "lol-solo-data.js"
KST = timezone(timedelta(hours=9))
UA = "nexa-sync-lol-meta/1.0 (+https://goldmir-95.github.io/)"
DDRAGON = "https://ddragon.leagueoflegends.com"
RATES_URL = ("https://cdn.merakianalytics.com/riot/lol/resources/latest/"
             "en-US/championrates.json")
POSITIONS = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")


def http_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_snapshot(versions, champions, runes, rates, today: str) -> dict:
    ver = versions[0]
    champs = []
    for c in champions["data"].values():
        entry = {"id": c["id"], "numId": c["key"], "name": c["name"],
                 "title": c["title"], "tags": c.get("tags", []),
                 "info": c.get("info", {}), "partype": c.get("partype", ""),
                 "stats": c.get("stats", {})}
        r = (rates or {}).get("data", {}).get(str(c["key"]), {})
        entry["playRate"] = {p: (r.get(p) or {}).get("playRate")
                             for p in POSITIONS}
        champs.append(entry)
    champs.sort(key=lambda x: x["name"])
    keystones = []
    for path in runes or []:
        slot = (path.get("slots") or [{}])[0]
        for rune in slot.get("runes", []):
            keystones.append({"name": rune["name"], "path": path["name"],
                              "icon": rune["icon"]})
    return {
        "version": ver,
        "patch": ".".join(ver.split(".")[:2]),
        "checked_at": today,
        "sources": [
            {"name": "Riot Data Dragon", "url": f"{DDRAGON}/api/versions.json"},
            {"name": "공개 포지션 플레이 비율", "url": RATES_URL},
        ],
        "rates_patch": (rates or {}).get("patch"),
        "champion_count": len(champs),
        "champions": champs,
        "keystones": keystones,
        "note": "승률·픽률·밴률은 공개 소스에 없어 포함하지 않음. "
                "실측 집계 확보분만 페이지에 표시.",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="쓰지 않고 최신 버전·챔피언 수만 확인")
    ap.add_argument("--fixture-dir", type=Path,
                    help="오프라인 응답 디렉터리(versions/champion/runes/rates.json)")
    args = ap.parse_args()
    today = datetime.now(KST).strftime("%Y-%m-%d")
    try:
        if args.fixture_dir:
            load = lambda n: json.loads((args.fixture_dir / n).read_text(encoding="utf-8"))
            versions, champions, runes, rates = (load("versions.json"),
                                                 load("champion.json"),
                                                 load("runes.json"),
                                                 load("rates.json"))
        else:
            versions = http_json(f"{DDRAGON}/api/versions.json")
            ver = versions[0]
            champions = http_json(f"{DDRAGON}/cdn/{ver}/data/ko_KR/champion.json")
            runes = http_json(f"{DDRAGON}/cdn/{ver}/data/ko_KR/runesReforged.json")
            try:
                rates = http_json(RATES_URL)
            except Exception as exc:  # 비율 실패 시 챔피언·룬만으로 진행
                print(f"[sync-lol] 포지션 비율 조회 실패(건너뜀): {exc}")
                rates = None
    except Exception as exc:
        print(f"[sync-lol] 조회 실패, 기존 스냅샷 유지: {exc}")
        return 0
    snap = build_snapshot(versions, champions, runes, rates, today)
    print(f"[sync-lol] {snap['version']} 챔피언 {snap['champion_count']}명 "
          f"핵심 룬 {len(snap['keystones'])}개 rates_patch={snap['rates_patch']}")
    if args.check:
        return 0
    # 포지션 비율 소스는 CORS 헤더가 없어 브라우저 직접 조회가 막힌다.
    # 내장 JS(lol-solo-data.js)로 함께 기록해 페이지가 항상 데이터를 갖게 한다.
    data = {"version": snap["version"], "ratesPatch": snap["rates_patch"],
            "checkedAt": snap["checked_at"],
            "champions": [{"id": c["id"], "numId": c["numId"], "name": c["name"],
                           "title": c["title"], "tags": c["tags"],
                           "info": c["info"], "partype": c["partype"],
                           "stats": c["stats"], "playRate": c["playRate"]}
                          for c in snap["champions"]]}
    js = ("/* 자동 생성: scripts/sync_lol_meta.py — 직접 수정 금지. "
          "포지션 플레이 비율 내장본(CORS 차단 소스의 폴백). */\n"
          "window.__NEXA_LOL_SOLO_DATA__="
          + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
          + ";\n")
    changed = []
    for path, text in ((OUT, json.dumps(snap, ensure_ascii=False, indent=1) + "\n"),
                       (DATA_JS, js)):
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if old != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            changed.append(str(path.relative_to(ROOT)))
    print("[sync-lol] 기록: " + (", ".join(changed) if changed else "변경 없음"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
