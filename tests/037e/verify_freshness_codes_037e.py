#!/usr/bin/env python3
"""037-E ① 신선도 배지 — 코드센터(실제 인라인 스크립트, QuickJS) 검증.

    python3 tests/037e/verify_freshness_codes_037e.py
    NEXA_ROOT=/workspace/work/037e-before python3 tests/037e/verify_freshness_codes_037e.py  # 수정 전 실패 재현

확인 항목
  A. 모든 코드 카드에 기준일 배지 — 메모 날짜(공식 게시·공개·확인·발견·배포·추적기·GachaFeed·출시 후부터) 중 최신,
     메모에 날짜가 없으면 전체 페이지 점검 시각(2026-12-17 09:20 KST)
  B. 만료일 표기(‘만료 12-29’, ‘원문 표기 12-21 23:59’, 날짜 범위 12-16~12-21)는 기준일로 쓰지 않음
  C. 기준일 7일 경과 → ‘확인 필요’ + 데이터에 있는 공식 URL만 공식 링크로 연결
  D. 공식 URL이 없는 항목은 ‘공식 링크 없음(확인 필요)’ — 링크를 지어내지 않음
  E. 만료 목록 카드는 기준일만 표시(확인 필요 없음)
  F. 경계: 7일 직전 신선 / 7일 1분 경과 확인 필요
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


BASIS = {
    # 코드: 기대 기준일 (메모 날짜 / 없으면 데이터셋 점검일)
    ("silver", "SILVERPALACE1214"): "2026-12-20",
    ("silver", "JPOOH"): "2026-12-15",
    ("silver", "SP1214"): "2026-12-17",
    ("genshin", "PJ2KEBRAYSRM"): "2026-12-20",
    ("genshin", "TSARITSASCALLTOARMS"): "2026-12-17",   # 범위 12-16~12-21·만료 2027-01-16 제외 → 데이터셋 점검일
    ("genshin", "AMONGSNEZHNAYA"): "2026-12-16",
    ("genshin", "GENSHINGIFT"): "2026-12-17",
    ("genshin", "BDDXLL2RKD9S"): "2026-12-04",
    ("genshin", "QYJWFB784MFL"): "2026-11-08",
    ("genshin", "CDOF4X83H7X2"): "2026-12-17",
    ("wuwa", "WUTHERINGGIFT"): "2026-12-17",
    ("starrail", "7B4VU9SSYEVT"): "2026-12-02",
    ("starrail", "AEONAHA"): "2026-11-11",
    ("starrail", "5S6ZHRWTDNJB"): "2026-09-01",
    ("pokemon", "10M1NTRNR"): "2026-12-20",             # 12-20 확인(유효) 메모
}


def safe_basis(ctx):
    try:
        raw = ctx.eval("""JSON.stringify((function(){
            var N = window.__NEXACODES__;
            if (!N || !N.codeBasis) return null;
            var out = {};
            var live = N.liveCodes(new Date());
            live.active.concat(live.expired).forEach(function(c){
              var b = N.codeBasis(c);
              out[c.g + ':' + c.code] = { date: b.date, kind: b.kind, text: b.text, stale: N.isCodeStale(c, new Date(), b), official: N.isOfficialCodeUrl(c.src), src: c.src };
            });
            return out;
        })())""")
        v = json.loads(raw)
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def card_html(ctx, dom_id: str, uid: str) -> str:
    html = H.html_of(ctx, dom_id)
    for m in re.finditer(r'<li class="co[^"]*" data-id="' + re.escape(uid) + r'">(.*?)</li>', html, re.S):
        return m.group(0)
    return ""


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

    ctx = H.codes_ctx(ms(2026, 12, 20, 0, 2), {})
    basis = safe_basis(ctx)
    ok(len(basis) >= 35, "[A] 코드별 기준일 조회", str(len(basis)))
    for (g, code), expect in BASIS.items():
        got = basis.get(g + ":" + code, {}).get("date")
        ok(got == expect, f"[A/B] {g}:{code} 기준일 {expect}", str(got))

    # 기한 표기가 기준일을 덮지 않아야 함: 날짜만 있는 만료·UTC 원문이 더 최신이어도 무시
    ok(basis.get("pokemon:10M1NTRNR", {}).get("date") == "2026-12-20",
       "[B] 10M1NTRNR의 만료 표기(12-30)가 아니라 12-20 확인이 기준일")
    ok(basis.get("genshin:PJ2KEBRAYSRM", {}).get("date") == "2026-12-20",
       "[B] PJ2KEBRAYSRM의 만료 표기(12-29)가 아니라 12-20 GachaFeed 확인이 기준일")
    ok(basis.get("silver:SILVERPALACE1214", {}).get("date") == "2026-12-20",
       "[B] SILVERPALACE1214의 원문 만료 12-21은 기준일이 아님")

    stale_active = sorted(k for k, v in basis.items() if v["stale"] and k in {
        "genshin:BDDXLL2RKD9S", "genshin:QYJWFB784MFL", "starrail:7B4VU9SSYEVT",
        "starrail:AEONAHA", "starrail:5S6ZHRWTDNJB"})
    ok(len(stale_active) == 5, "[C] 12-20 00:02 활성 코드 중 확인 필요 5건", str(stale_active))
    for k, v in basis.items():
        active_ids = {kk for kk in basis.keys() if kk in stale_active}
        if k in active_ids:
            ok(v["official"] is False and not v["src"].startswith("https://silverpalace."),
               f"[D] {k} 공식 URL 없음 확인", v["src"])

    html = H.html_of(ctx, "co-list")
    ok(len(re.findall(r'<p class="co-fresh" data-stale="', html)) == 35, "[A] 활성 카드 35건 모두 기준일 줄 표시",
       str(len(re.findall(r'<p class="co-fresh" data-stale="', html))))
    ok('data-checked="2026-12-17 09:20 KST"' in html, "[A] 카드에 전체 페이지 점검 시각 데이터 속성")
    ok("기준일 " in html and "기준일 12-17 09:20" in html, "[A] 메모 날짜/전체 점검 시각 기준일 표시")

    # 활성 카드별 확인 필요 표시
    for uid in ["genshin:BDDXLL2RKD9S", "genshin:QYJWFB784MFL", "starrail:7B4VU9SSYEVT",
                "starrail:AEONAHA", "starrail:5S6ZHRWTDNJB"]:
        c = card_html(ctx, "co-list", uid)
        ok('data-stale="1"' in c and "확인 필요 · 기준일" in c and "공식 링크 없음(확인 필요)" in c,
           f"[C/D] {uid} 확인 필요 + 공식 링크 없음 정직 표기", c[:120])
        ok('class="fresh-link"' not in c, f"[D] {uid}에는 없는 공식 링크를 지어내지 않음")

    for uid in ["silver:SILVERPALACE1214", "genshin:AMONGSNEZHNAYA", "genshin:GENSHINGIFT", "wuwa:WUTHERINGGIFT"]:
        c = card_html(ctx, "co-list", uid)
        ok('data-stale="0"' in c and "확인 필요" not in c, f"[C] {uid} 기준 이내(확인 필요 없음)")

    # 만료 목록 카드 — 기준일만 표시, 확인 필요 없음
    dead = H.html_of(ctx, "co-dead-list")
    ok(len(re.findall(r'<p class="co-fresh" data-stale="0"', dead)) >= 1, "[E] 만료 카드 기준일 표시")
    ok('data-stale="1"' not in dead, "[E] 만료 카드에는 확인 필요 없음")
    ok("확인 필요 · 기준일" not in dead, "[E] 만료 카드 문구에 확인 필요 없음")

    # 경계: GENSHINGIFT (2026-12-17 09:20 + 7일 = 2026-12-24 09:20)
    b_before = safe_basis(H.codes_ctx(ms(2026, 12, 24, 9, 19), {}))
    b_at = safe_basis(H.codes_ctx(ms(2026, 12, 24, 9, 20), {}))
    b_after = safe_basis(H.codes_ctx(ms(2026, 12, 24, 9, 21), {}))
    ok(b_before.get("genshin:GENSHINGIFT", {}).get("stale") is False, "[F] 7일 직전(9:19) 신선")
    ok(b_at.get("genshin:GENSHINGIFT", {}).get("stale") is False, "[F] 정확히 7일(9:20) 아직 신선")
    ok(b_after.get("genshin:GENSHINGIFT", {}).get("stale") is True, "[F] 7일 1분 경과(9:21) 확인 필요")

    # 공식 URL이 있는 코드가 기준을 넘으면 공식 링크 연결
    ctx_after = H.codes_ctx(ms(2026, 12, 24, 9, 21), {})
    gs = card_html(ctx_after, "co-list", "genshin:GENSHINGIFT")
    ok('class="fresh-link"' in gs and 'href="https://genshin.hoyoverse.com/ko/gift"' in gs,
       "[C] 기준 경과한 공식 URL 코드는 공식 링크 연결", gs[:160])
    ok("공식 링크 없음" not in gs, "[C] 공식 링크가 있으면 ‘없음’ 표기 없음")

    # SILVERPALACE1214: 12-20 확인으로 기준일이 12-20이 되어 7일 경과(12-27) 전에 코드 자체가 만료(12-22 00:59)됩니다.
    # 따라서 만료 경계에서 활성 목록 → 만료 목록으로 옮겨지는지 확인합니다.
    s_before = safe_basis(H.codes_ctx(ms(2026, 12, 22, 0, 58), {}))
    s_after = safe_basis(H.codes_ctx(ms(2026, 12, 22, 1, 0), {}))
    ok(s_before.get("silver:SILVERPALACE1214", {}).get("stale") is False, "[F] 실버 코드 만료 직전(12-22 00:58) 신선")
    ctx_s = H.codes_ctx(ms(2026, 12, 22, 1, 0), {})
    ok(card_html(ctx_s, "co-list", "silver:SILVERPALACE1214") == "", "[F] 실버 코드 만료(12-22 01:00) 후 활성 목록에서 제거")
    dead_html = H.html_of(ctx_s, "co-dead-list")
    ok('data-id="silver:SILVERPALACE1214"' in dead_html, "[F] 실버 코드 만료 후 만료 목록에 표시")
    ok(s_after.get("silver:SILVERPALACE1214", {}).get("src", "").startswith("https://silverpalace.elementagames.com/"),
       "[F] 실버 코드 공식 URL 유지")

    # 정적 안내 문구
    page = H.page_source("site/extra/codes/index.html")
    ok("기준일" in page and "7일" in page and "확인 필요" in page and "공식 링크 없음(확인 필요)" in page,
       "[A] 페이지 안내 문구에 기준일·7일·공식 링크 없음 규칙")

    # 코드(word) 밖 만료 목록 포함 여부는 12-20 00:02 기준으로 확인
    ok(all(k in basis for k in ("silver:SILVERPALACE1214", "starrail:NS4DU8AAGXBP")),
       "[A] 실버 코드·스타레일 NS4DU8AAGXBP 가 같은 판정에 포함됨")
    ok(basis.get("starrail:NS4DU8AAGXBP", {}).get("date") == "2026-12-20",
       "[A] NS4DU8AAGXBP 만료(12-02) 메모에 12-20 확인 기록")

    print()
    if problems:
        print(f"[037-E 코드센터 신선도] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[037-E 코드센터 신선도] 통과 {checks}건 — 기준일 산정·7일 경과·공식 링크/없음 정직 표기 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
