# Semantic operators on graphs: *games* domain (Oxigraph)

Team project for the course *Graph Databases* 2026/2027. Group: **LLME**.
Domain: video games with series. Engine: **Oxigraph** (`pyoxigraph`). Every model call goes through the course **LLM gateway**.

[M1 design note](docs/m1-design-note.md) · [M2 note](docs/m2-note.md) · [Reproduction guide](docs/reproduce.md) · [O1 calibration](o1_cascade/README.md) · [Own queries, as submitted](own_queries/submission/)

## Overview

SPARQL queries run on a video-game graph and, inside the query, a language model decides on each row. Four operators:

| Operator | What it does | Queries |
|---|---|---|
| `sem_filter` | yes/no on a row | Q1, Q2, Q3 |
| `sem_classify` | one label out of 8 | Q4 |
| `sem_map` | extracts free text, matched to an entity | Q5 |
| `sem_join` | yes/no on a (game, series) pair | Q6 (Q7 optional) |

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
| Q7 large join (optional) | missing (blocking with embeddings) |
| Q8 count per decade | done, replays a Q1 run |
| Run files (`semops-run/1`) | written by `run.py --write-run`; `--ship` marks the run the leaderboard uses |
| Evaluation-order study (M2) | done: Q1 in 5 shapes, Q3 in 4, with the stub and through the gateway (counts from the log): [`order_study/`](order_study/README.md), [`docs/report/order-study.md`](docs/report/order-study.md) |
| Own queries (M2) | done: the six course specifications in [`own_queries/submission/`](own_queries/submission/), validated with the course's Query Pool Generator, with keys, positive rates and leakage checks: [`own_queries/summary.md`](own_queries/summary.md) |
| O1 cascade | calibrated on Q1 dev; three operating points run on dev, 0.96 chosen: [`o1_cascade/`](o1_cascade/README.md) |

## M2 (10 December): status and handover

The course's M2 is the **reference system**: reference plans, the evaluation-order study, the common queries on the development set, and our six queries. The slides give no document format; the evidence is this repository. The summary for the TA is [`docs/m2-note.md`](docs/m2-note.md).

**Done.** Checker on the whole repository: 11 run files, 0 errors. The 7 warnings only say that eval runs are missing, which is M3 work.
- **Reference plans:** one call per distinct binding, verified in the gateway log.
- **Dev reference runs of every common query:** Q1–Q6 and Q8, Q3 in both orders, with `results.csv`.
- **Evaluation-order study:** run with the stub and through the gateway.
- **Six own queries:** the course specifications in `own_queries/submission/` (for the own queries, the course manual asks for these files only), with keys, positive rates and leakage checks.
- **Analyses:** the Q1 error analysis ([`analysis/q1-errors.md`](analysis/q1-errors.md)) and the Q5 resolver v2 ([`analysis/q5-matching.md`](analysis/q5-matching.md)).
- **O1:** three operating points on dev.

**What is left needs no model, no API key and no gateway cache.** Anyone with git, Python and the course checker can do it.
1. **Group id: done.** The course assigned `g06` on 10 December, and `tools/set_group_id.py --to g06 --check` relabelled the run files, their ids and references, the own-query key folders, the experiment logs and result tables and the default in `semops/config.py`, then rewrote `results.csv`. Every metric stayed identical. Should the id ever change again:
   ```bash
   export SEMOPS_CHECKER_PATH=/absolute/path/to/semops_check.py
   python tools/set_group_id.py --to gNN --dry-run
   python tools/set_group_id.py --to gNN --check
   ```
2. **Tag the submitted version**, once the group agrees. The `m2` tag of 9 December predates the own-query specifications, so it moves to the final commit of `main`:
   ```bash
   git switch main && git pull
   git tag -f -a m2 -m "M2 submission"
   git push -f origin m2
   ```
   Everyone else then runs `git fetch --tags --force`.
3. **Submit** through the channel the TA or Moodle names: for the own queries, the six files in `own_queries/submission/`; if they want a file for the rest, export `docs/m2-note.md` to PDF.

**Only these tasks need the gateway cache, which is on Laszlo's machine until the B2 group cache is set up.** Without the cache they would cost new model calls.
- Re-running a model query that is already done.
- A new change of the Q5 matching, because the raw answers are in the cache, not in the run files.
- The order study through the gateway.

None of them is needed for M2.

**After M2 (M3, 21 December):**
- the eval references, about 1.7 USD, and O1 on eval with the same thresholds;
- the runs of our six queries;
- the materialization with provenance;
- Q7 (optional);
- the pool;
- the B2 group cache, which the final submission must ship.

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
├── prices.json          our price list (every model used must be listed, even at price 0)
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
│   └── pipelines.py     one function per query type
├── query/               q1 q2 q4 q5 q6 and the q3 plans (.rq)
├── tau_experiments/     how τ and the instructions were chosen: scripts, results.csv, logs, README
├── o1_cascade/          O1 cascade: calibration script, curve and operating points, README
├── order_study/         evaluation-order study (M2): query shapes of Q1 and Q3, script, results
├── own_queries/         our six queries (M2): submission/ (the course specifications we hand in), definitions, key builder, self-test, leakage checks
├── analysis/            Q1 error analysis, Q5 matching (resolver v2)
├── docs/                M1 design note, M2 note, reproduction guide, order-study write-up, work split (internal)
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

## Open points

- **Group id: resolved.** The course assigned `g06` on 10 December; every file carries it (see the M2 section). The gateway log keeps the earlier runs under the placeholder id.
- Confirm the official oracle and the approved cloud budget. The existing Q1 dev reference uses `gemini-3.5-flash-lite`, with its rates recorded in `prices.json`.
- **Prompt template, to ask the TA.** The slides render `Criterion: <ℓ>\nInput: <τ>`; ours is `Criterion: <ℓ>\n\nItem: <τ>` (`semops/prompts.py`). The criterion goes in verbatim, as required. Changing the template would mean prompt v2: a new cache, new reference runs and a new calibration.
- **Seed.** The slides ask for temperature 0 and a fixed seed, but the gateway (docs and code in `~/llm-gateway`) has no seed parameter. Say so in the threats to validity, with the variance of deliberate repeated runs (none yet).
- **Response cache in the submission.** The checklist asks for reproduction from a clean clone "with the cache shipped, and no API key". The cache lives in the gateway (SQLite, optionally shared through B2): decide how to export it with the repository before the final submission.
- **Run node.** The slides pass a run node (model, instructions, cache namespace in the graph) as the third argument of every `sem:` function. We pass them from Python, which is fine for the queries. The materialization (criterion F, M3) still needs a `prov:Activity` per run for the derived edges.
- **Group name: resolved.** The course lists the group as LLME (`g6 - LLME`), as do this README, the cache namespace and the price list; only the GitHub repository name says ELLM.
- P178 (developer) in τ: allowed by the property catalogue but it is the Q5 solution; not used for now.
- Q6: with the J5 instructions the 3B model reaches F1 0.74 on 10 dev games (it was 0.14); the wrong pairs left share a publisher with the game. Next: blocking (O2) or the cascade's oracle.
- How cache hits count in the official costs: the checker records `cache_hit` for each call.
