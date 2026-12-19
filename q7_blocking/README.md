# Q7, the large join: top-k blocking with embeddings

Q7 is the optional large join of the query set: `sem_join` of the Q7 games with the Q7 series, criterion "the game is part of the series" (as Q6), answer key = the `wdt:P179` statements between the two sets. The sets are 200 × 300 on dev (60,000 pairs, 200 true) and 400 × 500 on eval (200,000 pairs, 410 true; 10 eval games are in two series). One call per pair, as in Q6, would cost about 10 USD and 25 hours on dev alone, so the plan of the query set is blocking first: keep the k most similar series of each game, then ask the model only about those pairs.

## The plan

```
q7_left games, q7_right series
  └─ blocking (semops/blocking.py): embeddings of τ through the gateway (local/bge-small-en-v1.5, price 0,
     logged and cached), exact cosine over all pairs, the k nearest series of each game
       └─ query/q7.rq: the kept pairs in a VALUES block, FILTER ex:sem_join(?ltau, ?rtau, "the game is part of the series")
            └─ gemini-3.5-flash-lite with the frozen join instructions J5 (as Q6), one call per kept pair
```

- τ is the frozen variant A (label + lead), the same text the model sees.
- The run file lists the kept pairs in `candidates`; the checker computes the blocking recall from them, and the embedding requests appear in `calls` with the model calls.
- `--workers 4` splits the kept pairs over 4 processes (`semops/join_worker.py`), each with its own copy of the graph and the same run id and cache namespace. Threads do not help: Oxigraph keeps the Python interpreter lock while a query runs (measured: 4 threads with a function that sleeps 0.2 s per row took 8.1 s, the time of all 32 rows one after the other). The gateway allows 5 concurrent requests.

## Choosing the text and k on dev (calibrated blocking)

`probe.py` embeds the dev entities (no LLM call) and measures the blocking recall, the share of true pairs kept, for k = 1…30 and six variants: τ, label only, τ with bge's query prefix on the game side, each alone and with a name rule (also keep every series whose name appears in the game's name). Numbers in [`probe_dev.csv`](probe_dev.csv), curves in [`probe_dev.png`](probe_dev.png).

| Variant (dev) | k = 1 | k = 2 | k = 5 | k = 10 | k = 30 |
|---|---|---|---|---|---|
| τ (also with the query prefix and/or the name rule: same curve) | 0.995 | **1.000** | 1.000 | 1.000 | 1.000 |
| label only | 0.885 | 0.900 | 0.905 | 0.925 | 0.940 |
| label only + name rule | 0.895 | 0.905 | 0.910 | 0.925 | 0.940 |

The name rule alone keeps 170 pairs with recall 0.840 (the query set notes that 169 of the 200 dev games contain the name of their series), but it adds nothing to the τ embeddings, and neither does the prefix.

The rule, applied by `probe.py`, uses dev only:
1. **Text:** the variant with the highest recall at k = 10; ties go to fewer candidates, then to the simpler variant. → τ.
2. **k:** the smallest k within 0.005 of that recall at k = 10 (→ 1), **and at least the largest number of series one dev game has** (→ 2). Top-k keeps at most k series per game, so k = 1 drops by construction the second series of every game that has two. The dev key of Q7 has one series per game and cannot show it; the hidden Wikidata statements of dev can: the keys of Q6 and Q7 are `P179` statements (all 250 dev key pairs are among them), and 11 of the 546 dev games with a series have two. → **k = 2**.

The second condition was added after the first output of the probe, which had picked k = 1, and before any Q7 run on eval. The k = 1 runs below are kept as a comparison point.

## Results

| Run | Set | Kept pairs | Blocking recall | Precision | Recall | F1 | Cost (USD) |
|---|---|---|---|---|---|---|---|
| `g06-dev-q7-topk10` | dev | 2,000 | 1.000 | 0.995 | 0.950 | 0.972 | 0.324 |
| `g06-dev-q7-topk2` | dev | 400 | 1.000 | 0.995 | 0.950 | 0.972 | 0.064 |
| `g06-dev-q7-topk1` | dev | 200 | 0.995 | 1.000 | 0.945 | 0.972 | 0.032 |
| `g06-eval-q7-topk10` | eval | 4,000 | 0.988 | 0.925 | 0.929 | 0.927 | 0.691 |
| **`g06-eval-q7-topk2`** (shipped) | eval | 800 | 0.976 | 0.949 | 0.917 | **0.933** | 0.137 |
| `g06-eval-q7-topk1` | eval | 400 | 0.934 | 0.994 | 0.878 | 0.933 | 0.068 |

