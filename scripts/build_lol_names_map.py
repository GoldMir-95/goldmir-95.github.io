#!/usr/bin/env python3
"""269-A: LoL 챔피언 id/en↔ko · 큐 라벨 매핑 모듈 생성기.

    python3 scripts/build_lol_names_map.py            # site/static/js/tierq-269a-lol-names.js 재생성
    python3 scripts/build_lol_names_map.py --check    # 저장된 모듈이 현재 데이터와 같은지 검사 (다르면 rc 1)
    python3 scripts/build_lol_names_map.py --out /tmp/x.js

원칙
  · 추측·날조 금지: 챔피언 매핑은 저장소에 이미 있는 LoL 데이터에서만 추출한다.
      - data/lol/solo-snapshot.json  champions[].{id, numId, name}  (Riot Data Dragon id + 한국어명)
      - data/lol/champion-live-tier.json  champions[].{slug, name}  (교차 검증)
      - data/lol/duo-synergy.json  champion_reverse_index[].{champ_id, ko}  (교차 검증)
    세 파일이 서로 어긋나면 조용히 넘기지 않고 실패한다.
  · 큐 라벨은 Riot 공식 큐 ID 중 저장소·공개 문서로 확인된 표준 ID만 둔다.
      400/430/490 일반 게임, 420 솔로 랭크, 440 자유 랭크, 450 칼바람 나락, 1700/1710 아레나
    그 밖의 ID 는 모듈의 formatQueue() 가 null 을 돌려준다.
  · 생성 결과는 정렬·직렬화가 결정적이어야 하며 --check 가 바이트 단위로 비교한다.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOLO_SNAPSHOT = ROOT / "data" / "lol" / "solo-snapshot.json"
LIVE_TIER = ROOT / "data" / "lol" / "champion-live-tier.json"
DUO_SYNERGY = ROOT / "data" / "lol" / "duo-synergy.json"
DEFAULT_OUT = ROOT / "site" / "static" / "js" / "tierq-269a-lol-names.js"

# Riot 표준 queue_id → 한국어 라벨 (확인된 ID만 · 나머지는 formatQueue 가 null)
QUEUES: dict[str, str] = {
    "400": "일반 게임",
    "420": "솔로 랭크",
    "430": "일반 게임",
    "440": "자유 랭크",
    "450": "칼바람 나락",
    "490": "일반 게임",
    "1700": "아레나",
    "1710": "아레나",
}

SAFE_ESCAPES = (
    ("<", "\\u003c"),
    (">", "\\u003e"),
    ("&", "\\u0026"),
    ("\u2028", "\\u2028"),
    ("\u2029", "\\u2029"),
)


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _escape_for_js(value) -> str:
    """JSON 문자열을 JS 리터럴로 안전하게 직렬화 (<·>·& 및 줄 구분자 이스케이프)."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    for src, dst in SAFE_ESCAPES:
        text = text.replace(src, dst)
    return text


