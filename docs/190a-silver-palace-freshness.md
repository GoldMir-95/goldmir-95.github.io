> **190-A 통합 사본** — 189-A 산출물 `docs/189a-silver-palace-freshness.md` 와 같은 내용입니다(190차 지시서 통합 반영).

# 189-A — 실버 팰리스 실데이터 신선도 갱신 (2026-12-28 KST)

> 기준 `origin/source` `eac6b199` · 브랜치 `feat/189a-data-density-and-seed` · 190-A 통합(Draft PR 유지, 병합·배포 안 함)
> 점검 시각: 2026-12-28 14:00~14:30 KST · 작업 범위: `data/game-data/silver-palace/**` · `data/patch-pipeline.json`(실버 checked_at 1필드) · `docs/189a-*` · `tests/189a/**`

## 1. 신선도 경계 해소 (14일 stale · 7일 warn)

`python3 scripts/auto_refresh_stale_hubs.py --as-of "2026-12-28 14:00" --json` 실측:

| | 기준일 | 경과 | 14일 경계까지 | 상태 | 비고 |
|---|---|---|---|---|---|
| 변경 전 | `2026-12-15` | 13일 | **1일 (due_soon)** | `due` | 지시서의 D-2(12-27 기준) → 12-28 14:00 실측 남은 1일 |
| 변경 후 | `2026-12-28` | 0일 | 14일 | **fresh** | `trigger.refresh_needed = false` · registry(`data/patch-pipeline.json`) 일치 |

- `data/game-data/silver-palace/meta.json` → `checked_at` `2026-12-15` → **`2026-12-28`**
- `data/patch-pipeline.json` → `games.silver-palace.checked_at` `2026-12-15` → **`2026-12-28`** (stale 감지기·`scripts/patch_pipeline_check.py` 의 기준일 원본과 일치시킴)
- `scripts/patch_pipeline_check.py --as-of "2026-12-28 14:00"` → **error 0 · warn 0 · info 5**
- `python3 scripts/game_data.py --check` → 정합성 OK (로스터 20명 · 속성 7 · 보스 표 12행 · 임무 52건)

## 2. 공식 출처 재확인 (2026-12-28 열람)

| 공식 출처 | URL | 확인한 사실 | 판정 |
|---|---|---|---|
| 공식 캐릭터 소개 | https://silverpalace.elementagames.com/ko-kr/roles | 「2026년 12월 14일 글로벌 정식 출시」 문구 · 캐릭터 소개/진영 도감 페이지 정상 열람 | official · 최신 |
| 공식 소식 목록 | https://silverpalace.elementagames.com/ko-kr/news | 최신 글: 12-24 수정사항 및 최적화 안내 · 12-19 스튜디오 편지 · 12-19/12-16/12-15 제재 내역 공지 · 12-16 안정제 특별 보급 | official · 최신 |
| 공식 수정사항 및 최적화 안내 (2026-12-24) | https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390 | 12-14~12-24 업데이트 내역 확인. **캐릭터·보스·임무 비밀번호·보상 수치 변경 없음**(최적화·버그 수정·텍스트만). 12-19 항목: 「기간 한정 공연」·「기간 한정 독백」의 다음 확정 획득 주기 카운트가 90회/70회로 바뀌던 오류 수정 → 공지 규칙(100/80) 정상화. 서브 퀘스트 「사업 확장」·「고장난 전력망 차단」 등 막힘 버그 수정 | official · **1.0 유지** |
| 공식 스튜디오 편지 (2026-12-19) | https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378 | 개막 확률·천장 공식 수치: 기간 한정 공연 5성 0.8%(종합 1.63%) · 66회부터 증가 · 99회 30% · **최대 100회 확정** / 기간 한정 독백 5성 0.8%(종합 1.75%) · 79회 14.4% · **최대 80회 확정** / 상설 공연·상설 독백 **최대 80회 확정**(상설 공연 200회 누적 선택 1회) | official · `facts.pity` **limited 100 · motive 80 · standard 80 과 일치** |

- 다음 버전 예고: 공식 스튜디오 편지(12-19)가 특별 버전 「지난날의 소망과 첫눈」을 언급했으나 **날짜·버전 번호 미공개** → `next_patch_at` 은 `null` 유지(추정 금지).
- 실버 공식 소식에는 리딤 코드(쿠폰) 공지가 없습니다 → 실버 쿠폰을 official 로 승격할 근거 없음(쿠폰 상세는 `docs/189a-coupon-dday-cleanup.md`).

## 3. 실제로 바꾼 메타데이터 / 그대로 둔 것

| 파일 | 변경 | 근거 |
|---|---|---|
| `data/game-data/silver-palace/meta.json` | `checked_at` 2026-12-28 · `sources[0]`(공식 roles) `checked_at` 2026-12-28 · 공식 소스 3건 추가(news · newsDetail?id=390 · newsDetail?id=378, 각 `kind: official`, `checked_at: 2026-12-28`) · `freshness_review` 블록 추가(재확인 결과·미재확인 섹션·다음 버전 예고) | 위 공식 출처 열람 |
| `data/game-data/silver-palace/facts.json` | `sources` 에 공식 스튜디오 편지 URL 추가 · `recheck_2026_12_28` 문자열 목록 추가(천장 3개만 공식 재확인 · 나머지 미재확인 명시). **값 변경 0 · `checked_at` 2026-12-15 유지** | 12-19 편지의 천장 수치와 `facts.pity`(limited 100·motive 80·standard 80) 대조 |
| `data/patch-pipeline.json` | `games.silver-palace.checked_at` 2026-12-28 로 동기화(그 외 필드·`updated_at` 무변경) | stale 감지기 registry 정합 |

**항목 단위로 다시 대조하지 않아 날짜를 그대로 둔 것** (정직 표기 — "재확인한 항목만 갱신"):

- `sections_checked_at`: characters/attributes/bosses/missions `2026-12-15` · missions_gate_bosses `2026-12-16` · puzzle_guides `2026-12-26` — 그대로.
- `missions.json` 52행의 `verified_at`: 48행 `2026-12-15` · 4행 `2026-12-16` — 그대로(코드·단계 개별 재대조 없음).
- `puzzle-guides.json` `verified_at` `2026-12-26` — 그대로(신선).
- `characters.json`·`attributes.json`·`bosses.json` `checked_at` `2026-12-15` — 그대로.
- `facts.json` `checked_at` `2026-12-15` — 그대로(천장 3개 외 starter_pull·gates·vitality·pity.beginner/cost 미재확인).

## 4. 189-A 허용 범위 밖이라 손대지 않고 남긴 것 (후속)

- `site/extra/silver-palace/index.html`의 표시 문구 「KR · 2026-12-16 기준」·「2026-12-15 교차 확인분 52건」은 `site/**`(189-B 뮤즈 소유·189-A 수정 금지)라 그대로입니다. 표시 기준일 갱신은 site 소유 작업에서 해 주세요.
- `data/guides/silver-palace-*.json`의 확인일·문구는 이번 변경 대상이 아닙니다(무수정).

## 5. 재현 명령

```bash
python3 scripts/auto_refresh_stale_hubs.py --as-of "2026-12-28 14:00" --json
python3 scripts/patch_pipeline_check.py --as-of "2026-12-28 14:00"
python3 scripts/game_data.py --check
pytest tests/189a/ -q
```
