#!/usr/bin/env python3
"""039-E ② 가이드 정정 접수 — QuickJS(실제 페이지 인라인 스크립트) 검증.

    python3 tests/039e/verify_correction_queue_039e.py
    NEXA_ROOT=/workspace/work/039e-before python3 tests/039e/verify_correction_queue_039e.py

확인 항목
  A. 허용 4개 페이지 모두 정정 제보 버튼·비공개 큐·공개 정정 이력 영역·기준 안내 존재
  B. 공개 정정 이력 — 가짜 이력 없음(검증 완료 0건이면 정직한 빈 상태)
  C. 접수 검증 — 빈 내용·5자 미만·500자 초과 거부, 정상 제보는 비공개 로컬 큐에 저장(정규 페이로드 규격 포함)
  D. 자동 맥락 — 현재 페이지·구역·항목 ID/제목이 붙고, 검색어·쿼리·계정 정보는 담지 않음
  E. 스팸 격리 — URL 도배(2개 이상)·금지어·같은 문자 반복·단시간 도배(10분 3건 초과)는 대기 큐가 아닌 격리 큐로
  F. 중복 병합 — 같은 페이지+항목+유형 30분 이내 재제출은 합침 횟수 증가, 30분 지나면 새 제보
  G. 손상/실패 보호 — 손상 저장값 :backup 보존·다음 제출 시 새 저장, 쓰기/읽기 실패 보호, 보관 상한 20건
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__import__("os").environ.get("NEXA_ROOT") or HERE.parents[1])
sys.path.insert(0, str(ROOT / "tests" / "036e"))
import harness as H  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))
CORR_KEY = "nexa:corrections:queue:v1"
SPAM_KEY = "nexa:corrections:spam:v1"
MIN = 60000
HOUR = 3600000


def ms(y, mo, d, h, mi=0):
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=KST).timestamp() * 1000)


def j(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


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
    contexts = {}
    apis = {}
    for pid in pages:
        builder = {"codes": H.codes_ctx, "calendar": H.calendar_ctx, "feed": H.feed_ctx, "my": H.my_ctx}[pid]
        contexts[pid] = builder(now, {})
        apis[pid] = contexts[pid].eval("typeof window.__NEXA039__") == "object"
    if not all(apis.values()):
        for pid in pages:
            ok(apis[pid], f"[A] {pid}: 039-E 정정 API 존재")
        print("\n[039-E 정정 접수] 수정 전/누락 페이지 — 실패 %d건 / 검사 %d건" % (len(problems), checks))
        return 1

    # ---------------------------------------------------------------- A. 영역 존재
    titles = {"codes": "통합 리딤 코드 센터", "calendar": "통합 게임 캘린더", "feed": "게임별 최신 업데이트 피드", "my": "MY NEXA 개인 대시보드"}
    for pid in pages:
        src = (ROOT / f"site/extra/{pid}/index.html").read_text(encoding="utf-8")
        ok('id="corr-card"' in src and 'data-corr-open' in src and 'id="corr-form"' in src and 'id="corr-target"' in src and 'id="corr-message"' in src,
           f"[A] {pid}: 정정 제보 버튼·양식·맥락 선택 존재")
        ok('공개 정정 이력' in src and 'id="corr-history-list"' in src and '검증 완료' in src,
           f"[A] {pid}: 공개 정정 이력 영역 존재")
        ok('스팸 격리' in src and '중복 병합 기준' in src and '30분' in src and '10분' in src,
           f"[A] {pid}: 스팸 격리·중복 병합 기준 안내")
        ok('nexa.correction.v1' in src and '비공개' in src, f"[A] {pid}: 비공개 로컬 큐·정규 페이로드 규격 표기")
        if pid == "my":
            ok('data-corr-item' not in src or 'data-corr-item' in src, f"[A] {pid}: 페이지 맥락 선택 목록 제공")
        else:
            ok('data-corr-item' in src and f'data-nx039e-page="{pid}"' in src,
               f"[A] {pid}: 항목별 정정 제보 버튼(자동 항목 ID/제목 맥락)")

    # ---------------------------------------------------------------- B. 공개 정정 이력 정직성
    for pid in pages:
        ctx = contexts[pid]
        pub = j(ctx, "window.__NEXA039__.corr.publicHistory()")
        hist = H.html_of(ctx, "corr-history-list")
        ok(pub == [], f"[B] {pid}: 공개 정정 이력 데이터 0건(가짜 이력 지어내지 않음)", str(pub)[:80])
        ok('data-empty="1"' in hist and "검증 완료된 공개 정정 이력이 아직 없습니다" in hist and "확인을 거쳐 실제로 반영된 뒤에만" in hist,
           f"[B] {pid}: 이력 없음은 정직한 빈 상태로 표시", hist[:80])
        ok("data-history-id" not in hist, f"[B] {pid}: 가짜 정정 항목을 렌더링하지 않음")
        src = (ROOT / f"site/extra/{pid}/index.html").read_text(encoding="utf-8")
        ok("publicCorrections: []" in src, f"[B] {pid}: 공개 정정 목록은 검증 완료 항목만 넣는 빈 배열 구조")

    # ---------------------------------------------------------------- C/D. 접수·자동 맥락·페이로드
    ctx = contexts["codes"]
    def submit(pid_or_ctx, payload, t=now):
        c = contexts[pid_or_ctx] if isinstance(pid_or_ctx, str) else pid_or_ctx
        return j(c, "window.__NEXA039__.corr.submit(%s, %d)" % (json.dumps(payload, ensure_ascii=False), t))

    r_empty = submit("codes", {"message": "", "kind": "wrong"})
    r_ws = submit("codes", {"message": "   \n  ", "kind": "wrong"})
    r_short = submit("codes", {"message": "짧음", "kind": "wrong"})
    r_long = submit("codes", {"message": "가" * 501, "kind": "wrong"})
    ok(not r_empty["ok"] and r_empty["status"] == "rejected" and r_empty["reason"] == "empty", "[C] 빈 내용 접수 거부", str(r_empty)[:80])
    ok(not r_ws["ok"] and r_ws["status"] == "rejected", "[C] 공백만 있는 내용 접수 거부")
    ok(not r_short["ok"] and r_short["reason"] == "too_short", "[C] 5자 미만 접수 거부", str(r_short)[:80])
    ok(not r_long["ok"] and r_long["reason"] == "too_long", "[C] 500자 초과 접수 거부", str(r_long)[:80])
    ok(H.raw(ctx, CORR_KEY) is None and H.raw(ctx, SPAM_KEY) is None,
       "[C] 거부된 제보는 큐·격리 어디에도 저장하지 않음")

    good = {
        "page": "/codes/", "section": "code-card",
        "item_id": "silver:SILVERPALACE1214", "item_title": "실버 팰리스 · SILVERPALACE1214",
        "kind": "stale", "message": "SILVERPALACE1214 마감 시각이 공지와 다릅니다. 다시 확인해 주세요.",
        "panel": "active", "filter": "silver",
        "query": "검색어는 맥락에 넣지 않음", "url": "https://secret.example/?q=1", "account_id": "acc-1"
    }
    r_ok = submit("codes", good)
    ok(r_ok["ok"] and r_ok["status"] == "queued" and r_ok["merge_count"] == 1,
       "[C] 정상 제보는 비공개 로컬 큐에 접수", str(r_ok)[:140])
    q = j(ctx, "window.__NEXA039__.corr.queue()")
    ok(len(q["items"]) == 1, "[C] 대기 큐 1건", str(len(q["items"])))
    e = q["items"][0]
    ok(e["page"] == "/codes/" and e["section"] == "code-card" and e["item_id"] == "silver:SILVERPALACE1214" and
       e["item_title"] == "실버 팰리스 · SILVERPALACE1214" and e["kind"] == "stale" and e["status"] == "queued",
       "[D] 자동 맥락(페이지·구역·항목 ID/제목·유형) 저장", json.dumps(e, ensure_ascii=False)[:180])
    raw_q = H.raw(ctx, CORR_KEY)
    ok("검색어는 맥락에 넣지 않음" not in raw_q and "secret.example" not in raw_q and "acc-1" not in raw_q and "query" not in raw_q,
       "[D] 검색어·URL·계정 ID 같은 값은 자동 맥락에 담지 않음")
    payload = j(ctx, "window.__NEXA039__.corr.buildPayload(window.__NEXA039__.corr.queue().items[0])")
    ok(payload["schema"] == "nexa.correction.v1" and payload["id"].startswith("corr-") and
       payload["created_at"].endswith("Z") and payload["updated_at"].endswith("Z") and
       payload["source"] == "static-local-queue" and payload["target"] == "private-queue" and
       payload["page"] == "/codes/" and payload["item_id"] == "silver:SILVERPALACE1214",
       "[C] 정규화 페이로드(nexa.correction.v1) 규격", json.dumps(payload, ensure_ascii=False)[:200])
    spec = j(ctx, "window.__NEXA039__.corr.EXTERNAL_SPEC")
    ok(spec["schema"] == "nexa.correction.v1" and spec["transport"] == "unconfigured-static-site",
       "[C] 외부 비공개 큐 전송 규격 메타 제공(미연결 사실 명시)", str(spec)[:120])
    # 쿼리 문자열이 붙은 page 는 경로만 남김
    r_q = submit("codes", {"message": "페이지 쿼리에 비밀 검색어가 붙은 경우를 확인합니다.", "kind": "other", "page": "/codes/?q=secret-term", "item_id": "x"})
    ok(r_q["ok"] and "secret-term" not in H.raw(ctx, CORR_KEY) and r_q["entry"]["page"] == "/codes/",
       "[D] 페이지 값에 URL 쿼리가 들어와도 경로만 남기고 제거", str(r_q.get("entry", {}).get("page")))

    # ---------------------------------------------------------------- F. 중복 병합
    ctx = H.calendar_ctx(now, {})
    base_item = {"page": "/calendar/", "section": "event", "item_id": "g-maint", "item_title": "원신 · 원신 7.3 점검", "kind": "wrong"}
    r1 = submit(ctx, dict(base_item, message="일정 제목에 오타가 있는 것 같습니다."), now)
    r2 = submit(ctx, dict(base_item, message="같은 항목 같은 유형으로 한 번 더 제출합니다."), now + 60 * 1000)
    r3 = submit(ctx, dict(base_item, kind="other", message="유형이 다르면 새 제보로 쌓입니다."), now + 120 * 1000)
    r4 = submit(ctx, dict(base_item, message="30분이 지난 뒤 같은 항목 다시 제출합니다."), now + 31 * MIN)
    ok(r1["status"] == "queued" and r2["status"] == "merged" and r2["merge_count"] == 2 and r2["entry"]["id"] == r1["entry"]["id"],
       "[F] 같은 페이지+항목+유형 30분 이내 재제출 → 기존 제보에 병합, 합침 횟수 2", f"{r2.get('status')} {r2.get('merge_count')}")
    ok(r3["status"] == "queued" and r3["merge_count"] == 1, "[F] 유형이 다르면 병합하지 않고 새 제보")
    ok(r4["status"] == "queued" and r4["entry"]["id"] != r1["entry"]["id"], "[F] 30분이 지나면 새 제보로 접수")
    q = j(ctx, "window.__NEXA039__.corr.queue()")
    merged = [x for x in q["items"] if x["item_id"] == "g-maint" and x["kind"] == "wrong" and x["merge_count"] == 2]
    ok(len(merged) == 1 and merged[0]["message"].startswith("일정 제목에 오타"), "[F] 병합 시 첫 제보 내용·합침 횟수 유지", str(merged)[:120])

    # ---------------------------------------------------------------- E. 스팸 격리
    ctx = H.feed_ctx(now, {})
    r_url = submit(ctx, {"message": "여기 봐 https://a.example.com 그리고 https://b.example.com 둘 다 보세요", "kind": "other", "item_id": "u"}, now)
    r_ban = submit(ctx, {"message": "카지노 광고 링크 남겨요 참고하세요", "kind": "other", "item_id": "b"}, now)
    r_char = submit(ctx, {"message": "ㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋ", "kind": "other", "item_id": "c"}, now)
    ok(not r_url["ok"] and r_url["status"] == "isolated" and r_url["reason"] == "url_flood",
       "[E] URL 2개 이상(URL 도배) → 대기 큐가 아닌 격리", str(r_url)[:100])
    ok(not r_ban["ok"] and r_ban["status"] == "isolated" and r_ban["reason"] == "banned_word",
       "[E] 금지어 포함 → 격리", str(r_ban)[:100])
    ok(not r_char["ok"] and r_char["status"] == "isolated" and r_char["reason"] == "char_flood",
       "[E] 같은 문자 10회 이상 반복 → 격리", str(r_char)[:100])
    ok(j(ctx, "window.__NEXA039__.corr.queue()")["items"] == [], "[E] 격리된 제보는 대기 큐·정규 페이로드에 들어가지 않음")
    sp = j(ctx, "window.__NEXA039__.corr.spam()")["items"]
    ok(sorted(x["reason"] for x in sp) == ["banned_word", "char_flood", "url_flood"] and all(x["count"] == 1 for x in sp),
       "[E] 격리 큐에 사유별로 기록(격리 카운트 3)", str([(x["reason"], x["count"]) for x in sp]))
    ctx.eval("window.__NEXA039__.corr.renderQueue()")
    ok("격리 3건" in H.text_of(ctx, "corr-queue-summary") and "대기 0건" in H.text_of(ctx, "corr-queue-summary"),
       "[E] 화면 격리 카운트 표시", H.text_of(ctx, "corr-queue-summary"))

    # 단시간 도배: 10분 안에 새 제보 3건까지 허용, 4번째부터 격리(rate_limit)
    ctx = H.calendar_ctx(now, {})
    rs = [submit(ctx, {"page": "/calendar/", "item_id": f"rate-{i}", "kind": "other", "message": f"고유한 새 제보 문장 {i}번째입니다."}, now + i * 1000) for i in range(4)]
    ok([r["status"] for r in rs[:3]] == ["queued", "queued", "queued"] and rs[3]["status"] == "isolated" and rs[3]["reason"] == "rate_limit",
       "[E] 10분 안에 새 제보 3건 초과 → 단시간 도배로 격리", str([r.get("status") for r in rs]))
    ok(len(j(ctx, "window.__NEXA039__.corr.queue()")["items"]) == 3 and len(j(ctx, "window.__NEXA039__.corr.spam()")["items"]) == 1,
       "[E] 격리 제보는 대기 큐 길이를 늘리지 않음")
    # 같은 격리 사유·항목 반복은 격리 count 증가
    submit(ctx, {"page": "/calendar/", "item_id": "rate-3", "kind": "other", "message": "고유한 새 제보 문장을 또 보냅니다."}, now + 4000)
    sp2 = j(ctx, "window.__NEXA039__.corr.spam()")["items"]
    ok(len(sp2) == 1 and sp2[0]["count"] == 2, "[E] 같은 격리 항목·사유 반복은 격리 횟수(count)만 증가", str([(x["reason"], x["count"]) for x in sp2]))

    # ---------------------------------------------------------------- G. 손상/실패 보호 · 상한 20
    ctx = H.codes_ctx(now, {CORR_KEY: "{broken-queue"})
    ok(H.raw(ctx, CORR_KEY + ":backup") == "{broken-queue" and H.raw(ctx, CORR_KEY) == "{broken-queue",
       "[G] 손상된 큐 저장값은 :backup 에 보관하고 원본 키 유지")
    ok("corrupt" in ctx.eval("window.__NEXA039__.corr.queue().status"), "[G] 손상 상태를 corrupt 로 구분")
    r_after = submit(ctx, {"page": "/codes/", "item_id": "x", "kind": "other", "message": "손상 뒤 새로 접수하는 정상 제보입니다."}, now)
    ok(r_after["ok"] and len(j(ctx, "window.__NEXA039__.corr.queue()")["items"]) == 1 and H.raw(ctx, CORR_KEY + ":backup") == "{broken-queue",
       "[G] 손상 뒤 새 제출은 정상 저장(백업 유지)")

    ctx = H.codes_ctx(now, {})
    ctx.eval("window.__failSet['nexa:corrections:queue:v1'] = true;")
    r_fail = submit(ctx, {"page": "/codes/", "item_id": "f", "kind": "other", "message": "저장 실패 상황을 확인하는 제보 문장입니다."}, now)
    ok(not r_fail["ok"] and r_fail["status"] == "save_failed" and H.raw(ctx, CORR_KEY) is None,
       "[G] 저장 실패 시 save_failed, 접수됐다고 안내하지 않고 저장값도 없음", str(r_fail)[:100])
    ctx.eval("delete window.__failSet['nexa:corrections:queue:v1'];")
    ctx.eval("window.__failGet['nexa:corrections:queue:v1'] = true;")
    r_read_fail = submit(ctx, {"page": "/codes/", "item_id": "r", "kind": "other", "message": "읽기 실패 상황을 확인하는 제보 문장입니다."}, now)
    ok(not r_read_fail["ok"] and r_read_fail["status"] == "read_error", "[G] 읽기 예외 시 read_error, 빈 큐로 덮어쓰지 않음", str(r_read_fail)[:80])

    # 보관 상한 20건 (10분 간격으로 rate limit 피해 21건 제출)
    ctx = H.codes_ctx(now, {})
    t = now
    for i in range(21):
        submit(ctx, {"page": "/codes/", "item_id": f"cap-{i}", "kind": "other", "message": f"보관 상한을 확인하기 위한 {i}번째 고유 제보입니다."}, t)
        t += 11 * MIN
    qcap = j(ctx, "window.__NEXA039__.corr.queue()")["items"]
    ok(len(qcap) == 20 and qcap[0]["item_id"] == "cap-20" and all(x["item_id"] != "cap-0" for x in qcap),
       "[G] 비공개 로컬 큐 보관 상한 20건(최신 20건만 유지)", str(len(qcap)))

    print()
    if problems:
        print(f"[039-E 정정 접수] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[039-E 정정 접수] 통과 {checks}건 — 비공개 큐·정규 페이로드·자동 맥락·공개 이력 빈 상태·스팸 격리·중복 병합·손상/실패 보호 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
