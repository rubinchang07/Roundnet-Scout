"""Turn a JSON scouting report into one self-contained, readable HTML page.

This module only formats. It reads the dict that report.build_report returns
(or the same JSON loaded from disk) and computes no new statistics.
"""
from datetime import date
from html import escape

KINDS = {
    "exact": "Same pair",
    "partial": "Different partner",
    "teammates_opposed": "Your players on opposite sides",
}
STAGES = {"pool": "Pool", "bracket": "Bracket", "placement": "Placement"}
REASONS = {
    "duplicate": "Duplicate copy merged",
    "conflict": "Copies disagree, held for review",
    "forfeit": "Forfeit",
    "target_event": "Game from the target event",
    "other_division": "Different division",
    "invalid_date": "Missing or invalid date",
    "late_game": "Played on or after the cutoff",
    "late_result": "Result published on or after the cutoff",
}

CSS = """
:root{--ink:#17222c;--muted:#5b6b78;--line:#dfe5e9;--bg:#f6f7f5;--card:#fff;--accent:#0b6e5c;
--win:#137a4b;--win-bg:#e3f4ea;--loss:#b0352b;--loss-bg:#fbe8e5;--warn:#8a5a00;--warn-bg:#fdf1d8}
@media (prefers-color-scheme:dark){:root{--ink:#e7ecef;--muted:#9fb0bc;--line:#2c3a44;--bg:#11181d;
--card:#182229;--accent:#5fd0b5;--win:#7fdca7;--win-bg:#163829;--loss:#f19a90;--loss-bg:#40201d;
--warn:#f2c56b;--warn-bg:#3a2e14}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:860px;margin:auto;padding:28px 18px 60px}
.eyebrow{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--accent);font-weight:700}
h1{font-size:clamp(28px,6vw,44px);line-height:1.1;margin:.2em 0 .15em}
h2{font-size:20px;margin:2em 0 .6em}
h3{font-size:20px;margin:0}
.sub{color:var(--muted);margin:0}
.notice{margin:18px 0;padding:10px 14px;border-radius:10px;background:var(--warn-bg);color:var(--warn);font-size:14px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:10px;margin-top:18px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.tile b{display:block;font-size:28px;line-height:1.1}
.tile span{color:var(--muted);font-size:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin:14px 0}
.head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:6px 14px}
.meta{color:var(--muted);font-size:14px}
.players{color:var(--muted);margin:2px 0 10px}
.pill{display:inline-block;font-size:12px;font-weight:700;padding:2px 9px;border-radius:99px;margin:0 6px 6px 0;
background:var(--warn-bg);color:var(--warn)}
.lead{font-size:17px;margin:6px 0 10px}
.facts{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:0;font-size:15px}
.facts dt{color:var(--muted)}.facts dd{margin:0}
.chip{display:inline-block;min-width:22px;text-align:center;font-size:12px;font-weight:700;border-radius:6px;
padding:1px 6px}
.W{background:var(--win-bg);color:var(--win)}.L{background:var(--loss-bg);color:var(--loss)}
details{margin-top:12px;border-top:1px solid var(--line);padding-top:8px}
summary{cursor:pointer;color:var(--accent);font-weight:600;padding:4px 0}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px;margin-top:6px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.empty{color:var(--muted);font-style:italic}
footer{margin-top:40px;color:var(--muted);font-size:13px}
@media (max-width:600px){table.games thead{display:none}
table.games,table.games tbody,table.games tr,table.games td{display:block}
table.games tr{padding:8px 0;border-bottom:1px solid var(--line)}
table.games td{border:0;padding:1px 0;display:flex;gap:10px}
table.games td::before{content:attr(data-label);color:var(--muted);min-width:84px;font-size:13px}}
"""


def _day(value):
    if not value:
        return "unknown date"
    d = date.fromisoformat(value)
    return f"{d:%b} {d.day}, {d.year}"


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _name(player, names):
    if isinstance(player, dict):
        return player.get("name") or player["id"]
    return names.get(player) or player


