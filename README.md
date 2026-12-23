# Semantic operators on graphs: *games* domain (Oxigraph)

Team project for the course *Graph Databases* 2026/2027. Group: **LLME**.
Domain: video games with series. Engine: **Oxigraph** (`pyoxigraph`). Every model call goes through the course **LLM gateway**.

[M1 design note](docs/m1-design-note.pdf) · [M2 note](docs/m2-note.md) · [Reproduction guide](docs/reproduce.md) · [O1 calibration](o1_cascade/README.md) · [Own queries, as submitted](own_queries/submission/)

## Overview

SPARQL queries run on a video-game graph and, inside the query, a language model decides on each row. Four operators:

| Operator | What it does | Queries |
|---|---|---|
| `sem_filter` | yes/no on a row | Q1, Q2, Q3 |
| `sem_classify` | one label out of 8 | Q4 |
| `sem_map` | extracts free text, matched to an entity | Q5 |
| `sem_join` | yes/no on a (game, series) pair | Q6, Q7 (optional, with blocking) |

Q8 counts, per decade, the games accepted by Q1, with no new model calls.
Everything is measured: quality against the official solutions, cost in model calls and tokens (from the gateway log).

## Status

| Query | Status |
|---|---|
| Q1, Q2 filters | done |
| Q3 restriction + filter | done: two official runs with plan `ref`, as in the course example. The **structure-first** reference, `q3_struttura_prima` (259 calls on dev), and the **semantic-first** order replayed from a full Q1 run (`--source-run`, no calls). `q3_naive` and the live `q3_semantica_prima` are shapes of the order study |
| Q4 classification | done (the 8 labels are an enum of the answer schema) |
| Q5 extraction | done; resolver v2 (suffixes, multi-developer answers, tie-break): [`analysis/q5-matching.md`](analysis/q5-matching.md) |
| Q6 join 50 x 100 | done, nested loop (5,000 pairs) |
| Q7 large join (optional) | done on dev and eval on 19 December: top-k blocking with bge-small embeddings of τ, then `sem_join` on the kept pairs in 4 processes; k = 2 chosen on dev (k = 10 and k = 1 run for comparison); eval k = 2 shipped, F1 0.933 against 0.927 at k = 10 with 80% fewer calls; 30 output pairs checked by hand: [`q7_blocking/`](q7_blocking/README.md) |
| Q8 count per decade | done, replays a Q1 run |
| Run files (`semops-run/1`) | written by `run.py --write-run`; `--ship` marks the run the leaderboard uses |
| Evaluation-order study (M2) | done: Q1 in 5 shapes, Q3 in 4, with the stub and through the gateway (counts from the log): [`order_study/`](order_study/README.md), [`docs/report/order-study.md`](docs/report/order-study.md) |
| Own queries (M2) | done: the six course specifications in [`own_queries/submission/`](own_queries/submission/), validated with the course's Query Pool Generator, with keys, positive rates and leakage checks: [`own_queries/summary.md`](own_queries/summary.md). Run on dev and eval on 18–19 December with `own_queries/run_own.py`; results in [`own_queries/README.md`](own_queries/README.md) |
| Evaluation set (M3) | done for Q1–Q6 and Q8 (Q3 in both orders) on 17 December: [`results.csv`](results.csv); commands in [`docs/reproduce.md`](docs/reproduce.md) §4 |
| Materialization and provenance (M3) | done on eval: the Q5 developers and the Q6 series memberships written back as one named graph per run, with a `prov:Activity` run node and a reification node per edge (operator, criterion, model, plan, score, evidence); the two mixed queries and separability: [`provenance/`](provenance/README.md) |
| O1 cascade | calibrated on Q1 dev; three operating points run on dev and, with the same thresholds, once on eval; 0.96 shipped: [`o1_cascade/`](o1_cascade/README.md) |

## M3: where to look

M3 is the **optimization and the evaluation set**: the optimization calibrated on dev, its frontier, the final runs on eval, the large join and provenance. Everything is in this repository, tag `m3`. Course checker (version of 22 December, official price list) on the whole repository: **40 run files, 40 usable, 0 errors**; [`results.json`](results.json) is its output. The warnings concern the older single-file run format (`plan_id`, embedded price list), unknown parse retries, and the two Q3 runs marked as reference. [`results.csv`](results.csv) is the output of the earlier checker version; it gives the same quality numbers, and the cascade frontier is read from it.

