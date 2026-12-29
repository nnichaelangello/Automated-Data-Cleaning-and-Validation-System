import csv
import json
import os
import secrets
import zipfile
from http import HTTPStatus
from itertools import islice
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

import yaml

from src.orchestrator.runner import FILES, run_pipeline
from src.workflow import api as workflow_api


ROOT = Path(__file__).resolve().parents[2]
ASSETS = {
    "": ("workflow.html", "text/html"),
    "workflow": ("workflow.html", "text/html"),
    "quality": ("index.html", "text/html"),
    "workflow.js": ("workflow.js", "text/javascript"),
    "workflow.css": ("workflow.css", "text/css"),
    "studio.css": ("studio.css", "text/css"),
    "studio.js": ("studio.js", "text/javascript"),
}
SAMPLES = {path.stem: path for path in (ROOT / "data/test_datasets").glob("*.csv")}
LIMIT = 4 * 1024 * 1024


class Studio(BaseHTTPRequestHandler):
    def reply(self, body, mime, status=200, attachment=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'",
        )
        if attachment:
            self.send_header(
                "Content-Disposition", f'attachment; filename="{attachment}"'
            )
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, data, status=200):
        self.reply(
            json.dumps(data, ensure_ascii=False, allow_nan=False).encode(),
            "application/json; charset=utf-8",
            status,
        )

    def local_request(self):
        port = self.server.server_port
        allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host not in allowed or (origin and origin != f"http://{host}"):
            self.send_error(HTTPStatus.FORBIDDEN)
            return False
        return True

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path.lstrip("/")
        if path in ASSETS:
            name, mime = ASSETS[path]
            self.reply((ROOT / "web" / name).read_bytes(), mime + "; charset=utf-8")
            return
        if workflow_api.get_result(self, path):
            return
        if path == "api/history":
            self.json_reply(
                [item["overview"] for item in reversed(self.server.runs.values())]
            )
            return
        parts = path.split("/")
        if len(parts) == 3 and parts[0] == "runs" and parts[1] in self.server.runs:
            entry = self.server.runs[parts[1]]
            name = parts[2]
            if name == "result":
                self.json_reply(entry)
                return
            if name in (*FILES, "reports.zip"):
                file = self.server.storage / parts[1] / name
                mime = (
                    "image/png" if name.endswith(".png") else "application/octet-stream"
                )
                self.reply(
                    file.read_bytes(),
                    mime,
                    attachment=None if mime == "image/png" else name,
                )
                return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if not self.local_request():
            return
        url = urlsplit(self.path)
        if url.path in ("/api/dataset", "/api/sheets", "/api/check", "/api/workflow"):
            workflow_api.handle(self, url.path, parse_qs(url.query))
            return
        if (
            url.path != "/api/run"
            or self.headers.get_content_type() != "application/octet-stream"
        ):
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        folder = None
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if size < 0 or size > LIMIT:
                self.json_reply({"error": "Ukuran unggahan maksimal 4 MiB."}, 413)
                return
            params = parse_qs(url.query)
            sample = params.get("sample", [""])[0]
            raw = self.rfile.read(size)
            if sample and sample not in SAMPLES:
                raise ValueError("Contoh tidak ditemukan.")
            identifier = secrets.token_hex(12)
            folder = self.server.storage / identifier
            folder.mkdir()
            source = SAMPLES[sample] if sample else folder / "input.csv"
            if not sample:
                source.write_bytes(raw)
            label = (
                source.name if sample else params.get("name", ["dataset.csv"])[0][:160]
            )
            result = run_pipeline(
                source,
                folder,
                self.server.config_path,
                params.get("delimiter", [","])[0],
                params.get("method", ["median"])[0],
            )
            with (folder / "cleaned_data.csv").open(
                newline="", encoding="utf-8"
            ) as stream:
                preview = list(islice(csv.reader(stream), 11))
            with zipfile.ZipFile(
                folder / "reports.zip", "w", zipfile.ZIP_DEFLATED
            ) as archive:
                for name in FILES:
                    archive.write(folder / name, name)
            log, validation = result["cleaning"], result["validation"]
            overview = {
                "id": identifier,
                "name": label,
                "rows": result["profile"]["rows"],
                "columns": len(result["profile"]["columns"]),
                "score": log["after"]["score"],
            }
            entry = {
                "overview": overview,
                "before": log["before"],
                "after": log["after"],
                "preview": preview,
                "columns": result["profile"]["columns"],
                "issues": validation["issues"][:100],
                "issue_count": len(validation["issues"]),
                "anomalies": validation["anomalies"],
                "changes": log["changes"],
                "summary": result["summary"],
                "health": validation["health_score"],
            }
            self.server.runs[identifier] = entry
            if len(self.server.runs) > 10:
                oldest = next(iter(self.server.runs))
                del self.server.runs[oldest]
                rmtree(self.server.storage / oldest)
            folder = None
            self.json_reply(entry)
        except (OSError, ValueError, csv.Error, yaml.YAMLError) as error:
            self.json_reply({"error": str(error)}, 400)
        finally:
            if folder is not None:
                rmtree(folder, ignore_errors=True)


def serve(port, config):
    if not 0 <= port <= 65535:
        raise ValueError("Port tidak valid.")
    with (
        TemporaryDirectory(prefix="forma-") as directory,
        HTTPServer(
            (os.environ.get("FORMA_BIND_ADDRESS", "127.0.0.1"), port), Studio
        ) as server,
    ):
        server.storage = Path(directory)
        server.config_path = config
        server.runs = {}
        workflow_api.initialize(server)
        print(f"Forma Data Studio · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
