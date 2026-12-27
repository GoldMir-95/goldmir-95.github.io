# 178-A — S5 VideoGame.genre 누락 전수 점검기 · 공식 출처 기반 genre 매핑안 · 실버 팰리스 D-2 신선도 체크리스트

> 178-A · 2026-12-27 KST · Pickle · Issue #32
> 기준 `origin/source` `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` → 작업 브랜치 `feat/178a-s5-genre-and-freshness` (**Draft PR · 병합·운영 배포 없음**)
> 산출물: `scripts/check_s5_videogame_genre.py` · `docs/178a-s5-genre-and-freshness.md` (이 문서) · `tests/178a/test_178a_s5_genre_and_freshness.py`
> **수정하지 않은 파일**: `scripts/build.py` · `site/**` · `data/**` · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`(빌드 뒤 HEAD 복원). `build.py` 패치안은 §4 에 diff 로만 수록한다.

---

## 0. 핵심 요약

1. **실측 — VideoGame JSON-LD 노드는 102개, genre 는 0개.** `dist/**` HTML 162쪽 · JSON-LD 블록 163개(전부 파싱)에서 `@type: "VideoGame"` 노드를 전수 수집했다: **top-level(`@graph[0]`) 21개 + nested(`@graph[0].about`, 가이드 Article 안) 81개 = 102개**. `genre` 가 있는 노드는 **0개**다.
2. **174-A S5 경고가 세는 21개는 top-level 뿐이다.** `audit_seo_schema_rich.py` S5 는 `@graph` 최상위 노드만 세어 `ananta`(12) · `gta-6`(3) · `dednet`(3) · `palworld-mobile`(3) = 3언어 × 4게임 = 21개를 경고한다. 같은 schema.org `VideoGame` 타입인 가이드 `about` 81개(silver-palace 54 · ananta 15 · gta-6 3 · genshin 3 · lol 3 · maplestory 3)는 174-A 감사기가 세지 않지만 이 점검기는 함께 집계한다 — 둘 다 고쳐야 "genre 없는 VideoGame" 이 0이 된다.
3. **공식 출처 매핑안 — 8종 게임 모두 공식 출처로 확인(verified 7 · partial 1 · unverified 0).** 7종은 3언어 모두 공식 사이트·공식 상점·공식 보도자료 문구로 확인했다. `maplestory` 의 `zh-Hant` 만 대만 공식 사이트에서 장르 문구를 확인하지 못해 **null(unverified)** 로 남겼다 — 지어낸 번역 0건.
4. **build.py 최소 diff 패치안은 문서에만 있다(§4).** `VIDEOGAME_GENRE` 상수 + `videogame_genre()` 헬퍼 1개 + `game_jsonld()` 1곳 · `guide_jsonld()` 2곳. 패치 사본으로 빌드해 점검기로 재실측한 결과 **누락 0/102 · `--strict` exit 0** · 174-A 감사 `S5` 경고 소멸(warn 1 → 0)을 확인했다(작업 트리에는 적용하지 않음).
5. **실버 팰리스는 14일 stale 경계 D-2** — 기준일 `2026-12-15`, 2026-12-27 현재 **경과 12일 · 남은 2일 · `due_soon`**. `2026-12-29`(경과 14일, 남은 0일)까지가 경계이고 **`2026-12-30`부터 `stale`**. 자동 동기화 스크립트가 없는 `manual_hubs` 라(SH7) 수동 재확인·갱신 체크리스트를 §5 에 고정했다.

---

## 1. 점검기 — `scripts/check_s5_videogame_genre.py`

읽기 전용. `dist/**` 만 읽고 아무것도 수정하지 않는다.

```bash
python3 scripts/check_s5_videogame_genre.py                    # 텍스트 요약
python3 scripts/check_s5_videogame_genre.py --json             # JSON 리포트
python3 scripts/check_s5_videogame_genre.py --strict --json    # 누락 있으면 exit 1
python3 scripts/check_s5_videogame_genre.py --dist dist --out reports/178a-s5-genre.json
```

| 항목 | 동작 |
|---|---|
| 스캔 범위 | `dist/**/*.html` 전부 · `<script type="application/ld+json">` 블록 전부 |
| 노드 판정 | `@type == "VideoGame"` 또는 `@type` 배열에 `"VideoGame"` 포함 — 중첩(Article.about 등) 포함 |
| scope | `top` = `@graph[i]` 최상위 노드(또는 문서 루트) · `nested` = 그 안의 중첩 노드 |
| 노드 레코드 | `file` · `lang`(ko/en/zh-Hant) · `scope` · `json_path` · `game` · `name` · `url` · `genre` · `has_genre` |
| 매핑안 | 누락 게임 slug 별 `status`(verified/partial/unverified) · 언어별 `genre` · `unverified_locales` · 공식 출처(`url` + 근거 문구 `quote`) |
| 종료 코드 | `0` 정상(기본 모드는 누락이 있어도 리포트만) · `1` `--strict` 인데 누락 있음 또는 JSON-LD 파싱 실패 · `2` 입력 오류(dist 없음 · HTML 0) |

언어 판정은 파일 경로 첫 폴더(`ko/` · `en/` · `zh-hant/`)를 먼저 보고, 없으면 url 의 언어 세그먼트를 본다. 경로에도 url 에도 없으면 `unknown` 으로 남긴다(추측 금지). 게임 slug 는 노드 `url` 경로에서 언어 세그먼트를 뗀 첫 조각(`ananta` · `gta-6` · `silver-palace` …)이다.

**실측 출력 (기준 `d6fb7c82` · `python3 scripts/build.py --clean` 뒤):**

```text
[178a-s5] dist — HTML 162쪽 · JSON-LD 블록 163/163 파싱
  VideoGame 노드 102개 (top 21 · nested 81) — genre 있음 0 · 누락 102 (top 21 · nested 81)
  누락 게임: ananta(top 12/12, nested 15/15) · dednet(top 3/3) · genshin(nested 3/3) · gta-6(top 3/3, nested 3/3) · lol(nested 3/3) · maplestory(nested 3/3) · palworld-mobile(top 3/3) · silver-palace(nested 54/54)
  매핑안: verified 7 · partial 1 · unverified 0
    · maplestory — zh-Hant 미확인(null/unverified)
  결과: warn — 누락 102 — --strict 시 exit 1
