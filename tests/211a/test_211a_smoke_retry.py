#!/usr/bin/env python3
"""211-A: scripts/smoke_tierq_cutover.py HTTP 522 재시도(3초 대기 후 1회) 모의 단위 테스트.

Cloudflare Pages 첫 배포 직후 엣지 전파 지연으로 일시 HTTP 522(Origin Timeout)가
돌아오는 경우가 있었다(210-A 실측). 스모크 스크립트는 이제 522 에 한해 3초 대기 후
정확히 1회만 재시도하고, 다른 상태 코드·네트워크 오류는 재시도하지 않는다.

    python3 -m pytest tests/211a/test_211a_smoke_retry.py -v
"""
from __future__ import annotations

import importlib.util
import io
import pathlib
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
SMOKE_PATH = ROOT / "scripts" / "smoke_tierq_cutover.py"


def load_smoke():
    spec = importlib.util.spec_from_file_location("smoke_tierq_cutover_211a", SMOKE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class FakeResponse:
    def __init__(self, status: int, body: bytes = b"", headers: dict | None = None):
        self.status = status
        self._body = body
        self.headers = {k: v for k, v in (headers or {}).items()}

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def http_error(url: str, code: int, msg: str = "Origin Timeout") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, msg, {"content-type": "text/html"}, io.BytesIO(b""))


