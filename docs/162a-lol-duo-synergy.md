# 162-A — LoL 듀오 시너지 SSOT · 자동 수집기 · 솔로 역인덱스 · 무결성 테스트

Draft PR 기준 작업 정리. 추측 승률·표본 수는 넣지 않았고, 수록된 모든 수치는 2026-12-27 KST에
LoLalytics 공개 통계 API에서 직접 조회한 실측이다.

## 1. 산출물

| 경로 | 역할 |
|---|---|
| `data/lol/duo-synergy.json` | 듀오 시너지 SSOT — `duos[]` **432쌍**(verified 432 · unverified 0 · low_sample 0) + `champion_reverse_index` 173챔피언 |
| `scripts/sync_lol_duo_synergy.py` | 수집·조립·검증 CLI (`--check` · `--write` · `--update-solo-reverse-index`) |
| `scripts/build.py` | `copy_lol_duo_synergy_data()` 추가 — 빌드 시 무결성 검증 후 `dist/data/lol/duo-synergy.json` 복사 |
| `tests/162a/test_162a_lol_duo_synergy.py` | 무결성·날조 금지·low_sample·Data Dragon 아이콘·역인덱스·빌드 연동·오버레이 <50KB 테스트 |
| `docs/162a-lol-duo-synergy.md` | 이 문서 |

`data/lol/solo-snapshot.json` 은 **수정하지 않았다**(2절 참고). `site/**`·`dist/**`·워크플로 등 금지 영역도 무수정.

## 2. `solo-snapshot.json` 에 `top_duo_partners[]` 를 넣지 않은 이유 (중요)

기존 `tests/lol_solo/test_lol_solo.py::test_snapshot_all_champions` 이

```python
assert "win" not in json.dumps(snap["champions"][0])
```

로 챔피언 객체에 `win` 부분문자열을 금지한다(승률 필드 날조 방지 장치). `top_duo_partners[]` 의
필수 키 `duo_win_rate` 자체가 `win` 을 포함하므로, `solo-snapshot.json` 챔피언 객체에 역인덱스를
넣으면 이 테스트가 깨진다. 브리프의 폴백 조건에 따라 역인덱스를 `data/lol/duo-synergy.json` 의
`champion_reverse_index` 로 별도 저장했고, 각 챔피언에 `top_duo_partners[]`(최대 3명)를 173명 전부 채웠다.
`--update-solo-reverse-index` 는 `solo-snapshot.json` 대신 이 `champion_reverse_index` 를 `duos[]` 에서
재계산한다.

## 3. 출처와 지표 (전부 실측)

- 출처: **LoLalytics** `https://a1.lolalytics.com/mega/?ep=build-team&v=1&patch=16.24&c={champion}&lane={lane}&tier=emerald_plus&queue=420&region=all`
  - 화면 페이지: `https://lolalytics.com/lol/{champion}/build/?lane={lane}` (각 항목 `source_url`)
  - 범위: 패치 **16.24** · **에메랄드+** · 랭크 솔로/듀오(queue 420) · 전 지역(all)
  - 173챔피언 × 주 포지션 1회씩 실제 조회(실패 0). 화면 수치와 API 대조 예: Draven bottom 51.62% WR·Thresh support 52.71% WR →
    Draven+Thresh `(51.62+52.71)/2 = 52.165`, 함께 54.18% → Synergy Delta ≈ +2.02로 API `d1=2.02` 와 일치.
- 지표 매핑 (LoLalytics `team_h = ["id","wr","d1","d2","pr","n"]`):

| 우리 필드 | 출처 | 의미 |
|---|---|---|
| `duo_win_rate` | `wr` | 두 챔피언이 같은 팀일 때의 실제 승률(%) |
| `synergy_delta` | `d1` (Synergy Delta) | 함께 뛴 승률 − 두 챔피언 각자 승률의 평균 [%p] |
| `synergy_score` | `d2` (Normalised Synergy Delta) | 함께 뛴 승률 − 정규화 기대 승률 [%p] — 대표 시너지 점수 |
| `pick_rate` | `pr` | `source_champion` 의 해당 포지션 경기 중 파트너가 함께한 비중(%) |
| `games` | `n` | 함께 뛴 표본 경기 수 |
| `gold_diff_15` | — | build-team 응답에 없어 전 항목 `null` (미실측) |

- `tier` 는 출처가 주는 값이 아니라 실측 `synergy_delta` 구간을 NEXA가 편집 분류한 값이다:
  `OP ≥ +3.0%p · 1 ≥ +2.0%p · 2 ≥ +1.0%p · 3 < +1.0%p` (분포: OP 107 · 1 129 · 2 120 · 3 76). 미실측이면 `null`.
- `combo_tags`(10개 어휘: CC 연계·이니시에이트·폭딜·라인전 압박·유지력·보호·포킹·글로벌 합류·성장 스케일링·갱킹 합류),
  `one_line_tip`, `counter_duos` 는 **편집 내용**이다. `counter_duos` 는 실측 매치업 승률이 아니며 이 문서에
  실제로 수록된 쌍 ID만 가리킨다(65쌍에 설정).

## 4. 선정 규칙과 스키마

