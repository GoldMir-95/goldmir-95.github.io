# 126~130-B UI/테마/컴포넌트 마감 (2026-12-26)

기준 `source` `1e2b9de` (릴리스 PR #230 병합본). 지시보드 126차(03:55 KST) 뮤즈
126-B 즉시 지시 + 백로그 127~130-B를 한 Draft PR로 순차 반영. 병합·배포 안 함.
수치·게임 데이터 무변경, 새 게임 추가 없음, 경쟁 브랜드 전면 표기 없음.

## 126-B 배포 전 UI/테마/컴포넌트 최종 마감
- 전역 `:focus-visible` 링을 `data-component` 밖 요소(a/button/input/select/
  textarea/summary/[tabindex])까지 확장 (`--nx-comp-focus` 토큰).
- 실버 팰리스·LoL 증바람·포켓몬 챔피언스 허브 button/summary/select 최소
  높이 44px(`--nx-touch`), `touch-action: manipulation` (ARC는 123-B 반영분 유지).
- `prefers-reduced-motion` 전 허브·컴포넌트 transition/animation 사실상 정지 +
  `scroll-behavior: auto`.
- 상호 연결 현행 확인(테스트로 고정): 검색 0건 고정 CTA 3종
  (codes·silver-palace·lol), 복사 토스트 `aria-live="polite"`,
  푸터 Opt-Out `FooterOptOutToggle`/`AnalyticsOptOutToggle`, 도구 점프 칩
  `ToolQuickNav`.

## 127-B Next.js 이관 경계 (MissionSearchClient · AnalyticsOptOutToggle)
| 컴포넌트 | 현행 위치 | 상태/저장 | 접근성 계약 |
|---|---|---|---|
| MissionSearchClient | 실버 팰리스 `#tab-search` (`data-component` 신설) | 검색어·초성 매칭, 서버 전송 없음 | `role=tabpanel`, 입력 `aria-label`, 지우기 버튼 라벨 |
| AnalyticsOptOutToggle | build.py GA4 로더 + 푸터 토글 | `nexa:analytics:consent/optout` (키 유지) | `aria-pressed`, 동의 전 수집 0건 |
| SearchBox/SearchEmptyCtas | chrome/search.js | 0건 CTA 3종 고정 | 라이브 리전 `aria-live=polite` |
- App Router 파일 자체는 정적 범위 밖이라 미생성(가짜 스캐폴딩 금지).
  이관 시 위 경계·`--nx-comp-*` 토큰만 옮기면 된다.

## 128-B 게임별 전용 도구 카드 밀도
- ToolQuickNav/ToolRelated/ToolGuides/ToolHubCta 링크 44px·inline-flex.
- 모바일 480px: 점프 칩 간격 토큰화, 포켓몬 선물 카운트다운·상성표
  `max-width:100%` + 내부 가로 스크롤(페이지 오버플로 방지).

## 129-B 공유 프리뷰·저장함·제보 흐름
- og:title/og:description/twitter:card 현행 유지(124-B 확인, 테스트 고정).
- 저장함(★) `[data-fav-toggle]` 44×44px, `aria-pressed=true` 굵게.
  저장 키 `nexa:favs:v1` 유지.
- 제보→draft: 검색 0건 제보 링크와 쿠폰 만료 제보(`nexa:codes:reportedExpired`)
  현행 유지. 서버 draft 전환은 피클 129-A 기준 수립 후.

## 130-B 커뮤니티·파티(Duo) 진입 와이어프레임 · 디자인 시스템 v2
- 토큰 `--nx-party-radius/gap`, `[data-component="PartyEntry"]` 44px 규칙만
  선반영. 실제 매칭 백엔드 전에는 운영 화면에 노출하지 않는다(부분 구현 금지).
- 와이어프레임: 허브 상단 진입 카드(게임·모드·인원 선택) → 목록(모집 중만) →
  상세(연락 수단 공개 범위 선택) → 신고/차단. 프로필·LFG 스키마는 피클 130-A.
- 디자인 시스템 v2 방향: `--nx-comp-*`를 단일 토큰 층으로, 게임별 테마는
  `html[data-nxs-game]` 스코프 변수만 교체.

## 검증
- `tests/126_130b/test_126_130b.py` 정적 계약 테스트.
- build/check/JS/이미지 검증 결과는 PR 본문·#22 댓글 참조.
- 실브라우저 360/390/1280 미검증(로컬 브라우저 없음) — 126-C 실측 필요.
