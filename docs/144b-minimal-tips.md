# 144-B 미니멀 한줄팁 섹션

- `src/components/MinimalTipsSection.tsx` — props: `game`, `ugcEnabledGames`, `tips`,
  `onAddTip/onHelpful/onReport` 콜백(저장·카운터·신고 처리는 `api/**` 피클 영역).
- 게이트: `ugcEnabledGames`에 `game`이 없으면 `return null` — DOM 0(기본 닫힘, 게임별 선택 오픈).
- 팁 120자(`TIP_MAX_LEN`, 글자수 표시), 이메일·전화번호 패턴 차단.
- 도움이 됐어요: 같은 기기 중복 클릭 방지(`aria-pressed`), 낙관 업데이트 후 콜백 실패 시 롤백.
- 등록도 낙관 업데이트(임시 id 선반영) 후 실패 시 제거+입력 복원. 신고는 1회만, 실패 시 재활성.
- 결과 알림은 `aria-live="polite"` 토스트 한 줄.

검증: `tests/144b/test_144b.py` 3종(게이트 DOM0·120자·낙관/롤백/토스트 정적 계약).
미검증: 실브라우저 상호작용, 서버 저장 연동(게이트 뒤).
