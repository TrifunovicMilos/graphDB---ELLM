# Our own queries (mandatory at M2, 10 December)

Six queries written by the group, one per type: Q1, Q2, Q3, Q4, Q6 and Q8. Q7, the same join on the large join set, is optional (bonus). There is no own query of type Q5. With M2 each query comes with:

1. the question in natural language and its operator;
2. the answer-key query on the **hidden** statements, with the hierarchical expansion `(wdt:P279|wdt:P361)*` where it applies;
3. its positive rate on the **evaluation** set;
4. a leakage check on the text of 20 positives.

Design them on dev; report the positive rate and the leakage check on eval. A query whose answer is in the text, or whose key cannot be computed from the slice, goes back to the group (project slides; worked example: "Which films deal with the Cold War?").

| Type | What the query keeps |
|---|---|
| Q1 | a filter on a **frequent** value of a hidden property (the common Q1 is 20% of the main set) |
| Q2 | a filter on a **rare** value (common Q2: about 3%; the course example at 2.6% counts as rare) |
| Q3 | a structural restriction (visible statements), then a filter |
| Q4 | a classification over **5 to 8** labels |
| Q6 | a join on the small join set, a relation decided by the statements of both sides |
| Q8 | a filter followed by a group-by |

Hidden properties of the games domain: P136 genre, P179 part of the series, P155 follows, P156 followed by, P8345 media franchise (on games); P527 has part(s) (on series). `data/games/<set>/property_catalog.csv` lists the frequent values of every property, the hidden ones included, and `hierarchy.csv` the subclass / part-of closure.

## What we submit: `submission/`

For the own queries, M2 asks for one JSON specification per query in the course format, and nothing else (Query Pool Generator, student manual of 30 November; schema "own query submission v1"). Ours are `submission/g06-Q1.json` … `g06-Q8.json`. The instructors build the pool graphs from them: the course tool merges `graph.nt` and `hidden.nt`, then hides only the properties listed in `hidden_properties`, so everything else that is hidden in the release becomes visible again. That is why our Q6 also hides P179, P527 and P8345: they would show which game belongs to which series. P136 is hidden on every entity, the series included.

Check them with the course tool (Python 3.11+, from its folder):
```bash
./pool.sh validate /path/to/own_queries/submission
./pool.sh stats /path/to/own_queries/submission /path/to/data/games/dev
./pool.sh stats /path/to/own_queries/submission /path/to/data/games/eval
```
On 10 December: six valid specifications, no warnings on dev and eval, the same answers as `keys/`, and a Q3 restriction that keeps 37% of the main set (the tool requires 10–40%).

The folder holds the six specifications only: the tool reads every `.json` of the folder it is given, and our `query.json` files are not in the course format. The two must stay in step: the question and ℓ of `query.json` equal those of the specification, and `key.rq` returns the rows of its `ground_truth_query`.

## Results of the runs (18–19 December)

Each query ran once on dev and once on eval with `own_queries/run_own.py` (prompt v1, Gemini 3.5 Flash-Lite through the gateway). The course checker scores them against our keys: the rows of `results.csv` with `query_set` `own`.

| Query | Metric | Dev | Eval |
|---|---|---|---|
| g06-Q1 sports games | F1 (P / R) | 0.932 (0.912 / 0.954) | 0.933 (0.910 / 0.956) |
| g06-Q2 post-apocalyptic setting | F1 (P / R) | 0.309 (0.185 / 0.944) | 0.267 (0.158 / 0.862) |
| g06-Q3 Nintendo platform, then sports | F1 (P / R) | 0.933 (0.933 / 0.933) | 0.932 (0.902 / 0.965) |
| g06-Q4 gameplay family | macro-F1 / accuracy / hit rate | 0.846 / 0.854 / 0.863 | 0.856 / 0.867 / 0.874 |
| g06-Q6 game and series share a genre | F1 (P / R) | 0.202 (0.115 / 0.835) | 0.231 (0.134 / 0.832) |
| g06-Q8 sports games per decade | mean absolute relative error | 0.093 | 0.044 |

0 parse failures. 2.84 USD in new requests; Q3 was answered entirely from the cache of Q1 (same criterion), and Q8 replays Q1.

