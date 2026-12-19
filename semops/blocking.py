"""Blocking for the large join (Q7): which (game, series) pairs reach sem_join.

Q7 has 60,000 pairs on dev (200 games x 300 series) and 200,000 on eval (400 x 500). One model call per
pair, as in Q6, would cost about 10 USD and take about 25 hours on dev alone. Blocking keeps, for each game
on the left, the k series on the right whose embeddings are the most similar (exact cosine over all pairs,
no approximate index), and only those pairs go to the model. The embeddings come from the gateway
(local/bge-small-en-v1.5, price 0), so they are logged, cached and listed in the run file like every other call.

Text variants (q7_blocking/probe.py measures them on dev):
  tau        tau of both sides (label + lead, the frozen variant A)
  label      the label only, both sides
  tau-query  tau, with bge's query prefix on the left side (its asymmetric search mode)
Option name_match: also keep every series whose name appears in the game's name (a free lexical rule).

Example:
  pairs, ranks, extra = block("data/games/dev", "A", left, right, 10, embed_fn)
"""
import csv
import math
import operator
import os
import re
import zlib

from . import prompts

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
TEXT_MODES = ("tau", "label", "tau-query")
EMBED_BATCH = 100          # texts per embeddings request


def read_entities(data_dir, tau_variant):
    """{code: (label, tau)} from entities.csv, with tau built as in engine.load_graph."""
    out = {}
    with open(os.path.join(data_dir, "entities.csv"), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[row["qid"]] = (row["label"],
                               prompts.tau(tau_variant, row["label"], row["description_screened"], row["lead"]))
    return out


def texts(entities, codes, mode, side):
    """The texts embedded for one side ("left" = games, "right" = series)."""
    if mode == "label":
        return [entities[c][0] for c in codes]
    out = [entities[c][1] for c in codes]
    if mode == "tau-query" and side == "left":
        out = [BGE_QUERY_PREFIX + t for t in out]
    return out


def _unit(vector):
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def embed(embed_fn, items):
    """Unit-length embeddings of a list of texts, in order, EMBED_BATCH texts per request."""
    vectors = []
    for i in range(0, len(items), EMBED_BATCH):
        vectors.extend(embed_fn(items[i:i + EMBED_BATCH]))
    return [_unit(v) for v in vectors]


def fake_embed(items, dim=64):
    """Free stand-in for tests (run.py --llm fake): hashed character trigrams. Never used in run files."""
    out = []
    for t in items:
        v = [0.0] * dim
        s = t.lower()
        for i in range(len(s) - 2):
            v[zlib.crc32(s[i:i + 3].encode()) % dim] += 1.0
        out.append(v)
    return out


def ranking(left_vectors, right_vectors):
    """For each left item: [(right index, cosine), ...] from the most similar; ties go to the lower index."""
    ranks = []
    for lv in left_vectors:
        sims = [sum(map(operator.mul, lv, rv)) for rv in right_vectors]
        order = sorted(range(len(right_vectors)), key=lambda j: (-sims[j], j))
        ranks.append([(j, sims[j]) for j in order])
    return ranks


def name_matches(left_labels, right_labels, min_len=3):
    """{(i, j)}: the series name (at least min_len characters) appears in the game name as whole words.

    name_matches(["Hitman: Blood Money"], ["Hitman", "Myst"]) -> {(0, 0)}
    """
    patterns = [(j, re.compile(r"(?<!\w)" + re.escape(r.strip()) + r"(?!\w)", re.IGNORECASE))
                for j, r in enumerate(right_labels) if len(r.strip()) >= min_len]
    return {(i, j) for i, l in enumerate(left_labels) for j, p in patterns if p.search(l)}


def candidates(left, right, ranks, k, extra=()):
    """{(left code, right code)}: the k nearest series of each game, plus the `extra` (i, j) index pairs."""
    out = {(left[i], right[j]) for i, r in enumerate(ranks) for j, _ in r[:k]}
    out.update((left[i], right[j]) for i, j in extra)
    return out


def block(data_dir, tau_variant, left, right, k, embed_fn, mode="tau", name_match=False):
    """Blocking of one run: (candidate pairs, ranks, extra index pairs of the name rule)."""
    if mode not in TEXT_MODES:
        raise ValueError("unknown text mode %r (one of %s)" % (mode, ", ".join(TEXT_MODES)))
    entities = read_entities(data_dir, tau_variant)
    left_vectors = embed(embed_fn, texts(entities, left, mode, "left"))
    right_vectors = embed(embed_fn, texts(entities, right, mode, "right"))
    ranks = ranking(left_vectors, right_vectors)
    extra = (name_matches([entities[c][0] for c in left], [entities[c][0] for c in right])
             if name_match else set())
    return candidates(left, right, ranks, k, extra), ranks, extra
