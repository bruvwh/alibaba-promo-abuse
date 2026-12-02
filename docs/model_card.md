# Model card

[Project overview](../README.md) · [Prediction design](problem_definition.md) · [Feature dictionary](feature_dictionary.md) · [Walkthrough](project_walkthrough.md)

## Model and intended use

**Histogram gradient boosting ranks eligible user-weeks for review.** It estimates the constructed target `abuse_next_7d`, which marks overlap with a controlled abuse episode in the following seven days. The model is a portfolio implementation of behavioral feature engineering, temporal evaluation, and batch scoring. It does not automatically restrict coupons or suspend accounts.

| Property | Implementation |
|---|---|
| Estimator | scikit-learn `HistGradientBoostingClassifier` |
| Input | 31 historical behavioral predictors; 32 columns after preprocessing |
| Observation | Eligible `user_id + prediction_date` |
| History | Prior 30 days, excluding prediction day |
| Output | Risk score and rank within the prediction date |
| Scoring version | `hist_gradient_boosting_leaves31_v1` |

## Data and target construction

The public Alibaba O2O Coupon Usage dataset contains online and offline behavior from January through June 2016, but no confirmed abuse outcomes. Controlled episodes and associated behavior were injected into copies of that history. Episode labels remain separate from the behavioral tables.

**Performance describes these constructed scenarios.** Injected precursor behavior can make the target learnable partly through generation rules. The results do not estimate verified real-world fraud detection or financial impact. The background history is real; the abuse ground truth is constructed.

Eligibility requires at least five atomic events and one coupon receipt in the preceding 30 days. The target is episode overlap, including episodes already active on prediction day, rather than strictly new onset. See [prediction design](problem_definition.md) for the exact interval and split rules.

## Training and selection

| Split | User-weeks | Positives | Prediction dates in 2016 |
|---|---:|---:|---|
| Training | 483,431 | 5,552 | February 1–April 25 |
| Validation | 102,860 | 1,149 | May 2–May 16 |
| Test | 137,183 | 1,549 | May 23–June 6 |

Logistic regression, five forest configurations, and two histogram-boosting configurations were compared on the same validation period. The 31-leaf boosting candidate had validation average precision (AP) of **0.40242**, versus **0.17376** for the logistic baseline and **0.36938** for the depth-20, minimum-leaf-10 reference forest. A deeper forest reached 0.36974 AP; boosting remained strongest.

The selected settings are 200 iterations, learning rate 0.05, maximum 31 leaves, minimum 30 observations per leaf, L2 regularization 1.0, random seed 42, and no class reweighting. Early stopping is disabled to avoid an automatic random internal validation split.

Recencies are imputed to 31 days; undefined redemption ratios are filled with zero and given a missingness indicator. Trees use no scaling. The locked preprocessing and estimator were refit on the 586,291 training-plus-validation observations before the final held-out test. The exported joblib artifact includes both steps.

## Held-out performance

The test includes three dates, 137,183 user-weeks, and 1,549 positives: **1.129% prevalence**. The constant reference assigns every observation the positive prevalence measured in the combined fitting data.

| Metric | Selected boosting | Constant reference |
|---|---:|---:|
| Average precision | **0.39763** | 0.01129 |
| ROC-AUC | **0.95952** | 0.50000 |
| Brier score ↓ | **0.00866** | 0.01116 |
| Log loss ↓ | **0.03508** | 0.06186 |

AP is computed with `average_precision_score`, not trapezoidal integration of a precision-recall curve. It emphasizes ranking quality for rare positives. ROC-AUC summarizes overall positive-versus-negative ordering; neither metric is classification accuracy.

| Reviews per week | Reviewed across test | True positives | False positives | Precision | Recall |
|---:|---:|---:|---:|---:|---:|
| 100 | 300 | 242 | 58 | 80.7% | 15.6% |
| 250 | 750 | 433 | 317 | 57.7% | 28.0% |
| 500 | 1,500 | 608 | 892 | 40.5% | 39.3% |

At 250 reviews per date, the model finds 433 of 1,549 positives while leaving 1,116 outside the review list. Increasing capacity improves coverage but lowers precision. These are user-week counts, not necessarily distinct accounts; capacities are illustrative and were not optimized against test outcomes.

Source: saved outputs in [notebook 06](../notebooks/06_final_test_evaluation.ipynb).

## Uncertainty and explanation

A paired user-cluster bootstrap on validation resampled 51,054 users with all their weeks together, using the same draw for each model. Across 1,000 draws, the boosting-minus-reference-forest AP difference was **0.03304**, with a 95% interval of **0.02161–0.04479**. Models were not refit within each draw. The interval is conditional on validation observations and the fitted models; it is neither a test confidence interval nor adjusted for selecting among multiple candidates.

Validation-only permutation importance used the **train-only candidate**, not the final model refit on validation. Each input was shuffled within each prediction week, with five repeats, and the AP drop was measured:

| Feature | Mean AP drop |
|---|---:|
| `online_active_days_30d` | 0.21268 |
| `days_since_last_online_click` | 0.15781 |
| `offline_active_days_30d` | 0.13166 |
| `online_clicks_30d` | 0.12272 |
| `offline_coupon_receipts_30d` | 0.11999 |

This measures fitted-model reliance under disruption. Correlated and derived inputs share information; shuffling can also create unrealistic combinations. Drops are not causal effects, directions of effect, or percentages that sum to 100%. The reported repeat variability is not a confidence interval.

Source: [notebook 05](../notebooks/05_model_comparison.ipynb).

## Calibration and practical limits

Validation score bands showed imperfect calibration, particularly at high scores. No separate calibration model was fitted. Treat scores primarily as rankings; improved aggregate Brier score and log loss do not establish calibrated individual probabilities. The test notebook does not include a final score-band calibration table.

The temporal experiment controls feature timing, but episode `confirmed_date` is not used to enforce historical label availability. A deployment-style backtest would need a label-maturity gap or as-of cutoff. Users recur across splits, histories overlap, and only three test weeks were evaluated. The analysis therefore supports recurring scoring under the controlled historical setup, not generalization to entirely new users or future campaigns.

The source lacks devices, IPs, payment information, transaction values, sessions, account age, and exact locations. Verified labels and a broader temporal evaluation are the next research priorities.

## Scoring behavior

The [batch CLI](../src/scoring/score_users.py) validates features and scores, checks the feature-query scan estimate, and ranks by descending score with ascending user ID breaking ties. A staging-table `MERGE` maintains one row per user/date and removes stale rows only for the requested date. The 1 GB scan cap applies to feature retrieval, not all later DDL or MERGE statements.

Reruns replace the date's current scores and update timestamps; model version is stored as row metadata, not as a separate immutable history. The recorded June 6 batch scored 49,298 users and passed the [warehouse audit](../notebooks/07_batch_scoring.ipynb). Offline tests cover input, score, tie-breaking, and scan-limit behavior; they do not execute the live MERGE. Scheduling, monitoring, concurrent-run control, and a review-feedback service remain future work.
