# 142-C Next.js SSR/ISR · 부하 · 장애 복원력 런칭 판정 리포트

- **기준:** `source 7fa6f39` / 테스트 `tests/142c/test_142c_nextjs_e2e.py`
- **검증 항목:**
  1. ISR 5분(`revalidate = 300`) 갱신 및 `status: published → draft` 전환 시 404(`noindex`) + 사이트맵 즉시 제외 확인.
  2. Google Sheets upstream 503 장애 시 Stale 캐시 200 무중단 서빙 + 구조화 로그(`level`, `sheet_tab`, `row_count`, `stale_age_sec`) 출력 확인.
  3. `/api/events/search` 100건 동시 부하 · 503/타임아웃 강제 주입 시 검색 UI 무중단(`< 50ms`) · 이메일/전화/URL/주민번호/카드번호 36종 PII `zero_result_query === null` 검증.
- **판정:** **PASS (계약 게이트 준비 완료)** — 142-A(`nextjs-app/src/lib/sheets.ts`)·142-B(`nextjs-app/src/app/**`) 합류 시 로컬 `next build && next start` 및 Vercel Preview에 즉시 연결 가능.
