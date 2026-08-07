# SQL Checks for Data Quality Investigation

These templates use ANSI-style SQL and placeholders. Adapt quoting, date literals, tuple distinct syntax, and sampling syntax to the query engine.

> **Large-table warning:** Every query against a large dataset must include an explicit partition predicate or another selective bound that the engine can prune. Never begin with an unbounded full-table scan. Start with aggregate checks and keep evidence samples small.

Replace all angle-bracket placeholders before execution. For a composite business key, repeat the null predicates and `GROUP BY` columns for every key component. Do not concatenate key columns unless delimiter and null semantics are proven safe.

## 1. Confirm the Bounded Symptom

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(DISTINCT <business_key>) AS distinct_non_null_keys,
  SUM(CASE WHEN <business_key> IS NULL THEN 1 ELSE 0 END) AS null_key_rows
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>;
```

`COUNT(DISTINCT <business_key>)` excludes nulls. Therefore, `total_rows - distinct_non_null_keys` combines null-key rows and excess rows from duplicated non-null keys; it is not a duplicate count.

When a conserved measure is part of the symptom:

```sql
SELECT
  COUNT(*) AS total_rows,
  SUM(<measure_column>) AS total_measure
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>
  AND <scope_predicate>;
```

Use the same scope predicate and measure semantics for the baseline and suspect result.

## 2. Count Null Keys Separately

```sql
SELECT
  COUNT(*) AS null_key_rows
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>
  AND <business_key> IS NULL;
```

For a composite key, a row is incomplete when any required component is null:

```sql
SELECT
  COUNT(*) AS incomplete_key_rows
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>
  AND (
    <key_component_1> IS NULL
    OR <key_component_2> IS NULL
  );
```

## 3. Count Genuine Non-Null Key Duplicates

This query reports duplicate groups and excess rows after excluding null keys:

```sql
SELECT
  COUNT(*) AS duplicate_key_groups,
  SUM(key_row_count - 1) AS excess_duplicate_rows
FROM (
  SELECT
    <business_key>,
    COUNT(*) AS key_row_count
  FROM <schema>.<table>
  WHERE <partition_column> = <partition_value>
    AND <business_key> IS NOT NULL
  GROUP BY <business_key>
  HAVING COUNT(*) > 1
) AS duplicated_keys;
```

If the result is zero but multiple rows are expected for the proposed key, revisit the grain before changing data.

## 4. Inspect a Small Duplicate Sample

First select only a few duplicated keys:

```sql
SELECT
  <business_key>,
  COUNT(*) AS key_row_count
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>
  AND <business_key> IS NOT NULL
GROUP BY <business_key>
HAVING COUNT(*) > 1
ORDER BY key_row_count DESC, <business_key>
FETCH FIRST <sample_key_limit> ROWS ONLY;
```

Then inspect rows for those explicitly selected keys:

```sql
SELECT
  <business_key>,
  <diagnostic_column_1>,
  <diagnostic_column_2>,
  <event_time_column>
FROM <schema>.<table>
WHERE <partition_column> = <partition_value>
  AND <business_key> IN (<sample_key_values>)
ORDER BY <business_key>, <event_time_column>
FETCH FIRST <sample_row_limit> ROWS ONLY;
```

Avoid selecting sensitive payload columns. A sample explains how rows differ; it does not replace aggregate proof.

## 5. Validate Join-Key Multiplicity on Each Input

Run this pattern independently for the left and right relations, using the exact join key rather than an assumed unique key:

```sql
SELECT
  <join_key>,
  COUNT(*) AS rows_per_join_key
FROM <schema>.<join_input_table>
WHERE <partition_column> = <partition_value>
  AND <join_key> IS NOT NULL
GROUP BY <join_key>
HAVING COUNT(*) > 1
ORDER BY rows_per_join_key DESC, <join_key>
FETCH FIRST <sample_key_limit> ROWS ONLY;
```

Non-uniqueness here does not automatically mean bad input. Compare it with the declared grain and the expected join relationship.

## 6. Compare Counts Before and After a Join

Use the production join predicate and equivalent bounded filters:

```sql
WITH
left_input AS (
  SELECT *
  FROM <schema>.<left_table>
  WHERE <left_partition_column> = <left_partition_value>
    AND <left_scope_predicate>
),
right_input AS (
  SELECT *
  FROM <schema>.<right_table>
  WHERE <right_partition_column> = <right_partition_value>
    AND <right_scope_predicate>
),
joined AS (
  SELECT
    l.<stable_left_id> AS stable_left_id,
    l.<left_join_key> AS left_join_key,
    r.<right_join_key> AS matched_right_key
  FROM left_input AS l
  <join_type> JOIN right_input AS r
    ON l.<left_join_key> = r.<right_join_key>
)
SELECT
  (SELECT COUNT(*) FROM left_input) AS left_rows,
  (SELECT COUNT(*) FROM right_input) AS right_rows,
  (SELECT COUNT(*) FROM joined) AS joined_rows,
  (SELECT COUNT(DISTINCT <stable_left_id>) FROM left_input) AS left_entities,
  (SELECT COUNT(DISTINCT stable_left_id) FROM joined) AS joined_left_entities,
  (
    SELECT COUNT(*)
    FROM joined
    WHERE matched_right_key IS NULL
  ) AS unmatched_output_rows;
