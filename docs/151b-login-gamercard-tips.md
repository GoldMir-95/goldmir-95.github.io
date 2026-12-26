# 151-B 로그인 버튼/모달 · 게이머 명함 · 한줄 팁 로컬 실배선

기준 `feat/147-150b`(147~150-B 로컬 완료). 기존 컴포넌트 델타 + 신규 2종.
실제 백엔드/Auth 없음. 판매 요소 없음, 게이트 수치는 화면·문서에 노출하지 않는다.

## 1. 헤더 우측 로그인 버튼 + 소셜 로그인 모달 (`components/LoginButton.tsx` 신규)

- `app/layout.tsx`에 `<LoginButton />` 실배선. 헤더 본체는 `app/_shell.tsx`
  (151-B 소유권 밖)라 버튼은 헤더 높이 안에 고정 위치(우측)로 얹고,
  `[data-component="SiteHeader"]` 우측 패딩을 예약해 검색 버튼과 겹치지 않게 했다.
  통합 시 버튼을 `_shell` 헤더 안으로 옮기면 예약 스타일은 지울 수 있다.
- 모달: 제공자 버튼 3종(Google·Discord·카카오) + "준비 중" 표기.
  `onProviderSelect` 미주입(기본)이면 클릭 시 "아직 연결되지 않았어요"만 알린다.
  가짜 로그인 성공·가짜 세션·서버 직접 호출 없음. 실연동은 콜백 주입으로 시작한다.
- "로그인 없이도 검색과 도구는 100% 무료"를 모달에 명시(비로그인 기능 축소 없음).
- a11y는 ReportModal 패턴 계승: document 캡처 Esc/Tab 트랩, 포커스 복원
  (`isConnected`), 배경 스크롤 잠금, `aria-labelledby/describedby`, 결과 `aria-live`.
- `enabled=false`면 버튼·모달·예약 스타일까지 DOM 0.

## 2. `/profile` 게이머 명함 카드 (`components/GamerCard.tsx` 신규)

- `app/profile/page.tsx`에 `<GamerCard />` 배선. **게이트 플래그 기본 OFF**
  (`enabled=false`): 내부 컴포넌트를 마운트하지 않아 DOM 0 + localStorage 접근 없음.
  켤 때는 `<GamerCard enabled recommendedParties={...} />`로 바꾼다.
- 명함: 닉네임, 주력 게임 최대 4개(순서 표시), 게임별 UID 원클릭 복사
  (클립보드 실패 시 직접 복사 안내), 보유 캐릭터 표시.
- 추천 파티 연동: `recommendedParties` 주입값을 보유 캐릭터 겹침·주력 게임 순으로
  매칭(`matchRecommendedParties`, "보유 캐릭터와 맞아요" 표기). 주입이 없으면
  주력 게임별 파티 모집(`/lfg/?game=`) 링크로 연동한다. 파티 날조 없음.
- 공개 프로필 토글(`role="switch"`): 켜졌을 때만 명함 내용을 담은 공유 링크
  (`?card=`, `encodeSharedCard`)를 복사할 수 있고, 링크 수신자는 읽기 전용 명함을 본다
  (`decodeSharedCard` 형식 검증, 어긋나면 표시하지 않음). 꺼져 있으면 링크 자체가 없고
  "이 기기에만 있어요"로 명시. 서버 공개가 아님을 화면에 적었다.
- 저장: 이 기기 localStorage `nexa:gamer-card:v1`만. 닉네임·UID에 이메일/전화번호
  패턴 입력 차단.

## 3. 한줄 팁 로컬 실배선 (`components/MinimalTipsSection.tsx` 델타)

- 기존 섹션(120자·"도움이 됐어요" 낙관 업데이트+롤백·신고·PII 차단)은 유지하고
  `LocalMinimalTips` 래퍼를 추가해 localStorage(`nexa:tips:v1:<game>`)로 실배선.
  "팁은 이 기기에만 저장돼요. 서버 공개는 준비 중입니다."를 화면에 명시.
- **게이트 기본 OFF**: `ugcEnabledGames` 기본 빈 배열이라 통과한 게임 slug를
  넣어 주기 전에는 전 게임 DOM 0(내부 미마운트, localStorage 접근 없음).
  `app/tft/page.tsx`·`app/lol/page.tsx`에 목록 미주입 상태로 마운트해 뒀다.
- 델타 계약: `initialHelpedIds`/`initialReportedIds`로 새로고침 후 중복 클릭 방지,
  `onAddTip`이 저장 id를 반환하면 임시 id를 교체해 같은 세션의 도움/신고가
  저장본에 정확히 붙는다(기존 콜백 계약 하위호환).

## 검증

- `tests/151b/test_151b.py` 신규(정적 계약 5종): 로그인 정직 표기·모달 a11y,
  명함 게이트/기능, 팁 로컬 배선/게이트, 경쟁 브랜드·게이트 수치·판매 문구 부재,
  문서 계약. 기존 144b/145b/150b 테스트와 함께 실행.
- nextjs-app에 package.json/node_modules가 없어 tsc/build·실브라우저 검수는
  실행 불가(기존 상태). 타입은 정적 검토만 했다.
- 미검증/남은 일: 실 Auth 연동(콜백 주입 지점까지만), 명함·팁 게이트 켜기 판단,
  `_shell` 헤더 안으로 로그인 버튼 이동(통합 담당), 공유 링크 수신 화면 실기기 확인.
