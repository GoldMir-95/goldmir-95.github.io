#!/usr/bin/env python3
"""이슈 #21 검증 — 코드 센터가 '지금' 기준으로 활성/만료 목록을 나누는지 확인합니다.

    python3 tests/verify_codes_issue21.py

고정된 코드 개수·날짜에 의존하지 않고, 실행 시각(now) 기준 상대 시각의 합성 코드로 봅니다.

시나리오
  ① 합성 쿠폰 하나만 둔 최소 데이터 — 만료 직전 활성 1/만료 0 → 만료 직후 활성 0/만료 1(중복 0)
     · 탭 복귀(visibilitychange·focus·pageshow)마다 다시 판정
     · 새로고침(새 컨텍스트)에서도 같은 결과
  ② 실제 데이터 + 합성 코드 — 활성 목록에 기한 경과 코드 없음, 만료 목록에 한 번만,
     탭·칩 숫자 = 실제 그린 카드 수, 확인 중·기한 미정은 만료 처리하지 않음,
     사용 이력 보존, 만료 카드에 교환 버튼 없음
  ③ 검색·게임 필터·즐겨찾기 범위·빈 상태에서 카드 수와 수치 일치
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import verify_codes_b19 as b19  # noqa: E402  (가짜 DOM prelude·헬퍼 재사용)

ROOT = b19.ROOT
CODES_PAGE = ROOT / "site" / "extra" / "codes" / "index.html"

# 합성 코드 판정에 쓰는 공통 JS 헬퍼 (페이지 스크립트 위에서 실행)
HELPERS = r"""
function __els2(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false, style: {} }; }
function __html(id) { return String(__els2(id).innerHTML); }
function __text(id) { return String(__els2(id).textContent); }
function __cards(id) { var m = __html(id).match(/<li class="co/g); return m ? m.length : 0; }
function __idCards(id, uid) { return __occ(__html(id), 'data-id="' + uid + '"'); }
function __occ(hay, needle) {
  var n = 0, i = 0;
  while ((i = String(hay).indexOf(needle, i)) > -1) { n += 1; i += needle.length; }
  return n;
}
function __chip(boxId, game) {
  var re = new RegExp('data-game="' + game + '"[^>]*>[^<]*<small>(\\d+)</small>');
  var m = re.exec(__html(boxId));
  return m ? Number(m[1]) : null;
}
function __tabN(id) { return Number(__text(id)); }
"""


def new_ctx(now_ms: int):
    ctx = b19.new_page_ctx(now_ms)
    ctx.eval(HELPERS)
    return ctx


# ---------------------------------------------------------------------------
# ① 최소 데이터 — 만료 직전 → 만료 직후 → 탭 복귀 → 새로고침
# ---------------------------------------------------------------------------
SOLO_SETUP = r"""
(function () {
  var C = window.NEXA_CODES;
  function iso(ms) { return new Date(ms).toISOString(); }
  C.active.length = 0;
  C.expired.length = 0;
  var end = iso(__END__);
  var c = { g: C.order[0], label: C.games[C.order[0]].label, code: "I21_SOLO", reward: "test",
            s: "official", expireAt: end, ends: end, note: "issue21 solo", src: "https://example.com" };
  C.active.push(c);
  window.__I21_SOLO = { id: C.usedId(c), end: end, start: __START__, uid: C.usedId(c) };
})()
"""


def solo_setup(start_ms: int, end_ms: int) -> str:
    return SOLO_SETUP.replace("__START__", str(start_ms)).replace("__END__", str(end_ms))


def solo_checks(problems: list[str], now_ms: int) -> dict:
    ctx = new_ctx(now_ms)
    ctx.eval(solo_setup(now_ms, now_ms + 2000))
    ctx.eval(b19.inline_script(CODES_PAGE))
    result = ctx.eval(HELPERS + r"""
    (function () {
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      var S = window.__I21_SOLO;
      var step = {};

      /* 만료 직전 */
      step.before = {
        activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
        kpiActive: __text("kpi-active"), kpiUnused: __text("kpi-unused"),
        tabActive: __text("tab-n-active"), tabExpired: __text("tab-n-expired"),
        chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all"),
        emptyHidden: !!__els2("co-empty").hidden, deadHtml: __html("co-dead-list")
      };
      check("solo_before_active_card", step.before.activeCards === 1, JSON.stringify(step.before));
      check("solo_before_dead_card", step.before.deadCards === 0, __html("co-dead-list"));
      check("solo_before_kpi", step.before.kpiActive === "1", step.before.kpiActive);
      check("solo_before_tab", step.before.tabActive === "1" && step.before.tabExpired === "0", step.before.tabActive + "/" + step.before.tabExpired);
      check("solo_before_chip", step.before.chipActiveAll === 1 && step.before.chipExpiredAll === 0, String(step.before.chipActiveAll) + "/" + String(step.before.chipExpiredAll));

      /* 만료 직후 — 탭 복귀(visibilitychange) */
      __setNow(S.start + 5000);
      __fireVisibility("visible");
      step.after = {
        activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
        kpiActive: __text("kpi-active"), kpiUnused: __text("kpi-unused"),
        tabActive: __text("tab-n-active"), tabExpired: __text("tab-n-expired"),
        chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all"),
        emptyHidden: !!__els2("co-empty").hidden, listHtml: __html("co-list"), deadHtml: __html("co-dead-list"),
        expiredCount: __text("expired-count"), rail: __html("rail-soon")
      };
      check("solo_after_active_empty", step.after.activeCards === 0, step.after.listHtml);
      check("solo_after_dead_one", step.after.deadCards === 1, step.after.deadHtml);
      check("solo_after_no_dup", __idCards("co-dead-list", S.uid) === 1, "cards=" + __idCards("co-dead-list", S.uid));
      check("solo_after_kpi", step.after.kpiActive === "0" && step.after.kpiUnused === "0/0", step.after.kpiActive + " " + step.after.kpiUnused);
      check("solo_after_tab", step.after.tabActive === "0" && step.after.tabExpired === "1", step.after.tabActive + "/" + step.after.tabExpired);
      check("solo_after_chip", step.after.chipActiveAll === 0 && step.after.chipExpiredAll === 1, String(step.after.chipActiveAll) + "/" + String(step.after.chipExpiredAll));
      check("solo_after_empty_shown", step.after.emptyHidden === false, "co-empty should be visible");
      check("solo_after_count_text", step.after.expiredCount.indexOf("만료 1개") > -1, step.after.expiredCount);
      check("solo_after_rail_empty", step.after.rail.indexOf("7일 안에 닫히는 코드가 없습니다") > -1, step.after.rail);
      check("solo_after_dead_tag", step.after.deadHtml.indexOf("만료 · 교환 불가") > -1, "만료 카드에 교환 불가 안내 없음");
      check("solo_after_no_redeem", step.after.deadHtml.indexOf('class="redeem-link"') === -1, "만료 카드에 교환 버튼이 남음");
      check("solo_after_copy_kept", step.after.deadHtml.indexOf('data-copy="I21_SOLO"') > -1, "만료 카드에서 복사 버튼이 사라짐");

      /* focus · pageshow 도 같은 경로 — 시계를 되돌리면 다시 활성 1 */
      __setNow(S.start);
      __fireWin("focus");
      step.focusBack = { activeCards: __cards("co-list"), deadCards: __cards("co-dead-list") };
      check("solo_focus_recompute", step.focusBack.activeCards === 1 && step.focusBack.deadCards === 0, JSON.stringify(step.focusBack));
      __setNow(S.start + 5000);
      __fireWin("pageshow");
      step.pageshow = { activeCards: __cards("co-list"), deadCards: __cards("co-dead-list") };
      check("solo_pageshow_recompute", step.pageshow.activeCards === 0 && step.pageshow.deadCards === 1, JSON.stringify(step.pageshow));

      out.facts = step;
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[#21 최소] " + p)
    facts = data["facts"]

    # 새로고침 — 저장값(사용 기록)을 그대로 둔 채 만료 후 시점으로 새 페이지 로드
    ctx2 = new_ctx(now_ms + 6000)
    ctx2.eval(solo_setup(now_ms, now_ms + 2000))
    ctx2.eval("window.localStorage.setItem('nexa:codes:used', '{\"silver:I21_SOLO\":true}')")
    ctx2.eval(b19.inline_script(CODES_PAGE))
    reload = json.loads(ctx2.eval(HELPERS + r"""
    (function () {
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      var deadHtml = __html("co-dead-list");
      var step = { activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
                   tabActive: __text("tab-n-active"), tabExpired: __text("tab-n-expired"),
                   kpiActive: __text("kpi-active"), stored: String(window.localStorage.getItem("nexa:codes:used")),
                   deadUsed: /<li class="co is-used[^"]*"[^>]*data-id="silver:I21_SOLO"/.test(deadHtml) };
      check("reload_active_empty", step.activeCards === 0, __html("co-list"));
      check("reload_dead_one", step.deadCards === 1 && __idCards("co-dead-list", "silver:I21_SOLO") === 1, deadHtml);
      check("reload_tab", step.tabActive === "0" && step.tabExpired === "1", step.tabActive + "/" + step.tabExpired);
      check("reload_kpi", step.kpiActive === "0", step.kpiActive);
      check("reload_used_kept", step.stored.indexOf("silver:I21_SOLO") > -1 && step.deadUsed, step.stored + " / usedMark=" + step.deadUsed);
      out.facts = step;
      return JSON.stringify(out);
    })()
    """))
    for p in reload["problems"]:
        problems.append("[#21 최소] " + p)
    facts["reload"] = reload["facts"]
    return facts


# ---------------------------------------------------------------------------
# ② 실제 데이터 + 합성 코드
# ---------------------------------------------------------------------------
REAL_SETUP = r"""
(function () {
  var C = window.NEXA_CODES;
  var nowMs = Date.now();
  function iso(ms) { return new Date(ms).toISOString(); }
  function mk(code, fields) {
    var c = { g: "starrail", label: "스타레일", code: code, reward: "test", s: "official",
              note: "issue21", src: "https://example.com" };
    for (var k in fields) c[k] = fields[k];
    return c;
  }
  var end = iso(nowMs + 3000);
  var edge = mk("I21_EDGE", { expireAt: end, ends: end });
  var verifying = mk("I21_VERIFY", { verify: true, ends: "" });
  var unknown = mk("I21_UNKNOWN", { ends: "" });
  var dup = mk("I21_DUP", { s: "dead", expireDate: "2026-01-01", ends: "2026-01-01" });
  C.active.push(edge); C.active.push(verifying); C.active.push(unknown); C.active.push(dup);
  C.expired.push(mk("I21_DUP", { s: "dead", expireDate: "2026-01-01", ends: "2026-01-01" }));
  window.__I21 = { edgeId: C.usedId(edge), start: nowMs, game: "starrail", dupUid: "starrail:I21_DUP", edgeUid: C.usedId(edge) };
})()
"""


def real_checks(problems: list[str], now_ms: int) -> dict:
    ctx = new_ctx(now_ms)
    ctx.eval(REAL_SETUP)
    ctx.eval(b19.inline_script(CODES_PAGE))
    result = ctx.eval(HELPERS + r"""
    (function () {
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      var S = window.__I21;
      var step = {};

      function snap() {
        return {
          activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
          kpiActive: __tabN("kpi-active"), tabActive: __tabN("tab-n-active"), tabExpired: __tabN("tab-n-expired"),
          chipActiveAll: __chip("chips-active", "all"), chipExpiredAll: __chip("chips-expired", "all"),
          activeCount: __text("active-count"), expiredCount: __text("expired-count"),
          listHtml: __html("co-list"), deadHtml: __html("co-dead-list"), rail: __html("rail-soon"),
          emptyHidden: !!__els2("co-empty").hidden
        };
      }

      /* 기한 경과 코드는 처음부터 활성 목록에 없고, 만료 목록에 한 번만 */
      var s0 = snap();
      step.init = s0;
      check("real_init_edge_active", s0.listHtml.indexOf("I21_EDGE") > -1, "만료 직전 코드가 활성 목록에 없음");
      check("real_init_dup_not_active", s0.listHtml.indexOf("I21_DUP") === -1, "이미 만료된 코드가 활성 목록에 있음");
      check("real_init_dup_once", __idCards("co-dead-list", S.dupUid) === 1, "중복 " + __idCards("co-dead-list", S.dupUid) + "회");
      check("real_init_verify_kept", s0.listHtml.indexOf("I21_VERIFY") > -1, "확인 중 코드가 활성 목록에서 빠짐");
      check("real_init_unknown_kept", s0.listHtml.indexOf("I21_UNKNOWN") > -1, "기한 미정 코드가 활성 목록에서 빠짐");
      check("real_init_counts", s0.activeCards === s0.kpiActive && s0.activeCards === s0.tabActive && s0.activeCards === s0.chipActiveAll,
            JSON.stringify({ cards: s0.activeCards, kpi: s0.kpiActive, tab: s0.tabActive, chip: s0.chipActiveAll }));
      check("real_init_expired_counts", s0.deadCards === s0.tabExpired && s0.deadCards === s0.chipExpiredAll,
            JSON.stringify({ cards: s0.deadCards, tab: s0.tabExpired, chip: s0.chipExpiredAll }));
      check("real_init_expired_text", s0.expiredCount.indexOf("만료 " + s0.deadCards + "개") > -1, s0.expiredCount);
      check("real_init_live_never_expired",
            s0.listHtml.indexOf('data-state="expired"') === -1, "활성 목록에 만료 상태 카드가 있음");

      /* 사용 기록 — 만료 전 체크 */
      __fireChange(S.edgeId, true);
      var usedBefore = String(window.localStorage.getItem("nexa:codes:used"));
      check("real_used_stored", usedBefore.indexOf(S.edgeId) > -1, usedBefore);

      /* 만료 직후 — 활성 목록에서 빠지고 만료 목록에 한 번만, 사용 기록은 그대로 */
      __setNow(S.start + 6000);
      __fireVisibility("visible");
      var s1 = snap();
      step.afterExpiry = s1;
      check("real_after_edge_out", s1.listHtml.indexOf("I21_EDGE") === -1, "만료된 코드가 활성 목록에 남음");
      check("real_after_edge_dead_once", __idCards("co-dead-list", S.edgeUid) === 1, "만료 목록 " + __idCards("co-dead-list", S.edgeUid) + "회");
      check("real_after_active_minus_one", s1.activeCards === s0.activeCards - 1, s0.activeCards + " -> " + s1.activeCards);
      check("real_after_expired_plus_one", s1.deadCards === s0.deadCards + 1, s0.deadCards + " -> " + s1.deadCards);
      check("real_after_counts", s1.activeCards === s1.kpiActive && s1.activeCards === s1.tabActive && s1.activeCards === s1.chipActiveAll,
            JSON.stringify({ cards: s1.activeCards, kpi: s1.kpiActive, tab: s1.tabActive, chip: s1.chipActiveAll }));
      check("real_after_expired_counts", s1.deadCards === s1.tabExpired && s1.deadCards === s1.chipExpiredAll,
            JSON.stringify({ cards: s1.deadCards, tab: s1.tabExpired, chip: s1.chipExpiredAll }));
      check("real_after_storage_kept", String(window.localStorage.getItem("nexa:codes:used")).indexOf(S.edgeId) > -1,
            "사용 기록이 사라짐: " + String(window.localStorage.getItem("nexa:codes:used")));
      check("real_after_rail_out", s1.rail.indexOf("I21_EDGE") === -1, "마감 임박에 만료 코드가 남음");
      check("real_after_dead_used_mark", /<li class="co is-used[^"]*"[^>]*data-id="starrail:I21_EDGE"/.test(s1.deadHtml),
            "만료 카드에 사용 기록 표시(is-used)가 없음");
      check("real_after_dead_tag", s1.deadHtml.indexOf("만료 · 교환 불가") > -1, "만료 카드 교환 불가 안내 없음");
      check("real_after_no_redeem", s1.deadHtml.indexOf('class="redeem-link"') === -1, "만료 카드에 교환 버튼이 남음");

      /* 확인 중·기한 미정은 아주 먼 미래에도 만료로 만들지 않음 */
      __setNow(S.start + 365 * 24 * 3600000);
      __fireVisibility("visible");
      var s2 = snap();
      step.farFuture = s2;
      check("real_far_verify_kept", s2.listHtml.indexOf("I21_VERIFY") > -1, "확인 중 코드가 만료 처리됨");
      check("real_far_unknown_kept", s2.listHtml.indexOf("I21_UNKNOWN") > -1, "기한 미정 코드가 만료 처리됨");
      check("real_far_verify_not_dead", s2.deadHtml.indexOf("I21_VERIFY") === -1, "확인 중 코드가 만료 목록에 들어감");
      check("real_far_unknown_not_dead", s2.deadHtml.indexOf("I21_UNKNOWN") === -1, "기한 미정 코드가 만료 목록에 들어감");
      check("real_far_counts", s2.activeCards === s2.kpiActive && s2.deadCards === s2.tabExpired, JSON.stringify(s2));

      out.facts = step;
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[#21 실데이터] " + p)
    facts = {k: ({kk: v[kk] for kk in ("activeCards", "deadCards", "kpiActive", "tabActive", "tabExpired")} if isinstance(v, dict) and "activeCards" in v else v)
             for k, v in data["facts"].items()}
    return facts


# ---------------------------------------------------------------------------
# ③ 검색 · 게임 필터 · 즐겨찾기 · 빈 상태
# ---------------------------------------------------------------------------
def filter_checks(problems: list[str], now_ms: int) -> dict:
    ctx = new_ctx(now_ms)
    ctx.eval(REAL_SETUP)
    ctx.eval((ROOT / "site" / "static" / "js" / "nexa-sync.js").read_text(encoding="utf-8"))
    ctx.eval(b19.inline_script(CODES_PAGE))
    result = ctx.eval(HELPERS + r"""
    (function () {
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      var S = window.__I21;
      var q = __els2("co-q");
      var step = {};
      function snap() {
        return {
          activeCards: __cards("co-list"), deadCards: __cards("co-dead-list"),
          kpiActive: __tabN("kpi-active"), chipActiveAll: __chip("chips-active", "all"),
          chipActiveGame: __chip("chips-active", S.game), chipExpiredAll: __chip("chips-expired", "all"),
          activeCount: __text("active-count"), expiredCount: __text("expired-count"),
          listHtml: __html("co-list"), deadHtml: __html("co-dead-list"), emptyHidden: !!__els2("co-empty").hidden
        };
      }
      var base = snap();

      /* ① 검색 — 카드 수 = 칩 숫자, 집계는 전체 활성 유지 + 검색 결과 병기 */
      q.value = "I21_";
      q._h.input();
      var s1 = snap();
      step.search = s1;
      check("search_cards", s1.activeCards === 3, "cards=" + s1.activeCards);
      check("search_chip_matches", s1.chipActiveAll === s1.activeCards, s1.chipActiveAll + " vs " + s1.activeCards);
      check("search_chip_game_matches", s1.chipActiveGame === s1.activeCards, s1.chipActiveGame + " vs " + s1.activeCards);
      check("search_kpi_unchanged", s1.kpiActive === base.kpiActive, base.kpiActive + " -> " + s1.kpiActive);
      check("search_active_count_note", s1.activeCount.indexOf("검색 결과 " + s1.activeCards + "개") > -1, s1.activeCount);

      /* ② 검색 결과 없음 — 빈 상태 안내 + 칩 0 */
      q.value = "없는코드검색어XYZ";
      q._h.input();
      var s2 = snap();
      step.empty = s2;
      check("empty_cards", s2.activeCards === 0, s2.listHtml);
      check("empty_note_shown", s2.emptyHidden === false, "co-empty 가 안 보임");
      check("empty_chip_zero", s2.chipActiveAll === 0, String(s2.chipActiveAll));
      check("empty_kpi_kept", s2.kpiActive === base.kpiActive, base.kpiActive + " -> " + s2.kpiActive);

      /* ③ 검색어 지우고 게임 칩 — 카드 수 = 칩 숫자 = 범위 집계 */
      q.value = "";
      q._h.input();
      check("game_chip_click", __chipClick("chips-active", S.game) === true, "게임 칩 없음");
      var s3 = snap();
      step.gameScope = s3;
      check("game_scope_cards", s3.activeCards === s3.chipActiveGame, s3.activeCards + " vs " + s3.chipActiveGame);
      check("game_scope_kpi", s3.activeCards === s3.kpiActive, s3.activeCards + " vs " + s3.kpiActive);
      check("game_scope_only_game", s3.listHtml.indexOf('data-g="silver"') === -1 && s3.listHtml.indexOf('data-g="starrail"') > -1, "게임 필터 범위 오류");
      check("game_scope_expired", s3.deadCards === __chip("chips-expired", S.game), s3.deadCards + " vs " + __chip("chips-expired", S.game));

      /* ④ 즐겨찾기 ★(실버 팰리스) — 범위가 좁아지면 칩·집계도 같이 좁아짐 */
      __chipClick("chips-active", "all");
      window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{ slug: "silver-palace" }]));
      __favClick("chips-active");
      var s4a = snap();
      step.favSilver = s4a;
      check("fav_silver_cards", s4a.activeCards > 0 && s4a.activeCards === s4a.chipActiveAll && s4a.activeCards === s4a.kpiActive,
            JSON.stringify({ cards: s4a.activeCards, chip: s4a.chipActiveAll, kpi: s4a.kpiActive }));
      check("fav_silver_scope", s4a.listHtml.indexOf('data-g="silver"') > -1 && s4a.listHtml.indexOf('data-g="starrail"') === -1, "즐겨찾기 범위 오류");

      /* ⑤ 즐겨찾기(실버) + 게임 칩(스타레일) = 교집합 없음 → 카드 0·그 칩 0·빈 상태 안내 */
      __chipClick("chips-active", S.game);
      var s4 = snap();
      step.favMismatch = s4;
      check("fav_mismatch_cards", s4.activeCards === 0, "cards=" + s4.activeCards);
      check("fav_mismatch_chip", s4.chipActiveGame === 0, String(s4.chipActiveGame));
      check("fav_mismatch_kpi", s4.kpiActive === 0, String(s4.kpiActive));
      check("fav_mismatch_empty", s4.emptyHidden === false, "빈 상태 안내가 없음");

      /* ⑥ 즐겨찾기를 스타레일로 바꾸면 카드 수·침·집계가 함께 살아남 */
      window.localStorage.setItem("nexa:favs:v1", JSON.stringify([{ slug: "starrail" }]));
      if (window.NexaSync) window.NexaSync.emit("nexa:favs:v1");
      var s5 = snap();
      step.favStarrail = s5;
      check("fav_starrail_cards", s5.activeCards > 0 && s5.activeCards === s5.chipActiveGame && s5.activeCards === s5.kpiActive,
            JSON.stringify({ cards: s5.activeCards, chip: s5.chipActiveGame, kpi: s5.kpiActive }));

      /* ⑦ 즐겨찾기 비우기 — 카드 0·침 0·집계 0·빈 상태 안내 */
      window.localStorage.setItem("nexa:favs:v1", "[]");
      if (window.NexaSync) window.NexaSync.emit("nexa:favs:v1");
      var s6 = snap();
      step.favCleared = s6;
      check("fav_cleared_cards", s6.activeCards === 0 && s6.chipActiveAll === 0 && s6.kpiActive === 0,
            JSON.stringify({ cards: s6.activeCards, chip: s6.chipActiveAll, kpi: s6.kpiActive }));
      check("fav_cleared_empty", s6.emptyHidden === false, "빈 상태 안내가 없음");

      out.facts = step;
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[#21 필터] " + p)
    return {k: ({kk: v[kk] for kk in ("activeCards", "deadCards", "kpiActive", "chipActiveAll", "chipActiveGame", "emptyHidden")} if isinstance(v, dict) and "activeCards" in v else v)
            for k, v in data["facts"].items()}


def main() -> int:
    problems: list[str] = []
    now_ms = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)

    solo = solo_checks(problems, now_ms)
    real = real_checks(problems, now_ms)
    filters = filter_checks(problems, now_ms)

    print("[#21] 최소 데이터 — 만료 직전 1 → 직후 활성 0·만료 1(중복 0) → 탭 복귀 → 새로고침:",
          "OK" if not any(p.startswith("[#21 최소]") for p in problems) else "오류",
          "·", json.dumps(solo, ensure_ascii=False))
    print("[#21] 실데이터+합성 — 활성/만료 분리·수치 일치·확인 중/기한 미정 유지·사용 이력 보존:",
          "OK" if not any(p.startswith("[#21 실데이터]") for p in problems) else "오류",
          "·", json.dumps(real, ensure_ascii=False))
    print("[#21] 검색·게임·즐겨찾기·빈 상태 — 카드 수와 칩·집계 일치:",
          "OK" if not any(p.startswith("[#21 필터]") for p in problems) else "오류",
          "·", json.dumps(filters, ensure_ascii=False))

    if problems:
        for p in problems:
            print("실패:", p, file=sys.stderr)
        print(f"[#21] 실패 {len(problems)}건", file=sys.stderr)
        return 1
    print("[#21] 모두 통과 — 기한이 지난 코드는 활성 목록에서 빠져 만료 목록에 한 번만 그려지고,\n"
          "      탭·칩·집계 수치가 실제 카드 수와 같으며, 확인 중·기한 미정 코드와 사용 이력은 그대로 남습니다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
