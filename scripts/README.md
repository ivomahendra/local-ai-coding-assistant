# Ollama Diagnostics

This script inspects the local Ollama runtime and optionally runs one controlled generation task.

## Requirements

- Python 3.11+
- Ollama running at http://127.0.0.1:11434 (or pass --base-url)
- No additional Python packages

## Read-only inventory

    python scripts/ollama_diagnostics.py --output data/benchmarks/ollama-inventory.json

This does not generate text, download models, or change Ollama configuration.

## Opt-in generation benchmark

    python scripts/ollama_diagnostics.py --benchmark --model qwen3.5:9b --output data/benchmarks/exp-0001-qwen3.5-9b.json

This sends one fixed coding prompt to the selected model. The model must already be installed. No model is downloaded or removed. The script asks Ollama to keep the model loaded for five minutes after the request.

## Report handling

Reports are local under data/ and excluded from Git. Inspect them before sharing; they may contain hardware details and generated model output. This is a smoke measurement, not a complete coding-quality evaluation.


## Redacted API response-shape probe

    python -m py_compile scripts/ollama_api_probe.py
    python scripts/ollama_api_probe.py --model qwen3.5:9b

The probe compares short `/api/generate` and `/api/chat` requests and prints response structure, field presence/lengths, server/client package versions, and token/timing metadata. It never prints or stores generated text or thinking content. Requests can load the model and keep it resident for five minutes. See `docs/experiments/EXP-0001-ollama-baseline.md` for the current investigation.


The probe now calls `/api/show` for thinking metadata and sends top-level `think: false` to both `/api/generate` and `/api/chat`. It still prints only structural summaries and does not print model text or private thinking. See the EXP-0001 experiment log for rationale and interpretation.
