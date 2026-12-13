#!/usr/bin/env python3
"""Read-only Ollama diagnostics and opt-in single-model smoke benchmark."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3.5:9b"
BENCHMARK_PROMPT = """Implement a Python function named normalize_path_parts(parts: list[str]) -> str.
Remove empty parts and '.' parts. Resolve '..' by removing the previous normal
component when possible, preserve leading '..' when nothing can be cancelled,
and join the result with '/'. Return '.' when the result is empty.
Provide only the function and concise comments. Do not use pathlib.
"""


def run_command(command: list[str], timeout: int = 8) -> dict[str, Any]:
    if not shutil.which(command[0]):
        return {"available": False, "reason": f"{command[0]} not found"}
    try:
        completed = subprocess.run(command, capture_output=True, text=True,
                                   timeout=timeout, check=False)
        return {"available": True, "returncode": completed.returncode,
                "stdout": completed.stdout.strip(), "stderr": completed.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "reason": str(exc)}


def read_memory_info() -> dict[str, int]:
    result: dict[str, int] = {}
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return result
    for line in meminfo.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition(":")
        if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            parts = value.strip().split()
            if parts:
                result[key.lower() + "_kb"] = int(parts[0])
    return result


def ollama_get(base_url: str, endpoint: str, timeout: float = 5) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{endpoint}",
        headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Ollama GET {endpoint} failed: {exc}") from exc


def collect_system_info() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "processor": platform.processor() or "unknown",
        "cpu": run_command(["lscpu"]),
        "memory": read_memory_info(),
        "nvidia_smi": run_command([
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu",
            "--format=csv,noheader,nounits"]),
        "ollama_cli_version": run_command(["ollama", "--version"]),
        "ollama_running_models": run_command(["ollama", "ps"]),
    }


def collect_inventory(base_url: str) -> dict[str, Any]:
    version = ollama_get(base_url, "/api/version")
    tags = ollama_get(base_url, "/api/tags")
    try:
        running = ollama_get(base_url, "/api/ps")
    except RuntimeError as exc:
        running = {"warning": str(exc)}
    return {"version": version, "models": tags.get("models", []),
            "running": running.get("models", [])}


def run_benchmark(base_url: str, model: str, timeout: int, num_predict: int) -> dict[str, Any]:
    payload = {
        "model": model, "prompt": BENCHMARK_PROMPT, "stream": False,
        "keep_alive": "5m",
        "options": {"temperature": 0, "seed": 42, "num_predict": num_predict},
    }
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Ollama generation failed: {exc}") from exc

    wall_seconds = time.perf_counter() - started
    eval_count = int(result.get("eval_count") or 0)
    eval_ns = int(result.get("eval_duration") or 0)
    prompt_count = int(result.get("prompt_eval_count") or 0)
    prompt_ns = int(result.get("prompt_eval_duration") or 0)
    return {
        "model": model,
        "wall_time_seconds": round(wall_seconds, 3),
        "load_duration_seconds": round((result.get("load_duration") or 0) / 1e9, 3),
        "prompt_tokens": prompt_count,
        "prompt_eval_seconds": round(prompt_ns / 1e9, 3),
        "generated_tokens": eval_count,
        "generation_seconds": round(eval_ns / 1e9, 3),
        "tokens_per_second": round(eval_count / (eval_ns / 1e9), 2) if eval_ns > 0 else None,
        "done_reason": result.get("done_reason"),
        "thinking_present": bool(result.get("thinking")),
        "thinking_characters": len(result.get("thinking") or ""),
        "response_characters": len(result.get("response") or ""),
        "response": result.get("response", ""),
        "total_duration_seconds": round((result.get("total_duration") or 0) / 1e9, 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--benchmark", action="store_true",
                        help="Run one generation task; loads the selected installed model.")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--num-predict", type=int, default=256,
                        help="Maximum generated tokens for the benchmark (default: 256).")
    parser.add_argument("--output", type=Path, help="Optional local JSON report path.")
    args = parser.parse_args()

    report: dict[str, Any] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url, "system": collect_system_info()}
    exit_code = 0
    try:
        report["ollama"] = collect_inventory(args.base_url)
        if args.benchmark:
            available = [item.get("name") for item in report["ollama"]["models"]]
            if args.model not in available:
                raise RuntimeError(
                    f"Model '{args.model}' is not installed. Installed models: {available}")
            report["benchmark"] = run_benchmark(args.base_url, args.model, args.timeout, args.num_predict)
            report["system_after_benchmark"] = collect_system_info()
    except RuntimeError as exc:
        report["error"] = str(exc)
        exit_code = 1

    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"Report written to: {args.output}")
    else:
        print(rendered)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
