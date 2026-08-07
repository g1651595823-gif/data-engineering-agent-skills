# Data Pipeline Review Checklist

Use this checklist after fixing the review point and reading the exact diff. It is a prompt for investigation, not a source of findings. Report an issue only when changed code and repository context provide evidence.

## 1. Data Correctness and Incident Risk

- Trace inputs, transformations, and writes through the changed execution path.
- Confirm filters, aggregations, window functions, null handling, and type conversions preserve the intended semantics.
- Check whether changed predicates can drop valid rows or admit invalid rows.
- Check schema compatibility: names, types, nullability, defaults, column order where positional writes are used, and nested fields.
- Identify destructive writes, accidental broad overwrites, or writes to an unintended dataset or environment.
- Check empty-input behavior, partial-input behavior, and late-arriving data where the code handles these cases.
- Compare code, tests, and nearby documentation for contradictory grain or metric definitions.

## 2. Grain, Keys, Join Cardinality, and Duplicates

- State the expected output grain and candidate unique key before evaluating joins or deduplication.
- Verify each join uses the complete logical key and compatible data types.
- Determine whether either join input can contain multiple rows per join key from repository evidence.
- Look for one-to-many or many-to-many amplification before aggregation.
- Check whether deduplication uses deterministic ordering and the correct partition columns.
- Distinguish null keys from duplicated non-null keys.
- Verify grouped columns match the declared output grain.
- Check unions for overlapping inputs, inconsistent schemas, or silent duplicate creation.

## 3. Time, Time Zones, and Partitions

- Identify the business time zone and the time zone used by timestamps, date derivation, and session configuration.
- Check inclusive and exclusive boundaries, daylight-saving transitions, and cross-midnight windows.
- Verify event time is not confused with ingestion or processing time.
- Confirm partition filters match the physical partition columns and allow pruning.
- Check whether a single-day output requires adjacent input partitions due to time-zone conversion or lookback windows.
- Verify write partitions match read filters and output date derivation.
- Check late-arrival and watermark assumptions only when they are visible in code or configuration.

## 4. Idempotency and Reruns

- Identify write semantics: overwrite, append, merge, upsert, or external side effect.
- Verify rerunning the same logical interval converges to the same result.
- Check whether retries can append duplicates or partially replace data.
- Confirm overwrite scope is limited to intended partitions.
- Check deterministic identifiers, ordering, and tie-breaking.
- Identify side effects that occur before final success and whether retry compensates for them.
- Verify partial failures cannot leave a state that a normal rerun worsens.

## 5. Performance and Resource Risk

- Confirm large reads are bounded and partition-pruned.
- Look for unnecessary wide shuffles, repeated scans, global sorts, cartesian joins, and unbounded windows.
- Check whether data is collected to one process or expanded through row-wise user-defined functions.
- Assess skew risk only when key distribution evidence or known constants are present.
- Verify cache or persistence has reuse and a release path.
- Check join strategy hints against available size evidence; do not assume a relation is small.
- Look for small-file amplification, excessive repartitioning, or a forced single output partition.
- Confirm newly added validation queries are bounded and operationally affordable.

## 6. Observability and Minimum Validation

- Ensure failures surface with enough context to identify the dataset, logical interval, and stage.
- Check whether row counts, rejected records, duplicate rates, freshness, or key metrics are available where warranted by the risk.
- Verify alerts and thresholds are actionable when changed in the diff.
- Prefer existing tests; identify the smallest missing test that would prove the risky behavior.
- Propose bounded validation such as:
  - schema comparison;
  - output row-count reconciliation;
  - uniqueness and null checks for the expected key;
  - join input and output counts;
  - metric conservation across the changed transformation;
  - partition presence and boundary checks;
  - rerunning one fixture or isolated partition and comparing results;
  - an execution-plan check for partition pruning and unexpected shuffles.

## Evidence and Reporting Gate

Before publishing each finding, verify:

- The location points to changed code or directly relevant context.
- The impact is concrete and follows from the execution path.
- The evidence can be independently checked.
- The recommendation addresses the demonstrated cause.
- The confidence reflects the strength of repository evidence.
- The severity matches the likely impact, not personal preference.

Move unsupported concerns to `Open Questions`. If no evidence-backed defects remain, report `No findings.` and provide residual risks plus a bounded validation plan.
