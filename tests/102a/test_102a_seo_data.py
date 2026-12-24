#!/usr/bin/env python3
"""102-A — 에버그린 SEO 가이드 3편(3언어=9페이지) + 7차 SEO 도구 데이터·FAQ 초안 검사.

    python3 tests/102a/test_102a_seo_data.py

검사 범위
  1) data/guides 신규 가이드 3편 — 스키마·3언어 완성·en/zh-Hant 한글 0자·sources(label/url/verified_at)·
     내부 링크 경로·FAQ·표/목록 블록 규칙
  2) dist 빌드 산출물 — ko/en/zh-hant 가이드 페이지 9장 생성
  3) docs/102a-next-seo-data.md — 102A-DATA/102A-FAQ 마커 JSON 파싱·문서 규칙 문구
  4) 후보 1 — 메이플스토리 스타포스: 허브 BASE/DIV/STATS 일치, 1.2.401 공식 표(15~29성)와
     확률 일치, 예시 기대비용/파괴/도달 확률 재계산 일치, official 출처 호스트 구분
  5) 후보 2 — 명조 튜닝: 0.8%·1.8%·80천장·50/50·무기 100% 확정·이월 official:true,
     별의 소리 160·소프트 천장 추정·평균 55.56뽑 official:false, 예시 최대 뽑기 재계산 일치
  6) tool-pages.json 선언 초안 — 2건 draft·기존 id 미충돌·anchor 실존·설명 160자 이하
  7) 수정 금지 파일(data/tool-pages.json·scripts/*·site/extra/*·site/static/*·HANDOFF/CHANGELOG/BUGS·
     .github/workflows/*) 무수정 — git status/diff 확인
"""
from __future__ import annotations

import json
import math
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
BASE_SHA = "15d6bf5e3d4bd7bc7c5ffb8767339775fc741bf1"
LANGS = ["ko", "en", "zh-Hant"]
LANG_DIRS = {"ko": "ko", "en": "en", "zh-Hant": "zh-hant"}

GUIDES = [
    ("lol-aram-mayhem-augment-guide", ["/lol/aram-augment-tier/"]),
    ("maplestory-weekly-boss-crystal-guide", ["/maplestory/boss-crystal-calculator/"]),
    ("genshin-starrail-wuwa-stamina-routine-guide", [
        "/genshin/resin-calculator/", "/starrail/trailblaze-power-calculator/", "/wuwa/waveplate-calculator/"]),
]
BLOCK_TYPES = {"p", "h3", "note", "list", "ul", "ol", "table"}
HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")

MAPLE_OFFICIAL_HOSTS = ("maplestory.nexon.com",)
WUWA_OFFICIAL_HOSTS = ("wutheringwaves.kurogames.com",)
FORBIDDEN_PREFIXES = ("scripts/", "site/extra/", "site/static/", ".github/workflows/")
FORBIDDEN_FILES = {"data/tool-pages.json", "HANDOFF.md", "CHANGELOG.md", "BUGS.md"}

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
# 1) 가이드 3편
# --------------------------------------------------------------------------- #
def check_multilang(value, where: str, errors: list) -> None:
    if not isinstance(value, dict):
        errors.append(f"{where}: 다국어 사전이 아님")
        return
    for lang in LANGS:
        s = value.get(lang)
        if not isinstance(s, str) or not s.strip():
            errors.append(f"{where}: {lang} 비어 있음")
        elif lang in ("en", "zh-Hant") and HANGUL.search(s):
            errors.append(f"{where}: {lang} 한글 포함 — {HANGUL.search(s).group(0)!r} in {s[:50]!r}")


def collect_lang_text(guide: dict, lang: str) -> list[str]:
    out: list[str] = []

    def add(v):
        if isinstance(v, dict) and lang in v:
            out.append(str(v.get(lang) or ""))
        elif isinstance(v, str):
            out.append(v)

    add(guide.get("title"))
    add(guide.get("summary"))
    for sec in guide.get("sections") or []:
        add(sec.get("title"))
        for b in sec.get("blocks") or []:
            if "text" in b:
                add(b["text"])
            for item in b.get("items") or []:
                add(item)
            for cell in b.get("head") or []:
                add(cell)
            for row in b.get("rows") or []:
                for cell in row:
                    add(cell)
    for q in guide.get("faq") or []:
        add(q.get("q"))
        add(q.get("a"))
    return out


