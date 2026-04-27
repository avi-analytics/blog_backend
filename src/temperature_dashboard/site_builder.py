"""Static data build helpers for the Quarto heat map site."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import requests

from .city_index import DEFAULT_CITIES, build_city_index
from .config import DEFAULT_COUNTRY, DEFAULT_OUTPUT_DATA_DIR, HEATMAP_PALETTE, INDIA_INITIAL_VIEW
from .current_heat import build_india_current_layer, fetch_country_boundary
from .models import CityLayerConfig, IndiaLayerConfig


def build_site_data(
    output_dir: str | Path = ".",
    country: str = DEFAULT_COUNTRY,
    india_config: IndiaLayerConfig | None = None,
    city_config: CityLayerConfig | None = None,
    include_national_layer: bool = True,
    include_city_layers: bool = True,
) -> dict[str, Path]:
    """Build the static data files used by the client-side Quarto map."""
    output_dir = Path(output_dir)
    data_dir = output_dir / DEFAULT_OUTPUT_DATA_DIR
    cities_dir = data_dir / "cities"
    data_dir.mkdir(parents=True, exist_ok=True)
    cities_dir.mkdir(parents=True, exist_ok=True)

    india_config = india_config or IndiaLayerConfig()
    city_config = city_config or CityLayerConfig()
    session = requests.Session()

    city_index = build_city_index(DEFAULT_CITIES, country=country, session=session)
    city_index_path = cities_dir / "index.geojson"
    city_index.to_file(city_index_path, driver="GeoJSON")

    outputs = {"city_index": city_index_path}

    if include_national_layer:
        country_boundary = fetch_country_boundary(country=country, session=session)
        india_layer, india_metadata = build_india_current_layer(country_boundary, india_config, session=session)
        india_layer_path = data_dir / "india-current.geojson"
        india_metadata_path = data_dir / "india-current.json"
        india_layer.to_file(india_layer_path, driver="GeoJSON")
        _write_json(
            {
                **india_metadata,
                "palette": HEATMAP_PALETTE,
                "bounds": list(country_boundary.total_bounds),
                "layer_path": str(india_layer_path.relative_to(output_dir)),
            },
            india_metadata_path,
        )
        outputs["india_layer"] = india_layer_path
        outputs["india_metadata"] = india_metadata_path

    if include_city_layers:
        from .heat_mapping import export_grid_geojson, initialize_earth_engine

        initialize_earth_engine()
        for _, row in city_index.iterrows():
            city_boundary = gpd.GeoDataFrame([row], geometry="geometry", crs="EPSG:4326")[["geometry"]]
            layer_path = cities_dir / f"{row['slug']}.geojson"
            metadata_path = cities_dir / f"{row['slug']}.json"
            try:
                city_layer, city_metadata = _build_city_layer_with_fallback(city_boundary, city_config)
                export_grid_geojson(city_layer, layer_path)
                _write_json(
                    {
                        **city_metadata,
                        "name": row["name"],
                        "state": row["state"],
                        "slug": row["slug"],
                        "bounds": list(city_boundary.total_bounds),
                        "layer_path": str(layer_path.relative_to(output_dir)),
                    },
                    metadata_path,
                )
            except Exception as exc:
                if layer_path.exists() and metadata_path.exists():
                    continue
                _write_json(
                    {
                        "name": row["name"],
                        "state": row["state"],
                        "slug": row["slug"],
                        "status": "missing",
                        "error": str(exc),
                    },
                    metadata_path,
                )
            outputs[f"city_{row['slug']}"] = metadata_path

    manifest_path = data_dir / "site.json"
    _write_json(
        {
            "country": country,
            "initial_view": INDIA_INITIAL_VIEW,
            "palette": HEATMAP_PALETTE,
            "city_index": str(city_index_path.relative_to(output_dir)),
            "national_metadata": str((data_dir / "india-current.json").relative_to(output_dir)),
            "national_layer": str((data_dir / "india-current.geojson").relative_to(output_dir)),
        },
        manifest_path,
    )
    outputs["manifest"] = manifest_path
    return outputs


def _write_json(payload: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _build_city_layer_with_fallback(
    city_boundary: gpd.GeoDataFrame,
    city_config: CityLayerConfig,
):
    from .heat_mapping import build_recent_city_detail

    windows = (
        city_config.rolling_window_days,
        min(city_config.rolling_window_days, 10),
        min(city_config.rolling_window_days, 5),
    )
    last_error: Exception | None = None
    for window in dict.fromkeys(windows):
        try:
            retry_config = CityLayerConfig(
                rolling_window_days=window,
                cell_size_meters=city_config.cell_size_meters,
                scale_meters=city_config.scale_meters,
                max_cloud_cover=city_config.max_cloud_cover,
            )
            return build_recent_city_detail(city_boundary, retry_config)
        except Exception as exc:
            last_error = exc
    raise last_error if last_error is not None else RuntimeError("City layer build failed.")
