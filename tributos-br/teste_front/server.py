"""Front de teste. Repassa o cálculo para o `service` (docker compose da DoniCorsino) em :9000."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = int(os.environ.get("PORTA", "9003"))
SERVICE_URL = os.environ.get("SERVICE_URL", "http://127.0.0.1:9000/v1/calcular")
AUDITAR_URL = os.environ.get("AUDITAR_URL", "http://127.0.0.1:9000/v1/auditar")
TIMEOUT = 30


class Handler(BaseHTTPRequestHandler):
    def _envia(self, status: int, corpo: bytes, tipo: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, status: int, dados: dict) -> None:
        self._envia(status, json.dumps(dados, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            html = (Path(__file__).resolve().parent / "index.html").read_bytes()
            self._envia(200, html, "text/html; charset=utf-8")
        else:
            self._json(404, {"erro": "não encontrado"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/calcular":
            destino, tipo = SERVICE_URL, "application/json"
        elif self.path.startswith("/api/auditar"):
            destino, tipo = AUDITAR_URL + self.path[len("/api/auditar"):], "application/xml"
        else:
            self._json(404, {"erro": "não encontrado"})
            return
        corpo = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        pedido = urllib.request.Request(destino, data=corpo, headers={"Content-Type": tipo}, method="POST")
        try:
            with urllib.request.urlopen(pedido, timeout=TIMEOUT) as resposta:
                self._envia(resposta.status, resposta.read(), "application/json; charset=utf-8")
        except urllib.error.HTTPError as erro:
            self._envia(erro.code, erro.read(), "application/json; charset=utf-8")
        except urllib.error.URLError as erro:
            self._json(503, {"erro": f"service indisponível em {destino}: {erro.reason}"})

    def log_message(self, formato: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), formato % args))


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    print(f"Front de teste em http://127.0.0.1:{PORTA} -> {SERVICE_URL}")
    servidor.serve_forever()
