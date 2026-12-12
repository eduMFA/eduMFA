import datetime
import os
import tempfile
import unittest
from unittest import mock

from sqlalchemy.exc import OperationalError

from click.testing import CliRunner

from edumfa.app import create_app
from edumfa.commands.manage.main import cli as edumfa_manage
from edumfa.lib.auditmodules.sqlaudit import LogEntry
from edumfa.models import Challenge, EventHandler, JwtBlocklist, Policy, db


class EduMfaManageStartupTestCase(unittest.TestCase):
    def test_01_invalid_config_file_from_env_fails_during_app_startup(self):
        with tempfile.NamedTemporaryFile("w", suffix=".py") as config_file:
            config_file.write("this is not valid python config\n")
            config_file.flush()

            result = CliRunner().invoke(
                edumfa_manage,
                ["--quiet", "create_enckey"],
                env={"EDUMFA_CONFIGFILE": config_file.name},
            )

        self.assertEqual(result.exit_code, 1)
        self.assertIsInstance(result.exception, SyntaxError)
        self.assertIn("ERROR: edumfa create_app could not read", result.output)
        self.assertIn(config_file.name, result.output)
        self.assertIn("Reason: invalid syntax", result.output)

    def test_02_missing_config_file_from_env_fails_during_app_startup(self):
        with tempfile.TemporaryDirectory() as config_dir:
            missing_config_file = os.path.join(config_dir, "missing-edumfa.cfg")
            result = CliRunner().invoke(
                edumfa_manage,
                ["--quiet", "create_enckey"],
                env={"EDUMFA_CONFIGFILE": missing_config_file},
            )

        self.assertEqual(result.exit_code, 1)
        self.assertIsInstance(result.exception, OSError)
        self.assertIn("WARNING: edumfa create_app has no access", result.output)
        self.assertIn(missing_config_file, result.output)


