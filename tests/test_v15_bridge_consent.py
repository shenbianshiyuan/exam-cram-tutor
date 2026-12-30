#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bridge consent & discoverability tests (v1.3.0):

1. Local tutorial built before bridge starts is marked shareOnly=False (not mislabelled as share copy).
2. Explicit --no-bridge share copy is marked shareOnly=True and carries no local startCmd/url/token.
3. Bridge.start_rewrite refuses unconfirmed or mismatched scope BEFORE resolving/spawning any agent,
   including through the real localhost HTTP /rewrite endpoint.
4. Template JS routes rewrite through a pre-POST scope confirmation modal and handles backend codes.
"""
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_tutorial as bt  # noqa: E402
import tutor_bridge as tb  # noqa: E402

EXAMPLE_SRC = ROOT / "examples" / "src"


def extract_bridge_cfg(html_text):
    m = re.search(r"window\.__ECT_BRIDGE__\s*=\s*(\{.*?\}|null);", html_text)
    if not m:
        raise AssertionError("window.__ECT_BRIDGE__ assignment not found")
    return json.loads(m.group(1))


class BridgeBuildConfigTests(unittest.TestCase):
    def test_plain_build_vs_share_copy_vs_online(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            shutil.copytree(EXAMPLE_SRC, src)
            local_html = Path(td) / "local.html"
            bt.build(src, local_html, write=True)
            cfg = extract_bridge_cfg(local_html.read_text(encoding="utf-8"))
            self.assertEqual(cfg.get("enabled"), False)
            self.assertEqual(cfg.get("shareOnly"), False)
            self.assertNotIn("token", cfg)
            self.assertNotIn("url", cfg)
            self.assertIn("tutor_bridge.py", cfg.get("startCmd", ""))
            self.assertIn(str(src.resolve()), cfg.get("startCmd", ""))

            share_html = Path(td) / "share.html"
            bt.build(src, share_html, write=True, no_bridge=True)
            raw_share = share_html.read_text(encoding="utf-8")
            scfg = extract_bridge_cfg(raw_share)
            self.assertEqual(scfg, {"enabled": False, "shareOnly": True})

            # Even stray .ect-bridge.json from a previous run must not leak into a --no-bridge copy.
            (src / ".ect-bridge.json").write_text(json.dumps({
                "url": "http://127.0.0.1:18888", "token": "secret-token", "startCmd": "secret-cmd"
            }), encoding="utf-8")
            bt.build(src, share_html, write=True, no_bridge=True)
            raw_share2 = share_html.read_text(encoding="utf-8")
            self.assertEqual(extract_bridge_cfg(raw_share2), {"enabled": False, "shareOnly": True})
            self.assertNotIn("secret-token", raw_share2)
            self.assertNotIn("secret-cmd", raw_share2)

            online_html = Path(td) / "online.html"
            bt.build(src, online_html, bridge_url="http://127.0.0.1:18888",
                     bridge_token="tok-online", write=True)
            ocfg = extract_bridge_cfg(online_html.read_text(encoding="utf-8"))
            self.assertTrue(ocfg.get("enabled"))
            self.assertEqual(ocfg["url"], "http://127.0.0.1:18888")
            self.assertEqual(ocfg["token"], "tok-online")


class BridgeScopeConfirmationGateTests(unittest.TestCase):
    def setUp(self):
        self.td_ctx = tempfile.TemporaryDirectory()
        self.td = Path(self.td_ctx.name)
        self.src = self.td / "src"
        shutil.copytree(EXAMPLE_SRC, self.src)
        self.out = self.td / "out.html"
        self.b = tb.Bridge(self.src, self.out, 0, "tok-consent", agent_cmd=None)
        self.kp = sorted(self.b.node_files.keys())[0]
        self.spawn_calls = []
        b_ref = self.b
        calls = self.spawn_calls

        def fake_run(job_id, groups_order, groups, clean_qs, argv, mode):
            calls.append((list(groups_order), list(clean_qs)))
            with b_ref.jobs_lock:
                b_ref.jobs[job_id] = {"state": "done"}

        self.b._run_rewrite = fake_run

    def tearDown(self):
        self.td_ctx.cleanup()

    def q(self):
        return [{"id": "q-consent-1", "kp": self.kp, "type": "没看懂", "text": "再讲细一点"}]

    def test_unconfirmed_rejected_before_agent_resolution(self):
        for payload in (
            {"questions": self.q()},
            {"questions": self.q(), "confirmed": False},
            {"questions": self.q(), "confirmed": "true"},
        ):
            with self.assertRaises(tb.BridgeOpError) as ctx:
                self.b.start_rewrite(payload)
            self.assertEqual(ctx.exception.code, "scope_confirm_required")
        self.assertEqual(self.b.jobs, {}, "unconfirmed requests must not create job entries")
        self.assertEqual(self.spawn_calls, [], "unconfirmed requests must not run rewrite worker")

    def test_stale_scope_ids_rejected_without_spawning(self):
        with self.assertRaises(tb.BridgeOpError) as ctx:
            self.b.start_rewrite({
                "questions": self.q(), "confirmed": True, "scopeIds": ["not-the-expected-kp"]
            })
        self.assertEqual(ctx.exception.code, "scope_changed")
        self.assertEqual(self.b.jobs, {})
        self.assertEqual(self.spawn_calls, [])

    def test_confirmed_request_with_matching_scope_runs(self):
        expected = [info.id for info, _g in self.b._scope_nodes(self.kp, 2)]
        orig_resolve = tb.resolve_agent_cmd
        tb.resolve_agent_cmd = lambda *a, **k: ([sys.executable, "fake"], "custom")
        try:
            info = self.b.start_rewrite({
                "questions": self.q(), "confirmed": True, "scopeIds": expected
            })
        finally:
            tb.resolve_agent_cmd = orig_resolve
        jid = info["job"]
        deadline = time.time() + 5
        while time.time() < deadline:
            with self.b.jobs_lock:
                st = self.b.jobs.get(jid, {}).get("state")
            if st != "running":
                break
            time.sleep(0.02)
        self.assertEqual(len(self.spawn_calls), 1)
        self.assertEqual(self.spawn_calls[0][0], [self.kp])

    def test_http_rewrite_endpoint_returns_400_for_unconfirmed(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), tb.make_handler(self.b))
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            url = "http://127.0.0.1:%d/rewrite" % httpd.server_address[1]
            body = json.dumps({"questions": self.q()}).encode("utf-8")
            req = urllib.request.Request(
                url, data=body, method="POST",
                headers={"Content-Type": "application/json", "X-Bridge-Token": self.b.token},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
            payload = json.loads(ctx.exception.read().decode("utf-8"))
            self.assertFalse(payload.get("ok"))
            self.assertEqual(payload.get("errorCode"), "scope_confirm_required")
            self.assertEqual(self.spawn_calls, [])
        finally:
            httpd.shutdown()
            httpd.server_close()


class TemplateBridgeUxTests(unittest.TestCase):
    def test_template_routes_all_rewrites_through_confirmation_modal(self):
        s = (ROOT / "assets" / "template.html").read_text(encoding="utf-8")
        for needle in (
            "function localBridgeNotEnabledModal(",
            "function confirmScopeThenRewrite(",
            "function runBridgeRewrite(scopeIds)",
            "confirmed: true, scopeIds: scopeIds",
            "BRIDGE.shareOnly",
            "scope_confirm_required",
            "scope_changed",
        ):
            self.assertIn(needle, s)
        self.assertNotIn("bridgePostJson('/rewrite', { questions: payloadQs })", s)

    def test_skill_md_asks_with_structured_tool_and_keeps_budget(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        body = skill.split("---", 2)[2]
        self.assertLess(len(body), 18000)
        self.assertIn("AskUserQuestion", skill)
        self.assertIn("确认改写范围", skill)


if __name__ == "__main__":
    unittest.main(verbosity=2)
