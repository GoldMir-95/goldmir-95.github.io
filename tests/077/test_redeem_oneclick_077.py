#!/usr/bin/env python3
"""077 리딤코드 원클릭 자동입력 딥링크 — 정적·단위 검증 (빌드 후 실행).

- 공용 데이터(nexa-shared-data.js)의 게임별 `redeemCodeParam`
  · 원신·스타레일·실버 팰리스 = true (?code= 로 교환 입력칸 자동 채움 — 2026-12-22 실제 페이지 확인)
  · 명조·포켓몬 챔피언스 = false (웹 교환 페이지 없음 · 게임 내 입력)
- 스타레일 공식 교환 URL 은 언어 경로 없는 https://hsr.hoyoverse.com/gift
  (/ko/gift 는 /ko-kr/gift → 404 로 넘어감)
- NEXA_CODES.redeemUrl(): 지원 게임만 ?code= 를 encodeURIComponent 로 붙이고, 미지원 게임·빈 코드에는 쿼리를 붙이지 않음
- /codes/ 페이지: 공식 교환 링크에 data-redeem-* 속성, 지원 게임은 ‘바로 교환 ↗’ 라벨,
  1클릭 ‘사용 완료 / 되돌리기’ 토스트, 만료 카드에는 교환 버튼 없음, ko/en/zh-hant 문구 존재
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))

try:
    import quickjs
except ImportError:  # pragma: no cover
    quickjs = None

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


PRELUDE = r"""
var window = globalThis;
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); }
};
"""

src = (DIST / "assets" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
html = (DIST / "codes" / "index.html").read_text(encoding="utf-8")

check("dist nexa-shared-data.js has redeemCodeParam", "redeemCodeParam" in src)
check("dist nexa-shared-data.js has redeemUrl", "redeemUrl" in src)

if quickjs is not None:
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval(src)
    meta = json.loads(ctx.eval(r'''JSON.stringify({
      games: window.NEXA_CODES.games,
      urls: {
        genshin: window.NEXA_CODES.redeemUrl("genshin", "GENSHINGIFT"),
        starrail: window.NEXA_CODES.redeemUrl("starrail", "STARRAILGIFT"),
        silver: window.NEXA_CODES.redeemUrl("silver", "SILVERPALACE1214"),
        wuwa: window.NEXA_CODES.redeemUrl("wuwa", "WUTHERINGGIFT"),
        pokemon: window.NEXA_CODES.redeemUrl("pokemon", "10M1NTRNR"),
        encode: window.NEXA_CODES.redeemUrl("genshin", " AB CD&"),
        empty: window.NEXA_CODES.redeemUrl("genshin", ""),
        unknown: window.NEXA_CODES.redeemUrl("nope", "X")
      }
    })'''))
    games = meta["games"]
    urls = meta["urls"]

    check("genshin redeemCodeParam=true", games["genshin"].get("redeemCodeParam") is True)
    check("starrail redeemCodeParam=true", games["starrail"].get("redeemCodeParam") is True)
    check("silver redeemCodeParam=true", games["silver"].get("redeemCodeParam") is True)
    check("wuwa redeemCodeParam=false", games["wuwa"].get("redeemCodeParam") is False)
    check("pokemon redeemCodeParam=false", games["pokemon"].get("redeemCodeParam") is False)

    check("starrail redeem base is https://hsr.hoyoverse.com/gift",
          games["starrail"]["redeem"] == "https://hsr.hoyoverse.com/gift")
    check("starrail base has no /ko/gift", "/ko/gift" not in games["starrail"]["redeem"])

    check("redeemUrl genshin ?code=", urls["genshin"] == "https://genshin.hoyoverse.com/ko/gift?code=GENSHINGIFT")
    check("redeemUrl starrail ?code=", urls["starrail"] == "https://hsr.hoyoverse.com/gift?code=STARRAILGIFT")
    check("redeemUrl silver ?code=",
          urls["silver"] == "https://silverpalace.elementagames.com/special/gift/?code=SILVERPALACE1214")
    check("redeemUrl wuwa no query", urls["wuwa"] == "https://wutheringwaves.kurogames.com/")
    check("redeemUrl pokemon no query", urls["pokemon"] == "https://pokemonkorea.co.kr/pokemon_champions")
    check("redeemUrl strips spaces + encodes", urls["encode"] == "https://genshin.hoyoverse.com/ko/gift?code=ABCD%26")
    check("redeemUrl empty code keeps base", urls["empty"] == "https://genshin.hoyoverse.com/ko/gift")
    check("redeemUrl unknown game returns empty", urls["unknown"] == "")
else:  # pragma: no cover
    check("quickjs available", False)

# --- /codes/ 페이지 마크업·스크립트 ------------------------------------------
check("codes page has data-redeem-code", "data-redeem-code" in html)
check("codes page has data-redeem-game", "data-redeem-game" in html)
check("codes page has data-redeem-auto", "data-redeem-auto" in html)
check("codes page has one redeem-link template", html.count('class="redeem-link"') == 1)
check("expired branch has no redeem-link (dead-tag precedes used-toggle else branch)",
      re.search(r'<span class="co-dead-tag"[^\n]*\n\s*: \'<label class="used-toggle"', html) is not None)
check("codes page has toast action buttons", "data-toast-used" in html and "data-toast-undo" in html)
check("codes page has toast-act style", ".toast-act" in html and ".toast.has-act" in html)
check("codes page has auto toast copy", "코드를 채워 열었어요 · 리딤 확인만 누르세요" in html)
check("codes page has manual toast copy", "코드 복사됨 · 게임에서 붙여넣기만 하세요" in html)
check("codes page has auto label (ko)", 'autoLabel: "바로 교환 ↗"' in html)
check("codes page has auto label (en)", 'autoLabel: "Redeem ↗"' in html)
check("codes page has auto label (zh-hant)", 'autoLabel: "立即兌換 ↗"' in html)
check("codes page no stale /ko/gift link for starrail", "hsr.hoyoverse.com/ko/gift" not in html)
check("codes page howto has fixed starrail gift url", "https://hsr.hoyoverse.com/gift" in html)
check("codes page explains prefill flow", "코드가 자동으로 채워진 공식 교환 페이지" in html)
check("codes page keeps existing data-copy handler", 'getAttribute("data-copy")' in html)
check("codes page keeps existing used checkbox handler", 'getAttribute("data-used")' in html)
check("codes page keeps syncing used state", "NexaSync.emit(LS_USED)" in html)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
