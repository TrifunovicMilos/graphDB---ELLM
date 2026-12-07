# Work split: four parts in parallel (from 7 December)

Four parts that run at the same time. Each part has its own files, its own branch and its own outputs, so nobody edits someone else's files and nobody waits for someone else to start. Deadlines: **M2 on Thursday 10 December**, M3 on 21 December, final submission on 8 January.

| Part | Area | Owns (only this person edits it) | For M2 (10 December) | Suggested owner |
|---|---|---|---|---|
| 1 | Own queries | `own_queries/<type>/`, `keys/`, `own_queries/summary.md` | the six own queries with keys, positive rates and leakage checks | Luca (opened PR #1) |
| 2 | Common queries and reference runs | `run.py`, `semops/` except `cascade.py`, `query/`, `semops/config.py`, `prices.json`, `docs/reproduce.md`, the `ref` run files of the common queries, `results.csv` | group id; dev reference runs of Q2–Q6; Q3 and Q8 replays; checker | Milos (wrote the core) |
| 3 | Analysis and provenance | `order_study/`, `analysis/` (new), `provenance/` (new), `docs/m2-note.md`, `docs/report/`, `README.md` | order study through the gateway; Q1 error analysis; M2 note | SequoiaB (wrote the docs) |
| 4 | Optimization | `o1_cascade/`, `semops/cascade.py`, `blocking/` (new), the O1 and Q7 run files | three O1 operating points on dev | kosalaszlo (wrote O1) |

The suggested owners follow what each of us already did; swap freely. Write in the group chat which part you take. If a part still has no owner on **Tuesday 8 December** evening, we split it among the others.

## Rules that keep us out of each other's way

1. **One branch per part**, from `m2-integration`: `part1-own-queries`, `part2-runs`, `part3-analysis`, `part4-optimization`. Merge into `m2-integration` with small pull requests. `m2-integration` becomes `main` once the group approves it.
2. **Edit only the files of your part** (table above). If you need a change in someone else's files, ask the owner. The core code (`run.py`, `semops/`, `query/`) belongs to Part 2. Parts 1 and 4 write their runners in their own folders and import `semops`, without editing it.
3. **Prompts are frozen (v1).** Nobody changes τ, the instructions or the answer schemas: a change invalidates the cache, the reference runs and the O1 calibration.
4. **One gateway cache for the group.** Configure the group cache on B2 (`~/llm-gateway/docs/CACHE_B2.md`). Run `cache pull` before working and `cache push` after every run: a request someone already made is then a free cache hit for everyone. Logs and run files are not synchronized; run files go through Git.
5. **Group id.** Part 2 sets the real one in `semops/config.py` as soon as the course gives it. Until then `g00` is for tests only: pull before writing an official run file.
6. **Report.** Each part writes its sections in `docs/report/part<N>-<topic>.md`; Part 3 assembles them. Everyone writes their own paragraph of the contribution statement.
7. **One line a day in the group chat:** done, next, blocked.

## Part 1: own queries

**Goal.** The six own queries, mandatory at M2. After M2: their runs, and the pool.

**For M2:**
1. Choose one query per type, following the rules in `own_queries/README.md`:
   - Q1: a frequent value of a hidden property;
   - Q2: a rare value;
   - Q3: a structural restriction, then a filter;
   - Q4: a classification over 5 to 8 labels;
   - Q6: a join on the q6 sets;
   - Q8: a filter followed by a group-by.

   The hidden properties of games:
   - genre (P136, 183 values on dev);
   - series (P179);
   - follows and followed by (P155, P156);
   - franchise (P8345);
   - has part (P527, on series).

   `data/games/dev/property_catalog.csv` lists their frequent values.
2. For each query:
   - copy `own_queries/selftest/<type>/` to `own_queries/<type>/`;
   - write `query.json` and `key.rq`;
   - run `python own_queries/build_keys.py` with `SEMOPS_CHECKER_PATH` set.
3. Read the 20 positives in `own_queries/<type>/leakage_eval.md`. Replace a query whose text states the answer: `summary.md` shows its keyword recall.
4. Commit `own_queries/<type>/`, `keys/` and `own_queries/summary.md`.

**Done when:**
- the six folders are committed;
- the checker accepts every `keys/games/{dev,eval}/<group>-<type>/key.json`;
- `summary.md` gives each positive rate and leakage check on eval.

**After M2:**
- Run the own queries on dev and eval with a runner in `own_queries/`. Its run files have `query_set` `own` and `query_id` `<group>-<type>`. Build the run document as `semops/runfiles.py` does and call the checker's `write_run_file`, without editing `semops/`. A Q4-type run answers with the label items, like its key.
- From 21 December, the pool selection on both domains (games and films; `data-films.zip` is in the course package): first as-is, then recalibrated if useful.

**Needs:** nothing, for M2. **Gives:** the keys and `summary.md`, which go into the M2 note.

## Part 2: common queries and reference runs

**Goal.** The reference plans of the common queries, run with the oracle, and the core code everyone imports.

**For M2:**
1. Ask the course (Moodle or the professor) for our group id. As soon as it arrives:
   - set `GROUP_ID` in `semops/config.py`;
   - tell the group.
2. Set up the gateway with the oracle route (`docs/reproduce.md`, section 2) and the group cache (rule 4).
3. Dev reference runs, plan `ref`, `--write-run`:

   | Run | Calls |
   |---|---|
   | Q2 | 1,000 |
   | Q4 | 444 |
   | Q5 | 1,000 |
   | Q6 | 5,000 |
   | Q3 structure-first (with `--ship`) | 259 |
   | Q3 semantic-first and Q8 replays (`--source-run <Q1 ref>`) | 0 |

   - Q1 is already done (`g00-dev-q1-ref`). Re-run it under the real id when that arrives: the answers come from the cache, so it costs nothing.
   - With our `prices.json`, the whole dev set costs about 1 USD, mostly Q6.
4. Run the checker on the repository. Commit the run files and `results.csv`.

**Done when:**
- every common query has one usable `ref` run on dev;
- the checker reports 0 errors;
- `results.csv` is committed.

**After M2:**
- the evaluation runs, once per plan (references and replays);
- Q5 matching beyond identical names;
- the official price list, once it is published;
- the response cache shipped with the submission;
- one-command reproduction from a clean clone, tested on another machine.

**Needs:** access to the oracle (the team's cloud project). **Gives:**
- the run files and `results.csv`, for Parts 3 and 4;
- the eval references, which Part 4's eval runs reuse from the cache.

## Part 3: analysis and provenance

**Goal.**
- For M2: the evaluation-order study, the error analysis and the M2 note.
- After M2: the threats to validity with numbers, and the materialization with provenance (criterion F, 5 points).

**For M2:**
1. Run the order study through the gateway, with the local model:
   - `cache pull` first;
   - then `python order_study/order_study.py --llm gateway --yes`;
   - commit `order_study/results_dev_gateway.*`;
   - write its paragraph for the report in `docs/report/part3-order-study.md`: the shapes, the counts from the gateway log, and the name of the reference shape.
2. Do the error analysis on dev.
   - The Q1 reference (`runs/games/dev/Q1/g00-dev-q1-ref.json`) has 35 false positives and 23 false negatives.
   - Check the false positives by hand (Wikipedia) and count how many are platformers after all. This measures the incompleteness of the ground truth.
   - Write the result in `analysis/q1-errors.md`. Do the same for Q2 once Part 2's run is in.
3. On 9–10 December, write the M2 note `docs/m2-note.md` from the outputs of the four parts:
   - `results.csv`;
   - `own_queries/summary.md`;
   - the order study;
   - the O1 points.

   The course files do not fix the format of M2: ask the TA whether a note is expected.

**After M2:**
- **Materialization and provenance.**
  - Write the decisions of a run back into the graph as derived edges, in one named graph per run. Annotate each edge with the operator, the criterion, the model, the plan, the score, the run and the timestamp.
  - Write the two provenance queries of the slides:
    - a derived edge followed by an asserted one;
    - the derived edges with their evidence, and whether Wikidata asserts the same fact.
- **Threats to validity with numbers:** repeated runs for the variance (in a separate cache namespace), and the leakage re-check.
- **Report:** assemble the sections the parts write in `docs/report/`.

**Needs:** the run files of Parts 2 and 4, read only. **Gives:** the M2 note and the assembled report.

## Part 4: optimization

**Goal.** Optimization O1, the cascade, with its frontier. Then Q7, the optional large join (bonus).

**For M2:**
1. Decide the three operating points and the one we ship. `o1_cascade/README.md` proposes 0.90, 0.96 and 0.99, shipping 0.96. Write the decision there.
2. Run the three points on dev with the commands in `o1_cascade/calibration_dev_q1.md`.
   - The oracle's calls are cache hits of the Q1 reference, on the machine that ran it or after `cache pull`, so this is nearly free.
   - Check that the checker's `oracle_fraction` and `f1_ref` match the calibration.
3. Optional: check the frozen prompts with the oracle on about 100 dev games (`tau_experiments/README.md`, "Limits of this evidence").

**After M2:**
- **O1 on eval:**
  - run the same thresholds on eval, once Part 2's eval reference is in (cache hits);
  - draw the frontier on eval;
  - write the optimization section of the report.
- **Q7 (bonus):**
  - top-10 blocking with embeddings through the gateway;
  - `candidates` and `oracle_check` in the run file;
  - its own runner in `blocking/`, with no edits to `run.py`.
- A second optimization also earns a bonus.

**Needs:** the Q1 dev reference (already in) and, for M3, the eval references from Part 2. **Gives:** the frontier and the shipped O1 runs.

## Dependencies, in short

For M2, nobody waits on anyone. The only exception is the M2 note: Part 3 reads what the others commit by 10 December. After M2, Part 4's eval runs and Part 3's provenance read Part 2's run files. Part 1 is the biggest M2 item and needs no oracle, so it can start right away.
