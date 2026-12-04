"""Evaluation-order study (project slides, "The study you must run"; due at M2).

Q1 and Q3, several query shapes each that return the same answer set. For every shape the study
records the query text (the .rq file, versioned here), the result set (for the equality check) and
how many times the engine evaluated the semantic function, and on which entities.

Usage, from the project folder:
    python order_study/order_study.py                      # stub model (deterministic keyword rule): seconds, free
    python order_study/order_study.py --set eval
    python order_study/order_study.py --queries Q3
    python order_study/order_study.py --llm gateway --yes  # through the gateway: counts read from the gateway log

The stub is what the slides used ("we replaced the model with a deterministic keyword rule"): it counts
the calls and compares the result sets at no cost. With --llm gateway each shape is one run id in the
gateway log and the counts come from the log, as the slides ask ("count the calls in the gateway log,
not in your Python code"). Run it after a Q1 run with the same model and prompts, so that the cache is
warm: the shapes that evaluate the function outside the input set still send NEW requests (that is
exactly what the study shows), which cost money with a paid model. The default model is the local one.

Writes order_study/results_<set>_<llm>.md and .csv, and the answer of every shape (sorted Q-ids) in
order_study/answers/<set>_<llm>/<query>_<shape>.txt. The report names the shape of the reference plan:
the first shape of each query below, one call per distinct input.
"""
import argparse
import csv
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pyoxigraph as ox  # noqa: E402

from semops import config, engine, fake, operators, prompts  # noqa: E402
from semops.gateway import Gateway  # noqa: E402

# (query, shape id, file relative to the project folder, what the shape does).
# The first shape of each query is the reference plan of the repository.
SHAPES = [
    ("Q1", "subquery", "query/q1.rq",
     "reference plan: subquery over the main set, then FILTER"),
    ("Q1", "limit-barrier", "order_study/shapes/q1_limit_barrier.rq",
     "reference shape of the slides: DISTINCT subquery with LIMIT, then FILTER"),
    ("Q1", "flat", "order_study/shapes/q1_flat.rq",
     "predicate in the same group as the pattern"),
    ("Q1", "predicate-first", "order_study/shapes/q1_filter_first.rq",
     "predicate written before the restriction to the main set"),
    ("Q1", "rows-bind", "order_study/shapes/q1_rows_bind.rq",
     "BIND on the rows of a join with P577, before DISTINCT"),
    ("Q3", "structural-first", "query/q3_struttura_prima.rq",
     "reference plan: DISTINCT structural subquery, then FILTER"),
    ("Q3", "limit-barrier", "order_study/shapes/q3_limit_barrier.rq",
     "reference shape of the slides: DISTINCT ?e ?tau subquery with LIMIT"),
    ("Q3", "naive-rows", "query/q3_naive.rq",
     "pattern and predicate in one group, no DISTINCT"),
    ("Q3", "semantic-first", "query/q3_semantica_prima.rq",
     "the filter on every main-set game first, then the restriction"),
]


class Recorder:
    """Wraps a backend and remembers the text of every filter call, to know on which entity it ran."""

    def __init__(self, backend):
        self.backend, self.texts = backend, []

    def filter(self, text, criterion):
        self.texts.append(text)
        return self.backend.filter(text, criterion)


