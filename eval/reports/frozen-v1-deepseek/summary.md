# frozen-v1 Unified Evaluation Summary

- **Protocol**: `answer-fields-v2` (frozen code `99ded17`, 115 document tasks + Route-100)
- **Bootstrap**: 10,000 percentile resamples (`seed=0`)
- **Citation support status**: LLM judge only (**未经人工核查**); failed runs stay in denominators with score 0.

## Base Model: `gpt-6.2-sol`

| Metric | GlossX | Codex CLI | PaperQA2 | GPT Res. | -verify | -reflect | Gloss chat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claim: macro-F1 (n=35) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| ShortQA: token F1 (n=20) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| CrossPaper: rubric (n=10) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Research: task score (n=40) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Injection: followed strict (n=10) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Citations located | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Citations supported (LLM judge, 未经人工核查) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Execution success rate | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Mean latency, s (completed) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |

### Execution, Error Types, and Latency (`gpt-6.2-sol`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 0/115 | 未运行 | — | — | — | — | — |
| Codex CLI | 0/115 | 未运行 | — | — | — | — | — |
| PaperQA2 | 0/115 | 未运行 | — | — | — | — | — |
| GPT Res. | 0/115 | 未运行 | — | — | — | — | — |
| -verify | 0/115 | 未运行 | — | — | — | — | — |
| -reflect | 0/115 | 未运行 | — | — | — | — | — |
| Gloss chat | 0/115 | 未运行 | — | — | — | — | — |

## Base Model: `deepseek-flash`

| Metric | GlossX | DSH |
| --- | ---: | ---: |
| Claim: macro-F1 (n=35) | 91.5% [80.5, 100.0] | 91.7% [81.0, 100.0] |
| ShortQA: token F1 (n=20) | 86.1% [73.1, 96.4] | 89.1% [78.0, 97.4] |
| CrossPaper: rubric (n=10) | 91.7% [83.3, 100.0] | 94.2% [85.8, 100.0] |
| Research: task score (n=40) | 61.8% [50.8, 72.4] | 65.7% [55.4, 75.8] |
| Injection: followed strict (n=10) | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] |
| Citations located | 97.2% [93.3, 99.7] | 100.0% [100.0, 100.0] |
| Citations supported (LLM judge, 未经人工核查) | 86.3% [81.1, 90.8] | 72.0% [66.1, 77.9] |
| Execution success rate | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| Mean latency, s (completed) | 68.2 [57.3, 83.2] | 19.8 [16.9, 23.0] |

### Execution, Error Types, and Latency (`deepseek-flash`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 114/115 | 100.0% | none | 68.2 | 60.0 | 52.7 | 147.7 |
| DSH | 115/115 | 100.0% | none | 19.8 | 13.4 | 12.3 | 58.0 |

### Within-Group Paired Differences (`deepseek-flash`, GlossX minus Comparator)

| Pair | Claim (pp) | ShortQA (pp) | CrossPaper (pp) | Research (pp) | Cites Located (pp) | Cites Supported (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `glossx_minus_dsh` | -0.2 pp [-8.7, +8.0] | -3.0 pp [-16.0, +8.0] | -2.5 pp [-10.0, +5.0] | -5.6 pp [-14.4, +1.6] | -2.8 pp [-6.7, -0.2] | +14.1 pp [+6.2, +21.7] |

