# Warehouse models

[← Project overview](../README.md) · [Setup and build commands](../docs/reproducing.md)

The dbt project transforms behavioral source rows into a weekly modeling dataset. Staging models are views; all later models are tables. This project uses full table builds, not incremental materializations.

## Layers and grains

| Layer | Models | Grain and responsibility |
|---|---|---|
| Staging | [stg_offline_events](models/staging/stg_offline_events.sql), [stg_online_events](models/staging/stg_online_events.sql), [stg_abuse_cases](models/staging/stg_abuse_cases.sql) | Normalize source types, dates, action codes, and separate episode records |
| Canonical | [fct_offline_events](models/canonical/fct_offline_events.sql), [fct_online_events](models/canonical/fct_online_events.sql) | One dated receipt, purchase, or click event |
| Daily | [offline_user_daily](models/daily/offline_user_daily.sql), [online_user_daily](models/daily/online_user_daily.sql) | One user and activity date per channel |
| Population | [user_scoring_population](models/features/user_scoring_population.sql) | One eligible user and prediction date |
| Features | [user_behavior_features](models/features/user_behavior_features.sql) | Historical behavior for each eligible user-week |
| Labels | [user_outcome_labels](models/features/user_outcome_labels.sql) | Binary episode overlap for the next seven days |
| Modeling | [user_modeling_dataset](models/features/user_modeling_dataset.sql) | Features, label, and chronological split at the same user-week grain |

With the example profile's base dataset `promo_abuse`, dbt's default custom-schema naming produces `promo_abuse_staging`, `promo_abuse_canonical`, `promo_abuse_daily`, and `promo_abuse_features`. Sources are read from `promo_abuse_raw` in the active profile's project. The scoring CLI writes `user_risk_scores` separately; it is not a dbt model.

## Time and event semantics

An offline row can hold both a coupon receipt and a later transaction. The canonical model emits each event on its own date using `UNION ALL`. Duplicate-looking source rows are retained because the original data does not supply transaction identifiers that establish which repeated records are redundant.

For each prediction date, the population and features use the preceding 30 days, excluding prediction day. The seven-day recent window sits inside that interval. The fixed schedule contains 19 Mondays from February 1 through June 6, 2016; widening it requires reviewing the hardcoded bounds in population, features, labels, and split tests together.

The feature table contains 35 behavioral fields. Modeling excludes four redundant event-total fields, leaving [31 predictors](../docs/feature_dictionary.md). Labels are built separately from episode overlap and are never inputs to the scoring query.

## Physical layout

Canonical event tables partition by event date and cluster by user and merchant. Daily tables partition by activity date and cluster by user. Population, feature, label, and modeling tables partition by prediction date and cluster by user. These layouts match the project's date-window retrieval patterns.

## What the tests check

Schema YAML tests and [SQL assertions](tests/) cover:

- Event and daily-total reconciliation back to their contributing source rows.
- Unique user-day and user-week grains.
- Historical population eligibility and feature-population reconciliation.
- Nonnegative counts, nested 7-day/30-day windows, recency bounds, and ratio nullability.
- Binary outcomes, label-population reconciliation, split schedule, and the recorded training population.

The saved notebook logs discovered 77 data tests. Selective runs executed subsets: the feature build passed one model and seven tests; the label/modeling build passed two models and 16 tests. These historical run counts are not a claim that the entire warehouse suite runs in offline CI.

Some reconciliation tests intentionally pin this benchmark's row counts and schedule. A different source snapshot may require new expectations rather than disabling failing checks.
