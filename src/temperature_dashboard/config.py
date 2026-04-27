"""Shared constants for static heat-map data builds."""

from pathlib import Path

DEFAULT_GEE_CREDENTIALS_PATH = Path("credentials/gee_service_account.json")
DEFAULT_OUTPUT_DATA_DIR = Path("data")
DEFAULT_COUNTRY = "India"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

HEATMAP_PALETTE = [
    "#16334a",
    "#235b75",
    "#3d8a86",
    "#8dbd63",
    "#e5c75c",
    "#f3a343",
    "#dd652c",
    "#9c1f1f",
]

INDIA_INITIAL_VIEW = {"lat": 22.8, "lon": 79.4, "zoom": 5}
