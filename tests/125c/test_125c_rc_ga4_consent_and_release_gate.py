"""125-C: 릴리스 후보 GA4 동의 전 미전송 · 동의 후 1회 전송 · Opt-Out/DNT/호스트 가드 회귀 테스트."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"


def _extract_ga4_consent_script(html: str) -> str:
    for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", html, flags=re.S | re.I):
        body = m.group(1)
        if "nexa:analytics:consent" in body and "googletagmanager.com/gtag/js" in body:
            return body
    raise AssertionError("GA4 consent inline script not found in dist/ko/index.html")


def _run_ga4_scenario(
    script: str,
    *,
    hostname: str = "goldmir-95.github.io",
    initial_ls: dict[str, str] | None = None,
    dnt: str = "0",
    gpc: bool = False,
    click_action: str | None = None,  # "allow" | "deny" | "double_allow"
) -> dict:
    ctx = quickjs.Context()
    ls_json = json.dumps(initial_ls or {})
    harness = f"""
    var __store = {ls_json};
    var __scripts = [];
    var __buttons = [];
    function mkEl(tag) {{
      var el = {{
        tagName: String(tag || '').toUpperCase(),
        style: {{}},
        attrs: {{}},
        children: [],
        textContent: '',
        listeners: {{}},
        setAttribute: function(k, v) {{ this.attrs[k] = String(v); }},
        getAttribute: function(k) {{ return this.attrs[k] || null; }},
        appendChild: function(c) {{
          this.children.push(c);
          if (c && c.tagName === 'SCRIPT' && c.src) __scripts.push(c.src);
          if (c && c.tagName === 'BUTTON') __buttons.push(c);
          return c;
        }},
        remove: function() {{}},
        addEventListener: function(ev, fn) {{ this.listeners[ev] = fn; }}
      }};
      return el;
    }}
    var window = globalThis;
    var location = {{ protocol: 'https:', hostname: {json.dumps(hostname)}, origin: 'https://' + {json.dumps(hostname)}, pathname: '/ko/' }};
    var navigator = {{ doNotTrack: {json.dumps(dnt)}, globalPrivacyControl: {'true' if gpc else 'false'} }};
    var localStorage = {{
      getItem: function(k) {{ return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; }},
      setItem: function(k, v) {{ __store[k] = String(v); }},
      removeItem: function(k) {{ delete __store[k]; }}
    }};
    var __head = mkEl('head');
    var __body = mkEl('body');
    var __docEl = mkEl('html');
    __docEl.setAttribute('lang', 'ko');
    var document = {{
      readyState: 'complete',
      documentElement: __docEl,
      head: __head,
      body: __body,
      createElement: mkEl,
      getElementById: function() {{ return null; }},
      addEventListener: function() {{}}
    }};
    """
    ctx.eval(harness)
    ctx.eval(script)
    if click_action in ("allow", "double_allow"):
        ctx.eval("""
        var allowBtn = __buttons.find(function(b) { return b.textContent === '허용' || b.textContent === 'Allow'; });
        if (allowBtn && allowBtn.listeners.click) allowBtn.listeners.click();
        """)
        if click_action == "double_allow":
            ctx.eval("if (allowBtn && allowBtn.listeners.click) allowBtn.listeners.click();")
    elif click_action == "deny":
        ctx.eval("""
        var denyBtn = __buttons.find(function(b) { return b.textContent === '거부' || b.textContent === 'Decline'; });
        if (denyBtn && denyBtn.listeners.click) denyBtn.listeners.click();
        """)

    out = ctx.eval("""
    JSON.stringify({
      scripts: __scripts,
      pvCount: (window.dataLayer || []).filter(function(a) { return a && a[0] === 'event' && a[1] === 'page_view'; }).length,
      configCount: (window.dataLayer || []).filter(function(a) { return a && a[0] === 'config'; }).length,
      consent: __store['nexa:analytics:consent'] || null,
      optout: __store['nexa:analytics:optout'] || null
    })
    """)
    return json.loads(out)


class Test125cGa4ConsentAndReleaseGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import build as build_mod
        snippet = build_mod.ga4_loader_snippet("G-NEXA125TEST", "goldmir-95.github.io")
        cls.ga4_script = _extract_ga4_consent_script(snippet)

    def test_ga4_zero_hits_before_consent(self) -> None:
        res = _run_ga4_scenario(self.ga4_script)
        self.assertEqual(res["scripts"], [])
        self.assertEqual(res["pvCount"], 0)
        self.assertEqual(res["configCount"], 0)

    def test_ga4_fires_exactly_once_after_consent_and_is_idempotent(self) -> None:
        res = _run_ga4_scenario(self.ga4_script, click_action="double_allow")
        self.assertEqual(len(res["scripts"]), 1)
        self.assertIn("googletagmanager.com/gtag/js", res["scripts"][0])
        self.assertEqual(res["pvCount"], 1)
        self.assertEqual(res["configCount"], 1)
        self.assertEqual(res["consent"], "granted")
        self.assertIsNone(res["optout"])

    def test_ga4_blocked_on_deny_optout_dnt_gpc_and_non_prod_host(self) -> None:
        for label, kw in (
            ("deny_click", {"click_action": "deny"}),
            ("stored_optout", {"initial_ls": {"nexa:analytics:consent": "granted", "nexa:analytics:optout": "1"}}),
            ("dnt", {"dnt": "1", "initial_ls": {"nexa:analytics:consent": "granted"}}),
            ("gpc", {"gpc": True, "initial_ls": {"nexa:analytics:consent": "granted"}}),
            ("localhost", {"hostname": "127.0.0.1", "initial_ls": {"nexa:analytics:consent": "granted"}}),
        ):
            with self.subTest(case=label):
                res = _run_ga4_scenario(self.ga4_script, **kw)
                self.assertEqual(res["scripts"], [])
                self.assertEqual(res["pvCount"], 0)


if __name__ == "__main__":
    unittest.main()
