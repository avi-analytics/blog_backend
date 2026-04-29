"""Application factory for the temperature dashboard backend."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from temperature_dashboard.api.builtin_handlers import get_city_heat, ping
from temperature_dashboard.api.dynamic_routes import load_route_definitions, register_dynamic_routes
from temperature_dashboard.heat_mapping import initialize_earth_engine

ROUTE_CONFIG_ENV_VAR = "TEMPERATURE_DASHBOARD_ROUTE_CONFIG"


def create_app(route_config_path: Path | None = None) -> FastAPI:
    app = FastAPI()
    app.state.ee_ready = False
    app.state.ee_error = None

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_api_route("/api/ping", ping, methods=["GET"])
    app.add_api_route("/api/city-heat", get_city_heat, methods=["GET"])

    config_path = route_config_path or _default_route_config_path()
    register_dynamic_routes(app, load_route_definitions(config_path))
    app.state.route_config_path = str(config_path)

    @app.on_event("startup")
    async def startup_event():
        try:
            initialize_earth_engine()
            app.state.ee_ready = True
            app.state.ee_error = None
            print("Earth Engine initialized successfully.")
        except Exception as exc:
            app.state.ee_ready = False
            app.state.ee_error = str(exc)
            print(f"Failed to initialize Earth Engine: {exc}")

    return app


def _default_route_config_path() -> Path:
    configured_path = os.getenv(ROUTE_CONFIG_ENV_VAR)
    if configured_path:
        return Path(configured_path)

    return Path(__file__).resolve().parents[3] / "backend" / "routes.json"
