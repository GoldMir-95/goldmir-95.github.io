# Gemini Sprint 1 — 아키텍처 · SSOT · 자동화 QA 명세

- **브랜치**: `feat/sprint1-ssot-schema` (PR 1)
- **기준 브랜치 / SHA**: `source` (`be324e50` — Release 075, Release 074-E 포함)
- **담당**: Gemini (아키텍처 · SSOT · 자동화 QA)
- **작성일**: 2026-12-22

---

## 1. 기존 데이터 계층 통합 · 대체 · 유지 기준 표

`data/ssot/`는 **플랫폼 전역 교차 엔티티(카탈로그·도구·일정·쿠폰·가이드 색인·로케일)**의 단일 진실 공급원이며, 기존 게임별 상세 데이터 계층(`data/game-data/`)과 역할을 명확히 분리해 중복을 차단합니다.

| 기존 자산 | 현재 역할 | Sprint 1 판정 | 구체 기준 및 이관 시점 |
|---|---|---|---|
| `data/game-data/<slug>/` | 게임별 상세 자료 SSOT (캐릭터 로스터·보스 저항·임무·facts, 현재 `silver-palace` 1종 적용) | **유지 + 확장** | `data/ssot/`로 흡수하지 않음. 게임별 도감·전투·임무 상세는 계속 `data/game-data/<slug>/`가 소유하고, `data/ssot/games.json`은 `game_data_dir` 필드로 참조만 연결 |
| `scripts/game_data.py` | `data/game-data/` 검증 및 `dist/assets/data/game-data/<slug>.js` 번들 생성 | **유지** | `scripts/validate_ssot.py`와 상호 보완. `validate_ssot.py`는 `games.json`의 `game_data_dir`가 `game_data.py`의 실제 슬러그와 일치하는지 교차 검증 |
| `docs/UNIFIED-GAME-DATA.md` | 게임별 상세 데이터 단일화(B-2) 설계 문서 | **유지** | 게임별 상세 자료 규칙으로 유지. 플랫폼 교차 엔티티 규칙은 이 문서(`docs/sprint/gemini-sprint1.md`) 및 `data/ssot/schema/`에서 관리 |
| `data/games/<slug>/` | 언어별 4개 게임(`ananta`, `palworld-mobile`, `dednet`, `gta-6`)의 `game_meta.json` 및 모듈 자료(`characters`, `map`, `calculator`) | **유지 (Phase 1)** | 기존 3언어 빌드 파이프라인 무중단 유지를 위해 보존. `data/ssot/games.json`이 4개 게임의 신원·상태·라우팅 메타를 통합 색인 |
| `data/registry.json` | 4개 다국어 게임 레지스트리 | **공존 유지 → PR 3 대체** | PR 1~2에서는 기존 `build.py` 호환을 위해 유지하고 `validate_ssot.py`가 `data/ssot/games.json`과 100% 일치 검증. PR 3에서 `build.py`가 `data/ssot/games.json` 직접 참조로 전환 후 축소/대체 |
| `data/apps.json` | `site/extra/` 14개 독립 허브(게임 10 + 도구 4) 검색·표시 메타 | **공존 유지 → PR 3 대체** | PR 1~2에서는 무중단 유지 + `validate_ssot.py` 대조. PR 3에서 `data/ssot/games.json`(게임 10종) + `data/ssot/tools.json`(도구 4종)으로 역할 분리·대체 |

---

## 2. Canonical Slug(`silver-palace`) 및 공용 `localStorage` 키 4종 전수 감사

### 2.1 `silver` vs `silver-palace` 슬러그 정규화 규칙
- **Canonical Slug**: **`silver-palace`** (`data/ssot/games.json`의 `id`, URL 경로, `nexa:favs:v1`, `nexa:my:tasks:v1`, `data/apps.json`, `data/game-data/silver-palace/`)
- **Legacy Aliases**: `legacy_aliases: { "cal_key": "silver", "code_key": "silver" }`
  - `nexa:codes:used` 키 포맷: `"silver:<CODE>"` (기존 사용자 사용 기록 보존을 위해 PR 1~2에서 쓰기 포맷 유지, `nexa-metrics.js`의 `resolveGameSlug()`·`toCodeKey()`·`toCalKey()`로 양방향 매핑)
  - `nexa:cal:games` 키 포맷: `{"silver": true}` (`resolveGameSlug("silver") === "silver-palace"`로 자동 정규화, `"silver-palace"` 키가 들어와도 동일하게 수용)

### 2.2 공용 `localStorage` 키 4종 호출부 전수 감사 (`source` `be324e50` 기준)

| 키 이름 | `nexa-sync.js` 별칭 | 호출 파일 수 | 호출 파일 전수 목록 | PR 2 `StorageAdapter` 마이그레이션 폴백 규칙 |
|---|---|---:|---|---|
| `nexa:favs:v1` | — | 12 | `site/static/js/{chrome,genre,hub,nexa-oneflow,nexa-sync,onboarding,search,today}.js`<br>`site/extra/{calendar,codes,feed,my}/index.html` | 읽기 시 `slug`가 `"silver"` 등 레거시 별칭이면 `silver-palace`로 정규화(원본 키 무파괴). 도구 슬러그(`codes`/`calendar`/`my`/`feed`) 혼입 시 제외 |
| `nexa:codes:used` | `nexa:codes:used:v1` | 7 | `site/static/js/{nexa-oneflow,nexa-shared-data,nexa-sync,today}.js`<br>`site/extra/{calendar,codes,my}/index.html` | 읽기 시 `nexa:codes:used` 우선, 비어 있으면 별칭 `nexa:codes:used:v1` 폴백 읽기. 항목 키 `"silver:CODE"`와 `"silver-palace:CODE"` 모두 동일 코드로 인식 |
| `nexa:my:tasks:v1` | `nexa:tasks:done:v1` | 4 | `site/static/js/{nexa-sync,today}.js`<br>`site/extra/{genshin,my}/index.html` | v1(단일 `dailyKey`/`weeklyKey`)과 v2(`dayKeys`/`weekKeys`, `userConfigured`, `autoInit`) 양쪽 스키마 보존. 별칭 `nexa:tasks:done:v1` 읽기 폴백 유지 |
| `nexa:cal:games` | — | 4 | `site/static/js/nexa-sync.js`<br>`site/extra/{calendar,feed,my}/index.html` | `{"silver": true}`와 `{"silver-palace": true}` 모두 `silver-palace`로 합산·중복 제거. 쓰기는 기존 캘린더 키(`cal_key`) 호환 유지 |

