"""Blocking probe for Q7 on dev: how many true pairs survive when each game keeps its k nearest series.

No LLM call. The embeddings come from the gateway (local/bge-small-en-v1.5, price 0) under their own run id,
so they never mix with the calls of a run; the runs then find them in the cache. It measures, for k = 1..30,
the blocking recall of every text variant of semops/blocking.py (tau, label, tau-query), each alone and with
the name rule, and chooses the plan of the runs from dev only:
  variant  the one with the highest recall at k = 10 (ties: fewer candidates, then the simpler variant)
  k        the smallest k whose recall is within 0.005 of that variant's recall at k = 10, and at least the
           largest number of series one dev game has. Top-k keeps at most k series per game, so a smaller k
           would drop by construction the second series of the games that have two. The dev key of Q7 has one
           series per game and cannot show this; the hidden Wikidata statements of dev can: the keys of Q6 and
           Q7 are statements of P179 ("part of the series"), and 11 of the 546 dev games with one have two.
Writes q7_blocking/probe_dev.csv and q7_blocking/probe_dev.png, and prints the run commands.

Run from the project folder, with the gateway running:
  python q7_blocking/probe.py
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from semops import blocking, config, engine, metrics  # noqa: E402
from semops.gateway import Gateway  # noqa: E402

TOLERANCE = 0.005      # recall that k* may give up against k = 10
SERIES_PROPERTY = "P179"   # "part of the series": the keys of Q6 and Q7 are statements of it
VARIANTS = [(mode, names) for names in (False, True) for mode in blocking.TEXT_MODES]


def name(mode, names):
    return mode + (" + names" if names else "")


def max_series_per_game(data_dir):
    """The largest number of series one game has in the hidden Wikidata statements of a set (hidden.nt)."""
    prefix = "<http://www.wikidata.org/entity/"
    marker = " <http://www.wikidata.org/prop/direct/%s> " % SERIES_PROPERTY
    counts = {}
    with open(os.path.join(data_dir, "hidden.nt"), encoding="utf-8") as f:
        for line in f:
            if marker in line and line.startswith(prefix):
                game = line.split(" ", 1)[0]
                counts[game] = counts.get(game, 0) + 1
    return max(counts.values()) if counts else 1, len(counts), sum(1 for v in counts.values() if v > 1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--set", dest="set_name", default="dev", choices=["dev"], help="calibration uses dev only")
    p.add_argument("--data-root", default="data/games")
    p.add_argument("--llm", choices=["gateway", "fake"], default="gateway", help="fake: hashed trigrams, a test")
    p.add_argument("--embedding-model", default="local/bge-small-en-v1.5")
    p.add_argument("--run-id", default="%s-dev-q7-blocking-probe" % config.GROUP_ID)
    p.add_argument("--kmax", type=int, default=30)
    p.add_argument("--out-dir", default="q7_blocking")
    a = p.parse_args()

    data_dir = os.path.join(a.data_root, a.set_name)
    store = engine.load_graph(os.path.join(data_dir, "graph.nt"), config.DEFAULT_TAU)
    left, right = engine.set_members(store, "q7_left"), engine.set_members(store, "q7_right")
    gold = metrics.read_pairs(os.path.join(data_dir, "gt", "q7.csv"))
    entities = blocking.read_entities(data_dir, config.DEFAULT_TAU)
    if a.llm == "gateway":
        gw = Gateway(a.embedding_model, a.run_id, namespace="%s-tau%s" % (config.CACHE_NAMESPACE, config.DEFAULT_TAU))
        embed_fn = lambda items: gw.embed(items, a.embedding_model)  # noqa: E731
    else:
        embed_fn = blocking.fake_embed
    print("dev: %d games x %d series, %d true pairs | embeddings: %s (%s)"
          % (len(left), len(right), len(gold), a.embedding_model if a.llm == "gateway" else "fake", a.llm))

    ranks = {}
    for mode in blocking.TEXT_MODES:
        lv = blocking.embed(embed_fn, blocking.texts(entities, left, mode, "left"))
        rv = blocking.embed(embed_fn, blocking.texts(entities, right, mode, "right"))
        ranks[mode] = blocking.ranking(lv, rv)
    extra = blocking.name_matches([entities[c][0] for c in left], [entities[c][0] for c in right])
    names_only = blocking.candidates(left, right, [[] for _ in left], 0, extra)
    print("name rule alone: %d pairs, recall %.3f" % (len(names_only), len(names_only & gold) / len(gold)))

    rows, curve = [], {}
    for mode, names in VARIANTS:
        for k in range(1, a.kmax + 1):
            c = blocking.candidates(left, right, ranks[mode], k, extra if names else ())
            kept = len(c & gold)
            rows.append({"variant": name(mode, names), "k": k, "candidates": len(c),
                         "candidates_per_game": round(len(c) / len(left), 2), "true_kept": kept,
                         "recall": round(kept / len(gold), 4)})
            curve[(mode, names, k)] = (len(c), kept / len(gold))
    os.makedirs(a.out_dir, exist_ok=True)
    csv_path = os.path.join(a.out_dir, "probe_%s.csv" % a.set_name)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    shown = [k for k in (1, 2, 3, 4, 5, 7, 10, 15, 20, 30) if k <= a.kmax]
    print("\nblocking recall on dev (candidates at k = 10 in brackets)")
    print("%-18s" % "variant" + "".join("%7s" % ("k=%d" % k) for k in shown))
    for mode, names in VARIANTS:
        print("%-18s" % name(mode, names) + "".join("%7.3f" % curve[(mode, names, k)][1] for k in shown)
              + "   [%d]" % curve[(mode, names, 10)][0])

    order = {v: i for i, v in enumerate(VARIANTS)}
    best = max(VARIANTS, key=lambda v: (curve[(v[0], v[1], 10)][1], -curve[(v[0], v[1], 10)][0], -order[v]))
    r10 = curve[(best[0], best[1], 10)][1]
    k_tol = min(k for k in range(1, 11) if curve[(best[0], best[1], k)][1] >= r10 - TOLERANCE)
    k_min, n_games, n_multi = max_series_per_game(data_dir)
    k_star = max(k_tol, k_min)
    print("\nsmallest k within %.3f of k = 10: %d | series per game in the hidden dev statements: at most %d "
          "(%d of %d games have more than one) | k = max of the two" % (TOLERANCE, k_tol, k_min, n_multi, n_games))
    n_star, r_star = curve[(best[0], best[1], k_star)]
    print("\nchosen on dev: variant %s, k = %d: recall %.3f with %d candidates (k = 10: %.3f with %d)"
          % (name(*best), k_star, r_star, n_star, r10, curve[(best[0], best[1], 10)][0]))
    flags = "--block-text %s%s" % (best[0], " --name-match" if best[1] else "")
    print("\nrun flags:", flags, "--k", k_star)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: no plot (the CSV has the numbers)")
        return
    colors = {"tau": "#257de0", "label": "#f47230", "tau-query": "#00b894"}
    ks = list(range(1, a.kmax + 1))
    fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=150)
    groups = {}            # variants with the same curve are drawn once, with one label naming them all
    for mode, names in VARIANTS:
        groups.setdefault(tuple(curve[(mode, names, k)][1] for k in ks), []).append((mode, names))
    for ys, members in groups.items():
        mode, names = members[0]
        ax.plot(ks, ys, color=colors[mode], linewidth=2, linestyle="--" if names else "-",
                label=" = ".join(name(*m) for m in members))
    ax.axvline(10, color="#9c9c9c", linewidth=1, linestyle=":")
    ax.text(10.3, 0.02, "k = 10 (course)", color="#666666", fontsize=8, transform=ax.get_xaxis_transform())
    ax.scatter([k_star], [r_star], s=60, color=colors[best[0]], edgecolor="white", linewidth=2, zorder=5)
    low = min(r["recall"] for r in rows)
    y_low = max(0.0, round(low - 0.08, 1))
    ax.annotate("chosen: %s, k = %d (recall %.3f)" % (name(*best), k_star, r_star), (k_star, r_star),
                xytext=(k_star + 1, r_star - 0.17 * (1.01 - y_low)), textcoords="data", fontsize=8,
                color="#191919", arrowprops=dict(arrowstyle="-", color="#9c9c9c", linewidth=0.8))
    ax.set_xlabel("k: series kept per game", color="#191919")
    ax.set_ylabel("blocking recall (true pairs kept)", color="#191919")
    ax.set_title("Q7 blocking on dev: %d games x %d series" % (len(left), len(right)), fontsize=10, color="#191919")
    ax.set_xlim(1, a.kmax)
    ax.set_ylim(y_low, 1.01)
    ax.grid(True, color="#efefef", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    png = os.path.join(a.out_dir, "probe_%s.png" % a.set_name)
    fig.savefig(png)
    print("written:", csv_path, png)


if __name__ == "__main__":
    main()
