import argparse
import csv
from dataclasses import asdict
from datetime import date
import json

from .adapters.fwango import read_tournament
from .projection import compare, project
from .projection_html import render_projection
from .tournament import tournament_report
from .adapters.usar import read_open_rankings
from .adapters.usar_history import read_history
from .dashboard import build_dashboard
from .pool_html import render_dashboard
from .history import ingest
from .imports import _rows, read_games, read_roster
from .render import render_html
from .report import build_report
from .review import review


def main():
    parser = argparse.ArgumentParser(prog="python3 -m scout")
    commands = parser.add_subparsers(dest="command", required=True)
    fwango = commands.add_parser("fwango", help="Import a local Fwango Teams snapshot")
    fwango.add_argument("path")
    fwango.add_argument("--url", required=True, help="Source event URL for attribution")
    fwango.add_argument("--observed-on", type=date.fromisoformat, required=True)
    fwango.add_argument("--before", type=date.fromisoformat, required=True)
    fwango.add_argument("--roster", help="Compare an existing single-division roster")
    projection = commands.add_parser("project", help="Project snake pools from Fwango and USAR")
    projection.add_argument("path")
    projection.add_argument("--url", required=True)
    projection.add_argument("--division", required=True)
    projection.add_argument("--reference", help="Optional snapshot-bound seed comparison CSV")
    projection.add_argument("--format", choices=("json", "html"), default="json")
    projection.add_argument("--pools", type=int, required=True)
    projection.add_argument("--rankings", required=True)
    projection.add_argument("--observed-on", type=date.fromisoformat, required=True)
    projection.add_argument("--rankings-on", type=date.fromisoformat, required=True)
    projection.add_argument("--before", type=date.fromisoformat, required=True)
    rankings = commands.add_parser("usar-open", help="Normalize a USAR Open Rankings CSV")
    rankings.add_argument("path")
    rankings.add_argument("--observed-on", type=date.fromisoformat, required=True)
    history = commands.add_parser("usar-history", help="Review copied USAR Player Pages tables")
    history.add_argument("path")
    history.add_argument("--observed-on", type=date.fromisoformat, required=True)
    history.add_argument("--before", type=date.fromisoformat, required=True)
    history.add_argument("--player", help="Check every row belongs to this selected player")
    history.add_argument("--reviews")
    history.add_argument("--games-out")
    identities = commands.add_parser("resolve", help="Review roster links to USAR Open")
    identities.add_argument("--roster", required=True)
    identities.add_argument("--rankings", required=True)
    identities.add_argument("--observed-on", type=date.fromisoformat, required=True)
    identities.add_argument("--before", type=date.fromisoformat, required=True)
    identities.add_argument("--confirmations")
    report = commands.add_parser("report")
    report.add_argument("--roster", required=True)
    report.add_argument("--games", required=True)
    report.add_argument("--team", required=True)
    report.add_argument("--before", type=date.fromisoformat, required=True)
    report.add_argument("--format", choices=("json", "html"), default="json",
                        help="json (default) for data, html for a readable page")
    render = commands.add_parser("render", help="Render a saved JSON report as HTML")
    render.add_argument("path")
    dashboard = commands.add_parser("dashboard", help="Offline pool dashboard from Player Pages")
    dashboard.add_argument("--roster", required=True)
    dashboard.add_argument("--history", nargs="+", required=True)
    dashboard.add_argument("--team", required=True)
    dashboard.add_argument("--before", type=date.fromisoformat, required=True)
    dashboard.add_argument("--observed-on", type=date.fromisoformat, required=True)
    dashboard.add_argument("--title", default="Pool scouting")
    dashboard.add_argument("--format", choices=("html", "json"), default="html")
    args = parser.parse_args()
    try:
        if args.command == "fwango":
            event = read_tournament(args.path, args.url, args.observed_on)
            roster = read_roster(args.roster) if args.roster else None
            result = tournament_report(event, args.before, roster)
        elif args.command == "project":
            event = read_tournament(args.path, args.url, args.observed_on)
            snapshot = read_open_rankings(args.rankings, observed_on=args.rankings_on)
            result = project(event, snapshot, args.division, args.pools, args.before)
            if args.reference:
                fields = "snapshot_id source_line seed pool display_value"
                result["comparison"] = compare(result, (r for _, r in _rows(args.reference, fields)))
            if args.format == "html":
                print(render_projection(result), end="")
                return
        elif args.command == "usar-open":
            snapshot = read_open_rankings(args.path, observed_on=args.observed_on)
            result = {
                "schema_version": 1,
                "source": "usar_open",
                "observed_on": snapshot.observed_on.isoformat(),
                "row_count": len(snapshot.rows),
                "ranked": sum(r.rank is not None for r in snapshot.rows),
                "rated": sum(r.rating is not None for r in snapshot.rows),
                "rows": [asdict(r) for r in snapshot.rows],
            }
        elif args.command == "usar-history":
            result = ingest(args.path, args.observed_on, args.before, args.player,
                            args.reviews, args.games_out)
        elif args.command == "resolve":
            result = review(args.roster, args.rankings, args.observed_on, args.before,
                            args.confirmations)
        elif args.command == "dashboard":
            tables = {path: read_history(path, args.observed_on) for path in args.history}
            result = build_dashboard(read_roster(args.roster), tables, args.team,
                                     args.observed_on, args.before)
            if args.format == "html":
                print(render_dashboard(result, args.title), end="")
                return
        elif args.command == "render":
            with open(args.path, encoding="utf-8") as f:
                result = json.load(f)
            if not isinstance(result, dict) or "opponents" not in result:
                raise ValueError(f"{args.path} is not a scout report")
            args.format = "html"
        else:
            result = build_report(read_roster(args.roster), read_games(args.games),
                                  args.team, args.before)
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))
    if getattr(args, "format", "json") == "html":
        print(render_html(result), end="")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
