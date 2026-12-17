"""PathLens evidence API and read-only dashboard on loopback."""
import csv
import io
import argparse
import json
import os
import re
import stat
from collections import Counter
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer
from pathlib import Path

from dashboard import data

HOST = "127.0.0.1"
WEB = Path(__file__).resolve().parent / "web"
TYPES = {"html": "text/html; charset=utf-8", "css": "text/css; charset=utf-8",
         "js": "text/javascript; charset=utf-8", "svg": "image/svg+xml",
         "png": "image/png", "ico": "image/x-icon", "woff2": "font/woff2"}
FIELDS = ("metric", "value", "unit", "numerator", "denominator", "population", "low", "high")
DIMENSIONS = ("condition", "nominal_percent", "trial", "policy", "target", "phase",
              "budget", "method", "scenario", "recognition", "label", "regime",
              "feature", "prediction", "comparison", "contrast", "measure", "dataset_version")
BENCHMARK_FIELDS = ("prediction", "outcomes", "sessions", "unavailable")


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()


def observation(row):
    item = {key: row[key] for key in FIELDS if key in row}
    dims = row["dimensions"]
    public = {key: dims[key] for key in (*DIMENSIONS, *BENCHMARK_FIELDS) if key in dims}
    if dims.get("path") in ("upper", "lower"):
        public["branch"] = dims["path"]
    return dict(item, dimensions=public)


def spreadsheet(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def downloads(meta, rows, version):
    # Only projected observations from complete, catalogued sources.
    stream = io.StringIO(newline="")
    fields = (*meta, *FIELDS, *DIMENSIONS, "branch")
    if meta["id"] in ("benchmark", "ml_full", "ml_robust"):
        fields += BENCHMARK_FIELDS
    writer = csv.DictWriter(stream, fields)
    writer.writeheader()
    for row in rows:
        flat = {**meta, **{key: row.get(key) for key in FIELDS}, **row["dimensions"]}
        writer.writerow({key: spreadsheet(value) for key, value in flat.items()})
    prefix = "/downloads/" + meta["id"]
    return {prefix + ".csv": stream.getvalue().encode(),
            prefix + ".json": encode(dict(meta, schema_version=version, records=rows))}


def snapshot(root):
    report = data.load_dashboard(root)
    version = report["schema_version"]
    catalog = []
    statuses = Counter()
    observations = Counter()
    routes = {"/api/health": encode(dict(application="PathLens", status="ok", schema_version=version))}
    for source in report["sources"]:
        identity = source["id"]
        status = source["status"]
        kind = source["evidence_kind"]
        rows = [observation(row) for row in source["records"]]
        meta = dict(id=identity, evidence_kind=kind, status=status, record_count=len(rows))
        if identity in ("ml", "benchmark", "ml_full", "ml_robust") and rows:
            if identity == "ml":
                for row in rows:
                    row["dimensions"]["condition"] = "historical_replay"
            datasets = {"ml": ("historical_synthetic", "historical"),
                        "benchmark": ("synthetic_v6_1_original", "v6.1"),
                        "ml_full": ("synthetic_v6_1_full", "v6.1-full"),
                        "ml_robust": ("synthetic_ml_robust", "v1")}
            meta.update(dataset=datasets[identity][0], dataset_version=datasets[identity][1],
                        conditions=", ".join(sorted({r["dimensions"]["condition"] for r in rows
                                                       if "condition" in r["dimensions"]})))
        catalog.append(meta)
        detail = dict(meta, schema_version=version, records=rows)
        if identity == "ml" and "test_sessions" in source:
            detail["test_sessions"] = source["test_sessions"]
        if identity in ("pilot", "replay") and status == "available":
            detail["checkpoints"] = []
            detail["unavailable_series"] = []
            for key in sorted({r["dimensions"].get("trial", "replay") for r in rows}):
                group = [r for r in source["records"] if r["dimensions"].get("trial", "replay") == key]
                try:
                    detail["checkpoints"].extend(data.checkpoints(root, key, group))
                except (OSError, *data.INVALID):
                    detail["unavailable_series"].append(key)
        routes["/api/experiments/" + identity] = encode(detail)
        statuses[status] += 1
        if status == "available":
            if rows:
                routes.update(downloads(meta, rows, version))
            observations[kind] += len(rows)
    routes["/api/catalog"] = encode(dict(schema_version=version, sources=catalog))
    routes["/api/summary"] = encode(dict(schema_version=version, sources_by_status=statuses,
                                        available_records_by_evidence=observations))
    return routes


def asset(web, path):
    name = "index.html" if path == "/" else path[1:]
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:[.][A-Za-z0-9_-]+)*", name):
        return None
    mime = TYPES.get(name.rpartition(".")[2])
    if not mime:
        return None
    directory = os.open(web, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
        with os.fdopen(fd, "rb", buffering=0) as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > data.LIMIT:
                return None
            content = stream.read(data.LIMIT + 1)
            if len(content) <= data.LIMIT:
                return mime, content
    finally:
        os.close(directory)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass  # Never log request targets or headers.

    def reply(self, status, body, mime="application/json"):
        self.send_response_only(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        if status == 200 and self.path.startswith("/downloads/"):
            self.send_header("Content-Disposition", "attachment; filename=" + self.path.split("/")[-1])
        if status == 405:
            self.send_header("Allow", "GET")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler includes untrusted request text in default errors.
        self.reply(405 if code == 501 else code, encode({"error": "request rejected"}))

    def do_GET(self):
        port = self.server.server_address[1]
        authority = HOST if port == 80 else f"{HOST}:{port}"
        if (self.headers.get_all("Host", []) != [authority] or
                self.headers.get_all("Origin", []) not in ([], ["http://" + authority]) or
                self.headers.get_all("Sec-Fetch-Site", []) not in ([], ["same-origin"], ["none"])):
            return self.send_error(403)
        # Reject normalization of leading double slashes by the HTTP parser.
        if (not self.path.startswith("/") or self.requestline.split()[1] != self.path
                or len(self.path) > 256):
            return self.send_error(400)
        if self.path in self.server.routes:
            mime = "text/csv; charset=utf-8" if self.path.endswith(".csv") else "application/json"
            return self.reply(200, self.server.routes[self.path], mime)
        try:
            result = asset(self.server.web, self.path)
        except OSError:
            result = None
        if result is None:
            return self.send_error(404)
        mime, body = result
        self.reply(200, body, mime)


def make_server(port=8765, *, root=data.ROOT, web=WEB):
    routes = snapshot(root)
    server = TCPServer((HOST, port), Handler)
    server.routes = routes
    server.web = web
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    with make_server(args.port) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
