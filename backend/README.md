# Backend

The backend is a local FastAPI service. The initial implementation intentionally exposes only a process health endpoint; Ollama integration, retrieval, workspace access, and agent actions will be added in later phases behind explicit interfaces and permission checks.

## Development setup

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --reload
```

Check the service:

```bash
curl http://127.0.0.1:8765/health
pytest
```

Keep the service bound to loopback. Do not expose it to a LAN or the public internet until authentication, authorization, and request safety controls are implemented.
