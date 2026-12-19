"""Loads the graph and the derived facts into Oxigraph and runs the provenance queries.

    python provenance/materialize.py --set eval      # first: writes provenance/derived/eval.trig
    python provenance/run_queries.py --set eval

The store keeps the three kinds of facts apart:
  default graph            graph.nt, the asserted (visible) statements of the release
  ex:wikidata-hidden       hidden.nt, Wikidata's hidden statements, only to check a derived fact against them
  ex:run-<run id>          the derived facts of one run, with their annotations (provenance/derived/<set>.trig)
Oxigraph's default graph is the default graph only (not the union), so a query without GRAPH sees asserted
facts only. Writes provenance/results/<set>/<query>.csv and provenance/results/<set>/summary.md.
"""
import argparse
import csv
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pyoxigraph as ox  # noqa: E402

from semops import config  # noqa: E402


def value(term):
    if term is None:
        return ""
    v = term.value
    return v.rsplit("/", 1)[-1] if isinstance(term, ox.NamedNode) and v.startswith(config.WD) else v


def run(store, path):
    with open(path, encoding="utf-8") as f:
        res = store.query(f.read())
    names = [v.value for v in res.variables]
    return names, [[value(b[n]) for n in names] for b in res]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", dest="set_name", choices=["dev", "eval"], default="eval")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data", config.DOMAIN))
    a = ap.parse_args()
    data_dir = os.path.join(a.data_root, a.set_name)
    trig = os.path.join(HERE, "derived", "%s.trig" % a.set_name)
    if not os.path.isfile(trig):
        raise SystemExit("%s not found: run provenance/materialize.py --set %s first" % (trig, a.set_name))

    store = ox.Store()
    store.bulk_load(path=os.path.join(data_dir, "graph.nt"), format=ox.RdfFormat.N_TRIPLES)
    store.bulk_load(path=os.path.join(data_dir, "hidden.nt"), format=ox.RdfFormat.N_TRIPLES,
                    to_graph=ox.NamedNode(config.EX + "wikidata-hidden"))
    store.bulk_load(path=trig, format=ox.RdfFormat.TRIG)
    graphs = sorted(g.value for g in store.named_graphs())
    print("default graph: %d triples | named graphs: %s" % (
        len(list(store.quads_for_pattern(None, None, None, ox.DefaultGraph()))), ", ".join(g.rsplit("/", 1)[-1] for g in graphs)))

    out_dir = os.path.join(HERE, "results", a.set_name)
    os.makedirs(out_dir, exist_ok=True)
    results = {}
    for path in sorted(glob.glob(os.path.join(HERE, "queries", "*.rq"))):
        name = os.path.splitext(os.path.basename(path))[0]
        cols, rows = run(store, path)
        results[name] = (cols, rows)
        with open(os.path.join(out_dir, name + ".csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
        print("%-30s %6d rows" % (name, len(rows)))

    # ---- the numbers of the summary ----
    derived_jp = {r[0] for r in results["q1_derived_then_asserted"][1]}
    asserted_jp = {r[0] for r in results["q1_asserted_restriction"][1]}
    conf = results["q2_confident_with_evidence"][1]
    c_cols = results["q2_confident_with_evidence"][0]
    same, other = c_cols.index("assertedSame"), c_cols.index("assertedOther")
    n_same = sum(1 for r in conf if r[same] == "true")
    n_other = sum(1 for r in conf if r[other] == "true")
    series = results["q2_series_vs_wikidata"][1]
    s_same = sum(1 for r in series if r[-1] == "true")
    sep = results["q3_separability"][1]
    lines = [
        "# Provenance queries, %s set" % a.set_name, "",
        "Written by `provenance/run_queries.py` from `provenance/derived/%s.trig`." % a.set_name, "",
        "## Mixed query 1: derived developer, then asserted country", "",
        "| Games whose developer is based in Japan | Games |", "|---|---|",
        "| through the model-derived developer (`q1_derived_then_asserted`) | %d |" % len(derived_jp),
        "| through the asserted developer, the common Q3 restriction (`q1_asserted_restriction`) | %d |" % len(asserted_jp),
        "| both | %d |" % len(derived_jp & asserted_jp),
        "| derived only | %d |" % len(derived_jp - asserted_jp),
        "| asserted only | %d |" % len(asserted_jp - derived_jp), "",
        "## Mixed query 2: confident derived facts, with evidence, against Wikidata", "",
        "| Confident derived developers (score >= 0.9) | %d |" % len(conf), "|---|---|",
        "| Wikidata asserts the same developer | %d (%.1f%%) |" % (n_same, 100 * n_same / max(1, len(conf))),
        "| Wikidata asserts another developer, not this one | %d (%.1f%%) |" % (n_other, 100 * n_other / max(1, len(conf))),
        "| Wikidata asserts no developer | %d (%.1f%%) |" % (len(conf) - n_same - n_other,
                                                     100 * (len(conf) - n_same - n_other) / max(1, len(conf))), "",
        "| Derived series memberships (Q6) | %d |" % len(series), "|---|---|",
        "| Wikidata asserts them (P179, hidden) | %d |" % s_same, "",
        "## Separability (game -> developer)", "",
        "| View | Edges |", "|---|---|"] + ["| %s | %s |" % (v[2:], n) for v, n in sep] + [""]
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
