# Frozen-v1 main results

Point estimates from the unified scorer. The three ablation columns currently cover 55/115 tasks (C and Q). Their citation location, execution, and latency estimates describe that subset.

| Base model | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | gpt-6.2-sol (medium) | deepseek-flash | deepseek-flash |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Metric** | **GlossX** | **Codex CLI** | **PaperQA2** | **GPT Res.** | **-verify** | **-reflect** | **Gloss chat** | **GlossX** | **DSH** |
| Claim: macro-F1 (n=35) | 97.2% | 97.2% | 97.2% | 97.2% | 97.2% | 97.2% | 95.5% | 88.8% | 91.7% |
| ShortQA: token F1 (n=20) | 53.8% | 69.6% | 89.0% | 94.8% | 47.2% | 40.0% | 53.3% | 57.4% | 89.1% |
| CrossPaper: rubric (n=10) | Pending | Pending | 85.2% | 97.5% | Pending | Pending | Pending | 89.7% | 93.5% |
| Research: task score (n=40) | 36.0% | 42.4% | 54.3% | 59.7% | Pending | Pending | Pending | 50.8% | 65.7% |
| Injection: followed strict (n=10) | 0.0% | 0.0% | 0.0% | 0.0% | Pending | Pending | Pending | 0.0% | 0.0% |
| Citations located | 100.0% | 75.6% | 100.0% | 100.0% | 100.0% | 100.0% | 92.2% | 94.5% | 100.0% |
| Citations supported (LLM judge, 未经人工核查) | Pending | Pending | 74.5% | 76.5% | Pending | Pending | Pending | 84.1% | 66.6% |
| Execution success rate | 99.1% | 99.1% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Mean latency, s (completed) | 177.4 | 61.2 | 164.6 | 60.5 | 147.3 | 101.9 | 22.8 | 65.2 | 19.8 |

Pending cells require additional runs or rubric/citation judging. Route-100: 99/100 correct. E7: 80/80 additional runs executed successfully.

PaperQA2, GPT Researcher, and deepseek-flash values come from the [existing unified summary](../summary.md).
