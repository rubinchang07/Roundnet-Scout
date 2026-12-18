# Roundnet Scout architecture

**Status** — Proposed design for the first implementation. The commands below are acceptance targets.

## The first useful report

Select one two-player entry in a projected pool. For each opponent, see the pair's record, past meetings involving either teammate and the evidence behind any warning. A team with a blank rating and a strong older record should be easy to spot. The user should also see how old that evidence is.

Start with a local command that turns two CSV files into one JSON report. This lets us verify the numbers before investing in live integrations, hosting or a dashboard. The first release needs no account, API key, database or language model.

## Milestone 1 — One pool, end to end

Build these pieces in order. Keep the public interface small.

| Component | Responsibility |
| --- | --- |
| `scout/models.py` | Typed entries, unordered pairs, games and issues. Keep team IDs scoped to an event. |
| `scout/imports.py` | Read the two files, validate columns and values, normalize sides and deduplicate games. Retain source IDs and row numbers. |
| `scout/analytics.py` | Filter by cutoff, match players and pairs, calculate records and return the evidence for each flag. |
| `scout/report.py` | Assemble JSON using the selected team's perspective and stable ordering. |
| `scout/__main__.py` | Parse CLI arguments, call the modules and return a nonzero exit code for fatal input errors. |
| `examples/` and `tests/` | Keep the synthetic sample below and automated tests for normal and ambiguous cases. |

### Input contract

Use UTF-8 CSV with a header. Keep IDs as strings. In this first version, the importer expects a single normalized source, with player IDs already reconciled across both files. A future adapter must map source IDs explicitly or send ambiguous rows for review. Never use a display name as a unique key.

**Roster** — Save as `examples/roster.csv`. One row per entry, one target event and division per file. The rating column holds a team rating when supplied. Blank means unknown. The sample is fictional.

```csv
event_id,division,pool,pool_status,snapshot_date,team_id,team_name,seed,rating,p1_id,p1_name,p2_id,p2_name
winter26,Open Contender,E,projected,2026-12-17,t1,North,5,1302,a,Alex,b,Blair
winter26,Open Contender,E,projected,2026-12-17,t2,South,32,,c,Casey,d,Drew
winter26,Open Contender,E,projected,2026-12-17,t3,West,8,1265,e,Ellis,f,Fran
```

**Games** — Save as `examples/games.csv`. One row describes a single game. Each score belongs to the two IDs on the corresponding side. Historical players may be absent from the upcoming roster. All dates use the tournament's local calendar.

```csv
event_id,game_id,played_on,available_on,division,stage,round,a1,a2,b1,b2,score_a,score_b,status
spring24,g1,2024-06-15,2024-06-16,Open Contender,pool,Pool E,c,d,a,x,18,21,played
fall24,g2,2024-10-12,2024-10-13,Open Contender,pool,Pool A,c,d,g,h,21,15,played
fall24,g2,2024-10-12,2024-10-13,Open Contender,pool,Pool A,h,g,d,c,15,21,played
fall24,g3,2024-10-12,2024-10-13,Open Contender,pool,Pool A,d,c,i,j,21,19,played
summer25,g4,2025-08-16,2025-08-17,Open Contender,bracket,R16,e,f,b,a,17,21,played
summer25,g5,2025-08-16,2025-08-17,Open Contender,bracket,R16,a,b,f,e,21,17,played
summer25,g6,2025-08-16,2025-08-17,Open Contender,placement,P9,c,d,e,f,0,-2,forfeit
autumn26,g7,2026-10-10,2026-12-20,Open Contender,pool,Pool B,c,d,e,f,21,10,played
winter26,g8,2026-12-19,2026-12-19,Open Contender,pool,Pool E,a,b,c,d,15,21,played
```

### Processing rules

