#!/usr/bin/env python3
"""202-A P0-2 회귀 테스트 — ARC Raiders 인게임 공식 한글명 전수 검수(무기·방패·증강·파츠·맵·ARC 적).

    pytest tests/202a/test_202a_arc_ko_audit.py -v

검증 층
  1) `data/games/arc-raiders/loadout-compare-v2.json` — 무기 26 · 방패 3 · 증강 10 · 파츠 10 · 맵 7 ·
     ARC 적 26 한글명 기록(확정 77 · 허브 불일치 맵 5), 기존 수치·기존 `maps[].ko` 무수정.
  2) `docs/202a-arc-ko-audit.md` — 검수 근거 출처·표·미확인 0건·`site/**` 미수정 안내.
  3) 허브 인라인(`site/extra/arc-raiders/index.html`) 대조 — 무기 26종 `ko` 일치, 맵 불일치 5건 확인.
"""
from __future__ import annotations

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
V2 = ROOT / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json"
HUB = ROOT / "site" / "extra" / "arc-raiders" / "index.html"
DOC = ROOT / "docs" / "202a-arc-ko-audit.md"

WEAPON_KO = {
    "Kettle": "케틀", "Rattler": "래틀러", "Arpeggio": "아르페지오", "Tempest": "템페스트", "Bettina": "베티나",
    "Ferro": "페로", "Stiletto": "스틸레토", "Renegade": "레니게이드", "Aphelion": "아펠리온", "Stitcher": "스티처",
    "Canto": "칸토", "Bobcat": "밥캣", "Il Toro": "일 토로", "Vulcano": "불카노", "Dolabra": "돌라브라",
    "Hairpin": "헤어핀", "Burletta": "부를레타", "Venator": "베나토르", "Bantam": "밴텀", "Anvil": "앤빌",
    "Torrente": "토렌테", "Osprey": "오스프레이", "Jupiter": "주피터", "Rascal": "라스칼",
    "Hullcracker": "헐크래커", "Equalizer": "이퀄라이저",
}
SHIELD_KO = {"light": "경량 실드", "medium": "준중량 실드", "heavy": "중량 실드"}
AUGMENT_KO = {
    "loot1": "노획 마크 1", "loot2": "노획 마크 2", "loot3s": "노획 마크 3(생존형)", "loot3k": "노획 마크 3(보관형)",
    "combat1": "전투 마크 1", "combat2": "전투 마크 2", "combat3": "전투 마크 3(공격형)",
    "tac2": "전술 마크 2", "tac3": "전술 마크 3(방어형)", "free": "무료 로드아웃 증강물",
}
PART_KO = {
    "extended_barrel_ii": "확장형 총열 II", "muzzle_brake_ii": "총구 제동기 II", "shotgun_choke_ii": "산탄총 초크 II",
    "angled_grip_i": "앵글 그립 I", "extended_light_mag_ii": "확장형 경량 탄창 II",
    "extended_medium_mag_ii": "확장형 준중량 탄창 II", "extended_shotgun_mag_ii": "확장형 산탄총 탄창 II",
    "padded_stock": "패드 개머리판", "silencer_ii": "소음기 II", "lightweight_stock": "경량 개머리판",
}
MAP_OFFICIAL = {
    "Dam Battlegrounds": ("댐 전장", "verified"),
    "Buried City": ("파묻힌 도시", "conflict_hub_legacy"),
    "Spaceport": ("우주기지", "conflict_hub_legacy"),
    "The Blue Gate": ("블루 게이트", "conflict_hub_legacy"),
    "Riven Tides": ("갈라진 물결", "conflict_hub_legacy"),
    "Stella Montis": ("스텔라 몬티스", "verified"),
    "Pendola Pass": ("펜돌라 고개", "conflict_hub_legacy"),
}
ARC_KO = {
    "Wasp": "와스프", "Hornet": "호넷", "Firefly": "파이어플라이", "Snitch": "스니치", "Spotter": "스포터",
    "ARC Reclaimer": "리클레이머", "Rocketeer": "로켓티어", "Vaporizer": "베이퍼라이저", "ARC Turbine": "터빈",
    "Pop": "팝", "Fireball": "파이어볼", "Comet": "코멧", "Surveyor": "서베이어", "Tick": "틱",
    "Shredder": "슈레더", "Skulker": "스컬커", "Turret": "포탑", "Sentinel": "센티넬", "Hydra": "히드라",
    "Bastion": "바스티온", "Bombardier": "봄바디어", "Leaper": "리퍼", "Bully": "불리", "Queen": "퀸",
    "Matriarch": "마트리아크", "ARC Frigate": "아크 프리깃",
}


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def hub_arc_data() -> dict:
    html = HUB.read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*id="arc-data"[^>]*>(.*?)</script>', html, re.S)
    assert m, "허브 #arc-data 없음"
    return json.loads(m.group(1))


class ArcRaidersKoAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v2 = load(V2)
        cls.hub = hub_arc_data()

    def test_weapons_26_ko_match_hub_and_official(self):
        ws = self.v2["weapons"]
        self.assertEqual(len(ws), 26)
        hub_ko = {w["n"]: w["ko"] for w in self.hub["weapons"]}
        for w in ws:
            self.assertEqual(w["ko"], WEAPON_KO[w["name"]], w["name"])
            self.assertEqual(w["ko"], hub_ko[w["name"]], f"PR #354 기준선과 불일치: {w['name']}")
        self.assertEqual(set(WEAPON_KO), {w["name"] for w in ws})

    def test_shields_3_ko(self):
        sh = self.v2["catalogs"]["shields"]
        self.assertEqual(len(sh), 3)
        for s in sh:
            self.assertEqual(s["ko"], SHIELD_KO[s["id"]])
        # 기존 수치 무수정
        self.assertEqual({s["id"]: (s["charge"], s["mitigation"]) for s in sh},
                         {"light": (40, "40%"), "medium": (70, "42.5%"), "heavy": (90, "52.5%")})

    def test_augments_10_ko(self):
        augs = self.v2["catalogs"]["augments"]
        self.assertEqual(len(augs), 10)
        self.assertEqual({a["id"]: a["ko"] for a in augs}, AUGMENT_KO)
        # 기존 값 유지
        self.assertEqual(next(a for a in augs if a["id"] == "loot3s")["limit"], 80)

    def test_parts_10_ko_and_source(self):
        parts = self.v2["catalogs"]["parts"]
        self.assertEqual(len(parts), 10)
        self.assertEqual({p["id"]: p["ko"] for p in parts}, PART_KO)
        for p in parts:
            self.assertEqual(p["status"], "verified")
            self.assertTrue(p["source"].startswith("https://"), p["id"])

    def test_maps_official_ko_and_hub_legacy_kept(self):
        maps = self.v2["maps"]
        self.assertEqual(len(maps), 7)
        hub_map_ko = {m["n"]: m["ko"] for m in self.hub["maps"]}
        for m in maps:
            off, st = MAP_OFFICIAL[m["name"]]
            self.assertEqual(m["ko_official"], off, m["name"])
            self.assertEqual(m["ko_status"], st, m["name"])
            self.assertIn(hub_map_ko[m["name"]], (m["ko"], m["ko_official"]), "허브 maps[].ko 는 기존값 또는 202-A 공식명과 일치해야 한다")
        # 불일치 5건 · 일치 2건
        self.assertEqual(sum(1 for m in maps if m["ko_status"] == "conflict_hub_legacy"), 5)
        conflict = {m["name"]: (m["ko"], m["ko_official"]) for m in maps if m["ko_status"] == "conflict_hub_legacy"}
        self.assertEqual(conflict["Buried City"], ("묻힌 도시", "파묻힌 도시"))
        self.assertEqual(conflict["Pendola Pass"], ("펜돌라 패스", "펜돌라 고개"))

    def test_arc_enemies_26_ko(self):
        arc = self.v2["arc_enemies"]
        self.assertEqual(len(arc), 26)
        self.assertEqual({a["name"]: a["ko"] for a in arc}, ARC_KO)
        # 허브 #arc-data.arc 26종과 이름·분류 1:1
        self.assertEqual([a["name"] for a in arc], [a["n"] for a in self.hub["arc"]])
        self.assertEqual([a["category"] for a in arc], [a["k"] for a in self.hub["arc"]])
        for a in arc:
            self.assertEqual(a["status"], "verified")
            self.assertTrue(a["sources"] and all(s.startswith("https://") for s in a["sources"]))

    def test_ko_audit_block_and_no_fabrication(self):
        audit = self.v2["ko_audit"]
        self.assertEqual(audit["task"], "202-A")
        self.assertEqual(audit["audited_at"], "2026-12-29")
        self.assertEqual(audit["random_guesses"], 0)
        c = audit["counts"]
        self.assertEqual(c["weapons"], {"total": 26, "confirmed": 26, "corrected": 0, "unverified": 0})
        self.assertEqual(c["shields"]["confirmed"], 3)
        self.assertEqual(c["augments"]["confirmed"], 10)
        self.assertEqual(c["parts"]["confirmed"], 10)
        self.assertEqual(c["maps"], {"total": 7, "confirmed": 2, "corrected": 5, "unverified": 0})
        self.assertEqual(c["arc_enemies"]["confirmed"], 26)
        self.assertEqual(len(audit["hub_mismatch"]), 5)
        # 기존 unverified 4건(좌표·POI·스킬·Dolabra range)은 그대로
        self.assertEqual(len(self.v2["unverified"]), 4)
        # 허브가 아직 안 고쳐졌다는 사실을 숨기지 않는다
        self.assertEqual(sum(1 for m in self.v2["maps"] if m["ko"] != m["ko_official"]), 5)

    def test_audit_doc_has_evidence_and_scope(self):
        self.assertTrue(DOC.is_file())
        doc = DOC.read_text(encoding="utf-8")
        for token in (
            "202-A", "1521db2c30ba4bc7499f8d7cded5d9c5705265ed", "무기 26종", "방패 3종", "증강 10종",
            "파츠 10종", "맵 7종", "ARC 적 26종", "82", "77", "5", "unverified",
            "data/games/arc-raiders/loadout-compare-v2.json", "site/extra/arc-raiders/index.html",
            "arcraiders.nexon.com/ko-KR/game/arc", "namu.wiki", "op.gg/ko/arc-raiders",
            "파묻힌 도시", "우주기지", "블루 게이트", "갈라진 물결", "펜돌라 고개",
            "리퍼", "포탑", "리클레이머", "아크 프리깃", "마트리아크",
            "quick_use", "site/**",
        ):
            self.assertIn(token, doc, f"감사 문서 누락: {token}")


if __name__ == "__main__":
    unittest.main()
