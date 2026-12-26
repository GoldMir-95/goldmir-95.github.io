# 138~142-B 루틴·피벗·공유·게이트 (2026-12-26, Draft PR · 병합·배포 안 함)

기준: source `930bd9cf` + PR #249(133~137-B) + PR #248(피클 133-A 시너지 SSOT) 결합.
새 장문·배너 없음, 경쟁 브랜드 전면 표기 없음, 데이터에 없는 수치 날조 없음.

## 138-B
1. TFT 시너지 실연동: `data/tft/meta.json`의 덱별 `traits_meta[]`·전역 `traits_meta`를
   허브 `#tft-data`에 그대로 실어 덱 테이블 `.dk-syn`(최대 3+`+N`)·아코디언·상세 모달
   `.tchips`에 [공식 아이콘+활성 숫자/짧은 라벨] 표시. `count=null`은 `short_label`만,
   이미지 실패 시 `onerror`로 아이콘만 제거하고 텍스트 폴백 유지. 잠정 덱은 툴팁에 "잠정".
2. TFT 아이템 피벗: 덱 테이블 위 토글 패널. 재료·완성 아이템 1~3개 선택 시 S/A 덱을
   일치 개수 → 평균 등수 순 정렬, 일치 아이템 `<mark>` 하이라이트. 재료는 완성템 레시피
   (`items[].a/b`) 경유 일치도 인정. 수치는 기존 덱 통계만 사용.
3. 홈 오늘의 게이머 루틴 스트립: 기존 4섹션 위 1줄. D-7 이하 활성 쿠폰(만료임박순 최대 3,
   공용 데이터 `NEXA_CODES` 판정 재사용) 1클릭 복사+토스트, 이어보기 칩
   (`nexa:resume:v1`, 임무·덱·도구 클릭 기록, 최대 3). 둘 다 없으면 스트립 자체 미렌더.
4. 실버: 체크리스트(`sp_routine`+`sp_board`) 진행중(0<완료<전체)일 때만 상단 이어하기 칩.
   LoL 증바람: 즐겨찾기(`nexa:lol:roster-fav:v1`) 칩을 증강 3택 비교기 상단에 고정,
   클릭 시 비교기에 담김. 즐겨찾기 없으면 안내 한 줄만.

## 139-B
- TFT 덱 공유 카드: 상세 모달 "덱 카드 공유" — 티어·덱명·시너지 짧은 라벨·배치(유닛·좌표·
  아이템)·링크만 텍스트로 공유/복사. 개인정보·저장값 제외.
- LoL 상황별 템트리: 선택 챔피언의 기존 `builds` 라벨에서만 AP/AD/탱/기본 분류해 1클릭 전환.
  해당 방향 빌드가 없으면 버튼을 만들지 않음(없는 템트리 날조 금지).
- ARC 로드아웃 정리: 플래너 상단에 현재 선택(증강·방패·주/보조무기·맵) 요약 칩, 변경 시 갱신.
  스킬트리 데이터가 없어 그 칸은 만들지 않고 "데이터 없음" 한 줄로 명시.

## 140-B Next.js 이관 (델타만, 운영 미노출)
정적 저장소라 실이관은 범위 밖. `docs/135b-nextjs-ui-mapping.md` 계약에 이번 컴포넌트만 추가:

| 컴포넌트 | 현재 경계 | props/입력 | state/이벤트 | 보존 키 |
|---|---|---|---|---|
| GamerRoutineStrip | nexa-132b.js 홈 | D-7 쿠폰, 이어보기 | 복사 토스트 | nexa:resume:v1 |
| TftItemPivot | nexa-132b.js TFT | 재료·완성템, S/A 덱 | 선택≤3, 정렬·하이라이트 | — (비저장) |
| TftDeckShareCard | TFT 모달 주입 버튼 | 덱·배치 | share/복사 | — |
| SilverResumeChip | nexa-132b.js 실버 | 체크 진행도 | 탭 이동 | sp_routine, sp_board |
| LolFavQuickPick | LoL 비교기 상단 | 즐겨찾기 id | pickChamp | nexa:lol:roster-fav:v1 |
| LolBuildSwitch | LoL 빌드 흐름 하단 | builds 라벨 | AP/AD/탱/기본 전환 | — |
| ArcLoadoutSummary | ARC 플래너 상단 | select 선택값 | change 갱신 | 기존 플래너 키 |
| ReportDraftSheet | 푸터 버튼+시트 | 종류·한 줄 | 로컬 draft·복사, 전송 없음 | nexa:report-draft:v1 |

이관 시 App Router 경계: 홈/허브는 Server Component 셸 + 위 클라이언트 아일랜드만
`"use client"`. localStorage 키·앵커(`#deck-<id>`)·aria 계약 유지, 토큰 `--nx-*` 그대로.

## 141-B og·제보
- og 점검 결과: base 템플릿·extra 허브 모두 og:type/site_name/title/desc/url/image
  1200×630·alt·locale + twitter card/title/desc/image/alt가 빌드 주입으로 이미 통일.
  델타로 `og:image:secure_url`(기존 og:image 복사)과 extra 허브 `twitter:url`(og:url 복사)만 보강.
- 제보: 푸터 "정보 제보" → 하단 시트(종류 칩 1탭 + 한 줄 입력 + 제보문 복사). 외부 전송·
  실연결 없음, 초안은 `nexa:report-draft:v1` 로컬 저장만. 3초 흐름 = 종류→입력→복사.

## 142-B 한줄팁·파티 UI (게이트 전, 운영 노출 금지)
- KPI 게이트(`docs/130a-kpi-gate-and-lfg-profile-schema.md`)는 실측 미수집 `PENDING`이라
  이번 PR에서 진입 UI를 렌더하지 않음. 137-B 설계(`data-community-gate` hidden 계약) 유지.
- 게이트 통과 조건(전부 충족 시에만 hidden 해제): ① KPI 실측 판정 PASS
  ② 모더레이션·신고 처리 경로 확정 ③ 개인정보 최소 수집(닉네임 외 금지) 확정.
- UI안·스키마는 137-B/130-A 문서 그대로. 이번 델타는 상태 재확인뿐, 코드 노출 0.
