# Tests

`mock_ollama.py` imite Ollama (`GET /api/tags`, `POST /api/chat` en flux NDJSON).

```bash
python3 tests/test_proxy.py
```

Cela démarre le mock, lance `server.py` devant, et vérifie la page, `/api/tags` et le flux `/api/chat`.

```bash
python3 tests/test_extract.py
```

Vérifie `POST /api/extract` avec `tests/samples/contrat.docx`, et que les `.txt` restent lus dans le navigateur (refus côté serveur).
