.. _release_changelog:

Changelog
=========

This page tracks notable release highlights for eduMFA.
For version-to-version upgrade steps, see :ref:`migration_guides`.

.. warning::
   Review the :ref:`deprecations_3_0` before upgrading to eduMFA 3.0.0.

.. caution::
   Due to new fields in ``edumfa.cfg``, upgrading via Ubuntu packages can cause apt to prompt you to replace it. Replacing it will remove secrets from your current configuration, so keep your existing file and add only the new fields manually.

   This is tracked in `issue #1124 <https://github.com/eduMFA/eduMFA/issues/1124>`_.

.. _deprecations_3_0:

Deprecations for eduMFA 3.0.0
-----------------------------

The following changes are planned for eduMFA 3.0.0. See
`the release tracking issue <https://github.com/eduMFA/eduMFA/issues/875>`_
for the current status.

* **Token types.** Use the token list's type filter to find enrolled tokens
  of type ``u2f``, ``push`` (legacy PUSH), ``daypassword``, ``daplug``,
  ``vasco`` or ``certificate`` and plan replacements before upgrading.
  Re-enroll compatible U2F devices as :ref:`webauthn` tokens and replace legacy
  PUSH tokens with :ref:`edupush_token`. For Day Password tokens, consider
  :ref:`tan_token` or :ref:`indexedsecret_token` with a validity period.
  TAN values are single-use. IndexedSecret supports a reusable secret.
  If you rely on Certificate tokens, report your use case in the release
  tracking issue. Archiving that token type is still being considered.
* **Archived token types.** :ref:`four_eyes_token`, :ref:`questionnaire_token`,
  :ref:`ocra_token`, :ref:`tiqr_token` and :ref:`motp_token` are planned for
  archival. They will remain available with coverage limited to the existing
  unit tests. Report problems through GitHub issues or pull requests.
* **User management.** Move creation, editing and deletion of users from
  :ref:`editable resolvers <useridresolvers>` to your identity management
  system or underlying user directory. Review workflows that depend on
  writing to a resolver, including self-registration and password reset.
* **Enrollment and authorization policies.** Use standard enrollment for new
  HOTP and TOTP tokens and remove any :ref:`two-step policies <2step_enrollment>`.
  Review policies that use :ref:`force_app_pin` or
  :ref:`application_tokentype_policy`. The WebUI policies
  ``show_android_privacyidea_authenticator`` and
  ``show_ios_privacyidea_authenticator`` are planned to be replaced by an
  app agnostic policy.
* **Token images.** The :ref:`appimageurl enrollment policy <policy_appimageurl>`
  is planned for removal. The planned ``edupush_image_url`` authentication
  policy provides images for eduPUSH tokens after enrollment and during
  challenge polling.
* **Lost token recovery.** The :ref:`lost token workflow <lost_token_workflow>`
  and its ``losttoken``, ``losttoken_PW_length``, ``losttoken_PW_contents``,
  and ``losttoken_valid`` policy actions are planned for removal.
* **Legacy PUSH policies.** ``enrollPUSH`` and the ``push_*`` enrollment
  and authentication actions are planned for removal, including the
  per-user token limits. Use eduPUSH instead.
* **eduPUSH TLS.** The ``edupush_ssl_verify`` action is planned for removal
  from enrollment and authentication policies. The new eduMFA Push app
  requires HTTPS with certificate verification for increased security.
  Use an HTTPS endpoint with a certificate trusted by the mobile device.
* **TOTP timeshift.** Review the system-wide ``totp.useTimeShift`` setting and
  policies with ``totp_timeshift=default``. The ``default`` selection is planned
  for removal. Set timeshift explicitly in the token settings. The default will
  change from ``True`` to ``False`` in eduMFA 3.0.0.
* **Installation and integrations.** Plan a move from the eduMFA
  :ref:`Ubuntu packages <install_ubuntu>` to a different installation method
  such as :ref:`install_docker_compose` or :ref:`pip_install`. The bundled
  FreeRADIUS plugin is planned for removal from this repository. Existing
  deployments can continue using it, as it has changed little in recent
  years and is expected to keep working. New development focuses on the
  Python plugin in the separate
  `eduMFA RADIUS plugin repository <https://github.com/eduMFA/edumfa-radius>`_.
* **Scheduled cleanup.** Cleanup of expired challenges and JWT blocklist
  entries during authentication requests is planned for removal in 3.0.0.
  Schedule both cleanup commands before upgrading to 3.0.0. See
  :ref:`system_config` for scheduling guidance.
