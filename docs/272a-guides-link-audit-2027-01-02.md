# 272-A 가이드 28편 외부 출처 링크 건강도 감사 — 2027-01-02

- 실행: 2027-01-02 15:40 KST (live, 실제 HTTP 확인)
- 기준 브랜치/커밋: `origin/source` = `2432558898fc2febce08f0c0e534d7798ea1b908`
- 대상: `data/guides/*.json` — 가이드 **28편** (저장소 구조 확인 결과 가이드 원본은 `site/extra/guides/`가 아니라 `data/guides/*.json`이며, 빌드가 이 데이터로 `/{lang}/guides/<slug>/` HTML을 만든다)
- 도구: `scripts/audit_guide_links.py` (신규) · 요청 방식 HEAD → (403/405·400/501·리다이렉트 시) GET · 제한 병렬 6 · 타임아웃 12초 · 일반 브라우저 User-Agent(`Mozilla/5.0 … Chrome/131.0.0.0 Safari/537.36`, 제품명 없음)
- 재현 명령:
  ```bash
  python3 scripts/audit_guide_links.py                        # 요약 텍스트
  python3 scripts/audit_guide_links.py --json                 # 전체 JSON
  python3 scripts/audit_guide_links.py --markdown             # 이 보고서와 같은 표 형식
  python3 scripts/audit_guide_links.py --offline              # 네트워크 없이 추출·구조 검증만
  python3 scripts/audit_guide_links.py --out reports/272a-guides-link-audit.json
  ```

## 1. 결론 요약

- 가이드 **28편**, 출처 항목 **265개**(`sources[]` 중복 포함), 고유 URL **154개** = 외부 **148개** + 자사(내부) **6개**.
- 외부 148개 실측 결과: **정상 121 · 리다이렉트 5 · 봇 차단(Cloudflare 403) 22 · 깨진 링크 0 · 5xx 0 · 타임아웃 0 · 잘못된 URL 0**.
- **실제 깨진 링크(404/410/DNS 실패/연결 실패)는 0건**이다. 조치가 필요한 대체 URL 후보도 없다.
- 403은 전부 Cloudflare challenge(`cf-mitigated: challenge`, 본문 `Just a moment...` 등)이며 **데드링크가 아니다**. 표본 2건(`silverpalacemeta.com/guides/combat-mechanics`, `namu.wiki/…강렬한 힘의 결정`)은 별도 브라우저 조회로 실제 페이지 내용이 열리는 것을 확인했다.
- 리다이렉트 5건은 모두 최종 200으로 도달한다(301/308). 깨진 링크는 아니지만, 향후 가이드를 수정할 때 최종 URL로 바꿔 두면 불필요한 홉을 줄일 수 있다(§4 후보).

## 2. 집계표

| 항목 | 값 |
|---|---:|
| 가이드 편수 | 28 |
| 출처 항목 총수(`sources[]`, 중복 포함) | 265 |
| 고유 URL 수 | 154 |
| ↳ 외부 URL (감사 대상) | 148 |
| ↳ 자사(내부) URL — 외부 감사 제외 | 6 |
| 정상(2xx 직접) | 121 |
| 리다이렉트(3xx→최종 2xx) | 5 |
| 봇 차단(403 Cloudflare challenge 등) — **데드링크 아님** | 22 |
| **깨진 링크(404/410/DNS/연결 실패)** | **0** |
| 서버 오류(5xx) | 0 |
| 타임아웃 | 0 |
| 잘못된 URL(추출 제외) | 0 |
| 미확인(`--offline`) | 0 |

### 분류 기준

