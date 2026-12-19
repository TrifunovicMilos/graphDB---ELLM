"""Writes model-derived facts back as RDF, apart from the asserted ones (criterion F of the course).

    python provenance/materialize.py --set eval

Reads two official run files and writes provenance/derived/<set>.trig:
  - Q5 (sem_map, "the company that developed the game"): one derived edge per resolved answer,
        wd:<game> ex:derivedDeveloper wd:<company>
  - Q6 (sem_join, "the game is part of the series"): one derived edge per accepted pair,
        wd:<game> ex:derivedPartOfSeries wd:<series>

Layout (the slides' design for RDF stores):
  - one named graph per run, ex:run-<run id>, holding its derived edges, never the default graph;
  - the run node ex:run-<run id>, a prov:Activity with the operator, the criterion, the model, the plan,
    the prompt version, tau, the instructions, the cache namespace and the times of the run;
  - one reification node per derived edge (rdf:Statement) with ex:operator, ex:expression, ex:model,
    ex:plan, ex:evidence, prov:wasGeneratedBy the run node and prov:generatedAtTime; Q5 edges also carry
    ex:score and ex:matchType.

Evidence and score of Q5 come from the gateway's response cache, read-only, with no model call: call i of
the run file is the i-th main-set entity in code order (the reference plan's ORDER BY ?e), and the script
stops unless resolving every cached answer reproduces the run file's answer. The score is the confidence
of the name match, not a model probability (Flash-Lite returned no log-probabilities):
  name table  exact name 1.0 | without legal suffixes 0.9 | without company words 0.8
  part        whole answer x1.0 | one company of several x0.8 | possessive form ("X's Y") x0.7
  choice      one candidate x1.0 | label preferred over aliases x0.95 | tie-break by developer counts x0.85
Q6 answers are yes/no, so its edges carry no score.
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pyoxigraph as ox  # noqa: E402

from semops import config, engine, metrics  # noqa: E402

EX = config.EX
PROV = "http://www.w3.org/ns/prov#"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
XSD = "http://www.w3.org/2001/XMLSchema#"
TABLES = [("exact name", 1.0), ("without legal suffixes", 0.9), ("without company words", 0.8)]
PARTS = {"whole": ("whole answer", 1.0), "piece": ("one company of several", 0.8), "possessive": ("possessive form", 0.7)}
CHOICES = {"single": ("one candidate", 1.0), "label": ("label preferred over aliases", 0.95),
           "prior": ("tie-break by developer counts", 0.85)}


def N(iri):
    return ox.NamedNode(iri)


def lit(value, datatype=None):
    return ox.Literal(str(value), datatype=N(XSD + datatype)) if datatype else ox.Literal(str(value))


def iso(ts):
    """A call timestamp (Unix seconds or ISO 8601) -> xsd:dateTime text."""
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(ts)


def resolve_detail(string, index):
    """The same decision as metrics.resolve, with how it was reached: (code, table, part, choice) or None."""
    if not string or not string.strip():
        return None
    parts = [(string, "whole")]
    pieces = [p for p in re.split(metrics.SEPARATORS, string) if p.strip()]
    if len(pieces) > 1:
        parts += [(p, "piece") for p in pieces]
    possessive = re.match(r"(.+?)'s\s+(.+)", string)
    if possessive:
        parts += [(possessive.group(2), "possessive"), (possessive.group(1), "possessive")]
    for part, kind in parts:
        for t, (key_of, by_name, by_label) in enumerate(index.tables):
            k = key_of(part)
            candidates = by_name.get(k, set())
            q = metrics._pick(candidates, by_label.get(k, set()), index.prior)
            if q:
                named = candidates & by_label.get(k, set())
                choice = "single" if len(candidates) == 1 else ("label" if len(named) == 1 else "prior")
                return q, t, kind, choice
    return None


def read_run(set_name, query, run_id):
    path = os.path.join(ROOT, "runs", config.DOMAIN, set_name, query, run_id + ".json")
    with open(path, encoding="utf-8") as f:
        return path, json.load(f)


def run_node(quads, graph, doc, path, operator):
    r = doc["run"]
    node = N(EX + "run-" + r["run_id"])
    p = r["plan_params"]
    for pred, obj in ((RDF + "type", N(PROV + "Activity")), (EX + "operator", lit(operator)),
                      (EX + "expression", lit(r["language_expression"])), (EX + "model", lit(r["model_oracle"])),
                      (EX + "plan", lit(r["plan_id"])), (EX + "promptVersion", lit(p.get("prompt_version", ""))),
                      (EX + "tau", lit(p.get("tau", ""))), (EX + "instructions", lit(p.get("instructions", ""))),
                      (EX + "cacheNamespace", lit("%s-tau%s" % (config.CACHE_NAMESPACE, p.get("tau", config.DEFAULT_TAU)))),
                      (EX + "queryId", lit(r["query_id"])), (EX + "dataSet", lit(r["data_set"])),
                      (EX + "runFile", lit(os.path.relpath(path, ROOT))),
                      (PROV + "startedAtTime", lit(r["started_at"], "dateTime")),
                      (PROV + "endedAtTime", lit(r["finished_at"], "dateTime"))):
        quads.append(ox.Quad(node, N(pred), obj, graph))
    return node


def edge(quads, graph, run, doc, operator, s, p, o, evidence, when, score=None, match=None):
    r = doc["run"]
    quads.append(ox.Quad(N(config.WD + s), N(EX + p), N(config.WD + o), graph))
    d = N("%sd-%s-%s-%s" % (EX, r["run_id"], s, o))
    triples = [(RDF + "type", N(RDF + "Statement")), (RDF + "subject", N(config.WD + s)),
               (RDF + "predicate", N(EX + p)), (RDF + "object", N(config.WD + o)),
               (EX + "operator", lit(operator)), (EX + "expression", lit(r["language_expression"])),
               (EX + "model", lit(r["model_oracle"])), (EX + "plan", lit(r["plan_id"])),
               (EX + "evidence", lit(evidence)), (PROV + "wasGeneratedBy", run),
               (PROV + "generatedAtTime", lit(when, "dateTime"))]
    if score is not None:
        triples += [(EX + "score", lit("%.2f" % score, "decimal")), (EX + "matchType", lit(match))]
    for pred, obj in triples:
        quads.append(ox.Quad(d, N(pred), obj, graph))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", dest="set_name", choices=["dev", "eval"], default="eval")
    ap.add_argument("--q5-run", help="default: g06-<set>-q5-ref (dev: g06-dev-q5-ref-v2)")
    ap.add_argument("--q6-run", help="default: g06-<set>-q6-ref")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data", config.DOMAIN))
    ap.add_argument("--cache", default=os.environ.get("SEMOPS_GATEWAY_CACHE",
                                                      os.path.expanduser("~/llm-gateway/data/cache.sqlite3")))
    a = ap.parse_args()
    q5_id = a.q5_run or ("g06-dev-q5-ref-v2" if a.set_name == "dev" else "g06-%s-q5-ref" % a.set_name)
    q6_id = a.q6_run or "g06-%s-q6-ref" % a.set_name
    data_dir = os.path.join(a.data_root, a.set_name)
    quads = []
    labels = {}
    with open(os.path.join(data_dir, "labels.csv"), encoding="utf-8", newline="") as f:
        import csv
        for row in csv.DictReader(f):
            labels[row["qid"]] = row["label"]

    # ---- Q5: derived developers, with the raw answer as evidence and the match confidence as score ----
    path5, doc5 = read_run(a.set_name, "Q5", q5_id)
    graph5 = N(EX + "run-" + q5_id)
    run5 = run_node(quads, graph5, doc5, path5, "sem_map")
    store = engine.load_graph(os.path.join(data_dir, "graph.nt"))
    main_set = engine.set_members(store, "main")
    calls = doc5["calls"]
    if len(calls) != len(main_set):
        raise SystemExit("%s has %d calls for %d main-set entities: cannot align the cached answers"
                         % (q5_id, len(calls), len(main_set)))
    answer = {b["entity"]["value"].rsplit("/", 1)[-1]: (b["value"]["value"].rsplit("/", 1)[-1] if "value" in b else None)
              for b in doc5["answer"]["results"]["bindings"]}
    con = sqlite3.connect("file:%s?mode=ro" % a.cache, uri=True)
    index, _ = metrics.load_index(data_dir)
    n5, scores = 0, []
    for entity, call in zip(main_set, calls):
        row = con.execute("SELECT text FROM response_cache WHERE key = ?", (call["key"],)).fetchone()
        if row is None:
            raise SystemExit("cache entry %s of %s not found in %s (run `cache pull` first)" % (call["key"], q5_id, a.cache))
        text = json.loads(row[0]).get("value") or ""
        detail = resolve_detail(text, index)
        code = detail[0] if detail else None
        if code != answer.get(entity) or code != metrics.resolve(text, index)[0]:
            raise SystemExit("cached answer of %s resolves to %s, the run file says %s: alignment broken"
                             % (entity, code, answer.get(entity)))
        if code is None:
            continue
        _, t, kind, choice = detail
        score = TABLES[t][1] * PARTS[kind][1] * CHOICES[choice][1]
        match = "%s, %s, %s" % (TABLES[t][0], PARTS[kind][0], CHOICES[choice][0])
        edge(quads, graph5, run5, doc5, "sem_map", entity, "derivedDeveloper", code,
             'model answer "%s"' % text, iso(call["ts"]), score, match)
        n5 += 1
        scores.append(score)

    # ---- Q6: derived series membership (yes/no answers, no score) ----
    path6, doc6 = read_run(a.set_name, "Q6", q6_id)
    graph6 = N(EX + "run-" + q6_id)
    run6 = run_node(quads, graph6, doc6, path6, "sem_join")
    n6 = 0
    for b in doc6["answer"]["results"]["bindings"]:
        game, series = b["left"]["value"].rsplit("/", 1)[-1], b["right"]["value"].rsplit("/", 1)[-1]
        edge(quads, graph6, run6, doc6, "sem_join", game, "derivedPartOfSeries", series,
             "sem_join answered true for %s and %s" % (labels.get(game, game), labels.get(series, series)),
             doc6["run"]["finished_at"])
        n6 += 1

    out_dir = os.path.join(HERE, "derived")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "%s.trig" % a.set_name)
    # sorted, so that a rebuild writes the same file (git diffs show only real changes)
    quads.sort(key=lambda q: (q.graph_name.value, q.subject.value, q.predicate.value, str(q.object)))
    with open(out, "wb") as f:
        ox.serialize(quads, f, ox.RdfFormat.TRIG, prefixes={"ex": EX, "wd": config.WD, "prov": PROV, "rdf": RDF, "xsd": XSD})
    high = sum(1 for s in scores if s >= 0.9)
    print("wrote %s: %d quads" % (os.path.relpath(out, ROOT), len(quads)))
    print("  %s: %d derived developers (of %d games), %d with score >= 0.9" % (q5_id, n5, len(main_set), high))
    print("  %s: %d derived series memberships" % (q6_id, n6))


if __name__ == "__main__":
    main()
