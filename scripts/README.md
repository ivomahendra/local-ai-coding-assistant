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