class Smoke522RetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.smoke = load_smoke()

    def test_defaults_are_3s_and_522_only(self):
        self.assertEqual(self.smoke.RETRY_DELAY_SECONDS, 3.0)
        self.assertEqual(set(self.smoke.RETRY_STATUSES), {522})

    def test_522_then_200_retries_once_after_3_seconds(self):
        calls = {"n": 0}

        def fake_urlopen(req, timeout=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise http_error(req.full_url, 522)
            return FakeResponse(200, b"<html>ok</html>", {"Content-Type": "text/html"})

        sleeps: list[float] = []
        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep", side_effect=lambda s: sleeps.append(s)):
            st, hdrs, text, err = self.smoke.request("https://tierq.pages.dev/")
        self.assertEqual(st, 200)
        self.assertEqual(text, "<html>ok</html>")
        self.assertIsNone(err)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(sleeps, [3.0])

    def test_522_twice_returns_522_no_second_retry(self):
        calls = {"n": 0}

        def fake_urlopen(req, timeout=None):
            calls["n"] += 1
            raise http_error(req.full_url, 522)

        sleeps: list[float] = []
        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep", side_effect=lambda s: sleeps.append(s)):
            st, _hdrs, _text, err = self.smoke.request("https://tierq.pages.dev/sitemap.xml")
        self.assertEqual(st, 522)
        self.assertIsNone(err)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(sleeps, [3.0])

    def test_200_is_not_retried_and_does_not_sleep(self):
        calls = {"n": 0}

        def fake_urlopen(req, timeout=None):
            calls["n"] += 1
            return FakeResponse(200, b"ok", {"content-type": "text/plain"})

        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep") as sleep_mock:
            st, _h, _t, _e = self.smoke.request("https://tierq.pages.dev/")
        self.assertEqual(st, 200)
        self.assertEqual(calls["n"], 1)
        sleep_mock.assert_not_called()

    def test_other_http_errors_are_not_retried(self):
        for code in (404, 500):
            calls = {"n": 0}

            def fake_urlopen(req, timeout=None, _code=code):
                calls["n"] += 1
                raise http_error(req.full_url, _code, "err")

            with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                    mock.patch.object(self.smoke.time, "sleep") as sleep_mock:
                st, _h, _t, _e = self.smoke.request("https://tierq.pages.dev/")
            self.assertEqual(st, code)
            self.assertEqual(calls["n"], 1)
            sleep_mock.assert_not_called()

    def test_network_error_is_not_retried(self):
        calls = {"n": 0}

        def fake_urlopen(req, timeout=None):
            calls["n"] += 1
            raise urllib.error.URLError("temporary failure")

        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep") as sleep_mock:
            st, _h, _t, err = self.smoke.request("https://tierq.pages.dev/")
        self.assertIsNone(st)
        self.assertIn("URLError", err or "")
        self.assertEqual(calls["n"], 1)
        sleep_mock.assert_not_called()

    def test_post_body_and_method_preserved_across_retry(self):
        seen: list[tuple[str, bytes | None, str | None]] = []

        def fake_urlopen(req, timeout=None):
            seen.append((req.get_method(), req.data, req.headers.get("Origin")))
            if len(seen) == 1:
                raise http_error(req.full_url, 522)
            return FakeResponse(202, b'{"ok":true,"stored":true}', {"Content-Type": "application/json"})

        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep"):
            st, _h, _t, _e = self.smoke.request(
                "https://tierq-api.vercel.app/api/events/pageview", method="POST",
                headers={"Origin": "https://tierq.pages.dev", "Content-Type": "application/json"},
                body=b'{"is_test":true}')
        self.assertEqual(st, 202)
        self.assertEqual(seen, [("POST", b'{"is_test":true}', "https://tierq.pages.dev"),
                                ("POST", b'{"is_test":true}', "https://tierq.pages.dev")])

    def test_run_smoke_recovers_when_home_and_sitemap_hit_522_first(self):
        """210-A 실측 재현: 첫 실행에서 / 와 /sitemap.xml 이 522 → 3초 뒤 재시도 200 → 전체 PASS."""
        site = "https://tierq.pages.dev"
        api = "https://tierq-api.vercel.app"
        home_html = (
            "<html><head><title>TIERQ — 게임 정보</title>"
            f'<link rel="canonical" href="{site}/en/">'
            f'<meta name="nexa-search-api" content="{api}/api/search/unified">'
            f'<meta name="nexa-events-api" content="{api}">'
            "</head><body></body></html>"
        ).encode("utf-8")
        sitemap = (
            '<?xml version="1.0"?><urlset>'
            f"<url><loc>{site}/ko/</loc></url><url><loc>{site}/en/</loc></url>"
            "</urlset>"
        ).encode("utf-8")
        hits = {"home": 0, "sitemap": 0}
        sleeps: list[float] = []

        def fake_urlopen(req, timeout=None):
            url = req.full_url
            method = req.get_method()
            origin = req.headers.get("Origin")
            if url == f"{site}/":
                hits["home"] += 1
                if hits["home"] == 1:
                    raise http_error(url, 522)
                return FakeResponse(200, home_html, {"Content-Type": "text/html; charset=utf-8"})
            if url == f"{site}/sitemap.xml":
                hits["sitemap"] += 1
                if hits["sitemap"] == 1:
                    raise http_error(url, 522)
                return FakeResponse(200, sitemap, {"Content-Type": "application/xml"})
            if "/api/search/unified" in url and method == "GET":
                return FakeResponse(200, b'{"ok":true,"total":3,"count":3}',
                                    {"Content-Type": "application/json", "X-Search-Items": "3",
                                     "Access-Control-Allow-Origin": site})
            if "/api/search/unified" in url and method == "OPTIONS":
                if origin == site:
                    return FakeResponse(204, b"", {"Access-Control-Allow-Origin": site})
                return FakeResponse(403, b"")
            if "/api/events/pageview" in url and method == "OPTIONS":
                if origin == site:
                    return FakeResponse(204, b"", {"Access-Control-Allow-Origin": site})
                return FakeResponse(403, b"")
            raise AssertionError(f"unexpected request: {method} {url}")

        with mock.patch.object(self.smoke.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(self.smoke.time, "sleep", side_effect=lambda s: sleeps.append(s)):
            rep = self.smoke.run_smoke(site, api, "TIERQ")
        counts = rep.counts()
        self.assertEqual(counts.get("FAIL", 0), 0, [r for r in rep.rows if r["level"] == "FAIL"])
        self.assertEqual(hits, {"home": 2, "sitemap": 2})
        self.assertEqual(sleeps, [3.0, 3.0])
        self.assertEqual(counts.get("PASS"), len(rep.rows) - counts.get("SKIP", 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
