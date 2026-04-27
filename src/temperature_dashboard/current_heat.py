"""National near-current heat layer builder."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import box

from .config import DEFAULT_COUNTRY, NOMINATIM_URL, OPEN_METEO_FORECAST_URL
from .models import IndiaLayerConfig


def fetch_country_boundary(
    country: str = DEFAULT_COUNTRY,
    session: requests.Session | None = None,
) -> gpd.GeoDataFrame:
    """Fetch the country polygon used for the India-wide starting map."""
    session = session or requests.Session()
    response = session.get(
        NOMINATIM_URL,
        params={
            "q": country,
            "format": "jsonv2",
            "polygon_geojson": 1,
            "limit": 5,
        },
        headers={"User-Agent": "temperature-dashboard/0.2"},
        timeout=180,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        raise ValueError(f"No boundary found for {country}.")

    selected = next(
        (
            item
            for item in results
            if item.get("geojson", {}).get("type") in {"Polygon", "MultiPolygon"}
        ),
        None,
    )
    if selected is None:
        raise ValueError(f"No polygon boundary found for {country}.")

    return gpd.GeoDataFrame.from_features(
        [{"type": "Feature", "geometry": selected["geojson"], "properties": {}}],
        crs="EPSG:4326",
    ).dissolve().reset_index(drop=True)


def build_india_current_layer(
    boundary: gpd.GeoDataFrame,
    config: IndiaLayerConfig,
    session: requests.Session | None = None,
) -> tuple[gpd.GeoDataFrame, dict]:
    """Build a coarse national heat surface from daily forecast maxima."""
    session = session or requests.Session()
    grid = build_latlon_grid(boundary, config.cell_size_degrees)

    temperatures: list[float] = []
    observation_dates: list[str] = []
    for geometry in grid.geometry:
        centroid = geometry.centroid
        temperature_c, observation_date = fetch_daily_max_temperature(
            lat=centroid.y,
            lon=centroid.x,
            forecast_variable=config.forecast_variable,
            forecast_days=config.forecast_days,
            timezone=config.timezone,
            session=session,
        )
        temperatures.append(temperature_c)
        observation_dates.append(observation_date)

    grid["temperature_c"] = temperatures
    latest_observation = max(observation_dates)
    metadata = {
        "source": "Open-Meteo daily forecast",
        "variable": config.forecast_variable,
        "observation_date": latest_observation,
        "cell_size_degrees": config.cell_size_degrees,
    }
    return grid, metadata


def build_latlon_grid(boundary: gpd.GeoDataFrame, cell_size_degrees: float) -> gpd.GeoDataFrame:
    """Build a coarse WGS84 grid clipped to the India boundary."""
    boundary = boundary.to_crs("EPSG:4326")
    minx, miny, maxx, maxy = boundary.total_bounds
    cells = []
    x = minx
    while x < maxx:
        y = miny
        while y < maxy:
            cells.append(box(x, y, min(x + cell_size_degrees, maxx), min(y + cell_size_degrees, maxy)))
            y += cell_size_degrees
        x += cell_size_degrees

    grid = gpd.GeoDataFrame({"geometry": cells}, geometry="geometry", crs="EPSG:4326")
    clipped = gpd.overlay(grid, boundary, how="intersection")
    clipped["cell_id"] = range(1, len(clipped) + 1)
    return clipped[["cell_id", "geometry"]]


def fetch_daily_max_temperature(
    lat: float,
    lon: float,
    forecast_variable: str,
    forecast_days: int,
    timezone: str,
    session: requests.Session | None = None,
) -> tuple[float, str]:
    """Fetch a single forecast daily maximum from Open-Meteo."""
    session = session or requests.Session()
    response = session.get(
        OPEN_METEO_FORECAST_URL,
        params={
            "latitude": round(lat, 5),
            "longitude": round(lon, 5),
            "daily": forecast_variable,
            "forecast_days": forecast_days,
            "timezone": timezone,
        },
        timeout=120,
    )
    response.raise_for_status()
    payload = response.json()
    values = payload["daily"][forecast_variable]
    dates = payload["daily"]["time"]
    if not values:
        raise ValueError(f"No forecast values returned for {lat}, {lon}.")
    return float(values[0]), dates[0]
