#!/usr/bin/env python3
"""102-A → 103-A — 7차 SEO 도구 데이터·FAQ 초안 확정 검사 (메이플 스타포스 · 명조 튜닝).

    python3 tests/102a/test_102a_seo_data.py

검사 범위 (103-A 확정본)
  1) docs/102a-next-seo-data.md — 102A-DATA/102A-FAQ 마커 JSON 파싱·문서 규칙 문구·기준 SHA/브랜치
  2) 후보 1 — 메이플스토리 스타포스: 허브 BASE/DIV/STATS 일치, 1.2.401 공식 표(15~29성)와
     확률 일치, 예시 기대비용/파괴/도달 확률 재계산 일치, official 출처 호스트 구분
  3) 후보 2 — 명조 튜닝: 0.8%·1.8%·80천장·50/50·무기 100% 확정·이월 official:true,
     별의 소리 160·소프트 천장 추정·평균 55.56뽑 official:false, 예시 최대 뽑기 재계산 일치
  4) tool-pages.json 선언 초안 — 2건 draft·기존 id 미충돌·anchor 실존·설명 160자 이하
  5) 수정 금지 파일(data/tool-pages.json·scripts/*·site/static/img/games/*·data/image-registry.json·
     HANDOFF/CHANGELOG/BUGS·.github/workflows/*) 무수정 — git status/diff 확인.
     site/extra/codes/index.html·site/static/js/nexa-shared-data.js 는 103-A 쿠폰 10M1NTRNR 관련 줄만 허용.
  참고: 102-A의 에버그린 가이드 3편(9페이지)·data/source-labels.json 검사는 PR #175 소관으로 이 파일에서 제거했습니다.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/102a-next-seo-data.md"
GUI_DIR = ROOT / "data/guides"
TOOL_PAGES = ROOT / "data/tool-pages.json"
MAPLE_HUB = ROOT / "site/extra/maplestory/index.html"
WUWA_HUB = ROOT / "site/extra/wuwa/index.html"
CHECKED = "2026-12-24"
BASE_SHA = "884dcb4f005f517a67a44ade0fca4f03a540e590"
LANGS = ["ko", "en", "zh-Hant"]
LANG_DIRS = {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"}

MAPLE_OFFICIAL_HOSTS = ("maplestory.nexon.com",)
WUWA_OFFICIAL_HOSTS = ("wutheringwaves.kurogames.com",)
FORBIDDEN_PREFIXES = ("scripts/", "site/static/img/games/", ".github/workflows/")
FORBIDDEN_FILES = {"data/tool-pages.json", "data/image-registry.json", "HANDOFF.md", "CHANGELOG.md", "BUGS.md"}
# 103-A가 쿠폰 10M1NTRNR 관련 최소 줄만 수정하도록 허용하는 두 파일
COUPON_FILES = ("site/extra/codes/index.html", "site/static/js/nexa-shared-data.js")
# 103-A 작업 범위에서 바뀌어도 되는 경로 접두사
ALLOWED_PREFIXES = ("docs/102a-next-seo-data.md", "docs/103a-", "tests/102a/", "tests/103a/",
                    "tests/035e/", "tests/036e/", "tests/037e/", "tests/094a/", "tests/096a/")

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


def doc_block(marker: str) -> str:
    text = DOC.read_text(encoding="utf-8")
    m = re.search(r"<!--\s*102A-" + re.escape(marker) + r"\s*-->\s*```json\s*\n(.*?)\n```", text, re.S)
    if not m:
        raise AssertionError(f"102A 블록 없음: {marker}")
    return m.group(1)


def load_block(marker: str):
    return json.loads(doc_block(marker))


# --------------------------------------------------------------------------- #
# 3) 스타포스 SSOT·재계산
# --------------------------------------------------------------------------- #
def load_hub_starforce():
    h = MAPLE_HUB.read_text(encoding="utf-8")
    base = json.loads("[" + re.search(r"var BASE = \[(.*?)\];", h, re.S).group(1).replace("\n", " ") + "]")
    div = {int(k): int(v) for k, v in re.findall(r"(\d+):\s*(\d+)", re.search(r"var DIV = \{(.*?)\};", h).group(1))}
    stat_raw = re.search(r"var STATS = \{(.*?)\n  \};", h, re.S).group(1)
    stats = {}
    for lv, body in re.findall(r"(\d+): \{([^{}]*)\}", stat_raw):
        stats[lv] = {s: [int(a), int(b)] for s, a, b in re.findall(r"(\d+): \[(\d+), (\d+)\]", body)}
    return h, base, div, stats


def rnd(x: float) -> int:
    return math.floor(x + 0.5)


class SF:
    def __init__(self, base, div):
        self.base = base
        self.div = div

    def base_cost(self, L, s):
        return 1000 + L ** 3 * (s + 1) ** 2.7 / self.div.get(s, 200)

    @staticmethod
    def star_catch(p, m, d):
        if d <= 0:
            return p, m, d
        add = p * 0.05
        d2 = d - add * (d / (d + m))
        return p + add, 100 - (p + add) - d2, d2

    def rates(self, s, opt):
        p, m, d = self.base[s]
        if opt.get("starCatch"):
            p, m, d = self.star_catch(p, m, d)
        if opt.get("destroy30") and s <= 21 and d > 0:
            cut = d * 0.3
            d -= cut
            m += cut
        if opt.get("free") and s in (5, 10, 15):
            p, m, d = 100, 0, 0
        if opt.get("safeguard") and 15 <= s <= 17 and d > 0:
            m += d
            d = 0
        return p / 100, (100 - p - d) / 100, d / 100

    def attempt_cost(self, L, s, opt):
        c = self.base_cost(L, s)
        disc = 1.0
        if opt.get("shining"):
            disc *= 0.7
        if s <= 17 and opt.get("disc", 0):
            disc *= (1 - opt["disc"])
        total = c * disc
        if opt.get("safeguard") and 15 <= s <= 17:
            total += c * 2
        return rnd(total / 10) * 10

    def calc(self, L, frm, to, opt):
        cost = dest = tries = 0.0
        safe = 1.0
        for s in range(frm, to):
            p, _, d = self.rates(s, opt)
            c = self.attempt_cost(L, s, opt)
            cost += c / p
            dest += d / p
            tries += 1 / p
            if d > 0:
                safe *= p / (p + d)
        return rnd(cost), round(dest, 2), rnd(tries), round(safe * 100, 1)


def check_facts_official(cid: str, facts: dict, hosts: tuple[str, ...]) -> None:
    check(f"{cid}: facts 객체", isinstance(facts, dict) and len(facts) > 0)
    for key, f in facts.items():
        ok = isinstance(f, dict) and isinstance(f.get("official"), bool)
        check(f"{cid}: facts.{key} official bool", ok)
        if not ok:
            continue
        srcs = f.get("sources") or []
        check(f"{cid}: facts.{key} sources https 목록", isinstance(srcs, list) and bool(srcs) and all(is_https(u) for u in srcs),
              json.dumps(srcs, ensure_ascii=False)[:160])
        if f["official"] is True:
            check(f"{cid}: facts.{key} official:true → 공식 호스트만", bool(srcs) and all(in_hosts(u, hosts) for u in srcs),
                  json.dumps(srcs, ensure_ascii=False)[:160])
        else:
            check(f"{cid}: facts.{key} official:false → basis", bool(str(f.get("basis") or "").strip()))


def check_faq(cid: str, faq: list, hosts: tuple[str, ...], expect: int = 6) -> None:
    check(f"{cid}: FAQ {expect}문항", isinstance(faq, list) and len(faq) == expect, f"len={len(faq) if isinstance(faq, list) else '?'}")
    if not isinstance(faq, list):
        return
    for i, q in enumerate(faq):
        ok = (isinstance(q, dict) and bool(str(q.get("q", "")).strip()) and bool(str(q.get("a", "")).strip())
              and q.get("checked") == CHECKED and isinstance(q.get("official"), bool)
              and isinstance(q.get("sources"), list) and bool(q["sources"])
              and all(is_https(u) for u in q["sources"]))
        check(f"{cid}: FAQ[{i}] 형식·checked {CHECKED}", ok, json.dumps(q, ensure_ascii=False)[:160])
        if not ok:
            continue
        if q["official"] is True:
            check(f"{cid}: FAQ[{i}] official:true → 공식 호스트만", all(in_hosts(u, hosts) for u in q["sources"]),
                  json.dumps(q["sources"], ensure_ascii=False)[:160])
        else:
            check(f"{cid}: FAQ[{i}] official:false → basis", bool(str(q.get("basis") or "").strip()))


def check_starforce(sf: SF, base, div, stats) -> None:
    cid = "starforce"
    data = load_block("DATA:maplestory-starforce-calculator")
    faq = load_block("FAQ:maplestory-starforce-calculator")
    check("starforce: id·hub·slug·url·anchor", data.get("id") == "maplestory-starforce-calculator" and data.get("hub") == "maplestory"
          and data.get("slug") == "starforce-calculator" and data.get("url") == "/maplestory/starforce-calculator/"
          and data.get("anchor") == "#tab-starforce")
    check("starforce: checked_at 2026-12-24", data.get("checked_at") == CHECKED)
    check("starforce: 허브 SSOT 문자열(BASE·DIV·STATS·calcSF·nexa:maple:sf)",
          all(k in data.get("hub_source", "") for k in ("BASE", "DIV", "STATS", "calcSF", "nexa:maple:sf")))
    check_facts_official(cid, data.get("facts") or {}, MAPLE_OFFICIAL_HOSTS)

    # 공식 확률 표 15~29성 = 1.2.401 표 = 허브 BASE
    off = (data.get("facts") or {}).get("official_rate_table_15_to_29") or {}
    val = off.get("value") or {}
    ok = off.get("official") is True and len(val) == 15
    for s in range(15, 30):
        row = val.get(str(s)) or {}
        p, m, d = base[s]
        if not (abs(row.get("success_pct", -1) - p) < 1e-9 and abs(row.get("maintain_pct", -1) - m) < 1e-9
                and abs(row.get("destroy_pct", -1) - d) < 1e-9):
            ok = False
    check("starforce: 공식 확률 표 15~29성 = 허브 BASE[15..29]", ok)
    check("starforce: 공식 표 출처 = maplestory.nexon.com/news/update/767",
          "https://maplestory.nexon.com/news/update/767" in (off.get("sources") or []))
    check("starforce: 공식 표 상한 30성·하락 없음·파괴 방지 200%·썬데이 -30% official:true",
          all((data["facts"].get(k) or {}).get("official") is True for k in
              ("max_star_30", "no_downgrade_15_plus", "safeguard_cost_200pct_15_to_17", "sunday_destroy_reduction_30")))

    # 테이블 일치
    tbl = data.get("starforce_table") or []
    check("starforce: starforce_table 10~29성 20행", len(tbl) == 20 and tbl[0].get("from") == 10 and tbl[-1].get("from") == 29)
    t_ok = True
    for row in tbl:
        s = row["from"]
        p, m, d = sf.rates(s, {})
        if (abs(row["success_pct"] - round(p * 100, 2)) > 1e-9 or abs(row["maintain_pct"] - round(m * 100, 2)) > 1e-9
                or abs(row["destroy_pct"] - round(d * 100, 2)) > 1e-9):
            t_ok = False
        if row.get("official") != (15 <= s <= 29):
            t_ok = False
        if s <= 22:
            if row.get("attempt_cost_160_rounded") != rnd(sf.base_cost(160, s) / 10) * 10:
                t_ok = False
        elif "attempt_cost_160_rounded" in row:
            t_ok = False
    check("starforce: starforce_table 확률·비용(160제)·official 구분 = 허브 재계산", t_ok)

    check("starforce: cost_divisors = 허브 DIV", data.get("cost_divisors") == {**{str(k): v for k, v in div.items()}, "default": 200},
          json.dumps(data.get("cost_divisors"), ensure_ascii=False)[:200])
    check("starforce: stat_table = 허브 STATS", data.get("stat_table") == stats)

    # 예시 재계산
    ex_ok = True
    details = []
    for i, ex in enumerate((data.get("rules") or {}).get("examples") or []):
        c, dd, tr, sa = sf.calc(ex["level"], ex["from"], ex["to"], ex.get("options") or {})
        if (c != ex["expected_cost_meso"] or abs(dd - ex["expected_destroy"]) > 0.011
                or tr != ex["expected_tries"] or abs(sa - ex["reach_without_destroy_pct"]) > 0.051):
            ex_ok = False
            details.append(f"[{i}] doc={ex['expected_cost_meso']}/{ex['expected_destroy']}/{ex['expected_tries']}/{ex['reach_without_destroy_pct']} calc={c}/{dd}/{tr}/{sa}")
    check("starforce: 기대비용·기대 파괴·기대 시도·파괴 없이 도달 재계산 일치 (9예시)",
          ex_ok and len(((data.get("rules") or {}).get("examples") or [])) >= 8, "; ".join(details[:3]))
    check("starforce: 로컬 저장 키 nexa:maple:sf", data.get("local_storage_keys") == ["nexa:maple:sf"])
    check("starforce: 허브 요소·함수 기록", "sf-cost" in (data.get("hub_elements") or []) and "calcSF" in (data.get("hub_functions") or []))
    check("starforce: source_notes 에 단순 합산 한계 명시", any("단순" in s or "합산" in s for s in data.get("source_notes") or []))
    check_faq(cid, faq, MAPLE_OFFICIAL_HOSTS, 6)


# --------------------------------------------------------------------------- #
# 4) 명조 튜닝
# --------------------------------------------------------------------------- #
def check_wuwa() -> None:
    cid = "wuwa"
    data = load_block("DATA:wuwa-convene-calculator")
    faq = load_block("FAQ:wuwa-convene-calculator")
    check("wuwa: id·hub·slug·url·anchor", data.get("id") == "wuwa-convene-calculator" and data.get("hub") == "wuwa"
          and data.get("slug") == "convene-calculator" and data.get("url") == "/wuwa/convene-calculator/"
          and data.get("anchor") == "#tab-guide")
    check("wuwa: checked_at 2026-12-24", data.get("checked_at") == CHECKED)
    check("wuwa: 허브에 튜닝 데이터 없음·공식 SSOT 758 명시",
          "튜닝(뽑기) 확률·천장 데이터가 없습니다" in data.get("hub_source", "")
          and "detail/758" in data.get("hub_source", ""))
    facts = data.get("facts") or {}
    check_facts_official(cid, facts, WUWA_OFFICIAL_HOSTS)

    official = {
        "five_star_base_rate": 0.8, "five_star_average_rate": 1.8, "five_star_hard_pity": 80,
        "three_star_base_rate": 93.2,
    }
    for k, v in official.items():
        check(f"wuwa: facts.{k} 값 {v}·official:true", (facts.get(k) or {}).get("value") == v and (facts.get(k) or {}).get("official") is True)
    f4 = (facts.get("four_star_base_average_guarantee") or {}).get("value") or {}
    check("wuwa: 4성 6.0/12.0/10회·official:true", f4.get("base_pct") == 6.0 and f4.get("average_pct") == 12.0
          and f4.get("guarantee_every") == 10 and facts["four_star_base_average_guarantee"]["official"] is True)
    check("wuwa: 캐릭터 50/50·다음 5성 확정 official:true",
          facts["featured_resonator_50_50_and_guarantee"]["official"] is True and "50%" in facts["featured_resonator_50_50_and_guarantee"]["value"]
          and "다음 5성" in facts["featured_resonator_50_50_and_guarantee"]["value"])
    check("wuwa: 무기 100% 확정 official:true",
          facts["featured_weapon_100pct"]["official"] is True and "확정" in facts["featured_weapon_100pct"]["value"])
    check("wuwa: 천장 이월 official:true", facts["pity_carryover_rules"]["official"] is True)
    check("wuwa: 신규 50회·평균 2.4% official:true",
          facts["novice_utterance_of_marvels"]["official"] is True
          and facts["novice_utterance_of_marvels"]["value"].get("max_convenes") == 50
          and facts["novice_utterance_of_marvels"]["value"].get("average_five_star_pct") == 2.4)
    # 참고 수치는 official:false
    for k in ("astrite_per_pull_160", "soft_pity_start_around_66", "expected_average_pulls",
              "simple_model_without_guarantee", "weapon_worst_case_pulls"):
        check(f"wuwa: facts.{k} official:false (추정·참고)", (facts.get(k) or {}).get("official") is False)
    check("wuwa: 별의 소리 160·소프트 천장 66·평균 55.56 값",
          facts["astrite_per_pull_160"]["value"] == 160 and facts["soft_pity_start_around_66"]["value"] == 66
          and abs(facts["expected_average_pulls"]["value"] - round(100 / 1.8, 2)) < 0.011)
    sm = facts["simple_model_without_guarantee"]["value"]
    check("wuwa: 단순 모델 확률 재계산(80회 47.41·160회 72.34)",
          abs(sm["at_80_pct"] - round((1 - 0.992 ** 80) * 100, 2)) < 0.011
          and abs(sm["at_160_pct"] - round((1 - 0.992 ** 160) * 100, 2)) < 0.011)

    # 예시 최대 뽑기 재계산
    ex_ok = True
    details = []
    kinds = []
    for i, ex in enumerate((data.get("rules") or {}).get("examples") or []):
        kinds.append(ex.get("kind"))
        pity = ex.get("pity", 0)
        g = bool(ex.get("guaranteed"))
        if ex["kind"] == "character":
            if ex.get("goal") == "any_5star":
                exp = 80 - pity
            else:
                exp = (80 - pity) + (0 if g else 80)
            exp_ast = exp * 160
        elif ex["kind"] == "weapon":
            exp = 80 - pity
            exp_ast = exp * 160
        elif ex["kind"] == "novice":
            exp, exp_ast = 50, 50 * 160
        elif ex["kind"] == "beginner":
            exp, exp_ast = 80, 80 * 160
        elif ex["kind"] == "combined":
            exp, exp_ast = 160 + 80, (160 + 80) * 160
        elif ex["kind"] == "budget":
            exp, exp_ast = 3200 // 160 + 12, 3200
        else:
            exp = exp_ast = -1
        if ex.get("max_pulls") != exp or ex.get("astrite") != exp_ast:
            ex_ok = False
            details.append(f"[{i}] doc={ex.get('max_pulls')}/{ex.get('astrite')} exp={exp}/{exp_ast}")
    check("wuwa: 예시 최대 뽑기·별의 소리 재계산 일치 (11예시)",
          ex_ok and len((data.get("rules") or {}).get("examples") or []) >= 10, "; ".join(details[:3]))
    check("wuwa: 예시 종류(캐릭터·무기·신규·초보자·합산·예산) 포함",
          {"character", "weapon", "novice", "beginner", "combined", "budget"} <= set(kinds))
    check("wuwa: rules 에 소프트 천장은 추정으로만·천장 계산에 안 씀 명시",
          "official:false" in ((data.get("rules") or {}).get("soft_pity_estimate") or "")
          and "천장 보장 계산에는 쓰지 않" in ((data.get("rules") or {}).get("soft_pity_estimate") or ""))
    check("wuwa: 로컬 저장 키 제안 nexa:wuwa:convene:v1", data.get("local_storage_keys") == ["nexa:wuwa:convene:v1"])
    check("wuwa: source_notes 에 official:false 고지 의무 명시",
          any("official:false" in s and "추정" in s for s in data.get("source_notes") or []))
    check_faq(cid, faq, WUWA_OFFICIAL_HOSTS, 7)
    # FAQ official true 항목은 공식 호스트만, official false 에는 basis
    for i, q in enumerate(faq):
        if q.get("official") is True:
            check(f"wuwa: FAQ[{i}] official:true 출처 = detail/758", all("detail/758" in u for u in q.get("sources") or []))


# --------------------------------------------------------------------------- #
# 5) tool-pages 선언 초안
# --------------------------------------------------------------------------- #
def check_declarations() -> None:
    decl = load_block("DATA:tool-pages-declarations")
    check("decl: 2건 목록", isinstance(decl, list) and len(decl) == 2)
    tools = (json.loads(TOOL_PAGES.read_text(encoding="utf-8")).get("tools") or [])
    existing_ids = {t.get("id") for t in tools}
    existing_slugs = {(t.get("hub"), t.get("slug")) for t in tools}
    for d in decl:
        cid = d.get("id", "?")
        check(f"decl:{cid} status=draft", d.get("status") == "draft")
        same = next((t for t in tools if t.get("id") == d.get("id")), None)
        # 통합 릴리스: 105-B(PR #182)가 두 도구를 같은 (hub,slug) 로 published 구현 — 같은 1건이면 충돌 아님.
        published_same = (same is not None and same.get("hub") == d.get("hub")
                          and same.get("slug") == d.get("slug") and same.get("status") == "published")
        slug_owner = next((t for t in tools if (t.get("hub"), t.get("slug")) == (d.get("hub"), d.get("slug"))), None)
        slug_ok = slug_owner is None or slug_owner.get("id") == d.get("id")
        check(f"decl:{cid} 기존 id·(hub,slug) 미충돌(105-B 게시본과 동일 1건 허용)",
              (d.get("id") not in existing_ids or published_same) and slug_ok)
        check(f"decl:{cid} cat=tool·lang=ko·updated {CHECKED}",
              d.get("cat") == "tool" and d.get("lang") == "ko" and d.get("updated") == CHECKED)
        hub_file = ROOT / "site/extra" / str(d.get("hub")) / "index.html"
        anchor = str(d.get("anchor") or "")
        ok_anchor = hub_file.exists() and re.fullmatch(r"#[a-z0-9-]+", anchor) is not None \
            and f'id="{anchor[1:]}"' in hub_file.read_text(encoding="utf-8")
        check(f"decl:{cid} anchor {anchor} 허브 HTML 실존", ok_anchor)
        for key in ("title", "description", "lede"):
            check(f"decl:{cid} {key}.ko 비어 있지 않음", bool(str((d.get(key) or {}).get("ko", "")).strip()))
        check(f"decl:{cid} description 160자 이하", len(d["description"]["ko"]) <= 160, str(len(d["description"]["ko"])))
        check(f"decl:{cid} keywords·aliases 3개 이상", len(d.get("keywords") or []) >= 3 and len(d.get("aliases") or []) >= 3)
    def _decl_state(cid):
        t = next((x for x in tools if x.get("id") == cid), None)
        if t is None:
            return "draft-only"
        d = next((x for x in decl if x.get("id") == cid), {})
        ok = (t.get("status") == "published" and t.get("hub") == d.get("hub") and t.get("slug") == d.get("slug"))
        return "published-same" if ok else "conflict"

    check("decl: data/tool-pages.json 반영 상태 — 선언 id 는 미반영(draft) 이거나 105-B 게시본과 같은 (hub,slug)·published 1건",
          all(_decl_state(cid) in ("draft-only", "published-same")
              for cid in ("maplestory-starforce-calculator", "wuwa-convene-calculator")))


# --------------------------------------------------------------------------- #
# 6) 금지 파일 무수정
# --------------------------------------------------------------------------- #
def git_lines(args: list[str]) -> list[str]:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            return []
        return [ln.rstrip("\n") for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:  # noqa: BLE001
        return []


def forbidden_path(p: str) -> bool:
    p = p.strip('"')
    if p in FORBIDDEN_FILES:
        return True
    return any(p.startswith(pre) for pre in FORBIDDEN_PREFIXES)


def allowed_path(p: str) -> bool:
    return p in COUPON_FILES or any(p == pre or p.startswith(pre) for pre in ALLOWED_PREFIXES)


def changed_lines(path: str) -> list[str]:
    """BASE_SHA → 현재 작업 트리 diff 에서 추가/삭제된 줄(접두 +,- 제외)."""
    out = subprocess.run(["git", "diff", "-U0", BASE_SHA, "--", path], cwd=ROOT, capture_output=True, text=True, timeout=30)
    lines = []
    for ln in out.stdout.splitlines():
        if ln.startswith(("+++", "---", "@@", "diff ", "index ")):
            continue
        if ln.startswith(("+", "-")):
            lines.append(ln[1:])
    status = subprocess.run(["git", "status", "--porcelain", "--", path], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if "??" in (status.stdout or "") or "A " in (status.stdout or ""):
        # 새로 추적된 파일은 status 에 A 로만 보이므로 전체 파일 내용을 변경 줄로 간주
        lines.append(Path(ROOT / path).read_text(encoding="utf-8"))
    return lines


STANDALONE_BRANCH = "feat/103a-seo7-10m1ntrnr-legacy-tests"


def integration_branch() -> str:
    """103-A 단독 PR 범위 가드를 적용하지 않아야 하는 실행 문맥이면 그 라벨을 돌려준다.

    103-A(PR #179)의 '수정 금지 파일 무수정' 규칙과 BASE_SHA(884dcb4f)는 103-A 단독 PR
    리뷰용이다. 통합 릴리스 브랜치(feat/release-*), source, detached HEAD, 기타 후속 작업
    브랜치에는 #177~#183 등 다른 PR 의 정당한 변경(scripts/*, data/tool-pages.json 등)이
    함께 들어 있어 BASE_SHA 대비 diff 를 그대로 쓰면 항상 실패한다.
    → 2601-A: 기준 브랜치(feat/103a-…)에서 실행할 때만 가드를 적용하고, 그 밖에는 스킵한다.
    """
    refs = [os.environ.get("GITHUB_HEAD_REF", ""), os.environ.get("GITHUB_REF_NAME", "")]
    refs.append((git_lines(["rev-parse", "--abbrev-ref", "HEAD"]) or [""])[0])
    if STANDALONE_BRANCH in refs:
        return ""
    label = next((r for r in refs if r), "detached HEAD")
    if label == "HEAD":
        label = "detached HEAD"
    return label


def check_forbidden() -> None:
    branch = integration_branch()
    if branch:
        print(f"SKIP forbidden 범위 가드 — {branch} (103-A 단독 PR 전용 규칙)")
        return
    status = git_lines(["status", "--porcelain"])
    changed = set()
    for ln in status:
        path = ln[3:].strip() if len(ln) > 3 else ln
        if " -> " in path:
            path = path.split(" -> ")[-1]
        path = path.strip('"')
        changed.add(path)
    diff = set(git_lines(["diff", "--name-only", BASE_SHA]))
    tracked = {p for p in (changed | diff) if not p.startswith("dist/") and p != "docs/102a-next-seo-data.md"
               and p != "tests/102a/test_102a_seo_data.py"}
    touched_bad = sorted(p for p in tracked if forbidden_path(p))
    check("forbidden: 수정 금지 파일 무수정 (git status/diff)", not touched_bad, ", ".join(touched_bad[:8]))
    outside = sorted(p for p in tracked if not allowed_path(p))
    check("forbidden: 103-A 범위(문서·테스트·10M1NTRNR 2파일) 밖 변경 없음", not outside, ", ".join(outside[:8]))
    for path in COUPON_FILES:
        lines = changed_lines(path)
        bad = [ln for ln in lines if "10M1NTRNR" not in ln]
        check(f"forbidden: {path} 변경은 10M1NTRNR 관련 줄만", not bad, " | ".join(b[:80] for b in bad[:3]))


def check_doc_rules() -> None:
    text = DOC.read_text(encoding="utf-8")
    check("doc: 기준 SHA·브랜치·103-A 확정 기록",
          BASE_SHA in text and "feat/103a-seo7-10m1ntrnr-legacy-tests" in text and "103-A 확정" in text)
    check("doc: FAQ 화면=JSON-LD 같은 문장 규칙 명시", "같은 문장" in text and "FAQPage" in text)
    check("doc: 수정 금지 파일 목록 명시",
          all(k in text for k in ("data/tool-pages.json", "scripts/*", "HANDOFF.md", "CHANGELOG.md",
                                  "BUGS.md", ".github/workflows/*", "data/image-registry.json")))
    check("doc: 미검증·범위 밖 항목 절과 검색량·게임 내 실측·화면 렌더링 포함",
          all(k in text for k in ("미검증·범위 밖 항목", "검색량", "게임 내 실측", "화면 렌더링")))
    check("doc: 마커 5종 존재",
          all(f"<!-- 102A-DATA:{m} -->" in text for m in ("tool-pages-declarations", "maplestory-starforce-calculator", "wuwa-convene-calculator"))
          and all(f"<!-- 102A-FAQ:{m} -->" in text for m in ("maplestory-starforce-calculator", "wuwa-convene-calculator")))
    check("doc: 102A 외 이전 마커(099A/100A 등) 미복사", "099A-DATA" not in text and "100A-DATA" not in text)
    check("doc: 103-A 확정 검토 절(5장)·가이드 3편은 PR #175 소관 명시",
          "## 5. 103-A 확정 검토" in text and "PR #175" in text and "source-labels.json" in text)
    check("doc: status draft 선언 초안·공식 출처 확인일 2026-12-24 유지",
          '"status": "draft"' in text and "2026-12-24" in text and "detail/758" in text and "news/update/767" in text)


def main() -> int:
    check("문서 존재", DOC.exists())
    check_doc_rules()

    h, base, div, stats = load_hub_starforce()
    sf = SF(base, div)
    check("hub: BASE 30행·DIV 12키·STATS 5레벨", len(base) == 30 and len(div) == 12 and len(stats) == 5)
    check_starforce(sf, base, div, stats)
    check_wuwa()
    check_declarations()
    check_forbidden()

    print(f"\n{passed} passed · {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
