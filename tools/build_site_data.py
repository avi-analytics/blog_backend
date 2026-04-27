"""Build static data files for the India-first Quarto heat map."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

src_path = str(Path(__file__).resolve().parent.parent / "src")
if src_path not in sys.path:
    sys.path.append(src_path)

from temperature_dashboard.models import CityLayerConfig, IndiaLayerConfig
from temperature_dashboard.site_builder import build_site_data


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default="frontend/heat-stress-watch",
        help="Root directory for frontend bundle output.",
    )
    parser.add_argument("--country", default="India", help="Country used for the national starting layer.")
    parser.add_argument("--india-cell-size-degrees", type=float, default=2.5, help="Grid size for the national current layer.")
    parser.add_argument("--city-cell-size-meters", type=int, default=300, help="Grid size for city detail layers.")
    parser.add_argument("--city-window-days", type=int, default=21, help="Rolling Landsat lookback window.")
    parser.add_argument("--city-max-cloud-cover", type=float, default=25.0, help="Maximum scene cloud cover.")
    parser.add_argument("--skip-national-layer", action="store_true", help="Skip rebuilding the national current layer.")
    parser.add_argument("--skip-city-layers", action="store_true", help="Skip rebuilding GEE city detail layers.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = repo_root / output_dir

    outputs = build_site_data(
        output_dir=output_dir,
        country=args.country,
        india_config=IndiaLayerConfig(cell_size_degrees=args.india_cell_size_degrees),
        city_config=CityLayerConfig(
            rolling_window_days=args.city_window_days,
            cell_size_meters=args.city_cell_size_meters,
            max_cloud_cover=args.city_max_cloud_cover,
        ),
        include_national_layer=not args.skip_national_layer,
        include_city_layers=not args.skip_city_layers,
    )
    for key, value in outputs.items():
        print(f"{key}: {value.relative_to(repo_root)}")


if __name__ == "__main__":
    main()
