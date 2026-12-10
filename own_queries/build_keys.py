"""Answer keys of our own queries (M2): key.json for dev and eval, positive rates, leakage check.

Each own query lives in own_queries/<type>/, type Q1, Q2, Q3, Q4, Q6, Q8 (Q7 optional); start by
copying the folder of the same type from own_queries/selftest/:
    query.json  the question, the language expression (criterion), the label set (Q4 type), the
                leak terms (words that would state the answer in the text), the hidden property whose
                values the key expands ("hidden_property", e.g. "P136") and the value it expands to
                ("expands", e.g. "Q868217"; a Q4 type uses its labels), both optional, and notes
    key.rq      the answer-key query, run on the visible AND the hidden statements (graph.nt + hidden.nt),
                with the hierarchical expansion (wdt:P279|wdt:P361)* where it applies. Columns, in order:
                filter types (Q1-Q3) ?entity; Q4 ?entity ?label (one row per true label, the label as an
                item); joins (Q6, Q7) ?left ?right; Q8 ?entity ?group
    inputs.rq   optional, Q3 type: the structural restriction alone (one column, ?entity, one row per
                solution, no DISTINCT), so that the positive rate and the keyword baseline are computed
                inside the restriction and the duplicate rows are counted

Usage, from the project folder:
    python own_queries/build_keys.py              # all own queries: keys for dev and eval, summary, leakage files
    python own_queries/build_keys.py --only Q2 Q4
    python own_queries/build_keys.py --selftest   # rebuilds the COMMON keys from selftest/ and compares with gt/

Writes keys/games/<set>/<group>-<type>/key.json (the layout the checker reads; the group id comes from
semops/config.py; rebuild if it changes), own_queries/summary.md, and for every query
own_queries/<type>/leakage_eval.md with the text (tau) of 20 random positives of the evaluation set, to
read by hand. When SEMOPS_CHECKER_PATH is set, every key.json is validated with the course checker.
Positive rate and leakage check are reported on the evaluation set; the queries are designed on dev.
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pyoxigraph as ox  # noqa: E402

from semops import config, prompts, runfiles  # noqa: E402

TYPES = {"Q1": "filter", "Q2": "filter", "Q3": "filter", "Q4": "classify", "Q6": "join", "Q7": "join", "Q8": "count"}
VARS = {"filter": ["entity"], "classify": ["entity", "label"], "join": ["left", "right"], "count": ["entity", "group"]}
XSD_INTEGER = "http://www.w3.org/2001/XMLSchema#integer"


def read_set(data_dir):
    """Everything a set needs: the store with the hidden statements, the set members, the texts."""
    store = ox.Store()
    for name in ("graph.nt", "hidden.nt"):
        store.bulk_load(path=os.path.join(data_dir, name), format=ox.RdfFormat.N_TRIPLES)
    members = {}
    with open(os.path.join(data_dir, "sets.csv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            members.setdefault(r["set_id"], set()).add(r["qid"])
    with open(os.path.join(data_dir, "entities.csv"), encoding="utf-8", newline="") as f:
        entities = {r["qid"]: r for r in csv.DictReader(f)}
    with open(os.path.join(data_dir, "labels.csv"), encoding="utf-8", newline="") as f:
        labels = {r["qid"]: r["label"] for r in csv.DictReader(f)}
    parents = defaultdict(set)
    with open(os.path.join(data_dir, "hierarchy.csv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["property"] in ("P279", "P361"):
                parents[r["child"]].add(r["parent"])
    statements = {}
    for name, part in (("statements.csv", "visible"), ("hidden_statements.csv", "hidden")):
        by_entity = defaultdict(lambda: defaultdict(set))
        with open(os.path.join(data_dir, name), encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                by_entity[r["qid"]][r["property"]].add(r["value"])
        statements[part] = by_entity
    return {"store": store, "sets": members, "entities": entities, "labels": labels, "dir": data_dir,
            "visible": statements["visible"], "hidden": statements["hidden"], "parents": parents}


def term_value(term):
    """An IRI of Wikidata -> its Q-id; any other term -> its value."""
    v = term.value
    return v[len(config.WD):] if isinstance(term, ox.NamedNode) and v.startswith(config.WD) else v


def run_key(data, text, kind, qtype):
    """The rows of the key query, positionally mapped to VARS[kind] and kept inside the input set."""
    result = data["store"].query(text)
    names = [v.value for v in result.variables]
    if len(names) != len(VARS[kind]):
        raise SystemExit("the key query returns %d column(s) %s; a %s key needs %d: %s"
                         % (len(names), names, kind, len(VARS[kind]), ", ".join(VARS[kind])))
    rows = set()
    for r in result:
        vals = tuple(term_value(r[n]) if r[n] is not None else None for n in names)
        if None not in vals:
            rows.add(vals)
    S = data["sets"]
    if kind == "join":
        side = "q6" if qtype == "Q6" else "q7"
        left, right = S.get(side + "_left", set()), S.get(side + "_right", set())
        kept = {x for x in rows if x[0] in left and x[1] in right}
    else:
        kept = {x for x in rows if x[0] in S.get("main", set())}
    return kept, len(rows) - len(kept)


def run_inputs(data, text):
    """The restriction of a Q3-type query: (its main-set entities, its number of solution rows)."""
    result = data["store"].query(text)
    name = result.variables[0].value
    entities, n_rows = set(), 0
    for r in result:
        if r[name] is not None:
            n_rows += 1
            entities.add(term_value(r[name]))
    return entities & data["sets"].get("main", set()), n_rows


def stems(label):
    """A value's label and its stem without 'video game' / 'game': the words that would name it."""
    label = label.lower()
    out = {label}
    for suffix in (" video game", " game"):
        if label.endswith(suffix) and len(label) - len(suffix) > 3:
            out.add(label[: -len(suffix)])
    return out


