# Baseline Random Forest report

## Validation sweep (macro-F1)

| config | params | macro-F1 | fit s |
|---|---|---:|---:|
| rf_default | `{}` | 0.99808 | 49.5 |
| rf_balanced | `{'class_weight': 'balanced_subsample'}` | 0.99764 | 47.7 |
| rf_leaf5 | `{'min_samples_leaf': 5}` | 0.99848 | 48.1 |

Chosen: **rf_leaf5**

## Feature selection (fitted on train)

77 features → constant dropped 8 → correlated (|r|>0.98) dropped 18 → top-30 by RF importance.

Kept: `Bwd Packet Length Std`, `Max Packet Length`, `Bwd Packet Length Mean`, `Flow IAT Max`, `Packet Length Variance`, `Destination Port`, `Bwd Packet Length Max`, `Packet Length Mean`, `Fwd IAT Std`, `Flow IAT Std`, `Flow Packets/s`, `Flow Duration`, `Flow IAT Mean`, `Fwd IAT Mean`, `Fwd Header Length`, `Fwd Packet Length Mean`, `Idle Min`, `Fwd Packet Length Max`, `Bwd Header Length`, `Init_Win_bytes_backward`, `Init_Win_bytes_forward`, `Fwd Packet Length Std`, `Total Length of Fwd Packets`, `Total Fwd Packets`, `FIN Flag Count`, `Bwd IAT Mean`, `Fwd IAT Min`, `Bwd Packet Length Min`, `Fwd PSH Flags`, `Bwd Packets/s`

## Test

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,261 | 11 | 0 |
| **DoS Hulk** | 53 | 34,357 | 0 |
| **FTP-Patator** | 1 | 0 | 1,286 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9999 | 1.0000 | 0.9999 | 419,272 |
| DoS Hulk | 0.9997 | 0.9985 | 0.9991 | 34,410 |
| FTP-Patator | 1.0000 | 0.9992 | 0.9996 | 1,287 |

macro-F1 0.9995 · accuracy 0.9999

Alerts (IDS predicted an attack): **35,654** → true 35,643, wrong attack type 0, **false alarms 11** (by predicted class {'DoS Hulk': 11, 'FTP-Patator': 0}); missed attacks (predicted BENIGN) 54.

## Validation

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,249 | 19 | 0 |
| **DoS Hulk** | 54 | 34,938 | 0 |
| **FTP-Patator** | 8 | 0 | 1,169 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9999 | 1.0000 | 0.9999 | 419,268 |
| DoS Hulk | 0.9995 | 0.9985 | 0.9990 | 34,992 |
| FTP-Patator | 1.0000 | 0.9932 | 0.9966 | 1,177 |

macro-F1 0.9985 · accuracy 0.9998

Alerts (IDS predicted an attack): **36,126** → true 36,107, wrong attack type 0, **false alarms 19** (by predicted class {'DoS Hulk': 19, 'FTP-Patator': 0}); missed attacks (predicted BENIGN) 62.

## Test, ablation without Destination Port

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,245 | 25 | 2 |
| **DoS Hulk** | 100 | 34,310 | 0 |
| **FTP-Patator** | 3 | 0 | 1,284 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9998 | 0.9999 | 0.9998 | 419,272 |
| DoS Hulk | 0.9993 | 0.9971 | 0.9982 | 34,410 |
| FTP-Patator | 0.9984 | 0.9977 | 0.9981 | 1,287 |

macro-F1 0.9987 · accuracy 0.9997

Alerts (IDS predicted an attack): **35,621** → true 35,594, wrong attack type 0, **false alarms 27** (by predicted class {'DoS Hulk': 25, 'FTP-Patator': 2}); missed attacks (predicted BENIGN) 103.
