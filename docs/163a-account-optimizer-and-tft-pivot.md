# 163-A — 실버 팰리스 계정 최적화 엔진 · TFT 증강 복합 피벗

## 1. 결과 요약

| 구분 | 경로 |
|---|---|
| 실버 팰리스 계정 최적화 SSOT | `data/game-data/silver-palace/account-optimizer.json` |
| 검증·추천 엔진 (CLI) | `scripts/validate_account_optimizer.py` |
| TFT 증강·재료 복합 피벗 매핑 | `data/tft/meta.json` (`decks[].aug_tags` · `decks[].core_augments` · `aug_pivot`) |
| 회귀 테스트 | `tests/163a/test_163a_account_optimizer_and_tft_pivot.py` |

- 기존 파일 수정은 `data/tft/meta.json` 확장(필드 추가)뿐입니다. 기존 키·허브 UI 계약은 그대로입니다.
- 모든 값은 저장소 SSOT(`characters.json` · `attributes.json` · `facts.json` · 가이드 · 성장 로드맵 · 허브 `#tft-data`)에서
  정규화했습니다. 점수 가중치는 **NEXA 편집 가중치**이며 게임 확률·승률이 아닙니다(`status=editorial`).

## 2. 실버 팰리스 계정 최적화

### 데이터 정규화 (`account-optimizer.json`)
- **캐릭터 20명** — `characters.json` roster 그대로: id·name·en·rarity(4/5)·attr(7속성)·role(4역할)·roleLabel·obtain(free/banner/soon)·
  공명(attributes.resonance)·`guide_partners`(캐릭터 가이드 partners의 ID 변환)·`listed_by_guide_count`·`synergy_tags`.
- **무과금 접근성** — `obtain=free` 6명 + 스토리 첫 뽑기 확정 알프(`alf`) = `f2p_access` 7명. `red-rose`(soon)는 접근성 없음.
- **파티 규칙** — 4인 · 4역할(dealer/breaker/support/sustain) · 3+1 공명(같은 속성 3 + 다른 속성 1) ·
  보스 스턴 8,000 = 경직 600×14회(attributes.json roleTip.breaker).
- **점수(RECO) 가중치(편집)** — 역할 충족 20×4 · 4역할 균형 +8 · 중복 역할 +2 · 공명(3+1 32 / 4동속 26 / 2 12 / 1 0) ·
  격파 +12(주력 속성 일치 +4) · 생존 +12(일치 +4) · 가이드 파트너 쌍 +3 · 파트너 3인 완성 +8 · 5성 +2 · 무과금 +1.
  정렬: 총점 ↓ → 역할 ↓ → 공명 ↓ → 희귀 ↓ → 접근성 ↓ → member ID 오름차순.

### 활력 240 소모 루트 (3구간 · 합계 240, 초과 0)
| 구간 | 루트 | 합계 |
|---|---|---|
| `early` (위기 등급 1 · Lv.1~30) | 전투 훈련×4(120) · 자금 모으기×2(60) · 모티브 분석×1(30) · 잠재 탐색×1(30) | 240 |
| `mid` (위기 등급 2~4 · Lv.20~60) | 임플리먼트 게이트×3(90) · 잠재 탐색×2(60) · 사건 회고×1(60) · 메서드 수행×1(30) | 240 |
| `end` (위기 등급 4~7 · Lv.60~80) | 사건 회고×1(60) · 임플리먼트 게이트×2(60) · 힐베르트 호텔 체크인×1(60) · 메서드 수행×1(30) · 자금 모으기×1(30) | 240 |

- 비용은 1.0 확인값만 사용: 일반 게이트 30 · 사건 회고 60(주 3회·주간 180) · 호텔 체크인 인센티브 60.
- 활력 150 이상 소모라 도시 순찰 100스텝의 `활력 150 소모 60`을 함께 충족합니다.

### CLI
```bash
python3 scripts/validate_account_optimizer.py --check
python3 scripts/validate_account_optimizer.py --owned detective,tinsley,susan,gratia --stage early [--json]
python3 scripts/validate_account_optimizer.py --tft-check
python3 scripts/validate_account_optimizer.py --tft-fit --augments "복제 생성" --components bf --json
```
- 보유 4인 미만 → `parties: []` + 무료 보충 후보 안내 · 정확히 4인 → 1개 · 다수(20명, 4,845조합) → TOP 3.
- 중복 ID는 1회만 반영, 알 수 없는 ID는 무시하고 `unknown_ids`로 보고. 활력 0~240 범위 밖·모르는 stage는 `ValueError`.

## 3. TFT 증강 + 재료 아이템 복합 피벗 (`data/tft/meta.json`)

- **허브 카탈로그만 참조** — 증강 20종(골드 7·프리즘 13, `augment_patch 19.1`) · 재료 8종 · 완성 아이템 36종 · 덱 11종.
  없는 증강/아이템/덱 ID는 0건입니다.
- **실버 등급** — 저장소 증강 카탈로그에 실버 데이터가 없어 `core_augments.silver`는 전 덱 `[]`입니다(`grade_status.silver = not_in_catalog`).
- 덱별 `core_augments` = `{prism:[1~2], gold:[1~2], silver:[]}`(모두 허브 증강 이름, 등급 일치).
  `aug_tags`는 `core_augments` 태그 합집합(9개 태그: reroll·tempo·item·emblem·ad·ap·tank·scaling·universal)과 정확히 일치합니다.
  선택 근거는 `aug_pivot.core_evidence`에 기록(`deck_augs` · `augFit` · `augment_fit` · `catalog_universal`).
- **적합도 가중치(편집)** — `core_augment 50` · `tag_match 10`(최대 2태그) · `universal 6` ·
  `component_item 12`(덱 유닛 아이템에 쓰는 재료 개수, 최대 3) · `component_tag 6` · `deck_tier`(S 4 / A 2).
- 확장 필드는 `build_overlay_bundle.py`가 선별하지 않으므로 번들 크기 불변(가장 큰 tft 36,007 B < 50KB).

## 4. 검증 결과

- `pytest tests/163a/` 22 passed · `pytest tests/126a tests/133a` 34 passed.
- `scripts/validate_account_optimizer.py --check` / `--tft-check` → 오류 0건.
- `scripts/sync_tft_meta.py --check` · `--offline --json` → ok, drift 0.
- `build_overlay_bundle.py --out-dir <tmp>` → tft 36,007 / lol 37,687 / silver-palace 31,536 B, `--check` OK.
- `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` · `python3 tests/run_js_tests.py` 통과.

## 5. 미확인·주의

- 스테이지별 활력 30·40·60 값은 출시 전 테스트 빌드 정리가 섞여 패치로 조정될 수 있음(1.0 입장 화면 표시 기준).
- 호텔 체크인 드랍 개수, 100스텝 결정 총량(자료마다 50~140), 리필 가격 상승 횟수는 미확인으로 `unverified`에 기록.
- 실버 등급 증강·승률/확률 기반 덱 적합도는 저장소에 실측 출처가 없어 넣지 않았습니다(편집 가중치만).
