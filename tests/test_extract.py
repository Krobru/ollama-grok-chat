#!/usr/bin/env python3
"""Vérifie POST /api/extract (docx) et le refus des formats lus dans le navigateur."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = Path(__file__).resolve().parent / "samples"


def wait_http(url: str, timeout=8.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as r:
                return r.status, r.read()
        except Exception as exc:
            last = exc
            time.sleep(0.1)
    raise SystemExit(f"Timeout en attendant {url}: {last}")


def multipart(field, filename, data, content_type="application/octet-stream"):
    boundary = "----BFATestBoundary"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    return body, headers


def main():
    port = int(os.environ.get("SRV_PORT", "18081"))
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "server.py"), "--host", "127.0.0.1", "--port", str(port),
         "--ollama", "http://127.0.0.1:9"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=str(ROOT),
    )
    try:
        wait_http(f"http://127.0.0.1:{port}/")
        # vendor pdf.js is served
        st, _ = wait_http(f"http://127.0.0.1:{port}/vendor/pdfjs/pdf.min.js")
        assert st == 200

        docx = (SAMPLES / "contrat.docx").read_bytes()
        body, headers = multipart("file", "contrat.docx", docx)
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/extract", data=body, headers=headers, method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            payload = json.loads(r.read().decode("utf-8"))
        assert "KV Smart" in payload.get("text", ""), payload
        assert payload.get("chars")

        # raw body + X-Filename
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/extract",
            data=docx,
            headers={"Content-Type": "application/octet-stream", "X-Filename": "contrat.docx"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            payload = json.loads(r.read().decode("utf-8"))
        assert "BF Alliance" in payload["text"]

        # txt is browser-side → 415
        txt = (SAMPLES / "notes.txt").read_bytes()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/extract",
            data=txt,
            headers={"Content-Type": "text/plain", "X-Filename": "notes.txt"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=10)
            raise SystemExit("txt aurait dû être refusé")
        except urllib.error.HTTPError as exc:
            assert exc.code == 415, exc.code

        print("OK — /api/extract (docx) et refus .txt")
        return 0
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
