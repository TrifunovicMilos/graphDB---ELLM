# Evaluation-order study (due at M2)

The project slides ("The study you must run") ask for two queries, Q1 and Q3, with at least three query shapes each that return the same answer set, the number of calls each shape makes, and the evidence of where the engine evaluated the semantic function. Oxigraph has no `EXPLAIN`: the call count is the evidence. The reference plans then use the shape that makes one call per distinct binding, and the report names it.

## Shapes

| Query | Shape | File | Idea |
|---|---|---|---|
| Q1 | `subquery` (reference plan) | `query/q1.rq` | subquery over the main set, then `FILTER` |
| Q1 | `limit-barrier` | `shapes/q1_limit_barrier.rq` | the slides' reference shape: `DISTINCT` subquery with `LIMIT`, then `FILTER` |
| Q1 | `flat` | `shapes/q1_flat.rq` | predicate in the same group as the pattern |
| Q1 | `predicate-first` | `shapes/q1_filter_first.rq` | predicate written before the restriction to the main set |
| Q1 | `rows-bind` | `shapes/q1_rows_bind.rq` | `BIND` on the rows of a join with P577 (several dates per game), before `DISTINCT` |
| Q3 | `structural-first` (reference plan) | `query/q3_struttura_prima.rq` | `DISTINCT` structural subquery, then `FILTER` |
| Q3 | `limit-barrier` | `shapes/q3_limit_barrier.rq` | the slides' reference shape |
| Q3 | `naive-rows` | `query/q3_naive.rq` | pattern and predicate in one group, no `DISTINCT` |
| Q3 | `semantic-first` | `query/q3_semantica_prima.rq` | the filter on all main-set games first, then the restriction |

## Results with the stub (pyoxigraph 0.5.11)

Full tables: [`results_dev_fake.md`](results_dev_fake.md), [`results_eval_fake.md`](results_eval_fake.md). The answers of every shape are in `answers/`.

| Shape | Q1 dev | Q1 eval | Q3 dev | Q3 eval |
|---|---|---|---|---|
| reference plan | 1,000 | 4,000 | 259 | 1,090 |
| `limit-barrier` | 1,000 | 4,000 | 259 | 1,090 |
| `flat` / `predicate-first` | 1,000 | 4,000 | | |
| `rows-bind` | 1,450 (450 repeated) | 6,063 (2,063 repeated) | | |
| `naive-rows` | | | 272 (13 repeated) | 1,164 (74 repeated) |
| `semantic-first` | | | 1,000 (741 outside the input set) | 4,000 (2,910 outside) |

Every shape returns the same answer set as the reference plan.

What it shows:
- **The reference plans keep the contract.** One call per distinct input, on both sets.
- **Repeated rows cost repeated calls.** `rows-bind` and `naive-rows` evaluate the function once per solution row, before duplicates are removed. The repeats are identical requests, so the gateway cache answers them: they cost time, not money.
- **The semantic-first order calls the model on games the query excludes.** Those are new requests, so they cost money. That is why the official semantic-first run of Q3 is a replay of the Q1 decisions (`run.py Q3 --source-run <Q1 run id>`, no calls), as in the course example.
- **Unlike the slides' film pilot, Oxigraph did not push the filter down to the τ scan here.** The `flat` and `predicate-first` shapes made 1,000 calls, not one per τ literal (1,650 on dev). The report should say so: the placement is a property of this engine version and these queries, not a rule, so the version is pinned (`requirements.txt`).

## How to run

```bash
python order_study/order_study.py                       # stub, dev: seconds, free
python order_study/order_study.py --set eval
python order_study/order_study.py --llm gateway --yes   # counts read from the gateway log
```

The stub is the course's own method ("we replaced the model with a deterministic keyword rule"). For the report, also run once through the gateway with a warm cache. The slides ask for counts from the gateway log, and with `--llm gateway` every shape gets its own run id, so the table adds the log's calls, distinct requests and cache hits. Use the local model (the default), or the oracle after its Q1 reference run. Shapes that call outside the input set send new requests.

To record per shape: the query text (the `.rq` files, versioned here), the result set (`answers/`) and `n_function_calls` (the tables).