```

For an inner join, unmatched rows are absent from `joined`; calculate them with a separate left join if needed. A stable left identifier must represent one pre-join entity. If none exists, define and validate the left grain first.

To prove amplification by left entity:

```sql
WITH joined AS (
  SELECT
    l.<stable_left_id> AS stable_left_id
  FROM <schema>.<left_table> AS l
  <join_type> JOIN <schema>.<right_table> AS r
    ON l.<left_join_key> = r.<right_join_key>
  WHERE l.<left_partition_column> = <left_partition_value>
    AND r.<right_partition_column> = <right_partition_value>
)
SELECT
  stable_left_id,
  COUNT(*) AS output_rows_per_left_entity
FROM joined
GROUP BY stable_left_id
HAVING COUNT(*) > 1
ORDER BY output_rows_per_left_entity DESC, stable_left_id
FETCH FIRST <sample_key_limit> ROWS ONLY;
```

Be careful with outer joins: placing a nullable-side partition predicate in `WHERE` can change the join semantics. Match the production query and document any intentional difference.

## 7. Locate the First Amplifying Transformation

Create bounded checkpoints after each logical step:

```sql
WITH
step_1 AS (
  <bounded_step_1_query>
),
step_2 AS (
  <step_2_query_using_step_1>
),
step_3 AS (
  <step_3_query_using_step_2>
),
checkpoint_counts AS (
  SELECT
    <step_1_order> AS step_order,
    <step_1_label> AS step_name,
    COUNT(*) AS row_count,
    COUNT(DISTINCT <stable_entity_key>) AS entity_count
  FROM step_1

  UNION ALL

  SELECT
    <step_2_order>,
    <step_2_label>,
    COUNT(*),
    COUNT(DISTINCT <stable_entity_key>)
  FROM step_2

  UNION ALL

  SELECT
    <step_3_order>,
    <step_3_label>,
    COUNT(*),
    COUNT(DISTINCT <stable_entity_key>)
  FROM step_3
)
SELECT
  step_order,
  step_name,
  row_count,
  entity_count
FROM checkpoint_counts
ORDER BY step_order;
```

Add checkpoints incrementally if materializing every step is expensive. The first checkpoint that breaks the declared row-to-entity relationship identifies the introduction step; inspect that step's new join, union, aggregation, or window logic.

## 8. Find the First Abnormal Partition

### Monotonic anomaly: manual binary search

Use one midpoint partition at a time:

```sql
SELECT
  <partition_column>,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT <business_key>) AS distinct_non_null_keys,
  SUM(CASE WHEN <business_key> IS NULL THEN 1 ELSE 0 END) AS null_key_rows
FROM <schema>.<table>
WHERE <partition_column> = <midpoint_partition_value>
GROUP BY <partition_column>;
```

Procedure:

1. Establish a known-good lower partition and known-bad upper partition.
2. Query the midpoint partition and evaluate the same invariant used to confirm the symptom.
3. If the midpoint is bad, move the upper bound to the midpoint; otherwise move the lower bound to the next partition.
4. Repeat until adjacent bounds identify the first bad partition.
5. Verify the preceding partition is good and the candidate partition is bad.

This method is valid only when the anomaly remains present after onset.

### Fluctuating anomaly: bounded partition summary

```sql
SELECT
  <partition_column>,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT <business_key>) AS distinct_non_null_keys,
  SUM(CASE WHEN <business_key> IS NULL THEN 1 ELSE 0 END) AS null_key_rows
FROM <schema>.<table>
WHERE <partition_column> BETWEEN <range_start> AND <range_end>
GROUP BY <partition_column>
ORDER BY <partition_column>;
```

Keep the range bounded. If it is still expensive, query smaller ranges or pre-existing partition-level statistics. Once the first suspect partition is found, run the separate non-null duplicate and null-key checks on that partition and its immediate predecessor.

## 9. Verify the Fix

Run identical checks against:

- one repaired affected partition;
- its immediate predecessor or another known-good control partition;
- each join checkpoint that previously amplified rows;
- downstream aggregates that should conserve counts or measures.

Record query bounds and before/after results. A fix is not verified merely because the final row count decreased: the intended grain, null policy, key uniqueness, join relationship, and conserved measures must all hold.
