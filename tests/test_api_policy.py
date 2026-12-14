import logging

from testfixtures import LogCapture

from edumfa.lib.policies.conditions import (
    ConditionHandleMissingData,
    ConditionSection,
)
from edumfa.lib.policy import (
    ACTION,
    SCOPE,
    delete_policy,
    set_policy,
)
from edumfa.lib.token import init_token
from edumfa.lib.user import User
from edumfa.lib.utils.compare import Comparators

from .base import MyApiTestCase


class APIPolicyTestCase(MyApiTestCase):
    def test_00_get_policy(self):
        with self.app.test_request_context(
            "/policy/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(res.json["result"]["status"], res.json)
            self.assertEqual(res.json["result"]["value"], [], res.json)

        # test the policy export
        # first without policies (this used to fail due to an index error)
        with self.app.test_request_context(
            "/policy/export/pols.txt", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertEqual(res.mimetype, "text/plain", res)
            self.assertEqual(res.content_length, 0, res)

        # test export with a given policy
        set_policy(
            "hide_welcome",
            scope=SCOPE.WEBUI,
            action=ACTION.HIDE_WELCOME,
            client="10.1.2.3",
        )
        with self.app.test_request_context(
            "/policy/export/pols.txt", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertEqual(res.mimetype, "text/plain", res)
            self.assertGreater(res.content_length, 0, res)
            self.assertIn(b"[hide_welcome]", res.data, res)
        delete_policy("hide_welcome")

    def test_01_set_policy(self):
        self.setUp_user_realms()
        with self.app.test_request_context(
            "/policy/pol1",
            method="POST",
            data={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "check_all_resolvers": "true",
                "realm": self.realm1,
                "priority": 3,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            self.assertTrue(
                "setPolicy pol1" in result.get("value"), result.get("value")
            )

        # get the policies and see if check_all_resolvers and priority are set
        with self.app.test_request_context(
            "/policy/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            self.assertEqual(len(value), 1)
            pol1 = value[0]
            self.assertEqual(pol1.get("check_all_resolvers"), True)
            self.assertEqual(pol1.get("priority"), 3)

        # get active policies
        with self.app.test_request_context(
            "/policy/?active=true", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(res.json["result"]["status"], res.json)
            self.assertEqual(len(value), 1)
            pol1 = value[0]
            self.assertEqual(pol1.get("check_all_resolvers"), True)
            self.assertEqual(pol1.get("priority"), 3)

        # Update policy to check_all_resolvers = false and priority = 5
        with self.app.test_request_context(
            "/policy/pol1",
            method="POST",
            data={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "check_all_resolvers": "false",
                "priority": 5,
                "realm": self.realm1,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            self.assertTrue(
                "setPolicy pol1" in result.get("value"), result.get("value")
            )

        # get the policies and see if check_all_resolvers and priority are set
        with self.app.test_request_context(
            "/policy/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            self.assertEqual(len(value), 1)
            pol1 = value[0]
            self.assertEqual(pol1.get("check_all_resolvers"), False)
            self.assertEqual(pol1.get("priority"), 5)

        delete_policy("pol1")

        with self.app.test_request_context(
            "/policy/poledumfanode",
            method="POST",
            data={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "edumfanode": "Node1",
                "priority": 1,
                "realm": self.realm1,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            self.assertTrue(
                "setPolicy poledumfanode" in result.get("value"), result.get("value")
            )

        # get the policies and see if the edumfanode was set
        with self.app.test_request_context(
            "/policy/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            self.assertEqual(len(value), 1)
            pol1 = value[0]
            self.assertEqual(pol1.get("edumfanode"), ["Node1"])

        delete_policy("poledumfanode")

    def test_02_set_policy_conditions(self):
        self.setUp_user_realms()
        self.setUp_user_realm2()

        expected_conditions = [
            [
                ConditionSection.USERINFO,
                "groups",
                Comparators.CONTAINS,
                "group1",
                True,
                ConditionHandleMissingData.RAISE_ERROR.value,
            ],
            [
                ConditionSection.USERINFO,
                "type",
                Comparators.EQUALS,
                "secure",
                False,
                ConditionHandleMissingData.RAISE_ERROR.value,
            ],
            [
                ConditionSection.HTTP_REQUEST_HEADER,
                "Origin",
                Comparators.EQUALS,
                "https://localhost",
                True,
                ConditionHandleMissingData.IS_TRUE.value,
            ],
        ]

        # set a policy with conditions
        conditions = [
            [ConditionSection.USERINFO, "groups", Comparators.CONTAINS, "group1", True],
            [
                ConditionSection.USERINFO,
                "type",
                Comparators.EQUALS,
                "secure",
                False,
                None,
            ],
            [
                ConditionSection.HTTP_REQUEST_HEADER,
                "Origin",
                Comparators.EQUALS,
                "https://localhost",
                True,
                ConditionHandleMissingData.IS_TRUE.value,
            ],
        ]
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "realm": self.realm1,
                "conditions": conditions,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

        # get the policy and check its conditions
        with self.app.test_request_context(
            "/policy/cond1", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            cond1 = value[0]
            self.assertEqual(cond1["realm"], ["realm1"])
            self.assertEqual(len(cond1["conditions"]), 3)
            # order of conditions is not guaranteed
            for condition in expected_conditions:
                self.assertIn(condition, cond1["conditions"])

        # update the policy, but not its conditions
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

        # get the policy and check its conditions
        with self.app.test_request_context(
            "/policy/cond1", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            cond1 = value[0]
            self.assertEqual(cond1["realm"], [self.realm2])
            self.assertEqual(len(cond1["conditions"]), 3)
            # order of conditions is not guaranteed
            for condition in expected_conditions:
                self.assertIn(condition, cond1["conditions"])

        # update the policy conditions
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [
                        ConditionSection.USERINFO,
                        "type",
                        Comparators.EQUALS,
                        "secure",
                        True,
                    ]
                ],
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

        # get the policy and check its conditions
        with self.app.test_request_context(
            "/policy/cond1", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            cond1 = value[0]
            self.assertEqual(cond1["realm"], ["realm2"])
            self.assertEqual(len(cond1["conditions"]), 1)
            # order of conditions is not guaranteed
            self.assertIn(
                [
                    ConditionSection.USERINFO,
                    "type",
                    Comparators.EQUALS,
                    "secure",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                ],
                cond1["conditions"],
            )

        # test some invalid conditions
        # no 5-/6-tuples
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [ConditionSection.USERINFO, "type", Comparators.EQUALS, "secure"]
                ],
                "realm": "realm2",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)

        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [
                        ConditionSection.USERINFO,
                        "type",
                        Comparators.EQUALS,
                        "secure",
                        True,
                        ConditionHandleMissingData.RAISE_ERROR.value,
                        "extra",
                    ]
                ],
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            self.assertIn(
                [
                    ConditionSection.USERINFO,
                    "type",
                    Comparators.EQUALS,
                    "secure",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                ],
                cond1["conditions"],
            )

        # an empty value is allowed for all comparators that allow it ...
        for comparator in Comparators.COMPARATORS_ALLOWING_EMPTY_VALUE:
            with self.app.test_request_context(
                "/policy/cond1",
                method="POST",
                json={
                    "action": ACTION.NODETAILFAIL,
                    "client": "10.1.2.3",
                    "scope": SCOPE.AUTHZ,
                    "conditions": [
                        [ConditionSection.USERINFO, "type", comparator, "", True]
                    ],
                    "realm": self.realm2,
                },
                headers={"Authorization": self.at},
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(res.status_code, 200, res.json)

        # ... but rejected for the comparators that crash with an empty value (<, >)
        for comparator in [Comparators.SMALLER, Comparators.BIGGER]:
            with self.app.test_request_context(
                "/policy/cond1",
                method="POST",
                json={
                    "action": ACTION.NODETAILFAIL,
                    "client": "10.1.2.3",
                    "scope": SCOPE.AUTHZ,
                    "conditions": [
                        [ConditionSection.USERINFO, "type", comparator, "", True]
                    ],
                    "realm": self.realm2,
                },
                headers={"Authorization": self.at},
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(res.status_code, 400, res.json)

        # test some invalid conditions
        # no 5-/6-tuples
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [ConditionSection.USERINFO, "type", Comparators.EQUALS, "secure"]
                ],
                "realm": "realm2",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)

        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [
                        ConditionSection.USERINFO,
                        "type",
                        Comparators.EQUALS,
                        "secure",
                        True,
                        ConditionHandleMissingData.RAISE_ERROR.value,
                        "extra",
                    ]
                ],
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)

        # wrong types
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [ConditionSection.USERINFO, "type", Comparators.EQUALS, 123, False]
                ],
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)

        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [
                    [
                        ConditionSection.USERINFO,
                        "type",
                        Comparators.EQUALS,
                        "123",
                        "true",
                    ]
                ],
                "realm": self.realm2,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)

        # reset conditions
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "client": "10.1.2.3",
                "scope": SCOPE.AUTHZ,
                "conditions": [],
                "realm": "realm2",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

        with self.app.test_request_context(
            "/policy/cond1", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json["result"]["status"], res.json)
            value = res.json["result"]["value"]
            cond1 = value[0]
            self.assertEqual(cond1["realm"], [self.realm2])
            self.assertEqual(cond1["conditions"], [])

        # delete policy
        with self.app.test_request_context(
            "/policy/cond1", method="DELETE", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

    def test_03_set_adminuser_policy(self):
        self.setUp_user_realms()
        # Set an invalid admin realm throws ParameterError
        with self.app.test_request_context(
            "/policy/pol1adminuser",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "adminrealm": "test",
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(400, res.status_code)
            self.assertEqual(905, res.json["result"]["error"]["code"])

        # Set a user realm as admin realm fails
        with self.app.test_request_context(
            "/policy/pol1adminuser",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "adminrealm": self.realm1,
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(400, res.status_code)
            self.assertEqual(905, res.json["result"]["error"]["code"])

        # Set a correct admin realm
        with self.app.test_request_context(
            "/policy/pol1adminuser",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "adminrealm": "adminrealm",
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
        delete_policy("pol1adminuser")

        # Set an invalid eduMFA node throws ParameterError
        with self.app.test_request_context(
            "/policy/pol1node",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "edumfanode": "invalid_node",
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(400, res.status_code)
            self.assertEqual(905, res.json["result"]["error"]["code"])

        # Set a valid eduMFA node ("Node1" is defined in the testing config)
        with self.app.test_request_context(
            "/policy/pol1node",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "edumfanode": "Node1",
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
        delete_policy("pol1node")

        # Set a policy for the user testadmin
        with self.app.test_request_context(
            "/policy/pol1adminuser",
            method="POST",
            data={
                "action": f"{ACTION.POLICYDELETE}, {ACTION.POLICYREAD}",
                "scope": SCOPE.ADMIN,
                "realm": "",
                "adminuser": "testadmin",
                "client": "10.1.2.3",
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            self.assertTrue(
                "setPolicy pol1adminuser" in result.get("value"), result.get("value")
            )

        # Get the policies
        with self.app.test_request_context(
            "/policy/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            policies = result.get("value")
            self.assertEqual(1, len(policies))
            self.assertEqual("pol1adminuser", policies[0].get("name"))

        # The admin is not allowed to enroll a token!
        with self.app.test_request_context(
            "/token/init",
            method="POST",
            data={"genkey": 1},
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            # Forbidden
            self.assertTrue(res.status_code == 403, res)
            data = res.json
            result = data.get("result")
            status = result.get("status")
            self.assertFalse(status)
            message = result.get("error").get("message")
            self.assertEqual(
                message,
                "Admin actions are defined, but you are not allowed to enroll this token type!",
            )

        # Delete the policy
        with self.app.test_request_context(
            "/policy/pol1adminuser", method="DELETE", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            status = result.get("status")
            self.assertTrue(status)

    def test_04_policy_defs(self):
        with self.app.test_request_context(
            "/policy/defs/conditions", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            status = result.get("status")
            self.assertTrue(status)
            value = result.get("value")
            self.assertIn("comparators", value)
            self.assertIn("sections", value)

        with self.app.test_request_context(
            "/policy/defs/edumfanodes", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            data = res.json
            result = data.get("result")
            status = result.get("status")
            self.assertTrue(status)
            value = result.get("value")
            self.assertIn("Node1", value)
            self.assertIn("Node2", value)

    def test_05_invalid_client(self):
        with self.app.test_request_context(
            "/policy/condFalse",
            method="POST",
            json={
                "client": "10.1.2.3.4",
                "action": ACTION.NODETAILSUCCESS,
                "realm": "realm1",
                "conditions": [
                    [
                        ConditionSection.HTTP_REQUEST_HEADER,
                        "User-Agent",
                        "broken",
                        "SpecialApp",
                        True,
                    ]
                ],
                "scope": SCOPE.AUTHZ,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400)
            data = res.json
            result = data.get("result")
            self.assertEqual(
                result["error"],
                {"code": 302, "message": "ERR302: Invalid client definition!"},
            )

    def test_06_set_policy_non_string_value(self):
        self.setUp_user_realms()
        # A non-string entry in the realm list must yield a 400 error, not a 500
        with self.app.test_request_context(
            "/policy/pol1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "scope": SCOPE.AUTHZ,
                "realm": [self.realm1, 123],
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400, res)
            self.assertFalse(res.json["result"]["status"])

        # same for a null entry
        with self.app.test_request_context(
            "/policy/pol1",
            method="POST",
            json={
                "action": ACTION.NODETAILFAIL,
                "scope": SCOPE.AUTHZ,
                "realm": [self.realm1, None],
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 400, res)
            self.assertFalse(res.json["result"]["status"])

    def test_07_save_disabled_policy(self) -> None:
        name = "save_disabled_policy"
        self.addCleanup(delete_policy, name)
        client = self.app.test_client()
        headers = {"Authorization": self.at}
        url = f"/policy/{name}"
        policy = {"scope": SCOPE.AUTHZ, "action": ACTION.NODETAILFAIL}

        for path, payload, expected in (
            (
                url,
                policy | {"active": False, "priority": 5, "check_all_resolvers": True},
                (False, 5, True),
            ),
            (url, policy | {"active": False, "priority": 3}, (False, 3, True)),
            (url, policy, (False, 3, True)),
            (f"/policy/enable/{name}", None, (True, 3, True)),
            (f"/policy/disable/{name}", None, (False, 3, True)),
        ):
            with self.subTest(path=path, payload=payload):
                response = client.post(path, json=payload, headers=headers)
                self.assertEqual(response.status_code, 200, response.json)
                response = client.get(url, headers=headers)
                self.assertEqual(response.status_code, 200, response.json)
                [saved] = response.json["result"]["value"]
                self.assertEqual(
                    (saved["active"], saved["priority"], saved["check_all_resolvers"]),
                    expected,
                )

    def test_08_create_policy_with_defaults(self) -> None:
        name = "create_policy_with_defaults"
        self.addCleanup(delete_policy, name)
        client = self.app.test_client()
        headers = {"Authorization": self.at}
        url = f"/policy/{name}"

        response = client.post(
            url,
            json={"scope": SCOPE.AUTHZ, "action": ACTION.NODETAILFAIL},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.json)
        response = client.get(url, headers=headers)
        self.assertEqual(response.status_code, 200, response.json)
        [saved] = response.json["result"]["value"]
        self.assertEqual(
            (saved["active"], saved["priority"], saved["check_all_resolvers"]),
            (True, 1, False),
        )


class APIPolicyConditionTestCase(MyApiTestCase):
    def setUp(self):
        self.setUp_user_realms()
        # create a spass token
        init_token(
            {"type": "spass", "pin": "1234", "serial": "sp1"},
            user=User("cornelius", self.realm1),
        )

    def test_01_check_httpheader_condition_success(self):
        # set a policy with conditions
        # Request from a certain user agent will not see the detail
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            client="10.1.2.3",
            realm=self.realm1,
            conditions=[
                (
                    ConditionSection.HTTP_REQUEST_HEADER,
                    "User-Agent",
                    Comparators.EQUALS,
                    "SpecialApp",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                )
            ],
        )

        # A request with another header will display the details
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            headers={"User-Agent": "somethingelse"},
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        # A request with the dedicated header will not display the details
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            headers={"User-Agent": "SpecialApp"},
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertFalse("detail" in result)

        delete_policy("policy")

    def test_02_check_httpheader_condition_missing_data(self):
        # ---- Raises error for missing data ----
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            client="10.1.2.3",
            realm=self.realm1,
            conditions=[
                (
                    ConditionSection.HTTP_REQUEST_HEADER,
                    "User-Agent",
                    Comparators.EQUALS,
                    "SpecialApp",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                )
            ],
        )
        # A request without such a header
        with LogCapture(level=logging.ERROR) as lc:
            with self.app.test_request_context(
                "/validate/check",
                method="POST",
                headers={"Another": "header"},
                json={
                    "pass": "1234",
                    "user": "cornelius",
                    "realm": "realm1",
                    "client": "10.1.2.3",
                },
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(res.status_code, 403)
                result = res.json
                self.assertIn(
                    "Unknown HTTP Request header key 'User-Agent' referenced in condition of policy "
                    "'policy'!",
                    result["result"]["error"]["message"],
                )
                # Make sure the missing key is described in the error log
                lc.check_present(
                    (
                        "edumfa.lib.policies.conditions",
                        "ERROR",
                        "Unknown HTTP Request header key 'User-Agent' referenced in condition of policy "
                        "'policy'.",
                    )
                )

        # A request without such a specific header - always has a header
        with LogCapture(level=logging.ERROR) as lc:
            with self.app.test_request_context(
                "/validate/check",
                method="POST",
                json={
                    "pass": "1234",
                    "user": "cornelius",
                    "realm": "realm1",
                    "client": "10.1.2.3",
                },
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(res.status_code, 403)
                result = res.json
                self.assertIn(
                    "Unknown HTTP Request header key 'User-Agent' referenced in condition of policy '"
                    "policy'!",
                    result["result"]["error"]["message"],
                )
                # Make sure the missing key is described in the error log
                lc.check_present(
                    (
                        "edumfa.lib.policies.conditions",
                        "ERROR",
                        "Unknown HTTP Request header key 'User-Agent' "
                        "referenced in condition of policy 'policy'.",
                    )
                )

        # ---- Policy match for missing data ----
        # Define policy shall match if header or key is not present
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            client="10.1.2.3",
            realm=self.realm1,
            conditions=[
                (
                    ConditionSection.HTTP_REQUEST_HEADER,
                    "User-Agent",
                    "equals",
                    "SpecialApp",
                    True,
                    ConditionHandleMissingData.IS_TRUE.value,
                )
            ],
        )

        # A request without such a header: policy matches, details not included
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            headers={"Another": "header"},
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": self.realm1,
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertFalse("detail" in result)

        # A request without such a specific header - always has a header: policy matches, details not included
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": self.realm1,
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertFalse("detail" in result)

        # ---- Policy not match for missing data ----
        # Define policy shall not match if header or key is not present
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            client="10.1.2.3",
            realm=self.realm1,
            conditions=[
                (
                    ConditionSection.HTTP_REQUEST_HEADER,
                    "User-Agent",
                    "equals",
                    "SpecialApp",
                    True,
                    ConditionHandleMissingData.IS_FALSE.value,
                )
            ],
        )

        # A request without such a header: policy not matches, details are included
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            headers={"Another": "header"},
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        # A request without such a specific header - always has a header: policy not matches, details are included
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        delete_policy("policy")

    def test_03_check_httpheader_condition_invalid(self):
        # Error for invalid comparator
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            client="10.1.2.3",
            realm=self.realm1,
            conditions=[
                (
                    ConditionSection.HTTP_REQUEST_HEADER,
                    "User-Agent",
                    Comparators.CONTAINS,
                    "SpecialApp",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                )
            ],
        )

        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            headers={"User-Agent": "SpecialApp"},
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 403)
            result = res.json
            self.assertIn(
                "Invalid comparison in the HTTP Request header conditions of policy",
                result["result"]["error"]["message"],
            )

        delete_policy("policy")

    def test_04_check_http_environment_condition_success(self):
        # test an auth request
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        # set a policy with conditions
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            realm=self.realm1,
            client="10.1.2.3",
            conditions=[
                (
                    ConditionSection.HTTP_ENVIRONMENT,
                    "REQUEST_METHOD",
                    Comparators.EQUALS,
                    "POST",
                    True,
                )
            ],
        )

        # A GET request will contain the details!
        with self.app.test_request_context(
            "/validate/check",
            method="GET",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        # A POST request will NOT contain the details!
        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertFalse("detail" in result)

        delete_policy("policy")

        # Now we run a test with a non-existing environment key
        with self.app.test_request_context(
            "/policy/cond1",
            method="POST",
            json={
                "action": ACTION.NODETAILSUCCESS,
                "realm": "realm1",
                "client": "10.1.2.3",
                "conditions": [
                    [
                        ConditionSection.HTTP_ENVIRONMENT,
                        "NON_EXISTING",
                        Comparators.EQUALS,
                        "POST",
                        True,
                    ]
                ],
                "scope": SCOPE.AUTHZ,
            },
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)

        with LogCapture(level=logging.ERROR) as lc:
            with self.app.test_request_context(
                "/validate/check",
                method="POST",
                json={
                    "pass": "1234",
                    "user": "cornelius",
                    "realm": "realm1",
                    "client": "10.1.2.3",
                },
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(res.status_code, 403)
                result = res.json
                self.assertIn(
                    "Unknown HTTP Environment key 'NON_EXISTING' referenced in condition of policy "
                    "'cond1'!",
                    result["result"]["error"]["message"],
                )
                # Make sure the missing key is described in the error log
                lc.check_present(
                    (
                        "edumfa.lib.policies.conditions",
                        "ERROR",
                        "Unknown HTTP Environment key 'NON_EXISTING' referenced in condition of policy "
                        "'cond1'.",
                    )
                )

        delete_policy("cond1")

    def test_05_check_http_environment_condition_missing_data(self):
        # Raise Error
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            realm=self.realm1,
            client="10.1.2.3",
            conditions=[
                (
                    ConditionSection.HTTP_ENVIRONMENT,
                    "NON_EXISTING",
                    Comparators.EQUALS,
                    "POST",
                    True,
                    ConditionHandleMissingData.RAISE_ERROR.value,
                )
            ],
        )

        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 403)
            result = res.json
            self.assertEqual(
                "Unknown HTTP Environment key 'NON_EXISTING' referenced in condition of policy 'policy'!",
                result["result"]["error"]["message"],
            )

        # Policy matches (condition is true)
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            realm=self.realm1,
            client="10.1.2.3",
            conditions=[
                (
                    ConditionSection.HTTP_ENVIRONMENT,
                    "NON_EXISTING",
                    Comparators.EQUALS,
                    "POST",
                    True,
                    ConditionHandleMissingData.IS_TRUE.value,
                )
            ],
        )

        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertFalse("detail" in result)

        # Policy not matches (condition is false)
        set_policy(
            "policy",
            scope=SCOPE.AUTHZ,
            action=ACTION.NODETAILSUCCESS,
            realm=self.realm1,
            client="10.1.2.3",
            conditions=[
                (
                    ConditionSection.HTTP_ENVIRONMENT,
                    "NON_EXISTING",
                    Comparators.EQUALS,
                    "POST",
                    True,
                    ConditionHandleMissingData.IS_FALSE.value,
                )
            ],
        )

        with self.app.test_request_context(
            "/validate/check",
            method="POST",
            json={
                "pass": "1234",
                "user": "cornelius",
                "realm": "realm1",
                "client": "10.1.2.3",
            },
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(res.status_code, 200)
            result = res.json
            self.assertTrue("detail" in result)
            self.assertEqual(result.get("detail").get("message"), "matching 1 tokens")

        delete_policy("policy")
