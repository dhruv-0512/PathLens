"""Stage 7 projection and rendered counts, without a server."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from dashboard import data, server, test_web


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = data.CATALOG["benchmark"][1]
        cls.doc = json.loads(data.read_report(data.ROOT, cls.path))
        cls.routes = server.snapshot(data.ROOT)
        cls.detail = json.loads(cls.routes["/api/experiments/benchmark"])

    def test_exports(self):
        for key in ("benchmark", "ml"):
            prefix = "/downloads/" + key
            detail = json.loads(self.routes["/api/experiments/" + key])
            export = json.loads(self.routes[prefix + ".json"])
            rows = list(csv.DictReader(io.StringIO(self.routes[prefix + ".csv"].decode())))
            self.assertEqual(export["records"], detail["records"])
            self.assertEqual(len(rows), len(detail["records"]))
            self.assertEqual({r["dataset"] for r in rows}, {detail["dataset"]})
            self.assertEqual({r["condition"] for r in rows}, set(detail["conditions"].split(", ")))
            self.assertNotIn("source_sha256", str(export))

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / self.path
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps(dict(self.doc, extra="private")))
            routes = server.snapshot(root)
            detail = json.loads(routes["/api/experiments/benchmark"])
            self.assertEqual((detail["status"], detail["records"]), ("invalid", []))
            self.assertNotIn("/downloads/benchmark.csv", routes)
            self.assertNotIn("private", str(detail))

    def test_render(self):
        run = test_web.WebTests.javascript(self)
        run('globalThis.panel=benchmarkPanel('+json.dumps(self.detail["records"])+''')
          function choose(label,value) {
            const s=panel.find("select",label)
            s.value=value
            s.change()
          }
          function cells(index) {
            return panel.children[3].children[index].find("tbody").children.map(
              tr=>tr.children.map(td=>td.textContent))
          }''')
        self.assertIn("random forest", run("panel.text"))
        missing = unmatched = False
        for budget, block in self.doc["results"].items():
            run(f'choose("Budget","{budget}")')
            for condition, group in block["conditions"].items():
                run(f'choose("Stress case","{condition}")')
                comparison = json.loads(run("JSON.stringify(cells(1))"))
                for model, modes in group["models"].items():
                    for policy, m in modes.items():
                        name = model + " · " + policy
                        run(f'choose("Model","{name}")')
                        row = next(r for r in comparison if r[0] == name)
                        self.assertEqual(list(map(int, row[1:4])),
                                         [m["eligible"], m["correct"], m["decisions"]])
                        unmatched |= row[-1] == "Unmatched coverage"
                        matrix = json.loads(run("JSON.stringify(cells(3))"))
                        self.assertEqual([list(map(int, r[1:])) for r in matrix],
                                         [list(r.values()) for r in m["confusion"].values()])
                        classes = json.loads(run("JSON.stringify(cells(4))"))
                        for r, cls in zip(classes, m["per_class"].values(), strict=True):
                            self.assertEqual(int(r[1]), cls["support"])
                            if cls["precision"] is None:
                                self.assertEqual(r[2], "Unreported")
                                missing = True
        self.assertTrue(missing and unmatched)