| M3 item | Where | Main numbers (eval) |
|---|---|---|
| O1 cascade, calibrated on dev; three operating points; the same thresholds run once on eval | [`o1_cascade/README.md`](o1_cascade/README.md), frontier in `frontier_eval_q1.csv` and `frontier_dev_eval_q1.png` | shipped 0.96: 19.9% of the games to the oracle, f1_ref 0.968, F1 0.824 against 0.832 for the reference, −79% oracle cost (−74% total cost at the official prices) |
| Final runs of the common queries on eval, each plan once | [`runs/games/eval/`](runs/games/eval/), [`results.csv`](results.csv); commands in [`docs/reproduce.md`](docs/reproduce.md) §4 | F1 Q1 0.832, Q2 0.844, Q3 0.864 (both orders equal), Q6 0.959; Q4 macro-F1 0.834; Q5 accuracy 0.720; Q8 mean relative error 0.065 |
| Large join Q7 (optional): top-k blocking, then `sem_join` | [`q7_blocking/README.md`](q7_blocking/README.md), 30 pairs checked by hand in `handcheck_eval_topk2.csv` | shipped k = 2: blocking recall 0.976, F1 0.933 with 800 of the 200,000 pairs sent to the model |
| Materialization with provenance and the two mixed queries | [`provenance/README.md`](provenance/README.md), results in `provenance/results/eval/` | one named graph per run; 84% of the confident derived developers are also asserted by Wikidata |
| Our six queries, run on dev and eval | [`own_queries/README.md`](own_queries/README.md) ("Results of the runs") | F1 Q1 0.933, Q3 0.932; Q4 macro-F1 0.856; Q2 0.267 and Q6 0.231, explained there |
| Cost | [`results.json`](results.json), field `cost` | 8.22 USD for the 40 runs at the official prices (the local models are not free there); 7.06 USD actually paid, column `cost_paid` of [`results.csv`](results.csv) |

## M2 (10 December): status

M2 is the **reference system**: reference plans, the evaluation-order study, the common queries on the development set, and our six queries. The evidence is this repository; the summary is [`docs/m2-note.md`](docs/m2-note.md).

**Where to look (M2).** Everything is in this repository, tag `m2`.

| M2 item | Where |
|---|---|
| Summary for the TA, with all numbers | [`docs/m2-note.md`](docs/m2-note.md) |
| Our six queries (the course specifications) | [`own_queries/submission/`](own_queries/submission/) (`g06-Q1` ... `g06-Q8`); positive rates and leakage: [`own_queries/summary.md`](own_queries/summary.md) |
| Reference plans (one call per distinct binding) | [`query/`](query/) (`q1.rq`, `q3_struttura_prima.rq`, ...), run through [`run.py`](run.py) |
| Evaluation-order study (Q1 in 5 shapes, Q3 in 4) | [`order_study/`](order_study/README.md) and [`docs/report/order-study.md`](docs/report/order-study.md) |
| Results on the development set | [`results.csv`](results.csv) and the run files in [`runs/games/dev/`](runs/games/dev/) |
| How to reproduce | [`docs/reproduce.md`](docs/reproduce.md) |

**Done at M2** (tag `m2`). The checker then gave 11 run files, 0 errors; its 7 warnings only said that the eval runs were missing, which M3 added.
- **Reference plans:** one call per distinct binding, verified in the gateway log.
- **Dev reference runs of every common query:** Q1–Q6 and Q8, Q3 in both orders, with `results.csv`.
- **Evaluation-order study:** run with the stub and through the gateway.
- **Six own queries:** the course specifications in `own_queries/submission/` (for the own queries, the course manual asks for these files only), with keys, positive rates and leakage checks.
- **Analyses:** the Q1 error analysis ([`analysis/q1-errors.md`](analysis/q1-errors.md)) and the Q5 resolver v2 ([`analysis/q5-matching.md`](analysis/q5-matching.md)).
- **O1:** three operating points on dev.

## τ and prompts: version v1 (frozen)

What the model sees was chosen with two experiments on the development set (3B model, temperature 0); the method, all results and the reasons are in [`tau_experiments/README.md`](tau_experiments/README.md).