| 분류 | 의미 |
|---|---|
| `ok` | 2xx 직접 응답 |
| `redirect` | 3xx를 따라간 최종 응답 2xx (체인 기록, 깨진 링크 아님) |
| `bot_blocked` | 401/403/429/999 또는 Cloudflare challenge — **봇 차단이며 데드링크 아님** |
| `broken` | 404/410, DNS 실패, 연결/SSL 실패, 기타 4xx — 실제 깨진 링크 |
| `server_error` | 5xx |
| `timeout` | 응답 시간 초과 |
| `invalid_url` | URL 문법 오류·빈 값·`http://`·placeholder — 추출 단계에서 제외 |
| `internal` | 자사 호스트(`tierq.pages.dev`, `goldmir-95.github.io`) — 외부 감사 제외 |

## 3. 가이드별 집계 (28편)

| 가이드 | 파일 | 출처 | 고유 URL | 정상 | 리다이렉트 | 봇 차단 | 깨짐 | 5xx | 타임아웃 | 자사 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 아난타 초보자 가이드 | `data/guides/ananta-beginner-guide.json` | 5 | 5 | 4 | 1 | 0 | 0 | 0 | 0 | 0 |
| 아난타 캐릭터 정리 | `data/guides/ananta-characters-explained.json` | 4 | 4 | 3 | 1 | 0 | 0 | 0 | 0 | 0 |
| 아난타 전투 수치 기초 | `data/guides/ananta-combat-damage-basics.json` | 2 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| 아난타 노바시티 지도 | `data/guides/ananta-nova-city-map-guide.json` | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| 아난타 사전예약 현황 | `data/guides/ananta-preregistration-guide.json` | 5 | 5 | 4 | 1 | 0 | 0 | 0 | 0 | 0 |
| 원신·스타레일·명조 일일 루틴 비교 | `data/guides/genshin-starrail-wuwa-stamina-routine-guide.json` | 19 | 19 | 14 | 0 | 2 | 0 | 0 | 0 | 3 |
| GTA 6 출시일·지도·주인공 | `data/guides/gta-6-release-map-characters-guide.json` | 9 | 9 | 7 | 1 | 1 | 0 | 0 | 0 | 0 |
| 롤 증바람 증강 3택 선택법 | `data/guides/lol-aram-mayhem-augment-guide.json` | 6 | 6 | 3 | 0 | 2 | 0 | 0 | 0 | 1 |
| 메이플스토리 주간 결정석 가이드 | `data/guides/maplestory-weekly-boss-crystal-guide.json` | 8 | 8 | 6 | 0 | 1 | 0 | 0 | 0 | 1 |
| 2027년 신작 셋 비교 | `data/guides/new-releases-2027.json` | 8 | 8 | 6 | 1 | 1 | 0 | 0 | 0 | 0 |
| 실버 팰리스 초반 육성 루트 | `data/guides/silver-palace-beginner-progression-guide.json` | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| 실버 팰리스 보스전 공략 | `data/guides/silver-palace-boss-combat-guide.json` | 16 | 16 | 12 | 0 | 4 | 0 | 0 | 0 | 0 |
| 실버 팰리스 보스 12종·게이트 공략 | `data/guides/silver-palace-boss-gate-guide.json` | 20 | 19 | 16 | 0 | 3 | 0 | 0 | 0 | 0 |
| 실버 팰리스 캐릭터 20명 | `data/guides/silver-palace-characters-free.json` | 6 | 6 | 5 | 0 | 1 | 0 | 0 | 0 | 0 |
| 실버 팰리스 공명 반응·파티 가이드 | `data/guides/silver-palace-combat-reactions-team-guide.json` | 8 | 8 | 4 | 0 | 4 | 0 | 0 | 0 | 0 |
| 실버 팰리스 일일·주간 루틴 | `data/guides/silver-palace-daily-vitality-farming-guide.json` | 16 | 15 | 13 | 0 | 2 | 0 | 0 | 0 | 0 |
| 실버 팰리스 실버니아 탐험 | `data/guides/silver-palace-district-exploration-guide.json` | 9 | 9 | 8 | 0 | 1 | 0 | 0 | 0 | 0 |
| 실버 팰리스 엔드게임 공략 | `data/guides/silver-palace-endgame-hotel-guide.json` | 14 | 14 | 12 | 0 | 2 | 0 | 0 | 0 | 0 |
| 실버 팰리스 장비 세팅 | `data/guides/silver-palace-equipment-build-guide.json` | 12 | 12 | 11 | 0 | 1 | 0 | 0 | 0 | 0 |
| 실버 팰리스 뽑기·천장 구조 | `data/guides/silver-palace-gacha-pity-system-guide.json` | 8 | 8 | 6 | 1 | 1 | 0 | 0 | 0 | 0 |
| 실버 팰리스 출시·플랫폼 정리 | `data/guides/silver-palace-launch-platform-checklist.json` | 6 | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| 실버 팰리스 파티 조합 가이드 | `data/guides/silver-palace-party-synergy-guide.json` | 14 | 14 | 9 | 1 | 4 | 0 | 0 | 0 | 0 |
| 실버 팰리스 리세마라 방법 | `data/guides/silver-palace-reroll-banner-guide.json` | 8 | 8 | 7 | 1 | 0 | 0 | 0 | 0 | 0 |
| 실버 팰리스 리세마라 우선순위 | `data/guides/silver-palace-reroll-tier-guide.json` | 11 | 11 | 11 | 0 | 0 | 0 | 0 | 0 | 0 |
| 실버 팰리스 속성·파티·활력 기초 | `data/guides/silver-palace-team-attributes-stamina.json` | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| 실버 팰리스 사고 실험 공략 | `data/guides/silver-palace-thinking-experiment-guide.json` | 14 | 14 | 9 | 1 | 4 | 0 | 0 | 0 | 0 |
| 실버 팰리스 무기·임플리먼트 우선순위 | `data/guides/silver-palace-weapons-implements-guide.json` | 13 | 13 | 11 | 0 | 2 | 0 | 0 | 0 | 0 |
| 실버 팰리스 세계관·전투 시스템 | `data/guides/silver-palace-world-detective-combat.json` | 10 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |

