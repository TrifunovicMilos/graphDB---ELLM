# Evaluation-order study (dev set)

**Setup.**
- Engine: Oxigraph 0.5.13 through pyoxigraph, on the development set.
- Model: prompt version v1 (τ A), oracle `gemini-3.5-flash-lite` through the course gateway, with a warm cache. Every request was answered from the gateway cache, so the study cost nothing.
- Counting: the calls were counted in the gateway log, which records every invocation of the semantic function. Oxigraph has no EXPLAIN, so the call count is our evidence of where the engine places the predicate.
- Queries: Q1 in five shapes and Q3 in four. All the shapes of a query return the same answer set: 212 games for Q1 and 53 for Q3, identical to the reference runs.
- Script and full table: `order_study/order_study.py`, `order_study/results_dev_gateway.md`.

| Query | Shape | Calls (gateway log) | Distinct requests | Outside the input set | Repeated |
|---|---|---|---|---|---|
| Q1 | **subquery (reference plan, `query/q1.rq`)** | 1,000 | 1,000 | 0 | 0 |
| Q1 | limit-barrier (DISTINCT subquery with LIMIT) | 1,000 | 1,000 | 0 | 0 |
| Q1 | flat (predicate in the same group as the pattern) | 1,000 | 1,000 | 0 | 0 |
| Q1 | predicate-first (predicate written before the restriction) | 1,000 | 1,000 | 0 | 0 |
| Q1 | rows-bind (BIND on the rows of a join with P577, before DISTINCT) | 1,450 | 1,000 | 0 | 450 |
| Q3 | **structural-first (reference plan, `query/q3_struttura_prima.rq`)** | 259 | 259 | 0 | 0 |
| Q3 | limit-barrier (DISTINCT ?e ?tau subquery with LIMIT) | 259 | 259 | 0 | 0 |
| Q3 | naive-rows (pattern and predicate in one group, no DISTINCT) | 272 | 259 | 0 | 13 |
| Q3 | semantic-first (filter on every main-set game, then the restriction) | 1,000 | 1,000 | 741 | 0 |

**Q1.**
- Four of the five shapes issue exactly one call per distinct main-set game. On our store, unlike the course's film pilot (1,149 calls for the flat shape), the flat and predicate-first shapes do not evaluate the predicate on entities outside the main set.
- The rows-bind shape evaluates the predicate once per solution row of a join with the publication date (P577), before duplicates are removed. Games with several publication dates produce 450 repeated calls.
- The repeats are identical requests: the cache answers them, so they cost time, not money.

**Q3.**
- The structural-first and limit-barrier shapes issue one call per game that passes the structural restriction: 259 calls.
- The naive-rows shape issues 272, with 13 repeats from games that match the pattern in more than one row.
- The semantic-first order evaluates the filter on all 1,000 main-set games. That is 3.9 times the calls of the reference plan, and 741 of them concern games the restriction excludes.
- On a cold cache those 741 calls are new paid requests. Choosing the evaluation order is therefore what decides the cost of Q3, not the answer, which is the same in every shape.

**Reference plans.**
- The reference plans are the shapes that issue one call per distinct binding, verified in the gateway log:
  - Q1: `query/q1.rq`, a subquery over the main set, then FILTER;
  - Q3: `query/q3_struttura_prima.rq`, a DISTINCT structural subquery, then FILTER.
- The limit-barrier shape of the course slides gives the same counts on our data.
- The counts are identical to a run with the deterministic keyword stub (`results_dev_fake.md`). Only the answers depend on the model; where the engine places the call does not.
