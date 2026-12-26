# 155-C 최종 통합 릴리스 후보 풀 스위트 벤치마크 & 배포 승인 판정

- **검증 기준**: `source 7fa6f39` + detached 통합 스택(`#268 + #266 + #271 + #269 + #262 + #265 + #264 + #273 + #274 + #275 + #276`)
- **검증 일시**: 2026-12-26 KST
- **실행 스위트**: `tests/155c/test_155c_final_release_benchmark.py` (153-C + 154-C + 오버레이 통합)
- **최종 배포 판정**:
  - **정적 v1 운영 배포 (`source` · GitHub Pages)**: **GO** (PR `#268` 기준 `콘텐츠 123 · HTML 162 · 오류 0 · 경고 0`, JS 테스트·이미지 감사 0 오류)
  - **풀 스택 v2/v3 통합 배포 (`nextjs-app/` + `overlay-app/` + `ananta`)**: **CONDITIONAL HOLD (`153-A/B`, `154-A/B`, `155-A/B` 머지 후 재실측 필요)**

---

## 1. 트랙별 최종 벤치마크 요약

| 영역 | 게이트 기준 | 현재 실측 | 판정 | 담당 해소 트랙 |
|---|---|---|---|---|
| 정적 v1 빌드·링크·SEO·이미지 | 오류 0 · 경고 0 | `HTML 162 · 오류 0 · 경고 0` | **GO** | 완료 (`#268`) |
| `ananta` 정식 편입 | `EXTRA_APPS` 편입 · `HTML 163+` | `False` (12항목 누락) | **HOLD** | `153-A` + `153-B` |
| `nextjs-app/` TS strict 빌드 | `prototypes/` 0건 · `KeyboardEvent` 0건 | 10파일 14건 + 1건 충돌 | **HOLD** | `153-B` |
| `nextjs-app/` 실API 8종 | 전 라우트 존재 · 401/403/400/422/304 | `manner`·`webhook` 2종 미생성 | **HOLD** | `153-A` |
| 4대 허브 PR `#274` 6종 JSON | 스키마 유효 · `unverified` 정직 표기 | 6/6 유효 (`unverified` 98건 마킹) | **GO** | 완료 (`#274`) |
| 4대 허브 8매트릭스 (32케이스) | 오버플로 0 · LCP `<2.5s` · CLS `<0.1` · AA `>=4.5` | 30/32 PASS (`LCP 636ms`, `AA 15.73`, 라이트 CLS 2건) | **HOLD** | `154-B` |
| 인게임 오버레이 v1 | `< 50KB` · ETag 304 · 샘플 0 · 포커스 비탈취 | 3번들 `< 50KB` PASS · `SILVER_SAMPLE` 잔존 · 2번들 stale | **HOLD** | `153-B` + `154-A` |
| 보안/PII · Auth/UGC/LFG 계약 | PII 35+ 차단 · Flag 403 · HMAC 401 | 153-C/155-C 하네스 100% PASS | **GO** | `153-A` 실배선 후 실서버 재확인 |

---

## 2. 즉시 실행 가능한 배포 전략 권고

1. **즉시 배포 가능 (정적 v1)**: 사용자 승인 시 PR `#268`을 중심으로 중복 PR 7건(`#252·#253·#254·#255·#256·#259·#263`) 정리 후 `source`에 즉시 반영 가능.
2. **풀 스택 v2/v3 최종 GO 전환 조건 (5건)**:
   - `153-B` PR: `nextjs-app/src/` 10개 파일 `prototypes/` import 제거, `LfgBoardClient.tsx:375` `KeyboardEvent` 수정, `site/extra/ananta/index.html` 10항목 보강, `overlay-app/ui/overlay.js` `SILVER_SAMPLE` 제거 및 ETag 304 실배선.
   - `153-A` PR: `tests/113a` 충돌 해결, `data/i18n.json` `hub.ananta.*` 추가, `manner`·`webhook` API 라우트 2종 추가, `auth-adapter.ts` `verifySupabaseJwt` 기본 연결.
   - `154-A/B` PR: `dist/data/` 복사 + 4대 허브 킬러 UI 배선 + `/tft/`·`/silver-palace/` 라이트 테마 CLS `< 0.1` 마감 + `build_overlay_bundle.py` 번들 재빌드.
   - 위 PR 제출 즉시 `tests/153c`, `tests/154c`, `tests/155c` 3종을 결합 워크트리에서 1회 재실행해 **전 항목 GO** 최종 확정.
