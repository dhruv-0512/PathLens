"""Shell behavior against the shipped module and offline DOM harness."""
import json
import unittest

from dashboard import data, test_web


class ShellTests(unittest.TestCase):
    def test_sections(self):
        run = test_web.WebTests.javascript(self, "#cells")
        ids = json.loads(run("JSON.stringify(sections.flatMap(s=>s[1]))"))
        self.assertCountEqual(ids, [*data.CATALOG, "history"])
        self.assertEqual(run("pages.children.find(a=>a['aria-current']).text.trim()"), "Paths")
        self.assertEqual(run("source.options.map(o=>o.value).join()"), "cells")
        self.assertEqual(run("menu.click(); menu['aria-expanded']"), "true")
        self.assertEqual(run("pages.click(); menu['aria-expanded']"), "false")

    def test_history(self):
        run = test_web.WebTests.javascript(self, "#history/measured")
        self.assertEqual(run("picker.hidden && !historyPanel.hidden"), "true")
        self.assertNotIn("Security cases", run("matches.text"))
        self.assertEqual(run("matches.children[0].href"), "#stage_a/measured")
        self.assertEqual(run("kindFilter.value=''; kindFilter.change(); location.hash"), "#history")

    def test_theme_and_retry(self):
        run = test_web.WebTests.javascript(self)
        run("globalThis.localStorage={setItem(k,v){this[k]=v}}; theme.click()")
        self.assertEqual(run("localStorage['pathlens-theme']"), "dark")
        self.assertEqual(run("retry.hidden"), "true")
        run("offline=true; load('cells')")
        self.assertEqual(run("retry.hidden"), "false")
        run("offline=false; retry.click()")
        self.assertEqual(run("retry.hidden"), "true")


class OverviewTests(unittest.TestCase):
    def test_healthy_and_unaffected(self):
        from dashboard import server
        detail = json.loads(server.snapshot(data.ROOT)["/api/experiments/stage_a"])
        run = test_web.WebTests.javascript(self)
        run("fixtures.stage_a=" + json.dumps(detail) + "; load('stage_a')")
        self.assertIn("7,680 / 7,680 received", run("report.text"))
        self.assertIn("9,984 absent / 19,968", run("report.text"))
        self.assertIn("2,703 / 12,288 lost", run("report.text"))
        self.assertNotIn("records", run("statusLine.textContent"))
        run("fixtures.stage_a.records.find(r=>r.metric==='loss').denominator=0; load('stage_a')")
        self.assertNotIn("2,703", run("report.text"))
        run("fixtures.stage_a.status='partial'; load('stage_a')")
        self.assertNotIn("7,680", run("report.text"))

    def test_window_mismatch(self):
        audit = json.loads(data.read_report(data.ROOT, data.CATALOG["stage_a"][1]))
        audit["windows"] += 1
        with self.assertRaises(ValueError):
            data.diagnostic_context(data.ROOT, audit)

    def test_linked_cells(self):
        run = test_web.WebTests.javascript(self, "#cells")
        run("""fixtures.cells.records.push({...row,dimensions:{condition:'shared',nominal_percent:25}})
               load('cells')""")
        run("const brushTest=report.find('input','Brush loss cells'); brushTest.value='1'; brushTest.input()")
        self.assertIn("Both routes", run("report.text"))
        self.assertEqual(run("report.find('select','Configured loss (%)').value"), "25")
        self.assertEqual(run("report.find('button','Select shared 25%')['aria-pressed']"), "true")
        run("report.find('button','Select upper 10%').click()")
        self.assertEqual(run("brushTest.value"), "0")
        run("report.find('svg').find('line').click()")
        self.assertEqual(run("brushTest.value"), "1")
        run("fixtures.cells.records=[]; fixtures.cells.status='missing'; load('cells')")
        self.assertIn("Calibrated path unknown", run("report.text"))
        self.assertEqual(run("report.tags('svg')"), "0")

    def test_archived_table(self):
        from dashboard import server
        detail = json.loads(server.snapshot(data.ROOT)["/api/experiments/cells"])
        run = test_web.WebTests.javascript(self, "#cells")
        run("fixtures.cells=" + json.dumps(detail) + "; load('cells')")
        self.assertEqual(run("report.tags('circle')"), str(len(detail["records"])))
        for index, row in enumerate(detail["records"]):
            dims = row["dimensions"]
            label = f"Select {dims['condition']} {dims['nominal_percent']}%"
            run(f"report.find('button','{label}').click()")
            self.assertEqual(run("report.find('input','Brush loss cells').value"), str(index))
            self.assertIn(f"{row['low']:.2%} – {row['high']:.2%}", run("report.text"))


