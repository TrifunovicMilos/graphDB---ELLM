#!/usr/bin/env python3
"""Relabel the group id everywhere it appears (e.g. from a placeholder to the assigned id). No model, no cache.

The group id is only a name in our files: run files (group_id, run_id, the run ids they reference,
the file names), the key folders of the own queries (keys/games/<set>/<id>-Q2/) and the default in
semops/config.py. Answers, call records and metrics do not contain it, so this is a pure relabelling:
the checker gives the same numbers before and after. The run ids in the experiment logs and result tables
(tau_experiments/, order_study/) are relabelled too; the gateway log itself keeps the old run ids.

    python tools/set_group_id.py --to gNN --dry-run   # list what would change
    python tools/set_group_id.py --to gNN             # do it
    python tools/set_group_id.py --to gNN --check     # do it, then run the checker (SEMOPS_CHECKER_PATH)

Then: update the group id lines of docs/m2-note.md by hand, run the checker if you did not use
--check, and commit everything (git add -A runs keys semops/config.py results.csv and the docs).
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUP_RE = re.compile(r"^g\d{2}$")
# documents whose run ids and key paths follow the files (historical logs and experiments are left alone)
DOCS = ["README.md", "docs/reproduce.md", "docs/m2-note.md", "docs/m1-design-note.md", "docs/work-split.md",
        "analysis/q1-errors.md", "analysis/q5-matching.md", "o1_cascade/README.md", "o1_cascade/calibration_dev_q1.md",
        "o1_cascade/calibrate.py", "own_queries/summary.md", "order_study/results_dev_gateway.csv",
        "order_study/results_dev_fake.csv", "order_study/results_eval_fake.csv", "tau_experiments/results.csv"]
LOG_DIRS = ["tau_experiments/logs"]          # experiment logs: run ids inside, and in the file names


def relabel(text, old, new):
    """"<old>" -> "<new>" and the run-id prefix <old>- -> <new>- (after a quote, slash, space, comma, = or :)."""
    text = text.replace('"%s"' % old, '"%s"' % new)
    return re.sub(r'(?<=["/\s`(,=:\'])%s-' % old, new + "-", text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", required=True, help='the new group id, "g" + two digits, e.g. g06')
    current = re.search(r'SEMOPS_GROUP_ID", "(g\d{2})"', open(os.path.join(ROOT, "semops", "config.py"), encoding="utf-8").read())
    ap.add_argument("--from", dest="old", default=current.group(1) if current else None,
                    help="the current id (default: the one in semops/config.py)")
    ap.add_argument("--dry-run", action="store_true", help="only list what would change")
    ap.add_argument("--check", action="store_true", help="run the course checker afterwards and write results.csv")
    a = ap.parse_args()
    if not GROUP_RE.match(a.to) or not GROUP_RE.match(a.old):
        sys.exit('group ids must be "g" followed by two digits (the course checker rejects anything else)')
    if a.to == a.old:
        sys.exit("nothing to do")
    changes = []

    # 1. run files: content first, then the file and folder names
    for base, dirs, files in os.walk(os.path.join(ROOT, "runs")):
        for name in files:
            if name.endswith(".json"):
                path = os.path.join(base, name)
                text = open(path, encoding="utf-8", newline="").read()
                new_text = relabel(text, a.old, a.to)
                if new_text != text:
                    doc = json.loads(new_text)                     # still valid JSON
                    assert doc["run"]["group_id"] == a.to, path
                    changes.append(("edit", path))
                    if not a.dry_run:
                        open(path, "w", encoding="utf-8", newline="").write(new_text)
    for base, dirs, files in os.walk(os.path.join(ROOT, "runs"), topdown=False):
        for name in files + dirs:
            if name.startswith(a.old + "-"):
                src = os.path.join(base, name)
                dst = os.path.join(base, a.to + name[len(a.old):])
                changes.append(("rename", "%s -> %s" % (src, dst)))
                if not a.dry_run:
                    os.rename(src, dst)

    # 2. key folders of the own queries: keys/games/<set>/<old>-Q2 -> <new>-Q2
    keys = os.path.join(ROOT, "keys")
    for base, dirs, files in os.walk(keys, topdown=False):
        for name in dirs:
            if name.startswith(a.old + "-"):
                src = os.path.join(base, name)
                dst = os.path.join(base, a.to + name[len(a.old):])
                changes.append(("rename", "%s -> %s" % (src, dst)))
                if not a.dry_run:
                    os.rename(src, dst)

    # 3. the default in semops/config.py
    cfg = os.path.join(ROOT, "semops", "config.py")
    text = open(cfg, encoding="utf-8").read()
    new_text = text.replace('os.environ.get("SEMOPS_GROUP_ID", "%s")' % a.old, 'os.environ.get("SEMOPS_GROUP_ID", "%s")' % a.to)
    if new_text != text:
        changes.append(("edit", cfg))
        if not a.dry_run:
            open(cfg, "w", encoding="utf-8").write(new_text)

    # 4. run ids and key paths quoted in the documents
    for rel in DOCS:
        path = os.path.join(ROOT, rel)
        if os.path.isfile(path):
            text = open(path, encoding="utf-8", newline="").read()
            new_text = relabel(text, a.old, a.to)
            if new_text != text:
                changes.append(("edit", path))
                if not a.dry_run:
                    open(path, "w", encoding="utf-8", newline="").write(new_text)

    # 5. experiment logs: content, then file names
    for rel in LOG_DIRS:
        folder = os.path.join(ROOT, rel)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            text = open(path, encoding="utf-8", newline="").read()
            new_text = relabel(text, a.old, a.to)
            if new_text != text:
                changes.append(("edit", path))
                if not a.dry_run:
                    open(path, "w", encoding="utf-8", newline="").write(new_text)
            if name.startswith(a.old + "-"):
                dst = os.path.join(folder, a.to + name[len(a.old):])
                changes.append(("rename", "%s -> %s" % (path, dst)))
                if not a.dry_run:
                    os.rename(path, dst)

    for kind, what in changes:
        print("%-7s %s" % (kind, os.path.relpath(what, ROOT) if kind == "edit" else what.replace(ROOT + os.sep, "")))
    print("\n%d change(s)%s." % (len(changes), " (dry run, nothing written)" if a.dry_run else ""))
    if a.dry_run:
        return
    print("Next: update the group id lines of docs/m2-note.md by hand, then commit.")
    if a.check:
        checker = os.environ.get("SEMOPS_CHECKER_PATH")
        if not checker:
            sys.exit("--check needs SEMOPS_CHECKER_PATH (the absolute path of semops_check.py)")
        data = os.environ.get("GAMES_DATA", os.path.join(ROOT, "data", "games"))
        sys.exit(subprocess.call([sys.executable, checker, ROOT, "--data", "games=" + data,
                                  "--results", os.path.join(ROOT, "results.csv")]))


if __name__ == "__main__":
    main()
