# Verification of data, reports and alert cards (step 6)

**63/63 checks passed.** Produced by `scripts/06_verify.py` from the files of steps 1-5.

| | check | detail |
|---|---|---|
| ok | split/train: rows and class counts equal 02_split_report | 1364600 {'BENIGN': 1257814, 'DoS Hulk': 103317, 'FTP-Patator': 3469} |
| ok | split/val: rows and class counts equal 02_split_report | 455437 {'BENIGN': 419268, 'DoS Hulk': 34992, 'FTP-Patator': 1177} |
| ok | split/test: rows and class counts equal 02_split_report | 454969 {'BENIGN': 419272, 'DoS Hulk': 34410, 'FTP-Patator': 1287} |
| ok | split: three parts sum to rows after cleaning | {'BENIGN': 2096354, 'DoS Hulk': 172719, 'FTP-Patator': 5933} |
| ok | split: raw counts in 01 and 02 reports agree |  |
| ok | split: uid unique across all parts |  |
| ok | split: no group shared between parts |  |
| ok | split: no identical 77-feature vector shared between parts | {'train&val': 0, 'train&test': 0, 'val&test': 0} |
| ok | split: no repeated feature vector inside a part |  |
| ok | split: fold column matches config |  |
| ok | split: no +-Inf left in features |  |
| ok | features: same count in 01 report, 03 report and parquet | 77 / 77 / 77 |
| ok | features: no bookkeeping column or label among features |  |
| ok | features: selected list in report equals saved model |  |
| ok | features: model uses exactly the parquet features |  |
| ok | leakage: imputer medians equal train-only medians |  |
| ok | rf report: chosen config has best validation macro-F1 | {'rf_default': 0.9985298089542182, 'rf_balanced': 0.9976439974488143, 'rf_leaf5': 0.9976387651591794} |
| ok | preds/val: one prediction per row of the split, labels agree |  |
| ok | rf report/val: confusion matrix recomputed from predictions |  |
| ok | rf report/val: alert counts recomputed from predictions | {'n_alerts': 36149, 'true_alert': 36123, 'wrong_attack_type': 0, 'false_alarm': 26, 'missed_attack': 46, 'false_alarm_by |
| ok | preds/test: one prediction per row of the split, labels agree |  |
| ok | rf report/test: confusion matrix recomputed from predictions |  |
| ok | rf report/test: alert counts recomputed from predictions | {'n_alerts': 35689, 'true_alert': 35663, 'wrong_attack_type': 0, 'false_alarm': 26, 'missed_attack': 34, 'false_alarm_by |
| ok | oof: exactly one prediction per train row |  |
| ok | oof: every group sits in one fold |  |
| ok | oof: fold sizes equal 05 report |  |
| ok | oof: labels agree with train split |  |
| ok | alerts/train: record keys and meta keys as in schema |  |
| ok | alerts/train: id unique, prefixed with split, meta.split correct |  |
| ok | alerts/train: ids_source is out_of_fold |  |
| ok | alerts/train: every card has the fixed line format |  |
| ok | alerts/train: uid belongs to the train split only |  |
| ok | alerts/train: card and reference rebuilt from parquet match (106,338 alerts) | 0 mismatches |
| ok | alerts/train: one alert per row the IDS flagged | 106338 vs 106338 |
| ok | alerts/train_sampled: record keys and meta keys as in schema |  |
| ok | alerts/train_sampled: id unique, prefixed with split, meta.split correct |  |
| ok | alerts/train_sampled: ids_source is out_of_fold |  |
| ok | alerts/train_sampled: every card has the fixed line format |  |
| ok | alerts/train_sampled: uid belongs to the train split only |  |
| ok | alerts/train_sampled: card and reference rebuilt from parquet match (30,000 alerts) | 0 mismatches |
| ok | alerts/val: record keys and meta keys as in schema |  |
| ok | alerts/val: id unique, prefixed with split, meta.split correct |  |
| ok | alerts/val: ids_source is fit_on_train |  |
| ok | alerts/val: every card has the fixed line format |  |
| ok | alerts/val: uid belongs to the val split only |  |
| ok | alerts/val: card and reference rebuilt from parquet match (36,149 alerts) | 0 mismatches |
| ok | alerts/val: one alert per row the IDS flagged | 36149 vs 36149 |
| ok | alerts/test: record keys and meta keys as in schema |  |
| ok | alerts/test: id unique, prefixed with split, meta.split correct |  |
| ok | alerts/test: ids_source is fit_on_train |  |
| ok | alerts/test: every card has the fixed line format |  |
| ok | alerts/test: uid belongs to the test split only |  |
| ok | alerts/test: card and reference rebuilt from parquet match (35,689 alerts) | 0 mismatches |
| ok | alerts/test: one alert per row the IDS flagged | 35689 vs 35689 |
| ok | alerts report/val: summary equals jsonl |  |
| ok | alerts report/test: summary equals jsonl |  |
| ok | oof report: full-train alert counts equal jsonl |  |
| ok | oof report: sampled alert count equals jsonl |  |
| ok | sampling: sampled alerts are a subset of the full OOF alerts |  |
| ok | sampling: every false alarm / wrong-type alert kept | 102 of them |
| ok | sampling: weighted counts reproduce the full outcome counts | {'false_alarm': 102.0, 'true_alert': 106236.0} vs {'true_alert': 106236, 'false_alarm': 102} |
| ok | separation: no uid shared between train, val, test alerts |  |
| ok | separation: no group shared between train, val, test alerts |  |

## Information (not pass/fail)

- Identical card text appearing in two parts (distinct texts shared): {'train&val': 816, 'train&test': 1024, 'val&test': 608}. Of those shared between train and test, 0 have differing outcomes.
- 178,176 alerts in train(full)+val+test carry 171,503 distinct card texts.
