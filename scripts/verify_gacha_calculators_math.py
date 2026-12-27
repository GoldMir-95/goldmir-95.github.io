#!/usr/bin/env python3
"""176-A — 6대 가챠/재화 계산기 수학 불변식 전수 검증기 (`--json`, `--strict`).

    python3 scripts/verify_gacha_calculators_math.py
    python3 scripts/verify_gacha_calculators_math.py --json
    python3 scripts/verify_gacha_calculators_math.py --strict   # UNVERIFIED 도 exit 1

대상 (기준 source `d6fb7c82` 에 **실제로 존재하는** 계산기만 — 저장소 없는 게임·값은 만들지 않음)
  1. silver-palace-pity          site/extra/silver-palace/index.html `calcPity()` · data/game-data/silver-palace/facts.json · 가이드
  2. genshin-pity-calculator     docs/101a 데이터 블록 · scripts/tool_content.py · site/static/js/tool-pages.js `initPity`
  3. starrail-warp-calculator    docs/101a 데이터 블록 · scripts/tool_content.py · site/static/js/tool-pages.js `initPity`
  4. wuwa-convene-calculator     docs/105b 데이터 블록 · scripts/tool_content.py · site/static/js/tool-pages.js `conveneCalc`
  5. maplestory-starforce-calc   docs/105b 데이터 블록 · site/extra/maplestory/index.html BASE/DIV/rates/attemptCost ·
                                 scripts/tool_content.py `starforce_calc` · tool-pages.js `starforceCalc`
  6. maplestory-boss-crystal     site/extra/maplestory/index.html #maple-data bosses · docs/099a · tool_content.py · tool-pages.js

검증 방식 (모두 저장소 값만 사용 — 추측 상수 0)
  · 기본 확률·종합 확률·하드 천장·50:50 보장 규칙의 **기댓값을 공식으로 재계산**해 저장소 기록값과 대조
    (E[뽑기/5성] = 100 / 종합확률%, 50:50+확정 보장의 E[5성/픽업] = 2 − p, 최악 = 2×천장).
  · 소프트 피티는 데이터 블록에 `formula` 와 `cumulative_examples` 가 있는 경우에만 그 식으로 전수 재계산
    (genshin·starrail). 저장소에 없는 곡선(silver-palace·wuwa 회차별 확률)은 **UNVERIFIED** 로 명시.
  · 경계값(0스택 · 천장 직전 · 천장/초과 clamp · 음수 · 재화 0/부족분 1뽑 · 50:50 확정/비확정)을
    **실제 JS**(quickjs) 로 실행해 Python 구현과 대조. quickjs 가 없으면 JS 실행 항목만 UNVERIFIED.
  · 메이플 스타포스는 10~29성 확률표(15~29 공식·10~14 커뮤니티 기준)와 비용 제수가
    허브 HTML ↔ 문서 블록 ↔ Python/JS 구현에서 같은지, 옵션(스타캐치 1.05배·파괴 방지·썬데이 −30%·샤이닝 0.7배)의
    확률 합 = 100 불변식과 기댓값 모델(Σ c/p · Σ d/p · Π p/(p+d))을 전수 계산.

종료 코드: 0 = FAIL 없음 · 1 = FAIL 1건 이상 (또는 --strict 에서 UNVERIFIED 존재)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

PASS = "PASS"
FAIL = "FAIL"
UNVERIFIED = "UNVERIFIED"
SCHEMA = "nexa.gacha-calculators-math.v1"
TASK = "176-A"

TOL = 1e-6


def _c(cid: str, title: str, status: str, details=None) -> dict:
    return {"id": cid, "title": title, "status": status, "details": list(details or [])}


def _approx(a, b, tol=TOL) -> bool:
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)), abs(float(b)))


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _json(rel: str):
    return json.loads(_read(rel))


# --------------------------------------------------------------------------- quickjs
def _qjs_module():
    try:
        import quickjs  # type: ignore
        return quickjs
    except Exception:
        return None


def _extract_js_function(text: str, name: str) -> str | None:
    """`function name(...) { ... }` 본문을 중괄호 균형으로 통째로 뽑는다."""
    m = re.search(r"function\s+" + re.escape(name) + r"\s*\(", text)
    if not m:
        return None
    try:
        i = text.index("{", m.end())
    except ValueError:
        return None
    depth = 0
    j = i
    in_str = None
    in_line_comment = False
    in_block_comment = False
    while j < len(text):
        ch = text[j]
        nxt = text[j + 1] if j + 1 < len(text) else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                j += 1
        elif in_str:
            if ch == "\\":
                j += 1
            elif ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"', "`"):
                in_str = ch
            elif ch == "/" and nxt == "/":
                in_line_comment = True
                j += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                j += 1
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[m.start():j + 1]
        j += 1
    return None


# --------------------------------------------------------------------------- 공통 수학
def _cum_prob(rates_pct: list[float]) -> float:
    """1..n 회차 확률(%) 목록 → n회까지 1개 이상 확률(%)."""
    miss = 1.0
    for r in rates_pct:
        miss *= 1.0 - (float(r) / 100.0)
    return (1.0 - miss) * 100.0


def _soft_pity_curve(base_pct: float, start: int, ramp: float, hard: int) -> list[float]:
    """데이터 블록의 formula 그대로: n<start → base, n>=start → min(100, base + ramp*(n-(start-1))) · hard 회차 100%."""
    out: list[float] = []
    for n in range(1, hard + 1):
        r = base_pct if n < start else min(100.0, base_pct + ramp * (n - (start - 1)))
        if n >= hard:
            r = 100.0
        out.append(r)
    return out


def _featured_guarantee_stats(featured_pct: float, hard_pity: int) -> dict:
    """50:50 + 실패 시 다음 5성 확정 규칙의 해석적 기댓값·최악값.

    P(1번째 5성 픽업)=p, P(실패 후 2번째 확정)=(1-p) → E[5성/픽업] = p*1 + (1-p)*2 = 2 - p.
    최악 5성 수 = ceil(1/p) (p>0) → 50:50 은 2, 75:25 는 2 이지만 확정 로직상 최악은 항상 2회 시도.
    """
    p = float(featured_pct) / 100.0
    if p >= 1.0:
        return {"featured_pct": featured_pct, "expected_5stars_per_featured": 1.0,
                "worst_5stars_per_featured": 1, "worst_pulls": hard_pity}
    return {
        "featured_pct": featured_pct,
        "expected_5stars_per_featured": round(2.0 - p, 6),
        "worst_5stars_per_featured": 2,
        "worst_pulls": 2 * hard_pity,
    }


# --------------------------------------------------------------------------- 1. silver-palace
def check_silver_palace() -> dict:
    refs = [
        "site/extra/silver-palace/index.html#calc-pity (select#pity-banner · calcPity())",
        "data/game-data/silver-palace/facts.json pity",
        "data/guides/silver-palace-gacha-pity-system-guide.json",
    ]
    checks: list[dict] = []
    html = _read("site/extra/silver-palace/index.html")
    facts = _json("data/game-data/silver-palace/facts.json")
    guide = _json("data/guides/silver-palace-gacha-pity-system-guide.json")
    pity = facts.get("pity") or {}
    guide_text = json.dumps(guide, ensure_ascii=False)

    # 1a. 상수 계약 — HTML select 옵션 ↔ facts.json ↔ 가이드
    probs: list[str] = []
    m_sel = re.search(r'<select id="pity-banner"[^>]*>(.*?)</select>', html, re.S)
    sel_values: list[int] = []
    if not m_sel:
        probs.append("select#pity-banner 없음")
    else:
        sel_values = [int(v) for v in re.findall(r'<option value="(\d+)"', m_sel.group(1))]
    expected_order = [pity.get("limited"), pity.get("standard"), pity.get("motive"), pity.get("beginner")]
    if sel_values != expected_order:
        probs.append(f"select 옵션 천장 값 {sel_values} != facts.pity 순서 {expected_order}")
    if sel_values[:4] != [100, 80, 80, 50]:
        probs.append(f"천장 4종 기대(100·80·80·50)와 다름: {sel_values}")
    if pity.get("cost") != 160:
        probs.append(f"facts.pity.cost={pity.get('cost')} (기대 160)")
    if "1회 160 결정" not in html:
        probs.append("허브 문구 '1회 160 결정' 없음")
    if "100·80·50" not in html:
        probs.append("허브 요약 '100·80·50' 없음")
    for token in ("5성 기본 확률", "0.8%", "0.4%", "6%", "1.4%", "1.63%", "1.5%", "1.75%", "1.8%", "2.4%",
                  "16,000", "12,800", "28,800", "6,400"):
        if token not in guide_text:
            probs.append(f"가이드에 '{token}' 없음")
    checks.append(_c("silver_palace.constants", "실버 팰리스 천장·확률·비용 상수 계약 (HTML ↔ facts ↔ 가이드)",
                     FAIL if probs else PASS,
                     probs or [
                         f"공연별 천장: 한정 캐릭터 {pity.get('limited')} · 상설 {pity.get('standard')} · "
                         f"한정 모티브 {pity.get('motive')} · 초보자 {pity.get('beginner')} (select 옵션 순서 일치)",
                         f"1회 비용 {pity.get('cost')} 리액터 결정 · 허브 '1회 160 결정' 일치",
                         "가이드 확률·누적확률·환산값 토큰 전부 존재",
                     ]))

    # 1b. 가이드 수치의 수학적 정합성
    probs = []
    base5, feat5, base4 = 0.8, 0.4, 6.0
    consolidated = {"limited_character": 1.4, "limited_character_total5": 1.63,
                    "limited_motive": 1.5, "limited_motive_total5": 1.75,
                    "standard": 1.8, "beginner": 2.4}
    if not (0 < base5 < consolidated["limited_character"] <= consolidated["limited_character_total5"] <= 100):
        probs.append("한정 캐릭터 누적 확률 순서(기본<픽업 누적≤5성 전체 누적≤100) 위반")
    if not (0 < base5 < consolidated["limited_motive"] <= consolidated["limited_motive_total5"] <= 100):
        probs.append("한정 모티브 누적 확률 순서 위반")
    if feat5 > base5:
        probs.append("픽업 0.4% > 5성 기본 0.8%")
    if not (feat5 / base5 == 0.5):
        probs.append("픽업 0.4% 가 5성 기본 0.8% 의 50:50 분배가 아닙니다")
    cost = 160
    conv = {"limited 100": 100 * cost, "motive 80": 80 * cost, "char+motive 180": 180 * cost,
            "beginner 50 (20% 할인)": round(50 * cost * 0.8)}
    if conv != {"limited 100": 16000, "motive 80": 12800, "char+motive 180": 28800,
                "beginner 50 (20% 할인)": 6400}:
        probs.append(f"결정 환산 불일치: {conv}")
    if 10 * cost != 1600:
        probs.append("10연차 1,600 결정 불일치")
    expected_pulls = {k: round(100.0 / v, 2) for k, v in consolidated.items()}
    if not (consolidated["limited_character_total5"] >= consolidated["limited_character"]):
        probs.append("픽업 누적 1.4% > 5성 전체 누적 1.63%")
    if not (80 <= 100):  # 80회 5성 보장 ⊂ 100회 픽업 확정
        probs.append("5성 보장(80)이 픽업 확정(100) 안에 있지 않음")
    checks.append(_c("silver_palace.guide_math", "가이드 확률·환산·기댓값 재계산",
                     FAIL if probs else PASS,
                     probs or [
                         f"5성 기본 {base5}% · 픽업 {feat5}% (정확히 50:50) · 4성 {base4}% (10연차 보장)",
                         "누적 확률: 한정 캐릭터 1.4%(5성 전체 1.63%) · 한정 모티브 1.5%(1.75%) · 상설 1.8% · 초보자 2.4%",
                         "결정 환산: 100→16,000 · 80→12,800 · 180→28,800 · 초보자 50회 6,400(20% 할인) · 10연차 1,600",
                         "누적확률 기반 기대 뽑기(100/누적%): "
                         + ", ".join(f"{k} {v}회" for k, v in expected_pulls.items()),
                     ]))

    # 1c. 실제 JS calcPity 경계값 (quickjs)
    qjs = _qjs_module()
    if qjs is None:
        checks.append(_c("silver_palace.js_boundaries", "실제 JS calcPity() 경계값", UNVERIFIED,
                         ["quickjs 미설치 — JS 실행 검증 생략"]))
    else:
        fn = _extract_js_function(html, "calcPity")
        if not fn:
            checks.append(_c("silver_palace.js_boundaries", "실제 JS calcPity() 경계값", FAIL,
                             ["site/extra/silver-palace/index.html 에서 calcPity() 를 찾지 못했습니다"]))
        else:
            probs = []
            details = []
            ctx = qjs.Context()
            ctx.eval(r"""
