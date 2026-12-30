# 219-A — `tests/149a_meta` 기존 무관 실패 4건 진단 (테스트 수정 없음)

> 기준: `origin/source` `15f21335ee363c9f4ac659f994a94ef9c61141b3` · 확인 2026-12-30 01:25 KST
> 실행: `python3 -m pytest tests/149a_meta -q` → **4 failed, 48 passed** (219-A 변경 전후 동일 — 이번 PR은 `tests/149a_meta`를 수정하지 않음)
> 방침: 이번 차수는 **원인 진단과 최소 정합안 문서화만** 한다(테스트·생성물 수정은 다음 차수).

## 1. 실패 4건 목록과 정확한 원인

| # | 테스트 | 실패 지점 | 직접 원인 | 근본 원인 |
|---|---|---|---|---|
| 1 | `TestMetaDeltaEngine::test_engine_exists_and_cli_check_passes` | `python3 scripts/compute_meta_deltas.py --check` exit≠0 — `[check] FAIL — 차이 필드: banner, baseline_status, changed_items, games, sources` | `data/generated/meta-deltas.json`(생성 `2026-12-26T18:29:42+09:00` · `as_of 2026-12-26T15:08:02+09:00`)이 **2026-12-26 15:08 TFT 통계** 기준인데, 현재 `data/tft/meta.json`은 **`updated_at 2026-12-29T20:30:25+09:00` · `checked_at 2026-12-29`** 로 갱신됨 | TFT 허브·meta 12-29 갱신(213-C/218-B) 때 **델타 엔진 재실행(`--write`)이 파이프라인에 없었다** |
| 2 | `TestMetaDeltaEngine::test_tft_items_match_source_and_previous` | `assert it["avg_place"] == src["stats"]["avg_place"]` → `4.17 == 4.16` (첫 덱 `ashe`) | 위와 동일. 델타 JSON의 덱 통계·티어가 현재 `data/tft/meta.json`과 불일치(9개 덱 평균 등수, 2개 덱 티어 S↔A 상이) | 같음 |
| 3 | `TestMetaDeltaEngine::test_engine_write_is_deterministic_modulo_generated_at` | `assert a == b` — `build_payload(now)`(현재 meta 재계산) ≠ 저장 `meta-deltas.json` | `banner`·`changed_items`·`games`·`baseline_status`·`sources` 값이 현재 원본으로 다시 계산한 값과 다름 | 같음 |
| 4 | `TestLoLSynergyCounterMeta::test_header` | `assert synergy["data_checked"] == lol["dataChecked"]["date"] == "2026-12-15"` → `'2026-12-15' == '2026-12-26'` | `data/lol/synergy-counter-meta.json` 헤더 `data_checked: "2026-12-15"`(생성 `2026-12-29T21:22:15+09:00`)인데, LoL 허브 `#lol-data.dataChecked.date`는 **`2026-12-26`**(218-A LoL 기준일 동기화)로 바뀜 | LoL 허브 `dataChecked.date` 갱신 시 `synergy-counter-meta.json` 헤더(및 테스트 고정값)를 함께 갱신하지 않음 |

## 2. TFT 델타 불일치 실측 (현재 `data/tft/meta.json` vs `data/generated/meta-deltas.json`)

| 덱 id | 델타 JSON `avg_place`·`tier` (12-26 15:08 기준) | 현재 meta `stats.avg_place`·`tier` (12-29 20:30) | 차이 |
|---|---|---|---|
| `ashe` | 4.17 · S | **4.16** · S | 평균 −0.01 |
| `jhin` | 4.29 · S | **4.34** · **A** | 평균 +0.05 · 티어 S→A |
| `kayle` | 4.29 · S | **4.32** · **A** | 평균 +0.03 · 티어 S→A |
| `qiyana` | 4.22 · S | **4.15** · S | 평균 −0.07 |
| `morde` | 4.35 · A | **4.36** · A | 평균 +0.01 |
| `jax` | 4.35 · A | **4.32** · A | 평균 −0.03 |
| `malzahar` | 4.37 · A | **4.41** · A | 평균 +0.04 |
| `ahri` | 4.76 · A | **4.65** · A | 평균 −0.11 |
| `vayne` | 4.47 · A | **4.50** · A | 평균 +0.03 |

- 나머지 2개 덱(`draven`, `viego`)은 평균·티어가 같다.
- 직전 스냅샷 `data/meta-snapshots/tft-2026-12-26T1320.json`은 `as_of 2026-12-26T13:20:08+09:00`(ashe 4.14 등)으로 그대로 유효하다. 즉 재생성하면 비교 대상은 "12-29 현재 ↔ 12-26 13:20 스냅샷"이 된다(파이프라인이 12-26 15:08 중간 스냅샷을 남기지 않아 12-26 하루 변동분이 한 델타에 합쳐짐).
- 참고: LoL 허브도 218-A에서 `dataChecked.date`가 `2026-12-15 → 2026-12-26`으로 바뀌어, `meta-deltas.json.baseline_status.lol.reason`("기준일 2026-12-15")과 synergy 헤더도 같은 원인으로 스테일이다.

## 3. 최소 정합안 (다음 차수 · 이번 PR 미적용)

### A. TFT 델타(실패 1~3)

1. (권장) TFT 기준일을 올린 뒤 `python3 scripts/compute_meta_deltas.py --write --as-of "2026-12-30T01:25:00+09:00"`로 `data/generated/meta-deltas.json` 재생성.
2. 재생성 시 12-26 15:08 중간 상태가 사라지므로, 필요하면 직전 스냅샷을 "12-29 갱신 직전" 상태로 새로 남길지 결정한다(현재 보유 스냅샷은 12-26T1320 하나뿐). 새 스냅샷을 만들지 않으면 델타는 "12-29 ↔ 12-26 13:20" 비교가 된다.
3. `tests/149a_meta/test_149a_meta_deltas.py`의 12-26 고정값(`changed_items 11`·`trend_counts {up:3,down:6,same:2}`·`ashe 4.17`·`draven A→S`·`morde S→A`·`summary` 문장 등)을 재생성 결과에 맞게 갱신한다.
4. 파이프라인 보완: TFT 허브/meta 갱신 체크리스트(213-C·218-B 절차)에 `compute_meta_deltas.py --write` + `--check`를 포함시켜 같은 스테일이 반복되지 않게 한다.

### B. LoL synergy 헤더(실패 4)

1. `data/lol/synergy-counter-meta.json` 헤더 `data_checked`를 허브 `#lol-data.dataChecked.date`(`2026-12-26`)와 동일하게 맞춘다(생성 시각 `generated_at`도 함께).
2. `tests/149a_meta/test_149a_meta_deltas.py::TestLoLSynergyCounterMeta::test_header`의 하드코딩 `"2026-12-15"`을 `"2026-12-26"`으로 갱신(또는 허브 값만 단언).
3. 같은 이유로 `meta-deltas.json`의 LoL baseline reason 문구("기준일 2026-12-15")도 재생성 때 함께 맞춘다.

## 4. 검증 명령 (수정 후)

```bash
python3 scripts/compute_meta_deltas.py --check            # OK
python3 -m pytest tests/149a_meta -q                      # 52 passed 기대
```
