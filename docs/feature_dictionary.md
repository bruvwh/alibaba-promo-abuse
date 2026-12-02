# Feature dictionary

[Project overview](../README.md) · [Prediction design](problem_definition.md) · [Model card](model_card.md)

The dbt feature table contains 35 behavioral fields plus its user/date key. The model uses **31 inputs**, with one ratio-missingness indicator added by preprocessing to produce **32 transformed columns**. This inventory follows [user_behavior_features.sql](../dbt_promo_abuse/models/features/user_behavior_features.sql) and the preprocessing in [notebook 04](../notebooks/04_modeling_dataset.ipynb) and [notebook 06](../notebooks/06_final_test_evaluation.ipynb).

All windows end immediately before `prediction_date`. Suffix `_30d` means the preceding 30 calendar days; `_7d` means the most recent seven days within that history.

## Counts and activity days

| Inputs | Count | Meaning |
|---|---:|---|
| `offline_coupon_receipts_30d`, `offline_coupon_receipts_7d` | 2 | Offline coupon receipt events. |
| `offline_purchases_30d`, `offline_purchases_7d` | 2 | All offline purchases, including ordinary purchases and coupon redemptions. |
| `offline_redemptions_30d`, `offline_redemptions_7d` | 2 | Offline purchase events with a coupon receipt date. |
| `offline_active_days_30d`, `offline_active_days_7d` | 2 | Days with any offline event, including receipts. |
| `online_coupon_receipts_30d`, `online_coupon_receipts_7d` | 2 | Online coupon receipt events. |
| `online_purchases_30d`, `online_purchases_7d` | 2 | Online purchase actions. |
| `online_clicks_30d`, `online_clicks_7d` | 2 | Online click actions. |
| `online_active_days_30d`, `online_active_days_7d` | 2 | Days with any online event, not just clicks. |

Counts are zero when the user has no corresponding history. Seven-day counts cannot exceed their 30-day counterparts. Activity-day values are bounded by the window length. Some exploratory notebook variables count days for a particular behavior; the final active-day predictors count **any event within the channel**.

## Recency

| Input | Meaning |
|---|---|
| `days_since_last_offline_purchase` | Days since the most recent offline purchase in the 30-day history. |
| `days_since_last_offline_redemption` | Days since the most recent offline redemption in that history. |
| `days_since_last_online_click` | Days since the most recent online click in that history. |

Observed values range from 1 to 30. A null means no relevant event was observed inside the window. Preprocessing fills it with **31**, an out-of-window sentinel; the associated presence flags also distinguish absent behavior. Filling with zero would incorrectly make missing history look more recent than any observed event.

## Acceleration

The following six inputs compare the recent daily rate with the earlier daily rate:

```text
acceleration = count_7d / 7 − (count_30d − count_7d) / 23
```

| Channel | Inputs |
|---|---|
| Offline | `offline_coupon_receipts_acceleration`, `offline_purchases_acceleration`, `offline_redemptions_acceleration` |
| Online | `online_coupon_receipts_acceleration`, `online_purchases_acceleration`, `online_clicks_acceleration` |

The unit is events per day. Positive values mean activity increased recently; negative values mean it slowed. It is a difference in rates, not a percentage change. Seven recent events and 23 earlier events produce zero acceleration because both daily rates equal one.

## Ratio and indicators

| Input | Definition |
|---|---|
| `offline_redemption_rate_30d` | Offline redemptions divided by offline coupon receipts within the 30-day window; null if receipts are zero. |
| `has_offline_redemption` | 1 if 30-day offline redemptions exceed zero, otherwise 0. |
| `has_offline_purchase` | 1 if 30-day offline purchases exceed zero, otherwise 0. |
| `has_online_click` | 1 if 30-day online clicks exceed zero, otherwise 0. |
| `has_click_and_redemption` | 1 if online clicks and offline redemptions are both present in 30 days. |
| `both_click_redemption_accelerating` | 1 if online-click acceleration and offline-redemption acceleration are both strictly positive. |

The redemption ratio can exceed one: redemptions inside the window may refer to receipts before the window. It is a behavioral count ratio, not a receipt-cohort conversion probability. Undefined ratios are filled with zero and receive a separate missingness indicator, preserving the distinction from a valid observed zero.

## Preprocessing and exclusions

The inventory is 16 count/activity-day inputs + 3 recencies + 6 accelerations + 1 ratio + 5 indicators = **31**.

Logistic regression standardizes inputs after imputation using training-fitted statistics. Forests and histogram boosting use the same missing-value meanings without scaling. Preprocessing is part of each fitted scikit-learn pipeline; inference uses the exported ordered feature list.

Four total-event fields remain available in the warehouse but are excluded from modeling because they duplicate component counts: `offline_events_30d`, `offline_events_7d`, `online_events_30d`, and `online_events_7d`.

Merchant breadth, busiest-day concentration, online purchase-per-click, and other exploratory signals were investigated in EDA but are not in the final 31-input model. The project did not run an exhaustive ablation study establishing that every excluded signal is unhelpful.

See [behavior_features_value_checks.sql](../dbt_promo_abuse/tests/behavior_features_value_checks.sql) for warehouse constraints and [score_users.py](../src/scoring/score_users.py) for inference-time validation. Only the three recencies and the redemption ratio are allowed to be missing at scoring time.
