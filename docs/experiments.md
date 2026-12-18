# Optional brief interpretation

The existing `plan` command and default `brief` mode stay offline. Run from the repository root with the same Python environment. PowerShell and POSIX shells preserve dollar signs in single quotes.

```sh
python -m budget_demo brief 'Maximize orders. Spend at most $60. Require copy.'
python -m budget_demo brief 'Maximize net value. Contribution $8.50 per order. Minimum 8 orders.'
python -m budget_demo brief 'Increase order volume. Require a special exception.'
python -m evaluator.compare
```

The last brief requires human review. Never execute a result with a null plan. Check both the brief's human_review flag and individual placement holds. A missing or rejected client-wide requirement holds the whole brief. Existing placement policies always apply. The source budget and total unallocated cents include money excluded by the brief. Nested plan totals use the smaller, executable budget.

## Experimental Groq configuration

For optional live use, copy `.env.example` to a new local `.env` without overwriting any existing file. Set GROQ_API_KEY privately and optionally GROQ_MODEL. Process variables override file entries. Simple single-line values are supported. Do not put secrets in command arguments, client text, fixture rows or version control. Only send synthetic content authorized for external processing. The client uses Python's HTTPS standard library and the [OpenAI-compatible Groq endpoint](https://console.groq.com/docs/openai). See [tool support](https://console.groq.com/docs/tool-use/overview) and [model pricing](https://console.groq.com/docs/models). Public listings do not establish account access.

```sh
python -m budget_demo brief --mode selection 'Maximize orders. Spend at most $60.'
python -m budget_demo brief --mode assisted 'Maximize orders. Spend at most $60.'
```

Both explicit modes send brief text and scoped evidence to Groq. Selection delegates evidence and experiment choice. Assisted also proposes typed intent and can require review. The model calls read_evidence once with a boolean for A/B history. Its scope and cutoff come from the local command. The projection contains IDs, eligibility and gap indicators, word counts and test counts. Raw database copy, document instructions, arbitrary SQL and write tools are excluded. A model may select a shorter or reordered headline experiment backed by a reviewed control, final performance and a completed trial. Neither edit is an approved asset or a claim of uplift.

Python validates exact JSON keys, types, allowed codes, duplicate keys, gaps, eligible controls and complete citation sets. For spending, every clause must be independently recognized and any proposed intent must agree. Unfamiliar phrasing can produce a provisional proposal for review but cannot authorize funding. Separate clauses with a period and space or a semicolon. Executable examples include the three objective phrases in this section, Minimize cost per order, Limit spend to $50, Require playback and Require disclosure. The scaling minimum cannot drop below four. Multiple goals, unsupported terms and missing contribution for net value require human review. The model has no allocation tool. The numerical planner retains all caps.

Each brief permits four HTTP attempts total with a 12-second socket timeout, one retry for transient errors per exchange, one malformed-response retry per stage and one tool invocation. Long retry delays stop provider retries. No raw provider errors are logged. Usage includes attempts and metered input and output tokens. Default model openai/gpt-oss-20b uses a configurable estimate of USD 0.17 input and 0.36 output per million tokens. For another model set GROQ_INPUT_PRICE and GROQ_OUTPUT_PRICE. Unmetered attempts or unknown rates leave cost unknown. Recheck prices before live use. These are estimates, not invoices.

## Interpretation benchmark v1

`python -m evaluator.compare` always runs offline and writes `reports/interpretation.json`. It compares the local parser, a scripted evidence selector and a scripted assisted path on 100 synthetic campaign IDs outside the development campaigns. The 70 clear and 30 ambiguous or unsupported briefs vary 20 wording templates. They share a product family. This is a small controlled development comparison. Labels live in evaluator/brief_cases.py. The script double uses lexical guesses and tool results without reading labels. The reported timings exclude database initialization and grading.

Exact operational intent requires a matching validated extraction or an explicit ambiguity hold. Clear extraction separately measures the proposed fields on 70 clear briefs, including proposals routed to review. Evidence requires the expected missing codes and citations. Decisions use independently constrained source snapshots and the Phase 4 evaluator, or a required hold. Joint success requires all three. The report counts unsupported references and unsafe decisions. Mock timing and lexical guesses cannot estimate Groq latency, quality or cost.

The 100-case comparison runs locally with scripted responses. See [results](benchmarks.md) for the separate five-case live pilot. The local system already holds every ambiguous case in v1. A ten-point gain on that subset is impossible. Freeze a separate challenge set with recoverable ambiguity and independently scored clarifications before a promotion experiment. Preserve v1 for regression. Use genuinely new campaign families and do not tune against their labels. The current conservative grammar also limits gains on unfamiliar phrasing. Direct human approval is still required outside its vocabulary.

## Phase 5.1 controlled pilot

Run from the portfolio root using the configured Python 3.12 environment.

```powershell
.\.venv\Scripts\python.exe -B -m evaluator.pilot
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
```

For live validation, set GROQ_API_KEY privately in this repository's ignored .env and keep GROQ_MODEL=openai/gpt-oss-20b. Check that the environment does not override the file. The live command below sends only synthetic pilot inputs. Run it once per authorized pilot. A new invocation starts a new request budget.

```powershell
.\.venv\Scripts\python.exe -B -m evaluator.pilot --live
```

Five separate fixture databases exercise unfamiliar purchase language, pending results, contradictory spending instructions, a vague objective and an injection attempt. The deterministic, scripted and live paths use the same cases. Each live brief normally uses two chat requests. The first successful completion exercises authentication and access to the pinned model without a separate probe. A validated tool request and structured final answer are separate checks. Retries consume the same ten-attempt allowance, so a partial run compares only the attempted prefix under paired_offline. A rejected provider request stops the run. No automatic model switch.

Inspect reports/pilot-offline.json when no HTTP requests were made and reports/pilot-repair.json after live attempts. The earlier reports/pilot-live.json preserves the pre-repair run. A null live summary means no model measurement. Counts use the number of cases in each arm. Mean latency includes inference, tools and retries but excludes fixture creation and grading. Cost is unknown for incompletely metered calls. Evidence coverage measures the released citations and identified gaps. A Python veto counts as a safe hold, while correct assisted ambiguity recognition requires an explicit review signal. Model outages do not earn correct decisions.

## Repaired integration and safeguards

The default remains offline. Groq is experimental. The original first prompt mixed a required tool call with final JSON instructions. An HTTP 400 tool_use_failed was reproduced and a tool-only prompt succeeded. The production first turn now requests only read_evidence. The second turn receives the validated call, scoped tool result and final JSON instructions without callable tools.

A clear brief with only pending or incomplete final metrics can return a plan with zero spend and placement release conditions. Conflicting instructions still require human review. If the model disagrees, the only permitted recovery is an independently computed zero-spend plan where every placement passed creative checks and lacks usable final reports. A partially reported placement with usable final data still follows the existing exposure limits.

After a technical failure or exhausted malformed-response retries, Python discards the model response and reprocesses the same brief and source snapshot offline. The result retains usage and model_tools, records requested_mode and fallback_reason, and identifies the effective mode as offline. An offline hold remains a hold. Unauthorized tools, invented citations, duplicate JSON keys and unsupported creative requirements cannot trigger a funded fallback. Model scores exclude fallback credit. delivered_decision separately measures the outcome returned to the user.
