# Out-of-fold IDS alerts for training (step 5)

IDS config `rf_leaf5` {'min_samples_leaf': 5}. 5 folds, class-stratified, grouped by `group` (seed 42). For each fold a fresh IDS (imputer medians, feature selection, RF) is fitted on the other folds of the train split only. Validation and test were not read to build this.

## Folds

| fold | fit rows | scored rows | scored groups | selected feats (shared with final IDS) | alerts | false alarms | missed attacks |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1,091,549 | 273,051 | 165 | 30 (29) | 21,418 | 11 | 82 |
| 1 | 1,091,671 | 272,929 | 166 | 30 (29) | 21,359 | 12 | 18 |
| 2 | 1,091,561 | 273,039 | 164 | 30 (30) | 21,026 | 4 | 455 |
| 3 | 1,091,902 | 272,698 | 165 | 30 (29) | 21,116 | 17 | 36 |
| 4 | 1,091,717 | 272,883 | 165 | 30 (29) | 21,258 | 11 | 73 |

## OOF predictions over the whole train split

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 1,257,759 | 55 | 0 |
| **DoS Hulk** | 657 | 102,660 | 0 |
| **FTP-Patator** | 7 | 0 | 3,462 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9995 | 1.0000 | 0.9997 | 1,257,814 |
| DoS Hulk | 0.9995 | 0.9936 | 0.9965 | 103,317 |
| FTP-Patator | 1.0000 | 0.9980 | 0.9990 | 3,469 |

macro-F1 0.9984 · accuracy 0.9995

Alerts: **106,177** → true 106,122, wrong attack type 0, **false alarms 55**; missed attacks 664.

## Why out-of-fold: the same IDS scoring its own training rows

IDS fitted on all of train, scoring train: alerts 106,648, false alarms **35**, missed attacks 173. Out-of-fold: false alarms **55**, missed 664. In-sample alerts would show the head almost no false alarms.

## Comparison of alert sources

| part | IDS | rows | alerts | true | false alarms | missed attacks |
|---|---|---:|---:|---:|---:|---:|
| train | out-of-fold | 1,364,600 | 106,177 | 106,122 | 55 | 664 |
| val | fit on train | 455,437 | 36,126 | 36,107 | 19 | 62 |
| test | fit on train | 454,969 | 35,654 | 35,643 | 11 | 54 |

IDS confidence (max class score) of train OOF alerts:

| outcome | n | median | p10 | p90 |
|---|---:|---:|---:|---:|
| true_alert | 106,122 | 1.0 | 1.0 | 1.0 |
| false_alarm | 55 | 0.5954 | 0.5286 | 0.7268 |

## Alerts handed to the LLM trainer

| file | alerts | outcomes (rows) | outcomes (weighted) |
|---|---:|---|---|
| `alerts_train_full.jsonl` | 106,177 | {'true_alert': 106122, 'false_alarm': 55} | {'false_alarm': 55.0, 'true_alert': 106122.0} |
| `alerts_train.jsonl` | 30,000 | {'true_alert': 29945, 'false_alarm': 55} | {'false_alarm': 55.0, 'true_alert': 106122.0} |

Sampling (seed 42, budget 30,000): every false alarm, wrong-type alert, non-dominant-class alert and true alert with IDS confidence < 0.9 is kept; the rest (easy true alerts of the dominant class) is sampled uniformly and carries `meta.sample_weight` = n_easy / n_kept. All other alerts have weight 1.0.

By IDS prediction × outcome (sampled file, rows): {"DoS Hulk": {"true_alert": 26483, "false_alarm": 55}, "FTP-Patator": {"true_alert": 3462}}

Reject-if-IDS-confidence-below-t on full OOF train alerts (reference baseline):

| t | false alarms rejected | other alerts rejected |
|---:|---:|---:|
| 0.6 | 30/55 | 135/106,122 |
| 0.7 | 45/55 | 328/106,122 |
| 0.8 | 53/55 | 604/106,122 |
| 0.9 | 55/55 | 1,053/106,122 |
