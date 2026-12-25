#!/usr/bin/env python3
"""097-A — 3차 검색 유입 데이터·FAQ 초안(명조 웨이브플레이트 · 포켓몬 스피드) + data/game-data 정합성 점검 회귀 검사.

    python3 tests/097a/test_097a_seo_data.py

검사 범위
  1) docs/097a-next-seo-data.md 마커 블록(097A-DATA / 097A-FAQ) JSON 파싱
  2) 후보 1 — 명조 웨이브플레이트 계산기
     - 허브 wuwa 원본(calcPlate·상한 240·6분당 1·결정 12분당 1·최대 480·연성 40·보스 60·180 소모 60점)과 수치 일치
     - official:true 는 공식 호스트(kurogames.com)만, official:false 는 basis 필수
     - rules.examples / crystal_examples 산술 재계산 일치
     - FAQ 5문항 · 확인일 2026-12-23 · official FAQ 는 공식 출처만
  3) 후보 2 — 포켓몬 챔피언스 스피드 계산기
     - 허브 pokemon #pkm-data 의 42종 종족값 스피드(mons[].s[5])·meta(시즌 M-9·레귤레이션 M-D)와 일치
     - 산식 floor((base + 20 + sp) * align) 로 reference·examples 재계산 일치(랭크 +1 ×1.5 포함)
     - official:true 는 공식 호스트(pokemon.com·pokemon-home.com)만, official:false 는 basis 필수
     - FAQ 5문항 · 확인일 2026-12-23 · official FAQ 는 공식 출처만
  4) data/tool-pages.json 선언 초안 — id·slug 고유·기존 선언과 미충돌·anchor 실존·draft·설명 160자 이하
  5) game-data 감사 블록 — 실제 파일시스템 상태(data/game-data 에 silver-palace 만 존재, 5게임 폴더 없음)와 일치,
     수정 0건(edits_made == []) 기록
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/097a-next-seo-data.md"
GAME_DATA = ROOT / "data/game-data"
TOOL_PAGES = ROOT / "data/tool-pages.json"
CHECKED = "2026-12-23"
BASE_SHA = "9d5958f66bea774c9118794b26fd877ecfe8d7a1"
REAL_BASE = "27b3d37"

WUWA_OFFICIAL_HOSTS = ("kurogames.com",)
POKEMON_OFFICIAL_HOSTS = ("pokemon.com", "pokemon-home.com")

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
    m = re.search(r"<!--\s*097A-DATA:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"DATA 블록 없음: {name}")
    return m.group(1)


def doc_faq(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*097A-FAQ:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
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
        if isinstance(f, dict) and "official" not in f and all(
                isinstance(v, dict) and isinstance(v.get("official"), bool) for v in f.values()):
            # costs 처럼 하위 항목 묶음이면 각 항목을 fact 로 검사한다.
            check_facts(f"{cid}.{key}", f, official_hosts)
            continue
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


def check_tool_decl(cid: str, decl: dict, data: dict, used_ids: set, used_slugs: set, used_titles: set) -> None:
    check(f"{cid}: 선언 id/hub/slug·url 도출 일치",
          decl.get("id") == data["id"] and decl.get("hub") == data["hub"]
          and decl.get("slug") == data["slug"]
          and data["url"] == f"/{decl.get('hub')}/{decl.get('slug')}/"
          and decl.get("url") in (None, data["url"]),
          json.dumps(decl, ensure_ascii=False)[:200])
    check(f"{cid}: 선언 anchor 일치", decl.get("anchor") == data["anchor"])
    check(f"{cid}: 선언 status=draft · lang=ko · cat=tool · updated=2026-12-23",
          decl.get("status") == "draft" and decl.get("lang") == "ko"
          and decl.get("cat") == "tool" and decl.get("updated") == CHECKED)
    tid, slug = decl.get("id", ""), decl.get("slug", "")
    check(f"{cid}: id·slug 형식", bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tid))
          and bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)))
    check(f"{cid}: id·slug 098-B published 반영", tid in used_ids and slug in used_slugs)
    used_ids.add(tid)
    used_slugs.add(slug)
    title = (decl.get("title") or {}).get("ko", "")
    desc = (decl.get("description") or {}).get("ko", "")
    lede = (decl.get("lede") or {}).get("ko", "")
    check(f"{cid}: title 비어 있지 않고 고유", bool(title.strip()) and title not in used_titles)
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


def check_wuwa(data: dict, faq: list) -> None:
    cid = "wuwa-waveplate-calculator"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "wuwa" and data["slug"] == "waveplate-calculator"
          and data["url"] == "/wuwa/waveplate-calculator/" and data["anchor"] == "#tab-routine")
    check(f"{cid}: checked_at 2026-12-23", data.get("checked_at") == CHECKED)

    facts = data["facts"]
    check_facts(cid, facts, WUWA_OFFICIAL_HOSTS)

    check(f"{cid}: cap 240 (official:false)", facts["cap"]["value"] == 240 and facts["cap"]["official"] is False)
    check(f"{cid}: minutes_per_point 6 (official:false)",
          facts["minutes_per_point"]["value"] == 6 and facts["minutes_per_point"]["official"] is False)
    check(f"{cid}: full_from_zero_minutes = 240*6 = 1440",
          facts["full_from_zero_minutes"]["value"] == facts["cap"]["value"] * facts["minutes_per_point"]["value"] == 1440)
    check(f"{cid}: crystal_minutes_per_point 12 (official:true)",
          facts["crystal_minutes_per_point"]["value"] == 12 and facts["crystal_minutes_per_point"]["official"] is True)
    check(f"{cid}: crystal_cap 480 (official:true)",
          facts["crystal_cap"]["value"] == 480 and facts["crystal_cap"]["official"] is True)
    check(f"{cid}: crystal_full_from_zero_minutes = 480*12 = 5760",
          facts["crystal_full_from_zero_minutes"]["value"] == 480 * 12 == 5760)
    check(f"{cid}: crystal_solvent 60 (official:true)",
          facts["crystal_solvent"]["value"] == 60 and facts["crystal_solvent"]["official"] is True)
    check(f"{cid}: crystal_exchange official:true · equivalent_value",
          facts["crystal_exchange"]["value"] == "equivalent_value" and facts["crystal_exchange"]["official"] is True)
    check(f"{cid}: 1:1 교환 비율은 official:false",
          facts["crystal_exchange_ratio_1to1"]["value"] == 1
          and facts["crystal_exchange_ratio_1to1"]["official"] is False)
    check(f"{cid}: daily_activity_spend 180 → 60 (official:true)",
          facts["daily_activity_spend"]["spend"] == 180 and facts["daily_activity_spend"]["points"] == 60
          and facts["daily_activity_spend"]["official"] is True)
    check(f"{cid}: crystal_solvent_batch official:true",
          facts["crystal_solvent_batch"]["value"] is True and facts["crystal_solvent_batch"]["official"] is True)
    check(f"{cid}: astrite_refill_exists official:true",
          facts["astrite_refill_exists"]["value"] is True and facts["astrite_refill_exists"]["official"] is True)
    check(f"{cid}: astrite 누적 비용 [60,120,240,360,480,600] official:false",
          facts["astrite_refill_cumulative"]["value"] == [60, 120, 240, 360, 480, 600]
          and facts["astrite_refill_cumulative"]["official"] is False)

    costs = facts["costs"]
    expected_costs = {"simulation": 40, "forgery": 40, "boss": 60, "weekly": 60, "tacet_field": 60}
    check(f"{cid}: costs 키 5종", set(costs) == set(expected_costs))
    for k, v in expected_costs.items():
        check(f"{cid}: costs.{k} = {v} (official:false)",
              costs.get(k, {}).get("value") == v and costs.get(k, {}).get("official") is False)

    # 공식 출처 URL 실체 확인(확인일 12-23)
    for key in ("crystal_minutes_per_point", "crystal_cap", "crystal_solvent", "daily_activity_spend"):
        srcs = facts[key]["sources"]
        check(f"{cid}: facts.{key} 공식 출처가 kurogames.com",
              bool(srcs) and all(in_hosts(u, WUWA_OFFICIAL_HOSTS) for u in srcs))
    check(f"{cid}: 1.2 패치노트(1190)·개발자 메시지(1109)·1.0 공지(827)·2.6 패치노트(3194) URL 포함",
          all(any(u.endswith(suf) for u in
                  (facts["crystal_minutes_per_point"]["sources"] + facts["crystal_cap"]["sources"]
                   + facts["crystal_solvent"]["sources"] + facts["crystal_solvent_batch"]["sources"]
                   + facts["daily_activity_spend"]["sources"]))
              for suf in ("/news/detail/1190", "/news/detail/1109", "/news/detail/827", "/news/detail/3194")))

    # 계산 예시 재계산
    cap = facts["cap"]["value"]
    mpp = facts["minutes_per_point"]["value"]
    rules = data["rules"]
    for ex in rules["examples"]:
        need = max(0, cap - ex["now"])
        mins = need * mpp
        h, m = mins // 60, mins % 60
        label = "가득" if need == 0 else f"{h}시간 {m}분"
        ok = (ex["need"] == need and ex["minutes"] == mins and ex["label"] == label)
        if need > 0:
            ok = ok and ex["runs40"] == need // 40 and ex["runs60"] == need // 60
        check(f"{cid}: 계산 예시 now={ex['now']} → need {need} · {label}", ok, json.dumps(ex, ensure_ascii=False))
    for cex in rules["crystal_examples"]:
        per_hour = 60 // facts["crystal_minutes_per_point"]["value"]
        exp = min(facts["crystal_cap"]["value"], cex["elapsed_hours"] * per_hour)
        check(f"{cid}: 결정 예시 {cex['elapsed_hours']}시간 → {cex['crystals']}개",
              cex["crystals"] == exp and cex["crystals"] <= facts["crystal_cap"]["value"])
    check(f"{cid}: 공식 '* 6'·crystal 12분 규칙 문자열 포함",
          "* 6" in rules["formula"] and "12" in rules["crystal_formula"])

    # 허브 원본(wuwa)과 대조
    hub = (ROOT / "site/extra/wuwa/index.html").read_text(encoding="utf-8")
    for el in ("plate-now", "plate-out"):
        check(f"{cid}: 허브 요소 id={el}", f'id="{el}"' in hub)
    check(f"{cid}: 허브 calcPlate() 존재", "window.calcPlate = function" in hub)
    check(f"{cid}: 허브 상한 240 분기 존재", "v > 240" in hub and "240 - v" in hub)
    check(f"{cid}: 허브 6분당 1 (need * 6)", "need * 6" in hub)
    check(f"{cid}: 허브 결정 12분·최대 480 문구", "12분에 1개씩 최대 480" in hub)
    check(f"{cid}: 허브 연성 40·보스 60 계산", "Math.floor(need / 40)" in hub and "Math.floor(need / 60)" in hub)
    check(f"{cid}: 허브 일일 활동 '180 소모 60점'", "웨이브플레이트 180 소모 60점" in hub)
    check(f"{cid}: 허브 '하루 240을 다 쓰면 연성 6회'", "하루 240을 다 쓰면 연성 6회" in hub)
    check(f"{cid}: 허브 localStorage 키 wu_plate", '"wu_plate"' in hub or "'wu_plate'" in hub)
    check(f"{cid}: hub_elements 가 감사 데이터와 일치", data.get("hub_elements") == ["plate-now", "plate-out"])
    check(f"{cid}: local_storage_keys 에 wu_plate", data.get("local_storage_keys") == ["wu_plate"])

    check_faq(cid, faq, WUWA_OFFICIAL_HOSTS, ["240", "480", "60", "180", "96시간"])


def check_pokemon(data: dict, faq: list) -> None:
    cid = "pokemon-speed-calculator"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "pokemon" and data["slug"] == "speed-calculator"
          and data["url"] == "/pokemon/speed-calculator/" and data["anchor"] == "#tab-rank")
    check(f"{cid}: checked_at 2026-12-23", data.get("checked_at") == CHECKED)

    hub = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*id="pkm-data"[^>]*>(.*?)</script>', hub, re.S)
    check(f"{cid}: 허브 #pkm-data 블록 존재", bool(m))
    pkm = json.loads(m.group(1))
    mons = {x["ko"]: x for x in pkm["mons"]}

    check(f"{cid}: 허브 42종", len(pkm["mons"]) == 42 and data["data_meta"]["mon_count"] == 42)
    check(f"{cid}: 시즌 M-9·레귤레이션 M-D 일치",
          pkm["meta"]["season"] == data["data_meta"]["season"] == "M-9"
          and pkm["meta"]["reg"] == data["data_meta"]["regulation"] == "M-D")
    check(f"{cid}: 레귤레이션 기간 일치",
          pkm["meta"]["regPeriod"] == data["data_meta"]["regulation_period"] == "2026-12-02 ~ 2027-03-03 10:59")
    check(f"{cid}: 공식 집계 갱신 시각 일치",
          pkm["meta"]["official"] == data["data_meta"]["official_ranked_updated"] == "2026-12-15 20:09 KST")

    fastest = max(pkm["mons"], key=lambda x: (x["s"][5], x["ko"]))
    slowest = min(pkm["mons"], key=lambda x: (x["s"][5], x["ko"]))
    check(f"{cid}: base_speed_ssot fastest 레지에레키 200",
          data["base_speed_ssot"]["fastest"] == {"ko": "레지에레키", "en": "Regieleki", "base": 200}
          and fastest["ko"] == "레지에레키" and fastest["s"][5] == 200)
    check(f"{cid}: base_speed_ssot slowest 어써러셔 35",
          data["base_speed_ssot"]["slowest"] == {"ko": "어써러셔", "en": "Dondozo", "base": 35}
          and slowest["ko"] == "어써러셔" and slowest["s"][5] == 35)
    check(f"{cid}: base_speed_ssot source = mons[].s[5]",
          data["base_speed_ssot"]["source"] == "#pkm-data mons[].s[5]"
          and data["base_speed_ssot"]["mon_count"] == len(pkm["mons"]) == 42)

    ref = data["reference"]
    check(f"{cid}: reference 5종", isinstance(ref, list) and len(ref) == 5)
    for r in ref:
        hub_mon = mons.get(r["ko"])
        check(f"{cid}: {r['ko']} 종족값 스피드 허브 일치", hub_mon is not None and hub_mon["s"][5] == r["base"], str(hub_mon and hub_mon["s"][5]))
        if hub_mon is None:
            continue
        b = hub_mon["s"][5]
        calc = {
            "neutral0": math.floor((b + 20 + 0) * 1.0),
            "max_neutral": math.floor((b + 20 + 32) * 1.0),
            "max_boost": math.floor((b + 20 + 32) * 1.1),
            "min": math.floor((b + 20 + 0) * 0.9),
        }
        ok = all(r[k] == v for k, v in calc.items()) and r["en"] == hub_mon["en"]
        check(f"{cid}: {r['ko']} 스피드 4값 재계산 일치 {calc}", ok, json.dumps(r, ensure_ascii=False))
    ref_by_name = {r["ko"]: r for r in ref}
    check(f"{cid}: 한카리아스 준속 154·최속 169 (허브 FAQ 문구와 같은 값)",
          ref_by_name["한카리아스"]["max_neutral"] == 154 and ref_by_name["한카리아스"]["max_boost"] == 169)

    facts = data["facts"]
    check_facts(cid, facts, POKEMON_OFFICIAL_HOSTS)
    check(f"{cid}: battle_level 50 official:true (VGC 핸드북 PDF)",
          facts["battle_level"]["value"] == 50 and facts["battle_level"]["official"] is True
          and facts["battle_level"]["sources"][0].endswith("play-pokemon-vgc-tournament-handbook-en.pdf")
          and in_hosts(facts["battle_level"]["sources"][0], POKEMON_OFFICIAL_HOSTS))
    check(f"{cid}: regulation_m_d official:true (champions-news 공식 공지)",
          facts["regulation_m_d"]["official"] is True
          and facts["regulation_m_d"]["value"] == "2026-12-02 ~ 2027-03-03 10:59"
          and any("champions-news.pokemon-home.com/ko/page/878.html" in u
                  for u in facts["regulation_m_d"]["sources"]))
    check(f"{cid}: formula official:false · 'floor' '+ 20' 포함",
          facts["formula"]["official"] is False
          and "floor" in facts["formula"]["value"] and "+ 20" in facts["formula"]["value"])
    check(f"{cid}: base_offset 20 / sp_max_per_stat 32 / sp_total 66 모두 official:false",
          facts["base_offset"]["value"] == 20 and facts["base_offset"]["official"] is False
          and facts["sp_max_per_stat"]["value"] == 32 and facts["sp_max_per_stat"]["official"] is False
          and facts["sp_total"]["value"] == 66 and facts["sp_total"]["official"] is False)
    check(f"{cid}: alignment_multipliers {1.1,1.0,0.9} official:false",
          facts["alignment_multipliers"]["value"] == {"up": 1.1, "neutral": 1.0, "down": 0.9}
          and facts["alignment_multipliers"]["official"] is False)
    check(f"{cid}: base_stats_source_official false",
          facts["base_stats_source_official"]["value"] is False
          and facts["base_stats_source_official"]["official"] is False
          and any(u == "https://pokeapi.co/" for u in facts["base_stats_source_official"]["sources"]))
    check(f"{cid}: rank_multipliers +1 1.5 · +6 4.0 · -1 2/3",
          facts["rank_multipliers"]["value"]["+1"] == 1.5
          and facts["rank_multipliers"]["value"]["+6"] == 4.0
          and abs(facts["rank_multipliers"]["value"]["-1"] - 2 / 3) < 1e-6)

    # 계산 예시 재계산
    rules = data["rules"]
    check(f"{cid}: rules.formula 에 floor·sp·align", all(k in rules["formula"] for k in ("floor", "sp", "align")))
    exs = rules["examples"]
    check(f"{cid}: 계산 예시 4건", len(exs) == 4)
    for ex in exs:
        if "a" in ex and "b" in ex:
            fa = math.floor((ref_by_name[ex["a"]["ko"]]["base"] + 20 + ex["a"]["sp"]) * ex["a"]["align"])
            fb = math.floor((ref_by_name[ex["b"]["ko"]]["base"] + 20 + ex["b"]["sp"]) * ex["b"]["align"])
            ok = ex["a"]["speed"] == fa and ex["b"]["speed"] == fb and ex["winner"] == ("한카리아스" if fa > fb else ex["b"]["ko"])
            check(f"{cid}: 예시 '{ex['scenario']}' → {fa} vs {fb}", ok, json.dumps(ex, ensure_ascii=False))
        else:
            base = ref_by_name[ex["ko"]]["base"]
            sp = math.floor((base + 20 + ex["sp"]) * ex["align"])
            after = math.floor(sp * 1.5)  # 랭크 +1 ×1.5
            tgt = ex["target"]["speed"]
            ok = ex["speed"] == sp and ex["after_rank"] == after
            if "추월" in ex["result"]:
                ok = ok and after > tgt
            if "부족" in ex["result"]:
                ok = ok and after < tgt
            check(f"{cid}: 예시 '{ex['scenario']}' → {sp} → {after} (대상 {tgt})", ok, json.dumps(ex, ensure_ascii=False))
    check(f"{cid}: 세부 예시에 28 SP 141/211 · 29 SP 143/214 · 30 SP 144/216",
          [e for e in exs if e.get("sp") == 28][0]["after_rank"] == 211
          and [e for e in exs if e.get("sp") == 29][0]["after_rank"] == 214
          and [e for e in exs if e.get("sp") == 30][0]["after_rank"] == 216)

    check(f"{cid}: 허브 anchor tab-rank 실존", 'id="tab-rank"' in hub)
    check(f"{cid}: 허브 기존 스피드 기능(speedRank·speedDuel) 존재", "function speedRank(" in hub and "function speedDuel(" in hub)
    check(f"{cid}: 허브 스피드 표기는 종족값 기준(s.s[5])", "m.s[5]" in hub)

    check_faq(cid, faq, POKEMON_OFFICIAL_HOSTS, ["169", "154", "32", "66", "213", "214"])


def check_game_data_audit(audit: dict) -> None:
    check("감사: checked_at 2026-12-23", audit.get("checked_at") == CHECKED)
    check("감사: game_data_dir 경로", audit.get("game_data_dir") == "data/game-data")
    actual_dirs = sorted(p.name for p in GAME_DATA.iterdir() if p.is_dir()) if GAME_DATA.is_dir() else []
    check("감사: existing_folders == 실제 폴더 목록", audit.get("existing_folders") == actual_dirs == ["silver-palace"],
          f"audit={audit.get('existing_folders')} actual={actual_dirs}")
    targets = audit.get("targets") or {}
    check("감사: 대상 5게임 키", set(targets) == {"genshin", "wuwa", "starrail", "tft", "pokemon"})
    for slug, t in targets.items():
        exists_now = (GAME_DATA / slug).is_dir()
        check(f"감사: {slug} exists 플래그가 실제와 일치", t.get("exists") is exists_now,
              f"audit={t.get('exists')} actual={exists_now}")
        check(f"감사: {slug} 폴더 없음 → files=[] · meta=null", t.get("files") == [] and t.get("meta") is None)
    sp = audit.get("silver_palace") or {}
    check("감사: silver-palace 실제 파일 7종 일치",
          sp.get("files") == ["meta.json", "characters.json", "attributes.json", "bosses.json", "missions.json", "facts.json", "puzzle-guides.json"]
          and sorted(p.name for p in (GAME_DATA / "silver-palace").iterdir()) == sorted(sp.get("files")))
    sp_meta = json.loads((GAME_DATA / "silver-palace" / "meta.json").read_text(encoding="utf-8"))
    check("감사: silver-palace game_version·checked_at 일치",
          sp.get("game_version") == sp_meta.get("game_version") == "1.0"
          and sp.get("checked_at") == sp_meta.get("checked_at") == "2026-12-15")
    check("감사: silver-palace game_data_check pass", sp.get("game_data_check") == "pass")
    check("감사: edits_made 비어 있음(수정 0건)", audit.get("edits_made") == [])

    hubs = audit.get("hub_metadata") or {}
    check("감사: 허브 메타 5게임 키", set(hubs) == {"genshin", "wuwa", "starrail", "tft", "pokemon"})
    for slug, hm in hubs.items():
        check(f"감사: {slug} data_location 경로 실존", f"site/extra/{slug}/index.html" in str(hm.get("data_location", ""))
              and (ROOT / f"site/extra/{slug}/index.html").is_file())
    check("감사: hub source_url_count 합 = 39 · 200 37 · 403 2 · 깨진 URL 0",
          sum(int(hm.get("source_url_count", 0)) for hm in hubs.values()) == 39
          and audit["source_url_check"]["total"] == 39
          and audit["source_url_check"]["ok_200"] == 37
          and len(audit["source_url_check"]["blocked_403"]) == 2
          and audit["source_url_check"]["broken_404_410"] == [])
    check("감사: blocked_403 목록은 icy-veins·metasrc 2건 https",
          audit["source_url_check"]["blocked_403"] == [
              "https://www.icy-veins.com/honkai-star-rail/dailies",
              "https://www.metasrc.com/ko/tft/comps/illbeats-draven",
          ])


def main() -> int:
    doc = DOC.read_text(encoding="utf-8")
    check("문서 존재·기준 SHA·실베이스 기록", BASE_SHA in doc and REAL_BASE in doc)
    check("문서에 FAQ 화면=JSON-LD 동일 문장 규칙 명시", "같은 문장" in doc and "FAQPage" in doc)
    check("문서에 '미검증·범위 밖 항목' 절과 로그인 전용·검색량 수치·공식 1차 문서 미확보 수치·화면 렌더링 포함",
          all(k in doc for k in ("미검증·범위 밖 항목", "로그인 전용", "검색량 수치",
                                 "공식 1차 문서 미확보 수치", "화면 렌더링")))
    check("문서에 오탈자('theta') 없음", "theta" not in doc)

    wuwa = load_doc_block("wuwa-waveplate-calculator")
    wuwa_faq = load_faq("wuwa-waveplate-calculator")
    pkm = load_doc_block("pokemon-speed-calculator")
    pkm_faq = load_faq("pokemon-speed-calculator")
    decl = load_doc_block("tool-pages-declarations")
    audit = load_doc_block("game-data-audit")

    check_wuwa(wuwa, wuwa_faq)
    check_pokemon(pkm, pkm_faq)

    # tool-pages 선언 초안
    check("선언: 초안 2건", isinstance(decl, list) and len(decl) == 2)
    existing = json.loads(TOOL_PAGES.read_text(encoding="utf-8")).get("tools", [])
    used_ids = {str(t.get("id")) for t in existing}
    used_slugs = {str(t.get("slug")) for t in existing}
    existing_titles = {str((t.get("title") or {}).get("ko", "")) for t in existing if isinstance(t.get("title"), dict)}
    decl_titles: set = set()
    by_id = {d.get("id"): d for d in decl}
    check("선언: 후보 2종 id 포함", set(by_id) == {"wuwa-waveplate-calculator", "pokemon-speed-calculator"})
    check_tool_decl("wuwa-waveplate-calculator", by_id["wuwa-waveplate-calculator"], wuwa,
                    used_ids, used_slugs, decl_titles)
    check_tool_decl("pokemon-speed-calculator", by_id["pokemon-speed-calculator"], pkm,
                    used_ids, used_slugs, decl_titles)
    check("선언: 제목 098-B published 반영", decl_titles <= existing_titles and len(decl_titles) == 2)

    check_game_data_audit(audit)

    print(f"\n[097-A SEO data] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
