"""Minimal HTTP health adapter for hosting NICK.

This service intentionally exposes no task execution or agent-control endpoints.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


DEFAULT_PORT = 8080


def port_from_env(value: str | None = None) -> int:
    raw = os.environ.get("PORT") if value is None else value
    if raw is None or not raw.strip():
        return DEFAULT_PORT
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("PORT must be an integer between 1 and 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be an integer between 1 and 65535")
    return port


class NICKRequestHandler(BaseHTTPRequestHandler):
    server_version = "NICKHealth/1.0"

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler contract
        if self.path == "/health":
            body = json.dumps(
                {"status": "ok", "service": "nick-web"},
                separators=(",", ":"),
            ).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)
            return
        if self.path == "/":
            self._send(
                200,
                "text/plain; charset=utf-8",
                b"NICK web health adapter is running.\n",
            )
            return
        self._send(404, "application/json; charset=utf-8", b'{"error":"not_found"}')

    def log_message(self, format: str, *args: object) -> None:
        # Keep hosting logs minimal; never log request bodies or environment data.
        return


def create_server(host: str = "0.0.0.0", port: int | None = None) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port_from_env() if port is None else port), NICKRequestHandler)


def main() -> None:
    port = port_from_env()
    server = create_server(port=port)
    try:
        print(f"NICK health adapter listening on 0.0.0.0:{port}", flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