**What the results show.**
- **Q1 and Q3 are high because the text gives the answer away,** as the leakage check predicted: in 13 of the 20 eval positives of Q1 (16 of 20 for Q3) the text says "sports", "sport" or "racing".
- **Q2: the model accepts far more than the key.** 92 games accepted on dev against 18 in the key (317 against 58 on eval). Of the 75 dev false positives, only 5 have a text that mentions an apocalypse or a wasteland (16 of 267 on eval). A sample mixes games that plausibly fit but lack the Wikidata statement (Escape Dead Island, Tides of Tomorrow) with games that clearly do not (Spyro, Ty the Tasmanian Tiger, Guilty Gear): ground-truth incompleteness and model over-acceptance together. A hand check of a sample, which would say how many are true after all, is not done yet.
- **Q6: the model reads "share a genre" much more loosely than the key.** It accepts a median of 34 of the 100 series per game on dev (37 on eval). Of the 1,444 dev false-positive pairs (1,595 on eval):
  - 62% share no related genre in Wikidata at all (66% on eval), for example an ice-hockey game and a racing series;
  - 25% involve a series with no genre statement (14% on eval), a gap of the key: all the pairs of such a series are negative;
  - 12% have genres where one is a subgenre of the other (19% on eval): the key matches only identical genre items, by decision (see `Q6/query.json`).

  The wording of ℓ decides these borderline cases, and other groups will run this query in the pool with the same wording.

## How to write one

1. Copy the folder of the same type from `selftest/` (each one rebuilds the key of the common query of that type) to `own_queries/<type>/`, for example `own_queries/Q2/`.
2. Edit `query.json`:
   - the question;
   - the criterion ℓ;
   - for Q4, the label set;
   - the leak terms, the words that would state the answer;
   - notes, for example a decision on a borderline case of the expansion;
   - optional: `hidden_property` (`P136`) and `expands` (the value the key expands to, e.g. `Q868217`), so that
     the leakage file lists the subgenres through which the positives enter the key, for the hand check.
3. Edit `key.rq`. It runs on `graph.nt` + `hidden.nt`. Its columns, in order:
   - Q1–Q3: the entity;
   - Q4: the entity and one true label as an item, one row per label;
   - Q6: left and right;
   - Q8: the entity and its group.

   Optional, for a Q3 type: `inputs.rq`, the structural restriction alone (one column, no `DISTINCT`). With it, the
   positive rate and the keyword baseline are computed inside the restriction, and the duplicate rows are counted.
4. Build and check:
   ```bash
   export SEMOPS_CHECKER_PATH=/absolute/path/to/semops_check.py   # validates every key.json with the course checker
   python own_queries/build_keys.py            # or --only Q2
   ```
   It writes:
   - `keys/games/<set>/<group>-<type>/key.json` for dev and eval, the layout the checker reads;
   - `own_queries/summary.md`, with the key sizes, the positive rate on eval and a keyword baseline on τ (how far the leak terms alone find the answer);
   - `own_queries/<type>/leakage_eval.md`, with the τ of 20 random eval positives to read by hand.
5. Write or update the course specification in `submission/` (same question, ℓ and answer key), check it with the course tool, then commit `own_queries/`, `keys/` and `summary.md`.

`python own_queries/build_keys.py --selftest` rebuilds the six common keys from `selftest/` and compares them with `gt/`. All PASS on dev and eval, and the checker accepts every key file.

## Notes

- The group id in the key path comes from `semops/config.py` (`g06`): rebuild the keys if it ever changes.
- Running the own queries: `own_queries/run_own.py` reads a course specification of `submission/` and runs its reference plan, with the specification's criterion verbatim (see the docstring). Run files have `query_set` `own` and `query_id` `g06-<type>`, under `runs/games/<set>/g06-<type>/`. A Q4 run classifies only the entities with at least one of our labels (the course's `ex:set-q4_input` in a pool graph) and answers with the label **items** (Q-ids), as in the key: the checker maps English names to items only for the common Q4. Q8 replays a full run of our Q1 (`--source-run`). Commands: [`docs/reproduce.md`](../docs/reproduce.md), section 5.
- What the summary shows on the common Q2, as an example: on eval, the leak term "visual novel" alone finds 78% of the visual novels at precision 0.88. A query like that mostly measures string matching, so choose values the text does not usually name, and say so in the report.
