from __future__ import annotations

import asyncio
import builtins
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from tests._routes_init_fakes import (
    _STARTUP_ROUTE_MODULES,
    _block_optional_route_imports,
    _build_test_app,
    _Ledger,
    _Memory,
    _RunStore,
    _Snapshot,
    _start_client,
    _ToolRegistry,
)
from thomas.core.config import AppConfig, MemoryConfig, ModelConfig, ServerConfig
from thomas.server.app_keys import (
    APP_ENGINE_MANAGER,
    APP_MEMORY,
    APP_RESTART_REQUESTED,
    APP_RUN_STORE_ENABLED,
    APP_RUN_STORE_MODULE,
    APP_RUNTIME_GUARD_TASK,
    APP_SESSIONS,
    APP_SHUTDOWN_EVENT,
    APP_TASK_LEDGER,
    APP_TOOLS,
    ChatSession,
)
from thomas.server.app_routes_init import _setup_routes_and_handlers


@pytest.mark.asyncio
async def test_task_ledger_routes_enrich_snapshot_and_validate_history_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = ChatSession(
        id="sess-1",
        conversation=[
            {"role": "user", "content": "Need help with invoicing."},
            {"role": "assistant", "content": "Please send the customer email."},
        ],
        profile="local",
        last_user_message="Need help with invoicing.",
        last_assistant_message="Please send the customer email.",
    )
    ledger = _Ledger(
        snapshot=_Snapshot("sess-1", {"status": "in_progress", "active_goal": "", "last_progress": ""}),
        history=[{"status": "started"}],
    )
    app, _ = _build_test_app(tmp_path, monkeypatch, ledger=ledger, sessions={"sess-1": session})

    client = await _start_client(app)
    try:
        response = await client.get("/api/task-ledger/current?session_id=sess-1")
        assert response.status == 200
        payload = await response.json()
        assert payload["snapshot"]["active_goal"] == ""
        assert payload["snapshot"]["status"] == "in_progress"
        assert payload["snapshot"]["missing_inputs"] == []

        invalid = await client.get("/api/task-ledger/history?limit=oops")
        assert invalid.status == 400

        history = await client.get("/api/task-ledger/history?session_id=sess-1&limit=1")
        assert history.status == 200
        history_payload = await history.json()
        assert history_payload["events"] == [{"status": "started"}]
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_chat_storage_static_compat_tools_and_restart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app, stored_chats = _build_test_app(tmp_path, monkeypatch)
    client = await _start_client(app)
    try:
        tools = await client.get("/api/tools")
        assert tools.status == 200
        tools_payload = await tools.json()
        assert tools_payload == {"tools": [], "count": 0}

        created = await client.put("/api/chats", json={"id": "chat-1", "title": "Inbox"})
        # api_chat_put now returns 200 + {ok: True, chat: ...} (was 201) to
        # align with tests/test_server_chats_api.py — see 0.15.36 in CHANGELOG.
        assert created.status == 200
        assert stored_chats["chat-1"]["title"] == "Inbox"

        listed = await client.get("/api/chats")
        assert listed.status == 200
        listed_payload = await listed.json()
        assert listed_payload["chats"] == [{"id": "chat-1", "title": "Inbox"}]

        deleted = await client.delete("/api/chats/chat-1")
        # api_chat_delete now returns 200 + {ok: True, deleted: <id>} (was 204).
        assert deleted.status == 200

        missing = await client.delete("/api/chats/chat-1")
        assert missing.status == 404

        static_file = await client.get("/static/hello.txt")
        assert static_file.status == 200
        assert await static_file.text() == "hello static"

        not_found = await client.get("/static/missing.txt")
        assert not_found.status == 404

        # A restart is accepted and waits for running checks and Build work to drain; with none running it goes now.
        restart = await client.post("/api/server/restart")
        assert restart.status == 202
        await asyncio.wait_for(app[APP_SHUTDOWN_EVENT].wait(), timeout=10)
        assert app[APP_RESTART_REQUESTED] is True
    finally:
        await client.close()
        # The restart closed check admission for the whole process; open it again so later tests are not refused.
        from thomas.server.precard import workers

        workers.open_admission()


@pytest.mark.asyncio
async def test_security_snapshot_and_engine_status_surface_registered_routes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _ = _build_test_app(tmp_path, monkeypatch)
    client = await _start_client(app)
    try:
        engines = await client.get("/api/engines")
        assert engines.status == 200
        assert (await engines.json())["engines"] == {"primary": "ok"}

        security = await client.get("/api/security/mutating-routes")
        assert security.status == 200
        payload = await security.json()
        policies = payload["policies"]
        assert any(item["sample_path"] == "/api/server/restart" for item in policies)
        assert any(item["path"] == "/webhooks/receive/github" for item in policies)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_startup_and_cleanup_manage_run_store_and_memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_store = _RunStore()
    memory = _Memory()
    app, _ = _build_test_app(
        tmp_path,
        monkeypatch,
        run_store_enabled=True,
        run_store=run_store,
        memory=memory,
    )

    client = await _start_client(app)
    try:
        assert run_store.startup_reconciliations
        assert APP_RUNTIME_GUARD_TASK in app
    finally:
        await client.close()

    assert run_store.shutdown_calls == [{"close_timeout": 5.0}]
    assert memory.closed is True


@pytest.mark.asyncio
async def test_run_store_janitor_reconciles_stale_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_store = _RunStore()

    def _reconcile_stale_runs(**kwargs: object) -> int:
        run_store.stale_reconciliations.append(dict(kwargs))
        return 2

    run_store.reconcile_stale_runs = _reconcile_stale_runs  # type: ignore[method-assign]
    monkeypatch.setattr("thomas.server.app_routes_init._RUN_STORE_JANITOR_INTERVAL_SECONDS", 0.01)
    app, _ = _build_test_app(
        tmp_path,
        monkeypatch,
        run_store_enabled=True,
        run_store=run_store,
        memory=_Memory(),
    )

    client = await _start_client(app)
    try:
        await asyncio.sleep(0.05)
    finally:
        await client.close()

    assert run_store.stale_reconciliations
    assert run_store.shutdown_calls == [{"close_timeout": 5.0}]


@pytest.mark.asyncio
async def test_static_compat_rejects_traversal_and_page_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _ = _build_test_app(tmp_path, monkeypatch)
    client = await _start_client(app)
    try:
        for route in ("/", "/settings", "/companion"):
            response = await client.get(route)
            assert response.status == 200
            assert await response.text() == "ok"

        # The old Mission Control address leads to the Agents workspace, so saved links keep working.
        mission = await client.get("/mission", allow_redirects=False)
        assert mission.status == 302
        assert mission.headers["Location"] == "/agents"

        # /landing was a dead deep-link that only ever redirected; the route is
        # gone and must stay gone rather than silently serving a broken page.
        landing_response = await client.get("/landing")
        assert landing_response.status == 404

        for route in ("/my-stuff", "/my-stuff/", "/my_stuff", "/my_stuff/"):
            response = await client.get(route)
            assert response.status == 200
            assert await response.text() == "my stuff static"

        static_file = await client.get("/static/hello.txt")
        assert static_file.status == 200
        assert static_file.headers["Content-Type"].startswith("text/plain")

        blocked = await client.get("/static/../secrets.txt")
        assert blocked.status == 404
    finally:
        await client.close()
