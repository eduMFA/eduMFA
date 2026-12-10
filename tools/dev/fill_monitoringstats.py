#!/usr/bin/env python
# pyright: strict
#
# License:  AGPLv3
# This file is part of eduMFA.
#
# This code is free software; you can redistribute it and/or
# modify it under the terms of the GNU AFFERO GENERAL PUBLIC LICENSE
# License as published by the Free Software Foundation; either
# version 3 of the License, or any later version.
#
# This code is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU AFFERO GENERAL PUBLIC LICENSE for more details.
#
# You should have received a copy of the GNU Affero General Public
# License along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
__doc__ = """
Fill the "monitoringstats" table with synthetic data, as if the periodic task
"SimpleStats" had run every INTERVAL_MINUTES minutes for YEARS years.

The generated numbers generally rise over time (with some noise) and are
kept consistent with each other, e.g. hardware_tokens + software_tokens ==
total_tokens and user_with_token <= assigned_tokens <= total_tokens.

This is vibecoded and meant for stress testing the monitoring visualisation.

Examples:
    uv run python tools/dev/fill_monitoringstats.py fill --interval-minutes 5 --years 5
    uv run python tools/dev/fill_monitoringstats.py fill --interval-minutes 5 --count 1000
    uv run python tools/dev/fill_monitoringstats.py delete-years 2021 2023
    uv run python tools/dev/fill_monitoringstats.py empty
"""

import argparse
import random
import sys
from datetime import UTC, datetime, timedelta
from typing import TypedDict, cast

from sqlalchemy import Column, CursorResult, delete, func, insert

from edumfa.app import create_app
from edumfa.models import MonitoringStats, db

# The stats keys written by the "SimpleStats" periodic task
# (see edumfa/lib/task/simplestats.py and the periodictaskoption table).
STATS_KEYS: list[str] = [
    "total_tokens",
    "hardware_tokens",
    "software_tokens",
    "unassigned_hardware_tokens",
    "assigned_tokens",
    "user_with_token",
]


class Arguments(argparse.Namespace):
    command: str
    interval_minutes: int
    years: float | None
    count: int | None
    seed: int
    batch_size: int
    keep_existing: bool
    delete_years: list[int]


class MonitoringRow(TypedDict):
    timestamp: datetime
    stats_key: str
    stats_value: int


