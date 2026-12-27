#!/usr/bin/env python3
"""168-A [P0] 0건 검색어 자동 클러스터링 + missions 10열 draft TSV — `scripts/cluster_zero_queries.py`.

    python3 -m pytest tests/168a/test_168a_zero_query_clusters.py -q

검증 층
  1) 정규화·유사도 — normalize/squish/initials/levenshtein/typo_limit (search.js · search.ts 와 같은 규칙)
  2) PII 60+ 패턴 — 기본 8 + 확장 = 60개 이상 · 안전한 게임 검색어 과차단 0 · PII 변형 차단
  3) 클러스터링 — 띄어쓰기(`첫신호`↔`첫 신호`) · 초성(`ㅅㄱㅌ`↔`시계탑`) · 유사어(오타·접두·동의어)
  4) draft TSV — missions 10열 · status draft · slug 규칙 · 시트 왕복 검증기(validate_row) 통과
  5) CLI — JSON/CSV 입력 · --out-json/--out-tsv · --strict · 종료 코드
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import cluster_zero_queries as cq  # noqa: E402
import validate_missions_sheet as vms  # noqa: E402

SCRIPT = ROOT / "scripts" / "cluster_zero_queries.py"
FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "zero_queries_sample.json"
DOC = ROOT / "docs" / "168a-api-ratelimit-cluster-manifest.md"

SAFE_TERMS = [
    "실버 팰리스", "ㅅㅂㅍㄹㅅ", "원신 7.3", "2026-12-25", "lol 16.24", "op.gg",
    "명조 4.0 쿠폰", "TFT 19.2 메타", "증바람 ㅈㅂㄹ", "스타레일 워프 천장",
    "포켓몬 18타입 상성", "010", "버전 1.0.0", "ㅁㅈ", "실버팰리스",
    "아크 레이더스 보스", "원신", "첫 신호", "첫신호", "ㅅㄱㅌ", "시계탑",
    "op.gg 가이드", "실버팰리스 쿠폰", "명조 핫픽스",
]

PII_SAMPLES = [
    ("user@example.com", "email"),
    ("mailto:a@b.co", "email"),
    ("010-1234-5678", "phone"),
    ("02-123-4567", "phone"),
    ("+82 10-1234-5678", "phone"),
    ("(415) 555-2671", "phone"),
    ("900101-1234567", "rrn"),
    ("900101-5234567", "foreigner_id"),
    ("4111-1111-1111-1111", "card"),
    ("https://a.b", "url"),
    ("www.example.com", "url"),
    ("https://x.test/?token=abc123", "url_token"),
    ("discord.gg/abcdef", "url"),
    ("203.0.113.7", "ip"),
    ("2001:db8::1", "ip"),
    ("AA:BB:CC:DD:EE:FF", "mac"),
    ("sk-abcdefghijklmnopqrstuvwx", "api_key"),
    ("AIzaSyA1234567890123456789012345678901", "api_key"),
    ("ghp_ABCDEFGHIJKLMNOPQRSTUVWX1234567890", "api_key"),
    ("AKIAABCDEFGHIJKLMNOP", "api_key"),
    ("password=abcd1234", "password"),
    ("비밀번호 1234abcd", "password"),
    ("생일 1995-01-06", "birthdate"),
    ("생년월일 1995년 1월 6일", "birthdate"),
    ("학번 20231234", "id_number"),
    ("주민번호 900101-1234567", "id_number"),
    ("서울시 강남구 테헤란로 123", "address"),
    ("계좌 국민은행 123456-78-901234", "account"),
    ("12가 3456", "vehicle"),
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


class NormalizationTests(unittest.TestCase):
    def test_normalize_and_squish(self):
        self.assertEqual(cq.normalize("  첫  신호  "), "첫 신호")
        self.assertEqual(cq.squish("첫 신호"), "첫신호")
        self.assertEqual(cq.squish("첫신호"), "첫신호")
        self.assertEqual(cq.normalize("ＡＢＣ"), "abc")
        self.assertEqual(cq.squish("시계탑, 공략"), "시계탑공략")
        self.assertEqual(cq.squish("첫-신호"), "첫신호")

    def test_initials(self):
        self.assertEqual(cq.initials("시계탑"), "ㅅㄱㅌ")
        self.assertEqual(cq.initials("첫 신호"), "ㅊㅅㅎ")
        self.assertEqual(cq.initials("시계탑 공략"), "ㅅㄱㅌㄱㄹ")

    def test_levenshtein_and_typo_limit(self):
        self.assertEqual(cq.levenshtein("시게탑", "시계탑"), 1)
        self.assertEqual(cq.levenshtein("abc", "xyz"), 3)
        self.assertEqual(cq.levenshtein("abc", "abcdef", 2), 3)  # 조기 종료
        self.assertEqual(cq.typo_limit("가"), 0)
        self.assertEqual(cq.typo_limit("가나다"), 1)
        self.assertEqual(cq.typo_limit("가나다라마바"), 2)


class PiiPatternTests(unittest.TestCase):
    def test_pattern_count_is_60_plus_and_names_unique(self):
        self.assertGreaterEqual(cq.PII_PATTERN_COUNT, 60)
        self.assertEqual(len(cq.PII_PATTERN_NAMES), len(set(cq.PII_PATTERN_NAMES)))
        self.assertEqual(cq.PII_PATTERN_COUNT, len(cq.PII_PATTERN_NAMES))

    def test_detects_pii_variants(self):
        for sample, kind in PII_SAMPLES:
            kinds = cq.detect_pii(sample)
            self.assertIn(kind, kinds, f"{sample!r} → {kinds}")
            self.assertTrue(cq.pii_pattern_names(sample), sample)

    def test_safe_game_terms_are_not_blocked(self):
        for term in SAFE_TERMS:
            self.assertEqual(cq.pii_pattern_names(term), [], term)
            self.assertEqual(cq.detect_pii(term), [], term)

    def test_date_is_not_a_phone(self):
        self.assertEqual(cq.detect_pii("2026-12-25"), [])
        self.assertEqual(cq.detect_pii("원신 7.3"), [])

    def test_pii_check_runs_before_80_char_truncation(self):
        # 80자 밖에 이메일이 있어도 원문 전체에서 먼저 차단한다.
        term = "가" * 90 + " user@example.com"
        self.assertIn("email", cq.detect_pii(term))


class ClusteringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.fmt = cq.load_rows(FIXTURE)
        cls.clustered = cq.cluster_terms(cls.rows)
        cls.clusters = cls.clustered["clusters"]

    def _find(self, term: str) -> dict:
        for cluster in self.clusters:
            if cluster["term"] == term:
                return cluster
        self.fail(f"클러스터 없음: {term}")

    def test_fixture_loads(self):
        self.assertEqual(self.fmt, "json")
        self.assertEqual(len(self.rows), 24)
        self.assertEqual(self.clustered["pii"]["blocked_terms"], 3)
        self.assertEqual(self.clustered["rows_used"], 19)
        self.assertEqual(self.clustered["skipped"].get("missing_term"), 2)

    def test_choseong_spacing_fuzzy_merge_into_one_cluster(self):
        cluster = self._find("시계탑")
        variants = {v["term"]: v["merged_by"] for v in cluster["variants"]}
        self.assertEqual(variants["ㅅㄱㅌ"], "choseong")
        self.assertEqual(variants["시계 탑"], "spacing")
        self.assertEqual(variants["시게탑"], "fuzzy")
        self.assertEqual(cluster["total"], 9)
        self.assertEqual(cluster["variant_count"], 4)
        self.assertEqual(cluster["rank"], 1)
        self.assertEqual(cluster["hub"], "silver-palace")

    def test_first_signal_spacing_merge(self):
        cluster = self._find("첫 신호")
        self.assertEqual(cluster["total"], 7)
        self.assertEqual({v["term"] for v in cluster["variants"]}, {"첫 신호", "첫신호"})
        self.assertIn("spacing", cluster["merged_by"])

    def test_prefix_and_typo_fuzzy_merge(self):
        prefix = self._find("포켓몬챔피언")
        self.assertEqual(prefix["total"], 6)
        self.assertIn("fuzzy", prefix["merged_by"])
        typo = self._find("실버팰리스 쿠폰")
        self.assertEqual(typo["total"], 5)
        self.assertIn("실바팰리스 쿠폰", {v["term"] for v in typo["variants"]})

    def test_token_choseong_mixed_merge(self):
        cluster = self._find("ㅅㄱㅌ 공략")
        self.assertEqual(cluster["total"], 3)
        self.assertEqual({v["term"] for v in cluster["variants"]}, {"ㅅㄱㅌ 공략", "시계탑 공략"})
        self.assertIn("choseong", cluster["merged_by"])

    def test_unrelated_terms_stay_separate(self):
        self.assertEqual(self._find("원신")["total"], 6)
        self.assertEqual(self._find("원신 쿠폰")["total"], 3)
        self.assertEqual(self._find("원신")["variant_count"], 1)

    def test_ranking_sorted_by_total_desc(self):
        totals = [c["total"] for c in self.clusters]
        self.assertEqual(totals, sorted(totals, reverse=True))
        self.assertEqual([c["rank"] for c in self.clusters], list(range(1, len(self.clusters) + 1)))

    def test_pii_terms_blocked_and_never_echoed(self):
        dumped = json.dumps(self.clustered, ensure_ascii=False)
        for needle in ("user@example.com", "010-1234-5678", "1995-01-06"):
            self.assertNotIn(needle, dumped)
        self.assertGreater(self.clustered["pii"]["blocked_events"], 0)
        self.assertIn("email", self.clustered["pii"]["kinds"])

    def test_op_gg_is_not_treated_as_pii(self):
        cluster = self._find("op.gg")
        self.assertEqual(cluster["total"], 2)

    def test_synonyms_file_merges_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            syn = pathlib.Path(tmp) / "syn.json"
            syn.write_text(json.dumps({"groups": [["롤", "리그 오브 레전드"]]}, ensure_ascii=False), encoding="utf-8")
            groups = cq._load_synonyms(syn)
            rows = [
                {"term": "롤", "count": 3},
                {"term": "리그 오브 레전드", "count": 2},
            ]
            result = cq.cluster_terms(rows, synonyms=groups)
            self.assertEqual(len(result["clusters"]), 1)
            self.assertEqual(result["clusters"][0]["total"], 5)
            self.assertIn("synonym", result["clusters"][0]["merged_by"])

    def test_no_synonyms_keeps_them_separate(self):
        rows = [
            {"term": "롤", "count": 3},
            {"term": "리그 오브 레전드", "count": 2},
        ]
        self.assertEqual(len(cq.cluster_terms(rows)["clusters"]), 2)

    def test_sectioned_rows_and_aliases_fields(self):
        rows = [
            {"section": "4_zero_result_queries", "row_no": 1, "data": {"query_safe": "시계탑", "zero_results": 4}},
            {"section": "4_zero_result_queries", "row_no": 2, "data": {"keyword": "ㅅㄱㅌ", "empty_count": 1}},
        ]
        result = cq.cluster_terms(rows)
        self.assertEqual(len(result["clusters"]), 1)
        self.assertEqual(result["clusters"][0]["total"], 5)


class DraftAndTsvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = cq.load_rows(FIXTURE)
        cls.clustered = cq.cluster_terms(rows)
        cls.drafts = cq.build_drafts(
            cls.clustered["clusters"], as_of_date="2026-12-27", top=20,
        )
        cls.tsv = cq.render_tsv(cls.drafts)

    def test_draft_count_and_columns(self):
        self.assertEqual(len(self.drafts), 10)
        self.assertEqual(cq.COLUMNS, vms.SHEET_COLUMNS)
        for draft in self.drafts:
            self.assertEqual(set(draft.keys()), set(cq.COLUMNS))

    def test_status_always_draft_and_slug_rules(self):
        slugs = set()
        for draft in self.drafts:
            self.assertEqual(draft["status"], "draft")
            self.assertRegex(draft["slug"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertTrue(draft["slug"].startswith("zero-cluster-"))
            self.assertNotIn(draft["slug"], slugs)
            slugs.add(draft["slug"])

    def test_draft_fields_no_fake_facts(self):
        for draft in self.drafts:
            self.assertEqual(draft["game_version"], "미정")
            self.assertIsNone(draft["source_url"])
            self.assertEqual(draft["verified_at"], "2026-12-27")
            self.assertTrue(draft["title"].endswith(" 가이드"))
            self.assertTrue(draft["steps"])
            self.assertTrue(draft["next_action"])

    def test_aliases_include_merged_variants(self):
        top = self.drafts[0]
        self.assertEqual(top["title"], "시계탑 가이드")
        self.assertEqual(top["aliases"], ["ㅅㄱㅌ", "시게탑", "시계 탑"])

    def test_tsv_header_and_row_count(self):
        lines = self.tsv.splitlines()
        header = lines[0].split("\t")
        self.assertEqual(header, list(vms.SHEET_COLUMNS))
        parsed = list(csv.reader(io.StringIO(self.tsv), delimiter="\t", quotechar='"'))
        self.assertEqual(len(parsed), 1 + len(self.drafts))

    def test_tsv_roundtrip_validates_with_sheet_validator(self):
        parsed = list(csv.DictReader(io.StringIO(self.tsv), delimiter="\t", quotechar='"'))
        self.assertEqual(len(parsed), len(self.drafts))
        for idx, cells in enumerate(parsed):
            row = vms.from_sheet_row(cells)
            self.assertEqual(row["status"], "draft")
            problems = vms.validate_row(row, idx)
            self.assertEqual(problems, [], f"row {idx}: {problems}")
            # source_url 은 빈 셀 → from_sheet_row 가 키를 생략(선택 열)
            self.assertNotIn("source_url", row)
            self.assertIsInstance(vms.decode_list(cells["aliases"], "|"), list)
            self.assertGreaterEqual(len(vms.decode_list(cells["steps"], "\n")), 3)

    def test_tsv_cells_never_contain_pii(self):
        for sample in ("user@example.com", "010-1234-5678"):
            self.assertNotIn(sample, self.tsv)

    def test_guardrails_pass_and_detect_tamper(self):
        result = {"top": self.clustered["clusters"][:20], "drafts": [dict(d) for d in self.drafts]}
        self.assertEqual(cq.check_guardrails(result), [])
        bad = {"top": result["top"], "drafts": [dict(d) for d in self.drafts]}
        bad["drafts"][0]["status"] = "published"
        self.assertTrue(any("status" in p for p in cq.check_guardrails(bad)))
        bad2 = {"top": result["top"], "drafts": [dict(d) for d in self.drafts]}
        bad2["drafts"][0]["title"] = "메일 user@example.com"
        self.assertTrue(any("PII" in p for p in cq.check_guardrails(bad2)))

    def test_top_limit_and_existing_slugs(self):
        limited = cq.build_drafts(self.clustered["clusters"], as_of_date="2026-12-27", top=3)
        self.assertEqual(len(limited), 3)
        excluded = {self.drafts[0]["slug"]}
        without = cq.build_drafts(self.clustered["clusters"], as_of_date="2026-12-27", top=20,
                                  existing_slugs=excluded)
        self.assertEqual(len(without), len(self.drafts) - 1)
        self.assertNotIn(self.drafts[0]["slug"], {d["slug"] for d in without})

    def test_slug_is_deterministic(self):
        self.assertEqual(cq.make_slug("시계탑", "silver-palace"), cq.make_slug("시계탑", "silver-palace"))
        self.assertNotEqual(cq.make_slug("시계탑", "silver-palace"), cq.make_slug("첫신호", "silver-palace"))
        self.assertTrue(cq.make_slug("abc", None).startswith("zero-cluster-q-"))


class CliTests(unittest.TestCase):
    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=ROOT)

    def test_cli_writes_json_tsv_md_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_json = pathlib.Path(tmp) / "clusters.json"
            out_tsv = pathlib.Path(tmp) / "drafts.tsv"
            out_md = pathlib.Path(tmp) / "summary.md"
            proc = self._run("--input", str(FIXTURE), "--out-json", str(out_json),
                             "--out-tsv", str(out_tsv), "--out-md", str(out_md),
                             "--as-of", "2026-12-27T18:00:00+09:00", "--strict")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(report["kind"], "nexa-zero-query-clusters")
            self.assertEqual(report["schema_version"], "1.0.0")
            self.assertEqual(report["task"], "168-A")
            self.assertTrue(report["guardrails"]["ok"])
            self.assertEqual(report["guardrails"]["problems"], [])
            self.assertEqual(report["as_of_date"], "2026-12-27")
            self.assertEqual(len(report["top"]), 10)
            self.assertEqual(report["clusters"]["top_n"], 20)
            self.assertEqual(len(report["drafts"]), 10)
            self.assertTrue(out_tsv.read_text(encoding="utf-8").startswith("status\tslug\ttitle\t"))
            self.assertIn("시계탑", out_md.read_text(encoding="utf-8"))
            self.assertNotIn("user@example.com", out_json.read_text(encoding="utf-8"))

    def test_cli_top_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_json = pathlib.Path(tmp) / "c.json"
            proc = self._run("--input", str(FIXTURE), "--out-json", str(out_json),
                             "--top", "5", "--as-of", "2026-12-27T18:00:00+09:00", "--strict")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(report["top"]), 5)
            self.assertEqual(len(report["drafts"]), 5)

    def test_cli_missing_input_and_bad_top(self):
        self.assertEqual(self._run("--input", str(FIXTURE) + ".nope").returncode, 2)
        self.assertEqual(self._run("--input", str(FIXTURE), "--top", "0").returncode, 2)
        self.assertEqual(self._run("--input", str(FIXTURE), "--top", "21").returncode, 2)

    def test_cli_csv_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = pathlib.Path(tmp) / "zero.csv"
            csv_path.write_text(
                "section,row_no,data\n"
                "4_zero_result_queries,1,\"{\"\"query_safe\"\":\"\"시계탑\"\",\"\"zero_results\"\":5}\"\n"
                "4_zero_result_queries,2,\"{\"\"query_safe\"\":\"\"ㅅㄱㅌ\"\",\"\"zero_results\"\":2}\"\n",
                encoding="utf-8",
            )
            out_json = pathlib.Path(tmp) / "c.json"
            proc = self._run("--input", str(csv_path), "--format", "csv", "--out-json", str(out_json),
                             "--as-of", "2026-12-27T18:00:00+09:00", "--strict")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(report["top"]), 1)
            self.assertEqual(report["top"][0]["term"], "시계탑")
            self.assertEqual(report["top"][0]["total"], 7)

    def test_cli_existing_slugs(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows, _ = cq.load_rows(FIXTURE)
            clustered = cq.cluster_terms(rows)
            top_slug = cq.build_drafts(clustered["clusters"], as_of_date="2026-12-27", top=1)[0]["slug"]
            slugs = pathlib.Path(tmp) / "slugs.txt"
            slugs.write_text(top_slug + "\n", encoding="utf-8")
            out_json = pathlib.Path(tmp) / "c.json"
            proc = self._run("--input", str(FIXTURE), "--out-json", str(out_json),
                             "--existing-slugs", str(slugs), "--as-of", "2026-12-27T18:00:00+09:00")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertNotIn(top_slug, {d["slug"] for d in report["drafts"]})


class DocMentionsTests(unittest.TestCase):
    def test_doc_mentions_cluster_script_contract(self):
        self.assertTrue(DOC.is_file())
        text = read(DOC)
        for token in ("cluster_zero_queries.py", "ㅅㄱㅌ", "시계탑", "첫신호", "첫 신호",
                      "missions", "status\tslug\ttitle", "74", "--strict"):
            self.assertIn(token, text, token)


if __name__ == "__main__":
    unittest.main()
