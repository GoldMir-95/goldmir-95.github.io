"""160-A — 자동 메타 동기화 094-B 근본 수리 · 워크플로 게이트 보강 회귀 테스트.

    python3 -m pytest tests/160a/test_160a_tft_sync_094b.py -q

검증 범위
---------
1) `scripts/sync_tft_meta.py` 의 no-op 판별(`has_meaningful_meta_change`) — 타임스탬프·상대시각·직전 대비 요약·
   `audit.icon_urls` 는 무시하고, 실제 덱 지표·티어 등이 바뀔 때만 의미 있는 변경으로 본다.
2) `sync_tool_pages_updated` — `data/tool-pages.json` 의 TFT 도구(`hub == "tft"`) `updated` 를 확인일로 올린다.
   다른 허브 도구는 건드리지 않고, 기존 값이 더 최신이면 뒤로 되돌리지 않으며, 변경이 없으면 파일을 쓰지 않는다.
3) 미니 저장소 복사본에서 실제 CLI `--offline --write --update-hub` 실행:
   · 의미 있는 동기화 → TFT 도구 updated == meta_checked (094-B: updated < patch.checked 해소)
   · 두 번째 실행(내용 동일 · 날짜만 다름) → no-op → tool-pages.json 바이트 무변경
   · OP.GG 캐시 지표를 바꾼 실행 → 다시 meaningful → tool-pages updated 갱신
   · `--write` 만(--update-hub 없이) → tool-pages 무변경
4) `docs/159a-auto-sync-meta.workflow.yml` — YAML 파싱 · `build.py --clean` + `check_build.py` 게이트 편입 ·
   no-op gate `updated` 키 · add-paths `data/tool-pages.json` · `source` 직접 push/병합/배포 없음.
5) 저장소 현재 상태 불변식: TFT 도구 updated >= 허브 패치 확인일(patch.checked).
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
SYNC = ROOT / "scripts" / "sync_tft_meta.py"
WORKFLOW = ROOT / "docs" / "159a-auto-sync-meta.workflow.yml"
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
TFT_HUB = ROOT / "site" / "extra" / "tft" / "index.html"
TFT_META = ROOT / "data" / "tft" / "meta.json"

MINI_FILES = (
    "scripts/sync_tft_meta.py",
    "data/tft/meta.json",
    "data/tft/sources/ddragon_16.24.1.json",
    "data/tft/sources/opgg_comps_2026-12-26.json",
    "data/tft/sources/link_audit_2026-12-26.json",
    "data/patch-pipeline.json",
    "data/tool-pages.json",
    "site/extra/tft/index.html",
)


def load_sync():
    spec = importlib.util.spec_from_file_location("sync_tft_meta_160a", SYNC)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def tft_hub_data(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', text, re.S)
    assert m, "tft-data 블록 없음"
    return json.loads(m.group(1))


@pytest.fixture()
def mini_repo(tmp_path: Path) -> Path:
    """sync_tft_meta.py 실행에 필요한 최소 파일만 복사한 임시 저장소."""
    for rel in MINI_FILES:
        src = ROOT / rel
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return tmp_path


def run_sync(repo: Path, *args: str) -> tuple[int, dict | None, str]:
    proc = subprocess.run(
        [sys.executable, str(repo / "scripts" / "sync_tft_meta.py"), "--offline", "--json", *args],
        cwd=str(repo), capture_output=True, text=True, timeout=120,
    )
    payload = None
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                pass
    return proc.returncode, payload, proc.stdout + proc.stderr


# =========================================================================== #
# 1. no-op 판별 — 의미 있는 변경 vs 타임스탬프만 변경
# =========================================================================== #
class TestMeaningfulChange:
    def base_meta(self) -> dict:
        return {
            "schema_version": "1.0",
            "updated_at": "2026-12-26T15:08:02+09:00",
            "checked_at": "2026-12-26",
            "meta_checked": "2026-12-26",
            "meta_checked_before": "2026-12-25",
            "opgg": {"patch_label": "19.2b", "updated_text": "3분 전", "analyzed_boards": 4272632},
            "decks": [
                {"id": "ashe", "tier": "S", "guide_checked": "2026-12-26",
                 "stats": {"avg_place": 4.17, "games": 122381},
                 "stats_source": {"provider": "op.gg", "fetched_at": "2026-12-26T15:08:02+09:00"}},
            ],
            "sources": [{"url": "https://op.gg/ko/tft/meta-trends/comps", "checked_at": "2026-12-26"}],
            "audit": {"tier_rule": "avg_place < 4.30 → S", "icon_urls": {"checked_at": "2026-12-26", "total": 10}},
            "diff": {"stats_changes": [], "decks_changed": []},
        }

    def test_missing_previous_is_meaningful(self):
        mod = load_sync()
        assert mod.has_meaningful_meta_change(None, self.base_meta()) is True
        assert mod.has_meaningful_meta_change({}, self.base_meta()) is True

    def test_timestamp_only_changes_are_not_meaningful(self):
        mod = load_sync()
        before = self.base_meta()
        after = json.loads(json.dumps(before))
        after["updated_at"] = "2026-12-27T09:00:00+09:00"
        after["checked_at"] = "2026-12-27"
        after["meta_checked"] = "2026-12-27"
        after["meta_checked_before"] = "2026-12-26"
        after["opgg"]["updated_text"] = "방금"
        after["decks"][0]["guide_checked"] = "2026-12-27"
        after["decks"][0]["stats_source"]["fetched_at"] = "2026-12-27T09:00:00+09:00"
        after["sources"][0]["checked_at"] = "2026-12-27"
        after["audit"]["icon_urls"] = {"checked_at": "2026-12-27", "total": 12}   # 별도 스텝 산출물
        after["diff"] = {"stats_changes": [{"deck": "ashe", "field": "stats.avg"}], "decks_changed": ["ashe"]}
        assert mod.has_meaningful_meta_change(before, after) is False

    def test_stat_change_is_meaningful(self):
        mod = load_sync()
        before = self.base_meta()
        after = self.base_meta()
        after["decks"][0]["stats"]["avg_place"] = 4.21
        assert mod.has_meaningful_meta_change(before, after) is True

    def test_tier_and_sources_change_are_meaningful(self):
        mod = load_sync()
        before = self.base_meta()
        after = self.base_meta()
        after["decks"][0]["tier"] = "A"
        assert mod.has_meaningful_meta_change(before, after) is True
        after2 = self.base_meta()
        after2["sources"][0]["url"] = "https://example.com/other"
        assert mod.has_meaningful_meta_change(before, after2) is True


# =========================================================================== #
# 2. sync_tool_pages_updated — TFT 도구만 · 단조 증가 · no-op 무쓰기
# =========================================================================== #
class TestSyncToolPagesUpdated:
    def make_tool_pages(self, tmp_path: Path, tft_updated: str = "2026-12-26") -> Path:
        p = tmp_path / "tool-pages.json"
        payload = {
            "schema_version": 1,
            "updated_at": "2026-12-26",
            "tools": [
                {"id": "tft-item-combiner", "hub": "tft", "updated": tft_updated},
                {"id": "lol-aram-augment-tier", "hub": "lol", "updated": "2026-12-26"},
                {"id": "genshin-elemental-reactions", "hub": "genshin", "updated": "2026-12-23"},
            ],
        }
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return p

    def test_updates_only_tft_tools_and_manifest_date(self, tmp_path):
        mod = load_sync()
        path = self.make_tool_pages(tmp_path)
        notes = mod.sync_tool_pages_updated("2026-12-27", path)
        assert notes == ["tft-item-combiner: updated 2026-12-26 → 2026-12-27"]
        data = read_json(path)
        by = {t["id"]: t for t in data["tools"]}
        assert by["tft-item-combiner"]["updated"] == "2026-12-27"
        assert by["lol-aram-augment-tier"]["updated"] == "2026-12-26"
        assert by["genshin-elemental-reactions"]["updated"] == "2026-12-23"
        assert data["updated_at"] == "2026-12-27"

    def test_noop_does_not_write_file(self, tmp_path):
        mod = load_sync()
        path = self.make_tool_pages(tmp_path, tft_updated="2026-12-27")
        before = path.read_bytes()
        notes = mod.sync_tool_pages_updated("2026-12-27", path)
        assert notes == []
        assert path.read_bytes() == before

    def test_never_moves_updated_backwards(self, tmp_path):
        mod = load_sync()
        path = self.make_tool_pages(tmp_path, tft_updated="2026-12-28")
        before = path.read_bytes()
        notes = mod.sync_tool_pages_updated("2026-12-27", path)
        assert notes == []
        assert path.read_bytes() == before

    def test_missing_file_or_bad_date_is_safe(self, tmp_path):
        mod = load_sync()
        assert mod.sync_tool_pages_updated("2026-12-27", tmp_path / "nope.json") == []
        path = self.make_tool_pages(tmp_path)
        assert mod.sync_tool_pages_updated("not-a-date", path) == []

    def test_repo_tft_tool_updated_not_behind_hub_patch_checked(self):
        """현재 저장소 상태 불변식 (094-B): TFT 도구 updated >= 허브 패치 확인일."""
        tools = read_json(TOOL_PAGES)["tools"]
        tft = [t for t in tools if t.get("hub") == "tft"]
        assert tft, "data/tool-pages.json 에 hub=tft 도구가 없습니다"
        checked = str((tft_hub_data(TFT_HUB).get("patch") or {}).get("checked") or "")
        assert checked, "허브 patch.checked 없음"
        for t in tft:
            assert str(t["updated"]) >= checked, f"{t['id']} updated({t['updated']}) < patch.checked({checked})"


# =========================================================================== #
# 3. 실제 CLI — 미니 저장소 복사본에서 --offline --write --update-hub
# =========================================================================== #
class TestCliOfflineSync:
    """미니 저장소의 현재 확인일을 기준으로 날짜를 상대 계산한다 — 저장소가 자동 동기화로
    갱신된 뒤(meta_checked·tool-pages updated 가 새 날짜)에도 그대로 통과한다 (160-A)."""

    def next_day(self, repo: Path, offset: int = 1) -> str:
        from datetime import date, timedelta
        base = date.fromisoformat(read_json(repo / "data" / "tft" / "meta.json")["meta_checked"])
        return (base + timedelta(days=offset)).isoformat()

    def bump_first_comp_stat(self, repo: Path) -> Path:
        """첫 덱과 매칭된 OP.GG 조합의 평균 등수를 +0.10 — 실제 지표 변동을 만든다."""
        meta = read_json(repo / "data" / "tft" / "meta.json")
        comp_id = meta["decks"][0]["stats_source"]["comp_id"]
        cache_path = sorted((repo / "data" / "tft" / "sources").glob("opgg_comps_*.json"))[-1]
        cache = read_json(cache_path)
        comp = next(c for c in cache["comps"] if c["id"] == comp_id)
        comp["avg"] = round(float(comp["avg"]) + 0.10, 2)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        return cache_path

    def test_meaningful_sync_updates_tool_pages_and_clears_094b(self, mini_repo: Path):
        before_tp = read_json(mini_repo / "data" / "tool-pages.json")
        day = self.next_day(mini_repo, 1)
        self.bump_first_comp_stat(mini_repo)
        rc, out, log = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{day}T09:00:00+09:00")
        assert rc == 0, log
        assert out["ok"] is True
        assert out["meta_checked"] == day
        assert out["meaningful_change"] is True
        assert out["stats_changes"], out
        tft_updates = [u for u in out["tool_pages_updates"] if u.startswith("tft-item-combiner:")]
        assert tft_updates and tft_updates[0].endswith(f"→ {day}"), out["tool_pages_updates"]
        assert out["validation_errors"] == []

        tp = read_json(mini_repo / "data" / "tool-pages.json")
        by = {t["id"]: t for t in tp["tools"]}
        assert by["tft-item-combiner"]["updated"] == day
        assert tp["updated_at"] == day
        # 다른 허브 도구는 그대로
        for t in before_tp["tools"]:
            if t.get("hub") != "tft":
                assert by[t["id"]]["updated"] == t["updated"]
        # 메타·허브 확인일도 함께 올라간다
        meta = read_json(mini_repo / "data" / "tft" / "meta.json")
        assert meta["meta_checked"] == day
        assert tft_hub_data(mini_repo / "site" / "extra" / "tft" / "index.html")["patch"]["checked"] == day
        # 094-B 불변식: TFT 도구 updated == 패치 확인일
        assert by["tft-item-combiner"]["updated"] == meta["meta_checked"]

    def test_second_timestamp_only_run_is_noop_and_leaves_tool_pages_untouched(self, mini_repo: Path):
        # 1차 실행: 현재 코드 기준으로 메타를 한 번 정규화(현재 상태에 따라 의미 있는 변경일 수 있다)
        day0 = self.next_day(mini_repo, 1)
        rc, out, log = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{day0}T09:00:00+09:00")
        assert rc == 0, log
        tp_path = mini_repo / "data" / "tool-pages.json"
        snapshot = tp_path.read_bytes()
        tp_before = read_json(tp_path)
        cur_updated = next(t for t in tp_before["tools"] if t["id"] == "tft-item-combiner")["updated"]

        # 같은 내용 · 다음 날짜(확인일만 하루 넘어감) → no-op
        day1 = self.next_day(mini_repo, 2)
        rc2, out2, log2 = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{day1}T09:00:00+09:00")
        assert rc2 == 0, log2
        assert out2["meta_checked"] == day1
        assert out2["meaningful_change"] is False, out2
        assert out2["tool_pages_updates"] == []
        assert any("no-op" in n for n in out2["notes"])
        # 타임스탬프만 바뀐 no-op — data/tool-pages.json 은 바이트 그대로 (워크플로 no-op gate 가 함께 원복)
        assert tp_path.read_bytes() == snapshot
        assert next(t for t in read_json(tp_path)["tools"] if t["id"] == "tft-item-combiner")["updated"] == cur_updated

    def test_stat_change_after_noop_updates_tool_pages_again(self, mini_repo: Path):
        day0 = self.next_day(mini_repo, 1)
        rc, out, log = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{day0}T09:00:00+09:00")
        assert rc == 0, log
        # no-op 확인
        rc1, out1, log1 = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{self.next_day(mini_repo, 2)}T09:00:00+09:00")
        assert rc1 == 0 and out1["meaningful_change"] is False, log1

        self.bump_first_comp_stat(mini_repo)
        day2 = self.next_day(mini_repo, 3)
        rc2, out2, log2 = run_sync(mini_repo, "--write", "--update-hub", "--as-of", f"{day2}T12:00:00+09:00")
        assert rc2 == 0, log2
        assert out2["meaningful_change"] is True
        assert out2["stats_changes"], out2
        assert [u for u in out2["tool_pages_updates"] if u.startswith("tft-item-combiner:")][0].endswith(f"→ {day2}")
        tp = read_json(mini_repo / "data" / "tool-pages.json")
        assert tp["updated_at"] == day2
        assert next(t for t in tp["tools"] if t["id"] == "tft-item-combiner")["updated"] == day2

    def test_write_without_update_hub_leaves_tool_pages_untouched(self, mini_repo: Path):
        tp_path = mini_repo / "data" / "tool-pages.json"
        snapshot = tp_path.read_bytes()
        day = self.next_day(mini_repo, 1)
        self.bump_first_comp_stat(mini_repo)
        rc, out, log = run_sync(mini_repo, "--write", "--as-of", f"{day}T09:00:00+09:00")
        # 허브를 갱신하지 않으면 meta_checked 와 patch.checked 가 어긋나 검증 오류(rc=4) — tool-pages 는 무변경
        assert rc == 4, log
        assert tp_path.read_bytes() == snapshot
        if out is not None:
            assert out.get("tool_pages_updates") == []


# =========================================================================== #
# 4. 워크플로 초안 — build.py --clean + check_build.py 게이트 편입 · YAML
# =========================================================================== #
@pytest.fixture(scope="module")
def workflow_doc() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def workflow_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def workflow_steps(workflow_doc) -> list[dict]:
    return workflow_doc["jobs"]["sync"]["steps"]


class TestWorkflowDraft160a:
    @pytest.fixture()
    def doc(self, workflow_doc) -> dict:
        return workflow_doc

    @pytest.fixture()
    def text(self, workflow_text) -> str:
        return workflow_text

    @pytest.fixture()
    def steps(self, workflow_steps) -> list[dict]:
        return workflow_steps

    def find_step(self, steps, needle: str) -> int:
        for i, s in enumerate(steps):
            if needle in json.dumps(s, ensure_ascii=False):
                return i
        raise AssertionError(f"스텝에서 {needle!r} 를 찾지 못했습니다")

    def test_lives_in_docs_and_yaml_parses(self, doc, text):
        assert WORKFLOW.exists() and WORKFLOW.parent == ROOT / "docs"
        assert isinstance(doc, dict) and "jobs" in doc
        on = doc.get("on", doc.get(True))
        assert "schedule" in on and "workflow_dispatch" in on

    def test_build_and_check_build_gates_added_in_order(self, steps):
        i_gate = next(i for i, s in enumerate(steps) if s.get("id") == "gate")
        i_contracts = self.find_step(steps, "scripts/sync_tft_meta.py --check")
        i_build = self.find_step(steps, "scripts/build.py --clean")
        i_check = self.find_step(steps, "scripts/check_build.py")
        i_tests = self.find_step(steps, "-m pytest tests/159a")
        i_pr = next(i for i, s in enumerate(steps)
                    if str(s.get("uses", "")).startswith("peter-evans/create-pull-request@"))
        assert i_gate < i_contracts < i_build < i_check < i_tests < i_pr

    def test_new_gate_steps_only_run_when_changed(self, steps):
        for needle in ("scripts/build.py --clean", "scripts/check_build.py"):
            step = steps[self.find_step(steps, needle)]
            assert step.get("if") == "steps.gate.outputs.changed == 'true'", needle
        build_step = steps[self.find_step(steps, "scripts/build.py --clean")]
        assert "run" in build_step and "build.py" in build_step["run"]

    def test_noop_gate_scrubs_tool_pages_updated(self, steps, text):
        gate = next(s for s in steps if s.get("id") == "gate")
        script = gate["run"]
        assert '"updated"' in script
        assert '"updated_at"' in script and '"meta_checked"' in script
        m = re.search(r"<<'PY'\n(.*?)\n\s*PY\n", script, re.S)
        assert m, "gate 인라인 파이썬을 찾지 못했습니다"
        compile(m.group(1), "gate.py", "exec")
        assert "git checkout -- ." in script
        assert "git clean -fd -- data/tft/sources" in script

    def test_add_paths_include_tool_pages_and_no_dist(self, steps):
        pr = next(s for s in steps if str(s.get("uses", "")).startswith("peter-evans/create-pull-request@"))
        add_paths = [line.strip() for line in pr["with"]["add-paths"].splitlines() if line.strip()]
        assert "data/tool-pages.json" in add_paths
        assert "data/tft/meta.json" in add_paths
        assert not any("dist" in p for p in add_paths)
        assert pr["with"]["draft"] == "always-true"
        assert pr["with"]["base"] == "source"
        assert "tool-pages" in pr["with"]["body"]

    def test_no_source_push_merge_or_deploy_in_workflow(self, text, steps):
        for s in steps:
            run = s.get("run") or ""
            if not run:
                continue
            assert not re.search(r"git\s+push\b", run)
            assert not re.search(r"gh\s+pr\s+(merge|close)\b", run)
            assert not re.search(r"--force\b", run)
        assert not re.search(r"git\s+push\b", text)
        assert not re.search(r"gh\s+pr\s+merge\b", text)
        for s in steps:
            if s.get("uses"):
                assert "deploy" not in str(s["uses"]).lower()

    def test_tool_updated_sync_is_documented_in_workflow(self, text):
        assert "data/tool-pages.json" in text
        assert "094-B" in text
        assert "check_build.py" in text
