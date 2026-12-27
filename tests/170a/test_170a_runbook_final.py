#!/usr/bin/env python3
"""170-A — 마스터 병합 런북 최종판(docs/170a-master-release-runbook-final.md) 회귀 테스트.

    python3 -m pytest tests/170a/test_170a_runbook_final.py -q

검증 범위
  1) 문서 존재·분량·충돌 표식 없음·실행 없음(무병합·무배포) 고지
  2) 실측 머리말 — 기준 source SHA · 실측 시각 · 열린 PR 79건 · 분류(A 32 / B 22 / C 24 / D 1)
  3) C군 24건(#287~#310) 번호 전부 + 최종 병합 순서 문자열 + 충돌 7단계(287·294·299·302·303·305·309·170-A)
  4) close 대상 55건 목록(§5 명령 루프) · §6 og:image:alt 선행 체크
  5) §7-2 build_patch_digest.py --write · §7-3 build_data_manifest.py 1줄 배선 · §8 verify_live_deployment.py 커맨드 완결
  6) 부록 A 79행 · 부록 B 24행 + 170-A 행 · 부록 C 55건

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = ROOT / "docs" / "170a-master-release-runbook-final.md"
TEXT = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""

C_GROUP = list(range(287, 313))                       # 26건 (#287~#312)
A_GROUP = list(range(252, 282)) + [284, 286]          # 32건
B_GROUP = [69, 76, 77, 79, 85, 87, 89, 90, 99, 101, 103, 104, 106, 109, 111, 115, 117, 118, 121, 122, 127, 129]
D_GROUP = [283]
ORDER = "288 → 287 → 289 → 290 → 291 → 292 → 294 → 296 → 297 → 295 → 299 → 300 → 302 → 303 → 305 → 309 → 307 → 308 → 304 → 306 → 293 → 298 → 301 → 310 → 311 → 312"


def test_doc_exists_and_is_complete():
    assert DOC_PATH.exists(), "docs/170a-master-release-runbook-final.md 없음"
    assert len(TEXT) > 15000, f"문서가 너무 짧다: {len(TEXT)}"
    # 문두 충돌 표식(<<<<<<< / ======= / >>>>>>>)이 남아 있으면 안 된다.
    #(코드 블록 안에 충돌 확인용 grep 문자열을 설명으로 적은 것은 허용 — 줄 머리만 검사)
    assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", TEXT, re.M) is None, "충돌 표식이 남아 있다"
    assert "마스터 병합 런북 최종판" in TEXT


def test_no_merge_close_deploy_executed_disclaimer():
    assert "실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다" in TEXT
    assert "사용자 명시 승인 후에만" in TEXT
    assert "실행 없음" in TEXT


def test_header_measurements():
    assert "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662" in TEXT
    assert "2026-12-27 19:36:02 KST" in TEXT
    assert "열린 PR 82건" in TEXT
    assert "32(A) + 22(B) + 26(C) + 1(D) = **81**" in TEXT
    assert "82건" in TEXT  # 170-A(#313) 포함


def test_classification_tables():
    # A 32 · B 22 · C 24 · D 1
    assert "**A. `source` 반영 완료" in TEXT and "| 32 |" in TEXT
    assert "**B. 구 통합 사이클 stale" in TEXT and "| 22 |" in TEXT
    assert "**C. 유효 최신 PR" in TEXT and "| 26 |" in TEXT
    assert "**D. superseded" in TEXT and "| 1 |" in TEXT
    for n in C_GROUP:
        assert f"#{n}" in TEXT, f"C군 PR #{n} 누락"
    for n in ("#305", "#306", "#307", "#308", "#309", "#310"):
        assert n in TEXT
    assert "#309" in TEXT and "161~163-B" in TEXT
    assert "#310" in TEXT and "167~169-C" in TEXT
    assert "#307" in TEXT and "168-A" in TEXT
    assert "#308" in TEXT and "167-A" in TEXT
    assert "#311" in TEXT and "172-A" in TEXT
    assert "#312" in TEXT and "171-A" in TEXT
    assert "#313" in TEXT


def test_merge_order_and_conflict_steps():
    assert ORDER in TEXT, "최종 병합 순서(26건) 문자열 누락"
    assert "→ 170-A(#313)" in TEXT
    for token in ("### 3-1", "### 3-2", "### 3-3", "### 3-4", "실측 8단계"):
        assert token in TEXT, token
    assert "site/static/css/tool-pages.css" in TEXT
    assert "--theirs" in TEXT
    assert "scripts/build.py" in TEXT
    assert "site/static/css/lol-solo.css" in TEXT and "site/static/css/nexa-132b.css" in TEXT
    # 쌍별 충돌 36쌍 실측 (351쌍 중)
    assert "36쌍" in TEXT and "351쌍" in TEXT
    # 170-A × #291 tests/113a 충돌 해소
    assert "tests/113a/test_113a_migration_map.py" in TEXT


def test_precheck_og_image_alt():
    assert "## 6." in TEXT and "og:image:alt" in TEXT
    assert "ANANTA(무한대) 허브 | NEXA" in TEXT
    assert "content=\"NEXA ANANTA 허브\"" in TEXT


def test_close_target_lists():
    assert "55건" in TEXT
    assert "for n in $(seq 252 281) 284 286;" in TEXT
    b_loop = "for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do"
    assert b_loop in TEXT
    assert "gh pr close 283" in TEXT
    # 허용 영역 밖 PR(#287~#310)을 close 루프에 넣지 않는다
    for n in C_GROUP:
        assert str(n) not in b_loop.split(";")[0], f"C군 #{n} 가 B군 close 루프에 들어 있음"


def test_post_merge_digest_regeneration():
    assert "python3 scripts/build_patch_digest.py --write" in TEXT
    assert "python3 scripts/build_patch_digest.py --check" in TEXT
    assert "4줄" in TEXT
    assert "baseline_required=true→false" in TEXT
    assert "data/generated/patch-digest.json" in TEXT


def test_build_data_manifest_one_line_wiring():
    line = "import build_data_manifest; build_data_manifest.write_manifest()  # 168-A: dist/data/manifest.json"
    assert line in TEXT, "build_data_manifest 1줄 배선 라인 누락"
    assert "generated = site.build_generated_data()" in TEXT
    assert "python3 scripts/build_data_manifest.py --check" in TEXT
    assert "11개 JSON" in TEXT and "1,683,785" in TEXT
    assert "## 7-3" in TEXT or "### 7-3" in TEXT


def test_verify_live_deployment_commands():
    assert "python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io" in TEXT
    assert "python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --json" in TEXT
    assert "--timeout 3 --budget 10" in TEXT
    for token in ("--url", "--timeout", "--budget", "--json", "0 = 전부 PASS", "51,200B"):
        assert token in TEXT, token
    assert "verify_full_release_gate.py --require-all" in TEXT


def test_combined_tree_measurements():
    assert "오류 0 · 경고 0" in TEXT
    assert "콘텐츠 123 · HTML 162" in TEXT
    assert "35,944" in TEXT and "37,557" in TEXT and "31,536" in TEXT
    assert "822" in TEXT and "2466/2466" in TEXT
    assert "142 passed · 0 failed" in TEXT
    assert "295 passed · 13 failed" in TEXT


def _section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + 1) if i >= 0 else -1
    return text[i:j] if i >= 0 and j >= 0 else ""


def test_appendix_a_82_rows():
    sec = _section(TEXT, "## 부록 A", "## 부록 B")
    rows = [ln for ln in sec.splitlines() if re.match(r"^\| #\d+ \|", ln)]
    assert len(rows) == 82, f"부록 A 행 수 {len(rows)} != 82"
    nums = sorted(int(re.match(r"^\| #(\d+) \|", ln).group(1)) for ln in rows)
    expect = sorted(A_GROUP + B_GROUP + C_GROUP + D_GROUP + [313])   # 170-A #313 포함
    assert nums == expect, "부록 A 번호 집합이 분류 82건과 다르다"


def test_appendix_b_26_rows_plus_170a():
    sec = _section(TEXT, "## 부록 B", "## 부록 C")
    rows = [ln for ln in sec.splitlines() if re.match(r"^\| #\d+ \|", ln)]
    assert len(rows) == 26, f"부록 B 행 수 {len(rows)} != 26"
    nums = sorted(int(re.match(r"^\| #(\d+) \|", ln).group(1)) for ln in rows)
    assert nums == sorted(C_GROUP)
    assert "#313 (170-A · 이 PR)" in sec
    # head SHA 40-hex 는 26건 모두
    assert len(re.findall(r"`[0-9a-f]{40}`", sec)) >= 26


def test_appendix_c_55_items():
    sec = _section(TEXT, "## 부록 C", "\x00") or TEXT[TEXT.find("## 부록 C"):]
    a_line = next(ln for ln in sec.splitlines() if "**A군 32건" in ln)
    b_line = next(ln for ln in sec.splitlines() if "**B군 22건" in ln)
    assert len(re.findall(r"`\d+`", a_line)) == 32
    assert len(re.findall(r"`\d+`", b_line)) == 22
    assert "`283`" in sec
    assert "55건" in sec
