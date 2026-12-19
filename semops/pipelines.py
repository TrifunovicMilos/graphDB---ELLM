"""One function per query type. Each runs a query end to end and returns an Outcome.

Common flow (filter, classify, extract, join):
  1. load the graph
  2. list the candidates with the free AlwaysTrueBackend (which rows reach the model)
  3. run the real query with the chosen backend (fake or gateway)
  4. evaluate against gt/<query>.csv if it exists
  5. return the answer in SPARQL JSON form + numbers needed for the run file
Replays (Q3 semantic-first, Q8) make no model call: they reuse the decisions of a full Q1 run file.
Called by run.py, which then (optionally) writes the run file.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

from . import blocking, config, engine, fake, metrics, operators, runfiles


class Outcome:
    """Result of one query run, with what run.py needs to write a run file."""
    def __init__(self, answer, n_input, sample, started, finished, labels=None, accepted=None, source=None):
        self.answer, self.n_input, self.sample = answer, n_input, sample
        self.started, self.finished, self.labels = started, finished, labels
        self.accepted = accepted          # set of accepted game codes (filters), for Q8
        self.source = source              # replays: the "run" object of the reused Q1 run file


def _gt(opts, name):
    """The solution file: --gt if given, else data/games/<set>/gt/<name>.csv when it exists."""
    if getattr(opts, "gt", None):
        return opts.gt
    path = os.path.join(opts.data_dir, "gt", name + ".csv")
    return path if os.path.isfile(path) else None

def _timed(function):
    start = time.time()
    result = function()
    return result, start, time.time()

def _sample_codes(store, set_name, n):
    """The first n codes of a set, sorted like ORDER BY ?e in the queries."""
    return engine.set_members(store, set_name)[:n] if n else None


def run_filter(opts, store, backend, stats):
    """Q1-Q3: sem_filter on the games of the main set."""
    functions_real = operators.make_functions(backend, stats)
    candidates = engine.run_filter(store, opts.query_file, opts.n, operators.make_functions(
        fake.AlwaysTrueBackend(), operators.Stats(), quiet=True))
    print("candidate games:", len(candidates))
    accepted_map, t0, t1 = _timed(lambda: engine.run_filter(store, opts.query_file, opts.n, functions_real))
    operators.raise_if_failed(stats)
    print("\ngames accepted by the model:", len(accepted_map))
    gt = _gt(opts, opts.query_id.lower())
    if gt:
        metrics.evaluate(gt, candidates, accepted_map)
    if opts.query_id == "Q3":
        # Q3's inputs are the games that pass the structural restriction (259 on dev), not the whole
        # main set: that is what the checker expects, whatever the plan (naive, structure-first or
        # semantic-first). The candidates are exactly those games (one entry per game, no duplicates).
        n_input = len(candidates)
        sample = sorted(candidates) if opts.n else None
    else:
        members = engine.set_members(store, config.INPUT_SET[opts.query_id])
        n_input = opts.n or len(members)
        sample = _sample_codes(store, config.INPUT_SET[opts.query_id], opts.n)
    return Outcome(runfiles.answer_filter(accepted_map), n_input,
                   runfiles.sample_of(sample), t0, t1, accepted=set(accepted_map))


def run_classify(opts, store, backend, stats):
    """Q4: sem_classify, one label of the 8 for each game."""
    candidates = engine.run_values(store, opts.query_file, opts.n, operators.make_functions(
        fake.AlwaysTrueBackend(), operators.Stats(), quiet=True), "genre")
    print("games to classify:", len(candidates))
    answers, t0, t1 = _timed(lambda: engine.run_values(
        store, opts.query_file, opts.n, operators.make_functions(backend, stats), "genre"))
    operators.raise_if_failed(stats)
    gt = _gt(opts, "q4")
    if gt:
        metrics.evaluate_q4(gt, answers, candidates)
    members = engine.set_members(store, "q4_input")
    return Outcome(runfiles.answer_classify(answers), opts.n or len(members),
                   runfiles.sample_of(_sample_codes(store, "q4_input", opts.n)), t0, t1,
                   labels=list(config.LABELS.values()))


def run_extract(opts, store, backend, stats):
    """Q5: sem_map extracts a company name; we match it to an entity (labels.csv + aliases.csv)."""
    candidates = engine.run_values(store, opts.query_file, opts.n, operators.make_functions(
        fake.AlwaysTrueBackend(), operators.Stats(), quiet=True), "value")
    print("games to process:", len(candidates))
    answers, t0, t1 = _timed(lambda: engine.run_values(
        store, opts.query_file, opts.n, operators.make_functions(backend, stats), "value"))
    operators.raise_if_failed(stats)
    index, names = metrics.load_index(opts.data_dir)
    gt = _gt(opts, "q5")
    if gt:
        metrics.evaluate_q5(gt, answers, index, names)
    resolved = {e: metrics.resolve(text, index)[0] for e, text in answers.items()}
    members = engine.set_members(store, "main")
    return Outcome(runfiles.answer_extract(resolved), opts.n or len(members),
                   runfiles.sample_of(_sample_codes(store, "main", opts.n)), t0, t1)


def run_join(opts, store, backend, stats):
    """Q6: sem_join on every (game, series) pair (nested loop: one call per pair)."""
    gt = _gt(opts, "q6")
    true_pairs = metrics.read_pairs(gt) if gt else None
    left, right = engine.pick_sample(store, opts.n, opts.m, true_pairs)
    if getattr(opts, "left_inputs", None):          # run.py --inputs: only these games on the left
        left = opts.left_inputs
    candidates = engine.run_pairs(store, opts.query_file, operators.make_functions(
        fake.AlwaysTrueBackend(), operators.Stats(), quiet=True), left, right)
    print("pairs to evaluate:", len(candidates))
    if opts.llm == "gateway" and len(candidates) > 100 and not opts.yes:
        if input("%d pairs = %d model calls. Continue? (y/n) " % (len(candidates), len(candidates))) != "y":
            raise SystemExit("cancelled")
    accepted, t0, t1 = _timed(lambda: engine.run_pairs(
        store, opts.query_file, operators.make_functions(backend, stats), left, right))
    operators.raise_if_failed(stats)
    print("\npairs accepted by the model:", len(accepted))
    if gt:
        metrics.evaluate_pairs(gt, candidates, accepted)
    all_left = engine.set_members(store, "q6_left")
    n_right = len(engine.set_members(store, "q6_right"))
    n_left = opts.n or len(all_left)
    return Outcome(runfiles.answer_join(accepted), n_left * n_right,
                   runfiles.sample_of(left), t0, t1)


def _evaluate_pairs(opts, store, backend, stats, gateway, pairs):
    """sem_join on the candidate pairs: in this process, or split over --workers processes (join_worker.py)."""
    if opts.workers <= 1:
        return engine.run_pair_list(store, opts.query_file, operators.make_functions(backend, stats), pairs)
    folder = tempfile.mkdtemp(prefix="q7-workers-")
    procs, outs = [], []
    try:
        for i in range(opts.workers):
            job = {"graph": os.path.join(opts.data_dir, "graph.nt"), "tau": opts.tau,
                   "query_file": opts.query_file, "pairs": pairs[i::opts.workers], "llm": opts.llm,
                   "model": opts.model, "run_id": opts.run_id, "instr": opts.instr, "worker": i + 1,
                   "namespace": gateway.namespace if gateway else None,
                   "out": os.path.join(folder, "out%d.json" % (i + 1))}
            path = os.path.join(folder, "job%d.json" % (i + 1))
            with open(path, "w", encoding="utf-8") as f:
                json.dump(job, f)
            outs.append(job["out"])
            procs.append(subprocess.Popen([sys.executable, "-m", "semops.join_worker", path], cwd=opts.repo_root))
        print("workers started:", opts.workers, "| pairs per worker:", ", ".join(str(len(pairs[i::opts.workers]))
                                                                       for i in range(opts.workers)))
        codes = [p.wait() for p in procs]
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()
        raise
    accepted = {}
    for i, (code, out) in enumerate(zip(codes, outs), 1):
        if not os.path.isfile(out):
            stats.errors += 1
            stats.first_error = stats.first_error or "worker %d stopped with exit code %d" % (i, code)
            continue
        with open(out, encoding="utf-8") as f:
            r = json.load(f)
        accepted.update({(l, rr): (ll, rl) for l, rr, ll, rl in r["accepted"]})
        stats.calls += r["calls"]
        stats.broken += r["broken"]
        stats.errors += r["errors"]
        stats.first_error = stats.first_error or r["first_error"]
        if gateway:
            gateway.requests += r["requests"]
            gateway.parse_failures += r["parse_failures"]
            gateway.seconds += r["seconds"]
    shutil.rmtree(folder, ignore_errors=True)
    return accepted


def run_q7(opts, store, backend, stats, gateway=None):
    """Q7, the large join: blocking keeps the k most similar series of each game (embeddings, exact cosine),
    then sem_join runs on each kept pair (one call per pair), in --workers processes."""
    gt = _gt(opts, "q7")
    gold = metrics.read_pairs(gt) if gt else None
    all_left, right = engine.set_members(store, "q7_left"), engine.set_members(store, "q7_right")
    if getattr(opts, "left_inputs", None):          # run.py --inputs: only these games on the left
        left = sorted(opts.left_inputs)
    else:
        left = all_left[:opts.n] if opts.n else all_left
    embed_fn = (lambda items: gateway.embed(items, opts.embedding_model)) if gateway else blocking.fake_embed
    started = time.time()
    kept, ranks, extra = blocking.block(opts.data_dir, opts.tau, left, right, opts.k, embed_fn,
                                        opts.block_text, opts.name_match)
    print("blocking: %d games x %d series = %d pairs -> %d candidates (k = %d, text %s%s)"
          % (len(left), len(right), len(left) * len(right), len(kept), opts.k, opts.block_text,
             ", plus %d pairs of the name rule" % len(extra) if opts.name_match else ""))
    true_here = {p for p in gold if p[0] in set(left)} if gold else None
    if true_here:
        print("  blocking recall: %d of %d true pairs kept (%.3f)"
              % (len(kept & true_here), len(true_here), len(kept & true_here) / len(true_here)))
    if opts.llm == "gateway" and len(kept) > 100 and not opts.yes:
        if input("%d pairs = %d model calls. Continue? (y/n) " % (len(kept), len(kept))) != "y":
            raise SystemExit("cancelled")
    accepted = _evaluate_pairs(opts, store, backend, stats, gateway, sorted(kept))
    finished = time.time()
    operators.raise_if_failed(stats)
    print("\npairs accepted by the model:", len(accepted))
    if true_here:
        labels = {e: v[0] for e, v in blocking.read_entities(opts.data_dir, opts.tau).items()}
        metrics.evaluate_pairs(gt, {p: (labels[p[0]], labels[p[1]]) for p in kept}, accepted)
        tp = len(set(accepted) & true_here)
        p_all = tp / len(accepted) if accepted else 0.0
        r_all = tp / len(true_here)
        f_all = 2 * p_all * r_all / (p_all + r_all) if p_all + r_all else 0.0
        print("\nQ7 against all %d true pairs of these games: precision %.3f  recall %.3f  F1 %.3f"
              % (len(true_here), p_all, r_all, f_all))
    full = len(left) == len(all_left)
    out = Outcome(runfiles.answer_join(accepted), len(left) * len(right),
                  None if full else runfiles.sample_of(left), started, finished)
    out.candidates = runfiles.answer_join(kept)
    return out

def read_source_run(opts):
    """The Q1 run file named by --source-run, and the set of games it accepted.

    It must be a run of Q1 on the same set and over the whole main set (no sample): a replay of a
    partial run would silently miss decisions.
    """
    path = os.path.join(opts.repo_root, "runs", config.DOMAIN, opts.set_name, "Q1", opts.source_run + ".json")
    if not os.path.isfile(path):
        raise SystemExit("source run not found: %s (a Q1 run of the %s set, written with --write-run)"
                         % (path, opts.set_name))
    with open(path, encoding="utf-8") as f:
        source = json.load(f)
    run = source["run"]
    if run["query_id"] != "Q1" or run["data_set"] != opts.set_name:
        raise SystemExit("%s is a run of %s on %s, not of Q1 on %s" % (opts.source_run, run["query_id"],
                                                                      run["data_set"], opts.set_name))
    if run["sample"] is not None:
        raise SystemExit("%s covers only a sample of the main set: replay a full Q1 run" % opts.source_run)
    accepted = {b["entity"]["value"].rsplit("/", 1)[-1] for b in source["answer"]["results"]["bindings"]}
    return run, accepted


def run_q3_replay(opts, store):
    """Q3 in the semantic-first order, as the course asks: the decisions of a full Q1 run, replayed on the
    games that pass the structural restriction. No model calls (the run file has source_run_id and no
    calls), and the answer must equal the one of the structure-first reference run (the checker compares
    the two runs when they have the same plan id).
    """
    run, accepted = read_source_run(opts)
    restriction = engine.run_filter(store, opts.query_file, 0, operators.make_functions(
        fake.AlwaysTrueBackend(), operators.Stats(), quiet=True))
    print("games that pass the structural restriction:", len(restriction))
    started = time.time()
    answer = {e: label for e, label in restriction.items() if e in accepted}
    finished = time.time()
    print("games accepted by the replayed Q1 decisions (%s): %d" % (opts.source_run, len(answer)))
    gt = _gt(opts, "q3")
    if gt:
        metrics.evaluate(gt, restriction, answer)
    return Outcome(runfiles.answer_filter(answer), len(restriction), None, started, finished,
                   accepted=set(answer), source=run)


def run_count(opts, store):
    """Q8: count per decade, reusing the decisions of an earlier Q1 run (no model calls).

    `opts.source_run` is the run_id of that Q1 run: its run file is read from runs/.
    """
    run, accepted = read_source_run(opts)
    started = time.time()
    counts = engine.decade_counts(store, accepted)
    finished = time.time()
    gt = _gt(opts, "q8")
    if gt:
        metrics.evaluate_q8(gt, counts)
    n = len(engine.set_members(store, "main"))
    return Outcome(runfiles.answer_count(counts), n, None, started, finished, source=run)