* **Management commands.** The ``edumfa-manage`` banner and the ``createdb`` and
  ``dropdb`` aliases are planned for removal. Replace ``edumfa-manage createdb``
  with ``edumfa-manage create_tables`` and ``edumfa-manage dropdb`` with
  ``edumfa-manage drop_tables``. Avoid relying on banner output.
  The schema upgrade ``--skipstamp`` flag is also planned for removal.
* **Subscriptions and welcome dialogs.** The remaining code inherited from
  privacyIDEA's paid subscription system and the welcome dialog code are
  planned for removal. Review customization that relies on these features.

Server logs report deprecated token enrollments and flag deprecated actions
in active and inactive policies, including the timeshift ``default``
selection, and editable resolvers when loading configuration.

eduMFA 2.10.0
-------------

``2.10.0rc1`` is the first release candidate for eduMFA 2.10.0.

This release brings several performance improvements, new reporting features as
well as a way to configure how policies should behave when condition data is
missing.

Starting from this release, eduMFA now also has explicitly supported database
systems. This should improve reliability and correctness. Issues and feature
requests regarding non-supported databases will be closed.
Please see :ref:`choosing_a_database`.

Finally, the next major release of eduMFA is coming closer, and with it, we want
to pave the way for focusing our resources to the features that matter. This
means removing features which are not used. The result should be less code paths
and with it, a possibility to remove complex and potential vulnerable legacy
code paths from eduMFA. **If you do use any of the features planned for
removal**, please tell us about your use case in the linked issue (or add a
reaction to an existing comment to show your support).

See the deprecation list :ref:`above <deprecations_3_0>`.

Upgrade Notes
~~~~~~~~~~~~~

- As part of the 2.10.0 upgrade, update existing scheduled cleanup jobs to use
  ``edumfa-manage maintenance clean_challenges`` and
  ``edumfa-manage maintenance clean_jwt_blocklist``. The corresponding
  ``edumfa-token-janitor`` commands were removed in 2.10.0.
- This release updates SQLAlchemy, which now defaults to Psycopg 3 for
  ``postgresql://`` connections.
  Replace existing ``postgresql://`` or ``postgresql+psycopg2://`` URLs with
  ``postgresql+psycopg://``, including any separate audit, monitoring, or SQL
  resolver connections. For Docker, change the ``DB_DRIVER`` variable
  to ``DB_DRIVER=postgresql+psycopg``. Psycopg 3 is now installed by default,
  and the ``postgres`` installation extra has been removed. Psycopg 2 remains
  compatible when installed separately. Automated database tests use Psycopg 3.
  See :ref:`postgresdb`.
- Make the configured security module (the encryption key or HSM) available
  when upgrading or downgrading the database, even if you have no WebAuthn
  tokens. The upgrade migration decrypts existing WebAuthn credential IDs once
  and may take some time. It reports and skips any credentials it cannot decrypt.
  Those tokens continue to work with their encrypted credential IDs. Downgrading
  the schema encrypts the credential IDs again.

Highlights
~~~~~~~~~~

.. figure:: images/changelog_2.10.0_chart.png
   :width: 700

   *New visualisation tool for Periodic Tasks*

- Added a new visualisation tool for data collected by :ref:`periodic_tasks`.
- Added a widget to the admin dashboard which allows counting users with a
  token including filtering options.
- Added separate options to disable client tracking
  and to :ref:`disable automatic cleanup <sysconf_disable_challenge_janitor>` of
  expired challenges and JWT blocklist entries during authentication. If you
  disable automatic cleanup, schedule both maintenance commands in the upgrade
  notes. In 3.0.0, cleanup is planned to move out of authentication requests.
- Added a new "handle missing data" field to policy conditions, which configures
  the behaviour when e.g. a HTTP Header does not exist. The default is still to
  abort the request if that field can't be found.
- Added a ``remote_user_trusted_proxies`` policy to restrict which proxies are
  allowed to pass the ``Remote-User`` header.
- Added unauthenticated health check endpoints ``/health/live`` and
  ``/health/ready`` for load balancers and orchestration probes.
- Added a ``resolve_users`` parameter to the token list API to skip resolving
  users when listing many tokens.
- Added a config option to configure the sleeptime after a failed request of an
  LDAP resolver.
- More policy properties are now validated at creation time.
- The server launch command in the container image is now set as ``CMD``. This
  enables changing the gunicorn parameter or running something different than
  the server itself.
- Multiple new settings for the container image.
- The bundled :ref:`FreeRADIUS integration <freeradius_integration>` now
  forwards the NAS Identifier in the ``RADIUS-NAS-Identifier`` header, which
  can be used in policy conditions. On Ubuntu, this requires
  ``edumfa-radius`` 1.1.0 or its release candidate.
