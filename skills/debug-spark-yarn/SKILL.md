---
name: debug-spark-yarn
description: Diagnose YARN-hosted Spark applications through read-only ResourceManager, Spark REST, and ApplicationMaster log requests. Use when given a YARN application ID or tracking URL and asked to explain a running, failed, killed, or stalled Spark application.
---

# Debug Spark on YARN

[English](SKILL.md) | [中文](SKILL.zh-CN.md)

Use the bundled standard-library CLI to gather bounded evidence from a YARN ResourceManager and, when available, the Spark UI and ApplicationMaster logs.

## Required Inputs

Collect both before querying:

1. A YARN application ID such as `application_1700000000000_0042`, or a YARN UI URL containing it.
2. One or more ResourceManager web endpoints supplied by the user or environment.

Never guess a ResourceManager. Configure endpoints explicitly with repeated or comma-separated `--rm` values, or with the comma-separated `YARN_RESOURCE_MANAGERS` environment variable.

## Run the Diagnostic

From this Skill directory:

```bash
python3 scripts/query_yarn_app.py \
  --app application_1700000000000_0042 \
  --rm rm-a.example.test:8088 \
  --rm https://rm-b.example.test:8090 \
  --timeout 10
```

For environment-based HA configuration:

```bash
export YARN_RESOURCE_MANAGERS="rm-a.example.test:8088,https://rm-b.example.test:8090"
python3 scripts/query_yarn_app.py --app application_1700000000000_0042
```

The CLI probes configured endpoints in order. Every request uses `--timeout`. It performs only HTTP GET requests over `http` or `https`, including cluster-returned tracking and AM log URLs.

## Investigation Sequence

1. Resolve the application ID and probe the explicitly configured ResourceManagers.
2. Read the application summary: state, final status, diagnostics, progress, elapsed time, tracking URL, and AM log URL.
3. For a `RUNNING` application, inspect Spark jobs and active stages. Identify incomplete tasks, repeated failures, the active operation, and whether progress is moving.
4. For a completed, `FAILED`, or `KILLED` application, inspect diagnostics and the bounded AM `stdout` and `stderr` excerpts. Prefer the final complete traceback or exception chain.
5. Correlate YARN state, Spark execution state, and log evidence. Do not infer a root cause from an exit code alone.

If Spark REST is unavailable after an application finishes, use retained or aggregated AM logs. If logs are no longer retained, state that evidence is unavailable instead of inventing a cause.

See [references/diagnostic-guide.md](references/diagnostic-guide.md) for interpretation guidance.

## Required Output

Report:

- **Failure stage:** submission, resource allocation, a named Spark job/stage, executor work, output commit, or shutdown.
- **Exception type:** the final concrete exception when available.
- **Evidence:** relevant state fields, job/stage counters, and a short redacted log excerpt.
- **Next step:** one bounded verification or corrective action.
- **Unknowns:** missing logs, inaccessible APIs, retention gaps, or ambiguous evidence.

Distinguish confirmed facts from hypotheses. Do not paste an entire application response or full log.

## Related Skills

- Job succeeded but counts, grain, null keys, or joins look wrong: `investigate-data-quality`.
- Static pipeline/code review of a proposed fix: `review-data-pipeline`.
- Plan a bounded historical repair after the cause is known: `plan-safe-backfill`.
- Production change request for the fix: `prepare-production-data-change`.

## Safety

This workflow is read-only. Do not kill applications, change queues, alter cluster configuration, restart services, or submit jobs. Use only ResourceManagers explicitly supplied by the user or `YARN_RESOURCE_MANAGERS`; the CLI has no built-in cluster endpoints. Treat tracking URLs and logs as sensitive: they may contain usernames, tokens, connection strings, SQL text, paths, and data values. Keep output bounded, rely on the CLI's baseline redaction, and manually remove any remaining sensitive or proprietary content before sharing. Do not bypass authentication or network controls.
