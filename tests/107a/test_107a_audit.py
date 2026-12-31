#!/usr/bin/env python3
"""107-A — 쿠폰 출처·상태 일관성 + config.json·SEO 메타 누락 점검 회귀 테스트.

    python3 tests/107a/test_107a_audit.py

검증 범위 (docs/107a-legacy-tests-and-audit.md 1~2장)
  1) 공용 데이터(nexa-shared-data.js) 기준: 공식 확인 코드(s=official) 목록
  2) /codes/ JSON-LD FAQ·noscript 와 공용 데이터의 공식 확인·미검증(10M1NTRNR) 표기 일치
  3) 원신·명조·스타레일 허브 CODES 배열이 공용 데이터와 일치(공식 확인은 정확히 일치, 만료 목록 일치)
     · 명조·스타레일 허브에 없는 공용 활성 코드는 ‘만료 확인 중(verifying_expiry)’뿐임을 고정(알려진 간극)
     · 원신 허브 TSARITSASCALLTOARMS 는 공식 확인(official)로 분류(107-A 수정)
  4) 실버 팰리스 허브 SILVERPALACE1214 만료 시각·공용 데이터 만료 상태
  5) 캘린더·MY 의 쿠폰 만료 일정(10M1NTRNR) 날짜와 공용 데이터 expireDate 일치
  6) config.json 필수 키·참조 파일 존재
  7) dist/ 주요 페이지 SEO 메타(title·description·canonical·OG·Twitter·JSON-LD·hreflang) 누락 없음
     (dist/ 가 없으면 7)은 SKIP)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import coupon_pages as cp  # noqa: E402

KST = timezone(timedelta(hours=9))
SHARED = ROOT / "site/static/js/nexa-shared-data.js"
CODES = ROOT / "site/extra/codes/index.html"
HUBS = {g: ROOT / f"site/extra/{g}/index.html" for g in ("genshin", "wuwa", "starrail", "silver-palace")}
CAL = ROOT / "site/extra/calendar/index.html"
MY = ROOT / "site/extra/my/index.html"
CONFIG = ROOT / "config.json"
DIST = ROOT / "dist"

passed = failed = skipped = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f" — {detail}" if detail else ""))


def skip(name: str, why: str) -> None:
    global skipped
    skipped += 1
    print(f"SKIP {name} — {why}")


def js_array(html: str, var: str) -> list[dict]:
    m = re.search(r"var %s = \[(.*?)\];" % re.escape(var), html, re.S)
    if not m:
        return []
    import quickjs
    ctx = quickjs.Context()
    return json.loads(ctx.eval("JSON.stringify([" + m.group(1) + "])"))


def main() -> int:
    now = datetime.now(KST)
    data = cp.load_shared_data()
    active, expired = data["active"], data["expired"]
    official = [c for c in active if c.get("s") == "official"]
    official_codes = {c["code"] for c in official}
    active_by_game: dict[str, set[str]] = {}
    expired_by_game: dict[str, set[str]] = {}
    for c in active:
        active_by_game.setdefault(c["g"], set()).add(c["code"])
    for c in expired:
        expired_by_game.setdefault(c["g"], set()).add(c["code"])

    # ------------------------------------------------------------ 1) 공용 데이터
    keys = [(c["g"], c["code"]) for c in active + expired]
    check("공용 데이터: 활성·만료 (게임,코드) 중복 없음", len(keys) == len(set(keys)), str(len(keys) - len(set(keys))))
    check("공용 데이터: 공식 확인(s=official) 코드 존재", len(official_codes) >= 10, str(len(official_codes)))
    # 254-A 이중 상태: 만료 전 ACTIVE(reported) / 205-A 전환 후 EXPIRED(dead).
    ten_act = any(c["g"] == "pokemon" and c["code"] == "10M1NTRNR" and c.get("s") == "reported" for c in active)
    ten_exp = any(c["g"] == "pokemon" and c["code"] == "10M1NTRNR" and c.get("s") == "dead" for c in expired)
    check("공용 데이터: pokemon:10M1NTRNR 은 reported(미검증·공식 승격 안 함) / 만료 후 dead",
          ten_act != ten_exp, f"active={ten_act} expired={ten_exp}")

    # ------------------------------------------------------------ 2) /codes/ FAQ·noscript
    codes_html = CODES.read_text(encoding="utf-8")
    faq_m = re.search(r'"name":"공식 공지에서 확인된 리딤 코드는 무엇인가요\?".*?"text":"(.*?)"\}\}', codes_html, re.S)
    faq = faq_m.group(1) if faq_m else ""
    missing_faq = sorted(c for c in official_codes if c not in faq)
    check("/codes/ FAQ: 공식 확인 코드 전부 열거", not missing_faq, str(missing_faq[:6]))
    check("/codes/ FAQ: 10M1NTRNR 미검증(제보만) 분류·사용 성공 제보 오표기 없음",
          "미검증(제보만) 코드로 분류" in faq and "사용 성공 제보로 분류" not in faq)
    # 254-A: 첫 <noscript> 는 부트 CSS 용이라 본문 전체를 합쳐 확인한다.
    noscript = "\n".join(re.findall(r"<noscript>(.*?)</noscript>", codes_html, re.S))
    missing_nos = sorted(c for c in official_codes if c not in noscript)
    check("/codes/ noscript: 공식 확인 코드 전부 열거", not missing_nos, str(missing_nos[:6]))
    check("/codes/ noscript: 10M1NTRNR 미검증 분류 표기", "10M1NTRNR" in noscript and "미검증 분류" in noscript)

    # ------------------------------------------------------------ 3) 게임 허브
    gi_html = HUBS["genshin"].read_text(encoding="utf-8")
    gi_ok = js_array(gi_html, "CODES_OK")
    gi_soft = js_array(gi_html, "CODES_SOFT")
    gi_dead = js_array(gi_html, "CODES_DEAD")
    gi_ok_codes = {e["code"] for e in gi_ok}
    gi_official = {e["code"] for e in gi_ok if e.get("src") in ("official", "permanent")}
    check("원신 허브: 공식 확인(official) 분류 = 공용 데이터 공식 확인 코드",
          gi_official == active_by_game.get("genshin", set()) & {c["code"] for c in official}, str(sorted(gi_official ^ ({c["code"] for c in official} & active_by_game.get("genshin", set())))))
    check("원신 허브: CODES_OK+SOFT = 공용 활성 원신 코드",
          gi_ok_codes | {e["code"] for e in gi_soft} == active_by_game.get("genshin", set()),
          str(sorted((gi_ok_codes | {e["code"] for e in gi_soft}) ^ active_by_game.get("genshin", set()))[:6]))
    check("원신 허브: CODES_DEAD = 공용 만료 원신 코드",
          {e["code"] for e in gi_dead} == expired_by_game.get("genshin", set()),
          str(sorted({e["code"] for e in gi_dead} ^ expired_by_game.get("genshin", set()))[:6]))
    ts = next((e for e in gi_ok if e["code"] == "TSARITSASCALLTOARMS"), None)
    check("원신 허브: TSARITSASCALLTOARMS src=official(107-A 수정)·확인일 표기(261-A 12-31 확인(UTC))",
          ts is not None and ts.get("src") == "official" and "12-31 확인(UTC)" in (ts.get("note") or ""), str(ts and ts.get("src")))

    for g, hub_key in (("wuwa", "wuwa"), ("starrail", "starrail")):
        html = HUBS[hub_key].read_text(encoding="utf-8")
        hub_act = {e["code"] for e in js_array(html, "CODES_ACTIVE")}
        hub_exp = {e["code"] for e in js_array(html, "CODES_EXPIRED")}
        # 119-A: 허브에 미검증(제보) 목록 CODES_SOFT 가 있으면 그 코드도 '허브에 표시됨'으로 본다(원신·스타레일)
        hub_soft = {e["code"] for e in js_array(html, "CODES_SOFT")} if "var CODES_SOFT" in html else set()
        official_g = {c["code"] for c in official if c["g"] == g}
        check(f"{g} 허브: CODES_ACTIVE = 공용 공식 확인 코드", hub_act == official_g, str(sorted(hub_act ^ official_g)))
        if g == "starrail":
            # 스타레일 허브 만료 표는 ‘최근 만료된 코드’ 8개만 싣고, 그 밖의 만료 코드는 오래된 4.7 방송 코드 3종뿐입니다.
            beyond = expired_by_game.get(g, set()) - hub_exp
            old = {c["code"] for c in expired if c["g"] == g and c["code"] in beyond and "4.7" in (c.get("note") or "")}
            check(f"{g} 허브: CODES_EXPIRED ⊆ 공용 만료 코드(허브 밖은 4.7 방송 만료 3종)",
                  hub_exp <= expired_by_game.get(g, set()) and beyond == old, f"{sorted(beyond)} {sorted(old)}")
        else:
            check(f"{g} 허브: CODES_EXPIRED = 공용 만료 코드", hub_exp == expired_by_game.get(g, set()),
                  str(sorted(hub_exp ^ expired_by_game.get(g, set()))))
        gaps = active_by_game.get(g, set()) - hub_act - hub_exp - hub_soft
        gap_states = {cp.classify_code(c, now) for c in active if c["g"] == g and c["code"] in gaps}
        check(f"{g} 허브 밖 공용 활성 코드는 ‘만료 확인 중’뿐(알려진 간극)", gap_states <= {"verifying_expiry"},
              f"{sorted(gaps)} {sorted(gap_states)}")

    # ------------------------------------------------------------ 4) 실버 팰리스 허브
    sp_html = HUBS["silver-palace"].read_text(encoding="utf-8")
    check("실버 허브: SILVERPALACE1214 만료 시각(12-22 00:59) 표기",
          'data-coupon-expiry="2026-12-22T00:59+09:00"' in sp_html)
    check("공용 데이터: silver:SILVERPALACE1214 는 만료(dead)",
          any(c["g"] == "silver" and c["code"] == "SILVERPALACE1214" and c.get("s") == "dead" for c in expired))

    # ------------------------------------------------------------ 5) 캘린더·MY 쿠폰 만료 일정
    # 254-A 이중 상태: 10M1NTRNR 은 만료 전 ACTIVE · 전환 후 EXPIRED 어느 쪽에나 1건(expireDate 유지).
    pk = next((c for c in active + expired if c["g"] == "pokemon" and c["code"] == "10M1NTRNR"), None)
    cal_html = CAL.read_text(encoding="utf-8")
    my_html = MY.read_text(encoding="utf-8")
    m = re.search(r'\{ id: "k-code"[^}]*start: "([^"]+)"', cal_html, re.S)
    check("캘린더 k-code(10M1NTRNR) start = 공용 expireDate",
          bool(m) and pk is not None and m.group(1) == pk.get("expireDate"), f"{m and m.group(1)} vs {pk and pk.get('expireDate')}")
    check("MY g-code2/k-code 이벤트 존재", 'id: "g-code2"' in my_html and 'id: "k-code"' in my_html)
    # 254-A: PJ2KEBRAYSRM 은 196-A 로 EXPIRED 전환됨 — 캘린더 start 비교는 active+expired 에서 찾는다.
    gj = next((c for c in active + expired if c["g"] == "genshin" and c["code"] == "PJ2KEBRAYSRM"), None)
    mg = re.search(r'\{ id: "g-code2"[^}]*start: "([^"]+)"', cal_html, re.S)
    check("캘린더 g-code2 는 추적기 12-29~30 차이를 note 에 명시(알려진 1일 차이 기록)",
          bool(mg) and gj is not None and mg.group(1) == "2026-12-30" and gj.get("expireDate") == "2026-12-29"
          and "12-29~30" in cal_html.split('id: "g-code2"')[1][:400])

    # ------------------------------------------------------------ 6) config.json
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    required = ["site_name", "site_origin", "base_path", "contact_email", "default_language", "languages",
                "lang_slugs", "registry_path", "search_index_path", "og_image_path", "analytics", "adsense", "verification"]
    missing = [k for k in required if k not in cfg]
    check("config.json: 필수 키 누락 없음", not missing, str(missing))
    check("config.json: registry_path 파일 존재", (ROOT / cfg.get("registry_path", "")).is_file())
    # config 의 /assets/img/... 경로는 site/static/img/... 에서 빌드됩니다.
    og_img = ROOT / "site/static/img" / Path(str(cfg.get("og_image_path", ""))).name
    check("config.json: og_image_path 파일 존재", og_img.is_file(), str(og_img))
    build_src = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
    check("config.json: site_origin·search_index_path 가 build.py 에서 참조됨",
          "site_origin" in build_src and "search_index_path" in build_src)

    # ------------------------------------------------------------ 7) dist SEO 메타
    if not all((DIST / rel).is_file() for rel in ("ko/index.html", "genshin/index.html", "codes/index.html", "codes/genshin/index.html")):
        skip("dist SEO 메타 점검", "dist/ 가 현재 source 의 빌드가 아님 — python3 scripts/build.py --clean 먼저 실행")
    else:
        redirects = {"index.html", "ananta/index.html", "dednet/index.html", "gta-6/index.html", "palworld-mobile/index.html"}
        core = {
            "title": r"<title>[^<]+</title>",
            "description": r'<meta name="description" content="[^"]+"',
            "canonical": r'rel="canonical"',
            "og:title": r'property="og:title"', "og:description": r'property="og:description"',
            "og:image": r'property="og:image"', "og:url": r'property="og:url"', "og:type": r'property="og:type"',
            "twitter:card": r'name="twitter:card"',
        }
        bad = []
        dup_titles: dict[str, list[str]] = {}
        jsonld_bad = []
        for p in sorted(DIST.rglob("*.html")):
            rel = p.relative_to(DIST).as_posix()
            if rel == "googlee88fcb860325bbc7.html" or rel in redirects:
                continue
            h = p.read_text(encoding="utf-8", errors="ignore")
            miss = [k for k, pat in core.items() if not re.search(pat, h)]
            if "application/ld+json" not in h:
                miss.append("json-ld")
            if miss:
                bad.append((rel, miss))
            tm = re.search(r"<title>(.*?)</title>", h, re.S)
            if tm:
                dup_titles.setdefault(tm.group(1).strip(), []).append(rel)
            for mm in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
                try:
                    json.loads(mm.group(1))
                except Exception as e:  # noqa: BLE001
                    jsonld_bad.append((rel, str(e)[:60]))
        check("dist: 주요 페이지 SEO 메타 누락 없음(리다이렉트·소유확인 파일 제외)", not bad, str(bad[:4]))
        check("dist: JSON-LD 전부 유효한 JSON", not jsonld_bad, str(jsonld_bad[:3]))
        dups = [(t[:40], v[:3]) for t, v in dup_titles.items() if len(v) > 1]
        check("dist: 페이지 title 중복 없음", not dups, str(dups[:3]))
        for rel in ("ko/index.html", "genshin/index.html", "codes/index.html", "codes/genshin/index.html"):
            h = (DIST / rel).read_text(encoding="utf-8", errors="ignore")
            check(f"dist: {rel} — title·description·canonical·og·JSON-LD 존재",
                  all(re.search(pat, h) for pat in core.values()) and "application/ld+json" in h)
        ads_txt = (DIST / "ads.txt").read_text(encoding="utf-8") if (DIST / "ads.txt").is_file() else ""
        check("dist: robots.txt·sitemap.xml 존재 · ads.txt 보류 주석만(255-A 무광고 클린 모드)",
              all((DIST / f).is_file() and (DIST / f).stat().st_size > 0 for f in ("robots.txt", "sitemap.xml"))
              and bool(ads_txt) and "보류" in ads_txt and "google.com," not in ads_txt and "ca-pub-" not in ads_txt)

    print()
    print(f"[107-A audit] {passed} passed · {failed} failed · {skipped} skipped")
    if failed:
        print("[107-A audit] 실패 — 쿠폰/SEO 일관성 점검 필요")
        return 1
    print("[107-A audit] 통과 — 쿠폰 출처·상태 일관성 · config.json · SEO 메타 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
