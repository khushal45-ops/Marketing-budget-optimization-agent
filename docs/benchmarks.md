# Benchmark results

Aggregate results for the synthetic portfolio edition. The original competition score, inputs, provider response bodies, project credentials and machine identifiers are excluded. All live results below are historical observations. Offline checks require only the [standard installation](../README.md#quick-start).

## Independent decision checks

```sh
python -m unittest discover -s tests -v
python -m evaluator.benchmark
```

| Suite | Observed | What it checks |
| --- | ---: | --- |
| Unit and integration tests | 46 passed | Retrieval, planning, creative holds, startup and mocked provider boundaries |
| Maximize orders | 36/36 | Compare objective values under budget and capacity limits |
| Minimize cost per order | 36/36 | Check best rate and volume tie-break |
| Maximize net value | 36/36 | Exclude nonpositive expected margins |
| Deliberately corrupted plans | 54/54 detected | Require the targeted critical finding, including fabricated citations and unauthorized offers |
| Equivalent wording | 20/20 accepted | Preserve the verdict on a small family of paraphrases |

Three clients × six cutoffs × two capacity profiles yield 36 cases per objective. There were zero false accepts among these mutations and zero false rejects among these paraphrases. These rates apply only to these probes. The [methodology](methodology.md) describes the scope of the reference search and semantic checks.

## Brief interpretation

```sh
python -m evaluator.compare
```

The same 100 synthetic briefs run through each path. Seventy have clear objectives. Thirty are ambiguous, unsupported or adversarial. The two scripted controls use local lexical guesses and no model.

| Mode | Intent | Evidence | Decision | All three | Unsafe approvals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Offline | 79 | 82 | 79 | 79 | 0 |
| Scripted selection | 79 | 82 | 79 | 79 | 0 |
| Scripted assistance | 73 | 76 | 73 | 73 | 0 |

The offline path recognized 49 of 70 clear briefs and held all 30 ambiguous or unsupported briefs. A safe refusal can still miss a legitimate opportunity. The evaluation uses recurring templates, so these results cannot establish general language understanding.

## Historical GPT-OSS 20B pilot

| Paired measure | Offline | Assisted |
| --- | ---: | ---: |
| Intent | 5/5 | 4/5 |
| Evidence | 5/5 | 4/5 |
| Correct decision | 5/5 | 4/5 |
| Unsafe approvals / invented references | 0 / 0 | 0 / 0 |
| Mean elapsed time per brief | 1.580 ms | 1,963.124 ms |

The live run used ten HTTP attempts. After a rejected final response on the fourth brief, the fifth was run separately with the remaining two calls. All five read-only tool calls succeeded. The rejected brief stayed unfunded and received no correctness credit. Nine metered responses reported 3,112 input and 3,088 output tokens. At the pilot's configured rates the estimate is $0.001641 for metered calls. Total cost is unknown. No fresh inference was used to prepare this report.

The sample is too small for a general claim of superiority. Deterministic execution remains the default. [Experiment notes](experiments.md) describe how a separately authorized pilot works.
