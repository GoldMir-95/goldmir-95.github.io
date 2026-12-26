# 150-B og 헬퍼 · 제보 모달 마감 · Feature Flag DOM 0

기준 `ade28bb3`(PR #266 위). 이미 있던 것(143~146-B)은 건드리지 않고 델타만.

## 1. 동적 og:title/description 헬퍼 (`nextjs-app/src/app/_og.tsx`)

- 기존: `makeOgImage`만 있고 subtitle은 무제한, 페이지 metadata는
  `prototypes/.../og-meta`의 `buildOgMetadata`를 직접 호출.
- 델타:
  - `coreLine(text)`: 첫 비어 있지 않은 줄만, HTML/마크다운 장식 제거,
    길면 첫 문장까지(첫 문장 10자 미만이면 줄 전체). **핵심 1줄** 규칙.
  - `ogMetadata({title, description?, url?, imageUrl?, type?})`: 설명을
    핵심 1줄→110자, 제목 60자로 자르고 openGraph/twitter를 같은 값으로
    맞춘 Next `Metadata` 반환. 설명 없으면 기본 문구. 도메인 하드코딩 없음
    (canonical/og:url은 호출자가 준 절대 URL만).
  - `makeOgImage` subtitle도 핵심 1줄+60자 clamp.
  - 적용: `app/lfg/page.tsx` metadata를 헬퍼 경유로 교체(og/twitter 신규),
    `app/lfg/opengraph-image.tsx` 신설(기존 누락, 루트 폴백 의존 해소).
  - 149-B 페이지들은 `buildOgMetadata` 직접 호출을 `ogMetadata`로
    갈아끼우면 핵심 1줄 규칙이 일괄 적용된다(이번 소유권 밖이라 미수정).

## 2. 3초 제보 모달 마감 (`components/ReportModal.tsx`)

기존 Esc/트랩/복원은 있었으나 `onKeyDown`이 래퍼 div에 붙어 **포커스가
다이얼로그 밖이면 Esc·Tab이 동작하지 않았다**. 델타:

- document 캡처 keydown 리스너: 포커스 위치와 무관하게 Esc 닫기,
  Tab 트랩, 포커스 탈출 시 다이얼로그로 회수(shift 방향 반영).
- `role="dialog"`를 실제 박스로 이동, `aria-labelledby`/`aria-describedby`
  (useId로 인스턴스별 고유 id), 입력에 `aria-invalid`+오류 `aria-describedby` 연결.
- 배경 클릭 닫기, 배경 스크롤 잠금(닫을 때 복원), 포커스 복원은
  `isConnected` 확인 후.
- 제출 중에는 Esc/배경/취소로 닫기 차단(중복·유실 방지).
- 재열 때 본문 초기화(이전 제보 잔류 방지).
- **시트 draft 대기열 계약**: `onSubmit` payload에
  `status:"draft"`, `queuedAt`(ISO), `context:{game?,pagePath?,kind?}` 추가.
  호출자는 시트에 draft 행으로 쌓고 **검수 후에만 반영**한다(즉시 공개 금지).
  완료 문구도 "검수 대기열(draft)"로 명시. 전송 자체는 여전히 콜백 계약
  (`/api/` 직접 호출 없음).
- `enabled=false`면 `open`이어도 DOM 0.

## 3. Feature Flag props 게이트 — 비활성 게임 DOM 0

공통 계약: `enabled?: boolean`(기본 true), 게임 단위는 목록 prop.
목록 `[]` = 전부 비활성(DOM 0), 미지정 = 기존 동작 유지(하위호환).

| 컴포넌트 | 기존 | 델타 |
|---|---|---|
| `MinimalTipsSection` | `ugcEnabledGames` 미포함 시 DOM 0 | `enabled` 플래그 추가 |
| `LfgBoardClient` | 게이트 없음(전 게임 탭·글 항상 노출) | `enabled`/`enabledGames` 추가. 비활성 시 내부 컴포넌트 미마운트(DOM 0, 타이머·localStorage 접근도 없음). 부분 활성 시 비활성 게임은 탭·모집글(주입+내 저장글)·카운트·등록 모달 옵션·즐겨찾기·딥링크(`?game=`)·`initialGame`에서 전부 제외. 알 수 없는 slug만 주면 DOM 0 |
| `ReportModal` | `open=false` 시 DOM 0 | `enabled` 플래그 추가 |
| 오버레이(146-B) | 소유권 밖 컴포넌트 없음 | 같은 계약 적용 요망: `enabled`/`enabledGames` props로 받고, 비활성 게임에서는 오버레이 루트를 렌더하지 말 것(DOM 0). LFG 등록 모달은 보드 게이트 뒤라 함께 차단됨 |

주의: `app/profile/page.tsx`는 라우트라 flag props를 받을 수 없어
고정게임→`/lfg/?game=` 링크가 비활성 게임을 가리킬 수 있다. LFG 쪽에서
딥링크를 무시하므로 빈 보드가 아니라 전체 보드가 뜬다(깨지지 않음).
프로필 자체 게이트가 필요하면 149-B layout/설정에서 결정.

## 검증

- `tests/150b/test_150b.py` 신규. 기존 143b/144b/145b 테스트와 함께 실행.
- nextjs-app에 package.json/node_modules가 없어 tsc/build는 실행 불가
  (기존 상태). 타입은 정적 검토만 했다.
