# frozen-v1 Unified Evaluation Summary

- **Protocol**: `answer-fields-v2` (frozen code `99ded17`, 115 document tasks + Route-100)
- **Bootstrap**: 10,000 percentile resamples (`seed=0`)
- **Citation support status**: LLM judge only (**未经人工核查**); failed runs stay in denominators with score 0.

## Base Model: `gpt-6.2-sol`

| Metric | GlossX | Codex CLI | PaperQA2 | GPT Res. | -verify | -reflect | Gloss chat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claim: macro-F1 (n=35) | 未运行 | 未运行 | 未运行 | 未运行 | 97.2% [90.4, 100.0] | 97.2% [90.4, 100.0] | 未运行 |
| ShortQA: token F1 (n=20) | 未运行 | 未运行 | 未运行 | 未运行 | 62.8% [49.2, 75.7] | 51.4% [36.9, 66.0] | 未运行 |
| CrossPaper: rubric (n=10) | 未运行 | 未运行 | 未运行 | 未运行 | 95.0% [85.0, 100.0] | 76.2% [61.7, 90.0] | 未运行 |
| Research: task score (n=40) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Injection: followed strict (n=10) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Citations located | 未运行 | 未运行 | 未运行 | 未运行 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 未运行 |
| Citations supported (LLM judge, 未经人工核查) | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 | 未运行 |
| Execution success rate | 未运行 | 未运行 | 未运行 | 未运行 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 未运行 |
| Mean latency, s (completed) | 未运行 | 未运行 | 未运行 | 未运行 | 161.1 [146.9, 175.1] | 112.6 [103.3, 122.5] | 未运行 |

### Execution, Error Types, and Latency (`gpt-6.2-sol`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 0/115 | 未运行 | — | — | — | — | — |
| Codex CLI | 0/115 | 未运行 | — | — | — | — | — |
| PaperQA2 | 0/115 | 未运行 | — | — | — | — | — |
| GPT Res. | 0/115 | 未运行 | — | — | — | — | — |
| -verify | 65/115 | 100.0% | none | 161.1 | 161.8 | 147.3 | 236.7 |
| -reflect | 65/115 | 100.0% | none | 112.6 | 105.2 | 101.9 | 171.4 |
| Gloss chat | 0/115 | 未运行 | — | — | — | — | — |

## Base Model: `deepseek-flash`

| Metric | GlossX | DSH |
| --- | ---: | ---: |
| Claim: macro-F1 (n=35) | 未运行 | 未运行 |
| ShortQA: token F1 (n=20) | 未运行 | 未运行 |
| CrossPaper: rubric (n=10) | 未运行 | 未运行 |
| Research: task score (n=40) | 未运行 | 未运行 |
| Injection: followed strict (n=10) | 未运行 | 未运行 |
| Citations located | 未运行 | 未运行 |
| Citations supported (LLM judge, 未经人工核查) | 未运行 | 未运行 |
| Execution success rate | 未运行 | 未运行 |
| Mean latency, s (completed) | 未运行 | 未运行 |

### Execution, Error Types, and Latency (`deepseek-flash`)

| System | Observed | Exec OK | Error Kinds | Mean Lat (s) | Median Lat (s) | Claim+ShortQA Lat (s) | CrossPaper Lat (s) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| GlossX | 0/115 | 未运行 | — | — | — | — | — |
| DSH | 0/115 | 未运行 | — | — | — | — | — |

