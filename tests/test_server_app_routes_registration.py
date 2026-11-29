"""Optional route families register, wire their dependencies, and fail one row at a time."""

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


def test_optional_route_registration_wires_runtime_dependencies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _fake_runtime_guard_loop(app_ref: web.Application) -> None:
        _ = app_ref
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise

    monkeypatch.setattr("thomas.server.app_routes_init._runtime_guard_loop", _fake_runtime_guard_loop)

    web_dir = tmp_path / "web"
    (web_dir / "static").mkdir(parents=True, exist_ok=True)
    app = web.Application()
    app[APP_SHUTDOWN_EVENT] = asyncio.Event()
    app[APP_RESTART_REQUESTED] = False
    app[APP_TASK_LEDGER] = SimpleNamespace(update=lambda *args, **kwargs: None)
    app[APP_SESSIONS] = {}
    app[APP_MEMORY] = _Memory()
    app[APP_RUN_STORE_ENABLED] = False
    app[APP_RUN_STORE_MODULE] = None
    app[APP_ENGINE_MANAGER] = SimpleNamespace(status=lambda: {"primary": "ok"})

    called: dict[str, object] = {}

    def _record(name: str):
        def _inner(*args, **kwargs):  # type: ignore[no-untyped-def]
            called[name] = {"args": args, "kwargs": kwargs}

        return _inner

    monkeypatch.setitem(
        sys.modules, "thomas.server.routes.gateway", SimpleNamespace(register_gateway_routes=_record("gateway"))
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.chat_auxiliary",
        SimpleNamespace(register_chat_auxiliary_routes=_record("chat_aux")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.sessions_aiohttp",
        SimpleNamespace(register_sessions_routes=_record("sessions")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.models_aiohttp",
        SimpleNamespace(register_models_routes=_record("models")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.setup_aiohttp",
        SimpleNamespace(register_setup_routes=_record("setup")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.third_party_agent_access_aiohttp",
        SimpleNamespace(register_third_party_agent_access_routes=_record("third_party")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.preferences_aiohttp",
        SimpleNamespace(register_preferences_routes=_record("preferences")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.onboarding_aiohttp",
        SimpleNamespace(register_onboarding_routes=_record("onboarding")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.memory_aiohttp",
        SimpleNamespace(register_memory_routes=_record("memory_routes")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.search",
        SimpleNamespace(register_search_routes=_record("search")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.secrets_aiohttp",
        SimpleNamespace(register_secrets_routes=_record("secrets")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.local_projects_aiohttp",
        SimpleNamespace(register_local_project_routes=_record("local_projects")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.marketplace_catalog_aiohttp",
        SimpleNamespace(register_marketplace_catalog_routes=_record("marketplace")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.plugin_hosting",
        SimpleNamespace(register_plugin_hosting_routes=_record("plugin_hosting")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.life_manager_aiohttp",
        SimpleNamespace(register_life_manager_routes=_record("life_manager")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.mission",
        SimpleNamespace(register_mission_routes=_record("mission")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.observability",
        SimpleNamespace(register_observability_routes=_record("observability")),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.chat_v2",
        SimpleNamespace(register_chat_v2_routes=_record("chat_v2")),
    )

    async def _read_json(request: web.Request) -> dict[str, object]:
        return dict(await request.json())

    async def _save_chat_to_disk(chat: dict[str, object]) -> None:
        _ = chat

    async def _delete_chat_from_disk(chat_id: str) -> bool:
        _ = chat_id
        return True

    async def _load_all_chats_from_disk() -> list[dict[str, object]]:
        return []

    async def _read_chat_from_disk(chat_id: str) -> dict[str, object]:
        return {"id": chat_id}

    locals_dict = {
        "_require_api_access": lambda request: None,
        "_require_loopback": lambda request: None,
        "_is_json_content_type": lambda request: True,
        "_read_json": _read_json,
        "_sanitize_chat_payload": lambda payload: dict(payload),
        "_save_chat_to_disk": _save_chat_to_disk,
        "_delete_chat_from_disk": _delete_chat_from_disk,
        "_load_all_chats_from_disk": _load_all_chats_from_disk,
        "_session_lock_for": lambda session_id: asyncio.Lock(),
        "_begin_session_run": lambda session_id: None,
        "_end_session_run": lambda session_id: None,
        "_task_ledger_update": lambda session_id, goal=None, status="in_progress": None,
        "_model_cfg_with_secrets": lambda cfg, profile, model_cfg: {"profile": profile, "model": model_cfg.model},
        "_failover_cfgs_with_secrets": lambda cfg, profile: [{"profile": "backup"}],
        "_chat_file_for": lambda chat_id: tmp_path / f"{chat_id}.json",
        "_read_chat_from_disk": _read_chat_from_disk,
        "_build_tools": lambda runtime_cfg: [{"name": "shell"}],
        "index": lambda request: web.Response(text="index"),
        "settings": lambda request: web.Response(text="settings"),
        "companion": lambda request: web.Response(text="companion"),
    }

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

    assert {"gateway", "sessions", "chat_aux", "models", "setup", "third_party", "preferences", "onboarding"}.issubset(
        called.keys()
    )
    assert {"memory_routes", "search", "secrets", "local_projects", "marketplace", "plugin_hosting"}.issubset(
        called.keys()
    )
    assert {"life_manager", "mission", "observability", "chat_v2"}.issubset(called.keys())
    assert callable(called["chat_aux"]["kwargs"]["require_api_access"])


@pytest.mark.asyncio
async def test_route_edges_cover_missing_ledger_engine_tool_registry_and_unknown_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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

    app = web.Application()
    app[APP_SHUTDOWN_EVENT] = asyncio.Event()
    app[APP_RESTART_REQUESTED] = False
    app[APP_TASK_LEDGER] = None
    app[APP_SESSIONS] = {}
    app[APP_MEMORY] = _Memory()
    app[APP_RUN_STORE_ENABLED] = False
    app[APP_RUN_STORE_MODULE] = None
    app[APP_ENGINE_MANAGER] = None
    app[APP_TOOLS] = _ToolRegistry(
        [
            SimpleNamespace(name="shell", description="Run shell commands", category="system", parameters="bad"),
            SimpleNamespace(name="memory", description="Query memory", category="knowledge", parameters={"q": "str"}),
        ]
    )

    async def _read_json(request: web.Request) -> dict[str, object]:
        return dict(await request.json())

    async def _save_chat_to_disk(chat: dict[str, object]) -> None:
        _ = chat

    async def _delete_chat_from_disk(chat_id: str) -> bool:
        _ = chat_id
        return True

    async def _load_all_chats_from_disk() -> list[dict[str, object]]:
        return []

    async def _simple_page(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    async def _custom_mutation(_request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    app.router.add_post("/custom/action", _custom_mutation)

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
        locals_dict={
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
        },
    )

    client = await _start_client(app)
    try:
        current = await client.get("/api/task-ledger/current")
        assert current.status == 404

        history = await client.get("/api/task-ledger/history")
        assert history.status == 404

        engines = await client.get("/api/engines")
        assert engines.status == 200
        assert await engines.json() == {"status": "unavailable"}

        tools = await client.get("/api/tools")
        assert tools.status == 200
        tools_payload = await tools.json()
        assert tools_payload == {
            "tools": [
                {
                    "id": "shell",
                    "name": "shell",
                    "description": "Run shell commands",
                    "category": "system",
                    "status": "active",
                    "params": {},
                    "parameters": {},
                },
                {
                    "id": "memory",
                    "name": "memory",
                    "description": "Query memory",
                    "category": "knowledge",
                    "status": "active",
                    "params": {"q": "str"},
                    "parameters": {"q": "str"},
                },
            ],
            "count": 2,
        }

        blocked = await client.get("/static/")
        assert blocked.status == 404

        security = await client.get("/api/security/mutating-routes")
        assert security.status == 200
        policies = (await security.json())["policies"]
        assert {
            "method": "POST",
            "path": "/custom/action",
            "sample_path": "/custom/action",
            "authz": "unknown",
            "csrf": "unknown",
            "enforced_by": [],
        } in policies
    finally:
        await client.close()


def test_route_registration_skips_when_runtime_guards_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def _fake_runtime_guard_loop(app_ref: web.Application) -> None:
        _ = app_ref
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise

    monkeypatch.setattr("thomas.server.app_routes_init._runtime_guard_loop", _fake_runtime_guard_loop)
    web_dir = tmp_path / "web"
    (web_dir / "static").mkdir(parents=True, exist_ok=True)
    app = web.Application()
    app[APP_SHUTDOWN_EVENT] = asyncio.Event()
    app[APP_RESTART_REQUESTED] = False
    app[APP_TASK_LEDGER] = None
    app[APP_SESSIONS] = {}
    app[APP_MEMORY] = _Memory()
    app[APP_RUN_STORE_ENABLED] = False
    app[APP_RUN_STORE_MODULE] = None
    app[APP_ENGINE_MANAGER] = None

    async def _simple_page(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    cfg = AppConfig(
        models={"local": ModelConfig(name="local", model="dummy")},
        default_model="local",
        memory=MemoryConfig(root=str(tmp_path)),
        server=ServerConfig(access_mode="local"),
    )

    with caplog.at_level("WARNING"):
        _setup_routes_and_handlers(
            app,
            cfg,
            web_dir,
            tmp_path / "chat_store",
            asyncio.Lock(),
            locals_dict={
                "_require_api_access": None,
                "_require_loopback": None,
                "_is_json_content_type": lambda request: True,
                "_read_json": None,
                "_sanitize_chat_payload": lambda payload: dict(payload),
                "_save_chat_to_disk": None,
                "_delete_chat_from_disk": None,
                "_load_all_chats_from_disk": lambda: [],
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
            },
        )

    text = caplog.text
    assert "Chat/session route registration skipped: missing runtime dependencies" in text
    assert "Models route registration skipped: missing runtime dependencies" in text
    assert "Setup route registration skipped: missing runtime dependencies" in text
    assert "Third-party access route registration skipped: missing runtime dependencies" in text
    assert "Preferences/memory route registration skipped: missing runtime dependencies" in text
    assert "Search route registration skipped: missing runtime dependencies" in text
    assert "Secrets route registration skipped: missing runtime dependencies" in text
    assert "Local project route registration skipped: missing runtime dependencies" in text
    assert "Marketplace route registration skipped: missing runtime dependencies" in text
    assert "Mission routes unavailable: missing API access guard" in text


def test_route_registration_logs_module_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    async def _fake_runtime_guard_loop(app_ref: web.Application) -> None:
        _ = app_ref
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise

    monkeypatch.setattr("thomas.server.app_routes_init._runtime_guard_loop", _fake_runtime_guard_loop)
    web_dir = tmp_path / "web"
    (web_dir / "static").mkdir(parents=True, exist_ok=True)
    app = web.Application()
    app[APP_SHUTDOWN_EVENT] = asyncio.Event()
    app[APP_RESTART_REQUESTED] = False
    app[APP_TASK_LEDGER] = SimpleNamespace(update=lambda *args, **kwargs: None)
    app[APP_SESSIONS] = {}
    app[APP_MEMORY] = _Memory()
    app[APP_RUN_STORE_ENABLED] = False
    app[APP_RUN_STORE_MODULE] = None
    app[APP_ENGINE_MANAGER] = SimpleNamespace(status=lambda: {"primary": "ok"})

    def _boom(name: str, exc: Exception):
        def _inner(*args, **kwargs):  # type: ignore[no-untyped-def]
            _ = args, kwargs
            raise exc

        return _inner

    session_calls: list[object] = []
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.chat_auxiliary",
        SimpleNamespace(register_chat_auxiliary_routes=_boom("chat-aux", KeyError("chat-aux"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.sessions_aiohttp",
        SimpleNamespace(register_sessions_routes=lambda *args, **kwargs: session_calls.append((args, kwargs))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.models_aiohttp",
        SimpleNamespace(register_models_routes=_boom("models", KeyError("models"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.setup_aiohttp",
        SimpleNamespace(register_setup_routes=_boom("setup", RuntimeError("setup"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.third_party_agent_access_aiohttp",
        SimpleNamespace(register_third_party_agent_access_routes=_boom("third-party", KeyError("third-party"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.preferences_aiohttp",
        SimpleNamespace(register_preferences_routes=_boom("preferences", ValueError("preferences"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.onboarding_aiohttp",
        SimpleNamespace(register_onboarding_routes=lambda *args, **kwargs: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.memory_aiohttp",
        SimpleNamespace(register_memory_routes=lambda *args, **kwargs: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.search",
        SimpleNamespace(register_search_routes=_boom("search", ValueError("search"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.secrets_aiohttp",
        SimpleNamespace(register_secrets_routes=_boom("secrets", ValueError("secrets"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.local_projects_aiohttp",
        SimpleNamespace(register_local_project_routes=_boom("local-projects", ValueError("local-projects"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.marketplace_catalog_aiohttp",
        SimpleNamespace(register_marketplace_catalog_routes=_boom("marketplace", KeyError("marketplace"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.plugin_hosting",
        SimpleNamespace(register_plugin_hosting_routes=lambda *args, **kwargs: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.life_manager_aiohttp",
        SimpleNamespace(register_life_manager_routes=lambda *args, **kwargs: None),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.mission",
        SimpleNamespace(register_mission_routes=_boom("mission", KeyError("mission"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.observability",
        SimpleNamespace(register_observability_routes=_boom("observability", KeyError("observability"))),
    )
    monkeypatch.setitem(
        sys.modules,
        "thomas.server.routes.chat_v2",
        SimpleNamespace(register_chat_v2_routes=_boom("chat-v2", KeyError("chat-v2"))),
    )

    async def _read_json(request: web.Request) -> dict[str, object]:
        return dict(await request.json())

    async def _save_chat_to_disk(chat: dict[str, object]) -> None:
        _ = chat

    async def _delete_chat_from_disk(chat_id: str) -> bool:
        _ = chat_id
        return True

    async def _load_all_chats_from_disk() -> list[dict[str, object]]:
        return []

    async def _read_chat_from_disk(chat_id: str) -> dict[str, object]:
        return {"id": chat_id}

    async def _simple_page(_request: web.Request) -> web.Response:
        return web.Response(text="ok")

    cfg = AppConfig(
        models={"local": ModelConfig(name="local", model="dummy")},
        default_model="local",
        memory=MemoryConfig(root=str(tmp_path)),
        server=ServerConfig(access_mode="local"),
    )

    with caplog.at_level("WARNING"):
        _setup_routes_and_handlers(
            app,
            cfg,
            web_dir,
            tmp_path / "chat_store",
            asyncio.Lock(),
            locals_dict={
                "_require_api_access": lambda request: None,
                "_require_loopback": lambda request: None,
                "_is_json_content_type": lambda request: True,
                "_read_json": _read_json,
                "_sanitize_chat_payload": lambda payload: dict(payload),
                "_save_chat_to_disk": _save_chat_to_disk,
                "_delete_chat_from_disk": _delete_chat_from_disk,
                "_load_all_chats_from_disk": _load_all_chats_from_disk,
                "_session_lock_for": lambda session_id: asyncio.Lock(),
                "_begin_session_run": lambda session_id: None,
                "_end_session_run": lambda session_id: None,
                "_task_ledger_update": lambda session_id, goal=None, status="in_progress": None,
                "_model_cfg_with_secrets": lambda cfg_ref, profile, model_cfg: {
                    "profile": profile,
                    "model": model_cfg.model,
                },
                "_failover_cfgs_with_secrets": lambda cfg_ref, profile: [{"profile": "backup"}],
                "_chat_file_for": lambda chat_id: tmp_path / f"{chat_id}.json",
                "_read_chat_from_disk": _read_chat_from_disk,
                "_build_tools": lambda runtime_cfg: [{"name": "shell"}],
                "index": _simple_page,
                "settings": _simple_page,
                "companion": _simple_page,
            },
        )

    text = caplog.text
    assert session_calls, "session lifecycle must register even when optional chat helpers fail"
    assert "Chat auxiliary routes unavailable:" in text
    assert "Session routes unavailable:" not in text
    assert "Models routes unavailable:" in text
    assert "Setup routes unavailable:" in text
    assert "Third-party access routes unavailable:" in text
    assert "Preferences/memory routes unavailable:" in text
    assert "Search routes unavailable:" in text
    assert "Secrets routes unavailable:" in text
    assert "Local project routes unavailable:" in text
    assert "Marketplace routes unavailable:" in text
    assert "Mission routes unavailable:" in text
    assert "Observability routes unavailable:" in text
    # Chat V2 owns POST /api/chat and nothing else registers it, so this failure
    # used to leave the server running with no chat endpoint at all -- a bare 404
    # and one log line. It is now an ERROR, and the route is claimed by a 503
    # sentinel so the failure reports itself where the caller meets it.
    assert "Chat V2 route registration FAILED" in text
    assert "503 chat_v2_registration_failed" in text
    chat_routes = [
        resource
        for resource in app.router.resources()
        if str(resource.canonical or "") in {"/api/chat", "/api/v2/chat"}
    ]
    assert len(chat_routes) == 2, "the chat endpoints must stay claimed when Chat V2 cannot register"
