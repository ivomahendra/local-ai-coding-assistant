# EXP-0001: Establish local Ollama baseline

- Date created: 2026-12-13
- Inventory captured: 2026-12-13
- Status: initial model smoke benchmarks and API thinking-control probe complete; 9B short-response path confirmed with thinking disabled; model selection and coding-task evaluation deferred until the application workflow needs them
- Related phase: Phase 1 — Ollama Model Manager & Benchmark

## Objective

Capture a reproducible inventory and baseline generation measurements for models already installed on the target Arch Linux laptop before downloading or selecting additional models.

## Confirmed environment (inventory run)

- OS/kernel: Arch Linux, kernel `7.3.7-arch1-1`, x86_64
- CPU: Intel Core i7-1165G7, 4 cores / 8 threads
- RAM: 32,630,260 KiB total (~31.1 GiB); 22,678,324 KiB available (~21.6 GiB) at capture time
- Swap: 8,157,436 KiB total (~7.8 GiB), all free at capture time
- GPU: NVIDIA GeForce MX330, 2,048 MiB VRAM
- NVIDIA sample: 1,085 MiB used, 910 MiB free, 0% utilization, 50 C
- Python: 3.14.10
- Ollama API/server version: 0.40.21
- CLI reports: `ollama version is 0.40.21`, with warning `client version is 0.40.22`
- Ollama base URL: `http://127.0.0.1:11434`

The machine has sufficient system RAM for controlled local inference experiments, but the MX330's 2 GiB VRAM is a significant constraint. Do not assume a large model can be fully GPU-resident.

## Installed models at capture time

| Model tag | Reported size | Quantization | Capabilities / role |
|---|---:|---|---|
| `qwen3.5:9b` | 6.55 GB | Q4_K_M | completion, vision, tools, thinking |
| `frob/qwen3.5-instruct:4b` | 3.39 GB | Q4_K_M | completion, vision, tools, thinking |
| `qwen2.5:14b` | 8.99 GB | Q4_K_M | completion, tools |
| `nomic-embed-text:latest` | 274 MB | F16 | embeddings; 768 dimensions; context 2048 |

Note: the `frob/qwen3.5-instruct:4b` tag reports parameter size 4.7B in Ollama metadata. Preserve the exact tag and metadata in future measurements; do not silently rename it.

## Runtime observation at capture time

The running model was `frob/qwen3.5-instruct:4b`:

- `ollama ps` reported approximately 90% CPU / 10% GPU.
- Runtime context reported: 4096.
- `/api/ps` reported approximately 334 MB model VRAM allocation.
- NVIDIA sample showed 910 MiB free VRAM and 0% utilization at the instant of inventory capture; GPU utilization is an instantaneous sample and does not contradict a prior/nearby model placement report.
- `qwen3.5:9b` and `qwen2.5:14b` were installed but not running at capture time.

This confirms that Vulkan/GPU participation is present but limited. It does not establish a speedup or coding-quality advantage. The 4B model is a candidate for the first controlled benchmark; 9B is the comparison candidate.

## Procedure

From the repository root:

    python scripts/ollama_diagnostics.py --output data/benchmarks/ollama-inventory.json

The inventory command is read-only: no text generation, model download, deletion, or configuration change.

After reviewing the inventory, run the opt-in generation task for each installed candidate:

    python scripts/ollama_diagnostics.py --benchmark --model frob/qwen3.5-instruct:4b --output data/benchmarks/exp-0001-qwen3.5-instruct-4b.json

    python scripts/ollama_diagnostics.py --benchmark --model qwen3.5:9b --output data/benchmarks/exp-0001-qwen3.5-9b.json

Each command sends one fixed coding prompt to the selected installed model. No model is downloaded or removed. Ollama is asked to keep the model loaded for five minutes after the request. Run them sequentially, not concurrently.

## Initial smoke benchmark results (2026-12-13)

Both commands completed successfully using the same fixed prompt, `temperature=0`, `seed=42`, and `num_predict=256`. These are single-run smoke measurements, not statistically stable performance results.

| Metric | `frob/qwen3.5-instruct:4b` | `qwen3.5:9b` |
|---|---:|---:|
| Wall time | 23.168 s | 45.689 s |
| Model load | 3.751 s | 3.220 s |
| Prompt tokens | 89 | 87 |
| Prompt evaluation | 2.918 s | 5.202 s |
| Generated tokens | 189 | 256 |
| Generation time | 16.492 s | 37.262 s |
| Generation speed | 11.46 tokens/s | 6.87 tokens/s |
| Done reason | `stop` | `length` |
| Returned `response` | Non-empty Python function | Empty string |
| CPU/GPU placement after run | 90% / 10% | 94% / 6% |