def ancestors(data, v):
    """The values above v through subclass of / part of (the hierarchy edges of the slice)."""
    seen, todo = set(), [v]
    while todo:
        for p in data["parents"].get(todo.pop(), ()):
            if p not in seen:
                seen.add(p)
                todo.append(p)
    return seen


def expansion(data, kind, rows, prop, targets=None):
    """What the hierarchy expansion brings in: the direct values of the hidden property through which the
    positives reach the expanded value (`targets`; a classification uses its labels). Without targets, all
    the direct values of the positives. A Counter for a filter or a count, {label: Counter} for a
    classification, None for a join."""
    if not prop or kind == "join":
        return None

    def via(e, goal):
        values = data["hidden"][e].get(prop, set())
        if not goal:
            return values
        return {v for v in values if ({v} | ancestors(data, v)) & goal}
    if kind == "classify":
        per = defaultdict(Counter)
        for e, label in rows:
            per[label].update(via(e, {label}))
        return per
    return Counter(v for e in {r[0] for r in rows} for v in via(e, set(targets or ())))


def key_document(kind, rows):
    """The key as a result set of the SPARQL 1.1 Query Results JSON Format (the checker's format)."""
    def entity(q):
        return {"type": "uri", "value": config.WD + q}

    def group(g):
        is_int = re.fullmatch(r"-?\d+", str(g)) is not None
        return {"type": "literal", "value": str(g), **({"datatype": XSD_INTEGER} if is_int else {})}
    names = VARS[kind]
    bindings = []
    for row in sorted(rows):
        b = {names[0]: entity(row[0])}
        if kind in ("classify", "join"):
            b[names[1]] = entity(row[1])
        elif kind == "count":
            b[names[1]] = group(row[1])
        bindings.append(b)
    return {"head": {"vars": names}, "results": {"bindings": bindings}}


