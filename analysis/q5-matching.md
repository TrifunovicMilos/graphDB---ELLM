# Q5: matching the model's developer name to an entity (resolver v2)

**Context.** For Q5 (`sem_map`, "the company that developed the game") the model returns a free-text name, and we resolve it to an entity through `labels.csv` and `aliases.csv`. The course checker scores one entity per game: correct if it is one of the game's developers in the key, otherwise wrong or unresolved.

**The problem.**
- With exact name matching (resolver v1), the dev reference reached accuracy 0.642, and 29.2% of the 805 keyed games stayed unresolved.
- Every one of the 805 true developers has a label in the data, so the losses came from the matching, not from missing labels.
- In the 1,000 raw answers, read from the gateway cache:
  - "Capcom Co., Ltd." fails against the label "Capcom";
  - "Heavy Iron Studios, Asobo Studio and Helixe" names several companies;
  - "Namco", "SNK" and "Koei" each fit two entities.

## The rules (resolver v2, `semops/metrics.py`)

The first step that yields exactly one entity wins:
1. **Exact name.** Case, spaces, a final dot, quotes and parenthetical remarks are ignored.
2. **Without legal suffixes**, such as Inc., Ltd., Corp., Co. and GmbH, and without a leading "The".
3. **Without the wider company words** as well, such as Studios, Games and Entertainment. This is a last resort.

Each step is tried first on the whole string, then on its parts when the string names several companies ("A and B", "A, B", "A & B", "A / B", "X's Y").

**Tie-break**, when a name fits several entities:
- prefer the entities whose *label*, not just an alias, has that name;
- among them, take the one that is more often the developer (P178) of games **outside the Q5 input set** in the visible graph.

**Why the tie-break is fair.**
- The visible graph contains developer statements for 844 of the 1,000 Q5 input games. Counting those would let the answer into the matching, so the prior reads only the other games.
- The answer key is never read.
- The rules are generic. They were chosen on dev, and eval uses them unchanged.

## Effect on dev

The scoring rule is exactly the course checker's: the same 1,000 cached answers, with no new model call.

| Matching | Accuracy | Unresolved | Wrong match |
|---|---|---|---|
| v1: exact name only | 0.642 | 29.2% | 53 |
| + legal suffixes | 0.666 | 26.7% | 54 |
| + multi-developer answers split | 0.702 | 22.7% | 57 |
| + tie-break | 0.722 | 19.6% | 66 |
| + wider company words (**v2**) | **0.738** | **17.8%** | 68 |

**Reading the table.**
- v2 gets 77 more games right and 15 more wrong.
- What stays unresolved (143 of 805 games):
  - 51 empty answers: the model did not name a developer;
  - 89 names that fit no entity, mostly small studios written differently from their label, or a publisher named instead of the developer;
  - 3 ties the prior cannot break.
- The run file records the version in its parameters (`"resolver": "v2"`).
