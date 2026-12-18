# Own queries: answer keys, positive rates and leakage checks

Group id `g06` (from semops/config.py). Built by `own_queries/build_keys.py` on 2026-12-17 15:32. Keys: `keys/games/<set>/g06-<type>/key.json`. Positive rate and leakage check on the evaluation set; the 20 positives to read are in `own_queries/<type>/leakage_eval.md`.

## g06-Q1: Which games are sports games, racing games included?

- Operator and criterion: filter, `the game is a sports video game (racing games count as sports games)`
- Key: dev 130 entities, eval 457 entities
- Positive rate (eval): 11.4% (457 of 4000)
- Text check (eval): keyword baseline on tau: recall 0.65, precision 0.89 (297 positives and 35 negatives name a leak term)
- What the expansion brings in (eval, direct values): racing video game 180, sports video game 87, association football video game 48, basketball video game 23, American football video game 20, baseball video game 13, boxing video game 11, professional wrestling video game 10
- Notes: Frequent value of the hidden genre (P136): sports video game (Q868217), with its subclasses. Wikidata makes racing video game (Q860750) a subclass of sports video game, so racing games are in the key (56 of the 131 dev positives, 192 of the 466 eval). We keep them, as the course's construction of the key does, and the criterion says so ('racing games count as sports games', in the word the texts use), so that a model is not left to guess whether a racing game counts. For the same reason 'racing' is a leak term: a text that calls the game a racing game states the answer. Hand check of the expansion (eval): besides racing (180), the key enters through 38 sports subgenres, from association football (48) to darts (1). Decision after the hand check: the subtrees of parkour video game (Q99015944) and dance video game (Q2187138) are left out of the key, because Mirror's Edge, Motorslice and the Just Dance games are not sports games in any common sense (9 eval games, 1 dev); hunting (3) and fishing (2) video games stay, as field sports.

## g06-Q2: Which games are set in a post-apocalyptic world?

- Operator and criterion: filter, `the game is set in a post-apocalyptic world`
- Key: dev 18 entities, eval 58 entities
- Positive rate (eval): 1.4% (58 of 4000)
- Text check (eval): keyword baseline on tau: recall 0.26, precision 0.39 (15 positives and 23 negatives name a leak term)
- What the expansion brings in (eval, direct values): post-apocalyptic video game 58
- Notes: Rare value of the hidden genre (P136): post-apocalyptic video game (Q115101598). It has no subclass in the slice, so the expanded key equals the direct one. A setting rather than a gameplay genre: the text usually describes the world (after a war, a pandemic, a disaster) instead of naming it.

## g06-Q3: Among games released on a platform made by Nintendo, which are sports games, racing games included?

- Operator and criterion: filter, `the game is a sports video game (racing games count as sports games)`
- Key: dev 60 entities, eval 171 entities
- Positive rate (eval): 11.5% (171 of 1486 inside the restriction)
- Text check (eval): keyword baseline on tau: recall 0.61, precision 0.90 (105 positives and 12 negatives name a leak term)
- Restriction: dev 374 of 1000 main-set entities (37.4%), in 443 rows; eval 1486 of 4000 main-set entities (37.1%), in 1910 rows
- What the expansion brings in (eval, direct values): racing video game 59, sports video game 33, association football video game 24, basketball video game 12, American football video game 7, tennis video game 7, boxing video game 5, baseball video game 4
- Notes: Built like the common Q3: a free structural pattern first, then the filter of our Q1. A game released on several Nintendo platforms gives several rows (374 dev games in 443 rows), so the shape of the query decides how many calls it makes. The answer key is the Q1 key restricted to these games. The expansion is that of Q1, with the same decisions (racing in; parkour and dance out; see Q1/query.json).

## g06-Q4: Which kind of gameplay describes the game best?

