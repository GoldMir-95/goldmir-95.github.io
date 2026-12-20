#!/usr/bin/env python3
"""048-E 리뷰 반영 회귀 테스트 — 공용 쿠폰(hubCodes) 정합성 검사 · 만료 전후 허브/코드센터 분류 일치.

    python3 tests/048/test_coupon_consistency_048e.py

확인 항목
  1. check_build.check_coupon_consistency() 가 현재 저장소에서 오류 0건으로 통과합니다.
  2. 회귀 시나리오(임시 저장소 사본)를 실제로 검출합니다.
     · 허브가 NEXA_CODES.hubCodes() 대신 다른 방식으로 돌아감
     · 허브에 인라인 CODES_* 배열이 다시 생김
     · 허브 렌더가 만료 코드를 활성 영역에 재노출
     · 허브 렌더가 활성 코드를 누락(필터)
     · 공용 데이터 ACTIVE 에 같은 코드가 중복
     · 실버 팰리스 활성 쿠폰 안내에 만료 코드가 남음
  3. 만료 경계 1분 전/후(정확한 시각·날짜만)에 허브(hubCodes·renderCodes)·코드센터(liveLists·codeState)·
     공용 분류가 같은 코드를 같은 구역으로 옮깁니다. 코드센터의 splitCodes 없는 폴백 분류도 같습니다.
  4. 공용 ACTIVE 에 기한이 지난 코드가 남아 있어도(자동 강등 전) 허브가 만료로 표시하면 오탐이 없습니다.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import sys
import tempfile

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(os.environ.get("NEXA_ROOT") or pathlib.Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "scripts"))
import check_build as cb  # noqa: E402

SHARED_REL = pathlib.Path("site") / "static" / "js" / "nexa-shared-data.js"
COPY_SLUGS = ("genshin", "starrail", "wuwa", "silver-palace")
HUB_GAMES = ("genshin", "starrail", "wuwa")


def run_check(root: pathlib.Path) -> list[str]:
    old_root = cb.ROOT
    cb.ROOT = root
    cb.errors.clear()
    cb._coupon_consistency_checked = False
    try:
        cb.check_coupon_consistency()
        errs = list(cb.errors)
    finally:
        cb.ROOT = old_root
        cb.errors.clear()
        cb._coupon_consistency_checked = False
    return errs


def make_repo_copy(tmp: pathlib.Path, shared_text: str | None = None) -> pathlib.Path:
    shared = shared_text if shared_text is not None else (ROOT / SHARED_REL).read_text(encoding="utf-8")
    target = tmp / SHARED_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(shared, encoding="utf-8")
    for slug in COPY_SLUGS:
        src = ROOT / "site" / "extra" / slug / "index.html"
        dst = tmp / "site" / "extra" / slug / "index.html"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return tmp


def hub_rows(shared_text: str, slug: str, iso: str) -> dict:
    ctx = cb._coupon_js_context(shared_text, "", iso)
    raw = ctx.eval(
        "JSON.stringify((function(){"
        " var h = window.NEXA_CODES.hubCodes(" + json.dumps(slug) + ", new Date());"
        " function m(list){ return list.map(function(r){ return { code: r.code.code, status: r.status }; }); }"
        " return { active: m(h.active), soft: m(h.soft), expired: m(h.expired) };"
        "})())"
    )
    return json.loads(raw)


def codes_center_state(shared_text: str, iso: str, *, fallback: bool = False) -> dict:
    html = (ROOT / "site" / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
    code_state = cb._extract_js_function(html, "codeState")
    live_lists = cb._extract_js_function(html, "liveLists")
    assert code_state and live_lists, "codes/index.html 에서 codeState/liveLists 를 찾지 못했습니다"
    ctx = cb._coupon_js_context(shared_text, "\n".join((code_state, live_lists)), iso)
    ctx.eval("var CODE_DATA = window.NEXA_CODES; var ACTIVE = CODE_DATA.active; var EXPIRED = CODE_DATA.expired;")
    if fallback:
        ctx.eval("CODE_DATA = Object.assign({}, window.NEXA_CODES); delete CODE_DATA.splitCodes;")
    raw = ctx.eval(
        "JSON.stringify((function(){"
        " var t = new Date(); var l = liveLists(t);"
        " function m(list){ return list.map(function(c){ return { g: c.g, code: c.code, status: codeState(c, t) }; }); }"
        " return { active: m(l.active), expired: m(l.expired) };"
        "})())"
    )
    return json.loads(raw)


def main() -> int:
    passed = failed = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"PASS {name}")
        else:
            failed += 1
            print(f"FAIL {name}" + (f" :: {detail}" if detail else ""))

    shared_text = (ROOT / SHARED_REL).read_text(encoding="utf-8")
    hub_html = {slug: (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
                for slug in HUB_GAMES}

    # ------------------------------------------------ 1) 현재 저장소 기준 통과
    check("현재 저장소: check_coupon_consistency() 오류 0", run_check(ROOT) == [])

    # ------------------------------------------------ 2) 회귀 시나리오 검출 (임시 사본)
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)

        base = make_repo_copy(tmp / "base")
        errs = run_check(base)
        check("사본 기준: check_coupon_consistency() 오류 0", errs == [], str(errs[:3]))

        # 2-1) hubCodes 미사용 (인라인 폴백으로 회귀)
        d = make_repo_copy(tmp / "no-hubcodes")
        p = d / "site" / "extra" / "genshin" / "index.html"
        src = p.read_text(encoding="utf-8")
        regressed = src.replace('C.hubCodes("genshin", new Date())', "{ active: [], soft: [], expired: [] }")
        assert regressed != src
        p.write_text(regressed, encoding="utf-8")
        errs = run_check(d)
        check("검출: 허브가 hubCodes() 를 쓰지 않으면 오류",
              any("hubCodes" in e and "호출이 없습니다" in e for e in errs), str(errs[:3]))

        # 2-2) 인라인 CODES_* 배열 재등장
        d = make_repo_copy(tmp / "inline-vars")
        p = d / "site" / "extra" / "wuwa" / "index.html"
        p.write_text(p.read_text(encoding="utf-8") + '\n  var CODES_ACTIVE = [\n    { code: "WUTHERINGGIFT" }\n  ];\n',
                     encoding="utf-8")
        errs = run_check(d)
        check("검출: 인라인 쿠폰 목록 var CODES_ACTIVE 재등장",
              any("인라인 쿠폰 목록 var CODES_ACTIVE" in e for e in errs), str(errs[:3]))

        # 2-3) 만료 코드 재노출
        d = make_repo_copy(tmp / "reexpose")
        p = d / "site" / "extra" / "genshin" / "index.html"
        src = p.read_text(encoding="utf-8")
        mutated = src.replace("g.active.map(function (row) {",
                              "g.active.concat(g.expired.slice(0, 1)).map(function (row) {", 1)
        assert mutated != src
        p.write_text(mutated, encoding="utf-8")
        errs = run_check(d)
        joined = "\n".join(errs)
        check("검출: 활성 영역에 만료 코드 재노출",
              "만료 코드 재노출" in joined and "#code-active 렌더 불일치" in joined, joined[:500])

        # 2-4) 렌더 누락(필터)
        d = make_repo_copy(tmp / "drop-one")
        p = d / "site" / "extra" / "genshin" / "index.html"
        src = p.read_text(encoding="utf-8")
        mutated = src.replace("g.active.map(function (row) {", "g.active.slice(1).map(function (row) {", 1)
        assert mutated != src
        p.write_text(mutated, encoding="utf-8")
        errs = run_check(d)
        joined = "\n".join(errs)
        check("검출: 허브 렌더 누락(#code-active)",
              "#code-active 렌더 불일치" in joined and "누락" in joined, joined[:500])

        # 2-5) 공용 데이터 중복 코드
        lines = shared_text.split("\n")
        idx = next(i for i, line in enumerate(lines) if line.startswith("  var ACTIVE = ["))
        first_row = lines[idx + 1].rstrip(",")
        dup_lines = lines[:idx + 2] + [first_row + ","] + lines[idx + 2:]
        d = make_repo_copy(tmp / "dup-active", shared_text="\n".join(dup_lines))
        errs = run_check(d)
        check("검출: 공용 ACTIVE 중복 코드",
              any("ACTIVE 중복 코드" in e for e in errs), str(errs[:3]))

        # 2-6) 실버 팰리스 활성 쿠폰 안내에 만료 코드가 남음
        d = make_repo_copy(tmp / "silver-expired")
        p = d / "site" / "extra" / "silver-palace" / "index.html"
        src = p.read_text(encoding="utf-8")
        marker = "활성 쿠폰</h3>"
        pos = src.find(marker)
        assert pos >= 0
        end = pos + len(marker)
        p.write_text(src[:end] + " SILVERPALACESPB" + src[end:], encoding="utf-8")
        errs = run_check(d)
        check("검출: 실버 팰리스 활성 안내에 만료 코드",
              any("SILVERPALACESPB" in e and "만료 코드가 남아 있습니다" in e for e in errs), str(errs[:3]))

    # ------------------------------------------------ 3) 만료 전후 허브 · 코드센터 · 공용 분류 일치
    boundaries = [
        ("genshin", "PJ2KEBRAYSRM", "2026-12-30T23:59:00+09:00", "2026-12-31T00:01:00+09:00"),
        ("genshin", "TSARITSASCALLTOARMS", "2027-01-16T00:58:00+09:00", "2027-01-16T01:00:00+09:00"),
        ("silver", "SILVERPALACE1214", "2026-12-22T00:58:00+09:00", "2026-12-22T01:00:00+09:00"),
    ]
    status_group = {
        "official_active": "active", "verifying_expiry": "active",
        "user_reported_success": "soft", "unverified": "soft", "expired": "expired",
    }
    for slug, code, before_iso, after_iso in boundaries:
        for iso, expect_group in ((before_iso, "active"), (after_iso, "expired")):
            label = f"{slug}:{code} @ {iso}"
            if slug in HUB_GAMES:
                rows = hub_rows(shared_text, slug, iso)
                codes_by_group = {k: {r["code"] for r in rows[k]} for k in ("active", "soft", "expired")}
                check(f"{label} hubCodes → {expect_group}",
                      code in codes_by_group[expect_group]
                      and all(code not in codes_by_group[k] for k in codes_by_group if k != expect_group),
                      str(codes_by_group))
                snap = cb._coupon_hub_snapshot(slug, hub_html[slug], shared_text, iso)
                check(f"{label} 허브 렌더 실행", "error" not in snap, str(snap.get("error")))
                if "error" not in snap:
                    els = snap["els"]
                    def rendered(cid: str) -> list[str]:
                        inner = (els.get(cid) or {}).get("innerHTML", "") or ""
                        return cb._coupon_container_codes(slug, cid, inner)
                    if slug == "genshin":
                        active_ids = rendered("code-active")
                        dead_ids = rendered("code-expired")
                    else:
                        active_ids = rendered("code-active")
                        dead_ids = rendered("code-expired")
                    if expect_group == "active":
                        check(f"{label} 허브 화면: 활성 영역에 표시·만료 영역에 없음",
                              code in active_ids and code not in dead_ids,
                              f"active={code in active_ids} dead={code not in dead_ids}")
                    else:
                        check(f"{label} 허브 화면: 만료 영역에만 표시(재노출 없음)",
                              code in dead_ids and code not in active_ids,
                              f"dead={code in dead_ids} active={code not in active_ids}")

            # 코드센터(정상 경로 + splitCodes 없는 폴백 경로)
            for fallback in (False, True):
                cstate = codes_center_state(shared_text, iso, fallback=fallback)
                act = {r["code"] for r in cstate["active"] if r["g"] == slug}
                dead = {r["code"] for r in cstate["expired"] if r["g"] == slug}
                ok = (code in act and code not in dead) if expect_group == "active" else (code in dead and code not in act)
                check(f"{label} 코드센터({'폴백' if fallback else '기본'}) → {expect_group}", ok,
                      f"active={code in act} expired={code in dead}")
                if fallback:
                    base_state = codes_center_state(shared_text, iso, fallback=False)
                    check(f"{label} 코드센터 기본·폴백 분류 동일",
                          {(r["g"], r["code"], r["status"]) for r in cstate["active"] + cstate["expired"]}
                          == {(r["g"], r["code"], r["status"]) for r in base_state["active"] + base_state["expired"]})

            # 허브 분류 == 코드센터 분류 (같은 기준 시각)
            for hub_slug in HUB_GAMES:
                rows = hub_rows(shared_text, hub_slug, iso)
                cstate = codes_center_state(shared_text, iso)
                c_act = {r["code"] for r in cstate["active"] if r["g"] == hub_slug}
                c_dead = {r["code"] for r in cstate["expired"] if r["g"] == hub_slug}
                hub_active_all = {r["code"] for r in rows["active"] + rows["soft"]}
                hub_dead = {r["code"] for r in rows["expired"]}
                c_status = {r["code"]: r["status"] for r in cstate["active"] + cstate["expired"] if r["g"] == hub_slug}
                hub_status = {r["code"]: r["status"] for r in rows["active"] + rows["soft"] + rows["expired"]}
                check(f"{iso} {hub_slug}: 허브 활성∪미확인 == 코드센터 활성",
                      hub_active_all == c_act, f"hub-code={sorted(hub_active_all - c_act)} code-hub={sorted(c_act - hub_active_all)}")
                check(f"{iso} {hub_slug}: 허브 만료 == 코드센터 만료",
                      hub_dead == c_dead, f"hub-code={sorted(hub_dead - c_dead)} code-hub={sorted(c_dead - hub_dead)}")
                check(f"{iso} {hub_slug}: 허브·코드센터 상태 판정 동일", hub_status == c_status,
                      str({k: (hub_status.get(k), c_status.get(k)) for k in set(hub_status) | set(c_status)
                           if hub_status.get(k) != c_status.get(k)}))
                for r in rows["active"]:
                    if status_group.get(r["status"]) != "active":
                        check(f"{iso} {hub_slug}:{r['code']} active 구역 상태", False, r["status"])
                for r in rows["soft"]:
                    if status_group.get(r["status"]) != "soft":
                        check(f"{iso} {hub_slug}:{r['code']} soft 구역 상태", False, r["status"])

    # ------------------------------------------------ 4) 기한 지난 ACTIVE 코드가 남아도 오탐 없음
    expired_text = shared_text.replace('"expireAt": "2027-01-16T00:59"', '"expireAt": "2026-12-19T00:59"')
    expired_text = expired_text.replace('"ends": "2027-01-16T00:59"', '"ends": "2026-12-19T00:59"')
    assert expired_text != shared_text
    with tempfile.TemporaryDirectory() as td:
        d = make_repo_copy(pathlib.Path(td) / "stale-active", shared_text=expired_text)
        errs = run_check(d)
        check("기한 지난 ACTIVE 코드(TSARITSASCALLTOARMS 과거 만료) — 허브가 만료로 표시하면 오류 0",
              errs == [], str(errs[:5]))
        rows = hub_rows(expired_text, "genshin", "2026-12-20T15:00:00+09:00")
        check("기한 지난 코드는 hubCodes 만료 구역으로 이동",
              "TSARITSASCALLTOARMS" in {r["code"] for r in rows["expired"]}
              and "TSARITSASCALLTOARMS" not in {r["code"] for r in rows["active"] + rows["soft"]})

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
