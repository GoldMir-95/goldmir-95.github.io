#!/usr/bin/env python3
"""037-E ② 마감 우선순위 — MY ‘지금 챙길 우선순위(오늘 할 일)’ 정렬·근거 표시 (QuickJS).

    python3 tests/037e/verify_priority_my_037e.py
    NEXA_ROOT=/workspace/work/037e-before python3 tests/037e/verify_priority_my_037e.py  # 수정 전 실패 재현

확인 항목
  A. 정렬 기준 안내 — ① 마감 임박 → ② 날짜만 있는 일정(시각 미확인) → ③ 관심 게임 순서 → ④ 짧은 행동 순
  B. ① 마감 임박: 48시간 안 코드 만료·점검 시작·일일/주간 초기화 → 마감 가까운 순
  C. ② 날짜만 있는 일정: ‘시각 미확인’ 표기, ① 다음·③ 앞에 배치
  D. ③ 관심 게임 순서: 즐겨찾기 순서(nexa:favs:v1)대로 정렬
  E. ④ 짧은 행동 순: 같은 단계·같은 관심 순위에서는 적은 항목(코드 복사 1탭 → 숙제 4개 → 주간 2개 …) 먼저
  F. 항목마다 우선순위 라벨(.my-prio)과 근거 문장(우선순위 근거)이 표시됨
  G. 개요 요약 목록·‘지금 뭐부터 할까?’ 답변에도 우선순위 라벨/기준이 표시됨
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / ".." / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def favs_raw(slugs):
    return json.dumps([{"slug": s} for s in slugs], ensure_ascii=False)


def parse_actions(html: str):
    out = []
    for m in re.finditer(r'<li class="my-adv-act" data-tier="(\d)" data-key="([^"]*)">(.*?)</li>', html, re.S):
        tier, key, body = int(m.group(1)), m.group(2), m.group(3)
        t = re.search(r'my-adv-title">(.*?)</p>', body)
        p = re.search(r'my-prio"[^>]*>(.*?)</em>', body)
        w = re.search(r'my-adv-prio-why">(.*?)</p>', body)
        b = re.search(r'my-dday"[^>]*>(.*?)</span>', body)
        out.append({
            "tier": tier, "key": key,
            "title": t.group(1) if t else "",
            "prio": p.group(1) if p else "",
            "why": w.group(1) if w else "",
            "badge": b.group(1) if b else "",
        })
    return out


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if not cond:
            line = msg + ((" — " + str(detail)) if detail else "")
            problems.append(line)
            print("FAIL " + line)
        else:
            print("PASS " + msg)

    # ---------------- A. 정적 안내 ----------------
    guide = H.html_block_text("site/extra/my/index.html", "adv-prio-guide")
    for kw in ("마감 임박", "시각 미확인", "관심 게임", "짧은 행동"):
        ok(kw in guide, f"[A] #adv-prio-guide에 ‘{kw}’ 포함", guide[:120])
    ov_guide = H.html_block_text("site/extra/my/index.html", "adv-ov-guide")
    ok(all(kw in ov_guide for kw in ("마감 임박", "시각 미확인", "관심 게임", "짧은 행동")),
       "[A] 개요 비서 카드 #adv-ov-guide 정렬 기준 안내", ov_guide[:120])

    # ---------------- B/C/D/F: 2026-12-16 10:00, 관심 게임 [원신, 실팰, 명조] ----------------
    ctx = H.my_ctx(ms(2026, 12, 16, 10, 0), {"nexa:favs:v1": favs_raw(["genshin", "silver-palace", "wuwa"])})
    html = H.html_of(ctx, "adv-actions")
    acts = parse_actions(html)
    keys = [a["key"] for a in acts]
    tiers = [a["tier"] for a in acts]
    by_key = {a["key"]: a for a in acts}
    # 107-A: 시점 의존(만료 임박 코드 유무·개수)을 빼고, 키 위치가 아니라 규칙으로 검증합니다.
    ok(len(acts) == 6, "[B] 상위 6건 표시", str(len(acts)))
    ok(keys[:3] == ["daily:genshin", "daily:silver-palace", "daily:wuwa"],
       "[D] 관심 게임 순서(원신→실팰→명조) 일일 항목 먼저", str(keys))
    ok(tiers == sorted(tiers) and tiers[0] == 1 and tiers[-1] == 3,
       "[B] 단계 비내림차순(① 마감 임박 → ② 시각 미확인 → ③ 관심 게임)", str(tiers))
    ok(all(k.startswith(("daily:", "code:")) for k, a in by_key.items() if a["tier"] == 1),
       "[B] 1단계에는 마감 임박(일일·48시간 안 코드)만", str(tiers))

    ok(all(a["prio"] for a in acts) and len(acts) == 6, "[F] 모든 항목에 우선순위 라벨(.my-prio)")
    a0 = acts[0] if len(acts) > 0 else {"prio": "", "why": "", "tier": -1, "key": "", "badge": "", "title": ""}
    code_act = next((a for a in acts if a["key"].startswith("code:")), None)
    w_items = [a for a in acts if a["key"].startswith("weekly:")]
    ok(a0["prio"] == "마감 임박" and "① 마감 임박" in a0["why"] and "19시간" in a0["why"],
       "[B/F] 1번 항목 근거 — 마감 임박(19시간 뒤 초기화)", a0["why"])
    if code_act:
        ok(code_act["prio"] == "마감 임박" and "코드 복사 1탭" in code_act["why"],
           "[B/F] 코드 항목 — 48시간 안 마감 임박 + 짧은 행동(복사 1탭)", code_act["why"])
    else:
        ok(True, "[B/F] 48시간 안에 만료되는 공식 코드가 없어 코드 항목 없음(현재 데이터 기준)")
    d = by_key.get("dateonly:t-patch") or a0
    ok(d["key"] == "dateonly:t-patch" and d["prio"] == "시각 미확인" and d["badge"] == "시각 미확인",
       "[C] 날짜만 있는 일정 — ‘시각 미확인’ 배지·라벨", str(d))
    ok("시각 미확인(날짜만 공지)" in d["why"] and "② 날짜만 있는 일정" in d["why"] and "롤토체스 19.2 패치" in d["title"],
       "[C] 날짜만 있는 일정 근거 문장", d["why"])
    di = acts.index(d) if d in acts else -1
    ok(d["tier"] == 2 and di > 0 and all(x["tier"] == 1 for x in acts[:di]) and all(x["tier"] >= 2 for x in acts[di:]),
       "[C] 날짜만 있는 일정은 마감 임박 다음·관심 게임 일반 항목 앞")
    ok('data-u=""' in html, "[C] 시각 미확인 항목을 긴급(urgent) 색으로 표시하지 않음")
    ok(bool(w_items) and all(a["prio"].startswith("관심 게임 ") for a in w_items) and w_items[0]["key"] == "weekly:genshin",
       "[D] 관심 게임 항목 라벨·순서", str([(a["key"], a["prio"]) for a in w_items]))
    ok("④ 짧은 행동" in a0["why"] and "숙제 4개" in a0["why"], "[F] 근거 문장에 짧은 행동(숙제 4개)")

    # ---------------- D: 관심 게임 순서를 바꾸면 순서도 바뀜 ----------------
    ctx2 = H.my_ctx(ms(2026, 12, 16, 10, 0), {"nexa:favs:v1": favs_raw(["wuwa", "genshin", "silver-palace"])})
    a2 = parse_actions(H.html_of(ctx2, "adv-actions"))
    ok([a["key"] for a in a2[:3]] == ["daily:wuwa", "daily:genshin", "daily:silver-palace"],
       "[D] 즐겨찾기 순서를 바꾸면 관심 게임 순서대로 재정렬", str([a["key"] for a in a2[:3]]))
    w2 = [a for a in a2 if a["key"].startswith("weekly:")]
    ok(bool(w2) and w2[0]["key"] == "weekly:wuwa" and w2[0]["prio"] == "관심 게임 1순위",
       "[D] 3단계(일반)에서 관심 게임 1순위가 먼저", str(w2[:2]))

    # ---------------- E: 짧은 행동 순 (관심 게임 없음 · 4게임 숙제 켬) ----------------
    tasks = json.dumps({"v": 2, "games": {"silver-palace": True, "genshin": True, "wuwa": True, "starrail": True},
                        "region": "asia", "userConfigured": True,
                        "dayKeys": {}, "weekKeys": {}, "dailyDone": {}, "weeklyDone": {}})
    ctx3 = H.my_ctx(ms(2026, 12, 20, 0, 2), {"nexa:my:tasks:v1": tasks})
    a3 = parse_actions(H.html_of(ctx3, "adv-actions"))
    daily = [a for a in a3 if a["key"].startswith("daily:")]
    weekly = [a for a in a3 if a["key"].startswith("weekly:")]
    ok(len(daily) >= 3 and daily[0]["key"] == "daily:genshin" and "숙제 4개" in daily[0]["why"],
       "[E] 관심 게임이 없을 때 일일 숙제 — 적은 항목(4개) 먼저", str([a["key"] for a in daily]))
    costs = [int(re.search(r"숙제 (\d+)개", a["why"]).group(1)) for a in daily]
    ok(costs == sorted(costs), "[E] 일일 항목 비용(숙제 개수) 오름차순", str(costs))
    ok(len(weekly) >= 2 and weekly[0]["key"] == "weekly:silver-palace" and "주간 숙제 2개" in weekly[0]["why"],
       "[E] 주간 항목은 적은 항목(2개) 먼저", str([a["key"] for a in weekly]))

    # ---------------- B: 48시간 기준 — 주간 초기화가 48시간 안이면 마감 임박 ----------------
    ctx4 = H.my_ctx(ms(2026, 12, 20, 0, 2), {"nexa:favs:v1": favs_raw(["genshin", "silver-palace", "wuwa"])})
    a4 = parse_actions(H.html_of(ctx4, "adv-actions"))
    ok(len(a4) == 6 and [a["key"] for a in a4] == ["daily:genshin", "daily:silver-palace", "daily:wuwa",
                                  "weekly:genshin", "weekly:silver-palace", "weekly:wuwa"],
       "[B/D] 12-20 00:02 — 일일(4시간 58분) 다음 주간(1일 5시간, 48시간 안) 마감 임박", str([a["key"] for a in a4]))
    ok(len(a4) == 6 and all(a["tier"] == 1 for a in a4), "[B] 주간 초기화도 48시간 안이면 마감 임박(1단계)")
    ok(len(a4) > 3 and a4[3]["prio"] == "마감 임박" and "1일 5시간" in a4[3]["why"], "[B] 주간 항목 마감 임박 근거", a4[3]["why"] if len(a4) > 3 else "")
    # 12-16 10:00(주간 115시간 남음)에는 주간이 3단계였음
    wg = next((a for a in acts if a["key"] == "weekly:genshin"), None)
    ok(wg is not None and wg["tier"] == 3, "[B] 48시간 밖 주간 초기화는 3단계", str(wg))
    # 12-20에는 7일 창 안 날짜만 있는 일정이 없어 2단계 없음
    ok(len(a4) == 6 and all(a["tier"] != 2 for a in a4), "[C] 날짜만 있는 일정이 없을 때는 2단계 항목 없음")

    # ---------------- G: 개요 요약 목록 · 답변 칩 ----------------
    ov = H.html_of(ctx, "adv-ov-list")
    ok(ov.count('<em class="my-prio"') == 3, "[G] 개요 요약 목록 3건에 우선순위 라벨", ov[:160])
    ok("마감 임박" in ov, "[G] 개요 요약 목록 라벨 내용", ov[:160])
    H.click_btn(ctx, {"data-adv-chip": "now"})
    ans = H.html_of(ctx, "adv-answer-body")
    ok("정렬 기준: ① 마감 임박" in ans and "④ 짧은 행동" in ans and "② 날짜만 있는 일정" in ans,
       "[G] ‘지금 뭐부터 할까?’ 답변에 정렬 기준 설명")
    ok(ans.count('<em class="my-prio"') == 3, "[G] 답변 목록 3건에 우선순위 라벨")

    print()
    if problems:
        print(f"[037-E MY 마감 우선순위] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[037-E MY 마감 우선순위] 통과 {checks}건 — 4단계 정렬·근거/배지·안내 표시 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
