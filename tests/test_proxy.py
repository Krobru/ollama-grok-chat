#!/usr/bin/env python3
"""Vérifie le proxy + le flux NDJSON de bout en bout (stdlib)."""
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
MOCK = ROOT / "tests" / "mock_ollama.py"
SERVER = ROOT / "server.py"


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


def spawn(args, extra_env=None):
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=str(ROOT),
        env=env,
    )


def main():
    mock_port = int(os.environ.get("MOCK_PORT", "18765"))
    srv_port = int(os.environ.get("SRV_PORT", "18080"))
    mock = spawn([sys.executable, str(MOCK), "--host", "127.0.0.1", "--port", str(mock_port)])
    server = spawn(
        [
            sys.executable,
            str(SERVER),
            "--host",
            "127.0.0.1",
            "--port",
            str(srv_port),
            "--ollama",
            f"http://127.0.0.1:{mock_port}",
        ]
    )
    try:
        # page statique
        status, body = wait_http(f"http://127.0.0.1:{srv_port}/")
        assert status == 200, status
        html = body.decode("utf-8")
        assert "Que veux-tu savoir" in html, "titre d'accueil manquant"
        assert "app.js" in html and "style.css" in html

        # /api/tags via le proxy
        status, body = wait_http(f"http://127.0.0.1:{srv_port}/api/tags")
        assert status == 200, status
        tags = json.loads(body)
        names = [m.get("name") for m in tags.get("models", [])]
        assert "qwen2.5:7b" in names, tags

        # /api/chat en flux
        req = urllib.request.Request(
            f"http://127.0.0.1:{srv_port}/api/chat",
            data=json.dumps(
                {
                    "model": "qwen2.5:7b",
                    "stream": True,
                    "messages": [{"role": "user", "content": "Bonjour"}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode("utf-8")
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        assert len(lines) >= 3, f"trop peu de lignes NDJSON: {raw!r}"
        objs = [json.loads(ln) for ln in lines]
        text = "".join((o.get("message") or {}).get("content") or "" for o in objs)
        assert "Bonjour" in text or "BF Alliance" in text, text
        assert objs[-1].get("done") is True
        assert objs[-1].get("eval_count")
        print("OK — page, /api/tags et flux /api/chat")
        print("réponse:", text.replace("\n", " ")[:180])
        return 0
    finally:
        for p in (server, mock):
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    raise SystemExit(main())