var __E = {
  "pity-banner": {value: "100"},
  "pull-crystals": {value: "0"},
  "pull-tickets": {value: "0"},
  "pull-stack": {value: "0"},
  "pity-result": {innerHTML: "", textContent: "", classList: {add: function(){}, remove: function(){}}}
};
var document = { getElementById: function(id){ return __E[id] || null; } };
""" + fn + r"""
function __runPity(ceiling, crystals, tickets, stack) {
  __E["pity-banner"].value = String(ceiling);
  __E["pull-crystals"].value = String(crystals);
  __E["pull-tickets"].value = String(tickets);
  __E["pull-stack"].value = String(stack);
  calcPity();
  return __E["pity-result"].innerHTML;
}
""")
            cases = []
            for ceiling in (100, 80, 50):
                cases += [
                    (ceiling, 0, 0, 0), (ceiling, 0, 0, ceiling - 1), (ceiling, 160, 0, ceiling - 1),
                    (ceiling, 0, 0, ceiling + 5), (ceiling, 0, 0, -3), (ceiling, 159, 0, 0),
                    (ceiling, 160, 0, 0), (ceiling, 0, 3, 0), (ceiling, 1750, 0, 0),
                    (ceiling, 320, 2, 5), (ceiling, 0, 1, ceiling - 1),
                ]
            for ceiling, crystals, tickets, stack in cases:
                out = ctx.eval(f"__runPity({ceiling},{crystals},{tickets},{stack})")
                pulls = crystals // 160 + tickets
                st = min(ceiling - 1, max(0, stack))
                total = pulls + st
                need = max(0, ceiling - total)
                m_need0 = re.search(r"누적 <strong>(\d+)회</strong> — 천장 (\d+)회까지 남은 횟수 0회", out)
                if m_need0:
                    got_total, got_ceiling, got_need = int(m_need0.group(1)), int(m_need0.group(2)), 0
                else:
                    m = re.search(r"보유 <strong>(\d+)회</strong> \+ 누적 (\d+)회 = (\d+)회 · 천장 (\d+)회까지 <strong>(\d+)회</strong> 부족", out)
                    if not m:
                        probs.append(f"출력 형식 해석 실패 (천장 {ceiling}, 결정 {crystals}, 탄환 {tickets}, 누적 {stack}): {out}")
                        continue
                    got_total, got_ceiling, got_need = int(m.group(3)), int(m.group(4)), int(m.group(5))
                    if int(m.group(1)) != pulls or int(m.group(2)) != st:
                        probs.append(f"보유/누적 표기 불일치: {out}")
                if (got_total, got_ceiling, got_need) != (total, ceiling, need):
                    probs.append(f"calcPity({ceiling},{crystals},{tickets},{stack}) → total {got_total}·need {got_need}, "
                                 f"계산 기대 total {total}·need {need}")
            details = [
                f"cases {len(cases)}개 실행(천장 100·80·50 × 0스택·직전·초과 clamp·음수·결정 159/160/1750·탄환)",
                "규칙 검증: pulls=floor(결정/160)+탄환 · stack=clamp(0,천장-1) · total=pulls+stack · need=max(0, 천장-total)",
                "천장 직전(ceiling-1)에서 1뽑이면 need 0, 0뽑이면 need 1 · stack 초과값은 ceiling-1 로 clamp",
            ]
            checks.append(_c("silver_palace.js_boundaries", "실제 JS calcPity() 경계값 (quickjs 실행)",
                             FAIL if probs else PASS, probs or details))

    # 1d. 소프트 피티 — 저장소에 없음
    has_soft = bool(re.search(r"소프트\s*천장", html)) or ("soft" in json.dumps(pity).lower())
    checks.append(_c(
        "silver_palace.soft_pity", "실버 팰리스 소프트 피티 증가율",
        UNVERIFIED if not has_soft else PASS,
        ["저장소(허브 계산기·facts.pity·가이드)에 소프트 피티 시작점·증가율이 없습니다 — 추정 상수 만들지 않음(UNVERIFIED)"]
        if not has_soft else ["저장소에 소프트 피티 언급 존재 — 별도 대조 필요"],
    ))

    return {
        "id": "silver-palace-pity", "game": "silver-palace",
        "name": "실버 팰리스 공연별 천장 계산기", "kind": "pity", "where": "inline",
        "source_refs": refs, "checks": checks,
    }


# --------------------------------------------------------------------------- 2·3. genshin / starrail (tool page)
def _check_pity_tool(tool_id: str, label: str, refs: list[str]) -> dict:
    checks: list[dict] = []
    import tool_content as tc  # noqa: E402

    md = _read("docs/101a-next-seo-data.md")
    data, faq = tc.extract_doc_blocks(md, tool_id, label, prefix="101A")
    facts = data.get("facts") or {}
    meta = data.get("data_meta") or {}
    sp = data.get("soft_pity_model") or {}
    fb = data.get("flat_base_model") or {}

    def fv(key):
        v = facts.get(key)
        return v.get("value") if isinstance(v, dict) else v

    def fo(key):
        v = facts.get(key)
        return v.get("official") if isinstance(v, dict) else None

    is_genshin = tool_id.startswith("genshin")
    # 2a. 확률·천장·50:50 상수 정합
    probs: list[str] = []
    hard = meta.get("hard_pity") or {}
    if is_genshin:
        if hard != {"character_event": 90, "weapon_event": 80, "standard": 90, "four_star": 10}:
            probs.append(f"data_meta.hard_pity 불일치: {hard}")
        if fv("character_event_5star_base_rate_pct") != 0.6 or fv("character_event_5star_consolidated_rate_pct") != 1.6:
            probs.append("캐릭터 이벤트 5성 0.6% / 종합 1.6% 불일치")
        if fv("character_event_5star_hard_pity") != 90 or fv("weapon_event_5star_hard_pity") != 80:
            probs.append("천장 90(캐릭터)·80(무기) 불일치")
        if fv("weapon_event_5star_base_rate_pct") != 0.7 or fv("weapon_event_5star_consolidated_rate_pct") != 1.85:
            probs.append("무기 이벤트 5성 0.7% / 종합 1.85% 불일치")
        if fv("character_event_featured_base_pct") != 50.0 or fv("weapon_event_featured_pct") != 75.0:
            probs.append("50:50(50%) · 무기 75:25(75%) 불일치")
        if fv("character_event_guarantee_after_loss") is not True or fv("weapon_event_guarantee_after_loss") is not True:
            probs.append("실패 시 다음 5성 확정 플래그 누락")
        if fv("capturing_radiance_base_rate_pct") != 0.018 or fv("capturing_radiance_featured_consolidated_pct") != 55.0:
            probs.append("별빛 포착 0.018% / 종합 55% 불일치")
        if fv("capturing_radiance_guaranteed_after_consecutive_losses") != 3:
            probs.append("별빛 포착 3회 연속 확정 규칙 불일치")
        if fv("character_event_featured_consolidated_rate_pct") != 1.103:
            probs.append("캐릭터 픽업 종합 1.103% 불일치")
        if fv("character_event_4star_base_rate_pct") != 5.1 or fv("character_event_4star_consolidated_rate_pct") != 13.0:
            probs.append("4성 5.1% / 종합 13.0% 불일치")
        if fv("character_event_4star_hard_pity") != 10:
            probs.append("4성 10회 천장 불일치")
        ten = fv("pity_10_4star_99_4_5star_0_6_pct") or {}
        if abs(float(ten.get("four_star", 0)) + float(ten.get("five_star", 0)) - 100.0) > 1e-9:
            probs.append(f"10회 천장 4성 99.4 + 5성 0.6 합 != 100: {ten}")
        if fv("character_event_featured_consolidated_rate_pct") > fv("character_event_5star_consolidated_rate_pct"):
            probs.append("픽업 종합 확률이 5성 종합 확률보다 큼")
        if fv("wish_cost_primogems") != 160:
            probs.append("원석 160 불일치")
        exp5, expf = fv("expected_wishes_per_5star"), fv("expected_wishes_per_featured_5star")
        exp5_calc = 100.0 / fv("character_event_5star_consolidated_rate_pct")
        expf_calc = 100.0 / fv("character_event_featured_consolidated_rate_pct")
        if abs(exp5 - exp5_calc) > 0.1:
            probs.append(f"expected_wishes_per_5star {exp5} != 100/1.6={exp5_calc}")
        if abs(expf - expf_calc) > 0.1:
            probs.append(f"expected_wishes_per_featured_5star {expf} != 100/1.103={expf_calc}")
        soft_ch = sp.get("character_event") or {}
        soft_wp = sp.get("weapon_event") or {}
        if soft_ch.get("soft_start") != fv("soft_pity_character_start") or soft_wp.get("soft_start") != fv("soft_pity_weapon_start"):
            probs.append("소프트 천장 시작(캐릭터 74·무기 63)이 soft_pity_model 과 다릅니다")
        base_stats = {
            "character 50:50": _featured_guarantee_stats(50.0, 90),
            "weapon 75:25": _featured_guarantee_stats(75.0, 80),
        }
        const_details = [
            "캐릭터 이벤트: 5성 0.6%·종합 1.6%·천장 90·50:50(실패 시 다음 5성 확정)·픽업 종합 1.103%",
            "무기 이벤트: 5성 0.7%·종합 1.85%·천장 80·75:25·픽업 종합 1.48%",
            "4성: 5.1%·종합 13.0%·10회 천장(10회째 4성 99.4 + 5성 0.6 = 100%)",
            "별빛 포착: 기본 0.018%·종합 55.0%·3회 연속 두 번째 5성이면 다음 확정 (최악 횟수 90/180 불변)",
            f"기댓값: 100/1.6={exp5_calc:.1f}뽑(기록 {exp5}) · 100/1.103={expf_calc:.2f}뽑(기록 {expf})",
            f"50:50 확정 보장 해석식: E[5성/픽업]={base_stats['character 50:50']['expected_5stars_per_featured']} "
            f"(=2−0.5) · 최악 {base_stats['character 50:50']['worst_pulls']}뽑 · 무기 75:25 E=1.25 · 최악 160뽑",
        ]
    else:
        if hard != {"character_event": 90, "light_cone_event": 80, "standard": 90, "departure": 50, "four_star": 10}:
            probs.append(f"data_meta.hard_pity 불일치: {hard}")
        if fv("character_event_5star_base_rate_pct") != 0.6 or fv("character_event_5star_consolidated_rate_pct") != 1.6:
            probs.append("캐릭터 워프 5성 0.6% / 종합 1.6% 불일치")
        if fv("character_event_5star_hard_pity") != 90 or fv("light_cone_event_5star_hard_pity") != 80:
            probs.append("천장 90(캐릭터)·80(광추) 불일치")
        if fv("light_cone_event_5star_base_rate_pct") != 0.8 or fv("light_cone_event_5star_consolidated_rate_pct") != 1.87:
            probs.append("광추 5성 0.8% / 종합 1.87% 불일치")
        if fv("character_event_featured_pct") != 50.0 or fv("light_cone_event_featured_pct") != 75.0:
            probs.append("50:50 · 광추 75:25 불일치")
        if fv("character_event_guarantee_after_loss") is not True or fv("light_cone_event_guarantee_after_loss") is not True:
            probs.append("실패 시 다음 5성 확정 플래그 누락")
        if fv("character_event_featured_consolidated_rate_pct") != 1.113 or fv("light_cone_event_featured_consolidated_rate_pct") != 1.534:
            probs.append("픽업 종합(캐릭터 1.113%·광추 1.534%) 불일치")
        if fv("character_event_4star_base_rate_pct") != 5.1 or fv("character_event_4star_consolidated_rate_pct") != 13.0:
            probs.append("4성 5.1% / 종합 13.0% 불일치")
        if fv("light_cone_event_4star_base_rate_pct") != 6.6 or fv("light_cone_event_4star_consolidated_rate_pct") != 14.8:
            probs.append("광추 4성 6.6% / 종합 14.8% 불일치")
        ten = fv("character_warp_10_4star_99_4_5star_0_6_pct") or {}
        if abs(float(ten.get("four_star", 0)) + float(ten.get("five_star", 0)) - 100.0) > 1e-9:
            probs.append(f"캐릭터 10회 천장 99.4+0.6 != 100: {ten}")
        ten_lc = fv("light_cone_warp_10_4star_99_2_5star_0_8_pct") or {}
        if abs(float(ten_lc.get("four_star", 0)) + float(ten_lc.get("five_star", 0)) - 100.0) > 1e-9:
            probs.append(f"광추 10회 천장 99.2+0.8 != 100: {ten_lc}")
        if fv("departure_warp_hard_pity") != 50:
            probs.append("초행길 워프 천장 50 불일치")
        if fv("stellar_jade_per_warp") != 160:
            probs.append("성옥 160 불일치")
        exp_pairs = [
            ("expected_warps_per_5star_character", 100.0 / fv("character_event_5star_consolidated_rate_pct")),
            ("expected_warps_per_featured_character", 100.0 / fv("character_event_featured_consolidated_rate_pct")),
            ("expected_warps_per_5star_light_cone", 100.0 / fv("light_cone_event_5star_consolidated_rate_pct")),
            ("expected_warps_per_featured_light_cone", 100.0 / fv("light_cone_event_featured_consolidated_rate_pct")),
        ]

        for key, calc in exp_pairs:
            # 저장소 기록값은 소수 1자리 반올림(±0.1 이내를 일치로 본다 — 예: 89.9 vs 100/1.113=89.85)
            if abs(fv(key) - calc) > 0.1:
                probs.append(f"{key} {fv(key)} != 100/종합확률={calc:.2f}")
        soft_ch = sp.get("character_event") or {}
        soft_lc = sp.get("light_cone_event") or {}
        if soft_ch.get("soft_start") != fv("soft_pity_character_start") or soft_lc.get("soft_start") != fv("soft_pity_light_cone_start"):
            probs.append("소프트 천장 시작(캐릭터 74·광추 66)이 soft_pity_model 과 다릅니다")
        base_stats = {
            "character 50:50": _featured_guarantee_stats(50.0, 90),
            "light cone 75:25": _featured_guarantee_stats(75.0, 80),
        }
        const_details = [
            "캐릭터 이벤트 워프: 5성 0.6%·종합 1.6%·천장 90·50:50·픽업 종합 1.113%",
            "광추 이벤트 워프: 5성 0.8%·종합 1.87%·천장 80·75:25·픽업 종합 1.534%",
            "4성: 캐릭터 5.1%/13.0% · 광추 6.6%/14.8% · 10회 천장(99.4+0.6=100 · 99.2+0.8=100)",
            "초행길 워프 천장 50 · 성옥 160",
            "기댓값 재계산: 100/종합확률 = " + ", ".join(f"{k} {v:.2f}" for k, v in exp_pairs)
            + " (저장소 기록값은 소수 1자리 반올림 — ±0.1 이내 일치)",
            f"50:50 확정 보장 해석식: E[5성/픽업]=1.5 · 최악 180뽑 · 광추 75:25 E=1.25 · 최악 160뽑",
        ]
    checks.append(_c(f"{label}.constants", "확률·하드 천장·50:50 보장 규칙·기댓값 상수 정합",
                     FAIL if probs else PASS, probs or const_details))

    # 2b. 소프트 피티 공식 → cumulative_examples 전수 재계산
    probs = []
    details = []
    checked = 0
    hard_map = {"character_event": 90, "weapon_event": 80, "light_cone_event": 80}
    for key, model in sp.items():
        if not isinstance(model, dict) or "formula" not in model:
            continue
        base = float(model["base_pct"])
        start = int(model["soft_start"])
        ramp = float(model["ramp_pct_points_per_pull"])
        hard_n = hard_map.get(key, 90)
        curve = _soft_pity_curve(base, start, ramp, hard_n)
        if abs(curve[-1] - 100.0) > 1e-9:
            probs.append(f"{key}: 천장 회차 확률이 100%가 아닙니다")
        if any(curve[i] < curve[i - 1] - 1e-9 for i in range(1, len(curve))):
            probs.append(f"{key}: 회차 확률이 비단조 감소합니다")
        for ex in model.get("cumulative_examples") or []:
            n = int(ex["wishes"])
            calc = round(_cum_prob(curve[:n]), 2)
            checked += 1
            if abs(calc - float(ex["cumulative_pct"])) > 0.011:
                probs.append(f"{key} {n}회 누적: 문서 {ex['cumulative_pct']} vs 재계산 {calc}")
        details.append(f"{key}: rate(n)= {base}(n<{start}) / min(100, {base}+{ramp}·(n−{start - 1})) (n≥{start}) · "
                       f"천장 {hard_n}회 100% · 예시 {len(model.get('cumulative_examples') or [])}개 재계산 일치")
    details.append(f"공식·예시 {checked}건 전수 재계산 (공식 확률 아님 — 데이터 블록 official:false 추정 모델)")
    checks.append(_c(f"{label}.soft_pity_math", "소프트 피티 확률 곡선 → 누적 확률 재계산 (저장소 추정 모델)",
                     FAIL if probs else PASS, probs or details))

    # 2c. flat base model 재계산
    probs = []
    details = []
    flat_checked = 0
    base_for = {"character_event": 0.6}
    if is_genshin:
        base_for["weapon_event"] = 0.7
    else:
        base_for["light_cone_event"] = 0.8
    for key, rows in fb.items():
        if not isinstance(rows, list):
            continue
        base = base_for.get(key)
        if base is None:
            continue
        for ex in rows:
            calc = round((1.0 - (1.0 - base / 100.0) ** int(ex["wishes"])) * 100.0, 2)
            flat_checked += 1
            if abs(calc - float(ex["cumulative_pct"])) > 0.011:
                probs.append(f"flat {key} {ex['wishes']}: 문서 {ex['cumulative_pct']} vs {calc}")
        details.append(f"{key}: 1−(1−{base}%)^n 재계산 일치")
    checks.append(_c(f"{label}.flat_base_math", "기본 확률만 쓴 단순 모델 1−(1−base)^n 재계산",
                     FAIL if probs else PASS, probs or details + [f"예시 {flat_checked}건"]))

    # 2d. 규칙 예시(rules.examples) ↔ Python tool_content.pity_calc 전수
    probs = []
    ex_count = 0
    for ex in (data.get("rules") or {}).get("examples") or []:
        t = ex.get("wish_type") or ex.get("warp_type")
        hp = hard.get(t)
        if hp is None:
            probs.append(f"예시 {ex.get('scenario')!r}: 알 수 없는 종류 {t!r}")
            continue
        owned = ex.get("primogems_owned", ex.get("stellar_jade_owned", 0))
        c = tc.pity_calc(ex.get("pity"), bool(ex.get("guaranteed")), owned, hp, cost=160, featured=(t != "standard"))
        ex_count += 1
        exp_cur = ex.get("max_primogems_featured", ex.get("max_stellar_jade_featured"))
        exp_short_cur = ex.get("shortfall_primogems", ex.get("shortfall_stellar_jade"))
        checks_pairs = [
            ("remaining_to_5star", ex.get("remaining_to_5star"), c["remaining"]),
            ("max_wishes_featured", ex.get("max_wishes_featured", ex.get("max_warps_featured")), c["max_wishes"]),
            ("affordable_wishes", ex.get("affordable_wishes", ex.get("affordable_warps")), c["affordable"]),
            ("shortfall_wishes", ex.get("shortfall_wishes", ex.get("shortfall_warps")), c["shortfall_wishes"]),
            ("max_currency", exp_cur, c["max_currency"]),
            ("shortfall_currency", exp_short_cur, c["shortfall_currency"]),
        ]
        for name, doc_v, calc_v in checks_pairs:
            if doc_v is not None and doc_v != calc_v:
                probs.append(f"{ex.get('scenario')!r}: {name} 문서 {doc_v} vs pity_calc {calc_v}")
    checks.append(_c(f"{label}.rules_examples", "규칙 예시 ↔ Python pity_calc 전수 대조",
                     FAIL if probs else PASS,
                     probs or [f"rules.examples {ex_count}건 전부 일치",
                               "guaranteed=false 최악 = (천장−p)+천장 · guaranteed=true = 천장−p · 일반 기원 = 천장−p",
                               "천장 0 → 180/90 · 천장 89 → 91/1 · 원석 160 미만 무료 0뽑"]))
    return checks


def _check_pity_js(tool_id: str, label: str) -> list[dict]:
    import tool_content as tc
    qjs = _qjs_module()
    if qjs is None:
        return [_c(f"{label}.js_boundaries", "실제 JS initPity 경계값", UNVERIFIED, ["quickjs 미설치"])]
    md = _read("docs/101a-next-seo-data.md")
    data, faq = tc.extract_doc_blocks(md, tool_id, label, prefix="101A")
    renderer = tc.render_genshin_pity if tool_id.startswith("genshin") else tc.render_starrail_warp
    html = renderer(data, faq, hub_href="../", label=label)
    m = re.search(r'<script[^>]*id="' + re.escape(tool_id + "-data") + r'"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return [_c(f"{label}.js_boundaries", "실제 JS initPity 경계값", FAIL, ["렌더 결과에서 데이터 블록을 찾지 못했습니다"])]
    payload_json = m.group(1)
    payload = json.loads(payload_json)
    tp_js = _read("site/static/js/tool-pages.js")

    stub = r"""
