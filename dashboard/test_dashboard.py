"""Offline integration checks for history, accessibility and export boundaries."""
import csv
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from dashboard import data, server, test_web


class DashboardTests(unittest.TestCase):
    def test_export_projection(self):
        with tempfile.TemporaryDirectory() as root:
            audit = Path(root) / data.CATALOG["stage_a"][1]
            audit.parent.mkdir(parents=True)
            audit.write_text(json.dumps(dict(received=2, sent=3, token="secret",
                diagnostic_queue_totals=dict(exposed=1, udp_lost=0))))
            routes = server.snapshot(root)
            payload = json.loads(routes["/downloads/stage_a.json"])
            self.assertEqual(payload["records"], json.loads(
                routes["/api/experiments/stage_a"])["records"])
            rows = list(csv.DictReader(io.StringIO(routes["/downloads/stage_a.csv"].decode())))
            self.assertEqual([float(r["value"]) for r in rows],
                             [r["value"] for r in payload["records"]])
            self.assertNotIn("/downloads/ml.csv", routes)
            for body in routes.values():
                self.assertNotIn(b"secret", body)
            audit.write_text('{"received":2,"sent":3}')
            self.assertFalse(any(k.startswith("/downloads/") for k in server.snapshot(root)))

    def test_formula_prefixes(self):
        for prefix in "=+-@":
            value = " \t" + prefix + "1"
            self.assertEqual(server.spreadsheet(value), "'" + value)
        self.assertEqual(server.spreadsheet(0), 0)

    def test_refresh_and_filter(self):
        run = test_web.WebTests.javascript(self)
        run('source.value="security"; source.change()')
        self.assertEqual(run("location.hash"), "#security")
        run('kindFilter.value="measured"; kindFilter.change()')
        self.assertNotIn("Security cases", run("matches.text"))
        url = run("location.hash")
        self.assertEqual(url, "#security/measured")
        refreshed = test_web.WebTests.javascript(self, url)
        self.assertEqual(refreshed("source.value"), "security")
        self.assertEqual(refreshed("kindFilter.value"), "measured")
        self.assertEqual(refreshed("tools.tags('a')"), "2")
        self.assertIn("Metric definitions", refreshed("tools.text"))
        self.assertIn("◆ synthetic", refreshed("report.text"))
        self.assertEqual(run("tableFor(fixtures.cells,false).find('div').tabIndex"), "0")
        self.assertIn("■ Configured", run("tableFor(fixtures.cells,false).text"))

    def test_styles_and_plot_contrast(self):
        css = (server.WEB / "style.css").read_text()
        for rule in ("max-width:760px", "overflow:auto", ":focus-visible",
                     "prefers-reduced-motion:reduce", "animation:none"):
            self.assertIn(rule, css)
        app = (server.WEB / "app.js").read_text()
        colors = re.findall(r'#[0-9a-f]{6}', app)
        self.assertTrue(colors)
        for color in set(colors) - {"#dce4ec"}:  # decorative grid
            channels = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
            linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels]
            luminance = sum(x*y for x, y in zip(linear, (.2126, .7152, .0722)))
            self.assertGreaterEqual(1.05/(luminance+.05), 3, color)
