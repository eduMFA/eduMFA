#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2024 eduMFA Project-Team
# Previous authors by privacyIDEA project:
#
# 2014 - 2016 Cornelius Kölbel <cornelius@privacyidea.org>
#
# (c) cornelius kölbel, privacyidea.org
#
# Some code is adapted from the system-controller from LinOTP, which is
# Copyright (C) 2010 - 2014 LSE Leading Security Experts GmbH
# License:  AGPLv3
# contact:  http://www.linotp.org
#           http://www.lsexperts.de
#           linotp@lsexperts.de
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
__doc__ = """
The code of this module is tested in tests/test_api_system.py
"""
import logging

from flask import Blueprint, current_app, g, request
from werkzeug.datastructures import FileStorage

from edumfa.lib.config import get_edumfa_nodes
from edumfa.lib.utils import is_true, to_unicode

from ..api.lib.prepolicy import check_base_action, prepolicy
from ..lib.error import ParameterError
from ..lib.log import log_with
from ..lib.policies.conditions import ConditionHandleMissingData
from ..lib.policy import (
    ACTION,
    Match,
    delete_policy,
    enable_policy,
    export_policies,
    get_policy_condition_comparators,
    get_policy_condition_sections,
    get_static_policy_definitions,
    import_policies,
    set_policy,
    validate_values,
)
from ..lib.token import get_dynamic_policy_definitions
from .lib.utils import (
    check_policy_name,
    getLowerParams,
    getParam,
    optional,
    required,
    send_file,
    send_result,
)

log = logging.getLogger(__name__)


policy_blueprint = Blueprint("policy_blueprint", __name__)


# -------------------------------------------------------------------
#
# POLICY functions
#


