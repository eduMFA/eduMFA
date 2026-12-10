from unittest.mock import patch

from edumfa.lib.error import UserError
from edumfa.lib.policy import ACTION, SCOPE, delete_policy, set_policy
from edumfa.lib.token import get_one_token, init_token, remove_token
from edumfa.lib.user import User

from .base import MyApiTestCase


class SelfServiceIdentityTestCase(MyApiTestCase):
    serial = "SELF-SERVICE-IDENTITY"

    def setUp(self) -> None:
        super().setUp()
        self.setUp_user_realms()
        self.authenticate_selfservice_user()
        init_token(
            {"serial": self.serial, "type": "spass"},
            user=User("selfservice", self.realm1),
        )
        self.addCleanup(remove_token, self.serial)

    def test_own_tokens_use_the_session_resolver(self) -> None:
        response = self.app.test_client().get(
            "/token/",
            query_string={"resolver": "nonexistent-resolver"},
            headers={"Authorization": self.at_user},
        )

        self.assertEqual(response.status_code, 200, response.data)
        tokens = response.get_json()["result"]["value"]["tokens"]
        self.assertEqual([token["serial"] for token in tokens], [self.serial])

    def test_own_token_update_ignores_a_bogus_resolver(self) -> None:
        description = "Updated by token owner"
        response = self.app.test_client().post(
            "/token/description",
            data={
                "serial": self.serial,
                "description": description,
                "resolver": "nonexistent-resolver",
            },
            headers={"Authorization": self.at_user},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.get_json()["result"]["value"], 1)
        self.assertEqual(
            get_one_token(serial=self.serial).token.description, description
        )

    def test_token_access_requires_a_resolved_session_user(self) -> None:
        missing_user = User("missing-user", self.realm1, resolver=self.resolvername1)
        self.assertEqual(missing_user.uid, "")
        for lookup_error in (None, UserError("User store unavailable")):
            with (
                self.subTest(lookup_error=lookup_error),
                patch(
                    "edumfa.api.before_after.get_user_from_param",
                    return_value=missing_user,
                    side_effect=lookup_error,
                ),
                patch("edumfa.api.before_after.get_token_owner") as get_token_owner,
            ):
                response = self.app.test_client().get(
                    "/token/",
                    query_string={"serial": self.serial},
                    headers={"Authorization": self.at_user},
                )
                self.assertEqual(response.status_code, 401, response.data)
                get_token_owner.assert_not_called()

    def test_audit_uses_the_session_resolver_for_visibility_policies(self) -> None:
        policy = "selfservice_audit_visibility"
        set_policy(
            policy,
            scope=SCOPE.USER,
            action=[ACTION.AUDIT, f"{ACTION.HIDE_AUDIT_COLUMNS}=client"],
            resolver=self.resolvername1,
        )
        self.addCleanup(delete_policy, policy)

        response = self.app.test_client().get(
            "/audit/",
            query_string={"resolver": "nonexistent-resolver"},
            headers={"Authorization": self.at_user},
        )

        self.assertEqual(response.status_code, 200, response.data)
        audit = response.get_json()["result"]["value"]
        self.assertNotIn("client", audit["auditcolumns"])
        self.assertTrue(audit["auditdata"])
        for entry in audit["auditdata"]:
            self.assertEqual(entry["user"], "selfservice")
            self.assertEqual(entry["resolver"], self.resolvername1)
            self.assertNotIn("client", entry)

    def test_system_lookups_use_the_session_resolver_for_policies(self) -> None:
        policy = "selfservice_enrollment_lookups"
        set_policy(
            policy,
            scope=SCOPE.USER,
            action=["enrollRADIUS", "enrollCERTIFICATE"],
            resolver=self.resolvername1,
        )
        self.addCleanup(delete_policy, policy)

        for endpoint in ("/system/names/radius", "/system/names/caconnector"):
            with self.subTest(endpoint=endpoint):
                response = self.app.test_client().get(
                    endpoint,
                    query_string={"resolver": "nonexistent-resolver"},
                    headers={"Authorization": self.at_user},
                )

                self.assertEqual(response.status_code, 200, response.data)
                self.assertTrue(response.get_json()["result"]["status"])
