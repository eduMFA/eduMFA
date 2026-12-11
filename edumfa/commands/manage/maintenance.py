#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2026 eduMFA Project-Team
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
from flask.cli import AppGroup

from edumfa.models import JwtBlocklist, cleanup_challenges

maintenance_cli = AppGroup("maintenance", help="Maintain the eduMFA database")


@maintenance_cli.command("clean_challenges")
def clean_challenges() -> None:
    """Delete expired challenges from the database."""
    cleanup_challenges()


@maintenance_cli.command("clean_jwt_blocklist")
def clean_jwt_blocklist() -> None:
    """Delete expired JWT blocklist entries from the database."""
    JwtBlocklist.blocklist_janitor()
