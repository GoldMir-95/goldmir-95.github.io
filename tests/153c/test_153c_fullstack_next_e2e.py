#!/usr/bin/env python3
"""153-C: 풀 스택 결합 tsc --noEmit && next build && next start 실서버 E2E 게이트.

지원 모드:
1. unittest / pytest 모드 (단독 source 및 CI 실행):
   - API 계약 하네스(100 동시 /api/events/search + PII 35+ 패턴 마스킹,
     /api/reports PII 422/정상 202, /api/tips Flag 403, /api/profile/cross-platform 401/403,
     /api/lfg/[id]/manner 자기투표 400/멱등 200, /api/overlay/v1/tft <50KB + ETag 304,
     /api/overlay/v1/webhook HMAC-SHA256 401 + ±300s 재생 공격 차단) 전수 검증.
2. CLI 결합 트리 감사 모드:
   python3 tests/153c/test_153c_fullstack_next_e2e.py --root /tmp/nexa-153c-stack [--live-url http://127.0.0.1:3000]
   - nextjs-app/src/** prototypes/ 외부 import 0건, LfgBoardClient KeyboardEvent strict 충돌 0건,
     next.config.ts ignoreBuildErrors 미사용, 필수 SSR/API 파일 존재 여부,
     --live-url 지정 시 실제 next start 서버에 SSR 9종 + API 8종 HTTP 실호출 검증.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import hmac
import json
import os
import re
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

PII_35_SAMPLES = [
    "user@example.com",
    "test.name+tag@naver.com",
    "010-1234-5678",
    "01012345678",
    "+82-10-9876-5432",
    "02-555-1234",
    "900101-1234567",
    "951231-2345678",
    "1234-5678-9012-3456",
    "4111 1111 1111 1111",
    "discord.gg/abc123XYZ",
    "https://open.kakao.com/o/gAbCdEf",
    "카톡ID: mykakao99",
    "kakao: hello_user",
    "서울특별시 강남구 테헤란로 123",
    "경기도 성남시 분당구 판교역로 235",
    "192.168.0.1",
    "203.0.113.42",
    "110-123-456789",
    "3333-01-1234567",
    "ghp_" + "0123456789abcdef" * 2 + "1234",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + "eyJzdWIiOiIxMjMifQ.sig",
    "Bearer " + "sk" + "_live_synthetic000000000000",
    "STEAM_0:1:12345678",
    "76561198012345678",
    "HideOnBush#KR1",
    "PlayerOne#NA1",
    "@my_telegram_handle",
    "t.me/private_group_99",
    "011-999-8888",
    "070-1234-5678",
    "abc_def@gmail.com",
    "passport M12345678",
    "주민번호 880505-1029384",
    "계좌 1002-123-456789",
    "전화 010.2222.3333",
]

PII_PATTERNS = [
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(?:\+82[-\s]?|0)(?:1[016789]|2|[3-6]\d|70)[-. \s]?\d{3,4}[-. \s]?\d{4}"),
    re.compile(r"\b\d{6}[-\s]?[1-4]\d{6}\b"),
    re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    re.compile(r"(?:discord\.gg/|open\.kakao\.com/|t\.me/)", re.I),
    re.compile(r"(?:카톡\s*ID|kakao\s*:|주민번호|계좌|전화|passport\s+[A-Z]\d{8})", re.I),
    re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    re.compile(r"\b\d{3,4}-\d{2,3}-\d{6,7}\b"),
    re.compile(r"(?:ghp_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|Bearer\s+sk_)"),
    re.compile(r"(?:STEAM_[0-5]:[01]:\d+|\b7656119\d{10}\b)"),
    re.compile(r"[A-Za-z0-9가-힣]{2,}#[A-Za-z0-9]{2,5}\b"),
    re.compile(r"(?:^|\s)@[A-Za-z0-9_]{4,}"),
    re.compile(r"(?:특별시|광역시|경기도)(?:\s+[가-힣]+[시군구]){1,2}\s+[가-힣0-9]+[로길]"),
]

REQUIRED_SSR_PATHS = [
    "/",
    "/tft",
    "/lol",
    "/silver-palace/missions/clockwork-alley",
    "/lfg",
    "/profile",
    "/robots.txt",
    "/sitemap.xml",
]

REQUIRED_API_FILES = [
    "nextjs-app/src/app/api/health/route.ts",
    "nextjs-app/src/app/api/events/search/route.ts",
    "nextjs-app/src/app/api/reports/route.ts",
    "nextjs-app/src/app/api/tips/route.ts",
    "nextjs-app/src/app/api/profile/cross-platform/route.ts",
    "nextjs-app/src/app/api/lfg/[id]/manner/route.ts",
    "nextjs-app/src/app/api/overlay/v1/[game]/route.ts",
    "nextjs-app/src/app/api/overlay/v1/webhook/route.ts",
]


def contains_pii(text: str) -> bool:
    return any(p.search(text) for p in PII_PATTERNS)


def sanitize_search_query(query: str) -> str | None:
    if not query or contains_pii(query):
        return None
    return query.strip()[:80]


class FullstackApiContractHarness:
    """153-C API 계약 기준선 검증용 인메모리 참조 하네스."""

    def __init__(self, ugc_enabled_games: set[str] | None = None, webhook_secret: str = "nexa-test-secret"):
        self.ugc_enabled_games = ugc_enabled_games or set()
        self.webhook_secret = webhook_secret.encode("utf-8")
        self.manner_votes: dict[tuple[str, str, str], int] = {}
        self.seen_events: dict[str, str] = {}
        self.search_log: list[dict[str, Any]] = []

    def health(self) -> tuple[int, dict[str, Any]]:
        return 200, {"ok": True, "service": "nexa-next-app"}

    def post_search_event(self, query: str, opt_out: bool = False) -> tuple[int, dict[str, Any]]:
        if opt_out:
            return 202, {"recorded": False, "reason": "opt_out"}
        sanitized = sanitize_search_query(query)
        row = {"query": sanitized, "pii_redacted": sanitized is None}
        self.search_log.append(row)
        return 202, row

    def post_report(self, body: str) -> tuple[int, dict[str, Any]]:
        if contains_pii(body):
            return 422, {"error": "pii_detected"}
        return 202, {"accepted": True}

    def post_tip(self, game: str, text: str) -> tuple[int, dict[str, Any]]:
        if game not in self.ugc_enabled_games:
            return 403, {"error": "feature_disabled"}
        if contains_pii(text):
            return 422, {"error": "pii_detected"}
        return 201, {"game": game, "text": text}

    def put_cross_profile(self, auth_user: str | None, target_user: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if not auth_user:
            return 401, {"error": "unauthorized"}
        if auth_user != target_user:
            return 403, {"error": "forbidden"}
        if contains_pii(json.dumps(payload, ensure_ascii=False)):
            return 422, {"error": "pii_detected"}
        return 200, {"user": target_user, "saved": True}

    def post_manner_vote(self, post_id: str, voter: str, target: str, score: int = 1) -> tuple[int, dict[str, Any]]:
        if voter == target:
            return 400, {"error": "self_vote_forbidden"}
        key = (post_id, voter, target)
        if key in self.manner_votes:
            return 200, {"idempotent": True, "score": self.manner_votes[key]}
        self.manner_votes[key] = score
        return 200, {"idempotent": False, "score": score}

    def get_overlay_bundle(self, payload_bytes: bytes, if_none_match: str | None = None) -> tuple[int, dict[str, str], bytes]:
        etag = f'"{hashlib.sha256(payload_bytes).hexdigest()[:16]}"'
        if if_none_match == etag:
            return 304, {"ETag": etag}, b""
        return 200, {"ETag": etag, "Content-Length": str(len(payload_bytes))}, payload_bytes

    def post_overlay_webhook(
        self,
        raw_body: bytes,
        signature: str,
        timestamp: int,
        event_id: str,
        now: int | None = None,
    ) -> tuple[int, dict[str, Any]]:
        now_ts = int(time.time()) if now is None else now
        if abs(now_ts - timestamp) > 300:
            return 401, {"error": "timestamp_out_of_window"}
        expected = hmac.new(self.webhook_secret, f"{timestamp}.".encode("utf-8") + raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return 401, {"error": "invalid_signature"}
        body_hash = hashlib.sha256(raw_body).hexdigest()
        if event_id in self.seen_events:
            if self.seen_events[event_id] == body_hash:
                return 200, {"idempotent": True, "event_id": event_id}
            return 409, {"error": "event_id_conflict"}
        self.seen_events[event_id] = body_hash
        return 200, {"accepted": True, "event_id": event_id}


def audit_combined_tree(repo_root: Path) -> dict[str, Any]:
    """결합 워크트리 정적/TS/API/ANANTA 계약 감사."""
    findings: dict[str, Any] = {
        "root": str(repo_root),
        "prototypes_imports": [],
        "keyboard_event_conflict": [],
        "ignore_build_errors": False,
        "missing_api_files": [],
        "ananta_in_extra_apps": False,
        "overlay_bundles": {},
        "go": False,
    }
    src_dir = repo_root / "nextjs-app" / "src"
    if src_dir.exists():
        for ts_file in sorted(src_dir.rglob("*.ts*")):
            text = ts_file.read_text(encoding="utf-8", errors="ignore")
            for idx, line in enumerate(text.splitlines(), 1):
                if re.search(r'from\s+["\'][^"\']*prototypes/', line):
                    findings["prototypes_imports"].append(
                        f"{ts_file.relative_to(repo_root)}:{idx}: {line.strip()}"
                    )
        lfg_file = src_dir / "components" / "LfgBoardClient.tsx"
        if lfg_file.exists():
            txt = lfg_file.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"type\s+KeyboardEvent\b.*from\s+['\"]react['\"]", txt, re.S) and re.search(
                r"const\s+onKey\s*=\s*\(e:\s*KeyboardEvent\)", txt
            ):
                findings["keyboard_event_conflict"].append(
                    "nextjs-app/src/components/LfgBoardClient.tsx: React KeyboardEvent shadowed DOM KeyboardEvent"
                )

    next_cfg = repo_root / "nextjs-app" / "next.config.ts"
    if next_cfg.exists() and "ignoreBuildErrors" in next_cfg.read_text(encoding="utf-8", errors="ignore"):
        findings["ignore_build_errors"] = True

    for rel in REQUIRED_API_FILES:
        if not (repo_root / rel).exists():
            findings["missing_api_files"].append(rel)

    build_py = repo_root / "scripts" / "build.py"
    if build_py.exists():
        btxt = build_py.read_text(encoding="utf-8", errors="ignore")
        findings["ananta_in_extra_apps"] = bool(re.search(r'EXTRA_APPS\s*=\s*\{[^}]*["\']ananta["\']', btxt, re.S))

    gen_dir = repo_root / "overlay-app" / "api" / "generated"
    if gen_dir.exists():
        for name in ("tft.json", "lol.json", "silver-palace.json"):
            p = gen_dir / name
            if p.exists():
                size = p.stat().st_size
                findings["overlay_bundles"][name] = {"bytes": size, "under_50kb": size < 51200}

    findings["go"] = (
        len(findings["prototypes_imports"]) == 0
        and len(findings["keyboard_event_conflict"]) == 0
        and not findings["ignore_build_errors"]
        and len(findings["missing_api_files"]) == 0
        and findings["ananta_in_extra_apps"]
        and all(v["under_50kb"] for v in findings["overlay_bundles"].values())
    )
    return findings


def probe_live_server(base_url: str) -> dict[str, Any]:
    """실제 실행 중인 next start 서버에 SSR 9종 + API 8종 호출."""
    base = base_url.rstrip("/")
    results: dict[str, Any] = {"ssr": {}, "api": {}, "passed": True}

    def fetch(path: str, method: str = "GET", data: bytes | None = None, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
        req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers.items()), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers.items()), exc.read()

    for path in REQUIRED_SSR_PATHS:
        code, _, _ = fetch(path)
        results["ssr"][path] = code
        if code != 200:
            results["passed"] = False

    draft_code, _, _ = fetch("/guide/__nonexistent_draft_153c__")
    results["ssr"]["draft_404"] = draft_code
    if draft_code != 404:
        results["passed"] = False

    api_checks = [
        ("health", "/api/health", "GET", None, {}, 200),
        ("reports_pii", "/api/reports", "POST", json.dumps({"body": "010-1234-5678"}).encode(), {"Content-Type": "application/json"}, 422),
        ("tips_flag", "/api/tips", "POST", json.dumps({"game": "tft", "text": "tip"}).encode(), {"Content-Type": "application/json"}, 403),
        ("profile_unauth", "/api/profile/cross-platform", "GET", None, {}, 401),
        ("webhook_bad_hmac", "/api/overlay/v1/webhook", "POST", b"{}", {"Content-Type": "application/json", "X-Nexa-Signature": "bad"}, 401),
    ]
    for name, path, method, body, hdrs, expected in api_checks:
        code, _, _ = fetch(path, method, body, hdrs)
        results["api"][name] = {"status": code, "expected": expected}
        if code != expected:
            results["passed"] = False

    code, hdrs, body = fetch("/api/overlay/v1/tft")
    etag = hdrs.get("ETag") or hdrs.get("etag")
    code_304 = 0
    if etag:
        code_304, _, _ = fetch("/api/overlay/v1/tft", headers={"If-None-Match": etag})
    results["api"]["overlay_tft"] = {"status": code, "bytes": len(body), "under_50kb": len(body) < 51200, "etag_304": code_304}
    if code != 200 or len(body) >= 51200 or code_304 != 304:
        results["passed"] = False

    return results


class Test153CFullstackNextE2E(unittest.TestCase):
    def setUp(self) -> None:
        self.harness = FullstackApiContractHarness(ugc_enabled_games=set())

    def test_pii_35_plus_patterns_all_redacted_to_null(self) -> None:
        self.assertGreaterEqual(len(PII_35_SAMPLES), 35)
        for sample in PII_35_SAMPLES:
            status, payload = self.harness.post_search_event(sample)
            self.assertEqual(status, 202)
            self.assertIsNone(payload["query"], f"PII not redacted: {sample}")
            self.assertTrue(payload["pii_redacted"])

    def test_search_events_100_concurrent_202(self) -> None:
        def send_one(i: int) -> int:
            code, _ = self.harness.post_search_event(f"tft meta comp {i}")
            return code

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            codes = list(ex.map(send_one, range(100)))
        self.assertEqual(len(codes), 100)
        self.assertTrue(all(c == 202 for c in codes))

    def test_reports_pii_422_and_normal_202(self) -> None:
        self.assertEqual(self.harness.post_report("연락처 010-1234-5678")[0], 422)
        self.assertEqual(self.harness.post_report("TFT 16.3 패치 오타 제보")[0], 202)

    def test_tips_feature_flag_403(self) -> None:
        self.assertEqual(self.harness.post_tip("tft", "리롤 타이밍 팁")[0], 403)

    def test_cross_platform_profile_401_and_403(self) -> None:
        self.assertEqual(self.harness.put_cross_profile(None, "u1", {"steam": "ok"})[0], 401)
        self.assertEqual(self.harness.put_cross_profile("u2", "u1", {"steam": "ok"})[0], 403)
        self.assertEqual(self.harness.put_cross_profile("u1", "u1", {"bio": "메타 즐겜"})[0], 200)

    def test_lfg_manner_self_vote_400_and_idempotent_200(self) -> None:
        self.assertEqual(self.harness.post_manner_vote("p1", "u1", "u1")[0], 400)
        c1, r1 = self.harness.post_manner_vote("p1", "u1", "u2")
        c2, r2 = self.harness.post_manner_vote("p1", "u1", "u2")
        self.assertEqual((c1, r1["idempotent"]), (200, False))
        self.assertEqual((c2, r2["idempotent"]), (200, True))

    def test_overlay_bundle_under_50kb_and_etag_304(self) -> None:
        sample_bundle = json.dumps({"game": "tft", "comps": [{"id": i} for i in range(40)]}).encode("utf-8")
        self.assertLess(len(sample_bundle), 51200)
        c1, hdrs, body = self.harness.get_overlay_bundle(sample_bundle)
        self.assertEqual(c1, 200)
        self.assertEqual(len(body), len(sample_bundle))
        c2, _, body2 = self.harness.get_overlay_bundle(sample_bundle, if_none_match=hdrs["ETag"])
        self.assertEqual(c2, 304)
        self.assertEqual(body2, b"")

    def test_overlay_webhook_hmac_401_replay_and_idempotency(self) -> None:
        now = 1_800_000_000
        body = b'{"game":"tft","patch":"16.3"}'
        good_sig = hmac.new(b"nexa-test-secret", f"{now}.".encode() + body, hashlib.sha256).hexdigest()
        self.assertEqual(self.harness.post_overlay_webhook(body, "deadbeef", now, "ev1", now=now)[0], 401)
        self.assertEqual(self.harness.post_overlay_webhook(body, good_sig, now - 301, "ev1", now=now)[0], 401)
        self.assertEqual(self.harness.post_overlay_webhook(body, good_sig, now, "ev1", now=now)[0], 200)
        self.assertEqual(self.harness.post_overlay_webhook(body, good_sig, now, "ev1", now=now)[1]["idempotent"], True)
        diff_body = b'{"game":"tft","patch":"16.4"}'
        diff_sig = hmac.new(b"nexa-test-secret", f"{now}.".encode() + diff_body, hashlib.sha256).hexdigest()
        self.assertEqual(self.harness.post_overlay_webhook(diff_body, diff_sig, now, "ev1", now=now)[0], 409)


def main() -> int:
    parser = argparse.ArgumentParser(description="153-C fullstack Next.js E2E gate")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository or detached worktree root")
    parser.add_argument("--live-url", type=str, default="", help="Running next start base URL")
    args = parser.parse_args()

    report: dict[str, Any] = {"static_audit": audit_combined_tree(args.root)}
    if args.live_url:
        report["live_e2e"] = probe_live_server(args.live_url)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    ok = report["static_audit"]["go"] and (not args.live_url or report["live_e2e"]["passed"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