| Part | Frozen choice |
|---|---|
| τ (text of an entity) | **A**: label + Wikipedia lead, cut at 1,200 characters (`prompts.tau_label_lead`) |
| Filter instructions (Q1, Q2, Q3) | **F0**: the original text |
| Join instructions (Q6, Q7) | **J5**: strict; "if neither text mentions the other item, answer false" |
| Classify / map (Q4 / Q5) | **C0 / M0**: the original texts |

τ is built once per entity when the graph is loaded and stored as `ex:tau`; the queries pass `?tau` to the operators. The criterion ℓ always goes in verbatim (`Criterion: <ℓ>`). Every run file records `prompt_version` (`v1`, or `experimental` when `--tau` / `--instr` select something else). Changing any of these texts means a new version, new reference runs and a new cascade calibration.

## Repository layout

```
.
├── README.md
├── requirements.txt     pinned versions (pyoxigraph 0.5.13)
├── prices.json          price list: the official one plus our two local model names (the checker's --prices)
├── run.py               the program to launch
├── semops/
│   ├── config.py        group id, gateway address, criteria, label set
│   ├── prompts.py       frozen τ and instructions (v1), JSON schemas, prompt builders
│   ├── gateway.py       HTTP client of the LLM gateway
│   ├── fake.py          free fake models, for testing without any model
│   ├── operators.py     sem_filter / classify / map / join as Oxigraph functions
│   ├── engine.py        graph loading, running the .rq files, join sampling
│   ├── metrics.py       evaluation against gt/*.csv
│   ├── runfiles.py      official run files
│   ├── cascade.py       O1: proxy score from log-probabilities, thresholds, cascade backend
│   ├── blocking.py      Q7: embeddings, exact cosine ranking, top-k candidate pairs
│   ├── join_worker.py   Q7: one process of a parallel run (--workers)
│   └── pipelines.py     one function per query type
├── query/               q1 q2 q4 q5 q6 q7 and the q3 plans (.rq)
├── tau_experiments/     how τ and the instructions were chosen: scripts, results.csv, logs, README
├── o1_cascade/          O1 cascade: calibration script, curve and operating points, README
├── q7_blocking/         Q7: blocking probe on dev, recall curves, hand check of 30 pairs, results
├── order_study/         evaluation-order study (M2): query shapes of Q1 and Q3, script, results
├── own_queries/         our six queries (M2): submission/ (the course specifications we hand in), definitions, key builder, self-test, leakage checks
├── analysis/            Q1 error analysis, Q5 matching (resolver v2)
├── provenance/          derived facts written back with provenance (TriG), the mixed queries, results
├── docs/                M1 design note, M2 note, reproduction guide, order-study write-up
├── tools/               set_group_id.py: relabel the group id everywhere
├── runs/                official run files (committed)
├── keys/                answer keys of our own queries (committed; built by own_queries/build_keys.py)
└── data/games/          NOT committed: course data package (dev/, eval/)
```

## Setup

1. `python -m pip install -r requirements.txt` (pins pyoxigraph 0.5.13, the version every committed run file was recorded with)
2. Data: copy the course package to `data/games/` (never commit it; `hidden.nt` least of all).
3. **Gateway** (separate folder, e.g. `~/llm-gateway`): follow its README and manual. On a Mac with an Intel processor `bash setup.sh` fails on `onnxruntime`; install without the embedding libraries:
   ```bash
   uv sync --locked --python 3.12 --no-install-package fastembed --no-install-package onnxruntime
   ```
   then run the remaining steps of `setup.sh` by hand (`chmod +x bin/* tools/semops_cli.py`, copy `gateway.toml.example` to `gateway.toml` and `models.toml.example` to `models.toml`, copy the credential templates). Embeddings then come from `local/nomic-embed-text` (Ollama) or Google. Start it with `start server`; check with `curl http://127.0.0.1:8000/health`.
4. Local model: `ollama pull qwen2.5:3b` (Ollama must be running).
5. Run files: set `SEMOPS_CHECKER_PATH` to `semops_check.py` (outside this repository), and set `SEMOPS_GROUP_ID` (or edit `semops/config.py`). `SEMOPS_GATEWAY_LOG` must point to the gateway's `data/calls.jsonl` if the gateway is not in `~/llm-gateway`.

## Usage

```bash
python run.py <Q1|Q2|Q3|Q4|Q5|Q6|Q8> [--llm fake|gateway] [--model NAME] [--set dev|eval]
              [--n N] [--m M] [--plan ID] [--run-id ID] [--reference-run ID]
              [--source-run ID] [--query-file FILE] [--write-run] [--ship] [--yes]
              [--tau ID] [--instr ID] [--inputs FILE]
              [--proxy-model NAME] [--theta-low X] [--theta-high Y] [--target T]
```

