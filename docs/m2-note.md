# LLME – M2 Note: Reference System

10 December 2026 · Group LLME, games domain · Luca Dusi, Milos Trifunovic, Laszlo Kosa, Edoardo Zanella

All numbers below come from the run files in `runs/games/dev/`, scored by the course checker (`results.csv`: 11 runs, 0 errors; the 7 warnings only say that the eval runs are missing, which is M3 work).
- **Engine:** Oxigraph 0.5.13 through pyoxigraph.
- **Oracle:** Gemini 3.5 Flash-Lite on Vertex AI, through the course gateway.
- **Prompt version:** v1, frozen: τ = label + English Wikipedia lead, cut at 1,200 characters; instructions F0, C0, M0 and J5.
- **Group id:** `g06`, assigned by the course on 10 December (group LLME).

## 1. Engine binding and reference plans

**Binding.** The four operators are SPARQL functions (`ex:sem_filter`, `ex:sem_classify`, `ex:sem_map`, `ex:sem_join`) bound to Python through pyoxigraph's `custom_functions`. τ is stored in the graph as `ex:tau`: the query passes it to the function together with ℓ, for example `FILTER(ex:sem_filter(?tau, "the game is a platformer"))`, and the function sends the request to the gateway.

**Reference plans.** Each common query is implemented with the shape that issues **one model call per distinct binding**: a sub-select that fixes the inputs, followed by the FILTER or BIND that calls the semantic function. The call counts in the gateway log confirm the shape for every query:

| Query | Calls on dev |
|---|---|
| Q1, Q2, Q5 | 1,000 each |
| Q3 | 259 |
| Q4 | 444 |
| Q6 (5,000 pairs) | 5,000 |
| Q8 | 0 (replay of the Q1 decisions) |

Q3 runs in both orders:
- structure-first, live: the reference plan, shipped;
- semantic-first, replayed from the cached Q1 decisions.

Both return the same 53 games.

**Cached re-run.** A re-run served from the cache sends no new model request: the Q3 structure-first run and the Q5 re-run (resolver v2) have a cache-hit rate of 1.00 in the gateway log and paid 0 USD.

## 2. Evaluation-order study

**Setup.**
- Queries and shapes: Q1 in five shapes and Q3 in four. The shapes of a query return identical answer sets (Q1: 212 games, Q3: 53).
- Model: the oracle, with a warm cache (0 USD).
- Counting: the counts come from the gateway log. Oxigraph has no EXPLAIN, so the call count is our evidence of placement.

| Query | Shape | Calls | Outside input set | Repeated |
|---|---|---|---|---|
| Q1 | **subquery (reference, `query/q1.rq`)**, limit-barrier, flat, predicate-first | 1,000 each | 0 | 0 |
| Q1 | rows-bind (BIND on the rows of a join with P577) | 1,450 | 0 | 450 |
| Q3 | **structural-first (reference, `query/q3_struttura_prima.rq`)**, limit-barrier | 259 each | 0 | 0 |
| Q3 | naive-rows (pattern and predicate in one group) | 272 | 0 | 13 |
| Q3 | semantic-first | 1,000 | 741 | 0 |

**Findings.**
- Repeated calls are identical requests that the cache answers: they cost time, not money.
- In Q3, the semantic-first order makes 3.9 times the calls of the reference plan, and 741 of them concern games the structural restriction excludes. On a cold cache those are paid requests, so the evaluation order decides the cost of Q3, not its answer.
- The counts are identical with the deterministic stub, so placement depends on the engine and not on the model.

Details: `docs/report/order-study.md`.

## 3. Common queries on the development set