> 각 행의 합(정상+리다이렉트+봇 차단+자사)은 고유 URL 수와 같다. `sources[]`에 같은 URL이 두 번 들어간 가이드(보스 12종, 일일·주간 루틴)는 고유 URL이 출처 수보다 1개 적다.

## 4. 비정상 항목 상세

### 4.1 깨진 링크 (404/410/DNS/연결 실패) — **0건**

- 148개 외부 URL 전수 확인 결과 404·410·DNS 실패·연결 실패·SSL 오류·5xx·타임아웃은 **한 건도 없었다**.
- 따라서 "어느 가이드 파일 몇 번 줄을 어떤 공식 URL로 교체"할 항목도 없다. 기존 파일 수정 0건 원칙과도 충돌하지 않는다.

### 4.2 봇 차단 403 Cloudflare challenge — 22건 (데드링크 아님)

전부 HTTP 403 + `server: cloudflare` + `cf-mitigated: challenge`(본문 `Just a moment...` / `Please wait`) 응답이다. HEAD→GET 재시도 결과도 동일했다. 일반 브라우저에서는 정상 열리는 페이지로 보이며, 실제로 표본 2건을 별도 조회해 내용을 확인했다:

- `https://www.silverpalacemeta.com/guides/combat-mechanics` → "Silver Palace combat mechanics: status effects and damage" 본문 확인
- `https://namu.wiki/w/강렬한 힘의 결정` → 나무위키 문서(최근 수정 2026-12-26) 확인

