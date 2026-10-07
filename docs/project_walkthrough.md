# Project walkthrough

## The problem

The project builds a weekly ranking of users who may enter a promotion-abuse episode in the following seven days. The ranking is a portfolio demonstration of data engineering, behavioral analysis, and machine learning. It is designed to support human review, not automatic enforcement.

## Data and labels

The behavioral history comes from Alibaba's public O2O coupon dataset, with separate online and offline event sources. That dataset has no confirmed promotion-abuse labels. Evaluation labels were created from controlled abuse scenarios injected into copies of historical behavior, with the episodes kept separately from the original source events. Results therefore measure detection of those constructed scenarios; they do not establish real-world fraud performance.

## Point-in-time features

Each row represents a `user_id` and weekly `prediction_date`. A user is eligible after at least five historical events and one coupon receipt in the preceding 30 days. Features use only `[prediction_date - 30 days, prediction_date)`. The label covers `[prediction_date, prediction_date + 7 days)`. The dbt models create the point-in-time feature table, outcome labels, and chronological train, validation, and test splits. The same user can appear in multiple weeks, so validation uncertainty was estimated by resampling users with their weeks together.

## Model selection and interpretation

Logistic regression, random forests, and histogram gradient boosting were compared on the same validation weeks. The selected candidate was histogram gradient boosting with 31 leaves, 200 iterations, learning rate 0.05, minimum leaf size 30, and L2 regularization 1.0. It was then refit on training plus validation data before a single held-out test evaluation.

For interpretation, the train-only validation candidate was evaluated with permutation importance: each feature was shuffled within each prediction week, and the reduction in average precision was measured over five repeats. The largest drops came from 30-day online activity, recency of the last online click, 30-day offline activity, online clicks, and offline coupon receipts. These are model-reliance signals, not causal explanations. Related features can substitute for one another, and the controlled label-generation rules may create associations.

## Held-out results and review capacity

The test period contains 137,183 user-weeks, 1,549 positive labels, and 1.129% prevalence across three weeks. The model achieved 0.39763 average precision and 0.95952 ROC-AUC, compared with 0.01129 average precision and 0.50000 ROC-AUC for a constant-prevalence reference. Brier score was 0.00866 and log loss was 0.03508. Scores are primarily useful for ranking; validation score-band analysis showed imperfect calibration.

The review-capacity results show the tradeoff between review volume and coverage:

| Reviews per week | Reviewed across test | True positives found | False positives | Precision | Recall |
|---:|---:|---:|---:|---:|---:|
| 100 | 300 | 242 | 58 | 80.7% | 15.6% |
| 250 | 750 | 433 | 317 | 57.7% | 28.0% |
| 500 | 1,500 | 608 | 892 | 40.5% | 39.3% |

These are user-week counts, not unique users, and the capacities are illustrative rather than an approved policy. The test covers only three weeks of controlled labels. Do not use these results as a claim of verified operational effectiveness.

## Batch scoring

The scoring script reads a selected prediction date from BigQuery, validates the predictor inputs and scan size, ranks users deterministically, and upserts results for that date. The example run scored 49,298 users for June 6, 2016, and a warehouse audit confirmed unique users and ranks from 1 through 49,298. The repository contains offline tests for ranking and input validation. Scheduling, monitoring, alerting, access controls, and external validation are future extensions rather than implemented production controls.

## Reproduction limits

The source data, controlled-scenario generator, fitted model artifacts, and dbt credentials are local or private. A clean clone needs those inputs and valid cloud credentials to recreate warehouse and notebook results. See [reproducing.md](reproducing.md) for setup and local checks, and [model_card.md](model_card.md) for intended use and limitations.
