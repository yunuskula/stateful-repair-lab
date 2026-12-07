"""Serve just the verified Rust manifest and blobs on guest loopback during provisioning."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import shutil

ROOT = Path("/lab/registry")


class Handler(BaseHTTPRequestHandler):
    def respond(self, body):
        if self.path in ("/v2", "/v2/"):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            if body:
                self.wfile.write(b"{}")
            return
        item = re.fullmatch(r"/v2/library/rust/(manifests|blobs)/sha256:([0-9a-f]{64})", self.path)
        if not item or not (path := ROOT / item[2]).is_file():
            self.send_error(404)
            return
        mime = json.loads(path.read_bytes())["mediaType"] if item[1] == "manifests" else "application/octet-stream"
        self.send_response(200)
        self.send_header("Docker-Content-Digest", "sha256:" + item[2])
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(path.stat().st_size))
        self.end_headers()
        if body:
            with path.open("rb") as src:
                shutil.copyfileobj(src, self.wfile)

    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 5000), Handler).serve_forever()
