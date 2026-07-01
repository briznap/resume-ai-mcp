# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A local, stdio-based MCP server (`resume-admin`) that wraps the read-only admin
sign-in API on resume.naplab.org. It exists as a **standalone client** of that
deployed API — it is deliberately separate from the resume-app repo, has no repo
access, and is never deployed. It runs on the local machine only, registered
with Claude Code so sign-in questions can be asked in conversation.

The entire implementation is `server.py` (~120 lines).

## Commands

```sh
# Setup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run directly (requires both env vars; fails fast otherwise)
ADMIN_API_KEY=… ADMIN_API_BASE_URL=https://resume.naplab.org ./.venv/bin/python server.py

# Register with Claude Code (use the venv python so mcp/httpx are on the path)
claude mcp add --transport stdio resume-admin \
  --env ADMIN_API_KEY=<key> --env ADMIN_API_BASE_URL=https://resume.naplab.org \
  -- ~/Documents/claude/resume-ai-mcp/.venv/bin/python ~/Documents/claude/resume-ai-mcp/server.py
```

There is no test suite. To exercise the server without Claude Code, drive it
over stdio with `mcp.client.stdio` (list tools / call a tool) — the server
speaks the standard MCP protocol on stdin/stdout.

## Architecture / conventions

- **FastMCP + stdio.** Tools are registered with `@mcp.tool()`; `mcp.run()` uses
  stdio transport. Do not add SSE/HTTP transport — local-only by design.
- **Config is environment-only, read at startup.** `ADMIN_API_KEY` and
  `ADMIN_API_BASE_URL` are required via `_require_env`, which exits(1) with a
  stderr message if either is missing. Never hardcode the key or domain.
- **Tools are thin passthroughs.** Each tool calls `_get(path, params)` and
  returns the API's JSON to Claude with minimal reshaping. Summarization and
  formatting happen in conversation, not in the server — keep it that way.
- **`_get` never raises.** Every failure mode (401/403/404/5xx/timeout/
  connection/non-JSON) is converted to a short human-readable string returned as
  the tool result. When adding a tool, route all HTTP through `_get`.
- **Single secret only.** Auth is one `X-Admin-Key` header. An earlier
  Pangolin-level second auth layer is intentionally out of scope — do not add a
  second credential or header unless a future task explicitly reintroduces it.
- Read-only surface only: no write/mutation tools, no prompt-querying, no
  profile-slug params (the underlying API doesn't expose the latter).
