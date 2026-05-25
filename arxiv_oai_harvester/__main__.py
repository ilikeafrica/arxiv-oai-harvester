"""CLI entry point: python -m arxiv_oai_harvester ..."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime

from .harvester import Harvester, HarvesterConfig


def _noop_callback(records: list) -> int:
    """Default sink: print counts only. Replace with DB insert in real use."""
    print(f"[NOOP] received {len(records)} records (override via Python API)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="arxiv-oai-harvester",
        description="Bulk arXiv OAI-PMH harvester (CLI dry-run only; "
                    "use the Python API to plug in a real on_records callback).",
    )
    parser.add_argument("--from", dest="from_date", default="2024-01-01",
                        help="Start date YYYY-MM-DD (default 2024-01-01)")
    parser.add_argument("--until", dest="until_date", default=date.today().isoformat(),
                        help="End date YYYY-MM-DD (default today)")
    parser.add_argument("--state", default="./oai_state.json",
                        help="State file path (default ./oai_state.json)")
    parser.add_argument("--reset", action="store_true",
                        help="Wipe state before starting")
    parser.add_argument("--prefixes", default="",
                        help="Comma-separated arXiv top-level prefixes "
                             "(default = full physics+CS+math set)")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )

    start = datetime.strptime(args.from_date, "%Y-%m-%d").date()
    end = datetime.strptime(args.until_date, "%Y-%m-%d").date()

    prefixes_arg = tuple(p for p in (args.prefixes.split(",") if args.prefixes else []) if p)
    cfg_kwargs = dict(on_records=_noop_callback, state_path=args.state)
    if prefixes_arg:
        cfg_kwargs["wanted_prefixes"] = prefixes_arg

    h = Harvester(HarvesterConfig(**cfg_kwargs))
    if args.reset:
        h.state.reset()
    fetched, inserted = h.harvest_range(start, end)
    print(f"\nDONE. fetched={fetched}, inserted={inserted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