| # | URL | 상태 | 사유 | 참조 가이드 |
|---:|---|---:|---|---|
| 1 | `https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management` | 403 | cloudflare_challenge | genshin-starrail-wuwa-stamina-routine-guide |
| 2 | `https://wutheringwaves.fandom.com/wiki/Waveplate` | 403 | cloudflare_challenge | genshin-starrail-wuwa-stamina-routine-guide |
| 3 | `https://kotaku.com/sources-grand-theft-auto-6s-multiplayer-mode-might-not-arrive-until-summer-2027-or-later-2001006683` | 403 | cloudflare_challenge | gta-6-release-map-characters-guide |
| 4 | `https://jeungba.gg/augments/` | 403 | cloudflare_challenge | lol-aram-mayhem-augment-guide |
| 5 | `https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments` | 403 | cloudflare_challenge | lol-aram-mayhem-augment-guide |
| 6 | `https://namu.wiki/w/%EA%B0%95%EB%A0%AC%ED%95%9C%20%ED%9E%98%EC%9D%98%20%EA%B2%B0%EC%A0%95` | 403 | cloudflare_challenge | maplestory-weekly-boss-crystal-guide |
| 7 | `https://thisisgamesea.com/game/palworld-mobile-plans-closed-beta-by-december-2026-full-launch-expected-in-2027/` | 403 | cloudflare_challenge | new-releases-2027 |
| 8 | `https://www.silverpalacemeta.com/guides/thought-experiment` | 403 | cloudflare_challenge | silver-palace-boss-combat-guide, silver-palace-thinking-experiment-guide |
| 9 | `https://www.silverpalacemeta.com/enemies/arms-smuggler-copper-finger` | 403 | cloudflare_challenge | silver-palace-boss-combat-guide, silver-palace-boss-gate-guide |
| 10 | `https://www.silverpalacemeta.com/enemies/longblade-specialist` | 403 | cloudflare_challenge | silver-palace-boss-combat-guide, silver-palace-boss-gate-guide |
| 11 | `https://www.silverpalacemeta.com/guides/combat` | 403 | cloudflare_challenge | silver-palace-boss-combat-guide, silver-palace-combat-reactions-team-guide, silver-palace-party-synergy-guide |
| 12 | `https://www.silverpalacemeta.com/guides/combat-mechanics` | 403 | cloudflare_challenge | silver-palace-boss-gate-guide, silver-palace-characters-free, silver-palace-combat-reactions-team-guide, silver-palace-endgame-hotel-guide, silver-palace-party-synergy-guide, silver-palace-thinking-experiment-guide, silver-palace-weapons-implements-guide |
| 13 | `https://www.silverpalacemeta.com/guides/resonance` | 403 | cloudflare_challenge | silver-palace-combat-reactions-team-guide |
| 14 | `https://www.silverpalacemeta.com/guides/team-building` | 403 | cloudflare_challenge | silver-palace-combat-reactions-team-guide, silver-palace-party-synergy-guide |
| 15 | `https://allthings.how/silver-palace-vitality-guide-what-to-spend-it-on-and-the-daily-routine-agenda/` | 403 | cloudflare_challenge | silver-palace-daily-vitality-farming-guide |
| 16 | `https://www.silverpalacemeta.com/hilberts-hotel` | 403 | cloudflare_challenge | silver-palace-daily-vitality-farming-guide |
| 17 | `https://www.silverpalacemeta.com/districts` | 403 | cloudflare_challenge | silver-palace-district-exploration-guide |
| 18 | `https://www.silverpalacemeta.com/guides/endgame` | 403 | cloudflare_challenge | silver-palace-endgame-hotel-guide, silver-palace-thinking-experiment-guide |
| 19 | `https://www.silverpalacemeta.com/guides/equipment` | 403 | cloudflare_challenge | silver-palace-equipment-build-guide, silver-palace-party-synergy-guide |
| 20 | `https://allthings.how/silver-palace-gacha-guide-pity-shots-and-carry-over-on-every-banner/` | 403 | cloudflare_challenge | silver-palace-gacha-pity-system-guide |
| 21 | `https://www.silverpalacemeta.com/character-planner` | 403 | cloudflare_challenge | silver-palace-thinking-experiment-guide |
| 22 | `https://www.silverpalacemeta.com/catalysts` | 403 | cloudflare_challenge | silver-palace-weapons-implements-guide |

