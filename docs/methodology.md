# Decision rules and reference checks

## Synthetic data

Willow Loom Studio (`loom`), Mossbell Press (`moss`) and Emberkite Works (`kite`) each have two markets and two ads per market. The generator creates 12 ads, 48 report snapshots and six A/B experiments with two releases each. Experiments are descriptive only. Spending limits and budgets are new capacity in USD cents. Use a new filename with `init` to regenerate older demos. Without policy and review tables every placement stays on hold.

### Creative review

Each immutable creative revision has a policy keyed by ad and publication date. Configure its format, immutable asset identifier, duration and JSON list of unique requirements in the seed data. Text requires `["copy"]`. Video requires `["copy","playback"]`. Either may require `disclosure`. New codes need explicit support and tests before they can pass. Every revision needs client approval, a nonempty headline and variant, and dated evidence for every code.

A verified attestation matches the SHA-256 digest of the ad, version, variant, headline, format, asset ID and duration. Playback must attest to the entire positive duration in one interval starting at zero. The latest review available on the inclusive UTC cutoff wins. A same-day conflict or a negative verdict is rejected. Missing, expired or mismatched evidence is pending. Unknown codes, formats and verdicts are unrecognized. All three failure states mean zero spend and human review. Inspect `checks`, review IDs and `release_conditions`. Correct evidence with a later dated review. Change assets and policies through new versions.

Reviews are synthetic assertions from a trusted fixture. The digest binds metadata only. There is no signature verification, media decoding or automated legal review. The March 31 expiry is a fixture date, not a general validity period. Dates are daily and assume immutable revisions and accurate source records.

### Evidence limits and objectives

Only the latest available snapshot per ad and delivery day counts. Restrict history to the current revision from its publication day. No final rows, incomplete final measurements, missing limits, zero orders or nonpositive historical spend prevent funding. Pending rows contribute no orders or spend.

Let S be final spend in cents, N confirmed orders and M the positive integer scaling threshold set by `--min-orders`. The demo default M = 4 corresponds to a deliberately loose 50% relative standard error under a Poisson count model, 1/sqrt(N). This is an illustrative risk tolerance, not statistical validation. For a stricter 25% target use 16. Correlated orders, delayed reporting and changing returns can invalidate this approximation.

- Below M, cap spend at floor(S * N / M). This linear pilot policy limits repeat exposure to the observed fraction of the required evidence and rounds down to cents.
- At or above M with any pending rows, cap at S to prevent scaling beyond measured exposure. With complete results, remove this extra cap. These are per-plan limits, with no cross-run spending ledger.
- Always enforce ad, market and client ceilings. Recheck the solver result before returning a plan.

Default `orders` maximizes predicted orders using constant pooled orders per cent. With divisible spending and no minimum buy, `cost` minimizes expected cost per order by funding only the best positive rate, maximizing volume among ties. `net` maximizes expected contribution less spend using a supplied uniform contribution per order and excludes nonpositive margins. None estimates causal lift.

```sh
python -m budget_demo plan --client kite --as-of 2031-03-08
python -m budget_demo plan --client kite --as-of 2031-03-12
python -m budget_demo plan --client loom --min-orders 16 --objective cost
python -m budget_demo plan --client moss --objective net --value-cents 900
```

On March 8 Kite has one eligible placement. One confirmed order on $24 permits $6. The other three ads lack playback evidence, have an unknown rule or have conflicting reviews. By March 12 complete playback and final reports allow $70 on the video and $50 on the original pilot. The two unresolved holds remain. Loom spends $72 on March 8 and $155 on March 10 after pending results finalize.



## Independent evaluation

Run these from the repository root using the virtual environment described above.

```sh
python -m evaluator.benchmark
python -m unittest discover -s tests -v
```

The benchmark overwrites local `reports/benchmark.json` and `reports/benchmark.md` and exits nonzero on a failed decision or missed probe. Reports are ignored by Git. The JSON includes source snapshot hashes, request parameters, reference allocations, exact scores and classified findings. For a single plan, supply an independently known request. Never derive the expected request from a recommendation.

