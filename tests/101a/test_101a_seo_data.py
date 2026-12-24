#!/usr/bin/env python3
"""101-A — 6차 검색 유입 데이터·FAQ 초안(원신 기원 · 스타레일 워프 천장 계산기) + STARRAILZZZERO 반영 회귀 검사.

    python3 tests/101a/test_101a_seo_data.py

검사 범위
  1) docs/101a-next-seo-data.md 마커 블록(101A-DATA / 101A-FAQ) JSON 파싱
  2) 작업 1 — STARRAILZZZERO(3-Z) 정정 기록 · 공용 데이터/허브 3곳 동기화 · arc-raiders decoding="async"
  3) 후보 1 — 원신 기원(천장) 확률·원석 계산기
     - 공식 규칙(0.600%/90·4성 5.100%/13.000%/10·50:50·별빛 포착 0.018%/55.000%/3회) official:true
     - 소프트 천장(74회)·단순 확률 모델·원석 160 교환비는 official:false + basis
     - 계산 예시(천장·확정·보유 원석) 재계산 일치 · 확률 모델 예시 재계산 일치
  4) 후보 2 — 붕괴: 스타레일 워프(천장) 확률·성옥 계산기
     - 캐릭터 0.600%/1.600%/90/50% · 광추 0.800%/1.870%/80/75% · 4성 10천장 official:true
     - 소프트 천장(74/66회)·단순 확률 모델·성옥 160 교환비는 official:false + basis
     - 계산 예시 재계산 일치 · 확률 모델 예시 재계산 일치
  5) data/tool-pages.json 선언 초안 — 2건 draft·미반영(id·slug 미충돌)·anchor 실존·설명 160자 이하
  6) FAQ — 원신 7문항·스타레일 8문항, official:true 는 공식 호스트만, official:false 는 근거 포함
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/101a-next-seo-data.md"
TOOL_PAGES = ROOT / "data/tool-pages.json"
SHARED = ROOT / "site/static/js/nexa-shared-data.js"
GI_HUB = ROOT / "site/extra/genshin/index.html"
SR_HUB = ROOT / "site/extra/starrail/index.html"
CODES_HTML = ROOT / "site/extra/codes/index.html"
ARC_HUB = ROOT / "site/extra/arc-raiders/index.html"
CHECKED = "2026-12-24"

OFFICIAL_HOSTS = ("hoyoverse.com", "mihoyo.com", "hoyolab.com")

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


def _block(kind: str, name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*101A-" + kind + r":" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"{kind} 블록 없음: {name}")
    return m.group(1)


def load_data(name: str):
    return json.loads(_block("DATA", name))


def load_faq(name: str):
    return json.loads(_block("FAQ", name))


# ------------------------------------------------------------------ 공통 검사

def check_facts(cid: str, facts: dict) -> None:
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
                  bool(srcs) and all(in_hosts(u, OFFICIAL_HOSTS) for u in srcs),
                  json.dumps(srcs, ensure_ascii=False)[:200])
        else:
            check(f"{cid}: facts.{key} official:false → basis 기록",
                  bool(str(f.get("basis") or "").strip()))


def check_faq(cid: str, faq: list, expected_len: int, needles: list[str]) -> None:
    check(f"{cid}: FAQ {expected_len}문항", isinstance(faq, list) and len(faq) == expected_len,
          f"len={len(faq) if isinstance(faq, list) else '?'}")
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
                  all(in_hosts(u, OFFICIAL_HOSTS) for u in q["sources"]),
                  json.dumps(q["sources"], ensure_ascii=False)[:200])
        if ok and q["official"] is False:
            check(f"{cid}: FAQ[{i}] official:false → 비공식 출처 또는 근거 포함",
                  any(not in_hosts(u, OFFICIAL_HOSTS) for u in q["sources"])
                  or bool(str(q.get("basis") or "").strip()))
    qs = [str(q.get("q", "")) for q in faq if isinstance(q, dict)]
    check(f"{cid}: FAQ 질문 중복 없음", len(qs) == len(set(qs)))
    text = " ".join(str(q.get("a", "")) for q in faq if isinstance(q, dict))
    for needle in needles:
        check(f"{cid}: FAQ 답변에 '{needle}' 포함", needle in text)


def check_declaration(cid: str, decl: dict, data: dict, hub_text: str, existing_ids: set, existing_slugs: set) -> None:
    check(f"{cid}: 선언 id/hub/slug/url 도출 일치",
          decl.get("id") == data["id"] == cid and decl.get("hub") == data["hub"]
          and decl.get("slug") == data["slug"]
          and data["url"] == f"/{decl.get('hub')}/{decl.get('slug')}/"
          and decl.get("url") in (None, data["url"]),
          json.dumps(decl, ensure_ascii=False)[:200])
    check(f"{cid}: 선언 anchor 일치", decl.get("anchor") == data["anchor"] == "#tab-guide")
    anchor_id = str(decl.get("anchor", "")).lstrip("#")
    check(f"{cid}: anchor id='{anchor_id}' 가 허브 HTML 에 실존",
          f'id="{anchor_id}"' in hub_text or f"id='{anchor_id}'" in hub_text)
    check(f"{cid}: 선언 status=draft · lang=ko · cat=tool · updated=2026-12-24",
          decl.get("status") == "draft" and decl.get("lang") == "ko"
          and decl.get("cat") == "tool" and decl.get("updated") == CHECKED)
    tid, slug = decl.get("id", ""), decl.get("slug", "")
    check(f"{cid}: id·slug 형식", bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tid))
          and bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)))
    check(f"{cid}: id·slug data/tool-pages.json 미충돌(초안·미반영)", tid not in existing_ids and slug not in existing_slugs)
    title = (decl.get("title") or {}).get("ko", "")
    desc = (decl.get("description") or {}).get("ko", "")
    lede = (decl.get("lede") or {}).get("ko", "")
    check(f"{cid}: title 비어 있지 않음", bool(title.strip()))
    check(f"{cid}: description 1~160자", 0 < len(desc.strip()) <= 160, f"len={len(desc)}")
    check(f"{cid}: lede 비어 있지 않음", bool(lede.strip()))
    check(f"{cid}: keywords·aliases 비어 있지 않은 목록",
          isinstance(decl.get("keywords"), list) and decl["keywords"]
          and isinstance(decl.get("aliases"), list) and decl["aliases"])


def flat_recompute(base_pct: float, n: int) -> float:
    return round((1 - (1 - base_pct / 100) ** n) * 100, 2)


def soft_recompute(base_pct: float, start: int, ramp: float, n: int) -> float:
    p = 1.0
    for i in range(1, n + 1):
        r = base_pct if i < start else min(100.0, base_pct + ramp * (i - (start - 1)))
        p *= 1 - r / 100
    return round((1 - p) * 100, 2)


def check_probability_models(cid: str, data: dict, char_key: str, second_key: str) -> None:
    soft = data["soft_pity_model"]
    flat = data["flat_base_model"]
    check(f"{cid}: soft_pity_model official:false + basis", soft.get("official") is False and bool(soft.get("basis")))
    check(f"{cid}: flat_base_model official:false + basis", flat.get("official") is False and bool(flat.get("basis")))
    for key in (char_key, second_key):
        m = soft[key]
        for ex in m["cumulative_examples"]:
            want = soft_recompute(m["base_pct"], m["soft_start"], m["ramp_pct_points_per_pull"], ex["wishes"])
            check(f"{cid}: soft {key} {ex['wishes']}회 재계산 {want}%", ex["cumulative_pct"] == want,
                  f"doc={ex['cumulative_pct']} want={want}")
            check(f"{cid}: soft {key} {ex['wishes']}회 값 범위", 0 < want <= 100)
        for ex in flat[key]:
            f = flat[key] if isinstance(flat[key], list) else None
            want = flat_recompute(0.6 if key == "character_event" else (0.7 if key == "weapon_event" else 0.8), ex["wishes"])
            check(f"{cid}: flat {key} {ex['wishes']}회 재계산 {want}%", ex["cumulative_pct"] == want,
                  f"doc={ex['cumulative_pct']} want={want}")
    check(f"{cid}: 소프트 천장은 공식 확률보다 이르게 오름(캐릭터 80회)",
          soft[char_key]["cumulative_examples"][1]["cumulative_pct"] > flat[char_key][1]["cumulative_pct"])

    # 무기·광추 flat base_pct 보정
    if second_key == "weapon_event":
        check(f"{cid}: 무기 flat/soft 기본 확률 0.7%", flat[second_key][0]["cumulative_pct"] == flat_recompute(0.7, 10)
              and soft[second_key]["base_pct"] == 0.7 and soft[second_key]["soft_start"] == 63)
    else:
        check(f"{cid}: 광추 flat/soft 기본 확률 0.8%", flat[second_key][0]["cumulative_pct"] == flat_recompute(0.8, 10)
              and soft[second_key]["base_pct"] == 0.8 and soft[second_key]["soft_start"] == 66)


# ------------------------------------------------------------------ 원신

def check_genshin(data: dict, faq: list) -> None:
    cid = "genshin-pity-calculator"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "genshin" and data["slug"] == "pity-calculator"
          and data["url"] == "/genshin/pity-calculator/" and data["anchor"] == "#tab-guide")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub = GI_HUB.read_text(encoding="utf-8")
    meta = data["data_meta"]
    check(f"{cid}: data_meta 천장·차감·앵커",
          meta["hard_pity"] == {"character_event": 90, "weapon_event": 80, "standard": 90, "four_star": 10}
          and meta["primogems_per_wish"] == 160 and meta["hub_anchor_id"] == "tab-guide"
          and meta["hub_has_pity_calculator"] is False and meta["patch_current"] == "7.3")
    check(f"{cid}: 허브 앵커 #tab-guide 실존", 'id="tab-guide"' in hub)
    tp = json.loads(TOOL_PAGES.read_text(encoding="utf-8"))
    tp_urls = {f"/{t['hub']}/{t['slug']}/" for t in tp["tools"] if t.get("status") == "published"}
    check(f"{cid}: 허브 기존 도구 경로 실존(published)",
          all(u in tp_urls for u in meta["existing_tool_urls"])
          and "/genshin/resin-calculator/" in tp_urls and "/genshin/elemental-reactions/" in tp_urls)
    check(f"{cid}: 허브 문구 '두 신규 기원은 천장 횟수를 공유하고, 무기 기원은 따로 셉니다.'",
          "두 신규 기원은 천장 횟수를 공유하고, 무기 기원은 따로 셉니다." in hub)
    check(f"{cid}: 허브 7.3 전반 아나스타샤·다니카", "아나스타샤 · 다니카" in hub)
    check(f"{cid}: 허브 7.3 후반 니콜·바르카 복각", "니콜 · 바르카 복각" in hub)

    facts = data["facts"]
    check_facts(cid, facts)
    # 공식 규칙
    check(f"{cid}: 캐릭터 5성 0.600% official:true",
          facts["character_event_5star_base_rate_pct"]["value"] == 0.6
          and facts["character_event_5star_base_rate_pct"]["official"] is True
          and any("genshin.hoyoverse.com/ko/news/public" in u for u in facts["character_event_5star_base_rate_pct"]["sources"]))
    check(f"{cid}: 캐릭터 5성 종합 1.600% official:true",
          facts["character_event_5star_consolidated_rate_pct"]["value"] == 1.6
          and facts["character_event_5star_consolidated_rate_pct"]["official"] is True)
    check(f"{cid}: 캐릭터 5성 90천장 official:true",
          facts["character_event_5star_hard_pity"]["value"] == 90
          and facts["character_event_5star_hard_pity"]["official"] is True)
    check(f"{cid}: 4성 5.100%/13.000%/10천장 official:true",
          facts["character_event_4star_base_rate_pct"]["value"] == 5.1
          and facts["character_event_4star_consolidated_rate_pct"]["value"] == 13.0
          and facts["character_event_4star_hard_pity"]["value"] == 10
          and all(facts[k]["official"] is True for k in
                  ("character_event_4star_base_rate_pct", "character_event_4star_consolidated_rate_pct",
                   "character_event_4star_hard_pity")))
    check(f"{cid}: 50:50 기본 50.000% official:true",
          facts["character_event_featured_base_pct"]["value"] == 50.0
          and facts["character_event_featured_base_pct"]["official"] is True
          and facts["character_event_guarantee_after_loss"]["value"] is True)
    cr = facts["capturing_radiance_base_rate_pct"]
    check(f"{cid}: 별빛 포착 기본 0.018% official:true · 공식 Q&A 125274 출처",
          cr["value"] == 0.018 and cr["official"] is True
          and any("genshin.hoyoverse.com/ko/news/detail/125274" in u for u in cr["sources"]))
    check(f"{cid}: 별빛 포착 종합 55.000% official:true",
          facts["capturing_radiance_featured_consolidated_pct"]["value"] == 55.0
          and facts["capturing_radiance_featured_consolidated_pct"]["official"] is True)
    check(f"{cid}: 별빛 포착 3회 연속 뒤 확정 official:true",
          facts["capturing_radiance_guaranteed_after_consecutive_losses"]["value"] == 3
          and facts["capturing_radiance_guaranteed_after_consecutive_losses"]["official"] is True)
    check(f"{cid}: 확률 UP 5성 종합 1.103% official:true",
          facts["character_event_featured_consolidated_rate_pct"]["value"] == 1.103
          and facts["character_event_featured_consolidated_rate_pct"]["official"] is True)
    check(f"{cid}: 10회 천장 4성 99.4% · 5성 0.6%",
          facts["pity_10_4star_99_4_5star_0_6_pct"]["value"] == {"four_star": 99.4, "five_star": 0.6}
          and facts["pity_10_4star_99_4_5star_0_6_pct"]["official"] is True)
    check(f"{cid}: 무기 0.700%/1.850%/80천장/75% official:true",
          facts["weapon_event_5star_base_rate_pct"]["value"] == 0.7
          and facts["weapon_event_5star_consolidated_rate_pct"]["value"] == 1.85
          and facts["weapon_event_5star_hard_pity"]["value"] == 80
          and facts["weapon_event_featured_pct"]["value"] == 75.0
          and all(facts[k]["official"] is True for k in
                  ("weapon_event_5star_base_rate_pct", "weapon_event_5star_consolidated_rate_pct",
                   "weapon_event_5star_hard_pity", "weapon_event_featured_pct")))
    check(f"{cid}: 신의 궤도 운명 포인트 최대 1pt official:true",
          facts["epitomized_path_max_fate_points"]["value"] == 1
          and facts["epitomized_path_max_fate_points"]["official"] is True)
    check(f"{cid}: 일반 기원 0.600%(0.300+0.300)/1.600%/90 official:true",
          facts["standard_5star_base_rate_pct"]["value"] == {"character": 0.3, "weapon": 0.3, "total": 0.6}
          and facts["standard_5star_consolidated_rate_pct"]["value"] == 1.6
          and facts["standard_5star_hard_pity"]["value"] == 90)
    check(f"{cid}: 천장 이월·종류별 독립 official:true",
          facts["character_event_pity_shared_with_banner2"]["official"] is True
          and facts["pity_independent_per_type"]["official"] is True)

    # 비공식(공식:false) 엄격 구분
    for k in ("wish_cost_primogems", "expected_wishes_per_5star", "expected_wishes_per_featured_5star",
              "soft_pity_character_start", "soft_pity_weapon_start"):
        check(f"{cid}: {k} official:false", facts[k]["official"] is False and bool(facts[k].get("basis")))
    check(f"{cid}: 소프트 천장 캐릭터 74회·무기 63회", facts["soft_pity_character_start"]["value"] == 74
          and facts["soft_pity_weapon_start"]["value"] == 63)
    check(f"{cid}: 원석 160 official:false", facts["wish_cost_primogems"]["value"] == 160)
    check(f"{cid}: 예상 평균 62.5/90.7(공식 종합 확률 역수)",
          facts["expected_wishes_per_5star"]["value"] == 62.5
          and facts["expected_wishes_per_featured_5star"]["value"] == 90.7)

    check_probability_models(cid, data, "character_event", "weapon_event")

    # 계산 예시 재계산
    rules = data["rules"]
    exs = rules["examples"]
    check(f"{cid}: 계산 예시 8건", len(exs) == 8)
    for ex in exs:
        hard = {"character_event": 90, "weapon_event": 80, "standard": 90}[ex["wish_type"]]
        remaining = max(0, hard - ex["pity"])
        max_w = remaining if (ex["wish_type"] == "standard" or ex["guaranteed"]) else remaining + hard
        max_p = max_w * 160
        afford = ex["primogems_owned"] // 160
        short_w = max(0, max_w - afford)
        ok = (ex["remaining_to_5star"] == remaining and ex["max_wishes_featured"] == max_w
              and ex["max_primogems_featured"] == max_p and ex["affordable_wishes"] == afford
              and ex["shortfall_wishes"] == short_w and ex["shortfall_primogems"] == short_w * 160)
        check(f"{cid}: 예시 '{ex['scenario']}' 재계산", ok, json.dumps(ex, ensure_ascii=False)[:220])
    check(f"{cid}: 천장 0 비확정 최악 180회·28,800원석",
          exs[0]["max_wishes_featured"] == 180 and exs[0]["max_primogems_featured"] == 28800)
    check(f"{cid}: 천장 62 비확정 → 5성 28회·4,480 · 픽업 118회·18,880 · 부족 90회·14,400",
          exs[1]["remaining_to_5star"] == 28 and exs[1]["max_wishes_featured"] == 118
          and exs[1]["max_primogems_featured"] == 18880 and exs[1]["shortfall_wishes"] == 90
          and exs[1]["shortfall_primogems"] == 14400)
    check(f"{cid}: 천장 62 확정 → 28회·4,480",
          exs[2]["max_wishes_featured"] == 28 and exs[2]["max_primogems_featured"] == 4480 and exs[2]["shortfall_wishes"] == 0)
    check(f"{cid}: 무기 천장 60 비확정 → 5성 20회·최악 픽업 100회·16,000원석",
          exs[5]["remaining_to_5star"] == 20 and exs[5]["max_wishes_featured"] == 100
          and exs[5]["max_primogems_featured"] == 16000)
    check(f"{cid}: 무기 천장 0 비확정 최악 160회·25,600원석",
          exs[6]["remaining_to_5star"] == 80 and exs[6]["max_wishes_featured"] == 160
          and exs[6]["max_primogems_featured"] == 25600)
    check(f"{cid}: 4성 10회 천장 규칙 문구", "10" in rules["four_star_rule"] and "99.400%" in rules["four_star_rule"])
    check(f"{cid}: 별빛 포착이 최악 횟수를 줄이지 않는다는 문구",
          "줄이지" in rules["capturing_radiance_note"] and "0.018%" in rules["capturing_radiance_note"])

    check(f"{cid}: 로컬 저장 키 초안 nexa:genshin:pity:v1",
          data["local_storage_plan"]["key"] == "nexa:genshin:pity:v1")
    check(f"{cid}: FAQ 문항 수 필드", data["faq_count"] == len(faq) == 7)
    check_faq(cid, faq, 7, ["90회", "0.600%", "1.600%", "별빛 포착", "55.000%", "180회", "28,800"])
    check(f"{cid}: FAQ 에 '별빛 포착' 공식 명칭 사용", any("별빛 포착" in q["q"] for q in faq))
    check(f"{cid}: FAQ 에 소프트 천장 74회 official:false 문항",
          any(q.get("official") is False and "74회" in q["q"] and "소프트 천장" in q["q"] for q in faq))


# ------------------------------------------------------------------ 스타레일

def check_starrail(data: dict, faq: list) -> None:
    cid = "starrail-warp-calculator"
    check(f"{cid}: id/hub/slug/url/anchor",
          data["id"] == cid and data["hub"] == "starrail" and data["slug"] == "warp-calculator"
          and data["url"] == "/starrail/warp-calculator/" and data["anchor"] == "#tab-guide")
    check(f"{cid}: checked_at 2026-12-24", data.get("checked_at") == CHECKED)

    hub = SR_HUB.read_text(encoding="utf-8")
    meta = data["data_meta"]
    check(f"{cid}: data_meta 천장·앵커",
          meta["hard_pity"] == {"character_event": 90, "light_cone_event": 80, "standard": 90, "departure": 50, "four_star": 10}
          and meta["stellar_jade_per_warp"] == 160 and meta["hub_anchor_id"] == "tab-guide"
          and meta["hub_has_warp_calculator"] is False and meta["patch_current"] == "4.8")
    check(f"{cid}: 허브 앵커 #tab-guide 실존", 'id="tab-guide"' in hub)
    check(f"{cid}: 허브 문구 '4.8 개막 · 엘렌 · 아스트라 야오'", "4.8 개막 · 엘렌 · 아스트라 야오" in hub)
    check(f"{cid}: 허브 4.8 업데이트 12/23", "4.8 업데이트" in hub and "12/23" in hub)
    tp = json.loads(TOOL_PAGES.read_text(encoding="utf-8"))
    tp_urls = {f"/{t['hub']}/{t['slug']}/" for t in tp["tools"] if t.get("status") == "published"}
    check(f"{cid}: 허브 기존 도구 /starrail/trailblaze-power-calculator/ published",
          "/starrail/trailblaze-power-calculator/" in tp_urls
          and all(u in tp_urls for u in meta["existing_tool_urls"]))

    facts = data["facts"]
    check_facts(cid, facts)
    check(f"{cid}: 캐릭터 5성 0.600%·종합 1.600%·90천장 official:true",
          facts["character_event_5star_base_rate_pct"]["value"] == 0.6
          and facts["character_event_5star_consolidated_rate_pct"]["value"] == 1.6
          and facts["character_event_5star_hard_pity"]["value"] == 90
          and all(facts[k]["official"] is True for k in
                  ("character_event_5star_base_rate_pct", "character_event_5star_consolidated_rate_pct",
                   "character_event_5star_hard_pity"))
          and any("hsr.hoyoverse.com/ko-kr/news/public" in u for u in facts["character_event_5star_base_rate_pct"]["sources"]))
    check(f"{cid}: 캐릭터 4성 5.100%/13.000%/10천장 official:true",
          facts["character_event_4star_base_rate_pct"]["value"] == 5.1
          and facts["character_event_4star_consolidated_rate_pct"]["value"] == 13.0
          and facts["character_event_4star_hard_pity"]["value"] == 10
          and all(facts[k]["official"] is True for k in
                  ("character_event_4star_base_rate_pct", "character_event_4star_consolidated_rate_pct",
                   "character_event_4star_hard_pity")))
    check(f"{cid}: 캐릭터 50%·확정·픽업 종합 1.113% official:true",
          facts["character_event_featured_pct"]["value"] == 50.0
          and facts["character_event_guarantee_after_loss"]["value"] is True
          and facts["character_event_featured_consolidated_rate_pct"]["value"] == 1.113
          and all(facts[k]["official"] is True for k in
                  ("character_event_featured_pct", "character_event_guarantee_after_loss",
                   "character_event_featured_consolidated_rate_pct")))
    check(f"{cid}: 광추 0.800%·1.870%·80천장 official:true",
          facts["light_cone_event_5star_base_rate_pct"]["value"] == 0.8
          and facts["light_cone_event_5star_consolidated_rate_pct"]["value"] == 1.87
          and facts["light_cone_event_5star_hard_pity"]["value"] == 80
          and all(facts[k]["official"] is True for k in
                  ("light_cone_event_5star_base_rate_pct", "light_cone_event_5star_consolidated_rate_pct",
                   "light_cone_event_5star_hard_pity")))
    check(f"{cid}: 광추 4성 6.600%/14.800%/10천장 official:true",
          facts["light_cone_event_4star_base_rate_pct"]["value"] == 6.6
          and facts["light_cone_event_4star_consolidated_rate_pct"]["value"] == 14.8
          and facts["light_cone_event_4star_hard_pity"]["value"] == 10
          and all(facts[k]["official"] is True for k in
                  ("light_cone_event_4star_base_rate_pct", "light_cone_event_4star_consolidated_rate_pct",
                   "light_cone_event_4star_hard_pity")))
    check(f"{cid}: 광추 75%·확정·픽업 종합 1.534% official:true",
          facts["light_cone_event_featured_pct"]["value"] == 75.0
          and facts["light_cone_event_guarantee_after_loss"]["value"] is True
          and facts["light_cone_event_featured_consolidated_rate_pct"]["value"] == 1.534
          and all(facts[k]["official"] is True for k in
                  ("light_cone_event_featured_pct", "light_cone_event_guarantee_after_loss",
                   "light_cone_event_featured_consolidated_rate_pct")))
    check(f"{cid}: 동종 워프 이월·종류별 독립 official:true",
          facts["pity_carry_over_within_same_type"]["official"] is True
          and facts["pity_independent_between_types"]["official"] is True)
    check(f"{cid}: 뭇별의 워프 0.600%(0.300+0.300)/90 official:true",
          facts["standard_5star_base_rate_pct"]["value"] == {"character": 0.3, "light_cone": 0.3, "total": 0.6}
          and facts["standard_5star_hard_pity"]["value"] == 90)
    check(f"{cid}: 초행길 2.080%/50 official:true",
          facts["departure_warp_5star_consolidated_rate_pct"]["value"] == 2.08
          and facts["departure_warp_hard_pity"]["value"] == 50)
    check(f"{cid}: 콜라보 워프 독립 카운터 official:true",
          facts["collaboration_warp_separate_counter"]["official"] is True)
    check(f"{cid}: 4.8 별빛 인연의 초대 규칙 official:true",
          facts["character_event_488_user_selected_pool_note"]["official"] is True)

    for k in ("no_capturing_radiance_equivalent", "stellar_jade_per_warp",
              "expected_warps_per_5star_character", "expected_warps_per_featured_character",
              "expected_warps_per_5star_light_cone", "expected_warps_per_featured_light_cone",
              "soft_pity_character_start", "soft_pity_light_cone_start"):
        check(f"{cid}: {k} official:false", facts[k]["official"] is False and bool(facts[k].get("basis")))
    check(f"{cid}: 소프트 천장 캐릭터 74회·광추 66회", facts["soft_pity_character_start"]["value"] == 74
          and facts["soft_pity_light_cone_start"]["value"] == 66)
    check(f"{cid}: 성옥 160 official:false", facts["stellar_jade_per_warp"]["value"] == 160)
    check(f"{cid}: 예상 평균 62.5·89.9·53.5·65.2",
          facts["expected_warps_per_5star_character"]["value"] == 62.5
          and facts["expected_warps_per_featured_character"]["value"] == 89.9
          and facts["expected_warps_per_5star_light_cone"]["value"] == 53.5
          and facts["expected_warps_per_featured_light_cone"]["value"] == 65.2)

    check_probability_models(cid, data, "character_event", "light_cone_event")

    rules = data["rules"]
    exs = rules["examples"]
    check(f"{cid}: 계산 예시 8건", len(exs) == 8)
    for ex in exs:
        hard = {"character_event": 90, "light_cone_event": 80, "standard": 90}[ex["warp_type"]]
        remaining = max(0, hard - ex["pity"])
        max_w = remaining if (ex["warp_type"] == "standard" or ex["guaranteed"]) else remaining + hard
        max_j = max_w * 160
        afford = ex["stellar_jade_owned"] // 160
        short_w = max(0, max_w - afford)
        ok = (ex["remaining_to_5star"] == remaining and ex["max_warps_featured"] == max_w
              and ex["max_stellar_jade_featured"] == max_j and ex["affordable_warps"] == afford
              and ex["shortfall_warps"] == short_w and ex["shortfall_stellar_jade"] == short_w * 160)
        check(f"{cid}: 예시 '{ex['scenario']}' 재계산", ok, json.dumps(ex, ensure_ascii=False)[:220])
    check(f"{cid}: 캐릭터 천장 0 비확정 최악 180회·28,800성옥",
          exs[0]["max_warps_featured"] == 180 and exs[0]["max_stellar_jade_featured"] == 28800)
    check(f"{cid}: 캐릭터 천장 55 확정 35회·5,600 / 비확정 125회·20,000·부족 90회·14,400",
          exs[1]["max_warps_featured"] == 35 and exs[1]["max_stellar_jade_featured"] == 5600
          and exs[2]["max_warps_featured"] == 125 and exs[2]["max_stellar_jade_featured"] == 20000
          and exs[2]["shortfall_warps"] == 90 and exs[2]["shortfall_stellar_jade"] == 14400)
    check(f"{cid}: 광추 천장 0 비확정 최악 160회·25,600성옥",
          exs[4]["remaining_to_5star"] == 80 and exs[4]["max_warps_featured"] == 160
          and exs[4]["max_stellar_jade_featured"] == 25600)
    check(f"{cid}: 광추 천장 50 비확정 110회·17,600·부족 70회·11,200",
          exs[6]["remaining_to_5star"] == 30 and exs[6]["max_warps_featured"] == 110
          and exs[6]["max_stellar_jade_featured"] == 17600 and exs[6]["shortfall_warps"] == 70
          and exs[6]["shortfall_stellar_jade"] == 11200)
    check(f"{cid}: 4성 10회 천장 규칙 문구(캐릭터 99.400%·광추 99.200%)",
          "99.400%" in rules["four_star_rule"] and "99.200%" in rules["four_star_rule"])

    check(f"{cid}: 로컬 저장 키 초안 nexa:starrail:warp:v1",
          data["local_storage_plan"]["key"] == "nexa:starrail:warp:v1")
    check(f"{cid}: FAQ 문항 수 필드", data["faq_count"] == len(faq) == 8)
    check_faq(cid, faq, 8, ["90회", "0.600%", "0.800%", "1.870%", "75%", "180회", "160회", "25,600"])
    check(f"{cid}: FAQ 답변에 광추 80회 문장", any("80회" in q["a"] for q in faq))
    check(f"{cid}: FAQ 에 소프트 천장 official:false 문항",
          any(q.get("official") is False and "소프트 천장" in q["q"] for q in faq))


# ------------------------------------------------------------------ 작업 1 코드

def check_code_sync(rec: dict) -> None:
    check("code-sync: 공식 코드 STARRAILZZZERO · 099-A 오타 기록 STARRAILZZERO",
          rec["name"] == "STARRAILZZZERO" and rec["typo_in_099a"] == "STARRAILZZERO"
          and rec["name"] != rec["typo_in_099a"])
    check("code-sync: 공식 출처 HoYoLAB 47913275 · 공식 교환 링크",
          "https://www.hoyolab.com/article/47913275" in rec["official_sources"]
          and "https://hsr.hoyoverse.com/gift?code=STARRAILZZZERO" in rec["official_sources"])
    check("code-sync: 추적기 대조 3곳 이상", len(rec["tracker_cross_check"]) >= 3
          and all(is_https(u) for u in rec["tracker_cross_check"]))
    check("code-sync: 보상 문구에 여행 가이드 ×3·복슬복슬호 다기능 응원봉 ×2",
          "여행 가이드 ×3" in rec["reward"] and "복슬복슬호" in rec["reward"] and "×2" in rec["reward"])

    shared_text = SHARED.read_text(encoding="utf-8")
    m = re.search(r"var ACTIVE = \[(.*?)\n  \];", shared_text, re.S)
    active = [json.loads(l.strip().rstrip(",")) for l in m.group(1).strip().split("\n") if l.strip()]
    recs = [c for c in active if c["code"] == "STARRAILZZZERO"]
    check("shared-data: STARRAILZZZERO 활성 1건", len(recs) == 1)
    if recs:
        c = recs[0]
        check("shared-data: s=official · ends 비움 · src HoYoLAB 47913275",
              c.get("s") == "official" and c.get("ends") == ""
              and c.get("src") == "https://www.hoyolab.com/article/47913275")
        check("shared-data: g=starrail · 보상·note 형식(12-24 확인·추적기·콜라보)",
              c.get("g") == "starrail" and c.get("label") == "스타레일"
              and "여행 가이드 ×3" in c.get("reward", "")
              and "12-24 확인" in c.get("note", "") and "추적기" in c.get("note", "")
              and "콜라보" in c.get("note", ""))
    check("shared-data: 오타 코드 STARRAILZZERO(Z 2개) 없음",
          all(c["code"] != "STARRAILZZERO" for c in active))

    sr_hub = SR_HUB.read_text(encoding="utf-8")
    sr_active = sr_hub.split("var CODES_ACTIVE = [")[1].split("];")[0]
    check("starrail 허브: CODES_ACTIVE 에 STARRAILZZZERO", "STARRAILZZZERO" in sr_active)
    check("starrail 허브: 코드 탭 2026-12-24 확인 표기", "2026-12-24 확인 · 계정당 1회" in sr_hub)
    check("starrail 허브: 오타 코드 STARRAILZZERO 없음", "STARRAILZZERO" not in sr_hub)

    codes_html = CODES_HTML.read_text(encoding="utf-8")
    noscript = codes_html.split("<noscript>")[1].split("</noscript>")[0]
    check("codes 페이지: noscript ↑ STARRAILZZZERO · 2026-12-24 재점검", "STARRAILZZZERO" in noscript
          and "2026-12-24 재점검 기준" in noscript)
    check("codes 페이지: JSON-LD FAQ 에 STARRAILZZZERO · 2026-12-24",
          "STARRAILZZZERO" in codes_html and "2026-12-24 재점검 기준" in codes_html)
    check("codes 페이지: 오타 코드 STARRAILZZERO 없음", "STARRAILZZERO" not in codes_html)

    for f in rec["files_synced"]:
        p = ROOT / f
        check(f"code-sync: 동기화 파일 {f} 존재·STARRAILZZZERO 포함",
              p.exists() and "STARRAILZZZERO" in p.read_text(encoding="utf-8"))

    arc = ARC_HUB.read_text(encoding="utf-8")
    check("arc-raiders: decoding=\"async\" 4곳 추가", arc.count('decoding="async"') == 4,
          f"plain={arc.count('decoding=\"async\"')}")
    for cls in ("part-icon", "weapon-icon", "map-img", "arc-icon"):
        check(f"arc-raiders: {cls} <img> 에 decoding=\"async\"",
              bool(re.search(r'<img class="' + re.escape(cls) + r'[^"]*"[^\n]*?decoding="async"', arc)))
    check("arc-raiders: #arc-data JSON 블록 유지",
          '<script id="arc-data"' in arc or "id=\"arc-data\"" in arc)
    check("doc: 099-A STARRAILZZERO 오타 정정 명시",
          "STARRAILZZZERO" in DOC.read_text(encoding="utf-8")
          and "오타" in DOC.read_text(encoding="utf-8"))


def main() -> int:
    decls = load_data("tool-pages-declarations")
    gi = load_data("genshin-pity-calculator")
    sr = load_data("starrail-warp-calculator")
    code = load_data("code-sync")
    gi_faq = load_faq("genshin-pity-calculator")
    sr_faq = load_faq("starrail-warp-calculator")

    doc_text = DOC.read_text(encoding="utf-8")
    check("doc: 마커 101A-DATA 4종 · 101A-FAQ 2종", doc_text.count("<!-- 101A-DATA:") == 4
          and doc_text.count("<!-- 101A-FAQ:") == 2)

    tp = json.loads(TOOL_PAGES.read_text(encoding="utf-8"))
    existing_ids = {t["id"] for t in tp["tools"]}
    existing_slugs = {t["slug"] for t in tp["tools"]}

    check("선언: 초안 2건", isinstance(decls, list) and len(decls) == 2)
    by_id = {d["id"]: d for d in decls}
    gi_hub = GI_HUB.read_text(encoding="utf-8")
    sr_hub = SR_HUB.read_text(encoding="utf-8")
    check_declaration("genshin-pity-calculator", by_id["genshin-pity-calculator"], gi, gi_hub, existing_ids, existing_slugs)
    check_declaration("starrail-warp-calculator", by_id["starrail-warp-calculator"], sr, sr_hub, existing_ids, existing_slugs)

    check_genshin(gi, gi_faq)
    check_starrail(sr, sr_faq)
    check_code_sync(code)

    print(f"[101-A SEO data] {passed} passed · {failed} failed")
    if failed:
        print("[101-A SEO data] 일부 검사 실패")
        return 1
    print("[101-A SEO data] 모두 통과 — 원신 기원·스타레일 워프 천장 계산기 초안(공식/추정 구분)과 STARRAILZZZERO 동기화가 정합합니다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
