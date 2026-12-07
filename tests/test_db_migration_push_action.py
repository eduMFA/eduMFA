#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
#
# Copyright (c) 2026 eduMFA Project-Team
# Previous authors see copyright notice in the respective source file.
#
# This code is free software; you can redistribute it and/or
# modify it under the terms of the GNU AFFERO GENERAL PUBLIC LICENSE
# as published by the Free Software Foundation; either version 3
# of the License, or (at your option) any later version.
#
# This code is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU AFFERO GENERAL PUBLIC LICENSE for more details.
#
# You should have received a copy of the GNU AffERO General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
"""
Tests for the database migration ea324294cdcb, which renames the policy action
edupush_push_force_app_pin to edupush_force_app_pin.
"""

import importlib.util
from pathlib import Path

from edumfa.models import Policy, db

from .base import MyTestCase

MIGRATION_FILE = (
    Path(__file__).resolve().parent.parent
    / "migrations"
    / "versions"
    / "ea324294cdcb_.py"
)

OLD_ACTION = "edupush_push_force_app_pin"
NEW_ACTION = "edupush_force_app_pin"


def load_migration():
    spec = importlib.util.spec_from_file_location(
        "edumfa_migration_ea324294cdcb", MIGRATION_FILE
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PushActionMigrationTestCase(MyTestCase):
    policy_names = ["mig1", "mig2", "mig3"]

    def tearDown(self):
        for name in self.policy_names:
            Policy.query.filter_by(name=name).delete()
        db.session.commit()
        super().tearDown()

    def test_01_upgrade_and_downgrade(self):
        migration = load_migration()
        cases = {
            "mig1": OLD_ACTION,
            "mig2": f"enable, {OLD_ACTION}, disable",
            # the old name in a value (key=value) must not be renamed
            "mig3": f"hide_tokeninfo={OLD_ACTION}",
        }
        for name, action in cases.items():
            db.session.add(Policy(name, action=action, scope="enrollment"))
        db.session.commit()

        # the upgrade renames the action key in mig1 and mig2 only
        migration._rename_action(db.session.connection(), OLD_ACTION, NEW_ACTION)
        db.session.commit()
        self.assertEqual(NEW_ACTION, Policy.query.filter_by(name="mig1").first().action)
        self.assertEqual(
            f"enable, {NEW_ACTION}, disable",
            Policy.query.filter_by(name="mig2").first().action,
        )
        self.assertEqual(cases["mig3"], Policy.query.filter_by(name="mig3").first().action)

        # running the upgrade again changes nothing
        migration._rename_action(db.session.connection(), OLD_ACTION, NEW_ACTION)
        db.session.commit()
        self.assertEqual(NEW_ACTION, Policy.query.filter_by(name="mig1").first().action)

        # the downgrade renames the action back
        migration._rename_action(db.session.connection(), NEW_ACTION, OLD_ACTION)
        db.session.commit()
        self.assertEqual(OLD_ACTION, Policy.query.filter_by(name="mig1").first().action)
        self.assertEqual(
            f"enable, {OLD_ACTION}, disable",
            Policy.query.filter_by(name="mig2").first().action,
        )
        self.assertEqual(cases["mig3"], Policy.query.filter_by(name="mig3").first().action)