The 4B run returned an implementation of `normalize_path_parts` at 11.46 tokens/s. Manual review found an edge-case correctness bug: its `if stack: stack.pop()` branch removes a previously preserved leading `..`. For example, input parts `["..", ".."]` incorrectly collapses to `.` instead of preserving `../..`. No unit tests were run during the benchmark. Treat the 4B output as a failed correctness sample despite its higher throughput. In this one run it generated tokens about 1.67x faster than 9B.

The 9B run reached the 256-token generation limit (`done_reason=length`) and its API `response` field was empty. This does not prove the model failed the coding task: the current diagnostic script records only `response` and does not record whether Ollama returned a separate `thinking` field. A follow-up instrumentation change records whether thinking exists and its character count, without persisting the thinking text. Re-run the 9B smoke test after pulling that change before drawing a quality conclusion.

GPU placement remains limited on this 2 GiB MX330: Ollama reported 90% CPU / 10% GPU for 4B and 94% CPU / 6% GPU for 9B. These percentages describe placement, not measured GPU speedup.


## 9B output-field recheck (2026-12-13)

After pulling the instrumentation update, the 9B smoke benchmark was repeated with the same 256-token cap:

| Metric | Recheck |
|---|---:|
| Wall time | 44.279 s |
| Model load | 3.254 s |
| Prompt tokens | 87 |
| Prompt evaluation | 5.198 s |
| Generated tokens | 256 |
| Generation time | 35.822 s |
| Generation speed | 7.15 tokens/s |
| Done reason | `length` |
| Thinking present | Yes |
| Thinking characters | 927 |
| Response characters | 0 |
| CPU/GPU placement after run | 94% / 6% |
| GPU VRAM used after run | 1,265 MiB of 2,048 MiB |
| GPU temperature after run | 67 C |

This confirms that Ollama returned a non-empty `thinking` field while the final `response` field remained empty. Generation stopped at the configured 256-token limit. This is consistent with the token budget being exhausted before a final answer was produced, but this single result does not establish exactly how the model allocates tokens internally. Do not treat the empty final response as evidence that the model cannot solve the coding task.

The initial inventory in this report showed the 4B model still loaded from the previous run because its five-minute keep-alive period had not expired. The post-benchmark `ollama ps` sample showed the 9B model at 94% CPU / 6% GPU. The latter is the relevant post-run placement observation for this recheck.

### Extended-token recheck

The diagnostic script now accepts `--num-predict`; its default remains 256 to preserve the original smoke-test behavior. Run a controlled follow-up with a larger generation budget:

    python scripts/ollama_diagnostics.py --benchmark --model qwen3.5:9b --num-predict 1024 --output data/benchmarks/exp-0001-qwen3.5-9b-1024.json

Review `done_reason`, `thinking_present`, `thinking_characters`, `response_characters`, `generated_tokens`, and `tokens_per_second`. Do not publish or commit the raw JSON report. The extended-token run is intended to establish whether the model reaches a final response; functional correctness still requires reviewing and testing the returned code.

### Extended-token recheck (1,024 tokens)

The user ran the extended-token benchmark after pulling the configurable `--num-predict` update. Python syntax compilation completed without error, and the benchmark report was written successfully. The summarized result:

| Metric | 1,024-token recheck |
|---|---:|
| Wall time | 153.674 s |
| Generated tokens | 1,024 |
| Generation speed | 6.68 tokens/s |
| Done reason | `length` |
| Thinking present | Yes |
| Thinking characters | 3,655 |
| Response characters | 0 |
| Returned `response` | Empty string |

The larger token budget did not resolve the missing final response: generation again stopped at the configured limit, with a populated thinking field and an empty response field. This establishes the observed API output behavior for these two runs, not the underlying cause. Possible areas for a subsequent controlled diagnosis include the model's chat/template behavior, the exact Ollama API response format, and client/server compatibility. These remain hypotheses, not confirmed causes.

Do not infer that the model cannot code from this benchmark alone. The fixed smoke prompt and missing final response mean no usable code was returned for functional evaluation. Before changing Ollama versions, model templates, or GPU settings, inspect the exact raw API response shape and model metadata/template in a separate diagnostic that does not persist private thinking text. Keep the raw benchmark JSON ignored and do not commit it.


## CLI and model-template inspection (2026-12-15)

After the 1,024-token recheck, the user inspected the local Ollama CLI and the model's generated Modelfile:

- `ollama --version` reported CLI version `0.40.22`.
- The earlier inventory recorded API/server version `0.40.21`; the new terminal output did not independently re-check the server version. Preserve this distinction rather than assuming the client/server mismatch has been resolved.
- `ollama show qwen3.5:9b --modelfile` reported:
  - `TEMPLATE {{ .Prompt }}`
  - `RENDERER qwen3.5`
  - `PARSER qwen3.5`
  - Default model parameters: `top_p 0.95`, `presence_penalty 1.5`, `temperature 1`, and `top_k 20`.

