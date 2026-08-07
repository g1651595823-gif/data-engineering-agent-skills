# Example: Add `sales_channel` to an Order Fact

This fictional change request adds a nullable sales-channel dimension to an order fact and its aggregates. Names, versions, dates, and evidence are illustrative.

## Overall Description

- **Title:** `feat(order-fact): add sales channel dimension`
- **Purpose:** Add `sales_channel` to `analytics.fact_orders_daily` so approved consumers can compare web, mobile, and partner sales without joining order-source events independently.
- **Scope:** The daily order fact, two dependent aggregates, and their declared consumers. Order calculation logic and partitions before 2026-07-01 are otherwise unchanged.
- **Owner:** Fictional Data Platform team.

## Dataset, Field, and Grain Changes

- **Dataset:** `analytics.fact_orders_daily`
- **Current contract:** One row per `order_date` and `order_id`; expected key is (`order_date`, `order_id`).
- **Proposed contract:** The row grain and key remain unchanged.
- **Field added:** `sales_channel STRING NULL`, with allowed new-data values `web`, `mobile`, and `partner`.
- **Source:** `raw.order_events.order_source`, mapped deterministically to the allowed values. Unmapped non-null sources produce `unknown` and are monitored.
- **Historical behavior:** Partitions before 2026-07-01 remain `NULL` because their retained source does not reliably preserve the channel. `NULL` means “not historically available,” while `unknown` means “available but not mapped.” The change request does not claim those meanings are interchangeable.

The downstream aggregates change grain:

- `analytics.order_sales_channel_daily` becomes one row per (`order_date`, `sales_channel`).
- `analytics.order_sales_channel_monthly` becomes one row per (`order_month`, `sales_channel`).

## Implementation

- Project the normalized source value into `analytics.fact_orders_daily` without adding it to the fact key.
- Add `sales_channel` to the daily and monthly aggregate grouping sets.
- Preserve existing amount formulas, order eligibility filters, currency normalization, and deduplication logic.
- Publish the field as nullable so existing historical partitions and readers that ignore additional fields remain valid.
- Gate the new aggregate versions until every declared consumer has either adopted `sales_channel` or explicitly continues reading a legacy-compatible view.

## Upstream and Downstream Dependencies

- **Upstream producer:** `raw.order_events` must provide `order_source` for partitions on or after 2026-07-01.
- **Direct downstream datasets:** `analytics.order_sales_channel_daily` and `analytics.order_sales_channel_monthly`.
- **Consumers:** A fictional finance export is compatible because it selects named legacy columns. A fictional dashboard requires migration because it previously assumed one row per date and would double-count after reading the channel-grained aggregate without grouping or filtering.
- **Release order:**
  1. Verify source coverage and mapping in non-published output.
  2. Release the nullable fact field.
  3. Verify fact grain and amount conservation.
  4. Migrate or isolate incompatible consumers.
  5. Release channel-grained aggregates.
  6. Backfill only the approved aggregate partitions.
- **Failure isolation:** Keep the existing aggregate interface available until consumer compatibility evidence is recorded. Do not expose the new aggregate grain to the unmigrated dashboard.

## Schema Compatibility

- Adding a nullable field is backward compatible for tested readers that select fields by name and tolerate extra fields.
- Readers using positional decoding or strict whole-schema equality are not assumed compatible; they must pass contract tests before rollout.
- Existing fact writers remain valid during the mixed-version window because `sales_channel` is nullable, but new partitions are expected to meet the agreed non-null threshold.
- Historical fact partitions before 2026-07-01 return `NULL`. They are not backfilled because the source cannot support a trustworthy reconstruction.
- The aggregate grain change is breaking for consumers that assume one row per date or month. Those consumers require migration or a legacy-compatible view before the new aggregate is published.

## Release and Backfill

- **Canary:** Produce 2026-07-01 in isolated output and compare it with the current fact and aggregates.
- **Fact release:** Publish the nullable field only after schema, key, source-coverage, and amount checks pass.
- **Aggregate backfill:** Recompute `analytics.order_sales_channel_daily` for 2026-07-01 through 2026-07-07, then recompute `analytics.order_sales_channel_monthly` for July 2026 after every included daily partition passes.
- **No fact backfill before 2026-07-01:** Those partitions retain `NULL`; fabricating a channel from incomplete history would be misleading.
- **Idempotency:** Each approved aggregate partition is replaced from an immutable fact version. Retries must replace the same bounded partition and must not append.
- **Promotion gate:** Do not release the channel-grained aggregate while any declared consumer remains incompatible.

## Validation Evidence

The fictional canary for 2026-07-01 recorded:

- **Schema:** The field is nullable `STRING`; named-column reader contract tests passed. Positional-reader compatibility remains unverified and blocks those readers.
- **Grain and keys:** 125,000 rows before and after; zero duplicate (`order_date`, `order_id`) keys and zero NULL keys.
- **Field quality:** 124,750 known orders mapped to `web`, `mobile`, or `partner`; 250 mapped to `unknown`; no unexpected values. The observed `unknown` rate is 0.20%, below the fictional 0.50% gate.
- **Amount conservation:** At the original daily grain, old net sales were 8,432,115.27 units and the sum of new channel groups was 8,432,115.27 units. Difference: 0.00, within the accepted 0.01-unit rounding tolerance.
- **Order conservation:** Old distinct orders and the sum across mutually exclusive channel groups both equal 125,000.
- **Downstream compatibility:** The named-column finance export passed. The dashboard test demonstrated double counting and therefore remains isolated pending migration.
- **Uncompleted evidence:** Seven-day reconciliation and monthly rollup validation remain planned and block broad rollout.

## Risks, Monitoring, and Rollback

### Risks

- Historical `NULL` may be mistaken for a real channel. Mitigation: document its meaning and require consumers to label it as “historically unavailable.”
- Adding a grouping dimension increases aggregate row counts and may break consumers that assume one row per period. Mitigation: compatibility inventory, contract tests, and staged interface migration.
- Mapping drift may increase `unknown`. Mitigation: monitor allowed values and the `unknown` rate by partition.
- A partial daily backfill could make the monthly aggregate inconsistent. Mitigation: recompute monthly output only after all included daily partitions pass.

### Monitoring

- Monitor fact key uniqueness, `sales_channel` NULL and `unknown` rates, allowed-value violations, row counts, and daily net-sales conservation.
- Monitor aggregate freshness, row growth, failures, retries, and consumer errors.
- Stop rollout if amount difference exceeds 0.01 units per day, duplicate keys are nonzero, an unexpected channel appears, `unknown` exceeds 0.50%, or any declared consumer fails its compatibility test.
- Observe every canary and backfilled partition before promotion; continue daily checks for seven days after broad release.

### Rollback

- Stop aggregate publication and restore the previous aggregate version if any gate fails.
- Restore affected aggregate partitions in reverse dependency order: monthly, then daily.
- Keep the nullable fact field if readers tolerate it; stop populating it by reverting the producer version. Removing a published field is not the default rollback because it can break readers that already adopted it.
- Re-run key, row-count, amount, freshness, and consumer checks after restoration.
- If a legacy-compatible interface cannot be restored, broad rollout remains blocked.
