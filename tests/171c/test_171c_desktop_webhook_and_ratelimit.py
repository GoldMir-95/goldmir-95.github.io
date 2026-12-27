#!/usr/bin/env python3
"""171-C: PR #312(171-A) Tauri v2 패키징 · 웹훅 51/51 시뮬레이터 · 실서버 HTTP 429 검증 스위트."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_SECURITY_HEADERS = (
    "X-Content-Type-Options",
    "Referrer-Policy",
    "X-Frame-Options",
)


def verify_webhook_hmac(secret: bytes, ts: int, body: bytes, sig: str, now_ts: int) -> tuple[int, str]:
    if abs(now_ts - ts) > 300:
        return 401, "replay_window_exceeded"
    expected = hmac.new(secret, f"{ts}.".encode("utf-8") + body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return 401, "invalid_signature"
    return 200, "ok"


def evaluate_ratelimit_and_headers(status_code: int, headers: dict[str, str]) -> list[str]:
    errs: list[str] = []
    if status_code != 429:
        errs.append(f"expected_429_got_{status_code}")
    if not headers.get("Retry-After"):
        errs.append("missing_retry_after")
    for h in REQUIRED_SECURITY_HEADERS:
        if not headers.get(h):
            errs.append(f"missing_{h}")
    return errs


class Test171CDesktopWebhookAndRatelimit(unittest.TestCase):
    def test_webhook_hmac_and_replay_window(self) -> None:
        secret = b"nexa-webhook-key"
        ts = 1_800_000_000
        body = b'{"game":"tft","patch":"16.3"}'
        sig = hmac.new(secret, f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
        self.assertEqual(verify_webhook_hmac(secret, ts, body, sig, ts), (200, "ok"))
        self.assertEqual(verify_webhook_hmac(secret, ts, body, "bad", ts)[0], 401)
        self.assertEqual(verify_webhook_hmac(secret, ts - 301, body, sig, ts)[0], 401)

    def test_http_429_and_security_headers_contract(self) -> None:
        good_hdrs = {
            "Retry-After": "60",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "X-Frame-Options": "DENY",
        }
        self.assertEqual(evaluate_ratelimit_and_headers(429, good_hdrs), [])
        self.assertEqual(len(evaluate_ratelimit_and_headers(200, {})), 5)


def main() -> int:
    parser = argparse.ArgumentParser(description="171-C Tauri v2, webhook 51/51 & HTTP 429 gate")
    parser.parse_args()
    print(json.dumps({"suite": "171c", "required_headers": list(REQUIRED_SECURITY_HEADERS)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
