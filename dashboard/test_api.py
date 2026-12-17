"""Exercise the HTTP parser and response bytes without opening sockets."""
import io
import json
import tempfile
import unittest
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from dashboard import data, server


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.web = self.root / "web"
        self.web.mkdir()
        self.audit = self.root / data.CATALOG["stage_a"][1]
        self.audit.parent.mkdir(parents=True)
        self.audit.write_text(json.dumps(dict(
            received=3, sent=4, diagnostic_queue_totals=dict(exposed=2, udp_lost=1),
            seed="secret", manifest=dict(ip="private"), log="raw")))
        self.http = SimpleNamespace(server_address=(server.HOST, 8765), web=self.web,
                                    routes=server.snapshot(self.root))

    def request(self, path, status=200, method="GET", host="127.0.0.1:8765", extra=""):
        wire = f"{method} {path} HTTP/1.1\r\nHost: {host}\r\n{extra}\r\n"
        sock = Mock()
        sock.makefile.return_value = io.BytesIO(wire.encode())
        output = io.BytesIO()
        sock.sendall.side_effect = output.write
        server.Handler(sock, ("127.0.0.1", 1), self.http)
        sock.makefile.return_value = io.BytesIO(output.getvalue())
        response = HTTPResponse(sock, method=method)
        response.begin()
        self.assertEqual(response.status, status, path)
        self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
        if status == 200 and path.startswith("/downloads/"):
            self.assertEqual(response.getheader("Content-Disposition"),
                             "attachment; filename=" + path.split("/")[-1])
        body = response.read()
        if method == "HEAD":
            self.assertEqual(body, b"")
            return
        if response.getheader("Content-Type") == "application/json":
            parsed = json.loads(body)
            json.dumps(parsed, allow_nan=False)
            return parsed
        return body

    def test_download_headers(self):
        self.assertIn(b"delivery", self.request("/downloads/stage_a.csv"))
        self.assertEqual(self.request("/downloads/stage_a.json")["id"], "stage_a")
        self.request("/downloads/../stage_a.json", 404)
        self.request("/downloads/stage_a.csv", 403, host="other.invalid")

    def test_catalog_detail_and_summary(self):
        self.assertEqual(self.request("/api/health")["status"], "ok")
        sources = self.request("/api/catalog")["sources"]
        self.assertEqual({s["id"] for s in sources}, set(data.CATALOG))
        for source in sources:
            self.assertEqual(set(source), {"id", "status", "record_count", "evidence_kind"})
            detail = self.request("/api/experiments/" + source["id"])
            self.assertEqual(len(detail["records"]), source["record_count"])
            if source["id"] == "stage_a":
                self.assertEqual(detail["records"][0]["value"], .75)
            else:
                self.assertEqual(detail["status"], "missing")
                self.assertEqual(detail["records"], [])
        for body in self.http.routes.values():
            self.assertNotRegex(body.decode(), r'secret|private|raw|manifest|path|docs/|runs/')
        summary = self.request("/api/summary")
        self.assertEqual(summary["available_records_by_evidence"], {"measured": 2})

    def test_partial_and_unavailable(self):
        self.audit.write_text('{"sent":4,"received":1}')
        self.http.routes = server.snapshot(self.root)
        self.assertEqual(self.request("/api/experiments/stage_a")["status"], "partial")
        self.assertEqual(self.request("/api/summary")["available_records_by_evidence"], {})
        self.audit.unlink()
        self.audit.symlink_to(self.root / "outside")
        self.http.routes = server.snapshot(self.root)
        self.assertEqual(self.request("/api/experiments/stage_a")["status"], "unreadable")

    def test_get_only(self):
        before = self.audit.read_bytes()
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD", "TRACE"):
            self.request("/api/experiments/stage_a", 405, method)
        self.assertEqual(self.audit.read_bytes(), before)

    def test_origin(self):
        path = "/api/catalog"
        self.request(path, extra="Origin: http://127.0.0.1:8765\r\n")
        self.request(path, 403, host="other.invalid")
        for header in ("Origin: null", "Origin: http://127.0.0.1:8764",
                       "Sec-Fetch-Site: cross-site", "Host: other.invalid"):
            self.request(path, 403, extra=header + "\r\n")

    def test_invalid_targets(self):
        for suffix in ("", "unknown", ".", "..", "../stage_a", "stage_a/",
                       "%2e%2e%2f", "stage_a?file=x", "stage_a%00", "STAGE_A"):
            self.request("/api/experiments/" + suffix, 404)
        self.request("//api/catalog", 400)
        self.request("http://other.invalid/api/catalog", 400)

    def test_web_boundary(self):
        (self.web / "index.html").write_bytes(b"home")
        self.assertEqual(self.request("/"), b"home")
        (self.root / "outside.js").write_bytes(b"private")
        (self.web / "link.js").symlink_to(self.root / "outside.js")
        (self.web / "large.js").write_bytes(b"x" * (data.LIMIT + 1))
        (self.web / "report.json").write_bytes(b"{}")
        for path in ("/link.js", "/large.js", "/report.json", "/../outside.js",
                     "/%2e%2e/outside.js", "/.hidden.js", "/server.py"):
            self.request(path, 404)
        self.http.web = self.root / "alias"
        self.http.web.symlink_to(self.web)
        self.request("/", 404)

    def test_loopback_binding(self):
        from unittest.mock import patch
        with patch("socketserver.socket.socket") as socket:
            with server.make_server(8765, root=self.root) as http:
                socket.return_value.bind.assert_called_once_with(("127.0.0.1", 8765))
                self.assertEqual(http.routes, self.http.routes)
            socket.return_value.close.assert_called_once()

    def test_bundled_ui_and_repository_snapshot(self):
        self.http.web = server.WEB
        self.http.routes = server.snapshot(data.ROOT)
        page = self.request("/")
        for path in ("/app.js", "/style.css"):
            self.assertIn(path.encode(), page)
            self.assertTrue(self.request(path))
        counts = {}
        for source in self.request("/api/catalog")["sources"]:
            key = source["id"]
            self.assertIn(key, data.CATALOG)
            detail = self.request("/api/experiments/" + key)
            self.assertEqual(detail["status"], source["status"])
            rows = detail["records"]
            self.assertEqual(len(rows), source["record_count"])
            if source["status"] == "available":
                kind = source["evidence_kind"]
                counts[kind] = counts.get(kind, 0) + len(rows)
                if not rows:
                    continue
                prefix = "/downloads/" + key
                self.assertEqual(self.request(prefix + ".json")["records"], rows)
                self.assertTrue(self.request(prefix + ".csv"))
        summary = self.request("/api/summary")
        self.assertEqual(summary["available_records_by_evidence"], counts)