def generate_series(
    interval_minutes: int,
    seed: int,
    years: float | None = None,
    count: int | None = None,
) -> list[tuple[datetime, dict[str, int]]]:
    """
    Generate (timestamp, {stats_key: value}) pairs, as if the SimpleStats
    task had run every ``interval_minutes``, ending now. Either ``years``
    (go back that many years) or ``count`` (exact number of runs) must be
    given.

    The values follow a random walk with a positive drift (plus occasional
    "enrollment campaign" jumps), so they generally rise with some noise.
    The individual keys are kept consistent with each other.

    :param interval_minutes: interval between two runs in minutes
    :param seed: random seed for reproducible data
    :param years: number of years to go back in time
    :param count: exact number of runs (data points) to generate
    :return: list of (naive-UTC datetime, dict of stats_key -> int)
    """
    rng = random.Random(seed)
    now = datetime.now(UTC).replace(tzinfo=None)
    step = timedelta(minutes=interval_minutes)
    if count is not None:
        n_steps = count - 1
    elif years is not None:
        n_steps = int(timedelta(days=int(years * 365.25)) / step)
    else:
        raise ValueError("one of years or count is required")
    start = now - n_steps * step

    # Random-walk state. Drift per step is chosen so that the token count
    # grows from a few hundred to a few tens of thousands over the period.
    total = 150.0
    drift = 25000.0 / max(n_steps, 1)  # average growth per step
    hardware_frac = 0.65  # share of hardware tokens, decreasing over time
    assigned_frac = 0.70  # share of assigned tokens
    hw_assigned_share = 0.60  # share of hardware tokens that are assigned
    users_frac = 0.85  # users with token vs. assigned tokens

    series: list[tuple[datetime, dict[str, int]]] = []
    ts = start
    for _ in range(n_steps + 1):
        # Random walk with positive drift and noise; occasional campaign jump
        total += rng.gauss(drift, max(2.0, total * 0.02))
        if rng.random() < 0.001:
            total += rng.uniform(50, 500)
        total = max(total, 10)

        hardware_frac = min(
            0.95, max(0.05, hardware_frac + rng.gauss(-drift / 50000, 0.004))
        )
        assigned_frac = min(
            0.98, max(0.30, assigned_frac + rng.gauss(drift / 100000, 0.004))
        )
        hw_assigned_share = min(
            0.95, max(0.05, hw_assigned_share + rng.gauss(0, 0.004))
        )
        users_frac = min(1.0, max(0.50, users_frac + rng.gauss(0, 0.004)))

        total_i = int(round(total))
        hardware = min(
            total_i,
            max(0, int(round(total * hardware_frac + rng.gauss(0, total * 0.01)))),
        )
        software = total_i - hardware
        assigned = min(
            total_i,
            max(0, int(round(total * assigned_frac + rng.gauss(0, total * 0.01)))),
        )
        assigned_hw = min(hardware, int(round(assigned * hw_assigned_share)))
        unassigned_hardware = hardware - assigned_hw
        users = min(assigned, int(round(assigned * users_frac)))

        series.append(
            (
                ts,
                {
                    "total_tokens": total_i,
                    "hardware_tokens": hardware,
                    "software_tokens": software,
                    "unassigned_hardware_tokens": unassigned_hardware,
                    "assigned_tokens": assigned,
                    "user_with_token": users,
                },
            )
        )
        ts += step
    return series


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    fill_parser = subparsers.add_parser(
        "fill", help="Fill the monitoringstats table with synthetic data"
    )
    fill_parser.add_argument(
        "--interval-minutes",
        type=int,
        default=5,
        help="Interval between two task runs in minutes (default: 5)",
    )
    duration = fill_parser.add_mutually_exclusive_group()
    duration.add_argument(
        "--years",
        type=float,
        default=None,
        help="How many years of history to generate",
    )
    duration.add_argument(
        "--count",
        type=int,
        default=None,
        help="Exact number of data points (runs) to generate, each "
        "--interval-minutes apart, ending now. Mutually exclusive "
        "with --years.",
    )
    fill_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible data (default: 42)",
    )
    fill_parser.add_argument(
        "--batch-size",
        type=int,
        default=5000,
        help="Number of timestamps inserted per transaction (default: 5000)",
    )
    fill_parser.add_argument(
        "--keep-existing",
        action="store_true",
        help="Do not delete existing monitoringstats rows in the generated time range",
    )
    subparsers.add_parser(
        "empty", help="Delete all rows from the monitoringstats table"
    )
    delete_years_parser = subparsers.add_parser(
        "delete-years",
        help="Delete monitoringstats entries that fall into the given calendar year(s)",
    )
    delete_years_parser.add_argument(
        "delete_years",
        nargs="+",
        type=int,
        metavar="YEAR",
        help="Calendar year(s) whose monitoringstats entries should be deleted, "
        "e.g. 2021 2023",
    )

    # Without any arguments, only show the help text.
    if len(sys.argv) == 1:
        parser.print_help()
        return 0

    args = parser.parse_args(namespace=Arguments())

    if args.command == "fill":
        if args.batch_size <= 0:
            parser.error("--batch-size must be positive")
        if args.interval_minutes <= 0:
            parser.error("--interval-minutes must be positive")
        if args.count is not None and args.count <= 0:
            parser.error("--count must be positive")
        if args.count is None:
            if args.years is None:
                parser.error("one of --years or --count is required")
            if args.years <= 0:
                parser.error("--years must be positive")
    if args.command == "delete-years":
        for year in args.delete_years:
            if not 1 <= year <= 9999:
                parser.error(f"invalid year: {year}")

    # Use the same app (and thus the same database) as tools/edumfa-cron
    app = create_app("production", silent=True, script=True)
    print(f"Database: {app.config['SQLALCHEMY_DATABASE_URI']}")

    with app.app_context():
        monitoring_table = db.metadata.tables[MonitoringStats.__tablename__]
        timestamp_column = cast(Column[datetime], monitoring_table.c.timestamp)
        if args.command == "empty":
            deleted = cast(
                CursorResult[tuple[()]],
                db.session.execute(delete(monitoring_table)),
            ).rowcount
            db.session.commit()
            print(f"Deleted all {deleted} rows from monitoringstats.")
            return 0

        if args.command == "delete-years":
            total = 0
            for year in args.delete_years:
                # Compare against a timestamp range (instead of extracting the
                # year in SQL) so this works on all supported databases and can
                # use the index on the timestamp column. Both bounds are
                # shrunk by 1 microsecond so that the range is inclusive on
                # both ends even if timestamps are stored without a fractional
                # seconds part (SQLite compares them as strings).
                start = datetime(year, 1, 1) - timedelta(microseconds=1)
                end = datetime(year + 1, 1, 1) - timedelta(microseconds=1)
                deleted = cast(
                    CursorResult[tuple[()]],
                    db.session.execute(
                        delete(monitoring_table).where(
                            timestamp_column > start,
                            timestamp_column <= end,
                        )
                    ),
                ).rowcount
                db.session.commit()
                total += deleted
                print(f"Deleted {deleted} monitoringstats rows from year {year}")
            remaining = db.session.query(func.count(MonitoringStats.id)).scalar()
            print(f"Done. Deleted {total} rows in total, {remaining} rows remaining.")
            return 0

        series = generate_series(
            args.interval_minutes, args.seed, years=args.years, count=args.count
        )
        start, end = series[0][0], series[-1][0]
        n_rows = len(series) * len(STATS_KEYS)
        if args.count is not None:
            print(
                f"Generating {len(series)} runs ({args.interval_minutes} min interval, "
                f"--count {args.count}) = {n_rows} rows from {start} to {end} UTC"
            )
        else:
            print(
                f"Generating {len(series)} runs ({args.interval_minutes} min interval over "
                f"{args.years} years) = {n_rows} rows from {start} to {end} UTC"
            )

        if not args.keep_existing:
            deleted = cast(
                CursorResult[tuple[()]],
                db.session.execute(
                    delete(monitoring_table).where(
                        timestamp_column >= start, timestamp_column <= end
                    )
                ),
            ).rowcount
            db.session.commit()
            print(f"Deleted {deleted} existing rows in the generated time range")

        inserted = 0
        for i in range(0, len(series), args.batch_size):
            batch: list[MonitoringRow] = [
                {"timestamp": ts, "stats_key": key, "stats_value": values[key]}
                for ts, values in series[i : i + args.batch_size]
                for key in STATS_KEYS
            ]
            db.session.execute(insert(MonitoringStats), batch)
            db.session.commit()
            inserted += len(batch)
            if (i // args.batch_size) % 10 == 0:
                print(f"  inserted {inserted}/{n_rows} rows ...", flush=True)

        print(f"Done. Inserted {inserted} rows into monitoringstats.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