def load_champions(solo_path: Path = SOLO_SNAPSHOT,
                   live_path: Path = LIVE_TIER,
                   duo_path: Path = DUO_SYNERGY) -> list[dict]:
    """기존 LoL 데이터에서 챔피언 id/en↔ko 를 추출하고 교차 검증한다."""
    solo = _read_json(solo_path)
    raw = solo.get("champions") if isinstance(solo, dict) else None
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{solo_path}: champions 배열이 없습니다")

    champions: list[dict] = []
    seen_ids: dict[str, str] = {}
    seen_ko: dict[str, str] = {}
    seen_num: dict[int, str] = {}
    for entry in raw:
        cid = str(entry.get("id") or "").strip()
        ko = str(entry.get("name") or "").strip()
        num_raw = entry.get("numId")
        if not cid or not ko or num_raw is None or str(num_raw).strip() == "":
            raise ValueError(f"{solo_path}: id/name/numId 가 빠진 항목 {entry!r}")
        try:
            num_id = int(str(num_raw).strip())
        except ValueError as exc:
            raise ValueError(f"{solo_path}: numId 형식 오류 {cid}: {num_raw!r}") from exc
        key = cid.lower()
        if key in seen_ids:
            raise ValueError(f"{solo_path}: 중복 id {cid} ({seen_ids[key]} / {ko})")
        if ko in seen_ko:
            raise ValueError(f"{solo_path}: 중복 한국어명 {ko} ({seen_ko[ko]} / {cid})")
        if num_id in seen_num:
            raise ValueError(f"{solo_path}: 중복 numId {num_id} ({seen_num[num_id]} / {cid})")
        seen_ids[key] = cid
        seen_ko[ko] = cid
        seen_num[num_id] = cid
        champions.append({
            "key": key,
            "id": cid,
            "en": cid,
            "numId": num_id,
            "ko": ko,
        })

    # 교차 검증 1: champion-live-tier.json (slug=소문자 id, name=한국어명)
    if live_path.exists():
        live = _read_json(live_path).get("champions") or []
        for entry in live:
            slug = str(entry.get("slug") or "").strip().lower()
            ko = str(entry.get("name") or "").strip()
            if not slug:
                continue
            if slug not in seen_ids:
                raise ValueError(f"{live_path}: solo-snapshot 에 없는 slug {slug!r}")
            if ko and ko != next(c["ko"] for c in champions if c["key"] == slug):
                raise ValueError(f"{live_path}: 한국어명 불일치 {slug}: {ko!r}")

    # 교차 검증 2: duo-synergy.json champion_reverse_index (champ_id, ko)
    if duo_path.exists():
        reverse = _read_json(duo_path).get("champion_reverse_index") or {}
        if isinstance(reverse, dict):
            by_key = {c["key"]: c for c in champions}
            for cid, meta in reverse.items():
                key = str(cid).strip().lower()
                ko = str((meta or {}).get("ko") or "").strip()
                if key not in by_key:
                    raise ValueError(f"{duo_path}: solo-snapshot 에 없는 champ_id {cid!r}")
                if ko and ko != by_key[key]["ko"]:
                    raise ValueError(f"{duo_path}: 한국어명 불일치 {cid}: {ko!r}")

    champions.sort(key=lambda c: (c["numId"], c["id"]))
    return champions


def render_module(champions: list[dict], queues: dict[str, str] | None = None) -> str:
    queues = queues if queues is not None else QUEUES
    champ_map = {c["key"]: {"id": c["id"], "en": c["en"], "numId": c["numId"], "ko": c["ko"]}
                 for c in champions}
    queue_map = {str(k): str(queues[k]) for k in sorted(queues, key=lambda x: int(x))}
    header = (
        "/* 자동 생성: scripts/build_lol_names_map.py — 직접 수정 금지.\n"
        "   출처: data/lol/solo-snapshot.json (Riot Data Dragon 챔피언 id/numId/ko),\n"
        "         data/lol/champion-live-tier.json · data/lol/duo-synergy.json 교차 검증.\n"
        f"   챔피언 {len(champions)}종 · 큐 {len(queue_map)}종.\n"
        "   큐 라벨은 확인된 Riot 표준 queue_id 만 두며, 모르는 ID 는 formatQueue() 가 null 을 돌려줍니다. */\n"
    )
    body = (
        "(function (root) {\n"
        '  "use strict";\n'
        f"  var CHAMPIONS = {_escape_for_js(champ_map)};\n"
        f"  var QUEUES = {_escape_for_js(queue_map)};\n"
        "  var has = Object.prototype.hasOwnProperty;\n"
        "  var byKey = {}, byKo = {}, byNum = {};\n"
        "  for (var k in CHAMPIONS) {\n"
        "    if (!has.call(CHAMPIONS, k)) continue;\n"
        "    var c = CHAMPIONS[k];\n"
        "    byKey[k] = c;\n"
        "    byKo[c.ko] = c;\n"
        "    byNum[String(c.numId)] = c;\n"
        "  }\n"
        "  function formatChampion(value) {\n"
        "    if (value === null || value === undefined) return null;\n"
        '    if (typeof value !== "string" && typeof value !== "number") return null;\n'
        "    var raw = String(value).trim();\n"
        '    if (!raw) return null;\n'
        "    if (/^\\d+$/.test(raw)) {\n"
        "      return has.call(byNum, raw) ? byNum[raw].ko : raw;\n"
        "    }\n"
        "    if (has.call(byKo, raw)) return byKo[raw].ko;\n"
        "    var lower = raw.toLowerCase();\n"
        "    if (has.call(byKey, lower)) return byKey[lower].ko;\n"
        "    return raw;\n"
        "  }\n"
        "  function formatQueue(queueId) {\n"
        "    if (queueId === null || queueId === undefined) return null;\n"
        '    if (typeof queueId === "number") {\n'
        "      if (!isFinite(queueId) || Math.floor(queueId) !== queueId) return null;\n"
        "      var nk = String(queueId);\n"
        "      return has.call(QUEUES, nk) ? QUEUES[nk] : null;\n"
        "    }\n"
        '    if (typeof queueId !== "string") return null;\n'
        "    var raw = queueId.trim();\n"
        "    if (!/^\\d+$/.test(raw)) return null;\n"
        "    var key = String(parseInt(raw, 10));\n"
        "    return has.call(QUEUES, key) ? QUEUES[key] : null;\n"
        "  }\n"
        "  var API = {\n"
        "    champions: CHAMPIONS,\n"
        "    queues: QUEUES,\n"
        "    formatChampion: formatChampion,\n"
        "    formatQueue: formatQueue\n"
        "  };\n"
        "  root.TIERQ_LOL_NAMES = API;\n"
        '  if (typeof module !== "undefined" && module.exports) module.exports = API;\n'
        '})(typeof window !== "undefined" ? window : this);\n'
    )
    return header + body


