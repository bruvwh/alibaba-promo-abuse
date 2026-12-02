# Reproducing and checking the project

[Overview](../README.md) · [Project walkthrough](project_walkthrough.md) · [Model card](model_card.md)

There are two useful ways to explore this repository: inspect the saved experiment and run its offline checks, or rebuild the warehouse and models with the original local inputs. **A clean clone can run the offline tests; it cannot recreate the reported experiment without the source data and controlled-scenario inputs.**

## Start without cloud access

The notebooks retain their recorded results. Read them in GitHub, or follow the [walkthrough](project_walkthrough.md) for an explanation of the decisions and findings. No credentials or model download are needed to read the project.

From the repository root, create a test environment and run the same checks used by CI:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python scripts/check_repository.py
.venv/bin/python -m unittest discover -s tests -v
```

`requirements-test.txt` contains only the dependencies needed to import the scoring module and run its offline tests. Its bounded version ranges support a portable check environment; they are not a lockfile for reproducing fitted models. If you already have the full project `.venv`, use that environment instead of recreating it.

The scoring tests use fake models and BigQuery clients. They cover deterministic ranking of tied scores, duplicate users, invalid scores, expected versus unexpected missing predictors, and rejecting a query above the scan cap. They do not execute cloud queries or verify a live warehouse `MERGE`. The repository checker inspects files without executing notebooks. The GitHub Actions workflow runs these checks without cloud credentials; it does not retrain the model or reproduce the reported metrics.

## Inputs required for the recorded experiment

| Input | Expected location | Availability |
|---|---|---|
| Original offline history | `data/raw/ccf_offline_stage1_train.csv` | Not committed |
| Original online history | `data/raw/ccf_online_stage1_train.csv` | Not committed |
| Augmented offline history | `data/source/offline_events.csv` | Not committed |
| Augmented online history | `data/source/online_events.csv` | Not committed |
| Controlled episodes | `data/source/abuse_cases.csv` | Not committed |
| Generation metadata and original-file hashes | `data/source/generation_summary.json` | Not committed |
| Controlled-scenario generation code | `private/` | Private; not committed |
| Cloud profile | `dbt_promo_abuse/profiles.yml` | Local; create from the example |
| Comparison data and model artifacts | `data/processed/model_comparison/` | Produced by notebooks 04–06; ignored |

The public dataset contains coupon behavior, not confirmed abuse labels. Original CSVs alone therefore cannot reproduce the modeling results. The validator also checks the recorded source hashes and generated-data relationships; substitute inputs do not automatically satisfy this experiment's assertions. See the [problem definition](problem_definition.md) for label semantics and scope.

## Full analysis environment

The recorded workflow used Python 3.13 and a separate environment for dbt. `requirements.txt` is the original analysis-environment freeze, including notebook tooling and platform-specific packages. It is retained as a record of the experiment rather than a minimal cross-platform installation recipe.

For the original macOS environment:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

python3.13 -m venv .dbt-venv
.dbt-venv/bin/python -m pip install 'dbt-core==1.12.5' 'dbt-bigquery==1.12.1'
```

Those dbt versions are the versions recorded in the notebook build outputs. A fresh installation of the entire historical environment is separate from the offline checks. On another platform, resolve an appropriate analysis environment deliberately; the full freeze includes macOS-only `appnope`. Do not silently replace the training stack and assume old joblib artifacts will behave identically. Load only trusted artifacts produced by your own notebook run.

## Configure your cloud project

Use a Google Cloud project with BigQuery enabled and an existing GCS bucket compatible with the US warehouse location. Your credentials need permission to upload/read the source objects, submit BigQuery jobs, and create or update the project's datasets and tables.

Set your own identifiers, authenticate with Application Default Credentials, and create the local profile:

```bash
export DBT_PROJECT_ID="your-project-id"
export GOOGLE_CLOUD_PROJECT="$DBT_PROJECT_ID"
export PROMO_SOURCE_BUCKET="your-existing-bucket"

gcloud auth application-default login
cp -n dbt_promo_abuse/profiles.example.yml dbt_promo_abuse/profiles.yml
```

The example profile uses OAuth and reads `DBT_PROJECT_ID`. Keep its base dataset as `promo_abuse`: dbt combines it with custom model schemas to create `promo_abuse_staging`, `promo_abuse_canonical`, `promo_abuse_daily`, and `promo_abuse_features`. The raw loader writes `promo_abuse_raw`. The dbt source declaration uses the active target project.

The notebooks preserve the original experiment's project ID. Before executing them against your project, update `PROJECT_ID` in notebooks 03, 04, and 06, and `scoring_project_id` in notebook 07. In notebook 07, also add `"--project-id", scoring_project_id` to the scoring subprocess arguments, defining the variable before that call. The scoring CLI accepts `--project-id`; changing the dbt profile alone does not redirect notebook or CLI defaults.

