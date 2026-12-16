#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2024 eduMFA Project-Team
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

import os

import click
from flask.cli import FlaskGroup, run_command

from edumfa.app import create_app
from edumfa.commands.manage.admin import admin_cli
from edumfa.commands.manage.api import api_cli
from edumfa.commands.manage.audit import audit_cli, rotate_audit
from edumfa.commands.manage.authcache import authcache_cli
from edumfa.commands.manage.backup import backup_cli
from edumfa.commands.manage.ca import ca_cli
from edumfa.commands.manage.config import config_cli
from edumfa.commands.manage.core import (
    create_audit_keys,
    create_enckey,
    create_pgp_keys,
    create_tables,
    drop_tables,
    encrypt_enckey,
    wait_for_db,
)
from edumfa.commands.manage.event import event_cli
from edumfa.commands.manage.hsm import hsm_cli
from edumfa.commands.manage.maintenance import maintenance_cli
from edumfa.commands.manage.policy import policy_cli
from edumfa.commands.manage.realm import realm_cli
from edumfa.commands.manage.resolver import resolver_cli
from edumfa.commands.manage.token import token_cli
from edumfa.lib.utils import get_version_number

CONTEXT_SETTINGS = dict(help_option_names=["-h", "--help"])


def _create_app():
    if not os.getenv("_EDUMFA_MANAGE_COMPLETE"):
        return create_app("production", silent=True)
    else:
        return create_app("completion")


@click.group(
    cls=FlaskGroup,
    create_app=_create_app,
    context_settings=CONTEXT_SETTINGS,
    epilog="Check out our docs at https://edumfa.readthedocs.io/ for more details",
)
@click.option("--quiet", "-q", is_flag=True, help="Run the command without output.")
def cli(quiet):
    """Management script for the eduMFA application."""
    if not quiet:
        click.echo(
            rf"""
                _       __  __ ______      
                | |     |  \/  |  ____/\    
        ___  __| |_   _| \  / | |__ /  \   
        / _ \/ _` | | | | |\/| |  __/ /\ \  
        |  __/ (_| | |_| | |  | | | / ____ \ 
        \___|\__,_|\__,_|_|  |_|_|/_/    \_\ {f"v{get_version_number()}":>12}
        """,
            err=True,
        )


cli.add_command(audit_cli)
cli.add_command(authcache_cli)
cli.add_command(admin_cli)
cli.add_command(api_cli)
cli.add_command(backup_cli)
cli.add_command(realm_cli)
cli.add_command(resolver_cli)
cli.add_command(event_cli)
cli.add_command(policy_cli)
cli.add_command(token_cli)
cli.add_command(config_cli)
cli.add_command(ca_cli)
cli.add_command(hsm_cli)
cli.add_command(maintenance_cli)

cli.add_command(create_enckey)
cli.add_command(encrypt_enckey)
cli.add_command(create_audit_keys)
cli.add_command(create_tables)
cli.add_command(create_tables, "createdb")
cli.add_command(wait_for_db)
cli.add_command(create_pgp_keys)
cli.add_command(drop_tables)
cli.add_command(drop_tables, "dropdb")
cli.add_command(rotate_audit, "rotate_audit")
cli.add_command(run_command, "runserver")
if __name__ == "__main__":
    cli()
