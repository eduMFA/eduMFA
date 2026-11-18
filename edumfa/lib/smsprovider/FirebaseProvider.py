#
# License:  AGPLv3
# This file is part of eduMFA. eduMFA is a fork of privacyIDEA which was forked from LinOTP.
# Copyright (c) 2024 eduMFA Project-Team
# Previous authors by privacyIDEA project:
#
# 2019 Cornelius Kölbel <cornelius.koelbel@netknights.it>
#
# This program is free software: you can redistribute it and/or
# modify it under the terms of the GNU Affero General Public
# License, version 3, as published by the Free Software Foundation.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the
#            GNU Affero General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#

__doc__ = """This is the provider class that communicates with Googles
Firebase Cloud Messaging Service.
This provider is used for the push token and can be used for SMS tokens.
"""

import json
import logging
import time
from hashlib import sha256

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

from edumfa.lib import _
from edumfa.lib.error import ConfigAdminError
from edumfa.lib.framework import get_app_config_value, get_app_local_store
from edumfa.lib.smsprovider.SMSProvider import ISMSProvider

FIREBASE_URL_SEND = "https://fcm.googleapis.com/v1/projects/{0!s}/messages:send"
SCOPES = [
    "https://www.googleapis.com/auth/cloud-platform",
    "https://www.googleapis.com/auth/datastore",
    "https://www.googleapis.com/auth/devstorage.read_write",
    "https://www.googleapis.com/auth/firebase",
    "https://www.googleapis.com/auth/identitytoolkit",
    "https://www.googleapis.com/auth/userinfo.email",
]

log = logging.getLogger(__name__)


def get_firebase_access_token(config_file_name):
    """
    This returns the access token for a given JSON config file name

    :param config_file_name: The json file with the Service account credentials
    :type config_file_name: str
    :return: Firebase credentials
    :rtype: google.oauth2.service_account.Credentials
    """
    fbt = "firebase_token"
    app_store = get_app_local_store()

    if fbt not in app_store or not isinstance(app_store[fbt], dict):
        # initialize the firebase_token in the app_store as dict
        app_store[fbt] = {}

    if (
        not isinstance(
            app_store[fbt].get(config_file_name), service_account.Credentials
        )
        or app_store[fbt].get(config_file_name).expired
    ):
        # If the type of the config is not of class Credentials or if the token
        # has expired we get new scoped access token credentials
        credentials = service_account.Credentials.from_service_account_file(
            config_file_name, scopes=SCOPES
        )

        log.debug(
            f"Fetching a new access_token for {config_file_name!r} from firebase..."
        )
        # We do not use a lock here: The worst that could happen is that two threads
        # fetch new auth tokens concurrently. In this case, one of them wins and
        # is written to the dictionary.
        app_store[fbt][config_file_name] = credentials
        readable_time = (
            credentials.expiry.isoformat() if credentials.expiry else "Never"
        )
        log.debug(
            f"Setting the expiration for {config_file_name!r} of the new access_token to {readable_time}."
        )

    return app_store[fbt][config_file_name]


class FIREBASE_CONFIG:
    REGISTRATION_URL = "registration URL"
    TTL = "time to live"
    JSON_CONFIG = "JSON config file"
    HTTPS_PROXY = "httpsproxy"


