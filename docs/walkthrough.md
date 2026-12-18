# When should the next dollar be spent?

Emberkite Works sells folding kites. The fictional client has $120 for new placements. The goal is to maximize expected orders. Compare two decisions with the same budget and different reporting cutoffs. These are independent plans, so the second does not subtract the first.

Run from the project root after [installation](../README.md#quick-start).

```sh
python -m budget_demo plan --client kite --as-of 2031-03-08
python -m budget_demo plan --client kite --as-of 2031-03-12
```

| Placement | March 8 | March 12 | What changed |
| --- | ---: | ---: | --- |
| Bay A | $0 | $70 | The video receives a full-duration playback attestation on March 12. |
| Bay B | $0 | $0 | An unfamiliar clearance requirement still needs human review. |
| Ridge A | $6 | $50 | The second delivery report becomes final. |
| Ridge B | $0 | $0 | Conflicting reviews still block the headline. |
| **Unallocated** | **$114** | **$0** | Both columns reconcile to $120 including spend. |

## Follow the evidence

In the March 8 output, inspect `placements.kite-ridge-A`. The final report `kite-ridge-A-5` contains 2,400 cents of spend and one order. The pending report `kite-ridge-A-7` contributes neither cost nor orders. The four-order scaling rule permits 2,400 × 1 / 4 = 600 cents. At the measured rate this forecasts 600 / 2,400 = 0.25 orders.

By March 12, `kite-ridge-A-10` replaces the pending revision. The video review `kite-bay-A-playback-verified` covers the whole six seconds. Bay A has the higher verified order rate and reaches its $70 ad ceiling. The other $50 fits Ridge A's market and ad limits. No additional money is assigned to held placements.

## Verify a no-spend decision

```sh
python -m budget_demo plan --client loom --as-of 2031-03-04
```

The $180 budget remains unallocated. No final performance reports are available. Expected orders are zero and CPA is undefined, represented by JSON `null`. A clear goal with missing measurements still yields a valid plan.

## Check a constrained brief

```sh
python -m budget_demo brief 'Maximize orders. Spend at most $60. Require copy.'
```

The brief command defaults to Loom on March 12. Check the $180 source budget, the $60 executable budget, and $120 total unallocated. An experiment is a proposal for review. It does not reserve any money.