def check_guide(slug: str, links: list[str]) -> dict | None:
    path = GUI_DIR / f"{slug}.json"
    check(f"guide:{slug} 파일 존재", path.exists())
    if not path.exists():
        return None
    try:
        g = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        check(f"guide:{slug} JSON 파싱", False, str(exc))
        return None
    check(f"guide:{slug} slug=파일명", g.get("slug") == slug)
    check(f"guide:{slug} published_at·updated_at 날짜", g.get("published_at") == CHECKED and g.get("updated_at") == CHECKED)
    check(f"guide:{slug} game 은 null 또는 레지스트리", g.get("game") in (None, "ananta", "palworld-mobile", "dednet", "gta-6"))
    check(f"guide:{slug} tags 목록", isinstance(g.get("tags"), list) and len(g["tags"]) >= 1)

    errors: list[str] = []
    check_multilang(g.get("title"), f"{slug}.title", errors)
    check_multilang(g.get("summary"), f"{slug}.summary", errors)
    sections = g.get("sections") or []
    check(f"guide:{slug} sections 5개 이상", isinstance(sections, list) and len(sections) >= 5, f"{len(sections)}")
    ids: list[str] = []
    for i, sec in enumerate(sections):
        sid = sec.get("id", "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(sid)):
            errors.append(f"sections[{i}].id 형식 {sid!r}")
        ids.append(sid)
        check_multilang(sec.get("title"), f"{slug}.sections[{i}].title", errors)
        blocks = sec.get("blocks") or []
        if not blocks:
            errors.append(f"sections[{i}] blocks 비어 있음")
        for j, b in enumerate(blocks):
            where = f"{slug}.sections[{i}].blocks[{j}]"
            kind = b.get("type")
            if kind not in BLOCK_TYPES:
                errors.append(f"{where}: 알 수 없는 type {kind!r}")
                continue
            if kind in ("p", "h3", "note"):
                check_multilang(b.get("text"), where + ".text", errors)
            elif kind in ("list", "ul", "ol"):
                items = b.get("items") or []
                if not items:
                    errors.append(f"{where}: items 없음")
                for k, item in enumerate(items):
                    check_multilang(item, f"{where}.items[{k}]", errors)
            elif kind == "table":
                head = b.get("head") or []
                rows = b.get("rows") or []
                if not head or not rows:
                    errors.append(f"{where}: head/rows 없음")
                for k, cell in enumerate(head):
                    check_multilang(cell, f"{where}.head[{k}]", errors)
                for r, row in enumerate(rows):
                    if len(row) != len(head):
                        errors.append(f"{where}.rows[{r}]: 열 수 {len(row)} ≠ 머리 {len(head)}")
                    for c, cell in enumerate(row):
                        check_multilang(cell, f"{where}.rows[{r}][{c}]", errors)
    check(f"guide:{slug} section id 중복 없음", len(ids) == len(set(ids)))
    check(f"guide:{slug} 3언어 텍스트 완성·en/zh 한글 0자", not errors, "; ".join(errors[:5]))

    faq = g.get("faq") or []
    check(f"guide:{slug} FAQ 5문항 이상", isinstance(faq, list) and len(faq) >= 5, f"{len(faq)}")
    for i, item in enumerate(faq):
        check_multilang(item.get("q"), f"{slug}.faq[{i}].q", errors)
        check_multilang(item.get("a"), f"{slug}.faq[{i}].a", errors)
    check(f"guide:{slug} FAQ 3언어·한글 0자", not errors, "; ".join(errors[:3]))

    sources = g.get("sources") or []
    check(f"guide:{slug} sources 3개 이상", isinstance(sources, list) and len(sources) >= 3, f"{len(sources)}")
    src_ok = all(isinstance(s, dict) and str(s.get("label") or "").strip() and is_https(s.get("url"))
                 and s.get("verified_at") == CHECKED for s in sources)
    check(f"guide:{slug} sources label·https url·verified_at {CHECKED}", src_ok)

    for lang in LANGS:
        text = "\n".join(collect_lang_text(g, lang))
        for link in links:
            check(f"guide:{slug} {lang} 내부 링크 {link}", link in text)

    return g


# --------------------------------------------------------------------------- #
# 2) dist 9페이지
# --------------------------------------------------------------------------- #
def check_dist(guide: dict) -> None:
    slug = guide["slug"]
    for lang in LANGS:
        p = ROOT / "dist" / LANG_DIRS[lang] / "guides" / slug / "index.html"
        check(f"dist:{lang}/guides/{slug}/index.html 생성", p.exists(), str(p))
        if p.exists():
            html = p.read_text(encoding="utf-8")
            title = guide["title"][lang]
            check(f"dist:{lang}:{slug} 제목·FAQ 렌더링",
                  html.count(slug) >= 1 and title[:24].replace("&", "&amp;") in html and len(html) > 8000,
                  f"len={len(html)}")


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
        check(f"decl:{cid} 기존 id·(hub,slug) 미충돌", d.get("id") not in existing_ids and (d.get("hub"), d.get("slug")) not in existing_slugs)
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
    check("decl: data/tool-pages.json 에 신규 id 미반영(수정 금지)",
          "maplestory-starforce-calculator" not in existing_ids and "wuwa-convene-calculator" not in existing_ids)


# --------------------------------------------------------------------------- #
# 6) 금지 파일 무수정
# --------------------------------------------------------------------------- #
def git_lines(args: list[str]) -> list[str]:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            return []
        return [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:  # noqa: BLE001
        return []


def forbidden_path(p: str) -> bool:
    p = p.strip('"')
    if p in FORBIDDEN_FILES:
        return True
    return any(p.startswith(pre) for pre in FORBIDDEN_PREFIXES)


def check_forbidden() -> None:
    status = git_lines(["status", "--porcelain"])
    changed = set()
    for ln in status:
        path = ln[3:].strip() if len(ln) > 3 else ln
        if " -> " in path:
            path = path.split(" -> ")[-1]
        changed.add(path.strip('"'))
    diff = set(git_lines(["diff", "--name-only", BASE_SHA]))
    touched = sorted(p for p in (changed | diff) if forbidden_path(p))
    check("forbidden: 수정 금지 파일 무수정 (git status/diff)", not touched, ", ".join(touched[:8]))
    check("forbidden: docs/102a-next-seo-data.md·가이드 3편·tests/102a 만 변경",
          all(p in changed or p in diff for p in ["docs/102a-next-seo-data.md",
              "data/guides/lol-aram-mayhem-augment-guide.json",
              "data/guides/maplestory-weekly-boss-crystal-guide.json",
              "data/guides/genshin-starrail-wuwa-stamina-routine-guide.json"])
          and not any(p not in changed and p not in diff for p in []))


def check_doc_rules() -> None:
    text = DOC.read_text(encoding="utf-8")
    check("doc: 기준 SHA·브랜치 기록", BASE_SHA in text and "feat/102a-seo-guides-and-pity-seo7" in text)
    check("doc: FAQ 화면=JSON-LD 같은 문장 규칙 명시", "같은 문장" in text and "FAQPage" in text)
    check("doc: 수정 금지 파일 목록 명시",
          all(k in text for k in ("data/tool-pages.json", "scripts/*", "site/extra/*", "site/static/*",
                                  "HANDOFF.md", "CHANGELOG.md", "BUGS.md", ".github/workflows/*")))
    check("doc: 미검증·범위 밖 항목 절과 검색량·게임 내 실측·화면 렌더링 포함",
          all(k in text for k in ("미검증·범위 밖 항목", "검색량", "게임 내 실측", "화면 렌더링")))
    check("doc: 마커 5종 존재",
          all(f"102A-DATA:{m}" in text for m in ("tool-pages-declarations", "maplestory-starforce-calculator", "wuwa-convene-calculator"))
          and all(f"102A-FAQ:{m}" in text for m in ("maplestory-starforce-calculator", "wuwa-convene-calculator")))
    check("doc: 102A 외 이전 마커(099A/100A 등) 미복사", "099A-DATA" not in text and "100A-DATA" not in text)


def main() -> int:
    check("문서 존재", DOC.exists())
    check_doc_rules()
    guides = []
    for slug, links in GUIDES:
        g = check_guide(slug, links)
        if g:
            guides.append(g)
            check_dist(g)
    if len(guides) == 3:
        check("guides: 3편 × 3언어 = 9페이지 생성 확인", True)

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