def _pair(players, names):
    return " &amp; ".join(escape(_name(p, names)) for p in players)


def _margin(n):
    return f"+{n}" if n > 0 else str(n)


def _record(rec):
    return f"{rec['wins']}–{rec['losses']} ({_margin(rec['differential'])})"


def _chip(won):
    return f'<span class="chip {"W" if won else "L"}">{"W" if won else "L"}</span>'


def _round(g):
    stage, rnd = STAGES.get(g["stage"], g["stage"]), g.get("round") or ""
    if rnd.lower().startswith(stage.lower()):
        return rnd
    return " · ".join(x for x in (stage, rnd) if x)


def _game_row(g, names, label=None):
    ours, theirs = g["for"], g["against"]
    cells = [
        _day(g["played_on"]),
        escape(g["event_id"]),
        escape(_round(g)),
        _pair(ours["players"], names),
        _pair(theirs["players"], names),
        f'{_chip(ours["score"] > theirs["score"])} {ours["score"]}–{theirs["score"]}',
    ]
    heads = ["Date", "Event", "Round", "Your side" if label is not None else "This pair",
             "Their side" if label is not None else "Opponents", "Result"]
    if label is not None:
        cells.insert(0, escape(label))
        heads.insert(0, "Type")
    return "<tr>" + "".join(f'<td data-label="{h}">{c}</td>' for h, c in zip(heads, cells)) + "</tr>"


def _table(head, rows, cls=""):
    if not rows:
        return '<p class="empty">None before the cutoff.</p>'
    th = "".join(f"<th>{escape(h)}</th>" for h in head)
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def _headline(opp, names):
    exact = opp["exact_record"]
    meetings = opp["meetings"]
    if exact["games"]:
        last = max(m["played_on"] for m in meetings if m["kind"] == "exact")
        return (f"You are <b>{_record(exact)}</b> against this exact pair over "
                f"{_plural(exact['games'], 'game')}. Last met {_day(last)}.")
    if meetings:
        latest = max(meetings, key=lambda m: m["played_on"])
        who = sorted({escape(_name(p, names)) for m in meetings for p in m["returning_team_players"]})
        return (f"No meeting with this exact pair, but {' and '.join(who)} faced them in "
                f"{_plural(len(meetings), 'game')}. Latest {_day(latest['played_on'])}.")
    return "No prior meetings with your players before the cutoff."


def _opponent(opp, names):
    pills = []
    if opp.get("flag"):
        pills.append(opp["flag"])
    if opp.get("rating") is None and opp.get("flag") is None:
        pills.append("Unrated")
    pill_html = "".join(f'<span class="pill">{escape(p)}</span>' for p in pills)
    seed = f"Seed #{opp['seed']}" if opp.get("seed") is not None else "Seed unknown"
    rating = f"Rating {opp['rating']:g}" if opp.get("rating") is not None else "Unrated"

    stage_bits = [f"{STAGES.get(s, s)} {_record(r)}, {_plural(r['games'], 'game')}"
                  for s, r in opp["stages"].items() if r["games"]]
    if opp.get("last_played"):
        activity = (f"Last played {_day(opp['last_played'])} across "
                    f"{_plural(opp['event_count'], 'event')}")
    else:
        activity = "No verified games as a pair"
    facts = [("Their record", " · ".join(stage_bits) or "No verified games as a pair"),
             ("Activity", activity)]
    other = [m for m in opp["meetings"] if m["kind"] != "exact"]
    if opp["exact_record"]["games"] and other:
        facts.append(("Other meetings", _plural(len(other), "game") + " with a changed lineup"))
    dl = "".join(f"<dt>{escape(k)}</dt><dd>{v}</dd>" for k, v in facts)

    meetings = _table(["Type", "Date", "Event", "Round", "Your side", "Their side", "Result"],
                      [_game_row(m, names, KINDS.get(m["kind"], m["kind"])) for m in opp["meetings"]], "games")
    pair_games = _table(["Date", "Event", "Round", "This pair", "Opponents", "Result"],
                        [_game_row(g, names) for g in opp["pair_games"]], "games")
    return f"""<section class="card">
<div class="head"><h3>{escape(opp['team_name'] or opp['team_id'])}</h3><span class="meta">{seed} · {rating}</span></div>
<p class="players">{_pair(opp['players'], names)}</p>
{pill_html}
<p class="lead">{_headline(opp, names)}</p>
<dl class="facts">{dl}</dl>
<details><summary>Games against your players ({len(opp['meetings'])})</summary>{meetings}</details>
<details><summary>All games by this pair ({len(opp['pair_games'])})</summary>{pair_games}</details>
</section>"""


