# Alibaba O2O Promotion-Abuse Risk Scoring

**From online and offline coupon behavior to a weekly, ranked investigation queue.**

An end-to-end portfolio project using **Python, BigQuery, dbt, and scikit-learn**: audit behavioral data, build historical features, compare models over time, and persist ranked batch scores.

**Benchmark scope:** the public data has no verified abuse labels. This project adds controlled abuse episodes and associated behavior to copies of the source data. Results measure those constructed scenarios, including their injected signals—not real-world fraud-detection performance.

| Data pipeline | Modeling dataset | Held-out evaluation | Batch output |
|---|---|---|---|
| 13.35 million generated source rows | 723,474 user-weeks · 31 predictors | 0.398 average precision | 49,298 users scored for one date |

## Start here

- **Understand the project:** [walkthrough](docs/project_walkthrough.md) — decisions, findings, and how the pieces connect.
- **Assess the model:** [model card](docs/model_card.md) — selection, held-out results, and limitations.
- **Inspect the implementation:** [feature SQL](dbt_promo_abuse/models/features/user_behavior_features.sql), [scoring CLI](src/scoring/score_users.py), and [notebook guide](notebooks/README.md).
- **Run local checks or rebuild:** [reproduction guide](docs/reproducing.md) — clearly separates offline checks from cloud steps and private inputs.

## The question

With a limited number of accounts to review each week, which eligible users should be investigated first?

Each prediction represents **one user on one weekly date**. It uses the preceding 30 days of behavior to rank overlap with a controlled abuse episode in the next seven days. Eligibility requires at least five historical events and one coupon receipt. Scores support a review queue; the implementation does not perform enforcement.

## Results and review capacity

The selected **histogram gradient boosting** model was chosen on validation, refit on training plus validation, and evaluated on three later test weeks: **137,183 user-weeks, 1,549 positives, 1.129% prevalence**.

| Held-out test metric | Selected model | Constant-prevalence reference |
|---|---:|---:|
| Average precision | **0.39763** | 0.01129 |
| ROC-AUC | **0.95952** | 0.50000 |
| Brier score ↓ | **0.00866** | 0.01116 |
| Log loss ↓ | **0.03508** | 0.06186 |

Average precision summarizes the precision–recall ranking; it is not classification accuracy. For a review team, the more concrete question is how many positive cases appear near the top:

![Held-out review capacity tradeoff: 100 reviews per week gives 80.7% precision and 15.6% recall; 250 gives 57.7% and 28.0%; 500 gives 40.5% and 39.3%. Controlled labels across three test weeks.](docs/assets/review_capacity.png)

| Reviews per week | Reviews across test | Positive user-weeks found | False positives | Precision | Recall |
|---:|---:|---:|---:|---:|---:|
| 100 | 300 | 242 | 58 | 80.7% | 15.6% |
| **250** | **750** | **433** | **317** | **57.7%** | **28.0%** |
| 500 | 1,500 | 608 | 892 | 40.5% | 39.3% |

At 250 reviews per week, the queue contains **433 positive user-weeks out of 750 reviewed**, but still misses 1,116 positives. Increasing capacity improves coverage while lowering precision. These are illustrative capacities and user-week counts, not an approved policy or counts of unique customers.

Source: saved outputs in [final test evaluation](notebooks/06_final_test_evaluation.ipynb). The chart is [rebuildable from those outputs](docs/assets/README.md) without querying the warehouse or retraining.

## How it works

```mermaid
flowchart TD
    A[Original history and controlled source copies] --> B[Python validation and GCS to BigQuery ingestion]
    B --> C[dbt staging, atomic events, and daily aggregates]
    C --> D[Weekly historical features and separate outcome labels]
    D --> E[Chronological model comparison and held-out evaluation]
    E -->|Saved model pipeline| F[Batch scoring CLI]
    D -->|Historical features only| F
    F --> G[Ranked user scores in BigQuery]
```

The warehouse contains **11 dbt models** across staging, canonical, daily, and feature layers. [Warehouse guide →](dbt_promo_abuse/README.md)

### Decisions that matter

