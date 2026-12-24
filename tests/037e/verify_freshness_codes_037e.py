#!/usr/bin/env python3
"""037-E ① 신선도 배지 — 코드센터(QuickJS) 검증 [폐기 · SUPERSEDED 2026-12-24, 103-A]

폐기 사유
  - 이 테스트는 2026-12-21 14:12(KST) 데이터셋 스냅샷에 고정된 구버전 어서션이다.
    코드 15종의 기대 기준일을 2026-12-21로 못 박고, 활성 카드 37건 · `data-checked="2026-12-21 14:12 KST"` ·
    2026-12-22 00:59 만료 SILVERPALACE1214 · 2026-12-28 00:00 경계를 전제한다.
  - 이후 096-A(10M1NTRNR reported 강등·note 갱신) · 097-B(스타레일 만료 분류) ·
    101-A(STARRAILZZERO 공식 추가, 데이터셋 12-23 확인) · 코드센터 안내 문구 갱신으로
    스냅샷 수치가 모두 어긋나 47건 중 22건이 실패한다(2026-12-24 최신 source 884dcb4f 실측).
  - 같은 규칙(기준일 산정 · 7일 경과 '확인 필요' · 공식 URL만 공식 링크 · 없으면 정직하게
    '공식 링크 없음(확인 필요)')을 최신 데이터 기준으로 다시 검증하는 테스트가 이미 있다.

대체 테스트
  - tests/094a/test_coupon_pages_094a.py — C1~C3(기준일·7일 경계·공식 URL 규칙), D/E(카드·정적 요약 계약)
  - tests/035e/verify_coupon_timer_035e.py — 만료 경계 타이머·JSON-LD/noscript 정합성(103-A에서 최신 SSOT 동적 검증으로 갱신)
  - tests/run_js_tests.py — 코드센터 스크립트 동작(리딤 링크·상태 분류 등)

이 파일은 위 대체 테스트로 흡수되었으며, 실행 시 폐기 안내만 출력하고 통과(exit 0)로 끝낸다.
"""
from __future__ import annotations

import sys


def main() -> int:
    print("[037-E 코드센터 신선도] SUPERSEDED — 2026-12-21 스냅샷 테스트 폐기(103-A).")
    print("  대체: tests/094a/test_coupon_pages_094a.py · tests/035e/verify_coupon_timer_035e.py · tests/run_js_tests.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
