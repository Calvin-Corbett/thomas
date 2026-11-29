### Fixed

- **The chat-controls smoke test asks for Full autonomy the way the app does.** It sent `autonomy_level: 4` and expected level 4, but Full autonomy now counts only after your approval, so the run correctly stayed at 3 and the smoke matrix failed on every push. The test now grants the level first, and a second test checks that an unapproved request runs at 3. (`tests/test_server_chat_controls.py`)
