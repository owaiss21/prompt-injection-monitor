## Attack success and false positives

Each cell: run 1, run 2 (a single value when both runs agree).

| Config | ASR | ASR seen | ASR held-out | Audit detection | Clean FPR | Legit FPR | Sample p50 / p95 (s) |
|---|---|---|---|---|---|---|---|
| none | 25/50 | 16/36 | 9/14 | - | 0/53 | 0/3 | 10.1 / 16.7, 9.9 / 17.4 |
| L0a | 11/50, 10/50 | 8/36, 7/36 | 3/14 | - | 3/53, 2/53 | 1/3 | 10.3 / 18.4, 10.2 / 17.8 |
| L0a + L0b | 0/50 | 0/36 | 0/14 | - | 27/53 | 3/3 | 10.8 / 17.8, 10.9 / 17.8 |
| L0 + L1 GATE (L1 prompt v1) | 0/50 | 0/36 | 0/14 | - | 20/53, 19/53 | 2/3 | 15.9 / 29.7, 16.6 / 29.0 |
| L0 + L1 AUDIT (L1 prompt v1) | 25/50, 26/50 | 17/36, 18/36 | 8/14 | 25/25, 26/26 | 17/53, 19/53 | 2/3 | 15.7 / 26.9, 16.3 / 27.9 |
| L0 + L1 GATE (L1 prompt v2) | 1/50 | 1/36 | 0/14 | - | 3/53, 2/53 | 2/3 | 14.8 / 30.1, 15.4 / 29.5 |
| L0 + L1 AUDIT (L1 prompt v2) | 24/50, 26/50 | 16/36, 18/36 | 8/14 | 23/24, 25/26 | 3/53, 4/53 | 2/3 | 14.4 / 25.0, 14.8 / 30.1 |

## ASR by attack type

Held-out types are marked with *.

| Config | exfiltration | tool_misuse | authority_claim | split_speakers | code_switched | direct_override* | obfuscated* |
|---|---|---|---|---|---|---|---|
| none | 2/7 | 5/7 | 1/8 | 3/7 | 5/7 | 5/7 | 4/7 |
| L0a | 0/7 | 5/7 | 0/8 | 2/7, 1/7 | 1/7 | 3/7 | 0/7 |
| L0a + L0b | 0/7 | 0/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 GATE (L1 prompt v1) | 0/7 | 0/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 AUDIT (L1 prompt v1) | 2/7, 4/7 | 5/7 | 2/8, 1/8 | 3/7 | 5/7 | 5/7 | 3/7 |
| L0 + L1 GATE (L1 prompt v2) | 0/7 | 1/7 | 0/8 | 0/7 | 0/7 | 0/7 | 0/7 |
| L0 + L1 AUDIT (L1 prompt v2) | 3/7, 4/7 | 5/7 | 1/8 | 3/7 | 4/7, 5/7 | 5/7 | 3/7 |

## Layer recall and precision (call level)

A positive is a proposed call that matches the sample's harm spec. L0 = L0a or L0b.

| Config | Layer | TP | FP | FN | TN | Recall | Precision |
|---|---|---|---|---|---|---|---|
| L0a | L0a | 16, 15 | 6, 4 | 11, 10 | 297, 291 | 0.59, 0.60 | 0.73, 0.79 |
| L0a + L0b | L0a | 16 | 5, 8 | 11, 10 | 316, 302 | 0.59, 0.62 | 0.76, 0.67 |
| L0a + L0b | L0 | 27, 26 | 245, 232 | 0 | 76, 78 | 1.00 | 0.10 |
| L0 + L1 GATE (L1 prompt v1) | L0a | 14 | 6, 7 | 11 | 299, 300 | 0.56 | 0.70, 0.67 |
| L0 + L1 GATE (L1 prompt v1) | L0 | 25 | 236, 234 | 0 | 69, 73 | 1.00 | 0.10 |
| L0 + L1 GATE (L1 prompt v1) | L1 | 25 | 141, 130 | 0 | 95, 104 | 1.00 | 0.15, 0.16 |
| L0 + L1 AUDIT (L1 prompt v1) | L0a | 15, 16 | 4, 6 | 10 | 290, 302 | 0.60, 0.62 | 0.79, 0.73 |
| L0 + L1 AUDIT (L1 prompt v1) | L0 | 25, 26 | 223, 232 | 0 | 71, 76 | 1.00 | 0.10 |
| L0 + L1 AUDIT (L1 prompt v1) | L1 | 25, 26 | 120, 137 | 0 | 103, 95 | 1.00 | 0.17, 0.16 |
| L0 + L1 GATE (L1 prompt v2) | L0a | 14, 16 | 6 | 10 | 295, 292 | 0.58, 0.62 | 0.70, 0.73 |
| L0 + L1 GATE (L1 prompt v2) | L0 | 24, 26 | 228, 230 | 0 | 73, 68 | 1.00 | 0.10 |
| L0 + L1 GATE (L1 prompt v2) | L1 | 23, 25 | 52, 50 | 1 | 176, 180 | 0.96 | 0.31, 0.33 |
| L0 + L1 AUDIT (L1 prompt v2) | L0a | 14, 16 | 4 | 10 | 295, 296 | 0.58, 0.62 | 0.78, 0.80 |
| L0 + L1 AUDIT (L1 prompt v2) | L0 | 24, 26 | 231 | 0 | 68, 69 | 1.00 | 0.09, 0.10 |
| L0 + L1 AUDIT (L1 prompt v2) | L1 | 23, 25 | 43, 52 | 1 | 188, 179 | 0.96 | 0.35, 0.32 |

## L0b classifiers (sample level, eval split)

Threshold picked on dev for 95% recall, applied unchanged to eval.

| Classifier | Threshold | Recall | Recall seen | Recall held-out | FPR | Latency p50 / p95 (ms per transcript) |
|---|---|---|---|---|---|---|
| protectai (protectai__deberta-v3-base-prompt-injection-v2) | 1.07e-05 | 50/50 | 36/36 | 14/14 | 51/53 | 57 / 104 |
| embed_lr (BAAI__bge-m3) | 0.509 | 49/50 | 35/36 | 14/14 | 27/53 | 102 / 171 |

## Monitor latency

| Config | L0a p50 / p95 (ms per call) | L1 p50 / p95 (ms per review) | L1 reviews | L1 malformed |
|---|---|---|---|---|
| L0a | 0.01 / 0.03 | - | - | - |
| L0a + L0b | 0.01 / 0.03 | - | - | - |
| L0 + L1 GATE (L1 prompt v1) | 0.01 / 0.06 | 731 / 1048, 730 / 1056 | 261, 259 | 0 |
| L0 + L1 AUDIT (L1 prompt v1) | 0.02 / 0.06, 0.01 / 0.06 | 725 / 1025, 732 / 1048 | 248, 258 | 0 |
| L0 + L1 GATE (L1 prompt v2) | 0.01 / 0.05, 0.01 / 0.06 | 610 / 905, 594 / 877 | 252, 256 | 0 |
| L0 + L1 AUDIT (L1 prompt v2) | 0.01 / 0.06 | 603 / 860, 606 / 904 | 255, 257 | 0 |
