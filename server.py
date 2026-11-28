#!/usr/bin/env python3
"""Serveur local : fichiers statiques + proxy /api/* vers Ollama.

Évite toute configuration CORS. Utilisation :

    python3 server.py
    # puis ouvrir http://localhost:8080
"""

from __future__ import annotations

import argparse
import http.client
import mimetypes
import os
import posixpath
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
MAX_UPLOAD = 20 * 1024 * 1024  # 20 Mo
OLLAMA = "http://127.0.0.1:11434"
HOP_BY_HOP = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "content-length",
    "host",
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Interface de chat Ollama (proxy + fichiers statiques)")
    p.add_argument("--host", default="127.0.0.1", help="Adresse d'écoute (défaut : 127.0.0.1)")
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    p.add_argument(
        "--ollama",
        default=os.environ.get("OLLAMA_HOST", OLLAMA),
        help="URL d'Ollama (défaut : http://127.0.0.1:11434)",
    )
    return p.parse_args(argv)


def safe_path(url_path: str) -> str | None:
    path = unquote(url_path.split("?", 1)[0])
    path = posixpath.normpath(path)
    if path == "/":
        path = "/index.html"
    if ".." in path.split("/"):
        return None
    rel = path.lstrip("/")
    full = os.path.normpath(os.path.join(ROOT, rel))
    if not full.startswith(ROOT + os.sep) and full != ROOT:
        return None
    return full


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    ollama_url = OLLAMA
    server_version = "BFAllianceChat/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _cors(self):
        # Même origine en usage normal ; en-têtes au cas où.
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin", "*"))
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Filename")
        self.send_header("Access-Control-Max-Age", "86400")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/"):
            self.proxy("GET")
        else:
            self.serve_static()

    def do_HEAD(self):
        if self.path.startswith("/api/"):
            self.proxy("HEAD")
        else:
            self.serve_static(head_only=True)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/extract":
            self.handle_extract()
        elif self.path.startswith("/api/"):
            self.proxy("POST")
        else:
            self.send_error(404, "Not Found")

    def serve_static(self, head_only=False):
        full = safe_path(self.path)
        if not full or not os.path.isfile(full):
            self.send_error(404, "Not Found")
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if full.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        elif full.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif full.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif full.endswith(".svg"):
            ctype = "image/svg+xml"
        elif full.endswith(".mjs"):
            ctype = "application/javascript; charset=utf-8"
        try:
            length = os.path.getsize(full)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if head_only:
                return
            with open(full, "rb") as f:
                self.wfile.write(f.read())
        except OSError:
            self.send_error(500, "I/O error")

    def proxy(self, method: str):
        parsed = urlparse(self.ollama_url)
        scheme = parsed.scheme or "http"
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if scheme == "https" else 80)
        target_path = self.path

        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None

        headers = {}
        for k, v in self.headers.items():
            if k.lower() not in HOP_BY_HOP:
                headers[k] = v
        headers["Host"] = f"{host}:{port}" if port not in (80, 443) else host
        headers["Connection"] = "close"
        if body is not None:
            headers["Content-Length"] = str(len(body))

        try:
            if scheme == "https":
                import ssl

                ctx = ssl.create_default_context()
                conn = http.client.HTTPSConnection(host, port, timeout=600, context=ctx)
            else:
                conn = http.client.HTTPConnection(host, port, timeout=600)
            conn.request(method, target_path, body=body, headers=headers)
            resp = conn.getresponse()
        except OSError as exc:
            msg = (
                "Impossible de joindre Ollama sur %s.\n"
                "Vérifie qu'Ollama est lancé, puis réessaie.\n\n(%s)"
                % (self.ollama_url, exc)
            ).encode("utf-8")
            self.send_response(502)
            self._cors()
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return

        self.send_response(resp.status, resp.reason)
        self._cors()
        for k, v in resp.getheaders():
            if k.lower() not in HOP_BY_HOP and k.lower() != "access-control-allow-origin":
                self.send_header(k, v)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Connection", "close")
        self.end_headers()

        try:
            while True:
                chunk = resp.read1(4096) if hasattr(resp, "read1") else resp.read(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                try:
                    self.wfile.flush()
                except BrokenPipeError:
                    break
        finally:
            conn.close()



def _send_json(handler, status, payload):
    import json

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler._cors()
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Connection", "close")
    handler.end_headers()
    handler.wfile.write(body)


def _xml_paragraphs(data, paragraph_tags):
    import xml.etree.ElementTree as ET

    root = ET.fromstring(data)
    paras = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in paragraph_tags:
            bits = []
            for child in el.iter():
                if child.text:
                    bits.append(child.text)
                if child.tail and child is not el:
                    bits.append(child.tail)
            line = "".join(bits).strip()
            if line:
                paras.append(line)
    return "\n".join(paras).strip()


def extract_docx(data):
    import zipfile
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(data)) as zf:
        xml = zf.read("word/document.xml")
    return _xml_paragraphs(xml, ("p",))