> 게임별 개별 키(`wu_party`, `wu_memo`, `nexa:sp:roster:v1` 등)는 Phase 1 표준화 대상에서 제외하며 원본 그대로 보존합니다.

---

## 3. `default_language: "en"` 환경에서의 루트 스텁 비순환(Non-Loop) 규칙 (PR 3 선확정)

`config.json`의 `"default_language": "en"`과 한국어 전용 14개 허브(`/ko/{slug}/`) 사이에서 리다이렉트 루프가 발생하지 않도록 아래 4가지 불변 규칙을 강제합니다.

1. **단방향 타깃 결정식**:
   - 각 엔티티의 정규 기본 언어(`canonical_locale`)는 다음과 같이 결정합니다.
     ```text
     canonical_locale(entity) =
       if config.default_language in entity.available_locales
         then config.default_language
       else
         entity.available_locales[0]   // 한국어 전용 14개 허브는 항상 "ko"
     ```
   - 따라서 한국어 전용 허브의 루트 스텁 `/{slug}/index.html`은 **`default_language: "en"`을 무시하고 항상 `/ko/{slug}/`로만 단방향 리다이렉트**합니다(`location.replace("/ko/{slug}/" + location.search + location.hash)`).
2. **역방향 리다이렉트 금지**:
   - 정규 페이지 `/ko/{slug}/index.html`은 브라우저 언어(`navigator.language`)나 `default_language`를 이유로 `/en/{slug}/` 또는 `/{slug}/`로 자동 리다이렉트하지 않습니다.
3. **미번역 로케일 경로 미생성**:
   - `available_locales: ["ko"]`인 14개 허브는 `/en/{slug}/`, `/zh-hant/{slug}/` 파일을 생성하지 않으며, `/en/`·`/zh-hant/` 네비게이션은 `KR` 배지와 함께 `/ko/{slug}/`를 직접 가리킵니다.
4. **`hreflang` · `x-default` 대칭 및 비순환 규칙**:
   - `hreflang`은 `available_locales`에 포함된 실제 존재 페이지에만 출력합니다.
   - `x-default`는 항상 `canonical_locale(entity)` URL(한국어 전용 허브는 `/ko/{slug}/`, 3언어 지원 페이지는 `/en/{slug}/`)을 가리킵니다.
   - `scripts/validate_ssot.py`에서 모든 엔티티의 `canonical_locale ∈ available_locales`와 루트 스텁 타깃 비순환을 CI 게이트로 자동 검증합니다.

---

## 4. PR 1 산출물 요약

- **스키마**: `data/ssot/schema/nexa.types.ts` 및 JSON Schema 6종(`locales`, `games`, `tools`, `events`, `redeem_codes`, `guides`)
- **SSOT 데이터**: `data/ssot/{locales,games,tools,events,redeem_codes,guides.index}.json` (현재 `source` 라이브 데이터 기준 추출, 추정치·가짜 통계 0건, Riot→Steam→HoYo `external_refs` 선반영)
- **공용 집계 모듈**: `site/static/js/nexa-metrics.js` (`resolveGameSlug`, `toCodeKey`, `toCalKey`, `countGames`, `countUpcomingEvents`, `summarizeCodes`, `resolveCanonicalLocale`)
  - `summarizeCodes(codes, usedMap, nowDate, { games, scope, reported })`: `reported`는 브라우저 로컬 만료 제보 맵(`nexa:codes:reportedExpired`, `<code_key>:<CODE>` 키, `silver`/`silver-palace` 별칭 허용)입니다. 원본 레코드·`used`를 바꾸지 않고 제보된 코드를 로컬 만료로 취급해 `active_all`·`official_unused`에서 제외합니다(사용과 제보가 겹쳐도 1건만 차감). 저장소 읽기·화면 연결은 후속 PR 범위입니다.
- **CI 검증 게이트**: `scripts/validate_ssot.py` (스키마·외래키·출처/확인일·슬러그 별칭·라이브 카탈로그 대조·비순환 로케일 규칙 검사)

---

## 5. 다음 단계 (PR 2 / PR 3 인수인계)
- **PR 2 (`feat/sprint1-storage-and-counts`)**: `site/static/js/nexa-storage.js`(`StorageAdapter` 4키 표준화) 도입 및 `/ko/`, `/codes/`, `/calendar/`, `/my/` 수치를 `nexa-metrics.js` 단일 원천으로 연결.
- **PR 3 (`feat/sprint1-localized-routes-qa`)**: 독립 허브 14종 `/ko/{slug}/` 빌드 + 루트 스텁 + `sitemap`/`hreflang` 갱신 + 전 라우트 404·깨진 이미지·헤더/테마/언어 전환기 자동 QA 추가.
