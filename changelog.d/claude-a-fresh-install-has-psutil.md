### Fixed

- **A fresh install carries psutil.** The server's restart, Autopilot and git-lock checks use `psutil`, but it was only in the lock file, not in the `server` extra, so an install from `pyproject.toml` quietly lost those checks and 35 test files could not be collected on GitHub. It is now listed in the `server` extra. The tools-panel browser test also skips, instead of failing to collect, when Playwright is not installed. With both, every one of the 22,531 tests collects. (`pyproject.toml`, `tests/test_the_tools_panel_with_its_row_off.py`)
