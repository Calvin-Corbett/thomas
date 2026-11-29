### Fixed

- **The server tests pass every run, not one run in two.** Three causes, none of them a product bug:
  - The chat tests checked the fake model's call log before reading the streamed reply, so on a fast machine the model had not been called yet. Every check now reads the reply first.
  - Four tests expected behaviour that has since changed on purpose: Full autonomy needs your approval, `/mission` leads to the Agents workspace, and a restart is accepted (202) and drains before it goes.
  - The route-wiring tests blocked every `thomas.server.routes` import, including the three modules the server's core needs (the Autopilot goal and message markers, and the restart route's live-run check). The restart test also left check admission closed for every later test.
  All 506 tests in `tests/test_server_*.py` pass, three runs in a row for the affected files. (`tests/test_server_app_routes_init.py`, `tests/test_server_chat_v2_max_mode.py`, `tests/test_server_chat_v2_max_mode_dispatch.py`, `tests/test_server_orchestrator_only_mode.py`)