- Operator and criterion: classify, `the kind of gameplay that describes the game best`
- Key: dev 518 entities, eval 2052 entities
- Positive rate (eval): 2052 of 4000 inputs have a label in L (1887 single-label); shooter game 491, role-playing video game 482, sports video game 457, strategy video game 311, simulation video game 294, fighting game 202
- Text check (eval): no leak terms given
- What the expansion brings in (eval, direct values): simulation video game: simulation video game 99, business simulation game 24, life simulation game 22, flight simulation video game 20, city-building game 17; shooter game: shoot 'em up 163, first-person shooter 150, third-person shooter 92, shooter game 36, battle royale game 15; strategy video game: strategy video game 88, real-time strategy 63, turn-based strategy video game 49, real-time tactics 27, city-building game 17; role-playing video game: role-playing video game 271, action role-playing game 100, massively multiplayer online role-playing game 50, tactical role-playing game 44, roguelike 14; fighting game: fighting game 92, beat 'em up 48, hack and slash 38, 3D fighting game 11, 2D fighting game 6; sports video game: racing video game 180, sports video game 87, association football video game 48, basketball video game 23, American football video game 20
- Notes: Six broad gameplay families. A label is true when the hidden genre reaches it through subclass of / part of (the hierarchy expansion), so a football game is a sports game and a first-person shooter a shooter game. Racing games fall under sports, as in Q1. A game can have several true labels (multi-label key, hence the hit rate). The common Q4 classifies the direct genres over a different label set. A run must answer with the label items, as in the key, and pass this label set to sem_classify (the common one uses config.LABELS). Hand check of the expansion (eval): fighting game includes beat 'em up (48) and hack and slash (38); strategy video game includes roguelikes and roguelites (24, also role-playing) and turn-based Japanese role-playing games (6, also role-playing); simulation video game includes dating sims (10), pinball (7) and bishōjo games (4). We keep them as Wikidata classifies them. Most of these games carry two labels, which the hit rate accepts; the single-label ones (hack and slash, pinball) are the errors to look at first. As in Q1, the parkour and dance subtrees do not count for the sports label.

## g06-Q6: Which pairs of a game and a series share a genre?

- Operator and criterion: join, `the game and the series share a genre`
- Key: dev 224 pairs, eval 297 pairs
- Positive rate (eval): 45 of 50 left entities have a partner; 5.94% of the 5000 pairs
- Text check (eval): 23 of 297 true pairs: the left label contains the right label; in 166 (56%) the left text names a P136 value of the right entity
- Notes: A relation decided by the statements of both sides: the same genre item is a statement (P136) of the game and of the series; in the course pool generator hiding P136 hides it on both sides. Decision after the hand check: no hierarchy expansion, as in the common Q6. With the expansion, a game counted whenever its genre reached any genre of the series, and the broad 'action game' decided most pairs (115 of 515 on eval): Dead or Alive 5 'shared a genre' with bit Generations, a set of minimalist Game Boy Advance games. Text check: in 83% of the dev pairs and 56% of the eval pairs the game's text names one of the series' genres, so part of the join can be decided on words. Ground-truth incompleteness: 24 dev series and 11 eval series have no genre statement, so all their pairs are negative in the key even when the game shares a genre in reality. Structural leakage: a game linked to a series through P179 (part of the series), P8345 (media franchise) or P527 (has part, on the series) shares its genre in 60% of the dev pairs against 4.5% overall, so the submission to the pool generator hides P179, P8345 and P527 as well.

## g06-Q8: How many sports games, racing games included, came out in each decade?

- Operator and criterion: count, `the game is a sports video game (racing games count as sports games)`
- Key: dev 130 entities, eval 457 entities
- Positive rate (eval): 11.4% of 4000 positive; per group: 1970 8, 1980 43, 1990 134, 2000 166, 2010 76, 2020 30
- Text check (eval): keyword baseline on tau: recall 0.65, precision 0.89 (297 positives and 35 negatives name a leak term)
- What the expansion brings in (eval, direct values): racing video game 180, sports video game 87, association football video game 48, basketball video game 23, American football video game 20, baseball video game 13, boxing video game 11, professional wrestling video game 10
- Notes: Built like the common Q8: a run replays the decisions of our Q1 run (source_run_id) and counts them per decade, with no new model call. Every decade from the 1980s on has tens of positives on eval, so the relative error is meaningful in each. The expansion is that of Q1, with the same decisions (see Q1/query.json).

