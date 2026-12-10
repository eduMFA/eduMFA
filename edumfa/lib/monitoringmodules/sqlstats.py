#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2024 eduMFA Project-Team
# Previous authors by privacyIDEA project:
#
# 2018 Cornelius Kölbel <cornelius.koelbel@netknights.it>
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
__doc__ = """This module writes statistics data to the SQL database table "monitoringstats".
"""
import datetime
import logging
import traceback

from dateutil.tz import tzutc
from sqlalchemy import MetaData, Select, and_, create_engine, func, or_, select
from sqlalchemy.orm import scoped_session, sessionmaker

from edumfa.lib.lifecycle import register_finalizer
from edumfa.lib.monitoringmodules.base import Monitoring as MonitoringBase
from edumfa.lib.pooling import get_engine
from edumfa.lib.utils import censor_connect_string, convert_timestamp_to_utc
from edumfa.lib.utils.lttb import MIN_SAMPLE_POINTS
from edumfa.models import MonitoringStats

log = logging.getLogger(__name__)

metadata = MetaData()


class Monitoring(MonitoringBase):
    def __init__(self, config=None):
        self.name = "sqlstats"
        self.config = config or {}
        self.engine = get_engine(self.name, self._create_engine)
        # create a configured "Session" class. ``scoped_session`` is not
        # necessary because we do not share session objects among threads.
        # We use it anyway as a safety measure.
        Session = scoped_session(sessionmaker(bind=self.engine))
        self.session = Session()
        # Ensure that the connection gets returned to the pool when the request has
        # been handled. This may close an already-closed session, but this is not a problem.
        register_finalizer(self.session.close)
        self.session._model_changes = {}

    def _create_engine(self):
        """
        :return: a new SQLAlchemy engine connecting to the database specified in EDUMFA_MONITORING_SQL_URI.
        """
        # an Engine, which the Session will use for connection
        # resources
        connect_string = self.config.get(
            "EDUMFA_MONITORING_SQL_URI", self.config.get("SQLALCHEMY_DATABASE_URI")
        )
        log.debug(f"using the connect string {censor_connect_string(connect_string)}")
        try:
            pool_size = self.config.get("EDUMFA_MONITORING_POOL_SIZE", 20)
            engine = create_engine(
                connect_string,
                pool_size=pool_size,
                pool_recycle=self.config.get("EDUMFA_MONITORING_POOL_RECYCLE", 600),
            )
            log.debug(f"Using SQL pool size of {pool_size}")
        except TypeError:
            # SQLite does not support pool_size
            engine = create_engine(connect_string)
            log.debug("Using no SQL pool_size.")
        return engine

    def add_value(self, stats_key, stats_value, timestamp, reset_values=False):
        utc_timestamp = convert_timestamp_to_utc(timestamp)
        try:
            ms = MonitoringStats(utc_timestamp, stats_key, stats_value)
            self.session.add(ms)
            self.session.commit()
            if reset_values:
                # Successfully saved the new stats entry, so remove old entries
                self.session.query(MonitoringStats).filter(
                    and_(
                        MonitoringStats.stats_key == stats_key,
                        MonitoringStats.timestamp < utc_timestamp,
                    )
                ).delete()
                self.session.commit()
        except Exception as exx:  # pragma: no cover
            log.error(f"exception {exx!r}")
            log.error(f"DATA: {stats_key} -> {stats_value}")
            log.debug(traceback.format_exc())
            self.session.rollback()

        finally:
            self.session.close()

    def delete(self, stats_key, start_timestamp, end_timestamp):
        r = None
        conditions = [MonitoringStats.stats_key == stats_key]
        if start_timestamp:
            utc_start_timestamp = convert_timestamp_to_utc(start_timestamp)
            conditions.append(MonitoringStats.timestamp >= utc_start_timestamp)
        if end_timestamp:
            utc_end_timestamp = convert_timestamp_to_utc(end_timestamp)
            conditions.append(MonitoringStats.timestamp <= utc_end_timestamp)
        try:
            r = (
                self.session.query(MonitoringStats)
                .filter(and_(True, *conditions))
                .delete()
            )
            self.session.commit()
        except Exception as exx:  # pragma: no cover
            log.error(f"exception {exx!r}")
            log.error(f"could not delete statskeys {stats_key}")
            log.debug(traceback.format_exc())
            self.session.rollback()

        finally:
            self.session.close()

        return r

    def get_keys(self) -> list[str]:
        """Return a list of all stored keys."""
        try:
            query = select(MonitoringStats.stats_key).distinct()
            return list(self.session.execute(query).scalars())
        finally:
            self.session.close()

    def get_values(
        self,
        stats_key: str,
        start_timestamp: datetime.datetime | None = None,
        end_timestamp: datetime.datetime | None = None,
        date_strings: bool = False,
        max_points: int | None = None,
    ) -> list[tuple[datetime.datetime, int]]:
        """
        Return values in timestamp order, optionally limiting SQL candidates.

        max_points is a candidate budget of at least MIN_SAMPLE_POINTS, including
        the endpoints. It can exceed the API's final output limit because LTTB
        reduces these candidates again. None requests the complete history.
        """
        if max_points is not None and max_points < MIN_SAMPLE_POINTS:
            raise ValueError("max_points must be at least 3")

        values: list[tuple[datetime.datetime, int]] = []

        try:
            conditions = [MonitoringStats.stats_key == stats_key]
            if start_timestamp:
                utc_start_timestamp = convert_timestamp_to_utc(start_timestamp)
                conditions.append(MonitoringStats.timestamp >= utc_start_timestamp)
            if end_timestamp:
                utc_end_timestamp = convert_timestamp_to_utc(end_timestamp)
                conditions.append(MonitoringStats.timestamp <= utc_end_timestamp)
            query = select(
                MonitoringStats.timestamp, MonitoringStats.stats_value
            ).where(*conditions)
            if max_points is not None:
                query = self._sample_values(query, max_points)
            else:
                query = query.order_by(MonitoringStats.timestamp)
            values = [
                (timestamp.replace(tzinfo=tzutc()), value)
                for timestamp, value in self.session.execute(query)
            ]
        except Exception as exx:
            log.error(f"exception {exx!r}")
            log.error("could not fetch monitoring values")
            log.debug(traceback.format_exc())
            self.session.rollback()
            # Preserve legacy unlimited-read behavior while allowing chart
            # requests to distinguish a failed query from an empty time range.
            if max_points is not None:
                raise

        finally:
            self.session.close()

        return values

    def get_sampled_values(
        self,
        stats_key: str,
        start_timestamp: datetime.datetime | None,
        end_timestamp: datetime.datetime | None,
        max_points: int,
    ) -> list[tuple[datetime.datetime, int]]:
        """
        Return at most max_points candidates, including the range endpoints.

        The budget must be at least MIN_SAMPLE_POINTS. The API supplies a larger
        candidate budget than its requested final LTTB output count.
        """
        return self.get_values(
            stats_key, start_timestamp, end_timestamp, max_points=max_points
        )

    @staticmethod
    def _sample_values(
        query: Select[tuple[datetime.datetime, int]], max_points: int
    ) -> Select[tuple[datetime.datetime, int]]:
        """
        Build a single query returning at most max_points candidate rows.

        First number the time-ordered rows and count the history in one snapshot.
        Then separate the endpoints and split the interior into equal-sized
        buckets. Finally rank each bucket by value to retain its minimum and
        maximum, resolving ties by timestamp order.

        Each bucket uses at most two slots after reserving the two endpoints.
        For a three-point budget, keep just the interior maximum. Histories
        already within the budget pass through unchanged.
        """
        bucket_count = max(1, (max_points - 2) // 2)
        ordered = query.add_columns(
            func.row_number()
            .over(order_by=MonitoringStats.timestamp)
            .label("position"),
            func.count().over().label("total"),
        ).subquery()
        endpoint = or_(ordered.c.position == 1, ordered.c.position == ordered.c.total)
        buckets = select(
            ordered,
            endpoint.label("endpoint"),
            func.ntile(bucket_count)
            .over(partition_by=endpoint, order_by=ordered.c.position)
            .label("bucket"),
        ).subquery()
        partition = (buckets.c.endpoint, buckets.c.bucket)
        ranked = select(
            buckets,
            func.row_number()
            .over(
                partition_by=partition,
                order_by=(buckets.c.stats_value, buckets.c.position),
            )
            .label("min_rank"),
            func.row_number()
            .over(
                partition_by=partition,
                order_by=(buckets.c.stats_value.desc(), buckets.c.position),
            )
            .label("max_rank"),
        ).subquery()
        keep = [
            ranked.c.total <= max_points,
            ranked.c.endpoint,
            ranked.c.max_rank == 1,
        ]
        # With three slots, the two endpoints leave room for only one extremum.
        if max_points > MIN_SAMPLE_POINTS:
            keep.append(ranked.c.min_rank == 1)
        return (
            select(ranked.c.timestamp, ranked.c.stats_value)
            .where(or_(*keep))
            .order_by(ranked.c.position)
        )

    def get_last_value(self, stats_key):
        val = None
        try:
            s = (
                self.session.query(MonitoringStats)
                .filter(MonitoringStats.stats_key == stats_key)
                .order_by(MonitoringStats.timestamp.desc())
                .first()
            )
            if s:
                val = s.stats_value
        except Exception as exx:  # pragma: no cover
            log.error(f"exception {exx!r}")
            log.error("could not fetch list of keys")
            log.debug(traceback.format_exc())
            self.session.rollback()

        finally:
            self.session.close()

        return val