class FirebaseProvider(ISMSProvider):
    def __init__(self, db_smsprovider_object=None, smsgateway=None):
        ISMSProvider.__init__(self, db_smsprovider_object, smsgateway)
        self.access_token_info = None
        self.access_token_expires_at = 0

    def submit_message(
        self,
        firebase_token: str | None,
        data: dict[str, str],
        *,
        fid: str | None = None,
    ) -> bool:
        """
        send a message to a registered Firebase client
        This can be a simple OTP value or a cryptographic challenge response.

        :param firebase_token: The firebase token of the smartphone
        :type firebase_token: str
        :param data: the data dictionary part of the message to submit to the phone
        :type data: dict
        :param fid: the Firebase Installation ID to target when available
        :return: bool
        """
        res = False

        credentials = get_firebase_access_token(
            self.smsgateway.option_dict.get(FIREBASE_CONFIG.JSON_CONFIG)
        )

        authed_session = AuthorizedSession(credentials)

        headers = {
            "Content-Type": "application/json; UTF-8",
        }
        fcm_message = {
            "message": {
                "data": data,
                "notification": {
                    "title": data.get("title"),
                    "body": data.get("question"),
                },
                "android": {
                    "collapse_key": "edumfa.pushtoken",
                    "priority": "HIGH",
                    "ttl": "120s",
                    "notification": {
                        "channel_id": "PUSH_AUTHENTICATION",
                    },
                    "fcm_options": {"analytics_label": "AndroidPushToken"},
                },
                "apns": {
                    "headers": {
                        "apns-push-type": "alert",
                        "apns-expiration": str(int(time.time()) + 120),
                        "apns-priority": "10",
                        "apns-collapse-id": sha256(
                            f"{data.get('serial', '')}|{data.get('nonce', '')}".encode()
                        ).hexdigest(),
                    },
                    "payload": {
                        "aps": {
                            "alert": {
                                "title": data.get("title"),
                                "body": data.get("question"),
                            },
                            "sound": "default",
                            "category": "PUSH_AUTHENTICATION",
                            "thread-id": "edumfa.pushtoken",
                            "interruption-level": "time-sensitive",
                        },
                    },
                    "fcm_options": {"analytics_label": "iOSPushToken"},
                },
                **({"fid": fid} if fid else {"token": firebase_token}),
            }
        }

        proxies = {}
        if self.smsgateway.option_dict.get(FIREBASE_CONFIG.HTTPS_PROXY):
            proxies["https"] = self.smsgateway.option_dict.get(
                FIREBASE_CONFIG.HTTPS_PROXY
            )
        a = self.smsgateway.option_dict.get(FIREBASE_CONFIG.JSON_CONFIG)
        with open(a) as f:
            server_config = json.load(f)
        url = FIREBASE_URL_SEND.format(server_config["project_id"])
        try:
            FIREBASE_CONNECT_TIMEOUT = float(
                get_app_config_value("FIREBASE_CONNECT_TIMEOUT", default=1.1)
            )

            FIREBASE_READ_TIMEOUT = float(
                get_app_config_value("FIREBASE_READ_TIMEOUT", default=3)
            )

            log.debug(f"FIREBASE_CONNECT_TIMEOUT: {FIREBASE_CONNECT_TIMEOUT}")
            log.debug(f"FIREBASE_READ_TIMEOUT: {FIREBASE_READ_TIMEOUT}")
            resp = authed_session.post(
                url,
                data=json.dumps(fcm_message),
                headers=headers,
                proxies=proxies,
                timeout=(FIREBASE_CONNECT_TIMEOUT, FIREBASE_READ_TIMEOUT),
            )
            if resp.status_code == 200:
                log.debug("Message sent successfully to Firebase service.")
                return True
            else:
                log.warning(f"Failed to send message to firebase service: {resp.text}")
                return False

        except Exception as e:
            log.warning(f"An unexpected error occurred in Firebase.py: {e}")
            return False

    def check_configuration(self):
        """
        This method checks the sanity of the configuration of this provider.
        If there is a configuration error, than an exception is raised.
        :return:
        """
        json_file = self.smsgateway.option_dict.get(FIREBASE_CONFIG.JSON_CONFIG)
        server_config = None
        with open(json_file) as f:
            server_config = json.load(f)
        if server_config:
            if server_config.get("type") != "service_account":
                raise ConfigAdminError(
                    description="The JSON file is not a valid firebase credentials file."
                )

        else:
            raise ConfigAdminError(
                description="Please check your configuration. Can not load JSON file."
            )

    @classmethod
    def parameters(cls):
        """
        Return a dictionary, that describes the parameters and options for the
        Firebase Provider
        Parameters are required keys to values.

        :return: dict
        """
        params = {
            "options_allowed": False,
            "headers_allowed": False,
            "parameters": {
                FIREBASE_CONFIG.JSON_CONFIG: {
                    "required": True,
                    "description": _(
                        "The filename of the JSON config file, that allows eduMFA to talk"
                        " to the Firebase REST API."
                    ),
                },
                FIREBASE_CONFIG.HTTPS_PROXY: {
                    "required": False,
                    "description": _(
                        "Proxy setting for HTTPS connections to googleapis.com."
                    ),
                },
            },
        }
        return params
