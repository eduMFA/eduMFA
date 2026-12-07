"""Rename the policy action edupush_push_force_app_pin to edupush_force_app_pin

Revision ID: ea324294cdcb
Revises: 20f39dad5d69
Create Date: 2026-12-07 12:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = "ea324294cdcb"
down_revision = "20f39dad5d69"

import sqlalchemy as sa
from alembic import op

OLD_ACTION = "edupush_push_force_app_pin"
NEW_ACTION = "edupush_force_app_pin"

policy_table = sa.table(
    "policy",
    sa.column("id", sa.Integer),
    sa.column("action", sa.Unicode),
)


def _rename_action(bind, old, new):
    """Rename the action ``old`` to ``new`` in the action string of all policies."""
    migrated = 0
    for policy_id, action in bind.execute(
        sa.select(policy_table.c.id, policy_table.c.action)
    ):
        # the action string is a comma separated list, parsed the same way in models.py
        parts = [
            part.replace(old, new, 1) if part.partition("=")[0].strip() == old else part
            for part in (action or "").split(",")
        ]
        new_action = ",".join(parts)
        if new_action != action:
            bind.execute(
                sa.update(policy_table)
                .where(policy_table.c.id == policy_id)
                .values(action=new_action)
            )
            migrated += 1
            print(f" -> policy id {policy_id}: {action!r} -> {new_action!r}")
    print(f" -> Renamed the action in {migrated} policies.")


def upgrade():
    print(f"Renaming policy action {OLD_ACTION!r} to {NEW_ACTION}!r")
    _rename_action(op.get_bind(), OLD_ACTION, NEW_ACTION)


def downgrade():
    print(f"Renaming policy action {NEW_ACTION!r} back to {OLD_ACTION!r}")
    _rename_action(op.get_bind(), NEW_ACTION, OLD_ACTION)