def write_key(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ['{"head": %s, "results": {"bindings": [' % json.dumps(doc["head"])]
    b = doc["results"]["bindings"]
    lines += ["  " + json.dumps(x, ensure_ascii=False) + ("," if i < len(b) - 1 else "") for i, x in enumerate(b)]
    lines.append("]}}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def validate(path, kind):
    """Problems the course checker finds in a key.json, or None when the checker is not available."""
    try:
        checker = runfiles.load_checker()
    except RuntimeError:
        return None
    problems = []
    checker.read_key_file(path, kind, problems)
    return ["%s: %s" % p for p in problems]


def ranked(counter, data, n=None):
    """Counter items by count, ties by label: most_common() keeps the order of a set, which changes with
    Python's string hashing from run to run, so the files would reshuffle at every rebuild."""
    items = sorted(counter.items(), key=lambda vc: (-vc[1], str(data["labels"].get(vc[0], vc[0]))))
    return items[:n] if n is not None else items


def contains(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase.lower()) + r"(?!\w)", text.lower()) is not None


def tau_of(data, q):
    e = data["entities"][q]
    return prompts.tau(config.DEFAULT_TAU, e["label"], e["description_screened"], e["lead"])


def stats(data, kind, qtype, rows, terms, prop=None, restriction=None, targets=None):
    """Positive rate and the text checks of one key on one set (a dict of printable values).
    `restriction` = (entities, rows) of a Q3-type query: the rate and the baseline are computed inside it."""
    S, out = data["sets"], {}
    if kind == "join":
        side = "q6" if qtype == "Q6" else "q7"
        n_left, n_right = len(S.get(side + "_left", ())), len(S.get(side + "_right", ()))
        out["key"] = "%d pairs" % len(rows)
        out["rate"] = "%d of %d left entities have a partner; %.2f%% of the %d pairs" % (
            len({l for l, _ in rows}), n_left, 100 * len(rows) / (n_left * n_right), n_left * n_right)
        cue = sum(1 for l, r in rows if contains(data["entities"][l]["label"], data["labels"].get(r, r)))
        out["text"] = "%d of %d true pairs: the left label contains the right label" % (cue, len(rows))
        if prop:
            named = 0
            for l, r in rows:
                values = data["visible"][r].get(prop, set()) | data["hidden"][r].get(prop, set())
                words = set().union(*(stems(data["labels"].get(v, v)) for v in values)) if values else set()
                named += any(contains(tau_of(data, l), w) for w in words)
            out["text"] += "; in %d (%.0f%%) the left text names a %s value of the right entity" % (
                named, 100 * named / len(rows) if rows else 0, prop)
        return out
    inputs = S.get("main", set())
    if restriction is not None:
        inputs, n_rows = restriction
        out["restriction"] = "%d of %d main-set entities (%.1f%%), in %d rows" % (
            len(inputs), len(S.get("main", ())), 100 * len(inputs) / len(S.get("main", ())), n_rows)
    positives = {r[0] for r in rows}
    out["key"] = "%d entities" % len(positives)
    if kind == "classify":
        per = Counter(l for _, l in rows)
        single = sum(1 for e, n in Counter(e for e, _ in rows).items() if n == 1)
        out["rate"] = "%d of %d inputs have a label in L (%d single-label); %s" % (
            len(positives), len(inputs), single,
            ", ".join("%s %d" % (data["labels"].get(l, l), n) for l, n in ranked(per, data)))
    elif kind == "count":
        per = Counter(g for _, g in rows)
        out["rate"] = "%.1f%% of %d positive; per group: %s" % (
            100 * len(positives) / len(inputs), len(inputs), ", ".join("%s %d" % (g, per[g]) for g in sorted(per)))
    else:
        out["rate"] = "%.1f%% (%d of %d%s)" % (100 * len(positives) / len(inputs), len(positives), len(inputs),
                                              " inside the restriction" if restriction is not None else "")
    if terms:
        hit = {q for q in inputs if any(contains(tau_of(data, q), t) for t in terms)}
        tp = len(hit & positives)
        out["text"] = "keyword baseline on tau: recall %.2f, precision %.2f (%d positives and %d negatives name a leak term)" % (
            tp / len(positives) if positives else 0, tp / len(hit) if hit else 0, tp, len(hit - positives))
    else:
        out["text"] = "no leak terms given"
    exp = expansion(data, kind, rows, prop, targets)
    if exp is not None:
        def top(counter, n=8):
            return ", ".join("%s %d" % (data["labels"].get(v, v), c) for v, c in ranked(counter, data, n))
        out["expansion"] = ("; ".join("%s: %s" % (data["labels"].get(l, l), top(c, 5)) for l, c in sorted(exp.items()))
                            if kind == "classify" else top(exp))
    return out


def leakage_file(path, data, kind, rows, d, terms):
    """The tau of 20 random positives (seed 42) of the evaluation set, to read by hand, after what the
    hierarchy expansion brings in (to check by hand too, as the slides ask)."""
    rng = random.Random(42)
    items = sorted(rows)
    sample = rng.sample(items, min(20, len(items)))
    lines = ["# Leakage check, %s: %s" % (d["type"], d["question"]), "",
             "Evaluation set, tau %s (the frozen text), 20 random positives (seed 42). Read each text: if it "
             "states the answer, the query measures string matching. Leak terms: %s." % (
                 config.DEFAULT_TAU, ", ".join(terms) or "none"), ""]
    targets = d.get("expands")
    exp = expansion(data, kind, rows, d.get("hidden_property"), [targets] if isinstance(targets, str) else targets)
    if exp is not None:
        lines += ["## What the hierarchy expansion brings in", "",
                  "The direct values of %s through which the positives (eval) enter the key%s. Decide whether each "
                  "one belongs, and write the decision in query.json (notes)." % (
                      d.get("hidden_property"), "" if (targets or kind == "classify") else
                      " (no `expands` in query.json: all their direct values)"), ""]
        groups = sorted(exp.items()) if kind == "classify" else [(None, exp)]
        for label, counter in groups:
            if label is not None:
                lines += ["**%s**" % data["labels"].get(label, label), ""]
            lines += ["- %s: %d" % (data["labels"].get(v, v), c) for v, c in ranked(counter, data)] + [""]
        lines += ["## 20 positives", ""]
    for row in sample:
        q = row[0]
        hits = [t for t in terms if contains(tau_of(data, q), t)]
        extra = ""
        if kind == "join":
            extra = " ~ %s (%s)" % (data["labels"].get(row[1], row[1]), row[1])
        elif kind in ("classify", "count"):
            extra = " | %s" % (data["labels"].get(row[1], row[1]))
        lines += ["## %s (%s)%s%s" % (data["entities"][q]["label"], q, extra,
                                       " | LEAK TERM: " + ", ".join(hits) if hits else ""), "", tau_of(data, q), ""]
        if kind == "join":
            lines += ["Right: " + tau_of(data, row[1]), ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def read_definition(folder):
    with open(os.path.join(folder, "query.json"), encoding="utf-8") as f:
        d = json.load(f)
    with open(os.path.join(folder, "key.rq"), encoding="utf-8") as f:
        d["key_query"] = f.read()
    if os.path.isfile(os.path.join(folder, "inputs.rq")):
        with open(os.path.join(folder, "inputs.rq"), encoding="utf-8") as f:
            d["inputs_query"] = f.read()
    d["type"] = d.get("type") or os.path.basename(folder)
    if d["type"] not in TYPES:
        raise SystemExit("%s: type %s is not one of %s (Q5 is not an own-query type)" % (folder, d["type"], ", ".join(TYPES)))
    for field in ("question", "language_expression"):
        if not str(d.get(field, "")).strip():
            raise SystemExit("%s: query.json needs a non-empty %s" % (folder, field))
    if d["type"] == "Q4" and not 5 <= len(d.get("labels") or {}) <= 8:
        print("WARNING %s: a Q4-type query classifies over 5 to 8 labels; query.json has %d" % (folder, len(d.get("labels") or {})))
    return d


def compare_with_gt(data, qtype, rows):
    """Self-test: the rebuilt key of a COMMON query against gt/<type>.csv. Returns a list of differences."""
    with open(os.path.join(data["dir"], "gt", qtype.lower() + ".csv"), encoding="utf-8") as f:
        gt = list(csv.DictReader(f))
    kind = TYPES[qtype]
    if kind == "filter":
        want, have = {r["qid"] for r in gt if r["path"] == "1"}, {r[0] for r in rows}
    elif kind == "classify":
        want = {(r["qid"], l.rsplit("/", 1)[-1]) for r in gt for l in r["labels"].split("|")}
        have = set(rows)
    elif kind == "join":
        want, have = {(r["left"], r["right"]) for r in gt}, set(rows)
    else:
        want = {(str(int(r["decade"])), int(r["positives"])) for r in gt if int(r["positives"]) > 0}
        have = set(Counter(str(g) for _, g in rows).items())
    return sorted(want - have)[:5], sorted(have - want)[:5], len(want), len(have)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=sorted(TYPES), help="build only these types")
    ap.add_argument("--selftest", action="store_true", help="rebuild the common keys from selftest/ and compare with gt/")
    ap.add_argument("--data-root", default=os.path.join(ROOT, "data", "games"))
    a = ap.parse_args()

    base = os.path.join(HERE, "selftest") if a.selftest else HERE
    folders = [os.path.join(base, t) for t in sorted(TYPES)
               if os.path.isfile(os.path.join(base, t, "query.json")) and (not a.only or t in a.only)]
    if not folders:
        raise SystemExit("no own query defined yet: copy a folder of own_queries/selftest/ to own_queries/<type>/ "
                         "and edit query.json and key.rq (see own_queries/README.md)")
    defs = [read_definition(f) for f in folders]
    data = {s: read_set(os.path.join(a.data_root, s)) for s in ("dev", "eval")}
    keys_root = tempfile.mkdtemp(prefix="selftest-keys-") if a.selftest else ROOT
    failures, summary = 0, []
    for d, folder in zip(defs, folders):
        kind, qid = TYPES[d["type"]], "%s-%s" % (config.GROUP_ID, d["type"])
        terms = d.get("leak_terms") or []
        line = {"d": d}
        for s in ("dev", "eval"):
            rows, dropped = run_key(data[s], d["key_query"], kind, d["type"])
            path = os.path.join(keys_root, "keys", config.DOMAIN, s, qid, "key.json")
            write_key(path, key_document(kind, rows))
            problems = validate(path, kind)
            restriction = run_inputs(data[s], d["inputs_query"]) if d.get("inputs_query") else None
            targets = d.get("expands")
            line[s] = stats(data[s], kind, d["type"], rows, terms, d.get("hidden_property"), restriction,
                            [targets] if isinstance(targets, str) else targets)
            msg = "%s %-4s %-14s %-11s rows outside the input set dropped: %d | checker: %s" % (
                d["type"], s, qid, line[s]["key"], dropped,
                "not run (set SEMOPS_CHECKER_PATH)" if problems is None else ("ok" if not problems else "; ".join(problems)))
            print(msg)
            if a.selftest:
                missing, extra, n_want, n_have = compare_with_gt(data[s], d["type"], rows)
                ok = not missing and not extra
                failures += not ok
                print("   self-test vs gt/%s.csv: %s (%d expected, %d built)%s" % (
                    d["type"].lower(), "PASS" if ok else "FAIL", n_want, n_have,
                    "" if ok else " missing %s extra %s" % (missing, extra)))
            if s == "eval" and not a.selftest:
                leakage_file(os.path.join(folder, "leakage_eval.md"), data[s], kind, rows, d, terms)
        summary.append(line)

    if a.selftest:
        print("\nself-test: %s (keys written to %s, not to keys/)" % ("all PASS" if not failures else "%d FAIL" % failures, keys_root))
        sys.exit(1 if failures else 0)
    lines = ["# Own queries: answer keys, positive rates and leakage checks", "",
             "Group id `%s` (from semops/config.py). Built by `own_queries/build_keys.py` "
             "on %s. Keys: `keys/%s/<set>/%s-<type>/key.json`. Positive rate and leakage check on the evaluation set; "
             "the 20 positives to read are in `own_queries/<type>/leakage_eval.md`."
             % (config.GROUP_ID, time.strftime("%Y-%m-%d %H:%M"), config.DOMAIN, config.GROUP_ID), ""]
    for line in summary:
        d = line["d"]
        lines += ["## %s-%s: %s" % (config.GROUP_ID, d["type"], d["question"]), "",
                  "- Operator and criterion: %s, `%s`" % (TYPES[d["type"]], d["language_expression"]),
                  "- Key: dev %s, eval %s" % (line["dev"]["key"], line["eval"]["key"]),
                  "- Positive rate (eval): %s" % line["eval"]["rate"],
                  "- Text check (eval): %s" % line["eval"]["text"]]
        if "restriction" in line["eval"]:
            lines.append("- Restriction: dev %s; eval %s" % (line["dev"]["restriction"], line["eval"]["restriction"]))
        if "expansion" in line["eval"]:
            lines.append("- What the expansion brings in (eval, direct values): %s" % line["eval"]["expansion"])
        if d.get("notes"):
            lines.append("- Notes: %s" % d["notes"])
        lines.append("")
    with open(os.path.join(HERE, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\nwritten: own_queries/summary.md, keys/ and own_queries/<type>/leakage_eval.md")


if __name__ == "__main__":
    main()
