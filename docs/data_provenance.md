# Data provenance and controlled scenarios

[← Documentation guide](README.md) · [Prediction design](problem_definition.md)

## Original behavioral data

The source is Alibaba Tianchi's [Coupon Usage Data for O2O](https://tianchi.aliyun.com/dataset/59), originally associated with coupon-use prediction. This project uses the online and offline training histories, with behavior dated January through June 2016. The original source files are kept separately from generated inputs and are not distributed in this repository.

| Original file | Rows | Distinct users | Meaning of a source row |
|---|---:|---:|---|
| `ccf_offline_stage1_train.csv` | 1,754,884 | 539,438 | Offline coupon receipt and/or purchase information |
| `ccf_online_stage1_train.csv` | 11,429,826 | 762,858 | Online click, purchase, or coupon receipt |

These counts come from [notebook 01](../notebooks/01_data_audit.ipynb). A source row is not necessarily an atomic event: an offline receipt followed by a redemption yields two dated events downstream. The channels share 267,448 user IDs. Merchant IDs have no observed overlap and are treated as separate namespaces.

### Important source semantics

- Online action codes are `0` for click, `1` for purchase, and `2` for coupon receipt.
- Offline coupon fields can be absent on ordinary purchases. A missing transaction date can mean a received coupon was not observed redeemed.
- `Date_received` and `Date` describe different events; the feature pipeline uses the appropriate date for each.
- Identical-looking rows are retained. Without transaction IDs or precise timestamps, their equivalence does not prove they are duplicate logical events.
- Distance is a coarse offline field, not exact geography. Device, IP, payment identity, account age, session attribution, and transaction value are unavailable.

## What was constructed

The public source has no confirmed promotion-abuse labels. A private, seeded generator created controlled episodes and added associated behavior to copies of the original histories. It produced `offline_events.csv`, `online_events.csv`, `abuse_cases.csv`, and `generation_summary.json`.

| Generated-data measure | Recorded value |
|---|---:|
| Controlled episodes and selected users | 8,250 each |
| Offline rows added | 43,514 |
| Online rows added | 126,564 |
| Final offline source rows | 1,798,398 |
| Final online source rows | 11,556,390 |
| Total generated behavioral source rows | 13,354,788 |

The generation used seed `20260925` and four internal profiles with different channel and activity patterns. Each selected user received at most one episode. Episodes were assigned within weekly outcome windows; precursor behavior was also injected **before** prediction dates. Episode records contain user, channel, start, end, and confirmation dates. These metadata are not model predictors.

The distinction is essential: historical features exclude future events, but the injected precursor rules still create predictive signal. Keeping labels in a separate table prevents direct label-column use; it does not make the benchmark independent of the scenario design. Good performance here demonstrates learning the controlled scenarios on real background activity.

The private generator and its inputs are not supplied with a clean clone. This page describes their role and recorded outputs; it is not a complete generation specification. The generated counts are recorded in the local generation summary and source-validation report, rather than a versioned public dataset.

## Validation and storage

The [source validator](../scripts/validate_source_data.py) checks original-file hashes, schemas, date and action validity, counts, episode uniqueness and date order, original-user membership, and matching injected behavior in the required channels. The recorded report passed with no episodes missing the required channel behavior.

The [GCS uploader](../src/ingestion/upload_source_to_gcs.py) skips an existing object if its checksum matches and rejects differing content at the same name. This is an application-level safeguard, not a bucket immutability policy. The [BigQuery loader](../src/ingestion/load_gcs_to_bigquery.py) loads three raw tables with explicit schemas and `WRITE_TRUNCATE`; reruns replace those tables.

Raw and generated CSVs, private generation logic, validation reports, credentials, and fitted models remain outside version control. Saved notebook outputs and code are available for review. Dataset access and use remain subject to the source provider's terms; this repository does not redistribute or grant rights to the source data.

## From episodes to modeling observations

The warehouse maps episodes onto eligible user-weeks. The final dataset has 723,474 observations and 8,250 positive user-weeks across 19 dates. An observation is positive when its next-seven-day interval overlaps an episode. It is not necessarily a new episode onset, and a negative label only means no recorded controlled episode overlaps that window.

The implementation records `confirmed_date` but does not filter labels by when confirmations would have become available at a historical training cutoff. That limitation and the short test period are documented in the [model card](model_card.md).