The Modelfile output exposes a simple prompt template together with Qwen-specific renderer and parser components. This is a useful diagnostic lead because the benchmark uses the generate API and observed a populated `thinking` field but an empty `response` field. It does not, by itself, establish a template defect or explain why the final response is absent. The benchmark explicitly supplies `temperature=0`, so the Modelfile's default temperature should not be assumed to be the effective benchmark temperature.

The local blob paths and full embedded license text from the command output are intentionally not copied into this report. Next diagnosis should capture a redacted structural summary of the exact `/api/generate` response (field names, types, lengths, `done`, `done_reason`, and relevant timing/token metadata) without storing or displaying private thinking content. Also record the server version from the running service separately. Do not modify the model template or upgrade Ollama until this evidence is collected.

## Measurements to review

- Exact model identity and size; Ollama client/server version.
- CPU, available RAM, swap, GPU memory and utilization.
- Model placement reported by `ollama ps` and `/api/ps`.
- Model load time, prompt evaluation time, generation time, token counts, and tokens/second.
- Whether the generated function satisfies the task; this requires code review and tests.
- Stability, temperature, and resource pressure during generation.

A single prompt is only a smoke benchmark. It is not enough to select a production coding model or claim parity with a larger model.

## Version mismatch follow-up

The CLI warning indicates a client/server version discrepancy (0.40.22 client versus 0.40.21 API/server). Record package versions and service executable path before changing or reinstalling anything. Do not upgrade or alter the Ollama installation until the benchmark is complete unless a reproducible compatibility failure is found.

## Safety and privacy

Reports are written under `data/`, which is ignored by Git. Inspect and redact machine-specific details before sharing. Do not commit raw diagnostic reports by default. The checked-in experiment record contains a summarized inventory only.

## Current outcome

Inventory, initial smoke benchmarks, and both 256-token and 1,024-token 9B output-field rechecks are complete. The 4B run returned code at 11.46 tokens/s, with a correctness bug found in manual review. The 9B 256-token run generated at 7.15 tokens/s and returned no final response; the 1,024-token run generated at 6.68 tokens/s, populated a 3,655-character thinking field, and again returned no final response before reaching the token limit. The larger budget did not resolve the observed output behavior. The underlying cause remains undiagnosed; inspect API response/template behavior before changing Ollama configuration. Functional correctness tests remain pending. No final model selection has been made.


## API response-shape probe (2026-12-15)

A new diagnostic, `scripts/ollama_api_probe.py`, was added after the 1,024-token run continued to return an empty final `response`. It performs two short, sequential requests to the same installed model: one through `/api/generate` and one through `/api/chat`.

The probe reports only structural metadata:
- Ollama server version and local package/CLI version summaries.
- Top-level response field names and field types.
- Whether `response`, `message.content`, and the separate `thinking` fields are present, plus character counts.
- Completion flags/reasons and token/timing counters.

It deliberately does not print or persist generated text or private thinking content. It uses a short fixed prompt, deterministic options, and a default `num_predict` of 64. The requests may load the selected model into memory and keep it resident for five minutes; they do not download models or alter Ollama configuration.

Run after pulling the commit:

    python -m py_compile scripts/ollama_api_probe.py
    python scripts/ollama_api_probe.py --model qwen3.5:9b

Send the complete structural JSON output for analysis. Do not include raw model text, private thinking, or local blob paths. The result will help distinguish whether the empty final field is specific to the generate endpoint or also occurs through chat. This is a diagnostic comparison, not yet a confirmed root cause.


## Baseline API probe result (2026-12-15)

The user ran `scripts/ollama_api_probe.py --model qwen3.5:9b` after syncing commit `9c5bd41` and compiling the script successfully.

Environment observed during this probe:

- Ollama CLI: `0.40.22`
- Arch packages: `ollama 0.40.22-2` and `ollama-vulkan 0.40.22-2`
- Running API server: `0.40.22`

Both endpoints were called with `num_predict=64`, `temperature=0`, and `seed=42`, without an explicit thinking-control field:

| Metric | Generate | Chat |
|---|---:|---:|
| Done | true | true |
| Done reason | `length` | `length` |
| Generated tokens | 64 | 64 |
| Thinking present | Yes | Yes |
| Thinking characters | 283 | 283 |
| Final response/content characters | 0 | 0 |

Generate returned `response=""` and `thinking` with 283 characters. Chat returned `message.content=""` and `message.thinking` with 283 characters. Both requests exhausted the 64-token cap. Therefore this run confirms the same output split on both endpoints under the default thinking behavior, but it does not establish an endpoint parser defect.

### Evidence-based next hypothesis: explicitly disable thinking

