# 162-B LoL 듀오 시너지 탐색기

- 상단 3모드 세그먼트(솔로 랭크 / 듀오 시너지 / 증바람), `#tab-duo` 뷰.
- 서브탭(44px): 바텀(원딜+서폿) · 정글+미드 · 탑+정글.
- 조합 검색: 초성·조합 토큰(`애쉬 룰루`, `ㅇㅅ ㄹㄹ`, `애쉬+룰루`), `/` 단축키.
- 내 챔프 피커 → 파트너 TOP5, 고밀도 랭킹 테이블, 행 아코디언 + 3줄 요약 복사.
- 솔로 챔피언 상세에 찰떡 듀오 TOP3 역연동(클릭 시 듀오 뷰로 이동).

## 데이터 계약 (피클 PR #297 `data/lol/duo-synergy.json` 대기)

- 런타임 소비 경로: `../data/lol/duo-synergy.json`(빌드 복사 시) 또는 `window.__NEXA_LOL_DUO__` 주입.
- 허용 스키마(별칭 정규화): 최상위 `pairs|duos|synergies|rows|data` 배열,
  항목 `lane|group|category`(bottom/바텀/jungle-mid/정글+미드/top-jungle/탑+정글),
  `a|champA|first|champion1|adc` + `b|champB|second|champion2|support`(챔피언 id 또는 한국어 이름),
  선택 수치 `winRate|win_rate`, `pickRate|pick_rate`, `games|sample|n`, `synergy|score|delta`, `tier`, `note|reason|tip`.
  메타 `patch`, `checked_at|data_checked|verified_at`, `source|source_url`.
- 파일이 없거나 `status:"unverified"`이거나 유효 조합이 0개면 **unverified · 확인 중** 빈 상태만
  표시하고 승률·시너지 수치를 만들지 않는다. 수치 열은 데이터에 있는 열만 렌더한다.
