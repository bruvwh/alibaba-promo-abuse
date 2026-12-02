# Documentation guide

[← Project overview](../README.md)

Start with the walkthrough for the project story, then use the reference pages to inspect a specific decision.

| Document | What it answers |
|---|---|
| [Project walkthrough](project_walkthrough.md) | What was built, why, and what did the analysis show? |
| [Prediction design](problem_definition.md) | What is one observation, who is eligible, and what does the label mean? |
| [Data provenance](data_provenance.md) | Which data is original, which is generated, and what is included here? |
| [Feature dictionary](feature_dictionary.md) | What are the exact 31 inputs and how are they calculated? |
| [Model card](model_card.md) | How was the model selected, how did it perform, and where do the claims stop? |
| [Reproduction guide](reproducing.md) | What can run offline, and what is needed for a full cloud rebuild? |
| [Figure provenance](assets/README.md) | Where do the README chart values come from? |

For executable evidence, use the [notebook guide](../notebooks/README.md), [warehouse guide](../dbt_promo_abuse/README.md), and [scoring implementation](../src/scoring/score_users.py).
