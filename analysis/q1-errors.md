# Q1 error analysis (dev, reference run)

**Run.** `runs/games/dev/Q1/g06-dev-q1-ref.json`: Gemini 3.5 Flash-Lite, prompt v1, ℓ = "the game is a platformer".
- 212 games accepted, 177 of them in the expanded answer key (200 games).
- Precision 0.835, recall 0.885, F1 0.859.
- 35 false positives and 23 false negatives.

**Method.** We read **all 35 false positives**: first the text the model received (τ: label + Wikipedia lead), then the game's English Wikipedia article (genre in the infobox, gameplay section). Where Wikipedia gives no platform genre, we also checked other references (MobyGames, Giant Bomb, Sega Retro, publisher pages). The checks were done on 9 December 2026.

## False positives: 35 read, at least 21 are platformers

| Group | Games | Count |
|---|---|---|
| **The lead the model saw calls it a platform game** | Bugs Bunny in Crazy Castle 4, Vengeful Guardian: Moonrider, Mighty Switch Force! 2, Flying Dragon: The Secret Scroll, Albert & Otto, The Legend of Kage, Ty the Tasmanian Tiger 2, Turok 2: Seeds of Evil (GBC), Archer Maclean's Mercury, Vexx, Dahna: Megami Tanjō, Tigger's Honey Hunt, Apocalypse, Floating Runner, The Bugs Bunny Crazy Castle 2, Blasto, Chronovolt, Narita Boy | **18** |
| **Wikipedia calls it a platform game** (infobox or gameplay section), the lead does not | Batman: The Brave and the Bold – The Videogame (infobox: beat 'em up, platform), Blaster Master: Blasting Again ("a third-person 3D platformer"), Jack the Giantkiller (infobox: platform) | **3** |
| **Borderline**: other references call it a platformer, Wikipedia gives a neighbouring genre | Taz in Escape from Mars, Dokuro (puzzle), Mega Man X DiVE (action RPG; wall-kicks and dash-jumps in the lead), Black Future '88 (roguelike), Mercenary Kings (run and gun), Transformers: Mystery of Convoy (run and gun), I'm O.K – A Murder Simulator (run and gun), Shaman King: Master of Spirits 2 (metroidvania), Quick Step (action; "jump between moving platforms"), Pipo Saru 2001 (action) | **10** |
| **Not platformers: model errors** | Godzilla: Monster of Monsters (board map with side-scrolling battles), Last Action Hero (beat 'em up; only the handheld versions have platforming), Teen Titans (GBA, beat 'em up), Hugo (minigame collection) | **4** |

**Reading.**
- At least **21 of the 35 false positives (60%) are platformers** by their own Wikipedia article, 18 of them by the very text the model was given. Wikidata simply lacks the genre statement, so these are gaps in the answer key, not model errors.
- Counted as positives, the 21 would raise precision from 0.835 to **at least 0.934** (198 of 212). With the 10 borderline games as well, it would reach 0.981.
- The borderline group depends on the wording of ℓ. Run-and-gun games, metroidvanias and puzzle-platformers involve jumping between platforms without being labelled "platform game". Following the course's rule, we keep one decision for every plan: these remain false positives against the official key, and the report states the ambiguity.
- Only **4 of the 35 (11%)** are clear model errors, all licensed action games whose texts do not describe the gameplay.

## False negatives: 23, almost all silent in the text

- **Text.** Only 1 of the 23 games the model rejected mentions platforming in its τ (Tomb Raider: Legend, an action-adventure with platforming). The other 22 texts describe them as action, puzzle, rhythm, endless-running, adventure or hidden-object games.
- **Hierarchy.** 8 of the 23 are in the key only through the genre hierarchy, for example endless runners (Cookie Run, Crash Bandicoot: On the Run!), a rhythm game (Hextech Mayhem) and a sports game (Looney Tunes: Galactic Sports).
- **Doubtful entries.** Some key entries look questionable in their own right; for example Criminal Case, a hidden-object game, carries a direct platformer statement.
- **Interpretation.** The recall the model loses is mostly recall that the text cannot support. A filter that reads only τ cannot recover it without outside knowledge.

## Consequence for the report

- The absolute F1 of Q1 (0.859) understates the model: most of its "errors" are incompleteness in Wikidata, in both directions.
- The comparison between plans and between groups is unaffected, because everyone is scored against the same key.
- This belongs to the threats to validity, with the numbers above: 35 false positives read, 21 platformers by Wikipedia, 10 borderline, 4 model errors.