Current Ollama thinking documentation describes a top-level `think` request field for both `/api/generate` and `/api/chat`. It also describes `/api/show` metadata as the way to inspect supported thinking values and defaults. A reported Qwen 3.5 issue describes a specific asymmetry in which `think:false` was ignored by Generate while Chat honored it; this report is a diagnostic lead, not proof that the same behavior exists in this installed Ollama build.

References:
- Ollama thinking documentation: https://github.com/ollama/ollama/blob/main/docs/capabilities/thinking.mdx
- Ollama API parameter documentation: https://github.com/ollama/ollama/blob/main/docs/api.md
- Qwen 3.5 Generate/Chat `think:false` issue report: https://github.com/ollama/ollama/issues/14793

The probe has been updated to:
1. Call `/api/show` and report only model capabilities and thinking metadata.
2. Send top-level `"think": false` to both Generate and Chat.
3. Continue reporting only response structure and field lengths, never model text or private thinking.

Run the updated probe after pulling the latest commit:

    python -m py_compile scripts/ollama_api_probe.py
    python scripts/ollama_api_probe.py --model qwen3.5:9b

Interpretation:
- If Chat returns non-empty content and Generate remains empty, the endpoint asymmetry hypothesis gains support for this exact local build.
- If both return content, disabling thinking resolves the empty-final-field behavior for this short probe; a separate coding task benchmark is still required.
- If both remain empty with `done_reason=length`, inspect `/api/show` metadata and consider whether this model/build honors the control.
- If `/api/show` omits thinking metadata, record that fact; do not infer unsupported behavior solely from omission.

No model template, package version, GPU setting, or Modelfile has been changed. The probe is a controlled diagnostic and its results must be recorded before selecting a workaround.


## Explicit thinking-control probe (2026-12-15)

The user pulled commit `bd6fcdf`, compiled `scripts/ollama_api_probe.py` successfully, and ran the updated probe against `qwen3.5:9b`.

Environment observed:
- Ollama CLI: `0.40.22`
- Arch packages: `ollama 0.40.22-2`, `ollama-vulkan 0.40.22-2`
- Ollama API/server: `0.40.22`
- Model installed: yes
- Model capabilities: completion, vision, tools, thinking
- Thinking metadata: supported values `false` and `true`; default `true`

Both endpoints were called with explicit top-level `think: false`, deterministic generation settings, and a 64-token cap:

| Metric | `/api/generate` | `/api/chat` |
|---|---:|---:|
| Done | true | true |
| Done reason | `stop` | `stop` |
| Prompt tokens | 22 | 22 |
| Generated tokens | 2 | 2 |
| Prompt evaluation | 0.658 s | 0.339 s |
| Generation evaluation | 0.142 s | 0.143 s |
| Final response/content | Present, 2 characters | Present, 2 characters |
| Thinking field | Absent | Absent |

### Conclusion

For this installed model and Ollama build, explicitly setting `think: false` on both endpoints produced a short final answer and no separate thinking output. This resolves the immediate empty-final-response blocker observed in the earlier default-thinking probes. It does not prove that thinking should be disabled for every task: the application should make this a deliberate per-request policy, with the ability to enable thinking for tasks that benefit from it.

The API probe is a smoke test, not a coding-quality benchmark. Do not spend more time extending this investigation unless a concrete application task exposes a reproducible failure. Keep the result as a regression reference.

## Development focus and experiment exit policy (2026-12-15)

The project priority is to build the usable application, not to maximize the number of diagnostic experiments. Experiments must answer a decision that blocks implementation or validate a user-visible capability.

Working policy:
1. Prefer implementing a thin, end-to-end vertical slice over building broad infrastructure or repeatedly tuning isolated benchmarks.
2. Time-box exploratory diagnostics. Once a blocker is understood well enough to choose a safe implementation, record the evidence and proceed.
3. Keep limits configurable and choose practical defaults that permit useful work. For example, if a default limit of 500 causes unnecessary truncation, consider 750 after checking resource and safety implications; do not preserve a restrictive value merely because it was convenient for an early test.
4. Distinguish soft defaults from hard safety limits. Increase ordinary output, context, retry, or iteration budgets when the workflow needs them, but retain explicit ceilings, timeouts, cancellation, permission checks, and resource safeguards.
5. Add targeted tests for critical behavior and regressions. Do not require exhaustive testing or perfect benchmark scores before moving to the next milestone.
6. Record unresolved risks and defer non-blocking optimization. Revisit them when measurements or real usage show they matter.
7. Every implementation increment should leave the repository in a coherent, documented state and move the roadmap toward a runnable assistant.

The immediate next engineering priority is to begin the programming knowledge catalog and the first minimal RAG-backed coding workflow. Final model ranking and extensive benchmark comparisons remain deferred, not abandoned.
