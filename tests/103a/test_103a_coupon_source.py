#!/usr/bin/env python3
"""103-A — 쿠폰 `10M1NTRNR`(포켓몬 챔피언스) 출처 보강 검증.

    python3 tests/103a/test_103a_coupon_source.py

검증 범위
  1) site/static/js/nexa-shared-data.js — pokemon:10M1NTRNR 이 `reported` 유지(공식 승격 금지),
     expireDate/ends 2026-12-31, src=Serebii 시리얼 코드 페이지, note 에 확인일 2026-12-24 와
     보강 출처(Blinkit 제휴·Serebii·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8) 기록
  2) site/extra/codes/index.html — JSON-LD FAQ·noscript 가 같은 출처 보강과 2026-12-24 재확인,
     '공식 홈페이지·공지 원문을 확인하지 못해 제보로 분류' 문구 유지
  3) 096-A·097-B 회귀 문구 유지, 공식 승격이 아님(classifyCodeStatus != official_active)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import coupon_pages as cp  # noqa: E402

SHARED = ROOT / "site/static/js/nexa-shared-data.js"
CODES = ROOT / "site/extra/codes/index.html"
SEREBII = "https://www.serebii.net/pokemonchampions/serialcode.shtml"
CHECKED = "2026-12-24"

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f" — {detail}" if detail else ""))


def main() -> int:
    data = cp.load_shared_data()
    recs = [c for c in data["active"] + data["expired"] if c.get("g") == "pokemon" and c.get("code") == "10M1NTRNR"]
    check("shared-data: pokemon:10M1NTRNR 1건 존재", len(recs) == 1, str(len(recs)))
    if recs:
        r = recs[0]
        note = str(r.get("note") or "")
        ten_active = any(c.get("g") == "pokemon" and c.get("code") == "10M1NTRNR" for c in data["active"])
        # 254-A 이중 상태: 만료 전 ACTIVE(reported) / 205-A 전환 후 EXPIRED(dead).
        if ten_active:
            check("shared-data: status reported 유지(공식 승격 안 함)", r.get("s") == "reported", str(r.get("s")))
        else:
            check("shared-data: 만료 전환 후 EXPIRED dead + 2027-01-01 00:00 KST 만료 처리",
                  r.get("s") == "dead" and "2027-01-01 00:00 KST 만료 처리" in note, str(r.get("s")))
        check("shared-data: expireDate·ends 2026-12-31 유지", r.get("expireDate") == "2026-12-31" and r.get("ends") == "2026-12-31",
              f"{r.get('expireDate')} / {r.get('ends')}")
        check("shared-data: reward 퀵 쿠폰 100장 유지", r.get("reward") == "퀵 쿠폰 100장", str(r.get("reward")))
        check("shared-data: src = Serebii 시리얼 코드 페이지(https)", r.get("src") == SEREBII, str(r.get("src")))
        check("shared-data: note 에 확인일 2026-12-24 기록", CHECKED in note and "12-24 확인" in note, note[:200])
        for needle in ("Serebii", "Blinkit", "PokéBase", "GameRant", "GamesRadar+", "Nintendo Life", "Game8"):
            check(f"shared-data: note 에 보강 출처 '{needle}'", needle in note)
        check("shared-data: note 에 공용 시리얼 코드·제휴·공식 원문 미확인 기록",
              "공용 시리얼 코드" in note and "제휴" in note and "공식" in note and ("미확인" in note or "확인 불가" in note))
        check("shared-data: note 에 기간 2026-09-09~12-31 기록", "2026-09-09~12-31" in note)

    cls = cp.classify_code(recs[0], cp.parse_verified_at(data["verified_at"])) if recs else "?"
    check("shared-data: 점검 시각 기준 공식 확인(official_active)으로 분류되지 않음", cls != "official_active", str(cls))

    html = CODES.read_text(encoding="utf-8")
    ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    faq_text = ""
    for block in ld_blocks:
        for node in json.loads(block).get("@graph", []):
            if node.get("@type") == "FAQPage":
                faq_text = node["mainEntity"][0]["acceptedAnswer"]["text"]
    check("codes: JSON-LD FAQ 찾음", bool(faq_text))
    check("codes: FAQ 에 10M1NTRNR 미검증(제보만) 분류·만료 전환 문구 유지(096-A 확인 반영·공식 승격 금지)",
          "10M1NTRNR(12월 31일까지 표기)는 공식 홈페이지·공지 원문을 확인하지 못해 미검증(제보만) 코드로 분류합니다" in faq_text
          and "2026-12-31까지 유효했고 2027-01-01 00:00 KST 만료 처리됐습니다" in faq_text
          and "사용 성공 제보로 분류" not in faq_text)
    check("codes: FAQ 에 2026-12-24 재확인·Blinkit 제휴 보도·공식 공지 없음 보강",
          "2026-12-24 재확인" in faq_text and "Blinkit 제휴 100 퀵 쿠폰 코드로 보도, 공식 공지는 없음" in faq_text,
          faq_text[:200])
    check("codes: FAQ 에 보강 매체명(추적기·매체)",
          "Serebii" in faq_text and "PokéBase" in faq_text and "GameRant" in faq_text and "Game8" in faq_text)
    check("codes: FAQ 에 '공식 확인 코드' 나열과 10M1NTRNR(제보) 구분 유지",
          "공식 확인 코드는" in faq_text and "미검증(제보만) 코드로 분류합니다" in faq_text)

    # 254-A: 첫 <noscript> 는 부트 CSS 용이라 본문 전체를 합쳐 확인한다.
    nos_matches = re.findall(r"<noscript>(.*?)</noscript>", html, re.S)
    nos_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", "\n".join(nos_matches))) if nos_matches else ""
    check("codes: noscript 에 10M1NTRNR 제보 분류·보강 출처·2026-12-24 재확인",
          "10M1NTRNR" in nos_text and "미검증 분류" in nos_text and "Blinkit 제휴 100 퀵 쿠폰 코드로 보도" in nos_text
          and "2026-12-24 재확인" in nos_text, nos_text[:240])

    check("codes: 페이지 안내에 '공식 1차 출처 없으면 제보' 규칙 문구 유지",
          "공식" in html and "제보" in html and "확인" in html)

    print(f"\n{passed} passed · {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
