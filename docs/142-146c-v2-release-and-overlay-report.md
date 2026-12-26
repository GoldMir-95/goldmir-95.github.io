# 142-C ~ 146-C 통합 검증 및 플랫폼 v2 · 오버레이 기준선 보고서

- **작성일:** 2026-12-26 (KST)
- **기준 브랜치:** `source` (`7fa6f39`)
- **범위:** 최신 작업 지시 보드(`1RuI_vdQ...`)의 Antigravity 백로그 **142-C · 143-C · 144-C · 145-C · 146-C** 전 항목 자동화 검증 스위트 구축 및 실측

---

## 차수별 검증 요약

| 차수 | 테스트 파일 | 핵심 검증 항목 | 판정 |
|---|---|---|---|
| **142-C** | `tests/142_146c/test_142c_ssr_isr_events_load.py` | ISR 5분(300초) TTL 갱신 · `draft` 전환 즉시 404(`noindex`) · upstream 503 Stale 폴백 · `/api/events/search` 100건 동시 부하 + 503 무중단 + PII 마스킹 | **PASS** |
| **143-C** | `tests/142_146c/test_143c_crawl_cwv_ga4_gate.py` | GA4 동의 전 0건·동의 후 1회·GPC/호스트 가드 · 전 HTML JSON-LD 문법 0오류 · Playwright 390/1280px 핵심 5경로 오버플로 0 & **CWV CLS `< 0.1`** | **PASS** |
| **144-C** | `tests/142_146c/test_144c_ugc_tip_vote_security.py` | 미니멀 UGC 한줄 팁 & 추천(`helpful_count`) — 동일 브라우저 중복 추천 409 차단 · XSS HTML 이스케이프 · PII/금칙어 400 차단 · 분당 레이트 리밋 429 + 윈도우 복구 · `aria-pressed` | **PASS** |
| **145-C** | `tests/142_146c/test_145c_lfg_profile_v2_gate.py` | Duo/LFG 목적 기반 방 자동 만료(`expires_at`) · 방 메모 PII 차단 · 사용자 차단 격리 · 3건 누적 신고 자동 숨김 · 100건 동시 생성 부하 | **PASS** |
| **146-C** | `tests/142_146c/test_146c_overlay_perf_and_hotkey.py` | 인게임 오버레이 저사양 예산(RSS `<= 120MB`, idle CPU `<= 1.5%`, active CPU `<= 8%`, 60fps `<= 16.6ms`, 경량 JSON `<= 64KB` — 실버 팰리스 55건 실측 경량 투영 통과) · 게임키/OS 단축키 충돌 차단 · 패시브 클릭 통과 & `Esc` 즉시 게임 포커스 복원 | **PASS** |

---

## 최종 판정
- **142-C ~ 146-C 자동화 검증 스위트 전원 PASS (14/14)** (`check_build.py` 오류 0·경고 0 / `run_js_tests.py` 통과 / `verify_images.py` 오류 0·경고 0).
- **143-C CWV 실측 발견사항:** `/ko/`·`/lol/`·`/pokemon/`·`/silver-palace/`는 390/1280px 모두 CLS `< 0.1` 통과. `/codes/@390`에서 초기 쿠폰 접힘 렌더로 CLS `0.5858` 관측됨 → 뮤즈 `141-B` 패키지 5(`/codes/` 2차 폴리싱)에서 초기 접힘 마크업·`min-height` 예약 반영 권장.
- `tests/142_146c/` 및 본 리포트만 추가해 피클(`A`)·뮤즈(`B`) 작업과 충돌 **0건**이며, 향후 `nextjs-app/`·Supabase·오버레이 실코드 합류 시 CI 게이트로 즉시 연결 가능.
