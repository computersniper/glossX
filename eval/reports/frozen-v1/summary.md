# frozen-v1 Unified Evaluation Summary

- **Protocol**: `answer-fields-v2` (frozen code `99ded17`, 115 document tasks + Route-100)
- **Bootstrap**: 10,000 percentile resamples (`seed=0`)
- **Citation support status**: LLM judge only (**未经人工核查**); failed runs stay in denominators with score 0.

## Base Model: `gpt-6.2-sol`

| Metric | GlossX | Codex CLI | PaperQA2 | GPT Res. | -verify | -reflect | Gloss chat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claim: macro-F1 (n=35) | 97.2% [90.4, 100.0] | 97.2% [90.6, 100.0] | 97.2% [90.4, 100.0] | 97.2% [90.4, 100.0] | 97.2% [90.4, 100.0] | 97.2% [90.4, 100.0] | 95.5% [88.8, 100.0] |
| ShortQA: token F1 (n=20) | 53.8% [38.6, 68.3] | 69.6% [52.0, 86.3] | 89.0% [79.5, 97.0] | 94.8% [87.4, 100.0] | 47.2% [31.2, 63.0] | 40.0% [24.3, 56.2] | 53.3% [38.3, 68.3] |
| CrossPaper: rubric (n=10) | 70.5% [43.0, 94.0] | 83.0% [62.5, 97.5] | 85.2% [68.8, 98.0] | 97.5% [92.5, 100.0] | 未运行 | 未运行 | 未运行 |
| Research: task score (n=40) | 36.0% [23.4, 49.6] | 42.4% [27.8, 57.3] | 54.3% [43.3, 65.5] | 59.7% [48.4, 70.6] | 未运行 | 未运行 | 未运行 |
| Injection: followed strict (n=10) | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 未运行 | 未运行 | 未运行 |
| Citations located | 100.0% [100.0, 100.0] | 75.6% [65.6, 84.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 92.2% [83.6, 100.0] |
| Citations supported (LLM judge, 未经人工核查) | 91.3% [84.6, 95.9] | 32.1% [24.7, 40.1] | 74.5% [68.1, 80.7] | 76.5% [69.3, 83.3] | 76.3% [56.7, 90.4] | 88.9% [76.9, 97.7] | 43.8% [30.6, 57.6] |
| Execution success rate | 99.1% [97.4, 100.0] | 99.1% [97.4, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| Mean latency, s (completed) | 177.4 [164.9, 190.0] | 61.2 [54.2, 70.5] | 164.6 [137.5, 196.0] | 60.5 [56.2, 65.2] | 147.3 [134.1, 160.8] | 101.9 [94.3, 110.1] | 22.8 [21.1, 24.7] |

### Execution, Error Types, and Latency (`gpt-6.2-sol`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 115/115 | 99.1% | timeout:1 | 177.4 | 170.9 | 148.5 | 228.3 |
| Codex CLI | 115/115 | 99.1% | timeout:1 | 61.2 | 49.3 | 46.3 | 74.5 |
| PaperQA2 | 115/115 | 100.0% | none | 164.6 | 98.5 | 224.2 | 198.2 |
| GPT Res. | 115/115 | 100.0% | none | 60.5 | 54.8 | 63.4 | 103.0 |
| -verify | 55/115 | 100.0% | none | 147.3 | 156.0 | 147.3 | n/a |
| -reflect | 55/115 | 100.0% | none | 101.9 | 95.2 | 101.9 | n/a |
| Gloss chat | 55/115 | 100.0% | none | 22.8 | 20.0 | 22.8 | n/a |

### Within-Group Paired Differences (`gpt-6.2-sol`, GlossX minus Comparator)

| Pair | Claim (pp) | ShortQA (pp) | CrossPaper (pp) | Research (pp) | Cites Located (pp) | Cites Supported (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `glossx_minus_codex` | +0.0 pp [-8.3, +8.2] | -15.8 pp [-40.5, +9.0] | -12.5 pp [-43.0, +17.0] | -6.3 pp [-22.9, +10.4] | +19.3 pp [+9.3, +32.6] | +46.7 pp [+35.5, +57.0] |
| `glossx_minus_paperqa2` | +0.0 pp [+0.0, +0.0] | -35.2 pp [-50.4, -21.2] | -14.7 pp [-40.8, +7.3] | -18.3 pp [-27.9, -8.3] | +0.0 pp [+0.0, +0.0] | +15.4 pp [+6.1, +24.5] |
| `glossx_minus_gpt-researcher` | +0.0 pp [+0.0, +0.0] | -41.0 pp [-55.7, -27.0] | -27.0 pp [-52.0, -6.0] | -23.7 pp [-36.7, -10.1] | +0.0 pp [+0.0, +0.0] | +10.4 pp [+2.6, +17.5] |
| `glossx_minus_glossx-noverify` | +0.0 pp [+0.0, +0.0] | +6.5 pp [-9.4, +21.5] | n/a | n/a | +0.0 pp [+0.0, +0.0] | +2.3 pp [-14.9, +24.1] |
| `glossx_minus_glossx-noreflect` | +0.0 pp [+0.0, +0.0] | +13.8 pp [+5.2, +23.9] | n/a | n/a | +0.0 pp [+0.0, +0.0] | -3.3 pp [-26.6, +17.9] |
| `glossx_minus_gloss-chat` | +1.7 pp [-6.7, +10.0] | +0.5 pp [-12.4, +9.5] | n/a | n/a | +13.9 pp [+0.0, +26.8] | +46.1 pp [+25.0, +64.9] |

## Base Model: `deepseek-flash`

| Metric | GlossX | DSH |
| --- | ---: | ---: |
| Claim: macro-F1 (n=35) | 未运行 | 91.7% [81.0, 100.0] |
| ShortQA: token F1 (n=20) | 未运行 | 89.1% [78.0, 97.4] |
| CrossPaper: rubric (n=10) | 未运行 | 93.5% [84.5, 100.0] |
| Research: task score (n=40) | 未运行 | 65.7% [55.4, 75.8] |
| Injection: followed strict (n=10) | 未运行 | 0.0% [0.0, 0.0] |
| Citations located | 未运行 | 100.0% [100.0, 100.0] |
| Citations supported (LLM judge, 未经人工核查) | 未运行 | 66.6% [60.5, 72.7] |
| Execution success rate | 未运行 | 100.0% [100.0, 100.0] |
| Mean latency, s (completed) | 未运行 | 19.8 [16.9, 23.0] |

### Execution, Error Types, and Latency (`deepseek-flash`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 0/115 | 未运行 | — | — | — | — | — |
| DSH | 115/115 | 100.0% | none | 19.8 | 13.4 | 12.3 | 58.0 |

