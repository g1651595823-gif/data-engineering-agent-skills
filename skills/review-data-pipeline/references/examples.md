# Data Pipeline Review Examples

<!-- markdownlint-disable MD024 -->

These examples use fictional datasets and repository paths. They demonstrate evidence-backed findings and the required output structure.

## Example 1: Join Amplification

Review point: merge base `abc123` to head `def456`.

### Findings

#### [Critical] Non-unique status rows multiply order amounts

- Location: `pipelines/orders/fact_orders_daily.sql:28-35` — `latest_status` join
- Impact: Daily order counts and revenue can be overstated, producing materially incorrect data in `analytics.fact_orders_daily`.
- Evidence: The diff joins `raw.order_events` to `staging.order_status_history` on `order_id`, while the unchanged status model retains every status transition and exposes no uniqueness constraint on `order_id`. The final aggregation sums `order_amount` after this join, so an order with three status rows contributes its amount three times.
- Recommendation: Reduce status history to one deterministic row per `order_id` before the join, for example with `ROW_NUMBER()` ordered by `status_at DESC` and a stable tie-breaker; add a uniqueness test for the reduced relation.
- Confidence: High

#### [Major] Output date uses a different time zone from the input window

- Location: `pipelines/orders/fact_orders_daily.sql:9-16` — source filter and `order_date`
- Impact: Orders near midnight can be written to the wrong daily partition or omitted from both adjacent runs.
- Evidence: The diff filters UTC `event_at` using UTC day boundaries but derives `order_date` after converting `event_at` to `America/New_York`. The write partitions by `order_date`, and no adjacent UTC input window is read.
- Recommendation: Derive UTC input bounds from the target business-date interval, read the full corresponding range, and filter the converted business date before writing.
- Confidence: High

### Open Questions

- Is `status_at` unique within an order? If not, which immutable column should break ties deterministically?

### Patch Summary

- Adds a daily order fact transformation.
- Enriches order events with the latest order status.
- Aggregates order count and amount by business date and channel.

### Validation Plan

- [ ] For one bounded date, compare distinct `order_id` counts before and after the status join.
- [ ] Assert one row per `order_id` in the reduced status relation.
- [ ] Reconcile total `order_amount` from accepted source orders to the fact output.
- [ ] Test events immediately before and after both UTC and business-day boundaries.
- [ ] Confirm the execution plan prunes input partitions.

### Residual Risks

- Repository evidence does not show the expected treatment of canceled orders.
- Runtime key distribution is unavailable, so skew should be observed during the bounded test.

### Recommendation

Do not merge

## Example 2: Non-Idempotent Rerun

Review point: commit `789abcd`.

### Findings

#### [Major] Retry appends the same daily result again

- Location: `jobs/orders/write_fact_orders.py:72-81` — `write_daily_orders`
- Impact: Retrying a successful or partially acknowledged run can duplicate every row for the target date.
- Evidence: The diff changes the write mode from partition overwrite to append while processing a fixed `run_date`. No merge key, pre-delete, run identifier, or downstream deduplication is present in the writer or its callers.
- Recommendation: Restore atomic overwrite for only the target partition, or use a merge keyed by the documented output key; add a test that executes the same fixture twice and compares outputs.
- Confidence: High

### Open Questions

None.

### Patch Summary

- Refactors the daily order writer.
- Changes the target write mode from partition overwrite to append.
- Keeps the job scoped to one `run_date`.

### Validation Plan

- [ ] Run the same small fixture twice in an isolated target and verify identical contents.
- [ ] Confirm only the requested partition is replaced or merged.
- [ ] Compare row count and key uniqueness before and after the second run.

### Residual Risks

- Atomicity under process interruption is not covered by the existing test suite.

### Recommendation

Merge after fixes

## Example 3: No Evidence-Backed Defect

Review point: base `v1.4.0` to head `feature/order-channel`.

### Findings

No findings.

### Open Questions

None.

### Patch Summary

- Adds `sales_channel` to the order fact schema.
- Maps the field from `raw.order_events`.
- Updates the aggregation grain and schema test.

### Validation Plan

- [ ] Run the changed schema and transformation tests.
- [ ] For one bounded partition, verify the old total amount equals the sum across new channel values.
- [ ] Check null and unknown channel rates against an agreed threshold.
- [ ] Confirm one row per documented composite key in `analytics.fact_orders_daily`.

### Residual Risks

- The diff does not include production distributions for `sales_channel`.
- Downstream consumers outside this repository may still assume the previous grain.

### Recommendation

Merge

## Example of an Unsupported Concern

Do not write:

> `[Major] The join will probably be skewed.`

The diff alone does not establish key distribution. If no statistics, tests, or repository documentation show skew, put the concern in `Open Questions` or propose a bounded runtime check:

> Is `customer_id` heavily concentrated in the reviewed interval? If unknown, inspect partition-scoped key frequencies before selecting a join strategy.
