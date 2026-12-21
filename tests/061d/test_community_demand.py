"""061-D 커뮤니티 수요 로컬 카운터 검증 (배포물에는 영향 없음).

    python3 tests/061d/test_community_demand.py

quickjs 가 필요합니다: pip install -r tests/requirements-dev.txt
"""
from __future__ import annotations

import json
import pathlib
import sys

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: pip install quickjs")

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = (ROOT / "site" / "static" / "js" / "nexa-community-demand.js").read_text(
    encoding="utf-8"
)

PRELUDE = r"""
var window = globalThis;
var document = {
  readyState: "complete",
  documentElement: { getAttribute: function () { return "ko"; } },
  querySelectorAll: function () { return []; },
  addEventListener: function () {}
};
window.navigator = {};
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
"""


def fresh(extra: str = "") -> quickjs.Context:
    ctx = quickjs.Context()
    ctx.eval(PRELUDE + extra)
    ctx.eval(SRC)
    return ctx


def main() -> int:
    problems: list[str] = []

    def check(label: str, ok: bool) -> None:
        if not ok:
            problems.append(label)

    # 외부 전송 수단이 소스에 없어야 한다.
    for token in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket",
                  "gtag", "plausible", "http://", "https://"):
        check(f"외부 전송 토큰 발견: {token}", token not in SRC)

    ctx = fresh()
    out = json.loads(ctx.eval(r"""
    (function () {
      var api = window.NEXA_COMMUNITY_DEMAND;
      var r = {};
      r.okImpression = api.record("impression", {game:"maplestory", surface:"hub", variant:"a", lang:"ko"});
      r.okClick = api.record("click", {game:"maplestory", surface:"hub", variant:"a", lang:"ko"});
      r.okIntent = api.record("intent", {game:"maplestory", surface:"hub", variant:"a", lang:"ko"});
      r.okHome = api.record("impression", {game:"any", surface:"home", variant:"b", lang:"en"});
      /* 피클 담당 3종은 중복 집계 방지를 위해 거부돼야 한다. */
      r.arc = api.record("intent", {game:"arc-raiders", surface:"hub"});
      r.lol = api.record("intent", {game:"lol", surface:"hub"});
      r.tft = api.record("intent", {game:"tft", surface:"hub"});
      r.badSurface = api.record("click", {game:"pokemon", surface:"popup"});
      r.badEvent = api.record("purchase", {game:"pokemon", surface:"hub"});
      /* 허용 목록 밖 값(자유 텍스트)은 저장되지 않아야 한다. */
      api.record("click", {game:"pokemon", surface:"hub", memo:"secret-memo", href:"/x"});
      r.summary = api.summary();
      r.raw = window.localStorage.getItem(api.key) || "";
      return JSON.stringify(r);
    })()
    """))
    check("정상 기록 실패", out["okImpression"] and out["okClick"] and out["okIntent"] and out["okHome"])
    check("피클 담당 게임이 집계됨", not (out["arc"] or out["lol"] or out["tft"]))
    check("허용 목록 밖 표면/이벤트가 집계됨", not (out["badSurface"] or out["badEvent"]))
    totals = out["summary"]["totals"]
    check(f"총계 불일치: {totals}", totals["impression"] == 2 and totals["click"] == 2
          and totals["intent"] == 1 and totals["dismiss"] == 0)
    check(f"CTR 불일치: {totals}", totals["ctr"] == 1.0 and totals["intentRate"] == 0.5)
    check("게임별 버킷 누락", out["summary"]["byGame"]["maplestory"]["intent"] == 1)
    check("자유 텍스트가 저장됨", "secret-memo" not in out["raw"] and "memo" not in out["raw"])
    check("날짜 버킷 누락", len(out["summary"]["days"]) == 1)

    # 기존 분석 끄기를 존중한다.
    ctx = fresh('window.localStorage.setItem("nexa:analytics:optout", "1");')
    check("분석 opt-out 무시", ctx.eval(
        'window.NEXA_COMMUNITY_DEMAND.record("click", {game:"pokemon", surface:"hub"})'
    ) is False)

    # DNT 를 존중한다.
    ctx = fresh('window.navigator.doNotTrack = "1";')
    check("DNT 무시", ctx.eval(
        'window.NEXA_COMMUNITY_DEMAND.record("click", {game:"pokemon", surface:"hub"})'
    ) is False)

    # 이 실험만 끄고, 기존 분석 설정은 건드리지 않는다.
    ctx = fresh()
    out = json.loads(ctx.eval(r"""
    (function () {
      var api = window.NEXA_COMMUNITY_DEMAND;
      api.record("click", {game:"pokemon", surface:"hub"});
      var off = api.setEnabled(false);
      var afterOff = api.record("click", {game:"pokemon", surface:"hub"});
      return JSON.stringify({
        off: off, afterOff: afterOff,
        analyticsOptOut: window.localStorage.getItem("nexa:analytics:optout"),
        stored: window.localStorage.getItem(api.key)
      });
    })()
    """))
    check("setEnabled(false) 실패", out["off"] is False and out["afterOff"] is False)
    check("기존 분석 opt-out 을 건드림", out["analyticsOptOut"] is None)
    check("끄기 후 기록이 남음", out["stored"] is None)

    # 깨진 저장값은 빈 상태로 복구한다.
    ctx = fresh('window.localStorage.setItem("nexa:community-demand:v1", "{broken");')
    check("깨진 저장값 복구 실패", ctx.eval(
        'window.NEXA_COMMUNITY_DEMAND.summary().totals.impression'
    ) == 0)

    if problems:
        print("실패:")
        for problem in problems:
            print(" -", problem)
        return 1
    print("061-D 커뮤니티 수요 카운터 검증 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