| Query | Operator | Result (dev) | Calls | Cost (USD) |
|---|---|---|---|---|
| Q1 | sem_filter | F1 0.859 (P 0.835, R 0.885); direct key 0.815 | 1,000 | 0.08 |
| Q2 | sem_filter | F1 0.800 (P 0.80, R 0.80; 30 positives) | 1,000 | 0.08 |
| Q3 | filter after a restriction | F1 0.833 (P 0.755, R 0.930); both orders give the same answer | 259 | 0.02 |
| Q4 | sem_classify | macro-F1 0.869, accuracy 0.856, hit rate 0.858; 0 labels outside L | 444 | 0.06 |
| Q5 | sem_map | accuracy 0.738, unresolved 17.8% | 1,000 | 0.10 |
| Q6 | sem_join | F1 0.969 (P 1.00, R 0.94) | 5,000 | 0.81 |
| Q8 | filter + group | mean absolute relative error 0.066; the one empty decade (1970s, 4 games) gets 0 predicted | 0 | 0 |

All runs had 0 parse failures. Cost is the checker's `cost`: the distinct model requests priced as if the cache were empty, which is how the course counts money. Q3 and Q5 were served from the cache, so they paid nothing new. By this measure the seven references total 1.15 USD; the money actually spent on them was 1.13 USD.

## 4. What the errors show

**Q1: the false positives** (`analysis/q1-errors.md`). We read all 35 of them, each against its Wikipedia article:

| Group | Count |
|---|---|
| Platformers by Wikipedia (18 by the very text the model received) | 21 |
| Borderline: run-and-gun, metroidvania, puzzle-platformer | 10 |
| Model errors | 4 |

Most false positives are therefore missing genre statements in Wikidata. Counted as positives, they would raise precision from 0.835 to at least 0.934.

**Q1: the false negatives.** 22 of the 23 texts never mention platforming, and 8 of the 23 games enter the key only through the genre hierarchy.

**Q5: matching** (`analysis/q5-matching.md`).
- The model's developer names are resolved to entities through the label and alias files. Exact matching left 29.2% of the games unresolved.
- Resolver v2 handles legal and company suffixes and answers that name several companies. Its tie-break prefers label matches, then the entity that is more often developer of games *outside* the input set. The input games' own statements are never read.
- It raised accuracy from 0.642 to 0.738 on the same cached answers, at no cost. The rules were chosen on dev and will run unchanged on eval.

## 5. Our six queries

**What we submit.** As the course's Query Pool Generator manual asks, the own-query deliverable is one JSON specification per query, in the course format: `own_queries/submission/g06-<type>.json`. Each one holds the question, ℓ, the answer-key query over the complete graph and the properties to hide; Q1–Q3 add the direct key, Q3 its restriction, Q4 its label set and Q8 its grouping query. The course tool validates all six, and its statistics on dev and eval show no warnings and the same answers as our keys. The Q3 restriction keeps 37% of the main set, inside the 10–40% the tool requires.

Internally, the keys are built from `own_queries/<type>/key.rq`, which returns the same rows as the answer-key query of the specification. It runs over the hidden statements, with the `(wdt:P279|wdt:P361)*` expansion where it applies. Positive rates and leakage checks are measured on eval:
- **Leakage, 20 positives:** 20 random eval positives per query (seed 42) are listed with their text in `own_queries/<type>/leakage_eval.md`. The column counts those whose text contains a leak term; for Q4, the name of one of the game's true labels.
- **Keyword baseline:** how far the leak terms alone find the positives in τ, over all the positives.

Details: `own_queries/summary.md`.

| Type | Operator | Question (ℓ) | Key dev / eval | Positive rate (eval) | Leakage, 20 positives | Keyword baseline on τ (R / P) |
|---|---|---|---|---|---|---|
| Q1 | sem_filter | sports games, racing games included | 130 / 457 | 11.4% | 13 of 20 | 0.65 / 0.89 |
| Q2 | sem_filter | set in a post-apocalyptic world | 18 / 58 | 1.4% | 6 of 20 | 0.26 / 0.39 |
| Q3 | sem_filter after a structural restriction | the Q1 filter on games with a Nintendo platform | 60 / 171 | 11.5% of 1,486 | 16 of 20 | 0.61 / 0.90 |
| Q4 | sem_classify | gameplay family among six labels | 518 / 2,052 inputs | 1,887 single-label | 13 of 20 name a true label | – |
| Q6 | sem_join | the game and the series share a genre | 224 / 297 pairs | 5.9% of pairs | measured on all 297 true pairs: the game's text names the shared genre in 56% | – |
| Q8 | sem_filter, then a count per decade | the Q1 filter per decade | 130 / 457 | tens per decade | 13 of 20, as Q1 | as Q1 |

