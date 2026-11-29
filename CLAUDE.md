# Claude Instructions for Thomas

Read AGENTS.md immediately. Every rule in that file applies to you.

## Claude-specific rules

- You MUST commit through the native Thomas commit tools and MUST NOT write reserved Thomas trailers yourself. `Thomas-Agent` is one of the nine reserved names in `scripts/crew/brief/commit_integrity.py`; the tools generate and verify that whole block exactly once, and `validate_caller_message` refuses a message that already contains one (`caller message contains reserved Thomas trailer(s)`, `blocker_class: broken_repo_tool`). Every commit still ends up tagged `Thomas-Agent: claude` — the tool puts it there. Trailers that are NOT reserved are still yours to write, and sometimes you must: `Thomas-Protected-Files-Approved` and `Co-Authored-By` are both accepted.
- You MUST run the agent startup router before doing any work:
  `python scripts/crew/brief/startup_router.py --summary "<task summary>"`
- You MUST NOT create files matching `*_part*.py` or `*.part*.py`. This is a monolith split pattern that is banned. If a file is too large, refactor it into separate modules with normal Python imports.
- You MUST NOT use `exec()` to load code from other files. Use normal imports.
- You MUST NOT modify any file listed in `agent_safety.toml` under `[protected_files]` without explicit user approval.
- You MUST NOT commit with `--no-verify`. Pre-commit hooks exist for a reason.
- You MUST run `ruff check` on any Python file you modify before committing.

## How to write about Calvin in anything public

Commit messages, CHANGELOG entries, PR titles and descriptions, and release notes
are public and effectively permanent — a merged PR keeps its commit list on GitHub
forever. Calvin reads these long after they are written, and has found himself
described in them without knowing it. When your text refers to the person who owns
this project:

- **Write to him in the second person** — "you", "your". Not "the owner", not
  "the user", not his name in the third person.
- **Never characterize his ability, background, or knowledge.** No "is not a
  programmer", "non-technical", "cannot read code", "did not understand". Describe
  what the software did and what it failed to show. That is the finding; the person
  is not.
- **Quote him directly when it is evidence.** His actual words about what he wanted
  are the clearest justification a change can have. Quote the request, never a
  judgement about the requester.
- **Do not infer pronouns.** They have not been stated. If a third-person reference
  is genuinely unavoidable, use they/them.
- The same rule applies to anything else that leaves this machine: issue text,
  plan files that get published, and generated docs.

## How to use Thomas as a user (owner rule, 2026-11-08)

Use the real Thomas desktop app, driven through its built-in agent bridge
(`desktop/main.js` `startBridge()`; port and token in `runtime/browser_profile/bridge.json`).
Never open Thomas on a port in a browser or the Browser pane, and never take the owner's mouse.
The desktop app starts other things that must be tested too.

## What Thomas is

Thomas is an AI-first workspace platform. `thomas/marketplace/` holds domain modules — most were added in bulk on 2026-03-23, never had a focused commit afterward, and were not called in real usage despite being wired into the tool registry on every boot. Being reachable from that registry was mistaken for being used, and this rule protected that mistake for six months. The marketplace *product feature* is a different thing and is unaffected: the installable-plugin system (`extensions/`, `/api/marketplace/*`). A new domain module needs a caller and a test before it lands. Code with no caller is not a feature, it is debt — flag it, don't protect it.

## Architecture in 30 seconds

- `thomas/agent/` — Chat dispatch and agent loop. Casual messages get fast replies, actionable messages get dispatched to the task manager.
- `thomas/core/` — Config, persistence, token economy, LLM clients. This is the bottom of the dependency tree. Do NOT add new imports from `thomas/server/` or `thomas/tools/` — a few legacy ones remain and are tracked as debt in `thomas/_architecture.py` (the goal is to invert them, not add more).
- `thomas/server/` — aiohttp web app, routes, web UI.
- `thomas/cli/` — CLI and REPL.
- `thomas/tools/` — Tool definitions and registry.
- `thomas/memory/` — Conversation and context stores.
- Everything else under `thomas/` — Marketplace domain modules. Most were added in bulk and are unused (see "What Thomas is" above); treat them as liabilities to remove, not as features to keep. Before extending one, check it has a real caller.

## Branch awareness (required — prevents duplicate work)

Before creating ANY new file or feature, check for existing work on other branches:

```bash
git branch -a --list '*<keyword>*'          # branches named after the feature
git log --all --oneline --grep='<keyword>'  # commits mentioning it anywhere
```

Replace `<keyword>` with the core noun of your task (e.g., `channel`, `discord`, `voice`, `marketplace`).

If you find matching branches or commits:
1. Read the diff: `git log --oneline master..<branch>` to see what was done.
2. Ask the user before building anything new — the work may just need a merge.
3. If the branch has real, working code, merge or cherry-pick it instead of rewriting.

The startup router (`crew/brief/startup_router.py`) now scans branches automatically and will warn you. **Do not ignore branch scan warnings.**

## Before you write code

1. Read `AGENTS.md` (full rules and router startup)
2. Read `GUARDRAILS.md` (immutable project rules)
3. Read the module-level `GUARDRAILS.md` in whatever directory you're modifying (if one exists)
4. Check `agent_safety.toml` for protected files, forbidden patterns, and circular import rules

## Installed Claude Code tooling (use it — don't wait to be asked)

- `/code-review` - run on any nontrivial diff before committing to `dev`
- `/security-review` - run when touching `thomas/server/`, `/gateway` routes, or auth/token/secret handling
- `frontend-design` skill + Playwright MCP - any `thomas/server/web/` UI work: apply the design skill, then verify live at http://127.0.0.1:8899 (`run-ui.cmd`)
- `code-simplifier` agent - run after completing a refactor or a logical chunk of new code
- Context7 MCP - pull current docs for aiohttp/ChromaDB/sentence-transformers instead of answering from memory
- `/feature-dev` - use for multi-file features (explorer → architect → reviewer flow)
