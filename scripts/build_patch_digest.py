#!/usr/bin/env python3
"""164-A 패치 요약 SSOT — 3대 주력 게임(LoL · TFT · 실버 팰리스) 최신 패치 3줄 요약 + ▲/▼ 변경 하이라이트.

    python3 scripts/build_patch_digest.py            # 계산 요약 출력 (파일 쓰기 없음)
    python3 scripts/build_patch_digest.py --write    # data/generated/patch-digest.json 저장
    python3 scripts/build_patch_digest.py --check    # 저장본 == 재계산 결과인지 확인
    python3 scripts/build_patch_digest.py --json     # 요약을 JSON 한 줄로 출력

입력 (읽기 전용 · 저장소 검증 데이터)
  · data/patch-pipeline.json                       패치 버전 · 기준일 · 다음 패치 · 공식 출처 URL
  · data/lol/solo-snapshot.json                    LoL Data Dragon 16.24.1 / 패치 16.24 · 173챔피언
  · data/lol/synergy-counter-meta.json             LoL 증바람 26.24 · 24챔피언 · 증강 83종 기준
  · data/lol/daily-honey-champs.json               LoL 증바람 오늘의 꿀챔(기준일)
  · data/guides/lol-aram-mayhem-augment-guide.json 26.24 공식 패치 노트가 바꾼 증강 9종(한국어 공식 명칭)
  · data/tft/meta.json                             TFT 19.2 · opgg.patch_label 19.2b · 덱 11 · 특성 21
  · data/tft/sources/ddragon_16.24.1.json          TFT 챔피언·특성·아이템 한국어 명칭 대조(엔티티 id)
  · data/generated/meta-deltas.json                TFT 덱 변동(▲/▼) · LoL baseline_required
  · data/game-data/silver-palace/{meta,facts,characters}.json  실버 팰리스 1.0 · 기준일 2026-12-15
  · (선택) data/game-data/silver-palace/account-optimizer.json  PR #300(163-A) — 있으면 요약 수치에만 반영

출력
  data/generated/patch-digest.json
    games.<slug>
      · patch · ddragon_version · checked_at · next_patch_at · source_url
      · summary_lines[3]   게임별 3줄 요약
      · changes[]          { id, category, scope, direction("buff"|"nerf"|"adjust"), entity_ids[],
                             title, detail, status("verified"|"unverified"), source_url, patch_label, verified_at }
      · direction_counts   { buff, nerf, adjust }

정직 규칙 (추측·날조 금지)
  · 수치는 공식 패치 노트(Riot LoL 26.24 · TFT 19.2(19.2b 포함) · 실버 팰리스 2026-12-24 수정사항 공지)에서
    2026-12-27 KST 에 대조한 값만 적는다. 저장소 데이터와 어긋나면 생성하지 않고 오류로 멈춘다.
  · 확인하지 못한 항목은 지어내지 않고 games.<slug>.unverified[] 에 사유를 남긴다.
  · patches: LoL 은 Data Dragon 표기 16.24(Data Dragon 16.24.1) 와 Riot 패치 번호 26.24 를 함께 적는다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "generated" / "patch-digest.json"
SCHEMA_VERSION = "1.0"
KIND = "nexa-patch-digest"
GENERATED_BY = "scripts/build_patch_digest.py"
VERIFIED_AT = "2026-12-27"  # 공식 패치 노트 · 저장소 데이터 대조일 (KST)

PATCH_PIPELINE = ROOT / "data" / "patch-pipeline.json"
LOL_SOLO = ROOT / "data" / "lol" / "solo-snapshot.json"
LOL_SYNERGY = ROOT / "data" / "lol" / "synergy-counter-meta.json"
LOL_HONEY = ROOT / "data" / "lol" / "daily-honey-champs.json"
LOL_AUG_GUIDE = ROOT / "data" / "guides" / "lol-aram-mayhem-augment-guide.json"
TFT_META = ROOT / "data" / "tft" / "meta.json"
TFT_DDRAGON = ROOT / "data" / "tft" / "sources" / "ddragon_16.24.1.json"
META_DELTAS = ROOT / "data" / "generated" / "meta-deltas.json"
SP_META = ROOT / "data" / "game-data" / "silver-palace" / "meta.json"
SP_FACTS = ROOT / "data" / "game-data" / "silver-palace" / "facts.json"
SP_CHARS = ROOT / "data" / "game-data" / "silver-palace" / "characters.json"
# 참고: PR #300(163-A)의 data/game-data/silver-palace/account-optimizer.json 은 이 생성기의 입력이 아니다
#       (존재 여부가 digest 내용을 바꾸지 않도록 여기서 읽지 않는다 — 병합 후에도 --check 가 그대로 OK).

# 공식 패치 노트 URL (저장소 sources 와 동일 URL 이어야 한다 — _validate_sources 가 대조)
LOL_NOTES_KO = "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/"
LOL_NOTES_EN = "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/"
TFT_NOTES = "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/"
SP_NOTICE_20261224 = "https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390"

DIRECTIONS = ("buff", "nerf", "adjust")
ARROWS = {"buff": "▲", "nerf": "▼", "adjust": "◆"}

# --------------------------------------------------------------------------- #
# LoL 26.24 (Data Dragon 16.24.1) — 공식 패치 노트 대조분 (2026-12-27 KST)
#   · 소환사의 협곡 챔피언 17명 · 아이템 1종 · LoL 클래식 한정 우르곳
# --------------------------------------------------------------------------- #
LOL_CHAMPION_CHANGES: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("akshan", "buff", ("Akshan",), "아크샨 — E 피해량·적중 시 효과 상향, R 적중 시 효과 추가",
     "E 피해량 8/16/24/32/40 → 12/21/30/39/48 (+공격력 25% × 추가 공격 속도 100%당 0.3), 적중 시 및 공격 시 효과 25% → 30%. "
     "R: 탄환이 적중 시 및 공격 시 효과를 30%로 적용하는 신규 효과 추가(탄환 5/6/7발)."),
    ("briar", "nerf", ("Briar",), "브라이어 — Q·E 피해량 계수 하향",
     "Q 추가 공격력 계수 80% → 60%. E 지형 충돌 피해 140/215/290/365/440 → 120/185/250/315/380 (추가 공격력 계수 240% → 200%), "
     "E 최대 피해 220/330/440/550/660 → 200/300/400/500/600 (추가 공격력 계수 340% → 300%)."),
    ("darius", "nerf", ("Darius",), "다리우스 — 패시브 과다출혈 공격력 계수 하향",
     "패시브: 중첩당 출혈 피해 13~30 (+추가 공격력 30%) → 13~30 (+추가 공격력 25%), "
     "최대 출혈 피해 65~150 (+추가 공격력 150%) → 65~150 (+추가 공격력 125%)."),
    ("ekko", "nerf", ("Ekko",), "에코 — 마나 성장·체력 재생 하향",
     "기본 스탯: 마나 성장 70 → 60/레벨, 5초당 체력 재생 9 (+0.9/레벨) → 8 (+0.9/레벨)."),
    ("ivern", "adjust", ("Ivern",), "아이번 — AP 계수 상향·기본 수치 조정",
     "Q 주문력 계수 70% → 80%. W 적중 시 피해 20/27.5/35/42.5/50 (+20% 주문력) → 20/30/40/50/60 (+30% 주문력). "
     "E 보호막 75/115/155/195/235 (+50% 주문력) → 75/110/145/180/215 (+60% 주문력)."),
    ("kaisa", "nerf", ("Kaisa",), "카이사 — Q 피해량·주문력 계수 하향",
     "Q 피해 40/55/70/85/100 (+추가 공격력 55%) (+주문력 20%) → 35/50/65/80/95 (+추가 공격력 55%) (+주문력 15%). "
     "비진화 최대 단일 대상 90/123.75/157.5/191.25/225 → 78.75/112.5/146.25/180/213.75, "
     "진화 최대 단일 대상 150/206.25/262.5/318.75/375 (+주문력 75%) → 131.25/187.5/243.75/300/356.25 (+주문력 56.25%)."),
    ("kennen", "buff", ("Kennen",), "케넨 — E 공격 속도·R 피해량 상향",
     "E: 공격 속도 지속 4초 → 5초, 공격 속도 증가 50/60/70/80/90% → 50/65/80/95/110%. "
     "R: 타격당 피해 40/80/120 → 50/85/120, 최대 피해 300/600/900 → 375/637.5/900."),
    ("leona", "nerf", ("Leona",), "레오나 — 기본 방어력 하향",
     "기본 방어력 43 → 38."),
    ("neeko", "buff", ("Neeko",), "니코 — 공격 속도 계수·W·E 상향",
     "기본 공격 속도 계수 0.67 → 0.7. W: 적중 시 피해에 추가 공격력 30% 계수 추가. "
     "E: 최소 속박 시간 0.7/0.9/1.1/1.3/1.5초 → 0.9/1.1/1.3/1.5/1.7초."),
    ("nocturne", "buff", ("Nocturne",), "녹턴 — 성장 공격력·방어력·마법 저항 상향",
     "기본 스탯: 공격력 성장 2.6 → 3, 방어력 성장 4.2 → 4.6, 마법 저항 성장 1.55 → 2.05."),
    ("rumble", "buff", ("Rumble",), "럼블 — R 주문력 계수 상향",
     "R: 0.25초당 피해 30/50/70 (+주문력 10%) → 30/50/70 (+주문력 12%), "
     "최대 피해 600/1000/1400 (+주문력 200%) → 600/1000/1400 (+주문력 240%)."),
    ("ryze", "buff", ("Ryze",), "라이즈 — Q·E 주문력 계수 상향",
     "Q 주문력 계수 55% → 60%. E 주문력 계수 50% → 60%."),
    ("shaco", "nerf", ("Shaco",), "샤코 — AP 샤코 피해량 하향, AD 계수 보상",
     "패시브(백스탭) 두 자루 독 추가 피해 15~50 (+주문력 10%) → 15~30 (+주문력 10% +추가 공격력 10%). "
     "W: 다중 대상 주문력 계수 12% → 10%, 단일 대상 18% → 15%."),
    ("vayne", "buff", ("Vayne",), "베인 — Q 추가 피해 상향",
     "Q 추가 피해 75/85/95/105/115% 공격력 (+주문력 50%) → 85/95/105/115/125% 공격력 (+주문력 50%)."),
    ("wukong", "nerf", ("MonkeyKing",), "오공 — W 분신 피해·R 재사용 대기시간 하향",
     "W 분신 피해 40/45/50/55/60% → 35/40/45/50/55%. R 재사용 대기시간 130/110/90초 → 130/120/110초."),
    ("xayah", "nerf", ("Xayah",), "자야 — 공격력 성장 하향",
     "기본 스탯: 공격력 성장 3.5 → 3/레벨."),
    ("ziggs", "buff", ("Ziggs",), "직스 — 기본 마나·W 피해량 상향",
     "기본 스탯: 마나 480 (+23.5/레벨) → 420 (+40/레벨). W 기본 피해 70/105/140/175/210 → 70/115/160/205/250."),
)

LOL_ITEM_CHANGES: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("iceborn-gauntlet", "buff", ("iceborn-gauntlet",), "서리불꽃 건틀릿 — 스킬 가속 상향",
     "아이템 서리불꽃 건틀릿: 스킬 가속 15 → 20."),
)

LOL_CLASSIC_CHANGES: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("classic-urgot", "adjust", ("Urgot",), "우르곳 — LoL 클래식 한정 조정",
     "LoL 클래식 모드 한정: 기본 공격 투사체 속도 1300 → 1600, W 보호막 80/130/180/230/280 → 60/100/140/180/220 (+최대 마나 8%), "
     "R 재사용 대기시간 120 → 120/100/80초·마나 소모 120 → 100."),
)

# 26.24 공식 패치 노트 '아수라장' — 조정된 증강 9종.
#   한국어 공식 명칭은 저장소 가이드(data/guides/lol-aram-mayhem-augment-guide.json #patch-26-24-changes 표)에서 읽고,
#   여기에는 공식 노트의 효과·방향만 순서대로 같은 순서로 둔다(아래 _validate_augment_guide 가 이름 순서를 대조).
LOL_ARAM_AUGMENT_CHANGES: tuple[tuple[str, str, str], ...] = (
    ("buff", "아티스트 보호 — 최대 사거리 적중 시 추가 피해 상향",
     "최대 사거리 적중 시 추가 피해: 추가 공격력 15% + 주문력 20% → 추가 공격력 22% + 주문력 20%. (공식 노트 영문 표기 Hands Off The Talent)"),
    ("adjust", "트럼펫 폭발 — 피해량 구간 조정",
     "피해 120~140 (+추가 공격력 70%) (+주문력 50%) ~ 200~600 (+추가 공격력 115%) (+주문력 80%) → "
     "90~160 (+추가 공격력 80%) (+주문력 60%) ~ 200~700 (+추가 공격력 125%) (+주문력 90%). (영문 표기 Brass Blast)"),
    ("buff", "갈라진 하늘 업그레이드 — 잃은 체력 회복 상향",
     "잃은 체력 회복 9% → 15%. (영문 표기 Upgrade Sundered Sky)"),
    ("nerf", "궁극의 히드라 — 활성·패시브 피해량 하향",
     "활성: 주 대상 6% → 4% 최대 체력, 다른 적 10% → 7% 최대 체력. 패시브: 80% 공격력 + 2% 최대 체력 → 60% 공격력 + 2% 최대 체력. (영문 표기 Ultra Hydra)"),
    ("adjust", "전부 다 무너뜨려 — 발동 피해 구조 변경",
     "발동 피해 17% 잃은 체력 → (75~275) + 10% 잃은 체력. (영문 표기 Take 'em Down Down Down)"),
    ("nerf", "거인의 결의 — Juggernautmaxxing 레벨당 중첩 조정",
     "Juggernautmaxxing 레벨당 중첩 7 → 8. 공식 노트 설명은 '이전 상향을 소폭 되돌리는 하향'. (영문 표기 Titan's Resolve)"),
    ("adjust", "묵직한 한 방 — 공격력 보너스 구조 변경",
     "공격력 보너스 25% 추가 공격력 → 10% 추가 공격력 + 40. (영문 표기 Big Shot)"),
    ("buff", "원 히트 원더 — 스킬 가속 전환 범위 확대",
     "신규 효과: 스킬 가속에 더해 해당 슬롯의 스킬 가속도 전환. (영문 표기 One-Hit Wonder)"),
    ("adjust", "방출 역장 — 효과 리워크",
     "소환사 주문 '방출 역장' 획득. 사용 시 10초 동안 영역을 만들어 영역 안에서 이동 속도 40%, 스킬 가속 150을 얻고 "
     "적에게 입힌 피해의 30%를 미사일로 발사(재사용 대기시간 60초). (영문 표기 Surge Field)"),
)

# 가이드 표의 한국어 공식 명칭 순서 — 위 LOL_ARAM_AUGMENT_CHANGES 와 1:1 대조용
LOL_ARAM_AUGMENT_KO_ORDER = (
    "아티스트 보호", "트럼펫 폭발", "갈라진 하늘 업그레이드", "궁극의 히드라", "전부 다 무너뜨려",
    "거인의 결의", "묵직한 한 방", "원 히트 원더", "방출 역장",
)
# 가이드 note 가 밝힌 "허브 83종에 없는 5종"
LOL_ARAM_AUGMENTS_ABSENT_FROM_HUB = (
    "아티스트 보호", "트럼펫 폭발", "갈라진 하늘 업그레이드", "원 히트 원더", "방출 역장",
)

# --------------------------------------------------------------------------- #
# TFT 19.2 (19.2b 미드패치 포함) — 공식 패치 노트 대조분 (2026-12-27 KST)
#   entity_ids: 챔피언·특성·아이템은 data/tft/sources/ddragon_16.24.1.json 의 한국어 명칭과 대조
# --------------------------------------------------------------------------- #
# (key, category, direction, entity_ids, title, detail, patch_label)
TFT_CHANGES: tuple[tuple[str, str, str, tuple[str, ...], str, str, str], ...] = (
    # 19.2b 미드패치 (2026-12-18)
    ("annie-19-2b", "champion", "nerf", ("애니",), "애니 — 19.2b 미드패치 보호막 하향",
     "보호막 325/375/525 (+주문력) → 300/350/475 (+주문력). 12월 18일 19.2b 미드패치.", "19.2b"),
    ("jax-19-2b", "champion", "nerf", ("잭스",), "잭스 — 19.2b 미드패치 강화 공격 피해 하향",
     "강화 공격 피해 200/300/480 (+주문력) → 190/285/450 (+주문력). 12월 18일 19.2b 미드패치.", "19.2b"),
    # 특성
    ("trait-arcanist", "trait", "buff", ("비전 마법사",), "비전 마법사 — 6세트 주문력 상향",
     "6세트 팀 전체 주문력 30% → 35%, 6세트 비전 마법사 주문력 75% → 80%.", "19.2"),
    ("trait-classical", "trait", "adjust", ("클래식",), "클래식 — 4세트 회복 하향·6세트 피해 증폭 상향",
     "4세트 회복 10% → 8%, 6세트 피해 증폭 35% → 38%.", "19.2"),
    ("trait-heartsteel", "trait", "buff", ("HEARTSTEEL",), "HEARTSTEEL — 7세트 강화 효과 상향",
     "7세트 강화 효과 +120% → +140%.", "19.2"),
    ("trait-hitmaker", "trait", "buff", ("일류 비트",), "일류 비트 — 4세트 '빅 샷' 공격력 상향",
     "4 일류 비트의 빅 샷 공격력 40% → 45%.", "19.2"),
    ("trait-jazz", "trait", "adjust", ("재즈",), "재즈 — 4세트 리워크",
     "4세트 리워크: 재즈 챔피언이 50% 더 받도록 변경, 'Trait Celebration' 추가.", "19.2"),
    ("trait-true-damage", "trait", "buff", ("True Damage",), "True Damage — B사이드 패배 페널티 완화",
     "B사이드 패배 시 페널티 20% → 10%, 패배당 블링 20 → 22. B사이드 프리즈매틱 퀘스트 완료 뒤 승리 시 블링 미차감.", "19.2"),
    # 챔피언 (1~2코스트)
    ("lillia", "champion", "buff", ("릴리아",), "릴리아 — 회복량 상향",
     "회복량 305/375/575/775 (+주문력) → 330/400/600/800 (+주문력).", "19.2"),
    ("neeko", "champion", "buff", ("니코",), "니코 — 스킬 피해량 상향",
     "스킬 피해량 70/105/155/275 (+주문력) → 74/110/165/285 (+주문력).", "19.2"),
    ("varus", "champion", "buff", ("바루스",), "바루스 — 기본 마나 하향(사용 여유)",
     "기본 마나 30/70 → 30/65.", "19.2"),
    ("ziggs", "champion", "nerf", ("직스",), "직스 — 적중 시 피해 하향",
     "적중 시 피해 37/56/84 (+주문력) → 33/50/75 (+주문력).", "19.2"),
    # 챔피언 (2코스트)
    ("ashe", "champion", "nerf", ("애쉬",), "애쉬 — 적중 시 효과 계수 하향",
     "적중 시 효과 계수 60% → 45% (룰루 버그 수정 뒤 과해진 연계 보정).", "19.2"),
    ("camille", "champion", "buff", ("카밀",), "카밀 — 스킬 피해량 상향",
     "스킬 피해량 180/270/450/800 (+공격력) → 195/290/475/825 (+공격력).", "19.2"),
    ("gragas", "champion", "nerf", ("그라가스",), "그라가스 — 회복량 하향",
     "회복량 60/66/74/85 (+주문력) → 55/60/65/75 (+주문력).", "19.2"),
    ("jax", "champion", "nerf", ("잭스",), "잭스 — EDM 레이저 피해량 하향",
     "EDM 레이저 피해 50/75/115 (+주문력) → 42/63/100 (+주문력).", "19.2"),
    ("renata", "champion", "buff", ("레나타 글라스크",), "레나타 글라스크 — 스킬 피해량 상향",
     "스킬 피해량 160/240/580/985 (+주문력) → 175/260/600/1000 (+주문력).", "19.2"),
    ("seraphine", "champion", "nerf", ("세라핀",), "세라핀 — 스킬 피해량 하향",
     "스킬 피해량 550/825/1160 (+주문력) → 520/780/1150 (+주문력).", "19.2"),
    ("tristana", "champion", "buff", ("트리스타나",), "트리스타나 — 스킬 피해량 상향",
     "스킬 피해량 135/205/310/530 (+공격력) → 140/210/315/535 (+공격력).", "19.2"),
    # 챔피언 (3~4코스트)
    ("briar", "champion", "buff", ("브라이어",), "브라이어 — 강화 공격 피해 상향",
     "강화 공격 피해 80/120/190 (+공격력) → 83/125/210 (+공격력).", "19.2"),
    ("ekko", "champion", "buff", ("에코",), "에코 — 패시브 회복 비율 상향",
     "Rewind 패시브 30% → 35%.", "19.2"),
    ("evelynn", "champion", "nerf", ("이블린",), "이블린 — 저항 무시 하향",
     "저항 무시 40% → 35%.", "19.2"),
    ("aurora", "champion", "nerf", ("오로라",), "오로라 — 스킬 최대 도약 거리 제한",
     "스킬 최대 도약 거리 10칸 → 4칸.", "19.2"),
    ("graves", "champion", "nerf", ("그레이브즈",), "그레이브즈 — 적중 시 효과 계수 하향",
     "적중 시 효과 계수 60% → 40% (티티아틱 히드라 연계 억제).", "19.2"),
    ("thresh", "champion", "buff", ("쓰레쉬",), "쓰레쉬 — 첫 회복량 상향",
     "초기 회복량 320/440 (+주문력) → 340/475 (+주문력).", "19.2"),
    # 챔피언 (5코스트+)
    ("akali", "champion", "nerf", ("아칼리",), "아칼리(K/DA) — 취약 디버프 하향",
     "스킬 취약 디버프 10% → 8%.", "19.2"),
    ("aphelios", "champion", "buff", ("아펠리오스",), "아펠리오스 — 기본 공격력 상향",
     "기본 공격력 60 → 65.", "19.2"),
    ("dr-mundo", "champion", "buff", ("문도 박사",), "문도 박사 — 저항·회복 상향",
     "저항력 60 → 65, 즉시 회복 30% → 40%, 회복 계수 체력 10% → 12%·주문력 425/475 → 450/550.", "19.2"),
    ("nunu", "champion", "buff", ("누누와 윌럼프",), "누누와 윌럼프 — 디스코 발동 횟수 하향(상향)",
     "디스코 발동에 필요한 시전 횟수 6 → 5.", "19.2"),
    ("smeech", "champion", "buff", ("스미치",), "스미치 — 휘두르기 피해·보호막 상향",
     "기본 휘두르기 피해 200/300 (+공격력) → 215/330 (+공격력), 보호막 200/300 (+주문력) → 250/325 (+주문력).", "19.2"),
    ("twisted-fate", "champion", "buff", ("트위스티드 페이트",), "트위스티드 페이트 — 주 대상 피해 상향",
     "주 대상 피해 110/165 (+주문력) → 125/190 (+주문력).", "19.2"),
    # 아이템
    ("adaptive-helm", "item", "buff", ("적응형 투구",), "적응형 투구 — 저항 보너스 상향",
     "저항 보너스 30 → 35 (찬란한 80 → 85).", "19.2"),
    ("dragons-claw", "item", "buff", ("용의 발톱",), "용의 발톱 — 최대 체력 비율 상향",
     "최대 체력 비율 6% → 9%.", "19.2"),
    ("nashors-tooth", "item", "buff", ("내셔의 이빨",), "내셔의 이빨 — 공격 속도 상향",
     "공격 속도 10% → 15%.", "19.2"),
    ("steadfast-heart", "item", "buff", ("굳건한 심장",), "굳건한 심장 — 체력 상향",
     "체력 250 → 300.", "19.2"),
    ("lich-bane", "item", "nerf", ("리치베인",), "리치베인 — 주문력 하향",
     "주문력 200/200/300/400/500/600/600/600 → 175/175/275/375/475/575/575/575.", "19.2"),
    ("rapid-firecannon", "item", "buff", ("고속 연사포",), "고속 연사포 — 피해 증폭 상향",
     "피해 증폭 5% → 8%.", "19.2"),
    ("seekers-armguard", "item", "buff", ("추적자의 팔목 보호대",), "추적자의 팔목 보호대 — 저항·흡혈 상향",
     "방어력·마법 저항 10 → 15, 흡혈 20 → 25.", "19.2"),
    ("blighting-jewel", "item", "nerf", ("역병의 보석",), "역병의 보석 — 마법 저항 감소 하향",
     "마법 저항 감소 3 → 2.", "19.2"),
    # 증강 (저장소 data/tft/meta.json augment_patch_note 가 19.2 조정 확인)
    ("augment-cloning", "augment", "adjust", ("복제 생성",), "복제 생성 — 상위 코스트 등장 확률 상향",
     "상위 코스트 유닛 등장 확률 소폭 상향(제어 감소·변동성 증가). 저장소 data/tft/meta.json augment_patch_note 가 "
     "19.2 공식 패치 노트의 '복제 생성' 조정을 확인. 증강 등급 20종은 19.1 기준 편집 판단(augment_patch)으로 유지.", "19.2"),
)

# --------------------------------------------------------------------------- #
# 실버 팰리스 — 2026-12-24 공식 '수정사항 및 최적화 안내' (newsDetail?id=390) 대조분
#   공지에 패치 버전 문자열(1.0.x)은 없다 — 패치 번호는 data/game-data/silver-palace/meta.json(1.0) 기준.
# --------------------------------------------------------------------------- #
# (key, category, direction, entity_ids, title, detail)
SP_CHANGES: tuple[tuple[str, str, str, tuple[str, ...], str, str], ...] = (
    ("world-screens", "system", "adjust", (), "캐릭터·파트너·승마술 화면 최적화",
     "월드·메인 메뉴에서 캐릭터·파트너·승마술 화면을 열 때의 상호작용을 최적화하고 해당 화면의 로딩 시간을 단축."),
    ("enemy-attack-rate", "system", "adjust", (), "다수 적 등장 시 적 공격 빈도 최적화",
     "전투 중 다수의 적이 등장할 때 적의 공격 빈도를 최적화."),
    ("reactor-ui", "system", "adjust", (), "리액터 화면 장착 촉매제 표시 개선",
     "「리액터」 화면에서 장착된 촉매제의 표시 효과를 최적화해 장착 상태를 더 쉽게 확인할 수 있게 개선."),
    ("firtho-second-heart", "character", "adjust", ("퍼소",), "퍼소 — '두 번째 심장' 사용 후 리액터 에너지 회복 비정상 수정",
     "캐릭터 퍼소의 스킬 '두 번째 심장' 사용 후 일부 상황에서 리액터 에너지 회복이 비정상적으로 적용되던 문제를 수정."),
    ("rex-fury-refund", "character", "adjust", ("렉스",), "렉스 — 2차 천성 각성 후 분노 반환 효과 미발동 수정",
     "렉스의 두 번째 천성 각성 후 일부 상황에서 '[스킬·쌍경찰봉] 및 [스킬·긴 봉] 사용 시 소모한 [분노] 반환' 효과가 발동하지 않던 문제를 수정."),
    ("gucia-team-damage", "character", "adjust", ("구시아",), "구시아 — 2차 천성 각성 후 파티 피해 10% 증가 효과 비정상 발동 수정",
     "구시아의 두 번째 천성 각성 후 '[기습기 발동 시 파티 내 모든 캐릭터의 피해 10% 증가]' 효과가 비정상적으로 발동하던 문제를 수정."),
    ("teamleader-cordelia-passive", "character", "adjust", ("덜커덩 팀장", "코델리아"),
     "덜커덩 팀장·코델리아 — 그로기 후 리액터 에너지 20pt 획득 패시브 미발동 수정",
     "일부 상황에서 캐릭터 덜커덩 팀장 및 코델리아가 적을 그로기 상태로 만든 뒤 패시브 스킬 효과인 [리액터 에너지 20pt 획득]이 발동하지 않던 문제를 수정."),
    ("sneak-attack-damage", "character", "adjust", (), "기습기 발동 시 공격 종료 전 피해를 받던 문제 수정",
     "일부 캐릭터의 기습기 발동 시 공격이 종료되기 전에도 피해를 받던 문제를 수정."),
    ("cintia-cakeball", "character", "adjust", ("신시아 2세",), "신시아 2세 — '케이크볼의 도약' 받는 피해 계산 비정상 수정",
     "캐릭터 신시아 2세의 스킬 '케이크볼의 도약' 사용 시 적에게 받는 피해가 비정상적으로 계산되던 문제를 수정."),
    ("alf-ritual-shotgun", "character", "adjust", ("알프",), "알프 — '영식 산탄' 사격 피해 범위 비정상 적용 수정",
     "캐릭터 알프의 스킬 '영식 산탄' 사용 시 사격 피해 범위가 비정상적으로 적용되던 문제를 수정."),
    ("i18n-text-voice", "system", "adjust", (), "12개 언어 텍스트·스토리 효과음 최적화",
     "12개 언어의 텍스트 및 스토리 효과음 최적화 — 텍스트 겹침·코드 노출, 중국어 강제 표시, 자막과 대사 불일치, 효과음과 화면 불일치 등을 수정."),
    ("device-graphics", "system", "adjust", (), "AMD 그래픽카드·PS5 표시 문제 수정",
     "AMD 그래픽카드 탑재 일부 기기에서 건물 내부 배경·NPC·나무 모델링이 비정상 표시되던 문제, PS5에서 '센터 원탑' 하수도 화면 깜빡임과 '사무소 명함' 조작 안내 아이콘·탐정 UID 표시 문제를 수정."),
    ("quest-blockers", "system", "adjust", (), "퀘스트·콘텐츠 진행 막힘 여러 건 수정",
     "서브 퀘스트 「사업 확장」-「공모가 되기 위한 첫걸음」의 알프 상호작용 문제, 「시민 의뢰」-「지난날에 바치는 노래」 진행 막힘, "
     "「가상 실험」-「장기 과제」 아이콘 색상, 「탐정의 지령」 보상 팝업 표시, 「힐베르트 호텔」 다음 객실 전투 시작 불가 등을 수정."),
    ("misc-fixes", "system", "adjust", (), "기타 문제 수정 — 채집 경로 추적·주의/탐색 아이콘·게임패드 키 충돌 등",
     "재료 채집 지역 이동 후 대상 추적 불가, '챌린지' 스테이지 아이콘 색상, 버드 우편 알림 표시, 장비 고도화·조작 모드 교체 시 게임패드 키 설정 충돌 등을 수정. "
     "수정 보상으로 「리액터 결정」×100 을 수정 후 24시간 이내 게임 내 우편으로 지급한다고 공지."),
)

SP_COMPENSATION = "리액터 결정 ×100 (수정 후 24시간 이내 게임 내 우편 지급 — 공식 공지 기준)"


# --------------------------------------------------------------------------- #
# 입력 읽기
# --------------------------------------------------------------------------- #
def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _require(cond: bool, message: str) -> None:
    if not cond:
        raise ValueError(message)


def _validate_augment_guide(guide: dict) -> list[str]:
    """LoL 증강 가이드의 26.24 공식 변경 표에서 한국어 공식 명칭 9종을 읽어 순서를 대조한다."""
    sections = {s.get("id"): s for s in guide.get("sections") or []}
    section = sections.get("patch-26-24-changes")
    _require(section is not None, "가이드에 patch-26-24-changes 섹션이 없습니다")
    table = next((b for b in section.get("blocks") or [] if b.get("type") == "table"), None)
    _require(table is not None, "patch-26-24-changes 표가 없습니다")
    names = [row[0]["ko"] for row in table.get("rows") or []]
    _require(tuple(names) == LOL_ARAM_AUGMENT_KO_ORDER,
             f"증강 9종 한국어 명칭 순서가 바뀌었습니다: {names}")
    _require(len(LOL_ARAM_AUGMENT_CHANGES) == len(names), "증강 변경 수와 가이드 표 행 수가 다릅니다")
    note_text = " ".join(
        (b.get("text") or {}).get("ko", "") for b in section.get("blocks") or [] if b.get("type") == "note"
    )
    for name in LOL_ARAM_AUGMENTS_ABSENT_FROM_HUB:
        _require(name in note_text, f"가이드 note 에 '{name}' 누락 — 허브 미수록 5종 대조 실패")
    return names


def _validate_sources(pipeline: dict, tft_meta: dict, guide: dict, sp_meta: dict) -> None:
    games = pipeline.get("games") or {}
    _require(games.get("lol", {}).get("source_url") == LOL_NOTES_EN,
             "data/patch-pipeline.json lol source_url 이 공식 26.24 노트(en)와 다릅니다")
    _require(games.get("tft", {}).get("source_url") == TFT_NOTES,
             "data/patch-pipeline.json tft source_url 이 공식 19.2 노트와 다릅니다")
    tft_sources = [s.get("url") for s in tft_meta.get("sources") or []]
    _require(TFT_NOTES in tft_sources, "data/tft/meta.json sources 에 19.2 공식 패치 노트 URL이 없습니다")
    guide_urls = [s.get("url") for s in guide.get("sources") or []]
    _require(LOL_NOTES_KO in guide_urls, "증강 가이드 sources 에 26.24 한국어 공식 노트 URL이 없습니다")
    _require(LOL_NOTES_EN in guide_urls, "증강 가이드 sources 에 26.24 영문 공식 노트 URL이 없습니다")
    sp_urls = [s.get("url") for s in sp_meta.get("sources") or []]
    _require(any(u.startswith("https://silverpalace.elementagames.com/ko-kr/") for u in sp_urls),
             "data/game-data/silver-palace/meta.json 에 공식 사이트 출처가 없습니다")


# --------------------------------------------------------------------------- #
# LoL
# --------------------------------------------------------------------------- #
def build_lol(pipeline: dict, solo: dict, synergy: dict, honey: dict, guide: dict, deltas: dict) -> dict:
    reg = (pipeline.get("games") or {}).get("lol") or {}
    _require(solo.get("patch") == "16.24", f"LoL solo-snapshot patch 가 16.24 가 아닙니다: {solo.get('patch')}")
    _require(solo.get("version") == "16.24.1", f"LoL Data Dragon 버전이 16.24.1 이 아닙니다: {solo.get('version')}")
    _require(reg.get("version") == "26.24", f"patch-pipeline lol version 이 26.24 가 아닙니다: {reg.get('version')}")
    _require(reg.get("ddragon_version") == solo.get("version"), "patch-pipeline ddragon_version 과 solo-snapshot 이 다릅니다")
    _require(synergy.get("patch") == "26.24", f"증바람 데이터 patch 가 26.24 가 아닙니다: {synergy.get('patch')}")

    names = _validate_augment_guide(guide)
    champs = {c["id"]: c.get("name", c["id"]) for c in solo.get("champions") or []}
    hub_champs = len(synergy.get("champions") or [])
    hub_augments = (synergy.get("source") or {}).get("augment_count")
    lol_delta = ((deltas.get("games") or {}).get("lol")) or {}
    baseline_required = bool(lol_delta.get("baseline_required"))

    changes: list[dict] = []
    for key, direction, ids, title, detail in LOL_CHAMPION_CHANGES:
        for cid in ids:
            _require(cid in champs, f"LoL 챔피언 id '{cid}' 가 data/lol/solo-snapshot.json 에 없습니다")
        changes.append({
            "id": f"lol-26-24-{key}", "category": "champion", "scope": "sr",
            "direction": direction, "entity_ids": list(ids),
            "title": title, "detail": detail,
            "status": "verified", "source_url": LOL_NOTES_KO,
            "patch_label": "26.24", "verified_at": VERIFIED_AT,
        })
    for key, direction, ids, title, detail in LOL_ITEM_CHANGES:
        changes.append({
            "id": f"lol-26-24-{key}", "category": "item", "scope": "sr",
            "direction": direction, "entity_ids": list(ids),
            "title": title, "detail": detail,
            "status": "verified", "source_url": LOL_NOTES_KO,
            "patch_label": "26.24", "verified_at": VERIFIED_AT,
        })
    for key, direction, ids, title, detail in LOL_CLASSIC_CHANGES:
        for cid in ids:
            _require(cid in champs, f"LoL 챔피언 id '{cid}' 가 data/lol/solo-snapshot.json 에 없습니다")
        changes.append({
            "id": f"lol-26-24-{key}", "category": "champion", "scope": "classic",
            "direction": direction, "entity_ids": list(ids),
            "title": title, "detail": detail,
            "status": "verified", "source_url": LOL_NOTES_KO,
            "patch_label": "26.24", "verified_at": VERIFIED_AT,
        })
    for ko_name, (direction, title, detail) in zip(note_ko_rows(guide), LOL_ARAM_AUGMENT_CHANGES):
        absent = ko_name in LOL_ARAM_AUGMENTS_ABSENT_FROM_HUB
        extra = " 허브 증강 83종에는 없음(증바GG 기준 목록)." if absent else ""
        changes.append({
            "id": f"lol-26-24-aug-{len([c for c in changes if c['category'] == 'augment']) + 1}",
            "category": "augment", "scope": "aram-mayhem",
            "direction": direction, "entity_ids": [ko_name],
            "title": title, "detail": detail + extra,
            "status": "verified", "source_url": LOL_NOTES_KO,
            "patch_label": "26.24", "verified_at": VERIFIED_AT,
        })
    sr_champs = [c for c in changes if c["category"] == "champion" and c["scope"] == "sr"]
    by_dir = {d: [c for c in sr_champs if c["direction"] == d] for d in DIRECTIONS}

    def names_of(items: list[dict]) -> str:
        return "·".join(champs[i] for c in items for i in c["entity_ids"])

    n_buff, n_nerf, n_adj = len(by_dir["buff"]), len(by_dir["nerf"]), len(by_dir["adjust"])
    line1 = (
        f"26.24(Data Dragon 16.24.1 · 2026-12-08 공개, 2026년 마지막 패치) — 소환사의 협곡 챔피언 {len(sr_champs)}명 조정: "
        f"▲ 상향 {n_buff}명({names_of(by_dir['buff'])}) · ▼ 하향 {n_nerf}명({names_of(by_dir['nerf'])}) · ◆ 조정 {n_adj}명({names_of(by_dir['adjust'])})."
    )
    line2 = (
        f"아이템은 서리불꽃 건틀릿 스킬 가속 15→20 상향, 아수라장(증바람)은 증강 {len(LOL_ARAM_AUGMENT_CHANGES)}종 조정 — "
        "방출 역장 리워크, 아티스트 보호·갈라진 하늘 업그레이드·원 히트 원더 상향, 궁극의 히드라·거인의 결의 하향. "
        "LoL 클래식 한정 우르곳 조정 포함."
    )
    line3 = (
        f"증바람 {hub_champs}챔피언·증강 {hub_augments}종 데이터는 {synergy.get('patch')} · {synergy.get('data_checked')} 확인분 그대로이며 "
        f"직전 스냅샷이 없어 메타 변동(▲/▼)은 baseline_required={str(baseline_required).lower()} — "
        f"다음 패치 {reg.get('next_patch')}은 {reg.get('next_patch_at')} 예정."
    )
    return {
        "slug": "lol",
        "label": reg.get("label") or "LoL",
        "patch": solo.get("patch"),
        "riot_patch": reg.get("version"),
        "patch_label": reg.get("version"),
        "ddragon_version": solo.get("version"),
        "patch_date": "2026-12-08",
        "checked_at": reg.get("checked_at"),
        "next_patch": reg.get("next_patch"),
        "next_patch_at": reg.get("next_patch_at"),
        "source_url": LOL_NOTES_KO,
        "source_url_en": LOL_NOTES_EN,
        "status": "verified",
        "summary_lines": [line1, line2, line3],
        "direction_counts": {d: sum(1 for c in changes if c["direction"] == d) for d in DIRECTIONS},
        "changes": changes,
        "data_basis": {
            "solo_snapshot": {"patch": solo.get("patch"), "ddragon_version": solo.get("version"), "champion_count": solo.get("champion_count")},
            "synergy_counter_meta": {"patch": synergy.get("patch"), "data_checked": synergy.get("data_checked"), "champions": hub_champs, "augment_count": hub_augments},
            "daily_honey_champs": {"patch": honey.get("patch"), "basis_date": honey.get("basis_date"), "today": [t.get("name") for t in honey.get("today") or []]},
            "meta_deltas": {"baseline_required": baseline_required, "item_count": lol_delta.get("item_count"), "trend_counts": lol_delta.get("trend_counts")},
        },
        "unverified": [
            "증바람 24챔피언의 아수라장 밸런스 보정치(site/extra/lol/index.html #lol-data, 26.24 · 2026-12-15)는 이 요약의 changes[] 에 넣지 않았습니다 — 26.24 공식 패치 노트의 아수라장 항목은 증강 조정만 게재해 챔피언 보정치 변경 이력과 자동 대조할 수 없습니다.",
            "LoL 직전 스냅샷이 없어 챔피언/증강 메타 변동(▲/▼)은 표시하지 않습니다(baseline_required=true).",
            "26.24 패치 노트의 전체 버그 수정·랭크 장식·시스템 요구 사항 변경은 하이라이트에서 제외했습니다(공식 노트 참조).",
        ],
    }


def note_ko_rows(guide: dict) -> list[str]:
    sections = {s.get("id"): s for s in guide.get("sections") or []}
    section = sections["patch-26-24-changes"]
    table = next(b for b in section["blocks"] if b.get("type") == "table")
    return [row[0]["ko"] for row in table["rows"]]


def guide_en_rows(guide: dict) -> list[str]:
    sections = {s.get("id"): s for s in guide.get("sections") or []}
    section = sections["patch-26-24-changes"]
    table = next(b for b in section["blocks"] if b.get("type") == "table")
    return [row[0].get("en", "") for row in table["rows"]]


# --------------------------------------------------------------------------- #
# TFT
# --------------------------------------------------------------------------- #
def build_tft(pipeline: dict, meta: dict, ddragon_src: dict, deltas: dict) -> dict:
    reg = (pipeline.get("games") or {}).get("tft") or {}
    _require(meta.get("patch_version") == "19.2", f"data/tft/meta.json patch_version 이 19.2 가 아닙니다: {meta.get('patch_version')}")
    _require(reg.get("version") == "19.2", f"patch-pipeline tft version 이 19.2 가 아닙니다: {reg.get('version')}")
    _require(meta.get("ddragon_version") == ddragon_src.get("version") == "16.24.1",
             "TFT ddragon_version 대조 실패(data/tft/meta.json · ddragon source)")
    if reg.get("ddragon_version"):
        _require(reg.get("ddragon_version") == meta.get("ddragon_version"),
                 "TFT ddragon_version 이 patch-pipeline 과 다릅니다")

    tft_champs = set((ddragon_src.get("tft_champions") or {}).keys())
    tft_traits = set((ddragon_src.get("tft_traits") or {}).keys())
    tft_items = set((ddragon_src.get("tft_items") or {}).values())
    tft_delta = ((deltas.get("games") or {}).get("tft")) or {}
    trend_counts = tft_delta.get("trend_counts") or {}
    opgg_patch = (meta.get("opgg") or {}).get("patch_label")

    changes: list[dict] = []
    for key, category, direction, ids, title, detail, patch_label in TFT_CHANGES:
        if category == "champion":
            for name in ids:
                _require(name in tft_champs, f"TFT 챔피언 '{name}' 이 ddragon 16.24.1 tft_champions 에 없습니다")
        elif category == "trait":
            for name in ids:
                _require(name in tft_traits, f"TFT 특성 '{name}' 이 ddragon tft_traits 에 없습니다")
        elif category == "item":
            for name in ids:
                _require(name in tft_items, f"TFT 아이템 '{name}' 이 ddragon tft_items 에 없습니다")
        changes.append({
            "id": f"tft-19-2-{key}", "category": category, "scope": "tft",
            "direction": direction, "entity_ids": list(ids),
            "title": title, "detail": detail,
            "status": "verified", "source_url": TFT_NOTES,
            "patch_label": patch_label, "verified_at": VERIFIED_AT,
        })
    _require(any(c["entity_ids"] == ["복제 생성"] for c in changes) and "복제 생성" in (meta.get("augment_patch_note") or ""),
             "data/tft/meta.json augment_patch_note 의 '복제 생성' 근거가 사라졌습니다")

    core = [c for c in changes if c["patch_label"] == "19.2"]
    mid = [c for c in changes if c["patch_label"] == "19.2b"]
    line1 = (
        f"19.2({meta.get('patch_since')} 공개, 세트 첫 대형 패치) — 특성: 비전 마법사 6세트 주문력·HEARTSTEEL 7세트·일류 비트 4세트·True Damage B사이드 상향, "
        "클래식 4세트 회복 하향·6세트 피해 증폭 상향, 재즈 4세트 리워크."
    )
    line2 = (
        "챔피언 상향: 릴리아·니코·카밀·트리스타나·브라이어·에코·쓰레쉬·문도 박사·스미치·트위스티드 페이트 · 하향: 직스·애쉬·그라가스·세라핀·잭스·이블린·오로라·그레이브즈·아칼리. "
        f"12-18 미드패치 {mid[0]['patch_label'] if mid else '19.2b'}에서 애니·잭스 추가 하향."
    )
    line3 = (
        f"아이템: 적응형 투구·용의 발톱·내셔의 이빨·굳건한 심장·고속 연사포·추적자의 팔목 보호대 상향, 역병의 보석·리치베인 하향. "
        f"OP.GG 기준 {opgg_patch} · 저장소 덱 {tft_delta.get('item_count')}종 변동(▲{trend_counts.get('up', 0)} ▼{trend_counts.get('down', 0)} · 그 외 {trend_counts.get('same', 0)}) · "
        f"다음 패치 {reg.get('next_patch')}은 {reg.get('next_patch_at')} 예정."
    )
    return {
        "slug": "tft",
        "label": reg.get("label") or "TFT",
        "patch": meta.get("patch_version"),
        "patch_label": opgg_patch,
        "ddragon_version": meta.get("ddragon_version"),
        "patch_date": meta.get("patch_since"),
        "checked_at": reg.get("checked_at"),
        "next_patch": reg.get("next_patch"),
        "next_patch_at": reg.get("next_patch_at"),
        "source_url": TFT_NOTES,
        "status": "verified",
        "summary_lines": [line1, line2, line3],
        "direction_counts": {d: sum(1 for c in changes if c["direction"] == d) for d in DIRECTIONS},
        "changes": changes,
        "data_basis": {
            "tft_meta": {
                "patch_version": meta.get("patch_version"), "patch_since": meta.get("patch_since"),
                "augment_patch": meta.get("augment_patch"), "opgg_patch_label": opgg_patch,
                "decks": len(meta.get("decks") or []), "traits": len(meta.get("traits_meta") or {}),
                "checked_at": meta.get("checked_at"),
            },
            "meta_deltas": {
                "item_count": tft_delta.get("item_count"), "trend_counts": trend_counts,
                "as_of": tft_delta.get("as_of"), "previous_as_of": tft_delta.get("previous_as_of"),
            },
        },
        "unverified": [
            f"증강 20종 등급은 {meta.get('augment_patch')} 기준 편집 판단 유지 — 19.2 증강 등급을 판정할 공개 출처가 없어 19.2 등급으로 표기하지 않습니다(data/tft/meta.json augment_patch_note).",
            "19.2 공식 패치 노트의 전체 항목(개막 인카운터·증강 다수·3성 유닛·더블 업 등) 중 하이라이트만 수록했습니다 — 전체 목록은 공식 패치 노트를 봅니다.",
            "19.2b(미드패치)는 공식 19.2 노트의 12월 18일 추가분과 data/patch-pipeline.json next_patch_note(애니·잭스 너프)로 대조했습니다.",
        ],
    }


# --------------------------------------------------------------------------- #
# 실버 팰리스
# --------------------------------------------------------------------------- #
def build_silver_palace(pipeline: dict, sp_meta: dict, facts: dict, chars: dict) -> dict:
    reg = (pipeline.get("games") or {}).get("silver-palace") or {}
    _require(sp_meta.get("patch_version") == "1.0", f"실버 팰리스 patch_version 이 1.0 이 아닙니다: {sp_meta.get('patch_version')}")
    _require(reg.get("version") == "1.0", f"patch-pipeline silver-palace version 이 1.0 이 아닙니다: {reg.get('version')}")
    roster = {c.get("name") for c in chars.get("roster") or []}
    _require(bool(roster), "data/game-data/silver-palace/characters.json roster 가 비었습니다")

    changes: list[dict] = []
    for key, category, direction, ids, title, detail in SP_CHANGES:
        for name in ids:
            _require(name in roster, f"실버 팰리스 캐릭터 '{name}' 이 characters.json roster 에 없습니다")
        changes.append({
            "id": f"sp-2026-12-24-{key}", "category": category, "scope": "live-update",
            "direction": direction, "entity_ids": list(ids),
            "title": title, "detail": detail,
            "status": "verified", "source_url": SP_NOTICE_20261224,
            "patch_label": sp_meta.get("patch_version"), "verified_at": VERIFIED_AT,
        })
    line1 = (
        "12월 24일 공식 업데이트(공지 newsDetail?id=390) — 캐릭터·파트너·승마술 화면 상호작용 최적화·로딩 단축, 채집 재료·보물상자 아이콘·리액터 촉매 표시 개선, "
        "다수 적 등장 시 적 공격 빈도 최적화."
    )
    line2 = (
        "캐릭터 7명 관련 스킬 오작동 수정 — 퍼소 '두 번째 심장' 리액터 회복, 렉스 2차 천성 분노 반환, 구시아 파티 피해 10% 효과, "
        "신시아 2세 '케이크볼의 도약', 알프 '영식 산탄' 범위, 덜커덩 팀장·코델리아 리액터 20pt 패시브."
    )
    line3 = (
        f"12개 언어 텍스트·스토리 효과음 최적화, AMD 그래픽카드·PS5 표시 문제 수정 포함 — 공지에 패치 버전 표기는 없고 저장소 기준 패치 {sp_meta.get('patch_version')}"
        f"(기준일 {sp_meta.get('checked_at')}) · 보상 '리액터 결정 ×100' 우편 지급."
    )
    return {
        "slug": "silver-palace",
        "label": reg.get("label") or "실버 팰리스",
        "patch": sp_meta.get("patch_version"),
        "patch_label": sp_meta.get("patch_version"),
        "game_version": sp_meta.get("game_version"),
        "checked_at": reg.get("checked_at"),
        "next_patch": reg.get("next_patch"),
        "next_patch_at": reg.get("next_patch_at"),
        "update_notice_date": "2026-12-24",
        "source_url": SP_NOTICE_20261224,
        "source_url_news": reg.get("source_url"),
        "compensation": SP_COMPENSATION,
        "status": "verified",
        "summary_lines": [line1, line2, line3],
        "direction_counts": {d: sum(1 for c in changes if c["direction"] == d) for d in DIRECTIONS},
        "changes": changes,
        "data_basis": {
            "silver_palace_meta": {
                "patch_version": sp_meta.get("patch_version"), "game_version": sp_meta.get("game_version"),
                "checked_at": sp_meta.get("checked_at"), "characters": len(roster),
                "sections_checked_at": sp_meta.get("sections_checked_at"),
            },
            "facts": {
                "vitality_cap": (facts.get("vitality") or {}).get("cap"),
                "gate_count": (facts.get("gates") or {}).get("count"),
                "starter_pull_guaranteed_characters": (facts.get("starter_pull") or {}).get("guaranteed_characters"),
            },
        },
        "unverified": [
            "공식 업데이트 공지(newsDetail?id=390)에는 패치 버전 문자열(1.0.x)이 표기되지 않았습니다 — 패치 번호 1.0 은 data/game-data/silver-palace/meta.json 기준(checked_at 2026-12-15)입니다.",
            "12월 24일 업데이트는 버그 수정·최적화만 있고 수치 밸런스(상향/하향) 변경은 공지에 없어 모든 항목을 direction='adjust' 로 표기했습니다.",
            "다음 패치 일정은 공식 미공개(next_patch_at=null)입니다.",
        ],
    }


# --------------------------------------------------------------------------- #
# 전체 페이로드
# --------------------------------------------------------------------------- #
def build_payload() -> dict:
    pipeline = _read_json(PATCH_PIPELINE)
    solo = _read_json(LOL_SOLO)
    synergy = _read_json(LOL_SYNERGY)
    honey = _read_json(LOL_HONEY)
    guide = _read_json(LOL_AUG_GUIDE)
    tft_meta = _read_json(TFT_META)
    ddragon_src = _read_json(TFT_DDRAGON)
    deltas = _read_json(META_DELTAS)
    sp_meta = _read_json(SP_META)
    sp_facts = _read_json(SP_FACTS)
    sp_chars = _read_json(SP_CHARS)

    _validate_sources(pipeline, tft_meta, guide, sp_meta)

    games = {
        "lol": build_lol(pipeline, solo, synergy, honey, guide, deltas),
        "tft": build_tft(pipeline, tft_meta, ddragon_src, deltas),
        "silver-palace": build_silver_palace(pipeline, sp_meta, sp_facts, sp_chars),
    }
    payload = {
        "schema_version": SCHEMA_VERSION,
        "kind": KIND,
        "generated_by": GENERATED_BY,
        "as_of": VERIFIED_AT,
        "timezone": "Asia/Seoul",
        "notice": (
            "164-A 패치 요약 SSOT — 3대 주력 게임(LoL 16.24 / Riot 26.24 · TFT 19.2(19.2b 포함) · 실버 팰리스 1.0)의 "
            "최신 패치 핵심 변경점을 3줄 요약(summary_lines)과 상향/하향/조정(▲/▼/◆) 하이라이트(changes)로 정규화한 파일입니다. "
            "수치는 공식 패치 노트와 저장소 검증 데이터로 2026-12-27 KST 대조했고, 추측·미확인 항목은 changes 에 넣지 않고 games.<slug>.unverified[] 에 남깁니다."
        ),
        "directions": {"buff": "▲ 상향", "nerf": "▼ 하향", "adjust": "◆ 조정"},
        "arrows": ARROWS,
        "sources": {
            "patch_pipeline": "data/patch-pipeline.json",
            "lol": {
                "solo_snapshot": "data/lol/solo-snapshot.json",
                "synergy_counter_meta": "data/lol/synergy-counter-meta.json",
                "daily_honey_champs": "data/lol/daily-honey-champs.json",
                "aram_augment_guide": "data/guides/lol-aram-mayhem-augment-guide.json",
                "meta_deltas": "data/generated/meta-deltas.json",
            },
            "tft": {
                "meta": "data/tft/meta.json",
                "ddragon_source": "data/tft/sources/ddragon_16.24.1.json",
                "meta_deltas": "data/generated/meta-deltas.json",
            },
            "silver-palace": {
                "meta": "data/game-data/silver-palace/meta.json",
                "facts": "data/game-data/silver-palace/facts.json",
                "characters": "data/game-data/silver-palace/characters.json",
            },
        },
        "official_sources": {
            "lol": [LOL_NOTES_EN, LOL_NOTES_KO],
            "tft": [TFT_NOTES],
            "silver-palace": [SP_NOTICE_20261224],
        },
        "games": games,
    }
    validate_payload(payload)
    return payload


def validate_payload(payload: dict) -> None:
    """구조 불변식 — 실패하면 생성·저장하지 않는다."""
    _require(payload.get("kind") == KIND and payload.get("schema_version") == SCHEMA_VERSION, "헤더 불일치")
    games = payload.get("games") or {}
    _require(tuple(games) == ("lol", "tft", "silver-palace"), f"게임 목록이 다릅니다: {list(games)}")
    for slug, game in games.items():
        lines = game.get("summary_lines")
        _require(isinstance(lines, list) and len(lines) == 3 and all(isinstance(s, str) and s.strip() for s in lines),
                 f"{slug}: summary_lines 는 비어 있지 않은 3줄이어야 합니다")
        changes = game.get("changes")
        _require(isinstance(changes, list) and changes, f"{slug}: changes 가 비었습니다")
        ids = set()
        for c in changes:
            _require(c["direction"] in DIRECTIONS, f"{slug}: direction 오류 {c.get('direction')}")
            _require(isinstance(c["entity_ids"], list) and all(isinstance(x, str) and x for x in c["entity_ids"]),
                     f"{slug}: entity_ids 형식 오류 ({c.get('id')})")
            _require(isinstance(c["title"], str) and c["title"].strip(), f"{slug}: title 없음 ({c.get('id')})")
            _require(isinstance(c["detail"], str) and c["detail"].strip(), f"{slug}: detail 없음 ({c.get('id')})")
            _require(c["status"] in ("verified", "unverified"), f"{slug}: status 오류 ({c.get('id')})")
            _require(isinstance(c["source_url"], str) and c["source_url"].startswith("https://"),
                     f"{slug}: source_url 오류 ({c.get('id')})")
            _require(c["id"] not in ids, f"{slug}: 중복 id {c['id']}")
            ids.add(c["id"])
        counts = game.get("direction_counts") or {}
        for d in DIRECTIONS:
            _require(counts.get(d) == sum(1 for c in changes if c["direction"] == d),
                     f"{slug}: direction_counts.{d} 불일치")
        _require(isinstance(game.get("unverified"), list), f"{slug}: unverified 목록 없음")


def cmd_check(payload: dict) -> int:
    if not OUT_PATH.is_file():
        print(f"[check] FAIL — {OUT_PATH.relative_to(ROOT)} 가 없습니다 (--write 로 생성)", file=sys.stderr)
        return 1
    saved = _read_json(OUT_PATH)
    if saved == payload:
        print(f"[check] OK — {OUT_PATH.relative_to(ROOT)} 이 재계산 결과와 같습니다")
        return 0
    print(f"[check] FAIL — {OUT_PATH.relative_to(ROOT)} 이 재계산 결과와 다릅니다 (--write 로 재생성)", file=sys.stderr)
    return 1


def print_summary(payload: dict) -> None:
    print(f"[digest] as_of {payload['as_of']} · {len(payload['games'])}게임")
    for slug, game in payload["games"].items():
        dc = game["direction_counts"]
        print(f"  · {slug} — patch {game.get('patch')} (label {game.get('patch_label')}) · changes {len(game['changes'])} "
              f"(▲{dc['buff']} ▼{dc['nerf']} ◆{dc['adjust']}) · checked_at {game.get('checked_at')}")
        for i, line in enumerate(game["summary_lines"], 1):
            print(f"      {i}. {line}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="164-A 패치 요약 SSOT (LoL · TFT · 실버 팰리스 3줄 요약 + ▲/▼ 하이라이트)")
    ap.add_argument("--write", action="store_true", help="data/generated/patch-digest.json 저장")
    ap.add_argument("--check", action="store_true", help="저장본 == 재계산 결과 확인")
    ap.add_argument("--json", action="store_true", help="요약 JSON 한 줄 출력")
    args = ap.parse_args(argv)

    try:
        payload = build_payload()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"[digest] ERROR: {exc}", file=sys.stderr)
        return 2

    rc = 0
    if args.write:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[digest] wrote {OUT_PATH.relative_to(ROOT)}")
    if args.check:
        rc = cmd_check(payload)
    if args.json:
        summary = {
            "ok": rc == 0,
            "as_of": payload["as_of"],
            "games": {
                slug: {
                    "patch": g.get("patch"), "patch_label": g.get("patch_label"),
                    "changes": len(g["changes"]), "direction_counts": g["direction_counts"],
                }
                for slug, g in payload["games"].items()
            },
        }
        print(json.dumps(summary, ensure_ascii=False))
    elif not args.write or args.check:
        print_summary(payload)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