class ComparisonTests(unittest.TestCase):
    def snapshot(self, key):
        from dashboard import server
        return json.loads(server.snapshot(data.ROOT)["/api/experiments/" + key])

    def test_filters_reload_reset_and_population(self):
        detail = self.snapshot("dev")
        first = detail["records"][0]
        dims = first["dimensions"]
        run = test_web.WebTests.javascript(self)
        run("fixtures.dev=" + json.dumps(detail) + "; load('dev')")
        for label, value in [("Probe policy", dims["policy"]), ("Probe budget", dims["budget"])]:
            run(f"report.find('select','{label}').value='{value}'; report.find('select','{label}').change()")
        url = run("location.hash")
        self.assertTrue(url.endswith(f"/{dims['policy']}/{dims['budget']}"), url)
        run("load(selection().id)")
        self.assertEqual(run("location.hash"), url)
        self.assertEqual(run("report.find('tbody').children.length"), "1")
        self.assertIn("Estimators", run("report.find('caption').text"))
        self.assertIn("Abstention", run("report.find('tbody').text"))
        self.assertEqual(run("report.find('button').click(); location.hash"), "#dev")
        run("fixtures.dev.records.forEach(r=>r.population='packets')")
        self.assertIn("Unreported", run("comparison(fixtures.dev).text"))

    def test_heatmap(self):
        run = test_web.WebTests.javascript(self)
        run("const securityData=" + json.dumps(self.snapshot("security")) +
            "; const heatmap=offlineEvidence(securityData)")
        self.assertEqual(run("heatmap.tags('button')"), "18")
        cell = "find('button','Clean · Bulk vs probe')"
        self.assertEqual(run(f"heatmap.{cell}['data-level']"), "0")
        self.assertIn("0 / ", run(f"heatmap.{cell}.click(); heatmap.text"))
        run("securityData.records=securityData.records.filter(r=>r.metric!=='bulk_gap');"
            "const sparseHeat=offlineEvidence(securityData)")
        self.assertIn("Unreported", run(f"sparseHeat.{cell}.click(); sparseHeat.text"))


class PolishTests(unittest.TestCase):
    def test_keyboard_and_scale(self):
        run = test_web.WebTests.javascript(self, "#cells")
        self.assertEqual(run("menu.click(); pages.keydown({key:'Escape'}); "
                             "document.activeElement===menu && menu['aria-expanded']==='false'"), "true")
        self.assertEqual(run("menu.click(); pages.click(); document.activeElement===title"), "true")
        self.assertEqual(run("plot(null,false,.4)['aria-label']"), "Rate scale from zero to 40 percent")
        self.assertEqual(run("plot(null).children[4]['text-anchor']"), "end")
        self.assertEqual(run("theme.click(); theme.click(); theme['aria-pressed']"), "false")

    def test_snapshot_download_counts(self):
        import csv
        import io
        from dashboard import server

        routes = server.snapshot(data.ROOT)
        files = [path for path in routes if path.endswith(".csv")]
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path):
                rows = csv.DictReader(io.StringIO(routes[path].decode()))
                records = json.loads(routes[path[:-3]+"json"])["records"]
                self.assertEqual(sum(1 for _ in rows), len(records))

    def test_text_contrast(self):
        from dashboard import server

        css = (server.WEB / "style.css").read_text()
        def luminance(color):
            self.assertIn("#"+color, css)
            channels = [v/255 for v in bytes.fromhex(color)]
            return sum(w*(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
                       for w,v in zip((.2126,.7152,.0722), channels))

        for foreground, background in [
            ("4c6076","f3f6fa"), ("42556c","f3f6fa"), ("4945bd","f3f6fa"),
            ("006f67","e1f5f2"), ("82eee0","14424e"), ("c1cfe1","192a41"),
            ("bbbaff","192a41"), ("81e7da","192a41"), ("edf4ff","324d68"),
        ]:
            low, high = sorted(map(luminance, (foreground, background)))
            self.assertGreaterEqual((high+.05)/(low+.05), 4.5, foreground)
