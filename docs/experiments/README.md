# Experiment Log

Record meaningful experiments here, including unsuccessful attempts.

## Rules

1. Give each experiment a stable ID, for example `EXP-0001`.
2. Record the exact environment, versions, configuration, and command used.
3. State the hypothesis before interpreting the result.
4. Preserve relevant logs or a concise, reproducible excerpt; remove secrets and personal data.
5. Separate observed facts from suspected causes.
6. Record measurements, not impressions alone.
7. Mark the outcome as `success`, `failed`, `inconclusive`, or `blocked`.
8. Link the related code commit, issue, benchmark, and troubleshooting note when applicable.
9. Never describe an untested fix as verified.
10. Do not overwrite old experiment records; add a follow-up experiment.

## Experiment template

Copy this template into a new file named `EXP-NNNN-short-description.md`.

```markdown
# EXP-NNNN: Short title

- Date:
- Status: planned | running | success | failed | inconclusive | blocked
- Related phase:
- Related commit:

## Objective

## Environment
- OS:
- Hardware:
- Runtime and versions:
- Model and quantization:
- Relevant configuration:

## Hypothesis

## Procedure
Exact commands and steps.

## Observations
Include measured results and sanitized log excerpts.

## Analysis
Separate confirmed causes from hypotheses.

## Outcome
What worked, what failed, and what remains unknown.

## Follow-up
Next experiment or action.
```

## Initial experiment backlog

- EXP-0001: Establish Ollama baseline for the currently installed Qwen3.5 9B model.
- EXP-0002: Measure repeatable CPU/GPU memory and inference behavior.
- EXP-0003: Compare coding task quality before selecting another local model.

These are planned experiments, not completed tests.
