#!/usr/bin/env python3
"""Faux serveur Ollama pour les tests (stdlib uniquement).

Répond à GET /api/tags et à POST /api/chat en flux NDJSON.
"""

from __future__ import annotations

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SAMPLE = (
    "Voici une réponse d'exemple, comme si Qwen 2.5 tournait en local.\n\n"
    "Tu peux me poser une question, demander un résumé, ou du code :\n\n"
    "```python\nprint(\"Bonjour BF Alliance\")\n```\n\n"
    "Tout reste sur ta machine : rien n'est envoyé dans le nuage."
)


class MockHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("[mock-ollama]", fmt % args, flush=True)

    def _send(self, status, body: bytes, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/tags":
            payload = {
                "models": [
                    {
                        "name": "qwen2.5:7b",
                        "model": "qwen2.5:7b",
                        "modified_at": "2026-11-28T10:00:00Z",
                        "size": 4680000000,
                        "digest": "sha256:mock",
                        "details": {
                            "family": "qwen2",
                            "parameter_size": "7.6B",
                            "quantization_level": "Q4_K_M",
                        },
                    },
                    {
                        "name": "qwen2.5vl:7b",
                        "model": "qwen2.5vl:7b",
                        "modified_at": "2026-11-28T10:00:00Z",
                        "size": 5800000000,
                        "digest": "sha256:mock-vl",
                        "details": {
                            "family": "qwen2",
                            "parameter_size": "7.6B",
                            "quantization_level": "Q4_K_M",
                        },
                    }
                ]
            }
            self._send(200, json.dumps(payload).encode("utf-8"))
            return
        if path == "/api/version":
            self._send(200, b'{"version":"mock"}')
            return
        self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            req = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            req = {}
        if path == "/api/show":
            name = req.get("name") or req.get("model") or ""
            vision = any(k in name.lower() for k in ("vl", "llava", "vision", "minicpm-v"))
            caps = ["completion"]
            if vision:
                caps.append("vision")
            payload = {
                "modelfile": "",
                "parameters": "",
                "template": "",
                "details": {},
                "model_info": {},
                "capabilities": caps,
            }
            self._send(200, json.dumps(payload).encode("utf-8"))
            return
        if path != "/api/chat":
            self._send(404, b'{"error":"not found"}')
            return

        messages = req.get("messages") or []
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = m.get("content") or ""
                break
        if last_user.strip():
            answer = (
                "Tu as demandé : « %s »\n\n" % last_user.strip()[:280]
            ) + SAMPLE
        else:
            answer = SAMPLE

        stream = req.get("stream", True)
        chunks = []
        # Découpe en petits morceaux pour tester le flux NDJSON
        i = 0
        while i < len(answer):
            step = 24
            chunks.append(answer[i : i + step])
            i += step

        eval_count = max(len(answer.split()), 1)
        eval_duration = 80_000_000  # 0.08 s → tokens/s réaliste pour le mock

        if not stream:
            body = {
                "model": req.get("model", "qwen2.5:7b"),
                "message": {"role": "assistant", "content": answer},
                "done": True,
                "eval_count": eval_count,
                "eval_duration": eval_duration,
            }
            self._send(200, json.dumps(body).encode("utf-8"))
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()

        def write_line(obj):
            data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
            self.wfile.write(data)
            self.wfile.flush()

        model = req.get("model", "qwen2.5:7b")
        for part in chunks:
            write_line(
                {
                    "model": model,
                    "created_at": "2026-11-28T10:00:00Z",
                    "message": {"role": "assistant", "content": part},
                    "done": False,
                }
            )
            time.sleep(0.02)
        write_line(
            {
                "model": model,
                "created_at": "2026-11-28T10:00:00Z",
                "message": {"role": "assistant", "content": ""},
                "done": True,
                "total_duration": 120_000_000,
                "load_duration": 5_000_000,
                "prompt_eval_count": 12,
                "prompt_eval_duration": 10_000_000,
                "eval_count": eval_count,
                "eval_duration": eval_duration,
            }
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=18765)
    args = p.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), MockHandler)
    print(f"mock Ollama sur http://{args.host}:{args.port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
