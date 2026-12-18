import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .planner import DEFAULT_MIN_ORDERS, plan
from .retrieval import Evidence, open_readonly
from .seed import initialize, seed


def main():
    parser = argparse.ArgumentParser(description="Offline synthetic marketing planner")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create a new database").add_argument("path", type=Path)
    run = commands.add_parser("plan", help="Print a JSON recommendation")
    run.add_argument("--db", type=Path, help="Existing database (default: in-memory demo)")
    run.add_argument("--client", default="loom")
    run.add_argument("--as-of", default="2031-03-08", metavar="YYYY-MM-DD")
    run.add_argument("--min-orders", type=int, default=DEFAULT_MIN_ORDERS,
                     help="Final orders required for scaling (default 4)")
    run.add_argument("--objective", choices=("orders", "cost", "net"), default="orders")
    run.add_argument("--value-cents", type=int, help="Contribution per order for net value")
    interpret = commands.add_parser("brief", help="Interpret a client brief (offline by default)")
    interpret.add_argument("--db", type=Path)
    interpret.add_argument("--client", default="loom")
    interpret.add_argument("--as-of", default="2031-03-12")
    interpret.add_argument("--mode", choices=("offline", "selection", "assisted"), default="offline")
    interpret.add_argument("text")
    args = parser.parse_args()
    try:
        if args.command == "init":
            initialize(args.path)
            print(f"Created {args.path}")
            return
        with closing(open_readonly(args.db) if args.db else sqlite3.connect(":memory:")) as db:
            if not args.db:
                seed(db)
            with db:
                db.execute("BEGIN")
                source = Evidence(db, args.client, args.as_of)
                if args.command == "brief":
                    from .assistant import recommend
                    result = recommend(source, args.text, args.mode)
                else:
                    result = plan(source, args.min_orders, args.objective, args.value_cents)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
