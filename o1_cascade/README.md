# O1: the model cascade

A cheap **proxy** answers every input; when it is unsure, the strong **oracle** decides. This is optimization O1 of the course, applied to the filter queries (Q1, Q2, Q3).

| Role | Model | Cost |
|---|---|---|
| Proxy | `local/qwen2.5:3b` (Ollama, through the gateway) | free |
| Oracle | `gemini-3.5-flash-lite` (Vertex AI, through the gateway) | about $0.00008 per call |

The oracle was chosen on 50 dev games (25 platformers): F1 0.96 for Flash-Lite against 0.76 for the 3B model, with no thinking tokens (5 output tokens per answer). Gemini 3.5 Flash would cost about 25 times more per call because of its default thinking.

## Decision: report 0.90 / 0.96 / 0.99, ship 0.96

Decided on 9 December, from the calibration on dev (24 Nov; all 14 targets from 0.86 to 0.99 are in `calibration_dev_q1.md`).

- **Reported:** 0.90, 0.96 and 0.99. The course asks for at least three operating points.
- **Chosen and shipped:** 0.96; on eval, `g06-eval-q1-o1-96` is the run marked shipped. It is the knee of the curve: up to it each +0.01 of f1_ref costs 8–22 oracle calls, beyond it 100–250.
- 0.95 would save 21 oracle calls, a difference within the confidence interval. We keep 0.96 for its precision against the reference (0.995 against 0.980) and its F1 against the answer key (0.849 against 0.840).

The three runs on dev (8 Dec), as the course checker reads them:

| Point | Plan / run id | Thresholds (θ_low / θ_high) | Oracle calls | f1_ref (P / R) | F1 vs answer key | Cost |
|---|---|---|---|---|---|---|
| 0.90 | `o1-90` / `g06-dev-q1-o1-90` | −12.370856 / 3.002084 | 57 (5.7%) | 0.900 (0.957 / 0.849) | 0.820 | $0.0046 |
| **0.96 (chosen)** | `o1-96` / `g06-dev-q1-o1-96` | −18.720532 / 10.692574 | 168 (16.8%) | 0.961 (0.995 / 0.929) | 0.849 | $0.0141 |
| 0.99 | `o1-99` / `g06-dev-q1-o1-99` | −21.045546 / 14.318511 | 629 (62.9%) | 0.990 (1.000 / 0.981) | 0.858 | $0.0521 |
| reference | `ref` / `g06-dev-q1-ref` | – | 1,000 (100%) | 1 | 0.859 | $0.0818 |

- **Calibration reproduced.** The three runs reproduce the calibration exactly: the same oracle calls and the same f1_ref. The checker reports 0 errors.
- **Cost.**
  - Every proxy and oracle request was a cache hit of the calibration and of the reference run, so the runs cost nothing.
  - The cost column is the checker's accounting of the calls at list price: a saving of 94%, 83% and 36% against the reference.
  - The wall times in the checker output measure only cache hits.
- **Thresholds fixed.** The same values ran once on eval (next section).
- **Versions.** The run files carry the group id `g06` and were recorded with Oxigraph 0.5.13 (see the main README).

## Eval, run once (18 December)

The thresholds learned on dev, unchanged, on the 4,000 eval games, after the eval reference of Q1 (`g06-eval-q1-ref`, 17 December). Each point ran once, as the course asks.

| Point | Run id | Oracle calls | f1_ref (P / R) | F1 vs answer key (P / R) | Cost (vs reference) |
|---|---|---|---|---|---|
| 0.90 | `g06-eval-q1-o1-90` | 246 (6.2%) | 0.902 (0.955 / 0.854) | 0.793 (0.824 / 0.765) | $0.0210 (−94%) |
| **0.96 (shipped)** | `g06-eval-q1-o1-96` | 797 (19.9%) | 0.968 (0.996 / 0.941) | 0.824 (0.832 / 0.817) | $0.0691 (−79%) |
| 0.99 | `g06-eval-q1-o1-99` | 2,660 (66.5%) | 0.994 (1.000 / 0.987) | 0.829 (0.819 / 0.840) | $0.2263 (−32%) |
| reference | `g06-eval-q1-ref` | 4,000 (100%) | 1 | 0.832 (0.816 / 0.848) | $0.3342 |

- **The calibration holds on eval.** Every point reached its target agreement (0.902, 0.968 and 0.994 for 0.90, 0.96 and 0.99), with a slightly larger share of games sent to the oracle than on dev (6.2%, 19.9% and 66.5% against 5.7%, 16.8% and 62.9%).
- **What the shipped point gives up.** 0.96 loses 0.008 F1 against the answer key (0.824 against 0.832) for 79% less oracle cost. Going on to 0.99 more than triples the oracle share for +0.005 F1.
- **Cost.**
  - No new request was paid. The proxy scored the 4,000 games once, in the 0.96 run (45 minutes on the Mac), and the other two points reused its cached answers. Every oracle request was a cache hit of the eval reference.
  - The cost column is the checker's list-price accounting of the oracle calls. The proxy is free in our price list (`prices.json`), while the course will charge a price for local models on the leaderboard, so the real saving is smaller. To be updated when the official price list is out.
- **Files.** `frontier_eval_q1.csv` (both sets, every point) and `frontier_dev_eval_q1.png`, written by `python o1_cascade/frontier_eval.py` from `results.csv` (run the checker first).
- **How they were made.** The commands, with their prerequisites (the eval reference of Q1 first, Ollama with `qwen2.5:3b`, the gateway), are in [`docs/reproduce.md`](../docs/reproduce.md), section 4. The 0.96 run is the only one marked shipped.