def log_counts(run_id):
    """(log lines, distinct request keys, cache hits) of one run id in the gateway log."""
    lines, keys, hits = 0, set(), 0
    if not os.path.isfile(config.GATEWAY_LOG):
        raise SystemExit("gateway log not found: %s (set SEMOPS_GATEWAY_LOG)" % config.GATEWAY_LOG)
    with open(config.GATEWAY_LOG, encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and str(rec.get("run_id", "")).rsplit("/", 1)[-1] == run_id:
                lines += 1
                keys.add(rec.get("key"))
                hits += bool(rec.get("cache_hit"))
    return lines, len(keys), hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", dest="set_name", choices=["dev", "eval"], default="dev")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data", "games"))
    ap.add_argument("--queries", nargs="+", choices=["Q1", "Q3"], default=["Q1", "Q3"])
    ap.add_argument("--llm", choices=["fake", "gateway"], default="fake",
                    help="fake = the deterministic keyword stub (default); gateway = a real model")
    ap.add_argument("--model", default=config.DEFAULT_MODEL, help="gateway model (default %(default)s)")
    ap.add_argument("--yes", action="store_true", help="needed with --llm gateway")
    a = ap.parse_args()
    if a.llm == "gateway" and not a.yes:
        raise SystemExit("--llm gateway sends thousands of requests (new ones for every call outside the "
                         "input set): add --yes to confirm")
    os.chdir(ROOT)                      # the shape files are relative to the project folder

    store = engine.load_graph(os.path.join(a.data_root, a.set_name, "graph.nt"), config.DEFAULT_TAU)
    owner = {}                          # tau text -> entity code (None if two entities share a text)
    for r in store.query("SELECT ?e ?t WHERE { ?e <%stau> ?t }" % config.EX):
        t = r["t"].value
        owner[t] = None if t in owner else engine.qid(r["e"])
    always_true = operators.make_functions(fake.AlwaysTrueBackend(), operators.Stats(), quiet=True)
    inputs = {"Q1": set(engine.set_members(store, "main")),
              "Q3": set(engine.run_filter(store, config.QUERY_FILES["Q3"], 0, always_true))}
    print("triples: %d | tau texts: %d | inputs: %s" % (len(store), len(owner),
          ", ".join("%s %d" % (q, len(inputs[q])) for q in a.queries)))

    stamp = time.strftime("%m%d%H%M%S")
    tag = "%s_%s" % (a.set_name, a.llm)
    answers_dir = os.path.join(HERE, "answers", tag)
    os.makedirs(answers_dir, exist_ok=True)
    rows, reference = [], {}
    for q, shape, path, what in SHAPES:
        if q not in a.queries:
            continue
        run_id = None
        if a.llm == "fake":
            backend = fake.FakeBackend()
        else:
            run_id = "%s-%s-order-%s-%s-%s" % (config.GROUP_ID, a.set_name, q.lower(), shape, stamp)
            backend = operators.GatewayBackend(Gateway(a.model, run_id,
                                                       namespace="%s-tau%s" % (config.CACHE_NAMESPACE, config.DEFAULT_TAU)))
        rec, stats = Recorder(backend), operators.Stats()
        functions = operators.make_functions(rec, stats, quiet=True)
        text = engine.read_query(path, 0)                 # removes the "LIMIT __N__" placeholder
        start = time.time()
        answer = {engine.qid(r["e"]) for r in store.query(text, custom_functions=functions)}
        seconds = time.time() - start
        operators.raise_if_failed(stats)
        reference.setdefault(q, answer)                   # the first shape of each query is the reference
        called = [owner.get(t) for t in rec.texts]
        distinct = set(called)
        row = {"query": q, "shape": shape, "file": path, "what": what, "inputs": len(inputs[q]),
               "function_calls": len(called), "distinct_entities": len(distinct),
               "calls_outside_inputs": sum(1 for e in called if e not in inputs[q]),
               "entities_outside_inputs": len({e for e in distinct if e not in inputs[q]}),
               "repeated_calls": len(called) - len(distinct), "answer": len(answer),
               "same_answer_as_reference": answer == reference[q],
               "one_call_per_input": len(called) == len(inputs[q]) and distinct == inputs[q],
               "seconds": round(seconds, 1), "run_id": run_id or ""}
        if run_id:
            row["log_calls"], row["log_llm_calls"], row["log_cache_hits"] = log_counts(run_id)
        rows.append(row)
        with open(os.path.join(answers_dir, "%s_%s.txt" % (q.lower(), shape)), "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(answer)) + "\n")
        print("%-3s %-17s calls %5d | outside the input set %4d | repeated %4d | answer %4d | same answer: %s"
              % (q, shape, row["function_calls"], row["calls_outside_inputs"], row["repeated_calls"],
                 row["answer"], row["same_answer_as_reference"]))

    fields = list(rows[0])
    with open(os.path.join(HERE, "results_%s.csv" % tag), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    model = ("stub: semops.fake.FakeBackend (deterministic keyword rule)" if a.llm == "fake"
             else "`%s` through the gateway, counts from the gateway log" % a.model)
    lines = ["# Evaluation-order study, %s set" % a.set_name, "",
             "Engine pyoxigraph %s. Model: %s. Prompt version %s, tau %s. Written by `order_study/order_study.py` on %s."
             % (ox.__version__, model, prompts.PROMPT_VERSION, config.DEFAULT_TAU, time.strftime("%Y-%m-%d %H:%M")), "",
             "Inputs: " + "; ".join("%s %d %s" % (q, len(inputs[q]), "main-set games" if q == "Q1" else
                                                  "games after the structural restriction") for q in a.queries) + ".", "",
             "| query | shape | file | function calls | outside the input set | repeated | answer | same answer | one call per input |"
             + (" log calls | distinct requests | cache hits |" if a.llm == "gateway" else ""),
             "|---|---|---|---|---|---|---|---|---|" + ("---|---|---|" if a.llm == "gateway" else "")]
    for r in rows:
        lines.append("| %s | %s | `%s` | %d | %d | %d | %d | %s | %s |" % (
            r["query"], r["shape"], r["file"], r["function_calls"], r["calls_outside_inputs"], r["repeated_calls"],
            r["answer"], "yes" if r["same_answer_as_reference"] else "**no**",
            "yes" if r["one_call_per_input"] else "no")
            + (" %d | %d | %d |" % (r["log_calls"], r["log_llm_calls"], r["log_cache_hits"]) if a.llm == "gateway" else ""))
    lines += ["", "Columns: *function calls* = evaluations of the semantic function by the engine; *outside the input "
              "set* = calls on entities the query excludes (new requests: they cost money); *repeated* = calls beyond "
              "one per distinct entity (identical requests: cache hits, they cost time); *same answer* = same result "
              "set as the first shape of the query (the reference plan).", "",
              "Shapes:"] + ["- %s `%s`: %s" % (r["query"], r["shape"], r["what"]) for r in rows]
    md = os.path.join(HERE, "results_%s.md" % tag)
    with open(md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\nwritten:", md, "and", os.path.join(HERE, "results_%s.csv" % tag), "| answers in", answers_dir)


if __name__ == "__main__":
    main()
