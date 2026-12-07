#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2024 eduMFA Project-Team
# Previous authors by privacyIDEA project:
#
# 2018 Cornelius Kölbel, <cornelius.koelbel@netknights.it>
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
"""
This endpoint is used fetch monitoring/statistics data

The code of this module is tested in tests/test_api_monitoring.py
"""

import logging

from flask import Blueprint, g, request

from edumfa.api.lib.prepolicy import check_base_action, prepolicy
from edumfa.api.lib.utils import getParam, send_result
from edumfa.lib.error import ParameterError
from edumfa.lib.log import log_with
from edumfa.lib.lttb import lttb
from edumfa.lib.monitoringstats import (
    delete_stats,
    get_last_value,
    get_stats_keys,
    get_values,
)
from edumfa.lib.policy import ACTION
from edumfa.lib.token import count_users_with_token
from edumfa.lib.tokenclass import AUTH_DATE_FORMAT
from edumfa.lib.utils import parse_legacy_time

log = logging.getLogger(__name__)

monitoring_blueprint = Blueprint("monitoring_blueprint", __name__)


MIN_DOWNSAMPLE_POINTS = 3
MAX_DOWNSAMPLE_POINTS = 10_000
LTTB_CANDIDATE_MULTIPLIER = 10


def _parse_max_points(value: object) -> int | None:
    if value in (None, ""):
        return None
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        raise ParameterError("max_points must be an integer")
    try:
        max_points = int(value)
    except ValueError as ex:
        raise ParameterError("max_points must be an integer") from ex
    if not MIN_DOWNSAMPLE_POINTS <= max_points <= MAX_DOWNSAMPLE_POINTS:
        raise ParameterError(
            f"max_points must be between {MIN_DOWNSAMPLE_POINTS} "
            f"and {MAX_DOWNSAMPLE_POINTS}"
        )
    return max_points


@monitoring_blueprint.route("/", methods=["GET"])
@monitoring_blueprint.route("/<stats_key>", methods=["GET"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.STATISTICSREAD)
def get_statistics(stats_key=None):
    """
    Return the available statistics keys when no ``stats_key`` is specified.
    Provide ``stats_key`` in the path or as a query parameter on ``/monitoring/``
    to fetch that key's data. Use the query parameter for keys containing slashes.

    :param stats_key: The key of the statistics data to fetch, given in the URL
                      path. If no ``stats_key`` is given, all available
                      statistics keys are returned.
    :query stats_key: The key of the statistics data to fetch, as an alternative
                      to the URL path.
    :query start: Only fetch data after this timestamp, e.g. "2010-12-31 22:00+0200".
                  If the timezone is omitted, the server's local time is assumed.
    :query end: Only fetch data before this timestamp (same format as ``start``).
    :query max_points: Downsample the fetched data to at most this many points
                       (between 3 and 10000) using the LTTB algorithm.
    :return: A list of all available statistics keys if no ``stats_key`` is given,
             otherwise a list of ``[timestamp, value]`` pairs of the requested key.
    """
    if stats_key is None:
        stats_key = request.args.get("stats_key")
    if stats_key is None:
        stats_keys = get_stats_keys()
        g.audit_object.log({"success": True})
        return send_result(stats_keys)
    else:
        param = request.all_data
        start = getParam(param, "start")
        if start:
            start = parse_legacy_time(start, return_date=True)
        end = getParam(param, "end")
        if end:
            end = parse_legacy_time(end, return_date=True)
        max_points = _parse_max_points(getParam(param, "max_points"))
        candidate_limit = (
            max_points * LTTB_CANDIDATE_MULTIPLIER if max_points is not None else None
        )
        values = get_values(
            stats_key=stats_key,
            start_timestamp=start,
            end_timestamp=end,
            max_points=candidate_limit,
        )
        if max_points is not None:
            values = lttb(values, max_points, x_key=lambda d: d.timestamp())
        # convert timestamps to strings
        values_w_string = [(s[0].strftime(AUTH_DATE_FORMAT), s[1]) for s in values]
        g.audit_object.log({"success": True})
        return send_result(values_w_string)


@monitoring_blueprint.route("/<stats_key>", methods=["DELETE"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.STATISTICSDELETE)
def delete_statistics(stats_key):
    """
    Delete the statistics data of a certain stats_key.

    You can specify the start date and the end date when to delete the
    monitoring data.
    You should specify the dates including the timezone. Otherwise your client
    could send its local time and the server would interpret it as its own local
    time which would result in deleting unexpected entries.

    You can specify the dates like 2010-12-31 22:00+0200

    :param stats_key: The key of the statistics data to delete, given in the
                      URL path.
    :query start: Only delete data after this timestamp.
    :query end: Only delete data before this timestamp.
    :return: The number of deleted entries.
    """
    param = request.all_data
    start = getParam(param, "start")
    if start:
        start = parse_legacy_time(start, return_date=True)
    end = getParam(param, "end")
    if end:
        end = parse_legacy_time(end, return_date=True)
    r = delete_stats(stats_key, start, end)
    g.audit_object.log({"success": True})
    return send_result(r)


@monitoring_blueprint.route("/<stats_key>/last", methods=["GET"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.STATISTICSREAD)
def get_statistics_last(stats_key):
    """
    Get the last value of the stats key

    :param stats_key: The key of the statistics data, given in the URL path.
    :return: The last recorded value of the requested stats key.
    """
    last_value = get_last_value(stats_key)
    g.audit_object.log({"success": True})
    return send_result(last_value)


# TODO in eduMFA v3.0.0 move this under /monitoring - likely by moving
# stats_keys under an additional prefix. Or the other way around.
stats_blueprint = Blueprint("stats_blueprint", __name__)


@stats_blueprint.route("/current/users_with_token", methods=["GET"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.STATISTICSREAD)
def count_users_with_tokens() -> int:
    """
    Returns the number of users in all realms which have a token.

    Please note that the split between ``/monitoring`` and ``/stats`` is
    temporary until eduMFA v3.0.0.
    """
    param = request.all_data
    tokentype = getParam(param, "type", True)
    realm = getParam(param, "realm", True)
    active = getParam(param, "active", True)

    if active:
        active = active.lower() == "true"

    users_with_token = count_users_with_token(
        realm=realm, active=active, tokentype=tokentype
    )
    g.audit_object.log({"success": True})
    return send_result(users_with_token)
