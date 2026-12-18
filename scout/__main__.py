import argparse
import csv
from dataclasses import asdict
from datetime import date
import json

from .adapters.usar import read_open_rankings
from .history import ingest
from .imports import read_games, read_roster
from .report import build_report
from .review import review


def main():
    parser = argparse.ArgumentParser(prog="python3 -m scout")
    commands = parser.add_subparsers(dest="command", required=True)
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
    args = parser.parse_args()
    try:
        if args.command == "usar-open":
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
        else:
            result = build_report(read_roster(args.roster), read_games(args.games),
                                  args.team, args.before)
    except (OSError, csv.Error, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
