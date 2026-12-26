# 151-C Auth 세션 보안 · 크로스 프로필 격리 · UGC 어뷰징 방어 리포트

- **기준:** `source 7fa6f39` / 테스트 `tests/151c/test_151c_auth_profile_ugc_e2e.py`
- **검증 항목:**
  1. **Supabase Auth JWT 보안:** 미인증 쓰기 **401**, 운영 환경(`NODE_ENV=production`) 개발용 `x-nexa-handle` 헤더 **401 차단**, 타인 프로필 수정 **403 차단**.
  2. **프로필 격리 & 개인정보:** 비공개 프로필 타인 조회 **403**, 바이오/메모 PII(전화·이메일·URL·주민번호) **400 차단**.
  3. **UGC 어뷰징 방어:** `ugc_enabled_games` 비활성 게임 **API 403 + DOM 0건**, 중복 추천 **409**, XSS HTML 이스케이프, 분당 레이트 리밋 **429**.
- **판정:** **PASS (151-C 보안 게이트 GO)**.
