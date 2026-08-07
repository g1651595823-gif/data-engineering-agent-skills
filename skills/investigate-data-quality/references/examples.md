# Data Quality Investigation Examples

<!-- markdownlint-disable MD024 -->

All datasets, values, and pipeline names below are fictional. Queries are illustrative and must remain partition-bounded when adapted.

## Example 1: Order Revenue Doubles After Enrichment

### 1. Confirm the Symptom and Time Range

For `analytics.fact_order_items_daily`, the `2026-07-14` partition contains 2,400 rows and reports twice the expected item revenue. The preceding `2026-07-13` partition reconciles with the accepted source. A bounded source-to-output comparison reproduces the anomaly only on and after `2026-07-14`.

Confirmed symptom: extra rows and overstated revenue, not missing data.

### 2. Define Grain and Expected Key

One output row should represent one order item on one business date. The expected unique key is `(business_date, order_id, item_id)`.

The proposed key `(business_date, order_id)` is rejected because an order can legitimately contain several items. Grouping by order alone would mislabel valid item rows as duplicates; that is a **grain-definition error**, not dirty data.

### 3. Separate Null Keys from Non-Null Duplicates

On `2026-07-14`:

- no row has a null `order_id` or `item_id`;
- 1,200 complete non-null item keys exist;
- 1,200 non-null key groups each appear twice;
- the excess duplicate row count is 1,200.

This proves genuine duplicated non-null output keys. Null-key behavior does not explain the result.

### 4. Validate Join Input Cardinality

The transformation executes two joins:

1. `staging.order_items` to `reference.product_catalog` on `product_id`, expected many-to-one;
2. that result to `staging.order_status_history` on `order_id`, also assumed many-to-one.

For the affected partitions:

- `reference.product_catalog` has one row per non-null `product_id`;
- `staging.order_status_history` has two rows per `order_id`, one for `PLACED` and one for `PAID`;
- status history is valid at grain `(order_id, status_changed_at)`, but it is non-unique on the actual join key `order_id`.

The status input is not inherently duplicated. The pipeline's many-to-one assumption is wrong.

### 5. Locate the First Amplifying Step

Bounded checkpoints show:

- accepted items: 1,200 rows and 1,200 item entities;
- after product join: 1,200 rows and 1,200 item entities;
- after status-history join: 2,400 rows and 1,200 item entities;
- after daily projection: 2,400 rows and 1,200 item entities.

The status-history join is the first amplifying step. It is a one-to-many join, and revenue is summed after amplification.

### 6. Trace the First Abnormal Partition

A known-good lower bound of `2026-07-01` and known-bad upper bound of `2026-07-20` are checked by midpoint partitions. The condition remains bad after onset, so binary search is valid.

The search narrows the transition to:

- `2026-07-13`: one eligible status row per order and no amplification;
- `2026-07-14`: two eligible status rows per order and a 2.0 output-to-item ratio.

`2026-07-14` is the first abnormal partition. A status-history loading change introduced the second status row; the table still satisfies its own declared grain.

### 7. Assess Downstream Impact

Daily revenue and item-count aggregates derived from `analytics.fact_order_items_daily` are overstated from `2026-07-14` through the latest affected partition. Distinct order counts remain correct because consumers deduplicate `order_id`, so impact differs by metric.

Affected downstream partitions require revalidation after repair. No recomputation is executed during investigation.

### 8. Propose the Fix and Verify It

Reduce status history to one deterministic row per `order_id` before the join, using the latest eligible `status_changed_at` and a stable tie-breaker. Alternatively, include the intended status criterion in the join if the contract requires a specific status.

Verification:

- rerun one affected partition in an isolated target;
- assert one row per `(business_date, order_id, item_id)`;
- confirm zero null required-key components;
- compare item entities before and after both joins;
- reconcile source and output revenue;
- run the same checks on the `2026-07-13` control partition;
- verify downstream daily revenue and item counts;
- confirm rerunning the isolated partition produces identical results.

Root-cause category: **join amplification**, with downstream **non-null key duplicates** as the observed consequence.

