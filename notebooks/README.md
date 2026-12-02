# Notebook guide

These seven notebooks record the project from source audit to a ranked batch in BigQuery. Saved outputs let you inspect the analysis directly on GitHub. Running the complete workflow requires local data, generated scenarios, cloud credentials, and model artifacts; see the [reproduction guide](../docs/reproducing.md).

**For a short review:** start with [final test results](06_final_test_evaluation.ipynb), then read [model comparison](05_model_comparison.ipynb) and the final cross-channel bootstrap in [behavioral EDA](03_behavioral_eda.ipynb). For the full development sequence, follow the table below.

## Reading and execution order

| Notebook | Question answered | Dependencies and effects |
|---|---|---|
| [01 · Source audit](01_data_audit.ipynb) | What do rows, missing values, dates, and identifiers mean? | Reads original local CSVs. |
| [02 · Population design](02_modeling_population.ipynb) | Which users have enough recent promotion history to score? | Reads original CSVs; compares eligibility across 19 dates. |
| [03 · Behavioral EDA](03_behavioral_eda.ipynb) | Which historical patterns distinguish the controlled outcomes? | Reads built warehouse tables; uses training dates only. |
| [04 · Modeling dataset and baseline](04_modeling_dataset.ipynb) | Are the features usable, and how strong is a logistic baseline? | Builds/tests dbt tables; reads train/validation; exports local artifacts. |
| [05 · Model comparison](05_model_comparison.ipynb) | Do nonlinear models improve validation ranking? | Reads notebook 04 artifacts; fits and compares models locally. No cloud or test-data reads. |
| [06 · Final evaluation](06_final_test_evaluation.ipynb) | How does the locked model perform on later weeks? | Refits on train plus validation; reads the BigQuery test split; exports final model and scores. |
| [07 · Batch scoring](07_batch_scoring.ipynb) | Can the model produce a valid ranked batch? | Loads the final model, reads features, **writes score rows to BigQuery**, then audits the output. |

There is an engineering step between notebooks 02 and 03: controlled source generation and validation, ingestion, and the upstream dbt builds. Notebook numbering is a reading sequence, not a replacement for those prerequisites.

## Results to look for

- **Audit:** 13,184,710 original source rows; shared users link channels, while merchants remain separate. Duplicate-looking rows are retained because transaction IDs are absent.
- **EDA:** the both-accelerating subgroup has an 18.074% positive rate versus 0.487% for neither; the user-cluster bootstrap accounts for repeated user-weeks.
- **Baseline:** 31 inputs produce logistic validation average precision of 0.17376. A log-count variant raises ROC-AUC but lowers average precision, illustrating why metric choice matters.
- **Selection:** 31-leaf histogram gradient boosting reaches validation average precision of 0.40242. Within-week permutation importance describes reliance of the training-fitted candidate.
- **Final test:** average precision 0.39763; at 250 reviews per week, 433 positives found in 750 reviews, with 57.73% precision and 27.95% recall.
- **Batch audit:** 49,298 users scored for June 6, with unique user IDs and consecutive ranks.

The original dataset has no verified abuse labels. Model and EDA results use controlled episodes and injected behavioral signals, so they describe this constructed benchmark. Counts in notebooks 01–02 refer to original data; later notebooks use generated source copies. Evaluation counts are user-weeks unless explicitly identified as distinct users.

## Execution notes

Use the project analysis environment and execute setup cells before dependent sections. Notebooks 01–02 use relative paths from the `notebooks/` directory. Later notebooks locate the repository from either its root or the notebook directory. Notebook 05 requires its fitting cells in the active kernel before comparing or explaining candidates; some earlier comparison cells show the fuller candidate set after being rerun during refinement.

Saved outputs retain the original execution evidence, including local artifact paths and a nonfatal pandas-gbq future-dependency warning in notebook 07. They are historical run results, not a live status display. No notebook needs to be executed simply to read the findings.

For the implementation behind these analyses, see the [feature definitions](../docs/feature_dictionary.md), [model card](../docs/model_card.md), and [scoring CLI](../src/scoring/score_users.py).
