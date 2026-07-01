"""Local stdio MCP server exposing read-only sign-in queries for the
resume-admin API (resume.naplab.org).

Thin wrappers around the deployed admin API — the server returns the API's
JSON back to Claude with minimal reshaping. All summarization/formatting is
expected to happen in conversation, not here.

Config (read from the environment at startup, never hardcoded):
  ADMIN_API_KEY       secret sent as the X-Admin-Key header on every request
  ADMIN_API_BASE_URL  base URL of the admin API, e.g. https://resume.naplab.org
"""

import os
import sys

import httpx
from mcp.server.fastmcp import FastMCP

TIMEOUT_SECONDS = 10.0


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        # Fail fast at launch with a clear message rather than failing
        # confusingly on the first tool call.
        sys.stderr.write(
            f"error: required environment variable {name} is not set.\n"
            "Set ADMIN_API_KEY and ADMIN_API_BASE_URL before starting the server.\n"
        )
        sys.exit(1)
    return value


ADMIN_API_KEY = _require_env("ADMIN_API_KEY")
ADMIN_API_BASE_URL = _require_env("ADMIN_API_BASE_URL").rstrip("/")

mcp = FastMCP("resume-admin")


def _get(path: str, params: dict | None = None):
    """Perform a GET against the admin API and return either the parsed JSON
    or a short, human-readable error string suitable to hand back to Claude.

    Never raises: every failure mode (auth, 5xx, timeout, connection, bad
    JSON) is converted into a clean message instead of a stack trace.
    """
    url = f"{ADMIN_API_BASE_URL}{path}"
    headers = {"X-Admin-Key": ADMIN_API_KEY}
    try:
        response = httpx.get(
            url, params=params, headers=headers, timeout=TIMEOUT_SECONDS
        )
    except httpx.TimeoutException:
        return f"Request timed out after {TIMEOUT_SECONDS:.0f}s — the admin API did not respond."
    except httpx.RequestError as exc:
        return f"Could not reach the admin API at {ADMIN_API_BASE_URL} ({exc.__class__.__name__})."

    if response.status_code == 401:
        return "Authentication failed — check ADMIN_API_KEY."
    if response.status_code == 403:
        return "Access forbidden (403) — the admin API rejected this key."
    if response.status_code == 404:
        return f"Not found (404) — no endpoint at {path}."
    if response.status_code >= 500:
        return f"Admin API server error ({response.status_code})."
    if response.status_code != 200:
        return f"Unexpected response ({response.status_code}): {response.text[:200]}"

    try:
        return response.json()
    except ValueError:
        return f"Admin API returned a non-JSON response: {response.text[:200]}"


@mcp.tool()
def last_signin() -> object:
    """Return the most recent sign-in row from resume.naplab.org."""
    return _get("/api/admin/signins", params={"limit": 1})


@mcp.tool()
def signin_count(days: int) -> object:
    """Return the number of sign-ins over the past `days` days."""
    return _get("/api/admin/signins/count", params={"days": days})


@mcp.tool()
def signin_history(email: str, days: int | None = None) -> object:
    """Return sign-in rows for `email`, optionally limited to the past `days` days."""
    params: dict = {"email": email}
    if days is not None:
        params["days"] = days
    return _get("/api/admin/signins", params=params)


if __name__ == "__main__":
    mcp.run()
