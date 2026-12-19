# Provenance queries, eval set

Written by `provenance/run_queries.py` from `provenance/derived/eval.trig`.

## Mixed query 1: derived developer, then asserted country

| Games whose developer is based in Japan | Games |
|---|---|
| through the model-derived developer (`q1_derived_then_asserted`) | 996 |
| through the asserted developer, the common Q3 restriction (`q1_asserted_restriction`) | 1090 |
| both | 930 |
| derived only | 66 |
| asserted only | 160 |

## Mixed query 2: confident derived facts, with evidence, against Wikidata

| Confident derived developers (score >= 0.9) | 2497 |
|---|---|
| Wikidata asserts the same developer | 2096 (83.9%) |
| Wikidata asserts another developer, not this one | 256 (10.3%) |
| Wikidata asserts no developer | 145 (5.8%) |

| Derived series memberships (Q6) | 47 |
|---|---|
| Wikidata asserts them (P179, hidden) | 47 |

## Separability (game -> developer)

| View | Edges |
|---|---|
| asserted facts (default graph) | 3472 |
| derived facts (named graphs of the runs) | 2844 |
| both together (union, each edge once) | 3998 |
| edges that are asserted and derived | 2318 |
