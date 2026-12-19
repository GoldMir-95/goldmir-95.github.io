#!/usr/bin/env python3
"""039-E ① 최근 도구 이어하기 — QuickJS(실제 페이지 인라인 스크립트) 검증.

    python3 tests/039e/verify_recent_tools_039e.py
    NEXA_ROOT=/workspace/work/039e-before python3 tests/039e/verify_recent_tools_039e.py  # 수정 전 실패 재현

확인 항목
  A. 허용 4개 페이지 모두 039-E API 존재, MY에만 ‘오늘 이어서 할 일’ 카드(정적 HTML)
  B. 기록 조건 — 페이지 열람만으로는 기록하지 않음(초기화 직후 저장 키 없음)
  C. 저장 항목은 tool_id · game_slug · last_used_at · use_count 네 개뿐 —
     주입한 검색어·URL·메모·계정 ID·쿠폰 코드는 모두 버림, 잘못된 tool_id/URL slug 차단
  D. 상한 — use_count 99 상한, 최대 8개 보관, 4개 표시
  E. 수명 — 30일 경계(정확히 30일 포함, 30일+1ms 숨김), 90일 경계(정확히 90일 유지, 90일+1ms 자동 삭제)
  F. 삭제 + 되돌리기(개별·선택), 저장 실패 보호, 손상 저장 백업 보존,
     다른 탭이 8개 상한을 채운 뒤 0건/일부만 복구될 때 공간 부족 안내·미복구 항목 재시도 유지
  G. 카드 HTML 렌더링(제목·게임 배지·횟수·삭제 버튼)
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
DAY = 86400000
RT_KEY = "nexa:recent-tools:v1"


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

    # ---------------------------------------------------------------- A. API 존재
    ctxs = {
        "codes": H.codes_ctx(now, {}),
        "calendar": H.calendar_ctx(now, {}),
        "feed": H.feed_ctx(now, {}),
        "my": H.my_ctx(now, {}),
    }
    api_states = {}
    for pid, ctx in ctxs.items():
        api_states[pid] = ctx.eval("typeof window.__NEXA039__") == "object"
        ok(api_states[pid] and ctx.eval("window.__NEXA039__.page") == pid,
           f"[A] {pid}: 039-E API 존재", ctx.eval("typeof window.__NEXA039__"))
    if not all(api_states.values()):
        print("\n[039-E 최근 도구] 수정 전/누락 페이지 — 실패 %d건 / 검사 %d건" % (len(problems), checks))
        return 1
    my_src = (ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")
    ok('id="recent-tools-card"' in my_src and 'id="recent-tools-title">오늘 이어서 할 일<' in my_src,
       "[A] MY 정적 HTML에 ‘오늘 이어서 할 일’ 최근 도구 카드")
    ok('id="recent-tools-list"' in my_src and 'id="recent-tools-undo-btn"' in my_src and 'data-rt-select-toggle' in my_src,
       "[A] MY 최근 도구 목록·선택 삭제·되돌리기 요소")
    for pid in ("codes", "calendar", "feed"):
        src = (ROOT / f"site/extra/{pid}/index.html").read_text(encoding="utf-8")
        ok('id="recent-tools-card"' not in src, f"[A] {pid}: MY 전용 최근 도구 카드는 중복 삽입하지 않음")

    # ---------------------------------------------------------------- B. 열람만으로 기록 금지
    ctx = H.my_ctx(now, {})
    ok(H.raw(ctx, RT_KEY) is None, "[B] MY 첫 열람만으로는 최근 도구 저장 키를 만들지 않음", H.raw(ctx, RT_KEY))
    for pid in ("codes", "calendar", "feed"):
        c = ctxs[pid]
        ok(H.raw(c, RT_KEY) is None, f"[B] {pid} 열람만으로는 기록하지 않음", H.raw(c, RT_KEY))

    # ---------------------------------------------------------------- C. 필드 제한 · 주입 차단
    ctx = H.my_ctx(now, {})
    payload = {
        "tool_id": "codes", "game_slug": "genshin",
        "query": "내 검색어 secret-query", "url": "https://example.com/path?q=secret-url",
        "memo": "비밀 메모 memo-123", "account_id": "acc-999", "coupon_code": "GENSHINGIFT",
        "full_url": "https://nexa.test/codes/?q=secret-url", "title": "제목 유출 금지"
    }
    rec = ctx.eval("window.__NEXA039__.rt.record(%s, %d)" % (json.dumps(payload, ensure_ascii=False), now))
    raw = H.raw(ctx, RT_KEY) or "[]"
    stored = json.loads(raw)
    ok(rec is True and len(stored) == 1, "[C] 객체 페이로드 기록 성공", raw[:120])
    ok(set(stored[0].keys()) == {"tool_id", "game_slug", "last_used_at", "use_count"},
       "[C] 저장 항목은 정확히 tool_id·game_slug·last_used_at·use_count", list(stored[0].keys()))
    for bad in ("secret-query", "secret-url", "memo-123", "acc-999", "GENSHINGIFT", "example.com", "full_url", "title"):
        ok(bad not in raw, f"[C] 저장 금지 값({bad})이 저장소에 남지 않음")
    ok(stored[0]["tool_id"] == "codes" and stored[0]["game_slug"] == "genshin" and stored[0]["last_used_at"] == now and stored[0]["use_count"] == 1,
       "[C] 허용된 네 필드 값이 정확", str(stored[0]))

    ok(ctx.eval("window.__NEXA039__.rt.record('codes?q=secret', 'genshin', %d)" % now) is False,
       "[C] 쿼리·URL이 붙은 tool_id 는 기록 차단")
    ok(ctx.eval("window.__NEXA039__.rt.record('https://evil.example/codes', 'genshin', %d)" % now) is False,
       "[C] URL 형식 tool_id 차단")
    before = H.raw(ctx, RT_KEY)
    ok(ctx.eval("window.__NEXA039__.rt.record(%s, %d)" % (json.dumps({"tool_id": "feed", "game_slug": "https://evil.example/?q=secret2", "url": "https://evil.example"}, ensure_ascii=False), now)) is True,
       "[C] 허용 tool_id + URL slug 는 받아서 slug 만 제거")
    stored2 = json.loads(H.raw(ctx, RT_KEY))
    ok(all(set(x.keys()) == {"tool_id", "game_slug", "last_used_at", "use_count"} for x in stored2) and
       "evil" not in H.raw(ctx, RT_KEY) and any(x["game_slug"] == "" for x in stored2),
       "[C] 잘못된 game_slug 는 빈 값으로 제거되어 저장")

    # ---------------------------------------------------------------- D. 상한 (use_count 99 · 8개 · 4개 표시)
    ctx = H.my_ctx(now, {})
    for i in range(130):
        ctx.eval("window.__NEXA039__.rt.record('codes', 'genshin', %d)" % (now + i))
    all_items = j(ctx, "window.__NEXA039__.rt.all(%d)" % (now + 1000))
    ok(len(all_items) == 1 and all_items[0]["use_count"] == 99,
       "[D] 같은 도구·게임 반복 사용 use_count 는 99 상한", str(all_items[0] if all_items else None))

    ctx = H.my_ctx(now, {})
    pairs = [("codes", "genshin"), ("calendar", "wuwa"), ("feed", "starrail"), ("my", "silver-palace"),
             ("codes", "lol"), ("feed", "tft"), ("calendar", "pokemon"), ("my", "genshin"),
             ("codes", "wuwa"), ("calendar", "lol")]
    for i, (t, g) in enumerate(pairs):
        ctx.eval("window.__NEXA039__.rt.record(%s, %s, %d)" % (json.dumps(t), json.dumps(g), now + i * 1000))
    all_items = j(ctx, "window.__NEXA039__.rt.all(%d)" % (now + 20000))
    vis = j(ctx, "window.__NEXA039__.rt.list(%d)" % (now + 20000))
    ok(len(all_items) == 8, "[D] 최대 8개 보관(9·10번째 추가 시 가장 오래된 항목 제거)", str(len(all_items)))
    ok(len(vis) == 4, "[D] 화면 표시는 최대 4개", str(len(vis)))
    ok([x["tool_id"] + "|" + x["game_slug"] for x in vis] == ["calendar|lol", "codes|wuwa", "my|genshin", "calendar|pokemon"],
       "[D] 표시 4개는 마지막 사용 최신순", str([x["tool_id"] + "|" + x["game_slug"] for x in vis]))
    ok("codes|genshin" not in [x["tool_id"] + "|" + x["game_slug"] for x in all_items],
       "[D] 8개 초과로 밀려난 가장 오래된 항목은 보관 목록에서 제거")

    # ---------------------------------------------------------------- E. 30일 / 90일 경계
    boundary = [
        {"tool_id": "codes", "game_slug": "genshin", "last_used_at": now - 30 * DAY, "use_count": 1},
        {"tool_id": "feed", "game_slug": "lol", "last_used_at": now - 30 * DAY - 1, "use_count": 1},
        {"tool_id": "calendar", "game_slug": "wuwa", "last_used_at": now - 90 * DAY, "use_count": 1},
        {"tool_id": "my", "game_slug": "silver-palace", "last_used_at": now - 90 * DAY - 1, "use_count": 1},
    ]
    ctx = H.my_ctx(now, {RT_KEY: json.dumps(boundary, ensure_ascii=False)})
    all_items = j(ctx, "window.__NEXA039__.rt.all(%d)" % now)
    vis = j(ctx, "window.__NEXA039__.rt.list(%d)" % now)
    ok([x["tool_id"] for x in vis] == ["codes"], "[E] 30일 이내만 노출 — 정확히 30일 포함, 30일+1ms 숨김", str([x["tool_id"] for x in vis]))
    ok("my" not in [x["tool_id"] for x in all_items] and "calendar" in [x["tool_id"] for x in all_items],
       "[E] 90일 경과(90일+1ms) 항목은 조회에서 제외, 정확히 90일 항목은 유지", str([x["tool_id"] for x in all_items]))
    # MY 초기화(maintenance)에서 90일 경과 항목이 저장소에서도 자동 삭제되는지
    ctx = H.my_ctx(now, {RT_KEY: json.dumps(boundary, ensure_ascii=False)})
    stored_after = json.loads(H.raw(ctx, RT_KEY))
    ok("my" not in [x["tool_id"] for x in stored_after] and [x["tool_id"] for x in stored_after] == ["codes", "feed", "calendar"],
       "[E] 페이지 초기화 시 90일 경과 항목 자동 삭제(저장소 반영, 30일 지난 항목은 보관)", str([x["tool_id"] for x in stored_after]))
    ok(H.text_of(ctx, "recent-tools-count") == "1 / 4", "[E] MY 카운트 표시는 30일 이내 기준(1 / 4)", H.text_of(ctx, "recent-tools-count"))
    html = H.html_of(ctx, "recent-tools-list")
    ok(html.count("data-tool-id=") == 1 and "codes|genshin" in html and "30일 이내 표시" in html,
       "[E] 30일 지난 항목은 카드 목록에도 그리지 않음")

    # ---------------------------------------------------------------- F. 삭제 + 되돌리기 / 실패 보호 / 손상 백업
    seed = [
        {"tool_id": "codes", "game_slug": "genshin", "last_used_at": now - 1000, "use_count": 3},
        {"tool_id": "feed", "game_slug": "lol", "last_used_at": now - 2000, "use_count": 2},
        {"tool_id": "calendar", "game_slug": "wuwa", "last_used_at": now - 3000, "use_count": 1},
    ]
    ctx = H.my_ctx(now, {RT_KEY: json.dumps(seed, ensure_ascii=False)})
    html = H.html_of(ctx, "recent-tools-list")
    ok("리딤 코드 센터" in html and "원신" in html and "총 3회" in html and "이어 하기" in html and "data-rt-delete" in html and "data-rt-check" in html,
       "[G] MY 최근 도구 카드 렌더링(제목·게임·횟수·이어하기·삭제·선택)")
    ok("최대 8개 보관" in H.html_of(ctx, "recent-tools-guide") and "90일 경과 자동 삭제" in H.html_of(ctx, "recent-tools-guide") and "검색어·URL·메모·계정 ID·쿠폰 코드는 저장하지 않습니다" in H.html_of(ctx, "recent-tools-guide"),
       "[G] 카드 안내에 기록 기준·보관 정책 표시")

    # 개별 삭제 + 되돌리기
    del_res = j(ctx, "window.__NEXA039__.rt.deleteKeys(['codes|genshin'])")
    ok(del_res == {"ok": True, "removed": [seed[0]]} or (del_res["ok"] and len(del_res["removed"]) == 1 and del_res["removed"][0]["tool_id"] == "codes"),
       "[F] 개별 삭제 성공 + 삭제 항목 반환(되돌리기용)", str(del_res)[:120])
    left = json.loads(H.raw(ctx, RT_KEY))
    ok([x["tool_id"] for x in left] == ["feed", "calendar"], "[F] 개별 삭제 후 저장소에서 해당 항목 제거", str(left))
    ok(H.hidden_of(ctx, "recent-tools-undo") is False and "1개를 삭제" in H.text_of(ctx, "recent-tools-undo-note"),
       "[F] 삭제 직후 되돌리기 안내 표시", H.text_of(ctx, "recent-tools-undo-note"))
    ok(ctx.eval("window.__NEXA039__.rt.undoLast()") is True, "[F] 되돌리기 실행")
    restored = json.loads(H.raw(ctx, RT_KEY))
    ok([x["tool_id"] for x in restored] == ["codes", "feed", "calendar"] and restored[0]["use_count"] == 3 and restored[0]["last_used_at"] == now - 1000,
       "[F] 되돌리기로 원래 항목·시각·횟수 복원", str(restored))
    ok(H.hidden_of(ctx, "recent-tools-undo") is True, "[F] 되돌리기 후 안내 숨김")

    # 선택 삭제(2개) + 되돌리기
    ctx.eval("window.__NEXA039__.rt.deleteKeys(['feed|lol','calendar|wuwa'])")
    left2 = json.loads(H.raw(ctx, RT_KEY))
    ok([x["tool_id"] for x in left2] == ["codes"], "[F] 선택 삭제(2개) 후 남은 항목 1개", str(left2))
    ctx.eval("window.__NEXA039__.rt.undoLast()")
    ok(len(json.loads(H.raw(ctx, RT_KEY))) == 3, "[F] 선택 삭제 되돌리기로 3개 복원")

    # (리뷰 반영) 단건 삭제 후 다른 탭이 상한(8개)을 채워 0건만 복구되는 경우
    now2 = ms(2026, 12, 20, 3, 10)
    seed_single = [
        {"tool_id": "calendar", "game_slug": "genshin", "last_used_at": now2 - 5000, "use_count": 2},
    ]
    ctx = H.my_ctx(now2, {RT_KEY: json.dumps(seed_single, ensure_ascii=False)})
    d1 = j(ctx, "window.__NEXA039__.rt.deleteKeys(['calendar|genshin'])")
    ok(d1["ok"] and len(d1["removed"]) == 1 and json.loads(H.raw(ctx, RT_KEY)) == [],
       "[F] (리뷰) 단건 삭제 후 저장 키는 빈 목록", str(d1)[:120])
    other_games = ["lol", "pokemon", "tft", "silver-palace", "wuwa", "starrail", "maplestory", "sts2"]
    for i, g in enumerate(other_games):
        ctx.eval("window.__NEXA039__.rt.record('feed', %s, %d)" % (json.dumps(g), now2 + (i + 1) * 1000))
    full8 = json.loads(H.raw(ctx, RT_KEY))
    ok(len(full8) == 8 and all(x["tool_id"] == "feed" for x in full8),
       "[F] (리뷰) 다른 탭이 피드 게임 필터 8개로 상한을 채움", str(len(full8)))
    ret0 = ctx.eval("window.__NEXA039__.rt.undoLast()")
    stored0 = json.loads(H.raw(ctx, RT_KEY))
    ok(ret0 is False, "[F] (리뷰) 0건 복구 시 되돌리기 성공을 거짓으로 보고", repr(ret0))
    ok(len(stored0) == 8 and all(x["tool_id"] == "feed" for x in stored0),
       "[F] (리뷰) 0건 복구 시 저장 키 8건(다른 탭 기록) 유지", str(stored0)[:120])
    toast0 = H.text_of(ctx, "toast")
    ok("공간 부족" in toast0 and "1개" in toast0, "[F] (리뷰) 0건 복구 시 공간 부족 안내 표시", toast0)
    ok(H.hidden_of(ctx, "recent-tools-undo") is False and "공간 부족" in H.text_of(ctx, "recent-tools-undo-note"),
       "[F] (리뷰) 0건 복구 후에도 미복구 항목이 남아 되돌리기 재시도 가능", H.text_of(ctx, "recent-tools-undo-note"))
    ret0b = ctx.eval("window.__NEXA039__.rt.undoLast()")
    ok(ret0b is False and "공간 부족" in H.text_of(ctx, "toast") and len(json.loads(H.raw(ctx, RT_KEY))) == 8,
       "[F] (리뷰) 재시도해도 상한이 그대로면 다시 공간 부족 안내·저장 키 8건 유지")
    d_free0 = j(ctx, "window.__NEXA039__.rt.deleteKeys(['feed|lol'])")
    freed0 = json.loads(H.raw(ctx, RT_KEY))
    ok(d_free0["ok"] and len(d_free0["removed"]) == 1 and len(freed0) == 7 and
       all(not (x["tool_id"] == "feed" and x["game_slug"] == "lol") for x in freed0),
       "[F] (리뷰) 공간 확보용 실제 deleteKeys로 1건 삭제(저장 키 7건)", str(d_free0)[:120])
    ok(H.hidden_of(ctx, "recent-tools-undo") is False and "공간 부족" in H.text_of(ctx, "recent-tools-undo-note") and
       H.text_of(ctx, "recent-tools-undo-btn") == "다시 시도",
       "[F] (리뷰) 공간 확보용 삭제가 미복구 대기 이력·‘다시 시도’를 덮어쓰지 않음",
       H.text_of(ctx, "recent-tools-undo-note") + " / " + H.text_of(ctx, "recent-tools-undo-btn"))
    ret0c = ctx.eval("window.__NEXA039__.rt.undoLast()")
    stored0c = json.loads(H.raw(ctx, RT_KEY))
    keys0c = [x["tool_id"] + "|" + x["game_slug"] for x in stored0c]
    ok(ret0c is True and len(stored0c) == 8 and len(set(keys0c)) == 8 and
       any(x["tool_id"] == "calendar" and x["game_slug"] == "genshin" and x["use_count"] == 2 and x["last_used_at"] == now2 - 5000 for x in stored0c),
       "[F] (리뷰) 공간이 생기면 남겨 둔 항목 재시도로 복구", str(stored0c)[:200])
    ok("feed|lol" not in keys0c and len(stored0c) == 8,
       "[F] (리뷰) 공간 확보용으로 지운 항목은 빠지고 나머지 기록·8개 상한 유지", str(keys0c))
    ok(H.hidden_of(ctx, "recent-tools-undo") is True, "[F] (리뷰) 재시도 성공 후 되돌리기 안내 숨김")

    # (리뷰 반영) 선택(2건) 삭제 후 일부 1건만 복구되는 경우
    now3 = ms(2026, 12, 20, 3, 20)
    seed_two = [
        {"tool_id": "codes", "game_slug": "genshin", "last_used_at": now3 - 1000, "use_count": 4},
        {"tool_id": "calendar", "game_slug": "wuwa", "last_used_at": now3 - 50000, "use_count": 1},
    ]
    ctx = H.my_ctx(now3, {RT_KEY: json.dumps(seed_two, ensure_ascii=False)})
    d2 = j(ctx, "window.__NEXA039__.rt.deleteKeys(['codes|genshin','calendar|wuwa'])")
    ok(d2["ok"] and len(d2["removed"]) == 2 and json.loads(H.raw(ctx, RT_KEY)) == [],
       "[F] (리뷰) 선택 2건 삭제 후 저장 키 빈 목록")
    seven = other_games[:7]
    for i, g in enumerate(seven):
        ctx.eval("window.__NEXA039__.rt.record('feed', %s, %d)" % (json.dumps(g), now3 + (i + 1) * 1000))
    ret1 = ctx.eval("window.__NEXA039__.rt.undoLast()")
    stored1 = json.loads(H.raw(ctx, RT_KEY))
    keys1 = [x["tool_id"] + "|" + x["game_slug"] for x in stored1]
    ok(ret1 is True and len(stored1) == 8 and "codes|genshin" in keys1 and "calendar|wuwa" not in keys1 and len(set(keys1)) == 8,
       "[F] (리뷰) 2건 중 최신 1건만 복구(저장 키 8건·중복 없음)", str(keys1))
    toast1 = H.text_of(ctx, "toast")
    ok("1개를 되돌렸습니다" in toast1 and "1개" in toast1 and "공간 부족" in toast1 and "복구하지 못했습니다" in toast1,
       "[F] (리뷰) 1건 복구 + 1건 공간 부족 미복구 안내", toast1)
    note1 = H.text_of(ctx, "recent-tools-undo-note")
    ok(H.hidden_of(ctx, "recent-tools-undo") is False and "공간 부족" in note1 and "1개" in note1,
       "[F] (리뷰) 복구된 1건은 이력에서 빠지고 미복구 1건만 남아 재시도 가능", note1)
    del_key = "feed|" + seven[0]
    d_free1 = j(ctx, "window.__NEXA039__.rt.deleteKeys([%s])" % json.dumps(del_key))
    freed1 = json.loads(H.raw(ctx, RT_KEY))
    ok(d_free1["ok"] and len(d_free1["removed"]) == 1 and len(freed1) == 7 and
       del_key not in [x["tool_id"] + "|" + x["game_slug"] for x in freed1],
       "[F] (리뷰) 공간 확보용 실제 deleteKeys로 1건 삭제(저장 키 7건)", str(d_free1)[:120])
    note1b = H.text_of(ctx, "recent-tools-undo-note")
    ok(H.hidden_of(ctx, "recent-tools-undo") is False and "공간 부족" in note1b and "1개" in note1b and
       H.text_of(ctx, "recent-tools-undo-btn") == "다시 시도",
       "[F] (리뷰) 공간 확보용 삭제가 미복구 1건의 재시도 이력을 유지",
       note1b + " / " + H.text_of(ctx, "recent-tools-undo-btn"))
    ret1b = ctx.eval("window.__NEXA039__.rt.undoLast()")
    stored1b = json.loads(H.raw(ctx, RT_KEY))
    keys1b = [x["tool_id"] + "|" + x["game_slug"] for x in stored1b]
    ok(ret1b is True and len(stored1b) == 8 and len(set(keys1b)) == 8 and "calendar|wuwa" in keys1b and "codes|genshin" in keys1b,
       "[F] (리뷰) 미복구 1건 재시도 복구 완료(저장 키 8건)", str(keys1b))
    ok(del_key not in keys1b and len(stored1b) == 8,
       "[F] (리뷰) 공간 확보용으로 지운 항목은 빠지고 나머지 기록·8개 상한 유지", str(keys1b))
    ok(H.hidden_of(ctx, "recent-tools-undo") is True, "[F] (리뷰) 미복구 1건까지 복구 후 되돌리기 안내 숨김")

    # 저장 실패 보호
    ctx = H.my_ctx(now, {RT_KEY: json.dumps(seed, ensure_ascii=False)})
    ctx.eval("window.__failSet['nexa:recent-tools:v1'] = true;")
    ok(ctx.eval("window.__NEXA039__.rt.record('feed', 'tft', %d)" % now) is False, "[F] 저장 실패 시 기록 성공을 거짓으로 보고")
    ok(H.raw(ctx, RT_KEY) == json.dumps(seed, ensure_ascii=False) or json.loads(H.raw(ctx, RT_KEY)) == seed,
       "[F] 저장 실패 시 기존 저장값이 손상·변경되지 않음")
    del_fail = j(ctx, "window.__NEXA039__.rt.deleteKeys(['codes|genshin'])")
    ok(del_fail["ok"] is False and json.loads(H.raw(ctx, RT_KEY)) == seed, "[F] 저장 실패 시 삭제하지 않고 기존 상태 유지")
    ctx.eval("delete window.__failSet['nexa:recent-tools:v1'];")
    ctx.eval("window.__failGet['nexa:recent-tools:v1'] = true;")
    r = j(ctx, "window.__NEXA039__.rt.read(%d)" % now)
    ok(r["status"] == "read_error" and ctx.eval("window.__NEXA039__.rt.record('feed','tft',%d)" % now) is False,
       "[F] 읽기 예외 시 read_error, 빈 목록으로 덮어쓰지 않음")

    # 손상 저장값 → :backup 보관, 원본 유지, 다음 기록 시 새 값
    ctx = H.my_ctx(now, {RT_KEY: "{broken-json"})
    ok(H.raw(ctx, RT_KEY) == "{broken-json" and H.raw(ctx, RT_KEY + ":backup") == "{broken-json",
       "[F] 손상 저장값은 :backup 에 보관하고 원본 키는 그대로 둠")
    ok(ctx.eval("window.__NEXA039__.rt.record('codes', 'genshin', %d)" % now) is True,
       "[F] 손상 뒤 새 기록은 정상 저장")
    ok(len(json.loads(H.raw(ctx, RT_KEY))) == 1 and H.raw(ctx, RT_KEY + ":backup") == "{broken-json",
       "[F] 손상 백업 유지 + 새 저장값 정상")
    stored = json.loads(H.raw(ctx, RT_KEY))
    ok(set(stored[0].keys()) == {"tool_id", "game_slug", "last_used_at", "use_count"}, "[F] 손상 복구 후에도 4개 필드만 저장")

    # 저장소에 몰래 넣은 금지 필드 = 페이지 열람 시 정리
    tampered = [{"tool_id": "codes", "game_slug": "genshin", "last_used_at": now - 1000, "use_count": 1,
                 "query": "내 검색어", "url": "https://secret.test/?q=1", "memo": "메모", "account_id": "acc-1", "coupon_code": "CODE1"}]
    ctx = H.my_ctx(now, {RT_KEY: json.dumps(tampered, ensure_ascii=False)})
    ok(H.raw(ctx, RT_KEY) == json.dumps([{k: tampered[0][k] for k in ("tool_id", "game_slug", "last_used_at", "use_count")}], ensure_ascii=False) or
       "query" not in H.raw(ctx, RT_KEY) and "secret.test" not in H.raw(ctx, RT_KEY) and "account_id" not in H.raw(ctx, RT_KEY),
       "[C] 저장소에 섞여 있던 금지 필드는 초기화 시 제거되어 다시 기록되지 않음", (H.raw(ctx, RT_KEY) or "")[:120])
    ok("secret.test" not in H.html_of(ctx, "recent-tools-list") and "내 검색어" not in H.html_of(ctx, "recent-tools-list"),
       "[C] 화면 렌더링에도 금지 필드가 노출되지 않음")

    print()
    if problems:
        print(f"[039-E 최근 도구] 실패 {len(problems)}건 / 검사 {checks}건")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"[039-E 최근 도구] 통과 {checks}건 — 기록 조건·4필드 제한·8/4/30/90 경계·삭제+되돌리기·손상/실패 보호 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
