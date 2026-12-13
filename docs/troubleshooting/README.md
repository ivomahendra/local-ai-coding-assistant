# Troubleshooting Knowledge Base

Use this directory for reproducible problems and verified remedies.

## Rules

- Record the symptom, exact error, environment, and reproduction steps.
- Identify the first known failing layer: environment, dependency, application, model runtime, retrieval, or external source.
- Distinguish root cause confirmed by evidence from a likely explanation.
- Include the fix and a verification procedure.
- Include workarounds and their trade-offs.
- Link related experiment IDs and commits.
- Keep unresolved problems visible; do not silently mark them fixed.

## Status values

- `open`: not resolved.
- `investigating`: evidence gathering is in progress.
- `workaround`: usable workaround exists, root cause may remain.
- `verified-fixed`: fix passed the stated verification procedure.
- `wont-fix`: intentionally not addressed, with rationale.

## Entry template

```markdown
# ISSUE-NNNN: Short symptom

- Status:
- First observed:
- Environment:
- Related experiment:
- Related commit:

## Symptom

## Error / Logs
Sanitized excerpts only.

## Reproduction

## Investigation
Confirmed facts and hypotheses, clearly separated.

## Root cause

## Resolution / Workaround

## Verification
Exact checks and their results.

## Remaining risks
```
