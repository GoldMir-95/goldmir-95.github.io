# 게임 이미지 현황 전수 조사 (2026-12-17)

- 기준 브랜치: `root-pages/source` @ `abcbe23` (변경 없음 확인)
- 조사 범위: `site/extra/**`(허브 14종) · `site/static/**` · `data/**`
- 조사 방법: 허브 HTML·JS의 이미지 생성 지점을 전수 grep, 빌드 산출물에서 실제 참조 URL 집계, 실브라우저(390×844·1280×900)에서 렌더 카운트
- 측정 스크립트: `work/task-016a/image_inventory.py`(원본 집계), `work/task-016a/browser_check.py`(렌더 카운트)

## 1. 분류표 (변경 전 → 변경 후)

| 게임 허브 | 캐릭터 이미지 | 몬스터·포켓몬 | 무기·아이템 | 스킬 | 게임 대표 이미지 | 변경 전 이니셜·임시 영역 | 변경 후 |
|---|---|---|---|---|---|---|---|
| LoL (증바람) | 12챔피언 × (square·splash·loading) | — | 36종 (Data Dragon) | 48 + 패시브 12 (Data Dragon) | `games/lol.webp` 자체 제작 | 실패 시 대체 없음(24칸) | 실사용 유지 + 실패 시 자체 초상 |
| TFT | 유닛 40 (Data Dragon) | — | 36종 | 증강 20 | `games/tft.webp` 자체 제작 | 아이템·증강 **글자 타일**, DDragon 없는 유닛 3종 글자 | 유닛=실이미지, 나머지=자체 초상 58칸 |
| 포켓몬 챔피언스 | — | **42종** | 8종 표기 | — | `games/pokemon.webp` 자체 제작 | 타입색 원 + 첫 글자(`누`) | 타입 문양 + 생물 실루엣 초상 124칸 |
| 명조 | **61명** | — | 무기 표기(텍스트) | — | `games/wuwa.webp` 자체 제작 | `.wu-mono` 이니셜(`경`) 3지점 | 초상 65칸 (도감·모달·파티·픽커) |
| 원신 | **50명** | — | 무기 표기(텍스트) | — | `games/genshin.webp` 자체 제작 | `.gi-port-fb` 이니셜 | 초상 53칸 |
| 붕괴: 스타레일 | **69명** + 픽업 4 | — | — | — | `games/starrail.webp` 자체 제작 | `.sr-mono` 이니셜 + **빈 src 아이콘 2종** | 초상 90칸 + 원소·길 SVG 심볼 |
| 실버 팰리스 | **20명** | — | — | — | `games/silver-palace.webp` 자체 제작 | `.sp-seal` 모노그램(정적 20 + 동적) | 초상 68칸 (정적·동적 전부) |
| 메이플스토리 | 직업 15 | **보스 56** | 결정석 표기(텍스트) | — | `games/maplestory.webp` 자체 제작 | `.thumb-mono` 글자 + SVG 아이콘 | 초상 71칸 (보스=왕관·생물형) |
| 슬레이 더 스파이어 2 | **6명** | — | 카드 20 | — | 자체 제작 커버(스팀 이미지 미사용) | 글자 마크(`I·S·R…`) | 칩·요약 초상 7칸 |
| 아크 레이더스 | — | ARC 26 | 무기 26 | — | `games/arc-raiders.webp` 자체 제작 | `.map-plate` 글자 | 맵 초상 7칸 |
| ANANTA · 팰월드 모바일 · DED.NET · GTA 6 | — | — | — | — | `games/*.webp` 자체 제작 | (허브 없음 · 상세 페이지만) | 변경 없음 |
| 코드 센터 · 캘린더 · 피드 · MY NEXA | — | — | — | — | `games/codes·calendar·feed·my.webp` | 없음(도구) | 변경 없음 |

## 2. 외부 이미지 호스트 (조사 시점)

| 호스트 | 참조 수 | 성격 | 처리 |
|---|---|---|---|
| `ddragon.leagueoflegends.com` | 214 | Riot 공식 Data Dragon | **유지**(정책상 허용 자산, 조건: 보일러플레이트·제품 등록) |
| `raw.communitydragon.org` · `cdn.jsdelivr.net` · `raw.githubusercontent.com` · `static.wikia.nocookie.net` · `enka.network` · `shared.akamai.steamstatic.com` · `silverpalace.elementagames.com` | 0 (제거 완료) | 커뮤니티 미러·3자 CDN·팬 위키 | **금지 목록**(`hosts.blocked`) |

빌드 산출물 기준 외부 이미지 호스트는 **ddragon 1종**뿐이며, `tests/verify_images.py` 가 0건이 아니면 실패합니다.

## 3. 자체 이미지 자산

- 대표 이미지 18장(`site/static/img/games/*.webp`, 720×405) — 전부 자체 제작, `wrong_ratio 0`
- 파비콘·OG·심볼 4장 — 브랜드 자산
- 공식 게임 일러스트 파일은 저장소에 **없습니다**(2026-12-17 자산 정책 정리 이후).

## 4. 집계

| 구분 | 수 |
|---|---|
| 레지스트리에 선언된 이미지 대상 슬롯 | **513** |
| 그중 허용된 실제 이미지(Data Dragon) | **172** (LoL 132 · TFT 40) |
| 그중 자체 제작 SVG 초상 | **341** |
| 화면에 실제로 그려진 초상(렌더 카운트 합) | 585칸 (중복 렌더 포함) |
| 외부 CDN 직접 의존(금지 호스트) | **0건** |
