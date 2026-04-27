"""City index definitions and boundary fetch helpers."""

from __future__ import annotations

from typing import Iterable

import geopandas as gpd
import requests
from shapely.geometry import box

from .config import DEFAULT_COUNTRY, NOMINATIM_URL
from .models import CitySpec

DEFAULT_CITIES: tuple[CitySpec, ...] = (
    CitySpec("Delhi", "Delhi", "delhi", zoom=10),
    CitySpec("Mumbai", "Maharashtra", "mumbai", zoom=10),
    CitySpec("Bengaluru", "Karnataka", "bengaluru", zoom=11),
    CitySpec("Chennai", "Tamil Nadu", "chennai", zoom=11),
    CitySpec("Hyderabad", "Telangana", "hyderabad", zoom=11),
    CitySpec("Kolkata", "West Bengal", "kolkata", zoom=11),
    CitySpec("Ahmedabad", "Gujarat", "ahmedabad", zoom=11),
    CitySpec("Pune", "Maharashtra", "pune", zoom=11),
    CitySpec("Jaipur", "Rajasthan", "jaipur", zoom=11),
    CitySpec("Surat", "Gujarat", "surat", zoom=11),
)


def build_city_index(
    cities: Iterable[CitySpec] = DEFAULT_CITIES,
    country: str = DEFAULT_COUNTRY,
    session: requests.Session | None = None,
) -> gpd.GeoDataFrame:
    """Fetch polygon boundaries for the configured city list."""
    session = session or requests.Session()
    rows: list[dict] = []
    for city in cities:
        boundary = fetch_city_boundary(city, country=country, session=session)
        centroid = boundary.geometry.iloc[0].centroid
        rows.append(
            {
                "name": city.name,
                "state": city.state,
                "slug": city.slug,
                "zoom": city.zoom,
                "center_lat": centroid.y,
                "center_lon": centroid.x,
                "geometry": boundary.geometry.iloc[0],
            }
        )
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")


def fetch_city_boundary(
    city: CitySpec,
    country: str = DEFAULT_COUNTRY,
    session: requests.Session | None = None,
) -> gpd.GeoDataFrame:
    """Fetch an administrative city boundary from Nominatim."""
    session = session or requests.Session()
    response = session.get(
        NOMINATIM_URL,
        params={
            "q": f"{city.name}, {city.state}, {country}",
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
        raise ValueError(f"No boundary found for {city.name}, {city.state}.")

    selected = next(
        (
            item
            for item in results
            if item.get("geojson", {}).get("type") in {"Polygon", "MultiPolygon"}
        ),
        None,
    )
    if selected is None:
        bbox_item = next((item for item in results if item.get("boundingbox")), None)
        if bbox_item is None:
            raise ValueError(f"No polygon boundary found for {city.name}, {city.state}.")
        south, north, west, east = (float(value) for value in bbox_item["boundingbox"])
        return gpd.GeoDataFrame(
            [{"geometry": box(west, south, east, north)}],
            geometry="geometry",
            crs="EPSG:4326",
        )

    return gpd.GeoDataFrame.from_features(
        [{"type": "Feature", "geometry": selected["geojson"], "properties": {}}],
        crs="EPSG:4326",
    ).dissolve().reset_index(drop=True)