The six labels of Q4 are sports, strategy, simulation, shooter, fighting and role-playing.

**Decisions after reading the positives.**
- Racing games stay in the sports key, and the criterion says so: "racing games count as sports games". The texts say "racing", not "motorsport".
- The parkour and dance subtrees are left out.
- Q6 matches genres directly, because through the hierarchy the broad "action game" decided most pairs.
- Q6 has a known gap in its key: 24 dev and 11 eval series have no genre statement, so all their pairs count as negatives, even when the game shares a genre in reality. A missing statement does not certify a negative, so these pairs are a limit of the key, not of the model. The course tool checks the evidence on the game side only.

The leakage figures are reported openly. Q4 and the sports queries are the most exposed. In Q4, 13 of the 20 texts name a true label. In Q1, 13 of the 20 texts contain a leak term: "sports" or "sport" in 8, "racing" in 5 (Q3: 16 of 20, 10 of them "racing"). "Racing" is a leak term because the criterion names racing games: a text that calls the game a racing game states the answer. Keywords alone then find 65% of the Q1 positives at precision 0.89, so part of these queries can be decided on words, as in the common Q2, where "visual novel" alone finds 78% of the eval positives. Q6 is still decided by the statements of both sides. In the pool version of the graph, the course hides P136 on every entity, the series included, and our Q6 also hides P179, P527 and P8345, which would show which game belongs to which series.

## 6. Optimization (ahead of M3)

**O1, the proxy–oracle cascade.**
- **Proxy:** qwen2.5:3b, through log-probabilities. **Oracle:** Flash-Lite.
- **Calibration:** on Q1 dev. Three operating points are reproduced exactly by run files.
- **Thresholds:** fixed for eval.

| Point | Oracle calls | f1_ref | F1 vs key | Cost vs reference |
|---|---|---|---|---|
| 0.90 | 57 (5.7%) | 0.900 | 0.820 | −94% |
| **0.96 (chosen)** | 168 (16.8%) | 0.961 | 0.849 | −83% |
| 0.99 | 629 (62.9%) | 0.990 | 0.858 | −36% |

## 7. Budget, open issues and next steps

**Budget.** 1.13 USD spent on the dev references, out of 150 USD in credits. The O1 runs, the order study and the Q5 re-run were cache hits.

**Open issues.**
- **Group id: resolved.** The course assigned `g06` on 10 December. `tools/set_group_id.py` relabelled every run file, key folder, experiment log and result table from the earlier placeholder, without any model call; every metric stayed identical. Only the course gateway log (`calls.jsonl`) still lists the earlier runs under the placeholder id.
- **Oxigraph version.** Every run was recorded with 0.5.13. The pin in `requirements.txt` now follows our evidence (0.5.13), while the course ran the data with 0.5.11.
- **Shared cache.** The group cache on B2 is being set up, so that every member can re-run the references at no cost.
- **Prompt template, a question for the TA.** Our input is `Criterion: <ℓ>`, a blank line, then `Item: <τ>` (`semops/prompts.py`), while the binding code in the slides uses `Input:`. ℓ goes in verbatim. Is our template acceptable? Changing it now would mean prompt v2: a new cache, new reference runs and a new calibration.

**Next steps (M3).**
- The eval references, about 1.7 USD.
- O1 on eval with the same thresholds, and the frontier.
- The own-query runs.
- Materialization with provenance.
- Q7, as a bonus.
