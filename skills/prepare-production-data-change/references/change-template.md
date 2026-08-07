# Production Data Change Request Template

Replace every placeholder with evidence or `Unknown — blocks <stage>`. Use **change request** unless the user explicitly chooses another term.

## Overall Description

- **Title:** `<change type>: <concise outcome>`
- **Purpose:** `<what changes, why it is needed, and who or what benefits>`
- **Scope:** `<included datasets, partitions, consumers, and explicit exclusions>`
- **Owner:** `<implementation and operational owner>`

## Dataset, Field, and Grain Changes

For each affected dataset:

- **Dataset:** `<catalog.schema.dataset or neutral identifier>`
- **Current contract:** `<grain, expected key, partitioning, relevant schema>`
- **Proposed contract:** `<grain, expected key, partitioning, relevant schema>`
- **Fields added/changed/removed:** `<name, type, nullability, default, meaning, allowed values>`
- **Grain impact:** `<unchanged or exact grouping/key change>`
- **Historical behavior:** `<values in existing partitions and whether they will be backfilled>`

## Implementation

- **Transformation:** `<source-to-target logic and important conditions>`
- **Aggregation:** `<grouping dimensions, measures, filters, and deduplication behavior>`
- **Write behavior:** `<append, overwrite, merge, or other semantics and exact boundary>`
- **Configuration or metadata:** `<contract, schema registry, catalog, or runtime changes>`
- **Versioning or feature gate:** `<how mixed-version operation is controlled>`

## Upstream and Downstream Dependencies

- **Upstream producers:** `<datasets or interfaces, required contract, rollout order>`
- **Downstream consumers:** `<datasets, reports, APIs, models, or exports>`
- **Compatibility status:** `<ready, gated, migration required, or unknown for each consumer>`
- **Release order:** `<ordered producer and consumer stages with gates>`
- **Failure isolation:** `<how an incompatible consumer is prevented from reading new output>`

## Schema Compatibility

- **Change classification:** `<backward compatible, forward compatible, breaking, or unknown>`
- **Existing readers:** `<behavior when the new schema appears>`
- **Existing writers:** `<behavior while readers expect the new schema>`
- **Historical partitions:** `<missing-field, NULL, default, or rewritten behavior>`
- **Mixed-version window:** `<expected combinations and duration>`
- **Contract checks:** `<schema comparison and compatibility evidence>`

## Release and Backfill

- **Release stages:** `<dry run, canary, producer release, consumer release, broad rollout>`
- **Backfill required:** `<yes/no and reason>`
- **Backfill scope:** `<datasets, inclusive partitions, time zone, and exclusions>`
- **Aggregate recomputation:** `<affected aggregates and dependency order>`
- **Idempotency and concurrency:** `<retry behavior and conflicting-writer controls>`
- **Promotion gates:** `<objective checks required between stages>`

## Validation Evidence

For each completed check, include the tested scope, expected result, observed result, tolerance, and evidence location.

- **Schema:** `<observed compatibility result>`
- **Grain and keys:** `<row grain, uniqueness, and NULL-key result>`
- **Completeness:** `<source-to-target coverage result>`
- **Field quality:** `<NULL rate, allowed-value distribution, and unexpected-value result>`
- **Conserved measures:** `<old-versus-new totals at the original grain and tolerance>`
- **Downstream compatibility:** `<consumer test result>`
- **Control and canary:** `<known-good and changed-partition result>`
- **Uncompleted checks:** `<planned check and the release stage it blocks>`

## Risks, Monitoring, and Rollback

### Risks

- `<risk, impact, likelihood, mitigation, owner, and blocking status>`

### Monitoring

- **Data quality:** `<schema, NULL rate, duplicates, completeness, invariant signals>`
- **Operations:** `<freshness, failures, runtime, retries, and resource signals>`
- **Consumer health:** `<errors, rejected records, or metric discontinuities>`
- **Observation window and owner:** `<frequency, duration, and responder>`
- **Stop conditions:** `<objective thresholds that halt rollout or backfill>`

### Rollback

- **Trigger:** `<failed gate or monitoring threshold>`
- **Method:** `<code/config rollback, schema handling, and data restoration>`
- **Order and scope:** `<reverse dependency order and exact partitions or versions>`
- **Recovery validation:** `<checks proving restoration>`
- **Limitations:** `<irreversible changes or unavailable snapshots>`
- **Owner and time objective:** `<responsible person or team and maximum recovery time>`
