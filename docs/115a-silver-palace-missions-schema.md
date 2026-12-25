# 115-A — 실버 팰리스 `missions` 10열 시트 스키마 정합성 · 초반 임무 별칭 보강

- 작성: 2026-12-25 (KST) · 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689`(PR #184 병합본)
- 범위: `data/game-data/silver-palace/missions.json`(별칭만 가산) · 신규 `scripts/validate_missions_sheet.py` · 신규 `tests/115a/test_115a_missions_schema.py` · 이 문서
- 하지 않은 일: `scripts/build.py`·`scripts/game_data.py`·`scripts/check_build.py`·`site/extra/silver-palace/index.html`·`.github/workflows/*`·다른 데이터 수정 0, `dist/**` 미커밋, 병합·배포 안 함.

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| 10열 스키마 | `status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url` (109-A 운영팩 10열) — 기계 정의 `SHEET_COLUMNS` |
| 13필드 ↔ 10열 | 10열 전부가 52/52행에 존재. 10열 밖 `category`·`tip`·`likes` 3열은 **확장 열**로 손실 없이 함께 변환(52/52행 13필드 충족) |
| 왕복 변환 | `to_sheet_row()` → `from_sheet_row()` 결과가 실제 52행과 **완전 일치**(`roundtrip_lossless: true`) |
| 검증 | 실제 `missions.json` 문제 **0건** — 필수값 누락·빈 문자열 0, `slug` 중복 0, `verified_at` ISO 날짜 52/52, `source_url` http(s) URL 52/52 |
| 상태 필터 | 외부 노출은 `published_rows()`(`status == "published"`)만. 실제 데이터는 `published` 52 · `draft` 0 |
| 초반 임무 별칭 | 초반 11개 행에 **141개** 별칭 추가(전체 별칭 358 → 499). 기존 제목·`next_action`·`steps`·`tip`·`location_or_requirement`·가이드에 이미 적힌 표기만 사용(새 사실·새 게임 정보 없음) |

---

## 2. 10열 스키마 정의

`scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 가 유일한 기계 정의입니다. 시트 헤더 순서도 이 순서입니다(109-A 운영팩 항목 3의 10열과 같은 순서·같은 이름).

| # | 열 이름 | JSON 타입 | 시트 셀 | 필수 | 검증 규칙 |
|---|---|---|---|---|---|
| 1 | `status` | string enum | 텍스트 | **필수** | `published` \| `draft` 만 허용. 빈 값·다른 값은 오류 |
| 2 | `slug` | string | 텍스트 | **필수** | 비어 있지 않음 · `^[a-z0-9]+(-[a-z0-9]+)*$` · 시트 전체(초안 포함)에서 중복 금지 |
| 3 | `title` | string | 텍스트 | **필수** | 비어 있지 않은 문자열 |
| 4 | `aliases` | string[] | `\|` 구분(이스케이프) | 옵션 | 있으면 문자열 배열 · 각 값 비어 있지 않음 · 행 안에서 중복 금지 |
| 5 | `next_action` | string | 텍스트 | **필수** | 비어 있지 않은 문자열 |
| 6 | `location_or_requirement` | string | 텍스트 | **필수** | 비어 있지 않은 문자열 |
| 7 | `steps` | string[] | 줄바꿈(`\n`) 구분(이스케이프) | **필수** | 문자열 배열 · 1개 이상 · 각 값 비어 있지 않음 |
| 8 | `game_version` | string | 텍스트 | **필수** | 비어 있지 않은 문자열 |
| 9 | `verified_at` | date | `YYYY-MM-DD` | **필수** | 정규식 `^\d{4}-\d{2}-\d{2}$` + 실제 달력 날짜(`datetime.date.fromisoformat`) |
| 10 | `source_url` | string(url) | 텍스트 | 옵션 | 있으면 비어 있지 않은 `http://`/`https://` URL(호스트 있음, 공백 금지). 없어도 통과, 빈 문자열은 오류 |

### 확장 3열 — 10열 밖, 정적 JSON 에만 있는 필드(총 13필드)

| 열 | JSON 타입 | 시트 셀 | 필수 | 근거 |
|---|---|---|---|---|
| `category` | string | 텍스트 | **필수(확장)** | 로더 `scripts/game_data.py` `validate()` 가 빈 값을 빌드 중단 오류로 봅니다. `require_category=False` 로 끌 수 있지만 기본은 요구 |
| `tip` | string | 텍스트 | 옵션 | 로더·허브 강제 아님 |
| `likes` | integer | 정수 문자열 | 옵션 | 0 이상 정수. 현재 52/52 `0`(미사용) |

- 10열 밖의 **알 수 없는 필드**는 오류로 보지 않고 변환에서도 그대로 통과시킵니다(손실 방지).
- 113-A(PR #197, 미병합) §6.4 의 "제안 10열 표준안"(`category` 를 10열 안에 넣고 `source_url` 을 밖으로)과는 다릅니다. 115-A 지시의 10열 목록이 109-A 10열 그대로이므로 **109-A 10열을 기준 스키마**로 두고 `category` 는 확장 필수 열로 보존했습니다. 10열 자체를 바꾸는 결정은 별도입니다(§8 미확인).

---

## 3. 10열 ↔ 13필드 1:1 매핑(손실 없음)

`data/game-data/silver-palace/missions.json` 의 각 행은 13필드입니다. 10열은 그중 10개와 이름·의미가 그대로 1:1 이고, 나머지 3개는 확장 열로 뒤에 붙습니다.

```
JSON 행(13필드)  status slug title aliases next_action location_or_requirement steps game_version verified_at source_url category tip likes
시트 행           [──────────── 10열 (SHEET_COLUMNS) ────────────────────────────────────────────────────────] [── 확장 3열 ──]
```

### 시트 셀 직렬화 규칙(113-A 갭 S6 대응)

| 열 | JSON → 셀 | 셀 → JSON |
|---|---|---|
| `aliases` | 목록을 `\|` 로 이음. 값 안의 `\` → `\\`, `\|` → `\\\|`, 줄바꿈 → `\n` | `\|` 로 나누고 이스케이프 복원. 빈 셀 → `[]` |
| `steps` | 목록을 실제 줄바꿈으로 이음. 값 안의 `\` → `\\`, 줄바꿈 → `\n`(이스케이프), `\r` → `\r` | 줄바꿈으로 나누고 이스케이프 복원. 빈 셀 → `[]` |
| 나머지 10열 밖 확장 | 문자열 그대로 (`likes` 는 정수 문자열) | 문자열 그대로 (`likes` 는 정수로 복원, 숫자가 아니면 문자열 유지 → 검증에서 오류) |
| 옵션 열 빈 셀 | — | `aliases`·`source_url` 이 빈 셀이면 결과에서 **생략**(값 없음) |
| 알 수 없는 필드 | 값 그대로 통과 | 값 그대로 통과 |

- 함수: `encode_list()` · `decode_list()` · `to_sheet_row()` · `from_sheet_row()` · `to_sheet_rows()` · `from_sheet_rows()`
- 회귀 테스트가 실제 52행 전부에 대해 `from_sheet_row(to_sheet_row(row)) == row` 를 확인합니다. `aliases` 안의 `|`·`\`·줄바꿈, `steps` 안의 줄바꿈이 섞인 합성 행도 왕복을 확인합니다.

---

## 4. 검증 규칙 (구현: `scripts/validate_missions_sheet.py`)

| 규칙 | 함수 | 동작 |
|---|---|---|
| `draft` / `published` 필터 | `published_rows(rows)` · `draft_rows(rows)` | 외부 노출 목록은 `status == "published"` 행만. `draft` 는 돌려주지 않음 |
| `slug` 중복 차단 | `validate_rows()` | 시트 전체에서 같은 `slug` 가 두 번 나오면 오류(초안·공개 사이 중복도 차단) |
| 필수값 누락·빈 문자열 차단 | `validate_row()` | 필수 8열(표의 1·2·3·5·6·7·8·9)이 없거나 공백뿐이면 오류. `steps` 빈 목록·빈 항목 오류, `aliases` 빈 항목·행 안 중복 오류 |
| `verified_at` ISO 날짜 | `_is_valid_iso_date()` | `YYYY-MM-DD` 형식이 아니거나 `2026-13-40` 같은 없는 날짜면 오류 |
| `source_url` URL 형식 | `_is_valid_url()` | `http`/`https` 스킴 + 호스트 있음 + 공백 없음. 없으면 통과, 빈 문자열이면 오류 |
| 최상위 메타 | `validate_sheet()` | 최상위 `verified_at`(ISO 날짜)·`status`(enum)·`note`(문자열) 확인, `rows` 비어 있으면 오류 |
| 로더 필수 `category` | `validate_sheet(require_category=True)` | 확장 `category` 가 비어 있으면 오류 |
| 요약 | `summarize(sheet)` | 행 수 · published/draft 수 · 10열 충족 수 · 13필드 충족 수 · 왕복 무손실 여부 · 문제 목록 |

### CLI

```bash
python3 scripts/validate_missions_sheet.py                 # 기본: data/game-data/silver-palace/missions.json
python3 scripts/validate_missions_sheet.py --json          # 요약 JSON
python3 scripts/validate_missions_sheet.py --path FILE     # 다른 시트 JSON 검사
```

실제 데이터 출력:

```
[missions-sheet] /…/data/game-data/silver-palace/missions.json — 행 52 · published 52 · draft 0 · 10열 충족 52/52 · 13필드 충족 52/52 · 왕복 변환 OK
[missions-sheet] 정합성 OK
```

종료 코드 0 = 문제 없음, 1 = 문제 있음. 이 스크립트는 읽기만 하며 `build.py`·`check_build.py`·`game_data.py` 는 이번 PR 에서 건드리지 않았습니다(호출되지 않아도 독립 실행 가능).

### 기존 로더·허브와의 관계(현재 코드 사실)

- 로더 `scripts/game_data.py` `validate()`: `slug` 없음/중복, `status` ∉ {published, draft}, `category`·`title` 빈 값, `steps` 비어 있지 않은 배열 → 빌드 중단. **`next_action`·`location_or_requirement`·`game_version`·`verified_at` 형식·`source_url` 은 로더가 검사하지 않습니다** → 이 스크립트가 그 공백을 메웁니다.
- 허브 `site/extra/silver-palace/index.html` `getPublishedMissions()`: `status === "published"` && `slug`·`title`·`next_action`·`location_or_requirement`·`game_version`·`verified_at` 모두 참 && `slug` 중복 제거. 조건 밖은 조용히 제외.
- 두 곳 모두 수정하지 않았고, 이 스크립트의 규칙은 두 곳의 현재 동작과 충돌하지 않습니다(허브가 요구하는 6필드는 이 스키마의 필수 열 안에 있습니다).

---

## 5. 회귀 테스트 — `tests/115a/test_115a_missions_schema.py`

```bash
python3 -m pytest tests/115a/test_115a_missions_schema.py -v
```

| 테스트 | 확인 내용 |
|---|---|
| 실제 데이터 스키마 | 52행 전부 10열·13필드 보유, `list(to_sheet_row(row))` 순서 = 10열 + 확장 3열, 시트 10열 셀 전부 문자열, 왕복 완전 일치, `validate_sheet` 문제 0, `slug` 중복 0·정규식 통과, `verified_at` 실제 날짜, `source_url` URL, `published` 52 · `draft` 0 |
| 직렬화 왕복 | `\|`·`\`·줄바꿈이 든 합성 행의 `aliases`·`steps` 왕복 exact, 빈 목록·빈 셀 규칙 |
| `draft` 필터 | 합성 시트(published 2 · draft 1)에서 `published_rows()` 가 published 2건만 반환하고 draft 제외. 허브 JS `getPublishedMissions()` 로도 같은 결과(quickjs 있으면) |
| `slug` 중복 차단 | 같은 slug 두 행(공개·초안 혼합 포함) → 오류에 `slug 중복` 포함 |
| 필수값 누락·빈 값 | 필수 8열 각각에 대해 키 누락 / `""` / `"   "` → 오류. `status` 오류값, `steps` 빈 목록·비배열, `aliases` 빈 항목·중복 |
| 날짜·URL 형식 | 잘못된 `verified_at` 5종, 잘못된 `source_url` 5종 → 오류. 올바른 값 통과, `source_url` 없음 통과, 빈 `source_url` 오류 |
| 확장 열 | `category` 누락 → 오류, `likes` 음수·문자열 → 오류, `tip` 비문자열 → 오류, 알 수 없는 필드는 왕복 보존 |
| 초반 별칭 조회 | 실제 행에서 화면 문구·한국어 변형·영문·약칭·오타·초성 쿼리가 기대 `slug` 를 최소 순위로 찾는지 — 파이썬 포팅과 허브 실제 JS(quickjs) 양쪽으로 대조 |
| 별칭 보강 근거 | 아래 §6 의 대표 별칭이 해당 행에 실제로 들어 있는지, 모든 별칭 비어 있지 않은 문자열·행 안 중복 없음 |
| CLI | 임시 정상 파일 rc 0, 임시 나쁜 파일 rc 1 |

---

## 6. 초반 임무 별칭 보강(실제 데이터에 근거한 표기만)

대상: 프롤로그·초반 스토리 11개 행(파일 앞 0~8행 + `lockbox-early-four` + `act1-the-return`). **기존 별칭은 하나도 지우지 않고 뒤에 가산만** 했습니다.

| slug | 제목 | 별칭 수 | 추가한 것(요지) | 근거(기존 데이터 문구) |
|---|---|---|---|---|
| `constabulary-safe` | 강당 금고 비밀번호 — 1209 | 8→22 | 리버 콘스터블러리 · 강변 치안국 · 치안국 · 증거실 · 증거 보관실 · 기록관 메모 · 기록 보관소 · 강당 금고 · 경찰서 금고 · 금고 번호 · constabulary safe · safe code · 콘스타불러리 · 콘스타블러리 | `location_or_requirement`(리버 콘스터블러리), `next_action`(기록관 메모·'기록 보관소가 세워진 해'), `steps`(증거실·기록관 메모), `lockbox-early-four` 행의 '강변 치안국 증거 보관실 1209' |
| `the-peak-airship` | The Peak — 에버모어 비행선 (프롤로그) | 7→19 | 에버모어 비행선 · 더 피크 · 피크 · 연회장 · 환풍구 · 시상식 · 리빌러 · 원자로 · 실버 키네시스 · 실버-키네시스 · 사보타주 · the peak airship | 제목, `location_or_requirement`(3년 전 연회), `steps`·`tip`(연회장·환풍구·시상식·리빌러·원자로·실버-키네시스·사보타주) |
| `case-file-clues` | Case File — 마인드 팰리스 단서 5종 | 6→19 | 사건 파일 · 단서 5종 · 범죄 현장 · 현장 조사 0/3 · 녹은 철 · 원자로 파편 · 3mm 자국 · 악몽 · 전술 강습 · 탐정 사무소 · s.t.a.t.s · stats · case file clues | `next_action`(사건 파일·현장 조사 0/3), `steps`(범죄 현장·단서 5종·녹은 철·원자로 파편·3mm 자국·악몽·전술 강습·S.T.A.T.S·탐정 사무소) |
| `assistant-red-rose` | Assistant — 지원자 3인과 레드 로즈 변장 | 7→22 | 지원자 3인 · red rose · assistant red rose · 은 도난 사건 · 은 도난 · 보이스파이프 카페 · 보이스파이프 · 미스 메이드 49 · 알프 · 메이드 알프 · 서기 · 애슐리 · 증거 3개 · 가설 · 위층 서재 | 제목(지원자 3인), `next_action`(증거 3개), `steps`·`tip`(은 도난 사건·보이스파이프 카페·미스 메이드 49·알프·서기·애슐리·위층 서재·가설) |
| `the-dead-scene` | The Dead — 비 오는 골목 현장 조사 | 5→22 | 비 오는 골목 · 어두운 골목 · 실베르니아 어두운 골목 · 조사 지점 8곳 · 현장 조사 8곳 · 로비 소파 · 17:00 · 바퀴 자국 · 탄 카메라 · 원자로 잔여물 · 실베리움 · 발자국 · 거리 불량배 · 그림의 사망 · 그림 · the dead scene · dead scene | 제목(비 오는 골목), `location_or_requirement`(실베르니아 어두운 골목·17:00), `next_action`(조사 지점 8곳·로비 소파), `steps`·`tip`(바퀴 자국·탄 카메라·원자로 잔여물·실베리움·발자국·거리 불량배·그림의 사망) |
| `all-becomes-clear` | All Becomes Clear — 그림의 위장 사망 추론 | 6→19 | 모두 밝혀지다 · firtho · 코너 클리닉 · 부검 · 방화 처리제 · 색 반응 · 와인병 · 대체물 · 신발 크기 · 형광등 · 보관함 · 가장 위험한 곳 · 다른 사람들이 당신의 죽음을 믿게 하려고 | `next_action`의 화면 선택지 문구('다른 사람들이 당신의 죽음을 믿게 하려고'), `steps`(가장 위험한 곳·코너 클리닉·부검·방화 처리제·색 반응·와인병·대체물·신발 크기·형광등·보관함), 초반 가이드의 한국어 표기 '모두 밝혀지다'와 영문 'Firtho' |
| `resurrection-mystery` | 부활 미스터리 — 다중 엔딩과 재추론 | 6→12 | 리버사이드 묘지 · 묘지 거리 · 진엔딩 · 진실은 밝혀진다 · 실버 업적 · resurrection mystery | `location_or_requirement`(리버사이드 묘지 거리), `steps`·`tip`(진엔딩·실버 업적 '진실은 밝혀진다') |
| `boss-vita-et-mors` | Vita et Mors — 프롤로그 보스 | 5→16 | 비타 · et mors · vita · 두 형체 · 형제 · 스턴 게이지 4,000 · 4000 · 처형 · 궁극기 · 튜토리얼 보스 · 패링 보스 | 제목·`location_or_requirement`(두 개의 형체), `steps`·`tip`(형제·스턴 게이지 4,000·처형·궁극기·튜토리얼) |
| `boss-rex` | 렉스(Rex) — 콘스터블러리 보스 | 5→16 | 렉스 보스 · 보스 렉스 · 콘스터블러리 보스 · 경찰서 렉스 · 리버 콘스터블러리 마당 · 전격 저항 · 전격 저항 40% · 풀멘 · fulmen · 스턴 게이지 8,000 · 렉스(Rex) | 제목, `location_or_requirement`(리버 콘스터블러리 마당), `next_action`(전격(Fulmen)·전격 저항 40%), `steps`(스턴 게이지 8,000) |
| `lockbox-early-four` | 지금 바로 열 수 있는 금고 4곳 — 3842·2026·4869·1209 | 11→25 | 지금 바로 열 수 있는 금고 · 금고 4곳 · 초반 금고 4곳 · 펠릭스 금고 · 메도우 금고 · 나선 정원 · 메도우 나선 정원 · 펠릭스 2층 · 창가 방 · 강변 치안국 · 증거 보관실 · 치안국 · 수식 금고 · early lockbox | 제목(지금 바로 열 수 있는 금고 4곳), `next_action`·`steps`·`tip`(펠릭스 2층 방·메도우 창가 방·메도우 나선 정원·강변 치안국 증거 보관실·수식) |
| `act1-the-return` | The Return — Act I Scene I 첫 장면 | 7→22 | act 1 scene 1 · act i scene i · 첫 장면 · 축제 광장 · 메모아 · 술집 · 바텐더 · 늑대인간 · 퍼레이드 · 로린 · 이름 없는 재 사건 · 재 사건 · 1막 1절 · 귀환 · the return act 1 | 제목(첫 장면·Act I Scene I), `location_or_requirement`(실베르니아 축제 광장·메모아 바), `steps`·`tip`(술집·바텐더·늑대인간·퍼레이드·로린·이름 없는 재 사건), 초반 가이드의 한국어 표기 '1막 1절 귀환' |

- 전체 별칭 수 358 → 499(신규 141개). 초반 11행 별칭 길이 12~25개, 나머지 41행은 변경 0.
- 초성 검색은 허브 JS 가 별칭 한글을 초성으로 바꿔 비교(`toChoseong(a).includes(cq)`)하므로 별도 초성 문자열을 넣지 않았습니다. 추가한 한글 별칭 덕에 `ㅋㅅㅌㅂㄹㄹ`(콘스터블러리)·`ㄱㄹㄱㅁㅁ`(기록관 메모)·`ㅅㄱㅍㅇ`(사건 파일)·`ㅇㅂㅁㅇ`(에버모어)·`ㅈㅇㄷ`(진엔딩) 같은 초성 쿼리가 찾아집니다.
- 표기 변형·오타성으로 넣은 것: `콘스타불러리`·`콘스타블러리`(콘스터블러리 음차 변형), `풀멘`(Fulmen 한글 표기), `stats`(S.T.A.T.S 점 표기 우회). 게임에 없는 인물·수치·아이템·효과는 넣지 않았습니다.

---

## 7. 미확인 · 남은 일

- **비공개 Google Sheets 원본·시트 ID·동기화 코드는 여전히 저장소에 없습니다**(113-A §6.2 와 동일). 이 스키마는 정적 JSON 기준이며, 실제 시트를 읽거나 쓰지는 않습니다.
- **`draft` 행이 실제 데이터에는 0건**이라 공개 필터는 합성 샘플(파이썬 `published_rows()` + 허브 JS `getPublishedMissions()`)로만 검증했습니다.
- 10열 자체를 바꾸는 안(113-A §6.4 제안: `category` 편입, `source_url` 밖으로)은 이번 지시의 10열 목록과 달라 채택하지 않았습니다 — 표준안 확정은 사용자·메인 몫입니다.
- 109-A 의 `next_action`·`location_or_requirement`·`game_version`·`verified_at` 형식·`source_url` 은 로더(`scripts/game_data.py`)가 아직 검사하지 않습니다. 이번 PR 은 검증 스크립트를 새로 두기만 했고 로더·빌드에 연결하지 않았습니다(열린 PR #196 이 `scripts/build.py` 를 수정 중이라 충돌을 피하려는 범위 제한).
- 허브 임무 검색 탭 힌트의 예시 초성 `ㅅㄱㅌ` 는 현재 어떤 제목·별칭과도 맞지 않아 결과 0건입니다(기존 동작, 52행 기준 확인). `site/extra/silver-palace/index.html` 은 열린 PR #79·#85·#90·#127 과 겹쳐 이번 PR 에서 수정하지 않았습니다 — 문구 정리는 별건.
- `dist/assets/data/game-data/silver-palace.{js,json}` 는 추적 파일이지만 다른 PR 들과 같이 `dist/**` 는 커밋하지 않았습니다. CI(`Build and test`)가 빌드하면서 새 별칭이 반영된 번들을 만듭니다.