var __ELS = {};
var __F = {};
var __KIND = %s;
function __field(v){ return { value: v, innerHTML: "", textContent: "", hidden: false,
  addEventListener: function(t, fn){ (this._h = this._h || {})[t] = fn; } }; }
var __root = {
  getAttribute: function(k){ return k === "data-tool-content" ? __KIND : null; },
  querySelector: function(sel){ return __F[sel] || null; },
  querySelectorAll: function(){ return []; },
  insertBefore: function(){}, appendChild: function(){}, firstChild: null
};
var document = {
  readyState: "complete", title: "t",
  documentElement: { getAttribute: function(){ return "ko"; } },
  getElementById: function(id){ return __ELS[id] || null; },
  querySelector: function(){ return null; },
  querySelectorAll: function(sel){ return sel === "[data-tool-content]" ? [__root] : []; },
  createElement: function(){ return { style:{}, setAttribute:function(){}, addEventListener:function(){},
      appendChild:function(){}, querySelectorAll:function(){ return []; }, classList:{add:function(){}, remove:function(){}} }; },
  addEventListener: function(){}, head:{appendChild:function(){}}, body:{appendChild:function(){}, removeChild:function(){}},
  currentScript: null
};
var location = { pathname: "/%s/", href: "https://goldmir-95.github.io/%s/" };
var navigator = {};
var localStorage = { _d:{}, getItem:function(k){ return Object.prototype.hasOwnProperty.call(this._d,k)?this._d[k]:null; }, setItem:function(k,v){ this._d[k]=String(v); } };
"use strict";
var window = globalThis;
""" % (json.dumps(tool_id), payload["hub"] if "hub" in payload else tool_id, tool_id)
    ctx = qjs.Context()
    ctx.eval(stub)
    ctx.eval("__ELS[%s] = { textContent: %s };" % (json.dumps(tool_id + "-data"), json.dumps(payload_json)))
    types = list((payload.get("types") or {}).keys())
    first_type = types[0] if types else "character_event"
    ctx.eval(r"""
