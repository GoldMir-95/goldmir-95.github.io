#!/usr/bin/env python3
"""096-A 확인 · 사이트 전반 정합성 점검 회귀 검사 (fix/sitewide-096a-consistency-audit).

    python3 tests/096a-consistency/test_096a_consistency_audit.py

검사 범위
  1) 096-A(PR #160, CLOSED) 반영 대조 — 공용 데이터 pokemon:10M1NTRNR(s=reported, Serebii),
     /codes/ FAQ·noscript 의 10M1NTRNR 미검증 표기, 096a 문서·테스트 존재, 오타 코드(2-Z) 잔존 여부
  2) 쿠폰 상태 정합성 — /codes/ FAQ 의 공식 확인 코드 누락 여부, 허브 CODES 배열 ⊆ 공용 데이터,
     허브 정적 활성 개수·확인일 표기(원신 9·12-23, 스타레일 6·12-24), 스타레일 FAQ 최신 코드
  3) 링크·플레이스홀더 — arc-raiders 푸터 이스케이프된 이스케이프 인용부호/단일 중괄호 {BASE}
     잔존 여부, HTML 속성의 미치환 플레이스홀더·역슬래시 검사(전체 site/extra)
  4) 독립 도구 앵커 — data/tool-pages.json published 도구의 anchor 가 허브 HTML 에 존재
  5) (dist 가 있으면) 내부 링크·앵커·미치환 플레이스홀더 재검증
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
SHARED = SITE / "static" / "js" / "nexa-shared-data.js"
CODES_HTML = SITE / "extra" / "codes" / "index.html"
ARC_HUB = SITE / "extra" / "arc-raiders" / "index.html"
GI_HUB = SITE / "extra" / "genshin" / "index.html"
SR_HUB = SITE / "extra" / "starrail" / "index.html"
WU_HUB = SITE / "extra" / "wuwa" / "index.html"
DOC_096A = ROOT / "docs" / "096a-next-seo-data.md"
TEST_096A = ROOT / "tests" / "096a" / "test_096a_seo_data.py"
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
NOW = "2026-12-24T14:30:00+09:00"

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f" — {detail}" if detail else ""))


def block(text: str, name: str) -> list[dict]:
    m = re.search(r"  var %s = \[\n(.*?)\n  \];" % name, text, re.S)
    if not m:
        raise AssertionError(f"{name} 블록을 찾지 못했습니다")
    out = []
    for line in m.group(1).split("\n"):
        s = line.strip()
        if not s:
            continue
        out.append(json.loads(s.rstrip(",")))
    return out


def js_array(html: str, var: str) -> list[dict]:
    """JS 배열 리터럴을 quickjs 로 평가해 JSON 으로 읽습니다(허브 인라인 CODES_* 용)."""
    import quickjs
    m = re.search(r"var\s+%s\s*=\s*\[" % re.escape(var), html)
    if not m:
        return []
    i = m.end() - 1
    depth, j, instr, q = 0, i, False, ""
    while j < len(html):
        c = html[j]
        if instr:
            if c == "\\":
                j += 2
                continue
            if c == q:
                instr = False
        else:
            if c in "\"'":
                instr, q = True, c
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    break
        j += 1
    ctx = quickjs.Context()
    return json.loads(ctx.eval("JSON.stringify(" + html[i:j + 1] + ")"))


class AttrScanner(HTMLParser):
    """<script>·<style> 밖 HTML 속성에서 미치환/오염된 링크 속성을 수집합니다."""

    LINK_ATTRS = ("href", "src", "action", "data-href", "data-url")

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_raw = 0
        self.bad: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.in_raw += 1
            return
        if self.in_raw:
            return
        for k, v in attrs:
            if k in self.LINK_ATTRS and v is not None:
                if "\\" in v or re.search(r"(?<!\{)\{(BASE|ORIGIN)\}", v):
                    self.bad.append((tag, k, v[:120]))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.in_raw:
            self.in_raw -= 1


def main() -> int:
    shared_text = SHARED.read_text(encoding="utf-8")
    active = block(shared_text, "ACTIVE")
    expired = block(shared_text, "EXPIRED")
    codes_html = CODES_HTML.read_text(encoding="utf-8")

    # ---------------------------------------------------------------- 1) 096-A 반영 대조
    # 254-A 이중 상태: 2027-01-01 00:00 KST 만료 전에는 ACTIVE(reported), 205-A 전환 후에는 EXPIRED(dead).
    pk_act = next((c for c in active if c["g"] == "pokemon" and c["code"] == "10M1NTRNR"), None)
    pk_exp = next((c for c in expired if c["g"] == "pokemon" and c["code"] == "10M1NTRNR"), None)
    pk = pk_act or pk_exp
    check("096-A: pokemon:10M1NTRNR 이 활성 또는 만료 목록에 1건 존재", pk is not None and not (pk_act and pk_exp))
    if pk_act:
        check("096-A: s=reported (공식 웹 출처 미확인)", pk_act.get("s") == "reported", str(pk_act.get("s")))
        check("096-A: src=Serebii 시리얼코드 페이지·https",
              pk_act.get("src", "").startswith("https://www.serebii.net/"))
        check("096-A: expireDate 2026-12-31 유지", pk_act.get("expireDate") == "2026-12-31", str(pk_act.get("expireDate")))
        check("096-A: note 에 12-24 확인·공식 웹 출처 미확인 기록(103-A 보강으로 확인일 갱신)",
              "12-24 확인" in pk_act.get("note", "") and "공식 웹 출처 미확인" in pk_act.get("note", ""))
    elif pk_exp:
        check("096-A(만료 전환 후): s=dead", pk_exp.get("s") == "dead", str(pk_exp.get("s")))
        check("096-A(만료 전환 후): src=Serebii 시리얼코드 페이지·https",
              pk_exp.get("src", "").startswith("https://www.serebii.net/"))
        check("096-A(만료 전환 후): expireDate 2026-12-31 유지", pk_exp.get("expireDate") == "2026-12-31", str(pk_exp.get("expireDate")))
        check("096-A(만료 전환 후): note 에 12-24 확인·공식 웹 출처 미확인·2027-01-01 00:00 KST 만료 처리 기록",
              "12-24 확인" in pk_exp.get("note", "") and "공식 웹 출처 미확인" in pk_exp.get("note", "")
              and "2027-01-01 00:00 KST 만료 처리" in pk_exp.get("note", ""))
    check("096-A: docs/096a-next-seo-data.md 존재", DOC_096A.exists())
    check("096-A: tests/096a/test_096a_seo_data.py 존재", TEST_096A.exists())

    # /codes/ FAQ · noscript 의 10M1NTRNR 상태 표기 — shared 판정은 unverified('미검증') 이다.
    faq_m = re.search(r'"name":"공식 공지에서 확인된 리딤 코드는 무엇인가요\?".*?"text":"(.*?)"\}\}', codes_html, re.S)
    faq = faq_m.group(1) if faq_m else ""
    check("codes FAQ: 10M1NTRNR 표기 존재", "10M1NTRNR" in faq)
    check("codes FAQ: 10M1NTRNR 은 '미검증(제보만)' 분류로 표기", "미검증(제보만) 코드로 분류" in faq)
    check("codes FAQ: 10M1NTRNR 을 '사용 성공 제보'로 오표기하지 않음", "사용 성공 제보로 분류" not in faq)
    # 254-A: 첫 <noscript> 는 부트 CSS 용이라 본문 전체를 합쳐서 확인한다(2026-12-31 페이지 개편 반영).
    noscript = "\n".join(re.findall(r"<noscript>(.*?)</noscript>", codes_html, re.S))
    check("codes noscript: 10M1NTRNR 기한이 지난 코드 목록·미검증 분류",
          "기한이 지난 코드: 포켓몬 챔피언스 <span class=\"mono\">10M1NTRNR</span>(2026-12-31 만료됨·공식 원문 미확인이라 미검증 분류" in noscript)

    # 오타 코드(2-Z)는 사용자 화면·데이터에 남아 있지 않아야 한다. (정정 기록 문서·테스트만 허용)
    typo_hits = []
    for p in list(SITE.rglob("*.html")) + list(SITE.rglob("*.js")) + list((ROOT / "data").rglob("*.json")):
        try:
            if "STARRAILZZERO" in p.read_text(encoding="utf-8", errors="ignore"):
                typo_hits.append(str(p.relative_to(ROOT)))
        except OSError:
            pass
    check("오타 코드 STARRAILZZERO(2-Z) 가 site/·data/에 없음", not typo_hits, str(typo_hits[:5]))
    check("3-Z 코드 STARRAILZZZERO 가 공용 데이터·/codes/·스타레일 허브에 존재",
          all("STARRAILZZZERO" in t for t in (shared_text, codes_html, SR_HUB.read_text(encoding="utf-8"))))

    # ---------------------------------------------------------------- 2) 쿠폰 상태 정합성
    official = [c for c in active if c.get("s") == "official"]
    # 261-A: 신규 공식 2종(TSARITSA·HAPPYNEWYEAR) 추가 → 활성 official 16건(196-A PJ2KEBRAYSRM 만료 후 · 254-A 10M 만료 후)
    check("공용 데이터: 활성 official 16건(261-A 신규 공식 2종 반영)", len(official) == 16, str(len(official)))
    keys = [(c["g"], c["code"]) for c in active + expired]
    check("공용 데이터: 활성·만료 (게임,코드) 중복 없음", len(keys) == len(set(keys)))
    check("codes FAQ: 공식 확인 코드 16건 전부 열거",
          all(c["code"] in faq for c in official),
          str([c["code"] for c in official if c["code"] not in faq]))
    check("codes FAQ: GS73XOQOTQ(GS73X 묶음) 포함",
          "GS73XOQOTQ" in faq and "GS73XOQOTQ" in noscript)

    # 허브 CODES 배열은 공용 데이터의 부분집합이어야 한다(허브가 없는 코드를 지어내지 않음).
    gi_hub = GI_HUB.read_text(encoding="utf-8")
    sr_hub = SR_HUB.read_text(encoding="utf-8")
    wu_hub = WU_HUB.read_text(encoding="utf-8")
    shared_active = {(c["g"], c["code"]) for c in active}
    shared_expired = {(c["g"], c["code"]) for c in expired}

    def hub_codes(html: str, var: str) -> list[str]:
        return [c.get("code") for c in js_array(html, var)]

    gi_ok_rows = js_array(gi_hub, "CODES_OK")
    gi_ok = [c.get("code") for c in gi_ok_rows]
    gi_soft = hub_codes(gi_hub, "CODES_SOFT")
    gi_dead = hub_codes(gi_hub, "CODES_DEAD")
    check("원신 허브: CODES_OK+SOFT 가 공용 활성 원신 코드와 일치",
          {("genshin", x) for x in gi_ok + gi_soft} == {k for k in shared_active if k[0] == "genshin"},
          str({("genshin", x) for x in gi_ok + gi_soft} ^ {k for k in shared_active if k[0] == "genshin"}))
    check("원신 허브: CODES_DEAD 가 공용 만료 원신 코드와 일치",
          {("genshin", x) for x in gi_dead} == {k for k in shared_expired if k[0] == "genshin"},
          str(set(gi_dead) ^ {k[1] for k in shared_expired if k[0] == "genshin"}))
    sr_act = hub_codes(sr_hub, "CODES_ACTIVE")
    sr_exp = hub_codes(sr_hub, "CODES_EXPIRED")
    check("스타레일 허브: CODES_ACTIVE ⊆ 공용 활성(스타레일)",
          {("starrail", x) for x in sr_act} <= shared_active)
    check("스타레일 허브: CODES_EXPIRED ⊆ 공용 만료(스타레일)",
          {("starrail", x) for x in sr_exp} <= shared_expired)
    wu_act = hub_codes(wu_hub, "CODES_ACTIVE")
    wu_exp = hub_codes(wu_hub, "CODES_EXPIRED")
    check("명조 허브: CODES_ACTIVE ⊆ 공용 활성(명조) · CODES_EXPIRED ⊆ 공용 만료(명조)",
          {("wuwa", x) for x in wu_act} <= shared_active and {("wuwa", x) for x in wu_exp} <= shared_expired)

    # 허브 정적(no-JS) 활성 개수·확인일 표기가 동적으로 계산되는 값과 일치해야 한다.
    check("스타레일 허브: 정적 활성 개수 6 (탭·카드·레일)",
          '<small id="tabcount-codes">6</small>' in sr_hub
          and 'id="code-count">6개 활성</span>' in sr_hub
          and 'id="rail-code-count">6개</span>' in sr_hub
          and len(sr_act) == 6)
    check("스타레일 허브: 만료 11개 표기 = CODES_EXPIRED 11",
          'id="code-dead-count">11개</span>' in sr_hub and len(sr_exp) == 11)
    check("스타레일 허브: 코드 확인일 2026-12-24 표기", "2026-12-24 확인 · 계정당 1회" in sr_hub)
    sr_faq_m = re.search(r'"name":"지금 쓸 수 있는 리딤 코드는\?".*?"text":"(.*?)"\}\}', sr_hub, re.S)
    sr_faq = sr_faq_m.group(1) if sr_faq_m else ""
    check("스타레일 허브 FAQ: STARRAILZZZERO·2026-12-24 기준 반영",
          "STARRAILZZZERO" in sr_faq and "2026년 12월 24일 기준" in sr_faq, sr_faq[:120])
    check("스타레일 허브 FAQ: 살아 있는 코드 6종 모두 열거",
          all(x in sr_faq for x in sr_act), str([x for x in sr_act if x not in sr_faq]))

    # 원신 허브: 정적 활성 개수 = CODES_OK 중 기한 내 active(official/permanent/event/found)
    # 261-A: TSARITSA·HAPPYNEWYEAR 추가로 CODES_OK 10개(전부 기한 내) → 10.
    gi_active_n = 10
    gi_in_date = [c for c in gi_ok_rows
                  if (c.get("src") == "checking")
                  or (c.get("exp") and c["exp"] < NOW)
                  or (c.get("expDate") and c["expDate"] < "2026-12-24")]
    gi_active_calc = len(gi_ok_rows) - len(gi_in_date)
    check("원신 허브: 정적 활성 개수 10 = CODES_OK 기한 내 항목 수(탭·레일)",
          '<small id="tabcount-codes">10</small>' in gi_hub
          and 'id="rail-code-count">10개</span>' in gi_hub
          and gi_active_calc == gi_active_n, str(gi_active_calc))
    check("원신 허브: 코드 확인일 2026-12-31 표기(노트·FAQ 와 일치)",
          '<small id="codes-checked">2026-12-31 확인</small>' in gi_hub
          and "2026년 12월 31일 확인 기준" in gi_hub
          and all("12-31 확인(UTC)" in (c.get("note") or "")
                  for c in gi_ok_rows if c.get("src") == "official"))

    # ---------------------------------------------------------------- 3) 링크·플레이스홀더
    arc = ARC_HUB.read_text(encoding="utf-8")
    check("arc-raiders 푸터: 아크 레이더스 홈 링크 이중 중괄호 {{BASE}}",
          '<li><a href="{{BASE}}/arc-raiders/">아크 레이더스 홈</a></li>' in arc)
    check("arc-raiders 푸터: GitHub 이슈·문의 링크 정상 href",
          '<a href="https://github.com/GoldMir-95/goldmir-95.github.io/issues">GitHub 이슈</a>' in arc
          and '<a href="{{BASE}}/ko/contact/">문의 페이지</a>' in arc)
    check("arc-raiders: 이스케이프된 인용부호 href=\\\\\" 잔존 없음", '=\\\\"' not in arc)
    check("arc-raiders: 단일 중괄호 {BASE} 잔존 없음", re.search(r"(?<!\{)\{BASE\}", arc) is None)

    bad_files = {}
    for p in sorted(SITE.rglob("*.html")):
        sc = AttrScanner()
        sc.feed(p.read_text(encoding="utf-8", errors="ignore"))
        if sc.bad:
            bad_files[str(p.relative_to(ROOT))] = sc.bad[:3]
    check("전체 site HTML 속성에 미치환 플레이스홀더·역슬래시 없음", not bad_files, str(list(bad_files)[:5]))

    # ---------------------------------------------------------------- 4) 독립 도구 앵커
    tp = json.loads(TOOL_PAGES.read_text(encoding="utf-8"))
    published = [t for t in tp["tools"] if t.get("status") == "published"]
    check("tool-pages: published 도구 15종(103-B 원신·스타레일 천장 + 105-B 스타포스·명조 튜닝 반영)", len(published) == 15, str(len(published)))
    missing_anchor = []
    for t in published:
        hub_html = (SITE / "extra" / t["hub"] / "index.html").read_text(encoding="utf-8", errors="ignore")
        if f'id="{t["anchor"].lstrip("#")}"' not in hub_html:
            missing_anchor.append(t["id"])
    check("tool-pages: 모든 도구 anchor 가 허브 HTML 에 존재", not missing_anchor, str(missing_anchor))

    # ---------------------------------------------------------------- 5) dist 가 있으면 빌드 산출물도 재검증
    # 커밋된 dist/ 는 최신 source 빌드가 아닐 수 있어(PR 은 dist 를 원복하고 CI 가 빌드),
    # 이 점검의 빌드 표식이 보일 때만 실행하고 아니면 건너뜁니다.
    dist_fresh = False
    if DIST.exists() and (DIST / "starrail" / "index.html").exists():
        dist_fresh = "STARRAILZZZERO(12-23 HoYoLAB 공식 게시" in (DIST / "starrail" / "index.html").read_text(encoding="utf-8")
    if dist_fresh:
        dist_bad_links: list[str] = []
        pages = sorted(DIST.rglob("*.html"))
        parsed_ids: dict[Path, set[str]] = {}
        for f in pages:
            raw = f.read_text(encoding="utf-8", errors="ignore")
            sc = AttrScanner()
            sc.feed(raw)
            for tag, k, v in sc.bad:
                dist_bad_links.append(f"{f.relative_to(DIST)}: {k}={v}")
            # template 내용은 문서 DOM 밖이므로 제외합니다.
            body = re.sub(r"<template\b.*?</template>", "", raw, flags=re.S)
            parsed_ids[f] = set(re.findall(r'\bid="([^"]+)"', body))
        check("dist: 미치환 플레이스홀더·역슬래시 링크 속성 없음", not dist_bad_links, str(dist_bad_links[:5]))
        check("dist: arc-raiders 푸터 문의 링크가 /ko/contact/ 로 치환됨",
              "/ko/contact/" in (DIST / "arc-raiders" / "index.html").read_text(encoding="utf-8"))
        broken = []
        for f in pages:
            raw = f.read_text(encoding="utf-8", errors="ignore")
            # <script> 안 문자열은 HTML 속성이 아니므로 비웁니다(템플릿은 실제 링크라 유지).
            markup = re.sub(r"<script\b.*?</script>", "", raw, flags=re.S | re.I)
            for attr in ("href", "src"):
                for value in re.findall(rf'{attr}="([^"]+)"', markup):
                    if value.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:", "//")):
                        continue
                    sp = urlsplit(value)
                    path = unquote(sp.path)
                    if not path:
                        target, frag = f, sp.fragment
                    elif path.startswith("/"):
                        t = DIST / path.lstrip("/")
                        if path.endswith("/") or t.is_dir():
                            t = t / "index.html"
                        target, frag = t, sp.fragment
                    else:
                        target, frag = (f.parent / path).resolve(), sp.fragment
                        if path.endswith("/") or target.is_dir():
                            target = target / "index.html"
                    if not target.exists():
                        broken.append(f"{f.relative_to(DIST)} -> {value}")
                        continue
                    if frag and target in parsed_ids and frag not in parsed_ids[target]:
                        broken.append(f"{f.relative_to(DIST)} -> {value} (anchor)")
        check("dist: 모든 내부 링크·앵커 대상 존재", not broken, str(broken[:5]))
    else:
        print("SKIP dist 검증 — dist/ 가 이 변경(빌드)을 반영하지 않음(빌드 후 다시 실행)")

    print(f"[096a-consistency] {passed} passed · {failed} failed")
    if failed:
        return 1
    print("[096a-consistency] 모두 통과 — 096-A 반영·쿠폰 상태·링크 정합성 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