호스트별: `www.silverpalacemeta.com` 13 · `allthings.how` 2 · 그 외 7개 호스트 각 1(`support.hoyoverse.com`, `wutheringwaves.fandom.com`, `kotaku.com`, `jeungba.gg`, `wiki.leagueoflegends.com`, `namu.wiki`, `thisisgamesea.com`).

> 주의: 이 22건은 "봇 차단"이지 "데드링크"가 아니다. 404/410 건수(0건)와 합산하지 않는다.

### 4.3 리다이렉트 5건 (최종 200 · 깨진 링크 아님)

| # | 현재 URL | 리다이렉트 | 최종 URL | 참조 가이드(파일:줄) |
|---:|---|---|---|---|
| 1 | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` | 301 → | `https://prtimes.com/main/html/rd/p/000000668.000071247.html` | `ananta-beginner-guide.json:232`, `ananta-characters-explained.json:373`, `ananta-nova-city-map-guide.json:400`, `ananta-preregistration-guide.json:384`, `new-releases-2027.json:359` (5편 공용) |
| 2 | `https://www.rockstargames.com/VI/vice-city` | 308 → | `https://www.rockstargames.com/VI/only-in-leonida/vice-city` | `gta-6-release-map-characters-guide.json:997` |
| 3 | `https://silpal.gg/en/guides/spgg/gacha-pity-reroll/` | 301 → | `https://silpal.gg/en/gacha/` | `silver-palace-gacha-pity-system-guide.json:948` |
| 4 | `https://www.prydwen.gg/silver-palace/characters/` | 308 → | `https://www.prydwen.gg/silver-palace/characters` | `silver-palace-party-synergy-guide.json:1556`, `silver-palace-thinking-experiment-guide.json:2105` |
| 5 | `https://silpal.gg/ja/guides/spgg/gacha-pity-reroll/` | 301 → | `https://silpal.gg/ja/gacha/` | `silver-palace-reroll-banner-guide.json:888` |

**대체 URL 후보(향후 선택 정리, 이번 PR에서는 기존 파일 미수정):** 위 "최종 URL" 열이 곧 검증된 대체 후보(모두 최종 200 확인)다. 특히 #1은 PR TIMES 도메인 이전(301), #4는 슬래시 제거(308)라 값만 바꾸면 된다.

> 참고: 같은 Prydwen 캐릭터 페이지가 `…/characters`(1편)와 `…/characters/`(2편)로 슬래시만 다르게 중복 등재돼 있다. 둘 다 200/리다이렉트로 살아 있으나 URL 정규화 시 통합 후보다.

### 4.4 자사(내부) 링크 6건 — 외부 감사 제외

`sources[]`에 자사 계산기 링크가 `https://goldmir-95.github.io/...` 형태로 남아 있다. 외부 출처가 아니므로 이번 외부 감사(scope=external)에서 제외했고 HTTP 확인도 하지 않았다.

| 파일:줄 | URL |
|---|---|
| `ananta-combat-damage-basics.json:323` | `https://goldmir-95.github.io/ko/ananta/tools/calculator/` |
| `genshin-starrail-wuwa-stamina-routine-guide.json:953` | `https://goldmir-95.github.io/genshin/resin-calculator/` |
| `genshin-starrail-wuwa-stamina-routine-guide.json:958` | `https://goldmir-95.github.io/starrail/trailblaze-power-calculator/` |
| `genshin-starrail-wuwa-stamina-routine-guide.json:963` | `https://goldmir-95.github.io/wuwa/waveplate-calculator/` |
| `lol-aram-mayhem-augment-guide.json:1213` | `https://goldmir-95.github.io/lol/aram-augment-tier/` |
| `maplestory-weekly-boss-crystal-guide.json:1425` | `https://goldmir-95.github.io/maplestory/boss-crystal-calculator/` |

