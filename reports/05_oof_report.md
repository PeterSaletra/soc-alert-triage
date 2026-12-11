# Out-of-fold IDS alerts for training (step 5)

IDS config `rf_default` {}. 5 folds, class-stratified, grouped by `group` (seed 42). For each fold a fresh IDS (imputer medians, feature selection, RF) is fitted on the other folds of the train split only. Validation and test were not read to build this.

## Folds

| fold | fit rows | scored rows | scored groups | selected feats (shared with final IDS) | alerts | false alarms | missed attacks |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1,091,549 | 273,051 | 165 | 30 (29) | 21,450 | 17 | 56 |
| 1 | 1,091,671 | 272,929 | 166 | 30 (29) | 21,375 | 20 | 10 |
| 2 | 1,091,561 | 273,039 | 164 | 30 (30) | 21,065 | 13 | 425 |
| 3 | 1,091,902 | 272,698 | 165 | 30 (29) | 21,148 | 32 | 19 |
| 4 | 1,091,717 | 272,883 | 165 | 30 (29) | 21,300 | 20 | 40 |

## OOF predictions over the whole train split

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 1,257,712 | 101 | 1 |
| **DoS Hulk** | 543 | 102,774 | 0 |
| **FTP-Patator** | 7 | 0 | 3,462 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9996 | 0.9999 | 0.9997 | 1,257,814 |
| DoS Hulk | 0.9990 | 0.9947 | 0.9969 | 103,317 |
| FTP-Patator | 0.9997 | 0.9980 | 0.9988 | 3,469 |

macro-F1 0.9985 · accuracy 0.9995

Alerts: **106,338** → true 106,236, wrong attack type 0, **false alarms 102**; missed attacks 550.

## Why out-of-fold: the same IDS scoring its own training rows

IDS fitted on all of train, scoring train: alerts 106,788, false alarms **5**, missed attacks 3. Out-of-fold: false alarms **102**, missed 550. In-sample alerts would show the head almost no false alarms.

## Comparison of alert sources

| part | IDS | rows | alerts | true | false alarms | missed attacks |
|---|---|---:|---:|---:|---:|---:|
| train | out-of-fold | 1,364,600 | 106,338 | 106,236 | 102 | 550 |
| val | fit on train | 455,437 | 36,149 | 36,123 | 26 | 46 |
| test | fit on train | 454,969 | 35,689 | 35,663 | 26 | 34 |

IDS confidence (max class score) of train OOF alerts:

| outcome | n | median | p10 | p90 |
|---|---:|---:|---:|---:|
| true_alert | 106,236 | 1.0 | 1.0 | 1.0 |
| false_alarm | 102 | 0.64 | 0.53 | 0.847 |

## Alerts handed to the LLM trainer

| file | alerts | outcomes (rows) | outcomes (weighted) |
|---|---:|---|---|
| `alerts_train_full.jsonl` | 106,338 | {'true_alert': 106236, 'false_alarm': 102} | {'false_alarm': 102.0, 'true_alert': 106236.0} |
| `alerts_train.jsonl` | 30,000 | {'true_alert': 29898, 'false_alarm': 102} | {'false_alarm': 102.0, 'true_alert': 106236.0} |

Sampling (seed 42, budget 30,000): every false alarm, wrong-type alert, non-dominant-class alert and true alert with IDS confidence < 0.9 is kept; the rest (easy true alerts of the dominant class) is sampled uniformly and carries `meta.sample_weight` = n_easy / n_kept. All other alerts have weight 1.0.

By IDS prediction × outcome (sampled file, rows): {"DoS Hulk": {"true_alert": 26436, "false_alarm": 101}, "FTP-Patator": {"true_alert": 3462, "false_alarm": 1}}

Reject-if-IDS-confidence-below-t on full OOF train alerts (reference baseline):

| t | false alarms rejected | other alerts rejected |
|---:|---:|---:|
| 0.6 | 36/102 | 76/106,236 |
| 0.7 | 65/102 | 208/106,236 |
| 0.8 | 85/102 | 367/106,236 |
| 0.9 | 96/102 | 649/106,236 |
