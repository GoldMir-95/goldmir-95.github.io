# 154-C 4대 레퍼런스 킬러 UX 8매트릭스 E2E & CWV/접근성 회귀 게이트 리포트

- **검증 기준**: `source 7fa6f39` + detached 결합 스택(`#268 + #266 + #271 + #269 + #262 + #265 + #264 + #273 + #274 + #275 + #276`)
- **검증 일시**: 2026-12-26 KST
- **실행 스위트**: `tests/154c/test_154c_killer_ux_8matrix.py --root /tmp/nexa-153c-stack --dist /tmp/nexa-153c-stack/dist`
- **최종 판정**: **데이터 계약 GO (6/6) / 8매트릭스 조건부 HOLD (30/32 PASS · 라이트 테마 CLS 2건 + 154-B UI 실배선 대기)**

---

## 1. PR `#274` 6종 실데이터 JSON 계약 검증 (6/6 PASS)

| 파일 | 크기 | `schema_version` | `"unverified"` 마커 | 판정 |
|---|---:|---|---:|---|
| `data/generated/meta-deltas.json` | 37,579 B | 있음 | 0 | **PASS** |
| `data/lol/daily-honey-champs.json` | 10,793 B | 있음 | 0 | **PASS** |
| `data/lol/synergy-counter-meta.json` | 114,050 B | 있음 | 55 (`확인 중` 표기 필수) | **PASS** |
| `data/game-data/silver-palace/district-time-clues.json` | 22,577 B | 있음 | 18 (`확인 중` 표기 필수) | **PASS** |
| `data/game-data/silver-palace/growth-roadmap-1-30.json` | 18,252 B | 있음 | 7 (`확인 중` 표기 필수) | **PASS** |
| `data/games/arc-raiders/loadout-compare-v2.json` | 62,009 B | 있음 | 18 (`확인 중` 표기 필수) | **PASS** |

---

## 2. 4대 허브 8매트릭스(360·390·768·1280px × dark·light = 32케이스) Playwright 실측 결과

| 지표 | 기준 | 실측 결과 | 판정 |
|---|---|---|---|
| 총 통과 케이스 | 32 / 32 | **30 / 32** | **HOLD (2건)** |
| 가로 오버플로 (`scrollWidth - clientWidth`) | `0px` | **0px (32/32)** | **PASS** |
| 최대 LCP | `< 2,500ms` | **636ms** | **PASS** |
| 최대 CLS | `< 0.1` | **0.8477** (라이트 테마 2건 초과) | **HOLD** |
| 최소 AA 텍스트 대비 | `>= 4.5:1` | **15.73:1** | **PASS** |
| 깨진 이미지 | `0건` | **0건 (32/32)** | **PASS** |
| 콘솔/런타임 `pageerror` | `0건` | **0건 (32/32)** | **PASS** |
| 1단계 수익화/내부 KPI 노출 | `0건` | **0건 (32/32)** | **PASS** |

### 실측 결함 2건 (154-B 뮤즈 확인 필요)
1. **`/tft/` @ `390×844` `light`**: `CLS = 0.8477 >= 0.1` — `data-theme="light"` 적용 시 상단/카드 레이아웃 시프트 또는 비동기 렌더 높이 미예약.
2. **`/silver-palace/` @ `360×800` `light`**: `CLS = 0.1127 >= 0.1` — 360px 좁은 폭에서 라이트 테마 전환 시 경미한 높이 변화.
   - **최소 패치안**: `<head>` 초기 인라인 테마 스크립트가 첫 페인트 전에 `data-theme`을 동기 적용하고, `site/extra/tft/index.html`·`site/extra/silver-palace/index.html` 주요 컨테이너에 `min-height` 및 `border-width` 통일(다크/라이트 간 테두리·패딩 변동 0px) 보장.

---

## 3. 154-B 킬러 UI 실배선 대기 항목
현재 결합 스택 기준 154-A(빌드 `dist/data/` 복사)·154-B(4대 허브 실데이터 화면 배선) PR 미제출 상태. 제출 시 본 스위트로 아래 4항목을 즉시 재실측한다:
1. **TFT**: `meta-deltas.json` 접이식 핫픽스 배너 + `▲/▼/NEW` 변동 배지 + 4×7 배치 복사.
2. **LoL 증바람**: `daily-honey-champs.json` 오늘의 꿀챔 TOP 5 1줄 스트립 + `synergy-counter-meta.json` AP/AD/탱 1클릭 전환 + 카운터 팁 아코디언.
3. **실버 팰리스**: `district-time-clues.json` 5대 구역 시간대 필터(☀️/🌇/🌙) + `growth-roadmap-1-30.json` Lv.1~30 체크리스트 `localStorage` 새로고침 유지.
4. **아크 레이더스**: `loadout-compare-v2.json` 무기 2종 나란히 스탯 비교기 + `?s=` 공유 복원.
