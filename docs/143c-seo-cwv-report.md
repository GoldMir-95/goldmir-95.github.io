# 143-C 전 페이지 SEO 크롤링 & CWV 감사 리포트

- **기준:** `source 7fa6f39` (`dist/` 콘텐츠 123 · HTML 162) / 테스트 `tests/143c/test_143c_seo_cwv_audit.py`
- **실측 결과:**
  1. **SEO 전수 크롤링:** 162 HTML 깨진 내부 링크 **0** · 중복 `<title>`/`<meta description>` **0** · `canonical` **100% 일치** · JSON-LD 문법 오류 **0**.
  2. **CWV 실측(Playwright 390/1280px):** `/ko/`·`/lol/`·`/pokemon/`·`/silver-palace/` 모두 **LCP `< 2.5s`**, **CLS `< 0.1`**, 가로 오버플로 **0**. *(참고: `/codes/@390` 초기 쿠폰 접힘 CLS `0.5858`은 141-B 패키지 5 개선 권고)*
  3. **GA4 동의 게이트:** 동의 전 요청 0 · 동의 후 1회(`__NEXA_GA4_LOADED__`, `__NEXA_PV_FORWARDED__`) · 호스트/GPC 가드 확인.
- **판정:** **PASS (GO)**.
