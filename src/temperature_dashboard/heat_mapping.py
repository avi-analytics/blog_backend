"""Google Earth Engine helpers for city-detail heat layers."""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

import ee
import geopandas as gpd
from shapely.geometry import box

from .config import DEFAULT_GEE_CREDENTIALS_PATH
from .models import CityLayerConfig
from .spatial import BoundaryInput, load_boundary

THERMAL_SCALE = 0.00341802
THERMAL_OFFSET_K = 149.0
LANDSAT_COLLECTIONS = (
    "LANDSAT/LC08/C02/T1_L2",
    "LANDSAT/LC09/C02/T1_L2",
)


def initialize_earth_engine(
    credentials_path: str | Path | None = None,
    project: str | None = None,
    service_account: str | None = None,
) -> None:
    """Initialize Earth Engine using a service account file when available."""
    credentials_path = Path(
        credentials_path
        or os.getenv("GEE_CREDENTIALS_PATH")
        or DEFAULT_GEE_CREDENTIALS_PATH
    )
    project = project or os.getenv("GEE_PROJECT_ID")
    service_account = service_account or os.getenv("GEE_SERVICE_ACCOUNT")

    if credentials_path.exists():
        json_payload = None
        if service_account is None or project is None:
            with credentials_path.open("r", encoding="utf-8") as handle:
                json_payload = json.load(handle)
        if service_account is None:
            service_account = json_payload.get("client_email") if json_payload else None
        if project is None:
            project = json_payload.get("project_id") if json_payload else None
        if service_account:
            credentials = ee.ServiceAccountCredentials(service_account, str(credentials_path))
            ee.Initialize(credentials=credentials, project=project)
            return

    ee.Initialize(project=project)


def build_recent_city_detail(
    boundary: BoundaryInput,
    config: CityLayerConfig,
    end_date: date | None = None,
) -> tuple[gpd.GeoDataFrame, dict]:
    """Build a recent city-level LST grid from a composite of recent Landsat scenes."""
    end_date = end_date or date.today()
    start_date = end_date - timedelta(days=config.rolling_window_days)
    geometry = _boundary_to_ee_geometry(boundary)
    collection = _landsat_lst_collection(
        geometry=geometry,
        start_date=start_date.isoformat(),
        end_date=(end_date + timedelta(days=1)).isoformat(),
        max_cloud_cover=config.max_cloud_cover,
    )
    if collection.size().getInfo() == 0:
        raise ValueError("No recent Landsat scenes matched the configured city detail window.")

    # Use median composite to fill gaps (like clouds) across the time window
    composite = collection.median()
    
    grid = build_analysis_grid(boundary, cell_size_meters=config.cell_size_meters)
    sampled = sample_lst_to_grid(composite, grid, scale_meters=config.scale_meters)
    sampled = sampled.dropna(subset=["lst_c"]).reset_index(drop=True)
    
    metadata = {
        "source": "Google Earth Engine Landsat 8/9 LST (Median Composite)",
        "period": f"{start_date.isoformat()} to {end_date.isoformat()}",
        "rolling_window_days": config.rolling_window_days,
        "cell_size_meters": config.cell_size_meters,
        "max_cloud_cover": config.max_cloud_cover,
        "scene_count": collection.size().getInfo()
    }
    # Add a pseudo scene_date for backward compatibility in UI if needed
    metadata["scene_date"] = f"Composite ({metadata['scene_count']} scenes)"
    
    return sampled, metadata


def build_analysis_grid(boundary: BoundaryInput, cell_size_meters: int = 500) -> gpd.GeoDataFrame:
    """Create a regular analysis grid clipped to the city boundary."""
    boundary_gdf = load_boundary(boundary)
    projected = boundary_gdf.to_crs(boundary_gdf.estimate_utm_crs())
    minx, miny, maxx, maxy = projected.total_bounds

    cells = []
    x = minx
    while x < maxx:
        y = miny
        while y < maxy:
            cells.append(box(x, y, min(x + cell_size_meters, maxx), min(y + cell_size_meters, maxy)))
            y += cell_size_meters
        x += cell_size_meters

    grid = gpd.GeoDataFrame({"geometry": cells}, crs=projected.crs)
    clipped = gpd.overlay(grid, projected, how="intersection")
    clipped["cell_id"] = range(1, len(clipped) + 1)
    return clipped.to_crs("EPSG:4326")


def sample_lst_to_grid(
    lst_image: ee.Image,
    grid: gpd.GeoDataFrame,
    scale_meters: int = 30,
    reducer_name: str = "mean",
) -> gpd.GeoDataFrame:
    """Attach per-cell LST statistics to a GeoDataFrame grid using Earth Engine."""
    reducer_map = {
        "mean": ee.Reducer.mean(),
        "max": ee.Reducer.max(),
        "min": ee.Reducer.min(),
        "median": ee.Reducer.median(),
    }
    if reducer_name not in reducer_map:
        raise ValueError(f"Unsupported reducer_name: {reducer_name}")

    grid_wgs84 = grid.to_crs("EPSG:4326")
    feature_collection = ee.FeatureCollection(json.loads(grid_wgs84.to_json())["features"])
    sampled = lst_image.reduceRegions(
        collection=feature_collection,
        reducer=reducer_map[reducer_name],
        scale=scale_meters,
    )
    sampled_payload = sampled.getInfo()
    sampled_gdf = gpd.GeoDataFrame.from_features(sampled_payload["features"], crs="EPSG:4326")
    sampled_gdf = sampled_gdf.rename(columns={reducer_name: "lst_c"})
    return sampled_gdf


def export_grid_geojson(grid: gpd.GeoDataFrame, output_path: str | Path) -> Path:
    """Persist an LST grid to a GeoJSON file for dashboard consumption."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    grid.to_file(output_path, driver="GeoJSON")
    return output_path


def _boundary_to_ee_geometry(boundary: BoundaryInput) -> ee.Geometry:
    geojson = json.loads(load_boundary(boundary).to_json())
    feature = geojson["features"][0]
    return ee.Geometry(feature["geometry"])


def _landsat_lst_collection(
    geometry: ee.Geometry,
    start_date: str,
    end_date: str,
    max_cloud_cover: float,
) -> ee.ImageCollection:
    collection = ee.ImageCollection(LANDSAT_COLLECTIONS[0])
    for collection_id in LANDSAT_COLLECTIONS[1:]:
        collection = collection.merge(ee.ImageCollection(collection_id))

    return (
        collection
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lte("CLOUD_COVER", max_cloud_cover))
        .sort("system:time_start", False) # Prioritize newest
        .map(_mask_clouds_and_scale_lst)
    )


def _mask_clouds_and_scale_lst(image: ee.Image) -> ee.Image:
    qa_pixel = image.select("QA_PIXEL")
    cloud_shadow_mask = qa_pixel.bitwiseAnd(1 << 4).eq(0)
    cloud_mask = qa_pixel.bitwiseAnd(1 << 3).eq(0)
    cirrus_mask = qa_pixel.bitwiseAnd(1 << 2).eq(0)
    valid_mask = cloud_shadow_mask.And(cloud_mask).And(cirrus_mask)

    lst_c = (
        image.select("ST_B10")
        .multiply(THERMAL_SCALE)
        .add(THERMAL_OFFSET_K)
        .subtract(273.15)
        .rename("lst_c")
    )
    return lst_c.updateMask(valid_mask).copyProperties(image, ["system:time_start"])
