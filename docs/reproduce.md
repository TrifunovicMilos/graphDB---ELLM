# Reproduce the LLME runs

Run the project commands from the repository root. The official course `games` package and evaluation checker are distributed through Moodle. The [course LLM gateway](https://github.com/GDB-2026-2027/llm-gateway) is a separate checkout.

## 1. Verify the checked-in evidence offline

Prerequisites are Python, PyOxigraph, the course data and the checker. `requirements.txt` pins pyoxigraph 0.5.13, the version every committed run file was recorded with (the course ran the data and the answer keys with 0.5.11). The run files carry the group id `g06`, assigned by the course; `tools/set_group_id.py` relabels them without any model call if it ever changes.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

export SEMOPS_CHECKER_PATH=/absolute/path/to/semops_check.py
export GAMES_DATA="$PWD/data/games"

python run.py Q1 --set dev --llm fake --n 10
python "$SEMOPS_CHECKER_PATH" runs/games/dev/Q1/g06-dev-q1-ref.json \
  --data "games=$GAMES_DATA" --results /tmp/llme-dev-reference.csv
```

Place `dev/` and `eval/` under `data/games/`. For an alternate data location, set `GAMES_DATA` to its absolute path and add `--data-root "$GAMES_DATA"` to runner commands. The calibration script itself expects `data/games/`. The fake run verifies SPARQL and the operator wiring. The checker reads the existing run file and answer key without issuing model requests. The expected reference row has 1,000 calls and F1 0.859.

To reproduce the Q1 development frontier using the committed scores and reference, run the following with `data/games/` populated. It regenerates the calibration Markdown and CSV, and writes the plot if Matplotlib is installed. Use a disposable checkout if you want to keep the committed copies as-is.

```bash
python o1_cascade/calibrate.py --reference g06-dev-q1-ref \
  --targets 0.86 0.87 0.88 0.89 0.90 0.91 0.92 0.93 0.94 0.95 0.96 0.97 0.98 0.99 \
  --curve-rows 60
```

With matching score and reference files, this step needs neither the gateway nor credentials. `--rescore` uses the proxy through the gateway. The operating-point commands it prints include `--llm gateway` and can be run as they are; section 3 shows the same command.

## 2. Configure the gateway for live runs

Follow the gateway’s [setup instructions](https://github.com/GDB-2026-2027/llm-gateway#configuration-and-startup). Enable Ollama with `qwen2.5:3b` for the proxy. Its `local/qwen2.5:3b` gateway route must expose top-5 token log-probabilities for O1. Check that `gemini-3.5-flash-lite` is configured in the gateway’s local `models.toml`. If it is absent from the template, add this route and use the Google Cloud project and location approved for your team.

```toml
[models."gemini-3.5-flash-lite"]
backend = "google_genai"
task = "responses"
upstream_model = "gemini-3.5-flash-lite"
json_schema_mode = "native"
```

Set `[google].project_id` in `gateway.toml`, enable Vertex AI on that project and authenticate with Application Default Credentials. The generic gateway health check confirms the local server is up. A one-game probe verifies the specific model route and permission to call it. Use the approved project and confirm billing before the probe. Keep credentials and local configuration out of Git. The response cache is different: the course checklist asks to ship it with the final submission, so that a clean clone reproduces every number without an API key; how to export it from the gateway is an open point (README). See the [gateway configuration reference](https://github.com/GDB-2026-2027/llm-gateway/blob/main/docs/CONFIGURATION.md).

```bash
export SEMOPS_GATEWAY_LOG=/absolute/path/to/gateway/data/calls.jsonl
export SEMOPS_GROUP_ID=g06

curl -fsS http://127.0.0.1:8000/health
python run.py Q1 --set dev --llm gateway --model gemini-3.5-flash-lite --n 1
```

The project’s [price list](../prices.json) records the rates used in the run files. Keep the gateway’s own price-list entry aligned when comparing log estimates. Use the same prompt version, model route IDs and cache namespace when replaying a reference. A reference request can be reused only when the matching entry is available in the gateway cache.

## 3. Record and check a reference and a cascade run

The example uses the 0.96 **Q1** operating point. The reference requests one oracle decision per input, so check the actual gateway cache and budget before proceeding. Omit `--n` for the full set.

```bash
REF_RUN="${SEMOPS_GROUP_ID}-dev-q1-ref"

python run.py Q1 --set dev --llm gateway --model gemini-3.5-flash-lite \
  --plan ref --run-id "$REF_RUN" --write-run

python run.py Q1 --set dev --llm gateway --model gemini-3.5-flash-lite \
  --plan o1-96 --proxy-model local/qwen2.5:3b \
  --theta-low -18.720532 --theta-high 10.692574 --target 0.96 \
  --reference-run "$REF_RUN" --run-id "${SEMOPS_GROUP_ID}-dev-q1-o1-96" --write-run

python "$SEMOPS_CHECKER_PATH" . --data "games=$GAMES_DATA" --results results.csv
```

Use the same split’s reference run ID for each comparison. For eval, first record the eval reference and apply the thresholds chosen on dev. Keep the thresholds specific to the query and prompt version that produced them. The checked-in frontier shows Q1 development calibration only. See the [cascade experiments](../o1_cascade/README.md) for the other candidate thresholds.

Q3 has two official runs per split, both with plan `ref`, as in the course's example run files: the structure-first reference, run live, and the semantic-first order replayed from the same split's full Q1 run, with no model call. The checker compares their answers. Ship one of them (`--ship`), or the leaderboard cannot choose.

```bash
python run.py Q3 --set dev --llm gateway --model gemini-3.5-flash-lite \
  --run-id "${SEMOPS_GROUP_ID}-dev-q3-structural-first" --write-run --ship
python run.py Q3 --set dev --source-run "$REF_RUN" \
  --run-id "${SEMOPS_GROUP_ID}-dev-q3-semantic-first" --write-run
python run.py Q8 --set dev --source-run "$REF_RUN" \
  --run-id "${SEMOPS_GROUP_ID}-dev-q8-from-q1" --write-run
```

Replays copy the models and the prompt version of the Q1 run they reuse, and refuse a sampled Q1 run. For Q6, use `--n` and `--m` for debugging only, and account for 5,000 pairs in the full nested-loop plan.

## Checker of 22 December

The commands below were written for the earlier checker. The new one needs the price list as an absolute path and writes JSON, so replace `--results results.csv` with:

```bash
python "$SEMOPS_CHECKER_PATH" . --prices "$PWD/prices.json" --data "games=$GAMES_DATA" --results "$PWD/results.json"
```

`prices.json` is the official list plus `local/qwen2.5:3b` and `local/bge-small-en-v1.5` (copies of `qwen2.5-3b-instruct` and `baai/bge-small-en-v1.5`, same prices). `o1_cascade/frontier_eval.py` still reads `results.csv`.

## 4. Evaluation set (M3)

The runs of 17–18 December, in the order they must run: the Q3 structure-first run is a cache hit of the Q1 run, the semantic-first order and Q8 replay it, and the O1 oracle requests are cache hits of it too. Each plan runs once on eval.

Prerequisites: the gateway running, the environment of section 2, and `SEMOPS_GROUP_ID` set to `g06` or unset. A leftover value ends up in the run files' `group_id` (the checker then warns that the files carry two group ids). For O1, Ollama running with `qwen2.5:3b`.

```bash
python run.py Q1 --set eval --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-eval-q1-ref --write-run --yes
python run.py Q3 --set eval --llm gateway --model gemini-3.5-flash-lite --run-id g06-eval-q3-structural-first --write-run --ship --yes
python run.py Q3 --set eval --source-run g06-eval-q1-ref --run-id g06-eval-q3-semantic-first --write-run
python run.py Q8 --set eval --source-run g06-eval-q1-ref --run-id g06-eval-q8-from-q1 --write-run
python run.py Q2 --set eval --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-eval-q2-ref --write-run --yes
python run.py Q4 --set eval --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-eval-q4-ref --write-run --yes
python run.py Q5 --set eval --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-eval-q5-ref --write-run --yes
python run.py Q6 --set eval --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-eval-q6-ref --write-run --yes
```

Q2, Q4, Q5 and Q6 do not depend on Q1 and can run in parallel terminals. On 17 December they took 3.2 h (Q1, Q2), 47 min (Q4), 1.7 h (Q5) and 3.7 h (Q6), and cost 2.19 USD in new requests.

The O1 operating points, with the thresholds learned on dev (`o1_cascade/README.md`). Run 0.96 first: the proxy scores the 4,000 games there (45 minutes), and the other two points reuse its cached answers.

```bash
python run.py Q1 --set eval --llm gateway --plan o1-96 --model gemini-3.5-flash-lite --proxy-model local/qwen2.5:3b --theta-low -18.720532 --theta-high 10.692574 --target 0.96 --reference-run g06-eval-q1-ref --run-id g06-eval-q1-o1-96 --write-run --ship --yes
python run.py Q1 --set eval --llm gateway --plan o1-90 --model gemini-3.5-flash-lite --proxy-model local/qwen2.5:3b --theta-low -12.370856 --theta-high 3.002084 --target 0.90 --reference-run g06-eval-q1-ref --run-id g06-eval-q1-o1-90 --write-run --yes
python run.py Q1 --set eval --llm gateway --plan o1-99 --model gemini-3.5-flash-lite --proxy-model local/qwen2.5:3b --theta-low -21.045546 --theta-high 14.318511 --target 0.99 --reference-run g06-eval-q1-ref --run-id g06-eval-q1-o1-99 --write-run --yes
```

Then the checker, which rewrites `results.csv`, and the frontier of both sets:

```bash
python "$SEMOPS_CHECKER_PATH" . --data "games=$GAMES_DATA" --results results.csv
python o1_cascade/frontier_eval.py
```

Q1 has four eval runs and Q3 two, so each has exactly one marked shipped (`--ship`): O1 0.96 for Q1, structure-first for Q3. The leaderboard reads the shipped run.

## 5. Our own queries

`own_queries/run_own.py` runs a course specification of `own_queries/submission/` with its reference plan and the frozen prompt v1. Same prerequisites as section 4 (gateway, environment, `SEMOPS_GROUP_ID` set to `g06` or unset). Run Q1 before Q3 (the Q3 calls are cache hits of Q1: same criterion) and before Q8 (a replay of Q1, no model call).

```bash
python own_queries/run_own.py own_queries/submission/g06-Q1.json --set dev --llm gateway --model gemini-3.5-flash-lite --write-run --yes
python own_queries/run_own.py own_queries/submission/g06-Q3.json --set dev --llm gateway --model gemini-3.5-flash-lite --write-run --yes
python own_queries/run_own.py own_queries/submission/g06-Q8.json --set dev --source-run g06-dev-own-q1-ref --write-run
python own_queries/run_own.py own_queries/submission/g06-Q2.json --set dev --llm gateway --model gemini-3.5-flash-lite --write-run --yes
python own_queries/run_own.py own_queries/submission/g06-Q4.json --set dev --llm gateway --model gemini-3.5-flash-lite --write-run --yes
python own_queries/run_own.py own_queries/submission/g06-Q6.json --set dev --llm gateway --model gemini-3.5-flash-lite --write-run --yes
```

The same commands with `--set eval` (and `--source-run g06-eval-own-q1-ref` for Q8) give the eval runs. Default run ids: `g06-<set>-own-q<n>-ref`. Without `--write-run`, `--llm fake` and `--n` / `--m` give free or small tests. The script refuses a run id that already has a run file or calls in the gateway log, so that a run file never mixes two executions.

On 18–19 December, in four parallel terminals, the runs took 19 minutes (Q1, Q2), 11 minutes (Q4) and 1.6 hours (Q6) on dev, and 1.3 hours (Q1, Q2), 41 minutes (Q4) and 1.6 hours (Q6) on eval; Q3 and Q8 took seconds. They cost 2.84 USD in new requests (1.04 on dev, 1.80 on eval).

## 6. The large join Q7

Same prerequisites as section 4. The probe chooses the text and k on dev with no LLM call (embeddings only, price 0); then three runs per set. Run k = 10 first: the k = 2 and k = 1 pairs are a subset of its pairs, so those runs are cache hits.

```bash
python q7_blocking/probe.py
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk10 --k 10 --workers 4 --run-id g06-dev-q7-topk10 --write-run --yes
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk2 --k 2 --workers 4 --run-id g06-dev-q7-topk2 --write-run --yes
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk1 --k 1 --workers 4 --run-id g06-dev-q7-topk1 --write-run --yes
python run.py Q7 --set eval --llm gateway --model gemini-3.5-flash-lite --plan topk10 --k 10 --workers 4 --run-id g06-eval-q7-topk10 --write-run --yes
python run.py Q7 --set eval --llm gateway --model gemini-3.5-flash-lite --plan topk2 --k 2 --workers 4 --run-id g06-eval-q7-topk2 --write-run --ship --yes
python run.py Q7 --set eval --llm gateway --model gemini-3.5-flash-lite --plan topk1 --k 1 --workers 4 --run-id g06-eval-q7-topk1 --write-run --yes
```

On 19 December the k = 10 runs took 10 minutes (dev) and 22.5 minutes (eval) and cost 1.01 USD; the others took seconds and cost nothing new. Results and the choice of k: `q7_blocking/README.md`.

## 7. Materialization and provenance

No model call: the Q5 and Q6 eval runs are read from their run files, and the raw model answers from the gateway cache (read-only; `SEMOPS_GATEWAY_CACHE` if the gateway is not in `~/llm-gateway`).

```bash
python provenance/materialize.py --set eval
python provenance/run_queries.py --set eval
```

`derived/eval.trig` is rebuilt byte for byte. Design and results: `provenance/README.md`.