Cost is the checker's `cost`: every distinct request priced as if the cache were empty, so the rows compare. Only the two k = 10 runs paid (1.01 USD); the k = 2 and k = 1 pairs are a subset of the k = 10 pairs, so their calls were cache hits. Wall-clock: 10 minutes on dev and 22.5 minutes on eval for the k = 10 runs with 4 workers (Q6, 5,000 calls one at a time, took 3.7 hours on eval); the 1–3 seconds of the k = 2 and k = 1 runs are cache time and do not compare.

- **k = 2 against k = 10 on eval:** F1 0.933 against 0.927 with 80% fewer calls. Dev cannot separate the three plans (F1 0.972 for all).
- **Precision rises as k falls.** At k = 10, 30 of the 31 wrong pairs are a second series on a game whose true series was accepted too: a franchise around the true series or a sister series ("Wario Land: Shake It!" also in *Wario*, "Mario & Luigi: Paper Jam" in *Mario*, "Heroes of Might and Magic III" in *Might and Magic*). Many are true outside Wikidata's direct `P179` statements. With k = 2 there are 20 such pairs, with k = 1 two.
- **Recall falls as k falls.** Blocking loses 5, 10 and 27 of the 410 true pairs at k = 10, 2 and 1; at k = 1, 11 of the 27 belong to the 10 games with two series. The model rejects 23–24 kept true pairs at every k.
- **Dev overestimates blocking.** At k = 1 and 2 the blocking recall is 0.995 and 1.000 on dev, 0.934 and 0.976 on eval, which has 500 series instead of 300 and more series with similar names. At k = 10 it is 1.000 and 0.988; the query set reports that top-10 blocking kept all 200 dev pairs with its τ (label, screened description and lead), as ours does.

## Hand check of 30 output pairs

30 pairs drawn with seed 6 from the 396 pairs of the shipped eval answer (`g06-eval-q7-topk2`), checked against the two leads and what is known of the games: [`handcheck_eval_topk2.csv`](handcheck_eval_topk2.csv).

- 28 correct, 2 wrong: precision 0.933 on the sample (Wilson 95% interval 0.79–0.98), against 0.949 on the full answer by the key.
- The hand verdict agrees with the key on all 30 pairs.
- The two errors: *Football Manager 2016* joined with the 1982 *Football Manager* series of Addictive Games, a different series with the same name as its own (the two leads name different developers); *Sonic Rush Adventure* joined with *Educational games in the Sonic series*, a list around its franchise.

## How to run

```bash
python q7_blocking/probe.py
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk10 --k 10 --workers 4 --run-id g06-dev-q7-topk10 --write-run --yes
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk2 --k 2 --workers 4 --run-id g06-dev-q7-topk2 --write-run --yes
python run.py Q7 --set dev --llm gateway --model gemini-3.5-flash-lite --plan topk1 --k 1 --workers 4 --run-id g06-dev-q7-topk1 --write-run --yes
```

The same with `--set eval` and `eval` in the run ids; `--ship` on `g06-eval-q7-topk2`. Run k = 10 first: the other two are then cache hits. `run.py Q7` refuses a run id that already has a run file or calls in the gateway log, so after a run that stopped half-way, rerun under a new id (its finished calls come back from the cache). Free test without the gateway: `python run.py Q7 --llm fake --n 5 --k 3 --workers 2`.

## Limitations

- One embedding model (bge-small) and three texts; no approximate index (exact cosine over 200,000 pairs takes about a second).
- k comes from a dev set whose key has one series per game; the second condition rests on the hidden dev statements, not on the dev key.
- Series with the same name, and lists or franchises around a series, account for most of the remaining wrong pairs; the J5 instructions do not tell the model to prefer the most specific series.
