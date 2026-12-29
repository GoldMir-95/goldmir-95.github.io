#!/usr/bin/env python3
"""128-A 회귀 테스트 — 아크 레이더스 v2 메타데이터 스키마 · LoL/TFT/ARC 패치 파이프라인 점검.

    python3 -m pytest tests/128a/test_128a_arc_and_patch_pipeline.py -v
    python3 tests/128a/test_128a_arc_and_patch_pipeline.py

검증 범위
  1) `data/schemas/arc-raiders-v2.schema.json` 구조 — weapon·arc_unit·map·poi·skill·meta·range_dual 정의와 공백 3건
  2) 실제 아크 #arc-data 가 v2 스키마를 통과(무기 26·ARC 26·맵 7·스킬 0) · 스킬/좌표 창작 0 · Dolabra 이중 모드 표현
  3) 중복 ID 차단(ID1) · Dolabra 이중 모드: null(공백 info) / 객체(표현됨) / 단일 숫자(경고) / 비이중 null(오류)
  4) 패치 메타 대조(PM1~PM9): 실제 레지스트리 ↔ 허브 값, stale·patch_overdue 감지, 불일치 fixture
  5) TFT augFit 교차 참조 누락 7건(XR1) · data/apps.json ↔ 허브 기준일 불일치 2건(APP1)
  6) 문서 `<!-- 128A-PIPELINE -->` 스냅샷 일치·필수 섹션 · CLI(--json/--md/--strict) 정책
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import patch_pipeline_check as pp  # noqa: E402

SCRIPT = ROOT / "scripts" / "patch_pipeline_check.py"
SCHEMA_PATH = ROOT / "data" / "schemas" / "arc-raiders-v2.schema.json"
REGISTRY_PATH = ROOT / "data" / "patch-pipeline.json"
DOC = ROOT / "docs" / "128a-arc-metadata-and-riot-patch-pipeline.md"

AS_OF = "2026-12-29 22:40"  # 218-A: ARC 2.12.0(12-29) · 실버 12-28 · 허브 TFT 12-29 기준
AS_OF_FMT = "2026-12-29 22:40 KST"

# 218차 통합 기준선(baseline) — 허용 영역 밖 파일 때문에 남아 있는 알려진 불일치 (1 error + 2 warn).
#   ① PM2 tft checked_at           허브 2026-12-29(213-C TFT 허브 동기화) ↔ 레지스트리 2026-12-26
#   ② APP1 tft updated             data/apps.json 2026-12-26 ↔ 허브 기준일 2026-12-29
#   ③ APP1 arc-raiders updated     data/apps.json 2026-12-22 ↔ 허브 기준일 2026-12-29 (#385가 허브를 2.12.0/12-29로 올림)
# 218-A(#383)가 남겨 둔 ARC 허브 2.11.0 기준선(PM1·PM2 arc-raiders)은 #385 2.12.0 반영으로 해소됐다.
# TFT 레지스트리·data/apps.json(tft·arc-raiders)이 12-29 로 정리되면 이 기준선은 비워진다.
BASELINE = {
    ("PM2", "tft", "checked_at"),
    ("APP1", "tft", "updated"),
    ("APP1", "arc-raiders", "updated"),
}

FIXTURE_FILES = [
    "site/extra/lol/index.html",
    "site/extra/tft/index.html",
    "site/extra/arc-raiders/index.html",
    "site/extra/pokemon/index.html",
    "data/patch-pipeline.json",
    "data/schemas/arc-raiders-v2.schema.json",
    "data/apps.json",
    "data/game-data/silver-palace/meta.json",
]

_CACHE: dict = {}


# --------------------------------------------------------------------------- #
# 헬퍼
# --------------------------------------------------------------------------- #
def schema() -> dict:
    if "schema" not in _CACHE:
        _CACHE["schema"] = pp.load_schema(ROOT)
    return _CACHE["schema"]


def registry() -> dict:
    if "registry" not in _CACHE:
        _CACHE["registry"] = pp.load_registry(ROOT)
    return _CACHE["registry"]


def apps() -> dict:
    if "apps" not in _CACHE:
        _CACHE["apps"] = pp.load_apps(ROOT)
    return _CACHE["apps"]


def hubs() -> dict:
    if "hubs" not in _CACHE:
        _CACHE["hubs"] = pp.load_hubs(ROOT)
    return _CACHE["hubs"]


def arc_data() -> dict:
    return copy.deepcopy(hubs()["arc-raiders"]["data"])


def run_audit(hub_map=None, reg=None, sch=None, app_obj=None, as_of: str = AS_OF) -> dict:
    return pp.audit(
        reg if reg is not None else registry(),
        sch if sch is not None else schema(),
        app_obj if app_obj is not None else apps(),
        hub_map if hub_map is not None else hubs(),
        pp.parse_as_of(as_of),
    )


def with_arc(data: dict) -> dict:
    h = dict(hubs())
    h["arc-raiders"] = {"html": hubs()["arc-raiders"]["html"], "data": data}
    return h


def hits(rep: dict, rule: str, game: str | None = None, level: str | None = None) -> list[dict]:
    out = [f for f in rep["findings"] if f["rule"] == rule]
    if game is not None:
        out = [f for f in out if f.get("game") == game]
    if level is not None:
        out = [f for f in out if f["level"] == level]
    return out


def baseline_findings(rep: dict) -> list[dict]:
    """218-A 기준선 — 218-A 허용 영역 밖 파일(ARC 허브 site/** · TFT 허브/레지스트리 · apps.json) 탓에 남아 있는 알려진 불일치만 골라낸다."""
    return [f for f in rep["findings"] if (f["rule"], f.get("game"), f.get("item")) in BASELINE]


def baseline_hits(rep: dict, rule: str, level: str | None = None) -> list[dict]:
    return [f for f in baseline_findings(rep) if f["rule"] == rule and (level is None or f["level"] == level)]


def dolabra(data: dict) -> dict:
    return next(w for w in data["weapons"] if w["n"] == "Dolabra")


def make_root(tmp_path: Path) -> Path:
    for rel in FIXTURE_FILES:
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dst)
    return tmp_path


def load_json_at(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json_at(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def mutate_hub_data(root: Path, slug: str, fn) -> None:
    meta = pp.HUBS[slug]
    path = root / meta["file"]
    html = path.read_text(encoding="utf-8")
    data = pp.extract_json_block(html, meta["script"])
    fn(data)
    block = (
        f'<script id="{meta["script"]}" type="application/json">'
        + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        + "</script>"
    )
    html2 = re.sub(
        r'<script id="' + re.escape(meta["script"]) + r'" type="application/json">.*?</script>',
        lambda _m: block,
        html,
        count=1,
        flags=re.S,
    )
    assert html2 != html or block in html2
    path.write_text(html2, encoding="utf-8")


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=str(ROOT))


# --------------------------------------------------------------------------- #
# 1) v2 스키마 정의
# --------------------------------------------------------------------------- #
def test_arc_v2_schema_definition():
    s = schema()
    assert isinstance(s, dict)
    assert s["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert s["$id"].endswith("/data/schemas/arc-raiders-v2.schema.json")
    assert s["required"] == ["weapons", "arc", "maps"]
    assert s["additionalProperties"] is False
    assert set(s["properties"]) == {"meta", "weapons", "arc", "maps", "skills"}

    x = s["x-nexa"]
    assert x["version"] == "128-A" and x["status"] == "draft-proposal"
    assert x["wired_into_build"] is False
    assert x["current_counts"] == {"weapons": 26, "arc": 26, "maps": 7, "skills": 0}
    gaps = {g["id"]: g for g in x["gaps"]}
    assert set(gaps) == {"GAP-ARC-1", "GAP-ARC-2", "GAP-ARC-3"}
    assert gaps["GAP-ARC-1"]["item"] == "Dolabra" and gaps["GAP-ARC-1"]["field"] == "weapons[].range"
    assert gaps["GAP-ARC-2"]["field"] == "skills"
    assert gaps["GAP-ARC-3"]["field"] == "maps[].poi"
    # 123-A가 위키에서 확인한 Dolabra 값은 참고로만 두고, 가짜 수치를 데이터에 넣지 않는다
    ref = gaps["GAP-ARC-1"]["verified_reference"]
    assert ref["hip_m"] == 20 and ref["ads_m"] == 100
    assert ref["source_url"] == "https://arcraiders.wiki/wiki/Dolabra"

    defs = s["$defs"]
    assert set(defs) == {"meta", "range_dual", "weapon", "arc_unit", "poi", "map", "skill"}
    w = defs["weapon"]
    assert w["additionalProperties"] is False
    assert set(w["required"]) == {
        "n", "cls", "ammo", "rar", "mode", "dmg", "rpm", "mag", "head",
        "range", "pvp", "pve", "slots", "note", "one",
    }
    range_one_of = w["properties"]["range"]["oneOf"]
    assert len(range_one_of) == 3
    assert any(b.get("type") == "null" for b in range_one_of)
    assert any(b.get("$ref") == "#/$defs/range_dual" for b in range_one_of)
    assert set(defs["range_dual"]["required"]) == {"hip", "ads", "unit", "source_url", "verified_at"}
    # 스킬 트리 3계열(Conditioning·Mobility·Survival)은 위키 확인 계열만 허용
    assert defs["skill"]["properties"]["tree"]["enum"] == ["Conditioning", "Mobility", "Survival"]
    assert set(defs["skill"]["required"]) == {
        "id", "tree", "name", "max_points", "prereq", "effect", "source_url", "verified_at",
    }
    # 맵 좌표·POI 구조 (확장 예정 · 선택 필드)
    assert "coordinates" in defs["map"]["properties"] and "poi" in defs["map"]["properties"]
    assert "coordinates" not in defs["map"]["required"] and "poi" not in defs["map"]["required"]
    assert defs["poi"]["properties"]["kind"]["enum"] == ["extraction", "loot", "puzzle", "boss", "landmark", "other"]
    assert x["validator"] == "scripts/patch_pipeline_check.py"


# --------------------------------------------------------------------------- #
# 2) 실제 아크 데이터 ↔ v2 스키마
# --------------------------------------------------------------------------- #
def test_arc_real_data_validates_v2_schema():
    arc = arc_data()
    assert pp.validate_schema(arc, schema()) == []
    assert (len(arc["weapons"]), len(arc["arc"]), len(arc["maps"])) == (26, 26, 7)
    # 스킬 트리 데이터는 없다(창작 금지) — v2 스키마에만 정의되고 데이터에는 없다
    assert not any(k in arc for k in ("skills", "skillTree", "skill_tree"))
    assert [w["n"] for w in arc["weapons"] if w["range"] is None] == ["Dolabra"]
    assert all(isinstance(w["range"], (int, float)) for w in arc["weapons"] if w["n"] != "Dolabra")
    # 맵 좌표·POI 없음
    assert all("poi" not in m and "coordinates" not in m for m in arc["maps"])

    rep = run_audit()
    am = rep["arc_metadata"]
    assert am["schema_version"] == "128-A" and am["schema_errors"] == 0
    assert am["counts"] == {"weapons": 26, "arc": 26, "maps": 7, "skills": 0}
    assert am["range_missing"] == ["Dolabra"]
    assert am["skills_present"] is False
    assert am["map_poi_present"] is False and am["map_coordinates_present"] is False
    assert [g["id"] for g in am["gaps"]] == ["GAP-ARC-1", "GAP-ARC-2", "GAP-ARC-3"]
    assert hits(rep, "ARC1") == []


def test_schema_validator_rejects_broken_records():
    s = schema()
    arc = arc_data()
    bad = copy.deepcopy(arc["weapons"][0])
    bad.pop("n")
    bad["ammo"] = "plasma"
    bad["extra"] = 1
    errs = pp.validate_schema(bad, s["$defs"]["weapon"], s)
    joined = "\n".join(errs)
    assert "필수 필드 'n' 누락" in joined
    assert "허용값" in joined and "plasma" in joined
    assert "허용되지 않은 필드 'extra'" in joined

    # 스킬 노드: 출처·확인일 없는 노드는 거부(창작 금지)
    skill = {"id": "conditioning-1", "tree": "Conditioning", "name": "테스트", "max_points": 1, "prereq": [], "effect": "x"}
    errs2 = pp.validate_schema(skill, s["$defs"]["skill"], s)
    assert any("source_url" in e for e in errs2) and any("verified_at" in e for e in errs2)
    # 올바른 스킬 노드는 통과
    skill.update({"source_url": "https://arcraiders.wiki/wiki/Skills", "verified_at": "2026-12-26"})
    assert pp.validate_schema(skill, s["$defs"]["skill"], s) == []


# --------------------------------------------------------------------------- #
# 3) 중복 ID 차단 · Dolabra 이중 모드
# --------------------------------------------------------------------------- #
def test_duplicate_ids_blocked(tmp_path):
    root = make_root(tmp_path)

    def add_dups(data):
        data["weapons"].append(copy.deepcopy(data["weapons"][0]))  # Kettle 중복
        data["arc"].append(copy.deepcopy(data["arc"][0]))          # Wasp 중복
        data["maps"].append(copy.deepcopy(data["maps"][0]))        # Dam Battlegrounds 중복

    mutate_hub_data(root, "arc-raiders", add_dups)
    rep = pp.check(root, pp.parse_as_of(AS_OF))
    id1 = hits(rep, "ID1", "arc-raiders", "error")
    items = {f["item"] for f in id1}
    assert items == {"Kettle", "Wasp", "Dam Battlegrounds"}
    # 218차 통합: 기준선(PM2 TFT 1 error) + 중복 ID 3 error = 4 error · warn 2 (APP1 tft·arc-raiders)
    assert len(baseline_findings(rep)) == 3 and rep["summary"]["errors"] == 4
    assert pp.exit_code(rep, strict=True) == 2

    strict = _run_cli("--as-of", AS_OF, "--root", str(root), "--strict")
    assert strict.returncode == 2, strict.stdout + strict.stderr
    assert "ID1" in strict.stdout


def test_dolabra_dual_mode_representation():
    # ① 현재 데이터: range null + 이중 모드 표기 → ARC2 info 하나(오류 아님)
    rep = run_audit()
    dual = rep["arc_metadata"]["dual_mode"]
    assert len(dual) == 1
    assert dual[0] == {"name": "Dolabra", "mode": "반자동(힙 / ADS 빔)", "range": None, "represented": False}
    assert len(hits(rep, "ARC2", "arc-raiders", "info")) == 1
    assert hits(rep, "ARC3") == [] and hits(rep, "ARC4") == []
    assert "range" in dolabra(arc_data()) and dolabra(arc_data())["range"] is None

    # ② v2 이중 모드 객체로 표현 → 스키마 통과, ARC2 사라지고 represented=True
    arc = arc_data()
    d = dolabra(arc)
    d["range"] = {"hip": 20, "ads": 100, "unit": "m",
                  "source_url": "https://arcraiders.wiki/wiki/Dolabra", "verified_at": "2026-12-26"}
    d["range_note"] = "힙 20m · ADS 100m 이중 모드 — 단일 수치 아님"
    assert pp.validate_schema(arc, schema()) == []
    rep2 = run_audit(with_arc(arc))
    assert rep2["arc_metadata"]["schema_errors"] == 0
    assert rep2["arc_metadata"]["dual_mode"][0]["represented"] is True
    assert hits(rep2, "ARC2") == [] and hits(rep2, "ARC3") == []
    assert rep2["arc_metadata"]["range_missing"] == []
    assert "GAP-ARC-1" not in [g["id"] for g in rep2["arc_metadata"]["gaps"]]

    # ③ 이중 모드 무기를 단일 숫자로 접음 → ARC3 warn
    arc3 = arc_data()
    dolabra(arc3)["range"] = 20
    assert pp.validate_schema(arc3, schema()) == []
    rep3 = run_audit(with_arc(arc3))
    assert len(hits(rep3, "ARC3", "arc-raiders", "warn")) == 1
    assert hits(rep3, "ARC2") == []
    assert rep3["arc_metadata"]["dual_mode"][0]["represented"] is False

    # ④ 이중 모드 객체가 불완전(ads 누락) → 스키마 오류(ARC1)
    arc4 = arc_data()
    dolabra(arc4)["range"] = {"hip": 20, "unit": "m",
                              "source_url": "https://arcraiders.wiki/wiki/Dolabra", "verified_at": "2026-12-26"}
    rep4 = run_audit(with_arc(arc4))
    assert len(hits(rep4, "ARC1", "arc-raiders", "error")) >= 1
    assert rep4["arc_metadata"]["schema_errors"] >= 1

    # ⑤ 이중 모드 표기가 아닌 무기의 range null → ARC4 error
    arc5 = arc_data()
    next(w for w in arc5["weapons"] if w["n"] == "Kettle")["range"] = None
    rep5 = run_audit(with_arc(arc5))
    arc4s = hits(rep5, "ARC4", "arc-raiders", "error")
    assert len(arc4s) == 1 and arc4s[0]["item"] == "Kettle"
    assert pp.exit_code(rep5, strict=True) == 2


# --------------------------------------------------------------------------- #
# 4) 패치 메타 실데이터 · stale · overdue
# --------------------------------------------------------------------------- #
def test_registry_values_and_actual_report():
    reg = registry()
    assert reg["schema_version"] == "1.0.0"
    g = reg["games"]
    # 140-A: 실버 팰리스 정식 등재(D-9) · LoL 기준일 2026-12-26 동기화
    assert set(g) == {"lol", "tft", "arc-raiders", "silver-palace"}
    assert g["lol"]["version"] == "26.24" and g["lol"]["ddragon_version"] == "16.24.1"
    assert g["lol"]["checked_at"] == "2026-12-26" and g["lol"]["next_patch_at"] == "2027-01-07"
    assert g["lol"]["next_patch"] == "27.1"
    assert g["tft"]["version"] == "19.2" and g["tft"]["checked_at"] == "2026-12-26"
    assert g["tft"]["next_patch_at"] == "2027-01-07" and g["tft"]["next_patch"] == "19.3"
    assert g["arc-raiders"]["version"] == "2.12.0" and g["arc-raiders"]["checked_at"] == "2026-12-29"
    assert g["arc-raiders"]["next_patch_at"] is None and g["arc-raiders"]["next_patch_note"]
    assert g["silver-palace"]["version"] == "1.0" and g["silver-palace"]["checked_at"] == "2026-12-28"
    assert g["silver-palace"]["next_patch_at"] is None and g["silver-palace"]["next_patch_note"]
    assert g["silver-palace"]["source_url"] == "https://silverpalace.elementagames.com/ko-kr/news"
    for slug, meta in g.items():
        assert meta["stale_after_days"] == 14, slug
        assert meta["source_url"].startswith("https://"), slug
        assert set(pp.REGISTRY_REQUIRED) <= set(meta), slug

    rep = run_audit()
    assert rep["as_of"] == AS_OF_FMT and rep["as_of_date"] == "2026-12-29"
    # 218차 통합 기준선: 1 error(TFT 허브 12-29 PM2) + 2 warn(APP1 TFT·ARC) · info 5 유지
    assert rep["summary"] == {"errors": 1, "warnings": 2, "info": 5}
    assert len(baseline_findings(rep)) == 3
    assert sorted((f["rule"], f["game"], f["item"]) for f in baseline_findings(rep)) == sorted(BASELINE)
    assert hits(rep, "PM1", "lol") == [] and hits(rep, "PM1", "tft") == [] and hits(rep, "PM1", "silver-palace") == []
    assert hits(rep, "PM3") == [] and hits(rep, "PM4") == [] and hits(rep, "PM5") == []
    assert [f["game"] for f in hits(rep, "PM6", level="info")] == ["arc-raiders", "silver-palace"]
    assert hits(rep, "PM7") == [] and hits(rep, "PM8") == [] and hits(rep, "PM9") == []
    assert hits(rep, "ID1") == []

    lol = rep["games"]["lol"]
    assert lol["hub_version"] == "26.24" and lol["ddragon_version"] == "16.24.1"
    assert lol["checked_age_days"] == 3 and lol["stale"] is False
    assert lol["days_to_next_patch"] == 9 and lol["overdue"] is False
    assert lol["apps_updated"] == "2026-12-26" and lol["apps_matches_hub_date"] is True
    silver = rep["games"]["silver-palace"]
    assert silver["version"] == "1.0" and silver["hub_version"] == "1.0"
    assert silver["checked_age_days"] == 1 and silver["stale"] is False
    assert silver["next_patch_unpublished"] is True
    # 191-B: 실버 팰리스도 APPS_GAME_SLUGS 에 포함 — apps.updated·meta·허브 문구 모두 2026-12-28
    assert rep["apps_dates"]["silver-palace"] == {"apps_updated": "2026-12-28", "hub_basis_date": "2026-12-28", "match": True}
    assert silver["apps_updated"] == "2026-12-28" and silver["apps_matches_hub_date"] is True
    tft = rep["games"]["tft"]
    assert tft["checked_age_days"] == 3 and tft["days_to_next_patch"] == 9
    # 218-A 기준선: 허브 TFT 기준일만 2026-12-29(213-C) · 레지스트리·apps.json 은 2026-12-26 → 일치 false (PM2·APP1)
    assert tft["hub_checked_at"] == "2026-12-29" and tft["checked_at"] == "2026-12-26"
    assert tft["apps_matches_hub_date"] is False
    arc = rep["games"]["arc-raiders"]
    assert arc["checked_age_days"] == 0 and arc["next_patch_at"] is None
    # 218차 통합: #385 가 허브를 2.12.0/12-29 로 올려 PM1·PM2 해소 · 대신 apps.json 12-22 와는 불일치(APP1)
    assert arc["next_patch_unpublished"] is True and arc["apps_matches_hub_date"] is False
    assert arc["version"] == "2.12.0" and arc["hub_version"] == "2.12.0"
    assert arc["checked_at"] == "2026-12-29" and arc["hub_checked_at"] == "2026-12-29"

    # 130-B: TFT augFit을 현재 덱·증강 목록만 참조하도록 정리(4항목) → XR1 0건
    xr1 = hits(rep, "XR1", "tft", "warn")
    assert xr1 == [], xr1
    tft_hub = json.loads(re.search(r'<script id="tft-data"[^>]*>(.*?)</script>',
                                   (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8"),
                                   re.S).group(1))
    aug_names = {a["n"] for a in tft_hub["augments"]}
    deck_names = {d["name"] for d in tft_hub["decks"]}
    assert tft_hub["augFit"] and all(f["deck"] in deck_names for f in tft_hub["augFit"])
    assert all(set(f["augs"]) <= aug_names for f in tft_hub["augFit"])
    # 218차 통합 기준선: data/apps.json tft.updated 2026-12-26 · arc-raiders.updated 2026-12-22 ↔ 허브 기준일 2026-12-29 — APP1 warn 2건은 기준선
    app1 = hits(rep, "APP1", level="warn")
    assert [(f["game"], f["item"]) for f in app1] == [("tft", "updated"), ("arc-raiders", "updated")], app1
    assert baseline_hits(rep, "APP1", "warn") == app1
    assert rep["apps_dates"]["tft"] == {"apps_updated": "2026-12-26", "hub_basis_date": "2026-12-29", "match": False}
    assert rep["apps_dates"]["pokemon"]["match"] is True
    assert rep["apps_dates"]["lol"]["apps_updated"] == "2026-12-26"
    assert rep["apps_dates"]["arc-raiders"] == {"apps_updated": "2026-12-22", "hub_basis_date": "2026-12-29", "match": False}
    assert rep["apps_dates"]["pokemon"] == {"apps_updated": "2026-12-15", "hub_basis_date": "2026-12-15", "match": True}

    # 공백 info 3건 + ARC·실버 팰리스 일정 미공개 PM6 info 2건 = info 5
    assert len(hits(rep, "ARC2")) == 1 and len(hits(rep, "ARC5")) == 1 and len(hits(rep, "ARC6")) == 1


def test_stale_and_patch_overdue_detection():
    # 218-A: ARC 기준일이 2026-12-29 로 당겨져(PR #379) LoL·TFT(12-26)보다 최신이다.
    # 2027-01-08: LoL·TFT 13일 · ARC 10일 · 실버 11일 — 모두 임계(14) 안이라 stale 0건.
    #              LoL·TFT 는 다음 패치(01-07)가 지나 overdue(PM5 warn)
    r1 = run_audit(as_of="2027-01-08")
    assert hits(r1, "PM4", level="warn") == []
    assert r1["games"]["lol"]["checked_age_days"] == 13 and r1["games"]["tft"]["checked_age_days"] == 13
    assert r1["games"]["arc-raiders"]["checked_age_days"] == 10
    assert r1["games"]["silver-palace"]["checked_age_days"] == 11 and r1["games"]["silver-palace"]["stale"] is False
    assert r1["games"]["lol"]["stale"] is False and r1["games"]["tft"]["stale"] is False
    assert r1["games"]["arc-raiders"]["stale"] is False
    assert sorted(f["game"] for f in hits(r1, "PM5", level="warn")) == ["lol", "tft"]

    # 2027-01-10: LoL·TFT(12-26, 15일) stale · ARC(12-29, 12일)·실버(12-28, 13일)는 임계 안
    r2 = run_audit(as_of="2027-01-10")
    assert {f["game"] for f in hits(r2, "PM4", level="warn")} == {"lol", "tft"}
    overdue = hits(r2, "PM5", level="warn")
    assert sorted(f["game"] for f in overdue) == ["lol", "tft"]
    assert r2["games"]["lol"]["overdue"] is True and r2["games"]["tft"]["days_to_next_patch"] == -3
    assert r2["games"]["arc-raiders"]["overdue"] is False and r2["games"]["silver-palace"]["overdue"] is False
    # 기준선(PM2 TFT 1 error + APP1 tft·arc-raiders 2 warn)은 그대로 — 새 error 0건
    assert r2["summary"]["errors"] == 1 and len(baseline_findings(r2)) == 3
    assert pp.exit_code(r2, strict=True) == 2  # 기준선 error 포함
    assert pp.exit_code({"summary": {"errors": 0, "warnings": r2["summary"]["warnings"]}}, strict=True) == 0

    # ARC만 stale 인 경우(레지스트리 기준일을 2026-12-22 로 되돌린 사본) — PM4 단독 감지 · LoL·TFT·실버는 임계 안
    reg = copy.deepcopy(registry())
    reg["games"]["arc-raiders"]["checked_at"] = "2026-12-22"
    r_arc = run_audit(reg=reg, as_of="2027-01-08")
    assert [f["game"] for f in hits(r_arc, "PM4", level="warn")] == ["arc-raiders"]
    assert r_arc["games"]["arc-raiders"]["checked_age_days"] == 17 and r_arc["games"]["arc-raiders"]["stale"] is True
    assert r_arc["games"]["lol"]["stale"] is False and r_arc["games"]["tft"]["stale"] is False


def test_registry_mismatch_detection(tmp_path):
    root = make_root(tmp_path)
    reg = load_json_at(root / "data" / "patch-pipeline.json")
    reg["games"]["lol"]["version"] = "26.25"                    # PM1
    reg["games"]["lol"]["ddragon_version"] = "16.25.1"          # PM1
    reg["games"]["tft"]["checked_at"] = "2026-12-19"            # PM2
    reg["games"]["tft"]["next_patch_at"] = "2027-13-40"         # PM6 error
    reg["games"]["arc-raiders"]["source_url"] = "ftp://bad"     # PM7
    reg["games"]["arc-raiders"]["stale_after_days"] = 0         # PM8
    del reg["games"]["arc-raiders"]["next_patch_note"]          # next_patch_at null 인데 사유 없음 → PM6 warn
    save_json_at(root / "data" / "patch-pipeline.json", reg)

    rep = pp.check(root, pp.parse_as_of(AS_OF))
    # 218차 통합 기준선(PM2 TFT · APP1 tft·arc-raiders) 포함 → PM1 2건 · PM2 1건 · 총 6 error · 3 warn
    assert sorted((f["game"], f["item"]) for f in hits(rep, "PM1", level="error")) == [
        ("lol", "ddragon_version"), ("lol", "version")]
    assert sorted((f["game"], f["item"]) for f in hits(rep, "PM2", level="error")) == [
        ("tft", "checked_at")]
    assert hits(rep, "PM6", "tft", "error") and hits(rep, "PM6", "arc-raiders", "warn")
    assert hits(rep, "PM7", "arc-raiders", "error")
    assert hits(rep, "PM8", "arc-raiders", "error")
    assert rep["summary"]["errors"] == 6 and rep["summary"]["warnings"] == 3
    strict = _run_cli("--as-of", AS_OF, "--root", str(root), "--strict")
    assert strict.returncode == 2

    # 필수 필드 누락 → PM9
    reg2 = load_json_at(root / "data" / "patch-pipeline.json")
    del reg2["games"]["lol"]["next_patch_at"]
    save_json_at(root / "data" / "patch-pipeline.json", reg2)
    rep2 = pp.check(root, pp.parse_as_of(AS_OF))
    assert any(f["rule"] == "PM9" and f.get("item") == "next_patch_at" for f in rep2["findings"])

    # 2027-01-08 기준이면 미래 아님 — 대신 2027-01-01 에 checked_at 12-19 는 미래(PM3) 아님(과거)
    reg3 = load_json_at(ROOT / "data" / "patch-pipeline.json")
    reg3["games"]["lol"]["checked_at"] = "2027-01-05"
    save_json_at(root / "data" / "patch-pipeline.json", reg3)
    rep3 = pp.check(root, pp.parse_as_of("2027-01-01"))
    assert hits(rep3, "PM3", "lol", "error") and hits(rep3, "PM2", "lol", "error")


# --------------------------------------------------------------------------- #
# 5) 교차 참조 · apps.json 기준일
# --------------------------------------------------------------------------- #
def test_tft_augfit_cross_reference_detection(tmp_path):
    root = make_root(tmp_path)

    def fix(data):
        data["augFit"] = [
            {"deck": "전쟁기계 애쉬 리롤", "augs": ["복제 생성", "없는 증강"], "w": "테스트"},
            {"deck": "없는 덱", "augs": [], "w": "테스트"},
        ]

    mutate_hub_data(root, "tft", fix)
    rep = pp.check(root, pp.parse_as_of(AS_OF))
    xr1 = hits(rep, "XR1", "tft", "warn")
    assert len(xr1) == 2
    assert {f["item"] for f in xr1} == {"없는 증강", "없는 덱"}

    # 실제 augFit 을 비우면 XR1 0 · 경고는 218차 통합 기준선 APP1 2건(tft·arc-raiders)만
    mutate_hub_data(root, "tft", lambda d: d.__setitem__("augFit", []))
    rep2 = pp.check(root, pp.parse_as_of(AS_OF))
    assert hits(rep2, "XR1") == []
    assert rep2["summary"]["warnings"] == 2 and baseline_hits(rep2, "APP1", "warn") == hits(rep2, "APP1", level="warn")


def test_apps_date_mismatch_detection(tmp_path):
    root = make_root(tmp_path)
    a = load_json_at(root / "data" / "apps.json")
    a["apps"]["lol"]["updated"] = "2026-12-26"        # 일치로 변경(140-A 기준일)
    a["apps"]["arc-raiders"]["updated"] = "2026-12-29"  # 일치로 변경(218차: 허브 2.12.0 기준일 12-29)
    del a["apps"]["tft"]["updated"]                   # APP2
    a["apps"]["pokemon"]["updated"] = "2026-12-14"    # APP1
    save_json_at(root / "data" / "apps.json", a)

    rep = pp.check(root, pp.parse_as_of(AS_OF))
    assert hits(rep, "APP1", "lol") == [] and hits(rep, "APP1", "arc-raiders") == []
    assert len(hits(rep, "APP2", "tft", "warn")) == 1
    assert len(hits(rep, "APP1", "pokemon", "warn")) == 1
    assert rep["apps_dates"]["lol"]["match"] is True and rep["apps_dates"]["arc-raiders"]["match"] is True
    assert rep["apps_dates"]["tft"]["match"] is False and rep["apps_dates"]["pokemon"]["match"] is False


# --------------------------------------------------------------------------- #
# 6) 문서 스냅샷 · CLI
# --------------------------------------------------------------------------- #
def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def test_doc_snapshot_matches_current_report():
    doc = _doc()
    m = re.search(r"<!-- 128A-PIPELINE -->\s*```json\s*(\{.*?\})\s*```", doc, re.S)
    assert m, "<!-- 128A-PIPELINE --> 스냅샷 없음"
    snap = json.loads(m.group(1))
    assert snap == run_audit(), "문서 스냅샷이 현재 데이터 실행 결과와 다릅니다(재생성 필요)"


def test_doc_required_sections_and_limits():
    doc = _doc()
    for heading in (
        "## 1. 열린 PR·병렬 작업 교집합 점검",
        "## 2. 아크 레이더스 메타데이터 현황과 공백",
        "## 3. LoL 증바람·TFT 패치 파이프라인 설계",
        "## 4. 자동 점검 — `scripts/patch_pipeline_check.py`",
        "## 5. 회귀 테스트 — `tests/128a/test_128a_arc_and_patch_pipeline.py`",
        "## 6. 변경 파일과 검증",
        "## 7. 한계와 후속 제안 (이번 PR 미반영)",
    ):
        assert heading in doc, heading
    for needle in (
        "1e2b9de7", "127-A", "#233", "#231", "#232", "교집합이 있는 열린 PR은 0건",
        "data/schemas/arc-raiders-v2.schema.json", "data/patch-pipeline.json",
        "Dolabra", "20 m", "100 m", "스킬 트리", "Conditioning", "Mobility", "Survival",
        "maps[].poi", "coordinates",
        "26.24", "16.24.1", "27.1", "2027-01-07", "19.2", "19.3", "2.11.0",
        "TFT `augFit`", "하이퍼팝 코부코 리롤", "교환의 장+", "간 큰 도박",
        "data/apps.json", "2026-12-20", "error 0 · warn 0 · info 5",
        "병합·운영 배포 없음", "dist/**", "창작",
    ):
        assert needle in doc, needle
    assert "병합했습니다" not in doc and "배포했습니다" not in doc


def test_cli_json_md_text_and_strict():
    out = _run_cli("--as-of", AS_OF, "--json")
    assert out.returncode == 0, out.stderr
    parsed = json.loads(out.stdout)
    assert parsed == run_audit()
    assert parsed["summary"] == {"errors": 1, "warnings": 2, "info": 5}

    md = _run_cli("--as-of", AS_OF, "--md")
    assert md.returncode == 0 and "128-A 패치 파이프라인 · 아크 메타데이터 점검 리포트" in md.stdout
    for needle in ("LoL 증바람", "TFT", "아크 레이더스", "26.24", "DDragon 16.24.1", "27.1", "19.3",
                   "Dolabra", "GAP-ARC-1", "GAP-ARC-2", "GAP-ARC-3", "data/apps.json ↔ 허브 기준일", "일치"):
        assert needle in md.stdout, needle

    txt = _run_cli("--as-of", AS_OF)
    assert txt.returncode == 0 and "error 1 · warn 2 · info 5" in txt.stdout
    assert "PM6" in txt.stdout and "ARC2" in txt.stdout and "APP1" in txt.stdout

    strict = _run_cli("--as-of", AS_OF, "--strict")
    assert strict.returncode == 2  # 218차 통합 기준선 error 1건(TFT 허브 12-29 PM2) 포함

    # exit 정책: --strict 는 구조 오류(error)가 있을 때만 2
    assert pp.exit_code({"summary": {"errors": 1, "warnings": 0}}, strict=True) == 2
    assert pp.exit_code({"summary": {"errors": 0, "warnings": 9}}, strict=True) == 0
    assert pp.exit_code({"summary": {"errors": 9}}, strict=False) == 0


# --------------------------------------------------------------------------- #
# 직접 실행
# --------------------------------------------------------------------------- #
def _run_all() -> int:
    fails = 0
    import tempfile

    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                if fn.__code__.co_argcount:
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