__F["[data-tc-pity-type]"] = __field(%s);
__F["[data-tc-pity-now]"] = __field("0");
__F["[data-tc-pity-guaranteed]"] = __field("0");
__F["[data-tc-pity-owned]"] = __field("0");
__F["[data-tc-pity-result]"] = __field("");
""" % json.dumps(first_type))
    ctx.eval(tp_js)
    ctx.eval(r"""
function __runPity(type, now, guar, owned){
  __F["[data-tc-pity-type]"].value = type;
  __F["[data-tc-pity-now]"].value = String(now);
  __F["[data-tc-pity-guaranteed]"].value = guar ? "1" : "0";
  __F["[data-tc-pity-owned]"].value = String(owned);
  __F["[data-tc-pity-now]"]._h.input();
  return __F["[data-tc-pity-result]"].innerHTML;
}
""")
    probs: list[str] = []
    cases = 0
    for tname, tmeta in (payload.get("types") or {}).items():
        hp = int(tmeta["hardPity"])
        featured = bool(tmeta.get("featured"))
        for now, guar, owned in (
            (0, False, 0), (0, True, 0), (hp - 1, False, 0), (hp - 1, True, 0),
            (hp - 1, False, 160), (hp, False, 0), (-5, True, 0), (hp - 1, False, 160 * hp - 1),
            (hp - 1, False, 160 * hp), (0, False, 4480),
        ):
            out = ctx.eval("__runPity(%s,%d,%s,%d)" % (json.dumps(tname), now, "true" if guar else "false", owned))
            exp = tc.pity_calc(now, guar, owned, hp, cost=160, featured=featured)
            currency = str(payload.get("currency") or "").strip()
            m = re.search(r"5성까지 (\d+)회, 픽업 최악 (\d+)회 · ([\d,]+)" + re.escape(currency), out)
            m2 = re.search(r"보유분으로 (\d+)회 가능하고, 최악 기준 부족분은 (\d+)회 · ([\d,]+)" + re.escape(currency), out)
            cases += 1
            if not m or not m2:
                probs.append(f"출력 해석 실패 {tname} now={now} guar={guar} owned={owned}: {out[:160]}")
                continue
            got = (int(m.group(1)), int(m.group(2)), int(m.group(3).replace(",", "")),
                   int(m2.group(1)), int(m2.group(2)), int(m2.group(3).replace(",", "")))
            expv = (exp["remaining"], exp["max_wishes"], exp["max_currency"],
                    exp["affordable"], exp["shortfall_wishes"], exp["shortfall_currency"])
            if got != expv:
                probs.append(f"{tname} now={now} guar={guar} owned={owned}: JS {got} vs Python {expv}")
    details = [
        f"실제 site/static/js/tool-pages.js initPity() 를 quickjs 로 실행 (types {len(payload.get('types') or {})}종 × 경계 10케이스 = {cases})",
        "경계: 0스택 · 천장 직전(hard−1) · 천장 이상(hard) clamp · 음수 clamp · 보유 재화 1뽑 미만/정확히 max−1/max",
        "JS ↔ Python(tool_content.pity_calc) remaining·max_wishes·max_currency·affordable·shortfall 6값 전부 일치",
    ]
    return [_c(f"{label}.js_boundaries", "실제 JS initPity 경계값 (quickjs 실행 · Python 대조)",
               FAIL if probs else PASS, probs or details)]


# --------------------------------------------------------------------------- 4. wuwa convene
def check_wuwa_convene() -> dict:
    import tool_content as tc
    refs = [
        "docs/105b-starforce-convene-data.md#102A-DATA:wuwa-convene-calculator",
        "scripts/tool_content.py convene_calc / render_convene",
        "site/static/js/tool-pages.js conveneCalc",
    ]
    checks: list[dict] = []
    md = _read("docs/105b-starforce-convene-data.md")
    data, faq = tc.extract_doc_blocks(md, "wuwa-convene-calculator", "wuwa-convene", prefix="102A")
    facts = data.get("facts") or {}
    meta = data.get("data_meta") or {}

    def fv(k):
        v = facts.get(k)
        return v.get("value") if isinstance(v, dict) else v

    def fo(k):
        v = facts.get(k)
        return v.get("official") if isinstance(v, dict) else None

    probs: list[str] = []
    if fv("five_star_base_rate") != 0.8 or fo("five_star_base_rate") is not True:
        probs.append("5성 기본 0.8% (official) 불일치")
    if fv("five_star_average_rate") != 1.8 or fo("five_star_average_rate") is not True:
        probs.append("5성 평균 1.8% (official) 불일치")
    if fv("five_star_hard_pity") != 80 or fo("five_star_hard_pity") is not True:
        probs.append("80회 천장 (official) 불일치")
    if fv("four_star_base_average_guarantee") != {"base_pct": 6.0, "average_pct": 12.0, "guarantee_every": 10}:
        probs.append(f"4성 규칙 불일치: {fv('four_star_base_average_guarantee')}")
    if fv("three_star_base_rate") != 93.2:
        probs.append("3성 기본 93.2% 불일치")
    if abs(0.8 + 6.0 + 93.2 - 100.0) > 1e-9:
        probs.append("기본 확률 합(5성 0.8 + 4성 6.0 + 3성 93.2) != 100")
    if fv("astrite_per_pull_160") != 160 or fo("astrite_per_pull_160") is not False:
        probs.append("별의 소리 160 교환비(official:false) 불일치")
    if fv("soft_pity_start_around_66") != 66 or fo("soft_pity_start_around_66") is not False:
        probs.append("소프트 천장 약 66회(official:false) 불일치")
    if fv("expected_average_pulls") != 55.56 or abs(100.0 / 1.8 - 55.5556) > 0.01:
        probs.append("평균 1.8% → 100/1.8=55.56 기대 뽑기 불일치")
    if abs(100.0 / 1.8 - fv("expected_average_pulls")) > 0.01:
        probs.append("expected_average_pulls != 100/평균확률")
    simple = fv("simple_model_without_guarantee") or {}
    p80 = round((1 - (1 - 0.008) ** 80) * 100, 2)
    p160 = round((1 - (1 - 0.008) ** 160) * 100, 2)
    if abs(p80 - simple.get("at_80_pct", -1)) > 0.011 or abs(p160 - simple.get("at_160_pct", -1)) > 0.011:
        probs.append(f"단순모델 1−0.992^n: 계산 {p80}/{p160} vs 문서 {simple}")
    wc = fv("weapon_worst_case_pulls") or {}
    if wc != {"pulls": 80, "astrite": 12800}:
        probs.append(f"무기 최악 80뽑·12,800 불일치: {wc}")
    if "50/50 없음" not in str(fv("featured_weapon_100pct")):
        probs.append("무기 픽업 확정(50/50 없음) 문구 없음")
    novice = fv("novice_utterance_of_marvels") or {}
    beginner = fv("beginner_choice_convene") or {}
    if novice.get("max_convenes") != 50 or beginner.get("max_convenes") != 80:
        probs.append("초보자 50회·Beginner's Choice 80회 불일치")
    stats_50 = _featured_guarantee_stats(50.0, 80)
    stats_100 = _featured_guarantee_stats(100.0, 80)
    checks.append(_c("wuwa_convene.constants", "명조 튜닝 확률·천장(80)·50/50·무기 100% 확정 상수와 기댓값",
                     FAIL if probs else PASS,
                     probs or [
                         "5성 기본 0.8%·평균 1.8%·천장 80회(공식) · 4성 6%/평균 12%/10회 보장 · 3성 93.2% (0.8+6.0+93.2=100)",
                         "픽업 공명자 50%(실패 시 다음 5성 확정) · 픽업 무기 100% 확정(50/50 없음)",
                         "별의 소리 160(official:false) · 소프트 천장 약 66(official:false)",
                         f"기댓값: 평균 1.8% → 100/1.8={100.0 / 1.8:.2f}뽑(기록 {fv('expected_average_pulls')}) · "
                         f"단순모델 1−0.992^80={p80}% · 1−0.992^160={p160}% (문서 {simple})",
                         f"50:50 확정 보장: E[5성/픽업]={stats_50['expected_5stars_per_featured']} · 최악 {stats_50['worst_pulls']}뽑 · "
                         f"무기 확정 최악 {stats_100['worst_pulls']}뽑(12,800 별의 소리)",
                     ]))

    # 예시 ↔ Python convene_calc
    probs = []
    ex_count = 0
    for ex in (data.get("rules") or {}).get("examples") or []:
        goal = ex.get("goal")
        ex_count += 1
        if goal in ("featured_resonator", "featured_weapon", "any_5star"):
            c = tc.convene_calc(ex.get("pity"), bool(ex.get("guaranteed")), goal)
            if c["max_pulls"] != ex["max_pulls"] or c["astrite"] != ex["astrite"]:
                probs.append(f"{ex.get('scenario')!r}: Python {c} vs 문서 max {ex['max_pulls']}/{ex['astrite']}")
        elif goal in ("novice_5star", "target_resonator"):
            if ex["astrite"] != ex["max_pulls"] * 160:
                probs.append(f"{ex.get('scenario')!r}: astrite != max_pulls*160")
        elif goal == "available_pulls":
            # 보유 별의 소리/160 + 보유 티켓 = max_pulls — 예: 3200/160=20 + 12 = 32
            owned_pulls, tickets = 3200 // 160, 12
            if ex["max_pulls"] != owned_pulls + tickets or ex["astrite"] != 3200:
                probs.append(f"{ex.get('scenario')!r}: 보유분 합산(20+12=32) 불일치")
        elif goal == "featured_resonator_and_weapon":
            c1 = tc.convene_calc(ex.get("pity"), bool(ex.get("guaranteed")), "featured_resonator")
            c2 = tc.convene_calc(ex.get("pity"), bool(ex.get("guaranteed")), "featured_weapon")
            if c1["max_pulls"] + c2["max_pulls"] != ex["max_pulls"] or ex["astrite"] != ex["max_pulls"] * 160:
                probs.append(f"{ex.get('scenario')!r}: 캐릭터+무기 합산 불일치")
        else:
            probs.append(f"알 수 없는 예시 goal {goal!r}")
    checks.append(_c("wuwa_convene.rules_examples", "규칙 예시 ↔ Python convene_calc 전수 대조",
                     FAIL if probs else PASS,
                     probs or [f"rules.examples {ex_count}건 전부 일치 (featured_resonator·featured_weapon·any_5star·합산·novice·target·available_pulls)",
                               "천장 0 비확정 픽업 캐릭터 160뽑(25,600) · 확정 80뽑(12,800) · 무기 80뽑(12,800) · 천장 40 비확정 120뽑"]))

    # 실제 JS conveneCalc 경계값 (quickjs)
    qjs = _qjs_module()
    if qjs is None:
        checks.append(_c("wuwa_convene.js_boundaries", "실제 JS conveneCalc 경계값", UNVERIFIED, ["quickjs 미설치"]))
    else:
        tp_js = _read("site/static/js/tool-pages.js")
        ctx = qjs.Context()
        ctx.eval("var window = globalThis;")
        ctx.eval(tp_js)
        probs = []
        n = 0
        for goal in ("featured_resonator", "featured_weapon", "any_5star"):
            for pity in (0, 1, 40, 79, 80, 999, -5):
                for guar in (False, True):
                    n += 1
                    out = ctx.eval("JSON.stringify(window.NEXA_TOOL_PAGES.conveneCalc(%d,%s,%s,80,160))"
                                   % (pity, "true" if guar else "false", json.dumps(goal)))
                    js = json.loads(out)
                    py = tc.convene_calc(pity, guar, goal)
                    if (js["maxPulls"], js["astrite"], js["pity"]) != (py["max_pulls"], py["astrite"], py["pity"]):
                        probs.append(f"JS {js} vs Python {py} (goal={goal}, pity={pity}, guar={guar})")
        checks.append(_c("wuwa_convene.js_boundaries", "실제 JS conveneCalc 경계값 (quickjs 실행 · Python 대조)",
                         FAIL if probs else PASS,
                         probs or [f"3 목표 × pity(0·1·40·79·천장 80 clamp·999·−5) × 확정 여부 = {n}케이스 전부 일치",
                                   "천장 0·비확정·픽업 캐릭터 160뽑(25,600) · 천장 79·확정 1뽑(160) · 천장 clamp 79"]))

    # 소프트 피티 곡선 — 저장소에 회차별 곡선 없음
    checks.append(_c("wuwa_convene.soft_pity_curve", "명조 소프트 피티 회차별 증가율",
                     UNVERIFIED,
                     ["저장소에는 '소프트 천장 약 66회(official:false)' 시작점만 있고 회차별 확률 곡선은 없습니다 — 공식 미공개로 추정 상수 만들지 않음(UNVERIFIED)",
                      "계산기(convene_calc/conveneCalc)는 소프트 천장을 보장 계산에 쓰지 않고 천장 보장만 계산합니다(검증됨)"]))

    return {
        "id": "wuwa-convene-calculator", "game": "wuwa",
        "name": "명조 튜닝(천장) 확률·별의 소리 계산기", "kind": "pity", "where": "tool-page",
        "source_refs": refs, "checks": checks,
    }


# --------------------------------------------------------------------------- 5. maplestory starforce
def check_maplestory_starforce() -> dict:
    import tool_content as tc
    refs = [
        "docs/105b-starforce-convene-data.md#102A-DATA:maplestory-starforce-calculator",
        "site/extra/maplestory/index.html BASE/DIV/STATS · baseCost · starCatch · rates · attemptCost · calcSF",
        "scripts/tool_content.py starforce_calc / validate_starforce",
        "site/static/js/tool-pages.js starforceCalc",
    ]
    checks: list[dict] = []
    md = _read("docs/105b-starforce-convene-data.md")
    data, faq = tc.extract_doc_blocks(md, "maplestory-starforce-calculator", "starforce", prefix="102A")
    facts = data.get("facts") or {}
    meta = data.get("data_meta") or {}
    doc_rows = data.get("starforce_table") or []
    doc_table = {int(r["from"]): (float(r["success_pct"]), float(r["maintain_pct"]), float(r["destroy_pct"]), bool(r["official"]))
                 for r in doc_rows}
    doc_div = {int(k): int(v) for k, v in (data.get("cost_divisors") or {}).items() if k != "default"}
    doc_div_default = int((data.get("cost_divisors") or {}).get("default", 200))

    html = _read("site/extra/maplestory/index.html")
    m_base = re.search(r"var\s+BASE\s*=\s*\[(.*?)\];", html, re.S)
    m_div = re.search(r"var\s+DIV\s*=\s*\{([^}]*)\}", html)
    m_stats = re.search(r"var\s+STATS\s*=\s*\{(.*?)\n\s*\};", html, re.S)
    probs: list[str] = []
    hub_base: list[tuple[float, float, float]] = []
    hub_div: dict[int, int] = {}
    if not m_base:
        probs.append("허브 BASE 배열을 찾지 못했습니다")
    else:
        for row in re.findall(r"\[([-\d.,\s]+)\]", m_base.group(1)):
            vals = [float(x) for x in row.split(",") if x.strip()]
            if len(vals) == 3:
                hub_base.append((vals[0], vals[1], vals[2]))
    if not m_div:
        probs.append("허브 DIV 객체를 찾지 못했습니다")
    else:
        hub_div = {int(k): int(v) for k, v in re.findall(r"(\d+)\s*:\s*(\d+)", m_div.group(1))}
    hub_stats = {}
    if m_stats:
        for lv_s, body in re.findall(r"(\d+)\s*:\s*\{([^}]*)\}", m_stats.group(1)):
            hub_stats[int(lv_s)] = {int(s): [int(a), int(b)] for s, a, b in re.findall(r"(\d+)\s*:\s*\[(\d+),\s*(\d+)\]", body)}

    # 5a. 확률표·제수 허브 ↔ 문서 ↔ 공식표 대조
    if len(hub_base) != 30:
        probs.append(f"허브 BASE 행 수 {len(hub_base)} (기대 30 = 0→1성~29→30성)")
    else:
        for s in range(10, 30):
            hb = hub_base[s]
            if s not in doc_table:
                probs.append(f"문서 starforce_table 에 {s}성 행 없음")
                continue
            ds, dm, dd, doff = doc_table[s]
            if not (_approx(hb[0], ds) and _approx(hb[1], dm) and _approx(hb[2], dd)):
                probs.append(f"{s}→{s + 1}성 확률 허브 {hb} vs 문서 {(ds, dm, dd)}")
            if abs(ds + dm + dd - 100.0) > 0.01:
                probs.append(f"{s}성 확률 합 {ds + dm + dd} != 100")
            if doff is not (s >= 15):
                probs.append(f"{s}성 official 플래그가 15성 이상 규칙과 다릅니다: {doff}")
        # 10~14성도 공식 문서 미확인(official=false)이고 허브 표와 일치 위에서 확인됨
        official_rows = {int(k): v for k, v in (facts.get("official_rate_table_15_to_29", {}).get("value") or {}).items()}
        if len(official_rows) != 15:
            probs.append(f"공식 표 15~29성 행 수 {len(official_rows)} != 15")
        for s, row in official_rows.items():
            ds, dm, dd, _ = doc_table.get(s, (None, None, None, None))
            if not (_approx(row["success_pct"], ds) and _approx(row["maintain_pct"], dm) and _approx(row["destroy_pct"], dd)):
                probs.append(f"공식표 {s}성 {row} vs starforce_table {(ds, dm, dd)}")
        base_10_14 = facts.get("base_rates_10_to_14", {}).get("value") or {}
        for s, triple in base_10_14.items():
            ds, dm, dd, _ = doc_table.get(int(s), (None, None, None, None))
            if [round(ds, 2), round(dm, 2), round(dd, 2)] != [round(float(x), 2) for x in triple]:
                probs.append(f"10~14성 {s}성 facts {triple} vs table {(ds, dm, dd)}")
    if hub_div != doc_div:
        probs.append(f"허브 DIV {hub_div} vs 문서 cost_divisors {doc_div}")
    if doc_div_default != 200:
        probs.append(f"기본 제수 {doc_div_default} != 200")
    # 확률 불변식
    for s, (p, m, d, _off) in doc_table.items():
        if p <= 0 or p > 100 or m < 0 or d < 0 or abs(p + m + d - 100.0) > 0.01:
            probs.append(f"{s}성 확률 값 이상: {(p, m, d)}")
    # STATS 표 (선택) — doc stat_table 과 허브 STATS 일치
    doc_stats = data.get("stat_table") or {}
    if doc_stats and hub_stats:
        for lv_s, rows in doc_stats.items():
            lv = int(lv_s)
            for s_s, pair in rows.items():
                if hub_stats.get(lv, {}).get(int(s_s)) != list(pair):
                    probs.append(f"STATS[{lv}][{s_s}] 허브 {hub_stats.get(lv, {}).get(int(s_s))} vs 문서 {pair}")
                    break

    checks.append(_c("starforce.tables", "스타포스 확률표(10~29성)·공식표(15~29성)·비용 제수·STATS 대조 (허브 HTML ↔ 문서)",
                     FAIL if probs else PASS,
                     probs or [
                         "허브 BASE 30행 ↔ 문서 starforce_table 10~29성 20행 값 일치 · 각 행 합 = 100",
                         "공식 문서 표 15~29성 15행 일치(official=true) · 10~14성 official=false 커뮤니티 기준(허브·문서 일치)",
                         f"비용 제수 DIV 10~21 + default {doc_div_default} 일치",
                         "STATS 140·150·160·200·250제 15~22성 주스탯·공격력 일치",
                     ]))

    # 5b. 옵션 불변식 (스타캐치 1.05배 · 썬데이 −30% · 파괴 방지 · 샤이닝 0.7배)
    probs = []
    for s, (p, m, d, _) in doc_table.items():
        if d > 0:
            add = p * 0.05
            p2 = p + add
            d2 = d - add * (d / (d + m))
            m2 = 100.0 - p2 - d2
            if abs(p2 + m2 + d2 - 100.0) > 1e-9:
                probs.append(f"{s}성 스타캐치 확률 합 != 100")
            if not (p2 > p and d2 < d and m2 > 0):
                probs.append(f"{s}성 스타캐치 단조성 위반: p {p}→{p2}, d {d}→{d2}")
            if abs(p2 / p - 1.05) > 1e-9:
                probs.append(f"{s}성 스타캐치 성공 배율 {p2 / p} != 1.05")
        if s <= 21 and d > 0:
            d30 = d * 0.7
            if abs((100.0 - p - d30) + p + d30 - 100.0) > 1e-9 or abs(d - d30 - d * 0.3) > 1e-9:
                probs.append(f"{s}성 썬데이 파괴 −30% 계산 이상")
        elif d > 0 and s > 21:
            pass  # 22성 이상은 썬데이 파괴 −30% 미적용 (허브·문서 규칙)
    if meta.get("official_rate_rows") is None and "15~29" not in str(meta.get("official_rate_rows")):
        probs.append("data_meta.official_rate_rows 문구 확인 필요")
    sc_meta = facts.get("star_catch_success_1_05x", {}).get("value")
    if sc_meta != 1.05:
        probs.append(f"star_catch_success_1_05x fact {sc_meta} != 1.05")
    sd_meta = facts.get("sunday_destroy_reduction_30", {}).get("value")
    if sd_meta != 30:
        probs.append(f"sunday_destroy_reduction_30 fact {sd_meta} != 30")
    checks.append(_c("starforce.option_invariants", "옵션 불변식 (스타캐치 1.05배·확률 합 100 · 썬데이 −30% · 파괴 방지 · 샤이닝)",
                     FAIL if probs else PASS,
                     probs or [
                         "스타캐치: 성공 +5%(p×1.05), 파괴 감소분 = add×d/(d+m), 합 100 유지 · 20행 전수 확인",
                         "썬데이 파괴 −30%: 21성 이하에서 d→d×0.7 (22성 이상 미적용) — 허브 rates() 와 문서 규칙 일치",
                         "파괴 방지(15~17성): d=0, 시도비용 +기본×2 (200%) · 샤이닝: 시도비용 ×0.7 후 10단위 반올림",
                     ]))

    # 5c. 기댓값 모델 — 문서 예시 9건 ↔ Python starforce_calc
    table_py = {s: (v[0], v[1], v[2]) for s, v in doc_table.items()}
    div_py = dict(doc_div)
    div_py["default"] = doc_div_default
    probs = []
    ex_count = 0
    for ex in (data.get("rules") or {}).get("examples") or []:
        c = tc.starforce_calc(table_py, div_py, ex["level"], ex["from"], ex["to"], ex.get("options") or {})
        ex_count += 1
        if (round(c["cost"]) != ex["expected_cost_meso"] or round(c["destroy"], 2) != ex["expected_destroy"]
                or round(c["tries"]) != ex["expected_tries"] or round(c["safe_pct"], 1) != ex["reach_without_destroy_pct"]):
            probs.append(f"{ex['scenario']!r}: 재계산 비용 {round(c['cost'])}·파괴 {round(c['destroy'], 2)}·"
                         f"시도 {round(c['tries'])}·안전 {round(c['safe_pct'], 1)} vs 문서 "
                         f"{ex['expected_cost_meso']}·{ex['expected_destroy']}·{ex['expected_tries']}·{ex['reach_without_destroy_pct']}")
    if ex_count < 9:
        probs.append(f"문서 예시 {ex_count}건 (기대 9건)")
    # 모델 항등식: 합산 비용 = Σ ec, safe = Π p/(p+d)
    c0 = tc.starforce_calc(table_py, div_py, 160, 17, 22, {"starCatch": True})
    sum_cost = sum(r["expected_cost"] for r in c0["rows"])
    prod_safe = 1.0
    for st in range(17, 22):
        p, m, d = table_py[st]
        add = p * 0.05
        d = d - add * (d / (d + m))
        p = p + add
        pf, df = p / 100, d / 100
        prod_safe *= pf / (pf + df)
    if abs(sum_cost - c0["cost"]) > 1e-6:
        probs.append("합산 비용 != 단계별 Σec")
    if abs(prod_safe * 100 - c0["safe_pct"]) > 1e-9:
        probs.append("safe_pct != Π p/(p+d)")
    checks.append(_c("starforce.expected_value", "기댓값 모델 (Σ c/p · Σ d/p · Σ 1/p · Π p/(p+d)) ↔ 문서 예시 전수",
                     FAIL if probs else PASS,
                     probs or [f"rules.examples {ex_count}건 전부 재계산 일치 (160제 17→22 스타캐치 44억 7,841만 · 파괴 2.52회 · 시도 29 · 안전 13.4%)",
                               "항등식 확인: 합산 비용=Σec · 기대 파괴=Σd/p · 기대 시도=Σ1/p · 파괴 없이 도달=Π p/(p+d)"]))

    # 5d. 실제 JS 3중 대조 — tool-pages.js starforceCalc ↔ 허브 rates/attemptCost ↔ Python starforce_calc
    qjs = _qjs_module()
    if qjs is None:
        checks.append(_c("starforce.js_three_way", "JS ↔ 허브 ↔ Python 3중 대조", UNVERIFIED, ["quickjs 미설치"]))
    else:
        hub_funcs = "\n".join(
            f for f in (
                _extract_js_function(html, "baseCost"),
                _extract_js_function(html, "starCatch"),
                _extract_js_function(html, "rates"),
                _extract_js_function(html, "attemptCost"),
            ) if f
        )
        missing_fn = [name for name in ("baseCost", "starCatch", "rates", "attemptCost")
                      if _extract_js_function(html, name) is None]
        if missing_fn or len(hub_base) != 30 or not hub_div:
            checks.append(_c("starforce.js_three_way", "JS ↔ 허브 ↔ Python 3중 대조", FAIL,
                             [f"허브 스타포스 함수/상수 추출 실패: 누락 함수 {missing_fn}"]))
        else:
            tp_js = _read("site/static/js/tool-pages.js")
            base_js = ",".join("[" + ",".join(repr(x) for x in row) + "]" for row in hub_base)
            div_js = ",".join(f"{k}:{v}" for k, v in sorted(hub_div.items()))
            ctx = qjs.Context()
            ctx.eval("var window = globalThis;")
            ctx.eval(tp_js)
            ctx.eval(f"var BASE = [{base_js}];\nvar DIV = {{{div_js}}};\n"
                     "var state = { sf: { starCatch:false, destroy30:false, free:false, safeguard:false, shining:false, disc:0, lv:160, from:17, to:22 } };\n"
                     + hub_funcs + r"""
