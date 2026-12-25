#!/usr/bin/env python3
"""TouchGrass OS - Server halaman blokir lokal (modul web-blocker).

Menyajikan blocked.html untuk setiap permintaan HTTP yang diarahkan
ke 127.0.0.1 oleh aturan /etc/hosts selama Mode Fokus.
"""

from __future__ import annotations

import argparse
import html
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DOMAIN_PLACEHOLDER = "<!--DOMAIN-->Situs ini<!--/DOMAIN-->"
TEMPLATE_PATH = Path(__file__).resolve().parent / "blocked.html"


def extract_host(raw_host: str | None) -> str:
    """Ambil nama domain bersih dari header Host tanpa port."""
    if not raw_host:
        return "Situs ini"
    value = raw_host.strip()
    if value.startswith("["):
        end = value.find("]")
        host = value[1:end] if end != -1 else value
    else:
        host = value.split(":", 1)[0]
    host = host.strip()[:120]
    if not host or host in {"127.0.0.1", "localhost", "::1"}:
        return "Situs ini"
    return host


def render_block_page(template: str, raw_host: str | None) -> bytes:
    domain = extract_host(raw_host)
    safe_domain = html.escape(domain, quote=True)
    return template.replace(DOMAIN_PLACEHOLDER, safe_domain).encode("utf-8")


def load_template(path: Path = TEMPLATE_PATH) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return (
        "<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
        "<title>Situs Diblokir</title></head><body>"
        f"<h1>Situs Diblokir</h1><p>{DOMAIN_PLACEHOLDER} sedang diblokir saat fokus.</p>"
        "</body></html>"
    )


def make_handler(template: str) -> type[BaseHTTPRequestHandler]:
    class BlockPageHandler(BaseHTTPRequestHandler):
        def _send_blocked(self, include_body: bool) -> None:
            if self.path == "/favicon.ico":
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                return

            body = render_block_page(template, self.headers.get("Host"))
            self.send_response(403)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            if include_body:
                self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            self._send_blocked(include_body=True)

        def do_HEAD(self) -> None:  # noqa: N802
            self._send_blocked(include_body=False)

        def do_POST(self) -> None:  # noqa: N802
            self._send_blocked(include_body=True)

        def log_message(self, format: str, *args: object) -> None:
            return

    return BlockPageHandler


class ReuseThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main() -> int:
    parser = argparse.ArgumentParser(description="TouchGrass OS local block page server")
    parser.add_argument("--host", default="127.0.0.1", help="Alamat bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=80, help="Port bind (default: 80, uji lokal: 8080)")
    args = parser.parse_args()

    template = load_template()
    handler = make_handler(template)

    try:
        server = ReuseThreadingHTTPServer((args.host, args.port), handler)
    except PermissionError:
        print(
            f"[error] Tidak punya izin memakai port {args.port}. "
            "Untuk pengujian tanpa root, gunakan --port 8080.",
            file=sys.stderr,
        )
        return 1
    except OSError as exc:
        print(f"[error] Gagal menjalankan server di {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1

    print(f"Halaman blokir aktif di http://{args.host}:{args.port} (Ctrl+C untuk berhenti)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer halaman blokir dihentikan.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())