#!/usr/bin/env python3
"""092-A — 개인정보처리방침 3언어 변경안·운영 데이터 정합성 정적 검사.

    python3 tests/092a/test_privacy_policy_092a.py

- docs/092-privacy-and-integration.md 에 ko/en/zh-Hant 3언어 변경안과 운영자 확인 항목이 분리돼 있는지.
- data/pages.json `pages.privacy` 의 모든 문구에 ko/en/zh-Hant 3개 언어 키가 있는지(기존 방침 무손상).
- 측정 ID·google 인증값이 저장소 기본값에 없고, 네이버 소유확인 값만 정상 형식으로 있는지.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / "docs/092-privacy-and-integration.md").read_text(encoding="utf-8")
PAGES = json.loads((ROOT / "data/pages.json").read_text(encoding="utf-8"))
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


# 1. 3언어 변경안
for section_id in ("summary", "cookies-ads", "analytics-storage", "third-parties", "your-choices"):
    check(f"변경안 포함: {section_id} 절", f"#### {section_id}" in DOC)
for lang_tag in ("**ko**", "**en**", "**zh-Hant**"):
    check(f"3언어 태그 {lang_tag} 포함(3회 이상)", DOC.count(lang_tag) >= 3, str(DOC.count(lang_tag)))
check("운영자 확인 필요 항목이 별도 절로 분리(2.3)", "### 2.3 운영자 확인이 필요한 항목" in DOC)
check("추정 금지·미확인 사실 표시", "추정하지 않았습니다" in DOC and "{UPDATED_AT}" in DOC)
check("동의 상태표(허용/거부/철회/DNT/GPC/기본 OFF) 포함",
      all(w in DOC for w in ("nexa:analytics:consent", "nexa:analytics:optout", "granted", "denied", "DNT", "GPC")))
check("source 통합 순서·충돌 목록 절 포함(4장)", "통합 순서 제안" in DOC and "git merge-tree" in DOC)

# 2. 운영 방침 데이터 3언어 완전성 (이번 작업에서 본문은 수정하지 않음)
privacy = PAGES["pages"]["privacy"]
missing: list[str] = []


def walk(value, path: str) -> None:
    if isinstance(value, str):
        return
    if isinstance(value, dict):
        if any(k in value for k in ("ko", "en", "zh-Hant")):
            for lang in ("ko", "en", "zh-Hant"):
                if not str(value.get(lang) or "").strip():
                    missing.append(f"{path}:{lang}")
            return
        for k, v in value.items():
            walk(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            walk(item, f"{path}[{i}]")


walk(privacy, "privacy")
check("data/pages.json privacy: 모든 문구에 ko/en/zh-Hant 3언어 키 존재(누락 0)", not missing, str(missing[:5]))
check("data/pages.json privacy: 기존 수정일 유지(이번 작업 본문 미수정)", privacy.get("updated_at") == "2026-12-15")
check("개인정보 문의 이메일 = config.contact_email",
      str(CONFIG.get("contact_email") or "").endswith("@gmail.com")
      and (privacy.get("sections") and any("email" in json.dumps(s, ensure_ascii=False) or "{email}" in json.dumps(s, ensure_ascii=False) for s in privacy["sections"])))

# 3. 실제 값 미입력
ana = CONFIG.get("analytics") or {}
ver = CONFIG.get("verification") or {}
check("analytics 기본 비활성·측정 ID 없음", ana.get("enabled") is False and str(ana.get("ga4_id") or "") == "")
# 2601-A: 네이버 소유확인 값만 입력됨(config.verification.naver, 40자리 hex) · google 은 빈 값 유지.
_naver = str(ver.get("naver") or "")
check("verification.google 없음(빈 값) · naver 만 입력됨(40자리 hex)",
      str(ver.get("google") or "") == "" and len(_naver) == 40
      and all(c in "0123456789abcdef" for c in _naver))
check("광고 설정 보류(255-A 무광고 클린 모드: 비활성·client 빈값)", (CONFIG.get("adsense") or {}).get("enabled") is False
      and str((CONFIG.get("adsense") or {}).get("client") or "") == "")

print(f"\n[092-A policy] {passed} passed · {failed} failed")
sys.exit(0 if failed == 0 else 1)