Confirm profile resolution before building:

```bash
.dbt-venv/bin/dbt debug \
  --project-dir dbt_promo_abuse \
  --profiles-dir dbt_promo_abuse
```

This command checks the cloud connection. The explicit `--profiles-dir` avoids the earlier `Could not find profile named 'alibaba_promo_abuse'` error. The private profile and authentication material must remain outside version control.

## Validate and load the data

With all original and generated inputs present:

```bash
.venv/bin/python scripts/validate_source_data.py
.venv/bin/python src/ingestion/upload_source_to_gcs.py \
  --bucket "$PROMO_SOURCE_BUCKET"
.venv/bin/python src/ingestion/load_gcs_to_bigquery.py \
  --project "$DBT_PROJECT_ID" \
  --bucket "$PROMO_SOURCE_BUCKET"
```

The validator writes `reports/source_validation.json`. The uploader uses the `source/` prefix by default, skips matching objects, and rejects existing objects with different checksums. Keep that default prefix when using the current raw loader, which reads `source/` directly. The loader uses `WRITE_TRUNCATE`: rerunning it replaces the three raw tables. Upload checksums are an application safeguard, not a bucket retention policy.

Build the upstream warehouse and eligible population before warehouse-based EDA:

```bash
.dbt-venv/bin/dbt build \
  --project-dir dbt_promo_abuse \
  --profiles-dir dbt_promo_abuse \
  --indirect-selection buildable \
  --select +user_scoring_population stg_abuse_cases
```

The `+` includes the population's upstream dependencies. `stg_abuse_cases` is also selected because notebook 03 joins episode labels directly, while the population itself does not depend on them. Notebook 04 subsequently builds the feature, outcome-label, and modeling tables. The SQL tests include reconciliation to the recorded experiment's population totals; different generated inputs require a new experiment definition rather than simply ignoring failed assertions.

## Run the notebooks in order

Open notebooks with the `.venv` Python kernel. Use `notebooks/` as the working directory: notebooks 01 and 02 read `../data/raw` directly. Notebooks 04–07 also support execution from the repository root because they locate the project directory explicitly. Execute setup and fitting cells before dependent evaluation cells.

| Notebook | Required inputs | Produces or verifies |
|---|---|---|
| [01 Data audit](../notebooks/01_data_audit.ipynb) | Original CSV files | Source semantics, missingness, dates and entity overlap |
| [02 Modeling population](../notebooks/02_modeling_population.ipynb) | Original CSV files | Atomic-event prototype and eligibility comparison |
| [03 Behavioral EDA](../notebooks/03_behavioral_eda.ipynb) | Built warehouse population and source models | Training-period findings and user-cluster bootstrap |
| [04 Modeling dataset](../notebooks/04_modeling_dataset.ipynb) | Upstream warehouse, `.dbt-venv` and profile | Feature/label builds, logistic baseline, train/validation exports |
| [05 Model comparison](../notebooks/05_model_comparison.ipynb) | Notebook 04 exports | Local model comparisons, uncertainty and validation interpretation |
| [06 Final evaluation](../notebooks/06_final_test_evaluation.ipynb) | Notebook 04 exports and warehouse test rows | Locked-model refit, test evaluation and final artifacts |
| [07 Batch scoring](../notebooks/07_batch_scoring.ipynb) | Final model and warehouse features | Score write and output audit |

Notebook 05 uses local Parquet files; it does not need new warehouse queries. Notebook 06 should be reached after model selection is fixed. The saved test results are the final evaluation for this experiment, not another tuning dataset.

Under `data/processed/model_comparison/`, notebook 04 writes `train.parquet`, `validation.parquet`, `logistic_baseline.joblib`, and `feature_columns.json`. Notebook 06 writes `selected_gradient_boosting.joblib` and `final_test_scores.parquet`. Preserve the ordered feature metadata with the fitted model.

## Score a historical date

After the feature table and final artifacts exist:

```bash
.venv/bin/python src/scoring/score_users.py \
  --prediction-date 2016-06-06 \
  --project-id "$DBT_PROJECT_ID"
```

This command **writes** to `<project>.promo_abuse_features.user_risk_scores`. It scores the eligible population for one date, sorts scores with user ID as the tie-breaker, and replaces that date's current rows through staging and `MERGE`. Reruns update the scoring timestamp and remove stale rows for that date; the table does not preserve a separate history for every model version.

The feature read has a dry-run estimate and a 1,000,000,000-byte billing cap. The cap is not a global limit on subsequent DDL or `MERGE` statements. Use a prediction date in the built historical schedule, February 1 through June 6, 2016; arbitrary future dates are not supported by this fixed dataset.

The recorded June 6 audit verified 49,298 users, unique ranks from 1 through 49,298, valid scores, and one model version. Notebook 07 contains the audit query. This is evidence for that historical batch, not a continuously monitored deployment.
