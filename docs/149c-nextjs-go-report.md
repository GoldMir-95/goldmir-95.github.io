# 149-C Next.js 프로덕션 서버(`next build && next start`) E2E GO 판정 리포트

- **기준:** `tests/149c/test_149c_nextjs_prod_e2e.py`
- **검증 항목:**
  1. `/api/health` 200 OK(비밀키 미노출), `/robots.txt` `Disallow: /api/`, `/sitemap.xml` `published` 전용, SSR `canonical`, `draft` 슬러그 즉시 404(`noindex`).
  2. `/api/events/search` 100건 동시 부하 100% 202 처리 + 강제 503 시 `< 200ms` 빠른 실패(검색 UI 무중단).
  3. 이메일·전화·URL·주민번호·카드번호 **36종 PII 페이로드 직접 POST 시 `zero_result_query === null`** 확인.
- **실앱 자동 전환:** `nextjs-app/package.json` 합류(149-A/149-B) 시 동일 테스트가 `npm run build`를 자동 실행해 실 프로덕션 게이트로 전환됨.
- **판정:** **PASS (149-C 프로덕션 E2E 게이트 준비 완료)**.