1. Reject a missing team, mixed snapshots, duplicate team IDs, a player entered twice in the same division, or an invalid snapshot date. Accept `projected` and `confirmed` pool status. Require the snapshot to predate the exclusive cutoff.
2. Keep games in the selected division where both `played_on` and `available_on` precede `--before`. Exclude the entire target event. For a historical backtest, a result first observed later cannot be treated as known earlier. Keep the earliest reliable observation date.
3. Require four distinct players and a known stage. Use `(event_id, game_id)` as the unique game key. Sort IDs within each pair and canonicalize side order with its scores attached. Collapse identical copies. Quarantine conflicting copies and show a count. Never deduplicate by score alone.
4. Accept completed, untied games with integer scores in the fixture's expected range of 0–50. Exclude non-played statuses, 0–0, 1–0 placeholders and suspect scores such as 13–217. The range is an import sanity check, not a roundnet score cap. Keep questionable rows available for review.
5. Summarize each opposing pair's pool, bracket and placement games separately. Margin is the sum of points scored minus points conceded, divided by games in that group. Round only for display. With no games, return a zero sample and null margin or win rate.
6. For head-to-head history, require that players faced one another on opposite sides. Label a meeting exact only if both complete pairs match. Otherwise name the returning players and their historical partners. Render past scores from the side of the selected team's returning player. If both current teammates opposed each other, label the sides explicitly and exclude the game from team head-to-head totals.
7. For a missing rating, show either **Unrated with history** or **No verified pair history**. Display the most recent eligible game date, stage breakdown and event count next to the flag. Avoid translating a small sample into a threat score. Sort opponents by seed with unknown seeds last and team ID as a tiebreaker.

### Definition of done

From the repository root, run the tests and the sample command in [AGENTS.md](AGENTS.md). The command should produce repeatable JSON with `schema_version`, `event_id`, `division`, `pool`, `pool_status`, `snapshot_date`, `before`, `team_id`, `opponents` and `diagnostics`. Include game IDs and event IDs for supporting evidence. Count excluded or merged rows by reason.

| Check | Expected result for North |
| --- | --- |
| Scope | Two opponents, West then South. Pool E is projected. |
| West | North won two bracket games 21–17. The identical scores have distinct IDs. West's exact-pair pool sample is empty. |
| South | Missing rating. South went 2–1 in three pool games across two events, with a +5 total differential and a +1.67 average margin. Last seen October 12, 2024. |
| Partial rematch | Alex and player x beat Casey and Drew 21–18. North has zero exact meetings with South. |
| Diagnostics | Nine input rows produce five eligible games. Merge one duplicate, exclude one forfeit, one late result and one target-event row. Count the target-event exclusion first. |

Also test reversed order, same-name players with different IDs, a conflicting duplicate, a score typo, missing data, an unrelated pool and a future roster. Document how to rerun everything in the README.

## After the first report

| When | Next addition |
| --- | --- |
| The sample tests pass | Try an authorized tournament export. Check player identity, score coverage, game identifiers and update dates against a few known results. Keep CSV import available. |
| An actual pool reconciles | Add FastAPI around the same report function. Build a mobile Next.js page in TypeScript and Tailwind. Show one opponent summary at a time with expandable results, source dates and a visible projected-pool label. |
| Several events need persistence | Move validated records to PostgreSQL, optionally on Supabase. Store source aliases, roster snapshots, result revisions and dated ratings separately. Keep imports idempotent. |
| Enough events exist for testing | Compare a simple rating baseline with models incorporating inactivity, partner history and opponent strength. Split by event date, measure calibration and Brier score, and report sample sizes. Only then simulate brackets using the event's actual format. |

For a Christmas Classic pilot, freeze the pre-event snapshot and review the five projected opponents with both teammates. Check for mistaken identities and whether any finding changed their preparation. Keep projections separate from final pools when reviewing results.

## Source access to investigate

[USAR rankings](https://www.usaroundnet.org/rankings) and [Fwango](https://fwango.io/) are candidates. Confirm export or API access, permitted reuse, rate limits and historical coverage before automating ingestion. A public player page alone does not establish bulk reuse rights. Start with manually supplied, permitted records when necessary.
