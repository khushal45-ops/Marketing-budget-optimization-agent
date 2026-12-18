# Source attribution and rights review

The owner confirms that HackerRank permits public publication of their solution and that they participated individually with no collaborators. The owner authorizes public publication of this standalone portfolio repository only. The original Marketing-Agent repository and its history remain private. This records the owner's confirmation, without independent verification of competition terms.

**Licensing decision.** The owner grants no open-source license or general permission for third-party redistribution. External dependencies retain their own licenses.

## Numerical components

The private predecessor included three participant-derived files. The release candidate replaces all three using the [mathematical contract](docs/methodology.md#allocation-contract) and existing Python interfaces.

| Path | Candidate implementation |
| --- | --- |
| optimization/solver.py | Original sparse resource ledger, mixed-radix enumeration, bottom-up quota trimming and SciPy integer programming |
| optimization/metrics.py | Decimal and rational conversion with quotient and remainder checks and signed threshold comparisons |
| tests/test_solver.py | New fictional sponsorship, broadcast, print and search inventory cases and numeric boundaries |

The work was Codex-assisted. The earlier implementation was visible in prior development context. This is a fresh implementation, not a certified clean-room process. Compatibility checks used previous behavior as a comparison target. No predecessor files or original Git history accompany this repository.

## Portfolio-specific work

| Paths | Origin and release boundary |
| --- | --- |
| `budget_demo/` | Original Codex-assisted synthetic data, retrieval, safety, planning, CLI and optional Groq client. No external creative assets. |
| `evaluator/` | New reference calculator, decision checks, synthetic language scenarios, mutations and pilot harness. No competition evaluator or fixtures. |
| Remaining `tests/` files | Original integration tests, synthetic data and simulated model responses. |
| `README.md`, `docs/`, `RELEASE_CHECKLIST.md` | Portfolio documentation. Example figures use synthetic runs. The historical Groq comparison contains aggregate metrics only. |
| `.github/workflows/ci.yml` | New CI configuration referencing [actions/checkout](https://github.com/actions/checkout/releases/tag/v7.0.1) and [actions/setup-python](https://github.com/actions/setup-python/releases/tag/v7.1.0) by release commit. |

The internal development record and raw reports remain private. No award or ranking claim is included.

## External dependencies and services

NumPy and SciPy are downloaded separately. Their wheel distributions include third-party notices. Retain applicable notices if distribution changes. Review [NumPy license and bundled notices](https://github.com/numpy/numpy/blob/v1.26.3/LICENSE.txt) and [SciPy license and bundled notices](https://github.com/scipy/scipy/blob/v1.16.3/LICENSE.txt). Ruff and mypy are CI checks only. No packages, virtual environments or model weights are redistributed here.

Optional provider compatibility and historical cost estimates use the [Groq API guide](https://console.groq.com/docs/openai), [tool documentation](https://console.groq.com/docs/tool-use/overview) and [model catalog](https://console.groq.com/docs/models). No live response bodies are included. Verify current terms, access and pricing before use.
