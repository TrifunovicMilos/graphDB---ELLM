# Evaluation-order study, dev set

Engine pyoxigraph 0.5.13. Model: `gemini-3.5-flash-lite` through the gateway, counts from the gateway log. Prompt version v1, tau A. Written by `order_study/order_study.py` on 2026-12-09 15:47.

Inputs: Q1 1000 main-set games; Q3 259 games after the structural restriction.

| query | shape | file | function calls | outside the input set | repeated | answer | same answer | one call per input | log calls | distinct requests | cache hits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Q1 | subquery | `query/q1.rq` | 1000 | 0 | 0 | 212 | yes | yes | 1000 | 1000 | 1000 |
| Q1 | limit-barrier | `order_study/shapes/q1_limit_barrier.rq` | 1000 | 0 | 0 | 212 | yes | yes | 1000 | 1000 | 1000 |
| Q1 | flat | `order_study/shapes/q1_flat.rq` | 1000 | 0 | 0 | 212 | yes | yes | 1000 | 1000 | 1000 |
| Q1 | predicate-first | `order_study/shapes/q1_filter_first.rq` | 1000 | 0 | 0 | 212 | yes | yes | 1000 | 1000 | 1000 |
| Q1 | rows-bind | `order_study/shapes/q1_rows_bind.rq` | 1450 | 0 | 450 | 212 | yes | no | 1450 | 1000 | 1450 |
| Q3 | structural-first | `query/q3_struttura_prima.rq` | 259 | 0 | 0 | 53 | yes | yes | 259 | 259 | 259 |
| Q3 | limit-barrier | `order_study/shapes/q3_limit_barrier.rq` | 259 | 0 | 0 | 53 | yes | yes | 259 | 259 | 259 |
| Q3 | naive-rows | `query/q3_naive.rq` | 272 | 0 | 13 | 53 | yes | no | 272 | 259 | 272 |
| Q3 | semantic-first | `query/q3_semantica_prima.rq` | 1000 | 741 | 0 | 53 | yes | no | 1000 | 1000 | 1000 |

Columns: *function calls* = evaluations of the semantic function by the engine; *outside the input set* = calls on entities the query excludes (new requests: they cost money); *repeated* = calls beyond one per distinct entity (identical requests: cache hits, they cost time); *same answer* = same result set as the first shape of the query (the reference plan).

Shapes:
- Q1 `subquery`: reference plan: subquery over the main set, then FILTER
- Q1 `limit-barrier`: reference shape of the slides: DISTINCT subquery with LIMIT, then FILTER
- Q1 `flat`: predicate in the same group as the pattern
- Q1 `predicate-first`: predicate written before the restriction to the main set
- Q1 `rows-bind`: BIND on the rows of a join with P577, before DISTINCT
- Q3 `structural-first`: reference plan: DISTINCT structural subquery, then FILTER
- Q3 `limit-barrier`: reference shape of the slides: DISTINCT ?e ?tau subquery with LIMIT
- Q3 `naive-rows`: pattern and predicate in one group, no DISTINCT
- Q3 `semantic-first`: the filter on every main-set game first, then the restriction
