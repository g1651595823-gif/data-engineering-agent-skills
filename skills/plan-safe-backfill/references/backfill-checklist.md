# Safe Backfill Checklist

Use this checklist to turn a backfill request into a bounded, reviewable plan. Record evidence or `unknown`; do not silently fill gaps with defaults.

## 1. Scope and Data Contract

- [ ] Name the root dataset and explain why it is the first output that must change.
- [ ] State what one row represents and identify the business key.
- [ ] Name the partition column and partition format.
- [ ] Record the inclusive partition range and business time zone.
- [ ] Check daylight-saving transitions, partial days, and late-arriving records.
- [ ] Identify affected tenants, regions, event types, or other filters.
- [ ] List explicit exclusions.
- [ ] Estimate the bounded row, byte, file, or task scope without scanning unbounded history.

## 2. Reproducible Code and Configuration

- [ ] Record the immutable version that produced the current data.
- [ ] Record the immutable version proposed for the backfill.
- [ ] Record schema, dependency, feature-flag, reference-data, and configuration versions.
- [ ] Confirm the fixed version can read historical inputs and write the expected historical schema.
- [ ] Preserve enough metadata to reproduce every batch.

## 3. Write Semantics

- [ ] Classify every target as `overwrite`, `append`, or `merge`.
- [ ] For `overwrite`, prove that only listed partitions can be replaced.
- [ ] For `append`, define deterministic duplicate prevention and retry behavior.
- [ ] For `merge`, validate stable match keys and duplicate-source handling.
- [ ] Identify concurrent writers and define exclusion or coordination.
- [ ] Separate computation from publishing when the platform permits it.
- [ ] Identify writes that are destructive or otherwise irreversible.

## 4. Dependency Cascade and Order

- [ ] Enumerate direct and transitive downstream datasets.
- [ ] Record partition mapping at every dependency edge.
- [ ] Identify fan-out, cross-day windows, rolling aggregates, and snapshot dependencies.
- [ ] Mark dependencies that require recomputation and those needing validation only.
- [ ] Record explicit exclusions and their consumer impact.
- [ ] Produce a topological order with validation gates between layers.
- [ ] Confirm that upstream and reference data remain available for the whole cascade.

## 5. Idempotency and Recovery

- [ ] State whether each step is idempotent and provide evidence.
- [ ] Define a stable batch identifier or equivalent completion record.
- [ ] Explain behavior after failure before write, during write, and after commit.
- [ ] Define how partial output is detected and reconciled.
- [ ] Define retry limits and backoff without creating duplicates.
- [ ] Prevent a retry from widening the approved scope.

## 6. Retention and Timing

- [ ] Confirm raw and intermediate inputs remain available.
- [ ] Record late-arrival and correction windows.
- [ ] Record lineage, metadata, and execution-log retention.
- [ ] Record snapshot, version, or backup retention.
- [ ] Calculate the latest safe start and completion times.
- [ ] Preserve required evidence before any retention deadline.

## 7. Resources and Concurrency

- [ ] Estimate compute, memory, I/O, storage, and monetary cost.
- [ ] Define the canary size and later batch size.
- [ ] Set maximum parallelism and rate limits.
- [ ] Identify shared capacity and peak-time restrictions.
- [ ] Check overlap with scheduled runs, maintenance, and other backfills.
- [ ] Define resource saturation thresholds that stop expansion.
- [ ] Assign an operator and an incident or escalation contact.

## 8. Dry-Run

- [ ] Resolve and list the exact datasets and partitions.
- [ ] Resolve code, configuration, and schema versions.
- [ ] Show dependency expansion and topological order.
- [ ] Show intended write semantics without publishing data.
- [ ] Estimate work and resources using bounded metadata or samples.
- [ ] Detect missing inputs, retention gaps, and concurrent writers.
- [ ] Preview validation checks, tolerances, stop conditions, and rollback assets.
- [ ] Obtain review of the dry-run scope before execution planning advances.

## 9. Batching and Promotion

- [ ] Select one affected canary partition.
- [ ] Select a known-good control partition outside the affected interval when useful.
- [ ] Require canary validation before expanding.
- [ ] Define later batch boundaries and checkpoints.
- [ ] Validate the root before starting dependent datasets.
- [ ] Validate each downstream layer before advancing.
- [ ] Make promotion decisions explicit and recorded.

## 10. Validation

- [ ] Capture pre-backfill baselines.
- [ ] Check row grain and business-key uniqueness.
- [ ] Check nulls, duplicates, completeness, and schema compatibility.
- [ ] Reconcile conserved measures such as counts, quantities, or amounts.
- [ ] Compare repaired partitions with a control and expected historical patterns.
- [ ] Validate downstream aggregates and consumer-visible invariants.
- [ ] Define tolerances, query bounds, owner, and pass/fail authority.
- [ ] Retain evidence for every batch.

## 11. Monitoring and Stop Conditions

- [ ] Monitor batch progress, latency, retries, and failures.
- [ ] Monitor compute, memory, I/O, queueing, and storage growth.
- [ ] Monitor freshness, duplicates, nulls, row counts, and conserved measures.
- [ ] Monitor concurrent writers and scheduled workload collisions.
- [ ] Define observation frequency and evidence location.
- [ ] Stop on unexpected scope, missing input, invariant failure, duplicate growth, resource saturation, excessive errors, retention risk, or loss of rollback capability.
- [ ] State who may stop, resume, or widen the scope.

## 12. Rollback and Approval

- [ ] Identify snapshots, table versions, backups, or staged outputs.
- [ ] Verify restoration access and retention before writing.
- [ ] Define rollback triggers and reverse dependency order.
- [ ] Define exact rollback partitions and validation after restoration.
- [ ] Assign rollback owner and maximum recovery time.
- [ ] State any output that cannot be reversed.
- [ ] Require explicit confirmation immediately before irreversible writes.
- [ ] Ensure confirmation names datasets, partitions, write semantics, and immutable code version.
