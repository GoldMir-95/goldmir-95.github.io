# 161-B 3허브 3줄 요약 복사 · 토스트 aria-live 통일

- 대상 허브: LoL · TFT · 실버 팰리스 (공용 `nexa-132b.js/css`).
- 각 허브 탭바에 정적 `3줄 요약 복사` 버튼(44px, CLS 없음).
- 요약 3줄: `[NEXA 허브] 화면 제목` / 현재 탭(+LoL 선택 챔피언) / 현재 주소.
  화면에 이미 있는 정보만 사용하며 새 수치를 만들지 않는다.
- 토스트 통일: `.nx161-toast` 단일 영역, `role=status` · `aria-live=polite` ·
  `aria-atomic=true`, 클릭 전 미리 배치하고 비운 뒤 텍스트를 넣어 낭독 보장.
  기존 `#toast`·`.nx138-toast`에도 같은 속성을 부여한다.
- 공용 API: `window.NEXA161B.{toast,copy3,summary3,copySummary}` —
  듀오 아코디언·솔로 상세 3줄 복사가 이 경로를 재사용한다.
