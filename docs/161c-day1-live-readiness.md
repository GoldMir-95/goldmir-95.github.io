# 161-C 실배포 Day 1 라이브 준비도 · SEO · CWV · GA4 동의 게이트 리포트

- **검증 기준**: `source d6fb7c8` 로컬 정적 빌드(`dist/`) 실브라우저 실측
- **검증 일시**: 2026-12-27 16:24 KST
- **실행 스위트**: `tests/161c/test_161c_day1_live_gate.py`

---

## 1. Day 1 필수 경로 HTTP · SEO · JSON-LD · KPI 노출 실측 (6/6 PASS)

| 경로 | HTTP | `canonical` | `JSON-LD` | 1단계 수익화·내부 KPI(`200명`·`15%`) 노출 | 판정 |
|---|---:|---|---:|---|---|
| `/robots.txt` | `200` (`241B`) | — | — | `0건` | **PASS** |
| `/sitemap.xml` | `200` (`94,934B`) | — | — | `0건` | **PASS** |
| `/ko/` | `200` | 있음 | `1개` | `0건` | **PASS** |
| `/silver-palace/` | `200` | 있음 | `1개` | `0건` | **PASS** |
| `/tft/` | `200` | 있음 | `2개` | `0건` | **PASS** |
| `/lol/` | `200` | 있음 | `1개` | `0건` | **PASS** |

## 2. GA4 동의 게이트 & CWV 준비도
- **GA4 동의 전 외부 요청**: **`0건`** (`google-analytics.com` · `googletagmanager.com` 사전 전송 차단 확인)
- **운영 도메인 실배포 직후 실행 명령**:
  ```bash
  python3 tests/161c/test_161c_day1_live_gate.py --base-url https://goldmir-95.github.io
  ```
- **잔여 CWV 마감**: 모바일 CLS 4건(`/ko/@390`, `/tft/@390 dark`, `/silver-palace/@360`, `/lol/@390`)은 뮤즈 `160-B` 반영 즉시 재실측한다.
