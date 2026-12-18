"""Runs one of our own queries from its course specification, the JSON file of the course's Query Pool
Generator (own_queries/submission/g06-<type>.json). No .rq file: the plan follows from the query type,
and the criterion is the specification's language_expression, verbatim.

    python own_queries/run_own.py own_queries/submission/g06-Q1.json --set dev --llm fake --n 20
    python own_queries/run_own.py own_queries/submission/g06-Q1.json --set eval --llm gateway \\
        --model gemini-3.5-flash-lite --write-run --yes
    python own_queries/run_own.py own_queries/submission/g06-Q8.json --set eval \\
        --source-run g06-eval-own-q1-ref --write-run

Reference plans, one model call per distinct input, prompt v1 (tau A, F0 / C0 / J5):
  Q1, Q2  sem_filter on every entity of the main set
  Q3      the specification's restriction_query first (structural, no model call), then sem_filter on the
          entities it keeps: the structure-first order
  Q4      sem_classify over the specification's labels, on the entities with at least one of them. On the
          release graph these are the entities of our answer key, as the course builds ex:set-q4_input
          from the hidden genres; the answer gives each label as an item (Q-id), as the key does
  Q6      sem_join on every pair of the q6 left and right sets (nested loop)
  Q8      no model call: the decisions of a full run of our Q1 (--source-run, same criterion), counted per
          group of the specification's grouping_query
The inputs reach the engine in a VALUES block; Oxigraph calls the semantic function once per row.

Run files: query_set own, query id <group>-Q<n>, written to runs/<domain>/<set>/<group>-Q<n>/<run id>.json.
Default run id: <group>-<set>-own-q<n>-ref (with --write-run), as in the course example g00-dev-own-q2-ref.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from semops import config, engine, fake, operators, prompts, runfiles  # noqa: E402
from semops.gateway import Gateway, GatewayError  # noqa: E402
from semops.operators import ModelCallError  # noqa: E402

KIND = {"Q1": "filter", "Q2": "filter", "Q3": "filter", "Q4": "classify", "Q6": "join", "Q8": "count"}
OPERATOR = {"filter": "filter", "classify": "classify", "join": "join"}
# the prefixes the course's Query Pool Generator defines for the specifications' SPARQL queries
PREFIXES = "".join("PREFIX %s: <%s>\n" % p for p in (
    ("wd", "http://www.wikidata.org/entity/"), ("wdt", "http://www.wikidata.org/prop/direct/"),
    ("ex", config.EX), ("xsd", "http://www.w3.org/2001/XMLSchema#"),
    ("rdfs", "http://www.w3.org/2000/01/rdf-schema#"), ("schema", "http://schema.org/")))


def values(var, codes):
    return "VALUES ?%s { %s }" % (var, " ".join("wd:" + c for c in codes))


def literal(text):
    return json.dumps(text, ensure_ascii=False)       # a valid SPARQL string literal (\" and \\ escaped)


def first_var_entities(store, query):
    """The entities in the first column of a specification query (restriction, input set)."""
    res = store.query(PREFIXES + query)
    var = res.variables[0].value
    return sorted({engine.qid(b[var]) for b in res if b[var] is not None})


def read_key(domain, set_name, query_id):
    path = os.path.join(ROOT, "keys", domain, set_name, query_id, "key.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    vs = doc["head"]["vars"]
    return [tuple(b[v]["value"].rsplit("/", 1)[-1] if v in b else None for v in vs)
            for b in doc["results"]["bindings"]]


def prf(pred, gold):
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", help="the course specification, e.g. own_queries/submission/g06-Q1.json")
    ap.add_argument("--set", dest="set_name", choices=["dev", "eval"], default="dev")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data", config.DOMAIN))
    ap.add_argument("--llm", choices=["fake", "gateway"], default="fake")
    ap.add_argument("--model", default=config.DEFAULT_MODEL, help="public model name in the gateway's models.toml")
    ap.add_argument("--n", type=int, default=0, help="tests: only the first N inputs (join: N left entities)")
    ap.add_argument("--m", type=int, default=0, help="join tests: only the first M right entities")
    ap.add_argument("--run-id", help="default with --write-run: <group>-<set>-own-q<n>-ref")
    ap.add_argument("--source-run", help="Q8: run id of a full run of our Q1 on the same set (no model call)")
    ap.add_argument("--write-run", action="store_true", help="write the run file (needs --llm gateway, except Q8)")
    ap.add_argument("--out-root", default=ROOT, help="tests: write runs/ under this folder instead of the repository")
    ap.add_argument("--prices", default=os.path.join(ROOT, "prices.json"))
    ap.add_argument("--ship", action="store_true", help="mark the run as the one that represents the group")
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation on big runs")
    a = ap.parse_args()

    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    t, qid, ell = spec["query_type"], spec["query_id"], spec["language_expression"]
    if t not in KIND:
        raise SystemExit("query type %s is not supported here (Q1-Q4, Q6, Q8)" % t)
    if spec["domain"] != config.DOMAIN:
        raise SystemExit("the specification is for %s; this runner loads the %s data" % (spec["domain"], config.DOMAIN))
    if not qid.startswith(config.GROUP_ID + "-"):
        raise SystemExit("%s is not one of our queries (group %s); pool queries are not supported yet"
                         % (qid, config.GROUP_ID))
    kind = KIND[t]
    if kind == "count" and not a.source_run:
        raise SystemExit("Q8 replays a full run of our Q1: give --source-run <its run id>")
    if kind != "count" and a.source_run:
        raise SystemExit("--source-run is for Q8 only")
    if a.write_run and kind != "count" and a.llm != "gateway":
        raise SystemExit("--write-run needs --llm gateway (the calls come from the gateway log)")
    if a.write_run and (a.n or a.m):
        raise SystemExit("--write-run writes full runs only: drop --n and --m")
    stamp = time.strftime("%m%d%H%M%S")
    a.run_id = a.run_id or ("%s-%s-own-%s-ref" % (config.GROUP_ID, a.set_name, t.lower()) if a.write_run else
                            "%s-%s-own-%s-test-%s" % (config.GROUP_ID, a.set_name, t.lower(), stamp))
    target = os.path.join(a.out_root, "runs", config.DOMAIN, a.set_name, qid, a.run_id + ".json")
    if a.write_run and os.path.exists(target):
        raise SystemExit("%s exists already: give a new --run-id" % target)
    if a.llm == "gateway" and kind != "count":
        checker = runfiles.load_checker()
        if checker.calls_from_log(config.GATEWAY_LOG, a.run_id):
            raise SystemExit("the gateway log has calls of a run %s already: give a new --run-id, so that the "
                             "run file holds the calls of this execution only" % a.run_id)

    data_dir = os.path.join(a.data_root, a.set_name)
    store = engine.load_graph(os.path.join(data_dir, "graph.nt"), config.DEFAULT_TAU)
    print("%s (%s, %s) on %s | triples %d | criterion: %s" % (qid, t, kind, a.set_name, len(store), ell))
    key = read_key(config.DOMAIN, a.set_name, qid)
    sample = None

    # ---- Q8: replay of our Q1 run, no model call ----
    if kind == "count":
        src_path = os.path.join(ROOT, "runs", config.DOMAIN, a.set_name, "%s-Q1" % config.GROUP_ID, a.source_run + ".json")
        if not os.path.isfile(src_path):
            raise SystemExit("source run not found: %s" % src_path)
        with open(src_path, encoding="utf-8") as f:
            src = json.load(f)
        r = src["run"]
        if r["query_set"] != "own" or r["data_set"] != a.set_name or r["sample"] is not None:
            raise SystemExit("%s is not a full own Q1 run on %s" % (a.source_run, a.set_name))
        if r["language_expression"] != ell:
            raise SystemExit("the source run's criterion differs from this query's: %r" % r["language_expression"])
        var = src["answer"]["head"]["vars"][0]
        accepted = {b[var]["value"].rsplit("/", 1)[-1] for b in src["answer"]["results"]["bindings"]}
        started = time.time()
        res = store.query(PREFIXES + spec["grouping_query"])
        counts = {}
        for b in res:
            e, g = engine.qid(b["entity"]), int(float(b["group"].value))
            if e in accepted:
                counts[g] = counts.get(g, 0) + 1
        finished = time.time()
        answer = runfiles.answer_count(counts)
        n_input = len(engine.set_members(store, "main"))
        print("replayed decisions of %s: %d accepted entities; per group: %s" % (
            a.source_run, len(accepted), ", ".join("%d %d" % kv for kv in sorted(counts.items()))))
        if key:
            gold = {}
            for e, g in key:
                gold[int(float(g))] = gold.get(int(float(g)), 0) + 1
            errs = [abs(counts.get(g, 0) - v) / v for g, v in gold.items() if v]
            print("vs key: mean absolute relative error %.3f over %d groups" % (sum(errs) / len(errs), len(errs)))
        if a.write_run:
            params = {k: v for k, v in r["plan_params"].items() if k in ("prompt_version", "tau", "instructions")}
            params.update(replays="decisions of %s" % a.source_run, group="grouping_query of the specification",
                          spec=os.path.relpath(os.path.abspath(a.spec), ROOT))
            path = runfiles.write_run(
                a.out_root, query_id=qid, data_set=a.set_name, run_id=a.run_id, plan_id="ref",
                model=r["model_oracle"], answer=answer, n_input=n_input, sample=None, started=started,
                finished=finished, wallclock=finished - started, prices_path=a.prices, plan_params=params,
                source_run_id=a.source_run, model_proxy=r["model_proxy"], shipped=a.ship,
                query_set="own", language_expression=ell)
            print("run file written:", path)
        return

    # ---- inputs ----
    if t in ("Q1", "Q2"):
        inputs, what = engine.set_members(store, "main"), "every entity of the main set"
    elif t == "Q3":
        inputs = first_var_entities(store, spec["restriction_query"])
        what = "the entities kept by the specification's restriction_query (structural, evaluated first)"
    elif t == "Q4":
        if key is None:
            raise SystemExit("Q4 needs the answer key (keys/.../%s/key.json) to know which entities have a label" % qid)
        inputs = sorted({e for e, _ in key})
        what = "the entities with at least one of the specification's labels (those of the answer key)"
    if kind == "join":
        left, right = engine.set_members(store, "q6_left"), engine.set_members(store, "q6_right")
        if a.n:
            left = left[:a.n]
        if a.m:
            right = right[:a.m]
        n_input, n_calls, sample = len(left) * len(right), len(left) * len(right), (left if a.n else None)
        what = "every pair of the q6 left and right sets (nested loop)"
    else:
        if a.n:
            inputs, sample = inputs[:a.n], inputs[:a.n]
        n_input = n_calls = len(inputs)
    print("inputs: %s | model calls: %d" % (what, n_calls))
    if a.llm == "gateway" and n_calls > 100 and not a.yes:
        if input("%d model calls. Continue? (y/n) " % n_calls) != "y":
            raise SystemExit("cancelled")

    # ---- backend ----
    stats = operators.Stats()
    gateway = None
    if a.llm == "fake":
        backend = fake.FakeBackend()
    else:
        gateway = Gateway(a.model, a.run_id, namespace="%s-tau%s" % (config.CACHE_NAMESPACE, config.DEFAULT_TAU))
        backend = operators.GatewayBackend(gateway)
        print("run id:", a.run_id, "| model:", a.model)
    labels = spec.get("labels")
    functions = operators.make_functions(backend, stats, labels=labels)
    crit = literal(ell)

    # ---- the query, with the inputs in a VALUES block ----
    started = time.time()
    try:
        if kind == "filter":
            q = (PREFIXES + "SELECT ?e WHERE { %s ?e ex:tau ?tau . FILTER( ex:sem_filter(?tau, %s) ) }"
                 % (values("e", inputs), crit))
            accepted = {engine.qid(b["e"]) for b in store.query(q, custom_functions=functions)}
        elif kind == "classify":
            q = (PREFIXES + "SELECT ?e ?genre WHERE { %s ?e ex:tau ?tau . BIND( ex:sem_classify(?tau, %s) AS ?genre ) }"
                 % (values("e", inputs), crit))
            answers = {engine.qid(b["e"]): (b["genre"].value if b["genre"] is not None else "")
                       for b in store.query(q, custom_functions=functions)}
        else:
            q = (PREFIXES + "SELECT ?l ?r WHERE { %s %s ?l ex:tau ?ltau . ?r ex:tau ?rtau . "
                 "FILTER( ex:sem_join(?ltau, ?rtau, %s) ) }" % (values("l", left), values("r", right), crit))
            accepted = {(engine.qid(b["l"]), engine.qid(b["r"])) for b in store.query(q, custom_functions=functions)}
        operators.raise_if_failed(stats)
    except (GatewayError, ModelCallError) as e:
        raise SystemExit("ERROR: %s" % e)
    finished = time.time()

    print("\nfunction calls: %d | broken answers: %d | out of list: %d" % (stats.calls, stats.broken, stats.out_of_list))
    if gateway:
        print("gateway requests: %d | parse failures: %d | time waiting for the model: %.0fs"
              % (gateway.requests, gateway.parse_failures, gateway.seconds))

    # ---- answer, and a quick look against our key (the checker computes the official metrics) ----
    if kind == "filter":
        answer = runfiles.answer_filter(accepted)
        print("accepted:", len(accepted))
        if key:
            p, r, f = prf(accepted, {e for (e,) in key} & set(inputs))
            print("vs key: P %.3f R %.3f F1 %.3f" % (p, r, f))
    elif kind == "classify":
        name_to_qid = {n.strip().lower(): c for n, c in spec["label_ids"].items()}
        answer = runfiles.answer_classify_items(answers, name_to_qid)
        gold = {}
        for e, l in key:
            if e in answers:
                gold.setdefault(e, set()).add(l)
        pred = {e: name_to_qid.get((v or "").strip().rstrip(".").lower()) for e, v in answers.items()}
        single = {e: next(iter(ls)) for e, ls in gold.items() if len(ls) == 1}
        print("vs key: hit rate %.3f on %d inputs | accuracy %.3f on %d single-label inputs" % (
            sum(pred.get(e) in ls for e, ls in gold.items()) / len(gold), len(gold),
            sum(pred.get(e) == l for e, l in single.items()) / max(1, len(single)), len(single)))
    else:
        answer = runfiles.answer_join(accepted)
        print("accepted pairs:", len(accepted))
        if key:
            gold = {(l, r) for l, r in key if l in set(left) and r in set(right)}
            p, r, f = prf(accepted, gold)
            print("vs key: P %.3f R %.3f F1 %.3f" % (p, r, f))

    if a.write_run:
        operator = OPERATOR[kind]
        params = {"prompt_version": prompts.PROMPT_VERSION, "tau": config.DEFAULT_TAU,
                  "instructions": prompts.INSTR_DEFAULT[operator], "inputs": what,
                  "spec": os.path.relpath(os.path.abspath(a.spec), ROOT)}
        if t == "Q3":
            params["order"] = "structural-first"
        path = runfiles.write_run(
            a.out_root, query_id=qid, data_set=a.set_name, run_id=a.run_id, plan_id="ref", model=a.model,
            answer=answer, n_input=n_input, sample=runfiles.sample_of(sample), started=started,
            finished=finished, wallclock=finished - started, prices_path=a.prices, plan_params=params,
            labels=labels, shipped=a.ship, query_set="own", language_expression=ell)
        print("run file written:", path)


if __name__ == "__main__":
    main()
