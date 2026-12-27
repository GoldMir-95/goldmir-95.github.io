#!/usr/bin/env python3
"""158-A — LoL 솔로 랭크 데이터 무결성 · 생성 산출물(<50KB) · 7게이트 정합 검증.

    python3 -m pytest tests/158a/ -q

검증 범위
  1) `data/lol/solo-snapshot.json` — 최신 스냅샷 스키마(챔피언 수·정렬·필드·포지션 비율·핵심 룬·출처·기준일)
  2) 빈칸 원칙 — 승률·픽률·밴률·티어 등 실측 없는 수치 0건(없는 값은 null 그대로, 날조 금지)
  3) Data Dragon 버전 형식 — `version`(x.y.z) · `patch`(x.y) · `rates_patch`(x.y) · `checked_at`(YYYY-MM-DD 달력 날짜)
  4) `scripts/sync_lol_meta.py` — 공개 소스만 사용 · 승률/픽률/밴률 미기록 계약 · 스냅샷↔내장 JS 동기
  5) `data/generated/meta-deltas.json` · 오버레이 번들 3종 `< 50KB(51,200 B)` · `--check` 0오류
  6) 7게이트 정합 — `verify_full_release_gate.py` 7게이트 정의 · `docs/150a-launch-runbook.md` K1:M1 정정 ·
     회귀 3종(tests/113a·147a·149a_meta) 환경 호환 마커

네트워크를 쓰지 않는다. 저장소 파일은 읽기만 한다(`--check` 모드는 파일을 쓰지 않는다).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAP_PATH = ROOT / "data" / "lol" / "solo-snapshot.json"
DATA_JS = ROOT / "site" / "static" / "js" / "lol-solo-data.js"
SYNC_PY = ROOT / "scripts" / "sync_lol_meta.py"
DELTAS_PATH = ROOT / "data" / "generated" / "meta-deltas.json"
BUNDLE_DIR = ROOT / "overlay-app" / "api" / "generated"
BUNDLE_GAMES = ("tft", "lol", "silver-palace")
BUNDLE_LIMIT = 51_200  # 50KB
POSITIONS = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")
FORBIDDEN_CHAMP_KEYS = ("win", "winRate", "pickRate", "banRate", "tier", "rank", "score",
                        "avgPlace", "avg_place", "deltaPlace", "delta_place")
CHAMP_KEYS = {"id", "numId", "name", "title", "tags", "info", "partype", "stats", "playRate"}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run_script(*args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=timeout)


# --------------------------------------------------------------------------- 1. 스냅샷 스키마
def test_snapshot_top_level_schema_and_champion_count():
    assert SNAP_PATH.is_file(), "data/lol/solo-snapshot.json 없음"
    snap = read_json(SNAP_PATH)
    for key in ("version", "patch", "checked_at", "sources", "rates_patch",
                "champion_count", "champions", "keystones", "note"):
        assert key in snap, f"스냅샷 최상위 키 누락: {key}"
    champs = snap["champions"]
    # 158-A 기준 실측: 173챔피언(최신 스냅샷 수량과 champion_count 일치, 170 이상)
    assert snap["champion_count"] == len(champs) >= 170, (snap["champion_count"], len(champs))
    assert snap["champion_count"] == 173, f"158-A 실측 스냅샷은 173챔피언: {snap['champion_count']}"
    ids = [c["id"] for c in champs]
    assert len(ids) == len(set(ids)), "champion id 중복"
    assert len({c["numId"] for c in champs}) == len(champs), "numId 중복"
    # build_snapshot 이 한글 이름순으로 정렬한다
    assert [c["name"] for c in champs] == sorted(c["name"] for c in champs), "이름순 정렬 아님"
    assert all(re.fullmatch(r"\d+", str(c["numId"])) for c in champs), "numId 숫자 아님"
    assert all(isinstance(c.get("tags"), list) for c in champs)


def test_snapshot_champion_entry_schema():
    snap = read_json(SNAP_PATH)
    for c in snap["champions"]:
        assert set(c) == CHAMP_KEYS, (c.get("id"), sorted(set(c) ^ CHAMP_KEYS))
        assert set(c["info"]) == {"attack", "defense", "magic", "difficulty"}, c["id"]
        assert all(isinstance(c["info"][k], int) and 0 <= c["info"][k] <= 10 for k in c["info"])
        assert isinstance(c["partype"], str)
        assert isinstance(c["name"], str) and c["name"].strip() and isinstance(c["title"], str)
        stats = c["stats"]
        for sk in ("hp", "hpperlevel", "mp", "mpperlevel", "movespeed", "armor",
                   "armorperlevel", "spellblock", "spellblockperlevel", "attackrange",
                   "hpregen", "hpregenperlevel", "mpregen", "mpregenperlevel", "crit",
                   "critperlevel", "attackdamage", "attackdamageperlevel",
                   "attackspeedperlevel", "attackspeed"):
            assert sk in stats, (c["id"], sk)
            assert isinstance(stats[sk], (int, float)) and stats[sk] >= 0, (c["id"], sk, stats[sk])
        assert stats["attackrange"] > 0 and stats["hp"] > 0
        pr = c["playRate"]
        assert set(pr) == set(POSITIONS), (c["id"], sorted(pr))
        for p in POSITIONS:
            v = pr[p]
            # 미실측은 None(날조 0) · 실측은 0~100 범위 숫자
            assert v is None or (isinstance(v, (int, float)) and 0 <= v <= 100), (c["id"], p, v)


def test_snapshot_keystones_and_sources():
    snap = read_json(SNAP_PATH)
    kss = snap["keystones"]
    assert len(kss) >= 15, f"핵심 룬 목록 부족: {len(kss)}"
    names = [k["name"] for k in kss]
    assert len(names) == len(set(names)), "핵심 룬 이름 중복"
    for k in kss:
        assert set(k) == {"name", "path", "icon"}
        assert k["name"].strip() and k["path"].strip()
        assert k["icon"].startswith("perk-images/"), k["icon"]
    src = snap["sources"]
    assert isinstance(src, list) and len(src) >= 2
    assert all(str(s.get("url", "")).startswith("https://") for s in src)
    assert any("ddragon.leagueoflegends.com" in s["url"] for s in src), "Data Dragon 출처 누락"
    assert any("championrates" in s["url"] for s in src), "포지션 비율 공개 소스 누락"
    assert "승률" in snap["note"] and "포함하지 않음" in snap["note"], "날조 금지 안내 문구 누락"


# --------------------------------------------------------------------------- 2. 빈칸 원칙 (날조 0)
def test_no_fabricated_unmeasured_numbers():
    snap = read_json(SNAP_PATH)
    # 챔피언 항목에 승률·픽률·밴률·티어·등수·점수 같은 '실측 없는 수치'가 들어가면 실패
    for c in snap["champions"]:
        for bad in FORBIDDEN_CHAMP_KEYS:
            assert bad not in c, f"{c['id']}: 날조/미실측 필드 {bad}"
    text = SNAP_PATH.read_text(encoding="utf-8")
    for token in ('"win"', '"winRate"', '"pickRate"', '"banRate"', '"tier"', '"rank"'):
        assert token not in text, f"스냅샷에 미실측 수치 키 {token} 발견"
    # 미실측 포지션은 0으로 채우지 않고 None(빈칸) 으로 남긴다 — None 표본 존재 확인
    values = [c["playRate"][p] for c in snap["champions"] for p in POSITIONS]
    assert any(v is None for v in values), "미실측 빈칸(None) 표본이 없음 — 0 날조 의심"
    assert len(values) == 173 * 5
    # 실측 비율은 실제 분포를 이룬다(포지션마다 0.5% 이상 챔피언 20명 이상)
    for p in POSITIONS:
        n = sum(1 for c in snap["champions"] if (c["playRate"].get(p) or 0) >= 0.5)
        assert n >= 20, (p, n)
    # 포지션별 비율 합은 100% 안팎(100 이하 합리 범위 — 한 챔피언이 여러 포지션에 분포)
    for p in POSITIONS:
        total = sum(c["playRate"][p] or 0 for c in snap["champions"])
        assert 50 <= total <= 105, (p, round(total, 2))


# --------------------------------------------------------------------------- 3. 버전·날짜 형식
def test_datadragon_version_and_date_format():
    snap = read_json(SNAP_PATH)
    assert re.fullmatch(r"\d+\.\d+\.\d+", snap["version"]), snap["version"]
    assert snap["patch"] == ".".join(snap["version"].split(".")[:2]), (snap["patch"], snap["version"])
    assert re.fullmatch(r"\d+\.\d+", snap["patch"]), snap["patch"]
    assert re.fullmatch(r"\d+\.\d+", str(snap["rates_patch"])), snap["rates_patch"]
    # checked_at 은 실제 달력 날짜(YYYY-MM-DD)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", snap["checked_at"]), snap["checked_at"]
    date.fromisoformat(snap["checked_at"])
    assert int(snap["version"].split(".")[0]) >= 14, "Data Dragon 메이저 버전이 비정상"


def test_embedded_data_js_mirrors_snapshot():
    assert DATA_JS.is_file(), "site/static/js/lol-solo-data.js 없음"
    text = DATA_JS.read_text(encoding="utf-8")
    assert "scripts/sync_lol_meta.py" in text and "자동 생성" in text
    m = re.search(r"window\.__NEXA_LOL_SOLO_DATA__=(\{.*\});\s*$", text, re.S)
    assert m, "__NEXA_LOL_SOLO_DATA__ 페이로드 파싱 실패"
    emb = json.loads(m.group(1))
    snap = read_json(SNAP_PATH)
    assert emb["version"] == snap["version"]
    assert emb["ratesPatch"] == snap["rates_patch"]
    assert emb["checkedAt"] == snap["checked_at"]
    assert len(emb["champions"]) == snap["champion_count"]
    assert [c["id"] for c in emb["champions"]] == [c["id"] for c in snap["champions"]]
    for e, s in zip(emb["champions"], snap["champions"]):
        assert e["playRate"] == s["playRate"], f"{s['id']}: 내장 비율이 스냅샷과 다름"
        assert e["numId"] == s["numId"] and e["name"] == s["name"]
    for bad in FORBIDDEN_CHAMP_KEYS:
        assert f'"{bad}"' not in text, f"내장 JS 에 미실측 필드 {bad}"


# --------------------------------------------------------------------------- 4. sync_lol_meta.py 계약
def test_sync_script_contract():
    src = SYNC_PY.read_text(encoding="utf-8")
    assert "solo-snapshot.json" in src and "lol-solo-data.js" in src
    assert 'POSITIONS = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")' in src
    assert "ddragon.leagueoflegends.com" in src and "championrates.json" in src
    assert "--check" in src and "--fixture-dir" in src
    # 승률·픽률·밴률은 소스에 없으므로 스냅샷에 넣지 않는다는 계약(주석 + note)
    assert "승률·픽률·밴률은 이 소스들에 없으므로 스냅샷에 넣지 않는다" in src
    for bad in ('"winRate"', '"pickRate"', '"banRate"', "winRate:", "pickRate:", "banRate:"):
        assert bad not in src, f"sync 스크립트가 미실측 수치를 기록하려 함: {bad}"
    # 스냅샷 JSON 은 ensure_ascii=False(한글 이름 유지) · 내장 JS 는 window.__NEXA_LOL_SOLO_DATA__
    assert "ensure_ascii=False" in src and "window.__NEXA_LOL_SOLO_DATA__" in src
    # 오프라인 테스트: build_snapshot 이 승률 필드를 만들지 않음(합성 fixture)
    sys.path.insert(0, str(ROOT / "scripts"))
    import sync_lol_meta  # noqa: E402
    snap = sync_lol_meta.build_snapshot(
        ["16.24.1"],
        {"data": {"Ahri": {"id": "Ahri", "key": "103", "name": "아리", "title": "구미호",
                           "tags": ["Mage"], "info": {"attack": 3, "defense": 4, "magic": 8, "difficulty": 5},
                           "partype": "마나", "stats": {"hp": 590, "attackrange": 550}}}},
        [{"name": "마법", "slots": [{"runes": [{"name": "콩콩이 소환", "icon": "perk-images/Styles/Sorcery/SummonAery/SummonAery.png"}]}]}],
        {"patch": "16.3", "data": {"103": {"MIDDLE": {"playRate": 0}, "TOP": {"playRate": 0.5}}}},
        "2026-12-26",
    )
    assert snap["version"] == "16.24.1" and snap["patch"] == "16.24"
    assert snap["champion_count"] == 1 and snap["keystones"][0]["name"] == "콩콩이 소환"
    ch = snap["champions"][0]
    assert set(ch) == CHAMP_KEYS
    assert ch["playRate"]["TOP"] == 0.5 and ch["playRate"]["MIDDLE"] == 0
    # 비율 소스가 없는 포지션은 None(0 날조 아님)
    assert ch["playRate"]["JUNGLE"] is None and ch["playRate"]["UTILITY"] is None
    for bad in FORBIDDEN_CHAMP_KEYS:
        assert bad not in ch


# --------------------------------------------------------------------------- 5. 델타·번들 < 50KB · --check
def test_overlay_bundles_under_50kb_and_schema():
    assert BUNDLE_DIR.is_dir(), "overlay-app/api/generated 없음"
    sizes = {}
    for game in BUNDLE_GAMES:
        path = BUNDLE_DIR / f"{game}.json"
        assert path.is_file(), f"오버레이 번들 없음: {path}"
        raw = path.read_bytes()
        sizes[game] = len(raw)
        assert len(raw) < BUNDLE_LIMIT, f"{game} 번들 50KB 초과: {len(raw)} B"
        b = json.loads(raw.decode("utf-8"))
        for key in ("schema_version", "game_slug", "patch_version", "checksum", "etag",
                    "ttl_sec", "updated_at", "data"):
            assert key in b, f"{game}: 번들 키 누락 {key}"
        assert b["game_slug"] == game
        assert isinstance(b["data"], dict) and b["data"]
        assert isinstance(b["etag"], str) and b["etag"]
        assert isinstance(b["ttl_sec"], int) and b["ttl_sec"] > 0
    assert sizes and max(sizes.values()) < BUNDLE_LIMIT, sizes


def test_meta_deltas_schema_and_lol_baseline_state():
    assert DELTAS_PATH.is_file(), "data/generated/meta-deltas.json 없음"
    d = read_json(DELTAS_PATH)
    for key in ("schema_version", "generated_at", "generator", "sources", "rules",
                "hotfix_detected", "meta_shift_detected", "patch_changes", "changed_items",
                "banner", "baseline_status", "games"):
        assert key in d, f"meta-deltas 키 누락: {key}"
    assert d["generator"] == "scripts/compute_meta_deltas.py"
    assert set(d["games"]) >= {"tft", "lol"}
    # TFT 11덱 변동 · LoL 증바람 24챔피언(기준선 스냅샷 채택 시 same, 아니면 new — 둘 다 날조 0)
    assert len(d["games"]["lol"]["items"]) == 24
    bs = d["baseline_status"]
    assert "tft" in bs and "lol" in bs
    lol_bs = bs["lol"]
    for key in ("previous_available", "baseline_required", "previous_source", "snapshot_files", "reason"):
        assert key in lol_bs, f"baseline_status.lol 키 누락: {key}"
    # 기준선 스냅샷 파일은 실제 존재해야 한다
    for rel in lol_bs["snapshot_files"]:
        assert (ROOT / rel).is_file(), f"기준선 스냅샷 파일 없음: {rel}"
    if lol_bs["previous_available"]:
        assert lol_bs["previous_source"] in lol_bs["snapshot_files"]
        assert lol_bs["baseline_required"] is False
        counts = d["games"]["lol"]["trend_counts"]
        assert counts["new"] == 0 and sum(counts.values()) == 24, counts
        for it in d["games"]["lol"]["items"]:
            # 증바람 평균 등수는 실측 통계 없음 → 추측 수치 None 유지
            assert it["avg_place"] is None and it["delta_place"] is None
    else:
        assert lol_bs["baseline_required"] is True
        for it in d["games"]["lol"]["items"]:
            assert it["trend"] == "new" and it["baseline_required"] is True


def test_generators_check_mode_is_clean():
    d = run_script("scripts/compute_meta_deltas.py", "--check")
    assert d.returncode == 0, (d.stdout[-1500:] + d.stderr[-800:])
    o = run_script("scripts/build_overlay_bundle.py", "--check")
    assert o.returncode == 0, (o.stdout[-1500:] + o.stderr[-800:])
    assert "up to date" in o.stdout, o.stdout[-400:]


# --------------------------------------------------------------------------- 6. 7게이트 정합
def test_release_gate_defines_seven_gates():
    gate = (ROOT / "scripts" / "verify_full_release_gate.py").read_text(encoding="utf-8")
    m = re.search(r"GATE_ORDER = \((.*?)\)", gate, re.S)
    assert m, "GATE_ORDER 정의 없음"
    keys = re.findall(r'"([a-z_]+)"', m.group(1))
    assert keys == ["static_build", "link_audit", "seo_indexing", "migration_ready",
                    "overlay_bundle", "meta_deltas", "nextjs"], keys
    assert "--require-all" in gate and "--restore-dist" in gate
    for script in ("scripts/audit_core_hub_links.py", "scripts/check_seo_indexing.py",
                   "scripts/verify_nextjs_migration_ready.py", "scripts/build_overlay_bundle.py",
                   "scripts/compute_meta_deltas.py"):
        assert (ROOT / script).is_file(), f"게이트 스크립트 없음: {script}"


def test_runbook_150a_extension_columns_k1_m1_corrected():
    doc = (ROOT / "docs" / "150a-launch-runbook.md").read_text(encoding="utf-8")
    for stale in ("M1:O1", "M:O", "M2:O53", "A1:O53"):
        assert stale not in doc, f"150-A 런북에 낡은 확장 열 표기 잔재: {stale}"
    for term in ("K1:M1", "K:M", "K1", "K2:M53", "A1:M53", "missions!A1:M", "parseSheet"):
        assert term in doc, f"150-A 런북 K1:M1 정정 항목 누락: {term}"


def test_regression_three_suites_env_compat_markers():
    t113 = (ROOT / "tests" / "113a" / "test_113a_migration_map.py").read_text(encoding="utf-8")
    # 113a: 실측 마커 기반 환경 호환(90 localStorage · fetch 6 — LoL 솔로 3키·4건 포함)
    for token in ("expected_localstorage", "expected_fetch", "expected_i18n_strings",
                  "LOL_SOLO_LS_KEYS", "nexa:lol-favs", "nexa:lol-solo:v3",
                  "MIGRATION_ENV_FIELDS", "expected_merged_localstorage"):
        assert token in t113, f"tests/113a 환경 호환 마커 누락: {token}"
    t147 = (ROOT / "tests" / "147a" / "test_147a_ananta_and_api6.py").read_text(encoding="utf-8")
    assert "ananta_hub_i18n_present" in t147 and "ANANTA_HUB_I18N_KEYS" in t147
    t149 = (ROOT / "tests" / "149a_meta" / "test_149a_meta_deltas.py").read_text(encoding="utf-8")
    assert "def lol_baseline_state" in t149
    for token in ("lol_baseline_state",):
        assert token in t149
    # 149a_meta: data_checked 는 source 기준일/최신 기준일 두 값 모두 허용(patch·ddragon 버전 일치는 유지)
    assert '"2026-12-15", "2026-12-26"' in t149 or "{'2026-12-15', '2026-12-26'}" in t149 or \
           '{"2026-12-15", "2026-12-26"}' in t149
