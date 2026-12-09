#!/usr/bin/env python3
"""Replace the placeholder group id (g00) with the real one, everywhere it appears. No model, no cache.

The group id is only a name in our files: run files (group_id, run_id, the run ids they reference,
the file names), the key folders of the own queries (keys/games/<set>/g00-Q2/) and the default in
semops/config.py. Answers, call records and metrics do not contain it, so this is a pure relabelling:
the checker gives the same numbers before and after. The gateway log keeps the old run ids.

    python tools/set_group_id.py --to g07 --dry-run   # list what would change
    python tools/set_group_id.py --to g07             # do it
    python tools/set_group_id.py --to g07 --check     # do it, then run the checker (SEMOPS_CHECKER_PATH)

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
DOCS = ["README.md", "docs/reproduce.md", "docs/m2-note.md", "analysis/q1-errors.md", "analysis/q5-matching.md",
        "o1_cascade/README.md", "o1_cascade/calibration_dev_q1.md", "own_queries/summary.md"]


def relabel(text, old, new):
    """"g00" -> "g07" and the run-id prefix g00- -> g07- (after a quote, a slash or a space)."""
    text = text.replace('"%s"' % old, '"%s"' % new)
    return re.sub(r'(?<=["/\s`(])%s-' % old, new + "-", text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--to", required=True, help='the real group id, "g" + two digits, e.g. g07')
    ap.add_argument("--from", dest="old", default="g00", help="the current id (default g00)")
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
                text = open(path, encoding="utf-8").read()
                new_text = relabel(text, a.old, a.to)
                if new_text != text:
                    doc = json.loads(new_text)                     # still valid JSON
                    assert doc["run"]["group_id"] == a.to, path
                    changes.append(("edit", path))
                    if not a.dry_run:
                        open(path, "w", encoding="utf-8").write(new_text)
    for base, dirs, files in os.walk(os.path.join(ROOT, "runs"), topdown=False):
        for name in files + dirs:
            if name.startswith(a.old + "-"):
                src = os.path.join(base, name)
                dst = os.path.join(base, a.to + name[len(a.old):])
                changes.append(("rename", "%s -> %s" % (src, dst)))
                if not a.dry_run:
                    os.rename(src, dst)

    # 2. key folders of the own queries: keys/games/<set>/g00-Q2 -> g07-Q2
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
            text = open(path, encoding="utf-8").read()
            new_text = relabel(text, a.old, a.to)
            if new_text != text:
                changes.append(("edit", path))
                if not a.dry_run:
                    open(path, "w", encoding="utf-8").write(new_text)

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
