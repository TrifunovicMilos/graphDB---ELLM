"""The O1 frontier of Q1 on dev and eval, read from the checker's results.csv. No model, no gateway.

    python o1_cascade/frontier_eval.py

Writes (re-running replaces them):
    o1_cascade/frontier_eval_q1.csv       one row per set and point: oracle share, agreement, F1, cost
    o1_cascade/frontier_dev_eval_q1.png   dev against eval (needs `pip install matplotlib`)

Run the course checker first, so that results.csv holds the reference and the O1 runs of both sets.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
POINTS = ["o1-90", "o1-96", "o1-99", "ref"]


def num(x):
    return float(x) if x not in ("", None) else None


def main():
    rows = {r["run_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "results.csv"), encoding="utf-8"))}
    out = []
    for s in ("dev", "eval"):
        ref = rows.get("g06-%s-q1-ref" % s)
        if ref is None:
            raise SystemExit("results.csv has no g06-%s-q1-ref: run the checker first" % s)
        ref_cost = num(ref["cost"])
        for p in POINTS:
            r = rows.get("g06-%s-q1-%s" % (s, p))
            if r is None:
                continue
            n = int(r["n_input_bindings"])
            frac = num(r["oracle_fraction"]) if p != "ref" else 1.0
            params = json.loads(r["plan_params"] or "{}")
            out.append({
                "set": s, "point": p, "run_id": r["run_id"],
                "theta_low": str(params.get("theta_low", "")), "theta_high": str(params.get("theta_high", "")),
                "inputs": n, "oracle_calls": round(frac * n), "oracle_share": round(frac, 4),
                "f1_ref": num(r["f1_ref"]) if p != "ref" else 1.0,
                "precision_ref": num(r["precision_ref"]) if p != "ref" else 1.0,
                "recall_ref": num(r["recall_ref"]) if p != "ref" else 1.0,
                "f1_gt": num(r["f1_gt"]), "precision_gt": num(r["precision_gt"]), "recall_gt": num(r["recall_gt"]),
                "cost_usd": num(r["cost"]), "cost_vs_ref": round(num(r["cost"]) / ref_cost - 1, 4),
                "cost_paid_usd": num(r.get("cost_paid")), "shipped": r.get("shipped", ""),
            })
    path = os.path.join(HERE, "frontier_eval_q1.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        for row in out:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()})
    print("wrote", os.path.relpath(path, ROOT))
    for row in out:
        print("%-4s %-6s oracle %5.1f%%  f1_ref %.3f  F1 %.3f  cost %.4f USD (%+.0f%%)" % (
            row["set"], row["point"], 100 * row["oracle_share"], row["f1_ref"], row["f1_gt"],
            row["cost_usd"], 100 * row["cost_vs_ref"]))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(matplotlib not installed: no plot; `pip install matplotlib` for frontier_dev_eval_q1.png)")
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for s, marker in (("dev", "o"), ("eval", "s")):
        pts = [r for r in out if r["set"] == s]
        x = [100 * r["oracle_share"] for r in pts]
        axes[0].plot(x, [r["f1_ref"] for r in pts], marker=marker, label=s)
        axes[1].plot(x, [r["f1_gt"] for r in pts], marker=marker, label=s)
        for r in pts:
            if r["point"] != "ref" and s == "dev":
                axes[0].annotate(r["point"].replace("o1-", "0."), (100 * r["oracle_share"], r["f1_ref"]),
                                 textcoords="offset points", xytext=(6, -12), fontsize=8)
    axes[0].set_ylabel("f1_ref (agreement with the reference)")
    axes[1].set_ylabel("F1 against the answer key")
    for ax in axes:
        ax.set_xlabel("games sent to the oracle (%)")
        ax.grid(alpha=0.3)
        ax.legend()
    fig.suptitle("O1 cascade on Q1: thresholds learned on dev, run once on eval")
    fig.tight_layout()
    png = os.path.join(HERE, "frontier_dev_eval_q1.png")
    fig.savefig(png, dpi=150)
    print("wrote", os.path.relpath(png, ROOT))


if __name__ == "__main__":
    main()
