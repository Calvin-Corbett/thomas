### Changed

- **The Python lock file takes 54 minor and patch updates.** These are the versions Dependabot proposed, with four held back: `click` and `httpx` stay pinned to match `pyproject.toml`; `jsonpatch` 1.46 needs `jsonpointer` 3.8 while the lock pins 2.0, and `pdfplumber` with `mpmath` would not resolve against the rest. No package moves a major version. A clean install from the new lock passes `pip check`, the smoke matrix passes, and `pip-audit` reports no known vulnerabilities. (`requirements-lock.txt`)
