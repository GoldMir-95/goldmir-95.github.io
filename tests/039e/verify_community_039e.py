#!/usr/bin/env python3
"""039-E ③ 정보에서 커뮤니티로 — QuickJS(실제 페이지 인라인 스크립트)+정적 HTML 검증.

    python3 tests/039e/verify_community_039e.py
    NEXA_ROOT=/workspace/work/039e-before python3 tests/039e/verify_community_039e.py

확인 항목
  A. 허용 4개 페이지 도구·FAQ 하단에 ‘이 정보, 내 상황에선?’ 맥락 카드
  B. 유형 3종(질문 / 정보 정정 / 한 줄 팁) 선택·현재 맥락 선택·초안 생성
  C. 가짜 게시글 금지 — 글 수·작성자·댓글 수를 지어내지 않음
  D. 실제 연결 경로 — giscus(저장소 GitHub Discussions) 실제 설정과 안내 링크
  E. ‘정보 정정’ 유형은 비공개 정정 제보 양식으로 이어짐(정정 접수 기능과 연결)
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__import__("os").environ.get("NEXA_ROOT") or HERE.parents[1])
sys.path.insert(0, str(ROOT / "tests" / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def ms(y, mo, d, h, mi=0):
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def j(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


def section_html(src: str, sec_id: str) -> str:
    m = re.search(r'<section[^>]*\bid="' + re.escape(sec_id) + r'"[^>]*>(.*?)</section>', src, re.S)
    return m.group(1) if m else ""


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond, msg, detail=""):
        nonlocal checks
        checks += 1
        if not cond:
            line = msg + ((" — " + str(detail)) if detail else "")
            problems.append(line)
            print("FAIL " + line)
        else:
            print("PASS " + msg)

    now = ms(2026, 12, 20, 2, 55)
    pages = ("codes", "calendar", "feed", "my")
    builders = {"codes": H.codes_ctx, "calendar": H.calendar_ctx, "feed": H.feed_ctx, "my": H.my_ctx}
    ctxs = {pid: builders[pid](now, {}) for pid in pages}
    api_ok = {pid: ctxs[pid].eval("typeof window.__NEXA039__") == "object" for pid in pages}
    if not all(api_ok.values()):
        for pid in pages:
            ok(api_ok[pid], f"[A] {pid}: 039-E 커뮤니티 API 존재")
        print("\n[039-E 커뮤니티] 수정 전/누락 페이지 — 실패 %d건 / 검사 %d건" % (len(problems), checks))
        return 1

    expected_types = {"question": "질문", "correction": "정보 정정", "tip": "한 줄 팁"}
    for pid in pages:
        src = (ROOT / f"site/extra/{pid}/index.html").read_text(encoding="utf-8")
        comm = section_html(src, "comm-card")
        ok(bool(comm) and "이 정보, 내 상황에선?" in comm, f"[A] {pid}: ‘이 정보, 내 상황에선?’ 맥락 카드")
        ok('data-comm-type="question"' in comm and 'data-comm-type="correction"' in comm and 'data-comm-type="tip"' in comm and
           ">질문<" in comm and ">정보 정정<" in comm and ">한 줄 팁<" in comm,
           f"[B] {pid}: 유형 3종 버튼(질문 / 정보 정정 / 한 줄 팁)")
        ok('id="comm-target"' in comm and 'id="comm-text"' in comm and 'id="comm-build"' in comm and 'id="comm-draft"' in comm and 'id="comm-to-corr"' in comm,
           f"[B] {pid}: 현재 맥락 선택·한 줄 입력·초안 만들기·정정 제보 전환 요소")
        # 위치: 페이지 도구/안내 본문(</main></div>) 뒤, footer 앞
        pos_main_end = src.find("</main>")
        pos_comm = src.find('id="comm-card"')
        pos_footer = src.find('<footer class="foot">')
        ok(pos_main_end > -1 and pos_comm > pos_main_end and pos_footer > pos_comm,
           f"[A] {pid}: 맥락 카드는 본문 도구·FAQ 아래(본문 뒤·푸터 앞)에 배치", f"{pos_main_end} < {pos_comm} < {pos_footer}")

        # C. 가짜 게시글 금지
        card_text = re.sub(r"<[^>]+>", " ", comm)
        card_text = re.sub(r"\s+", " ", card_text)
        ok("지어내지 않습니다" in card_text and "게시글 수·작성자·댓글 수를 만들어 표시하지 않으며" in card_text,
           f"[C] {pid}: 게시글·작성자·댓글 수를 지어내지 않는다고 명시")
        fake_patterns = [
            r"댓글\s*\d+\s*(개|건)?", r"\d+\s*(개|건)?의?\s*댓글", r"게시글\s*\d+\s*(개|건)",
            r"작성자\s*[:：]", r"조회\s*\d+", r"좋아요\s*\d+", r"답글\s*\d+", r"회원\s*\d+명"
        ]
        fake_hits = [p for p in fake_patterns if re.search(p, card_text)]
        ok(not fake_hits, f"[C] {pid}: 가짜 글 수·작성자·댓글 수·조회수 표기 없음", str(fake_hits))
        ok('data-fake' not in comm and "sample-comment" not in comm and "테스트 댓글" not in comm,
           f"[C] {pid}: 가짜 댓글/게시글 목업 없음")

        # D. giscus 실제 설정
        giscus = section_html(src, "nx-giscus")
        ok('src="https://giscus.app/client.js"' in giscus, f"[D] {pid}: giscus 클라이언트 실제 삽입")
        for attr in ('data-repo="GoldMir-95/goldmir-95.github.io"', 'data-repo-id="R_kgDOWTwN6g"',
                     'data-category="General"', 'data-category-id="DIC_kwDOWTwN6s4DNiDc"',
                     'data-mapping="pathname"', 'data-lang="ko"'):
            ok(attr in giscus, f"[D] {pid}: giscus 설정 {attr.split('=')[0]}")
        ok('https://github.com/GoldMir-95/goldmir-95.github.io/discussions' in giscus and 'id="comm-giscus-jump"' in comm and 'href="#nx-giscus"' in comm,
           f"[D] {pid}: 커뮤니티 이동 동선(giscus 댓글 앵커·GitHub Discussions 링크)")

        # E. API · 유형 · 맥락 목록
        ctx = ctxs[pid]
        ok(j(ctx, "window.__NEXA039__.comm.TYPES") == expected_types, f"[B] {pid}: 유형 3종 데이터(질문/정보 정정/한 줄 팁)")
        contexts = j(ctx, "window.__NEXA039__.comm.contexts()")
        ok(len(contexts) >= 2 and contexts[0]["id"] == "" and "페이지 전체" in contexts[0]["title"] or
           (len(contexts) >= 2 and contexts[0]["id"] == "" and "현재 화면" in contexts[0]["title"]),
           f"[B] {pid}: 현재 맥락 목록(페이지 전체 + 항목)", f"{len(contexts)}개 {contexts[0] if contexts else None}")
        if pid == "codes":
            ok(any(c["id"] == "silver:SILVERPALACE1214" for c in contexts), "[B] codes: 코드 항목이 맥락 선택지에 포함")
        if pid == "calendar":
            ok(any(c["id"] == "g-maint" for c in contexts) and any(c["id"] == "g-quest" for c in contexts),
               "[B] calendar: 일정 ID(g-maint, g-quest)가 맥락 선택지에 포함")
        if pid == "feed":
            ok(any(c["section"] == "feed-item" for c in contexts), "[B] feed: 피드 항목 맥락 선택지")
        if pid == "my":
            ids = {c["id"] for c in contexts}
            ok({"recent-tools", "advisor", "tasks", "roster", "codes"} <= ids, "[B] my: MY 영역(최근 도구·비서·숙제·파티·쿠폰·일정) 맥락 선택지", str(sorted(ids)))

    # ---------------------------------------------------------------- 초안 생성
    ctx = ctxs["calendar"]
    cal_ctx = {"page": "/calendar/", "target_title": "원신 · 원신 7.3 「그녀가 사랑한 세상」 업데이트 점검",
               "item_id": "g-maint", "item_title": "원신 · 원신 7.3 「그녀가 사랑한 세상」 업데이트 점검", "filter": "genshin"}
    for ty, label in expected_types.items():
        d = ctx.eval("window.__NEXA039__.comm.buildDraft(%s, %s, %s)" % (
            json.dumps(ty), json.dumps(cal_ctx, ensure_ascii=False), json.dumps("내 상황 문장입니다.", ensure_ascii=False)))
        ok(d.startswith("[" + label + "]") and "페이지: /calendar/" in d and "대상 항목: 원신 · 원신 7.3" in d and "(g-maint)" in d and
           "적용 필터: genshin" in d and d.endswith("내 상황 문장입니다."),
           f"[B] 초안({label}) — 유형·페이지·항목 ID/제목·필터·내용 포함", d[:100].replace("\n", " | "))
    d_empty = ctx.eval("window.__NEXA039__.comm.buildDraft('question', %s, '')" % json.dumps(cal_ctx, ensure_ascii=False))
    ok("(내 상황을 한 줄로 적어 주세요)" in d_empty, "[B] 내용 없이 초안을 만들면 정직한 빈 자리 안내")
    d_corr = ctx.eval("window.__NEXA039__.comm.buildDraft('correction', %s, '')" % json.dumps(cal_ctx, ensure_ascii=False))
    ok("(정정할 내용을 적어 주세요)" in d_corr, "[B] 정보 정정 초안 안내 문구")
    d_tip = ctx.eval("window.__NEXA039__.comm.buildDraft('tip', %s, '')" % json.dumps(cal_ctx, ensure_ascii=False))
    ok("(한 줄 팁을 적어 주세요)" in d_tip, "[B] 한 줄 팁 초안 안내 문구")

    # ---------------------------------------------------------------- UI 상호작용(가짜 target 으로 위임 클릭 발화)
    ctx = ctxs["feed"]
    fa = j(ctx, "window.__NEXA039__.comm.contexts()")
    ok(len(fa) >= 2, "[B] feed 맥락 목록 준비")
    # 1) 정보 정정 유형 클릭 -> 정정 제보로 접수 버튼 표시 + aria-pressed
    res = ctx.eval(r"""
    (function(){
      var el = { _a: {"data-comm-type": "correction"},
        getAttribute: function(k){ return this._a[k] === undefined ? null : this._a[k]; },
        hasAttribute: function(k){ return this._a[k] !== undefined; } };
      var t = { closest: function(sel){ return sel === "[data-comm-type]" ? el : null; } };
      __fireDoc("click", { target: t, preventDefault: function(){} });
      return (__els["comm-to-corr"] || {}).hidden;
    })()
    """)
    ok(res is False, "[E] 유형 ‘정보 정정’ 선택 시 ‘정정 제보로 접수’ 버튼 표시", str(res))
    # 2) 맥락 선택 + 내용 입력 + 초안 만들기
    ctx.eval("document.getElementById('comm-text'); document.getElementById('comm-draft'); __els['comm-target'].value = '1'; __els['comm-text'].value = '이 항목은 출처가 빠져 있어요.';")
    res2 = ctx.eval(r"""
    (function(){
      var el = { _a: {}, getAttribute: function(){ return null; }, hasAttribute: function(){ return false; } };
      var t = { closest: function(sel){ return sel === "[data-comm-build]" ? el : null; } };
      __fireDoc("click", { target: t, preventDefault: function(){} });
      return JSON.stringify({ hidden: (__els["comm-draft"] || {}).hidden, text: (__els["comm-draft"] || {}).textContent || "" });
    })()
    """)
    d2 = json.loads(res2)
    ok(d2["hidden"] is False and d2["text"].startswith("[정보 정정]") and "페이지: /feed/" in d2["text"] and "이 항목은 출처가 빠져 있어요." in d2["text"],
       "[B] ‘초안 만들기’ 클릭 시 유형·현재 맥락·내용이 붙은 초안 표시", d2["text"][:90].replace("\n", " | "))
    # 3) ‘정정 제보로 접수’ 클릭 -> 정정 양식 열리고 내용·맥락 이동
    res3 = ctx.eval(r"""
    (function(){
      var el = { _a: {}, getAttribute: function(){ return null; }, hasAttribute: function(){ return false; } };
      var t = { closest: function(sel){ return sel === "[data-comm-to-corr]" ? el : null; } };
      __fireDoc("click", { target: t, preventDefault: function(){} });
      return JSON.stringify({
        formHidden: (__els["corr-form"] || {}).hidden,
        msg: (__els["corr-message"] || {}).value || "",
        corrTarget: (__els["corr-target"] || {}).value || ""
      });
    })()
    """)
    r3 = json.loads(res3)
    ok(r3["formHidden"] is False and "이 항목은 출처가 빠져 있어요." in r3["msg"] and r3["corrTarget"] == "1",
       "[E] ‘정보 정정’ → 비공개 정정 제보 양식으로 내용·맥락 전달", str(r3)[:120])

    print()
    if problems:
        print(f"[039-E 커뮤니티] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[039-E 커뮤니티] 통과 {checks}건 — 맥락 카드·유형 3종·가짜 게시글 없음·giscus 실제 경로·정정 제보 연결 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
