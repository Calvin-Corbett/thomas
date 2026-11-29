"""The fakes and the import guard the route-wiring tests build their app with."""

from __future__ import annotations

import asyncio
import builtins
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from thomas.core.config import AppConfig, MemoryConfig, ModelConfig, ServerConfig
from thomas.server.app_keys import (
    APP_ENGINE_MANAGER,
    APP_MEMORY,
    APP_RESTART_REQUESTED,
    APP_RUN_STORE_ENABLED,
    APP_RUN_STORE_MODULE,
    APP_SESSIONS,
    APP_SHUTDOWN_EVENT,
    APP_TASK_LEDGER,
    ChatSession,
)
from thomas.server.app_routes_init import _setup_routes_and_handlers


class _Snapshot:
    def __init__(self, session_id: str, payload: dict[str, object]) -> None:
        self.session_id = session_id
        self._payload = dict(payload)

    def to_dict(self) -> dict[str, object]:
        return dict(self._payload)


class _Ledger:
    def __init__(self, snapshot: _Snapshot | None = None, history: list[dict[str, object]] | None = None) -> None:
        self.snapshot = snapshot
        self.history = history or []

    def get_current(self, session_id: str) -> _Snapshot | None:
        _ = session_id
        return self.snapshot

    def get_latest(self) -> _Snapshot | None:
        return self.snapshot

    def get_history(self, session_id: str, *, limit: int) -> list[dict[str, object]]:
        _ = session_id
        return list(self.history[:limit])


class _Memory:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class _RunStore:
    def __init__(self) -> None:
        self.startup_reconciliations: list[dict[str, object]] = []
        self.shutdown_calls: list[dict[str, object]] = []
        self.stale_reconciliations: list[dict[str, object]] = []

    def reconcile_orphaned_runs(self, **kwargs: object) -> int:
        self.startup_reconciliations.append(dict(kwargs))
        return 1

    def reconcile_stale_runs(self, **kwargs: object) -> int:
        self.stale_reconciliations.append(dict(kwargs))
        return 0

    def shutdown(self, **kwargs: object) -> None:
        self.shutdown_calls.append(dict(kwargs))


class _ToolRegistry:
    def __init__(self, tools: list[object]) -> None:
        self._tools = list(tools)

    def list_tools(self) -> list[object]:
        return list(self._tools)


# Route modules the server's core imports: the Autopilot restart pass reads the goal and message markers from the
# first two, and the restart route asks the third whether a Build run is live before it restarts. They are not
# optional route families, so blocking them would test a server whose core cannot run.
_STARTUP_ROUTE_MODULES = frozenset(
    {
        "thomas.server.routes.autopilot_goal",
        "thomas.server.routes.autopilot_messages",
        "thomas.server.routes.evolve_agent_run_state",
    }
)


def _block_optional_route_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def _guarded_import(name: str, globals=None, locals=None, fromlist=(), level=0):  # type: ignore[no-untyped-def]
        if name.startswith("thomas.server.routes.") and name not in _STARTUP_ROUTE_MODULES:
            raise ModuleNotFoundError(name)
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _guarded_import)


def _build_test_app(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    ledger: _Ledger | None = None,
    sessions: dict[str, ChatSession] | None = None,
    run_store_enabled: bool = False,
    run_store: _RunStore | None = None,
    memory: _Memory | None = None,
) -> tuple[web.Application, dict[str, dict[str, object]]]:
    _block_optional_route_imports(monkeypatch)

    async def _fake_runtime_guard_loop(app_ref: web.Application) -> None:
        _ = app_ref
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise

    monkeypatch.setattr("thomas.server.app_routes_init._runtime_guard_loop", _fake_runtime_guard_loop)

    web_dir = tmp_path / "web"
    static_dir = web_dir / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "hello.txt").write_text("hello static", encoding="utf-8")
    (static_dir / "my_stuff.html").write_text("my stuff static", encoding="utf-8")

    stored_chats: dict[str, dict[str, object]] = {}
    app = web.Application()
    app[APP_SHUTDOWN_EVENT] = asyncio.Event()
    app[APP_RESTART_REQUESTED] = False
    app[APP_TASK_LEDGER] = ledger
    app[APP_SESSIONS] = sessions or {}
    app[APP_MEMORY] = memory or _Memory()
    app[APP_RUN_STORE_ENABLED] = run_store_enabled
    app[APP_RUN_STORE_MODULE] = run_store
    app[APP_ENGINE_MANAGER] = SimpleNamespace(status=lambda: {"primary": "ok"})

    async def _read_json(request: web.Request) -> dict[str, object]:
        return dict(await request.json())

    async def _save_chat_to_disk(chat: dict[str, object]) -> None:
        stored_chats[str(chat["id"])] = dict(chat)

    async def _delete_chat_from_disk(chat_id: str) -> bool:
        return stored_chats.pop(chat_id, None) is not None

    async def _load_all_chats_from_disk() -> list[dict[str, object]]:
        return list(stored_chats.values())

    async def _simple_page(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    locals_dict = {
        "_require_api_access": lambda request: None,
        "_require_loopback": lambda request: None,
        "_is_json_content_type": lambda request: True,
        "_read_json": _read_json,
        "_sanitize_chat_payload": lambda payload: dict(payload),
        "_save_chat_to_disk": _save_chat_to_disk,
        "_delete_chat_from_disk": _delete_chat_from_disk,
        "_load_all_chats_from_disk": _load_all_chats_from_disk,
        "_session_lock_for": None,
        "_begin_session_run": None,
        "_end_session_run": None,
        "_task_ledger_update": None,
        "_model_cfg_with_secrets": None,
        "_failover_cfgs_with_secrets": None,
        "_chat_file_for": None,
        "_read_chat_from_disk": None,
        "_build_tools": None,
        "index": _simple_page,
        "settings": _simple_page,
        "companion": _simple_page,
    }

    async def _webhook(_request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    app.router.add_post("/webhooks/receive/github", _webhook)

    cfg = AppConfig(
        models={"local": ModelConfig(name="local", model="dummy")},
        default_model="local",
        memory=MemoryConfig(root=str(tmp_path)),
        server=ServerConfig(access_mode="local"),
    )
    _setup_routes_and_handlers(
        app,
        cfg,
        web_dir,
        tmp_path / "chat_store",
        asyncio.Lock(),
        locals_dict=locals_dict,
    )
    return app, stored_chats


async def _start_client(app: web.Application) -> TestClient:
    client = TestClient(TestServer(app))
    await client.start_server()
    return client