class ScriptsTestCase(unittest.TestCase):
    app = None
    app_context = None

    @classmethod
    def setUpClass(cls):
        cls.app = create_app(config_name="testing", config_file="", silent=True)
        cls.app_context = cls.app.app_context()
        cls.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.commit()
        db.session.close()

    @classmethod
    def tearDownClass(cls):
        db.drop_all()
        db.engine.dispose()
        cls.app_context.pop()

    def test_maintenance_clean_challenges(self) -> None:
        Challenge("expired", validitytime=-3600).save()
        Challenge("active", validitytime=3600).save()

        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["maintenance", "clean_challenges"])

        assert result.exit_code == 0, result.output
        assert "Deleted 1 expired challenges." in result.output
        assert [challenge.serial for challenge in Challenge.query.all()] == ["active"]

        # A database error is caught and reported as a failure message
        with mock.patch.object(
            db.session,
            "commit",
            side_effect=OperationalError("", {}, Exception("TestMessage")),
        ):
            result = runner.invoke(edumfa_manage, ["maintenance", "clean_challenges"])
        db.session.rollback()
        assert result.exit_code == 1, result.output
        assert (
            "Could not delete expired challenges. See the log for more information."
            in result.output
        )

    def test_maintenance_clean_jwt_blocklist(self) -> None:
        now = datetime.datetime.now(datetime.UTC)
        JwtBlocklist(now - datetime.timedelta(hours=1), "expired").save()
        JwtBlocklist(now + datetime.timedelta(hours=1), "active").save()

        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["maintenance", "clean_jwt_blocklist"])

        assert result.exit_code == 0, result.output
        assert "Deleted 1 expired JWT blocklist entries." in result.output
        assert [entry.nonce for entry in JwtBlocklist.query.all()] == ["active"]

        # A database error is caught and reported as a failure message
        with mock.patch("edumfa.models.sessionmaker") as mock_sessionmaker:
            mock_sessionmaker.return_value.begin.side_effect = OperationalError(
                "", {}, Exception("TestMessage")
            )
            result = runner.invoke(
                edumfa_manage, ["maintenance", "clean_jwt_blocklist"]
            )
        assert result.exit_code == 1, result.output
        assert (
            "Could not delete expired blocklist entries. See the log for more information."
            in result.output
        )

    def test_01_edumfa_admin(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(
            edumfa_manage, ["admin", "add", "Admin-User"], input="Test\nTest"
        )
        assert result.exit_code == 0
        assert "was registered successfully" in result.output
        result = runner.invoke(edumfa_manage, ["admin", "list"])
        assert result.exit_code == 0
        assert "Admin-User" in result.output
        result = runner.invoke(edumfa_manage, ["admin", "delete", "Admin-User"])
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["admin", "list"])
        assert result.exit_code == 0
        assert "Admin-User" not in result.output
        result = runner.invoke(edumfa_manage, ["admin", "delete", "Admin-User"])
        assert result.exit_code == 1
        result = runner.invoke(
            edumfa_manage, ["admin", "add", "Admin-User", "-p", "Test"]
        )
        assert result.exit_code == 0
        assert "was registered successfully" in result.output

    def test_02_edumfa_resolvers(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["resolver", "list"])
        assert result.exit_code == 0
        result = runner.invoke(
            edumfa_manage, ["resolver", "create_internal", "test-resolver"]
        )
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["resolver", "list"])
        assert result.exit_code == 0
        assert "test-resolver" in result.output

    def test_03_edumfa_realms(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["realm", "list"])
        assert result.exit_code == 0
        result = runner.invoke(
            edumfa_manage, ["resolver", "create_internal", "test-resolver"]
        )
        assert result.exit_code == 0
        result = runner.invoke(
            edumfa_manage, ["realm", "create", "test-realm", "test-resolver"]
        )
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["realm", "delete", "test-realm"])
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["realm", "delete", "test-realm"])
        assert result.exit_code == 1

    def test_04_edumfa_event(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["event", "list"])
        assert result.exit_code == 0
        result = runner.invoke(
            edumfa_manage, ["event", "import", "-f", "tests/testdata/event.conf"]
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 3
        result = runner.invoke(
            edumfa_manage, ["event", "e_import", "-f", "tests/testdata/event.conf"]
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 3
        assert "Event reset exists" in result.output
        result = runner.invoke(
            edumfa_manage, ["event", "import", "-u", "-f", "tests/testdata/event.conf"]
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 3
        assert "Updated" in result.output

        event = "enroll"
        handlermodule = "usernotice"
        action = "email"
        condition = "always"
        options = {}
        conditions = {"user_type": "admin"}
        eh1 = EventHandler(
            "event-test",
            event,
            handlermodule=handlermodule,
            action=action,
            condition=condition,
            options=options,
            conditions=conditions,
        )
        eh1.save()
        events = EventHandler.query.all()
        assert len(events) == 4
        result = runner.invoke(
            edumfa_manage, ["event", "import", "-u", "-f", "tests/testdata/event.conf"]
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 4
        assert "Updated" in result.output
        result = runner.invoke(
            edumfa_manage,
            ["event", "import", "-c", "-u", "-f", "tests/testdata/event.conf"],
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 3
        assert "Added" in result.output
        event = "enroll"
        handlermodule = "usernotice"
        action = "email"
        condition = "always"
        options = {}
        conditions = {"user_type": "admin"}
        eh1 = EventHandler(
            "event-test-2",
            event,
            handlermodule=handlermodule,
            action=action,
            condition=condition,
            options=options,
            conditions=conditions,
        )
        eh1.save()
        events = EventHandler.query.all()
        assert len(events) == 4
        result = runner.invoke(
            edumfa_manage,
            ["event", "import", "-p", "-u", "-f", "tests/testdata/event.conf"],
        )
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert "event-test-2" not in [e.name for e in events]
        assert len(events) == 3
        assert "Purged" in result.output

        result = runner.invoke(edumfa_manage, ["event", "delete", str(events[0].id)])
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert len(events) == 2
        disable = events[1].id
        result = runner.invoke(edumfa_manage, ["event", "disable", str(disable)])
        assert result.exit_code == 0
        events = EventHandler.query.all()
        assert not [x for x in events if x.id == disable][0].active
        result = runner.invoke(edumfa_manage, ["event", "list"])
        assert result.exit_code == 0

    def test_05_edumfa_policy(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["policy", "list"])
        assert result.exit_code == 0
        result = runner.invoke(
            edumfa_manage, ["policy", "import", "-f", "tests/testdata/policy.conf"]
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 2
        assert (
            "Added policy hide_welcome with result 1\nAdded policy user-UI-TOTP with result 2"
            in result.output
        )

        # Test non updating import
        result = runner.invoke(
            edumfa_manage, ["policy", "import", "-f", "tests/testdata/policy.conf"]
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 2
        assert (
            "Policy hide_welcome exists and -u is not specified, skipping import.\nPolicy user-UI-TOTP exists and -u is not specified, skipping import."
            in result.output
        )

        # Test Updating Policies
        policies[0].active = False
        result = runner.invoke(
            edumfa_manage,
            ["policy", "import", "-u", "-f", "tests/testdata/policy.conf"],
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 2
        assert (
            "Updated policy hide_welcome with result 1\nUpdated policy user-UI-TOTP with result 2"
            in result.output
        )
        assert policies[0].active

        Policy(name="ui-totp", active=True).save()
        policies = Policy.query.all()
        assert len(policies) == 3
        result = runner.invoke(
            edumfa_manage,
            ["policy", "import", "-u", "-f", "tests/testdata/policy.conf"],
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 3

        result = runner.invoke(
            edumfa_manage,
            ["policy", "import", "-c", "-u", "-f", "tests/testdata/policy.conf"],
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 2
        assert "Deleted policy ui-totp with result 3" in result.output

        Policy(name="ui-totp", active=True).save()
        result = runner.invoke(
            edumfa_manage,
            ["policy", "import", "-p", "-u", "-f", "tests/testdata/policy.conf"],
        )
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 2
        self.assertRegex(
            result.output, r"(?m)^Purged policy ui-totp with result [1-9]\d*$"
        )

        result = runner.invoke(edumfa_manage, ["policy", "delete", "hide_welcome"])
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert len(policies) == 1

        result = runner.invoke(edumfa_manage, ["policy", "disable", "user-UI-TOTP"])
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert not policies[0].active

        result = runner.invoke(edumfa_manage, ["policy", "enable", "user-UI-TOTP"])
        assert result.exit_code == 0
        policies = Policy.query.all()
        assert policies[0].active

    def test_06_core_commands(self):
        runner = self.app.test_cli_runner()
        dir = tempfile.mkdtemp()
        path = os.path.join(dir, "something")
        self.app.config.update({"EDUMFA_AUDIT_KEY_PRIVATE": path})
        result = runner.invoke(edumfa_manage, ["create_audit_keys"])
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["create_audit_keys"])
        assert result.exit_code == 1
        os.remove(path)
        self.app.config.update({"EDUMFA_ENCFILE": path})
        result = runner.invoke(edumfa_manage, ["create_enckey"])
        assert result.exit_code == 0
        result = runner.invoke(edumfa_manage, ["create_enckey"])
        assert result.exit_code == 1
        os.remove(path)
        os.rmdir(dir)

    def test_07_audit_rotate(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(edumfa_manage, ["audit", "rotate"])
        assert result.exit_code == 0
        assert (
            "Cleaning up with high: 10000, low: 5000.\nThe log audit log has 0 entries, the last one is 0"
            in result.output
        )

        for i in range(0, 20_000):
            db.session.add(LogEntry())

        db.session.commit()
        result = runner.invoke(edumfa_manage, ["audit", "rotate"])
        assert result.exit_code == 0
        assert (
            "Cleaning up with high: 10000, low: 5000.\nThe log audit log has 20000 entries, the last one is 20000\nMore than 10000 entries, deleting...\nDeleting entries smaller than 15000\n"
            in result.output
        )

        LogEntry.query.delete()

        l = LogEntry()
        l.date = datetime.datetime.now() - datetime.timedelta(days=365)
        l.save()
        assert len(LogEntry.query.all()) == 1
        result = runner.invoke(edumfa_manage, ["audit", "rotate", "--age", "30"])
        assert result.exit_code == 0
        db.session.remove()
        assert len(LogEntry.query.all()) == 0
