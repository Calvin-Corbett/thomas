### Changed

- **Your desktop app is pinned to Electron 43.8.13, up from 43.8.8.** Five Electron patch releases on the same major version and the same Chromium (150.0.7871.250), so none of the APIs the app calls changed. `npm audit` reports no vulnerabilities in the desktop, site or Discord-bridge packages, and `pip-audit` none in `requirements-lock.txt`. (`desktop/package.json`, `desktop/package-lock.json`, `docs/DESKTOP.md`)