- **Correct event timing.** An offline source row can contain a coupon receipt and a later purchase. Canonical SQL splits them into separate dated events so a later redemption is not assigned to the earlier receipt date.
- **Historical features and separate outcomes.** All predictors use `[prediction_date − 30 days, prediction_date)`. Labels use episode overlap with `[prediction_date, prediction_date + 7 days)`.
- **Meaningful missingness.** No event in the history window becomes recency 31; an undefined redemption ratio receives a missingness flag. All preprocessing stays inside the model pipeline.
- **Repeated-user uncertainty.** Validation bootstrap draws keep each user's observations together rather than treating every week as an independent customer.
- **Predictable batch output.** The scoring CLI validates inputs, caps the feature-query scan, breaks score ties by user ID, and replaces one date's score population through a staging table and `MERGE`.

## What the analysis found

1. **More activity did not always mean more risk.** Training positive rates peaked in the middle redemption-count buckets and declined in the extreme tail. That motivated testing nonlinear models alongside logistic regression.
2. **Cross-channel timing identified a small high-risk group.** When both online clicks and offline redemptions accelerated, the training positive rate was 18.07%, versus 0.49% for neither. The direction held across all 13 training weeks; user-cluster resampling supported a large gap. The group covered only about 8% of training positives.
3. **Activity frequency and recency mattered to the fitted model.** Within-week permutation analysis on validation showed the largest average-precision drops for online active days, click recency, and offline active days.

These associations are findings within the constructed benchmark. See the [EDA notebook](notebooks/03_behavioral_eda.ipynb) and [interpretation walkthrough](docs/project_walkthrough.md) for denominator checks, weekly support, and uncertainty.

### Model selection was chronological

| Split | Prediction dates in 2016 | User-weeks | Positives |
|---|---|---:|---:|
| Training | February 1–April 25 | 483,431 | 5,552 |
| Validation | May 2–May 16 | 102,860 | 1,149 |
| Test | May 23–June 6 | 137,183 | 1,549 |

| Validation candidate | Average precision | ROC-AUC |
|---|---:|---:|
| Logistic baseline | 0.17376 | 0.90998 |
| Best forest by AP · depth 30, minimum leaf 10 | 0.36974 | 0.95019 |
| **Selected boosting · 31 leaves** | **0.40242** | **0.95814** |

The experiments included logistic regularization and log-count variants, five forest configurations, and two boosting configurations. The [comparison notebook](notebooks/05_model_comparison.ipynb) contains the full results. Validation intervals are conditional on that comparison; they are not selection-adjusted test intervals.

## Explore the repository

| Location | Purpose |
|---|---|
| [notebooks/](notebooks/README.md) | Seven saved analyses, from source audit to scoring audit |
| [dbt_promo_abuse/](dbt_promo_abuse/README.md) | Warehouse models, schema checks, and reconciliation tests |
| [src/ingestion/](src/ingestion/) | Checksum-aware GCS upload and explicit-schema BigQuery loading |
| [src/scoring/score_users.py](src/scoring/score_users.py) | Single-date batch ranking and persistence |
| [tests/](tests/) | Offline tests for scoring validation and deterministic ranking |
| [scripts/](scripts/) | Source validation, repository checks, and figure generation |
| [docs/](docs/README.md) | Prediction design, data provenance, feature dictionary, model card, and setup |

## Try the offline checks

From a clone, with Python 3.13:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python scripts/check_repository.py
.venv/bin/python -m unittest discover -s tests -v
```

This path uses fake clients and requires **no source data, model artifact, or Google Cloud credentials**. GitHub Actions runs the same checks. It checks the repository and scoring logic; it does not rerun the model experiment or a BigQuery `MERGE`.

A full rebuild needs the original and generated source files, private scenario generator, model environment, and cloud access. Those are not bundled with the repository. The [reproduction guide](docs/reproducing.md) lists what is available, what must be supplied, and which commands write to the warehouse.

## Scope and next steps

This is a completed historical batch portfolio workflow. The strongest evidence is the explicit data model, temporal feature construction, documented model comparison, saved evaluation, and audited scoring run.

The main limits are controlled labels with injected precursor signals, only three held-out weeks, recurring users across splits, and imperfect probability calibration. The label SQL does not simulate when delayed confirmations would have become available for training. Scheduling, monitoring, real investigator feedback, and external validation remain extensions. See the [model card](docs/model_card.md) for the full boundaries.

Original source: Alibaba Tianchi [Coupon Usage Data for O2O](https://tianchi.aliyun.com/dataset/59). [Data provenance and scenario design →](docs/data_provenance.md)
