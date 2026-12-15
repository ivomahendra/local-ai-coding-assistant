#!/usr/bin/env python3
"""Probe Ollama generate/chat response structure without printing model text."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

PROMPT = "Reply with exactly this text and nothing else: OK"


def get_json(base_url: str, path: str, timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        headers={"Accept": "application/json"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def post_json(base_url: str, path: str, payload: dict[str, Any],
              timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def command_summary(command: list[str]) -> dict[str, Any]:
    if not shutil.which(command[0]):
        return {"available": False}
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=8, check=False)
        return {
            "available": True,
            "returncode": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": str(exc)}


def text_summary(value: Any) -> dict[str, Any]:
    return {
        "type": type(value).__name__,
        "present": bool(value),
        "characters": len(value) if isinstance(value, str) else None,
    }


def response_summary(result: dict[str, Any], endpoint: str) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "endpoint": endpoint,
        "top_level_keys": sorted(result.keys()),
        "done": result.get("done"),
        "done_reason": result.get("done_reason"),
        "prompt_eval_count": result.get("prompt_eval_count"),
        "eval_count": result.get("eval_count"),
        "prompt_eval_duration": result.get("prompt_eval_duration"),
        "eval_duration": result.get("eval_duration"),
        "total_duration": result.get("total_duration"),
    }
    if endpoint == "/api/generate":
        summary["response"] = text_summary(result.get("response", ""))
        summary["thinking"] = text_summary(result.get("thinking", ""))
    else:
        message = result.get("message")
        summary["message_type"] = type(message).__name__
        if isinstance(message, dict):
            summary["message_keys"] = sorted(message.keys())
            summary["content"] = text_summary(message.get("content", ""))
            summary["thinking"] = text_summary(message.get("thinking", ""))
        else:
            summary["content"] = text_summary(None)
            summary["thinking"] = text_summary(None)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--num-predict", type=int, default=64)
    args = parser.parse_args()

    report: dict[str, Any] = {
        "cli_version": command_summary(["ollama", "--version"]),
        "package_versions": command_summary(
            ["pacman", "-Q", "ollama", "ollama-vulkan"]),
    }
    try:
        report["server"] = get_json(args.base_url, "/api/version", args.timeout)
        tags = get_json(args.base_url, "/api/tags", args.timeout)
        installed = [item.get("name") for item in tags.get("models", [])]
        report["model_installed"] = args.model in installed
        if args.model not in installed:
            report["installed_models"] = installed
            print(json.dumps(report, indent=2))
            return 2

        model_info = post_json(args.base_url, "/api/show", {
            "model": args.model,
        }, args.timeout)
        thinking_info = model_info.get("thinking")
        report["model_metadata"] = {
            "capabilities": model_info.get("capabilities"),
            "thinking": thinking_info if isinstance(thinking_info, dict) else None,
            "thinking_metadata_present": isinstance(thinking_info, dict),
        }

        options = {"temperature": 0, "seed": 42, "num_predict": args.num_predict}
        generate = post_json(args.base_url, "/api/generate", {
            "model": args.model, "prompt": PROMPT, "think": False,
            "stream": False, "keep_alive": "5m", "options": options,
        }, args.timeout)
        report["generate"] = response_summary(generate, "/api/generate")

        chat = post_json(args.base_url, "/api/chat", {
            "model": args.model,
            "messages": [{"role": "user", "content": PROMPT}],
            "think": False, "stream": False, "keep_alive": "5m",
            "options": options,
        }, args.timeout)
        report["chat"] = response_summary(chat, "/api/chat")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError,
            RuntimeError) as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(report, indent=2))
        return 1

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
