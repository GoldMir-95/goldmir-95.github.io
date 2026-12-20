#!/usr/bin/env python3
"""037-E ③ 업데이트 없는 날 — 피드 4범주 모두 0건 처리 (QuickJS) + 피드 신선도 배지.

    python3 tests/037e/verify_feed_empty_037e.py
    NEXA_ROOT=/workspace/work/037e-before python3 tests/037e/verify_feed_empty_037e.py  # 수정 전 실패 재현

실제 피드의 4범주(확인):
  - 상태 범주 4: 진행 중 · 예정 · 종료 · 적용 완료 (stateText 의 네 갈래)
  - 구분 범주 4: 패치 · 출시 · 밸런스 · 이벤트
확인 항목
  A. 평소(차트 있음): 조용한 날 블록 숨김, 4범주 건수 합 = 전체 카드 수
  B. 필터로 0건: ‘필터 때문에 0건 — 업데이트가 없는 날이 아님’으로 구분, 한 줄 + 버튼 하나로 접기/펼치기
  C. 진짜 0건(해당 없음): ITEMS 가 비었을 때 ‘0건(해당 없음)’ 한 줄 + 버튼 하나로 접기/펼치기,
     가짜 긴급함 없음, 기존 빈 안내와 중복되지 않음
  D. 미확인: 데이터 확인 안 됨 / 저장 읽기 실패는 0건과 다른 ‘미확인’ 문구로 구분
  E. 피드 신선도: 확인 시각 7일 초과 → 카드에 확인 필요 + 공식 링크(있으면)/공식 링크 없음(확인 필요)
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
ANCHOR = "/* ================================================================ 날짜 도우미 */"


def ms(y: int, mo: int, d: int, h: int, mi: int = 0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def feed_ctx_empty_items(now_ms: int, fail_keys=()):
    """ITEMS 를 비운 상태로 피드 스크립트를 실행합니다(업데이트가 하나도 없는 날 재현)."""
    script = H.inline_script(H.PAGES["feed"])
    if ANCHOR not in script:
        raise SystemExit("피드 스크립트에서 ITEMS 뒤 앵커를 찾지 못했습니다")
    script = script.replace(ANCHOR, "ITEMS.length = 0;\n" + ANCHOR, 1)
    ctx = H.new_ctx(now_ms, {}, shared=False)
    for k in fail_keys:
        ctx.eval("__failGet[%s] = true;" % json.dumps(k))
    ctx.eval(script)
    return ctx


def quiet(ctx):
    try:
        return json.loads(ctx.eval("JSON.stringify(window.__NEXAFEED__.getQuiet())"))
    except Exception:
        return {"hidden": None, "kind": "", "tag": "", "msg": "", "detailHidden": None,
                "detailHtml": "", "btnText": "", "btnExpanded": None, "storageReadError": False}


def empty_info(ctx):
    try:
        return json.loads(ctx.eval("JSON.stringify(window.__NEXAFEED__.getEmptyInfo())"))
    except Exception:
        return None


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

    # ---------------- A. 평소 ----------------
    ctx = H.feed_ctx(ms(2026, 12, 20, 0, 2), {})
    info = empty_info(ctx)
    q = quiet(ctx)
    ok(info is not None and info.get("kind") == "has-items", "[A] 평소에는 has-items", str(info and info.get("kind")))
    st = (info or {}).get("status", {})
    ok(set(st.keys()) == {"ongoing", "soon", "ended", "done"} and sum(st.values()) == 16,
       "[A] 네 상태 범주(진행 중·예정·종료·적용 완료) 합 = 16건", str(st))
    tc = (info or {}).get("types", {})
    ok(set(tc.keys()) == {"patch", "release", "balance", "event"} and sum(tc.values()) == 16,
       "[A] 네 구분 범주(패치·출시·밸런스·이벤트) 합 = 16건", str(tc))
    ok(q.get("hidden") is True, "[A] 평소에는 조용한 날 블록 숨김")
    ok(H.hidden_of(ctx, "feed-empty") is True, "[A] 평소에는 빈 안내 숨김")
    ok(H.html_of(ctx, "feed-groups").count("<article class=\"fd") == 16, "[A] 카드 16장 렌더")

    # ---------------- B. 필터로 0건 ----------------
    ctx.eval("window.__NEXAFEED__.setQuery('zzzzzz');")
    info = empty_info(ctx)
    q = quiet(ctx)
    ok(info and info.get("kind") == "filtered", "[B] 필터로 0건은 filtered로 구분", str(info and info.get("kind")))
    ok(q["hidden"] is False and q["kind"] == "filtered", "[B] 필터 0건 블록 표시")
    ok(q["tag"] == "필터로 0건", "[B] 태그 ‘필터로 0건’", q["tag"])
    ok("필터 때문에" in q["msg"] and "업데이트가 없는 날이 아닙니다" in q["msg"], "[B] 필터 0건 문구 구분", q["msg"])
    ok(q["detailHidden"] is True and q["btnText"] == "펼치기" and q["btnExpanded"] == "false",
       "[B] 기본은 한 줄 + 버튼 하나(접힘)", str((q["detailHidden"], q["btnText"], q["btnExpanded"])))
    ok(H.hidden_of(ctx, "feed-empty") is False, "[B] 기존 필터 안내(초기화 버튼) 함께 표시")
    H.click_stub(ctx, "feed-quiet-toggle")
    q = quiet(ctx)
    ok(q["detailHidden"] is False and q["btnText"] == "접기" and q["btnExpanded"] == "true",
       "[B] 버튼 하나로 펼치기(접기로 전환)", str((q["detailHidden"], q["btnText"])))
    d = q["detailHtml"]
    ok("진행 중 <b>0</b>건" in d and "예정 <b>0</b>건" in d and "종료 <b>0</b>건" in d and "적용 완료 <b>0</b>건" in d,
       "[B] 펼친 상세에 네 상태 범주 0건")
    ok("패치 <b>0</b>건" in d and "출시 <b>0</b>건" in d and "밸런스 <b>0</b>건" in d and "이벤트 <b>0</b>건" in d,
       "[B] 펼친 상세에 네 구분 범주 0건")
    ok("적용 중인 필터" in d and "검색" in d, "[B] 펼친 상세에 적용 중인 필터 안내", d[-160:])
    H.click_stub(ctx, "feed-quiet-toggle")
    q = quiet(ctx)
    ok(q["detailHidden"] is True and q["btnText"] == "펼치기" and q["btnExpanded"] == "false",
       "[B] 다시 접기")

    # ---------------- C. 진짜 0건 (업데이트 없는 날) ----------------
    ctx_q = feed_ctx_empty_items(ms(2026, 12, 20, 0, 2))
    info = empty_info(ctx_q)
    q = quiet(ctx_q)
    ok(info and info.get("kind") == "quiet", "[C] 업데이트 0건은 quiet(해당 없음)로 구분", str(info and info.get("kind")))
    ok(q["hidden"] is False and q["kind"] == "quiet", "[C] 0건 블록 표시")
    ok(q["tag"] == "0건 · 해당 없음", "[C] 태그 ‘0건 · 해당 없음’", q["tag"])
    ok(q["msg"] == "등록된 업데이트가 없습니다 — 0건(해당 없음).", "[C] 한 줄 안내", q["msg"])
    ok(q["detailHidden"] is True and q["btnText"] == "펼치기", "[C] 기본 접힘 + 버튼 하나")
    page_src = H.page_source("site/extra/feed/index.html")
    m_block = re.search(r'<div class="fd-quiet"[^>]*id="feed-quiet"[\s\S]*?</div>\s*</div>', page_src)
    static_block = m_block.group(0) if m_block else ""
    ok(static_block.count("<button") == 1 and "feed-quiet-toggle" in static_block,
       "[C] 조용한 날 블록의 버튼은 접기 버튼 하나뿐", str(static_block.count("<button")))
    ok(H.hidden_of(ctx_q, "feed-empty") is True, "[C] 기존 빈 안내와 중복되지 않음")
    ok(H.html_of(ctx_q, "feed-groups") == "", "[C] 카드 0장")
    block = static_block + q["msg"]
    ok(not any(w in block for w in ("급해", "서둘러", "마감 임박", "data-u=\"urgent\"")), "[C] 가짜 긴급함 없음")
    H.click_stub(ctx_q, "feed-quiet-toggle")
    q = quiet(ctx_q)
    ok(q["detailHidden"] is False and q["btnText"] == "접기" and q["btnExpanded"] == "true",
       "[C] 버튼 하나로 펼치기/접기 동작")
    for frag in ("진행 중 <b>0</b>건", "예정 <b>0</b>건", "종료 <b>0</b>건", "적용 완료 <b>0</b>건",
                 "패치 <b>0</b>건", "출시 <b>0</b>건", "밸런스 <b>0</b>건", "이벤트 <b>0</b>건"):
        ok(frag in q["detailHtml"], f"[C] 상세에 {frag.split(' <')[0]} 0건")
    ok("필터나 오류 때문이 아니므로 업데이트가 없는 날입니다" in q["detailHtml"],
       "[C] 0건(해당 없음) 근거 설명", q["detailHtml"][-180:])

    # ---------------- D. 미확인 — 데이터 확인 안 됨 / 저장 읽기 실패 ----------------
    try:
        kind_data = json.loads(ctx.eval("JSON.stringify(window.__NEXAFEED__.classifyEmpty([], null))"))
    except Exception:
        kind_data = {"kind": "", "tag": "", "msg": ""}
    ok(kind_data["kind"] == "unverified" and kind_data["tag"] == "미확인", "[D] 데이터 없음 → 미확인", str(kind_data["kind"]))
    ok("데이터를 확인하지 못해" in kind_data["msg"] and "0건" in kind_data["msg"] and "단정할 수 없" in kind_data["msg"],
       "[D] 데이터 확인 안 됨 문구", kind_data["msg"])

    ctx_u = feed_ctx_empty_items(ms(2026, 12, 20, 0, 2), fail_keys=["nexa:feed:filters:v1"])
    info_u = empty_info(ctx_u)
    q_u = quiet(ctx_u)
    ok(q_u["storageReadError"] is True, "[D] 저장소 읽기 실패 감지")
    ok(info_u and info_u.get("kind") == "unverified", "[D] 저장 읽기 실패 → 미확인", str(info_u and info_u.get("kind")))
    ok(q_u["hidden"] is False and q_u["tag"] == "미확인" and "저장된 설정을 읽지 못해" in q_u["msg"],
       "[D] 저장 읽기 실패 미확인 문구", q_u["msg"])
    H.click_stub(ctx_u, "feed-quiet-toggle")
    q_u = quiet(ctx_u)
    ok("저장 읽기 실패" in q_u["detailHtml"] and "0건(해당 없음)으로 단정하지 않습니다" in q_u["detailHtml"],
       "[D] 저장 읽기 실패 상세에 0건과 구분하는 설명")

    # ---------------- E. 피드 신선도 (확인 필요) ----------------
    # 2026-12-20 재확인(042-E)으로 p-code·s-maint checked 가 12-20 14:50 KST 로 갱신되어,
    # 12-24 00:00 기준 7일을 넘긴 항목은 12-16 10:00 확인 8건만 남습니다.
    ctx_f = H.feed_ctx(ms(2026, 12, 24, 0, 0), {})
    try:
        fr = json.loads(ctx_f.eval("JSON.stringify(window.__NEXAFEED__.getFreshness ? window.__NEXAFEED__.getFreshness() : [])"))
    except Exception:
        fr = []
    stale_ids = {f["id"] for f in fr if f["stale"]}
    ok(len(stale_ids) == 8, "[E] 12-24 00:00 — 12-16 확인 8건만 확인 필요(12-17·12-20 확인은 아직 신선)", str(len(stale_ids)))
    ok("t-patch" not in stale_ids and "arc-2100" in stale_ids and "s-maint" not in stale_ids, "[E] 체크 시각별 경과 판정")

    ctx_f2 = H.feed_ctx(ms(2026, 12, 24, 9, 21), {})
    groups = H.html_of(ctx_f2, "feed-groups")
    ok(groups.count('class="fd-stale"') >= 14, "[E] 12-24 09:21 — 확인 필요 배지 14건 이상", str(groups.count('class="fd-stale"')))
    tp = ""
    sm = ""
    ar = ""
    for m in re.finditer(r'<article class="fd[^"]*" data-id="([^"]+)"[^>]*>(.*?)</article>', groups, re.S):
        if m.group(1) == "t-patch":
            tp = m.group(0)
        if m.group(1) == "s-maint":
            sm = m.group(0)
        if m.group(1) == "a-release":
            ar = m.group(0)
    ok(tp and "확인 필요" in tp and 'class="fd-official"' in tp and "teamfighttactics.leagueoflegends.com" in tp,
       "[E] t-patch — 확인 필요 + 데이터에 있는 공식 링크", tp[:120])
    ok(sm and "확인 필요" not in sm and 'class="fd-official"' not in sm,
       "[E] s-maint — 12-20 재확인으로 12-24에는 아직 신선(확인 필요 없음)", sm[:120])
    ok(ar and 'class="fd-official"' in ar and "playstation.com" in ar,
       "[E] a-release — 데이터에 있는 공식(PlayStation.Blog) 링크", ar[:120])

    # 12-28 09:21 이면 12-20 확인 s-maint 도 7일이 지나 확인 필요가 되고, 비공식 출처만 있어 '공식 링크 없음(확인 필요)'으로 정직 표기합니다.
    ctx_f3 = H.feed_ctx(ms(2026, 12, 28, 9, 21), {})
    groups3 = H.html_of(ctx_f3, "feed-groups")
    sm3 = ""
    for m in re.finditer(r'<article class="fd[^"]*" data-id="([^"]+)"[^>]*>(.*?)</article>', groups3, re.S):
        if m.group(1) == "s-maint":
            sm3 = m.group(0)
    ok(sm3 and "확인 필요" in sm3 and "공식 링크 없음(확인 필요)" in sm3 and 'class="fd-official"' not in sm3,
       "[E] s-maint(비공식 출처만) — 12-28 확인 필요 + 공식 링크 없음 정직 표기", sm3[:120])

    # 공식 링크로 쓰인 URL 은 모두 데이터에 이미 있는 출처 URL 이어야 함
    src_html = H.page_source("site/extra/feed/index.html")
    existing_urls = set(re.findall(r'u: "([^"]+)"', src_html))
    for m in re.finditer(r'class="fd-official"[^>]*href="([^"]+)"', groups):
        ok(m.group(1) in existing_urls, f"[E] 공식 링크가 데이터의 기존 URL: {m.group(1)[:60]}")

    # 페이지 안내 문구
    page = H.page_source("site/extra/feed/index.html")
    ok("7일" in page and "확인 필요" in page and "공식 링크 없음(확인 필요)" in page, "[E] 피드 안내 문구에 7일·확인 필요 규칙")
    ok("업데이트가 없는 날" in page, "[E] 피드 정적 HTML에 업데이트 없는 날 안내 블록 존재")

    print()
    if problems:
        print(f"[037-E 피드 업데이트 없는 날] 실패 {len(problems)}건 / 검사 {checks}건")
        return 1
    print(f"[037-E 피드 업데이트 없는 날] 통과 {checks}건 — 4범주 0건/필터/미확인 구분·접기·신선도 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
