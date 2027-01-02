#!/usr/bin/env python3
"""269-A: data/apps.json `updated` 갱신 후보 리포트 · Draft diff 보조 (독립 CLI · dry-run 기본).

    python3 scripts/prepare_updated_candidate_diff.py
    python3 scripts/prepare_updated_candidate_diff.py --days 18 --as-of 2027-01-02
    python3 scripts/prepare_updated_candidate_diff.py --input-json /tmp/auto-refresh.json
    python3 scripts/prepare_updated_candidate_diff.py --target-date 2027-01-02          # 미리보기 · 파일 무변경
    python3 scripts/prepare_updated_candidate_diff.py --target-date 2027-01-02 --apply  # 명시할 때만 실제 저장

역할
  · `updated` 날짜가 기준 일수(기본 18일 = 21일 경고 임계의 D-3) 이상 지난 허브와
    공식 확인 URL 체크리스트를 보여 준다.
  · `--input-json` 은 scripts/auto_refresh.py --json-out 결과(JSON)를 받아
    warnings[].category == "hub-updated" 항목의 허브도 합친다(앱 목록 기준 일수와 합집합).
  · `--target-date YYYY-MM-DD` 를 주면 후보 허브의 `updated` 를 그 날짜로 바꾼
    data/apps.json unified diff 미리보기를 출력한다. 기본은 dry-run 이며 파일을 바꾸지
    않는다. 실제 저장은 `--apply` 를 함께 준 경우에만 한다.
  · scripts/auto_refresh.py 와 data/pages.json 등 다른 파일은 건드리지 않는다.
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_DEFAULT = ROOT / "data" / "apps.json"
PIPELINE_DEFAULT = ROOT / "data" / "patch-pipeline.json"
KST = timezone(timedelta(hours=9))
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# data/patch-pipeline.json 에 없는 허브의 공식 확인 URL.
# 모두 저장소 안의 기존 공식 링크에서 가져온 것이며, 추측 URL 이 아니다.
OFFICIAL_URLS: dict[str, tuple[str, str]] = {
    "genshin": ("https://genshin.hoyoverse.com/ko/news",
                "site/extra/genshin/index.html 공식 뉴스 링크"),
    "starrail": ("https://hsr.hoyoverse.com/ko-kr/",
                 "site/extra/starrail/index.html 공식 링크"),
    "wuwa": ("https://wutheringwaves.kurogames.com/",
             "site/extra/wuwa/index.html 공식 링크"),
    "maplestory": ("https://maplestory.nexon.com/news/update",
                   "site/extra/maplestory/index.html 공식 업데이트 링크"),
    "sts2": ("https://store.steampowered.com/news/app/2868840",
             "site/extra/sts2/index.html Steam 뉴스 링크"),
    "pokemon": ("https://pokemonkorea.co.kr/pokemon_champions",
                "site/static/js/nexa-shared-data.js GAMES.pokemon.redeem"),
}

# 공식 외부 URL 대신 저장소 내부 원본을 확인해야 하는 도구 허브.
INTERNAL_SOURCES: dict[str, str] = {
    "codes": "site/static/js/nexa-shared-data.js (NEXA_CODES)",
    "calendar": "site/extra/calendar/index.html (일정 SSOT)",
    "my": "site/extra/my/index.html",
    "feed": "site/extra/feed/index.html",
}


def today_kst() -> date:
    return datetime.now(KST).date()


def parse_date(text: str) -> date:
    s = str(text or "").strip()
    if not DATE_RE.match(s):
        raise ValueError(f"날짜 형식은 YYYY-MM-DD 여야 합니다: {text!r}")
    return date.fromisoformat(s)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_pipeline_urls(path: Path) -> dict[str, tuple[str, str]]:
    urls: dict[str, tuple[str, str]] = {}
    if not path.exists():
        return urls
    try:
        data = load_json(path)
    except (OSError, ValueError):
        return urls
    games = data.get("games") if isinstance(data, dict) else None
    if not isinstance(games, dict):
        return urls
    for slug, meta in games.items():
        src = str((meta or {}).get("source_url") or "").strip()
        if src:
            urls[str(slug)] = (src, f"data/patch-pipeline.json games.{slug}.source_url")
    return urls


def parse_input_json(path: Path) -> dict[str, str]:
    """auto_refresh.py --json-out 결과에서 hub-updated 경고의 슬러그를 뽑는다."""
    data = load_json(path)
    out: dict[str, str] = {}
    warnings = data.get("warnings") if isinstance(data, dict) else None
    if not isinstance(warnings, list):
        return out
    for w in warnings:
        if not isinstance(w, dict) or w.get("category") != "hub-updated":
            continue
        slug = str(w.get("slug") or "").strip()
        key = str(w.get("key") or "")
        if not slug and key.startswith("hub-updated:"):
            parts = key.split(":")
            if len(parts) >= 2:
                slug = parts[1].strip()
        if slug:
            out[slug] = str(w.get("message") or "")
    return out


def collect_candidates(apps_data: dict, *, as_of: date, days: int,
                       input_slugs: dict[str, str] | None = None) -> tuple[list[dict], list[str]]:
    """updated 가 days 이상 지난 허브 + input-json 이 지목한 허브(합집합)."""
    apps = apps_data.get("apps") if isinstance(apps_data, dict) else None
    if not isinstance(apps, dict):
        raise ValueError("apps.json 에 apps 객체가 없습니다")
    input_slugs = input_slugs or {}
    candidates: list[dict] = []
    notes: list[str] = []

    for slug in sorted(apps):
        meta = apps.get(slug) or {}
        name = meta.get("name") or {}
        ko = str(name.get("ko") or slug) if isinstance(name, dict) else str(name or slug)
        updated_raw = str(meta.get("updated") or "").strip()[:10]
        try:
            updated = parse_date(updated_raw)
        except ValueError:
            updated = None
        age = (as_of - updated).days if updated else None
        from_input = slug in input_slugs
        due_by_days = age is not None and age >= days
        if updated is None:
            notes.append(f"{slug}: updated 값 없음/형식 오류 ({updated_raw!r})")
        elif age < 0:
            notes.append(f"{slug}: updated {updated_raw} 가 기준일 {as_of.isoformat()} 보다 미래")
        if not (due_by_days or from_input):
            continue
        candidates.append({
            "slug": slug,
            "name": ko,
            "updated": updated_raw,
            "age_days": age,
            "from_input": from_input,
        })
    for slug in sorted(input_slugs):
        if slug not in apps:
            notes.append(f"input-json 의 {slug}: data/apps.json apps 에 없음")

    candidates.sort(key=lambda c: (-(c["age_days"] if c["age_days"] is not None else -10**6), c["slug"]))
    return candidates, notes


def checklist_url(slug: str, pipeline_urls: dict[str, tuple[str, str]]) -> tuple[str | None, str | None]:
    if slug in pipeline_urls:
        return pipeline_urls[slug]
    if slug in OFFICIAL_URLS:
        return OFFICIAL_URLS[slug]
    return None, None


def build_report(candidates: list[dict], *, apps_total: int, as_of: date, days: int,
                 pipeline_urls: dict[str, tuple[str, str]], notes: list[str],
                 target_date: str | None = None) -> str:
    lines: list[str] = [
        f"== updated 갱신 후보 (기준 {as_of.isoformat()} KST · {days}일 이상) ==",
        f"대상 {len(candidates)}곳 / 전체 {apps_total}곳",
    ]
    if not candidates:
        lines.append("- 기준을 넘긴 허브가 없습니다.")
    for i, c in enumerate(candidates, 1):
        age_text = f"{c['age_days']}일 경과" if c["age_days"] is not None else "경과일 계산 불가"
        flag = " · auto-refresh 감지" if c.get("from_input") else ""
        lines.append(f"{i}. {c['slug']} — {c['name']}")
        lines.append(f"   - updated {c['updated'] or '(없음)'} · {age_text}{flag}")
        url, basis = checklist_url(c["slug"], pipeline_urls)
        if url:
            lines.append(f"   - 공식 확인 URL: {url}")
            lines.append(f"     (근거: {basis})")
        elif c["slug"] in INTERNAL_SOURCES:
            lines.append(f"   - 공식 확인 URL: (외부 공식 URL 없음 — 내부 원본 확인: {INTERNAL_SOURCES[c['slug']]})")
        else:
            lines.append("   - 공식 확인 URL: (미등재 — 수동으로 공식 출처 확인)")
        lines.append("   - 체크리스트:")
        lines.append("     [ ] 공식 공지·패치 노트·이벤트 페이지에서 최신 변경 확인")
        lines.append("     [ ] 허브 본문·데이터가 공식 내용과 일치하는지 대조")
        lines.append(f"     [ ] 확인 후 data/apps.json 의 apps.{c['slug']}.updated 를 YYYY-MM-DD 로 갱신")
        if target_date:
            lines.append(f"         (제안 날짜: {target_date})")
    for note in notes:
        lines.append(f"! 참고: {note}")
    return "\n".join(lines)


def build_updated_diff(apps_data: dict, candidates: list[dict], target_date: str,
                       apps_path: Path) -> tuple[str, dict]:
    """후보 허브의 updated 를 target_date 로 바꾼 unified diff 와 수정본 데이터."""
    new_data = copy.deepcopy(apps_data)
    changed: list[str] = []
    for c in candidates:
        slug = c["slug"]
        old = str((new_data["apps"].get(slug) or {}).get("updated") or "")[:10]
        if old == target_date:
            continue
        new_data["apps"][slug]["updated"] = target_date
        changed.append(slug)
    old_text = json.dumps(apps_data, ensure_ascii=False, indent=2) + "\n"
    new_text = json.dumps(new_data, ensure_ascii=False, indent=2) + "\n"
    rel = "data/apps.json" if apps_path == APPS_DEFAULT else str(apps_path)
    diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
        fromfile=f"{rel} (현재)", tofile=f"{rel} (제안 · target {target_date})", n=2,
    ))
    if not diff:
        diff = "(변경 없음 — 이미 같은 updated 입니다)\n"
    return diff, new_data if changed else apps_data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apps", type=Path, default=APPS_DEFAULT)
    ap.add_argument("--pipeline", type=Path, default=PIPELINE_DEFAULT)
    ap.add_argument("--input-json", type=Path, help="auto_refresh.py --json-out 결과 JSON")
    ap.add_argument("--days", type=int, default=18, help="경과 일수 기준 (기본 18)")
    ap.add_argument("--as-of", dest="as_of", help="기준일 YYYY-MM-DD (기본 오늘 KST)")
    ap.add_argument("--target-date", dest="target_date", help="제안 updated 날짜 YYYY-MM-DD")
    ap.add_argument("--apply", action="store_true", help="--target-date 와 함께 줄 때만 실제 저장")
    args = ap.parse_args(argv)

    if args.days < 0:
        print("[updated-candidates] --days 는 0 이상이어야 합니다.", file=sys.stderr)
        return 2
    try:
        as_of = parse_date(args.as_of) if args.as_of else today_kst()
        if args.target_date:
            parse_date(args.target_date)
    except ValueError as exc:
        print(f"[updated-candidates] 날짜 오류: {exc}", file=sys.stderr)
        return 2
    if args.apply and not args.target_date:
        print("[updated-candidates] --apply 는 --target-date 와 함께만 씁니다.", file=sys.stderr)
        return 2

    try:
        apps_data = load_json(args.apps)
    except (OSError, ValueError) as exc:
        print(f"[updated-candidates] apps.json 읽기 실패: {exc}", file=sys.stderr)
        return 2

    input_slugs: dict[str, str] = {}
    if args.input_json:
        try:
            input_slugs = parse_input_json(args.input_json)
        except (OSError, ValueError) as exc:
            print(f"[updated-candidates] input-json 읽기 실패: {exc}", file=sys.stderr)
            return 2

    try:
        candidates, notes = collect_candidates(apps_data, as_of=as_of, days=args.days,
                                               input_slugs=input_slugs)
    except ValueError as exc:
        print(f"[updated-candidates] {exc}", file=sys.stderr)
        return 2

    pipeline_urls = load_pipeline_urls(args.pipeline)
    apps_total = len(apps_data.get("apps") or {})
    print(build_report(candidates, apps_total=apps_total, as_of=as_of, days=args.days,
                       pipeline_urls=pipeline_urls, notes=notes, target_date=args.target_date))

    if args.target_date:
        diff, new_data = build_updated_diff(apps_data, candidates, args.target_date, args.apps)
        header = "== data/apps.json diff (적용)" if args.apply else "== data/apps.json diff (dry-run · 파일 무변경)"
        print("\n" + header + " ==")
        print(diff.rstrip("\n"))
        if args.apply and new_data is not apps_data:
            args.apps.write_text(json.dumps(new_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[updated-candidates] 적용됨: {args.apps}")
        elif args.apply:
            print("[updated-candidates] 바꿀 내용이 없어 저장하지 않았습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
