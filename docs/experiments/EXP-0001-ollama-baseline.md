# EXP-0001: Establish local Ollama baseline

- Date created: 2026-12-13
- Status: planned; execution date pending
- Related phase: Phase 1 — Ollama Model Manager & Benchmark

## Objective

Capture a reproducible inventory and baseline generation measurement for the already-installed qwen3.5:9b model on the target Arch Linux laptop before downloading or selecting any additional model.

## Known environment from prior diagnostics

- Arch Linux, KDE Plasma / Wayland
- Intel Core i7-1165G7, 4 cores / 8 threads
- Approximately 31.1 GiB RAM
- NVIDIA GeForce MX330, 2 GiB VRAM
- Ollama 0.40.22-1; ollama-vulkan 0.40.22-1; CUDA package not installed
- qwen3.5:9b, Q4_K_M, approximately 6.3 GB
- Historical observation: ollama ps showed approximately 94% CPU / 6% GPU.

These are historical observations and must be reconfirmed.

## Procedure

From the repository root:

    python scripts/ollama_diagnostics.py --output data/benchmarks/ollama-inventory.json

The first command is read-only: no text generation, model download, deletion, or configuration change.

After reviewing the inventory, run the opt-in generation task:

    python scripts/ollama_diagnostics.py --benchmark --model qwen3.5:9b --output data/benchmarks/exp-0001-qwen3.5-9b.json

The second command sends one fixed coding prompt to the selected model. The model must already be installed. Ollama is asked to keep it loaded for five minutes after the request.

## Measurements to review

- Model identity and size; Ollama version.
- CPU, available RAM, swap, GPU memory and utilization.
- Model placement reported by ollama ps and /api/ps.
- Model load time, prompt evaluation time, generation time, token counts, and tokens/second.
- Whether the generated function satisfies the task; this requires code review and tests.

## Safety and privacy

Reports are written under data/, which is ignored by Git. Review and redact machine-specific details before sharing. Do not commit raw diagnostic reports by default.

## Current outcome

Not run yet. No performance claim or model selection has been made.
