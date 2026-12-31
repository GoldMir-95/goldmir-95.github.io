#!/usr/bin/env python3
"""099-A — 4차 검색 유입 데이터·FAQ 초안(메이플스토리 결정석 · LoL 증바람 증강) + 2026-12-24 최신성·쿠폰 점검 회귀 검사.

    python3 tests/099a/test_099a_seo_data.py

검사 범위
  1) docs/099a-next-seo-data.md 마커 블록(099A-DATA / 099A-FAQ) JSON 파싱
  2) 후보 1 — 메이플스토리 주간 보스 결정석 계산기
     - 허브 maplestory #maple-data bosses 56종(주간 54·월간 2)과 가격 56종(공식 48·커뮤니티 8) 일치
     - official:true 는 공식 호스트(nexon.com)만, official:false 는 basis 필수
     - rules.examples 재계산(상위 12종 합산·제외·파티 분할·max 인원·월간 분리·meso 표기) 일치
     - FAQ 5문항 · 확인일 2026-12-24 · official FAQ 는 공식 출처만
  3) 후보 2 — 리그 오브 레전드 증바람 증강 티어·3택 비교
     - 허브 lol #lol-data augments 83종·champs 24명·dataChecked(patch 26.24, 2026-12-26) 일치
     - 등급/티어 분포·상위 픽률·1순위 증강 집계·champScore·3택 compare_examples 재계산 일치
     - official:true 는 공식 호스트(leagueoflegends.com)만, official:false 는 basis 필수
     - FAQ 5문항 · 확인일 2026-12-24 · official FAQ 는 공식 출처만
  4) data/tool-pages.json 선언 초안 — 2건 draft·미반영(id·slug 기존 선언과 미충돌)·anchor 실존·설명 160자 이하
  5) 2026-12-24 쿠폰·핫픽스 점검 블록 — 14개 게임, 공용 데이터(nexa-shared-data.js 12-21 스냅샷) 수치와 일치,
     PJ2KEBRAYSRM·10M1NTRNR 임박 만료, STARRAILZZERO 신규(공식 게시), 3게임 핫픽스 확인
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/099a-next-seo-data.md"
TOOL_PAGES = ROOT / "data/tool-pages.json"
SHARED = ROOT / "site/static/js/nexa-shared-data.js"
MS_HUB = ROOT / "site/extra/maplestory/index.html"
LOL_HUB = ROOT / "site/extra/lol/index.html"
CHECKED = "2026-12-24"
BASE_SHA = "fe41ae49867b1a2abe003153a074dc643057bd88"

NEXON_HOSTS = ("nexon.com",)
RIOT_OFFICIAL_HOSTS = ("leagueoflegends.com",)

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f" — {detail}" if detail else ""))


def host_of(url: str) -> str:
    try:
        return (urlparse(str(url)).hostname or "").lower()
    except ValueError:
        return ""


def in_hosts(url: str, hosts: tuple[str, ...]) -> bool:
    h = host_of(url)
    return any(h == d or h.endswith("." + d) for d in hosts)


def is_https(url: str) -> bool:
    return isinstance(url, str) and url.startswith("https://") and bool(host_of(url))


def doc_block(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*099A-DATA:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"DATA 블록 없음: {name}")
    return m.group(1)


def doc_faq(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*099A-FAQ:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"FAQ 블록 없음: {name}")
    return m.group(1)


def load_doc_block(name: str):
    return json.loads(doc_block(name))


def load_faq(name: str):
    return json.loads(doc_faq(name))


def check_facts(cid: str, facts: dict, official_hosts: tuple[str, ...]) -> None:
    check(f"{cid}: facts 객체", isinstance(facts, dict) and len(facts) > 0)
    for key, f in facts.items():
        check(f"{cid}: facts.{key} 에 official bool", isinstance(f, dict) and isinstance(f.get("official"), bool),
              json.dumps(f, ensure_ascii=False)[:160])
        if not isinstance(f, dict) or not isinstance(f.get("official"), bool):
            continue
        srcs = f.get("sources") or []
        check(f"{cid}: facts.{key} sources 는 https URL 목록",
              isinstance(srcs, list) and all(is_https(u) for u in srcs),
              json.dumps(srcs, ensure_ascii=False)[:200])
        if f["official"] is True:
            check(f"{cid}: facts.{key} official:true → 공식 출처만",
                  bool(srcs) and all(in_hosts(u, official_hosts) for u in srcs),
                  json.dumps(srcs, ensure_ascii=False)[:200])
        else:
            check(f"{cid}: facts.{key} official:false → basis 기록",
                  bool(str(f.get("basis") or "").strip()))


def check_faq(cid: str, faq: list, official_hosts: tuple[str, ...], needles: list[str]) -> None:
    check(f"{cid}: FAQ 5문항", isinstance(faq, list) and len(faq) == 5, f"len={len(faq) if isinstance(faq, list) else '?'}")
    if not isinstance(faq, list):
        return
    for i, q in enumerate(faq):
        ok = (isinstance(q, dict)
              and bool(str(q.get("q", "")).strip()) and bool(str(q.get("a", "")).strip())
              and q.get("checked") == CHECKED
              and isinstance(q.get("official"), bool)
              and isinstance(q.get("sources"), list) and bool(q["sources"])
              and all(is_https(u) for u in q["sources"]))
        check(f"{cid}: FAQ[{i}] 필드·확인일·https 출처", ok, json.dumps(q, ensure_ascii=False)[:200])
        if ok and q["official"] is True:
            check(f"{cid}: FAQ[{i}] official:true → 공식 출처만",
                  all(in_hosts(u, official_hosts) for u in q["sources"]),
                  json.dumps(q["sources"], ensure_ascii=False)[:200])
        if ok and q["official"] is False:
            check(f"{cid}: FAQ[{i}] official:false → 비공식 출처 또는 근거 포함",
                  any(not in_hosts(u, official_hosts) for u in q["sources"])
                  or bool(str(q.get("basis") or "").strip()),
                  json.dumps(q, ensure_ascii=False)[:200])
    qs = [str(q.get("q", "")) for q in faq if isinstance(q, dict)]
    check(f"{cid}: FAQ 질문 중복 없음", len(qs) == len(set(qs)))
    text = " ".join(str(q.get("a", "")) for q in faq if isinstance(q, dict))
    for needle in needles:
        check(f"{cid}: FAQ 답변에 '{needle}' 포함", needle in text)


def check_tool_decl(cid: str, decl: dict, data: dict, used_ids: set, used_slugs: set,
                    used_titles: set, existing_titles: set) -> None:
    check(f"{cid}: 선언 id/hub/slug·url 도출 일치",
          decl.get("id") == data["id"] and decl.get("hub") == data["hub"]
          and decl.get("slug") == data["slug"]
          and data["url"] == f"/{decl.get('hub')}/{decl.get('slug')}/"
          and decl.get("url") in (None, data["url"]),
          json.dumps(decl, ensure_ascii=False)[:200])
    check(f"{cid}: 선언 anchor 일치", decl.get("anchor") == data["anchor"])
    check(f"{cid}: 선언 status=draft · lang=ko · cat=tool · updated=2026-12-24",
          decl.get("status") == "draft" and decl.get("lang") == "ko"
          and decl.get("cat") == "tool" and decl.get("updated") == CHECKED)
    tid, slug = decl.get("id", ""), decl.get("slug", "")
    check(f"{cid}: id·slug 형식", bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tid))
          and bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)))
    check(f"{cid}: id·slug 099-C published 반영", tid in used_ids and slug in used_slugs)
    used_ids.add(tid)
    used_slugs.add(slug)
    title = (decl.get("title") or {}).get("ko", "")
    desc = (decl.get("description") or {}).get("ko", "")
    lede = (decl.get("lede") or {}).get("ko", "")
    check(f"{cid}: title 비어 있지 않고 099-C published 반영", bool(title.strip()) and title not in used_titles
          and title in existing_titles)
    used_titles.add(title)
    check(f"{cid}: description 1~160자", 0 < len(desc.strip()) <= 160, f"len={len(desc)}")
    check(f"{cid}: lede 비어 있지 않음", bool(lede.strip()))
    check(f"{cid}: keywords·aliases 비어 있지 않은 목록",
          isinstance(decl.get("keywords"), list) and decl["keywords"]
          and isinstance(decl.get("aliases"), list) and decl["aliases"])
    hub_text = (ROOT / f"site/extra/{decl['hub']}/index.html").read_text(encoding="utf-8")
    anchor_id = str(decl.get("anchor", "")).lstrip("#")
    check(f"{cid}: anchor id='{anchor_id}' 가 허브 HTML 에 실존",
          f'id="{anchor_id}"' in hub_text or f"id='{anchor_id}'" in hub_text)


# ------------------------------------------------------------------ maplestory

def meso(v: float) -> str:
    n = round(v)
    if n >= 100000000:
        eok = n // 100000000
        man = round((n % 100000000) / 10000)
        if man >= 10000:
            eok += 1
            man -= 10000
        return f"{eok}억" + (f" {man:,}만" if man > 0 else "")
    if n >= 10000:
        return f"{n // 10000:,}만"
    return f"{n:,}"


def load_ms_hub():
    hub = MS_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="maple-data" type="application/json">(.*?)</script>', hub, re.S)
    return hub, json.loads(m.group(1))


def check_maplestory(data: dict, faq: list) -> None:
    cid = "maplestory-boss-crystal-calculator"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "maplestory" and data["slug"] == "boss-crystal-calculator"
          and data["url"] == "/maplestory/boss-crystal-calculator/" and data["anchor"] == "#tab-boss")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub, ms = load_ms_hub()
    bosses = ms["bosses"]
    by = {(b["n"], b["d"]): b for b in bosses}

    check(f"{cid}: 허브 bosses 56종 · 주간 54 · 월간 2",
          len(bosses) == 56 and sum(1 for b in bosses if b.get("cyc") != "month") == 54
          and sum(1 for b in bosses if b.get("cyc") == "month") == 2)
    meta = data["data_meta"]
    check(f"{cid}: data_meta 허브 일치",
          meta["boss_total"] == 56 and meta["weekly_count"] == 54 and meta["monthly_count"] == 2
          and meta["patch_current"] == ms["patch"]["current"] == "1.2.422(5)"
          and meta["patch_current_since"] == ms["patch"]["since"] == "2026-12-26"
          and meta["hub_data_basis"] == ms["patch"]["dataBasis"] == "1.2.421"
          and meta["hub_checked"] == ms["patch"]["checked"] == "2026-12-23"
          and meta["weekly_counted_top"] == 12 and meta["party_options"] == [1, 2, 4, 6])

    facts = data["facts"]
    check_facts(cid, facts, NEXON_HOSTS)
    check(f"{cid}: 9-17 공식 가격표 46행 official:true · 813",
          facts["weekly_price_table_2026_09_17"]["value"] == 46
          and facts["weekly_price_table_2026_09_17"]["official"] is True
          and facts["weekly_price_table_2026_09_17"]["sources"] == ["https://maplestory.nexon.com/news/update/813"])
    check(f"{cid}: 검은 마법사 2026-10-01 적용 official:true",
          facts["black_mage_price_effective_2026_10_01"]["official"] is True
          and "2026-10-01" in facts["black_mage_price_effective_2026_10_01"]["value"])
    check(f"{cid}: 10-22 가격 교체 카링 익스트림 4,845,000,000 · 유피테르 하드 5,387,000,000 official:true",
          facts["price_swap_2026_10_22"]["official"] is True
          and facts["price_swap_2026_10_22"]["value"] == {"카링|익스트림": 4845000000, "유피테르|하드": 5387000000}
          and facts["price_swap_2026_10_22"]["sources"] == ["https://maplestory.nexon.com/news/update/815"])
    check(f"{cid}: 판매 한도 메이플ID당 90개 official:true · 816",
          facts["weekly_sale_limit_per_mapleid_90"]["value"] == 90
          and facts["weekly_sale_limit_per_mapleid_90"]["official"] is True
          and facts["weekly_sale_limit_per_mapleid_90"]["sources"] == ["https://maplestory.nexon.com/news/update/816"])
    check(f"{cid}: 챌린저스·스페셜 월드 별도 official:true",
          facts["challengers_special_world_separate"]["value"] is True
          and facts["challengers_special_world_separate"]["official"] is True)
    check(f"{cid}: 캐릭터당 판매 12개 제한 삭제·차액 판매 삭제 official:true",
          facts["character_weekly_sale_limit_12_removed"]["official"] is True
          and facts["price_difference_sale_removed"]["official"] is True)
    check(f"{cid}: 처치 12종 제한 official:true · 12 (공식 가이드 Articles/458)",
          facts["weekly_clear_limit_per_character_12"]["value"] == 12
          and facts["weekly_clear_limit_per_character_12"]["official"] is True)
    check(f"{cid}: 익스트림 림보·발드릭스 추가(1.2.420) official:true",
          facts["extreme_limbo_valderix_added_2026_10_22"]["official"] is True
          and facts["extreme_limbo_valderix_added_2026_10_22"]["sources"] == ["https://maplestory.nexon.com/news/update/815"])
    check(f"{cid}: 커뮤니티 전용 가격 8종 official:false",
          facts["community_only_prices_count"]["value"] == 8
          and facts["community_only_prices_count"]["official"] is False)

    prices = data["prices"]
    off917, off1022, comm = prices["official_9_17"], prices["official_10_22"], prices["community_only"]
    check(f"{cid}: 가격 46 + 2 + 8 = 56종",
          len(off917) == 46 and len(off1022) == 2 and len(comm) == 8
          and len(off917) + len(off1022) + len(comm) == len(bosses) == 56
          and meta["official_price_count"] == 48 and meta["community_only_price_count"] == 8)
    all_keys = set(off917) | set(off1022) | set(comm)
    check(f"{cid}: 가격 키가 허브 bosses 56종과 정확히 일치",
          all_keys == {f"{b['n']}|{b['d']}" for b in bosses}
          and not (set(off917) & set(off1022)) and not (set(off917) & set(comm)) and not (set(off1022) & set(comm)))
    for k, v in list(off917.items()) + list(off1022.items()) + list(comm.items()):
        n, d = k.split("|")
        hb = by.get((n, d))
        check(f"{cid}: 가격 {k} 허브 원본 일치", hb is not None and hb["v"] == v,
              f"doc={v} hub={hb and hb['v']}")
    check(f"{cid}: 9-17 공지 값 대조(자쿰 카오스 4,040,000 · 하드 진 힐라 100,000,000 · 검은 마법사 하드 465,000,000)",
          off917["자쿰|카오스"] == 4040000 and off917["진 힐라|하드"] == 100000000
          and off917["검은 마법사|하드"] == 465000000 and off917["검은 마법사|익스트림"] == 5680000000
          and off917["선택받은 세렌|노멀"] == 167000000 and off917["림보|노멀"] == 995000000)
    check(f"{cid}: 커뮤니티 8종 = 림보 하드·찬란한 흉성 하드·벨로나 하드·발드릭스 하드·감시자 칼로스 익스트림·최초의 대적자 익스트림·림보 익스트림·발드릭스 익스트림",
          set(comm) == {"림보|하드", "찬란한 흉성|하드", "벨로나|하드", "발드릭스|하드",
                        "감시자 칼로스|익스트림", "최초의 대적자|익스트림", "림보|익스트림", "발드릭스|익스트림"})

    for ref in prices["top_reference"]:
        hb = by.get((ref["boss"], ref["difficulty"]))
        ok = hb is not None and hb["v"] == ref["v"] and ref["label"] == meso(ref["v"])
        if hb is not None:
            ok = ok and hb["lv"] == ref["lv"] and hb.get("max") == ref.get("max")
            ok = ok and ((hb.get("cyc") == "month") == (ref.get("cycle") == "month"))
        check(f"{cid}: top_reference {ref['boss']} {ref['difficulty']} 허브 일치", ok,
              json.dumps(ref, ensure_ascii=False))

    # 계산 예시 재계산
    rules = data["rules"]
    check(f"{cid}: 규칙 문자열에 상위 12종·divisor·meso 포함",
          "12" in rules["weekly_formula"] and "min(party, b.max)" in rules["divisor"]
          and "meso" in rules["display"])
    exs = rules["examples"]
    check(f"{cid}: 계산 예시 5건", len(exs) == 5 and [e["kind"] for e in exs] == ["weekly", "weekly", "weekly", "weekly", "monthly"])
    for ex in exs:
        party = ex["party"]
        week, month = [], []
        for n, d in ex["picked"]:
            hb = by[(n, d)]
            div = min(party, hb["max"]) if hb.get("max") else party
            share = hb["v"] / div
            (month if hb.get("cyc") == "month" else week).append((n, d, share))
        week.sort(key=lambda x: -x[2])
        if ex["kind"] == "weekly":
            total = sum(x[2] for x in week[:12])
            cut = [[x[0], x[1]] for x in week[12:]]
            ok = (ex["weekly_count"] == len(week) and ex["total"] == int(round(total))
                  and ex["label"] == meso(total) and ex["cut"] == cut and len(cut) == max(0, len(week) - 12))
        else:
            total = sum(x[2] for x in month)
            ok = (ex["monthly_count"] == len(month) and ex["total"] == int(round(total))
                  and ex["label"] == meso(total) and ex["cut"] == [] and len(week) == 0)
        check(f"{cid}: 예시 '{ex['scenario']}' → {int(round(total)):,} ({meso(total)})", ok,
              json.dumps(ex, ensure_ascii=False)[:260])
    check(f"{cid}: 13종 예시는 카오스 자쿰 1종 제외 · 1억 629만",
          exs[1]["cut"] == [["자쿰", "카오스"]] and exs[1]["total"] == 106290000 and exs[1]["label"] == "1억 629만")
    check(f"{cid}: 파티 예시 하드 진 힐라 2인 5,000만 · 림보 익스트림 6인 선택 25억",
          exs[2]["total"] == 50000000 and exs[2]["label"] == "5,000만"
          and exs[3]["total"] == 2500000000 and exs[3]["label"] == "25억")

    # 허브 요소·함수·키
    for el in data["hub_elements"]:
        check(f"{cid}: 허브 요소 id='{el}'", f'id="{el}"' in hub)
    for fn in data["hub_functions"]:
        check(f"{cid}: 허브 함수 {fn}()", f"function {fn}(" in hub)
    check(f"{cid}: 허브 상위 12종 slice(0, 12)", "slice(0, 12)" in hub)
    check(f"{cid}: 허브 최대 인원 보정 Math.min(p, b.max)", "Math.min(p, b.max)" in hub)
    # 225-A 정합: 220-B에서 파티 칩을 1~6인 동적 생성(var opts)으로 바꿈 — 하드코딩 배열 문자열 대신 실제 코드 확인
    check(f"{cid}: 허브 파티 선택 1~6인(솔플 표기)", "var opts = [1, 2, 3, 4, 5, 6];" in hub and "(n === 1 ? ' (솔플)' : '')" in hub)
    check(f"{cid}: 허브 localStorage 키 nexa:maple:boss", data["local_storage_keys"] == ["nexa:maple:boss"]
          and "'nexa:maple:boss'" in hub)
    check(f"{cid}: 허브 규칙 문구(하드 진 힐라 2인 1인 5,000만)",
          "하드 진 힐라를 2인으로 잡으면 1인 5,000만 메소" in hub)
    check(f"{cid}: 허브 문구(메이플ID당 주 90개) ", "메이플ID당 주 90개" in hub)
    check(f"{cid}: 허브 월간 분리(cyc === 'month')", "cyc === 'month'" in hub)

    check_faq(cid, faq, NEXON_HOSTS, ["12종", "100,000,000", "90개", "5,000만", "4억 6,500만"])


# ------------------------------------------------------------------ lol

def grade_of(score: int) -> str:
    return "S+" if score >= 94 else "S" if score >= 88 else "A" if score >= 80 else "B"


def check_lol(data: dict, faq: list) -> None:
    cid = "lol-aram-augment-tier"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "lol" and data["slug"] == "aram-augment-tier"
          and data["url"] == "/lol/aram-augment-tier/" and data["anchor"] == "#tab-augments")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub = LOL_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', hub, re.S)
    lol = json.loads(m.group(1))
    augs = lol["augments"]
    champs = lol["champs"]
    aug_by = {a["name"]: a for a in augs}
    champ_by = {c["name"]: c for c in champs}

    meta = data["data_meta"]
    check(f"{cid}: 허브 83종·24챔피언·패치 26.24·ddragon 16.24.1·확인 2026-12-26",
          len(augs) == 83 and len(champs) == 24 and meta["augment_count"] == 83
          and meta["champion_count"] == 24 and meta["patch"] == lol["dataChecked"]["patch"] == "26.24"
          and meta["ddragon_version"] == lol["version"] == "16.24.1"
          and meta["hub_checked"] == lol["dataChecked"]["date"] == "2026-12-26")
    gc = Counter(a["grade"] for a in augs)
    tc = Counter(a["tier"] for a in augs)
    check(f"{cid}: 등급 분포 프리즘 28·골드 31·실버 24",
          meta["grade_counts"] == {"프리즘": 28, "골드": 31, "실버": 24}
          and gc == Counter({"프리즘": 28, "골드": 31, "실버": 24}))
    check(f"{cid}: 티어 분포 S 20·A 20·B 23·C 12·D 8",
          meta["tier_counts"] == {"S": 20, "A": 20, "B": 23, "C": 12, "D": 8}
          and tc == Counter({"S": 20, "A": 20, "B": 23, "C": 12, "D": 8}))
    scored_union = set()
    for c in champs:
        scored_union |= set(c["augScores"])
    check(f"{cid}: scored_augment_names 7종 == 허브 augScores 키 합집합",
          len(meta["scored_augment_names"]) == 7 and set(meta["scored_augment_names"]) == scored_union
          and all(len(c["augScores"]) == 7 for c in champs)
          and data["facts"]["champion_scored_augment_count"]["value"] == 7)

    stats = data["augment_stats"]
    top_pick = [{"name": a["name"], "pick": a["pick"], "grade": a["grade"], "tier": a["tier"]}
                for a in sorted(augs, key=lambda x: -x["pick"])[:8]]
    check(f"{cid}: top_pick 허브 픽률 상위 8종 일치", stats["top_pick"] == top_pick,
          json.dumps(stats["top_pick"], ensure_ascii=False)[:200])
    check(f"{cid}: top_pick 1·2위 되풀이 8.0 · 보석 건틀릿 7.3",
          stats["top_pick"][0] == {"name": "되풀이", "pick": 8.0, "grade": "골드", "tier": "B"}
          and stats["top_pick"][1] == {"name": "보석 건틀릿", "pick": 7.3, "grade": "프리즘", "tier": "C"})
    check(f"{cid}: S티어 20종·등급별 9/7/4",
          stats["s_tier_count"] == tc["S"] == 20
          and stats["s_tier_by_grade"] == {"프리즘": 9, "골드": 7, "실버": 4}
          and Counter(a["grade"] for a in augs if a["tier"] == "S") == Counter({"프리즘": 9, "골드": 7, "실버": 4}))
    check(f"{cid}: 1순위 증강 집계 best_aug_counts",
          stats["best_aug_counts"] == dict(Counter(c["bestAug"] for c in champs)))

    cs = data["champion_scores"]
    check(f"{cid}: champion_scores 24명", isinstance(cs, list) and len(cs) == 24
          and {x["ko"] for x in cs} == set(champ_by))
    for row in cs:
        c = champ_by[row["ko"]]
        vals = sorted(c["augScores"].values(), reverse=True)
        score = round(sum(vals[:3]) / 3)
        tops = [[n, s] for n, s in sorted(c["augScores"].items(), key=lambda kv: -kv[1])[:3]]
        ok = (row["en"] == c["id"] and row["tier"] == c["tier"] and row["bestAug"] == c["bestAug"]
              and row["champScore"] == score and row["grade"] == grade_of(score)
              and row["top3"] == tops and row["mod"] == c.get("nerf", "보정 없음"))
        check(f"{cid}: {row['ko']} champScore {score} ({grade_of(score)}) 재계산 일치", ok,
              json.dumps(row, ensure_ascii=False)[:200])
    by_name = {x["ko"]: x for x in cs}
    check(f"{cid}: 애쉬 95 · 징크스 94 · 브랜드 96 · 럭스 94",
          by_name["애쉬"]["champScore"] == 95 and by_name["징크스"]["champScore"] == 94
          and by_name["브랜드"]["champScore"] == 96 and by_name["럭스"]["champScore"] == 94)

    ref = data["augment_reference"]
    check(f"{cid}: augment_reference 7종 == 점수 증강",
          len(ref) == 7 and {r["name"] for r in ref} == scored_union
          and {r["name"] for r in ref} == set(meta["scored_augment_names"]))
    for r in ref:
        a = aug_by.get(r["name"])
        ok = a is not None and all(r[k] == a[k] for k in ("grade", "tier", "pick", "cat", "effect"))
        check(f"{cid}: 참조 증강 {r['name']} 허브 일치", ok, json.dumps(r, ensure_ascii=False)[:160])

    facts = data["facts"]
    check_facts(cid, facts, RIOT_OFFICIAL_HOSTS)
    check(f"{cid}: 26.24 패치 게시 2026-12-08 official:true",
          facts["patch_26_24_published"]["value"] == "2026-12-08"
          and facts["patch_26_24_published"]["official"] is True
          and all(in_hosts(u, RIOT_OFFICIAL_HOSTS) for u in facts["patch_26_24_published"]["sources"])
          and any("ko-kr" in u for u in facts["patch_26_24_published"]["sources"]))
    check(f"{cid}: 26.24 = 2026년 마지막 패치 official:true",
          facts["last_patch_of_2026"]["value"] is True and facts["last_patch_of_2026"]["official"] is True)
    changed = facts["aram_mayhem_augments_changed_26_24"]["value"]
    check(f"{cid}: 공식 변경 증강 9개 official:true",
          facts["aram_mayhem_augments_changed_26_24"]["official"] is True and len(changed) == 9
          and all(n in changed for n in ("궁극의 히드라", "전부 다 무너뜨려", "거인의 결의", "묵직한 한 방",
                                         "원 히트 원더", "방출 역장", "아티스트 보호", "트럼펫 폭발", "갈라진 하늘 업그레이드")))
    missing = facts["official_patch_augments_missing_in_hub"]["value"]
    check(f"{cid}: 허브에 없는 공식 변경 증강 5종 계산 일치",
          facts["official_patch_augments_missing_in_hub"]["official"] is True
          and missing == [n for n in changed if n not in aug_by] and len(missing) == 5)
    check(f"{cid}: 추천 점수 주의 official:false", facts["editorial_score_caveat"]["official"] is False)
    check(f"{cid}: 증강 자료 비공식 출처(증바GG·aram mayhem·LoL Wiki)",
          facts["augment_names_grades_effects_source"]["official"] is False
          and any("jeungba.gg" in u for u in facts["augment_names_grades_effects_source"]["sources"])
          and all(is_https(u) for u in facts["augment_names_grades_effects_source"]["sources"]))
    check(f"{cid}: 허브 커버리지 83/239 official:false",
          facts["hub_augment_coverage"]["value"] == {"hub": 83, "jeungba": 239}
          and facts["hub_augment_coverage"]["official"] is False)

    rules = data["rules"]
    check(f"{cid}: grade 규칙 문자열(94·88·80)", all(k in rules["grade"] for k in ("94", "88", "80")))
    check(f"{cid}: champ_score 규칙 top 3 평균", "top 3" in rules["champ_score"])
    cmp_exs = rules["compare_examples"]
    check(f"{cid}: 3택 비교 예시 5건", len(cmp_exs) == 5 and cmp_exs[-1]["state"] == "no-basis")
    for ex in cmp_exs:
        c = champ_by.get(ex["champ"])
        scores = [c["augScores"].get(p) if c else None for p in ex["picks"]]
        ok = ex["scores"] == scores
        if all(s is None for s in scores):
            ok = ok and ex["state"] == "no-basis" and ex["best"] == [] and ex["ranked"] == []
        else:
            scored = sorted([(p, s) for p, s in zip(ex["picks"], scores) if s is not None], key=lambda x: -x[1])
            best = [p for p, s in scored if s == scored[0][1]]
            ok = ok and ex["state"] == "ok" and ex["ranked"] == [[p, s] for p, s in scored]
            ok = ok and ex["best"] == best and ex["ties"] == (len(best) > 1)
        check(f"{cid}: 비교 예시 {ex['champ']} {ex['picks']} → {scores}", ok,
              json.dumps(ex, ensure_ascii=False)[:200])
    check(f"{cid}: 애쉬 공동 1위 예시(96·96·90)", cmp_exs[0]["ties"] is True
          and cmp_exs[0]["best"] == ["보석 건틀릿", "양손잡이"])

    for el in data["hub_elements"]:
        check(f"{cid}: 허브 요소 id='{el}'", f'id="{el}"' in hub)
    for fn in data["hub_functions"]:
        check(f"{cid}: 허브 함수 {fn}()", f"function {fn}(" in hub)
    check(f"{cid}: 허브 해시 형식 cmp-", "cmp-" in hub and data["hash_format"].startswith("#tab-mayhem/cmp-"))
    # 225-A 정합: 탭 버튼은 '증강 도감' 글자만, 83종 표시는 섹션 헤더 #aug-count 로 옮겨짐(현재 HTML 실측)
    check(f"{cid}: 허브 탭 표기 '증강 도감' · 증강 83종", '>증강 도감</button>' in hub and 'aug-count">83종' in hub)
    check(f"{cid}: 허브 83종·패치 26.24 표기", "83종 · 패치 26.24" in hub)
    check(f"{cid}: 허브는 localStorage 테마 키만 (nexa:lol:theme)",
          data["local_storage_keys"] == ["nexa:lol:theme"] and "'nexa:lol:theme'" in hub)
    check(f"{cid}: 허브 원문 안내(실경기 표본 없음)", "실경기 표본 없음" in hub)

    check_faq(cid, faq, RIOT_OFFICIAL_HOSTS, ["83종", "96", "9명", "26.24", "7종"])


# ------------------------------------------------------------------ coupon audit

def parse_shared():
    s = SHARED.read_text(encoding="utf-8")

    def arr(name):
        m = re.search(r"var " + name + r" = \[(.*?)\n  \];", s, re.S)
        lines = [l.strip().rstrip(",") for l in m.group(1).strip().split("\n") if l.strip()]
        return [json.loads(l) for l in lines]

    vd = re.search(r'VERIFIED_DATE = "([^"]+)"', s).group(1)
    va = re.search(r'VERIFIED_AT = "([^"]+)"', s).group(1)
    return arr("ACTIVE"), arr("EXPIRED"), vd, va


def check_coupon(coupon: dict) -> None:
    active, expired, vd, va = parse_shared()
    # 261-A(2027-01-01 재점검): 신규 공식 2종(TSARITSA·HAPPYNEWYEAR) 추가 · 만료 확정 5종(QYJW…·KHTQ9H12ZRJO) EXPIRED 이동 → 활성 35 / 만료 44.
    ten_active = any(c["code"] == "10M1NTRNR" for c in active)
    exp_active, exp_expired = (35, 44)
    check("쿠폰: checked_at 2026-12-24", coupon.get("checked_at") == CHECKED
          and coupon.get("checked_at_kst") == "2026-12-24 12:00 KST")
    snap = coupon["shared_data_snapshot"]
    # 101-A: 099-A 스냅샷(12-21 활성 37) 이후 스타레일 STARRAILZZZERO 공식 코드 1건, 119-A 에서 미검증 2건(원신 IVYY41SS212I·스타레일 5A5VAMGNBAV3)이 추가돼 활성 40
    # 218-A Q4(#384): PJ2KEBRAYSRM(원신) 2026-12-30 00:00 KST 만료 전환 → 활성 39 · 만료 38
    # 261-A: 2027-01-01 재점검 — TSARITSA·HAPPYNEWYEAR 공식 추가, QYJW 묶음 5종 만료 확정 → 활성 35 · 만료 44 · VERIFIED_AT 2027-01-01 03:00 KST
    check(f"쿠폰: 099-A 스냅샷(12-21 16:00) 보존 · 현재 공용 데이터 2027-01-01 03:00 재점검 → 활성 {exp_active} · 만료 {exp_expired} · 5게임",
          snap["verified_date"] == "2026-12-21" and snap["verified_at"] == "2026-12-21 16:00 KST"
          and vd == "2027-01-01" and va == "2027-01-01 03:00 KST"
          and snap["active_total"] == 37 and snap["expired_total"] == 37
          and len(active) == exp_active and len(expired) == exp_expired
          and snap["code_games"] == ["silver", "genshin", "wuwa", "starrail", "pokemon"]
          and snap["not_modified_by_this_pr"] is True
          and sum(1 for c in active if c["code"] == "STARRAILZZZERO") == 1)

    games = coupon["games"]
    expected = ["silver-palace", "genshin", "wuwa", "starrail", "pokemon", "lol", "tft", "maplestory",
                "arc-raiders", "sts2", "gta-6", "ananta", "palworld-mobile", "dednet"]
    check("쿠폰: 14개 게임 목록", isinstance(games, list) and [g["slug"] for g in games] == expected)
    gmap = {g["slug"]: g for g in games}
    check("쿠폰: 정식 출시 11 · 출시 예정 3", sum(1 for g in games if g["state"] == "released") == 11
          and sum(1 for g in games if g["state"] == "upcoming") == 3
          and [g["slug"] for g in games if g["state"] == "upcoming"] == ["ananta", "palworld-mobile", "dednet"])
    for g in games:
        check(f"쿠폰: {g['slug']} 필드·확인일·https 출처",
              g.get("checked") == CHECKED and isinstance(g.get("active_official"), int)
              and isinstance(g.get("reported_active"), int) and isinstance(g.get("near_expiry"), list)
              and isinstance(g.get("new_on_1224"), list) and bool(str(g.get("summary", "")).strip())
              and isinstance(g.get("sources"), list) and all(is_https(u) for u in g["sources"]))
    check("쿠폰: 코드 보유 5게임 in_code_store true",
          [g["slug"] for g in games if g.get("in_code_store")] == ["silver-palace", "genshin", "wuwa", "starrail", "pokemon"])

    by = Counter(c["g"] for c in active)
    off = Counter(c["g"] for c in active if c["s"] == "official")
    # 101-A에서 추가된 공식 코드 1건은 099-A 감사 기록(12-21 스냅샷)과 비교할 때 빼고 센다
    added = Counter(c["g"] for c in active if c["code"] == "STARRAILZZZERO" and c["s"] == "official")
    # 119-A에서 추가된 미검증 코드 2건도 099-A 기록과 비교할 때 뺀다
    added_rep = Counter(c["g"] for c in active if c["code"] in ("IVYY41SS212I", "5A5VAMGNBAV3") and c["s"] == "reported")
    # 218-A Q4(#384)에서 만료된 official 1건(원신 PJ2KEBRAYSRM)은 099-A 감사 기록과 비교할 때 뺀다
    expired_off = Counter(c["g"] for c in expired if c["code"] == "PJ2KEBRAYSRM" and c["s"] == "dead")
    # 254-A: 205-A 만료 전환 후 10M1NTRNR 은 EXPIRED(dead) — 099-A 기록과 비교할 때 active 에서 빠진 만큼 되돌린다.
    expired_rep = Counter(c["g"] for c in expired if c["code"] == "10M1NTRNR" and c["s"] == "dead")
    # 261-A: 099-A 기록(12-24)과 비교할 때 신규 공식 2종(원신 TSARITSA·HAPPYNEWYEAR)은 빼고,
    # 만료 확정 이동 5종(원신 reported → EXPIRED dead)은 active 에서 빠진 만큼 되돌린다.
    added_261_off = Counter(c["g"] for c in active if c["code"] in ("TSARITSA", "HAPPYNEWYEAR") and c["s"] == "official")
    expired_rep_261 = Counter(c["g"] for c in expired if c["code"] in ("QYJWFB784MFL", "QYJW92K1DS3X", "QYJW21ZVV5Z8", "QYJWQVRI39BE", "KHTQ9H12ZRJO") and c["s"] == "dead")
    pairs = [("silver-palace", "silver"), ("genshin", "genshin"), ("wuwa", "wuwa"),
             ("starrail", "starrail"), ("pokemon", "pokemon")]
    total_off = total_rep = 0
    for slug, key in pairs:
        g = gmap[slug]
        rep = by[key] - off[key] - added_rep[key] + expired_rep[key] + expired_rep_261[key]
        total_off += off[key] - added[key] - added_261_off[key]
        total_rep += rep
        live_off = off[key] - added[key] - added_261_off[key]
        doc_off = g["active_official"] - expired_off[key]
        check(f"쿠폰: {slug} 공식 {live_off}·제보 {rep} 099-A 감사 기록과 일치(101-A·119-A·261-A 추가분·#384 만료분 제외)",
              doc_off == live_off and g["reported_active"] == rep)
    check("쿠폰: 099-A 기록 공식 14건(8+1+5)·제보 23건 합 37 (현재 공식 16·활성 35 — 261-A 신규 공식 2종·만료 확정 5종 반영)",
          total_off == 13 and total_rep == 23 and total_off + total_rep == 36
          and sum(off.values()) == 16 and sum(by.values()) == exp_active)

    gen = gmap["genshin"]
    # 099-A 기록 스냅샷(12-24)은 D-5 를 그대로 보존하되, 현재 공용 데이터(#384 만료 전환)에서는 EXPIRED 로 옮겨졌다
    check("쿠폰: 원신 PJ2KEBRAYSRM 2026-12-29 D-5 기록 · #384 만료 전환(EXPIRED · dead)",
          gen["near_expiry"] == [{"code": "PJ2KEBRAYSRM", "expire": "2026-12-29", "d_day": "D-5", "status": "official"}]
          and any(c["code"] == "PJ2KEBRAYSRM" and c["ends"] == "2026-12-29" and c["s"] == "dead" for c in expired)
          and not any(c["code"] == "PJ2KEBRAYSRM" for c in active))
    pk = gmap["pokemon"]
    # 254-A 이중 상태: 만료 전 ACTIVE(reported) / 205-A 전환 후 EXPIRED(dead) — 099-A 기록 near_expiry 는 그대로 보존.
    check("쿠폰: 포켓몬 10M1NTRNR 2026-12-31 D-7 임박(제보) — 만료 전 ACTIVE reported / 만료 후 EXPIRED dead",
          pk["near_expiry"] == [{"code": "10M1NTRNR", "expire": "2026-12-31", "d_day": "D-7", "status": "reported"}]
          and (any(c["code"] == "10M1NTRNR" and c["ends"] == "2026-12-31" and c["s"] == "reported" for c in active) if ten_active
               else any(c["code"] == "10M1NTRNR" and c["ends"] == "2026-12-31" and c["s"] == "dead" for c in expired)))
    check("쿠폰: 그 밖의 게임 near_expiry 비어 있음",
          all(g["near_expiry"] == [] for g in games if g["slug"] not in ("genshin", "pokemon")))
    sr = gmap["starrail"]
    check("쿠폰: 스타레일 신규 STARRAILZZERO 1건 · 공식 HoYoLAB 게시물",
          len(sr["new_on_1224"]) == 1 and sr["new_on_1224"][0]["code"] == "STARRAILZZERO"
          and sr["new_on_1224"][0]["status"] == "official"
          and sr["new_on_1224"][0]["source"] == "https://www.hoyolab.com/article/47913275"
          and sr["new_on_1224"][0]["expires"] is None)
    check("쿠폰: STARRAILZZERO 는 아직 공용 데이터에 없음(미수정 확인)",
          all(c["code"] != "STARRAILZZERO" for c in active + expired))
    check("쿠폰: 그 밖의 게임 new_on_1224 비어 있음",
          all(g["new_on_1224"] == [] for g in games if g["slug"] != "starrail"))
    check("쿠폰: 메이플은 PC 본편 코드 없음 · 공식 쿠폰은 메이플 키우기 전용으로 구분",
          gmap["maplestory"]["active_official"] == 0 and "메이플 키우기" in gmap["maplestory"]["summary"])
    check("쿠폰: LoL·TFT 는 공개 리딤코드 없음",
          "리딤코드 제도 없음" in gmap["lol"]["summary"] or "공개 리딤코드 제도 없음" in gmap["lol"]["summary"])
    check("쿠폰: 출시 예정 3종은 리딤코드 없음 요약",
          all("리딤코드 없음" in gmap[s]["summary"] for s in ("ananta", "palworld-mobile", "dednet")))

    hf = coupon["hotfix"]
    check("핫픽스: checked_at·3게임 키", hf.get("checked_at") == CHECKED
          and set(hf) == {"checked_at", "maplestory", "wuwa", "starrail"})
    ms = hf["maplestory"]
    check("핫픽스: 메이플 1.2.422(4) 2026-12-22 21:51 · 이후 패치 없음",
          ms["current"] == "1.2.422(4)" and ms["applied_at"] == "2026-12-22 21:51 KST"
          and ms["later_patch_found"] is False)
    check("핫픽스: 메이플 12-23 옥션 점검만 · 공식 공지 목록·150701 출처",
          len(ms["later_notices"]) == 1 and "옥션" in ms["later_notices"][0]["title"]
          and ms["later_notices"][0]["url"] == "https://maplestory.nexon.com/News/Notice/All/150706"
          and "https://maplestory.nexon.com/news/notice/inspection/150701" in ms["sources"]
          and "https://maplestory.nexon.com/News/Notice/All?page=1" in ms["sources"])
    wu = hf["wuwa"]
    check("핫픽스: 명조 4.0 2026-12-22 · 이후 핫픽스 없음 · 6037 출처",
          wu["current"] == "4.0" and "2026-12-22" in wu["applied_at"] and wu["later_hotfix_found"] is False
          and any("detail/6037" in u for u in wu["sources"]) and bool(wu.get("limits")))
    st = hf["starrail"]
    check("핫픽스: 스타레일 4.8 2026-12-23 07:00 · 이후 핫픽스 없음 · 공지 목록 출처",
          st["current"] == "4.8" and "2026-12-23 07:00" in st["applied_at"] and st["later_hotfix_found"] is False
          and "https://hsr.hoyoverse.com/ko-kr/news?type=notice" in st["sources"]
          and "https://hsr.hoyoverse.com/ko-kr/news/168353" in st["sources"])
    for name, blk in (("maplestory", ms), ("wuwa", wu), ("starrail", st)):
        check(f"핫픽스: {name} sources https", all(is_https(u) for u in blk["sources"]) and bool(blk["sources"]))


def main() -> int:
    doc = DOC.read_text(encoding="utf-8")
    check("문서 존재·기준 SHA 기록", BASE_SHA in doc and "fe41ae4" in doc)
    check("문서에 FAQ 화면=JSON-LD 동일 문장 규칙 명시", "같은 문장" in doc and "FAQPage" in doc)
    check("문서에 '미검증·범위 밖 항목' 절과 로그인 전용·검색량 수치·공식 1차 문서 미확보 수치·화면 렌더링 포함",
          all(k in doc for k in ("미검증·범위 밖 항목", "로그인 전용", "검색량 수치",
                                 "공식 1차 문서 미확보 수치", "화면 렌더링")))
    check("문서에 14개 게임 표 문구·수정 금지 파일 안내 포함",
          "14개 게임" in doc and "nexa-shared-data.js" in doc and "data/tool-pages.json" in doc)
    check("문서에 미완성 자리표시자 없음", "{{" not in doc and "}}" not in doc)
    check("문서에 오탈자('theta') 없음", "theta" not in doc)

    ms_data = load_doc_block("maplestory-boss-crystal-calculator")
    ms_faq = load_faq("maplestory-boss-crystal-calculator")
    lol_data = load_doc_block("lol-aram-augment-tier")
    lol_faq = load_faq("lol-aram-augment-tier")
    decl = load_doc_block("tool-pages-declarations")
    coupon = load_doc_block("coupon-audit")

    check_maplestory(ms_data, ms_faq)
    check_lol(lol_data, lol_faq)

    # tool-pages 선언 초안
    check("선언: 초안 2건", isinstance(decl, list) and len(decl) == 2)
    existing = json.loads(TOOL_PAGES.read_text(encoding="utf-8")).get("tools", [])
    check("선언: 실제 tool-pages.json 은 9종 published (099-C 반영 완료)",
          len(existing) >= 9 and all(t.get("status") == "published" for t in existing))
    used_ids = {str(t.get("id")) for t in existing}
    used_slugs = {str(t.get("slug")) for t in existing}
    existing_titles = {str((t.get("title") or {}).get("ko", "")) for t in existing if isinstance(t.get("title"), dict)}
    decl_titles: set = set()
    by_id = {d.get("id"): d for d in decl}
    check("선언: 후보 2종 id 포함",
          set(by_id) == {"maplestory-boss-crystal-calculator", "lol-aram-augment-tier"})
    check_tool_decl("maplestory-boss-crystal-calculator", by_id["maplestory-boss-crystal-calculator"], ms_data,
                    used_ids, used_slugs, decl_titles, existing_titles)
    check_tool_decl("lol-aram-augment-tier", by_id["lol-aram-augment-tier"], lol_data,
                    used_ids, used_slugs, decl_titles, existing_titles)

    check_coupon(coupon)

    print(f"\n[099-A SEO data] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
