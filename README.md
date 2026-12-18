# Marketing Budget Optimization Agent

Allocate ad spend against confirmed orders, explain every funding hold, and show which evidence would change the decision.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![SQLite 3](https://img.shields.io/badge/SQLite-3-0F647E)
![SciPy 1.16.3](https://img.shields.io/badge/SciPy-1.16.3-315BA3)
![46 local tests passed](https://img.shields.io/badge/local_tests-46_passed-237347)
[![CI configured](https://img.shields.io/badge/CI-configured-586069)](.github/workflows/ci.yml)

**How much of a $120 budget should a retailer spend today?** In the [synthetic campaign below](#campaign-demonstration), the answer changes from **$6 to $120** after a video review arrives and orders become final. Two ads remain blocked on both dates.

The planner runs offline. A separate evaluator checked **108 synthetic plans** against independently calculated solutions and detected **54 deliberately corrupted recommendations**. [See the results and their limits](docs/benchmarks.md).

## Overview

A busy ad can attract inexpensive clicks while producing few paid orders. Even an ad that generates orders can lose money if acquisition costs exceed the contribution per sale. Reporting delays complicate the comparison further. Yesterday's apparent winner may simply have reported first.

This project uses the evidence available on a chosen date to decide which ads qualify, how much each can absorb and when to leave budget unspent. Python enforces the constraints. An optional language model can interpret a brief and propose a controlled creative test. The application produces a recommendation and never purchases advertising.

## Key features

- **Constrained allocation.** Maximize orders, minimize cost per order or maximize net contribution within client, market, ad and fulfillment limits.
- **Historical retrieval.** Select the latest report visible for each ad and delivery day. Preserve final and pending report IDs separately.
- **Creative verification.** Block affected placements when required evidence is missing, expired, contradictory or unrecognized.
- **Small-sample safeguards.** Limit exposure until enough orders are confirmed. Pending results cannot justify scaling.
- **Optional tool calling.** Give Groq a scoped, read-only evidence tool and validate its structured proposals locally.
- **Independent evaluation.** Reconstruct eligibility from SQLite, compare feasible alternatives and test corrupted plans.
- **Reproducible demos.** Generate fictional campaigns in memory or save a local SQLite database. No API key is required.

## System architecture

```mermaid
flowchart TD
    A["Client request"] --> B["Validate objective, budget and requirements"]
    A -. "Optional brief assistance" .-> T["Groq requests read_evidence"]
    B --> R["Retrieve records at the reporting cutoff"]
    T -. "Scoped tool call" .-> R
    DB[("Synthetic SQLite database")] --> R
    R --> S["Verify creative and cap eligible spend"]
    S --> O["Optimize and recheck allocations"]
    O --> P["Candidate plan"]
    P -. "Scoped facts" .-> L["Groq proposes intent and a creative test"]
    L -. "Structured response" .-> V["Python validates terms and citations"]
    P --> D["JSON decision or review hold"]
    V -. "Accept, hold or fall back" .-> D
    DB --> E["Independent SQL and reference search"]
    P -. "Benchmark candidate" .-> E
    E --> F["Verdict and failure reasons"]
```

The solid planning path works without Groq. The evaluator runs separately on benchmark candidates. A model response cannot change the solver's allocations.

## Technology stack

| Technology | Responsibility |
| --- | --- |
| Python 3.12 | CLI, policy checks, integer cents and exact ratios with `Fraction` |
| SQLite | Campaign briefs, versioned creative reviews, limits, performance snapshots and A/B history |
| NumPy and SciPy | Constraint matrices and mixed-integer optimization for overlapping caps or mixed booking sizes in the solver library |
| Groq, optional | Brief interpretation, evidence selection and creative test proposals over HTTPS |
| unittest, Ruff, mypy and GitHub Actions | Regression tests, linting, static checks and a configured Windows/Ubuntu matrix |

## Quick start

Use Git and 64-bit Python 3.12. Access to the [private repository](https://github.com/khushal45-ops/Marketing-budget-optimization-agent) is required to clone it. If you already have a checkout, start in its root and skip the first two lines. Only dependency installation needs a package index or local wheels.

### Windows PowerShell

Adjust `$python` if you installed Python elsewhere.

```powershell
git clone https://github.com/khushal45-ops/Marketing-budget-optimization-agent.git
Set-Location Marketing-budget-optimization-agent
$python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m budget_demo init demo.sqlite
.\.venv\Scripts\python.exe -m budget_demo plan --db demo.sqlite --client kite --as-of 2031-03-08
```

### Linux

Use Python 3.12 with the `venv` module installed.

```bash
git clone https://github.com/khushal45-ops/Marketing-budget-optimization-agent.git
cd Marketing-budget-optimization-agent
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m budget_demo init demo.sqlite
.venv/bin/python -m budget_demo plan --db demo.sqlite --client kite --as-of 2031-03-08
```

Initialization refuses to overwrite an existing file. On subsequent runs, repeat only the final command. Omit `--db` for an equivalent in-memory demo. In the remaining examples, `python` means the virtual environment's executable shown above.

## Campaign demonstration

**Emberkite Works** sells folding kites. Its goal is to maximize orders across two markets with $120 in new spending capacity. Compare the quick-start result with a later cutoff.

```sh
python -m budget_demo plan --db demo.sqlite --client kite --as-of 2031-03-12
```

| Placement | March 8, 2031 | March 12, 2031 | Evidence behind the decision |
| --- | ---: | ---: | --- |
| Bay A | $0 | $70 | A full-duration video review becomes available on March 12. |
| Bay B | $0 | $0 | The clearance requirement is unrecognized. |
| Ridge A | $6 | $50 | A second delivery report becomes final. |
| Ridge B | $0 | $0 | Two copy reviews disagree. |
| **Allocated** | **$6** | **$120** | |
| **Withheld** | **$114** | **$0** | |

These are independent plans for the same budget. The first run returns the following JSON fields, with money in cents.

```json
{
  "as_of": "2031-03-08",
  "metrics": {
    "cpa_cents": "2400",
    "expected_orders": "1/4",
    "net_cents": null,
    "spent_cents": 600,
    "utilization": "1/20"
  },
  "unallocated_cents": 11400
}
```

**Why $6?** Report `kite-ridge-A-5` confirms one order on $24 of spend. Report `kite-ridge-A-7` is pending. With the default four-order threshold, the pilot cap is **$24 × 1/4 = $6**. At the historical order rate, that spend forecasts 0.25 orders. By March 12, `kite-ridge-A-10` supersedes the pending snapshot and `kite-bay-A-playback-verified` clears the video. [Trace the evidence](docs/walkthrough.md).

## Engineering and evaluation

The planner divides confirmed orders by final spend to estimate orders per cent. For the demo's nested limits, it assigns cents in descending marginal value. The cost objective funds the best positive rate and maximizes volume among ties. The net objective excludes placements with nonpositive expected margin.

The [reference evaluator](evaluator/reference.py) reads source records independently and enumerates eligible spending orders and their prefixes. It compares objective values so equally good allocations can pass. The [mutation suite](evaluator/challenges.py) checks whether the evaluator detects the intended error, including fabricated citations and unsupported offers.

| Local check | Result |
| --- | ---: |
| Regression suite | 46/46 passed |
| Synthetic allocation cases, 36 per objective | 108/108 passed |
| Targeted corruptions detected | 54/54 |
| Equivalent recommendations accepted | 20/20 |
| Briefs with correct intent, evidence and decision (offline) | 79/100 |

The last result includes 49 of 70 clear briefs and all 30 ambiguous or unsupported briefs. A conservative hold can miss a legitimate opportunity. Synthetic benchmarks cannot establish real-world conversion lift. [Methods and assumptions](docs/methodology.md) · [Benchmark breakdown](docs/benchmarks.md)

## Optional Groq integration

**Deterministic execution is the default.** In a five-brief pilot, GPT-OSS 20B did not improve accuracy. The assisted path correctly returned zero spend for pending reports, but one ambiguous brief stayed unfunded when the provider rejected its final response. That case counted as a failure.

| Paired pilot | Offline | Groq-assisted |
| --- | ---: | ---: |
| Correct decisions | 5/5 | 4/5 |
| Unsafe approvals | 0 | 0 |
| Mean latency per brief | 1.58 ms | 1,963 ms |

To try brief interpretation locally, run the following without credentials.

```sh
python -m budget_demo brief 'Maximize orders. Spend at most $60. Require copy.'
```

For experimental live use, copy [the blank template](.env.example) to a private `.env` if one does not already exist. Set `GROQ_API_KEY` and `GROQ_MODEL` locally. Add `--mode assisted` after `brief` only for inputs authorized for external processing.

The first turn requests `read_evidence`. The second returns structured intent, missing evidence and a proposed experiment. Python checks the response against the brief and eligible evidence. After a technical failure, Python can discard the reply and recompute the decision offline. Conflicting requirements and unsupported creative evidence remain subject to review. [Configuration, safeguards and experiment protocol](docs/experiments.md)

## Project structure

```text
Marketing-Agent/
├── budget_demo/          CLI, synthetic data, retrieval, safety and planning
├── optimization/         Numerical solver and metric helpers
├── evaluator/            Independent reference, audits and benchmarks
├── tests/                Regression and adversarial tests
├── docs/                 Walkthrough, methodology and benchmark summaries
├── .github/workflows/    CI configuration
├── .env.example          Empty credential template
├── requirements.txt      Pinned runtime dependencies
├── RELEASE_CHECKLIST.md  Publication gates
└── SOURCES.md            Provenance and reuse restrictions
```

## Project background

This portfolio project grew out of the author's HackerRank Orchestrate marketing submission. The numerical routines and solver tests were independently rewritten for this edition using the documented allocation contract. The offline workflow, fictional campaigns and independent evaluator were developed separately. The results here belong to this edition and are unrelated to competition scoring.

## Limitations and next steps

- **Forecasting.** Constant historical rates ignore saturation and seasonality. Test diminishing returns on new campaign families.
- **Creative evidence.** The demo checks synthetic attestations. Real media would need a trusted review process and version tracking.
- **Reference search.** The evaluator supports up to eight eligible ads under nested limits. Extend it before benchmarking larger mixed booking menus.
- **Language.** The parser accepts a limited vocabulary. Evaluate clarification strategies on unseen briefs before expanding model authority.

## Testing and reproducibility

```sh
python -m unittest discover -s tests -v
python -m evaluator.benchmark
python -m evaluator.compare
```

The benchmark writes local JSON and Markdown summaries under `reports/`. The language comparison uses scripted responses and makes no live requests. A clean Windows clone reproduced both Kite plans with Python networking blocked. The [CI workflow](.github/workflows/ci.yml) targets Windows and Ubuntu. Hosted results and native Linux execution remain unverified.

## Attribution and licensing

[Source attribution](SOURCES.md) identifies the retained work and external dependencies. No public software license has been granted. Redistribution permission remains unconfirmed. See the [v1.0.0 release checklist](RELEASE_CHECKLIST.md).
