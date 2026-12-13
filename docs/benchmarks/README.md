# Benchmark Records

Benchmarks must be repeatable and compare systems on the same task, workspace, constraints, and acceptance criteria.

## Required measurements

- Task identifier and exact prompt/specification.
- Model name, tag, quantization, runtime version, and context configuration.
- Hardware and relevant system state.
- Functional correctness and acceptance-test results.
- Build and test pass/fail details.
- Number of tool calls and repair iterations.
- Wall-clock duration and, where available, token throughput.
- Peak RAM and VRAM, plus thermal or stability observations.
- Human corrections required.

## Scoring direction

The project benchmark will track:

- Functional accuracy: 25%
- Build and test success: 25%
- Architecture and code quality: 20%
- Visual and responsive quality: 20%
- Efficiency and stability: 10%

Scores are meaningful only when supported by a fixed task set and evidence. The DeepSeek-R1 32B comparison is a target baseline for evaluation, not a claim of equivalent general capability.

## Status

No model comparison benchmark has been run as part of this foundation commit.