def diff_summary(expected: str, actual: str, out_path: Path) -> str:
    diff = difflib.unified_diff(
        actual.splitlines(keepends=True), expected.splitlines(keepends=True),
        fromfile=f"{out_path} (현재)", tofile=f"{out_path} (생성 결과)", n=1,
    )
    text = "".join(diff)
    if len(text) > 4000:
        text = text[:4000] + "\n... (생략)\n"
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="저장된 모듈과 현재 데이터가 같은지만 검사")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="출력 JS 경로")
    ap.add_argument("--solo", type=Path, default=SOLO_SNAPSHOT, help="챔피언 원본 JSON")
    ap.add_argument("--live", type=Path, default=LIVE_TIER, help="교차 검증 JSON 1")
    ap.add_argument("--duo", type=Path, default=DUO_SYNERGY, help="교차 검증 JSON 2")
    args = ap.parse_args(argv)

    try:
        champions = load_champions(args.solo, args.live, args.duo)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"[lol-names] 입력 오류: {exc}", file=sys.stderr)
        return 2

    rendered = render_module(champions, QUEUES)
    out_path: Path = args.out
    if args.check:
        if not out_path.exists():
            print(f"[lol-names] FAIL: {out_path} 가 없습니다 — 스크립트를 실행해 생성하세요.", file=sys.stderr)
            return 1
        current = out_path.read_text(encoding="utf-8")
        if current != rendered:
            print(f"[lol-names] FAIL: {out_path} 가 현재 데이터와 다릅니다 — 재생성 필요.", file=sys.stderr)
            print(diff_summary(rendered, current, out_path), file=sys.stderr)
            return 1
        print(f"[lol-names] OK: {out_path} 최신 · 챔피언 {len(champions)}종 · 큐 {len(QUEUES)}종")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    changed = (not out_path.exists()) or out_path.read_text(encoding="utf-8") != rendered
    if changed:
        out_path.write_text(rendered, encoding="utf-8")
        print(f"[lol-names] 생성: {out_path} · 챔피언 {len(champions)}종 · 큐 {len(QUEUES)}종")
    else:
        print(f"[lol-names] 변경 없음: {out_path} · 챔피언 {len(champions)}종 · 큐 {len(QUEUES)}종")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