## Example 2: A Distinct-Count Alert Caused by Null Keys

### 1. Confirm the Symptom and Time Range

For `analytics.customer_preferences_daily`, a monitor reports:

```text
total_rows - distinct_customer_ids = 37
```

The alert begins on partition `2026-06-03`. A partition-scoped query reproduces the difference.

### 2. Define Grain and Expected Key

One row should represent one customer's current preferences for one snapshot date. The expected key is `(snapshot_date, customer_id)`, and `customer_id` is required.

### 3. Separate Null Keys from Non-Null Duplicates

On `2026-06-03`:

- 37 rows have `customer_id IS NULL`;
- no non-null `customer_id` group has more than one row;
- grouping all rows by `customer_id` produces one 37-row null group, but this is not a duplicated non-null customer.

The alert formula combines null exclusion with duplicate detection. The problem is **null keys**, not genuine non-null key duplication.

### 4. Validate Join Input Cardinality

The pipeline joins `staging.preference_events` to `reference.preference_types`. Both inputs are unique on the exact bounded join keys used by the transformation, and join output count equals left input count.

No one-to-many or many-to-many relationship is observed.

### 5. Locate the First Amplifying Step

No step amplifies rows. Checkpoints preserve row and non-null entity counts through the join and projection.

The first invariant failure occurs earlier: the bounded source extraction already contains 37 rows with null `customer_id`. This is an introduction point for invalid keys, not a row-amplifying step.

### 6. Trace the First Abnormal Partition

The null-key condition fluctuates, so binary search is not valid. A bounded partition summary from `2026-05-28` through `2026-06-07` identifies `2026-06-03` as the first partition with null required keys. The immediately preceding partition has none.

### 7. Assess Downstream Impact

The 37 rows cannot be associated with customers. Customer-level aggregates that exclude null identifiers are missing those preference events, while raw row-count metrics include them. There is no evidence of aggregate multiplication.

### 8. Propose the Fix and Verify It

Repair the upstream identifier mapping or route invalid events to an explicit reject path according to the data contract. Update monitoring to report separately:

- null required-key rows;
- duplicated non-null key groups;
- excess rows in duplicated non-null groups.

Verify one repaired affected partition and one known-good control partition. Confirm required keys are non-null, non-null keys remain unique, joins preserve cardinality, and accepted plus rejected rows reconcile with source input.

Root-cause category: **null keys**.

## Example 3: Multiple Rows Are Valid at the Actual Grain

### 1. Confirm the Symptom and Time Range

A consumer reports duplicate `shipment_id` values in `analytics.shipment_events_daily` for `2026-05-11`.

### 2. Define Grain and Expected Key

Repository contracts and transformation logic define one row per shipment event, not one row per shipment. The complete key is `(event_date, shipment_id, event_sequence)`.

The reported key `(event_date, shipment_id)` is incomplete.

### 3. Separate Null Keys from Non-Null Duplicates

Required components of the complete key contain no nulls, and no complete non-null key repeats. Several shipments correctly have multiple event sequences.

### 4. Validate Join Input Cardinality

All enrichment joins preserve the event entity count and satisfy their expected many-to-one relationships.

### 5. Locate the First Amplifying Step

No transformation amplifies event entities. Row count increases only when additional legitimate source events arrive.

### 6. Trace the First Abnormal Partition

There is no abnormal partition under the documented grain. The bounded history shows the same valid multi-event pattern before and after `2026-05-11`.

### 7. Assess Downstream Impact

Event-grain consumers are unaffected. A consumer expecting one row per shipment is using the wrong dataset grain and may overcount shipments if it applies `COUNT(*)`.

### 8. Propose the Fix and Verify It

Do not deduplicate `analytics.shipment_events_daily`. Correct the consumer to count distinct `shipment_id`, select a deterministic latest event, or use a shipment-snapshot dataset according to its requirement. Verify the consumer metric on bounded partitions.

Root-cause category: **incorrect grain definition**, not null keys, non-null duplicates, or join amplification.
