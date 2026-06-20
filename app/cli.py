"""Command-line entry point.

    python -m app.cli ingest [--no-download] [--csv PATH]
    python -m app.cli crawl  [--limit N] [--all] [--no-skip-fresh]
    python -m app.cli check  <code_or_name>
    python -m app.cli export [--csv | --json] [--out PATH]
    python -m app.cli stats
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import io
import json
import sys

from . import config, db, ingest, service


def _cmd_ingest(args) -> int:
    conn = db.connect()
    db.init_db(conn)
    summary = ingest.run_ingest(conn, args.csv, download=not args.no_download)
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_crawl(args) -> int:
    conn = db.connect()
    db.init_db(conn)
    limit = None if args.all else args.limit
    if limit is None and not args.all and not args.region:
        print("Refusing to crawl everything without --all (guardrail). "
              "Use --limit N or --region NAME.", file=sys.stderr)
        return 2
    # A region scope is itself a bounded run, so --all/--region lifts the cap.
    if args.region and not args.all:
        limit = None
    print(f"Crawling (region={args.region}, limit={limit}, "
          f"skip_fresh={not args.no_skip_fresh})…", file=sys.stderr)
    summary = service.run_batch(
        conn, limit=limit, skip_fresh=not args.no_skip_fresh, region=args.region
    )
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_check(args) -> int:
    conn = db.connect()
    db.init_db(conn)
    matches = service.find_schools(conn, args.query, limit=5)
    if not matches:
        print(f"No school matches '{args.query}'", file=sys.stderr)
        return 1
    code = matches[0]["code"]
    result = asyncio.run(service.check_school(conn, code, use_cache=not args.refresh))
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def _cmd_export(args) -> int:
    conn = db.connect()
    db.init_db(conn)
    rows = service.export_rows(conn)
    if args.csv:
        buf = io.StringIO()
        if rows:
            w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        data = buf.getvalue()
    else:
        data = json.dumps(rows, indent=2, ensure_ascii=False, default=str)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(data)
        print(f"Wrote {len(rows)} rows to {args.out}", file=sys.stderr)
    else:
        print(data)
    return 0


def _cmd_stats(args) -> int:
    conn = db.connect()
    db.init_db(conn)
    print(json.dumps(service.stats(conn), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dichiara-check")
    p.add_argument("--db", help="override DB path", default=None)
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("ingest", help="download + load the MIUR universe")
    pi.add_argument("--csv", default=None, help="use a local CSV instead of downloading")
    pi.add_argument("--no-download", action="store_true")
    pi.set_defaults(func=_cmd_ingest)

    pc = sub.add_parser("crawl", help="crawl school sites and score")
    pc.add_argument("--limit", type=int, default=50)
    pc.add_argument("--region", default=None, help="restrict to one MIUR REGIONE")
    pc.add_argument("--all", action="store_true", help="crawl the whole universe")
    pc.add_argument("--no-skip-fresh", action="store_true", help="ignore cache TTL")
    pc.set_defaults(func=_cmd_crawl)

    pk = sub.add_parser("check", help="check a single school now")
    pk.add_argument("query", help="meccanografico code or name")
    pk.add_argument("--refresh", action="store_true", help="bypass cache")
    pk.set_defaults(func=_cmd_check)

    pe = sub.add_parser("export", help="dump schools + results")
    g = pe.add_mutually_exclusive_group()
    g.add_argument("--csv", action="store_true")
    g.add_argument("--json", action="store_true")
    pe.add_argument("--out", default=None)
    pe.set_defaults(func=_cmd_export)

    ps = sub.add_parser("stats", help="show counts")
    ps.set_defaults(func=_cmd_stats)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.db:
        config.DB_PATH = args.db
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
