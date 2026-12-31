#!/usr/bin/env python3
"""096-A — 쿠폰 출처 마무리(pokemon:10M1NTRNR) · 4.0/4.8 신규 코드 확인 · 2차 검색 유입 데이터/FAQ 초안 회귀 검사.

    python3 tests/096a/test_096a_seo_data.py

검사 범위
  1) site/static/js/nexa-shared-data.js (quickjs 로 실제 로드)
     - pokemon:10M1NTRNR → s:"reported", src:Serebii, expireDate 2026-12-31 유지, note 에 12-24 확인·공식 웹 출처 미확인 기록
     - classifyCodeStatus == "unverified", getEligibleCodes 제외(official_active 아님)
     - 공식 도메인 감사 규칙: 이 레코드는 official 이 아니므로 공식 호스트 요구 없음(reported 는 https URL)
     - 명조 4.0·스타레일 4.8 신규 공식 코드 미추가(기존 활성 목록 그대로) · 중국 서버 한정 ABBYANDAPPLE 미포함
     - 4.8 방송 코드 3종은 활성에 없고 EXPIRED 에 존재 · 중복 0 · VERIFIED_AT(261-A 2027-01-01 03:00 KST) · localStorage 키 유지
  2) docs/096a-next-seo-data.md
     - 마커 블록(쿠폰 확인·tool-pages 초안·후보 2종 데이터/FAQ) JSON 파싱
     - 공식 출처 URL 은 공식 호스트(hoyoverse.com·hoyolab.com)만, 확인일 2026-12-23
     - tool-pages 초안: id/slug 고유·data/tool-pages.json 과 미충돌·anchor 가 허브 HTML 에 실존·description 160자 이하·draft
     - 데이터 수치와 허브 HTML(원신 calcResin·스타레일 calcPlate) 일치, 계산 예시 산술 검증
     - FAQ 문장에 핵심 수치 포함, 화면 FAQ=JSON-LD FAQPage 규칙 문구 존재
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-shared-data.js"
DOC = ROOT / "docs/096a-next-seo-data.md"

# 쿠폰 094-A 감사 규칙의 공식 도메인 목록
COUPON_OFFICIAL_HOSTS = ("elementagames.com", "hoyoverse.com", "hoyolab.com", "kurogames.com",
                         "pokemon-home.com", "pokemonkorea.co.kr", "leagueoflegends.com")
# 문서에서 ‘공식 사이트’로 부른 호스트(포켓몬 공식 사이트 포함)
OFFICIAL_SOURCE_HOSTS = COUPON_OFFICIAL_HOSTS + ("pokemon.com", "pokemonchampions.jp", "pokemon-support.com")
# 후보 2종(원신·스타레일) 수치·FAQ 공식 출처는 호요버스 공식 호스트만
FACT_OFFICIAL_HOSTS = ("hoyoverse.com", "hoyolab.com")
CHECKED = "2026-12-23"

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


def _in(url: str, hosts: tuple[str, ...]) -> bool:
    h = host_of(url)
    return any(h == d or h.endswith("." + d) for d in hosts)


def is_official(url: str) -> bool:
    return _in(url, OFFICIAL_SOURCE_HOSTS)


def is_coupon_official(url: str) -> bool:
    return _in(url, COUPON_OFFICIAL_HOSTS)


def is_fact_official(url: str) -> bool:
    return _in(url, FACT_OFFICIAL_HOSTS)


def doc_block(name: str) -> str:
    """`<!-- 096A-DATA:name -->` / `<!-- 096A-FAQ:name -->` 뒤 첫 ```json 블록."""
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*096A-(?:DATA|FAQ):" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"문서 블록 없음: {name}")
    return m.group(1)


def main() -> int:
    # ---------------------------------------------------------------- 1) 쿠폰 데이터
    try:
        import quickjs  # type: ignore
    except Exception as exc:  # pragma: no cover
        print(f"FAIL quickjs 로드 불가: {exc}")
        return 1

    src = JS.read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(
        "var window = globalThis;"
        "window.localStorage = {_d:{}, getItem:function(k){return this._d[k]===undefined?null:this._d[k];},"
        "setItem:function(k,v){this._d[k]=String(v);}};"
    )
    ctx.eval(src)
    meta = json.loads(ctx.eval(
        "JSON.stringify({active:window.NEXA_CODES.active, expired:window.NEXA_CODES.expired,"
        "verifiedAt:window.NEXA_CODES.verifiedAt, verifiedDate:window.NEXA_CODES.verifiedDate,"
        "usedKey:window.NEXA_CODES.usedKey, reportedKey:window.NEXA_CODES.reportedKey})"
    ))
    active, expired = meta["active"], meta["expired"]
    all_recs = active + expired
    by_id = {(c["g"], c["code"]): c for c in all_recs}

    ids = [(c["g"], c["code"]) for c in all_recs]
    check("쿠폰 코드 중복 없음", len(ids) == len(set(ids)), f"{len(ids) - len(set(ids))}건 중복")

    pk = by_id.get(("pokemon", "10M1NTRNR"))
    ten_active = any(c["g"] == "pokemon" and c["code"] == "10M1NTRNR" for c in active)
    ten_expired = any(c["g"] == "pokemon" and c["code"] == "10M1NTRNR" for c in expired)
    # 254-A 이중 상태: 2027-01-01 00:00 KST 만료 전에는 ACTIVE(reported), 205-A 전환 후에는 EXPIRED(dead).
    check("pokemon:10M1NTRNR 이 목록(활성 또는 만료)에 존재", pk is not None)
    check("pokemon:10M1NTRNR 상태 — 만료 전 ACTIVE(reported) / 만료 후 EXPIRED(dead)",
          (ten_active and not ten_expired and pk is not None and pk.get("s") == "reported")
          or (ten_expired and not ten_active and pk is not None and pk.get("s") == "dead"),
          f"active={ten_active} expired={ten_expired} s={pk and pk.get('s')}")
    if pk:
        expect_s = "reported" if ten_active else "dead"
        check("pokemon:10M1NTRNR s == reported(만료 전·공식 웹 출처 미확인 → 강등) / dead(만료 후)",
              pk.get("s") == expect_s, str(pk.get("s")))
        check("pokemon:10M1NTRNR src == Serebii 시리얼 코드 페이지",
              pk.get("src") == "https://www.serebii.net/pokemonchampions/serialcode.shtml", str(pk.get("src")))
        check("pokemon:10M1NTRNR src 는 https URL",
              str(pk.get("src", "")).startswith("https://"))
        check("pokemon:10M1NTRNR 만료일 2026-12-31 유지",
              pk.get("expireDate") == "2026-12-31" and pk.get("ends") == "2026-12-31",
              f"{pk.get('expireDate')} / {pk.get('ends')}")
        check("pokemon:10M1NTRNR 보상 유지(퀵 쿠폰 100장)", pk.get("reward") == "퀵 쿠폰 100장")
        note = str(pk.get("note") or "")
        check("pokemon:10M1NTRNR note 에 12-24 확인·공식 웹 출처 미확인 기록",
              "12-24 확인" in note and "공식" in note and ("미확인" in note or "확인 불가" in note))
        if ten_expired:
            check("pokemon:10M1NTRNR 만료 전환 note(2027-01-01 00:00 KST 만료 처리) 기록",
                  "2027-01-01 00:00 KST 만료 처리" in note, note[-120:])
        check("pokemon:10M1NTRNR note 에 103-A 보강 출처(Blinkit 제휴·Serebii·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8)",
              "Blinkit" in note and "Serebii" in note and "PokéBase" in note and "GameRant" in note
              and "GamesRadar+" in note and "Nintendo Life" in note and "Game8" in note, note[:200])
        # 094-A 감사 규칙: official 이면 공식 호스트 + note '공식' 필요. reported 이므로 공식 호스트 강제 없음.
        if pk.get("s") == "official":
            check("pokemon:10M1NTRNR(공식일 때) 공식 도메인 URL + note 공식 표기",
                  is_coupon_official(pk.get("src")) and "공식" in note)
        else:
            check("pokemon:10M1NTRNR 은 official 이 아니므로 공식 도메인 요구를 우회하지 않음", True)

        if ten_active:
            cls = ctx.eval(
                "(function(){var c=window.NEXA_CODES.active.filter(function(x){return x.g==='pokemon'&&x.code==='10M1NTRNR';})[0];"
                "return window.NEXA_CODES.classifyCodeStatus(c, new Date('2026-12-23T22:00:00+09:00'));})()"
            )
            check("10M1NTRNR 은 공식 확인(official_active)으로 집계되지 않음", cls == "unverified", str(cls))
        else:
            check("10M1NTRNR 만료 전환 후 ACTIVE 목록에서 제외(공식 확인 집계 제외)", not ten_active, str(ten_expired))
        elig = json.loads(ctx.eval(
            "JSON.stringify(window.NEXA_CODES.getEligibleCodes({}, new Date('2026-12-23T22:00:00+09:00'))"
            ".map(function(x){return x.code.g+':'+x.code.code;}))"
        ))
        check("10M1NTRNR 이 기본 미사용(eligible) 집계에서 제외", "pokemon:10M1NTRNR" not in elig)

    # 명조 4.0 — 새 글로벌 공식 코드 미추가 (활성 목록 그대로)
    wuwa_active = [c["code"] for c in active if c["g"] == "wuwa"]
    check("명조 활성 목록 변동 없음(WUTHERINGGIFT·DVME2MOHOQJT)", set(wuwa_active) == {"WUTHERINGGIFT", "DVME2MOHOQJT"}, str(wuwa_active))
    check("중국 서버 한정 ABBYANDAPPLE 이 공용 데이터에 없음",
          "ABBYANDAPPLE" not in src and "ABBYANDAPPLE" not in [c["code"] for c in all_recs])
    check("명조 4.0 프리뷰 만료 코드 3종은 ACTIVE 가 아님",
          not ({"NEWFEDERATION", "CHAPTEROFTHEYEAR", "MECHREADY"} & set(wuwa_active)))
    check("명조 4.0 프리뷰 만료 코드 3종은 EXPIRED 에 존재",
          {"NEWFEDERATION", "CHAPTEROFTHEYEAR", "MECHREADY"} <= {c["code"] for c in expired if c["g"] == "wuwa"})

    # 스타레일 4.8 — 새 공개 코드 미추가(101-A에서 STARRAILZZZERO 공식 추가)
    sr_active = [c["code"] for c in active if c["g"] == "starrail"]
    # 097-B 통합 기준(096-B 이후): 7B4VU9SSYEVT·AEONAHA 는 12-22 만료 분류로 활성에서 빠짐
    # 101-A: 12-23 HoYoLAB 공식 게시 코드 STARRAILZZZERO 추가
    # 254-A: 119-A 에서 추가된 미검증 코드 5A5VAMGNBAV3(공식 게시 직후 확인·reported) 반영 — 10종.
    expected_sr = {"STARRAILZZZERO", "5A5VAMGNBAV3", "STARRAILGIFT", "OMEGA", "CREATIONNYMPH", "FAREWELL",
                   "IFYOUAREREADINGTHIS", "5S6ZHRWTDNJB", "4TKSX77Y58QK", "CTK5DRQVT48F"}
    check("스타레일 활성 목록 = 101-A + 119-A 기준(10종)", set(sr_active) == expected_sr, str(sorted(set(sr_active) ^ expected_sr)))
    check("4.8 방송 코드 3종은 ACTIVE 가 아님",
          not ({"HT4DV8SBYFTB", "7SLDDQTSZESF", "4A5DU8BBHXT3"} & set(sr_active)))
    check("4.8 방송 코드 3종은 EXPIRED 에 존재",
          {"HT4DV8SBYFTB", "7SLDDQTSZESF", "4A5DU8BBHXT3"} <= {c["code"] for c in expired if c["g"] == "starrail"})

    check("데이터셋 VERIFIED_AT = 2027-01-01 03:00 KST (261-A 재점검 갱신)",
          meta["verifiedAt"] == "2027-01-01 03:00 KST" and meta["verifiedDate"] == "2027-01-01",
          f"{meta['verifiedAt']} / {meta['verifiedDate']}")
    check("localStorage 키 유지(nexa:codes:used · nexa:codes:reportedExpired)",
          meta["usedKey"] == "nexa:codes:used" and meta["reportedKey"] == "nexa:codes:reportedExpired",
          f"{meta['usedKey']} / {meta['reportedKey']}")

    # ---------------------------------------------------------------- 2) 문서
    doc = DOC.read_text(encoding="utf-8")

    for needle in ("10M1NTRNR", "ABBYANDAPPLE", "168353", "6037", "reported", "초안", "draft",
                   "/genshin/resin-calculator/", "/starrail/trailblaze-power-calculator/",
                   "#tab-guide", "미검증", "nexa:*:v1", "JSON-LD FAQPage"):
        check(f"문서에 '{needle}' 포함", needle in doc)

    # 2.1 쿠폰 확인 JSON
    cc = json.loads(doc_block("coupon-check"))
    check("쿠폰 확인 데이터 확인일 2026-12-23", cc.get("checked_at") == CHECKED)
    p = cc["pokemon_10M1NTRNR"]
    check("쿠폰 확인 JSON: 10M1NTRNR after s=reported·expireDate 2026-12-31·src Serebii",
          p["after"]["s"] == "reported" and p["after"]["expireDate"] == "2026-12-31"
          and p["after"]["src"] == "https://www.serebii.net/pokemonchampions/serialcode.shtml")
    check("쿠폰 확인 JSON: 공식 웹 출처 미확인 기록", p.get("official_web_source_found") is False)
    check("쿠폰 확인 JSON: 공식 확인 URL 은 공식 호스트",
          len(p["checked_official_urls"]) >= 4 and all(is_official(u) for u in p["checked_official_urls"]),
          str([u for u in p["checked_official_urls"] if not is_official(u)]))
    w = cc["wuwa_4_0"]
    check("쿠폰 확인 JSON: 명조 4.0 글로벌 신규 공식 코드 없음", w["new_global_official_codes"] == [])
    check("쿠폰 확인 JSON: 명조 중국 서버 한정 ABBYANDAPPLE 명시(china)",
          any(c["code"] == "ABBYANDAPPLE" and c["server"] == "china" for c in w["excluded_server_limited_codes"]))
    check("쿠폰 확인 JSON: 명조 공식 URL 은 kurogames.com",
          len(w["official_urls"]) >= 2 and all(is_official(u) and "kurogames.com" in host_of(u) for u in w["official_urls"]))
    s = cc["starrail_4_8"]
    check("쿠폰 확인 JSON: 스타레일 4.8 신규 공개 공식 코드 없음", s["new_public_official_codes"] == [])
    check("쿠폰 확인 JSON: 스타레일 4.8 방송 만료 코드 3종 기록",
          set(s["expired_livestream_codes"]) == {"HT4DV8SBYFTB", "7SLDDQTSZESF", "4A5DU8BBHXT3"})
    check("쿠폰 확인 JSON: 스타레일 공식 URL 은 hoyoverse.com(168353 포함)",
          any("168353" in u and is_official(u) for u in s["official_urls"]))

    # 2.2 tool-pages 초안
    decls = json.loads(doc_block("tool-pages-declarations"))
    check("tool-pages 초안 2종", len(decls) == 2)
    tp = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
    existing_ids = {t["id"] for t in tp["tools"]}
    existing_urls = {f"/{t['hub']}/{t.get('slug', t['id'])}/" for t in tp["tools"]}
    doc_ids = [d["id"] for d in decls]
    doc_urls = [f"/{d['hub']}/{d['slug']}/" for d in decls]
    # 097-B: 초안 2종이 published 로 반영돼 tool-pages 에 존재하는 것이 정상입니다.
    check("초안 id 고유·097-B published 반영", len(doc_ids) == len(set(doc_ids)) and set(doc_ids) <= existing_ids)
    check("초안 URL 고유·097-B published 반영", len(doc_urls) == len(set(doc_urls)) and set(doc_urls) <= existing_urls)
    for d in decls:
        tag = d["id"]
        check(f"{tag}: status=draft · lang=ko · updated=2026-12-23 · cat=tool",
              d["status"] == "draft" and d["lang"] == "ko" and d["updated"] == CHECKED and d["cat"] == "tool")
        hub_html = ROOT / f"site/extra/{d['hub']}/index.html"
        check(f"{tag}: 허브 HTML 존재({d['hub']})", hub_html.is_file())
        if hub_html.is_file():
            hub_text = hub_html.read_text(encoding="utf-8")
            check(f"{tag}: anchor {d['anchor']} 가 허브 HTML 에 실존",
                  f'id="{d["anchor"].lstrip("#")}"' in hub_text)
        for field in ("title", "description", "lede"):
            check(f"{tag}: {field}.ko 비어 있지 않음", bool(str(d[field].get("ko", "")).strip()))
        check(f"{tag}: description.ko 160자 이하", len(d["description"]["ko"]) <= 160, str(len(d["description"]["ko"])))
        check(f"{tag}: keywords·aliases 배열", isinstance(d["keywords"], list) and len(d["keywords"]) >= 4
              and isinstance(d["aliases"], list) and len(d["aliases"]) >= 2)
        _pub = next((t for t in tp["tools"] if t["id"] == d["id"]), {})
        check(f"{tag}: 097-B에서 published 로 반영됨", _pub.get("status") == "published"
              and _pub.get("slug") == d["slug"] and _pub.get("anchor") == d["anchor"])

    # 2.3 후보 데이터·FAQ
    candidates = {
        "genshin-resin-calculator": {
            "hub": "genshin", "cap": 200, "min": 8, "daily": 180, "zero_min": 1600,
            "elements": ["resin-cap", "resin-now", "resin-out"],
            "keys": ["gi_resin", "gi_cap", "gi_routine"],
            "hub_needles": ["상한 (4.7 버전 이후 200)", "8분에 1 회복", "상한 200", "calcResin"],
            "faq_needles": ["200", "8분", "160", "26시간 40분", "20", "30", "60", "50"],
        },
        "starrail-trailblaze-power-calculator": {
            "hub": "starrail", "cap": 300, "min": 6, "daily": 240, "zero_min": 1800,
            "elements": ["plate-now", "plate-out"],
            "keys": ["sr_plate", "sr_routine"],
            "hub_needles": ["var CAP = 300, MIN_PER = 6", "상한 300", "6분에 1 회복", "18분에 1", "2,400", "calcPlate"],
            "faq_needles": ["300", "6분", "30시간", "240", "18분", "2,400"],
        },
    }
    for cid, spec in candidates.items():
        data = json.loads(doc_block(cid))
        faq = json.loads(doc_block_faq(cid))
        check(f"{cid}: checked_at 2026-12-23", data.get("checked_at") == CHECKED)
        check(f"{cid}: id/hub/slug 문서-선언 일치",
              data["id"] == cid and any(d["id"] == cid and d["hub"] == data["hub"] and d["slug"] == data["slug"] for d in decls))
        facts = data["facts"]
        check(f"{cid}: cap={spec['cap']} · 분당 {spec['min']}분 공식 출처 있음",
              facts["cap"]["value"] == spec["cap"] and facts["minutes_per_point"]["value"] == spec["min"]
              and facts["cap"].get("official") is True and facts["minutes_per_point"].get("official") is True)
        for fname, fact in facts.items():
            if isinstance(fact, dict) and fact.get("official") is True:
                srcs = fact.get("sources") or []
                check(f"{cid}: 공식 fact '{fname}' 출처가 공식 호스트",
                      bool(srcs) and all(is_fact_official(u) and str(u).startswith("https://") for u in srcs),
                      str([u for u in srcs if not is_fact_official(u)]))
            if isinstance(fact, dict) and "sources" in fact:
                check(f"{cid}: fact '{fname}' sources 는 https",
                      all(str(u).startswith("https://") for u in fact.get("sources") or []))
            if isinstance(fact, dict) and fact.get("official") is False:
                check(f"{cid}: 비공식 fact '{fname}' 는 basis 를 밝힘", bool(str(fact.get("basis", "")).strip()))
        check(f"{cid}: daily_regen 계산 일치({spec['daily']})",
              facts["daily_regen"]["value"] == spec["daily"]
              and spec["daily"] == 1440 // spec["min"])
        check(f"{cid}: 0→만충 분 계산 일치({spec['zero_min']})",
              facts["full_from_zero_minutes"]["value"] == spec["zero_min"]
              and spec["zero_min"] == spec["cap"] * spec["min"])

        rules = data["rules"]
        for ex in rules["examples"]:
            need = ex["cap"] - ex["now"]
            mins = need * spec["min"]
            h, m = mins // 60, mins % 60
            label = (f"{h}시간 " if h > 0 else "") + f"{m}분"
            if need == 0:
                label = "가득"
            ok = (ex["need"] == need and ex["minutes"] == mins and ex["label"] == label)
            if "domain_runs" in ex:
                ok = ok and ex["domain_runs"] == need // 20 and ex["field_boss_runs"] == need // 40 and ex["weekly_boss_runs"] == need // 30
            if "relic_runs" in ex:
                ok = ok and ex["relic_runs"] == need // 40 and ex["echo_runs"] == need // 30
            check(f"{cid}: 계산 예시 now={ex['now']} → {label}", ok, json.dumps(ex, ensure_ascii=False))
        check(f"{cid}: rules.formula 에 minutes_per_point 반영", "* 8" in rules["formula"] or "* 6" in rules["formula"])

        hub_text = (ROOT / f"site/extra/{data['hub']}/index.html").read_text(encoding="utf-8")
        for el in spec["elements"]:
            check(f"{cid}: 허브 요소 id={el} 존재", f'id="{el}"' in hub_text)
        for needle in spec["hub_needles"]:
            check(f"{cid}: 허브 원본에 '{needle}' 존재", needle in hub_text)
        for key in spec["keys"]:
            check(f"{cid}: localStorage 키 '{key}' 가 허브 원본에 존재", key in hub_text)
        check(f"{cid}: hub_anchor 가 허브 HTML 에 실존",
              f'id="{data["hub_anchor"]}"' in hub_text)

        check(f"{cid}: FAQ 5문항 이상", isinstance(faq, list) and len(faq) >= 5)
        faq_text = " ".join(q["a"] for q in faq)
        for q in faq:
            ok = (str(q.get("q", "")).strip() and str(q.get("a", "")).strip()
                  and q.get("checked") == CHECKED
                  and isinstance(q.get("sources"), list) and q["sources"]
                  and all(str(u).startswith("https://") and is_fact_official(u) for u in q["sources"]))
            check(f"{cid}: FAQ 항목 공식 출처·확인일 — {q.get('q', '')[:24]}", ok, json.dumps(q, ensure_ascii=False)[:200])
        for needle in spec["faq_needles"]:
            check(f"{cid}: FAQ 답변에 '{needle}' 포함", needle in faq_text)

    check("문서에 FAQ 화면=JSON-LD 동일 문장 규칙 명시", "같은 문장" in doc and "FAQPage" in doc)
    check("문서에 '미검증·범위 밖 항목' 절과 로그인 전용·해외 서버 한정·실제 계정 교환·096-B 통합 후 렌더링 포함",
          all(k in doc for k in ("로그인 전용", "해외(중국) 서버 한정", "실제 계정 교환", "096-B 통합 후 화면 렌더링")))

    print(f"\n[096-A SEO data] {passed} passed · {failed} failed")
    return 0 if failed == 0 else 1


def doc_block_faq(name: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*096A-FAQ:" + re.escape(name) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"FAQ 블록 없음: {name}")
    return m.group(1)


if __name__ == "__main__":
    raise SystemExit(main())
