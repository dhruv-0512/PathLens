"""Offline asset, build projection and frontend behavior checks."""
import ctypes as c
import json
import tempfile
import unittest
from pathlib import Path

from dashboard import data, server


class WebTests(unittest.TestCase):
    def test_entrypoint(self):
        mime, html = server.asset(server.WEB, "/")
        self.assertIn("text/html", mime)
        self.assertIn(b'type="module"', html)
        self.assertIn(b"Stage B", html)
        for path, kind in [("/app.js", "javascript"), ("/style.css", "css")]:
            self.assertIn(path.encode(), html)
            mime, body = server.asset(server.WEB, path)
            self.assertIn(kind, mime)
            self.assertNotIn(b"innerHTML", body)
            self.assertNotIn(b"https://", body)

    def test_builds(self):
        with tempfile.TemporaryDirectory() as root:
            csv = Path(root) / data.CATALOG["builds"][1]
            csv.parent.mkdir(parents=True)
            valid = "attempt,complete,cleaned,stable\n0,True,False,True\n1,False,False,True\n"

            def detail(text):
                csv.write_text(text)
                return json.loads(server.snapshot(root)["/api/experiments/builds"])

            rows = detail(valid)["records"]
            self.assertEqual([(r["numerator"], r["denominator"]) for r in rows],
                             [(1, 2), (0, 2), (2, 2)])
            for extra in ["1,True,True,True", "2,maybe,True,True", "3,True"]:
                self.assertEqual(detail(valid + extra)["status"], "invalid")

    def javascript(self, initial_hash=""):
        try:
            js = c.CDLL("libjavascriptcoregtk-4.1.so.0")
        except OSError:
            self.skipTest("JavaScriptCore GTK 4.1 unavailable")
        ptr = c.c_void_p
        js.jsc_context_new.restype = ptr
        ctx = js.jsc_context_new()
        js.g_object_unref.argtypes = [ptr]
        self.addCleanup(js.g_object_unref, ctx)
        js.jsc_context_evaluate.argtypes = [ptr, c.c_char_p, c.c_ssize_t]
        js.jsc_context_evaluate.restype = ptr
        js.jsc_value_to_string.argtypes = [ptr]
        js.jsc_value_to_string.restype = ptr
        js.g_free.argtypes = [ptr]

        def run(script):
            result = js.jsc_context_evaluate(ctx, script.encode(), -1)
            string = js.jsc_value_to_string(result)
            try:
                return c.string_at(string).decode()
            finally:
                js.g_free(string)
                js.g_object_unref(result)

        harness = Path(__file__).with_name("web_test.js").read_text()
        harness += "\nglobalThis.location = {hash:" + json.dumps(initial_hash) + "};"
        harness += "globalThis.history = {replaceState(a,b,url){location.hash=url}};"
        app = server.asset(server.WEB, "/app.js")[1].decode()
        self.assertEqual(run(harness + "\n" + app + "\n'loaded'"), "loaded")
        return run

    def test_interactions(self):
        run = self.javascript()
        self.assertEqual(run("verify(); 'running'"), "running")
        self.assertEqual(run("outcome"), "ok")

    def test_strategy_reports(self):
        """Compare rendered cells against the original score objects."""
        run = self.javascript()
        routes = server.snapshot(data.ROOT)
        for key in ("scores", "validation", "dev", "stress", "replay"):
            with self.subTest(source=key):
                detail = json.loads(routes["/api/experiments/" + key])
                if detail["status"] in ("missing", "unreadable"):
                    self.skipTest(f"{key} unavailable")
                self.assertEqual(detail["status"], "available")
                raw = json.loads(data.read_report(data.ROOT, data.CATALOG[key][1]))
                samples = []
                if key == "replay":
                    for policy in (*data.POLICIES, "recorded"):
                        for budget, results in raw[policy].items():
                            for method in data.METHODS:
                                samples.append([method, "group_hit", int(budget), policy,
                                                results[method]])
                else:
                    pilot = key == "scores"
                    for row in raw["metrics" if pilot else "localization"]:
                        policy = row["policy" if pilot else "schedule"]
                        for metric in (("correct", "abstain", "exact", "exact_abstain")
                                       if pilot else ("top1", "top3", "abstain")):
                            samples.append([row["method"], metric, row["budget"],
                                            policy, row[metric]])
                # Pass JSON as data only, including any unexpected report text.
                args = json.dumps(json.dumps([detail, samples]))
                self.assertEqual(run(f"checkComparison(...JSON.parse({args}))"), "ok")

    def test_offline_evidence(self):
        run = self.javascript()
        routes = server.snapshot(data.ROOT)
        for key in ("ml", "security", "controls"):
            with self.subTest(source=key):
                detail = json.loads(routes["/api/experiments/" + key])
                args = json.dumps(json.dumps(detail))
                self.assertEqual(run(f"checkEvidence(JSON.parse({args}))"), "ok")
