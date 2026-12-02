# Prediction design

[Project overview](../README.md) · [Feature dictionary](feature_dictionary.md) · [Model card](model_card.md)

## The decision

Given a user's observable coupon and shopping history, which eligible accounts should be reviewed first for a promotion-abuse episode during the next week?

The project implements a **weekly ranking for human review**. Review capacities of 100, 250, and 500 user-weeks illustrate the tradeoff between precision and coverage. They are evaluation settings, not an approved operating policy; the code does not enforce restrictions on customers.

The public Alibaba O2O Coupon Usage dataset contains behavior but no verified abuse labels. The experiment therefore uses **controlled abuse episodes and associated behavior injected into copies of the real history**. The original files remain separate. Results measure recovery of these constructed scenarios, including their injected precursor signals.

## One observation and its time windows

The modeling key is **`user_id + prediction_date`**. Eligibility requires at least five atomic events and at least one coupon receipt, across either channel, during the preceding 30 days.

| Component | Definition | Example for May 2, 2016 |
|---|---|---|
| Historical features | `[prediction_date − 30 days, prediction_date)` | April 2–May 1 |
| Recent activity | Last seven days within that history | April 25–May 1 |
| Earlier activity | Remaining 23 historical days | April 2–April 24 |
| Outcome | `[prediction_date, prediction_date + 7 days)` | May 2–May 8 |

Prediction-day behavior is excluded from the feature calculation. The same user can appear on multiple prediction dates and in multiple splits: this evaluates recurring scoring of an existing population, not cold-start prediction for entirely unseen users.

## Source events and their meaning

| Source | Observable behaviors | Modeling treatment |
|---|---|---|
| Offline | Coupon receipts, ordinary purchases, coupon redemptions, merchants, discounts, distance buckets | A redeemed-coupon source row becomes a receipt event on its receipt date and a purchase event on its transaction date. |
| Online | Clicks, purchases, coupon receipts, merchants, discounts | Action codes identify the behavior; coupon receipts use receipt date, while clicks and purchases use transaction date. |

User IDs link the channels. Online and offline merchant IDs are separate namespaces. Identical-looking source rows are retained because the data lacks transaction identifiers and precise timestamps that would establish whether they are redundant events. Uniqueness is instead enforced at the deliberately constructed user-day and user-week grains.

The dataset does not support device-sharing, IP, account-age, session attribution, transaction-value, or exact-location features. Distance is a bucketed source field, not a coordinate.

## The outcome label

`abuse_next_7d = 1` when at least one controlled episode for the user overlaps the outcome interval. The implemented overlap condition is:

```sql
abuse_start_date < DATE_ADD(prediction_date, INTERVAL 7 DAY)
AND abuse_end_date >= prediction_date
```

Episode end dates are inclusive. The label can include an already-active episode; it is not limited to first onset. A zero means no recorded controlled episode overlaps the interval, not that the underlying real customer has been verified as non-abusive.

Labels are constructed in [user_outcome_labels.sql](../dbt_promo_abuse/models/features/user_outcome_labels.sql), separately from [historical predictors](../dbt_promo_abuse/models/features/user_behavior_features.sql). Episode IDs, generator profiles, confirmation dates, user IDs, prediction dates, and split metadata are excluded from the model inputs.

## Fixed chronological evaluation

The historical schedule contains 19 weekly prediction dates, February 1–June 6, 2016.

| Split | Prediction dates | Weeks | User-weeks | Positive labels |
|---|---|---:|---:|---:|
| Training | February 1–April 25 | 13 | 483,431 | 5,552 |
| Validation | May 2–May 16 | 3 | 102,860 | 1,149 |
| Test | May 23–June 6 | 3 | 137,183 | 1,549 |
| **Total** | February 1–June 6 | **19** | **723,474** | **8,250** |

Behavioral EDA and initial model fitting use training observations. Validation supports focused refinement and model selection. The chosen configuration is then refit on 586,291 training-plus-validation observations before evaluation on the final three test dates. The split is defined in [user_modeling_dataset.sql](../dbt_promo_abuse/models/features/user_modeling_dataset.sql).

## What the temporal design controls

Feature windows exclude future behavior, preprocessing is fitted on the relevant training data, and test dates are held aside during selection. User-cluster bootstraps retain a sampled user's repeated observations together when measuring uncertainty.

There are two remaining boundaries:

- **Delayed labels:** episode records contain `confirmed_date`, but label construction does not filter on when confirmation would have been available at a historical training cutoff. A deployment-style backtest would need an as-of confirmation cutoff or label-maturity gap.
- **Dependence and horizon:** repeated users and overlapping historical windows remain. Resampling users does not account for every shared weekly shock, and three test weeks cannot establish long-term stability.

The population schedule and feature scan bounds are fixed to this experiment. Supporting arbitrary future dates would require updating the data and scheduling design, not just passing a new date to the scoring CLI.