```

`--json` summary (요약):

```json
{
  "status": "warn", "strict": false, "exit_code": 0,
  "html_files_scanned": 162, "ld_blocks_total": 163, "ld_blocks_parsed": 163, "ld_blocks_parse_failed": 0,
  "videogame_nodes_total": 102, "top_level_nodes": 21, "nested_nodes": 81,
  "genre_present": 0, "missing_genre": 102, "top_level_missing": 21, "nested_missing": 81,
  "missing_games": ["ananta", "dednet", "genshin", "gta-6", "lol", "maplestory", "palworld-mobile", "silver-palace"],
  "proposal_status_counts": {"verified": 7, "partial": 1, "unverified": 0},
  "partial_proposal_games": ["maplestory"], "unverified_proposal_games": []
}
```

교차 확인 — 같은 dist 에 174-A 감사기를 돌리면:

```text
python3 scripts/audit_seo_schema_rich.py --dist dist --strict --json   # rc 1
summary: {"status": "warn", "errors": 0, "warnings": 1, "infos": 2}
S5 warn: "VideoGame JSON-LD 21개 노드에 권장 필드 genre 없음"
```

→ 경고 1건이 `top_level_missing 21` 과 정확히 같은 수다. 174-A 감사기는 `@graph` 최상위만 세기 때문에 nested 81개는 보고하지 않는다.

---

## 2. 실측 — VideoGame JSON-LD 전수 목록과 누락

### 2.1 게임별 집계 (102개 노드 기준)

| 게임 slug | 노드 | top 누락/전체 | nested 누락/전체 | 언어 | 매핑안 status |
|---|---:|---:|---:|---|---|
| `ananta` | 27 | 12/12 | 15/15 | ko, en, zh-Hant | verified |
| `dednet` | 3 | 3/3 | 0/0 | ko, en, zh-Hant | verified |
| `genshin` | 3 | 0/0 | 3/3 | ko, en, zh-Hant | verified |
| `gta-6` | 6 | 3/3 | 3/3 | ko, en, zh-Hant | verified |
| `lol` | 3 | 0/0 | 3/3 | ko, en, zh-Hant | verified |
| `maplestory` | 3 | 0/0 | 3/3 | ko, en, zh-Hant | partial (zh-Hant null) |
| `palworld-mobile` | 3 | 3/3 | 0/0 | ko, en, zh-Hant | verified |
| `silver-palace` | 54 | 0/0 | 54/54 | ko, en, zh-Hant | verified |
| **합계** | **102** | **21/21** | **81/81** | 3언어 각 top 7 · nested 27 | verified 7 · partial 1 · unverified 0 |

### 2.2 top-level `@graph[0]` VideoGame — 21개 (파일 경로 · 전체 목록)

`{lang}/<game>/…` 페이지의 `game_jsonld()` 가 만드는 노드다. 3언어가 같은 구조(7쪽 × 3언어 = 21):

| # | 파일 | 언어 | name | url |
|---:|---|---|---|---|
| 1 | `en/ananta/characters/index.html` | en | ANANTA | https://goldmir-95.github.io/en/ananta/characters/ |
| 2 | `en/ananta/index.html` | en | ANANTA | https://goldmir-95.github.io/en/ananta/ |
| 3 | `en/ananta/map/index.html` | en | ANANTA | https://goldmir-95.github.io/en/ananta/map/ |
| 4 | `en/ananta/tools/calculator/index.html` | en | ANANTA | https://goldmir-95.github.io/en/ananta/tools/calculator/ |
| 5 | `en/dednet/index.html` | en | PUBG: DED.NET | https://goldmir-95.github.io/en/dednet/ |
| 6 | `en/gta-6/index.html` | en | Grand Theft Auto VI | https://goldmir-95.github.io/en/gta-6/ |
| 7 | `en/palworld-mobile/index.html` | en | Palworld Mobile | https://goldmir-95.github.io/en/palworld-mobile/ |
| 8 | `ko/ananta/characters/index.html` | ko | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/characters/ |
| 9 | `ko/ananta/index.html` | ko | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ |
| 10 | `ko/ananta/map/index.html` | ko | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/map/ |
| 11 | `ko/ananta/tools/calculator/index.html` | ko | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/tools/calculator/ |
| 12 | `ko/dednet/index.html` | ko | PUBG: DED.NET | https://goldmir-95.github.io/ko/dednet/ |
| 13 | `ko/gta-6/index.html` | ko | GTA 6 | https://goldmir-95.github.io/ko/gta-6/ |
| 14 | `ko/palworld-mobile/index.html` | ko | 팰월드 모바일 | https://goldmir-95.github.io/ko/palworld-mobile/ |
| 15 | `zh-hant/ananta/characters/index.html` | zh-Hant | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/characters/ |
| 16 | `zh-hant/ananta/index.html` | zh-Hant | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ |
| 17 | `zh-hant/ananta/map/index.html` | zh-Hant | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/map/ |
| 18 | `zh-hant/ananta/tools/calculator/index.html` | zh-Hant | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/tools/calculator/ |
| 19 | `zh-hant/dednet/index.html` | zh-Hant | PUBG: DED.NET | https://goldmir-95.github.io/zh-hant/dednet/ |
| 20 | `zh-hant/gta-6/index.html` | zh-Hant | 俠盜獵車手 VI | https://goldmir-95.github.io/zh-hant/gta-6/ |
| 21 | `zh-hant/palworld-mobile/index.html` | zh-Hant | 幻獸帕魯 Mobile | https://goldmir-95.github.io/zh-hant/palworld-mobile/ |

- top-level VideoGame 을 만드는 게임은 **registry 게임 4종**(`ananta` · `gta-6` · `dednet` · `palworld-mobile`)뿐이다. 나머지 10종(`lol` · `tft` · `silver-palace` · `genshin` · `starrail` · `wuwa` · `pokemon` · `arc-raiders` · `maplestory` · `sts2`)은 독립 허브(`EXTRA_APPS` · `site/extra/`)라 `WebApplication` JSON-LD 를 쓴다 — VideoGame 타입이 아예 없다(178-A 범위 밖, 기록만).
- 3언어 모두 같은 7쪽 · `genre` 키 없음. `dateModified` 는 `ananta` 2026-12-03 · `gta-6` 2026-12-15 · `dednet`/`palworld-mobile` 2026-12-03.

### 2.3 nested `@graph[0].about` VideoGame — 81개

`guide_jsonld()` 의 Article 이 `about: {"@type": "VideoGame", name, url}` 로 붙이는 노드다. 가이드 27편 × 3언어 = 81개:

| 게임 slug | 가이드 수(언어당) | 노드(3언어) | 예시 파일 |
|---|---:|---:|---|
| `silver-palace` | 18 | 54 | `ko/guides/silver-palace-beginner-progression-guide/index.html` |
| `ananta` | 5 | 15 | `ko/guides/ananta-beginner-guide/index.html` |
| `gta-6` | 1 | 3 | `ko/guides/gta-6-release-map-characters-guide/index.html` |
| `genshin` | 1 | 3 | `ko/guides/genshin-starrail-wuwa-stamina-routine-guide/index.html` |
| `lol` | 1 | 3 | `ko/guides/lol-aram-mayhem-augment-guide/index.html` |
| `maplestory` | 1 | 3 | `ko/guides/maplestory-weekly-boss-crystal-guide/index.html` |
| **합계** | **27** | **81** | — |

이 81개는 `Article.about` 안에 있어 174-A S5 가 세지 않는다. 그러나 `@type: "VideoGame"` 이고 `genre` 가 없으므로, Google 구조화 데이터 관점에서는 같은 "genre 없는 VideoGame" 이다. **102개 노드 전체 목록(파일 경로 · json_path · name · url)** 은 §8 부록에 있다.

### 2.4 누락 파일 경로 요약

- 누락 노드가 있는 HTML 파일 **102쪽**(top 21쪽 + nested 81쪽) · `dist/**` HTML 162쪽 중 62.9%.
- top-level 파일 21쪽: §2.2 표의 파일 경로 그대로.
- nested 파일 81쪽: §8.2 표의 파일 경로 그대로(가이드 3언어 27편).
- 파싱 실패 0 · `ld_blocks_total 163` = `ld_blocks_parsed 163`.

---

## 3. 공식 출처 기반 genre 매핑안 (추측 0건)

원칙: **공식 사이트 · 공식 상점(Steam · PlayStation · Xbox · App Store · Google Play 공식 배급 페이지) · 공식 보도자료**에서 문구가 확인된 값만 적었다. 위키·커뮤니티·미디어 기사는 근거로 쓰지 않았다. 확인하지 못한 언어는 `null` + `unverified_locales` 로 남긴다. 이 표는 `scripts/check_s5_videogame_genre.py` 의 `GENRE_PROPOSALS` 와 같은 값이다.

| slug | ko | en | zh-Hant | status | 공식 출처와 근거 문구 (확인 2026-12-27) |
|---|---|---|---|---|---|
| `ananta` | 어반 오픈 월드 RPG | Urban open world RPG | 都市題材開放世界 RPG | verified | App Store KR "어반 오픈 월드 RPG" · `anantagame.com/kr/` "〈무한대〉는 도시를 무대로 한 오픈 월드 RPG입니다" · `anantagame.com` "Welcome to ANANTA, an Urban Open World RPG" · Steam 4814120 "Genre: Action, Adventure, RPG, Free To Play" · `anantagame.com/zh-cht/` "《無限大》都市題材開放世界RPG" |
| `gta-6` | 액션 어드벤처 | Action Adventure | 動作與冒險 | verified | Xbox KR "장르: 액션 어드벤처" · Xbox US "Genre: Action Adventure" · Xbox TW "Rockstar Games•動作與冒險" (Rockstar 공식 사이트에는 장르 표기 없음 · PlayStation KR "액션" · TW "動作" 과도 일치) |
| `dednet` | 멀티플레이어 FPS, 로그라이트 | Multiplayer FPS, Roguelite | 多人第一人稱射擊, Roguelite | verified | PlayStation KR "새로운 멀티플레이어 FPS … 로그라이트 요소를 결합한" · Steam 2726580 "a multi-player FPS with roguelite elements" · PlayStation US "multiplayer FPS … roguelite progression" · PlayStation TW "全新的多人第一人稱射擊遊戲，結合了 … Roguelite 進度" |
| `palworld-mobile` | 액션 어드벤처 | Action Adventure | 動作冒險 | verified | `palworldm.com/ko` "팰과 함께하는 액션 어드벤처!" · `/en` "Action Adventure with Pals!" · `/zh-tw` "與帕魯一同展開的動作冒險！" |
| `silver-palace` | 오픈월드 추리 어드벤처 ARPG | Open-world detective action RPG | 開放世界 ARPG | verified | `silverpalace.elementagames.com/ko-kr/newsDetail?id=3` "신작 오픈월드 추리 어드벤처 ARPG '실버 팰리스'" · `elementagames.com/en-us/newsDetail/?id=14` "open-world detective action RPG, Silver Palace" · Google Play 공식 목록 "Silver Palace is an open-world detective action RPG." · `elementagames.com/zh-tw/` "開放世界 ARPG 旗艦巨作" |
| `genshin` | 오픈 월드 어드벤처 RPG | Open-world adventure RPG | 開放世界冒險 RPG | verified | PlayStation KR "〈원신〉은 새로운 오픈 월드 어드벤처 RPG입니다." · PlayStation US "Genshin Impact is an open-world adventure RPG." · App Store HK(COGNOSPHERE) "《原神》是一款全新的開放世界冒險RPG。" |
| `lol` | 5대5 MOBA | 5v5 MOBA | 5v5 MOBA | verified | `leagueoflegends.com/ko-kr/` "5대5 MOBA 게임입니다" · `/en-us/` "A 5v5 MOBA" · `/zh-tw/` "5v5 MOBA遊戲" |
| `maplestory` | 2D 횡스크롤 온라인 RPG | 2D side-scrolling MMORPG | **null** | **partial** | `maplestory.nexon.com/guide/…/147377` "2D 횡스크롤 온라인 RPG입니다" · Nexon 지원 "MapleStory is an online, 2D MMORPG" · Steam 216150 "the original side-scrolling MMORPG" / "2D MMORPG adventure" |

### 3.1 미확인 항목 (null · unverified — 날조 금지)

| slug | 언어 | 처리 | 사유 |
|---|---|---|---|
| `maplestory` | zh-Hant | `genre: null` · `unverified_locales: ["zh-Hant"]` · `status: "partial"` | 대만 공식 사이트(`maplestory.beanfun.com`)에서 장르 문구를 확인하지 못했다. 영문·한국어 공식 문구를 임의 번역해 채우지 않는다. |

- 공식 출처로 확인하지 못한 게임이 나오면 점검기는 `status: "unverified"` · `genre: {ko: null, en: null, zh-Hant: null}` · `sources: []` 로 출력한다(현재 0종).
- `gta-6` 의 `zh-Hant` "動作與冒險" 은 Xbox TW 공식 스토어 표기다(PlayStation TW 는 "動作" 만 표기).

### 3.2 참고 — 기존 `data/games/<slug>/game_meta.json` 의 `genres` 와의 차이

- registry 게임 4종은 이미 `game_meta.json` 에 화면 표시용 `genres` 가 있다: `ananta` `["urban open-world", "action RPG"]`(영문 문자열) · `gta-6` 액션 어드벤처·오픈월드 · `dednet` 멀티플레이 FPS·로그라이트·콘솔 우선 · `palworld-mobile` 팰 수집·오픈월드 생존·모바일.
- 이는 NEXA 화면의 "장르" 행에 그대로 쓰이는 값(`Game.genres(lang)`)이라 표시 문구·구조화 데이터를 일치시키려면 §4 패치처럼 공식 문구로 통일하는 게 안전하다. (기존 값은 공식 문구와 완전히 같지는 않다 — 예: `palworld-mobile` 공식은 "액션 어드벤처".) 화면 문구까지 바꾸는 것은 `data/**` 수정이라 이번 범위 밖이다.

### 3.3 공식 출처 URL · 근거 문구 전체 목록

| slug | 언어 | 종류 | 출처 URL | 근거 문구 |
|---|---|---|---|---|
| `ananta` | ko | official_app_store | <https://apps.apple.com/kr/app/%EB%AC%B4%ED%95%9C%EB%8C%80/id6776533126> | 어반 오픈 월드 RPG |
| `ananta` | ko | official_site | <https://www.anantagame.com/kr/> | 〈무한대〉는 도시를 무대로 한 오픈 월드 RPG입니다 |
| `ananta` | en | official_site | <https://www.anantagame.com/> | Welcome to ANANTA, an Urban Open World RPG |
| `ananta` | en | official_store | <https://store.steampowered.com/app/4814120/> | Title: ANANTA Genre: Action, Adventure, RPG, Free To Play |
| `ananta` | zh-Hant | official_site | <https://www.anantagame.com/zh-cht/> | 《無限大》都市題材開放世界RPG，2027年1月15日全球上線。 |
| `gta-6` | ko | official_store | <https://www.xbox.com/ko-kr/games/grand-theft-auto-vi> | 장르: 액션 어드벤처 |
| `gta-6` | en | official_store | <https://www.xbox.com/en-US/games/grand-theft-auto-vi> | Genre: Action Adventure |
| `gta-6` | zh-Hant | official_store | <https://www.xbox.com/zh-TW/games/store/grand-theft-auto-vi/9NL3WWNZLZZN> | Rockstar Games•動作與冒險 |
| `dednet` | ko | official_store | <https://store.playstation.com/ko-kr/concept/10015274> | 슈터 게임플레이와 런을 거듭하며 성장하는 로그라이트 요소를 결합한 새로운 멀티플레이어 FPS입니다 |
| `dednet` | en | official_store | <https://store.steampowered.com/app/2726580/> | PUBG: DED.NET is a multi-player FPS with roguelite elements set in 1990’s Cascadia. |
| `dednet` | en | official_store | <https://store.playstation.com/en-us/concept/10015274> | Genres: Action — multiplayer FPS that combines shooter gameplay with roguelite progression across runs |
| `dednet` | zh-Hant | official_store | <https://store.playstation.com/zh-hant-tw/concept/10015274> | 《PUBG: DED.NET》是一款全新的多人第一人稱射擊遊戲，結合了射擊遊戲玩法與跨局的 Roguelite 進度 |
| `palworld-mobile` | ko | official_site | <https://palworldm.com/ko> | 팰과 함께하는 액션 어드벤처! |
| `palworld-mobile` | en | official_site | <https://palworldm.com/en> | Action Adventure with Pals! |
| `palworld-mobile` | zh-Hant | official_site | <https://palworldm.com/zh-tw> | 與帕魯一同展開的動作冒險！ |
| `silver-palace` | ko | official_press | <https://silverpalace.elementagames.com/ko-kr/newsDetail?id=3> | 신작 오픈월드 추리 어드벤처 ARPG '실버 팰리스' |
| `silver-palace` | en | official_press | <https://www.elementagames.com/en-us/newsDetail/?id=14> | Elementa's Unreal Engine 5-powered open-world detective action RPG, Silver Palace |
| `silver-palace` | en | official_app_store | <https://play.google.com/store/apps/details?id=com.elementagames.silverpalace.google> | Silver Palace is an open-world detective action RPG. |
| `silver-palace` | zh-Hant | official_site | <https://www.elementagames.com/zh-tw/> | Elementa 精心打造的開放世界 ARPG 旗艦巨作 |
| `genshin` | ko | official_store | <https://store.playstation.com/ko-kr/product/EP6261-PPSA02584_00-OSRELSIEEGENSHIN> | &lt;원신&gt;은 새로운 오픈 월드 어드벤처 RPG입니다. |
| `genshin` | en | official_store | <https://www.playstation.com/en-us/games/genshin-impact/> | Genshin Impact is an open-world adventure RPG. |
| `genshin` | zh-Hant | official_app_store | <https://apps.apple.com/hk/app/id1517783697> | 《原神》是一款全新的開放世界冒險RPG。 |
| `lol` | ko | official_site | <https://www.leagueoflegends.com/ko-kr/> | 리그 오브 레전드는 팀끼리 전투를 펼치고 상대 넥서스를 파괴해야 하는 5대5 MOBA 게임입니다. |
| `lol` | en | official_site | <https://www.leagueoflegends.com/en-us/> | League of Legends — A 5v5 MOBA where teams battle to destroy the enemy Nexus |
| `lol` | zh-Hant | official_site | <https://www.leagueoflegends.com/zh-tw/> | 在這款5v5 MOBA遊戲中 |
| `maplestory` | ko | official_site | <https://maplestory.nexon.com/guide/n23gameinformation/articles/147377> | 메이플스토리는 PC용 클라이언트를 기반으로 즐기는 2D 횡스크롤 온라인 RPG입니다. |
| `maplestory` | en | official_site | <https://support-maplestory.nexon.com/hc/en-us/articles/43855651499284> | MapleStory is an online, 2D MMORPG |
| `maplestory` | en | official_store | <https://store.steampowered.com/app/216150/MapleStory/> | the original side-scrolling MMORPG |

---

## 4. `scripts/build.py` 반영용 최소 diff 패치안 (문서에만 수록 · build.py 미수정)

세 곳만 바꾼다: ① `EXTRA_APPS` 아래 `VIDEOGAME_GENRE` 상수 + `videogame_genre()` 헬퍼 1개 ② `guide_jsonld()` 의 `about` 두 갈래 ③ `game_jsonld()` 의 `video_game` 노드. `data/**` 는 건드리지 않는다. 미확인 언어는 키를 두지 않고 en 값으로 대체한다(`maplestory` zh-Hant → English). 새 번역을 지어내지 않기 위한 의도적 선택이다.

```diff
@@ -531,6 +531,29 @@
     },
 }
 
+# 178-A: VideoGame JSON-LD(schema.org) 의 genre — 공식 출처로 확인한 값만 둔다.
+# 근거·출처 URL: docs/178a-s5-genre-and-freshness.md 3장 · scripts/check_s5_videogame_genre.py GENRE_PROPOSALS
+# 확인하지 못한 언어는 키를 두지 않는다(그 언어는 en 값으로 대신한다 — 지어낸 번역 금지).
+VIDEOGAME_GENRE = {
+    "ananta": {"ko": "어반 오픈 월드 RPG", "en": "Urban open world RPG", "zh-Hant": "都市題材開放世界 RPG"},
+    "gta-6": {"ko": "액션 어드벤처", "en": "Action Adventure", "zh-Hant": "動作與冒險"},
+    "dednet": {"ko": "멀티플레이어 FPS, 로그라이트", "en": "Multiplayer FPS, Roguelite",
+               "zh-Hant": "多人第一人稱射擊, Roguelite"},
+    "palworld-mobile": {"ko": "액션 어드벤처", "en": "Action Adventure", "zh-Hant": "動作冒險"},
+    "silver-palace": {"ko": "오픈월드 추리 어드벤처 ARPG", "en": "Open-world detective action RPG",
+                      "zh-Hant": "開放世界 ARPG"},
+    "genshin": {"ko": "오픈 월드 어드벤처 RPG", "en": "Open-world adventure RPG", "zh-Hant": "開放世界冒險 RPG"},
+    "lol": {"ko": "5대5 MOBA", "en": "5v5 MOBA", "zh-Hant": "5v5 MOBA"},
+    "maplestory": {"ko": "2D 횡스크롤 온라인 RPG", "en": "2D side-scrolling MMORPG"},
+}
+
+
+def videogame_genre(slug: str | None, lang: str) -> list[str]:
+    """VideoGame JSON-LD genre 값 — 공식 출처 확인값만. 미확인 언어는 en 으로 대체."""
+    labels = VIDEOGAME_GENRE.get(slug or "") or {}
+    value = labels.get(lang) or labels.get("en") or ""
+    return [value] if value else []
+
 # 허브 첫 화면에서 바로 눌러 들어가는 실전 도구. (i18n 키, 게임 slug 또는 None, href)
 HUB_TOOLS = [
     ("lol-aug", "lol", "#tab-mayhem"),
@@ -5045,6 +5068,8 @@
         if game is not None:
             article["about"] = {"@type": "VideoGame", "name": game.title(lang),
                                "url": f"{self.origin}{self.url(lang, game, 'home')}"}
+            if videogame_genre(game.slug, lang):
+                article["about"]["genre"] = videogame_genre(game.slug, lang)
         else:
             # 063-A: 독립 허브 게임(실버 팰리스 등) 가이드도 about 을 붙입니다.
             group = self.guide_game_slug(guide)
@@ -5052,6 +5077,8 @@
                 article["about"] = {"@type": "VideoGame",
                                     "name": self.app_label(group, lang),
                                     "url": f"{self.origin}{self.extra_app_href(group)}"}
+                if videogame_genre(group, lang):
+                    article["about"]["genre"] = videogame_genre(group, lang)
         if guide.tags:
             article["keywords"] = ", ".join(guide.tags)
         graph = [article, {"@type": "BreadcrumbList", "itemListElement": items}]
@@ -5208,6 +5235,8 @@
             "author": {"@type": "Organization", "name": meta.get("developer", "")},
             "gamePlatform": [p.get("label", "") for p in meta.get("platforms", [])],
         }
+        if videogame_genre(game.slug, lang):
+            video_game["genre"] = videogame_genre(game.slug, lang)
         if game.title_en() != game.title(lang):
             video_game["alternateName"] = [game.title_en()]
         for key in ("publisher", "author"):
```

**패치 사본 검증 결과 (작업 트리에 적용하지 않고 임시로 적용→빌드→되돌림):**

| 검증 | 패치 전 | 패치 후 |
|---|---|---|
| `python3 scripts/build.py --clean` | rc 0 | rc 0 |
| `check_s5_videogame_genre.py` | VideoGame 102 · genre 있음 0 · 누락 102 | VideoGame 102 · **genre 있음 102 · 누락 0** |
| `check_s5_videogame_genre.py --strict` | rc 1 | **rc 0** |
| 174-A `audit_seo_schema_rich.py --strict --json` | rc 1 · warn 1(S5 21개 노드) | **rc 0 · warn 0** (info 2) |

패치하면 top-level 21개와 nested 81개 모두에 `genre` 가 들어가 `S5` 경고가 0이 된다. 다만 이 diff 의 hunk 줄번호는 기준 `d6fb7c82` 의 `scripts/build.py` 기준이므로, 다른 PR 이 `build.py` 를 먼저 고치면 병합 시 줄번호만 재오프셋하면 된다.

---

## 5. 실버 팰리스 14일 stale 경계 수동 점검 체크리스트 (D-2 · 기준일 2026-12-15)

### 5.1 현재 상태 (2026-12-27 22:30 KST · 174-A `auto_refresh_stale_hubs.py --dry-run --json` 실측)

> 주의 — `scripts/auto_refresh_stale_hubs.py` · `scripts/audit_seo_schema_rich.py` 는 **PR #318 (174-A · Draft)** 브랜치에만 있고 기준 `origin/source`(`d6fb7c82`)에는 없다(`git ls-tree origin/source scripts/` 확인). 아래 명령은 **#318 이 머지되면** 그대로 실행할 수 있고, 머지 전에는 PR #318 트리에서 실행하거나 `patch_pipeline_check.py`(PM4·PM6)로 같은 경계를 확인한다.

```json
{
  "slug": "silver-palace", "label": "실버 팰리스",
  "source": "data/game-data/silver-palace/meta.json",
  "checked_at": "2026-12-15", "checked_at_source": "hub",
  "registry_checked_at": "2026-12-15", "checked_at_matches_registry": true,
  "stale_after_days": 14, "age_days": 12, "remaining_days": 2,
  "state": "due_soon", "due": true, "stale": false
}
```

- `trigger`: `refresh_needed true` · `hubs ["silver-palace"]` · `syncable_hubs []` · **`manual_hubs ["silver-palace"]`**
- `findings`:
  - `SH6 warn` "실버 팰리스: 기준일 2026-12-15 경과 12일 — 14일 경계까지 2일 남음 (경계 임박)"
  - `SH7 warn` "실버 팰리스: 자동 동기화 스크립트 없음 — due 상태(silver-palace)라 수동 기준일 확인·갱신이 필요합니다"
  - `SH8 warn` ×2 — `scripts/build_patch_digest.py` · `scripts/build_data_manifest.py` 가 기준 source 에 없음(not_present, 기존 상태)
- 파이프라인 6단계: hub-scoped 2단계(`sync_lol_meta.py` · `sync_tft_meta.py --write`)는 `skipped_hub_fresh`(LoL·TFT 는 2026-12-26 기준 age 1 · remaining 13 · fresh) · global 2단계는 `skipped_no_upstream_refresh` · 2단계는 `not_present`. **`--apply` 를 해도 실버 팰리스는 자동으로 갱신되지 않는다.**

### 5.2 경계 타임라인 (`--as-of` 실측)

| 기준일(as_of KST) | age_days | remaining_days | state | due | stale | 비고 |
|---|---:|---:|---|---|---|---|
| 2026-12-27 (오늘) | 12 | 2 | `due_soon` | true | false | **D-2** · SH6 · SH7 |
| 2026-12-28 | 13 | 1 | `due_soon` | true | false | D-1 |
| 2026-12-29 | 14 | 0 | `due_soon` | true | false | **경계일(D-day)** — `age > 14` 가 아니라서 아직 stale 아님 |
| 2026-12-30 | 15 | -1 | **`stale`** | true | true | `age > stale_after_days` → SH5 warn + SH7 |

- 판정식(174-A 오케스트레이터): `age > stale_after_days` → `stale` · `age ≥ stale_after_days − warn_within(7)` → `due_soon` · 그 외 `fresh`.
- 따라서 **실버 팰리스를 수동 갱신해야 할 기한은 2026-12-29(월) 안**이다. 그 뒤에는 `stale` 가 된다.
- `patch_pipeline_check.py --as-of "2026-12-27 22:30" --json` 실측(기준 source 에 존재): `silver-palace` `version 1.0` = `hub_version 1.0` · `checked_at 2026-12-15` = `hub_checked_at 2026-12-15` · `checked_age_days 12` · `stale_after_days 14` · `stale false` · `next_patch_at null` · `next_patch_unpublished true` · findings 오류 0 · 경고 0 · 정보 5(그중 실버 팰리스 PM6 info 1 : "다음 패치 일정 미공개").
- 알려진 날짜 차이(134-A 문서화): `meta.json checked_at 2026-12-15` vs 허브 HTML 문구 "KR · 2026-12-16 기준"·"공식 1.0 자료 확인 2026-12-16" vs `data/apps.json apps.silver-palace.updated 2026-12-16` vs `sections_checked_at.puzzle_guides 2026-12-26`. `patch_pipeline_check.py` 의 APP1 대조 대상(`APPS_GAME_SLUGS`)에 실버 팰리스는 들어 있지 않다(이 차이는 140-A 가 문서화한 알려진 차이).

### 5.3 공식 출처 재확인 항목 (수동 · 2026-12-29 전에 완료)

- [ ] **공식 뉴스/패치 노트** — https://silverpalace.elementagames.com/ko-kr/news 에서 2026-12-15 이후 새 공지·업데이트·패치(1.0.x 등) 확인. 새 패치·버전이 있으면 `patch_version`·`version`·`source_url`·`next_patch_at`(공식 일정이 확인된 경우에만, 아니면 `null` 유지) 갱신.
- [ ] **공식 캐릭터·역할 페이지** — https://silverpalace.elementagames.com/ko-kr/roles 에서 신규 캐릭터·역할 변동 확인(`data/game-data/silver-palace/characters.json`).
- [ ] **공식 사이트 첫 화면·이벤트** — https://silverpalace.elementagames.com/ko-kr (현재 버전 표기·출시 기념 이벤트·기간) 확인.
- [ ] **보스·미션·속성 자료** — `meta.json` sources 에 적힌 출처(공식 + `silverpalacegame.wiki/guides/boss-guide-silver-palace/` guide 출처)를 재확인하고, 바뀐 내용이 있을 때만 해당 섹션 파일을 수정.
- [ ] **추정 금지** — 공식 일정이 없는 `next_patch_at` 은 `null` · `next_patch_note` 를 그대로 둔다(추정 날짜 금지).
- [ ] **바뀐 것이 없어도** 확인한 사실을 날짜로 남긴다 — "재확인함, 변경 없음" 이면 아래 §5.4 의 기준일만 오늘 날짜로 올린다.

### 5.4 갱신 파일 체크리스트 (2026-12-29 전 · 수동 갱신)

- [ ] `data/game-data/silver-palace/meta.json` — `checked_at` 을 재확인일(YYYY-MM-DD)로 · 다시 본 섹션의 `sections_checked_at` 갱신 · `sources[].checked_at` 갱신 · `game_version`/`patch_version` 변동 있으면 함께.
- [ ] `data/patch-pipeline.json` → `games.silver-palace.checked_at` 을 **같은 날짜로**(PM2 불일치 방지) · `version`·`source_url` 변동 시 함께 · `next_patch_at` 은 공식 확인 시에만.
- [ ] 섹션 원본(바뀐 것만) — `characters.json` · `attributes.json` · `bosses.json` · `missions.json` · `facts.json` 의 `checked_at` 은 각 파일이 마지막으로 확인된 날짜로 둔다(파일마다의 `checked_at` 은 그대로 두고, 본 것만 올린다).
- [ ] `data/apps.json` → `apps.silver-palace.updated` (현재 2026-12-16) — 허브 기준일과 맞출지 여부는 134-A 의 알려진 차이를 참고해 판단(APP1 대조 대상 아님).
- [ ] `site/extra/silver-palace/index.html` 의 표시 문구("KR · 2026-12-16 기준" · "공식 1.0 자료 확인 2026-12-16")는 허브 담당 파일 — 이번 178-A 범위 밖이므로, 올린 날짜와 어긋나면 별도 작업으로 정리한다.

### 5.5 갱신 후 검증 절차

```bash
# 1) 기준선 스캔 (읽기 전용 · 갱신 전 D-2 확인)
python3 scripts/auto_refresh_stale_hubs.py --dry-run --json --as-of "2026-12-27 22:30"
#    → hubs[silver-palace].state == "due_soon" · age 12 · remaining 2 · SH6/SH7

# 2) 수동 갱신 뒤 — 같은 명령을 오늘 날짜로 재실행
python3 scripts/auto_refresh_stale_hubs.py --dry-run --json --as-of "2026-12-27 22:30"
#    → hubs[silver-palace].state == "fresh" · age_days 0 · remaining_days 14 · due false
#    → trigger.refresh_needed == false · manual_hubs == [] · findings 에 SH6 · SH7 없음

# 3) 레지스트리·허브·패치 점검
python3 scripts/patch_pipeline_check.py --as-of "2026-12-27 22:30" --json
#    → errors 0 · silver-palace checked_at == hub_checked_at · stale false · PM6 info(일정 미공개) 유지

# 4) 빌드·검증
python3 scripts/build.py --clean && python3 scripts/check_build.py
python3 tests/run_js_tests.py
python3 scripts/check_s5_videogame_genre.py --json   # 178-A 동반 재확인
```

**갱신 후 기대값 (fresh 전환 · 임시 사본 시뮬레이션 실측):** `meta.json checked_at` 과 `patch-pipeline.json silver-palace.checked_at` 을 같은 날짜(2026-12-27)로 임시 사본에서 바꿔 `--dry-run --json --as-of "2026-12-27 22:30"` 을 돌린 결과:

```text
silver-palace: checked_at 2026-12-27 · age_days 0 · remaining_days 14 · state fresh · due false · stale false
trigger: {"refresh_needed": false, "hubs": [], "syncable_hubs": [], "manual_hubs": [], "force": false}
findings: SH6 없음 · SH7 없음 (남는 것: SH8 not_present ×2 — 기존 상태)
```

→ **`state == "fresh"` (due false) 전환이 확인되면 그것이 이 체크리스트의 완료 증거다.**

### 5.6 롤백 · 주의

- 잘못 갱신했다면 수정한 `data/**` 파일만 `git checkout -- <파일>` 로 되돌리고 §5.5 1) 로 `due_soon`(또는 `stale`) 상태를 다시 확인한다. `dist/**` 는 커밋하지 않는다.
- `--apply` 는 자동 동기화 스크립트가 있는 LoL·TFT 가 due 일 때만 의미가 있다. 실버 팰리스는 `manual_hubs` 라 `--apply` 로도 갱신되지 않는다(SH7).
- `auto_refresh_stale_hubs.py` 는 PR #318 이 머지되기 전까지 `source` 에 없다 — 머지 전에는 `patch_pipeline_check.py` 의 `checked_age_days`(현재 12) · `stale_after_days`(14) · PM4(warn: 경과 > 14) 로 같은 경계를 확인한다.

---

## 6. 검증 결과 (기준 `d6fb7c82` · 2026-12-27 KST)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 (HTML 162쪽) |
| `python3 scripts/check_build.py` | rc 0 — 콘텐츠 페이지 123개 · HTML 162개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | rc 0 — 모든 스크립트 동작 확인 |
| `python3 scripts/check_s5_videogame_genre.py` | rc 0 — VideoGame 102(top 21 · nested 81) · genre 있음 0 · 누락 102 · warn (기본 모드) |
| `python3 scripts/check_s5_videogame_genre.py --strict --json` | **rc 1** (현재 source 의 S5 누락을 정직하게 기록) · JSON 결정적(2회 실행 동일) |
| `python3 -m pytest tests/178a/ -q` | **16 passed** — 스캔·CLI·매핑안 9건(합성 fixture) + 실제 dist 실측 2건 + 문서 정합성 5건 |
| 패치 사본 적용 시 | VideoGame 102 · genre 있음 102 · 누락 0 · `--strict` rc 0 · 174-A 감사 warn 0 |
| `dist/**` | 빌드 뒤 HEAD 로 복원 · 작업 트리에 `dist` 변경 없음 |

---

## 7. 변경 파일

| 파일 | 내용 |
|---|---|
| `scripts/check_s5_videogame_genre.py` | 신규 — S5 VideoGame genre 전수 점검기 · `--json` · `--strict` · 공식 출처 매핑안(`GENRE_PROPOSALS`) |
| `docs/178a-s5-genre-and-freshness.md` | 신규 — 이 문서 (실측 102개 목록 · 매핑안 · build.py diff 패치안 · 실버 팰리스 D-2 체크리스트) |
| `tests/178a/test_178a_s5_genre_and_freshness.py` | 신규 — 점검기 동작(합성 fixture · `--strict` 종료 코드 · JSON 결정성 · 매핑안 정합성) · 실제 dist 실측 · 문서 섹션 검증 |

---

## 8. 부록 — VideoGame JSON-LD 전체 102개 노드 목록 (실측)

### 8.1 top-level `@graph[0]` VideoGame — 21개 (174-A S5 가 세는 범위)

| # | 게임 | 언어 | 파일 | json_path | name | url | genre |
|---:|---|---|---|---|---|---|---|
| 1 | `ananta` | en | `en/ananta/characters/index.html` | `@graph[0]` | ANANTA | https://goldmir-95.github.io/en/ananta/characters/ | 없음 |
| 2 | `ananta` | en | `en/ananta/index.html` | `@graph[0]` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 3 | `ananta` | en | `en/ananta/map/index.html` | `@graph[0]` | ANANTA | https://goldmir-95.github.io/en/ananta/map/ | 없음 |
| 4 | `ananta` | en | `en/ananta/tools/calculator/index.html` | `@graph[0]` | ANANTA | https://goldmir-95.github.io/en/ananta/tools/calculator/ | 없음 |
| 5 | `dednet` | en | `en/dednet/index.html` | `@graph[0]` | PUBG: DED.NET | https://goldmir-95.github.io/en/dednet/ | 없음 |
| 6 | `gta-6` | en | `en/gta-6/index.html` | `@graph[0]` | Grand Theft Auto VI | https://goldmir-95.github.io/en/gta-6/ | 없음 |
| 7 | `palworld-mobile` | en | `en/palworld-mobile/index.html` | `@graph[0]` | Palworld Mobile | https://goldmir-95.github.io/en/palworld-mobile/ | 없음 |
| 8 | `ananta` | ko | `ko/ananta/characters/index.html` | `@graph[0]` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/characters/ | 없음 |
| 9 | `ananta` | ko | `ko/ananta/index.html` | `@graph[0]` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 10 | `ananta` | ko | `ko/ananta/map/index.html` | `@graph[0]` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/map/ | 없음 |
| 11 | `ananta` | ko | `ko/ananta/tools/calculator/index.html` | `@graph[0]` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/tools/calculator/ | 없음 |
| 12 | `dednet` | ko | `ko/dednet/index.html` | `@graph[0]` | PUBG: DED.NET | https://goldmir-95.github.io/ko/dednet/ | 없음 |
| 13 | `gta-6` | ko | `ko/gta-6/index.html` | `@graph[0]` | GTA 6 | https://goldmir-95.github.io/ko/gta-6/ | 없음 |
| 14 | `palworld-mobile` | ko | `ko/palworld-mobile/index.html` | `@graph[0]` | 팰월드 모바일 | https://goldmir-95.github.io/ko/palworld-mobile/ | 없음 |
| 15 | `ananta` | zh-Hant | `zh-hant/ananta/characters/index.html` | `@graph[0]` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/characters/ | 없음 |
| 16 | `ananta` | zh-Hant | `zh-hant/ananta/index.html` | `@graph[0]` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 17 | `ananta` | zh-Hant | `zh-hant/ananta/map/index.html` | `@graph[0]` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/map/ | 없음 |
| 18 | `ananta` | zh-Hant | `zh-hant/ananta/tools/calculator/index.html` | `@graph[0]` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/tools/calculator/ | 없음 |
| 19 | `dednet` | zh-Hant | `zh-hant/dednet/index.html` | `@graph[0]` | PUBG: DED.NET | https://goldmir-95.github.io/zh-hant/dednet/ | 없음 |
| 20 | `gta-6` | zh-Hant | `zh-hant/gta-6/index.html` | `@graph[0]` | 俠盜獵車手 VI | https://goldmir-95.github.io/zh-hant/gta-6/ | 없음 |
| 21 | `palworld-mobile` | zh-Hant | `zh-hant/palworld-mobile/index.html` | `@graph[0]` | 幻獸帕魯 Mobile | https://goldmir-95.github.io/zh-hant/palworld-mobile/ | 없음 |

### 8.2 nested `@graph[0].about` VideoGame — 81개 (Article.about · 174-A S5 미집계)

| # | 게임 | 언어 | 파일 | json_path | name | url | genre |
|---:|---|---|---|---|---|---|---|
| 1 | `ananta` | en | `en/guides/ananta-beginner-guide/index.html` | `@graph[0].about` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 2 | `ananta` | en | `en/guides/ananta-characters-explained/index.html` | `@graph[0].about` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 3 | `ananta` | en | `en/guides/ananta-combat-damage-basics/index.html` | `@graph[0].about` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 4 | `ananta` | en | `en/guides/ananta-nova-city-map-guide/index.html` | `@graph[0].about` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 5 | `ananta` | en | `en/guides/ananta-preregistration-guide/index.html` | `@graph[0].about` | ANANTA | https://goldmir-95.github.io/en/ananta/ | 없음 |
| 6 | `genshin` | en | `en/guides/genshin-starrail-wuwa-stamina-routine-guide/index.html` | `@graph[0].about` | Genshin Impact | https://goldmir-95.github.io/genshin/ | 없음 |
| 7 | `gta-6` | en | `en/guides/gta-6-release-map-characters-guide/index.html` | `@graph[0].about` | Grand Theft Auto VI | https://goldmir-95.github.io/en/gta-6/ | 없음 |
| 8 | `lol` | en | `en/guides/lol-aram-mayhem-augment-guide/index.html` | `@graph[0].about` | League of Legends | https://goldmir-95.github.io/lol/ | 없음 |
| 9 | `maplestory` | en | `en/guides/maplestory-weekly-boss-crystal-guide/index.html` | `@graph[0].about` | MapleStory | https://goldmir-95.github.io/maplestory/ | 없음 |
| 10 | `silver-palace` | en | `en/guides/silver-palace-beginner-progression-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 11 | `silver-palace` | en | `en/guides/silver-palace-boss-combat-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 12 | `silver-palace` | en | `en/guides/silver-palace-boss-gate-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 13 | `silver-palace` | en | `en/guides/silver-palace-characters-free/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 14 | `silver-palace` | en | `en/guides/silver-palace-combat-reactions-team-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 15 | `silver-palace` | en | `en/guides/silver-palace-daily-vitality-farming-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 16 | `silver-palace` | en | `en/guides/silver-palace-district-exploration-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 17 | `silver-palace` | en | `en/guides/silver-palace-endgame-hotel-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 18 | `silver-palace` | en | `en/guides/silver-palace-equipment-build-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 19 | `silver-palace` | en | `en/guides/silver-palace-gacha-pity-system-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 20 | `silver-palace` | en | `en/guides/silver-palace-launch-platform-checklist/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 21 | `silver-palace` | en | `en/guides/silver-palace-party-synergy-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 22 | `silver-palace` | en | `en/guides/silver-palace-reroll-banner-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 23 | `silver-palace` | en | `en/guides/silver-palace-reroll-tier-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 24 | `silver-palace` | en | `en/guides/silver-palace-team-attributes-stamina/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 25 | `silver-palace` | en | `en/guides/silver-palace-thinking-experiment-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 26 | `silver-palace` | en | `en/guides/silver-palace-weapons-implements-guide/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 27 | `silver-palace` | en | `en/guides/silver-palace-world-detective-combat/index.html` | `@graph[0].about` | Silver Palace | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 28 | `ananta` | ko | `ko/guides/ananta-beginner-guide/index.html` | `@graph[0].about` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 29 | `ananta` | ko | `ko/guides/ananta-characters-explained/index.html` | `@graph[0].about` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 30 | `ananta` | ko | `ko/guides/ananta-combat-damage-basics/index.html` | `@graph[0].about` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 31 | `ananta` | ko | `ko/guides/ananta-nova-city-map-guide/index.html` | `@graph[0].about` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 32 | `ananta` | ko | `ko/guides/ananta-preregistration-guide/index.html` | `@graph[0].about` | 무한대(ANANTA) | https://goldmir-95.github.io/ko/ananta/ | 없음 |
| 33 | `genshin` | ko | `ko/guides/genshin-starrail-wuwa-stamina-routine-guide/index.html` | `@graph[0].about` | 원신 | https://goldmir-95.github.io/genshin/ | 없음 |
| 34 | `gta-6` | ko | `ko/guides/gta-6-release-map-characters-guide/index.html` | `@graph[0].about` | GTA 6 | https://goldmir-95.github.io/ko/gta-6/ | 없음 |
| 35 | `lol` | ko | `ko/guides/lol-aram-mayhem-augment-guide/index.html` | `@graph[0].about` | 리그 오브 레전드 | https://goldmir-95.github.io/lol/ | 없음 |
| 36 | `maplestory` | ko | `ko/guides/maplestory-weekly-boss-crystal-guide/index.html` | `@graph[0].about` | 메이플스토리 | https://goldmir-95.github.io/maplestory/ | 없음 |
| 37 | `silver-palace` | ko | `ko/guides/silver-palace-beginner-progression-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 38 | `silver-palace` | ko | `ko/guides/silver-palace-boss-combat-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 39 | `silver-palace` | ko | `ko/guides/silver-palace-boss-gate-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 40 | `silver-palace` | ko | `ko/guides/silver-palace-characters-free/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 41 | `silver-palace` | ko | `ko/guides/silver-palace-combat-reactions-team-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 42 | `silver-palace` | ko | `ko/guides/silver-palace-daily-vitality-farming-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 43 | `silver-palace` | ko | `ko/guides/silver-palace-district-exploration-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 44 | `silver-palace` | ko | `ko/guides/silver-palace-endgame-hotel-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 45 | `silver-palace` | ko | `ko/guides/silver-palace-equipment-build-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 46 | `silver-palace` | ko | `ko/guides/silver-palace-gacha-pity-system-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 47 | `silver-palace` | ko | `ko/guides/silver-palace-launch-platform-checklist/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 48 | `silver-palace` | ko | `ko/guides/silver-palace-party-synergy-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 49 | `silver-palace` | ko | `ko/guides/silver-palace-reroll-banner-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 50 | `silver-palace` | ko | `ko/guides/silver-palace-reroll-tier-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 51 | `silver-palace` | ko | `ko/guides/silver-palace-team-attributes-stamina/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 52 | `silver-palace` | ko | `ko/guides/silver-palace-thinking-experiment-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 53 | `silver-palace` | ko | `ko/guides/silver-palace-weapons-implements-guide/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 54 | `silver-palace` | ko | `ko/guides/silver-palace-world-detective-combat/index.html` | `@graph[0].about` | 실버 팰리스 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 55 | `ananta` | zh-Hant | `zh-hant/guides/ananta-beginner-guide/index.html` | `@graph[0].about` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 56 | `ananta` | zh-Hant | `zh-hant/guides/ananta-characters-explained/index.html` | `@graph[0].about` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 57 | `ananta` | zh-Hant | `zh-hant/guides/ananta-combat-damage-basics/index.html` | `@graph[0].about` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 58 | `ananta` | zh-Hant | `zh-hant/guides/ananta-nova-city-map-guide/index.html` | `@graph[0].about` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 59 | `ananta` | zh-Hant | `zh-hant/guides/ananta-preregistration-guide/index.html` | `@graph[0].about` | 無限大 | https://goldmir-95.github.io/zh-hant/ananta/ | 없음 |
| 60 | `genshin` | zh-Hant | `zh-hant/guides/genshin-starrail-wuwa-stamina-routine-guide/index.html` | `@graph[0].about` | 原神 | https://goldmir-95.github.io/genshin/ | 없음 |
| 61 | `gta-6` | zh-Hant | `zh-hant/guides/gta-6-release-map-characters-guide/index.html` | `@graph[0].about` | 俠盜獵車手 VI | https://goldmir-95.github.io/zh-hant/gta-6/ | 없음 |
| 62 | `lol` | zh-Hant | `zh-hant/guides/lol-aram-mayhem-augment-guide/index.html` | `@graph[0].about` | 英雄聯盟 | https://goldmir-95.github.io/lol/ | 없음 |
| 63 | `maplestory` | zh-Hant | `zh-hant/guides/maplestory-weekly-boss-crystal-guide/index.html` | `@graph[0].about` | 新楓之谷 | https://goldmir-95.github.io/maplestory/ | 없음 |
| 64 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-beginner-progression-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 65 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-boss-combat-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 66 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-boss-gate-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 67 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-characters-free/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 68 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-combat-reactions-team-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 69 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-daily-vitality-farming-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 70 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-district-exploration-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 71 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-endgame-hotel-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 72 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-equipment-build-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 73 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-gacha-pity-system-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 74 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-launch-platform-checklist/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 75 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-party-synergy-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 76 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-reroll-banner-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 77 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-reroll-tier-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 78 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-team-attributes-stamina/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 79 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-thinking-experiment-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 80 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-weapons-implements-guide/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |
| 81 | `silver-palace` | zh-Hant | `zh-hant/guides/silver-palace-world-detective-combat/index.html` | `@graph[0].about` | 白銀之城 | https://goldmir-95.github.io/silver-palace/ | 없음 |


---

## 9. 출처 (2026-12-27 확인)

- `scripts/check_s5_videogame_genre.py --json` 실측 (기준 `d6fb7c82` · `dist` 빌드 산출물)
- 174-A `scripts/audit_seo_schema_rich.py --strict --json` (PR #318) — S5 warn 1건 = top-level 21개 노드
- 174-A `scripts/auto_refresh_stale_hubs.py --dry-run --json --as-of "2026-12-27 22:30"` (PR #318) — 실버 팰리스 `due_soon` · age 12 · remaining 2 · SH6 · SH7
- `scripts/patch_pipeline_check.py --as-of "2026-12-27 22:30" --json` — silver-palace `checked_age_days 12` · `stale_after_days 14` · `stale false` · errors 0 · warnings 0
- `docs/134a-core-hubs-schema-and-link-audit.md` — 실버 팰리스 날짜 4갈래(meta 12-15 · 앱스 12-16 · puzzle-guides 12-26) 알려진 차이
- 공식 출처 URL 은 §3 표와 `scripts/check_s5_videogame_genre.py` `GENRE_PROPOSALS` 의 `sources` 참조