| Option | Meaning |
|---|---|
| `--llm` | `fake` (default, free) or `gateway` (real model) |
| `--model` | public model name of the gateway (default `local/qwen2.5:3b`) |
| `--n` | only the first N inputs (0 = all) |
| `--m` | Q6 tests only: M series on the right; makes the test easier than the real one |
| `--plan` | plan id in the run file (`ref` = reference plan; for Q3 only the reference shape or the replay) |
| `--source-run` | Q3 (semantic-first order) and Q8: run id of a full Q1 run of the same set, whose decisions are replayed with no model call |
| `--write-run` | write `runs/games/<set>/<query>/<run_id>.json` (needs `--llm gateway`, except for replays; no `--m`) |
| `--ship` | mark the run as the one that represents the group for this query and set (at most one per query and set) |
| `--yes` | skip the confirmation on big runs |
| `--tau`, `--instr` | another τ / instructions than the frozen ones (only those registered by `tau_experiments/variants.py`; experiments only) |
| `--inputs` | file with one game code per line: run only on these games (tests and experiments; not with `--write-run`) |
| `--k`, `--block-text`, `--name-match`, `--workers` | Q7: series kept per game, text embedded for blocking, the name rule, parallel processes; see `q7_blocking/README.md` |
| `--plan o1...` | the O1 cascade (filter queries): `--model` is the oracle, `--proxy-model` the cheap model, `--theta-low` / `--theta-high` the thresholds from `o1_cascade/calibrate.py`; see `o1_cascade/README.md` |

Examples:

```bash
python run.py Q1 --llm fake
python run.py Q1 --llm gateway --n 20
python run.py Q6 --llm gateway --n 6 --m 10
python run.py Q1 --llm gateway --plan ref --write-run --run-id g06-dev-q1-ref
python run.py Q3 --llm gateway --write-run --run-id g06-dev-q3-structural-first --ship
python run.py Q3 --source-run g06-dev-q1-ref --write-run --run-id g06-dev-q3-semantic-first
python run.py Q8 --source-run g06-dev-q1-ref --write-run --run-id g06-dev-q8-ref
```

The evaluation against `gt/` is printed automatically when the file exists. Add `| tail -30` to see only the summary.

## How it works

```
run.py
 ├─ loads the graph (graph.nt) into Oxigraph
 ├─ runs the query once with an "always true" backend (free): the candidates
 └─ runs the query for real: Oxigraph calls our sem_* function per row
        ex:tau of the row (built at load time) -> instructions + "Criterion: ℓ" + τ + JSON schema
        -> POST /v1/responses on the gateway (cache, validation, retries, log)
    then evaluates, and with --write-run builds the run file:
        answer (SPARQL JSON) + calls read from the gateway log + price list -> semops_check.write_run_file
```

Notes:
- `parse_ok: false` from the gateway means the model failed the schema; it is counted as a broken answer, not as a "no".
- Cache hits and tokens are only in the gateway log. The cache is the gateway's (namespace `llme-v1-tau<τ>`, see `config.py` and `run.py`); `run_id` is not part of the cache key.
- The run id should be unique per execution (the default adds a timestamp): the log is read by run id.
- Each query reads its fixed criterion from the `.rq` file; the instructions around it, τ and the model are ours.

## Known limitations

- **No fixed seed.** The slides ask for temperature 0 and a fixed seed. The course gateway has no seed parameter, so every request runs at temperature 0 without one. The variance of repeated runs has not been measured yet.
- **Response cache.** The cache that answers re-runs lives in the gateway (SQLite). Since 19 December the group shares it through the gateway's B2 synchronization (`cache pull` / `cache push`, see the gateway's `docs/CACHE_B2.md`), so a member with the group's credentials re-runs every committed run from the cache. It is not in the repository yet: without it, re-running a model query sends new requests. The submission checklist asks for the cache to be shipped with the final submission.
- **Run node.** The slides pass a run node (model, instructions, cache namespace) as the third argument of every `sem:` function. We pass these values from Python, and the run files record the model and the instructions. The materialization writes the run node into the graph as a `prov:Activity` (`provenance/`), but the semantic functions do not read it at call time.