def _diagnostics(diag):
    counts = "".join(
        f"<tr><td>{escape(REASONS.get(r, r.replace('_', ' ').capitalize()))}</td><td>{n}</td></tr>"
        for r, n in sorted(diag["counts"].items()))
    issues = "".join(
        f"<tr><td>{i['row']}</td><td>{escape(str(i['event_id']))}</td><td>{escape(str(i['game_id']))}</td>"
        f"<td>{escape(REASONS.get(i['reason'], str(i['reason'])))}</td></tr>" for i in diag["issues"])
    body = (f"<p>{_plural(diag['eligible_games'], 'game')} counted from "
            f"{_plural(diag['input_rows'], 'input row')}.</p>")
    if counts:
        body += _table(["Excluded because", "Rows"], [counts]) + _table(["Row", "Event", "Game", "Reason"], [issues])
    return f'<details><summary>Data checks and exclusions</summary>{body}</details>'


def render_html(report):
    names = report.get("player_names", {})
    opponents = report.get("opponents", [])
    team = escape(report.get("team_name") or report["team_id"])
    status = report.get("pool_status") or "unknown"
    faced = sum(bool(o["meetings"]) for o in opponents)
    flagged = sum(bool(o.get("flag")) for o in opponents)
    rating = f" · Rating {report['rating']:g}" if report.get("rating") is not None else " · Unrated"
    seed = f"Seed #{report['seed']}" if report.get("seed") is not None else "Seed unknown"
    if opponents:
        cards = "".join(_opponent(o, names) for o in opponents)
    else:
        cards = '<p class="empty">No other teams are listed in this pool yet.</p>'
    tiles = [(len(opponents), "opponents in pool"),
             (faced, "faced your players before"),
             (flagged, "flagged for a closer look")]
    tile_html = "".join(f'<div class="tile"><b>{n}</b><span>{escape(t)}</span></div>' for n, t in tiles)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{team} · Pool {escape(str(report.get('pool')))} scouting report</title><style>{CSS}</style></head>
<body><main>
<div class="eyebrow">{escape(str(report.get('event_id')))} · {escape(str(report.get('division')))} · {escape(status.capitalize())} pool {escape(str(report.get('pool')))}</div>
<h1>{team}</h1>
<p class="sub">{_pair(report.get('players', []), names)} · {seed}{rating}</p>
<p class="notice">{escape(status.capitalize())} pool from the {_day(report.get('snapshot_date'))} snapshot. Only games and results available before {_day(report.get('before'))} are counted. Private scouting copy.</p>
<div class="tiles">{tile_html}</div>
<h2>Opponents by seed</h2>
{cards}
<h2>About this report</h2>
<p class="sub">Records come straight from the game data and show their sample size. Forfeits, games from the target event and late results are left out. Ratings stay blank when the source has none.</p>
{_diagnostics(report['diagnostics'])}
<footer>Generated by Roundnet Scout · report schema {escape(str(report.get('schema_version')))}</footer>
</main></body></html>
"""
