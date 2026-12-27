#!/usr/bin/env python3
"""168-A [P1] 정적 데이터 번들 매니페스트 생성기 — `scripts/build_data_manifest.py`.

    python3 -m pytest tests/168a/test_168a_build_data_manifest.py -q

검증 층
  1) 엔트리 — SHA-256 · 바이트 크기 · 최종 갱신일(내용 날짜 → git → mtime) · 스키마 버전
  2) 매니페스트 — count · total_bytes · 자기 자신(manifest.json) 제외 · 경로 정렬
  3) --check — 일치 0 · 변경 · 미등재 · 사라진 파일 · 손상/누락 매니페스트
  4) CLI — 종료 코드 0/1/2 · --out-dir/--manifest/--as-of/--json · build.py 1줄 배선 가이드(문서)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_data_manifest as bdm  # noqa: E402

SCRIPT = ROOT / "scripts" / "build_data_manifest.py"
DOC = ROOT / "docs" / "168a-api-ratelimit-cluster-manifest.md"


def write_json(path: pathlib.Path, payload: object) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


class ManifestBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="168a-manifest-"))
        self.data = self.tmp / "data"
        self.sample = write_json(self.data / "generated" / "sample.json", {
            "schema_version": "1.0",
            "generated_at": "2026-12-26T18:29:42+09:00",
            "items": [1, 2, 3],
        })
        self.other = write_json(self.data / "lol" / "nested" / "other.json", {
            "schemaVersion": 2,
            "updated_at": "2026-12-25",
        })
        self.nodate = write_json(self.data / "plain.json", {"hello": "world"})

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_manifest_entries(self):
        manifest = bdm.build_manifest(self.data, as_of="2026-12-27T18:00:00+09:00", use_git=False)
        self.assertEqual(manifest["kind"], "nexa-data-manifest")
        self.assertEqual(manifest["schema_version"], "1.0")
        self.assertEqual(manifest["generated_at"], "2026-12-27T18:00:00+09:00")
        self.assertEqual(manifest["algorithm"], "sha256")
        self.assertEqual(manifest["count"], 3)
        self.assertEqual([e["path"] for e in manifest["files"]],
                         ["generated/sample.json", "lol/nested/other.json", "plain.json"])
        by_path = {e["path"]: e for e in manifest["files"]}

        raw = self.sample.read_bytes()
        entry = by_path["generated/sample.json"]
        self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(entry["bytes"], len(raw))
        self.assertEqual(entry["updated"], "2026-12-26")
        self.assertEqual(entry["updated_source"], "content:generated_at")
        self.assertEqual(entry["schema_version"], "1.0")

        nested = by_path["lol/nested/other.json"]
        self.assertEqual(nested["updated"], "2026-12-25")
        self.assertEqual(nested["updated_source"], "content:updated_at")
        self.assertEqual(nested["schema_version"], "2")

        plain = by_path["plain.json"]
        self.assertEqual(plain["updated_source"], "mtime")
        self.assertIsNone(plain["schema_version"])
        mtime_date = dt.datetime.fromtimestamp(self.nodate.stat().st_mtime, tz=dt.timezone.utc).date().isoformat()
        self.assertEqual(plain["updated"], mtime_date)

        self.assertEqual(manifest["total_bytes"], sum(e["bytes"] for e in manifest["files"]))

    def test_write_manifest_excludes_itself(self):
        bdm.write_manifest(self.data, as_of="2026-12-27T18:00:00+09:00", use_git=False)
        manifest_file = self.data / "manifest.json"
        self.assertTrue(manifest_file.is_file())
        written = json.loads(manifest_file.read_text(encoding="utf-8"))
        self.assertEqual(written["count"], 3)
        self.assertNotIn("manifest.json", {e["path"] for e in written["files"]})
        # 다시 써도 자기 자신을 스캔하지 않는다
        again = bdm.build_manifest(self.data, use_git=False)
        self.assertEqual(again["count"], 3)
        self.assertNotIn("manifest.json", {e["path"] for e in again["files"]})

    def test_invalid_json_raises(self):
        (self.data / "broken.json").write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            bdm.build_manifest(self.data, use_git=False)

    def test_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            bdm.build_manifest(self.tmp / "nope", use_git=False)


class ManifestCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="168a-manifest-check-"))
        self.data = self.tmp / "data"
        write_json(self.data / "a.json", {"schema_version": "1.0", "generated_at": "2026-12-20"})
        write_json(self.data / "sub" / "b.json", {"schema_version": "2.0", "generated_at": "2026-12-21"})
        bdm.write_manifest(self.data, as_of="2026-12-27T18:00:00+09:00", use_git=False)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_check_ok(self):
        report = bdm.check_manifest(self.data)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["checked"], 2)
        self.assertEqual(report["count"], 2)

    def test_check_changed_file(self):
        write_json(self.data / "a.json", {"schema_version": "1.0", "generated_at": "2026-12-22"})
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertEqual([c["path"] for c in report["changed"]], ["a.json"])
        self.assertTrue(any("변경됨: a.json" in e for e in report["errors"]))

    def test_check_missing_entry_for_new_file(self):
        write_json(self.data / "new.json", {"x": 1})
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertEqual(report["missing"], ["new.json"])

    def test_check_extra_entry_for_deleted_file(self):
        (self.data / "sub" / "b.json").unlink()
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertEqual(report["extra"], ["sub/b.json"])

    def test_check_missing_or_corrupt_manifest(self):
        manifest_file = self.data / "manifest.json"
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        manifest_file.unlink()
        self.assertFalse(bdm.check_manifest(self.data)["ok"])
        manifest_file.write_text("{oops", encoding="utf-8")
        self.assertFalse(bdm.check_manifest(self.data)["ok"])
        # kind 불일치
        bad = dict(manifest, kind="other-kind")
        manifest_file.write_text(json.dumps(bad), encoding="utf-8")
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertTrue(any("kind" in e for e in report["errors"]))

    def test_check_count_and_total_bytes_mismatch(self):
        manifest_file = self.data / "manifest.json"
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        manifest["count"] = 99
        manifest["total_bytes"] = 1
        manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertTrue(any("count 불일치" in e for e in report["errors"]))
        self.assertTrue(any("total_bytes 불일치" in e for e in report["errors"]))

    def test_check_duplicate_path(self):
        manifest_file = self.data / "manifest.json"
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        manifest["files"].append(dict(manifest["files"][0]))
        manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
        report = bdm.check_manifest(self.data)
        self.assertFalse(report["ok"])
        self.assertTrue(any("중복" in e for e in report["errors"]))

    def test_custom_manifest_path(self):
        alt = self.tmp / "alt-manifest.json"
        bdm.write_manifest(self.data, manifest_path=alt, use_git=False)
        self.assertTrue(alt.is_file())
        self.assertTrue(bdm.check_manifest(self.data, manifest_path=alt)["ok"])


class ManifestCliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=ROOT)

    def test_cli_generate_and_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            write_json(data / "x.json", {"schema_version": "1.0", "generated_at": "2026-12-27"})
            gen = self._run("--out-dir", str(data), "--as-of", "2026-12-27T18:00:00+09:00")
            self.assertEqual(gen.returncode, 0, gen.stderr)
            self.assertTrue((data / "manifest.json").is_file())
            chk = self._run("--out-dir", str(data), "--check")
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
            self.assertIn("OK", chk.stdout)

            write_json(data / "x.json", {"schema_version": "1.0", "generated_at": "2026-12-28"})
            bad = self._run("--out-dir", str(data), "--check")
            self.assertEqual(bad.returncode, 1)
            self.assertIn("변경됨", bad.stdout)

            js = self._run("--out-dir", str(data), "--check", "--json")
            self.assertEqual(js.returncode, 1)
            payload = json.loads(js.stdout)
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["changed"][0]["path"], "x.json")

    def test_cli_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = self._run("--out-dir", str(pathlib.Path(tmp) / "nope"))
            self.assertEqual(missing.returncode, 2)
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            (data / "bad.json").write_text("[1,", encoding="utf-8")
            broken = self._run("--out-dir", str(data))
            self.assertEqual(broken.returncode, 2, broken.stdout + broken.stderr)

    def test_cli_no_git_and_manifest_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            write_json(data / "x.json", {"hello": 1})
            manifest = pathlib.Path(tmp) / "m" / "manifest.json"
            gen = self._run("--out-dir", str(data), "--manifest", str(manifest), "--no-git")
            self.assertEqual(gen.returncode, 0, gen.stderr)
            self.assertTrue(manifest.is_file())
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(payload["files"][0]["updated_source"], "mtime")
            chk = self._run("--out-dir", str(data), "--manifest", str(manifest), "--check")
            self.assertEqual(chk.returncode, 0, chk.stdout)


class ManifestDocTests(unittest.TestCase):
    def test_doc_has_build_py_one_line_wiring(self):
        self.assertTrue(DOC.is_file(), DOC)
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("import build_data_manifest; build_data_manifest.write_manifest()", text)
        self.assertIn("scripts/build.py", text)
        self.assertIn("build_data_manifest.py", text)
        self.assertIn("--check", text)
        self.assertIn("manifest.json", text)

    def test_build_py_not_modified_by_this_track(self):
        # 이 트랙은 build.py 를 수정하지 않는다 — 1줄 배선은 문서로만 안내한다(PR #302 충돌 방지).
        build_py = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
        self.assertNotIn("build_data_manifest", build_py)


if __name__ == "__main__":
    unittest.main()
