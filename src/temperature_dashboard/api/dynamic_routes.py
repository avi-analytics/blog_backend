"""Helpers for loading config-driven API routes."""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.routing import APIRoute

SUPPORTED_METHODS = {"GET", "POST"}


@dataclass(slots=True)
class RouteDefinition:
    path: str
    methods: tuple[str, ...]
    module: str
    function: str
    summary: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    status_code: int | None = None

    @property
    def handler_name(self) -> str:
        return f"{self.module}.{self.function}"


def load_route_definitions(config_path: Path) -> list[RouteDefinition]:
    if not config_path.exists():
        return []

    raw_config = json.loads(config_path.read_text(encoding="utf-8"))
    if isinstance(raw_config, list):
        route_items = raw_config
    else:
        route_items = raw_config.get("routes", [])

    if not isinstance(route_items, list):
        raise ValueError(f"Route config {config_path} must define a 'routes' list.")

    return [_parse_route_definition(item, config_path) for item in route_items]


def register_dynamic_routes(app, route_definitions: list[RouteDefinition]) -> None:
    _validate_route_collisions(app, route_definitions)
    for route_definition in route_definitions:
        endpoint = _build_dynamic_endpoint(route_definition)
        app.add_api_route(
            route_definition.path,
            endpoint,
            methods=list(route_definition.methods),
            summary=route_definition.summary,
            description=route_definition.description,
            tags=route_definition.tags,
            status_code=route_definition.status_code,
            name=route_definition.handler_name,
        )


def _parse_route_definition(item: Any, config_path: Path) -> RouteDefinition:
    if not isinstance(item, dict):
        raise ValueError(f"Every route entry in {config_path} must be a JSON object.")

    path = item.get("path")
    if not isinstance(path, str) or not path.startswith("/"):
        raise ValueError(f"Route entries in {config_path} must include an absolute 'path'.")

    methods = _parse_methods(item, config_path)
    module, function = _parse_handler_reference(item, config_path)
    summary = item.get("summary")
    description = item.get("description")
    status_code = item.get("status_code")
    tags = item.get("tags")

    if summary is not None and not isinstance(summary, str):
        raise ValueError(f"Route summary for {path} in {config_path} must be a string.")
    if description is not None and not isinstance(description, str):
        raise ValueError(f"Route description for {path} in {config_path} must be a string.")
    if status_code is not None and not isinstance(status_code, int):
        raise ValueError(f"Route status_code for {path} in {config_path} must be an integer.")
    if tags is not None and (
        not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags)
    ):
        raise ValueError(f"Route tags for {path} in {config_path} must be a list of strings.")

    return RouteDefinition(
        path=path,
        methods=methods,
        module=module,
        function=function,
        summary=summary,
        description=description,
        tags=tags,
        status_code=status_code,
    )


def _parse_methods(item: dict[str, Any], config_path: Path) -> tuple[str, ...]:
    raw_methods = item.get("methods")
    if raw_methods is None:
        raw_method = item.get("method")
        raw_methods = [raw_method] if raw_method is not None else []

    if not isinstance(raw_methods, list) or not raw_methods:
        raise ValueError(f"Route entries in {config_path} must include 'method' or 'methods'.")

    methods: list[str] = []
    for method in raw_methods:
        if not isinstance(method, str):
            raise ValueError(f"HTTP methods in {config_path} must be strings.")
        normalized = method.upper()
        if normalized not in SUPPORTED_METHODS:
            raise ValueError(
                f"Unsupported HTTP method {method!r} in {config_path}. "
                f"Supported methods: {sorted(SUPPORTED_METHODS)}."
            )
        if normalized not in methods:
            methods.append(normalized)

    return tuple(methods)


def _parse_handler_reference(item: dict[str, Any], config_path: Path) -> tuple[str, str]:
    handler = item.get("handler")
    if isinstance(handler, str):
        if ":" in handler:
            module, function = handler.split(":", maxsplit=1)
        elif "." in handler:
            module, function = handler.rsplit(".", maxsplit=1)
        else:
            raise ValueError(
                f"Handler {handler!r} in {config_path} must use "
                "'package.module:function' or 'package.module.function' format."
            )
        return module, function

    module = item.get("module")
    function = item.get("function")
    if not isinstance(module, str) or not isinstance(function, str):
        raise ValueError(
            f"Route entries in {config_path} must define either 'handler' or both "
            "'module' and 'function'."
        )
    return module, function


def _validate_route_collisions(app, route_definitions: list[RouteDefinition]) -> None:
    existing_routes = {
        (route.path, method)
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in (route.methods or set())
    }

    seen_routes = set()
    for route_definition in route_definitions:
        for method in route_definition.methods:
            route_key = (route_definition.path, method)
            if route_key in existing_routes:
                raise ValueError(
                    f"Configured route {method} {route_definition.path} conflicts with an existing route."
                )
            if route_key in seen_routes:
                raise ValueError(
                    f"Configured route {method} {route_definition.path} is defined more than once."
                )
            seen_routes.add(route_key)


def _build_dynamic_endpoint(route_definition: RouteDefinition):
    handler = _resolve_handler(route_definition)

    async def endpoint(request: Request):
        body = await _read_request_body(request)
        handler_kwargs = _build_handler_kwargs(route_definition, request, body)
        return await _call_handler(handler, handler_kwargs)

    endpoint.__name__ = f"dynamic_{route_definition.function}_{abs(hash((route_definition.path, route_definition.methods)))}"
    endpoint.__doc__ = route_definition.description
    return endpoint


def _resolve_handler(route_definition: RouteDefinition):
    try:
        module = import_module(route_definition.module)
    except ImportError as exc:
        raise RuntimeError(f"Failed to import module {route_definition.module!r}.") from exc

    try:
        handler = getattr(module, route_definition.function)
    except AttributeError as exc:
        raise RuntimeError(
            f"Module {route_definition.module!r} does not define {route_definition.function!r}."
        ) from exc

    if not callable(handler):
        raise RuntimeError(f"Configured handler {route_definition.handler_name!r} is not callable.")

    return handler


async def _read_request_body(request: Request) -> Any:
    if request.method.upper() != "POST":
        return None

    if "application/json" in request.headers.get("content-type", "").lower():
        try:
            return await request.json()
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="Request body must be valid JSON.") from exc

    raw_body = await request.body()
    if not raw_body:
        return None

    return raw_body.decode("utf-8", errors="replace")


def _build_handler_kwargs(
    route_definition: RouteDefinition,
    request: Request,
    body: Any,
) -> dict[str, Any]:
    return {
        "request": request,
        "body": body,
        "query_params": dict(request.query_params),
        "path_params": dict(request.path_params),
        "headers": dict(request.headers),
        "app": request.app,
        "state": request.app.state,
        "route": route_definition,
    }


async def _call_handler(handler, available_kwargs: dict[str, Any]):
    signature = inspect.signature(handler)
    accepts_var_kwargs = any(
        parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in signature.parameters.values()
    )

    if accepts_var_kwargs:
        handler_kwargs = available_kwargs
    else:
        handler_kwargs = {
            name: value
            for name, value in available_kwargs.items()
            if name in signature.parameters
        }

    if inspect.iscoroutinefunction(handler):
        return await handler(**handler_kwargs)

    return await run_in_threadpool(handler, **handler_kwargs)
