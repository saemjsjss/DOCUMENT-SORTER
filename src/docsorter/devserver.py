"""Dev only: serve the review page in a browser and bridge its calls to Api. Bound to 127.0.0.1."""

from __future__ import annotations

import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .api import PUBLIC, Api

UI = Path(__file__).parent / "ui"


class _Handler(SimpleHTTPRequestHandler):
    api: Api

    def do_POST(self) -> None:  # noqa: N802
        method = self.path.removeprefix("/api/")
        if not self.path.startswith("/api/") or method not in PUBLIC:
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        args = json.loads(self.rfile.read(length) or b"[]")
        body = json.dumps(getattr(self.api, method)(*args)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def make_server(api: Api, port: int = 8765) -> ThreadingHTTPServer:
    handler = type("Handler", (_Handler,), {"api": api})
    return ThreadingHTTPServer(("127.0.0.1", port), partial(handler, directory=str(UI)))


def serve(api: Api, port: int = 8765) -> None:
    server = make_server(api, port)
    print(f"Document Sorter dev page: http://127.0.0.1:{server.server_address[1]}")
    server.serve_forever()
