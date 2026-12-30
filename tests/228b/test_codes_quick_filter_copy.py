#!/usr/bin/env python3
"""228-B /codes/ 퀵 필터(1탭)·44px 원클릭 복사·aria-live 토스트 통일 회귀 테스트.

기존 게임 칩(★ 즐겨찾기·전체·5게임)·미사용만·보기 방식 세그먼트·토스트를 재사용하고
델타만 검증한다: 전 폭 44px, 칩 aria-label 개수, 필터 결과 안내, 포커스 유지,
복사 성공 시에만 ✓ 피드백, 같은 토스트 재낭독.
"""
import subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/codes/index.html").read_text(encoding="utf-8")
passed = failed = 0
def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"PASS {name}")
    else: failed += 1; print(f"FAIL {name} {extra}")

def main() -> int:
    global passed, failed
    passed = failed = 0

    # --- 정적: 중복 구현 없이 기존 퀵 필터 재사용 ---
    check("quick filter chips single row", HTML.count('id="chips-active"') == 1
          and 'id="co-unused-toggle"' in HTML and 'id="co-sort"' in HTML)
    check("existing storage keys unchanged", all(k in HTML for k in
          ["nexa:codes:used", "nexa:codes:game", "nexa:codes:fav",
           "nexa:codes:unusedonly", "nexa:codes:sort", "nexa:codes:reportedExpired"]))
    check("shared data still single source", "nexa-shared-data.js" in HTML)

    # --- 정적: 44px 통일 (데스크톱 포함) ---
    for name, rule in [
        ("chip 44", "body .co-chip{min-height:44px;align-items:center}"),
        ("sort segment 44", "body .co-sort button{min-height:44px}"),
        ("search 44", "body .co-search input{min-height:44px;height:44px}"),
        ("copy button 44", "body .co .code-btn{min-height:44px}"),
        ("copy button mobile 48 kept", "@media (max-width:640px){body .co .code-btn{min-height:48px}}"),
        ("toast action 44", "body .toast-act{min-height:44px"),
        ("return btn 44", "body .co-return-btn{min-height:44px}"),
        ("focus ring", "body .co-chip:focus-visible,body .co .code-btn:focus-visible"),
        ("toast safe-area", "body .toast{bottom:calc(18px + env(safe-area-inset-bottom,0px))}"),
        ("boot reserve raised", "html.nx-codes-boot #panel-active .co-toolbar{min-height:132px}"),
        ("boot reserve mobile unchanged", "@media (max-width:640px){html.nx-codes-boot #panel-active .co-toolbar{min-height:115px}}"),
    ]:
        check(f"css {name}", rule in HTML)

    # --- 정적: aria-live 통일 ---
    check("toast aria-atomic", '<div class="toast" id="toast" role="status" aria-live="polite" aria-atomic="true"></div>' in HTML)
    check("filter status live region", 'id="co-filter-status" role="status" aria-live="polite" aria-atomic="true"' in HTML
          and ".co-sr-only{" in HTML)
    check("chip aria-label builder", "function chipLabel(g, n)" in HTML and "활성 코드 " in HTML and "미사용 " in HTML)
    check("copy aria-label has game", 'esc(GAMES[c.g].label + " " + c.code)' in HTML)
    check("copy feedback only on success wiring",
          'copyText(btn.getAttribute("data-copy"), btn);' in HTML
          and "clearCopied(btn)" in HTML and '"✓ " + text + " 복사했습니다"' in HTML)
    check("redeem toast check prefix", '"✓ 코드 복사됨 · 게임에서 붙여넣기만 하세요"' in HTML
          and '"✓ 코드를 채워 열었어요' in HTML)
    check("focus restore + pressed chip scroll",
          "restoreChipFocus(boxId," in HTML and 'scrollPressedChip("chips-active")' in HTML)

    def extract_fn(name):
        i = HTML.index(f"function {name}("); depth = 0
        for j in range(HTML.index("{", i), len(HTML)):
            depth += {"{": 1, "}": -1}.get(HTML[j], 0)
            if depth == 0: return HTML[i:j + 1]
        raise ValueError(name)

    js = r"""
    const assert = require('assert');
    // ---------- chipRow: 5게임+전체+★, aria-label 개수 ----------
    const ORDER = ["silver","genshin","wuwa","starrail","pokemon"];
    const GAMES = {silver:{label:"실버 팰리스"},genshin:{label:"원신"},wuwa:{label:"명조"},
                   starrail:{label:"스타레일"},pokemon:{label:"포켓몬 챔피언스"}};
    let state = {game:"genshin", favsOnly:false, unusedOnly:false};
    const esc = s => String(s);
    const codeState = c => c.dead ? "expired" : "official_active";
    const isUsedId = c => !!c.used;
    const favGameCount = () => 2;
    """ + extract_fn("chipRow") + r"""
    const rows = [
      {g:"genshin",code:"A"},{g:"genshin",code:"B",used:true},{g:"wuwa",code:"C"},
      {g:"pokemon",code:"D",dead:true},
    ];
    const active = chipRow(rows, "active");
    assert.ok(active.includes('data-fav-filter="1"'), "fav chip");
    assert.ok(active.includes('aria-label="전체 게임 활성 코드 3개, 미사용 2개"'), "all label: " + active);
    assert.ok(active.includes('aria-label="원신 활성 코드 2개, 미사용 1개"'), "genshin label");
    assert.ok(active.includes('aria-label="명조 활성 코드 1개, 미사용 1개"'), "wuwa label");
    assert.ok(active.includes('data-game="pokemon" aria-pressed="false" aria-label="포켓몬 챔피언스 활성 코드 0개, 미사용 0개"'), "zero game still 1-tap");
    assert.strictEqual((active.match(/data-game=/g) || []).length, 6, "all + 5 games");
    const expired = chipRow(rows, "expired");
    assert.ok(expired.includes('aria-label="전체 게임 만료 코드 4개"'), "expired label");
    assert.ok(!expired.includes("co-chip-unused"), "expired has no unused badge");

    // ---------- scrollChipIntoView ----------
    """ + extract_fn("scrollChipIntoView") + r"""
    let box = {scrollLeft:0, clientWidth:200};
    scrollChipIntoView(box, {offsetLeft:300, offsetWidth:80});
    assert.strictEqual(box.scrollLeft, 188, "scroll right to pressed chip");
    scrollChipIntoView(box, {offsetLeft:40, offsetWidth:80});
    assert.strictEqual(box.scrollLeft, 32, "scroll left to pressed chip");
    box = {scrollLeft:50, clientWidth:200};
    scrollChipIntoView(box, {offsetLeft:80, offsetWidth:80});
    assert.strictEqual(box.scrollLeft, 50, "visible chip: no scroll");
    scrollChipIntoView(null, null); scrollChipIntoView(box, {}); // 가드

    // ---------- announceFilter: 비웠다가 넣기(재낭독) + 개수 ----------
    let timers = [];
    const window = {setTimeout:(fn,ms)=>{timers.push(fn);return timers.length;},
                    clearTimeout:()=>{}};
    let statusEl = {textContent:"이전 안내"};
    const document = {getElementById:id => id === "co-filter-status" ? statusEl : null};
    const activeCardCount = () => 7;
    const liveLists = () => ({expired:[{g:"genshin"},{g:"wuwa"}]});
    const matchesQuery = () => true;
    const matchesGame = c => c.g === state.game;
    """ + extract_fn("announceFilter") + r"""
    announceFilter("chips-active");
    assert.strictEqual(statusEl.textContent, "", "cleared first for re-announce");
    timers.splice(0).forEach(fn => fn());
    assert.strictEqual(statusEl.textContent, "원신 활성 코드 7개");
    state.unusedOnly = true;
    announceFilter("chips-active", "마감 임박순 · ");
    timers.splice(0).forEach(fn => fn());
    assert.strictEqual(statusEl.textContent, "마감 임박순 · 원신 활성 코드 7개 · 미사용만");
    announceFilter("chips-expired");
    timers.splice(0).forEach(fn => fn());
    assert.strictEqual(statusEl.textContent, "원신 만료 코드 1개");
    console.log("node part1 ok");
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js); path = f.name
    r = subprocess.run(["node", path], capture_output=True, text=True)
    check("node chip/scroll/announce logic", r.returncode == 0 and "node part1 ok" in r.stdout, r.stderr[-500:])

    js2 = r"""
    const assert = require('assert');
    let timers = [];
    const window = {setTimeout:(fn,ms)=>{timers.push(fn);return timers.length;},
                    clearTimeout:()=>{}};
    function classListStub(){ const s = new Set(); return {
      add:(...c)=>c.forEach(x=>s.add(x)), remove:(...c)=>c.forEach(x=>s.delete(x)),
      contains:c=>s.has(c)}; }
    let toastEl = {textContent:"", classList:classListStub()};
    let toastTimer = null, toastActTimer = null;
    let clipOk = true, execOk = true;
    const navigator = {clipboard:{writeText:t => clipOk ? Promise.resolve() : Promise.reject(new Error("denied"))}};
    const document = {
      createElement:() => ({value:"", style:{}, setAttribute(){}, select(){}}),
      body:{appendChild(){}, removeChild(){}},
      execCommand:() => execOk,
    };
    const copyFlashMap = new WeakMap();
    """ + extract_fn("toast") + "\n" + extract_fn("clearCopied") + "\n" + extract_fn("flashCopied") + "\n" + extract_fn("copyFallback") + "\n" + extract_fn("copyText") + r"""
    function btnStub(){ const cp = {textContent:"복사"};
      return {cp, classList:classListStub(), querySelector:sel => sel === ".cp" ? cp : null}; }
    (async () => {
      // 성공: ✓ 토스트 + ✓ 복사됨 플래시
      let btn = btnStub();
      copyText("CODE1", btn);
      await Promise.resolve(); await Promise.resolve();
      assert.strictEqual(toastEl.textContent, "✓ CODE1 복사했습니다");
      assert.ok(toastEl.classList.contains("is-on"));
      assert.strictEqual(btn.cp.textContent, "✓ 복사됨");
      assert.ok(btn.classList.contains("is-copied"));

      // 같은 코드 재복사: 비웠다가 다시 넣어 aria-live 재낭독
      timers = [];
      copyText("CODE1", btn);
      await Promise.resolve(); await Promise.resolve();
      assert.strictEqual(toastEl.textContent, "", "cleared before re-announce");
      timers.splice(0).forEach(fn => fn());
      assert.strictEqual(toastEl.textContent, "✓ CODE1 복사했습니다");

      // 클립보드 거부 + 폴백 실패: 플래시 없음/정정 + 실패 토스트만
      clipOk = false; execOk = false;
      btn = btnStub(); btn.cp.textContent = "✓ 복사됨"; btn.classList.add("is-copied");
      copyText("CODE2", btn);
      await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
      assert.strictEqual(btn.cp.textContent, "복사", "flash reverted on failure");
      assert.ok(!btn.classList.contains("is-copied"));
      assert.ok(toastEl.textContent.includes("복사가 막혔습니다"), toastEl.textContent);

      // 클립보드 거부 + 폴백 성공: ✓ 피드백
      execOk = true; btn = btnStub();
      copyText("CODE3", btn);
      await Promise.resolve(); await Promise.resolve(); await Promise.resolve();
      assert.strictEqual(toastEl.textContent, "✓ CODE3 복사했습니다");
      assert.strictEqual(btn.cp.textContent, "✓ 복사됨");
      console.log("node part2 ok");
    })().catch(e => { console.error(e); process.exit(1); });
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js2); path = f.name
    r = subprocess.run(["node", path], capture_output=True, text=True)
    check("node toast/copy feedback logic", r.returncode == 0 and "node part2 ok" in r.stdout, r.stderr[-500:])

    print(f"{passed} passed, {failed} failed")
    return 1 if failed else 0


def test_codes_quick_filter_copy():
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
