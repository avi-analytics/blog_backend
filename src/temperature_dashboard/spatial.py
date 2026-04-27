"""Helpers for loading and normalizing spatial inputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import geopandas as gpd


BoundaryInput = str | Path | Mapping[str, Any] | gpd.GeoDataFrame


def load_boundary(boundary: BoundaryInput) -> gpd.GeoDataFrame:
    """Load a city boundary from a path, GeoJSON mapping, or GeoDataFrame."""
    if isinstance(boundary, gpd.GeoDataFrame):
        gdf = boundary.copy()
    elif isinstance(boundary, (str, Path)):
        gdf = gpd.read_file(boundary)
    elif isinstance(boundary, Mapping):
        gdf = gpd.GeoDataFrame.from_features(_coerce_features(boundary), crs="EPSG:4326")
    else:
        raise TypeError("boundary must be a file path, GeoJSON mapping, or GeoDataFrame.")

    if gdf.empty:
        raise ValueError("Boundary input is empty.")

    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    else:
        gdf = gdf.to_crs("EPSG:4326")

    return gdf.dissolve().reset_index(drop=True)


def to_geojson_mapping(boundary: BoundaryInput) -> dict[str, Any]:
    """Return a GeoJSON feature collection for the supplied boundary."""
    gdf = load_boundary(boundary)
    return json.loads(gdf.to_json())


def _coerce_features(boundary: Mapping[str, Any]) -> list[dict[str, Any]]:
    boundary_type = boundary.get("type")
    if boundary_type == "FeatureCollection":
        return list(boundary["features"])
    if boundary_type == "Feature":
        return [dict(boundary)]
    if "coordinates" in boundary:
        return [{"type": "Feature", "geometry": dict(boundary), "properties": {}}]
    raise ValueError("Unsupported GeoJSON payload for boundary.")