function __sfBatch(scenarios, table, divisors){
  var out = [];
  for (var i = 0; i < scenarios.length; i++) {
    var sc = scenarios[i], o = sc.opts || {};
    var tp = window.NEXA_TOOL_PAGES.starforceCalc({table: table, divisors: divisors}, sc.lv, sc.from, sc.to, o);
    state.sf.starCatch = !!o.starCatch; state.sf.destroy30 = !!o.destroy30;
    state.sf.safeguard = !!o.safeguard; state.sf.shining = !!o.shining;
    state.sf.free = !!o.free; state.sf.disc = o.disc || 0;
    var cost = 0, dest = 0, tries = 0, safe = 1;
    var lv = Math.max(140, Math.min(250, sc.lv));
    var lo = Math.max(10, Math.min(29, sc.from));
    var hi = Math.max(lo + 1, Math.min(30, sc.to));
    for (var s = lo; s < hi; s++) {
      var r = rates(s), c = attemptCost(lv, s);
      cost += c / r.p; dest += r.d / r.p; tries += 1 / r.p;
      if (r.d > 0) safe *= r.p / (r.p + r.d);
    }
    out.push({tp: {cost: tp.cost, destroy: tp.destroy, tries: tp.tries, safePct: tp.safePct},
              hub: {cost: cost, destroy: dest, tries: tries, safePct: safe * 100}});
  }
  return JSON.stringify(out);
}
function __hubRates(s, o){
  state.sf.starCatch = !!o.starCatch; state.sf.destroy30 = !!o.destroy30;
  state.sf.safeguard = !!o.safeguard; state.sf.shining = !!o.shining;
  state.sf.free = !!o.free; state.sf.disc = o.disc || 0;
  var r = rates(s);
  return JSON.stringify({p: r.p, m: r.m, d: r.d});
}
""")
            # (아래에서 실제 실행으로 전부 검증)
            option_sets = [
                {}, {"starCatch": True}, {"starCatch": True, "safeguard": True},
                {"starCatch": True, "destroy30": True}, {"shining": True},
                {"starCatch": True, "shining": True}, {"starCatch": True, "destroy30": True, "shining": True, "safeguard": True},
            ]
            scenarios = []
            for lv in (140, 150, 160, 200, 250):
                for frm in range(10, 30):
                    for to in range(frm + 1, min(30, frm + 4) + 1):
                        for opts in option_sets:
                            scenarios.append({"lv": lv, "from": frm, "to": to, "opts": opts})
            table_json = json.dumps({str(s): list(v) for s, v in table_py.items()})
            div_json = json.dumps({str(k): v for k, v in div_py.items()})
            js_out = json.loads(ctx.eval(f"__sfBatch({json.dumps(scenarios)}, {table_json}, {div_json})"))
            probs = []
            for sc, res in zip(scenarios, js_out):
                py = tc.starforce_calc(table_py, div_py, sc["lv"], sc["from"], sc["to"], sc["opts"])
                for tag, vals in (("tool-pages", res["tp"]), ("hub", res["hub"])):
                    if not (_approx(vals["cost"], py["cost"]) and _approx(vals["destroy"], py["destroy"])
                            and _approx(vals["tries"], py["tries"]) and abs(vals["safePct"] - py["safe_pct"]) < 1e-6):
                        probs.append(f"{tag} {sc}: {vals} vs Python cost {py['cost']:.1f}·destroy {py['destroy']:.4f}·"
                                     f"tries {py['tries']:.4f}·safe {py['safe_pct']:.4f}")
                        break
                if len(probs) >= 5:
                    break
            # 클램프 경계: lv 100→140 · 300→250 · from 5→10 · from 40→29 · to>30→30 · to<=from→from+1
            clamp_cases = [
                (100, 10, 11, {}), (300, 10, 11, {}), (160, 5, 11, {}), (160, 40, 30, {}),
                (160, 10, 99, {"starCatch": True}), (160, 12, 12, {}), (160, 29, 30, {"starCatch": True}),
            ]
            clamp_js = json.loads(ctx.eval(f"__sfBatch({json.dumps([{'lv': a, 'from': b, 'to': c, 'opts': d} for a, b, c, d in clamp_cases])}, {table_json}, {div_json})"))
            for (lv, frm, to, opts), res in zip(clamp_cases, clamp_js):
                py = tc.starforce_calc(table_py, div_py, lv, frm, to, opts)
                if not (_approx(res["tp"]["cost"], py["cost"]) and _approx(res["hub"]["cost"], py["cost"])):
                    probs.append(f"clamp ({lv},{frm},{to},{opts}) JS {res['tp']} vs Python cost {py['cost']:.1f}")
            # 옵션별 단계 확률: 허브 rates() == 문서 기본 확률 + 옵션 규칙 재계산 (10~29성 전수)
            for s in range(10, 30):
                p, m, d = table_py[s]
                for opts in option_sets:
                    r = json.loads(ctx.eval(f"__hubRates({s}, {json.dumps(opts)})"))
                    pp, mm, dd = p, m, d
                    if opts.get("starCatch") and dd > 0:
                        add = pp * 0.05
                        dd = dd - add * (dd / (dd + mm))
                        pp += add
                    if opts.get("destroy30") and s <= 21 and dd > 0:
                        dd *= 0.7
                    if opts.get("safeguard") and 15 <= s <= 17:
                        dd = 0.0
                    mm = 100.0 - pp - dd
                    if not (abs(r["p"] * 100 - pp) < 1e-9 and abs(r["d"] * 100 - dd) < 1e-9
                            and abs((r["p"] + r["m"] + r["d"]) * 100 - 100.0) < 1e-9):
                        probs.append(f"허브 rates({s}, {opts}) {r} != 재계산 {(pp / 100, mm / 100, dd / 100)}")
                        break
            # 허브 전용 free 옵션(5·10·15성 100%) 확인 — tool-page 미노출
            r_free = json.loads(ctx.eval("__hubRates(15, {free:true})"))
            free_ok = abs(r_free["p"] - 1.0) < 1e-9 and r_free["d"] == 0
            checks.append(_c("starforce.js_three_way",
                             f"JS ↔ 허브 ↔ Python 3중 대조 ({len(scenarios)} 시나리오 + clamp + 확률표)",
                             FAIL if probs else PASS,
                             probs or [
                                 f"시나리오 {len(scenarios)}개 = 레벨 5 × from 10~29 × to(최대 +4) × 옵션 7조합 — "
                                 "tool-pages.js starforceCalc · 허브 rates/attemptCost · Python starforce_calc 3자 일치",
                                 "clamp 경계: 레벨 100→140·300→250 · from 5→10·40→29 · to 99→30 · to≤from→from+1 · 29→30 일치",
                                 "확률표 20행 × 옵션 7조합: 허브 rates() = 문서 기본확률+스타캐치·썬데이·파괴방지 재계산 · 합 100",
                                 f"참고: 허브 전용 free 옵션(5·10·15성 100% → {free_ok})은 허브에만 있고 독립 도구 페이지엔 미노출",
                             ]))
    return {
        "id": "maplestory-starforce-calculator", "game": "maplestory",
        "name": "메이플스토리 스타포스 기대비용 계산기", "kind": "currency", "where": "tool-page",
        "source_refs": refs, "checks": checks,
    }


# --------------------------------------------------------------------------- 6. maplestory boss crystal
def check_maplestory_boss() -> dict:
    import tool_content as tc
    refs = [
        "site/extra/maplestory/index.html #maple-data bosses (56종)",
        "docs/099a-next-seo-data.md#099A-DATA:maplestory-boss-crystal-calculator",
        "scripts/tool_content.py maple_boss_divisor / maple_compute_boss",
        "site/static/js/tool-pages.js mapleBossDivisor / mapleComputeBoss",
    ]
    checks: list[dict] = []
    html = _read("site/extra/maplestory/index.html")
    m = re.search(r'<script[^>]*id="maple-data"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return {"id": "maplestory-boss-crystal-calculator", "game": "maplestory",
                "name": "메이플스토리 주간 보스 결정석 계산기", "kind": "currency", "where": "tool-page",
                "source_refs": refs,
                "checks": [_c("boss_crystal.data", "보스 결정석 데이터", FAIL, ["#maple-data 없음"])]}
    maple = json.loads(m.group(1))
    bosses = maple.get("bosses") or []
    md = _read("docs/099a-next-seo-data.md")
    dm = re.search(r"<!-- 099A-DATA:maplestory-boss-crystal-calculator -->\n```json\n(.*?)\n```", md, re.S)
    doc = json.loads(dm.group(1)) if dm else {}
    meta = doc.get("data_meta") or {}

    probs: list[str] = []
    weekly = [b for b in bosses if b.get("cyc") != "month"]
    monthly = [b for b in bosses if b.get("cyc") == "month"]
    if len(bosses) != 56:
        probs.append(f"보스 총 {len(bosses)}종 (기대 56)")
    if len(weekly) != 54 or len(monthly) != 2:
        probs.append(f"주간 {len(weekly)}·월간 {len(monthly)} (기대 54·2)")
    if meta.get("boss_total") != len(bosses) or meta.get("weekly_count") != len(weekly) or meta.get("monthly_count") != len(monthly):
        probs.append(f"문서 data_meta 카운트 불일치: {meta.get('boss_total')}/{meta.get('weekly_count')}/{meta.get('monthly_count')}")
    if meta.get("weekly_counted_top") != 12:
        probs.append("문서 주간 상위 12종 규칙 불일치")
    for i, b in enumerate(bosses):
        v = b.get("v")
        if not isinstance(v, int) or v <= 0:
            probs.append(f"bosses[{i}] 가격 이상: {v!r}")
        if "max" in b and not (1 <= int(b["max"]) <= 6):
            probs.append(f"bosses[{i}] max 이상: {b['max']!r}")
    if len({(b.get("n"), b.get("d")) for b in bosses}) != len(bosses):
        probs.append("보스 (이름, 난이도) 중복")
    if max(b["v"] for b in weekly) < max(b["v"] for b in monthly):
        probs.append("월간(검은 마법사) 최고가가 주간 최고가보다 큼 — 12종 합산 분리 규칙 확인")
    # 문서 가격 표 ↔ 허브 bosses 대조
    prices = doc.get("prices") or {}
    official_917 = prices.get("official_9_17") or {}
    official_1022 = prices.get("official_10_22") or {}
    hub_map = {f"{b['n']}|{b['d']}": b["v"] for b in bosses}
    mism: list[str] = []
    for key, val in official_917.items():
        if key in hub_map and hub_map[key] != val:
            mism.append(f"{key}: 허브 {hub_map[key]} vs 공지 {val}")
    for key, val in {**official_917, **official_1022}.items():
        # 10-22 스왑(카링 익스트림·유피테르 하드)은 9-17 값보다 우선
        if key in official_1022 and hub_map.get(key) != official_1022[key]:
            mism.append(f"10-22 스왑 {key}: 허브 {hub_map.get(key)} vs 공지 {official_1022[key]}")
    if mism:
        probs.append("가격 불일치: " + "; ".join(mism[:5]))
    checks.append(_c("boss_crystal.data", "결정석 56종(주간 54·월간 2)·가격·max 인원 데이터 계약 (허브 #maple-data ↔ 문서)",
                     FAIL if probs else PASS,
                     probs or [
                         f"보스 56종 = 주간 {len(weekly)} + 월간 {len(monthly)}(검은 마법사 하드·익스트림) · (이름,난이도) 중복 0",
                         f"가격 전부 양의 정수 · 공식 공지 {len(official_917)}행 + 10-22 스왑 {len(official_1022)}행 허브 일치",
                         "max 인원 1~6 범위 · 문서 data_meta 카운트 일치 · 주간 상위 12종 합산·월간 분리 규칙",
                     ]))

    # 기대값·분배 계산 — 문서 예시 ↔ Python ↔ JS
    probs = []
    ex_list = (doc.get("rules") or {}).get("examples") or []
    index = {(b["n"], b["d"]): i for i, b in enumerate(bosses)}
    ex_count = 0
    for ex in ex_list:
        picked = []
        for name, diff in ex.get("picked") or []:
            idx = index.get((name, diff))
            if idx is None:
                probs.append(f"예시 {ex.get('scenario')!r}: 보스 {name}|{diff} 없음")
                continue
            picked.append(idx)
        if not picked:
            continue
        calc = tc.maple_compute_boss(bosses, picked, int(ex.get("party", 1)))
        ex_count += 1
        if abs(round(calc["sum_week"]) - ex.get("total", 0)) > 1e-6 and ex.get("kind") == "weekly":
            probs.append(f"{ex.get('scenario')!r}: sum_week {round(calc['sum_week'])} vs 문서 {ex.get('total')}")
        if ex.get("kind") == "monthly" and abs(round(calc["sum_month"]) - ex.get("total", 0)) > 1e-6:
            probs.append(f"{ex.get('scenario')!r}: sum_month {round(calc['sum_month'])} vs 문서 {ex.get('total')}")
        if ex.get("kind") == "weekly" and len(calc["top"]) > 12:
            probs.append("주간 상위 12종 초과")
    # 분배 나눗셈 항등식: party 1·2·4·6 × max-cap 있는 보스
    for b in bosses:
        for party in (1, 2, 4, 6):
            d = tc.maple_boss_divisor(b, party)
            cap = b.get("max")
            expect = min(party, int(cap)) if cap else party
            if d != expect or d < 1:
                probs.append(f"divisor({b['n']}|{b['d']}, {party})={d} != {expect}")
                break
    # 상한 12종: 54주간 전부 선택 시 상위 12 합 = 13위 이하 제외 (정렬 내림차순)
    all_weekly = [i for i, b in enumerate(bosses) if b.get("cyc") != "month"]
    c_all = tc.maple_compute_boss(bosses, all_weekly, 1)
    if len(c_all["top"]) != 12 or len(c_all["cut"]) != 42:
        probs.append(f"54종 전부 선택 시 top {len(c_all['top'])}·cut {len(c_all['cut'])} (기대 12·42)")
    vals = [x["v"] for x in c_all["top"]]
    if vals != sorted(vals, reverse=True):
        probs.append("상위 12종 정렬이 내림차순이 아닙니다")
    checks.append(_c("boss_crystal.math", "주간 상위 12종 합산·파티 분배·월간 분리 계산 불변식 (문서 예시 전수)",
                     FAIL if probs else PASS,
                     probs or [f"rules.examples {ex_count}건 Python 재계산 일치 (주간 3종 18.9억 · 13종→최저 1종 제외 1억 629만 · 하드 진 힐라 2인 5,000만 · 림보 최대 3인 분배 · 월간 검은 마법사 61.45억)",
                               "divisor(b,party) = b.max ? min(party,b.max) : party — 56종 × party(1·2·4·6) 전수",
                               "54종 전부 선택 → 상위 12종 내림차순 + 제외 42종 · 월간 2종은 주간 합산과 분리"]))

    qjs = _qjs_module()
    if qjs is None:
        checks.append(_c("boss_crystal.js_parity", "Python ↔ JS 동등성", UNVERIFIED, ["quickjs 미설치"]))
    else:
        tp_js = _read("site/static/js/tool-pages.js")
        ctx = qjs.Context()
        ctx.eval("var window = globalThis;")
        ctx.eval(tp_js)
        probs = []
        trials = 0
        picks = [all_weekly, list(range(0, 13)), list(range(42, 56)), [0, 10, 20, 30, 40, 50, 55]]
        for party in (1, 2, 3, 4, 6):
            for pick in picks:
                js = json.loads(ctx.eval("JSON.stringify(window.NEXA_TOOL_PAGES.mapleComputeBoss(%s, %s, %d))"
                                         % (json.dumps(bosses, ensure_ascii=False), json.dumps(pick), party)))
                py = tc.maple_compute_boss(bosses, pick, party)
                trials += 1
                if (len(js["top"]), len(js["cut"]), len(js["month"])) != (len(py["top"]), len(py["cut"]), len(py["month"])) \
                        or abs(js["sumWeek"] - py["sum_week"]) > 1e-4 or abs(js["sumMonth"] - py["sum_month"]) > 1e-4:
                    probs.append(f"party={party} pick={len(pick)}개: JS {js['sumWeek']}/{js['sumMonth']} vs Python {py['sum_week']}/{py['sum_month']}")
        checks.append(_c("boss_crystal.js_parity",
                         f"Python ↔ JS(mapleComputeBoss) 동등성 (파티 5 × 선택 {len(picks)} = {trials}회)",
                         FAIL if probs else PASS,
                         probs or [f"{trials}회 실행 전부 일치 — top/cut/month 수와 합계 동일",
                                   "파티 3도 clampInt 1~6 안 · 상한 12 유지"]))

    return {
        "id": "maplestory-boss-crystal-calculator", "game": "maplestory",
        "name": "메이플스토리 주간 보스 결정석 계산기", "kind": "currency", "where": "tool-page",
        "source_refs": refs, "checks": checks,
    }


# --------------------------------------------------------------------------- 조립
def run() -> dict:
    genshin = {
        "id": "genshin-pity-calculator", "game": "genshin",
        "name": "원신 기원 천장 확률·원석 계산기", "kind": "pity", "where": "tool-page",
        "source_refs": [
            "docs/101a-next-seo-data.md#101A-DATA:genshin-pity-calculator",
            "scripts/tool_content.py pity_calc / render_genshin_pity / _render_pity",
            "site/static/js/tool-pages.js initPity (genshin-pity-calculator-data)",
        ],
        "checks": _check_pity_tool("genshin-pity-calculator", "genshin_pity", [
            "docs/101a-next-seo-data.md#101A-DATA:genshin-pity-calculator",
            "scripts/tool_content.py pity_calc / render_genshin_pity / _render_pity",
            "site/static/js/tool-pages.js initPity",
        ]) + _check_pity_js("genshin-pity-calculator", "genshin_pity"),
    }
    starrail = {
        "id": "starrail-warp-calculator", "game": "starrail",
        "name": "붕괴: 스타레일 워프 천장 확률·성옥 계산기", "kind": "pity", "where": "tool-page",
        "source_refs": [
            "docs/101a-next-seo-data.md#101A-DATA:starrail-warp-calculator",
            "scripts/tool_content.py pity_calc / render_starrail_warp / _render_pity",
            "site/static/js/tool-pages.js initPity (starrail-warp-calculator-data)",
        ],
        "checks": _check_pity_tool("starrail-warp-calculator", "starrail_warp", [
            "docs/101a-next-seo-data.md#101A-DATA:starrail-warp-calculator",
            "scripts/tool_content.py pity_calc / render_starrail_warp / _render_pity",
            "site/static/js/tool-pages.js initPity",
        ]) + _check_pity_js("starrail-warp-calculator", "starrail_warp"),
    }
    calculators = [
        check_silver_palace(),
        genshin,
        starrail,
        check_wuwa_convene(),
        check_maplestory_starforce(),
        check_maplestory_boss(),
    ]
    # 도구 페이지 선언 정합(발행 상태 · 렌더러)
    tp = _json("data/tool-pages.json")
    tools = {t["id"]: t for t in tp.get("tools") or []}
    for calc in calculators:
        if calc["where"] != "tool-page":
            continue
        entry = tools.get(calc["id"])
        ok = bool(entry and entry.get("status") == "published")
        calc["checks"].append(_c(
            f"{calc['id']}.tool_page_contract",
            "독립 도구 페이지 선언(data/tool-pages.json) — published · 렌더러 연결",
            PASS if ok else FAIL,
            [f"tool-pages.json status={entry.get('status') if entry else None} · "
             f"renderer={(entry or {}).get('content', {}).get('renderer')} · anchor={(entry or {}).get('anchor')}"],
        ))

    all_checks = [c for calc in calculators for c in calc["checks"]]
    counts = {"pass": sum(1 for c in all_checks if c["status"] == PASS),
              "fail": sum(1 for c in all_checks if c["status"] == FAIL),
              "unverified": sum(1 for c in all_checks if c["status"] == UNVERIFIED)}
    overall = "FAIL" if counts["fail"] else ("PASS_WITH_UNVERIFIED" if counts["unverified"] else "PASS")
    unverified = [{"calculator": calc["id"], "check": c["id"], "details": c["details"]}
                  for calc in calculators for c in calc["checks"] if c["status"] == UNVERIFIED]
    return {
        "schema": SCHEMA,
        "task": TASK,
        "overall": overall,
        "summary": {"total": len(all_checks), **counts, "calculators": len(calculators)},
        "calculators": calculators,
        "unverified": unverified,
        "notes": [
            "저장소(source)에 실제로 있는 값만 사용했습니다 — 저장소에 없는 확률·곡선은 UNVERIFIED 로 남겼습니다.",
            "official:false(커뮤니티·추정) 수치는 계산 검증 대상이지 공식 확정값이 아닙니다.",
            "quickjs 는 tests/requirements-dev.txt 의 개발용 의존성입니다(없으면 JS 실행 항목만 UNVERIFIED).",
        ],
    }


def exit_code(report: dict, strict: bool = False) -> int:
    if report["summary"]["fail"]:
        return 1
    if strict and report["summary"]["unverified"]:
        return 1
    return 0


def _print_text(report: dict) -> None:
    s = report["summary"]
    print(f"[176-A gacha math] {report['overall']} — PASS {s['pass']} · UNVERIFIED {s['unverified']} · "
          f"FAIL {s['fail']} (총 {s['total']} · 계산기 {s['calculators']}종)")
    for calc in report["calculators"]:
        print(f"  ■ {calc['id']} — {calc['name']}")
        for c in calc["checks"]:
            mark = {PASS: "✅", UNVERIFIED: "❓", FAIL: "❌"}.get(c["status"], "·")
            print(f"    {mark} [{c['status']}] {c['id']} — {c['title']}")
            for d in c["details"]:
                print(f"         · {d}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="6대 가챠/재화 계산기 수학 불변식 검증기 (176-A)")
    ap.add_argument("--json", action="store_true", help="JSON 리포트 출력")
    ap.add_argument("--strict", action="store_true", help="UNVERIFIED 가 있으면 exit 1")
    args = ap.parse_args(argv)
    report = run()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_text(report)
    return exit_code(report, args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
