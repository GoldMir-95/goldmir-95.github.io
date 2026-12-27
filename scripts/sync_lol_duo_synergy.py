#!/usr/bin/env python3
"""NEXA 162-A — LoL 솔로 랭크 듀오 시너지 SSOT 수집기.

공개 통계 사이트 LoLalytics 의 공개 JSON API(`build-team`)에서 *실측만* 가져와
라인 듀오 시너지 SSOT(`data/lol/duo-synergy.json`)를 만든다.

    python3 scripts/sync_lol_duo_synergy.py --check
    python3 scripts/sync_lol_duo_synergy.py --write                # 웹에서 다시 조회해 갱신
    python3 scripts/sync_lol_duo_synergy.py --write --cache-dir DIR  # 받아 둔 응답 재사용/저장
    python3 scripts/sync_lol_duo_synergy.py --update-solo-reverse-index

절대 원칙 (162-A)
-----------------
* 추측 승률·표본 수를 만들지 않는다. 실측이 없는 값은 `null` 이고 `status` 는 `unverified` 다.
* 지금은 173챔피언 전부를 LoLalytics 에서 실제 조회했으므로 항목은 전부 `verified` 다.
  (봇 차단 등으로 조회하지 못한 쌍은 수치 `null` + `unverified` 로 남기도록 함수가 분기한다.)
* `duos[]` = 각 챔피언의 주 포지션(솔로 스냅샷 playRate 최대) 응답에서 뽑은
  상위 3개 파트너의 합집합 + 대표 전통 조합(`ICONIC_PAIRS`, 같은 출처에서 실측 조회).
* 기존 `tests/lol_solo/test_lol_solo.py` 의 `assert "win" not in json.dumps(snap["champions"][0])`
  어서션 때문에 `data/lol/solo-snapshot.json` 챔피언 객체에는 `top_duo_partners[]` 를 넣을 수 없다.
  그래서 역인덱스는 이 문서의 `champion_reverse_index` 에 별도 저장한다.

출처 지표 (LoLalytics 정의, 2026-12-27 조회)
--------------------------------------------
* `wr`  = 두 챔피언이 같은 팀일 때의 실제 승률(%)
* `d1`  = Synergy Delta = 함께 뛴 승률 − (두 챔피언 각자 승률의 평균)  [%p]
* `d2`  = Normalised Synergy Delta = 함께 뛴 승률 − 정규화 기대 승률   [%p]
* `pr`  = source 챔피언의 해당 포지션 경기 중 파트너가 함께한 비중(%)
* `n`   = 함께 뛴 표본 경기 수
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOLO_PATH = ROOT / "data" / "lol" / "solo-snapshot.json"
OUT_PATH = ROOT / "data" / "lol" / "duo-synergy.json"

KST = timezone(timedelta(hours=9))
UA = "nexa-sync-lol-duo/1.0 (+https://goldmir-95.github.io/)"
API_BASE = "https://a1.lolalytics.com/mega/"
PAGE_TEMPLATE = "https://lolalytics.com/lol/{slug}/build/?lane={lane}"
DD_CDN = "https://ddragon.leagueoflegends.com/cdn/{version}/img/champion/{champ}.png"

TIER_BRACKET = "emerald_plus"
QUEUE = 420
REGION = "all"
MIN_GAMES = 1000          # 자동 선정 후보 최소 표본
MIN_PICK_RATE = 1.0       # 자동 선정 후보 최소 파트너 픽 비중(%)
TOP_N = 3                 # 챔피언별 top_duo_partners 최대 수
LOW_SAMPLE_GAMES = 500    # 이 미만이면 low_sample = True
MAX_TAGS = 4

# Riot 포지션 코드 → LoLalytics lane 쿼리 값 (UTILITY 는 lolalytics 에서 support)
LOLALYTICS_LANE = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle",
                   "BOTTOM": "bottom", "UTILITY": "support"}
# lolalytics team 응답 키 → 우리 포지션 코드
TEAM_KEY_ROLE = {"top": "TOP", "jungle": "JUNGLE", "middle": "MIDDLE",
                 "bottom": "BOTTOM", "support": "UTILITY"}
# 주 포지션 → (team 응답 키, 파트너 포지션, 쌍 유형) — 3개 듀오 유형만 쓴다
PAIR_SLOTS = {
    "BOTTOM": (("support", "UTILITY", "bot_duo"),),
    "UTILITY": (("bottom", "BOTTOM", "bot_duo"),),
    "MIDDLE": (("jungle", "JUNGLE", "jg_mid"),),
    "TOP": (("jungle", "JUNGLE", "top_jg"),),
    "JUNGLE": (("middle", "MIDDLE", "jg_mid"), ("top", "TOP", "top_jg")),
}
PAIR_ROLES = {"bot_duo": ("BOTTOM", "UTILITY"),
              "jg_mid": ("JUNGLE", "MIDDLE"),
              "top_jg": ("TOP", "JUNGLE")}
PAIR_TYPE_KO = {"bot_duo": "원딜+서폿", "jg_mid": "정글+미드", "top_jg": "탑+정글"}
PAIR_TYPE_ORDER = ("bot_duo", "jg_mid", "top_jg")
VALID_TIERS = ("OP", "1", "2", "3")

# playRate 가 전부 비어 있는 신규 챔피언의 주 포지션.
# Locke(로크): 2026-12-27 LoLalytics 기본 포지션 = middle (50.84% WR, 159,447 games).
ROLE_FALLBACK = {"Locke": "MIDDLE"}

# 대표 전통 조합 — 자동 top3 합집합에는 안 들어와도 실측치가 있으면 함께 수록한다.
ICONIC_PAIRS = (
    "bot_duo:xayah-rakan",
    "bot_duo:kaisa-nautilus",
    "bot_duo:lucian-nami",
    "bot_duo:jinx-lulu",
    "bot_duo:kogmaw-lulu",
    "bot_duo:ashe-leona",
    "bot_duo:jhin-thresh",
    "bot_duo:kaisa-thresh",
    "bot_duo:zeri-lulu",
    "bot_duo:samira-rell",
    "bot_duo:draven-nautilus",
    "bot_duo:sivir-braum",
    "bot_duo:kalista-renata",
    "bot_duo:twitch-yuumi",
    "jg_mid:jarvaniv-orianna",
    "jg_mid:jarvaniv-yasuo",
    "jg_mid:sejuani-yone",
    "jg_mid:monkeyking-orianna",
    "top_jg:malphite-jarvaniv",
    "top_jg:renekton-elise",
    "top_jg:darius-sejuani",
    "top_jg:shen-sejuani",
)

# 조합 메커니즘 태그 어휘 (편집 태그 — 실측 수치가 아님)
COMBO_TAG_VOCAB = (
    "CC 연계", "이니시에이트", "폭딜", "라인전 압박", "유지력",
    "보호", "포킹", "글로벌 합류", "성장 스케일링", "갱킹 합류",
)

# --------------------------------------------------------------------------- #
# 편집 태그 재료 (챔피언 특성 — 전부 편집 판단이며 수치가 아니다)
# --------------------------------------------------------------------------- #
CC_ENGAGE = {
    "Aatrox", "Ahri", "Alistar", "Amumu", "Anivia", "Annie", "Ashe", "Bard",
    "Blitzcrank", "Braum", "Briar", "Camille", "Chogath", "Diana", "Ekko",
    "Elise", "Evelynn", "Fiddlesticks", "Fizz", "Galio", "Gnar", "Gragas",
    "Heimerdinger", "Hecarim", "Hwei", "Irelia", "Ivern", "JarvanIV", "Jax",
    "Jhin", "Jinx", "KSante", "Karma", "Kennen", "Kled", "Leblanc", "LeeSin",
    "Leona", "Lillia", "Lissandra", "Lulu", "Lux", "Malphite", "Malzahar",
    "Maokai", "Mel", "Morgana", "Nami", "Nautilus", "Neeko", "Nocturne",
    "Orianna", "Pantheon", "Poppy", "Pyke", "Qiyana", "Rakan", "Rammus",
    "Rell", "Renata", "Renekton", "Riven", "Sejuani", "Seraphine", "Sett",
    "Shen", "Singed", "Sion", "Skarner", "Sona", "Swain", "Sylas", "TahmKench",
    "Taliyah", "Taric", "Thresh", "TwistedFate", "Udyr", "Varus", "Vex", "Vi",
    "Viktor", "MonkeyKing", "Xerath", "XinZhao", "Xayah", "Zac", "Ziggs",
    "Zoe", "Zyra",
}
INITIATOR = {
    "Alistar", "Amumu", "Annie", "Bard", "Blitzcrank", "Camille", "Chogath",
    "Elise", "Fiddlesticks", "Galio", "Gnar", "Gragas", "Hecarim", "JarvanIV",
    "Kennen", "Leona", "Lissandra", "Malphite", "Maokai", "Nautilus", "Neeko",
    "Nocturne", "Pantheon", "Poppy", "Pyke", "Rakan", "Rammus", "Rell",
    "Renata", "Renekton", "Sejuani", "Sett", "Shen", "Skarner", "Sion",
    "Sylas", "Thresh", "TwistedFate", "Vi", "MonkeyKing", "XinZhao", "Zac",
}
PROTECT = {
    "Braum", "Galio", "Ivern", "Janna", "Karma", "Kayle", "Lulu", "Milio",
    "Morgana", "Nami", "Orianna", "Renata", "Senna", "Seraphine", "Sona",
    "Soraka", "TahmKench", "Taric", "Yuumi", "Zilean",
}
SUSTAIN = {
    "Ivern", "Janna", "Karma", "Kayle", "Lulu", "Milio", "Nami", "Nidalee",
    "Renata", "Senna", "Seraphine", "Sona", "Soraka", "Yuumi",
}
POKE = {
    "Ahri", "Ashe", "Brand", "Caitlyn", "Corki", "Ezreal", "Gangplank",
    "Heimerdinger", "Hwei", "Jayce", "Jhin", "Kaisa", "Karma", "Kennen",
    "Lulu", "Lux", "Mel", "Milio", "MissFortune", "Morgana", "Nami",
    "Nidalee", "Seraphine", "Smolder", "Sona", "Swain", "Taliyah", "Teemo",
    "Varus", "Veigar", "Velkoz", "Xerath", "Ziggs", "Zilean", "Zoe", "Zyra",
}
GLOBAL = {
    "AurelionSol", "Bard", "Galio", "Nocturne", "Pantheon", "Pyke", "Quinn",
    "Ryze", "Shen", "Taliyah", "Talon", "TwistedFate",
}
SCALING = {
    "Aphelios", "AurelionSol", "Belveth", "Corki", "Ezreal", "Fiora",
    "Gangplank", "Gwen", "Jax", "Jinx", "Karthus", "Kassadin", "Kayle",
    "Kayn", "Kindred", "KogMaw", "MasterYi", "Nasus", "Ryze", "Senna",
    "Seraphine", "Smolder", "Sona", "Tristana", "Tryndamere", "Twitch",
    "Vayne", "Veigar", "Vladimir", "Yuumi", "Yunara", "Zeri",
}
LANE_PRESSURE = {
    "Akshan", "Ashe", "Aurora", "Blitzcrank", "Brand", "Briar", "Caitlyn",
    "Camille", "Darius", "Draven", "Elise", "Fiora", "Garen", "Graves",
    "Heimerdinger", "Illaoi", "Irelia", "JarvanIV", "Jayce", "Karma",
    "Kennen", "Kled", "LeeSin", "Leona", "Lucian", "Lux", "MissFortune",
    "Naafiri", "Nami", "Nautilus", "Nidalee", "Olaf", "Pantheon", "Pyke",
    "Qiyana", "Quinn", "RekSai", "Rell", "Renekton", "Riven", "Samira",
    "Sett", "Swain", "Talon", "Teemo", "Thresh", "Trundle", "Urgot", "Vi",
    "Volibear", "Warwick", "XinZhao", "Yasuo", "Zed", "Ziggs", "Zoe", "Zyra",
}
ROLE_TRAIT_ORDER = {
    "BOTTOM": ("폭딜", "라인전 압박", "포킹", "성장 스케일링", "CC 연계", "글로벌 합류", "보호"),
    "UTILITY": ("CC 연계", "이니시에이트", "보호", "유지력", "포킹", "라인전 압박", "폭딜", "성장 스케일링", "글로벌 합류"),
    "JUNGLE": ("갱킹 합류", "CC 연계", "이니시에이트", "폭딜", "성장 스케일링", "글로벌 합류", "라인전 압박", "보호"),
    "MIDDLE": ("포킹", "CC 연계", "폭딜", "글로벌 합류", "이니시에이트", "성장 스케일링", "라인전 압박", "보호"),
    "TOP": ("라인전 압박", "이니시에이트", "CC 연계", "성장 스케일링", "글로벌 합류", "보호", "포킹"),
}

# --------------------------------------------------------------------------- #
# 대표 쌍 편집 콘텐츠 (combo_tags · one_line_tip · counter_duos)
#   - 수치(승률·표본)는 절대 여기 쓰지 않는다. 모두 위 출처 응답에서 채운다.
#   - counter_duos 는 실측 매치업 승률이 아니라 NEXA 편집 관계이며 이 문서에
#     실제로 수록된 쌍 ID 만 가리킨다.
# --------------------------------------------------------------------------- #
PAIR_OVERRIDES: dict[str, dict] = {
    # ---------------- bot_duo ----------------
    "bot_duo:draven-thresh": {
        "combo_tags": ["CC 연계", "폭딜", "라인전 압박"],
        "one_line_tip": "쓰레쉬가 Q·E로 먼저 걸어주면 드레이븐이 도끼 두 대로 바로 폭딜을 넣는 라인 주도형 조합. 도끼가 떨어질 자리를 보고 그 옆에 훅을 각하면 킬각이 열립니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:jinx-braum"],
    },
    "bot_duo:draven-blitzcrank": {
        "combo_tags": ["CC 연계", "폭딜", "라인전 압박"],
        "one_line_tip": "블리츠크랭크 그랩 한 방에 드레이븐이 도끼 딜을 몰아넣는 조합. 그랩이 빠진 동안에는 무리하지 말고 상대 정글이 보이면 라인을 당겨 그랩 각을 기다리세요.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:draven-swain": {
        "combo_tags": ["CC 연계", "폭딜", "포킹"],
        "one_line_tip": "스웨인의 E로 상대를 붙잡으면 드레이븐이 딜을 쏟아붓는 구도. 스웨인이 체력을 회복하며 버텨 주니 교전을 길게 끌수록 유리합니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:draven-nautilus": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "노틸러스가 확정 CC로 붙잡고 드레이븐이 뒤에서 도끼를 꽂는 정석 공격형 조합. 노틸러스 패시브 평타부터 맞히면 상대 이탈기를 봉인할 수 있습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:jinx-braum": {
        "combo_tags": ["보호", "CC 연계", "성장 스케일링"],
        "one_line_tip": "브라움이 방패와 패시브로 징크스를 지켜주며 한타 구도를 만들어 주는 조합. 징크스가 미니건으로 패시브를 쌓으면 브라움의 평타 CC로 쉽게 이어집니다.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:missfortune-leona"],
    },
    "bot_duo:jinx-soraka": {
        "combo_tags": ["유지력", "성장 스케일링"],
        "one_line_tip": "소라카의 회복으로 초반 견제를 버티며 징크스가 무난히 성장하는 조합. 라인을 당겨 체력을 관리하고 2코어 이후 한타 딜링을 노리세요.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:samira-nautilus"],
    },
    "bot_duo:jinx-morgana": {
        "combo_tags": ["CC 연계", "보호", "성장 스케일링"],
        "one_line_tip": "모르가나의 블랙실드로 상대 CC를 막아주며 징크스가 편하게 딜을 넣는 구도. 돌진 조합을 만났을 때 블랙실드 타이밍이 핵심입니다.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:missfortune-leona"],
    },
    "bot_duo:jinx-lulu": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "룰루가 징크스를 크게 키워주며 한타에서 광역 딜을 터뜨리는 후반형 조합. 초반에는 사리다가 룰루 궁과 방어막으로 한 번에 역전하세요.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:samira-nautilus"],
    },
    "bot_duo:kogmaw-nami": {
        "combo_tags": ["유지력", "폭딜", "성장 스케일링"],
        "one_line_tip": "나미의 E 버프를 코그모가 평타에 얹어 강력한 지속딜을 넣는 조합. 나미 Q로 띄우고 E를 코그모에게 걸어주는 순서가 핵심입니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-blitzcrank"],
    },
    "bot_duo:kogmaw-lulu": {
        "combo_tags": ["보호", "유지력", "성장 스케일링"],
        "one_line_tip": "룰루의 공격 속도·보호막 버프가 코그모의 퍼센트 피해와 곱해지는 고전 조합. 코그모가 흥하면 한타 딜이 폭발하니 초반에는 안전하게 성장하세요.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:kogmaw-leona": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "레오나가 단단하게 먼저 들어가 상대를 묶어주면 코그모가 안전하게 딜을 넣는 공격형 조합. 레오나의 CC가 이어질 때 코그모가 따라붙어 킬을 가져가세요.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:jinx-soraka"],
    },
    "bot_duo:samira-nautilus": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "노틸러스가 CC로 띄우는 순간 사미라가 E로 따라붙어 궁을 터뜨리는 한타형 조합. 사미라 궁 각이 있을 때 노틸러스가 먼저 진입하세요.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:samira-rell": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "렐의 광역 CC에 사미라가 한 번에 들어가 궁극기를 꽂는 조합. 렐의 E 체인까지 맞히면 사미라가 스타일 등급을 빠르게 쌓습니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:xayah-thresh": {
        "combo_tags": ["CC 연계", "보호", "폭딜"],
        "one_line_tip": "쓰레쉬가 먼저 CC를 넣으면 자야가 깃털을 쌓아 E로 마무리하는 조합. 쓰레쉬 랜턴으로 자야의 생존까지 챙기는 것이 핵심입니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-milio"],
    },
    "bot_duo:xayah-blitzcrank": {
        "combo_tags": ["CC 연계", "폭딜", "라인전 압박"],
        "one_line_tip": "블리츠크랭크 그랩이 적중하면 자야가 W로 따라붙어 깃털을 꽂는 조합. 그랩에 이어지는 자야 E 타이밍을 맞추면 킬각이 확실해집니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:xayah-rakan": {
        "combo_tags": ["CC 연계", "보호", "폭딜"],
        "one_line_tip": "라칸의 W·궁 이니시에이트에 자야가 깃털을 쌓아 E로 폭딜을 넣는 대표 조합. 라칸이 적을 띄우는 자리에 자야가 깃털을 미리 깔아 두면 연계가 쉬워집니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-milio"],
    },
    "bot_duo:lucian-yuumi": {
        "combo_tags": ["보호", "폭딜", "라인전 압박"],
        "one_line_tip": "유미가 루시안에게 붙어 이동속도와 회복을 지원해 짧은 교전을 계속 이기게 만드는 조합. 유미가 루시안에게 붙은 상태로 Q 견제를 이어가면 라인 주도권이 커집니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:lucian-taric": {
        "combo_tags": ["CC 연계", "폭딜", "라인전 압박"],
        "one_line_tip": "타릭의 E 스턴에 루시안이 바로 대시해 딜을 넣는 초반 강한 조합. 루시안이 먼저 치고 빠지며 타릭의 스턴 각을 만들어 주세요.",
        "counter_duos": ["bot_duo:jinx-soraka", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:lucian-nami": {
        "combo_tags": ["유지력", "폭딜", "라인전 압박"],
        "one_line_tip": "나미의 E 버프와 Q 물기둥을 루시안이 대시 딜에 얹는 고전 조합. 루시안이 진입하면 나미가 E를 걸어 순간 폭딜을 넓힙니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:caitlyn-lux": {
        "combo_tags": ["포킹", "라인전 압박", "CC 연계"],
        "one_line_tip": "럭스의 Q·E 견제와 케이틀린의 긴 평타 사거리가 겹치는 포킹 조합. 럭스 Q로 묶은 뒤 케이틀린이 평타·Q를 얹으면 라인전 주도권을 크게 가져갑니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:caitlyn-morgana": {
        "combo_tags": ["CC 연계", "보호", "포킹"],
        "one_line_tip": "모르가나의 Q 속박과 케이틀린의 덫·평타가 이어지는 견제 조합. 모르가나 E로 상대 CC를 막고 케이틀린이 안전하게 포를 쌓게 해주세요.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:samira-nautilus"],
    },
    "bot_duo:caitlyn-renata": {
        "combo_tags": ["보호", "CC 연계", "포킹"],
        "one_line_tip": "레나타가 케이틀린을 보호하며 어그로를 분산하고 케이틀린이 긴 사거리로 딜을 넣는 조합. 레나타 W로 케이틀린이 교전에서 한 번 더 버티게 됩니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:jhin-senna": {
        "combo_tags": ["CC 연계", "폭딜", "성장 스케일링"],
        "one_line_tip": "세나의 속박과 진의 W·궁 연계로 먼 거리에서 한 명을 끊는 조합. 세나의 유령 낫 스택과 진의 4발 카운트 타이밍을 맞추면 라인이 편해집니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:jhin-zyra": {
        "combo_tags": ["CC 연계", "포킹", "폭딜"],
        "one_line_tip": "자이라의 식물 견제와 진의 W 속박·궁이 맞물리는 포킹형 조합. 자이라 E로 묶으면 진이 평타 4발과 W로 연계해 킬각을 만듭니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:lucian-yuumi"],
    },
    "bot_duo:jhin-karma": {
        "combo_tags": ["포킹", "라인전 압박", "폭딜"],
        "one_line_tip": "카르마의 Q 견제와 이동속도 버프로 진이 편하게 4발을 꽂는 조합. 카르마 W 속박에 맞춰 진이 W를 맞히면 연계가 좋습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:jhin-thresh": {
        "combo_tags": ["CC 연계", "폭딜", "라인전 압박"],
        "one_line_tip": "쓰레쉬의 훅에 진이 W 속박과 평타를 이어 붙이는 조합. 쓰레쉬가 적을 끌어오는 자리에 진이 W를 깔아 두면 연계가 편합니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:missfortune-leona": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "레오나가 먼저 들어가 적을 묶으면 미스 포츈이 궁으로 광역 폭딜을 쏟는 조합. 레오나 CC가 걸린 적 위에 미스 포츈 궁을 바로 겹치세요.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:jinx-braum"],
    },
    "bot_duo:sivir-leona": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "레오나의 CC 동안 시비르가 W로 튕겨내며 딜을 넣는 조합. 시비르 E(주문 보호막)로 상대 CC를 한 번 씹어내며 레오나와 함께 들어가세요.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:sivir-braum": {
        "combo_tags": ["보호", "CC 연계", "성장 스케일링"],
        "one_line_tip": "브라움의 방패와 시비르의 주문 보호막이 겹쳐 상대 견제를 쉽게 막아내는 조합. 한타에서는 시비르 궁으로 진형을 잡고 브라움이 앞라인을 세워줍니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:ashe-milio": {
        "combo_tags": ["포킹", "유지력", "보호"],
        "one_line_tip": "밀리오의 유지력과 보호로 애쉬가 안전하게 W·R 견제를 이어가는 조합. 밀리오 궁으로 상대 CC를 정화하면 애쉬가 궁 이니시를 시도하기 좋습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:ashe-janna": {
        "combo_tags": ["포킹", "보호", "유지력"],
        "one_line_tip": "잔나의 보호·이탈 지원으로 애쉬가 안전하게 W 견제와 궁 이니시를 노리는 조합. 잔나 궁으로 상대 돌진을 밀쳐내며 애쉬 궁 각을 재세요.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:ashe-lux": {
        "combo_tags": ["포킹", "CC 연계", "라인전 압박"],
        "one_line_tip": "애쉬의 W 둔화 위에 럭스 Q·E가 연달아 꽂히는 포킹 조합. 럭스 Q 속박에 애쉬 R 궁을 이어 맞히면 먼 거리에서도 킬각이 납니다.",
        "counter_duos": ["bot_duo:draven-thresh", "bot_duo:samira-nautilus"],
    },
    "bot_duo:ashe-leona": {
        "combo_tags": ["이니시에이트", "CC 연계", "포킹"],
        "one_line_tip": "레오나의 장거리 이니시에이트를 애쉬 R 궁이 이어받아 두 명을 오래 묶는 조합. 레오나 궁·애쉬 궁을 겹치면 한타 시작이 매우 강력합니다.",
        "counter_duos": ["bot_duo:jinx-braum", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:zeri-yuumi": {
        "combo_tags": ["보호", "성장 스케일링", "폭딜"],
        "one_line_tip": "유미가 제리의 이동속도를 높여 안전하게 성장시키는 후반형 조합. 제리가 E로 벽을 넘나들 때 유미가 붙어 궁·힐을 지원해 줍니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:samira-nautilus"],
    },
    "bot_duo:zeri-rell": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "렐의 이니시에이트에 제리가 번개 연쇄로 딜을 넓히는 조합. 렐이 적을 모아주면 제리 Q·W가 여러 명에게 맞습니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:zeri-nautilus": {
        "combo_tags": ["이니시에이트", "CC 연계", "성장 스케일링"],
        "one_line_tip": "노틸러스의 확정 CC에 제리가 안전하게 딜을 넣는 조합. 노틸러스가 먼저 붙잡아 주면 제리가 E로 거리를 유지하며 싸웁니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:zeri-lulu": {
        "combo_tags": ["보호", "성장 스케일링", "폭딜"],
        "one_line_tip": "룰루의 보호막과 궁으로 제리가 오래 살아남으며 후반 딜을 터뜨리는 조합. 제리 이속이 높을 때 룰루 W를 얹으면 추격과 도주가 모두 좋습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:samira-nautilus"],
    },
    "bot_duo:vayne-taric": {
        "combo_tags": ["CC 연계", "보호", "성장 스케일링"],
        "one_line_tip": "타릭의 스턴에 베인이 은화살을 쌓아 마무리하는 조합. 타릭 궁으로 베인이 한 번 더 버티며 후반 한타를 뒤집습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-milio"],
    },
    "bot_duo:vayne-milio": {
        "combo_tags": ["보호", "유지력", "성장 스케일링"],
        "one_line_tip": "밀리오의 보호와 유지력으로 베인이 안정적으로 성장하는 조합. 밀리오 궁으로 상대 CC를 정화한 뒤 베인이 Q 구르기로 각을 잡습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:draven-thresh"],
    },
    "bot_duo:twitch-lulu": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "룰루가 트위치의 은신 기습을 보호하며 후반 광역 딜을 보장하는 조합. 트위치가 궁을 켤 때 룰루 W·E를 얹으면 사거리와 생존이 모두 좋아집니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:twitch-yuumi": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "유미가 은신한 트위치에게 붙어 함께 기습하는 조합. 트위치 궁 타이밍에 유미 궁·E를 겹치면 한타에서 광역 폭딜이 나옵니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:tristana-lulu": {
        "combo_tags": ["보호", "이니시에이트", "폭딜"],
        "one_line_tip": "룰루의 보호와 버프로 트리스타나가 폭발적인 평타·폭탄 딜을 넣는 조합. 트리스타나 W로 들어가 궁을 쏠 때 룰루 궁을 함께 쓰면 안전합니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:tristana-yuumi": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "유미가 트리스타나에게 붙어 빠른 성장과 폭딜을 뒤받쳐주는 조합. 트리스타나가 W로 진입할 때 유미 궁·힐을 아끼지 말고 지켜주세요.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:kaisa-neeko": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "니코의 W 은신·궁으로 변장해 CC를 걸면 카이사가 따라붙어 패시브를 터뜨리는 조합. 니코가 적을 묶는 순간 카이사가 집중 포화로 마무리합니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:kaisa-seraphine": {
        "combo_tags": ["포킹", "보호", "유지력"],
        "one_line_tip": "세라핀의 견제·회복으로 카이사가 성장하며 아군 치유를 지원하는 조합. 세라핀 궁으로 적을 매혹하면 카이사가 W와 패시브를 꽂기 좋습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:kaisa-nautilus": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "노틸러스의 CC로 카이사가 패시브를 쌓고 마무리하는 대표 조합. 노틸러스가 적을 띄우는 동안 카이사가 Q·W로 4스택을 채우면 폭딜이 들어갑니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:kaisa-thresh": {
        "combo_tags": ["CC 연계", "보호", "폭딜"],
        "one_line_tip": "쓰레쉬의 훅·랜턴으로 카이사의 진입과 생존을 모두 챙기는 조합. 쓰레쉬가 적을 끌면 카이사 W와 평타로 패시브를 빠르게 쌓습니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:smolder-tahmkench": {
        "combo_tags": ["보호", "CC 연계", "성장 스케일링"],
        "one_line_tip": "탐 켄치가 스몰더를 삼키고 꺼내며 지켜주는 성장형 조합. 탐 켄치 Q·W CC에 스몰더가 Q·W 견제를 얹으면 초반을 버틸 수 있습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:samira-nautilus"],
    },
    "bot_duo:smolder-milio": {
        "combo_tags": ["보호", "유지력", "성장 스케일링"],
        "one_line_tip": "밀리오의 보호·유지력으로 스몰더가 꾸준히 스택을 쌓는 조합. 스몰더가 안전하게 성장할수록 225스택 이후 후반 딜이 강력해집니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:corki-blitzcrank": {
        "combo_tags": ["CC 연계", "폭딜", "포킹"],
        "one_line_tip": "블리츠크랭크 그랩에 코르키가 Q·궁·평타를 몰아넣는 조합. 블리츠가 적을 끌면 코르키가 바로 W로 거리를 좁혀 딜을 넣습니다.",
        "counter_duos": ["bot_duo:ashe-janna", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:ezreal-zyra": {
        "combo_tags": ["포킹", "CC 연계", "성장 스케일링"],
        "one_line_tip": "자이라의 식물 견제와 이즈리얼의 Q·궁 포킹이 겹치는 조합. 자이라 E 속박에 이즈리얼 Q·W를 맞히면 체력을 크게 깎습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:ezreal-lux": {
        "combo_tags": ["포킹", "라인전 압박", "성장 스케일링"],
        "one_line_tip": "럭스 Q 속박·E 견제와 이즈리얼 Q·궁이 겹치는 포킹 조합. 럭스가 묶으면 이즈리얼이 궁·평타를 얹어 마무리합니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:ezreal-karma": {
        "combo_tags": ["포킹", "보호", "라인전 압박"],
        "one_line_tip": "카르마의 Q 견제와 보호막으로 이즈리얼이 편하게 포킹하는 조합. 카르마 W 속박에 이즈리얼 Q·R을 연계하면 먼 거리에서도 딜이 들어갑니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:ezreal-brand": {
        "combo_tags": ["포킹", "폭딜", "라인전 압박"],
        "one_line_tip": "브랜드의 지속 화상 견제와 이즈리얼의 포킹이 겹치는 조합. 브랜드 스킬을 맞힌 적에게 이즈리얼 Q·궁을 얹으면 킬각이 나옵니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:aphelios-braum": {
        "combo_tags": ["보호", "CC 연계", "성장 스케일링"],
        "one_line_tip": "브라움의 방패·패시브 CC로 아펠리오스가 안전하게 성장하는 조합. 브라움 평타 CC에 아펠리오스가 무기를 맞춰 딜을 넣습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:yasuo-senna": {
        "combo_tags": ["폭딜", "라인전 압박", "성장 스케일링"],
        "one_line_tip": "세나의 속박·회복 위에 야스오가 대시로 파고들어 폭딜을 넣는 조합. 세나 W로 묶은 적에게 야스오 Q3·궁을 연결하면 킬각이 확실합니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:missfortune-leona"],
    },
    "bot_duo:yasuo-janna": {
        "combo_tags": ["CC 연계", "보호", "폭딜"],
        "one_line_tip": "잔나 Q의 띄우기로 야스오 궁 연계를 열어주는 조합. 잔나가 적을 띄우는 순간 야스오가 궁으로 따라가며 폭딜을 넣습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:yasuo-nami": {
        "combo_tags": ["CC 연계", "유지력", "폭딜"],
        "one_line_tip": "나미 Q 물기둥의 띄우기로 야스오 궁을 이어 붙이는 조합. 나미 E를 야스오에게 얹으면 대시 평타 딜이 크게 올라갑니다.",
        "counter_duos": ["bot_duo:missfortune-leona", "bot_duo:draven-thresh"],
    },
    "bot_duo:katarina-yuumi": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "유미가 카타리나에게 붙어 이동속도와 회복을 지원하며 궁 딜을 보장하는 조합. 카타리나가 궁을 돌릴 때 유미 궁·E를 함께 쓰면 한타를 쓸어버립니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:veigar-poppy": {
        "combo_tags": ["이니시에이트", "CC 연계", "포킹"],
        "one_line_tip": "뽀삐 E로 벽에 밀어 넣으면 베이가 E·W를 겹쳐 가두는 조합. 뽀삐가 먼저 적을 밀어 넣어 CC를 이어가세요.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:mel-sona": {
        "combo_tags": ["포킹", "유지력", "성장 스케일링"],
        "one_line_tip": "소나의 회복·오라로 멜이 편하게 스택을 쌓고 포킹하는 조합. 소나 궁으로 적을 묶으면 멜이 스킬을 겹쳐 넣기 좋습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:draven-thresh"],
    },
    "bot_duo:twitch-renata": {
        "combo_tags": ["보호", "폭딜", "성장 스케일링"],
        "one_line_tip": "레나타의 보호와 부활로 트위치가 한 번 더 딜할 시간을 버는 조합. 레나타 W를 트위치에게 걸고 트위치 궁 타이밍에 맞춰 싸우세요.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:ziggs-leona": {
        "combo_tags": ["이니시에이트", "CC 연계", "포킹"],
        "one_line_tip": "레오나가 적을 묶는 동안 직스가 W·Q·궁 폭딜을 넣는 조합. 레오나 CC에 맞춰 직스 W로 적을 밀어 넣거나 궁을 겹치세요.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    "bot_duo:veigar-senna": {
        "combo_tags": ["포킹", "CC 연계", "성장 스케일링"],
        "one_line_tip": "세나의 속박에 베이가 E·W를 겹치는 조합. 세나 W로 묶으면 베이가 E로 탈출을 막고 W로 폭딜을 넣습니다.",
        "counter_duos": ["bot_duo:samira-nautilus", "bot_duo:caitlyn-lux"],
    },
    "bot_duo:kalista-renata": {
        "combo_tags": ["보호", "CC 연계", "폭딜"],
        "one_line_tip": "레나타가 칼리스타를 보호하며 칼리스타가 창을 꽂아 넣는 조합. 칼리스타 궁으로 레나타를 적진에 던져 이니시를 열 수도 있습니다.",
        "counter_duos": ["bot_duo:caitlyn-lux", "bot_duo:ashe-janna"],
    },
    # ---------------- jg_mid ----------------
    "jg_mid:nocturne-ahri": {
        "combo_tags": ["CC 연계", "갱킹 합류", "글로벌 합류"],
        "one_line_tip": "녹턴 궁으로 시야를 지우고 돌진하면 아리가 E 매혹을 맞히기 쉬운 조합. 녹턴 공포에 이어 아리 E·W·Q를 겹치면 한 명을 지웁니다.",
        "counter_duos": [],
    },
    "jg_mid:jarvaniv-annie": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "자르반 EQ·궁 가둠에 애니가 궁·W 스턴을 겹치는 이니시 조합. 자르반이 적을 가두는 순간 애니가 바로 궁을 터뜨리세요.",
        "counter_duos": [],
    },
    "jg_mid:reksai-orianna": {
        "combo_tags": ["CC 연계", "갱킹 합류", "이니시에이트"],
        "one_line_tip": "렉사이의 땅굴 진입 후 띄우기에 오리아나 공이 겹치는 조합. 오리아나 E를 렉사이에게 걸어두고 렉사이 CC 순간 궁을 터뜨리세요.",
        "counter_duos": [],
    },
    "jg_mid:xinzhao-orianna": {
        "combo_tags": ["CC 연계", "갱킹 합류", "폭딜"],
        "one_line_tip": "신 짜오 E로 붙어 Q3 띄우기에 오리아나 궁이 겹치는 조합. 오리아나 공을 신 짜오에게 붙이고 진입 타이밍을 맞추세요.",
        "counter_duos": [],
    },
    "jg_mid:vi-ahri": {
        "combo_tags": ["CC 연계", "갱킹 합류", "폭딜"],
        "one_line_tip": "바이 궁 확정 돌진에 아리 E 매혹과 궁을 이어 넣는 조합. 바이가 대상을 띄우는 동안 아리 E·Q가 확정에 가깝게 들어갑니다.",
        "counter_duos": [],
    },
    "jg_mid:jarvaniv-orianna": {
        "combo_tags": ["CC 연계", "이니시에이트", "갱킹 합류"],
        "one_line_tip": "자르반 EQ·궁에 오리아나 공과 궁을 겹치는 대표 이니시 조합. 오리아나 E를 자르반에게 걸고 자르반이 들어가는 순간 오리아나 궁을 터뜨리세요.",
        "counter_duos": [],
    },
    "jg_mid:jarvaniv-yasuo": {
        "combo_tags": ["CC 연계", "폭딜", "이니시에이트"],
        "one_line_tip": "자르반 EQ 띄우기에 야스오 궁을 바로 연결하는 조합. 자르반 EQ를 맞히는 즉시 야스오가 궁으로 따라가 폭딜을 넣습니다.",
        "counter_duos": [],
    },
    "jg_mid:zac-yasuo": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "자크 E·궁 띄우기로 야스오 궁을 열어주는 조합. 자크가 여러 명을 띄우면 야스오가 궁으로 한타를 정리합니다.",
        "counter_duos": [],
    },
    "jg_mid:chogath-yasuo": {
        "combo_tags": ["CC 연계", "폭딜", "이니시에이트"],
        "one_line_tip": "초가스 Q 띄우기에 야스오 궁을 연결하는 조합. 초가스 Q·W가 적중하면 야스오가 바로 궁으로 들어갑니다.",
        "counter_duos": [],
    },
    "jg_mid:gragas-yasuo": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "그라가스 E·R로 적을 띄우면 야스오가 궁으로 따라붙는 조합. 그라가스 술통으로 적을 모아 띄운 뒤 야스오 궁을 겹치세요.",
        "counter_duos": [],
    },
    "jg_mid:sejuani-katarina": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "세주아니 CC로 적을 묶어두면 카타리나가 궁을 안전하게 돌리는 조합. 세주아니가 먼저 이니시를 열고 카타리나가 뒤에서 궁을 켜세요.",
        "counter_duos": [],
    },
    "jg_mid:sejuani-yone": {
        "combo_tags": ["CC 연계", "이니시에이트", "폭딜"],
        "one_line_tip": "세주아니 CC로 적을 묶으면 요네가 E·Q3로 따라붙어 폭딜을 넣는 조합. 세주아니가 먼저 진입해 CC를 걸고 요네가 뒤에서 합류하세요.",
        "counter_duos": [],
    },
    "jg_mid:leesin-twistedfate": {
        "combo_tags": ["글로벌 합류", "CC 연계", "갱킹 합류"],
        "one_line_tip": "트위스티드 페이트 궁으로 합류하면 리 신이 앞에서 CC로 끊는 조합. 트페 골드 카드와 리 신 Q·E를 겹치면 원거리 킬각도 나옵니다.",
        "counter_duos": [],
    },
    "jg_mid:graves-twistedfate": {
        "combo_tags": ["글로벌 합류", "폭딜", "라인전 압박"],
        "one_line_tip": "트페 궁으로 합류해 그레이브즈가 근접 폭딜을 넣는 조합. 트페 골드 카드에 그레이브즈가 바로 붙어 딜을 넣습니다.",
        "counter_duos": [],
    },
    "jg_mid:monkeyking-orianna": {
        "combo_tags": ["CC 연계", "이니시에이트", "갱킹 합류"],
        "one_line_tip": "오공 E·궁 띄우기에 오리아나 궁을 겹치는 전통 조합. 오리아나 공을 오공에게 걸고 오공이 궁으로 여러 명을 띄울 때 오리아나 궁을 켜세요.",
        "counter_duos": [],
    },
    "jg_mid:karthus-akshan": {
        "combo_tags": ["폭딜", "글로벌 합류", "갱킹 합류"],
        "one_line_tip": "카서스 궁과 아크샨 로밍으로 다른 라인까지 킬각을 보는 조합. 아크샨이 먼저 적을 묶으면 카서스가 Q·궁으로 마무리합니다.",
        "counter_duos": [],
    },
    "jg_mid:kindred-hwei": {
        "combo_tags": ["폭딜", "성장 스케일링", "갱킹 합류"],
        "one_line_tip": "킨드레드 표식 사냥과 흐웨이 견제로 정글 주도권을 잡는 조합. 킨드레드 궁 타이밍에 흐웨이 궁을 겹치면 한타 생존력이 크게 올라갑니다.",
        "counter_duos": [],
    },
    # ---------------- top_jg ----------------
    "top_jg:darius-rammus": {
        "combo_tags": ["CC 연계", "이니시에이트", "라인전 압박"],
        "one_line_tip": "람머스 도발·CC로 다리우스가 출혈을 쌓기 쉽게 만드는 조합. 람머스가 먼저 들어가 도발하면 다리우스가 E·Q로 끌어와 출혈을 터뜨립니다.",
        "counter_duos": [],
    },
    "top_jg:garen-skarner": {
        "combo_tags": ["CC 연계", "갱킹 합류", "라인전 압박"],
        "one_line_tip": "스카너 CC로 가렌이 Q·E를 맞히기 쉽게 만드는 조합. 스카너가 먼저 적을 묶으면 가렌이 Q 침묵과 E 회전을 넣습니다.",
        "counter_duos": [],
    },
    "top_jg:jax-sion": {
        "combo_tags": ["CC 연계", "이니시에이트", "성장 스케일링"],
        "one_line_tip": "사이온 궁·CC에 잭스가 E 반격을 겹치는 조합. 사이온이 먼저 들어가 띄우면 잭스가 E를 켜고 들어가 딜을 넣습니다.",
        "counter_duos": [],
    },
    "top_jg:malphite-belveth": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "말파이트 궁 이니시에이트에 벨베스가 따라붙어 폭딜을 넣는 조합. 말파이트 궁으로 여러 명을 띄우면 벨베스가 Q·E로 파고들어 마무리합니다.",
        "counter_duos": [],
    },
    "top_jg:shen-belveth": {
        "combo_tags": ["보호", "글로벌 합류", "폭딜"],
        "one_line_tip": "쉔 궁으로 벨베스의 진입을 보호하며 합류하는 조합. 벨베스가 앞에서 싸울 때 쉔이 궁으로 보호막을 주면 한타가 강해집니다.",
        "counter_duos": [],
    },
    "top_jg:pantheon-sejuani": {
        "combo_tags": ["CC 연계", "이니시에이트", "라인전 압박"],
        "one_line_tip": "판테온 W 스턴에 세주아니 CC가 이어지는 초반 강한 조합. 판테온이 먼저 스턴을 넣고 세주아니가 합류해 끊어내세요.",
        "counter_duos": [],
    },
    "top_jg:fiora-karthus": {
        "combo_tags": ["폭딜", "성장 스케일링", "라인전 압박"],
        "one_line_tip": "피오라가 탑에서 1대1을 이기고 카서스가 궁으로 다른 라인을 지원하는 조합. 피오라가 솔킬 각을 볼 때 카서스 궁으로 마무리를 챙깁니다.",
        "counter_duos": [],
    },
    "top_jg:tryndamere-sion": {
        "combo_tags": ["라인전 압박", "성장 스케일링", "CC 연계"],
        "one_line_tip": "트린다미어가 탑을 밀어 붙이고 사이온이 앞라인을 세우는 조합. 사이온 CC에 트린다미어가 따라붙어 다이브·타워 철거를 노립니다.",
        "counter_duos": [],
    },
    "top_jg:malphite-jarvaniv": {
        "combo_tags": ["이니시에이트", "CC 연계", "폭딜"],
        "one_line_tip": "자르반 EQ·궁과 말파이트 궁을 연달아 꽂는 돌진형 이니시 조합. 두 챔피언의 궁을 겹치면 상대가 탈출할 틈이 거의 없습니다.",
        "counter_duos": [],
    },
    "top_jg:renekton-elise": {
        "combo_tags": ["CC 연계", "라인전 압박", "갱킹 합류"],
        "one_line_tip": "레넥톤 W 스턴과 엘리스 E·거미 폼 폭딜을 겹치는 초반 다이브 조합. 레넥톤이 먼저 스턴을 넣으면 엘리스가 줄에 올라 동시에 들어갑니다.",
        "counter_duos": [],
    },
    "top_jg:darius-sejuani": {
        "combo_tags": ["CC 연계", "이니시에이트", "라인전 압박"],
        "one_line_tip": "세주아니 CC에 다리우스가 따라붙어 출혈을 쌓는 조합. 세주아니가 탑 갱으로 먼저 묶으면 다리우스가 E로 끌어와 딜을 넣습니다.",
        "counter_duos": [],
    },
    "top_jg:shen-sejuani": {
        "combo_tags": ["보호", "글로벌 합류", "CC 연계"],
        "one_line_tip": "세주아니가 탑 갱을 왔을 때 쉔이 E 도발로 CC를 이어가는 조합. 쉔 궁으로 다른 라인에 합류하기 전 세주아니와 탑을 먼저 정리하세요.",
        "counter_duos": [],
    },
    "top_jg:drmundo-briar": {
        "combo_tags": ["라인전 압박", "폭딜", "성장 스케일링"],
        "one_line_tip": "문도 박사가 탑에서 버티는 동안 브라이어가 정글을 장악하는 조합. 문도가 앞에서 맞아줄 때 브라이어가 뒤에서 딜을 넣습니다.",
        "counter_duos": [],
    },
    "top_jg:akali-belveth": {
        "combo_tags": ["폭딜", "성장 스케일링", "갱킹 합류"],
        "one_line_tip": "아칼리가 탑에서 딜을 넣을 때 벨베스가 합류해 폭딜을 보태는 조합. 벨베스가 먼저 껍질을 쌓으면 아칼리가 연막에서 안전하게 딜합니다.",
        "counter_duos": [],
    },
    "top_jg:kayle-shaco": {
        "combo_tags": ["성장 스케일링", "폭딜", "갱킹 합류"],
        "one_line_tip": "케일이 탑에서 성장하는 동안 샤코가 정글을 흔드는 조합. 샤코가 탑 갱을 갈 때 케일이 Q로 둔화를 걸어 마무리를 챙깁니다.",
        "counter_duos": [],
    },
    "top_jg:heimerdinger-masteryi": {
        "combo_tags": ["라인전 압박", "폭딜", "갱킹 합류"],
        "one_line_tip": "하이머딩거가 탑을 압박하며 마스터 이가 정글을 먹고 성장하는 조합. 하이머딩거 포탑이 상대를 밀어낼 때 마스터 이가 합류해 딜을 넣습니다.",
        "counter_duos": [],
    },
    "top_jg:zaahen-sejuani": {
        "combo_tags": ["이니시에이트", "CC 연계", "라인전 압박"],
        "one_line_tip": "세주아니 CC에 자헨이 합류해 딜을 넣는 조합. 세주아니가 먼저 적을 묶으면 자헨이 스킬 연계로 마무리합니다.",
        "counter_duos": [],
    },
}

# --------------------------------------------------------------------------- #
# 기본 유틸
# --------------------------------------------------------------------------- #


def is_low_sample(games) -> bool:
    """표본이 500경기 미만이면 True (미실측 games=None 은 False)."""
    return games is not None and games < LOW_SAMPLE_GAMES


def tier_for(synergy_delta):
    """실측 Synergy Delta(d1) 를 NEXA 편집 구간으로 분류한다. 미실측이면 None."""
    if synergy_delta is None:
        return None
    if synergy_delta >= 3.0:
        return "OP"
    if synergy_delta >= 2.0:
        return "1"
    if synergy_delta >= 1.0:
        return "2"
    return "3"


def lolalytics_slug(champion_id: str) -> str:
    """Data Dragon 챔피언 ID → LoLalytics URL 슬러그 (MonkeyKing 만 wukong)."""
    if champion_id == "MonkeyKing":
        return "wukong"
    return re.sub(r"[^a-z0-9]", "", champion_id.lower())


def ddragon_icon_url(version: str, champion_id: str) -> str:
    return DD_CDN.format(version=version, champ=champion_id)


def pair_id_for(pair_type: str, champ_a: str, champ_b: str) -> str:
    return f"{pair_type}:{champ_a.lower()}-{champ_b.lower()}"


def primary_role(champion: dict) -> str:
    """솔로 스냅샷 playRate 최대 포지션. playRate 가 전부 비면 ROLE_FALLBACK."""
    rates = champion.get("playRate") or {}
    known = {k: (v or 0) for k, v in rates.items() if (v or 0) > 0}
    if known:
        return max(known, key=lambda k: known[k])
    return ROLE_FALLBACK.get(champion["id"], "MIDDLE")


def champion_traits(champion_id: str, role: str, dd_tags: list[str]) -> list[str]:
    """챔피언 1명의 편집 특성 태그(역할 순으로 정렬, 중복 없음)."""
    raw: set[str] = set()
    if champion_id in CC_ENGAGE:
        raw.add("CC 연계")
    if champion_id in INITIATOR:
        raw.add("이니시에이트")
    if champion_id in PROTECT:
        raw.add("보호")
    if champion_id in SUSTAIN:
        raw.add("유지력")
    if champion_id in POKE:
        raw.add("포킹")
    if champion_id in GLOBAL:
        raw.add("글로벌 합류")
    if champion_id in SCALING:
        raw.add("성장 스케일링")
    if champion_id in LANE_PRESSURE:
        raw.add("라인전 압박")
    if role == "JUNGLE":
        raw.add("갱킹 합류")
    if "Marksman" in dd_tags or "Assassin" in dd_tags:
        raw.add("폭딜")
    if role == "TOP" and ("Fighter" in dd_tags or "Tank" in dd_tags):
        raw.add("라인전 압박")
    if role == "BOTTOM" and ("Fighter" in dd_tags or "Assassin" in dd_tags):
        raw.add("폭딜")
        raw.add("라인전 압박")
    if not raw:
        raw.add("라인전 압박")
    order = ROLE_TRAIT_ORDER[role]
    return sorted(raw, key=lambda t: (order.index(t) if t in order else 99, t))


def compose_combo_tags(pair_type: str, a: str, b: str, traits: dict[str, list[str]]) -> list[str]:
    """두 챔피언의 특성을 번갈아 합쳐 조합 태그를 만든다 (최대 MAX_TAGS)."""
    sides = (b, a) if pair_type == "bot_duo" else (a, b)
    merged: list[str] = []
    for depth in range(3):
        for side in sides:
            seq = traits.get(side, [])
            if depth < len(seq) and seq[depth] not in merged:
                merged.append(seq[depth])
    if not merged:
        merged = ["라인전 압박"]
    return merged[:MAX_TAGS]


_TIP_VARIANTS = {
    "bot_duo_cc": (
        "{b_iga} CC를 걸어 각을 만들면 {a_iga} 바로 따라붙어 딜을 넣는 2대2 조합. 상대 도주기가 빠진 순간 {b}의 선진입을 노리자.",
        "{b}의 CC 적중에 맞춰 {a_iga} 폭딜을 얹는 구도. 라인을 살짝 당겨 두고 {b}의 진입 각을 기다리면 킬각이 열린다.",
        "CC가 들어가는 순간 {a_iga} 뒤에서 마무리하는 구성. 시야가 확보된 쪽에서 {b}의 CC를 먼저 맞히는 게 핵심.",
    ),
    "bot_duo_protect": (
        "{b}의 보호·유지력으로 {a_iga} 안전하게 성장하는 조합. 무리한 교전보다 라인을 지키며 2코어 타이밍을 노리자.",
        "{a_iga} 딜을 쌓는 동안 {b_iga} 체력과 CC기를 받쳐 주는 구도. 상대 정글 위치를 보고 안전하게 성장한 뒤 한타에서 힘을 발휘한다.",
    ),
    "bot_duo_poke": (
        "{b}의 견제로 상대 체력을 깎아 두고 {a_iga} 마무리하는 조합. 긴 사거리 스킬을 맞히며 라인 주도권을 잡자.",
        "{b}의 포킹이 강해 상대가 라인에 붙기 어려운 구도. 체력 차이를 벌린 뒤 다이브·용 싸움으로 이어 가자.",
    ),
    "bot_duo_default": (
        "{a_iga}와 {b}의 2대2 교전 합이 좋은 조합. 상대 도주기가 빠진 쪽을 먼저 노리고 시야를 확보한 뒤 교전하자.",
        "{a}가 딜을 넣고 {b_iga} 각을 보조하는 구도. 상대 스펠이 빠진 순간 웨이브를 밀어 넣으며 교전을 걸자.",
    ),
    "jg_mid_global": (
        "{a_iga}와 {b}의 합류기로 다른 라인까지 압박을 넓히는 조합. 궁극기 쿨이 돌 때마다 사이드 개입 각을 보자.",
        "합류기 타이밍에 맞춰 미드 이득을 다른 라인으로 옮기는 조합. 먼저 합류하는 쪽의 궁 쿨을 기준으로 다음 개입을 잡자.",
    ),
    "jg_mid_cc": (
        "정글의 진입에 미드가 먼저 합류해 CC를 겹쳐 2대1로 끊는 조합. 미드 라인을 밀어 둔 상태에서 갱 각을 만들자.",
        "CC가 걸린 순간 미드–정글이 함께 스킬을 넣는 갱킹 중심 조합. 미드 주도권이 있을 때 정글 시야를 함께 장악하자.",
    ),
    "jg_mid_burst": (
        "정글과 미드의 순간 폭딜이 겹쳐 2대1에서 한 명을 빠르게 끊는 조합. 상대 스펠이 빠진 것을 확인하고 들어가자.",
        "{a_iga} 각을 열면 {b_iga} 바로 스킬을 겹쳐 넣는 조합. 미드 라인을 먼저 정리한 뒤 정글 교전을 걸자.",
    ),
    "jg_mid_default": (
        "{a}의 갱킹과 {b}의 라인 주도권이 맞물리는 조합. 6레벨 타이밍 합동 플레이로 미드–정글 주도권을 굳히자.",
        "{a_iga}와 {b}가 함께 미드–정글 시야를 잡으며 교전을 여는 조합. 상대 정글의 위치를 확인하고 먼저 합류하자.",
    ),
    "top_jg_cc": (
        "먼저 CC로 묶는 쪽에 다른 쪽이 합류해 다이브·갱킹으로 킬을 따는 조합. 탑 라인을 밀어 둔 채 6레벨 이후 다이브 각을 노리자.",
        "{a_iga}와 {b} 중 먼저 들어가는 쪽의 CC에 다른 쪽이 맞춰 합류하는 조합. 탑 웨이브를 밀어 넣은 뒤 다이브 각을 재자.",
    ),
    "top_jg_global": (
        "{a_iga}와 {b}의 합류기로 다른 라인까지 압박을 넓히는 조합. 궁극기 쿨이 돌 때마다 사이드 개입 각을 보자.",
        "합류기 타이밍에 맞춰 탑 이득을 다른 라인으로 옮기는 조합. 먼저 합류하는 쪽의 궁 쿨을 기준으로 다음 개입을 잡자.",
    ),
    "top_jg_scaling": (
        "후반 성장을 노리는 쪽이 힘을 키우는 동안 앞라인·시야를 맡는 쪽이 버텨 주는 조합. 상대 정글의 개입을 시야로 막고 후반 교전을 준비하자.",
        "탑에서 성장하는 챔피언에게 정글이 시간을 벌어 주는 조합. 초반 다이브를 막고 2코어 타이밍 한타를 노리자.",
    ),
    "top_jg_default": (
        "{a_iga} 탑에서 라인을 밀어 두면 {b_iga} 다이브·역갱으로 스노우볼을 굴리는 조합. 6레벨 전 견제를 넘긴 뒤 합류 각을 노리자.",
        "{a_iga}와 {b}의 탑–정글 합이 좋은 조합. 상대 정글 위치를 확인하고 먼저 합류해 2대1을 만들자.",
    ),
}


def _has_batchim(text: str) -> bool:
    """마지막 글자에 받침이 있는지(한글 음절 기준)."""
    if not text:
        return False
    ch = text.strip()[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return False


def with_iga(name: str) -> str:
    return name + ("이" if _has_batchim(name) else "가")


def with_gwa(name: str) -> str:
    return name + ("과" if _has_batchim(name) else "와")


def _stable_index(seed: str, size: int) -> int:
    return sum(ord(ch) for ch in seed) % size


def derive_combo_tags(pair_type: str, a: str, b: str, traits: dict[str, list[str]]) -> list[str]:
    return compose_combo_tags(pair_type, a, b, traits)


def derive_tip(pair_type: str, a_ko: str, b_ko: str, tags: list[str], seed: str) -> str:
    """편집 오버라이드가 없는 쌍의 1줄 운영 팁(역할·태그 기반 템플릿)."""
    tagset = set(tags)
    if pair_type == "bot_duo":
        if "이니시에이트" in tagset or "CC 연계" in tagset:
            key = "bot_duo_cc"
        elif "보호" in tagset or "유지력" in tagset:
            key = "bot_duo_protect"
        elif "포킹" in tagset:
            key = "bot_duo_poke"
        else:
            key = "bot_duo_default"
    elif pair_type == "jg_mid":
        if "글로벌 합류" in tagset:
            key = "jg_mid_global"
        elif "CC 연계" in tagset or "이니시에이트" in tagset:
            key = "jg_mid_cc"
        elif "폭딜" in tagset:
            key = "jg_mid_burst"
        else:
            key = "jg_mid_default"
    else:
        if "이니시에이트" in tagset or "CC 연계" in tagset:
            key = "top_jg_cc"
        elif "글로벌 합류" in tagset:
            key = "top_jg_global"
        elif "성장 스케일링" in tagset:
            key = "top_jg_scaling"
        else:
            key = "top_jg_default"
    variants = _TIP_VARIANTS[key]
    text = variants[_stable_index(seed, len(variants))]
    return text.format(a=a_ko, b=b_ko, a_iga=with_iga(a_ko), b_iga=with_iga(b_ko),
                       a_gwa=with_gwa(a_ko), b_gwa=with_gwa(b_ko))


# --------------------------------------------------------------------------- #
# LoLalytics 조회 (build-team)
# --------------------------------------------------------------------------- #


def api_url(champion_id: str, role: str, patch: str) -> str:
    slug = lolalytics_slug(champion_id)
    lane = LOLALYTICS_LANE[role]
    return (f"{API_BASE}?ep=build-team&v=1&patch={patch}&c={slug}&lane={lane}"
            f"&tier={TIER_BRACKET}&queue={QUEUE}&region={REGION}")


def page_url(champion_id: str, role: str) -> str:
    return PAGE_TEMPLATE.format(slug=lolalytics_slug(champion_id), lane=LOLALYTICS_LANE[role])


def fetch_team(champion_id: str, role: str, patch: str, timeout: int = 30) -> dict:
    """LoLalytics build-team 응답 1건(챔피언×주 포지션)을 조회한다."""
    slug = lolalytics_slug(champion_id)
    req = urllib.request.Request(
        api_url(champion_id, role, patch),
        headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Referer": page_url(champion_id, role),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("team"), dict):
        raise ValueError(f"LoLalytics 응답에 team 데이터가 없습니다: {champion_id}/{role} ({payload})")
    return payload


def load_responses(snapshot: dict, *, cache_dir: Path | None = None,
                   online: bool = True, delay: float = 0.2) -> dict[str, dict]:
    """챔피언별 주 포지션 응답을 모은다. cache_dir 가 있으면 읽고/저장한다."""
    patch = snapshot["patch"]
    responses: dict[str, dict] = {}
    for idx, champ in enumerate(snapshot["champions"], 1):
        cid = champ["id"]
        role = primary_role(champ)
        cache_path = (cache_dir / f"{cid}.json") if cache_dir else None
        cached = None
        if cache_path and cache_path.is_file():
            try:
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                if payload.get("champion") == cid and payload.get("lane") == role and isinstance(
                    (payload.get("data") or {}).get("team"), dict
                ):
                    cached = payload["data"]
            except (OSError, ValueError):
                cached = None
        if cached is not None:
            responses[cid] = {"lane": role, "team": cached["team"]}
            continue
        if not online:
            raise RuntimeError(f"오프라인인데 캐시 응답이 없습니다: {cid} ({role})")
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                data = fetch_team(cid, role, patch)
                last_exc = None
                break
            except (urllib.error.URLError, ValueError, TimeoutError, OSError) as exc:
                last_exc = exc
                time.sleep(1.5 + attempt * 2)
        if last_exc is not None:
            raise RuntimeError(f"LoLalytics 조회 실패 {cid}/{role}: {last_exc}") from last_exc
        responses[cid] = {"lane": role, "team": data["team"]}
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(
                json.dumps({"champion": cid, "lane": role,
                            "requested_at": datetime.now(KST).isoformat(timespec="seconds"),
                            "data": data}, ensure_ascii=False),
                encoding="utf-8",
            )
        if idx % 25 == 0:
            print(f"[duo-synergy] 조회 {idx}/{len(snapshot['champions'])} …", flush=True)
        if delay:
            time.sleep(delay)
    return responses


# --------------------------------------------------------------------------- #
# 데이터 조립
# --------------------------------------------------------------------------- #


def _pair_identity(pair_type: str, me: str, my_role: str, partner: str) -> tuple[str, str]:
    """쌍 유형의 포지션 순서(champ_a → champ_b)에 맞춘 (a_id, b_id)."""
    role_a, _ = PAIR_ROLES[pair_type]
    return (me, partner) if my_role == role_a else (partner, me)


def _iter_candidates(champion_id: str, role: str, team: dict, by_num: dict[int, str]):
    """응답 1건에서 3개 듀오 유형에 해당하는 파트너 행만 뽑는다."""
    for team_key, partner_role, pair_type in PAIR_SLOTS[role]:
        for row in team.get(team_key) or []:
            if not isinstance(row, list) or len(row) < 6:
                continue
            try:
                num_id, wr, d1, d2, pr, games = (int(row[0]), float(row[1]), float(row[2]),
                                                 float(row[3]), float(row[4]), int(row[5]))
            except (TypeError, ValueError):
                continue
            partner = by_num.get(num_id)
            if not partner or partner == champion_id:
                continue
            a_id, b_id = _pair_identity(pair_type, champion_id, role, partner)
            yield {
                "pair_id": pair_id_for(pair_type, a_id, b_id),
                "pair_type": pair_type,
                "a": a_id,
                "b": b_id,
                "wr": wr,
                "d1": d1,
                "d2": d2,
                "pr": pr,
                "games": games,
                "source_champion": champion_id,
                "source_role": role,
            }


def _canonical(candidates: list[dict]) -> dict:
    """같은 쌍이 양쪽 응답에 있으면 표본이 큰 쪽(동률이면 champ_a 쪽)을 대표값으로 쓴다."""
    return sorted(candidates, key=lambda c: (-c["games"], 0 if c["source_champion"] == c["a"] else 1,
                                             c["source_champion"]))[0]


def _select_top3(responses: dict[str, dict], snapshot: dict, by_num: dict[int, str]) -> dict[str, list[dict]]:
    """챔피언별 주 포지션 응답에서 상위 TOP_N 파트너를 고른다."""
    selected: dict[str, list[dict]] = {}
    for champ in snapshot["champions"]:
        cid = champ["id"]
        resp = responses.get(cid)
        if not resp:
            continue
        role = resp["lane"]
        cands = [c for c in _iter_candidates(cid, role, resp["team"], by_num)
                 if c["games"] >= MIN_GAMES and c["pr"] >= MIN_PICK_RATE]
        cands.sort(key=lambda c: (-c["d2"], -c["games"], c["pair_id"]))
        for cand in cands[:TOP_N]:
            selected.setdefault(cand["pair_id"], []).append(cand)
    return selected


def _find_iconic(pid: str, snapshot: dict, responses: dict[str, dict],
                 by_num: dict[int, str]) -> list[dict]:
    """대표 전통 조합의 실측 행을 응답들에서 찾는다(없으면 빈 목록 → unverified 처리)."""
    found: list[dict] = []
    for champ in snapshot["champions"]:
        cid = champ["id"]
        resp = responses.get(cid)
        if not resp:
            continue
        for cand in _iter_candidates(cid, resp["lane"], resp["team"], by_num):
            if cand["pair_id"] == pid:
                found.append(cand)
    return found


def build_dataset(snapshot: dict, responses: dict[str, dict], *, checked_at: str,
                  generated_at: str | None = None,
                  iconic_pairs: tuple[str, ...] = ICONIC_PAIRS,
                  overrides: dict[str, dict] | None = None) -> dict:
    """응답 → duo-synergy SSOT 문서. (순수 함수 — 네트워크를 쓰지 않는다.)"""
    overrides = PAIR_OVERRIDES if overrides is None else overrides
    version = snapshot["version"]
    patch = snapshot["patch"]
    by_id = {c["id"]: c for c in snapshot["champions"]}
    by_num = {int(c["numId"]): c["id"] for c in snapshot["champions"]}
    ko = {c["id"]: c["name"] for c in snapshot["champions"]}
    roles = {c["id"]: primary_role(c) for c in snapshot["champions"]}
    traits = {cid: champion_traits(cid, roles[cid], by_id[cid].get("tags", [])) for cid in by_id}

    selected = _select_top3(responses, snapshot, by_num)
    canonical: dict[str, dict] = {pid: _canonical(cands) for pid, cands in selected.items()}
    iconic_found: set[str] = set()
    for pid in iconic_pairs:
        if pid in canonical:
            continue
        cands = _find_iconic(pid, snapshot, responses, by_num)
        if cands:
            canonical[pid] = _canonical(cands)
            iconic_found.add(pid)

    # 같은 두 챔피언이 포지션을 바꿔 서로 다른 쌍 유형에 동시에 잡히면(예: 사이온 정글+제드 미드 /
    # 사이온 탑+제드 정글) 표본이 큰 한 쌍만 남긴다 — A+B/B+A·유형 교차 중복 모두 0건 보장.
    type_rank0 = {t: i for i, t in enumerate(PAIR_TYPE_ORDER)}
    dropped: set[str] = set()
    by_champ_set: dict[frozenset, str] = {}
    for pid in sorted(canonical, key=lambda p: (-canonical[p]["games"],
                                                 type_rank0[canonical[p]["pair_type"]], p)):
        row = canonical[pid]
        key = frozenset((row["a"], row["b"]))
        if key in by_champ_set:
            dropped.add(pid)
            continue
        by_champ_set[key] = pid
    for pid in dropped:
        canonical.pop(pid, None)
        iconic_found.discard(pid)

    # 중복 제거로 파트너가 3명 미만이 된 챔피언은 같은 응답의 다음 후보로 채운다(최대 TOP_N).
    partner_count: dict[str, int] = {c["id"]: 0 for c in snapshot["champions"]}
    for row in canonical.values():
        partner_count[row["a"]] = partner_count.get(row["a"], 0) + 1
        partner_count[row["b"]] = partner_count.get(row["b"], 0) + 1
    for champ in snapshot["champions"]:
        cid = champ["id"]
        if partner_count.get(cid, 0) >= TOP_N:
            continue
        resp = responses.get(cid)
        if not resp:
            continue
        cands = [c for c in _iter_candidates(cid, resp["lane"], resp["team"], by_num)
                 if c["games"] >= MIN_GAMES and c["pr"] >= MIN_PICK_RATE]
        cands.sort(key=lambda c: (-c["d2"], -c["games"], c["pair_id"]))
        for cand in cands:
            if partner_count.get(cid, 0) >= TOP_N:
                break
            if cand["pair_id"] in canonical:
                continue
            key = frozenset((cand["a"], cand["b"]))
            if key in by_champ_set:
                continue
            canonical[cand["pair_id"]] = cand
            by_champ_set[key] = cand["pair_id"]
            partner_count[cand["a"]] = partner_count.get(cand["a"], 0) + 1
            partner_count[cand["b"]] = partner_count.get(cand["b"], 0) + 1

    duos: list[dict] = []
    for pid, row in canonical.items():
        pair_type, a, b = row["pair_type"], row["a"], row["b"]
        role_a, role_b = PAIR_ROLES[pair_type]
        override = overrides.get(pid, {})
        tags = list(override.get("combo_tags") or derive_combo_tags(pair_type, a, b, traits))
        tip = override.get("one_line_tip") or derive_tip(pair_type, ko[a], ko[b], tags, pid)
        counters = list(override.get("counter_duos") or [])
        src = row["source_champion"]
        src_role = row["source_role"]
        duos.append({
            "id": pid,
            "pair_type": pair_type,
            "champ_a": {"id": a, "ko": ko[a], "role": role_a,
                        "icon_url": ddragon_icon_url(version, a)},
            "champ_b": {"id": b, "ko": ko[b], "role": role_b,
                        "icon_url": ddragon_icon_url(version, b)},
            "tier": tier_for(row["d1"]),
            "synergy_score": row["d2"],
            "duo_win_rate": row["wr"],
            "synergy_delta": row["d1"],
            "pick_rate": row["pr"],
            "games": row["games"],
            "gold_diff_15": None,
            "combo_tags": tags,
            "one_line_tip": tip,
            "counter_duos": counters,
            "patch": patch,
            "tier_bracket": TIER_BRACKET,
            "source_url": page_url(src, src_role),
            "status": "verified",
            "low_sample": is_low_sample(row["games"]),
            "source_champion": src,
            "source_lane": src_role,
            "selection": "editorial_iconic" if pid in iconic_found else "champion_top3",
        })

    # 대표 조합(오버라이드·전통 조합)이 어떤 이유로든 응답에 없으면 unverified 로 남긴다.
    have = {d["id"] for d in duos}
    for pid in list(iconic_pairs) + list(overrides):
        if pid in have or pid in dropped:
            continue
        try:
            pair_type, rest = pid.split(":", 1)
            a_slug, b_slug = rest.split("-", 1)
        except ValueError:
            continue
        # 슬러그(champ id 소문자) → 실제 챔피언 id 복원
        by_slug = {c["id"].lower(): c["id"] for c in snapshot["champions"]}
        a = by_slug.get(a_slug.replace("-", ""))
        b = by_slug.get(b_slug.replace("-", ""))
        if not a or not b or pair_type not in PAIR_ROLES:
            continue
        role_a, role_b = PAIR_ROLES[pair_type]
        override = overrides.get(pid, {})
        tags = list(override.get("combo_tags") or derive_combo_tags(pair_type, a, b, traits))
        tip = override.get("one_line_tip") or derive_tip(pair_type, ko[a], ko[b], tags, pid)
        duos.append({
            "id": pid, "pair_type": pair_type,
            "champ_a": {"id": a, "ko": ko[a], "role": role_a,
                        "icon_url": ddragon_icon_url(version, a)},
            "champ_b": {"id": b, "ko": ko[b], "role": role_b,
                        "icon_url": ddragon_icon_url(version, b)},
            "tier": None, "synergy_score": None, "duo_win_rate": None,
            "synergy_delta": None, "pick_rate": None, "games": None,
            "gold_diff_15": None,
            "combo_tags": tags, "one_line_tip": tip,
            "counter_duos": list(override.get("counter_duos") or []),
            "patch": patch, "tier_bracket": TIER_BRACKET, "source_url": None,
            "status": "unverified", "low_sample": False,
            "source_champion": None, "source_lane": None,
            "selection": "editorial_iconic" if pid in iconic_pairs else "champion_top3",
        })
        have.add(pid)

    type_rank = {t: i for i, t in enumerate(PAIR_TYPE_ORDER)}
    duos.sort(key=lambda d: (type_rank[d["pair_type"]],
                            -(d["synergy_score"] if d["synergy_score"] is not None else -99),
                            -(d["games"] or 0), d["id"]))

    reverse_index = build_reverse_index(duos, snapshot)
    counts = {
        "total": len(duos),
        "verified": sum(1 for d in duos if d["status"] == "verified"),
        "unverified": sum(1 for d in duos if d["status"] == "unverified"),
        "low_sample": sum(1 for d in duos if d["low_sample"]),
        "with_counters": sum(1 for d in duos if d["counter_duos"]),
        "by_pair_type": {t: sum(1 for d in duos if d["pair_type"] == t) for t in PAIR_TYPE_ORDER},
        "champions_indexed": len(reverse_index),
        "champions_with_3_partners": sum(
            1 for v in reverse_index.values() if len(v["top_duo_partners"]) == TOP_N),
    }
    generated_at = generated_at or datetime.now(KST).isoformat(timespec="seconds")
    return {
        "schema_version": "1.0",
        "game": "lol",
        "mode": "ranked-solo",
        "mode_ko": "솔로 랭크",
        "kind": "duo-synergy-ssot",
        "patch": patch,
        "ddragon_version": version,
        "checked_at": checked_at,
        "generated_at": generated_at,
        "tier_bracket": TIER_BRACKET,
        "tier_bracket_ko": "에메랄드+ (전 지역)",
        "queue": QUEUE,
        "region": REGION,
        "source": {
            "name": "LoLalytics",
            "homepage": "https://lolalytics.com/",
            "api_endpoint": (f"{API_BASE}?ep=build-team&v=1&patch={patch}"
                             "&c={champion}&lane={lane}&tier=emerald_plus&queue=420&region=all"),
            "page_url_template": PAGE_TEMPLATE,
            "verified_at": checked_at,
            "metrics": {
                "duo_win_rate": "wr — 두 챔피언이 같은 팀일 때의 실제 승률(%)",
                "synergy_delta": "d1 (Synergy Delta) — 함께 뛴 승률 − 두 챔피언 각자 승률의 평균 [%p]",
                "synergy_score": "d2 (Normalised Synergy Delta) — 함께 뛴 승률 − 정규화 기대 승률 [%p]. 이 문서의 대표 시너지 점수",
                "pick_rate": "pr — source_champion 의 해당 포지션 경기 중 이 파트너가 함께한 비중(%)",
                "games": "n — 두 챔피언이 함께 뛴 표본 경기 수",
                "gold_diff_15": "출처 build-team 응답에 없어 모든 항목 null (미실측)",
            },
            "notes": ("2026-12-27 KST 에 lolalytics.com 공개 통계 API(ep=build-team)를 챔피언 173명 × 주 포지션으로 "
                      "직접 조회한 값만 기록했다. 패치 16.24 · 에메랄드+ · 랭크 솔로/듀오(queue 420) · 전 지역(all)."),
        },
        "pair_types": {
            t: {"ko": PAIR_TYPE_KO[t], "roles": list(PAIR_ROLES[t])} for t in PAIR_TYPE_ORDER
        },
        "combo_tag_vocab": list(COMBO_TAG_VOCAB),
        "selection_rule": (
            f"각 챔피언의 주 포지션(솔로 스냅샷 playRate 최대, 없으면 ROLE_FALLBACK) 응답에서 "
            f"games >= {MIN_GAMES} · pick_rate >= {MIN_PICK_RATE}% 인 파트너를 "
            "synergy_score(Normalised Synergy Delta) 내림차순 → games 내림차순으로 상위 3명 선정, "
            "그 합집합에 대표 전통 조합(ICONIC_PAIRS)을 더한다. 같은 쌍이 양쪽 응답에 있으면 표본이 큰 쪽을 대표값으로 쓰고, "
            "같은 두 챔피언이 포지션을 바꿔 다른 쌍 유형에도 잡히면 표본이 큰 한 쌍만 남긴다."
        ),
        "tier_rule": (
            "tier 는 출처가 주는 값이 아니라 실측 synergy_delta(d1) 구간을 NEXA 가 편집 분류한 것이다: "
            "OP ≥ +3.0%p · 1 ≥ +2.0%p · 2 ≥ +1.0%p · 3 < +1.0%p (미실측이면 null)."
        ),
        "iconic_pairs": list(iconic_pairs),
        "counts": counts,
        "duos": duos,
        "champion_reverse_index": reverse_index,
        "note": (
            "status=verified 항목의 수치는 전부 LoLalytics 실측이다(추측 0). combo_tags·one_line_tip·"
            "counter_duos 는 NEXA 편집 내용이며, counter_duos 는 실측 매치업 승률이 아니라 이 문서에 실재하는 쌍 ID 만 "
            "가리키는 편집 관계다. data/lol/solo-snapshot.json 챔피언 객체에는 top_duo_partners 를 넣지 않는다 — "
            "tests/lol_solo/test_lol_solo.py 의 `assert \"win\" not in json.dumps(snap[\"champions\"][0])` 와 충돌하기 때문. "
            "대신 이 문서의 champion_reverse_index 가 챔피언별 top_duo_partners(최대 3명)를 제공한다."
        ),
    }


def build_reverse_index(duos: list[dict], snapshot: dict) -> dict:
    """duos[] 에서 챔피언별 top_duo_partners(최대 3명) 역인덱스를 만든다."""
    ko = {c["id"]: c["name"] for c in snapshot["champions"]}
    roles = {c["id"]: primary_role(c) for c in snapshot["champions"]}
    buckets: dict[str, list[dict]] = {c["id"]: [] for c in snapshot["champions"]}
    for d in duos:
        a, b = d["champ_a"], d["champ_b"]
        for me, other in ((a, b), (b, a)):
            if me["id"] not in buckets:
                continue
            buckets[me["id"]].append({
                "pair_id": d["id"],
                "champ_id": other["id"],
                "ko": other["ko"],
                "role": other["role"],
                "duo_win_rate": d["duo_win_rate"],
                "synergy_delta": d["synergy_delta"],
                "games": d["games"],
                "status": d["status"],
                "_score": d["synergy_score"],
            })
    index: dict[str, dict] = {}
    for cid in buckets:
        items = buckets[cid]
        items.sort(key=lambda x: (
            0 if x["status"] == "verified" else 1,
            -(x["_score"] if x["_score"] is not None else -1e9),
            -(x["games"] if x["games"] is not None else -1),
            x["champ_id"],
        ))
        partners = []
        for it in items[:TOP_N]:
            it = dict(it)
            it.pop("_score", None)
            partners.append(it)
        index[cid] = {
            "champ_id": cid,
            "ko": ko[cid],
            "primary_role": roles[cid],
            "top_duo_partners": partners,
        }
    return index


# --------------------------------------------------------------------------- #
# 검증
# --------------------------------------------------------------------------- #

TOP_LEVEL_KEYS = ("schema_version", "game", "mode", "kind", "patch", "ddragon_version",
                  "checked_at", "tier_bracket", "source", "counts", "duos",
                  "champion_reverse_index")
DUO_REQUIRED_KEYS = ("id", "pair_type", "champ_a", "champ_b", "tier", "synergy_score",
                     "duo_win_rate", "synergy_delta", "pick_rate", "games", "gold_diff_15",
                     "combo_tags", "one_line_tip", "counter_duos", "patch", "tier_bracket",
                     "source_url", "status", "low_sample")
NUMERIC_FIELDS = ("synergy_score", "duo_win_rate", "synergy_delta", "pick_rate", "games")
PARTNER_KEYS = ("pair_id", "champ_id", "role", "duo_win_rate", "synergy_delta", "games", "status")


def validate_document(doc: dict, snapshot: dict) -> list[str]:
    """duo-synergy 문서가 스키마·무결성·미실측 규칙을 지키는지 검사한다."""
    problems: list[str] = []
    if not isinstance(doc, dict):
        return ["최상위가 객체가 아닙니다"]
    for key in TOP_LEVEL_KEYS:
        if key not in doc:
            problems.append(f"최상위 키 누락: {key}")
    if problems:
        return problems
    champs = snapshot.get("champions") or []
    ids = {c["id"] for c in champs}
    ko = {c["id"]: c["name"] for c in champs}
    if len(ids) != int(snapshot.get("champion_count") or len(ids)):
        problems.append(f"챔피언 수가 스냅샷 champion_count 와 다릅니다: {len(ids)} != {snapshot.get('champion_count')}")
    if doc.get("patch") != snapshot.get("patch"):
        problems.append(f"patch 불일치: {doc.get('patch')} != {snapshot.get('patch')}")
    if doc.get("ddragon_version") != snapshot.get("version"):
        problems.append("ddragon_version 이 솔로 스냅샷 version 과 다릅니다")
    if doc.get("tier_bracket") != TIER_BRACKET:
        problems.append(f"tier_bracket 이 {TIER_BRACKET} 이 아닙니다")
    duos = doc.get("duos")
    if not isinstance(duos, list) or not duos:
        return problems + ["duos[] 가 비어 있습니다"]
    version = doc["ddragon_version"]
    seen_ids: set[str] = set()
    seen_pairs: dict[frozenset, str] = {}
    for i, d in enumerate(duos):
        where = d.get("id") if isinstance(d, dict) else f"duos[{i}]"
        if not isinstance(d, dict):
            problems.append(f"duos[{i}] 가 객체가 아닙니다")
            continue
        for key in DUO_REQUIRED_KEYS:
            if key not in d:
                problems.append(f"{where}: 필수 키 누락 {key}")
        if any(k not in d for k in ("id", "pair_type", "champ_a", "champ_b")):
            continue
        pt = d["pair_type"]
        a, b = d["champ_a"], d["champ_b"]
        if pt not in PAIR_ROLES:
            problems.append(f"{where}: 알 수 없는 pair_type {pt}")
            continue
        if not all(k in a for k in ("id", "ko", "role", "icon_url")) or not all(
                k in b for k in ("id", "ko", "role", "icon_url")):
            problems.append(f"{where}: champ_a/champ_b 필수 키 누락")
            continue
        if a["id"] not in ids or b["id"] not in ids:
            problems.append(f"{where}: 솔로 스냅샷에 없는 챔피언 ID {a['id']}/{b['id']}")
            continue
        if a["id"] == b["id"]:
            problems.append(f"{where}: 같은 챔피언끼리 쌍")
        if a["role"] != PAIR_ROLES[pt][0] or b["role"] != PAIR_ROLES[pt][1]:
            problems.append(f"{where}: 포지션 순서 위반 {a['role']}+{b['role']} ({pt})")
        expect_id = pair_id_for(pt, a["id"], b["id"])
        if d["id"] != expect_id:
            problems.append(f"{where}: id 규약 불일치 (기대 {expect_id})")
        if d["id"] in seen_ids:
            problems.append(f"{where}: 중복 id")
        seen_ids.add(d["id"])
        pair_key = frozenset((a["id"], b["id"]))
        if pair_key in seen_pairs:
            problems.append(f"{where}: 중복 페어 (A+B/B+A·유형 교차 포함) {seen_pairs[pair_key]}")
        seen_pairs[pair_key] = d["id"]
        if a["ko"] != ko[a["id"]] or b["ko"] != ko[b["id"]]:
            problems.append(f"{where}: 한국어 이름이 솔로 스냅샷과 다릅니다")
        if a["icon_url"] != ddragon_icon_url(version, a["id"]) or b["icon_url"] != ddragon_icon_url(version, b["id"]):
            problems.append(f"{where}: Data Dragon 초상화 URL 불일치")
        status = d.get("status")
        if status not in ("verified", "unverified"):
            problems.append(f"{where}: status 값이 잘못됨 {status!r}")
        elif status == "unverified":
            for f in NUMERIC_FIELDS + ("gold_diff_15", "tier"):
                if d.get(f) is not None:
                    problems.append(f"{where}: unverified 인데 {f} 값이 있습니다")
            if d.get("source_url") is not None:
                problems.append(f"{where}: unverified 인데 source_url 이 있습니다")
            if d.get("low_sample") is not False:
                problems.append(f"{where}: unverified 는 low_sample=False 여야 합니다")
        else:
            for f in NUMERIC_FIELDS:
                if d.get(f) is None:
                    problems.append(f"{where}: verified 인데 {f} 가 null")
            if d.get("gold_diff_15") is not None:
                problems.append(f"{where}: gold_diff_15 는 출처 미제공이라 null 이어야 합니다")
            if d.get("tier") not in VALID_TIERS:
                problems.append(f"{where}: verified tier 값 오류 {d.get('tier')!r}")
            elif d.get("synergy_delta") is not None and d["tier"] != tier_for(d["synergy_delta"]):
                problems.append(f"{where}: tier 와 synergy_delta 구간 불일치")
            if not isinstance(d.get("games"), int) or d["games"] <= 0:
                problems.append(f"{where}: games 가 양의 정수가 아닙니다")
            wr = d.get("duo_win_rate")
            if wr is not None and not (0 <= wr <= 100):
                problems.append(f"{where}: duo_win_rate 범위 오류 {wr}")
            pr = d.get("pick_rate")
            if pr is not None and not (0 <= pr <= 100):
                problems.append(f"{where}: pick_rate 범위 오류 {pr}")
            url = d.get("source_url") or ""
            if not url.startswith("https://lolalytics.com/lol/"):
                problems.append(f"{where}: source_url 출처 오류 {url!r}")
            if d.get("low_sample") != is_low_sample(d.get("games")):
                problems.append(f"{where}: low_sample 자동 규칙(games<{LOW_SAMPLE_GAMES}) 불일치")
        if d.get("patch") != doc["patch"] or d.get("tier_bracket") != TIER_BRACKET:
            problems.append(f"{where}: patch/tier_bracket 불일치")
        tags = d.get("combo_tags")
        if not isinstance(tags, list) or not tags:
            problems.append(f"{where}: combo_tags 가 비어 있습니다")
        else:
            if len(tags) > MAX_TAGS or len(set(tags)) != len(tags):
                problems.append(f"{where}: combo_tags 개수·중복 규칙 위반")
            for t in tags:
                if t not in COMBO_TAG_VOCAB:
                    problems.append(f"{where}: combo_tag 어휘 밖 {t!r}")
        tip = d.get("one_line_tip")
        if not isinstance(tip, str) or len(tip.strip()) < 10:
            problems.append(f"{where}: one_line_tip 누락")

    # counter_duos: 이 문서에 있는 쌍만, 자기 자신 금지, 중복 금지
    for d in duos:
        if not isinstance(d, dict) or "counter_duos" not in d:
            continue
        cd = d["counter_duos"]
        if not isinstance(cd, list):
            problems.append(f"{d.get('id')}: counter_duos 가 배열이 아닙니다")
            continue
        if len(set(cd)) != len(cd):
            problems.append(f"{d.get('id')}: counter_duos 중복")
        for c in cd:
            if c == d.get("id"):
                problems.append(f"{d.get('id')}: counter_duos 에 자기 자신")
            elif c not in seen_ids:
                problems.append(f"{d.get('id')}: counter_duos 가 없는 쌍을 가리킴 {c}")

    # 역인덱스
    ri = doc.get("champion_reverse_index")
    if not isinstance(ri, dict):
        return problems + ["champion_reverse_index 가 객체가 아닙니다"]
    if set(ri) != ids:
        missing = sorted(ids - set(ri))[:5]
        extra = sorted(set(ri) - ids)[:5]
        problems.append(f"champion_reverse_index 키가 173챔피언과 다릅니다 (누락 {missing} · 초과 {extra})")
    by_id_duo = {d["id"]: d for d in duos if isinstance(d, dict) and "id" in d}
    for cid, entry in ri.items():
        if cid not in ids:
            continue
        if not isinstance(entry, dict):
            problems.append(f"역인덱스 {cid}: 객체가 아닙니다")
            continue
        if entry.get("champ_id") != cid or entry.get("ko") != ko[cid]:
            problems.append(f"역인덱스 {cid}: champ_id/ko 불일치")
        partners = entry.get("top_duo_partners")
        if not isinstance(partners, list):
            problems.append(f"역인덱스 {cid}: top_duo_partners 가 배열이 아닙니다")
            continue
        if len(partners) > TOP_N:
            problems.append(f"역인덱스 {cid}: top_duo_partners 가 {TOP_N}명 초과 ({len(partners)})")
        if not partners:
            problems.append(f"역인덱스 {cid}: top_duo_partners 가 비어 있습니다")
        seen_partners: set[str] = set()
        for p in partners:
            if not isinstance(p, dict):
                problems.append(f"역인덱스 {cid}: 파트너 항목이 객체가 아닙니다")
                continue
            for key in PARTNER_KEYS:
                if key not in p:
                    problems.append(f"역인덱스 {cid}: 파트너 키 누락 {key}")
            if any(k not in p for k in ("pair_id", "champ_id", "role", "status", "games")):
                continue
            d = by_id_duo.get(p["pair_id"])
            if not d:
                problems.append(f"역인덱스 {cid}: 없는 pair_id {p['pair_id']}")
                continue
            if p["champ_id"] in seen_partners:
                problems.append(f"역인덱스 {cid}: 파트너 중복 {p['champ_id']}")
            seen_partners.add(p["champ_id"])
            a, b = d["champ_a"], d["champ_b"]
            if cid not in (a["id"], b["id"]) or p["champ_id"] not in (a["id"], b["id"]):
                problems.append(f"역인덱스 {cid}: pair_id {p['pair_id']} 에 당사자가 아님")
                continue
            other = b if a["id"] == cid else a
            if p["champ_id"] != other["id"] or p["role"] != other["role"]:
                problems.append(f"역인덱스 {cid}: 파트너 정보가 duo 항목과 다릅니다 ({p['pair_id']})")
            for f in ("duo_win_rate", "synergy_delta", "games", "status"):
                if p.get(f) != d.get(f):
                    problems.append(f"역인덱스 {cid}: {f} 가 duo 항목과 다릅니다 ({p['pair_id']})")

    counts = doc.get("counts") or {}
    expect_counts = {
        "total": len(duos),
        "verified": sum(1 for d in duos if isinstance(d, dict) and d.get("status") == "verified"),
        "unverified": sum(1 for d in duos if isinstance(d, dict) and d.get("status") == "unverified"),
        "low_sample": sum(1 for d in duos if isinstance(d, dict) and d.get("low_sample")),
        "by_pair_type": {t: sum(1 for d in duos if isinstance(d, dict) and d.get("pair_type") == t)
                         for t in PAIR_TYPE_ORDER},
    }
    for k, v in expect_counts.items():
        if counts.get(k) != v:
            problems.append(f"counts.{k} 불일치: {counts.get(k)!r} != {v!r}")
    if counts.get("champions_indexed") != len(ri):
        problems.append("counts.champions_indexed 불일치")
    return problems


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def load_solo(root: Path | None = None) -> dict:
    path = (root / "data" / "lol" / "solo-snapshot.json") if root else SOLO_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def render_document(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def update_reverse_index(doc: dict, snapshot: dict) -> dict:
    """duos[] 에서 champion_reverse_index 를 다시 계산해 문서에 반영한다."""
    doc = dict(doc)
    doc["champion_reverse_index"] = build_reverse_index(doc.get("duos") or [], snapshot)
    counts = dict(doc.get("counts") or {})
    counts["champions_indexed"] = len(doc["champion_reverse_index"])
    counts["champions_with_3_partners"] = sum(
        1 for v in doc["champion_reverse_index"].values() if len(v["top_duo_partners"]) == TOP_N)
    doc["counts"] = counts
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="NEXA 162-A LoL 듀오 시너지 SSOT 수집기")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="파일을 쓰지 않고 duo-synergy.json 무결성·정합성만 검증")
    mode.add_argument("--write", action="store_true",
                      help="LoLalytics 에서 다시 조회해 duo-synergy.json 을 갱신")
    mode.add_argument("--update-solo-reverse-index", action="store_true",
                      help="duos[] 에서 champion_reverse_index(챔피언별 top_duo_partners)를 재계산")
    ap.add_argument("--cache-dir", type=Path,
                    help="--write 시 원본 응답 JSON 을 읽고 저장할 디렉터리")
    ap.add_argument("--delay", type=float, default=0.2,
                    help="--write 시 요청 사이 대기(초, 기본 0.2)")
    ap.add_argument("--path", type=Path, default=None,
                    help="검증/갱신 대상 경로(기본 data/lol/duo-synergy.json)")
    ap.add_argument("--json", action="store_true", help="요약을 JSON 으로 출력")
    args = ap.parse_args(argv)

    out_path = args.path or OUT_PATH
    snapshot = load_solo()
    today = datetime.now(KST).strftime("%Y-%m-%d")
    summary: dict = {}

    if args.write:
        responses = load_responses(snapshot, cache_dir=args.cache_dir, online=True, delay=args.delay)
        doc = build_dataset(snapshot, responses, checked_at=today)
        problems = validate_document(doc, snapshot)
        if problems:
            for p in problems[:20]:
                print(f"[duo-synergy] 검증 실패: {p}", file=sys.stderr)
            print(f"[duo-synergy] 검증 실패 {len(problems)}건 — 파일을 쓰지 않았습니다", file=sys.stderr)
            return 1
        text = render_document(doc)
        old = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
        changed = old != text
        if changed:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
        counts = doc["counts"]
        summary = {"mode": "write", "path": str(out_path), "changed": changed, "counts": counts}
        print(f"[duo-synergy] {'기록' if changed else '변경 없음'} — {out_path}")
        print(f"[duo-synergy] 총 {counts['total']}쌍 · verified {counts['verified']} · "
              f"unverified {counts['unverified']} · low_sample {counts['low_sample']} · "
              f"역인덱스 {counts['champions_indexed']}챔피언(3명 완비 {counts['champions_with_3_partners']})")
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.check:
        if not out_path.is_file():
            print(f"[duo-synergy] 파일이 없습니다: {out_path}", file=sys.stderr)
            return 1
        try:
            doc = json.loads(out_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"[duo-synergy] JSON 파싱 실패: {exc}", file=sys.stderr)
            return 1
        problems = validate_document(doc, snapshot)
        counts = doc.get("counts") or {}
        summary = {"mode": "check", "path": str(out_path), "ok": not problems,
                   "problems": problems, "counts": counts}
        if problems:
            for p in problems[:30]:
                print(f"[duo-synergy] 문제: {p}", file=sys.stderr)
            print(f"[duo-synergy] 검증 실패 {len(problems)}건", file=sys.stderr)
            return 1
        print(f"[duo-synergy] OK — 총 {counts.get('total')}쌍 · verified {counts.get('verified')} · "
              f"unverified {counts.get('unverified')} · low_sample {counts.get('low_sample')} · "
              f"역인덱스 {counts.get('champions_indexed')}챔피언")
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.update_solo_reverse_index:
        if not out_path.is_file():
            print(f"[duo-synergy] 파일이 없습니다: {out_path}", file=sys.stderr)
            return 1
        doc = json.loads(out_path.read_text(encoding="utf-8"))
        before = doc.get("champion_reverse_index")
        updated = update_reverse_index(doc, snapshot)
        # solo-snapshot.json 은 수정하지 않는다 — tests/lol_solo 의 `"win"` 금지 어서션과 충돌.
        text = render_document(updated)
        changed = out_path.read_text(encoding="utf-8") != text
        if changed:
            out_path.write_text(text, encoding="utf-8")
        problems = validate_document(updated, snapshot)
        print("[duo-synergy] solo-snapshot.json 챔피언 객체 대신 duo-synergy.json champion_reverse_index 를 갱신했습니다 "
              "(tests/lol_solo/test_lol_solo.py: `assert \"win\" not in json.dumps(snap[\"champions\"][0])` 충돌 회피).")
        print(f"[duo-synergy] 역인덱스 {'갱신' if changed else '변경 없음'} — "
              f"{len(updated['champion_reverse_index'])}챔피언"
              f"{' · 변경 전 대비 동일' if before == updated['champion_reverse_index'] else ''}")
        if problems:
            for p in problems[:20]:
                print(f"[duo-synergy] 문제: {p}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"mode": "update-solo-reverse-index", "changed": changed,
                              "champions": len(updated["champion_reverse_index"])}, ensure_ascii=False))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
