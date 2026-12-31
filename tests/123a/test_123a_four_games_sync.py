#!/usr/bin/env python3
"""123-A 회귀 테스트 — 4대 게임(LoL 증바람·TFT·포켓몬 챔피언스·아크 레이더스) 데이터 무결성 + 감사 스크립트.

    python3 -m pytest tests/123a/test_123a_four_games_sync.py -v
    python3 tests/123a/test_123a_four_games_sync.py

검증 범위
  1) 4개 허브 인라인 JSON 스키마·기준일·건수 (lol-data · tft-data · pkm-data · arc-data)
  2) 합성 fixture 규칙: 중복 ID(D1) · 필수 필드(F1)·빈 값(F2) · 허용값(F4) · 짝 필드(F5) ·
     교차 참조(F3) · 상성 배수 이상치(T1)·18×18 행렬(T2) · 기준일(G1·G2·G3) ·
     쿠폰 D-day 경계(C1·C2·C3·C4) · 출처 URL(S1·S2·S3·S4)
  3) 실제 저장소 데이터 실행 결과(`--as-of "2026-12-29 02:35"`)와 문서 `<!-- 123A-AUDIT -->` 스냅샷 일치
  4) 최소 수정: 아크 Stiletto range 51.8 · Dolabra 만 결측 · LoL 제보 링크 현 저장소 · 스킬 트리 데이터 없음
  5) CLI 출력(JSON·Markdown·텍스트) · `--strict` 정책 · 문서 필수 섹션
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import four_games_integrity_audit as fga  # noqa: E402

SCRIPT = ROOT / "scripts" / "four_games_integrity_audit.py"
DOC = ROOT / "docs" / "123a-four-core-games-sync-and-audit.md"
KST = timezone(timedelta(hours=9))
# 225-A: 218-B·219-A의 12-29 데이터(TFT checked 12-29 · ARC 2.12.0/12-29)에 맞춰 기준 시각을 현행 데이터 기준일로 올림.
#       쿠폰 D-day fixture 는 AS_OF 상대(_ends)로 계산해 기준 시각을 옮겨도 경계 테스트가 함께 따라간다.
AS_OF = "2026-12-29 02:35"
AS_OF_FMT = "2026-12-29 02:35 KST"

_CACHE: dict = {}


def at(text: str) -> datetime:
    return fga.parse_as_of(text)


def games() -> dict:
    if "games" not in _CACHE:
        _CACHE["games"] = fga.load_games()
    return _CACHE["games"]


def shared() -> dict:
    if "shared" not in _CACHE:
        _CACHE["shared"] = fga.load_coupons()
    return _CACHE["shared"]


def _ten_active() -> bool:
    """254-A 이중 상태: 205-A 10M1NTRNR 만료 전환 전이면 ACTIVE(True), 전환 후면 EXPIRED(False)."""
    return any(c.get("code") == "10M1NTRNR" for c in shared()["active"])


def with_game(slug: str, data=None, html=None) -> dict:
    """실제 4개 게임 중 한 게임만 바꾼 얕은 복사본."""
    g = dict(games())
    base = g[slug]
    g[slug] = {"html": base["html"] if html is None else html, "data": base["data"] if data is None else data}
    return g


def rep_of(g: dict | None = None, sh: dict | None = None, as_of: str = AS_OF) -> dict:
    return fga.audit(g or games(), sh or shared(), at(as_of))


def hits(rep: dict, rule: str, game: str | None = None, level: str | None = None) -> list[dict]:
    out = [f for f in rep["findings"] if f["rule"] == rule]
    if game is not None:
        out = [f for f in out if f.get("game") == game]
    if level is not None:
        out = [f for f in out if f["level"] == level]
    return out


def hhmm(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


# --------------------------------------------------------------------------- #
# 1) 실제 허브 스키마
# --------------------------------------------------------------------------- #
def test_four_hub_schema_and_counts():
    g = games()
    lol = g["lol"]["data"]
    tft = g["tft"]["data"]
    pkm = g["pokemon"]["data"]
    arc = g["arc-raiders"]["data"]
    arc_html = g["arc-raiders"]["html"]

    # LoL 증바람 — 10초 증강 3택 비교기 데이터(증강 83) + 챔피언 24 + 밸런스 보정 12
    assert len(lol["augments"]) == 83 and len(lol["champs"]) == 24
    assert lol["dataChecked"]["patch"] == "26.24" and lol["dataChecked"]["date"] == "2026-12-26"  # 140-A 동기화
    assert lol["version"] == "16.24.1" and lol["version"] in lol["cdn"]
    assert sum(1 for a in lol["augments"] if a["active"]) == 83
    assert sum(1 for c in lol["champs"] if c.get("nerf")) == 12
    assert all(a["patch"] == "26.24" and a["source"] == "증바GG" for a in lol["augments"])
    assert len(lol["solo"]) == 10 and len(lol["lck"]) == 6

    # TFT — 덱 11 · 아이템 36 · 재료 8 · 증강 20 · augFit 4
    assert tft["patch"] == {"currentVersion": "19.2", "sampleVersion": "19.2",
                            "since": "2026-12-15", "checked": "2026-12-29"}
    assert (len(tft["decks"]), len(tft["items"]), len(tft["components"]),
            len(tft["augments"]), len(tft["augFit"])) == (11, 36, 8, 20, 4)

    # 포켓몬 챔피언스 — 18타입 18×18 상성표 · 몬스터 42 · 시즌 M-9/레귤 M-D
    assert len(pkm["types"]) == 18 and len(pkm["chart"]) == 18
    assert all(len(row) == 18 for row in pkm["chart"].values())
    assert len(pkm["mons"]) == 42 and len(pkm["sources"]) == 8
    assert pkm["meta"]["season"] == "M-9" and pkm["meta"]["reg"] == "M-D"
    assert pkm["meta"]["official"] == "2026-12-15 20:09 KST"

    # 아크 레이더스 — 무기 26 · ARC 26 · 맵 7 · 2.12.0(12-29) · 스킬 트리 데이터 없음
    assert (len(arc["weapons"]), len(arc["arc"]), len(arc["maps"])) == (26, 26, 7)
    assert "2.12.0 · 2026-12-29 기준" in arc_html
    assert not any(k in arc for k in ("skills", "skillTree", "skill_tree"))


def test_minimal_data_fixes():
    g = games()
    arc_w = {w["n"]: w for w in g["arc-raiders"]["data"]["weapons"]}
    # 123-A 수정: 위키 Stiletto Range 51.8 반영, 결측은 이중 모드 Dolabra 하나만
    assert arc_w["Stiletto"]["range"] == 51.8
    assert [n for n, w in arc_w.items() if w["range"] is None] == ["Dolabra"]
    assert sorted(n for n, w in arc_w.items() if not w["slots"]) == ["Bantam", "Dolabra", "Equalizer", "Jupiter", "Rascal"]
    # 123-A 수정: LoL 제보 링크가 레거시 Partner 저장소가 아니라 현 저장소를 가리킨다
    lol_html = g["lol"]["html"]
    assert "GoldMir-95/Partner" not in lol_html
    assert lol_html.count("https://github.com/GoldMir-95/goldmir-95.github.io/issues/new") == 2
    # 기존 m1c-arc 기대값도 새 결측(Dolabra 단독) 기준으로 갱신
    m1c = (ROOT / "tests" / "m1c-arc" / "test_arc_m1c.js").read_text(encoding="utf-8")
    assert "JSON.stringify(['Dolabra'])" in m1c and "api.rangeText(byName.Stiletto) === '51.8m'" in m1c
    # 아크 허브 주석의 결측 예시도 Dolabra 단독
    assert "사거리 수치가 없는 무기(Dolabra" in g["arc-raiders"]["html"]


# --------------------------------------------------------------------------- #
# 2) 실제 데이터 실행 결과
# --------------------------------------------------------------------------- #
def test_real_audit_as_of_2026_12_29():
    rep = rep_of()
    assert rep["as_of"] == AS_OF_FMT and rep["as_of_date"] == "2026-12-29"
    # 254-A 이중 상태: 205-A 10M1NTRNR 만료 전환 전 warn 1(C1)·info 2(C2·F6) / 전환 후 warn 0·info 1(F6).
    ten_active = _ten_active()
    if ten_active:
        assert rep["summary"] == {"errors": 0, "warnings": 1, "info": 2}, rep["summary"]
    else:
        assert rep["summary"] == {"errors": 0, "warnings": 0, "info": 1}, rep["summary"]

    # 게임별 기준일·경과
    ages = {slug: rep["games"][slug]["basis_age_days"] for slug in fga.HUBS}
    dates = {slug: rep["games"][slug]["basis_date"] for slug in fga.HUBS}
    assert dates == {"lol": "2026-12-26", "tft": "2026-12-29",
                     "pokemon": "2026-12-15", "arc-raiders": "2026-12-29"}
    assert ages == {"lol": 3, "tft": 0, "pokemon": 14, "arc-raiders": 0}

    # 130-B: TFT augFit을 현재 덱·증강 목록만 참조하도록 정리해 교차 참조 누락 F3 0건
    # 225-A(12-29 기준): 10M1NTRNR 이 D-2 가 되어 C1 이 warn 으로 올라섬(유일한 warn)
    warns = [f for f in rep["findings"] if f["level"] == "warn"]
    assert [f["rule"] for f in warns] == (["C1"] if ten_active else []), warns
    assert rep["games"]["tft"]["counts"]["augFit"] == 4
    tft_aug_names = {a["n"] for a in games()["tft"]["data"]["augments"]}
    tft_deck_names = {d["name"] for d in games()["tft"]["data"]["decks"]}
    for fit in games()["tft"]["data"]["augFit"]:
        assert fit["deck"] in tft_deck_names, fit["deck"]
        assert set(fit["augs"]) <= tft_aug_names, fit["augs"]
        assert fit["w"] and fit["w"] != "x"

    # info: 만료 전 10M1NTRNR 미검증(C2) + Dolabra 수치 없음(F6) · 전환 후 F6만
    infos = [f for f in rep["findings"] if f["level"] == "info"]
    assert sorted(f["rule"] for f in infos) == (["C2", "F6"] if ten_active else ["F6"])
    f6 = hits(rep, "F6")
    assert [f["item"] for f in f6] == ["Dolabra"] and f6[0]["game"] == "arc-raiders"

    # 쿠폰: 만료 전 4개 게임 활성 쿠폰은 10M1NTRNR 하나 · D-2 · 미검증(제보만) 유지 / 만료 후 0건
    cp = rep["coupons"]
    if ten_active:
        assert cp["active_total"] == 1 and cp["expiring_d7"] == [
            {"g": "pokemon", "code": "10M1NTRNR", "s": "reported", "expiry": "2026-12-31", "dday": 2}
        ], cp
        assert len(cp["unverified"]) == 1 and cp["unverified"][0]["code"] == "10M1NTRNR"
        c1 = hits(rep, "C1")[0]
        assert (c1["game"], c1["item"], c1["dday"], c1["level"]) == ("pokemon", "10M1NTRNR", 2, "warn")
    else:
        assert cp["active_total"] == 0 and cp["expiring_d7"] == [] and cp["unverified"] == [], cp
        assert hits(rep, "C1") == [] and hits(rep, "C2") == []

    # 게임별 출처 요약(공식 도메인 포함 · 레거시 없음)
    src = {slug: rep["games"][slug]["sources"] for slug in fga.HUBS}
    assert src["lol"]["official_hosts"] == ["lolesports.com"] and src["lol"]["legacy"] == []
    assert src["tft"]["official_hosts"] == ["teamfighttactics.leagueoflegends.com"]
    assert src["pokemon"]["official_hosts"] == ["champions-news.pokemon-home.com"]
    assert src["arc-raiders"]["official_hosts"] == ["arcraiders.com", "id.embark.games"]
    assert all(v["legacy"] == [] for v in src.values())
    assert rep["games"]["pokemon"]["counts"]["multipliers"] == {"0": 8, "0.5": 61, "1": 204, "2": 51}
    assert rep["games"]["arc-raiders"]["counts"]["range_missing"] == ["Dolabra"]
    assert rep["games"]["arc-raiders"]["counts"]["skills_present"] is False


def test_d1_duplicate_ids_blocked():
    # LoL 증강 이름 중복
    lol = json.loads(json.dumps(games()["lol"]["data"]))
    lol["augments"].append(dict(lol["augments"][0]))
    rep = rep_of(with_game("lol", data=lol))
    d1 = hits(rep, "D1", "lol")
    assert any(f.get("item") == lol["augments"][0]["name"] for f in d1), d1

    # TFT 덱 id 중복
    tft = json.loads(json.dumps(games()["tft"]["data"]))
    tft["decks"].append(dict(tft["decks"][0]))
    rep = rep_of(with_game("tft", data=tft))
    assert any(f.get("item") == tft["decks"][0]["id"] for f in hits(rep, "D1", "tft"))

    # 포켓몬 몬스터 key 중복
    pkm = json.loads(json.dumps(games()["pokemon"]["data"]))
    pkm["mons"].append(dict(pkm["mons"][0]))
    rep = rep_of(with_game("pokemon", data=pkm))
    assert any(f.get("item") == pkm["mons"][0]["k"] for f in hits(rep, "D1", "pokemon"))

    # 아크 무기 이름 중복
    arc = json.loads(json.dumps(games()["arc-raiders"]["data"]))
    arc["weapons"].append(dict(arc["weapons"][0]))
    rep = rep_of(with_game("arc-raiders", data=arc))
    assert any(f.get("item") == arc["weapons"][0]["n"] for f in hits(rep, "D1", "arc-raiders"))


def test_type_chart_outlier_and_shape():
    pkm = json.loads(json.dumps(games()["pokemon"]["data"]))
    pkm["chart"]["노말"]["불꽃"] = 3
    pkm["chart"]["불꽃"]["물"] = 0.25
    rep = rep_of(with_game("pokemon", data=pkm))
    t1 = hits(rep, "T1", "pokemon")
    assert len(t1) == 2 and all(f["level"] == "error" for f in t1), t1
    assert any("노말→불꽃=3" in f["message"] for f in t1)
    assert hits(rep, "T2") == []

    pkm = json.loads(json.dumps(games()["pokemon"]["data"]))
    del pkm["chart"]["노말"]["고스트"]          # 18칸이 아닌 행
    rep = rep_of(with_game("pokemon", data=pkm))
    assert hits(rep, "T2", "pokemon") and all(f["level"] == "error" for f in hits(rep, "T2"))
    assert hits(rep, "T1") == []

    pkm = json.loads(json.dumps(games()["pokemon"]["data"]))
    pkm["types"] = pkm["types"][:-1]            # 타입 17종
    rep = rep_of(with_game("pokemon", data=pkm))
    assert hits(rep, "T2", "pokemon")


def test_basis_date_rules():
    # G2 해석 불가 · 누락
    for bad in ("not-a-date", None):
        lol = json.loads(json.dumps(games()["lol"]["data"]))
        if bad is None:
            lol["dataChecked"].pop("date")
        else:
            lol["dataChecked"]["date"] = bad
        rep = rep_of(with_game("lol", data=lol))
        assert hits(rep, "G2", "lol"), bad

    # G1 info(14일 초과) / warn(21일 초과)
    lol = json.loads(json.dumps(games()["lol"]["data"]))
    lol["dataChecked"]["date"] = "2026-12-10"    # 16일 경과 → info
    rep = rep_of(with_game("lol", data=lol))
    assert [f["level"] for f in hits(rep, "G1", "lol")] == ["info"]
    lol["dataChecked"]["date"] = "2026-11-01"    # 55일 경과 → warn
    rep = rep_of(with_game("lol", data=lol))
    assert [f["level"] for f in hits(rep, "G1", "lol")] == ["warn"]

    # G3 미래
    lol["dataChecked"]["date"] = "2027-01-01"
    rep = rep_of(with_game("lol", data=lol))
    assert hits(rep, "G3", "lol")


def test_required_empty_and_invalid_values():
    # F1 필수 필드 누락 / F2 빈 값 / F4 허용값 밖
    lol = json.loads(json.dumps(games()["lol"]["data"]))
    del lol["augments"][0]["effect"]
    lol["augments"][1]["effect"] = ""
    lol["augments"][2]["grade"] = "다이아"
    lol["augments"][3]["pick"] = "높음"
    rep = rep_of(with_game("lol", data=lol))
    assert any(f.get("field") == "effect" and lol["augments"][0]["name"] in f["item"] for f in hits(rep, "F1", "lol"))
    assert any(f.get("field") == "effect" and lol["augments"][1]["name"] in f["item"] for f in hits(rep, "F2", "lol"))
    assert len(hits(rep, "F4", "lol")) == 2

    arc = json.loads(json.dumps(games()["arc-raiders"]["data"]))
    w = next(x for x in arc["weapons"] if x["n"] == "Kettle")
    del w["dmg"]
    w["pve"] = "Z"
    rep = rep_of(with_game("arc-raiders", data=arc))
    assert any(f.get("field") == "dmg" for f in hits(rep, "F1", "arc-raiders"))
    assert any("PvE 등급" in f["message"] for f in hits(rep, "F4", "arc-raiders"))
    # slots: [] 는 정상(모드 슬롯 없는 무기) → F2 없음
    assert hits(rep, "F2", "arc-raiders") == []

    pkm = json.loads(json.dumps(games()["pokemon"]["data"]))
    del pkm["meta"]["season"]
    pkm["mons"][0]["s"] = [80, 74, 74]
    pkm["mons"][0]["t"] = ["물", "없는타입"]
    rep = rep_of(with_game("pokemon", data=pkm))
    assert any(f.get("field") == "season" for f in hits(rep, "F1", "pokemon"))
    assert len([f for f in hits(rep, "F4", "pokemon") if f.get("item") == pkm["mons"][0]["k"]]) == 2


def test_pair_and_reference_rules():
    # F5: nerf 라벨과 mod 값이 어긋남
    lol = json.loads(json.dumps(games()["lol"]["data"]))
    c = next(x for x in lol["champs"] if x["id"] == "Ashe")
    c["mod"] = {"dealt": None, "taken": None, "haste": None, "heal": None}
    rep = rep_of(with_game("lol", data=lol))
    f5 = hits(rep, "F5", "lol")
    assert any("Ashe" in f["message"] for f in f5)

    # F3: bestAug·augFit 참조 누락
    lol["champs"][0]["bestAug"] = "없는증강"
    rep = rep_of(with_game("lol", data=lol))
    assert any("bestAug" in f["message"] for f in hits(rep, "F3", "lol"))
    tft = json.loads(json.dumps(games()["tft"]["data"]))
    tft["augFit"].append({"deck": "없는덱", "augs": ["없는증강"], "w": "x"})
    rep = rep_of(with_game("tft", data=tft))
    f3 = hits(rep, "F3", "tft")
    assert any("없는덱" in f["message"] for f in f3) and any("없는증강" in f["message"] for f in f3)


# --------------------------------------------------------------------------- #
# 3) 쿠폰 D-day 규칙
# --------------------------------------------------------------------------- #
def _ends(dday: int) -> str:
    """AS_OF 기준 D-day 의 만료일 — 기준 시각을 옮겨도 쿠폰 경계 fixture 가 함께 따라가게 한다."""
    return (at(AS_OF).date() + timedelta(days=dday)).isoformat()


def _coupon(code: str, g: str = "pokemon", **kw) -> dict:
    base = {"g": g, "label": "테스트", "code": code, "reward": "보상",
            "s": "official", "ends": _ends(5), "src": "https://champions-news.pokemon-home.com/en/page/887.html"}
    base.update(kw)
    return base


def _coupon_audit(active=(), expired=(), as_of: str = AS_OF) -> dict:
    found: list[dict] = []

    def add(rule, level, message, **extra):
        item = {"rule": rule, "level": level, "message": message}
        item.update(extra)
        found.append(item)

    sh = {"file": "fixture", "verified_at": "2026-12-21 16:00 KST",
          "active": list(active), "expired": list(expired)}
    cp = fga._check_coupons(sh, at(as_of), add)
    cp["findings"] = sorted(found, key=lambda f: (fga.LEVEL_ORDER[f["level"]], f["rule"]))
    return cp


def test_coupon_dday_boundaries():
    # D-5 info · s=reported → C2 info
    cp = _coupon_audit([_coupon("T5", s="reported")])
    assert cp["expiring_d7"][0]["dday"] == 5
    lv = {f["rule"]: f["level"] for f in cp["findings"]}
    assert lv == {"C1": "info", "C2": "info"}, lv

    # D-4 info / D-3 warn / D-0 warn
    for dd, lvl in ((4, "info"), (3, "warn"), (0, "warn")):
        ends = _ends(dd)
        cp = _coupon_audit([_coupon("X", ends=ends)])
        c1 = [f for f in cp["findings"] if f["rule"] == "C1"]
        assert c1 and c1[0]["level"] == lvl and c1[0]["dday"] == dd, (ends, c1)

    # D-8 은 임박 아님
    cp = _coupon_audit([_coupon("X", ends=_ends(8))])
    assert cp["expiring_d7"] == [] and not [f for f in cp["findings"] if f["rule"] == "C1"]

    # 만료 잔존(C3 error) · 중복(C4 error) · 출처 형식(S1 error)
    cp = _coupon_audit([_coupon("E1", ends=_ends(-1), g="lol"),
                        _coupon("D1", g="tft", src="not a url")],
                       [_coupon("D1", g="tft", s="dead", expireDate="2026-11-01")])
    rules = {f["rule"]: f["level"] for f in cp["findings"]}
    assert rules.get("C3") == "error" and rules.get("C4") == "error" and rules.get("S1") == "error", rules

    # 4개 게임 밖(genshin 등) 코드는 이 감사에서 제외
    cp = _coupon_audit([_coupon("G1", g="genshin", ends="2026-12-27")])
    assert cp["checked"] == [] and cp["findings"] == []


# --------------------------------------------------------------------------- #
# 4) 출처 URL 규칙
# --------------------------------------------------------------------------- #
def test_source_url_rules():
    # S1 형식 오류 (TFT 덱 src)
    tft = json.loads(json.dumps(games()["tft"]["data"]))
    tft["decks"][0]["src"] = "op.gg/not-a-url"
    rep = rep_of(with_game("tft", data=tft))
    assert hits(rep, "S1", "tft")

    # S3 출처 없음 (아크: JSON 출처 0 · HTML 앵커 0)
    rep = rep_of(with_game("arc-raiders", html="<html><body>no links</body></html>"))
    assert hits(rep, "S3", "arc-raiders")

    # S2 공식 도메인 없음 (TFT HTML 을 비우고 비공식 src 만 남김)
    tft = json.loads(json.dumps(games()["tft"]["data"]))
    for d in tft["decks"]:
        d["src"] = "https://op.gg/ko/tft/meta-trends/comps"
    rep = rep_of(with_game("tft", data=tft, html="<html><body><a href='https://op.gg/ko/tft'>x</a></body></html>"))
    assert hits(rep, "S2", "tft") and not hits(rep, "S3", "tft")

    # S4 레거시 저장소 링크
    html = games()["lol"]["html"].replace(
        "https://github.com/GoldMir-95/goldmir-95.github.io/issues/new",
        "https://github.com/GoldMir-95/Partner/issues/new", 1)
    rep = rep_of(with_game("lol", html=html))
    s4 = hits(rep, "S4", "lol")
    assert len(s4) == 1 and s4[0]["level"] == "warn"
    # wiki.leagueoflegends.com 은 공식 도메인으로 세지 않는다
    assert "wiki.leagueoflegends.com" not in rep["games"]["lol"]["sources"]["official_hosts"]


# --------------------------------------------------------------------------- #
# 5) 문서 스냅샷·필수 섹션
# --------------------------------------------------------------------------- #
def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def test_doc_snapshot_matches_current_audit():
    doc = _doc()
    m = re.search(r"<!-- 123A-AUDIT -->\s*```json\s*(\{.*?\})\s*```", doc, re.S)
    assert m, "<!-- 123A-AUDIT --> 스냅샷 없음"
    snap = json.loads(m.group(1))
    if _ten_active():
        assert snap == rep_of(), "문서 스냅샷이 현재 데이터 실행 결과와 다릅니다(재생성 필요)"
    else:
        # 254-A: 205-A 만료 전환 후에는 123A-AUDIT 스냅샷(2026-12-29·만료 전 기록)을 보존하고
        # 현재 감사는 만료 후 구조 정합(warn 0 · info 1 · 활성 쿠폰 0건)을 확인한다.
        rep = rep_of()
        assert snap["coupons"]["active_total"] == 1 and snap["summary"] == {"errors": 0, "warnings": 1, "info": 2}
        assert rep["as_of"] == snap["as_of"] and rep["summary"] == {"errors": 0, "warnings": 0, "info": 1}
        assert rep["coupons"]["active_total"] == 0 and rep["coupons"]["expiring_d7"] == []


def test_doc_required_sections_and_limits():
    doc = _doc()
    for heading in (
        "## 1. 열린 PR 변경 파일 교집합 점검",
        "## 2. 4대 게임 최신성 확인 (2026-12-26 02:35 KST)",
        "## 3. 자동 점검 — `scripts/four_games_integrity_audit.py`",
        "## 4. 이번 PR의 최소 정합성 수정",
        "## 5. 회귀 테스트 — `tests/123a/test_123a_four_games_sync.py`",
        "## 6. 변경 파일과 검증",
        "## 7. 한계와 후속 제안 (이번 PR 미반영)",
    ):
        assert heading in doc, heading
    for needle in (
        "LoL 증바람", "TFT", "포켓몬 챔피언스", "아크 레이더스",
        "26.24", "16.24.1", "27.1", "19.2", "19.3", "2.11.0", "Akshan", "Sneasler",
        "10M1NTRNR", "미검증(제보만) 유지", "D-5",
        "51.8", "Dolabra", "스킬 트리 데이터: 없음", "GoldMir-95/Partner",
        "error 0 · warn 0 · info 3", "병합·운영 배포 없음", "dist/**",
        "교집합이 있는 열린 PR은 0건",
    ):
        assert needle in doc, needle
    assert "병합했습니다" not in doc and "배포했습니다" not in doc


# --------------------------------------------------------------------------- #
# 6) CLI·exit 정책
# --------------------------------------------------------------------------- #
def test_cli_json_md_and_strict():
    out = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--json"],
                         capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stderr
    parsed = json.loads(out.stdout)
    ten_active = _ten_active()
    exp_summary = {"errors": 0, "warnings": 1, "info": 2} if ten_active else {"errors": 0, "warnings": 0, "info": 1}
    assert parsed["as_of"] == AS_OF_FMT and parsed["summary"] == exp_summary

    md = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--md"],
                        capture_output=True, text=True, cwd=str(ROOT))
    assert md.returncode == 0 and "4대 게임 데이터 무결성 리포트" in md.stdout
    if ten_active:
        assert "10M1NTRNR" in md.stdout and "Dolabra" in md.stdout
    else:
        assert "10M1NTRNR" not in md.stdout and "Dolabra" in md.stdout

    txt = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF],
                         capture_output=True, text=True, cwd=str(ROOT))
    exp_txt = "error 0 · warn 1 · info 2" if ten_active else "error 0 · warn 0 · info 1"
    assert txt.returncode == 0 and exp_txt in txt.stdout

    strict = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--strict"],
                            capture_output=True, text=True, cwd=str(ROOT))
    assert strict.returncode == 0

    # exit 정책: --strict 는 구조 오류(error)가 있을 때만 2
    assert fga.exit_code({"summary": {"errors": 1, "warnings": 0}}, strict=True) == 2
    assert fga.exit_code({"summary": {"errors": 0, "warnings": 9}}, strict=True) == 0
    assert fga.exit_code({"summary": {"errors": 9}}, strict=False) == 0


def test_cli_strict_fails_on_broken_fixture_root(tmp_path):
    # 저장소 4개 허브 + 공용 SSOT 만 임시 루트에 복사하고 포켓몬 상성 한 칸을 이상치로 바꾼다
    for slug, meta in fga.HUBS.items():
        dst = tmp_path / meta["file"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / meta["file"], dst)
    shared_dst = tmp_path / fga.SHARED
    shared_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / fga.SHARED, shared_dst)

    pkm = tmp_path / fga.HUBS["pokemon"]["file"]
    html = pkm.read_text(encoding="utf-8")
    assert '"chart":{"노말":{"노말":1,' in html
    pkm.write_text(html.replace('"chart":{"노말":{"노말":1,', '"chart":{"노말":{"노말":3,', 1), encoding="utf-8")

    normal = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--root", str(tmp_path)],
                            capture_output=True, text=True, cwd=str(ROOT))
    strict = subprocess.run([sys.executable, str(SCRIPT), "--as-of", AS_OF, "--root", str(tmp_path), "--strict"],
                            capture_output=True, text=True, cwd=str(ROOT))
    assert normal.returncode == 0 and "T1" in normal.stdout
    assert strict.returncode == 2, strict.stdout + strict.stderr


# --------------------------------------------------------------------------- #
# 직접 실행
# --------------------------------------------------------------------------- #
def _run_all() -> int:
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                if fn.__code__.co_argcount:
                    import tempfile
                    with tempfile.TemporaryDirectory() as d:
                        fn(Path(d))
                else:
                    fn()
                print(f"PASS {name}")
            except AssertionError as e:  # pragma: no cover
                fails += 1
                print(f"FAIL {name} — {e}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(_run_all())
