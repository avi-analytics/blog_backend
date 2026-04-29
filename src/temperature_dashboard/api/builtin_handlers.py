"""Built-in API handlers that remain part of the default backend surface."""

from __future__ import annotations

import json
import traceback

import geopandas as gpd
from fastapi import HTTPException, Request
from shapely.geometry import Point

from temperature_dashboard.heat_mapping import build_recent_city_detail
from temperature_dashboard.models import CityLayerConfig


def _build_live_city_heat(boundary_gdf):
    """Retry the live city-detail query with progressively looser scene filters."""
    retry_configs = (
        CityLayerConfig(
            rolling_window_days=7,
            cell_size_meters=500,
            max_cloud_cover=30.0,
        ),
        CityLayerConfig(
            rolling_window_days=14,
            cell_size_meters=500,
            max_cloud_cover=40.0,
        ),
        CityLayerConfig(
            rolling_window_days=30,
            cell_size_meters=500,
            max_cloud_cover=50.0,
        ),
        CityLayerConfig(
            rolling_window_days=60,
            cell_size_meters=500,
            max_cloud_cover=70.0,
        ),
    )

    last_error = None
    for config in retry_configs:
        try:
            return build_recent_city_detail(boundary_gdf, config)
        except Exception as exc:
            last_error = exc

    raise last_error if last_error is not None else RuntimeError("Live city heat build failed.")


async def ping(request: Request):
    return {
        "status": "ok",
        "earth_engine_ready": request.app.state.ee_ready,
        "earth_engine_error": request.app.state.ee_error,
    }


async def get_city_heat(request: Request, lat: float, lon: float, name: str = "Custom Area"):
    print(f"Request: lat={lat}, lon={lon}, name={name}")
    if not request.app.state.ee_ready:
        raise HTTPException(
            status_code=503,
            detail=request.app.state.ee_error or "Earth Engine is not initialized on the backend.",
        )

    try:
        point = Point(lon, lat)
        point_gdf = gpd.GeoDataFrame({"geometry": [point]}, crs="EPSG:4326")
        projected = point_gdf.to_crs(point_gdf.estimate_utm_crs())
        area_gdf = projected.buffer(5000)
        boundary_gdf = gpd.GeoDataFrame({"geometry": area_gdf}, crs=projected.crs).to_crs("EPSG:4326")
        grid_gdf, metadata = _build_live_city_heat(boundary_gdf)
        geojson = json.loads(grid_gdf.to_json())

        print(f"Success: Found scene from {metadata['scene_date']}")
        return {"metadata": metadata, "geojson": geojson}
    except Exception as exc:
        print("Computation failed!")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(exc)) from exc
