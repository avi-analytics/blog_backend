"""Example handlers for config-driven API routes."""

from __future__ import annotations


async def echo_request(body=None, query_params=None, path_params=None, **_):
    """Return the payload the caller sent."""
    return {
        "body": body,
        "query_params": query_params or {},
        "path_params": path_params or {},
    }
