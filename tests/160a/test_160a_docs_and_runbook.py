"""160-A — 1일차 운영 킷 문서 · 릴리스 병합 런북 정적 검증.

    python3 -m pytest tests/160a/test_160a_docs_and_runbook.py -q

검증 범위
---------
1) `docs/160a-day1-ops-kit/` 3파일(README · analytics_day1.sql · day1_launch_verify.py) 존재와 필수 안내.
2) `docs/160a-release-merge-commands.md` — 실제 gh pr list 조회 스냅샷(61건 표) · 분류 합계 ·
   `d6fb7c82` 기준 병합 순서(#288 → #287 → #289 → #290 → #291 → #292 → 160-A → 160-B → 160-C) ·
   PR #287 `tool-pages.css` 충돌 해소 가이드 · 구형 PR close 명령 · "실행 금지(하지 않았다)" 고지.
3) `docs/160a-tft-sync-094b-and-day1-ops-kit.md` 작업 보고서 존재.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "docs" / "160a-day1-ops-kit"
RUNBOOK = ROOT / "docs" / "160a-release-merge-commands.md"
REPORT = ROOT / "docs" / "160a-tft-sync-094b-and-day1-ops-kit.md"

OPEN_PRS_AT_QUERY = 61


class TestDay1OpsKitDocs:
    def test_kit_files_exist(self):
        for name in ("README.md", "analytics_day1.sql", "day1_launch_verify.py"):
            assert (KIT / name).is_file(), name

    def test_readme_covers_operator_steps_and_honesty(self):
        text = (KIT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "Supabase SQL Editor", "analytics_day1.sql", "day1_launch_verify.py",
            "--url", "--timeout", "--json", "종료 코드",
            "1_daily_uv_pv", "2_referrer_channels", "3_top_guides", "4_zero_result_queries",
            "5_research_rate_cohort",
            "200", "15.0", "PENDING_DATA", "199 FAIL / 200 PASS", "14.9 FAIL / 15.0 PASS",
            "모바일 비중", "컬럼이 없다", "mobile_share_pct", "null",
            "goldmir100@gmail.com", "PII",
        ):
            assert needle in text, needle
        assert len(text) > 2500

    def test_readme_lists_exactly_the_kit_files(self):
        text = (KIT / "README.md").read_text(encoding="utf-8")
        files = sorted(p.name for p in KIT.iterdir() if p.is_file())
        assert "README.md" in files and "analytics_day1.sql" in files and "day1_launch_verify.py" in files
        for name in files:
            assert name in text, name


class TestReleaseMergeRunbook:
    @pytest.fixture()
    def text(self) -> str:
        assert RUNBOOK.is_file(), "docs/160a-release-merge-commands.md 가 없습니다"
        return RUNBOOK.read_text(encoding="utf-8")

    def test_basis_and_query_snapshot(self, text):
        assert "d6fb7c82" in text
        assert "gh pr list" in text
        assert f"열린 PR {OPEN_PRS_AT_QUERY}건" in text
        assert "실행하지 않았다" in text
        assert "승인" in text

    def test_appendix_lists_all_61_open_prs(self, text):
        rows = [line for line in text.splitlines() if re.match(r"^\| #\d+ \|", line)]
        nums = [int(re.match(r"^\| #(\d+) \|", line).group(1)) for line in rows]
        assert len(nums) == OPEN_PRS_AT_QUERY, f"부록 표 {len(nums)}행 (기대 {OPEN_PRS_AT_QUERY})"
        assert len(nums) == len(set(nums)), "부록 표 PR 번호 중복"
        for n in (288, 287, 289, 290, 291, 292, 283, 129, 252, 281, 284, 286, 69, 127):
            assert n in nums, n

    def test_category_counts_add_up(self, text):
        assert "| **A." in text and "| 32 |" in text
        assert "| **B." in text and "| 22 |" in text
        assert "| **C." in text and "| 6 |" in text
        assert "| **D." in text and "| 1 |" in text
        assert "32 + 22 + 6 + 1 = **61**" in text

    def test_merge_order_is_exact(self, text):
        heading = text.index("## 1. 최종 병합 순서")
        section = text[heading:text.index("## 2. 병합 전 사전 점검")]
        order = ["#288", "#287", "#289", "#290", "#291", "#292", "160-A", "160-B", "160-C"]
        # §1 표의 행 순서(순서 열 1..9)에 각 항목이 차례대로 등장해야 한다
        positions = []
        for token in order:
            m = re.search(rf"^\| \d+ \| (?:\*\*)?`?{re.escape(token)}", section, re.M)
            if token.startswith("#"):
                m = re.search(rf"^\| \d+ \| `{re.escape(token)}`", section, re.M)
            assert m, f"병합 순서 표에서 {token} 행을 찾지 못했습니다"
            positions.append(m.start())
        assert positions == sorted(positions), "병합 순서가 #288→#287→#289→#290→#291→#292→160-A→160-B→160-C 순이 아닙니다"

    def test_pr287_conflict_resolution_guide(self, text):
        for needle in (
            "site/static/css/tool-pages.css", "cherry-pick", "07fb5a41", "rebase --onto",
            ".tc { min-height: 380px; contain: layout style; }",
            "force-with-lease", "add/add", "1파일",
        ):
            assert needle in text, needle

    def test_merge_and_close_commands_present_but_not_executed(self, text):
        assert "gh pr merge" in text and "gh pr ready" in text
        assert "gh pr close" in text
        assert "seq 252 281" in text and "284 286" in text
        assert "69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129" in text
        assert "gh pr close 283" in text
        # 실제로 실행했다는 서술이 없어야 한다
        for executed in ("병합 완료했습니다", "close 를 실행했습니다", "배포를 완료했습니다"):
            assert executed not in text


class TestWorkReport:
    def test_report_exists_with_key_sections(self):
        assert REPORT.is_file(), "docs/160a-tft-sync-094b-and-day1-ops-kit.md 가 없습니다"
        text = REPORT.read_text(encoding="utf-8")
        for needle in ("094-B", "sync_tft_meta.py", "data/tool-pages.json", "no-op",
                       "build.py --clean", "check_build.py", "tests/149a_meta",
                       "analytics_day1.sql", "day1_launch_verify.py", "tests/160a",
                       "160-A", "d6fb7c82", "모바일 비중"):
            assert needle in text, needle
        assert len(text) > 4000
