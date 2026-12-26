# 141~144-B 게이트 뒤 프로토타입 델타 (운영 미노출)

기준: 최신 `source` 7fa6f398 (140-B PR #254와 파일 충돌 없음 — 전부 신규 파일).
게이트 미충족: 140-C freeze, Next.js/Supabase/Vercel/독립 도메인, KPI(첫 검색 브라우저 200·14일 KST 재검색률 15%).
따라서 실서비스 오픈 없이 `prototypes/`(site/ 밖, 빌드 제외)에 계약·컴포넌트만 이관 준비한다. 수치 날조 없음.

기존 배포 프로토타입(구 142~146-B: nextjs-shell 껍데기·theme-tokens·primitives, community-gate tips/lfg 로직, OG 상한·제보 모달 운영 델타)과 중복되는 부분은 재구현하지 않고 아래 델타만 추가했다.

## 141-B Next.js App Router 공용 껍데기 + 3대 허브 테마 토큰
- `prototypes/nextjs-shell/components/HeaderSwitcher.tsx` — 허브 전환, aria-current, 44px.
- `GlobalSearchModal.tsx` — 전역 검색 모달, 0건 시 `onZeroResult`로 142-B 연결, Esc/aria-modal.
- `MissionSearchClient.tsx` — 임무 검색 클라이언트, 데이터는 props 주입(141-A Sheets ISR 게이트 뒤).
- `AnalyticsOptOutToggle.tsx` — 수집 거부 토글, 기본 opt-out(동의 전 수집 없음).
- `hub-theme-tokens.ts` — TFT·실버 팰리스·LoL 허브 강조 토큰, 강조 위 텍스트 AA≥4.5:1 기계 검증.

## 142-B og 최적화 + 0건 3초 제보 → 시트 draft
- `lib/og-meta.ts` — 정적 빌드와 같은 제목 60자·설명 110자 상한, canonical/og:url은 절대 URL 주입 시에만(도메인 하드코딩 없음).
- `components/ZeroReportModal.tsx` — 검색어 미리 채움, 원탭 제출, PII 차단, draft 행만 콜백 전달.
- `prototypes/community-gate/sheet-draft.js` — draft 행 계약(status=draft), PII·빈 검색어·잘못된 게임 거부, 같은 기기 중복 큐잉 방지. 실제 시트 전송은 141-A 게이트 뒤.

## 143-B 한줄팁·도움이 됐어요 (KPI 게이트 선택적 오픈)
- `prototypes/community-gate/kpi-gate.js` — 브라우저 200 AND 재검색률 15% 실측 시에만 오픈, 미측정은 닫힘, 게임별 선택 오픈.
- `components/OneLineTips.tsx` — 게이트 닫힘 시 렌더 없음, 80자, 도움 중복 클릭 방지. 저장/카운터는 143-A 게이트 뒤.

## 144-B Duo/LFG 보드 + 크로스게임 즐겨찾기·루틴 프로필
- `components/LfgBoard.tsx` — 게이트 닫힘 시 렌더 없음, 만료 글 제외, 신고 콜백. 스키마·만료 청소·차단은 144-A 게이트 뒤(기존 lfg.js 로직 재사용 전제).
- `components/RoutineProfile.tsx` — 즐겨찾기 토글, 루틴 스트립 최대 6개, 개인정보 없음.

## 검증
- `tests/141_144b/test_141_144b.py`: KPI 게이트 경계, sheet draft 계약, 허브 토큰 AA, 컴포넌트 게이트/접근성 정적 계약, og 상한·도메인 미하드코딩, 운영 미배선.
- 미검증: 저장소 build/check/JS 전체, 실브라우저, Next.js 실제 빌드(의존성·인프라 게이트 뒤).
