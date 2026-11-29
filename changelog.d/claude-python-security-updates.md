### Security

- **The Docker production lock file no longer pins Python packages with open
  security advisories.** Dependabot listed 202 open alerts against
  `requirements-lock.txt`. Each flagged package is raised to a release past every
  advisory against it: aiohttp 3.13.5 to 3.14.5, certifi 2026.1.4 to 2026.10.23,
  cryptography 46.0.7 to 50.0.2, httplib2 0.20.2 to 0.32.1, mistune 3.2.1 to 3.3.4,
  multidict 6.7.1 to 6.9.1, oauthlib 3.2.2 to 4.0.1, Pillow 12.2.0 to 13.0.0,
  pyasn1 0.6.3 to 0.6.5, PyJWT 2.12.0 to 2.15.1, pymdown-extensions 10.21.3 to
  11.0.1, pypdf 6.10.2 to 6.21.4, soupsieve 2.8.3 to 4.0.1, tornado 6.5.5 to 6.6.1,
  Twisted 26.4.0 to 26.10.0 and urllib3 2.7.0 to 2.8.0. Some of those releases need
  newer neighbours, so these pins move with them: yarl 1.22.0 to 1.25.1 (aiohttp
  3.14), pyOpenSSL 26.0.0 to 26.4.0 (26.0.0 accepts only cryptography below 47) and zope.interface 5.4.0 to 8.7 (Twisted 26.10 needs 8 or later). Every
  pin was checked against every other pin's published requirements for Python 3.12
  on Linux, and no new conflict appeared.
  `tests/test_a_production_lock_file_does_not_contradict_itself.py` gains a row for
  each of those three needs, and fails if the headline packages are raised without
  them.
- **Installing Thomas's server extra now gets the fixed aiohttp too.**
  `pyproject.toml` still pinned `aiohttp==3.13.5`, so `pip install thomas[server]`
  and the Docker image installed the old version even with the lock fixed. The pin
  is now 3.14.5. You approved the change to that protected file.

### Removed

- **pdfkit is no longer in the lock file.** It has a high-severity advisory
  (GHSA-9g3x-6x24-vf9f: `from_string` can run JavaScript and read local files) and
  no fixed release. Nothing in Thomas imports it.
