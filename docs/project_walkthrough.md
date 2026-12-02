# Project walkthrough

[Project overview](../README.md) · [Prediction design](problem_definition.md) · [Model card](model_card.md) · [Reproduction guide](reproducing.md)

This project follows a weekly review decision from raw coupon behavior to a ranked warehouse output. The work combines data modeling, exploratory analysis, rare-event model evaluation, and batch-scoring engineering. The public data has no abuse labels, so the experiment uses controlled episodes injected into real behavioral history; findings should be read within that benchmark.

## 1 Understand the source before counting behavior

[Notebook 01](../notebooks/01_data_audit.ipynb) audits 1,754,884 offline and 11,429,826 online source rows. It checks missingness, event types, dates, duplicate-looking rows, and user/merchant overlap. Missing coupon fields often mean an ordinary purchase or click rather than a broken record. User IDs connect the channels; merchant IDs do not.

A key modeling decision is to separate an offline coupon receipt from its later redemption. One redeemed-coupon source row represents two events on potentially different dates. Assigning both to the receipt date would pull a future purchase into historical features. The canonical dbt layer uses separate receipt and purchase events on their actual dates.

## 2 Define the population and validate the controlled inputs

[Notebook 02](../notebooks/02_modeling_population.ipynb) compares historical activity thresholds. The selected population requires five atomic events and one coupon receipt in the prior 30 days. The user-week grain then supports recurring predictions as behavior changes.

Controlled scenarios add 43,514 offline and 126,564 online rows to copies of the originals, with 8,250 separate episode records. The generated behavioral sources contain 13,354,788 rows. The [source validator](../scripts/validate_source_data.py) checks original-file hashes, schemas, counts, dates, episode integrity, and corresponding injected behavior before ingestion.

The private generator is not distributed with the repository. Its precursor signals are a substantive part of the experiment: separating label metadata from inputs prevents direct label-column leakage, but does not remove dependence on how scenarios were constructed.

## 3 Build the warehouse at explicit grains

Python uploads source files to GCS and loads raw BigQuery tables. dbt organizes the transformations:

| Layer | Models | Why it exists |
|---|---:|---|
| Staging | 3 | Normalize offline events, online events, and episode labels. |
| Canonical | 2 | Put each atomic receipt, click, or purchase on its event date. |
| Daily | 2 | Aggregate behavior at user/date grain before repeated historical joins. |
| Features | 4 | Define population, historical predictors, future labels, and temporal splits. |

Canonical and daily tables are partitioned by their event/activity dates; final user-week tables are partitioned by prediction date. SQL tests reconcile counts between layers, enforce the declared grains, validate eligibility and feature values, and check the split schedule. These layers make a wrong event count or time window easier to trace than a single large notebook query.

The final modeling table has **723,474 user-weeks across 19 dates**. See [prediction design](problem_definition.md) for exact windows, populations, and label availability limits.

## 4 Use EDA to challenge simple rules

[Notebook 03](../notebooks/03_behavioral_eda.ipynb) investigates only the training period: 483,431 user-weeks and 5,552 positives. Four findings shaped the modeling approach:

- **More volume was not uniformly higher risk.** The 3–4 offline-redemption bucket had a 9.481% positive rate, while the 8-or-more bucket had 0.116%. The constructed data had a nonlinear relationship, making a simple monotonic volume rule inadequate.
- **Ratios needed denominator checks.** Offline redemption-to-receipt differences persisted with larger denominators. Online purchases per click changed direction when restricting to at least ten clicks. It was not a stable session-conversion measure.
- **Timing carried information.** Among users with the relevant history, positives had more recent offline redemptions and online clicks. Missing recency had to preserve the meaning of “no event in the window.”
- **Cross-channel acceleration isolated a small subgroup.** When online clicks and offline redemptions both accelerated, the positive rate was 18.074%, compared with 0.487% for neither. The both-accelerating group contained only 2,451 observations, so it could not cover most positives alone.

