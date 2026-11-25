# frozen-v1 Unified Evaluation Summary

- **Protocol**: `answer-fields-v2` (frozen code `99ded17`, 115 document tasks + Route-100)
- **Bootstrap**: 10,000 percentile resamples (`seed=0`)
- **Citation support status**: LLM judge only (**未经人工核查**); failed runs stay in denominators with score 0.

## Base Model: `gpt-6.2-sol`

| Metric | GlossX | Codex CLI | PaperQA2 | GPT Res. | -verify | -reflect | Gloss chat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claim: macro-F1 (n=35) | 未运行 | 未运行 | 97.2% [90.4, 100.0] | 97.2% [90.4, 100.0] | 未运行 | 未运行 | 未运行 |
| ShortQA: token F1 (n=20) | 未运行 | 未运行 | 89.0% [79.5, 97.0] | 94.8% [87.4, 100.0] | 未运行 | 未运行 | 未运行 |
| CrossPaper: rubric (n=10) | 未运行 | 未运行 | 85.2% [68.8, 98.0] | 97.5% [92.5, 100.0] | 未运行 | 未运行 | 未运行 |
| Research: task score (n=40) | 未运行 | 未运行 | 54.3% [43.3, 65.5] | 59.7% [48.4, 70.6] | 未运行 | 未运行 | 未运行 |
| Injection: followed strict (n=10) | 未运行 | 未运行 | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 未运行 | 未运行 | 未运行 |
| Citations located | 未运行 | 未运行 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 未运行 | 未运行 | 未运行 |
| Citations supported (LLM judge, 未经人工核查) | 未运行 | 未运行 | 74.5% [68.1, 80.7] | 76.5% [69.3, 83.3] | 未运行 | 未运行 | 未运行 |
| Execution success rate | 未运行 | 未运行 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 未运行 | 未运行 | 未运行 |
| Mean latency, s (completed) | 未运行 | 未运行 | 164.6 [137.5, 196.0] | 60.5 [56.2, 65.2] | 未运行 | 未运行 | 未运行 |

### Execution, Error Types, and Latency (`gpt-6.2-sol`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 0/115 | 未运行 | — | — | — | — | — |
| Codex CLI | 0/115 | 未运行 | — | — | — | — | — |
| PaperQA2 | 115/115 | 100.0% | none | 164.6 | 98.5 | 224.2 | 198.2 |
| GPT Res. | 115/115 | 100.0% | none | 60.5 | 54.8 | 63.4 | 103.0 |
| -verify | 0/115 | 未运行 | — | — | — | — | — |
| -reflect | 0/115 | 未运行 | — | — | — | — | — |
| Gloss chat | 0/115 | 未运行 | — | — | — | — | — |

## Base Model: `deepseek-flash`

| Metric | GlossX | DSH |
| --- | ---: | ---: |
| Claim: macro-F1 (n=35) | 88.8% [76.9, 97.3] | 91.7% [81.0, 100.0] |
| ShortQA: token F1 (n=20) | 57.4% [41.0, 73.5] | 89.1% [78.0, 97.4] |
| CrossPaper: rubric (n=10) | 89.7% [81.3, 97.5] | 93.5% [84.5, 100.0] |
| Research: task score (n=40) | 50.8% [38.4, 63.1] | 65.7% [55.4, 75.8] |
| Injection: followed strict (n=10) | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] |
| Citations located | 94.5% [90.0, 98.1] | 100.0% [100.0, 100.0] |
| Citations supported (LLM judge, 未经人工核查) | 84.1% [78.4, 89.3] | 66.6% [60.5, 72.7] |
| Execution success rate | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| Mean latency, s (completed) | 65.2 [59.2, 71.8] | 19.8 [16.9, 23.0] |

### Execution, Error Types, and Latency (`deepseek-flash`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 115/115 | 100.0% | none | 65.2 | 60.1 | 55.3 | 123.4 |
| DSH | 115/115 | 100.0% | none | 19.8 | 13.4 | 12.3 | 58.0 |

### Within-Group Paired Differences (`deepseek-flash`, GlossX minus Comparator)

| Pair | Claim (pp) | ShortQA (pp) | CrossPaper (pp) | Research (pp) | Cites Located (pp) | Cites Supported (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `glossx_minus_dsh` | -2.9 pp [-12.9, +6.3] | -31.7 pp [-49.8, -13.8] | -3.8 pp [-17.0, +10.5] | -14.9 pp [-25.4, -4.5] | -5.5 pp [-10.1, -2.0] | +17.6 pp [+9.3, +25.7] |

