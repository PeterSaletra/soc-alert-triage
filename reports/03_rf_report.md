# Baseline Random Forest report

## Validation sweep (macro-F1)

| config | params | macro-F1 | fit s |
|---|---|---:|---:|
| rf_default | `{}` | 0.99853 | 41.7 |
| rf_balanced | `{'class_weight': 'balanced_subsample'}` | 0.99764 | 39.1 |
| rf_leaf5 | `{'min_samples_leaf': 5}` | 0.99764 | 41.7 |

Chosen: **rf_default**

## Feature selection (fitted on train)

77 features → constant dropped 8 → correlated (|r|>0.98) dropped 18 → top-30 by RF importance.

Kept: `Bwd Packet Length Std`, `Max Packet Length`, `Bwd Packet Length Mean`, `Flow IAT Max`, `Packet Length Variance`, `Destination Port`, `Bwd Packet Length Max`, `Packet Length Mean`, `Fwd IAT Std`, `Flow IAT Std`, `Flow Packets/s`, `Flow Duration`, `Idle Min`, `Flow IAT Mean`, `Fwd IAT Mean`, `Fwd Header Length`, `Fwd Packet Length Mean`, `Fwd Packet Length Max`, `Bwd Header Length`, `Init_Win_bytes_backward`, `Init_Win_bytes_forward`, `Fwd Packet Length Std`, `Total Length of Fwd Packets`, `Total Fwd Packets`, `FIN Flag Count`, `Bwd IAT Mean`, `Fwd IAT Min`, `Fwd PSH Flags`, `Bwd Packet Length Min`, `Bwd Packets/s`

## Test

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,246 | 26 | 0 |
| **DoS Hulk** | 33 | 34,377 | 0 |
| **FTP-Patator** | 1 | 0 | 1,286 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9999 | 0.9999 | 0.9999 | 419,272 |
| DoS Hulk | 0.9992 | 0.9990 | 0.9991 | 34,410 |
| FTP-Patator | 1.0000 | 0.9992 | 0.9996 | 1,287 |

macro-F1 0.9996 · accuracy 0.9999

Alerts (IDS predicted an attack): **35,689** → true 35,663, wrong attack type 0, **false alarms 26** (by predicted class {'DoS Hulk': 26, 'FTP-Patator': 0}); missed attacks (predicted BENIGN) 34.

## Validation

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,242 | 26 | 0 |
| **DoS Hulk** | 38 | 34,954 | 0 |
| **FTP-Patator** | 8 | 0 | 1,169 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9999 | 0.9999 | 0.9999 | 419,268 |
| DoS Hulk | 0.9993 | 0.9989 | 0.9991 | 34,992 |
| FTP-Patator | 1.0000 | 0.9932 | 0.9966 | 1,177 |

macro-F1 0.9985 · accuracy 0.9998

Alerts (IDS predicted an attack): **36,149** → true 36,123, wrong attack type 0, **false alarms 26** (by predicted class {'DoS Hulk': 26, 'FTP-Patator': 0}); missed attacks (predicted BENIGN) 46.

## Test, ablation without Destination Port

| true \ pred | BENIGN | DoS Hulk | FTP-Patator |
|---|---:|---:|---:|
| **BENIGN** | 419,212 | 57 | 3 |
| **DoS Hulk** | 54 | 34,356 | 0 |
| **FTP-Patator** | 2 | 0 | 1,285 |

| class | precision | recall | F1 | support |
|---|---:|---:|---:|---:|
| BENIGN | 0.9999 | 0.9999 | 0.9999 | 419,272 |
| DoS Hulk | 0.9983 | 0.9984 | 0.9984 | 34,410 |
| FTP-Patator | 0.9977 | 0.9984 | 0.9981 | 1,287 |

macro-F1 0.9988 · accuracy 0.9997

Alerts (IDS predicted an attack): **35,701** → true 35,641, wrong attack type 0, **false alarms 60** (by predicted class {'DoS Hulk': 57, 'FTP-Patator': 3}); missed attacks (predicted BENIGN) 56.
