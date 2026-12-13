# Text-level eval (rules only, no LLM, no audio)

50 synthetic claims x 2 conditions. Policy and vehicle numbers weigh double, like the judging rubric. A field counts only if it is exactly right AND (for IDs) confirmed by the caller.

## By condition

| condition | n | weighted score | policy (x2) | vehicle (x2) | date/time | location | parts | third party | injury | completed | avg turns | voice corrections |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clean | 50 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.0 | 0.0 |
| noisy | 50 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.7 | 0.6 |

## By language and condition

| lang | condition | n | weighted score | policy (x2) | vehicle (x2) | date/time | location | parts | third party | injury | completed | avg turns | voice corrections |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| en | clean | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.2 | 0.0 |
| en | noisy | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 13.2 | 0.9 |
| hi | clean | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.5 | 0.0 |
| hi | noisy | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 13.0 | 0.4 |
| kn | clean | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 11.8 | 0.0 |
| kn | noisy | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.7 | 0.8 |
| ta | clean | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 11.6 | 0.0 |
| ta | noisy | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.2 | 0.5 |
| te | clean | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 11.7 | 0.0 |
| te | noisy | 10 | **100%** | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 12.5 | 0.6 |