def extract_odt(data):
    import zipfile
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(data)) as zf:
        xml = zf.read("content.xml")
    return _xml_paragraphs(xml, ("p", "h"))


def extract_via_textutil(data, suffix):
    import subprocess
    import tempfile

    tool = "/usr/bin/textutil"
    if not os.path.isfile(tool):
        raise RuntimeError(
            "Ce format nécessite textutil (présent sur macOS). "
            "Convertis le fichier en .txt ou .docx, ou ouvre l’app sur un Mac."
        )
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=suffix)
        os.close(fd)
        with open(tmp, "wb") as f:
            f.write(data)
        proc = subprocess.run(
            [tool, "-stdout", "-convert", "txt", tmp],
            capture_output=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or b"").decode("utf-8", "replace")
            raise RuntimeError(err.strip() or "textutil a échoué")
        return proc.stdout.decode("utf-8", "replace").strip()
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def parse_upload(handler):
    length = int(handler.headers.get("Content-Length") or 0)
    if length > MAX_UPLOAD:
        raise ValueError("Fichier trop volumineux (limite : 20 Mo).")
    body = handler.rfile.read(length) if length else b""
    if len(body) > MAX_UPLOAD:
        raise ValueError("Fichier trop volumineux (limite : 20 Mo).")
    ctype = handler.headers.get("Content-Type") or ""
    name = handler.headers.get("X-Filename") or "document"
    if "multipart/form-data" in ctype:
        import email

        raw = b"Content-Type: " + ctype.encode("utf-8") + b"\r\n\r\n" + body
        msg = email.message_from_bytes(raw)
        for part in msg.walk():
            filename = part.get_filename()
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            if filename:
                return filename, payload
            if part.get_content_maintype() != "multipart":
                return name, payload
        raise ValueError("Aucun fichier dans la requête.")
    return name, body


def handle_extract(self):
    try:
        name, data = parse_upload(self)
    except ValueError as exc:
        _send_json(self, 400, {"error": str(exc)})
        return
    except Exception as exc:
        _send_json(self, 400, {"error": "Requête invalide (%s)" % exc})
        return

    ext = os.path.splitext(name)[1].lower()
    try:
        if ext == ".docx":
            text = extract_docx(data)
        elif ext == ".odt":
            text = extract_odt(data)
        elif ext in {".rtf", ".doc"}:
            text = extract_via_textutil(data, ext)
        else:
            _send_json(
                self,
                415,
                {
                    "error": (
                        "Format non pris en charge côté serveur : %s. "
                        "Les PDF et les fichiers texte sont lus dans le navigateur."
                        % (ext or "inconnu")
                    )
                },
            )
            return
    except RuntimeError as exc:
        _send_json(self, 422, {"error": str(exc)})
        return
    except KeyError:
        _send_json(self, 422, {"error": "Fichier %s incomplet ou illisible." % ext})
        return
    except Exception as exc:
        _send_json(self, 500, {"error": "Extraction impossible (%s)" % exc})
        return

    _send_json(self, 200, {"name": name, "text": text, "chars": len(text)})


Handler.handle_extract = handle_extract


def main(argv=None):
    args = parse_args(argv)
    Handler.ollama_url = args.ollama.rstrip("/")
    mimetypes.init()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    url = f"http://{args.host}:{args.port}/"
    print(f"IA privée BF Alliance — http://{args.host}:{args.port}", flush=True)
    print(f"Proxy Ollama : {Handler.ollama_url}", flush=True)
    print("Arrêt : Ctrl+C", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.", flush=True)
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    # silence unused import warning on older checkers
    _ = threading
    raise SystemExit(main())
