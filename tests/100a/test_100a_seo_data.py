#!/usr/bin/env python3
"""100-A — 5차 검색 유입 데이터·FAQ 초안(아크 레이더스 · 슬레이 더 스파이어 2) + 로비 14종 공식 커버 회귀 검사.

    python3 tests/100a/test_100a_seo_data.py

검사 범위
  1) docs/100a-next-seo-data.md 마커 블록(100A-DATA / 100A-FAQ) JSON 파싱 · 문서 규칙 문구
  2) 후보 1 — 아크 레이더스 무기·장비 티어/로드아웃 비교
     - 허브 #arc-data weapons 26종·arc 26종·maps 7종, 분포·이중 S 티어(Anvil) 일치
     - weapon_table 26행(수치·dpsOf·magDmgOf) 허브 재계산 일치
     - official:true 는 공식 호스트(arcraiders.com)만, official:false 는 basis 필수
     - compare_examples cmpWinner() 재계산 일치(ok·conditional·lt2), planner_examples 무게·스택·호환·경고 재계산 일치
     - AUGS 10·SHIELDS 3·AMMO 6·QUICK 10 허브 문자열 일치, 로컬 저장 키
     - FAQ 6문항 · 확인일 2026-12-24 · official FAQ 는 공식 출처만
  3) 후보 2 — 슬레이 더 스파이어 2 카드·캐릭터 도감/티어
     - 허브 #st-data meta(v0.111.1·v0.115.0)·chars 5명·fool(베타)·cards 71항목·arche 22종·relics 48항목 일치
     - 티어/유형/코스트/희귀도 분포·캐릭터 행(체력·해금·S카드)·더 풀 베타 카드 6장 일치
     - 허브 더 풀 카드 2장(Arrow Stab·Twin Shot)이 공식 v0.115.0 공지 수치와 어긋남을 discrepancies 로 기록했는지
     - official:true 는 공식 호스트(steamcommunity.com·store.steampowered.com·megacrit.com)만
     - FAQ 6문항 · 확인일 2026-12-24
  4) data/tool-pages.json 선언 초안 — 2건 draft 원본이 101-B에서 published 11종으로 반영(id·slug·anchor·설명 160자 이하)
  5) 로비 14종 공식 커버 — 720×405 WebP·레지스트리 출처 URL/확인일/권리자/상태(fair_use_notice 12 · lol/tft policy_conditional_pending_registration)
     및 codes·calendar·feed·my 4종 현행 유지(해시·레지스트리 커버 없음)
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/100a-next-seo-data.md"
TOOL_PAGES = ROOT / "data/tool-pages.json"
REGISTRY = ROOT / "data/image-registry.json"
ARC_HUB = ROOT / "site/extra/arc-raiders/index.html"
STS_HUB = ROOT / "site/extra/sts2/index.html"
GAMES_DIR = ROOT / "site/static/img/games"
CHECKED = "2026-12-24"
BASE_SHA = "fe41ae49867b1a2abe003153a074dc643057bd88"

ARC_OFFICIAL_HOSTS = ("arcraiders.com",)
STS_OFFICIAL_HOSTS = ("steamcommunity.com", "store.steampowered.com", "megacrit.com")

COVER_TARGETS = ["lol", "tft", "pokemon", "silver-palace", "ananta", "palworld-mobile", "wuwa",
                 "genshin", "starrail", "gta-6", "arc-raiders", "dednet", "maplestory", "sts2"]
COVER_CONDITIONAL = {"lol", "tft"}
HUB_COVERS = {"codes": "f6ca63fbf3c05e11aef29fa0d20e96c79f969f777edc46208826dbc57920f7a6",
              "calendar": "79f9c2ead27d892c69877de7e683d42d8e2a760f7fe7547effcf826f3f03adf7",
              "feed": "1628de61f051b2efb3ea4d0e1535e40bddb9612eff62bf9bd0666feff2f88fed",
              "my": "99b8dafbd69c6b2aad9d91c09b3371d1e5b909dd3bc697383bb20dda4470b484"}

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


def is_https(url) -> bool:
    return isinstance(url, str) and url.startswith("https://") and bool(host_of(url))


def doc_block(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*100A-DATA:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"DATA 블록 없음: {name}")
    return m.group(1)


def doc_faq(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*100A-FAQ:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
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
              isinstance(srcs, list) and bool(srcs) and all(is_https(u) for u in srcs),
              json.dumps(srcs, ensure_ascii=False)[:200])
        if f["official"] is True:
            check(f"{cid}: facts.{key} official:true → 공식 출처만",
                  bool(srcs) and all(in_hosts(u, official_hosts) for u in srcs),
                  json.dumps(srcs, ensure_ascii=False)[:200])
        else:
            check(f"{cid}: facts.{key} official:false → basis 기록",
                  bool(str(f.get("basis") or "").strip()))


def check_faq(cid: str, faq: list, official_hosts: tuple[str, ...], needles: list[str], expect: int = 6,
              allowed_checked: tuple[str, ...] = (CHECKED,)) -> None:
    check(f"{cid}: FAQ {expect}문항(5문항 이상)", isinstance(faq, list) and len(faq) == expect,
          f"len={len(faq) if isinstance(faq, list) else '?'}")
    if not isinstance(faq, list):
        return
    for i, q in enumerate(faq):
        ok = (isinstance(q, dict)
              and bool(str(q.get("q", "")).strip()) and bool(str(q.get("a", "")).strip())
              and q.get("checked") in allowed_checked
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
    check(f"{cid}: id·slug 기존 선언과 충돌 없음", tid not in used_ids and slug not in used_slugs)
    used_ids.add(tid)
    used_slugs.add(slug)
    title = (decl.get("title") or {}).get("ko", "")
    desc = (decl.get("description") or {}).get("ko", "")
    lede = (decl.get("lede") or {}).get("ko", "")
    check(f"{cid}: title 비어 있지 않고 고유", bool(title.strip()) and title not in used_titles
          and title not in existing_titles)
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


# ------------------------------------------------------------------ arc raiders

def num_of(v):
    m = re.search(r"[0-9]+(?:\.[0-9]+)?", str(v if v is not None else ""))
    return float(m.group(0)) if m else None


def dps_of(w):
    d, r = num_of(w["dmg"]), num_of(w["rpm"])
    return None if d is None or r is None else round(d * r / 60 * 10) / 10


def magdmg_of(w):
    d, m = num_of(w["dmg"]), num_of(w["mag"])
    return None if d is None or m is None else round(d * m * 10) / 10


def cmp_winner(picked, key):
    if len(picked) < 2:
        return {"state": "lt2", "winner": None, "diff": None}
    fields = ["dmg", "rpm"] if key in ("dps", "magdmg") else [key]
    for w in picked:
        for f in fields:
            if "(" in str(w.get(f, "")):
                return {"state": "conditional", "winner": None, "diff": None}
    vals = []
    for w in picked:
        v = w["range"] if key == "range" else dps_of(w) if key == "dps" else magdmg_of(w) if key == "magdmg" else num_of(w[key])
        if v is None:
            return {"state": "missing", "winner": None, "diff": None}
        vals.append((w["n"], v))
    vals.sort(key=lambda x: -x[1])
    if vals[0][1] == vals[1][1]:
        return {"state": "tie", "winner": None, "diff": None}
    return {"state": "ok", "winner": vals[0][0], "diff": round((vals[0][1] - vals[1][1]) * 10) / 10}


def check_arc(data: dict, faq: list) -> None:
    cid = "arc-raiders-weapon-loadout-tier"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "arc-raiders" and data["slug"] == "weapon-loadout-tier"
          and data["url"] == "/arc-raiders/weapon-loadout-tier/" and data["anchor"] == "#tab-weapons")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub = ARC_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="arc-data" type="application/json">(.*?)</script>', hub, re.S)
    arc = json.loads(m.group(1))
    W = arc["weapons"]
    wby = {w["n"]: w for w in W}

    meta = data["data_meta"]
    check(f"{cid}: 허브 weapons 26·arc 26·maps 7", len(W) == 26 and len(arc["arc"]) == 26 and len(arc["maps"]) == 7)
    check(f"{cid}: data_meta 개수·기준 일치",
          meta["weapon_count"] == 26 and meta["arc_count"] == 26 and meta["map_count"] == 7
          and meta["hub_basis_version"] == "2.12.0" and meta["hub_basis_date"] == "2026-12-29"
          and meta["hub_tier_basis"] == "2.9.0"
          and meta["augment_count"] == 10 and meta["shield_count"] == 3 and meta["quick_slot_count"] == 10
          and meta["weight_warn_ratio"] == 0.7)
    check(f"{cid}: 클래스 분포 9종(돌격소총 5·전투소총 4·SMG 3·산탄총 3·권총 3·특수 3·핸드캐논 2·저격소총 2·LMG 1)",
          meta["class_counts"] == dict(Counter(w["cls"] for w in W))
          and meta["class_counts"] == {"돌격소총": 5, "전투소총": 4, "SMG": 3, "산탄총": 3, "권총": 3,
                                       "특수": 3, "핸드캐논": 2, "저격소총": 2, "LMG": 1})
    check(f"{cid}: 탄약 분포 light 6·medium 8·heavy 4·energy 4·shotgun 2·launcher 2",
          meta["ammo_counts"] == dict(Counter(w["ammo"] for w in W))
          and meta["ammo_counts"] == {"light": 6, "medium": 8, "heavy": 4, "energy": 4, "shotgun": 2, "launcher": 2})
    check(f"{cid}: 희귀도 분포 Common 6·Uncommon 4·Rare 7·Epic 5·Legendary 4",
          meta["rarity_counts"] == dict(Counter(w["rar"] for w in W))
          and meta["rarity_counts"] == {"Common": 6, "Uncommon": 4, "Rare": 7, "Epic": 5, "Legendary": 4})
    check(f"{cid}: PvP 티어 분포 S 6·A 7·B 7·C 4·✗ 2",
          meta["pvp_tier_counts"] == dict(Counter(w["pvp"] for w in W))
          and meta["pvp_tier_counts"] == {"S": 6, "A": 7, "B": 7, "C": 4, "✗": 2})
    check(f"{cid}: PvE 티어 분포 S 5·A 6·B 6·C 9",
          meta["pve_tier_counts"] == dict(Counter(w["pve"] for w in W))
          and meta["pve_tier_counts"] == {"S": 5, "A": 6, "B": 6, "C": 9})
    check(f"{cid}: PvP·PvE 이중 S = Anvil 하나",
          meta["dual_s_tier_weapons"] == ["Anvil"] == [w["n"] for w in W if w["pvp"] == "S" and w["pve"] == "S"])
    check(f"{cid}: 기본 플래너 세팅 허브 문자열 일치",
          meta["planner_default"] == {"aug": "loot1", "shield": "light", "w1": "Ferro", "w2": "Stitcher",
                                      "ammo": 120, "q": ["밴디지", "실드 리차저", "연막 수류탄", "라이더 툴"],
                                      "map": "Dam Battlegrounds"}
          and "var plan = { aug: 'loot1', shield: 'light', w1: 'Ferro', w2: 'Stitcher', ammo: 120, "
              "q: ['밴디지', '실드 리차저', '연막 수류탄', '라이더 툴'], map: 'Dam Battlegrounds' };" in hub)

    table = data["weapon_table"]
    check(f"{cid}: weapon_table 26행", len(table) == 26 and {r["n"] for r in table} == set(wby))
    # 250-A: docs/100a-next-seo-data.md(100A-DATA 스냅샷)는 이번 작업의 독점 수정 허용 범위 밖이라 고치지 않는다.
    #   대신 123-A 최소 수정으로 허브가 먼저 올린 Stiletto range(51.8, 스냅샷은 null)만 명시적 드리프트로 정합한다.
    SNAPSHOT_RANGE_DRIFT = {"Stiletto": 51.8}
    for row in table:
        w = wby[row["n"]]
        range_ok = row["range"] == w.get("range")
        if not range_ok and row["range"] is None and SNAPSHOT_RANGE_DRIFT.get(row["n"]) == w.get("range"):
            range_ok = True
        ok = (row["cls"] == w["cls"] and row["ammo"] == w["ammo"] and row["rar"] == w["rar"]
              and row["pvp"] == w["pvp"] and row["pve"] == w["pve"]
              and row["dmg"] == w["dmg"] and row["rpm"] == w["rpm"] and row["mag"] == w["mag"]
              and range_ok
              and row["dps"] == dps_of(w) and row["magdmg"] == magdmg_of(w))
        check(f"{cid}: weapon_table {row['n']} 허브·dpsOf·magDmgOf 일치", ok, json.dumps(row, ensure_ascii=False)[:200])
    check(f"{cid}: 스냅샷 드리프트 명시 — Stiletto range 문서 null·허브 51.8(123-A 최소 수정, docs/100a 스냅샷 미수정)",
          next(r for r in table if r["n"] == "Stiletto")["range"] is None and wby["Stiletto"].get("range") == 51.8)
    tby = {r["n"]: r for r in table}
    check(f"{cid}: Torrente DPS 106.7 · Bobcat 100.0 · Anvil magdmg 240 · Renegade 280",
          tby["Torrente"]["dps"] == 106.7 and tby["Bobcat"]["dps"] == 100.0
          and tby["Anvil"]["magdmg"] == 240.0 and tby["Renegade"]["magdmg"] == 280.0)

    facts = data["facts"]
    check_facts(cid, facts, ARC_OFFICIAL_HOSTS)
    check(f"{cid}: 2.9.0(2026-12-08) official:true · 공식 2.9.0 페이지",
          facts["live_update_2_9_0"]["value"]["date"] == "2026-12-08"
          and facts["live_update_2_9_0"]["official"] is True
          and facts["live_update_2_9_0"]["sources"] == ["https://arcraiders.com/news/live-update-2-9-0"])
    check(f"{cid}: 2.10.0(12-15)·2.11.0(12-22)·2.12.0(12-29) official:true",
          facts["store_update_2_10_0"]["value"] == "2026-12-15" and facts["store_update_2_10_0"]["official"] is True
          and facts["store_update_2_11_0"]["value"] == "2026-12-22" and facts["store_update_2_11_0"]["official"] is True
          and facts["store_update_2_12_0"]["value"] == "2026-12-29" and facts["store_update_2_12_0"]["official"] is True
          and facts["store_update_2_12_0"]["sources"] == ["https://arcraiders.com/news/store-update-2-12-0"])
    check(f"{cid}: PvE Ceasefire 2026-11-30 공지 → 2026-12-08 복귀 official:true",
          facts["ceasefire_pve_returns"]["value"] == {"announced": "2026-11-30", "returns": "2026-12-08"}
          and facts["ceasefire_pve_returns"]["official"] is True)
    check(f"{cid}: 2.9 보상 패스 Renegade 스텐실 · 원거리 무기 모델 외형 official:true",
          facts["renegade_weapon_stencil_in_2_9_pass"]["official"] is True
          and facts["renegade_weapon_stencil_in_2_9_pass"]["value"] == "Renegade"
          and facts["weapon_model_distance_appearance_2_9_0"]["official"] is True)
    check(f"{cid}: 2.9~2.12 무기 피해·연사 수치 변경 없음 official:true",
          facts["no_weapon_damage_rpm_changes_2_9_to_2_12"]["official"] is True
          and len(facts["no_weapon_damage_rpm_changes_2_9_to_2_12"]["sources"]) == 4)
    for key in ("weapon_list_26_editorial", "weapon_stats_source_wiki_editorial", "weapon_tiers_source_community_editorial",
                "armor_penetration_rule_editorial", "planner_augments_10_editorial", "planner_shields_3_editorial"):
        check(f"{cid}: {key} official:false · basis", facts[key]["official"] is False and bool(facts[key].get("basis")))
    check(f"{cid}: 위키 출처(arcraiders.wiki) 비공식 표기",
          any("arcraiders.wiki" in u for u in facts["weapon_stats_source_wiki_editorial"]["sources"]))

    rules = data["rules"]
    check(f"{cid}: 규칙 문자열(DPS·탄창·70%·조건부)",
          "60" in rules["dps"] and "mag" in rules["magdmg"] and "70%" in rules["weight"]
          and "conditional" in rules["cmp"] and "lt2" in rules["cmp"])

    cex = data["compare_examples"]
    check(f"{cid}: 비교 예시 8건", len(cex) == 8)
    for ex in cex:
        picked = [tby[n] for n in ex["weapons"]]
        exp = cmp_winner(picked, ex["metric"])
        ok = ex["state"] == exp["state"] and ex["winner"] == exp["winner"] and ex["diff"] == exp["diff"]
        check(f"{cid}: 비교 {ex['weapons']} {ex['metric']} → {exp['state']} {exp['winner']} {exp['diff']}", ok,
              json.dumps(ex, ensure_ascii=False))
    check(f"{cid}: Torrente>Bobcat 6.7 · Renegade>Anvil 40.0 · Canto>Tempest 0.4",
          cex[0] == {"weapons": ["Torrente", "Bobcat"], "metric": "dps", "state": "ok", "winner": "Torrente", "diff": 6.7}
          and cex[1] == {"weapons": ["Anvil", "Renegade"], "metric": "magdmg", "state": "ok", "winner": "Renegade", "diff": 40.0}
          and cex[2] == {"weapons": ["Canto", "Tempest"], "metric": "dps", "state": "ok", "winner": "Canto", "diff": 0.4})
    check(f"{cid}: 조건부 수치(Venator·Bantam) → 판정 없음 · 1정 → lt2",
          cex[3]["state"] == "conditional" and cex[4]["state"] == "conditional" and cex[7]["state"] == "lt2")

    po = data["planner_options"]
    check(f"{cid}: AUGS 10·SHIELDS 3·QUICK 10·AMMO 6", len(po["augments"]) == 10 and len(po["shields"]) == 3
          and len(po["quick"]) == 10 and len(po["ammo"]) == 6)
    # 250-A: 217-B(9aa08b75) ARC 한글명·실드 통일로 허브 AUGS/SHIELDS 객체에 `ko: '…'` 필드가 끼어들어
    #   문자열 완전 일치 대신 "필드 값 전부 일치 + 선택적 ko 필드 허용" 정규식으로 정합한다(값 검증은 그대로).
    for a in po["augments"]:
        sh_list = "[" + ", ".join(f"'{s}'" for s in a["shields"]) + "]"
        pat = re.compile(r"\{ id: '" + re.escape(a["id"]) + r"', n: '" + re.escape(a["n"]) + r"', (?:ko: '[^']*', )?limit: "
                         + str(a["limit"]) + r", slots: " + str(a["slots"]) + r", shields: " + re.escape(sh_list) + r" \}")
        check(f"{cid}: AUGS {a['id']} 허브 문자열 일치", bool(pat.search(hub)), pat.pattern)
    for s in po["shields"]:
        pat = re.compile(r"\{ id: '" + re.escape(s["id"]) + r"', n: '" + re.escape(s["n"]) + r"', (?:ko: '[^']*', )?charge: "
                         + str(s["charge"]) + r", mit: '" + re.escape(s["mit"]) + r"', w: " + str(s["w"]) + r" \}")
        check(f"{cid}: SHIELDS {s['id']} 허브 문자열 일치", bool(pat.search(hub)), pat.pattern)
    for key, am in po["ammo"].items():
        check(f"{cid}: AMMO {key} 허브 문자열 일치",
              f"label: '{am['label']}'" in hub and f"pen: '{am['pen']}'" in hub
              and f"armor: '{am['armor']}'" in hub and f"w: {am['w']}" in hub and f"stack: {am['stack']}" in hub)
    check(f"{cid}: QUICK 10 허브 배열 일치",
          "var QUICK = [" + ", ".join(f"'{q}'" for q in po["quick"]) + "];" in hub)
    check(f"{cid}: 탐색 무게 상수 허브 일치(경량 0.017·산탄 0.085·중형 0.025·중량 0.05·에너지 0.3·런처 0.1)",
          po["ammo"]["light"]["w"] == 0.017 and po["ammo"]["shotgun"]["w"] == 0.085
          and po["ammo"]["medium"]["w"] == 0.025 and po["ammo"]["heavy"]["w"] == 0.05
          and po["ammo"]["energy"]["w"] == 0.3 and po["ammo"]["launcher"]["w"] == 0.1)

    aug_by = {a["id"]: a for a in po["augments"]}
    sh_by = {s["id"]: s for s in po["shields"]}
    pex = data["planner_examples"]
    check(f"{cid}: 플래너 예시 6건", len(pex) == 6)
    for ex in pex:
        aug, sh = aug_by[ex["aug"]], sh_by[ex["shield"]]
        w1, w2 = wby[ex["w1"]], wby[ex["w2"]]
        am = po["ammo"][w1["ammo"]]
        weight = round(ex["ammo"] * am["w"] * 100) / 100
        stacks = math.ceil(ex["ammo"] / am["stack"]) if ex["ammo"] else 0
        comp = ex["shield"] in aug["shields"]
        warn = "incompatible" if not comp else ("weight" if weight > aug["limit"] * 0.7 else "none")
        ok = (ex["limit"] == aug["limit"] and ex["weight"] == weight and ex["stacks"] == stacks
              and ex["compatible"] == comp and ex["warn"] == warn
              and ex["secondary_ammo_differs"] == (w1["ammo"] != w2["ammo"]))
        check(f"{cid}: 플래너 '{ex['name']}' 무게 {weight} · 스택 {stacks} · 경고 {warn}", ok,
              json.dumps(ex, ensure_ascii=False))
    check(f"{cid}: 기본 세팅 Ferro 120발 → 6.0 / 50 · 경고 없음",
          pex[0]["weight"] == 6.0 and pex[0]["limit"] == 50 and pex[0]["stacks"] == 2 and pex[0]["warn"] == "none")
    check(f"{cid}: 가중치 경고 1건(40.0 > 50×0.7) · 호환 오류 2건",
          [e["name"] for e in pex if e["warn"] == "weight"] == ["탄약 무게 경고"]
          and len([e for e in pex if e["warn"] == "incompatible"]) == 2)

    for el in data["hub_elements"]:
        check(f"{cid}: 허브 요소 id='{el}'", f'id="{el}"' in hub)
    for fn in data["hub_functions"]:
        check(f"{cid}: 허브 함수 {fn}()", f"function {fn}(" in hub)
    for k in data["local_storage_keys"]:
        check(f"{cid}: 허브 로컬 저장 키 '{k}'", f"'{k}'" in hub)
    # 250-A: 허브 문구가 217-B(방패→실드)·208-A(Anvil 표기)에서 바뀌어 현행 문구로 정합(의미 동일).
    check(f"{cid}: 허브 안내 문구(무게 한도·실드 호환·인벤 칸)",
          "무게 한도·실드 호환·인벤 칸" in hub)
    check(f"{cid}: 허브 티어 표기(Anvil PvE S / PvP S)",
          "앤빌 · Anvil (중량탄 · PvE S / PvP S · 60발)" in hub)

    # 243-B: 최신 패치 문항은 2.12.0(2026-12-29) 검증일로 갱신
    check_faq(cid, faq, ARC_OFFICIAL_HOSTS,
              ["26종", "Anvil", "106.7", "240", "중형", "50", "6.0", "2.9.0", "2.12.0", "Renegade", "Ceasefire"],
              allowed_checked=(CHECKED, "2026-12-29"))


# ------------------------------------------------------------------ sts2

def check_sts2(data: dict, faq: list) -> None:
    cid = "sts2-card-character-tier"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "sts2" and data["slug"] == "card-character-tier"
          and data["url"] == "/sts2/card-character-tier/" and data["anchor"] == "#tab-cards")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub = STS_HUB.read_text(encoding="utf-8")
    m = re.search(r'<script id="st-data" type="application/json">(.*?)</script>', hub, re.S)
    st = json.loads(m.group(1))
    chars, fool = st["chars"], st["fool"]
    allc = chars + [fool]

    meta = data["data_meta"]
    check(f"{cid}: 허브 meta · data_meta 일치(v0.111.1·2026-11-17 / v0.115.0·2026-12-11 / checked 2026-12-15)",
          meta["hub_checked"] == st["meta"]["checked"] == "2026-12-15"
          and meta["main_version"] == st["meta"]["main"] == "v0.111.1"
          and meta["main_date"] == st["meta"]["mainDate"] == "2026-11-17"
          and meta["beta_version"] == st["meta"]["beta"] == "v0.115.0"
          and meta["beta_date"] == st["meta"]["betaDate"] == "2026-12-11")
    check(f"{cid}: 캐릭터 6명(정식 5·베타 1) · 카드 항목 71 · 아키타입 22 · 유물 48",
          meta["character_count"] == 6 and meta["main_character_count"] == 5 and meta["beta_character_count"] == 1
          and meta["card_entry_count"] == sum(len(c["cards"]) for c in allc) == 71
          and meta["main_card_entry_count"] == sum(len(c["cards"]) for c in chars) == 65
          and meta["archetype_count"] == sum(len(c["arche"]) for c in allc) == 22
          and meta["relic_entry_count"] == sum(len(c["relics"]) for c in allc) == 48)
    main_tier = Counter(c["t"] for ch in chars for c in ch["cards"])
    main_type = Counter(c["k"] for ch in chars for c in ch["cards"])
    main_cost = Counter(c["c"] for ch in chars for c in ch["cards"])
    main_rar = Counter(c["r"] for ch in chars for c in ch["cards"])
    check(f"{cid}: 티어 분포 S 20·A 24·B 21",
          meta["main_tier_counts"] == dict(main_tier) == {"S": 20, "A": 24, "B": 21})
    check(f"{cid}: 유형 분포 Attack 24·Power 23·Skill 18",
          meta["main_type_counts"] == dict(main_type) == {"Attack": 24, "Power": 23, "Skill": 18})
    check(f"{cid}: 코스트 분포 0:7·1:35·2:11·3:9·4:1·X:2",
          meta["main_cost_counts"] == dict(main_cost) == {"0": 7, "1": 35, "2": 11, "3": 9, "4": 1, "X": 2})
    check(f"{cid}: 희귀도 분포 Rare 24·Uncommon 18·Common 11·Basic 8·Ancient 3·Token 1",
          meta["main_rarity_counts"] == dict(main_rar)
          and meta["main_rarity_counts"] == {"Rare": 24, "Uncommon": 18, "Common": 11, "Basic": 8, "Ancient": 3, "Token": 1})
    check(f"{cid}: EA 시작 2026-03-05 · 티어 범례 · 더 풀 티어 '-'",
          meta["early_access_start"] == "2026-03-05" and meta["tier_legend"] == ["S", "A", "B"]
          and meta["fool_tier_beta"] == "-")

    rows = data["characters"]
    check(f"{cid}: characters 6명", len(rows) == 6 and [r["id"] for r in rows] == ["ironclad", "silent", "regent", "necrobinder", "defect", "fool"])
    st_by = {c["id"]: c for c in allc}
    for row in rows:
        c = st_by[row["id"]]
        tc = Counter(x["t"] for x in c["cards"])
        ok = (row["ko"] == c["ko"] and row["en"] == c["en"] and row["hp"] == c["hp"] and row["hp2"] == c["hp2"]
              and row["energy"] == c["energy"] and row["unlock"] == c["unlock"]
              and row["beta"] == bool(c.get("beta"))
              and row["archetype_count"] == len(c["arche"])
              and row["archetypes"] == [a["name"] for a in c["arche"]]
              and row["card_count"] == len(c["cards"])
              and row["tier_counts"] == {"S": tc.get("S", 0), "A": tc.get("A", 0), "B": tc.get("B", 0), "-": tc.get("-", 0)}
              and row["s_cards"] == [x["n"] for x in c["cards"] if x["t"] == "S"]
              and row["starting_relic"] == c["relic"]["n"] and row["boss_relic"] == c["boss"])
        check(f"{cid}: 캐릭터 {row['ko']} 허브 일치", ok, json.dumps(row, ensure_ascii=False)[:220])
    rby = {r["id"]: r for r in rows}
    check(f"{cid}: 체력 80·70·75·66·75·77 · 더 풀 beta=true · 디펙트·네크로바인더 해금 문구",
          [rby[i]["hp"] for i in ("ironclad", "silent", "regent", "necrobinder", "defect", "fool")] == [80, 70, 75, 66, 75, 77]
          and rby["fool"]["beta"] is True and rby["ironclad"]["beta"] is False
          and "네크로바인더" in rby["defect"]["unlock"] and "리젠트" in rby["necrobinder"]["unlock"])
    check(f"{cid}: 아이언클래드 S카드 Demon Form·Corruption·Barricade·Dominate",
          rby["ironclad"]["s_cards"] == ["Demon Form", "Corruption", "Barricade", "Dominate"])
    check(f"{cid}: 정식 5명 모두 S카드 4장(총 20장)",
          all(r["tier_counts"]["S"] == 4 for r in rows if not r["beta"])
          and sum(r["tier_counts"]["S"] for r in rows if not r["beta"]) == 20)

    fcards = data["fool_beta_cards"]
    check(f"{cid}: 더 풀 베타 카드 6장 허브 일치",
          len(fcards) == 6 and [(c["n"], c["c"], c["k"], c["r"], c["t"], c["d"]) for c in fcards]
          == [(c["n"], c["c"], c["k"], c["r"], c["t"], c["d"]) for c in fool["cards"]])

    disc = data["discrepancies"]
    check(f"{cid}: 허브-공식 차이 2건(Arrow Stab·Twin Shot)",
          [d["card"] for d in disc] == ["Arrow Stab", "Twin Shot"])
    hc = {c["n"]: c for c in fool["cards"]}
    for d in disc:
        check(f"{cid}: 차이 {d['card']} — 허브 원문·공식 v0.115.0·기록 문구",
              d["hub_text"] == hc[d["card"]]["d"] and "v0.115.0" in d["official_v0_115_0"]
              and "수정 금지" in d["note"] and all(in_hosts(u, STS_OFFICIAL_HOSTS) for u in d["sources"]),
              json.dumps(d, ensure_ascii=False)[:200])
    check(f"{cid}: 허브 Arrow Stab 13(15)·Twin Shot 7(10) vs 공식 14(17)·8(11)",
          "13(15)" in hc["Arrow Stab"]["d"] and "14(17)" in disc[0]["official_v0_115_0"]
          and "7(10)" in hc["Twin Shot"]["d"] and "8(11)" in disc[1]["official_v0_115_0"])
    check(f"{cid}: Harmonic Shield 5(7)·Optimism Exhaust 제거·Steady Cadence v0.115.0 일치",
          "5(7)" in hc["Harmonic Shield"]["d"] and "Lose Exhaust" in hc["Optimism"]["d"]
          and "Lose all Melodies" in hc["Steady Cadence"]["d"])

    facts = data["facts"]
    check_facts(cid, facts, STS_OFFICIAL_HOSTS)
    check(f"{cid}: Major Update #3 v0.111.1 2026-11-17 official:true",
          facts["main_update_3_v0_111_1"]["value"] == {"version": "v0.111.1", "date": "2026-11-17", "label": "Major Update #3"}
          and facts["main_update_3_v0_111_1"]["official"] is True)
    check(f"{cid}: v0.113.0(2026-11-13) The Fool·Blitz·Dread official:true",
          facts["beta_v0_113_0_fool_blitz_dread"]["value"]["date"] == "2026-11-13"
          and facts["beta_v0_113_0_fool_blitz_dread"]["value"]["content"] == ["The Fool", "Blitz", "Dread"]
          and facts["beta_v0_113_0_fool_blitz_dread"]["official"] is True)
    check(f"{cid}: v0.114.0 2026-11-25 · v0.115.0 2026-12-11 official:true",
          facts["beta_v0_114_0"]["value"]["date"] == "2026-11-25" and facts["beta_v0_114_0"]["official"] is True
          and facts["beta_v0_115_0"]["value"]["date"] == "2026-12-11" and facts["beta_v0_115_0"]["official"] is True)
    check(f"{cid}: v0.115.0 연휴 전 마지막 패치 official:true",
          facts["beta_v0_115_0_last_patch_before_holiday"]["official"] is True)
    check(f"{cid}: EA 시작 2026-03-05 official:true(스팀 상점)",
          facts["early_access_start"]["value"] == "2026-03-05" and facts["early_access_start"]["official"] is True)
    check(f"{cid}: 더 풀 베타 전용 official:true",
          facts["fool_only_in_beta_branch"]["value"] is True and facts["fool_only_in_beta_branch"]["official"] is True)
    check(f"{cid}: v0.115.0 Arrow Stab 14(17)·Twin Shot 8(11)·Harmonic Shield 5(7) official:true",
          facts["v0_115_0_fool_card_buffs"]["value"] == {"Arrow Stab": "13(15) → 14(17)",
                                                         "Twin Shot": "7(10) → 8(11)",
                                                         "Harmonic Shield": "4(6) → 5(7)"}
          and facts["v0_115_0_fool_card_buffs"]["official"] is True)
    check(f"{cid}: 허브 meta = 공식 버전 official:true",
          facts["hub_meta_matches_official_versions"]["value"] == {"main": "v0.111.1", "main_date": "2026-11-17",
                                                                  "beta": "v0.115.0", "beta_date": "2026-12-11"}
          and facts["hub_meta_matches_official_versions"]["official"] is True)
    for key in ("character_stats_editorial", "card_tiers_editorial", "card_text_source_editorial",
                "card_pool_editorial", "archetype_tips_editorial"):
        check(f"{cid}: {key} official:false · basis", facts[key]["official"] is False and bool(facts[key].get("basis")))
    check(f"{cid}: 카드 티어 평가 값 S 20·A 24·B 21",
          facts["card_tiers_editorial"]["value"] == {"S": 20, "A": 24, "B": 21})
    check(f"{cid}: STS2.GG·위키 비공식 출처",
          any("sts2.gg" in u for u in facts["card_text_source_editorial"]["sources"])
          and any("slaythespire.wiki.gg" in u for u in facts["card_text_source_editorial"]["sources"]))

    rules = data["rules"]
    check(f"{cid}: 규칙 문자열(티어 평가·베타 더 풀·해금 순서·S 20장)",
          "평가" in rules["tier"] and "v0.113.0" in rules["fool_beta"] and "→" in rules["unlock_order"]
          and "20장" in rules["s_count"])

    for el in data["hub_elements"]:
        check(f"{cid}: 허브 요소 id='{el}'", f'id="{el}"' in hub)
    for fn in data["hub_functions"]:
        check(f"{cid}: 허브 함수 {fn}()", f"function {fn}(" in hub)
    for k in data["local_storage_keys"]:
        check(f"{cid}: 허브 로컬 저장 키 '{k}'", f"'{k}'" in hub or f'"{k}"' in hub)
    check(f"{cid}: 허브 안내 문구(티어는 NEXA 평가·공식 통계 아님)",
          "NEXA 평가" in hub and "공식 통계가 아닙니다" in hub)
    check(f"{cid}: 허브 탭 표기 '캐릭터 · 카드' 6명 · '패치 · 팁' 0.115.0",
          "캐릭터 · 카드 <small>6명</small>" in hub and "패치 · 팁 <small>0.115.0</small>" in hub)
    check(f"{cid}: 허브 문구(더 풀·Blitz·Dread 베타 전용)",
          "더 풀 · Blitz · Dread" in hub and "베타 전용" in hub)

    check_faq(cid, faq, STS_OFFICIAL_HOSTS,
              ["v0.111.1", "v0.115.0", "더 풀", "Blitz", "S 20", "A 24", "B 21", "Demon Form",
               "80", "66", "77", "14(17)", "8(11)"])


# ------------------------------------------------------------------ covers

def check_covers() -> None:
    try:
        from PIL import Image
    except ImportError:
        check("커버: Pillow 사용 가능", False, "Pillow 없음")
        return
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    check("커버: 레지스트리 updated_at·checked_at 2026-12-24",
          reg.get("updated_at") == CHECKED and reg.get("checked_at") == CHECKED)
    pol = reg.get("cover_slots", {}).get("policy", "")
    check("커버: cover_slots.policy 에 fair_use_notice·즉시 교체·100-A 명시",
          "fair_use_notice" in pol and "즉시 교체" in pol and "100-A" in pol)

    for slug in COVER_TARGETS:
        f = GAMES_DIR / f"{slug}.webp"
        ok_img = f.is_file()
        size = None
        if ok_img:
            with Image.open(f) as im:
                size = im.size
                ok_img = im.format == "WEBP" and size == (720, 405)
        check(f"커버 {slug}: 720×405 WebP 로컬 파일", ok_img, f"{size}")
        assets = reg["games"][slug]["assets"]
        covers = [a for a in assets if a.get("slot") == "cover"]
        newcov = [a for a in covers if a.get("storage") == "local_webp"]
        check(f"커버 {slug}: 레지스트리 cover 1개(local_webp)", len(newcov) == 1 and covers[0] is newcov[0]
              and newcov[0].get("kind") == "cover" and newcov[0].get("count") == 1
              and newcov[0].get("file") == f"site/static/img/games/{slug}.webp",
              json.dumps(covers, ensure_ascii=False)[:200])
        if len(newcov) != 1:
            continue
        a = newcov[0]
        expected = "policy_conditional_pending_registration" if slug in COVER_CONDITIONAL else "fair_use_notice"
        src = a.get("source") or {}
        check(f"커버 {slug}: status={expected}", a.get("status") == expected, str(a.get("status")))
        full_url = "https://" + str(src.get("image_host") or "") + str(src.get("image_path") or "")
        check(f"커버 {slug}: 출처 page_url https · image_host·image_path 로 원본 URL 구성 · 확인일 2026-12-24",
              is_https(src.get("page_url")) and bool(str(src.get("image_host") or "").strip())
              and str(src.get("image_path") or "").startswith("/")
              and bool(host_of(full_url)) and is_https(full_url)
              and src.get("retrieved_at") == CHECKED and a.get("checked_at") == CHECKED)
        check(f"커버 {slug}: 권리자(attribution) · 즉시 교체 고지 · 비공식 표기",
              bool(str(a.get("attribution") or "").strip())
              and "즉시 교체" in str(a.get("notice", "")) and "즉시 교체" in str(src.get("note", ""))
              and "비공식" in str(src.get("note", "")))
        check(f"커버 {slug}: 핫링크 없음(로컬 webp storage)", a.get("storage") == "local_webp"
              and not str(a.get("host") or "").strip())

    for slug, h in HUB_COVERS.items():
        f = GAMES_DIR / f"{slug}.webp"
        digest = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""
        check(f"허브 커버 {slug}: 현행 유지(해시 일치)", digest == h, digest[:16])
        with Image.open(f) as im:
            check(f"허브 커버 {slug}: 720×405 WebP 유지", im.size == (720, 405) and im.format == "WEBP")
        assets = reg["games"][slug]["assets"]
        check(f"허브 커버 {slug}: 레지스트리에 cover 자산 없음(현행 유지)",
              all(a.get("slot") != "cover" for a in assets))
        with Image.open(f) as im:
            check(f"허브 커버 {slug}: 자체 제작 파일 크기 유지(< 20KB)", f.stat().st_size < 20000, f"{f.stat().st_size}")

    files = sorted(p.name for p in GAMES_DIR.glob("*.webp"))
    check("커버: games WebP 정확히 18장(14 게임 + 허브 4종)", len(files) == 18,
          str(len(files)))
    check("커버: 14종 교체본은 모두 자체 제작 파일(20KB↑)과 다른 상태(fair_use_notice/조건부)",
          all(reg["games"][s]["assets"][0].get("status") != "self_made" for s in COVER_TARGETS))


def main() -> int:
    doc = DOC.read_text(encoding="utf-8")
    check("문서 존재·기준 SHA 기록", BASE_SHA in doc and "fe41ae4" in doc)
    check("문서에 FAQ 화면=JSON-LD 동일 문장 규칙 명시", "같은 문장" in doc and "FAQPage" in doc)
    check("문서에 '미검증·범위 밖 항목' 절과 로그인 전용·검색량 수치·공식 1차 문서 미확보 수치·화면 렌더링 포함",
          all(k in doc for k in ("미검증·범위 밖 항목", "로그인 전용", "검색량 수치",
                                 "공식 1차 문서 미확보 수치", "화면 렌더링")))
    check("문서에 14종 커버 표·수정 금지 파일 안내 포함",
          "14종" in doc and all(s in doc for s in COVER_TARGETS)
          and "site/extra/*" in doc and "data/tool-pages.json" in doc and "nexa-shared-data.js" in doc)
    check("문서에 미완성 자리표시자 없음", "{{" not in doc and "}}" not in doc)
    check("문서에 오탈자('theta') 없음", "theta" not in doc)

    arc_data = load_doc_block("arc-raiders-weapon-loadout-tier")
    arc_faq = load_faq("arc-raiders-weapon-loadout-tier")
    sts_data = load_doc_block("sts2-card-character-tier")
    sts_faq = load_faq("sts2-card-character-tier")
    decl = load_doc_block("tool-pages-declarations")

    check_arc(arc_data, arc_faq)
    check_sts2(sts_data, sts_faq)

    check("선언: 초안 2건", isinstance(decl, list) and len(decl) == 2)
    existing = json.loads(TOOL_PAGES.read_text(encoding="utf-8")).get("tools", [])
    # 101-B: 초안 2종이 published 로 반영돼 전체 11종입니다.
    check("선언: 실제 tool-pages.json 은 11종 published (101-B 반영)",
          len(existing) >= 11 and all(t.get("status") == "published" for t in existing))
    decl_ids = {str(d.get("id")) for d in decl}
    check("선언: 후보 2종이 published 로 반영됨",
          decl_ids <= {str(t.get("id")) for t in existing})
    others = [t for t in existing if str(t.get("id")) not in decl_ids]
    used_ids = {str(t.get("id")) for t in others}
    used_slugs = {str(t.get("slug")) for t in others}
    existing_titles = {str((t.get("title") or {}).get("ko", "")) for t in others if isinstance(t.get("title"), dict)}
    decl_titles: set = set()
    by_id = {d.get("id"): d for d in decl}
    check("선언: 후보 2종 id 포함",
          set(by_id) == {"arc-raiders-weapon-loadout-tier", "sts2-card-character-tier"})
    check_tool_decl("arc-raiders-weapon-loadout-tier", by_id["arc-raiders-weapon-loadout-tier"], arc_data,
                    used_ids, used_slugs, decl_titles, existing_titles)
    check_tool_decl("sts2-card-character-tier", by_id["sts2-card-character-tier"], sts_data,
                    used_ids, used_slugs, decl_titles, existing_titles)

    check_covers()

    print(f"\n[100-A SEO data] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
