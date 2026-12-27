# 178-B VideoGame JSON-LD genre + 실버 팰리스 신선도

178-A(PR #324) 실측: VideoGame JSON-LD 노드 102개 전부 `genre` 누락
(top 21: ananta·gta-6·dednet·palworld-mobile / nested 81:
silver-palace·ananta·gta-6·genshin·lol·maplestory).

## genre 매핑 (slug 8종, ko/en/zh-Hant)

`scripts/build.py`의 `VIDEO_GAME_GENRES` + `video_game_genre()`를
`game_jsonld`(top)와 `guide_jsonld`의 `about`(nested, registry·EXTRA_APPS
양쪽)에 적용했습니다. 매핑에 없는 slug는 추측하지 않고 `genre`를 생략합니다.

| slug | 근거 |
|---|---|
| ananta | 178-A 공식 매핑안 (어반 오픈 월드 RPG / Urban open world RPG / 都市題材開放世界 RPG) |
| gta-6 | 178-A 공식 매핑안 (액션 어드벤처 / Action Adventure / 動作與冒險) |
| dednet | `data/games/dednet/game_meta.json` genres 라벨에서 플랫폼 표기 '콘솔 우선' 제외 |
| palworld-mobile | `data/games/palworld-mobile/game_meta.json` genres 라벨에서 '모바일' 제외 |
| silver-palace | 공식 스토어 설명 "open-world detective action RPG" |
| genshin | 공식 스토어 오픈월드 + 액션 RPG 표기 |
| lol | Riot 공식 "multiplayer online battle arena (MOBA)" |
| maplestory | 2D 횡스크롤 MMORPG |

## 실버 팰리스 신선도

자료 확인분 기준 2026-12-15(14일 경계 2026-12-29), 허브 표시는
`KR · 2026-12-16 기준`·`공식 1.0 자료 확인 2026-12-16`으로
`data/apps.json`의 `silver-palace.updated`(2026-12-16)와 일치합니다.
2026-12-27 현재 12일째로 경계 전이라 날짜를 속여 올리지 않았고,
표시 일관성을 `tests/178b/`로 고정했습니다. 2026-12-29 이후에는
출처 재확인 후 실제 확인일로 갱신해야 합니다.
