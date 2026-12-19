"""Fixed settings of the project. Change them here, nowhere else.

Environment variables override the defaults, so each teammate can keep a different
setup (for example another gateway log path) without editing the code.
"""
import os

# group id assigned by the course (group LLME), "g" + two digits as the checker requires.
GROUP_ID = os.environ.get("SEMOPS_GROUP_ID", "g06")
DOMAIN = "games"

# the local LLM gateway (see the gateway README). Start it with `start server`.
GATEWAY_URL = os.environ.get("SEMOPS_GATEWAY_URL", "http://127.0.0.1:8000")
# the gateway writes one JSON line per call here; run files are built from it
GATEWAY_LOG = os.environ.get("SEMOPS_GATEWAY_LOG", os.path.expanduser("~/llm-gateway/data/calls.jsonl"))
DEFAULT_MODEL = "local/qwen2.5:3b"      # public model name from the gateway's models.toml
CACHE_NAMESPACE = os.environ.get("SEMOPS_CACHE_NAMESPACE", "llme-v1")

# tau, the text of an entity (prompts.tau): frozen to variant A, label + lead cut at TAU_MAX_CHARS.
# Each variant has its own cache namespace, <CACHE_NAMESPACE>-tau<variant> (see run.py).
DEFAULT_TAU = "A"
TAU_MAX_CHARS = 1200

EX = "http://example.org/semop/"        # prefix of our predicates (ex:)
WD = "http://www.wikidata.org/entity/"  # prefix of Wikidata entities

# kind of operator of each common query, and the file with its default query
QUERY_KIND = {"Q1": "filter", "Q2": "filter", "Q3": "filter", "Q4": "classify",
              "Q5": "extract", "Q6": "join", "Q7": "join", "Q8": "count"}
# Q3's default is the reference plan (one call per distinct game, 259 on dev). The other two plans of
# the evaluation-order study are chosen with --query-file: query/q3_naive.rq (one call per row, 272)
# and query/q3_semantica_prima.rq (semantic filter on all 1,000 main-set games first).
QUERY_FILES = {"Q1": "query/q1.rq", "Q2": "query/q2.rq", "Q3": "query/q3_struttura_prima.rq",
               "Q4": "query/q4.rq", "Q5": "query/q5.rq", "Q6": "query/q6.rq", "Q7": "query/q7.rq"}
# The official Q3 runs are two, both with plan "ref" (as in the course's example run files): the structure-first
# reference (the file above, run live) and the semantic-first order replayed from a full Q1 run
# (run.py Q3 --source-run <Q1 run id>, no model calls). The checker compares their answers.
# The other shapes are for the evaluation-order study only (order_study/), never plan "ref".
Q3_ORDER = {"q3_struttura_prima.rq": "structural-first", "q3_naive.rq": "naive, one call per row",
            "q3_semantica_prima.rq": "semantic-first, live"}
# set of the data package that holds the inputs of each query (ex:inSet ex:set-<name>)
INPUT_SET = {"Q1": "main", "Q2": "main", "Q3": "main", "Q4": "q4_input", "Q5": "main", "Q8": "main"}

# the fixed criterion of each query (language expression). Q3 and Q8 use the one of Q1, Q7 the one of Q6.
LANGEX = {"Q1": "the game is a platformer", "Q2": "the game is a visual novel",
          "Q3": "the game is a platformer", "Q4": "the genre that describes the game best",
          "Q5": "the company that developed the game", "Q6": "the game is part of the series",
          "Q7": "the game is part of the series",
          "Q8": "the game is a platformer"}

# the 8 labels of Q4: code -> English name
LABELS = {
    "Q270948":  "action game",
    "Q23916":   "adventure video game",
    "Q744038":  "role-playing video game",
    "Q343568":  "action-adventure game",
    "Q54767":   "puzzle video game",
    "Q860750":  "racing video game",
    "Q185029":  "first-person shooter",
    "Q1044478": "shoot 'em up",
}
NAME_TO_QID = {name.lower(): qid for qid, name in LABELS.items()}