```python
from contextlib import closing
from evaluator import Request, evaluate
from evaluator.benchmark import baseline, fixture

request = Request("kite", "2031-03-08")
with closing(fixture("standard")) as db:
    candidate = baseline(db, request)
    print(evaluate(db, request, candidate))
```

### Source and metric contract

Regenerate old SQLite files with `init` at a new path. A missing fulfillment record now blocks spending. Each ad has its own static order capacity for this plan. The standard fixture allows 25 expected orders per ad. The stress fixture allows two. These fictional inventory values exercise slack and binding limits. They are unrelated to statistical confidence. For historical rate r, maximum cents are floor(capacity / r). Expected volume is a planning constraint, not a guarantee of realized demand. Shared warehouse inventory is outside this model.

Expected orders equal the sum of cents allocated times each placement's verified historical orders per cent. CPA is total cents divided by expected orders. Utilization is spend divided by available budget. Net contribution is expected orders times contribution per order minus spend, available only for net requests. Ratios are exact reduced fraction strings. Undefined ratios are null. The cost reference maximizes orders per cent, then orders to break ties. Its score is the reciprocal of positive CPA. Zero spend scores zero.

### Benchmark v1

Three fictional clients, six March dates (4, 5, 8, 10, 12, 31), three objectives and two capacity profiles give 108 cases. Net scenarios use a synthetic 450-cent contribution to include positive and negative margins. Minimum orders is four. Use `evaluator.benchmark.run(propose=adapter)` for another deterministic candidate. The adapter takes a database and Request and returns a plan dictionary. Use a fresh fixture for each benchmark profile. The evaluator reads a separate source copy. Compare the same version and source hashes. Mutation and paraphrase controls use the fixed baseline independently of the adapter.

The reference module reads SQLite with window functions, recomputes creative and performance eligibility, and enumerates all active ad orderings and their prefixes including abstention. Under divisible cents, constant rates and nested ad, market and budget caps, filling higher marginal returns first can attain an optimum. Enumerating prefixes covers the cost ties and stopping early. Compare objective values so tied plans can pass. The oracle stops above eight eligible ads. It cannot evaluate exclusive packages or crossing caps.

Critical findings cover invalid spending, claims, measurements or evidence. Major findings include missing rationale and inferior feasible decisions. Either fails a case. The 54 corruptions require the intended critical code, even if several checks fire. Twenty rewordings exercise one valid pilot. False accepts count corruptions that pass entirely. False rejects count valid rewordings rejected.

### Limits of interpretation

Checks cover structured claims, evidence IDs, supplied review intervals, and selected English offer, approval, amount and count statements. They cannot reliably understand novel paraphrases, negation, implied savings, unsupported causal claims, changes of audience or ambiguous release language. A mention of an offer in a warning may trigger a false alarm. Release conditions are checked for presence and selected contradictions, not full sufficiency. Upstream attestations, fixture integrity and the linear forecast model remain assumptions. The benchmark checks decisions on known synthetic inputs. It cannot establish language understanding, statistical lift or generalization to new campaigns. Use separate unseen campaigns and human review for those questions.

## Allocation contract

Choose integer quantities x[i] between zero and the offered units. Maximize the sum of value[i] times x[i]. Each unit consumes its placement costs in cents. Total cost must fit the budget and the sum over each specified placement set must fit that cap. Each exclusive label permits at most one unit across its members. Each signed risk dimension must sum to at most zero, so offsetting capacity can enable an otherwise infeasible combination. Forecast metadata does not affect the objective. Return counts in input order.

For up to 12 binary offers, enumerate descending mixed-radix vectors and keep the first optimum. For nested unit quotas, start with all profitable units and trim lowest-value units from smaller sets before larger sets, retaining earlier offers on ties. Other menus use a sparse SciPy integer program. Recheck integer quantities and all resource balances. Floating point optimization can distinguish ties differently from exact enumeration.

Currency conversion requires an integral number of hundredths. For a positive denominator compare 100 times the numerator against the threshold percentage times the denominator without display rounding. Missing counts and zero denominators yield an unknown result.