## Results on dev (Q1, 24 Nov)

**The reference.** Gemini 3.5 Flash-Lite on all 1,000 dev games (`runs/games/dev/Q1/g06-dev-q1-ref.json`):
- precision 0.835, recall 0.885, **F1 0.859** against the answer key (direct key: 0.815);
- 1,000 calls, 231,029 input and 5,000 output tokens, **$0.082**, 39 minutes;
- 0 parse failures.

The 3B model alone on the same games: F1 0.765 (precision 0.83, recall 0.71). The oracle's lead comes almost entirely from recall: it knows platformers whose text never says so.

**The curve** (`frontier_dev_q1.png`, every point in `frontier_dev_q1.csv`). F1 against the reference rises steeply at first, then flattens:

| Step | Extra oracle calls per +0.01 f1_ref |
|---|---|
| up to 0.96 (16.8% of the games) | 8–22 |
| 0.96 → 0.97 → 0.98 → 0.99 | 110, 100, 251 |

**Why the knee.** It depends on how often the oracle overrules the proxy's "no" at each confidence level:

| Proxy "no" score | Games | Oracle says "yes" |
|---|---|---|
| −5 to 0 (unsure) | 17 | 53% |
| −10 to −5 | 20 | 45% |
| −15 to −10 | 31 | 19% |
| −20 to −15 | 146 | 12% |
| below −20 (extremely sure) | 615 | 2% |

- The cascade first sends the unsure games, where the oracle overrules about half: big gains for few calls.
- The last 13 disagreements hide among 615 extremely sure "no" answers. Catching them means asking about nearly all of those games: the flat, expensive tail.
- The proxy's "yes" is rarely wrong (13 of 171), so θ_high stays low while θ_low is far below zero.

The steps in the curve come from how densely the games sit in each band, not from ties: 902 of the 1,000 scores are distinct.

## How it decides (`semops/cascade.py`)

The proxy's **score** is the log-odds that the answer is true, read from its top-5 token log-probabilities: `score = ln P(true) − ln P(false)`. When one side is not in the top 5, its probability is bounded by the smallest listed one, so the score is then a bound. On dev, 482 of 1,000 scores are exact.

| Proxy score | Answer |
|---|---|
| ≤ θ_low | no (the proxy decides) |
| ≥ θ_high | yes (the proxy decides) |
| in between, or no score | the oracle decides, with **exactly the reference request**, so on a set with a reference run it is a cache hit |

## Workflow

1. **Reference run:** the oracle on every input (plan `ref`). These are the labels and fill the cache.
   ```bash
   python run.py Q1 --llm gateway --model gemini-3.5-flash-lite --plan ref --run-id g06-dev-q1-ref --write-run --yes
   ```
2. **Calibration on dev:** the script reads the committed proxy scores and oracle reference file, computes the cost/agreement curve, and picks the cheapest thresholds for each target. This path runs offline.
   The committed files were made with 14 targets and a fine curve:
   ```bash
   python o1_cascade/calibrate.py --reference g06-dev-q1-ref --targets 0.86 0.87 0.88 0.89 0.90 0.91 0.92 0.93 0.94 0.95 0.96 0.97 0.98 0.99 --curve-rows 60
   ```
   Options:
   - `--targets`: the f1_ref values to find thresholds for (default 0.90 0.95 0.99)
   - `--curve-rows`: about how many curve points to list in the report (default 25)
   - `--rescore`: recompute the proxy scores through the gateway instead of reusing `scores_dev_q1.csv`

   It writes (re-running replaces these files):
   - `calibration_dev_q1.md`: the operating points, the curve, and the ready commands for step 3
   - `frontier_dev_q1.csv`: every best point
   - `frontier_dev_q1.png`: the plot (needs `pip install matplotlib`)
   - `scores_dev_q1.csv`: the proxy score of every game
3. **Operating points:** one official run file per point.
   ```bash
   python run.py Q1 --set dev --llm gateway --plan o1-<target> --model gemini-3.5-flash-lite --proxy-model local/qwen2.5:3b \
       --theta-low <θ_low> --theta-high <θ_high> --target <target> --reference-run g06-dev-q1-ref \
       --run-id g06-dev-q1-o1-<target> --write-run --yes
   ```
   The run file records `model_proxy`, the thresholds, the score method and the target in `plan_params`, and `reference_run_id`. The checker then reports `oracle_fraction` and the agreement with the reference (`precision_ref`, `recall_ref`, `f1_ref`).
4. **Evaluation set, once** (done on 18 December, see "Eval, run once"):
   - the reference run on eval (mandatory anyway),
   - then the same three operating points **with the thresholds learned on dev**, without recalibrating.

**Agreement** is measured as the course checker does for a filter: F1 of the cascade's answer set against the reference's answer set (`f1_ref`). The share of identical decisions, with a 95% interval, is reported too.

## Checked before use

On dev, with the real cached answers of both models:
- `run.py --plan o1-…` made exactly the decisions the calibration predicted at all three targets: the same number of oracle calls (57, 168, 629) and the same `f1_ref`.
- The course checker accepts the O1 run files; for the 0.96 point it reports `oracle_fraction` 0.168 and `f1_ref` 0.961.