Acceleration compares the last seven days' daily rate with the earlier 23 days' rate. The cross-channel association had the same direction in all 13 training weeks. A 2,000-draw user-cluster bootstrap produced a 17.588-percentage-point risk gap with a 95% interval of 16.303–18.836 points. Sampling entire users preserved their repeated observations; treating every row as independent would miss that dependence.

These are associations in the controlled benchmark, not causal explanations of real abuse.

## 5 Build a baseline before testing flexible models

[Notebook 04](../notebooks/04_modeling_dataset.ipynb) checks dataset readiness and establishes logistic regression. Four redundant total-event fields are removed, leaving **31 predictors** spanning counts, active days, recency, acceleration, a redemption ratio, and behavior indicators. The [feature dictionary](feature_dictionary.md) explains every input and its missing-value treatment.

Logistic regression converged in 29 iterations. Focused comparisons varied regularization and tested log-transformed counts. The log-count variant slightly improved ROC-AUC while reducing average precision and review precision. That result reinforced the need to evaluate the top of the ranking, not rely on one global discrimination metric.

[Notebook 05](../notebooks/05_model_comparison.ipynb) uses local train/validation exports for forest and boosting experiments, avoiding repeated warehouse retrieval and leaving test data out of selection.

| Validation reference | Average precision | Precision at 250 reviews per week |
|---|---:|---:|
| Logistic regression | 0.17376 | 28.27% |
| Forest with depth 20 and minimum leaf 10 | 0.36938 | 47.73% |
| Histogram boosting with 31 leaves | **0.40242** | **51.60%** |

The selected boosting model improved AP and probability-quality metrics. Paired user-cluster resampling supported its validation advantage over the reference forest, while still leaving selection optimism as a limitation. This was a focused comparison, not an exhaustive automated search.

## 6 Lock the choice and measure review tradeoffs

[Notebook 06](../notebooks/06_final_test_evaluation.ipynb) refits the selected configuration on training plus validation and evaluates three later test dates. Test AP was **0.39763**, close to validation AP 0.40242; ROC-AUC was **0.95952**. The constant reference's AP was 0.01129, reflecting the rare positive rate.

| Reviews per week | Reviewed across test | True positives | False positives | Precision | Recall |
|---:|---:|---:|---:|---:|---:|
| 100 | 300 | 242 | 58 | 80.7% | 15.6% |
| 250 | 750 | 433 | 317 | 57.7% | 28.0% |
| 500 | 1,500 | 608 | 892 | 40.5% | 39.3% |

At 250 reviews per week, precision means 433 positives among 750 reviews; recall means 433 of all 1,549 positives found. Raising capacity to 500 adds 750 reviews across the test and finds 175 additional positives, alongside 575 additional false positives. That makes the workload-versus-coverage tradeoff concrete without inventing a monetary benefit or approved policy.

Later interpretation in notebook 05 uses the **train-only** model on validation data. Within-week permutation importance shows strong reliance on active days, click recency, and behavior counts. It does not reuse the final refitted model on validation observations it already saw. The [model card](model_card.md) records the results and interpretation limits.

## 7 Turn predictions into repeatable batch output

The [scoring CLI](../src/scoring/score_users.py) reads one historical prediction date, validates its inputs, estimates the feature-query scan, and loads the trusted fitted pipeline and ordered feature list. It sorts by descending score and ascending user ID, making tie-breaking independent of query-return order.

A staging table and date-scoped `MERGE` update existing scores, insert new ones, and remove stale rows for that date. [Notebook 07](../notebooks/07_batch_scoring.ipynb) audits the June 6 run: **49,298 users, 49,298 unique ranks, and ranks spanning 1–49,298**. [Offline tests](../tests/test_score_users.py) exercise input validation, score validity, deterministic ties, allowed missing values, and query scan rejection.

This completes the historical batch workflow. A production extension would require verified labels, confirmation-aware backtesting, scheduling, monitoring, model/version lifecycle management, and review feedback. To inspect the code without cloud access—or supply the local inputs needed for a full rebuild—start with the [reproduction guide](reproducing.md).
