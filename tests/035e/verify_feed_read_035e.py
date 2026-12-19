#!/usr/bin/env python3
"""035-E ③ 피드 읽음 상태 · 중요 공지 배지 기간 제한 — 실제 피드 인라인 스크립트를 고정 시각에서 검증합니다.

    python3 tests/035e/verify_feed_read_035e.py

시나리오
  A. ‘중요 공지’ 배지 — 지난 출시 공지에 영구히 남지 않는다
     · 출시일 2026-12-14(silver-10/past-p-launch): 12-19·12-21(7일째)에는 중요, 12-22(8일째)부터 해제
     · 예정 출시(ananta, 2027-01-15)는 그대로 중요
     · 7일 안 예정 항목은 ‘중요 · 예정’ 유지
  B. 읽음 상태 저장·표시
     · 페이지 열기만으로는 읽음 저장 0(자동 쓰기 없음)
     · 읽음 토글 → nexa:feed:read:v1 저장(ms) · is-read 클래스·‘읽음’ 태그·aria-pressed=true
     · 새로고침(재로드) 유지 · 토글 해제 · 알 수 없는 id 무시
     · 카드 안 링크 클릭 = 읽음 처리(위임 클릭), 읽음 버튼 클릭 = 토글
     · 손상된 읽음 값 → 원본 보존 + key:backup 보관 + 안내, 새 읽음 표시로 복구
     · 저장 실패(예외·되읽음 불일치) → 상태·화면 유지 + 실패 안내
  C. 다른 탭 동기화 — 읽음 상태 변경이 즉시 반영
  D. 시각적 구분 CSS — .fd.is-read 대비 낮춤 + 색 외 문자 단서(.fd-read-tag ‘읽음’)
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
READ_KEY = "nexa:feed:read:v1"


def kst_ms(y, mo, d, h=0, mi=0, s=0) -> int:
    return int(datetime.datetime(y, mo, d, h, mi, s, tzinfo=KST).timestamp() * 1000)


def jget(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


def run() -> tuple[list[str], int, dict]:
    problems: list[str] = []
    checks = 0
    facts: dict = {}

    def ok(cond: bool, msg: str):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    # ================================================================ A. 중요 공지 기간
    # ITEMS 는 인라인 클로저 안이라 직접 접근할 수 없으므로 isImportant 에는 같은 모양의 합성 객체를 넘기고,
    # 실제 카드 HTML 은 isImportant 와 cardHTML 렌더 결과로 확인합니다.
    def important_facts(now_ms):
        c = H.feed_ctx(now_ms, {})
        return jget(c, """({
          synthWindow: window.__NEXAFEED__.isImportant({ t: "release", date: "2026-12-14T12:00", status: "done" }),
          synthAnanta: window.__NEXAFEED__.isImportant({ t: "release", date: "2027-01-15", status: "soon" }),
          synthStaleSoon: window.__NEXAFEED__.isImportant({ t: "release", date: "2026-11-01", status: "soon" }),
          synthSoonEvent: window.__NEXAFEED__.isImportant({ t: "event", date: "2026-12-22T00:59", status: "soon" }),
          groups: String(__els["feed-groups"].innerHTML)
        })""")

    # A-1. 2026-12-19 (출시 5일 뒤) — silver-10 은 아직 ‘중요 공지’
    f1 = important_facts(kst_ms(2026, 12, 19, 22, 0))
    facts["A_1219"] = {k: v for k, v in f1.items() if k != "groups"}
    ok(f1["synthWindow"] is True, "[A-1] 출시 5일째 출시 공지는 중요 공지여야 합니다")
    ok(f1["synthAnanta"] is True, "[A-1] 예정 출시는 중요 공지여야 합니다")
    ok(f1["synthStaleSoon"] is False, "[A-1] 오래 지난(status=soon) 출시 공지는 기간이 끝나면 중요 공지가 아니어야 합니다")
    ok(f1["synthSoonEvent"] is True, "[A-1] 7일 안 예정 이벤트는 ‘중요 · 예정’이어야 합니다")
    silver_block = re.search(r'<article[^>]*data-id="(?:silver-10|past-p-launch)"[^>]*>', f1["groups"])
    ok(bool(silver_block) and "is-major" in silver_block.group(0),
       "[A-1] 12-19 에는 실버 팰리스 출시 공지가 아직 중요 공지(is-major)여야 합니다")

    # A-2. 2026-12-21 (7일째 끝) — 아직 중요
    f2 = important_facts(kst_ms(2026, 12, 21, 23, 0))
    ok(f2["synthWindow"] is True, "[A-2] 출시 7일째까지는 중요 공지여야 합니다")

    # A-3. 2026-12-22 (8일째) — 지난 출시 공지의 ‘중요 공지’ 배지 해제
    f3 = important_facts(kst_ms(2026, 12, 22, 0, 0))
    facts["A_1222"] = {k: v for k, v in f3.items() if k != "groups"}
    ok(f3["synthWindow"] is False, "[A-3] 출시 8일째(2026-12-22)에는 지난 출시 공지의 중요 공지 배지가 내려가야 합니다")
    ok(f3["synthStaleSoon"] is False, "[A-3] 오래 지난 출시 공지는 중 공지가 아니어야 합니다")
    ok(f3["synthAnanta"] is True, "[A-3] 예정 출시는 여전히 중요 공지여야 합니다")
    silver_block3 = re.search(r'<article[^>]*data-id="(?:silver-10|past-p-launch)"[^>]*>', f3["groups"])
    ok(bool(silver_block3) and "is-major" not in silver_block3.group(0),
       f"[A-3] 12-22 카드에 is-major 가 남아 있습니다: {silver_block3.group(0) if silver_block3 else '카드 없음'}")
    # 12-22 에는 해당 카드 안에 ‘중요 공지’ 배지가 없어야 함
    cards3 = re.findall(r'<article.*?</article>', f3["groups"], re.S)
    silver_card3 = [c for c in cards3 if re.search(r'data-id="(?:silver-10|past-p-launch)"', c)]
    ok(bool(silver_card3) and "fd-major" not in silver_card3[0] and "중요 공지" not in silver_card3[0],
       "[A-3] 12-22 실버 팰리스 출시 카드에 ‘중요 공지’ 배지가 남아 있습니다")
    # 같은 시각에도 7일 안 예정 항목(p-code 12-22 00:59)은 ‘중요 · 예정’ 유지 → 전체 카드에 fd-major 존재
    ok('class="fd-major"' in f3["groups"], "[A-3] 7일 안 예정 항목의 중요 배지가 함께 사라졌습니다")

    # ================================================================ B. 읽음 상태
    NOW = kst_ms(2026, 12, 19, 22, 0)
    c = H.feed_ctx(NOW, {})
    has_read_api = c.eval('typeof window.__NEXAFEED__.getReadState === "function" && typeof window.__NEXAFEED__.toggleRead === "function" && typeof window.__NEXAFEED__.markRead === "function"')
    ok(bool(has_read_api), "[B] 피드에 읽음 상태 API(getReadState·toggleRead·markRead)가 없습니다")
    if not has_read_api:
        html0 = H.PAGES["feed"].read_text(encoding="utf-8")
        ok(".fd.is-read" in html0 and ".fd-read-tag" in html0, "[D] 읽음 상태 스타일/태그가 없습니다")
        return problems, checks, facts
    st0 = jget(c, "window.__NEXAFEED__.getReadState()")
    init_html = c.eval('String(__els["feed-groups"].innerHTML)')
    facts["B_initial"] = {"stored": c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})"), "read": st0["read"]}
    ok(st0["read"] == {} and st0["corrupt"] is False, f"[B] 초기 읽음 상태가 비어 있어야 합니다: {st0}")
    ok(c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})") is None,
       "[B] 페이지를 열기만 했는데 읽음 저장 키가 생겼습니다(자동 저장 금지)")
    ok("is-read" not in init_html and "fd-read-tag" not in init_html,
       "[B] 초기 카드에 읽음 표시가 있으면 안 됩니다")
    ok('class="fd-read-btn"' in init_html and 'aria-pressed="false"' in init_html,
       "[B] 카드에 읽음 표시 버튼(aria-pressed=false)이 있어야 합니다")

    # B-1. 토글 → 저장·표시
    r1 = c.eval('window.__NEXAFEED__.toggleRead("arc-2100")')
    stored1 = c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    try:
        parsed1 = json.loads(stored1)
    except Exception:
        parsed1 = {}
    html1 = c.eval('String(__els["feed-groups"].innerHTML)')
    facts["B_after_toggle"] = {"returned": r1, "stored": parsed1}
    ok(r1 is True, f"[B-1] toggleRead 반환값이 true 가 아닙니다: {r1}")
    ok(isinstance(parsed1.get("arc-2100"), (int, float)) and parsed1["arc-2100"] > 0,
       f"[B-1] nexa:feed:read:v1 에 arc-2100 시각(ms)이 저장되어야 합니다: {stored1}")
    arc_card = re.search(r'<article[^>]*data-id="arc-2100"[^>]*>.*?</article>', html1, re.S)
    ok(bool(arc_card) and "is-read" in arc_card.group(0), "[B-1] 읽은 카드에 is-read 클래스가 없습니다")
    ok(bool(arc_card) and 'class="fd-read-tag">읽음</span>' in arc_card.group(0),
       "[B-1] 읽은 카드에 ‘읽음’ 태그가 없습니다")
    ok(bool(arc_card) and 'data-read-toggle="arc-2100"' in arc_card.group(0) and
       re.search(r'data-read-toggle="arc-2100"[^>]*aria-pressed="true"', arc_card.group(0)) is not None,
       "[B-1] 읽은 카드의 읽음 버튼 aria-pressed 가 true 가 아닙니다")
    ok(bool(arc_card) and "읽음 취소" in arc_card.group(0), "[B-1] 읽은 카드 버튼 문구가 ‘읽음 취소’가 아닙니다")
    others = [x for x in re.findall(r'<article[^>]*>', html1) if "is-read" in x and 'data-id="arc-2100"' not in x]
    ok(not others, f"[B-1] 다른 카드까지 읽음으로 표시되었습니다: {others[:2]}")

    # B-2. 새로고침(재로드) 유지
    c_r = H.feed_ctx(NOW, {READ_KEY: stored1})
    ok(c_r.eval('window.__NEXAFEED__.isRead("arc-2100")') is True, "[B-2] 새로고침 후 읽음 상태가 사라졌습니다")
    ok("is-read" in c_r.eval('String(__els["feed-groups"].innerHTML)'), "[B-2] 새로고침 후 카드에 is-read 가 없습니다")

    # B-3. 토글 해제
    r2 = c.eval('window.__NEXAFEED__.toggleRead("arc-2100")')
    stored2 = c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    html2 = c.eval('String(__els["feed-groups"].innerHTML)')
    ok(r2 is False and json.loads(stored2) == {}, f"[B-3] 토글 해제 후 저장값이 {{}} 가 아닙니다: {stored2}")
    ok(c.eval('window.__NEXAFEED__.isRead("arc-2100")') is False, "[B-3] 해제 후에도 isRead 가 true 입니다")
    ok('data-id="arc-2100"' in html2 and "is-read" not in re.search(r'<article[^>]*data-id="arc-2100"[^>]*>', html2).group(0),
       "[B-3] 해제 후 카드에 is-read 가 남아 있습니다")

    # B-4. 알 수 없는 id 무시
    before_raw = c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    r3 = c.eval('window.__NEXAFEED__.toggleRead("no-such-item")')
    after_raw = c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    ok(r3 is None and before_raw == after_raw, f"[B-4] 알 수 없는 id 토글이 저장값을 바꿨습니다: {before_raw} → {after_raw}")

    # B-5. markRead · 링크 클릭 위임 · 읽음 버튼 클릭 위임
    m1 = c.eval('window.__NEXAFEED__.markRead("lol-2624")')
    m2 = c.eval('window.__NEXAFEED__.markRead("lol-2624")')  # 멱등
    m3 = c.eval('window.__NEXAFEED__.markRead("no-such-item")')
    ok(m1 is True and m2 is True, f"[B-5] markRead 반환값 오류: {m1}, {m2}")
    ok(c.eval('window.__NEXAFEED__.isRead("lol-2624")') is True, "[B-5] markRead 가 상태에 반영되지 않았습니다")
    # markRead 는 목록을 다시 그리지 않으므로 필터 변경(재렌더) 뒤 카드에도 반영되는지 확인
    c.eval('window.__NEXAFEED__.setType("all")')
    html5 = c.eval('String(__els["feed-groups"].innerHTML)')
    ok("is-read" in re.search(r'<article[^>]*data-id="lol-2624"[^>]*>', html5).group(0),
       "[B-5] markRead 뒤 재렌더 카드에 is-read 가 없습니다")

    # 클릭 위임 — 카드 안 링크 클릭 = 읽음
    c.eval("""
    (function () {
      var box = __els["feed-groups"];
      var handlers = box._h.click || [];
      function fire(kind, id) {
        var card = { getAttribute: function (k) { return k === "data-id" ? id : null; } };
        var target = { closest: function (sel) {
          if (sel === "article.fd") return card;
          if (sel === ".fd-read-btn") return kind === "btn" ? {} : null;
          if (sel === "a") return kind === "link" ? {} : null;
          return null;
        } };
        handlers.forEach(function (fn) { fn({ target: target, preventDefault: function () {} }); });
      }
      window.__fireCardClick = fire;
    })();
    """)
    ok(c.eval('(__els["feed-groups"]._h.click || []).length') >= 1, "[B-5] 피드 카드 클릭 위임 핸들러가 없습니다")
    c.eval('__fireCardClick("link", "pokemon-md")')
    ok(c.eval('window.__NEXAFEED__.isRead("pokemon-md")') is True,
       "[B-5] 카드 안 링크 클릭이 읽음으로 기록되지 않았습니다")
    ok(json.loads(c.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")).get("pokemon-md", 0) > 0,
       "[B-5] 링크 클릭 읽음이 저장되지 않았습니다")
    # 읽음 버튼 클릭 = 토글(읽음 → 해제)
    c.eval('__fireCardClick("btn", "pokemon-md")')
    ok(c.eval('window.__NEXAFEED__.isRead("pokemon-md")') is False,
       "[B-5] 읽음 버튼 클릭이 읽음을 해제하지 못했습니다")

    # B-6. 손상된 읽음 값 — 백업·원본 보존·안내, 새 읽음 표시로 복구
    c6 = H.feed_ctx(NOW, {READ_KEY: "{broken-read"})
    st6 = jget(c6, "window.__NEXAFEED__.getReadState()")
    bk6 = c6.eval(f"window.localStorage.getItem({json.dumps(READ_KEY + ':backup')})")
    raw6 = c6.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    facts["B_corrupt"] = {"corrupt": st6["corrupt"], "backup": bk6, "raw": raw6, "note": st6["noteText"]}
    ok(st6["corrupt"] is True and st6["read"] == {}, f"[B-6] 손상된 읽음 값을 손상으로 인식하지 않았습니다: {st6}")
    ok(bk6 == "{broken-read", f"[B-6] 손상 원본을 :backup 키에 보관해야 합니다: {bk6!r}")
    ok(raw6 == "{broken-read", f"[B-6] 손상 원본 키를 방문만으로 덮어썼습니다: {raw6!r}")
    ok(st6["noteHidden"] is False and "읽을 수 없어" in st6["noteText"] and ":backup" in st6["noteText"],
       f"[B-6] 손상 안내가 표시되지 않았습니다: hidden={st6['noteHidden']} text={st6['noteText']!r}")
    r6 = c6.eval('window.__NEXAFEED__.toggleRead("arc-2100")')
    st6b = jget(c6, "window.__NEXAFEED__.getReadState()")
    raw6b = c6.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})")
    ok(r6 is True and json.loads(raw6b).get("arc-2100", 0) > 0,
       f"[B-6] 손상 뒤 새 읽음 표시가 새 기록으로 저장되지 않았습니다: {raw6b}")
    ok(st6b["noteHidden"] is True, "[B-6] 저장 성공 뒤 손상/실패 안내가 숨겨지지 않았습니다")

    # 비객체 JSON·알 수 없는 id·잘못된 형식 정리
    c6c = H.feed_ctx(NOW, {READ_KEY: json.dumps(["not", "map"])})
    st6c = jget(c6c, "window.__NEXAFEED__.getReadState()")
    ok(st6c["corrupt"] is True, "[B-6] 배열 JSON 을 손상으로 처리해야 합니다")
    c6d = H.feed_ctx(NOW, {READ_KEY: json.dumps({"arc-2100": 1700000000000, "bogus-id": 5, "lol-2624": "yes"})})
    st6d = jget(c6d, "window.__NEXAFEED__.getReadState()")
    ok(set(st6d["read"].keys()) == {"arc-2100"},
       f"[B-6] 저장된 읽음 값에서 알 수 없는 id·잘못된 형식을 걸러야 합니다: {st6d['read']}")

    # B-7. 저장 실패(예외) — 상태·화면 유지 + 실패 안내
    c7 = H.feed_ctx(NOW, {})
    c7.eval(f"__failSet[{json.dumps(READ_KEY)}] = true;")
    r7 = c7.eval('window.__NEXAFEED__.toggleRead("arc-2100")')
    st7 = jget(c7, "window.__NEXAFEED__.getReadState()")
    ok(r7 is None, f"[B-7] 저장 실패 시 toggleRead 는 null 을 반환해야 합니다: {r7}")
    ok(st7["read"] == {} and c7.eval('window.__NEXAFEED__.isRead("arc-2100")') is False,
       f"[B-7] 저장 실패인데 읽음 상태가 바뀌었습니다: {st7['read']}")
    ok(st7["noteHidden"] is False and "저장하지 못했습니다" in st7["noteText"],
       f"[B-7] 저장 실패 안내가 없습니다: hidden={st7['noteHidden']} text={st7['noteText']!r}")
    ok(c7.eval(f"window.localStorage.getItem({json.dumps(READ_KEY)})") is None,
       "[B-7] 저장 실패인데 저장소에 값이 남았습니다")
    c7.eval('window.__NEXAFEED__.setType("all")')  # 재렌더해도 카드는 읽음이 아니어야 함
    ok("is-read" not in re.search(r'<article[^>]*data-id="arc-2100"[^>]*>',
                                  c7.eval('String(__els["feed-groups"].innerHTML)')).group(0),
       "[B-7] 저장 실패 뒤 카드에 is-read 가 붙었습니다")

    # B-7b. 되읽음 불일치도 실패로 처리
    c7b = H.feed_ctx(NOW, {})
    c7b.eval(f"__mismatchSet[{json.dumps(READ_KEY)}] = true;")
    r7b = c7b.eval('window.__NEXAFEED__.toggleRead("arc-2100")')
    st7b = jget(c7b, "window.__NEXAFEED__.getReadState()")
    ok(r7b is None and st7b["read"] == {} and st7b["noteHidden"] is False,
       f"[B-7b] 되읽음 불일치를 저장 실패로 처리하지 않았습니다: r={r7b} state={st7b}")

    # PR #60 이 피드 항목 ID 를 일정 ID 로 통일(uwa-40→w-maint 등)하므로 두 이름을 모두 허용합니다.
    def pick_id(ctx, candidates):
        html = ctx.eval('String(__els["feed-groups"].innerHTML)')
        for cand in candidates:
            if 'data-id="' + cand + '"' in html:
                return cand
        return candidates[0]

    # B-8. markRead 저장 실패
    c8 = H.feed_ctx(NOW, {})
    wuwa8 = pick_id(c8, ["wuwa-40", "w-maint"])
    c8.eval(f"__failSet[{json.dumps(READ_KEY)}] = true;")
    m8 = c8.eval(f'window.__NEXAFEED__.markRead({json.dumps(wuwa8)})')
    st8 = jget(c8, "window.__NEXAFEED__.getReadState()")
    ok(m8 is False and st8["read"] == {} and st8["noteHidden"] is False,
       f"[B-8] markRead 저장 실패 보호 오류: ret={m8} state={st8}")

    # ================================================================ C. 다른 탭 동기화
    c9 = H.feed_ctx(NOW, {})
    wuwa9 = pick_id(c9, ["wuwa-40", "w-maint"])
    c9.eval(f"window.localStorage.setItem({json.dumps(READ_KEY)}, JSON.stringify({{{json.dumps(wuwa9)}: 1700000000000}})); window.NexaSync.emit({json.dumps(READ_KEY)});")
    ok(c9.eval(f'window.__NEXAFEED__.isRead({json.dumps(wuwa9)})') is True,
       "[C] 다른 탭의 읽음 상태 변경이 동기화되지 않았습니다")
    ok("is-read" in re.search(r'<article[^>]*data-id="' + re.escape(wuwa9) + r'"[^>]*>',
                              c9.eval('String(__els["feed-groups"].innerHTML)')).group(0),
       "[C] 동기화된 읽음 상태가 카드에 반영되지 않았습니다")

    # ================================================================ D. CSS 시각 구분
    html = H.PAGES["feed"].read_text(encoding="utf-8")
    ok(".fd.is-read" in html, "[D] 읽음 카드 스타일(.fd.is-read)이 없습니다")
    m = re.search(r"\.fd\.is-read\s*\{[^}]*opacity\s*:\s*([0-9.]+)", html)
    ok(bool(m) and float(m.group(1)) < 1, f"[D] 읽음 카드 대비를 낮추는 opacity 규칙이 없습니다: {m.group(0) if m else None}")
    ok(".fd-read-tag" in html and "fd-read-tag\">읽음" in html,
       "[D] 색 외 문자 단서(‘읽음’ 태그)가 없습니다")
    ok('class="fd-read-btn"' in html and "aria-pressed" in html,
       "[D] 읽음 표시 버튼이 없습니다")

    return problems, checks, facts


def main() -> int:
    problems, checks, facts = run()
    if problems:
        print(f"[035-E 피드 읽음·중요 배지] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[035-E 피드 읽음·중요 배지] 통과 {checks}건 — 읽음 저장·표시·손상 백업·저장 실패 보호·동기화, 지난 출시 중요 배지 기간 해제 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
