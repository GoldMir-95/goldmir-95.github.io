# 149-B 공용 컴포넌트·핵심 라우트 (로컬, 운영 미노출)

기존 141/142-B 실조립 위에 델타만 얹음. 데이터는 전부 props 주입 계약 유지(발명 없음).

- globals.css: `--nx-*` 토큰 확장(touch 44px·radius·space·border-strong·success),
  다크 accent `#ff2e63`(흰 글자 3.61:1) → `#d81b5c`(4.96:1)로 대비 수정,
  다크 표면 위 글자용 `--nx-accent-text:#ff8fab` 분리. `.nx-chip/.nx-card/.nx-table` 공용 클래스. layout.tsx가 globals.css를 실제 import
  (기존엔 미import라 nx141 클래스가 사문화 상태였음).
- HeaderSwitcher: href 있으면 링크, 없으면 버튼. GlobalSearchModal: 포커스 트랩·복원,
  스크롤 잠금, listbox. MissionSearchClient: 지우기 버튼. CouponCopyBadge: clipboard
  폴백·실패 표시·타이머 정리. AnalyticsOptOutToggle: 설명 연결(aria-describedby).
- 홈: h1 + 내 게임 고정 개수(루틴바+고정+4섹션 기존 유지). 미션: 브레드크럼,
  HowTo JSON-LD에 supply 추가(4단·generateMetadata 기존 유지).
- TFT: 아이템 피벗(`?pivot=item`, coreItems 주입) + 핵심 아이템 열·caption·th scope.
- LoL: 증강 3택 섹션을 모드 3택보다 최상단에(주입 없으면 숨김).
- 404·TFT·LoL의 `#fff` 하드코딩을 `--nx-on-accent` 토큰으로 교체.

검증: tests/149b (대비 토큰 직접 계산 >=4.5, 44px, 라우트 계약).
nextjs-app에 package.json/node_modules가 없어 tsc 불가 — 정적 검사로 대체, 의존성
설치 후 `tsc --noEmit` 재확인 필요. _shell.tsx는 소유권 밖이라 prototypes 컴포넌트
재사용 상태 그대로(후속에서 src/components로 교체 검토).
