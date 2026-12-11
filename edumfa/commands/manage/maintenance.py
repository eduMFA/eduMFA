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
import click
from flask.cli import AppGroup

from edumfa.models import JwtBlocklist, cleanup_challenges

maintenance_cli = AppGroup("maintenance", help="Maintain the eduMFA database")


@maintenance_cli.command("clean_challenges")
def clean_challenges() -> None:
    """Delete expired challenges from the database."""
    deleted_challenges = cleanup_challenges()
    if deleted_challenges < 0:
        raise click.ClickException(
            "Could not delete expired challenges. See the log for more information."
        )
    click.echo(f"Deleted {deleted_challenges} expired challenges.")


@maintenance_cli.command("clean_jwt_blocklist")
def clean_jwt_blocklist() -> None:
    """Delete expired JWT blocklist entries from the database."""
    deleted_entries = JwtBlocklist.blocklist_janitor()
    if deleted_entries < 0:
        raise click.ClickException(
            "Could not delete expired blocklist entries. See the log for more information."
        )
    click.echo(f"Deleted {deleted_entries} expired JWT blocklist entries.")
