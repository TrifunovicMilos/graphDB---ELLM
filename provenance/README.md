# Materialization and provenance

Model-derived facts are written back as RDF, in their own named graphs and with their provenance, so that a query can ask for asserted facts only, derived facts only, or both (criterion F of the course).

## What is materialized (eval set)

| Run | Derived edge | Edges | Score |
|---|---|---|---|
| `g06-eval-q5-ref` (sem_map, "the company that developed the game") | `wd:<game> ex:derivedDeveloper wd:<company>` | 2,844 (the resolved answers of 4,000 games) | match confidence, see below |
| `g06-eval-q6-ref` (sem_join, "the game is part of the series") | `wd:<game> ex:derivedPartOfSeries wd:<series>` | 47 (the accepted pairs) | none: yes/no answers |

## Layout (`derived/eval.trig`)

The slides' design for RDF stores:
- **One named graph per run,** `ex:run-<run id>`. Derived edges never enter the default graph, which holds the asserted statements of `graph.nt`.
- **The run node** `ex:run-<run id>` is a `prov:Activity` with the operator, the criterion (`ex:expression`), the model, the plan, the prompt version, τ, the instructions, the cache namespace, the run file and `prov:startedAtTime` / `prov:endedAtTime`.
- **One reification node per derived edge** (`rdf:Statement`, `rdf:subject` / `rdf:predicate` / `rdf:object`) with `ex:operator`, `ex:expression`, `ex:model`, `ex:plan`, `ex:evidence`, `prov:wasGeneratedBy` the run node and `prov:generatedAtTime` (the time of the model call; for Q6, the end of the run). Q5 edges also carry `ex:score` and `ex:matchType`.

**Evidence.** For Q5, the model's raw answer, for example `model answer "Mythic Entertainment"`. It is read from the gateway's response cache, read-only and with no model call. Call *i* of the run file is the *i*-th main-set game in code order (the reference plan's `ORDER BY ?e`), and `materialize.py` stops unless resolving every cached answer reproduces the run file's answer: on eval all 4,000 do. For Q6, the pair that the join accepted.

**Score.** For Q5, the confidence of the name match, the product of three factors:

| Factor | Values |
|---|---|
| name table | exact name 1.0, without legal suffixes 0.9, without company words 0.8 |
| part of the answer | whole answer ×1.0, one company of several ×0.8, possessive form ("X's Y") ×0.7 |
| choice among candidates | one candidate ×1.0, label preferred over aliases ×0.95, tie-break by developer counts ×0.85 |

It is not a model probability: Gemini 3.5 Flash-Lite returned no log-probabilities (none in the cached responses), and asking for them would change every request. 2,497 of the 2,844 edges score at least 0.9.

## The queries (`queries/`)

The store (`run_queries.py`) keeps three kinds of facts apart: `graph.nt` in the default graph (asserted), `hidden.nt` in `ex:wikidata-hidden` (only to check derived facts against Wikidata), and one named graph per run (derived). Oxigraph's default graph is the default graph only, not the union, so a pattern without `GRAPH` sees asserted facts only.

- **Mixed query 1, a derived edge followed by an asserted one** (`q1_derived_then_asserted.rq`): the games whose *model-derived* developer is *asserted* to be based in Japan (P17 = Q17). `q1_asserted_restriction.rq` is the same restriction on asserted facts only, the pattern of the common Q3.
- **Mixed query 2, confident derived edges with their evidence, and whether Wikidata asserts the same fact** (`q2_confident_with_evidence.rq`): score ≥ 0.9, against Wikidata's developer statement (P178). `q2_series_vs_wikidata.rq` does the same for the derived series memberships, against the hidden P179.
- **Separability** (`q3_separability.rq`): the game → developer facts asked for asserted only, derived only, both, and in both.

## Results (eval, 19 December)

Full tables: `results/eval/*.csv` and `results/eval/summary.md`.

| Games whose developer is based in Japan | Games |
|---|---|
| through the model-derived developer | 996 |
| through the asserted developer (the common Q3 restriction) | 1,090 |
| both | 930 |
| derived only / asserted only | 66 / 160 |

| Confident derived developers (score ≥ 0.9) | 2,497 |
|---|---|
| Wikidata asserts the same developer | 2,096 (83.9%) |
| Wikidata asserts another developer, not this one | 256 (10.3%) |
| Wikidata asserts no developer | 145 (5.8%) |

All 47 derived series memberships are asserted by Wikidata (P179), as Q6's precision of 1.00 implies.

| Separability (game → developer) | Edges |
|---|---|
| asserted facts (default graph) | 3,472 |
| derived facts (named graphs of the runs) | 2,844 |
| both together (union, each edge once) | 3,998 |
| edges that are asserted and derived | 2,318 |

- **The derived restriction is close to the asserted one.** Reaching "developed in Japan" through the model's developer keeps 930 of the 1,090 games of the common Q3 restriction, and adds 66.
- **A confident derived edge is mostly right, but not always asserted.** In 145 cases Wikidata has no developer for the game at all: there the derived edge adds a fact the graph does not have, and its evidence and run say where it came from.

## How to run

```bash
python provenance/materialize.py --set eval      # needs the gateway's cache.sqlite3 (cache pull), read-only
python provenance/run_queries.py --set eval
```

`SEMOPS_GATEWAY_CACHE` points to the cache file if the gateway is not in `~/llm-gateway`. Both scripts make no model call. A rebuild writes the same `derived/eval.trig`, byte for byte (the quads are sorted).
