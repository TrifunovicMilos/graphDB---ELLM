# Evaluation-order study, eval set

Engine pyoxigraph 0.5.11. Model: stub: semops.fake.FakeBackend (deterministic keyword rule). Prompt version v1, tau A. Written by `order_study/order_study.py` on 2026-12-04 17:12.

Inputs: Q1 4000 main-set games; Q3 1090 games after the structural restriction.

| query | shape | file | function calls | outside the input set | repeated | answer | same answer | one call per input |
|---|---|---|---|---|---|---|---|---|
| Q1 | subquery | `query/q1.rq` | 4000 | 0 | 0 | 898 | yes | yes |
| Q1 | limit-barrier | `order_study/shapes/q1_limit_barrier.rq` | 4000 | 0 | 0 | 898 | yes | yes |
| Q1 | flat | `order_study/shapes/q1_flat.rq` | 4000 | 0 | 0 | 898 | yes | yes |
| Q1 | predicate-first | `order_study/shapes/q1_filter_first.rq` | 4000 | 0 | 0 | 898 | yes | yes |
| Q1 | rows-bind | `order_study/shapes/q1_rows_bind.rq` | 6063 | 0 | 2063 | 898 | yes | no |
| Q3 | structural-first | `query/q3_struttura_prima.rq` | 1090 | 0 | 0 | 265 | yes | yes |
| Q3 | limit-barrier | `order_study/shapes/q3_limit_barrier.rq` | 1090 | 0 | 0 | 265 | yes | yes |
| Q3 | naive-rows | `query/q3_naive.rq` | 1164 | 0 | 74 | 265 | yes | no |
| Q3 | semantic-first | `query/q3_semantica_prima.rq` | 4000 | 2910 | 0 | 265 | yes | no |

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