- Added batch actions to the :ref:`token janitor <token_janitor>` to enable
  tokens, remove token metadata with ``unmark``, and reset token fail counters.

Changes
~~~~~~~

- Added support for Python 3.15 and dropped support for Python 3.10.
- Added support for Ubuntu 26.04 and dropped Ubuntu 22.04.
- The credential id of WebAuthn tokens is no longer stored encrypted. It is
  public information that is sent to the client with every authentication
  request, so encrypting it only cost time. This removes one decryption per
  WebAuthn token from every authentication, which is noticeable with many
  WebAuthn tokens or a hardware security module. The public key and all other
  token data are not affected. See :ref:`webauthn`.
- The ``edupush_push_force_app_pin`` policy action is now named
  ``edupush_force_app_pin``. A migration will rename any policies containing
  this noop action.
- eduMFA 2.10.0 adds Firebase Installation ID (FID) support for
  :ref:`eduPUSH enrollment <edupush_token>`. Upgrading prepares eduPUSH
  deployments for a possible future requirement to use FIDs for Firebase
  Cloud Messaging (FCM). Compatible apps can update existing registrations
  without manual re-enrollment. Legacy FCM registration tokens remain
  supported, so users can keep their existing enrollments when upgrading.

See the `file changes from 2.9.8 to 2.10.0rc1 <https://github.com/eduMFA/eduMFA/compare/v2.9.8..v2.10.0rc1>`_.

eduMFA 2.9.8
------------

This release contains no functional changes but fixes a CI issue with uploading
to PyPi. This causes version 2.9.7 to not be available there.


eduMFA 2.9.7
------------

This release fixes high-impact security issues.

Bug Fixes
~~~~~~~~~

- Fixed a vulnerability allowing users to bypass the second factor if there is
  no ``user`` policy defined, see
  `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-7wph-vx9q-38pm>`_.
- Fixed a vulnerability allowing users to modify other users tokens, see
  `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-h72q-mwj5-hr84>`_.
- Fixed a vulnerability allowing attackers to write to arbitrary files ending in
  ``.req`` or ``.txt``, see
  `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-9xp2-jcph-4w82>`_.
- Fixed the default for ``totp.useTimeshift`` unintentionally being set to
  disabled when saving the token config.
- Applied security updates to multiple libraries.

See full `commit history <https://github.com/eduMFA/eduMFA/compare/v2.9.6...v2.9.7>`_.

eduMFA 2.9.6
------------

This release fixes multiple security issues.

Bug Fixes
~~~~~~~~~

- Fixed a vulnerability allowing users on an editable resolver to edit other
  users attributes, see
  `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-h4fq-8pff-cq4v>`_.
- Fixed a vulnerability allowing the impersonation of a user if usernameless
  login is enabled and the target user has a SPASS token. See
  `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-gqm8-ccgr-7r67>`_.
- Fixed the enrollment of certain types of WebAuthn authenticators.
- Fixed token defaults not applying for the default tokentype in the WebUI.
- Fixed the privacyIDEA to eduMFA migration for PostgreSQL databases.
- Applies security updates to multiple libraries, including certifi. This
  removes
  `compromised CA certificates <https://github.com/advisories/GHSA-6q48-6c7w-9gw2>`_.

Documentation
~~~~~~~~~~~~~

- Updates length recommendations for the secret key and pepper.
- Adds warning that the ``remote_user`` policy can enable authentication bypass
  if it is missing a properly configured webserver.

.. note::
  The ``remote_user`` policy in the WebUI scope enables users to be authenticated
  by (for example) an external SSO service. If that policy is enabled eduMFA reads
  the ``remote_user`` WSGI environment variable. Failing that, the HTTP header
  "Remote-User" is evaluated. This feature is intended for containerized flows,
  where the WSGI server and reverse proxy doing the authentication are separated.
  Now, if:

  - this policy is enabled and
  - there is no authentication in the same webserver setting the WSGI
    server variable (which takes precedence)
  - the reverse proxy is passing user-provided Remote-User headers to the WSGI
    server

  Then an attacker can impersonate any user by simply specifying the "Remote-User"
  header. This is now communicated more clearly in the WebUI and the
  documentation.
  To get rid of this trap, a future minor version of eduMFA will introduce an
  optional feature to specify trusted proxy IP addresses. A major version will
  then make it mandatory to use the ``Remote-User`` HTTP header.

See full `commit history <https://github.com/eduMFA/eduMFA/compare/v2.9.5...v2.9.6>`_.

