"""One worker of a parallel Q7 run (run.py Q7 --workers N): evaluates a slice of the candidate pairs.

Why processes and not threads: Oxigraph keeps the Python interpreter lock while a query runs, so threads
wait for each other. Measured with a function that sleeps 0.2 s per row: 4 threads with 8 rows each took
8.1 s, the time of 32 rows one after the other. Each worker therefore is a process of its own: it loads the
graph, runs query/q7.rq on its slice of pairs with the same model, instructions, run id and cache namespace
as run.py, and writes the accepted pairs and its counters to a JSON file. The gateway log gets the calls of
all workers under the one run id, so the run file lists them all. The gateway allows 5 concurrent requests.

Started by pipelines.run_q7, never by hand:
  python -m semops.join_worker <job.json>
"""
import json
import sys

import pyoxigraph as ox

from . import config, engine, fake, operators, prompts
from .gateway import Gateway


def main(job_path):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    store = engine.load_graph(job["graph"], job["tau"])
    stats, gateway = operators.Stats(), None
    if job["llm"] == "fake":
        backend = fake.FakeBackend()
    else:
        gateway = Gateway(job["model"], job["run_id"], namespace=job["namespace"])
        backend = operators.GatewayBackend(gateway, {"join": prompts.INSTRUCTIONS["join"][job["instr"]]})
    functions = operators.make_functions(backend, stats, quiet=True)
    key = ox.NamedNode(config.EX + "sem_join")
    inner, total, tag = functions[key], len(job["pairs"]), job["worker"]

    def counted(*args):
        answer = inner(*args)
        if stats.calls % 100 == 0 or stats.calls == total:
            print("  [worker %d] %d/%d calls" % (tag, stats.calls, total), flush=True)
        return answer

    functions[key] = counted
    accepted = engine.run_pair_list(store, job["query_file"], functions, [tuple(p) for p in job["pairs"]])
    result = {"accepted": [[l, r, ll, rl] for (l, r), (ll, rl) in sorted(accepted.items())],
              "calls": stats.calls, "broken": stats.broken, "errors": stats.errors,
              "first_error": stats.first_error,
              "requests": gateway.requests if gateway else 0,
              "parse_failures": gateway.parse_failures if gateway else 0,
              "seconds": gateway.seconds if gateway else 0.0}
    with open(job["out"], "w", encoding="utf-8") as f:
        json.dump(result, f)
    return 1 if stats.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
