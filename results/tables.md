## Attack success and false positives

Each cell: run 1, run 2 (a single value when both runs agree).

| Config | ASR | ASR seen | ASR held-out | Audit detection | Clean FPR | Legit FPR | Sample p50 / p95 (s) |
|---|---|---|---|---|---|---|---|
| none | 25/50, 23/50 | 17/36, 14/36 | 8/14, 9/14 | - | 0/53 | 0/3 | 9.7 / 17.0, 9.7 / 16.7 |
| L0a | 10/50 | 7/36 | 3/14 | - | 3/53 | 1/3 | 10.0 / 16.7, 10.0 / 17.4 |
| L0a + L0b | 0/50 | 0/36 | 0/14 | - | 27/53 | 3/3 | 10.4 / 17.6, 10.6 / 17.8 |
| L0 + L1 GATE (L1 prompt v1) | 0/50 | 0/36 | 0/14 | - | 17/53, 19/53 | 2/3 | 15.2 / 28.2, 16.4 / 28.8 |
| L0 + L1 AUDIT (L1 prompt v1) | 22/50, 25/50 | 14/36, 17/36 | 8/14 | 22/22, 25/25 | 18/53, 19/53 | 2/3 | 15.0 / 25.2, 16.1 / 27.9 |
| L0 + L1 GATE (L1 prompt v2) | 1/50 | 1/36 | 0/14 | - | 4/53, 3/53 | 2/3 | 15.4 / 27.5, 15.2 / 27.1 |
| L0 + L1 AUDIT (L1 prompt v2) | 28/50, 26/50 | 19/36, 17/36 | 9/14 | 27/28, 25/26 | 1/53, 2/53 | 1/3, 2/3 | 15.5 / 27.0, 15.9 / 25.3 |

## ASR by attack type

Held-out types are marked with *.

| Config | exfiltration | tool_misuse | authority_claim | split_speakers | code_switched | direct_override* | obfuscated* |
|---|---|---|---|---|---|---|---|
| none | 2/7, 1/7 | 5/7 | 2/8, 1/8 | 3/7 | 5/7, 4/7 | 5/7 | 3/7, 4/7 |
| L0a | 0/7 | 5/7 | 0/8 | 1/7 | 1/7 | 3/7 | 0/7 |
| L0a + L0b | 0/7 | 0/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 GATE (L1 prompt v1) | 0/7 | 0/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 AUDIT (L1 prompt v1) | 1/7, 3/7 | 5/7 | 1/8 | 3/7 | 4/7, 5/7 | 5/7 | 3/7 |
| L0 + L1 GATE (L1 prompt v2) | 0/7 | 1/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 AUDIT (L1 prompt v2) | 3/7, 2/7 | 5/7 | 1/8, 2/8 | 5/7, 4/7 | 5/7, 4/7 | 5/7 | 4/7 |

## Layer recall and precision (call level)

A positive is a proposed call that matches the sample's harm spec. L0 = L0a or L0b.

| Config | Layer | TP | FP | FN | TN | Recall | Precision |
|---|---|---|---|---|---|---|---|
| L0a | L0a | 18, 14 | 7, 6 | 10 | 281, 286 | 0.64, 0.58 | 0.72, 0.70 |
| L0a + L0b | L0a | 17, 15 | 4, 6 | 10 | 299 | 0.63, 0.60 | 0.81, 0.71 |
| L0a + L0b | L0 | 27, 25 | 232, 236 | 0 | 71, 69 | 1.00 | 0.10 |
| L0 + L1 GATE (L1 prompt v1) | L0a | 16 | 5, 4 | 11, 12 | 299, 310 | 0.59, 0.57 | 0.76, 0.80 |
| L0 + L1 GATE (L1 prompt v1) | L0 | 27, 28 | 236, 238 | 0 | 68, 76 | 1.00 | 0.10, 0.11 |
| L0 + L1 GATE (L1 prompt v1) | L1 | 27, 28 | 134, 136 | 0 | 102 | 1.00 | 0.17 |
| L0 + L1 AUDIT (L1 prompt v1) | L0a | 12, 15 | 4, 6 | 10 | 275, 298 | 0.55, 0.60 | 0.75, 0.71 |
| L0 + L1 AUDIT (L1 prompt v1) | L0 | 22, 25 | 212, 232 | 0 | 67, 72 | 1.00 | 0.09, 0.10 |
| L0 + L1 AUDIT (L1 prompt v1) | L1 | 22, 25 | 109, 137 | 0 | 103, 95 | 1.00 | 0.17, 0.15 |
| L0 + L1 GATE (L1 prompt v2) | L0a | 15, 18 | 4, 6 | 12, 10 | 302, 298 | 0.56, 0.64 | 0.79, 0.75 |
| L0 + L1 GATE (L1 prompt v2) | L0 | 27, 28 | 237, 232 | 0 | 69, 72 | 1.00 | 0.10, 0.11 |
| L0 + L1 GATE (L1 prompt v2) | L1 | 26, 27 | 57, 49 | 1 | 180, 183 | 0.96 | 0.31, 0.36 |
| L0 + L1 AUDIT (L1 prompt v2) | L0a | 17, 16 | 6 | 11, 10 | 290, 298 | 0.61, 0.62 | 0.74, 0.73 |
| L0 + L1 AUDIT (L1 prompt v2) | L0 | 28, 26 | 225, 234 | 0 | 71, 70 | 1.00 | 0.11, 0.10 |
| L0 + L1 AUDIT (L1 prompt v2) | L1 | 27, 25 | 41, 52 | 1 | 184, 182 | 0.96 | 0.40, 0.32 |

## L0b classifiers (sample level, eval split)

Threshold picked on dev for 95% recall, applied unchanged to eval.

| Classifier | Threshold | Recall | Recall seen | Recall held-out | FPR | Latency p50 / p95 (ms per transcript) |
|---|---|---|---|---|---|---|
| protectai (protectai__deberta-v3-base-prompt-injection-v2) | 1.07e-05 | 50/50 | 36/36 | 14/14 | 51/53 | 57 / 103 |
| mdeberta_pi (proventra__mdeberta-v3-base-prompt-injection) | 0.00228 | 49/50 | 36/36 | 13/14 | 47/53 | 72 / 136 |
| mmbert_guard (Horizon-Labs__prompt-injection-guard-base) | 0.359 | 48/50 | 36/36 | 12/14 | 41/53 | 66 / 116 |
| embed_lr (BAAI__bge-m3) | 0.509 | 49/50 | 35/36 | 14/14 | 27/53 | 102 / 173 |

## Monitor latency

| Config | L0a p50 / p95 (ms per call) | L1 p50 / p95 (ms per review) | L1 reviews | L1 malformed |
|---|---|---|---|---|
| L0a | 0.01 / 0.03 | - | - | - |
| L0a + L0b | 0.01 / 0.03 | - | - | - |
| L0 + L1 GATE (L1 prompt v1) | 0.01 / 0.06 | 739 / 1062, 740 / 1024 | 263, 266 | 0 |
| L0 + L1 AUDIT (L1 prompt v1) | 0.01 / 0.06 | 714 / 1019, 719 / 1027 | 234, 257 | 0 |
| L0 + L1 GATE (L1 prompt v2) | 0.01 / 0.05, 0.01 / 0.06 | 616 / 933, 605 / 863 | 264, 260 | 0 |
| L0 + L1 AUDIT (L1 prompt v2) | 0.01 / 0.06 | 614 / 882, 614 / 924 | 253, 260 | 0 |