eduMFA 2.9.5
------------

This release contains no functional changes but fixes an issue with uploading
to PyPi. This causes version 2.9.4 to not be available there.

eduMFA 2.9.4
------------

This release fixes the Blast-RADIUS attack for the RADIUS token.

Bug Fixes
~~~~~~~~~

- Fixed the `Blast-RADIUS <https://www.blastradius.fail/>`_ attack for RADIUS
  tokens, too. See `advisory <https://github.com/eduMFA/eduMFA/security/advisories/GHSA-hmmw-j78p-f6mv>`_.
- Actually fixed ``edumfa-pip-update`` when used with Python 3.14, which was
  missing from v2.9.3.
- Applies security updates to multiple libraries.

See full `commit history <https://github.com/eduMFA/eduMFA/compare/v2.9.3...v2.9.4>`_.

eduMFA 2.9.3
------------

This release fixes issues introduced in v2.9.2.

Bug Fixes
~~~~~~~~~

- Fixed an incompatibility with PostgreSQL. To avoid issues like this in the future:

  + eduMFA will soon declare its supported databases. These will likely be
    MariaDB and PostgreSQL.
  + Unittests now additionally run against those supported DBs (instead of only
    SQLite as a development database).
- Fixed dangling database sessions under high load when writing to the
  ClientApplication table.
- Fixed an error message when trying to login with unassigned passkeys.
- Fixed ``edumfa-pip-update`` when used with Python 3.14.
- Fixed ``edumfa-manage`` in the container outside of the entrypoint (e.g. for
  interactive shells or cronjobs).

See full `commit history <https://github.com/eduMFA/eduMFA/compare/v2.9.2...v2.9.3>`_.

eduMFA 2.9.2
------------

This release contains no functional changes, but only docs related issues. This causes version 2.9.1 to not be available in docs.


eduMFA 2.9.1
------------

.. warning::
   Please see this
   `important notice <https://edumfa.readthedocs.io/en/v2.9.2/integrations/shibboleth.html>`_
   regarding Passkeys and users which are locked in a resolver. The Shibboleth
   plugin ``fudiscr`` will ship a feature for fudispasskeys which makes it easy
   to check for locked users. This will be in version 2.3.1 and has to be
   enabled first.

Bug Fixes
~~~~~~~~~

- Fixed a vulnerability enabling the replay of Passkey logins, see
  `advisory <https://github.com/advisories/GHSA-j5rm-v3vh-vx94>`_.
- Fixed a vulnerability introduced by faulty snapshot isolation in MySQL and
  MariaDB, see `advisory <https://github.com/advisories/GHSA-qq2p-4282-cfc5>`_.
- Fixed a denial-of-service vulnerability caused by a bug which increments all
  failcounters in a resolver, see
  `advisory <https://github.com/advisories/GHSA-74r7-3mjm-jc5v>`_.
- Fixed ``reset_all_user_tokens`` for Passkey login.
- Fixed a possible pitfall during setup. Stamping is no longer done manually but
  with ``create_tables``.
- Fixes to the container image:

  + Fixed using ``EDUMFA_CONFIGFILE`` to override the default path.
  + Fixed the config check when using ``EDUMFA_CONFIGFILE``.
  + Moved the config files to ``/opt`` instead of ``/etc`` to avoid changes to
    them not being applied during an upgrade.
  + Stopped logging the admin password if the password was set manually.
  + Fixed setting admin credentials from a file.
- Applies security updates to multiple libraries.

See full `commit history <https://github.com/eduMFA/eduMFA/compare/v2.9.0...v2.9.1>`_.

eduMFA 2.9.0
------------

.. warning::
   This release drops support for Python 3.9. Upgrade your runtime to Python
   3.10 or newer before updating to this release.

Highlights
~~~~~~~~~~

- Added support for Python 3.14.
- Added token creation timestamps.
- Added a policy to enforce TOTP timeshift settings.
- Added configurable timeouts for Firebase requests.
- Added environment-variable-based container configuration.
- Re-introduced the version number in the web UI footer.
- Dropped support for Python 3.9.

See
`full changelog for 2.9.0 <https://github.com/eduMFA/eduMFA/blob/eb8e5140ca0b29f206cbf8ada8cba3cfec31523a/READ_BEFORE_UPDATE.md#edumfa-290>`_
and `commit history <https://github.com/eduMFA/eduMFA/compare/v2.8.0...v2.9.0>`_.

Release Archive
---------------

For previous releases, see `eduMFA releases on GitHub <https://github.com/eduMFA/eduMFA/releases>`_.