@policy_blueprint.route("/enable/<name>", methods=["POST"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYWRITE)
def enable_policy_api(name):
    """
    Enable a given policy by its name.

    :jsonparam name: Name of the policy
    :return: ID in the database
    """
    p = enable_policy(name)
    g.audit_object.log({"success": True})
    return send_result(p)


@policy_blueprint.route("/disable/<name>", methods=["POST"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYWRITE)
def disable_policy_api(name):
    """
    Disable a given policy by its name.

    :jsonparam name: The name of the policy
    :return: ID in the database
    """
    p = enable_policy(name, False)
    g.audit_object.log({"success": True})
    return send_result(p)


@policy_blueprint.route("/<name>", methods=["POST"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYWRITE)
def set_policy_api(name=None):
    """
    Creates a new policy that defines access or behaviour of different
    actions in eduMFA.

    On update, omitted values for active, priority, and check_all_resolvers
    retain their stored values. On creation, they default to true, 1, and
    false respectively.

    :jsonparam basestring name: name of the policy
    :jsonparam scope: the scope of the policy like "admin", "system",
        "authentication" or "selfservice"
    :jsonparam adminrealm: Realm of the administrator. (only for admin scope)
    :jsonparam adminuser: Username of the administrator. (only for admin scope)
    :jsonparam action: which action may be executed
    :jsonparam realm: For which realm this policy is valid
    :jsonparam resolver: This policy is valid for this resolver
    :jsonparam user: The policy is valid for these users.
        string with wild cards or list of strings
    :jsonparam time: on which time does this policy hold
    :jsonparam eduMFAnode: The eduMFA node (or list of nodes) for which this policy is valid
    :jsonparam client: for which requesting client this should be
    :jsontype client: IP address with subnet
    :jsonparam active: bool, whether this policy is active or not
    :jsonparam priority: integer, with lower values taking precedence
    :jsonparam check_all_resolvers: bool, whether all all resolvers in which
        the user exists should be checked with this policy.
    :jsonparam conditions: a (possibly empty) list of conditions of the policy.
        Each condition is encoded as a list with 5 elements:
        ``[section (string), key (string), comparator (string), value (string), active (boolean)]``
        Hence, the ``conditions`` parameter expects a list of lists.
        When eduMFA checks if a defined policy should take effect,
        *all* conditions of the policy must be fulfilled for the policy to match.
        Note that the order of conditions is not guaranteed to be preserved.

    :return: a json result with success or error

    :status 200: Policy created or modified.
    :status 401: Authentication failed

    **Example request**:

    In this example a policy "pol1" is created.

    .. sourcecode:: http

       POST /policy/pol1 HTTP/1.1
       Host: example.com
       Accept: application/json

       scope=admin
       realm=realm1
       action=enroll, disable

    The policy POST request can also take the parameter of conditions. This is a list of conditions sets:
    [ [ "userinfo", "memberOf", "equals", "groupA", "true" ], [ ... ] ]
    With the entries being the ``section``, the ``key``, the ``comparator``, the ``value`` and ``active``.
    For more on conditions see :ref:`policy_conditions`.


    **Example response**:

    .. sourcecode:: http

       HTTP/1.0 200 OK
       Content-Length: 354
       Content-Type: application/json

        {
          "id": 1,
          "jsonrpc": "2.0",
          "result": {
            "status": true,
            "value": {
              "setPolicy pol1": 1
            }
          },
          "version": "eduMFA unknown"
        }
    """
    res = {}
    param = request.all_data
    check_policy_name(name)

    action = getParam(param, "action", required)
    scope = getParam(param, "scope", required)
    realm = getParam(param, "realm", optional)
    resolver = getParam(param, "resolver", optional)
    edumfanode = getParam(param, "edumfanode", optional)
    user = getParam(param, "user", optional)
    time = getParam(param, "time", optional)
    client = getParam(param, "client", optional)
    active = getParam(param, "active", optional)
    check_all_resolvers = getParam(param, "check_all_resolvers", optional)
    admin_realm = getParam(param, "adminrealm", optional)
    admin_user = getParam(param, "adminuser", optional)
    priority = getParam(param, "priority", optional)
    if priority is not None:
        priority = int(priority)
    conditions = getParam(param, "conditions", optional)

    # Validate admin realms and eduMFA nodes here, because the allowed values need to be read
    # from the config file (avoid flask imports on lib level)
    valid_admin_realms = [realm.lower() for realm in current_app.config.get("SUPERUSER_REALM", [])]
    validate_values(admin_realm, valid_admin_realms, "Admin Realms")
    validate_values(edumfanode, get_edumfa_nodes(), "Nodes")

    g.audit_object.log({"action_detail": name, "info": f"{param}"})
    ret = set_policy(
        name=name,
        scope=scope,
        action=action,
        realm=realm,
        resolver=resolver,
        user=user,
        client=client,
        time=time,
        active=active,
        adminrealm=admin_realm,
        adminuser=admin_user,
        edumfanode=edumfanode,
        check_all_resolvers=check_all_resolvers,
        priority=priority,
        conditions=conditions,
    )
    log.debug(f"policy {name} successfully saved.")
    string = "setPolicy " + name
    res[string] = ret
    g.audit_object.log({"success": True})

    return send_result(res)


@policy_blueprint.route("/", methods=["GET"])
@policy_blueprint.route("/<name>", methods=["GET"])
@policy_blueprint.route("/export/<export>", methods=["GET"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYREAD)
def get_policy(name=None, export=None):
    """
    this function is used to retrieve the policies that you
    defined.
    It can also be used to export the policy to a file.

    :query name: will only return the policy with the given name
    :query export: The filename needs to be specified as the
        third part of the URL like policy.cfg. It
        will then be exported to this file.
    :query realm: will return all policies in the given realm
    :query scope: will only return the policies within the given scope
    :query active: Set to true or false if you only want to display
        active or inactive policies.

    :return: a json result with the configuration of the specified policies
    :rtype: json

    :status 200: Policy created or modified.
    :status 401: Authentication failed

    **Example request**:

    In this example a policy "pol1" is created.

    .. sourcecode:: http

       GET /policy/pol1 HTTP/1.1
       Host: example.com
       Accept: application/json

    **Example response**:

    .. sourcecode:: http

       HTTP/1.0 200 OK
       Content-Type: application/json

        {
          "id": 1,
          "jsonrpc": "2.0",
          "result": {
            "status": true,
            "value": {
              "pol_update_del": {
                "action": "enroll",
                "active": true,
                "client": "1.1.1.1",
                "name": "pol_update_del",
                "realm": "r1",
                "resolver": "test",
                "scope": "selfservice",
                "time": "",
                "user": "admin"
              }
            }
          },
          "version": "eduMFA unknown"
        }
    """
    param = getLowerParams(request.all_data)
    realm = getParam(param, "realm")
    scope = getParam(param, "scope")
    active = getParam(param, "active")
    if active is not None:
        active = is_true(active)

    P = g.policy_object
    if not export:
        log.debug(f"retrieving policy name: {name}, realm: {realm}, scope: {scope}")

        pol = P.list_policies(name=name, realm=realm, scope=scope, active=active)
        ret = send_result(pol)
    else:
        # We want to export all policies
        pol = P.list_policies()
        ret = send_file(export_policies(pol), export, content_type="text/plain")

    g.audit_object.log(
        {
            "success": True,
            "info": f"name = {name}, realm = {realm}, scope = {scope}",
        }
    )
    return ret


@policy_blueprint.route("/<name>", methods=["DELETE"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYDELETE)
def delete_policy_api(name=None):
    """
    This deletes the policy of the given name.

    :jsonparam name: the policy with the given name
    :return: a json result about the delete success.
             In case of success value > 0

    :status 200: Policy created or modified.
    :status 401: Authentication failed

    **Example request**:

    In this example a policy "pol1" is created.

    .. sourcecode:: http

       DELETE /policy/pol1 HTTP/1.1
       Host: example.com
       Accept: application/json

    **Example response**:

    .. sourcecode:: http

       HTTP/1.0 200 OK
       Content-Type: application/json

       {
          "id": 1,
          "jsonrpc": "2.0",
          "result": {
            "status": true,
            "value": 1
          },
          "version": "eduMFA unknown"
       }
    """
    ret = delete_policy(name)
    g.audit_object.log({"success": ret, "info": name})
    return send_result(ret)


@policy_blueprint.route("/import/<filename>", methods=["POST"])
@log_with(log)
@prepolicy(check_base_action, request, ACTION.POLICYWRITE)
def import_policy_api(filename=None):
    """
    This function is used to import policies from a file.

    :jsonparam filename: The name of the file in the request

    :formparam file: The uploaded file contents

    :return: A json response with the number of imported policies.

    :status 200: Policy created or modified.
    :status 401: Authentication failed

    **Example request**:

    .. sourcecode:: http

       POST /policy/import/backup-policy.cfg HTTP/1.1
       Host: example.com
       Accept: application/json

    **Example response**:

    .. sourcecode:: http

       HTTP/1.0 200 OK
       Content-Type: application/json

        {
          "id": 1,
          "jsonrpc": "2.0",
          "result": {
            "status": true,
            "value": 2
          },
          "version": "eduMFA unknown"
        }


    """
    policy_file = request.files["file"]
    if type(policy_file) == FileStorage:
        log.debug("Werkzeug File storage file: %s", policy_file)
        file_contents = policy_file.read()
    else:  # pragma: no cover
        file_contents = policy_file

    # The policy file should contain readable characters
    file_contents = to_unicode(file_contents)

    if file_contents == "":
        log.error(f"Error loading/importing policy file. file {filename} empty!")
        raise ParameterError("Error loading policy. File empty!")

    policy_num = import_policies(file_contents=file_contents)
    g.audit_object.log(
        {
            "success": True,
            "info": f"imported {policy_num:d} policies from file {filename}",
        }
    )

    return send_result(policy_num)


@policy_blueprint.route("/check", methods=["GET"])
@log_with(log)
def check_policy_api():
    """
    This function checks, if the given parameters would match a defined policy
    or not.

    :query user: the name of the user
    :query realm: the realm of the user or the realm the administrator
        want to do administrative tasks on.
    :query resolver: the resolver of a user
    :query scope: the scope of the policy
    :query action: the action that is done - if applicable
    :query IP_Address client: the client, from which this request would be
        issued

    :return: a json result with the keys allowed and policy in the value key
    :rtype: json

    :status 200: Policy created or modified.
    :status 401: Authentication failed

    **Example request**:

    .. sourcecode:: http

       GET /policy/check?user=admin&realm=r1&client=172.16.1.1 HTTP/1.1
       Host: example.com
       Accept: application/json

    **Example response**:

    .. sourcecode:: http

       HTTP/1.0 200 OK
       Content-Type: application/json

        {
          "id": 1,
          "jsonrpc": "2.0",
          "result": {
            "status": true,
            "value": {
              "pol_update_del": {
                "action": "enroll",
                "active": true,
                "client": "172.16.0.0/16",
                "name": "pol_update_del",
                "realm": "r1",
                "resolver": "test",
                "scope": "selfservice",
                "time": "",
                "user": "admin"
              }
            }
          },
          "version": "eduMFA unknown"
        }

    """
    res = {}
    param = getLowerParams(request.all_data)

    user = getParam(param, "user", required)
    realm = getParam(param, "realm", required)
    scope = getParam(param, "scope", required)
    action = getParam(param, "action", required)
    client = getParam(param, "client", optional)
    resolver = getParam(param, "resolver", optional)

    policies = Match.generic(
        g,
        scope=scope,
        user=user,
        resolver=resolver,
        realm=realm,
        action=action,
        client=client,
        active=True,
    ).policies()
    if policies:
        res["allowed"] = True
        res["policy"] = policies
        policy_names = []
        for pol in policies:
            policy_names.append(pol.get("name"))
        g.audit_object.log({"info": f"allowed by policy {policy_names}"})
    else:
        res["allowed"] = False
        res["info"] = "No policies found"

    g.audit_object.log(
        {
            "success": True,
            "action_detail": f"action = {action}, realm = {realm}, scope = {scope}",
        }
    )

    return send_result(res)


@policy_blueprint.route("/defs", methods=["GET"])
@policy_blueprint.route("/defs/<scope>", methods=["GET"])
@log_with(log)
def get_policy_defs(scope=None):
    """
    This is a helper function that returns the POSSIBLE policy
    definitions, that can
    be used to define your policies.

    If the given scope is "conditions", this returns a dictionary with the following keys:
     * ``"sections"``, containing a dictionary mapping each condition section name to a dictionary with
       the following keys:
         * ``"description"``, a human-readable description of the section
     * ``"comparators"``, containing a dictionary mapping each comparator to a dictionary with the following keys:
         * ``"description"``, a human-readable description of the comparator
     * ``"handle_missing_data"``, containing a dictionary mapping each handle_missing_data to a dictionary with the
        following keys:
            * ``"display_value"``, a human-readable name of the behaviour to be displayed in the webUI
            * ``"description"``, a short description of the behaviour

    if the scope is "edumfanodes", it returns a list of the configured eduMFA nodes.

    :query scope: if given, the function will only return policy
                  definitions for the given scope.

    :return: The policy definitions of the allowed scope with the actions and
        action types. The top level key is the scope.
    :rtype: dict
    """

    if scope == "conditions":
        # special treatment: get descriptions of conditions
        section_descriptions = get_policy_condition_sections()
        comparator_descriptions = get_policy_condition_comparators()
        handle_missing_data = ConditionHandleMissingData.get_selection_dict()
        result = {
            "sections": section_descriptions,
            "comparators": comparator_descriptions,
            "handle_missing_data": handle_missing_data,
        }
    elif scope == "edumfanodes":
        result = get_edumfa_nodes()
    else:
        static_pol = get_static_policy_definitions()
        dynamic_pol = get_dynamic_policy_definitions()

        # combine static and dynamic policies
        keys = list(static_pol) + list(dynamic_pol)
        result = {
            k: dict(
                list(static_pol.get(k, {}).items())
                + list(dynamic_pol.get(k, {}).items())
            )
            for k in keys
        }

        if scope:
            result = result.get(scope)

    g.audit_object.log({"success": True, "info": scope})
    return send_result(result)
