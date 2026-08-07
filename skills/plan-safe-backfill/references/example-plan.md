# Example: Seven-Day Order Fact Backfill

This fictional example repairs seven UTC partitions of `analytics.fact_orders_daily` and recomputes two dependent aggregates. It is a plan only; it does not authorize or perform any write.

## Scope

- **Root dataset:** `analytics.fact_orders_daily`
- **Grain and key:** one row per `order_id` per `order_date`; expected key is (`order_date`, `order_id`)
- **Affected partitions:** `order_date=2026-07-01` through `order_date=2026-07-07`, inclusive
- **Business time zone:** UTC; all seven partitions are complete calendar days with no partial-day boundary
- **Cause:** fictional tax-allocation logic in version `abc1234` assigned some discounts to the wrong line group
- **Fixed version:** immutable fictional version `def5678`
- **Write semantics:** partition-scoped `overwrite` for the root and both downstream datasets
- **Downstream cascade:**
  1. `analytics.order_revenue_daily`, partitioned by `order_date`
  2. `analytics.customer_order_summary_daily`, partitioned by `order_date`
- **Excluded:** partitions before 2026-07-01 and after 2026-07-07; all unrelated datasets
- **Idempotency:** expected only if each write replaces exactly one listed partition from immutable inputs and version `def5678`; this must be demonstrated by repeating the canary in non-published staging output
- **Retention:** source events, logs, and restorable snapshots must remain available through completion; actual expiration times are unknown and block execution
- **Resources and concurrency:** actual size and cost are unknown. Start with one root partition, allow only one publishing batch at a time, and do not overlap a normal writer for the same partition
- **Unresolved gates:** confirm source retention, snapshot availability, dependency completeness, expected historical schema, resource estimate, validation tolerances, owners, and consumer acceptance

## Order

1. Resolve the exact seven root partitions and verify immutable version `def5678`.
2. Capture root and downstream baselines for all seven partitions plus a known-good control partition, `2026-06-30`.
3. Compute and validate the root canary, `analytics.fact_orders_daily/order_date=2026-07-01`, without publishing.
4. After canary approval, publish only the root canary if the write remains reversible.
5. Validate the published root canary.
6. Recompute and validate `analytics.order_revenue_daily/order_date=2026-07-01`.
7. Recompute and validate `analytics.customer_order_summary_daily/order_date=2026-07-01`.
8. Advance root partitions `2026-07-02` through `2026-07-07` in approved batches.
9. After each root batch passes, process `analytics.order_revenue_daily` for the same dates, validate it, then process `analytics.customer_order_summary_daily`.
10. Run final seven-day reconciliation and obtain consumer acceptance.

No downstream partition advances before its corresponding root partition passes validation.

## Dry-Run

The dry run is non-publishing and must report:

- exactly 21 intended dataset-partitions: seven partitions across three datasets;
- dependency edges and the order shown above;
- bad version `abc1234`, fixed version `def5678`, historical schema, and relevant configuration versions;
- `overwrite` intent constrained to the listed `order_date` values;
- source availability and snapshot status for every partition;
- bounded row, byte, file, runtime, and cost estimates from metadata or samples;
- overlapping writers or scheduled work for the same dataset-partitions;
- validation checks, tolerances, stop conditions, and rollback assets;
- any difference between expected and resolved scope.

The dry run must not replace, append, merge, delete, or publish data. Any unexpected dataset, partition, code version, or write semantic fails the dry run.

## Execution Batches

- **Canary:** root partition `2026-07-01`, followed by the same-date downstream partitions one layer at a time.
- **Control:** recompute `2026-06-30` only in isolated non-published output and confirm the fixed version does not change unaffected business totals beyond approved tolerance.
- **Batch 1:** `2026-07-02` and `2026-07-03`.
- **Batch 2:** `2026-07-04` and `2026-07-05`.
- **Batch 3:** `2026-07-06` and `2026-07-07`.
- **Concurrency:** one publishing batch at a time; within a batch, parallelism remains unknown until resource review approves a limit.
- **Retries:** retry only the failed dataset-partition. Before retrying, verify whether the prior write committed. Never widen the partition predicate.
- **Promotion:** each batch requires recorded root validation, then first aggregate validation, then second aggregate validation before the next batch.

This document intentionally provides no execution command. If execution is requested, present the resolved dry-run scope first and wait for review. Obtain fresh, explicit confirmation immediately before any write that lacks a tested rollback path.

## Validation

Capture the same checks before and after each batch:

- exactly one row per (`order_date`, `order_id`) in the root;
- no null `order_id` or `order_date`;
- source-to-root order completeness within an approved late-arrival rule;
- reconciliation of order count, item quantity, gross amount, discount amount, tax amount, and net amount;
- the accounting identity agreed by the data owner, with an explicit numeric tolerance;
- unchanged schema and compatible column types;
- `analytics.order_revenue_daily` totals equal approved root rollups for each date;
- `analytics.customer_order_summary_daily` totals reconcile to the root at its declared grain;
- canary comparison against baseline and the `2026-06-30` control;
- final seven-day reconciliation and consumer acceptance.

All tolerances and pass/fail owners are unknown until supplied. A check without an approved tolerance is not permission to continue.

## Monitoring

- Record dataset, partition, version, batch identifier, state, start/end time, retry count, and validation result.
- Observe progress and errors continuously during a batch and review data-quality checks before promotion.
- Track runtime, queued work, compute, memory, I/O, temporary storage, and published storage growth against approved limits.
- Watch for a concurrent writer touching any listed partition.
- Monitor freshness and the six reconciled business measures after each publish.
- Assign one operator and one data-validation owner before execution; both are currently unknown.

## Stop Conditions

Stop the current batch and do not begin downstream or later partitions if:

- resolved scope includes an unlisted dataset or partition;
- version `def5678` or required historical configuration cannot be proven;
- source input, logs, or rollback assets are missing or near expiration;
- grain, uniqueness, null, completeness, schema, or amount checks fail tolerance;
- a concurrent writer targets the same partition;
- duplicate rows increase after a retry;
- runtime, failures, resource usage, or cost exceed approved thresholds;
- a partial commit cannot be classified;
- rollback capability is lost; or
- either assigned owner requests a stop.

## Rollback

Before publishing, create or identify a restorable version for each of the 21 dataset-partitions and test restoration on isolated output.

If a published batch fails validation:

1. Freeze later batches and prevent downstream promotion.
2. Restore in reverse dependency order:
   `analytics.customer_order_summary_daily`,
   `analytics.order_revenue_daily`,
   then `analytics.fact_orders_daily`.
3. Restore only partitions from the failed batch.
4. Repeat grain, uniqueness, completeness, schema, and measure reconciliation against the pre-backfill baseline.
5. Record the cause, restored versions, evidence, and decision to resume or abandon.

Rollback owner and maximum recovery time are unknown and block execution. If any partition has no tested restorable artifact, its overwrite is irreversible and requires explicit confirmation naming the dataset, partition range, `overwrite` semantic, and version `def5678` immediately before that write.
