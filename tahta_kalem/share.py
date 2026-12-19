"""Local LAN HTTP sharing server for TahtaKalem (students scan QR to download PDF/PNG notes)."""

from __future__ import annotations

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import List, Optional, Tuple


def detect_lan_ip() -> str:
    """Detect primary non-loopback LAN IPv4 address without sending network traffic."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()
    return "127.0.0.1"


class BoardShareServer:
    """Serves exported PDF & page PNGs over local Wi-Fi/LAN for QR code sharing."""

    def __init__(self) -> None:
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._pdf_bytes: bytes = b""
        self._page_pngs: List[bytes] = []
        self._url: str = ""

    @property
    def is_running(self) -> bool:
        return self._server is not None

    @property
    def url(self) -> str:
        return self._url

    def start(self, pdf_bytes: bytes, page_pngs: List[bytes], port: int = 0) -> str:
        self.stop()
        self._pdf_bytes = pdf_bytes
        self._page_pngs = list(page_pngs)
        owner = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                path = self.path.split("?")[0]
                if path == "/ders.pdf":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Disposition", 'attachment; filename="TahtaKalem-Ders.pdf"')
                    self.send_header("Content-Length", str(len(owner._pdf_bytes)))
                    self.end_headers()
                    self.wfile.write(owner._pdf_bytes)
                    return

                if path.startswith("/sayfa-") and path.endswith(".png"):
                    try:
                        idx = int(path[len("/sayfa-") : -len(".png")]) - 1
                        data = owner._page_pngs[idx]
                    except (ValueError, IndexError):
                        self.send_error(404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                # Mobile-friendly Turkish landing page
                cards = "\n".join(
                    f'<div class="card"><div class="cap">Sayfa {i + 1}</div>'
                    f'<img src="/sayfa-{i + 1}.png" alt="Sayfa {i + 1}"/></div>'
                    for i in range(len(owner._page_pngs))
                )
                html = (
                    "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
                    "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                    "<title>TahtaKalem — Ders Notları</title>"
                    "<style>"
                    "body{font-family:system-ui,sans-serif;margin:0;padding:18px;background:#f8fafc;color:#0f172a;text-align:center}"
                    "h1{color:#0d9488;margin:6px 0 12px;font-size:22px}"
                    ".btn{display:inline-block;background:#0d9488;color:#fff;text-decoration:none;"
                    "padding:12px 24px;border-radius:10px;font-weight:700;margin-bottom:18px}"
                    ".card{background:#fff;border:1px solid #cbd5e1;border-radius:10px;padding:10px;margin:12px auto;max-width:860px}"
                    ".cap{font-size:13px;color:#475569;margin-bottom:6px;font-weight:600}"
                    "img{max-width:100%;height:auto;border-radius:6px;border:1px solid #e2e8f0}"
                    "</style></head><body>"
                    "<h1>TahtaKalem — Ders Notları</h1>"
                    f"<a class='btn' href='/ders.pdf'>Tüm Sayfaları PDF Olarak İndir ({len(owner._page_pngs)} Sayfa)</a>"
                    f"{cards}</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

        server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
        actual_port = server.server_address[1]
        ip = detect_lan_ip()
        self._server = server
        self._url = f"http://{ip}:{actual_port}/"
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)
        self._thread.start()
        return self._url

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        self._thread = None
        self._url = ""
