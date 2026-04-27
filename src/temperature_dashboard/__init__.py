"""Utilities for building the static India-first heat map site."""

from __future__ import annotations

from importlib import import_module

__all__ = [
    "CityLayerConfig",
    "CitySpec",
    "DEFAULT_CITIES",
    "IndiaLayerConfig",
    "build_analysis_grid",
    "build_city_index",
    "build_india_current_layer",
    "build_recent_city_detail",
    "build_site_data",
    "export_grid_geojson",
    "fetch_city_boundary",
    "fetch_country_boundary",
    "initialize_earth_engine",
    "load_boundary",
    "sample_lst_to_grid",
]

_EXPORTS = {
    "CityLayerConfig": ("models", "CityLayerConfig"),
    "CitySpec": ("models", "CitySpec"),
    "DEFAULT_CITIES": ("city_index", "DEFAULT_CITIES"),
    "IndiaLayerConfig": ("models", "IndiaLayerConfig"),
    "build_analysis_grid": ("heat_mapping", "build_analysis_grid"),
    "build_city_index": ("city_index", "build_city_index"),
    "build_india_current_layer": ("current_heat", "build_india_current_layer"),
    "build_recent_city_detail": ("heat_mapping", "build_recent_city_detail"),
    "build_site_data": ("site_builder", "build_site_data"),
    "export_grid_geojson": ("heat_mapping", "export_grid_geojson"),
    "fetch_city_boundary": ("city_index", "fetch_city_boundary"),
    "fetch_country_boundary": ("current_heat", "fetch_country_boundary"),
    "initialize_earth_engine": ("heat_mapping", "initialize_earth_engine"),
    "load_boundary": ("spatial", "load_boundary"),
    "sample_lst_to_grid": ("heat_mapping", "sample_lst_to_grid"),
}


def __getattr__(name: str):
    try:
        module_name, attr_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc

    value = getattr(import_module(f".{module_name}", __name__), attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
