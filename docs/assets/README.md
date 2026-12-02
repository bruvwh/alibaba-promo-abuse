# README figure provenance

[← Documentation guide](../README.md)

`review_capacity.png` visualizes the **saved** held-out capacity table in [notebook 06](../../notebooks/06_final_test_evaluation.ipynb). It shows precision and recall at 100, 250, and 500 reviews per prediction date, aggregated across the three test dates.

| Weekly capacity | Reviewed | Total positives | True positives | False positives |
|---:|---:|---:|---:|---:|
| 100 | 300 | 1,549 | 242 | 58 |
| 250 | 750 | 1,549 | 433 | 317 |
| 500 | 1,500 | 1,549 | 608 | 892 |

Precision is true positives divided by reviewed observations. Recall is true positives divided by total positives. The chart calculates percentages from counts and rounds to one decimal place. These are user-weeks with controlled labels, not verified fraud cases or necessarily distinct people.

To regenerate, use an environment with Matplotlib (included in the full analysis environment):

```bash
.venv/bin/python scripts/build_readme_figures.py
```

The script finds the table by its column names rather than a notebook cell index, checks count consistency, and writes the PNG. It does not execute notebook cells, retrain models, read private data, or query BigQuery. The lightweight offline-test dependencies do not include Matplotlib.
