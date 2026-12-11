# Alert card samples (test split)

Test alerts: 35,689 · outcomes {'true_alert': 35663, 'false_alarm': 26}.
Cards below are the exact LLM input text. The `Reference` line is evaluation-only and is not part of the card.

## False alarms (26: real BENIGN flagged by IDS)

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.41, DoS Hulk 0.59, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 90
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 22222.22
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.39, DoS Hulk 0.61, FTP-Patator 0.00
Flow observations:
- Destination port: 22
- Flow duration (microseconds): 2
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 1000000.00
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 290
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.40, DoS Hulk 0.60, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 522
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 3831.42
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.08, DoS Hulk 0.92, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 138
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 14492.75
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.45, DoS Hulk 0.55, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1094
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 1828.15
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.34, DoS Hulk 0.67, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 206
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 9708.74
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 251
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.27, DoS Hulk 0.73, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1039
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 1924.93
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.13, DoS Hulk 0.87, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 623
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 3210.27
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.32, DoS Hulk 0.68, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 116
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 17241.38
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.03, DoS Hulk 0.97, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 315
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 6349.21
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.41, DoS Hulk 0.59, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 167
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 11976.05
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.14, DoS Hulk 0.86, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 147
- Forward packets: 3
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 20408.16
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 251
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.05, DoS Hulk 0.95, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 266
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 7518.80
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.11, DoS Hulk 0.89, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 80
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 25000.00
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.46, DoS Hulk 0.54, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 2000000.00
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 305
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.04, DoS Hulk 0.96, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1003
- Forward packets: 3
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 2991.03
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.38, DoS Hulk 0.62, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 280
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 7142.86
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.30, DoS Hulk 0.70, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 459
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 4357.30
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.45, DoS Hulk 0.55, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1067
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 1874.41
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.37, DoS Hulk 0.63, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 1975
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 1012.66
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 242
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.43, DoS Hulk 0.57, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 117346
- Forward packets: 3
- Backward packets: 2
- Forward bytes: 421
- Backward bytes: 5817
- Flow bytes per second: 53159.03
- Flow packets per second: 42.61
- Mean forward packet size (bytes): 140.33
- Mean backward packet size (bytes): 2908.50
- SYN flags: 0
- ACK flags: 0
- PSH flags: 1
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 29200
- Initial TCP window backward (bytes): 123
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.45, DoS Hulk 0.54, FTP-Patator 0.01
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 17
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 117647.06
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 229
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.35, DoS Hulk 0.65, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 597
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 3350.08
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.39, DoS Hulk 0.61, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 0
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: n/a
- Flow packets per second: n/a
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 264
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.26, DoS Hulk 0.74, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 86
- Forward packets: 3
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 34883.72
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 251
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.15, DoS Hulk 0.85, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 344
- Forward packets: 2
- Backward packets: 0
- Forward bytes: 0
- Backward bytes: 0
- Flow bytes per second: 0.00
- Flow packets per second: 5813.95
- Mean forward packet size (bytes): 0.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): -1
```
Reference: {'label': 'BENIGN', 'outcome': 'false_alarm'}

## True alerts (random sample, up to 3 per attack)

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.00, DoS Hulk 1.00, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 98628282
- Forward packets: 5
- Backward packets: 7
- Forward bytes: 367
- Backward bytes: 11595
- Flow bytes per second: 121.28
- Flow packets per second: 0.12
- Mean forward packet size (bytes): 73.40
- Mean backward packet size (bytes): 1656.43
- SYN flags: 0
- ACK flags: 0
- PSH flags: 0
- RST flags: 0
- FIN flags: 1
- Initial TCP window forward (bytes): 0
- Initial TCP window backward (bytes): 235
```
Reference: {'label': 'DoS Hulk', 'outcome': 'true_alert'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.00, DoS Hulk 1.00, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 13120
- Forward packets: 2
- Backward packets: 1
- Forward bytes: 12
- Backward bytes: 0
- Flow bytes per second: 914.63
- Flow packets per second: 228.66
- Mean forward packet size (bytes): 6.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 0
- ACK flags: 0
- PSH flags: 0
- RST flags: 0
- FIN flags: 1
- Initial TCP window forward (bytes): 0
- Initial TCP window backward (bytes): 235
```
Reference: {'label': 'DoS Hulk', 'outcome': 'true_alert'}

```text
IDS prediction (model output, not confirmed): DoS Hulk
IDS class scores: BENIGN 0.00, DoS Hulk 1.00, FTP-Patator 0.00
Flow observations:
- Destination port: 80
- Flow duration (microseconds): 98306722
- Forward packets: 8
- Backward packets: 6
- Forward bytes: 348
- Backward bytes: 11595
- Flow bytes per second: 121.49
- Flow packets per second: 0.14
- Mean forward packet size (bytes): 43.50
- Mean backward packet size (bytes): 1932.50
- SYN flags: 0
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 274
- Initial TCP window backward (bytes): 235
```
Reference: {'label': 'DoS Hulk', 'outcome': 'true_alert'}

```text
IDS prediction (model output, not confirmed): FTP-Patator
IDS class scores: BENIGN 0.00, DoS Hulk 0.00, FTP-Patator 1.00
Flow observations:
- Destination port: 21
- Flow duration (microseconds): 243
- Forward packets: 2
- Backward packets: 1
- Forward bytes: 14
- Backward bytes: 0
- Flow bytes per second: 57613.17
- Flow packets per second: 12345.68
- Mean forward packet size (bytes): 7.00
- Mean backward packet size (bytes): 0.00
- SYN flags: 1
- ACK flags: 1
- PSH flags: 0
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 229
- Initial TCP window backward (bytes): 0
```
Reference: {'label': 'FTP-Patator', 'outcome': 'true_alert'}

```text
IDS prediction (model output, not confirmed): FTP-Patator
IDS class scores: BENIGN 0.00, DoS Hulk 0.00, FTP-Patator 1.00
Flow observations:
- Destination port: 21
- Flow duration (microseconds): 9223088
- Forward packets: 9
- Backward packets: 15
- Forward bytes: 97
- Backward bytes: 188
- Flow bytes per second: 30.90
- Flow packets per second: 2.60
- Mean forward packet size (bytes): 10.78
- Mean backward packet size (bytes): 12.53
- SYN flags: 0
- ACK flags: 0
- PSH flags: 1
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 29200
- Initial TCP window backward (bytes): 227
```
Reference: {'label': 'FTP-Patator', 'outcome': 'true_alert'}

```text
IDS prediction (model output, not confirmed): FTP-Patator
IDS class scores: BENIGN 0.00, DoS Hulk 0.00, FTP-Patator 1.00
Flow observations:
- Destination port: 21
- Flow duration (microseconds): 9882167
- Forward packets: 9
- Backward packets: 15
- Forward bytes: 111
- Backward bytes: 188
- Flow bytes per second: 30.26
- Flow packets per second: 2.43
- Mean forward packet size (bytes): 12.33
- Mean backward packet size (bytes): 12.53
- SYN flags: 0
- ACK flags: 0
- PSH flags: 1
- RST flags: 0
- FIN flags: 0
- Initial TCP window forward (bytes): 29200
- Initial TCP window backward (bytes): 227
```
Reference: {'label': 'FTP-Patator', 'outcome': 'true_alert'}
