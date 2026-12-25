#!/usr/bin/env python3
"""118-A 회귀 테스트 — PR #185~#207 통합 점검 문서 · 결과 0건 TOP 20 별칭 초안.

    python3 -m pytest tests/118a/test_118a_integration_and_aliases.py -v

검증 범위
  1) data/drafts/118a-zero-result-aliases.json 스키마 — 버전·상태(draft)·languages(ko/en/zh-Hant)
  2) TOP 20 완전성 — 순위 1~20 · term_key 중복 0 · 게임 분포(8/6/6) · n 합(표본 54, 밖 4종 합 58)
  3) 별칭 항목 — id/허브 별칭 중복 금지 · 3언어(ko/en/zh-Hant) 필수 키 · action/status enum ·
     대상 허브 slug 실재성(data/apps.json apps 대조) · 앵커 실재성(apps.<hub>.tools[].href) ·
     10M1NTRNR 미검증 주의 표기 유지
  4) 가이드 초안 3편 — 슬러그·제목 3언어·허브 실재성·문서 앵커(id="guide-a/b/c") 실재성
  5) 문서 필수 섹션 — PR #185~#207 시퀀스 · #205/#206 CI 실패 요약 · TOP 20 별칭/가이드 초안 ·
     미수집/미검증 한계 · TOP 20 검색어 20개 문서 수록
  6) 초안은 빌드에 연결되지 않음 — data/drafts 경로가 build.py·check_build.py 에서 참조되지 않음
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRAFT_PATH = ROOT / "data" / "drafts" / "118a-zero-result-aliases.json"
DOC_PATH = ROOT / "docs" / "118a-pr185-207-integration-and-zero-result-drafts.md"
APPS_PATH = ROOT / "data" / "apps.json"

DRAFT = json.loads(DRAFT_PATH.read_text(encoding="utf-8"))
DOC = DOC_PATH.read_text(encoding="utf-8")
APPS = json.loads(APPS_PATH.read_text(encoding="utf-8")).get("apps", {})

LANGS = ("ko", "en", "zh-Hant")
ACTIONS = {"alias", "index_expansion", "new_data", "new_guide", "reserved_guide", "blocked_guide"}
STATUSES = {"proposed", "reserved", "blocked"}
GAME_SPLIT = {"LoL 증바람": 8, "포켓몬 챔피언스": 6, "명조": 6}
# data/apps.json 허브 별칭에 반영된 118-A 초안 항목 — #196(110-A) 병합분 2건 + 119-A 에서 실반영한 허브 별칭 3건
# (zr-02 명조 핫픽스 → wuwa, zr-15 롤 증바람 공략 → lol, zr-19 레귤레이션 M-D → pokemon)
MERGED_ALREADY_PRESENT = {
    "zr-01-augment-jeweled-gauntlet",
    "zr-03-codes-10m1ntrnr",
    "zr-02-wuwa-hotfix",
    "zr-15-lol-mayhem-guide-word",
    "zr-19-pokemon-regulation-md",
}


def squish(value: str) -> str:
    return re.sub(r"[\s\u00a0·,./|(){}'\"’\-_·・:;+]+", "", value).lower()


def test_draft_schema_and_meta():
    assert DRAFT.get("schema_version") == "1.0.0"
    assert DRAFT.get("kind") == "nexa-zero-result-alias-draft"
    assert DRAFT.get("status") == "draft"
    assert DRAFT.get("wired_into_build") is False
    assert DRAFT.get("languages") == list(LANGS)
    assert DRAFT.get("reference_date_kst") == "2026-12-25"
    assert isinstance(DRAFT.get("source_priority"), dict)
    assert "합성" in DRAFT["source_priority"].get("data_status", "") or "synthetic" in DRAFT["source_priority"].get("data_status", "")
    assert DRAFT.get("counts") == {"aliases": len(DRAFT["aliases"]), "guide_drafts": len(DRAFT["guide_drafts"])}
    assert DRAFT["source_priority"].get("total_events") == 58
    assert DRAFT["source_priority"].get("terms_total") == 24


def test_top20_complete_and_unique():
    top20 = DRAFT["top20"]
    assert [t["rank"] for t in top20] == list(range(1, 21))
    keys = [t["term_key"] for t in top20]
    assert len(set(keys)) == 20, "term_key 중복"
    assert len({t["term"] for t in top20}) == 20, "term 중복"
    for t in top20:
        assert t["hub"] in APPS, f"top20 hub 미실재: {t}"
        assert t["n"] == t["empty"] and t["n"] >= 2
        assert t["empty_rate"] == "100.00%"
        assert "미수집" in t.get("sample", "")
    split = {}
    for t in top20:
        split[t["game"]] = split.get(t["game"], 0) + 1
    assert split == GAME_SPLIT, split
    # 표본 58건 = TOP 20 합 54 + 밖 4종(n=1 × 4)
    assert sum(t["n"] for t in top20) == 54
    assert sum(t["n"] for t in top20) + 4 == DRAFT["source_priority"]["total_events"]


def test_alias_entries_cover_all_ranks_and_unique():
    aliases = DRAFT["aliases"]
    top20 = {t["rank"]: t for t in DRAFT["top20"]}
    ids = [a["id"] for a in aliases]
    assert len(ids) == len(set(ids)), "id 중복"
    assert sorted(a["rank"] for a in aliases) == list(range(1, 21)), "TOP 20 순위 커버리지"
    seen_tokens: dict[tuple[str, str], str] = {}
    for a in aliases:
        assert re.fullmatch(r"zr-\d{2}-[a-z0-9-]+", a["id"]), a["id"]
        t = top20[a["rank"]]
        assert a["term"] == t["term"] and a["term_key"] == t["term_key"]
        assert a["game"] == t["game"] and a["game_hub"] == t["hub"]
        assert a["hub"] in APPS, a["hub"]  # 대상 허브(예: 3위 10m1ntrnr → codes)
        assert a["action"] in ACTIONS, a["action"]
        assert a["status"] in STATUSES, a["status"]
        assert isinstance(a.get("note"), str) and a["note"].strip()
        # 3언어 필수 키 — ko/en/zh-Hant 모두 비어 있지 않은 문자열
        for lang in LANGS:
            assert isinstance(a["alias"].get(lang), str) and a["alias"][lang].strip(), (a["id"], lang)
            assert isinstance(a["alias_basis"].get(lang), str) and a["alias_basis"][lang].strip(), (a["id"], lang)
        assert isinstance(a.get("also_ko", []), list)
        for extra in a.get("also_ko", []):
            assert isinstance(extra, str) and extra.strip()
        # 같은 허브 안에서 별칭 토큰 중복 금지(공백·대소문자 무시)
        tokens = [a["alias"]["ko"]] + list(a.get("also_ko", []))
        for token in tokens:
            key = (a["hub"], squish(token))
            assert key not in seen_tokens, f"별칭 중복: {key} ({a['id']} vs {seen_tokens.get(key)})"
            seen_tokens[key] = a["id"]


def test_alias_targets_exist_in_apps_json():
    for a in DRAFT["aliases"]:
        hub = a["hub"]
        assert hub in APPS, f"허브 없음: {hub}"
        target = a["target"]
        assert target.get("url", "").startswith("/"), a["id"]
        anchor = target.get("anchor", "")
        hrefs = {t.get("href") for t in APPS[hub].get("tools", [])}
        if anchor:
            assert anchor.startswith("#"), a["id"]
            assert anchor in hrefs, f"{a['id']}: 앵커 {anchor} 가 apps.{hub}.tools 에 없음 {sorted(h for h in hrefs if h)}"
        assert isinstance(target.get("apply_to"), str) and target["apply_to"].strip()
        # 별칭 토큰이 이미 같은 허브 키에 있는 것은 권장하지 않음(중복 제안 방지)
        # 예외: PR #196(110-A 결합본) 병합으로 이미 색인된 2건 — 118-A는 source 단독 기준 초안이라 미존재였음
        existing = {squish(x) for x in (APPS[hub].get("aliases") or [])}
        if a["id"] in MERGED_ALREADY_PRESENT:
            assert squish(a["alias"]["ko"]) in existing, f"{a['id']}: #196 반영이라는데 허브 별칭에 없음"
        else:
            assert squish(a["alias"]["ko"]) not in existing, f"{a['id']}: 허브 별칭에 이미 존재"


def test_10m1ntrnr_keeps_unverified_label():
    entry = [a for a in DRAFT["aliases"] if a["term_key"] == "10m1ntrnr"]
    assert len(entry) == 1
    assert "미검증" in entry[0].get("caution", "")
    assert "공식 승격 금지" in entry[0]["caution"]
    assert any("미검증" in s for s in DRAFT["apply_policy"].get("do_not", []))


def test_status_policy_and_blocked_entries():
    by_rank = {a["rank"]: a for a in DRAFT["aliases"]}
    # 27.1(11)은 패치 노트 미공개 → reserved, 명조 에코(17)는 공식 수치 확인 전 → blocked
    assert by_rank[11]["status"] == "reserved" and by_rank[11]["action"] == "reserved_guide"
    assert by_rank[17]["status"] == "blocked" and by_rank[17]["action"] == "blocked_guide"
    assert by_rank[5]["action"] == "new_guide"
    assert by_rank[20]["action"] == "new_guide"
    assert "미검증" in DRAFT["apply_policy"]["do_not"][1]


def test_guide_drafts_three():
    guides = DRAFT["guide_drafts"]
    assert len(guides) == 3, len(guides)
    slugs = [g["slug"] for g in guides]
    assert len(set(slugs)) == 3
    for g in guides:
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", g["slug"]), g["slug"]
        assert g["hub"] in APPS, g["hub"]
        assert g["game"] in APPS
        assert g["status"] == "outline-draft"
        for lang in LANGS:
            assert isinstance(g["title"].get(lang), str) and g["title"][lang].strip(), (g["slug"], lang)
        assert g["covers_ranks"] and all(1 <= r <= 20 for r in g["covers_ranks"])
        assert g.get("primary_source")
        assert g.get("outline_ref", "").startswith("docs/118a-pr185-207-integration-and-zero-result-drafts.md#")
    assert sorted(r for g in guides for r in g["covers_ranks"]) == [5, 19, 20]


def test_guide_anchors_exist_in_doc():
    for anchor in ("guide-a", "guide-b", "guide-c"):
        assert f'<a id="{anchor}"></a>' in DOC, f"문서 앵커 누락: {anchor}"
    for g in DRAFT["guide_drafts"]:
        anchor = g["outline_ref"].split("#", 1)[1]
        assert f'<a id="{anchor}"></a>' in DOC


def test_doc_required_sections():
    # 섹션 제목
    for heading in (
        "## 2. 열린 PR #185~#207 현황",
        "## 3. 스택 구조",
        "## 4. 파일 교집합",
        "## 5. 안전한 `source` 병합 후보 시퀀스",
        "## 6. PR #205 · #206 CI 실패 요약",
        "## 7. 시맨틱 스냅샷 충돌",
        "## 8. 결과 0건 검색어 TOP 20",
        "## 9. 신규 가이드 초안 3편",
        "## 10. 미수집 · 미검증 한계",
        "## 11. 변경 파일과 검증",
    ):
        assert heading in DOC, f"문서 섹션 누락: {heading}"
    # PR #185~#207 23개 번호가 모두 문서에 등장
    for n in range(185, 208):
        assert f"#{n}" in DOC, f"문서에 #{n} 누락"
    # 병합 시퀀스 실측 근거
    assert "570c5389c623" in DOC
    assert "4a7389f62a09511ebd1393aa850c6cc98f063689" in DOC
    assert "대체" in DOC and "제외" in DOC
    # #205/#206 CI 실패 원인
    assert "search.empty_cta.codes" in DOC
    assert "i18n 키가 없습니다" in DOC
    assert "51741408078" in DOC and "51741510591" in DOC
    # 미수집/미검증 한계 명시
    assert "실제 라이브 0건 원문은 미수집" in DOC or "실제 라이브 0건 원문 미수집" in DOC
    assert "합성 표본" in DOC
    assert "10M1NTRNR" in DOC and "미검증" in DOC
    assert "proposed" in DOC


def test_doc_lists_all_top20_terms():
    for t in DRAFT["top20"]:
        assert t["term"] in DOC, f"문서에 TOP 20 검색어 누락: {t['term']}"


def test_doc_lists_merge_sequence_order():
    order = ["#185", "#187", "#196", "#198", "#199", "#200", "#202", "#204", "#207", "#201", "#203", "#205", "#206"]
    line = next((ln for ln in DOC.splitlines() if "① #185" in ln), "")
    assert line, "병합 순서 줄 누락"
    positions = [line.find(x) for x in order]
    assert all(p >= 0 for p in positions), (line, positions)
    assert positions == sorted(positions), "병합 순서가 §5 권장 순서와 다름"


def test_draft_not_wired_into_build():
    build_py = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    check_py = (ROOT / "scripts" / "check_build.py").read_text(encoding="utf-8")
    assert "data/drafts" not in build_py and "118a-zero-result-aliases" not in build_py
    assert "data/drafts" not in check_py and "118a-zero-result-aliases" not in check_py
    assert "drafts" not in build_py and "drafts" not in check_py
    # 초안 파일은 빌드가 읽는 data/*.json 최상위 목록(data/apps.json 등)에 섞이지 않은 하위 경로
    assert DRAFT_PATH.parent.name == "drafts"
    assert DRAFT_PATH.parent.parent.name == "data"
    for loaded in ("apps.json", "i18n.json", "tool-pages.json", "genres.json", "registry.json", "pages.json"):
        assert (ROOT / "data" / loaded).exists()
    # 이 초안은 참조되지 않으므로 dist/ 에 복사되지 않는다(빌드 산출물 아님)
    assert not (ROOT / "dist" / "drafts").exists()


def test_no_pii_in_draft():
    text = DRAFT_PATH.read_text(encoding="utf-8")
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text), "이메일 형태 PII"
    assert not re.search(r"01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}", text), "전화번호 형태 PII"