- 쌍 유형 3종: `bot_duo`(BOTTOM+UTILITY, 144) · `jg_mid`(JUNGLE+MIDDLE, 136) · `top_jg`(TOP+JUNGLE, 152).
- 각 챔피언의 주 포지션(솔로 스냅샷 `playRate` 최대, 전부 비면 `ROLE_FALLBACK` — Locke=중단) 응답에서
  `games ≥ 1000` · `pick_rate ≥ 1.0%` 인 파트너를 `synergy_score` 내림차순(동률 games)으로 상위 3명 → 합집합 **410쌍**.
  같은 쌍이 양쪽 응답에 있으면 표본이 큰 쪽을 대표값으로 쓰고(`source_champion`·`source_lane` 기록),
  같은 두 챔피언이 포지션을 바꿔 다른 유형에도 잡히면 표본이 큰 한 쌍만 남긴다(예: 사이온+제드).
- 대표 전통 조합 22쌍(`ICONIC_PAIRS`, `selection: "editorial_iconic"`)을 같은 출처 실측치로 더했다
  (xayah-rakan, kaisa-nautilus, lucian-nami, jinx-lulu, kogmaw-lulu, ashe-leona, jhin-thresh, kaisa-thresh,
  zeri-lulu, samira-rell, draven-nautilus, sivir-braum, kalista-renata, twitch-yuumi, jarvaniv-orianna,
  jarvaniv-yasuo, sejuani-yone, monkeyking-orianna, malphite-jarvaniv, renekton-elise, darius-sejuani, shen-sejuani).
  전통 조합이라도 실측 델타가 낮으면 그대로 낮게 표기한다(예: jarvaniv-orianna 49.27% · −1.52 · tier 3).
- 항목 스키마: `id`(`{pair_type}:{champ_a소문자}-{champ_b소문자}`) · `pair_type` · `champ_a`/`champ_b`(`id`, `ko`, `role`, `icon_url`) ·
  `tier` · `synergy_score` · `duo_win_rate` · `synergy_delta` · `pick_rate` · `games` · `gold_diff_15` · `combo_tags[]` ·
  `one_line_tip` · `counter_duos[]` · `patch` · `tier_bracket` · `source_url` · `status` · `low_sample` ·
  감사용 `source_champion` · `source_lane` · `selection`.
  - `low_sample = (games is not None and games < 500)`. 현재 432쌍 전부 `games ≥ 1000`(최소 951, 최대 95,895) → `false`.
  - `status: "unverified"` 항목은 수치 필드 전부 `null`·`tier null`·`source_url null`·`low_sample false` 로만 생성된다.
    이번 조회는 173챔피언 전부 실측 확보되어 unverified 0건.
  - `champ_a.icon_url` = `https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/champion/{id}.png` (16.24.1).
- `champion_reverse_index`: 173챔피언 각각 `{champ_id, ko, primary_role, top_duo_partners[]}`.
  `top_duo_partners[]` 는 그 챔피언이 속한 `duos[]` 를 `synergy_score` 내림차순으로 정렬해 최대 3명
  (`pair_id`, `champ_id`, `ko`, `role`, `duo_win_rate`, `synergy_delta`, `games`, `status`) — **173명 전부 3명**.
- `build.py`: `copy_lol_duo_synergy_data()` 가 `validate_document()` 로 173 ID·중복 0·미실측 null·tier/low_sample 규칙·
  역인덱스 정합을 검사한 뒤 `dist/data/lol/duo-synergy.json` 으로 복사한다(없으면 안내만, 손상 시 빌드 실패).

## 5. CLI

```
python3 scripts/sync_lol_duo_synergy.py --check                       # 파일 쓰지 않고 무결성 검증
python3 scripts/sync_lol_duo_synergy.py --write [--cache-dir DIR]     # LoLalytics 재조회 후 갱신(0.2s 간격)
python3 scripts/sync_lol_duo_synergy.py --update-solo-reverse-index   # duos[] → champion_reverse_index 재계산
```

## 6. 한계와 정직하게 남긴 부분

- `gold_diff_15`(또는 `lane_kill_rate`)는 출처 API에 없어 전부 `null` — 수치를 만들어 넣지 않았다.
- `tier`·`combo_tags`·`one_line_tip`·`counter_duos` 는 편집 값이다. 오버라이드가 없는 333쌍(432 − 99 편집 오버라이드)
  은 역할·특성 규칙 템플릿으로 태그·팁을 생성한다(예: 탑+정글 기본 팁 2종, 봇 듀오 CC/보호/포킹 기본 팁).
- `scripts/build_overlay_bundle.py --check` 는 **source 기준으로 이미** `overlay-app/api/generated/*.json` 3종이
  불일치(커밋본 33KB vs 기대 36~37KB)로 exit 1인 선존재 상태다. 본 작업은 `overlay-app/**` 를 수정하지 않았고,
  테스트에서 임시 `--out-dir` 로 `--check` 가 exit 0 이며 3게임 모두 비압축·gzip **< 50KB**(51,200 bytes)임을 검증한다.
- 데이터 갱신은 `--write` 실행 시점의 LoLalytics 패치·표본으로 통째로 바뀐다(`checked_at`·`generated_at` 갱신).
