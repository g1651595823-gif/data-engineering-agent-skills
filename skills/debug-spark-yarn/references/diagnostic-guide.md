# Spark on YARN Diagnostic Guide

Use this guide after collecting evidence with the bundled read-only CLI. It provides portable interpretation rules, not vendor-specific root-cause templates.

## Trust Boundary

Every outbound request must use `http://` or `https://`. ResourceManager candidates may be `host:port` (treated as `http://`) or full http(s) URLs. Cluster-returned `trackingUrl` and `amContainerLogs` values that use another scheme are rejected. The CLI never follows non-HTTP schemes such as `file://`. For a `RUNNING` application whose `trackingUrl` is missing or non-http(s), the CLI records the Spark UI as unavailable and falls back to bounded AM logs instead of aborting the investigation.

## Evidence Priority

Prefer evidence in this order:

1. The final complete traceback or nested exception chain from AM logs.
2. YARN diagnostics with a specific exception, signal, or container reason.
3. Spark job and stage counters from a running application's REST API.
4. Generic final status or process exit code.

An exit code confirms termination, not the cause. A stage name suggests where work is happening, not why it is slow or failed.

## Application States

### RUNNING

Inspect jobs and active stages before requesting logs. Record:

- active job and stage names;
- completed, active, failed, and total task counts;
- whether counters change between observations;
- input, shuffle, and output indicators when exposed;
- executor loss or repeated task failures in available diagnostics.

A stage with incomplete tasks may be computing normally, waiting on stragglers, retrying failures, blocked on external I/O, or starved of resources. Distinguish these with counter changes and concrete errors. Do not label an application "stuck" from a single snapshot.

### FINISHED with SUCCEEDED

Confirm the final status and expected output separately. YARN success shows that the application exited successfully; it does not prove output completeness, data quality, or downstream availability.

### FINISHED with FAILED, FAILED, or KILLED

Start with `diagnostics`, then inspect bounded AM `stdout` and `stderr`. Locate the final complete traceback or `Caused by` chain because earlier exceptions may belong to retried work. Identify the first actionable application frame and the terminal exception.

For killed applications, distinguish an explicit user or scheduler action from resource enforcement, timeout, node loss, or shutdown. Report only the reason supported by diagnostics or logs.

## Common Evidence Patterns

### Python traceback

Use the final `Traceback (most recent call last):` block. Report the deepest relevant application frame, terminal exception class, message, and any preceding cause relationship.

### JVM exception chain

Read from the outer exception through the final meaningful `Caused by` entry. Repeated wrapper exceptions such as task, stage, or job aborts often describe propagation rather than the initiating failure.

### Out-of-memory or container termination

Separate:

- JVM heap exhaustion;
- Python worker memory failure;
- YARN physical or virtual memory enforcement;
- executor loss without a proven memory cause.

Recommend configuration changes only after identifying which limit was exceeded and on which process.

### Task retries and stage failure

Report the failing stage, task attempt pattern, and underlying exception. Multiple task failures can indicate deterministic bad input, a code defect, an unavailable dependency, or an unhealthy executor. Do not assume data skew solely from retries.

### Slow or apparently stalled execution

Compare at least two bounded observations when possible. Check whether completed task counts, input/output counters, or active stages change. Potential causes such as skew, shuffle pressure, external I/O, resource starvation, and garbage collection remain hypotheses until supported by metrics or logs.

## Reporting Template

```text
Application:
State / final status:

Failure stage:
Exception type:
Evidence:
- ...

Next step:
Unknowns:
```

Keep excerpts short. Redact credentials, tokens, connection strings, personal data, proprietary hostnames, SQL literals, and sensitive paths. If retention or permissions prevent access, state exactly which evidence could not be obtained.

## Limits

The CLI depends on reachable standard YARN ResourceManager REST endpoints, a Spark REST endpoint exposed through the tracking URL for running applications, and retained ApplicationMaster logs. Authentication mechanisms, TLS trust, proxies, log aggregation backends, and API variations are cluster-specific. The CLI does not modify applications or cluster state and does not bypass those controls.