> 참고: 현재 `config.json`의 `site_origin`은 `https://tierq.pages.dev`다. 자사 링크가 옛 GitHub Pages 호스트로 남아 있어(내부 링크이므로 이번 외부 감사 대상은 아님) 향후 상대경로·현재 도메인으로 정리할 후보가 될 수 있다. 이번 작업에서는 수정하지 않는다.

### 4.5 잘못된 URL — 0건

`data/guides/*.json`의 265개 출처 항목은 모두 `https://` + 유효 호스트·형식이며 빈 값·`http://`·placeholder·깨진 JSON은 없었다. 구조 검증 이슈도 0건(28편 모두 파싱, slug·파일명 일치, `verified_at` 형식 정상).

## 5. 감사 방법과 한계

1. **추출**: 28편 각각의 `sources[].url`을 1차 출처로 삼고, 파일 원문에서 `https://…` 패턴을 한 번 더 훑어 본문(inline) 링크도 놓치지 않게 했다(이번 데이터에서는 inline URL 0건 — 모든 URL이 `sources[]`에 있음). URL은 앞뒤 문장부호를 제거하고 URL 단위로 중복 제거하며 어느 가이드의 몇 번째 출처인지(`refs`) 기록한다.
2. **검증·필터**: 빈 값·비문자열·`http://`·placeholder(`{{…}}`)·공백 포함·형식 오류는 `rejected[]`로 분리하고 감사 대상에서 제외한다.
3. **HTTP 확인**: 제한 병렬 6, 타임아웃 12초, 브라우저 계열 User-Agent. **HEAD 먼저** 보내고 **405/403/400/501 또는 리다이렉트(3xx)** 응답이면 **GET으로 재확인**한 뒤 리다이렉트 체인을 기록하며 따라간다.
   - 이 재확인 덕분에 `biztribune.co.kr/news/articleView.html?idxno=364309`가 HEAD에서만 302(오류 페이지)를 주고 GET은 기사 200을 주는 케이스를 오탐 없이 정상으로 판정했다.
   - 일시 오류(타임아웃·연결·SSL·5xx)는 0.4초 뒤 1회 재시도한다.
4. **분류**: `classify_probe()` 순수 함수로 분리해 오프라인 테스트가 가능하다. 403/429/401/999 및 Cloudflare challenge는 `bot_blocked`, 404/410/DNS/연결/SSL 실패는 `broken`으로 명확히 분리한다.
5. **한계**: Cloudflare challenge 22건은 이 요청 방식으로는 본문 확인이 불가능해 봇 차단으로 분류했다(표본 2건 별도 확인). HEAD가 200이어도 내용이 오류 페이지인 soft-404는 자동 판별하지 않는다. 서버가 HEAD와 GET에 모두 200을 주는 경우는 정상으로 본다.
6. **회귀 테스트**: `tests/272a/test_272a_guide_links.py` — 네트워크 없이 `--offline` 추출·검증·분류·CLI JSON 스키마·Markdown 출력까지 검증(13개 테스트). CI에서 네트워크가 막혀도 통과한다.

## 6. 후속 제안 (이번 PR 범위 밖)

- 깨진 링크 0건이므로 즉시 고칠 항목은 없다. 다음 가이드 수정 PR에서 리다이렉트 5건의 URL을 최종 URL로 바꾸고, Prydwen 캐릭터 URL 슬래시 중복과 자사 링크(옛 `goldmir-95.github.io`) 호스트를 정리하면 좋다.
- 정기 점검을 원하면 이 스크립트를 주 1회 실행(또는 수동)으로 돌려 `--strict`로 404/410/DNS만 실패 처리하면 된다. CI(`check_build.py`)에는 연결하지 않았다(네트워크 의존·기존 파일 무수정 원칙).
