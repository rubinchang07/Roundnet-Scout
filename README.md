# Roundnet-Scout
A roundnet analytics platform that leverages historical match data to generate personalized scouting reports, identify underrated opponents, predict matchups, and simulate tournament outcomes.

## Milestone 1 — Local pool report

Use Python 3.11 or newer from the repository root. No dependencies or network access are needed.

```sh
python3 -m unittest discover -s tests -v
python3 -m scout report --roster examples/roster.csv --games examples/games.csv --team t1 --before 2026-12-19
```

The second command prints JSON. To save a local copy, run `mkdir -p reports` and append `> reports/north.json` to the report command. Fatal input errors go to stderr with a nonzero exit code.

For a readable page, add `--format html` and open the file in a browser. It leads with a summary for each projected opponent and keeps game lists and data checks collapsed. You can also render a saved JSON report. `scout/render.py` only formats the report and computes no new numbers.

```sh
python3 -m scout report --roster examples/roster.csv --games examples/games.csv --team t1 --before 2026-12-19 --format html > reports/north.html
python3 -m scout render reports/north.json > reports/north.html
```

### Inputs

The examples are fictional. For private scouting, use only exports you have permission to process locally. Store them under ignored `data/` and keep generated reports private. See [the input contract](ARCHITECTURE.md#input-contract) for exact UTF-8 headers.

- The roster supplies one event, division, snapshot date and pool status, with pool assignment, team ID, name, optional seed and team rating, and two player IDs and names per entry. Blank rating means unknown. Zero is retained.
- Games supply event and game IDs, local play and first observation dates, division, stage, round, four player IDs, scores and status. Only completed games marked `played` qualify. Historical players without roster names appear by ID with a null name.
- Reconcile player IDs across files before import. Team IDs apply only within the roster event. The program cannot detect aliases or incorrect source IDs. The snapshot and both game dates must be earlier than the cutoff. Target-event games are always excluded.

### Reading the result

North's projected pool E lists West then South. In `pair_games`, “for” means the opponent being scouted. In `meetings`, “for” means the selected team's returning player or pair. Both lists can cite the same game. Only exact meetings contribute to `exact_record`. When current teammates faced each other, inspect both labeled sides of `teammates_opposed`.

South's pool margins are −3, +6 and +2, averaging +1.67. Its missing rating triggers a history flag. No strength prediction is implied. Stage win rates are fractions. Empty samples have null rates and average margins.

### Following the code

1. `models.py` defines immutable records. `imports.py` reads CSV and keeps questionable rows identifiable by source line.
2. `analytics.py` applies the explicit cutoff before `imports.deduplicate` compares observations by event and game ID. Identical copies retain the earliest eligible observation. Conflicting copies are quarantined. Diagnostics count affected rows, including every row in a conflict. Review these lines in the original CSV. The 0–50 range is a fixture sanity check.
3. `analytics.py` matches partnerships and computes records. `report.py` orders evidence and rounds for display. `__main__.py` handles arguments and JSON serialization.

## Milestone 1.5 — USAR Open Rankings

Use **Download Open Rankings** on the [USAR dashboard](https://jmhyman.shinyapps.io/USAR-Rankings/) linked from [USA Roundnet](https://www.usaroundnet.org/rankings). This adapter reads a local export for private scouting. Keep downloads and derived snapshots in ignored data directories. No permission for automated collection or redistribution has been established.

For the December 18 observation, run the following from the repository root. For a new download use the actual observation date and a fresh output filename.

```sh
mkdir -p data/normalized
python3 -m scout usar-open "$HOME/Downloads/Open Rankings.csv" --observed-on 2026-12-18 > data/normalized/usar-open-2026-12-18.json
```

The UTF-8 CSV contains Name, Rank and Rating. The adapter trims surrounding whitespace, retains each source line number and preserves duplicate names independently. Blank or NA numeric fields become null independently. An unranked player can have a rating. Zero ratings are preserved. Invalid rows fail the import with a diagnostic on stderr. Check the exit status before using redirected output.

The JSON records the observation date, source, counts and individual rows. The file contains no publication date, stable player IDs, rating deviation, team ratings or games. The observation date records when we obtained the data. Only use snapshots observed before the scouting cutoff. A name match is a candidate for review. The report command leaves team ratings unchanged until identities and rating sources are reconciled.

### Review projected roster identities

Use a permitted private roster in the existing roster format. Assign stable local player IDs once and carry them forward. Keep the projected pool and its capture date separate from official registration details. The pilot uses a supplied Pool Maker screenshot for seeds, team ratings and projected assignments, with [Fwango](https://fwango.io/ers26championship) for event and registration checks. The meaning of a displayed team zero is unverified. Keep real files under ignored data/ and reports/ directories.

```sh
mkdir -p reports
python3 -m scout resolve --roster data/pilot/pool-e.csv --rankings data/raw/usar/open-2026-12-18.csv --observed-on 2026-12-18 --before 2026-12-19 > reports/pool-e-identities.json
```

This command reviews all teams supplied. Both observations must predate the cutoff. A unique name on each side after Unicode NFC normalization, case folding and whitespace cleanup is a candidate. Repeated matching names or a previously claimed row are ambiguous. No match is unresolved. Neither a missing rank nor a rating verifies identity.

To record independent evidence, pass an optional private CSV with `--confirmations data/pilot/links.csv`. Use the header below.

```csv
snapshot_id,player_id,source_row,verified_on,evidence
```

Copy the review's snapshot_id and the local player ID. Use the original USAR CSV line number (header is line 1), ISO verification date before the cutoff and a nonempty evidence note. A verified alias can differ from the exported name. Confirmations must be one-to-one. The snapshot ID binds the roster bytes, export bytes and observation date, so any change requires fresh review. Only confirmed rows receive a ranking field. The review never edits either input or changes the scouting report.

## Milestone 2 — USAR Player Pages history

Open [USAR Rankings](https://jmhyman.shinyapps.io/USAR-Rankings/), choose **Player Pages**, select Open and a player, then check the Player column after the table refreshes. The old table can remain visible temporarily. Check pagination and filters before assuming full coverage. No history download control was visible during inspection. Use only permitted local table copies for private review. Keep real inputs in data/ and audits in reports/. Bulk access and redistribution rights have not been established.

Use a UTF-8 CSV or tab-separated copy with one header matching [the synthetic example](examples/history.csv). Required columns are Date (YYYY-MM-DD), Tournament, Division, Round, Player, Partner, Opponent1, Opponent2, Result (Win/Loss), PF and PA. Preserve blank rounds. The audit keeps extra fields such as Win Prob., Rating_Change and the four ratings as source text. They do not drive predictions. For one player's file add `--player "Expected Name"` to catch stale tables. For a combined file use one header and one observation date shared by all rows.

### Run the synthetic example

```sh
mkdir -p reports
python3 -m scout usar-history examples/history.csv --observed-on 2026-12-17 --before 2026-12-19 > reports/history-review.json
python3 -m scout usar-history examples/history.csv --observed-on 2026-12-17 --before 2026-12-19 --reviews examples/history_reviews.csv --games-out reports/reviewed-games.csv > reports/history-audit.json
python3 -m scout report --roster examples/roster.csv --games reports/reviewed-games.csv --team t1 --before 2026-12-19
```

Choose a fresh games output path for each run. The example has three observations. The report merges one reversed copy and retains two separate 21–17 wins.

### How to review evidence

1. Inspect the JSON rows, keeping the original source file. Each key binds the observation date, source line and fields. It identifies a row for review. Moving or changing the row invalidates that key.
2. Prepare a private CSV following [the review example](examples/history_reviews.csv). Confirm IDs in Player, Partner, Opponent1, Opponent2 order for a1, a2, b1, b2. PF belongs to side A. Use established local IDs and independent evidence. Names alone cannot confirm a player.
3. Verify event_id, game_id, division, stage, round and status against a scorecard or other reliable record. Match event IDs to the roster convention for target-event exclusion. Assign mirrored copies the same game ID and separate series games distinct IDs. Stage suggestions are hints. Keep combined divisions separate from single divisions. Leave uncertain observations out of the review CSV and inspect the remaining audit counts.
4. Record verified_on and evidence for each reviewed row. The result becomes available on the later of observation and verification, since the table supplies no publication date. Both must predate the exclusive cutoff. Never backdate an observation to the tournament date.
5. The games CSV is a machine input for scout report. It includes reviewed suspect copies with non-played statuses for conflict detection. Only reviewed rows are exported. Keep the audit alongside it to trace games_line back to source_row. The report applies division, target-event, score, status and duplicate rules. Review disputed copies together. Partial coverage can miss conflicts.

Do not open untrusted CSV text as executable spreadsheet formulas. The JSON review is intended for inspection.

## Offline pool dashboard

Build one self-contained HTML page from permitted Player Pages copies. Open the saved file locally. It works offline, with expandable opponents and individual results. The synthetic example uses a small sample with incomplete profile coverage.

```sh
mkdir -p reports
python3 -m scout dashboard --roster examples/roster.csv --team t1 --title "Winter Cup" \
  --observed-on 2026-12-17 --before 2026-12-19 \
  --history examples/history.csv > reports/winter.html
```

Supply multiple CSV or TSV paths after `--history`. Use one snapshot date for all copies. Each file should contain at most one complete table per player. Overlap between files is allowed. If two files provide different versions of one player's page, review them and select a consistent snapshot. Use matching tournament codes in the roster and history for target exclusion. Add `--format json` to inspect game evidence, row references and exclusion reasons. Under `diagnostics.sources`, each reference maps to a file and original line. Game IDs are local to this build. Keep both outputs private.

- `scout/reconcile.py` removes repeated pages first. For each date, tournament, division, round and pair of sides, it aligns scores across profiles. Two identical results on one page remain two games. Disagreeing score sets across profiles are held for review. Missing copies and identical repeated rows can still be ambiguous without source IDs.
- These matches are provisional. Only unique normalized roster names with a supplied profile can stand in for roster IDs. Ambiguous players are flagged. Other names are event-local labels. Use the reviewed CSV workflow above for verified links and stable game IDs.
- `scout/dashboard.py` applies the exclusive cutoff and reuses the existing meeting and record calculations. It shows all historical divisions for scouting context. Each event retains its own label. Unlabeled rounds stay in evidence and out of stage records. A shared opponent requires the same two opposing players on the same date, at the same event and level.
- `scout/pool_html.py` formats this data. Each card opens independently of any network connection. A small inline script keeps the selected card in view. Native disclosure controls work with scripts disabled.
