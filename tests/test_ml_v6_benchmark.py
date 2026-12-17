import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import benchmark_v6 as b


class Benchmark(unittest.TestCase):
    def test_smoke_and_retry(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.json"
            path.write_text("partial")
            output = b.save(path, True)
            self.assertEqual(output.name, "test.v2.json")
            self.assertEqual(path.read_text(), "partial")
            data = json.loads(output.read_text())
            with patch.object(b, "benchmark", side_effect=AssertionError):
                self.assertEqual(output, b.save(path, True))
            data["results"].pop("short")
            with self.assertRaises(ValueError):
                b.validate(data, b.settings(True))

    def test_cluster(self):
        from types import SimpleNamespace
        rows = [SimpleNamespace(session=i//10, label=True) for i in range(20)]
        self.assertEqual(b.interval(rows, [True]*10+[False]*10, 1000), [0, 1])
