.. _release_changelog:

Changelog
=========

This page tracks notable release highlights for eduMFA.
For version-to-version upgrade steps, see :ref:`migration_guides`.

.. warning::
   eduMFA 3.0.0 is expected to remove multiple features. The current work in
   progress tracking issue is `#875 <https://github.com/eduMFA/eduMFA/issues/875>`_.

.. caution::
   Due to new fields in ``edumfa.cfg``, upgrading via Ubuntu packages can cause apt to prompt you to replace it. Replacing it will remove secrets from your current configuration, so keep your existing file and add only the new fields manually.

   This is tracked in `issue #1124 <https://github.com/eduMFA/eduMFA/issues/1124>`_.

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
- Fixed the default for ``totp.useTimeShift`` unintentionally being set to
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
