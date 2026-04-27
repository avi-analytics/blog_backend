import json
import os
import sys
import traceback
from pathlib import Path

# Add 'src' to sys.path so the 'temperature_dashboard' package can be found
repo_root = Path(__file__).resolve().parent.parent
src_path = str(repo_root / "src")
if src_path not in sys.path:
    sys.path.append(src_path)

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import geopandas as gpd
from shapely.geometry import Point
import uvicorn
from temperature_dashboard.heat_mapping import initialize_earth_engine, build_recent_city_detail
from temperature_dashboard.models import CityLayerConfig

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

@app.on_event("startup")
async def startup_event():
    try:
        initialize_earth_engine()
        app.state.ee_ready = True
        app.state.ee_error = None
        print("Earth Engine initialized successfully.")
    except Exception as e:
        app.state.ee_ready = False
        app.state.ee_error = str(e)
        print(f"Failed to initialize Earth Engine: {e}")

@app.get("/api/ping")
async def ping():
    return {
        "status": "ok",
        "earth_engine_ready": app.state.ee_ready,
        "earth_engine_error": app.state.ee_error,
    }

@app.get("/api/city-heat")
async def get_city_heat(lat: float, lon: float, name: str = "Custom Area"):
    print(f"Request: lat={lat}, lon={lon}, name={name}")
    if not app.state.ee_ready:
        raise HTTPException(
            status_code=503,
            detail=app.state.ee_error or "Earth Engine is not initialized on the backend.",
        )
    try:
        # Create a 10 km buffer around the selected point.
        point = Point(lon, lat)
        point_gdf = gpd.GeoDataFrame({"geometry": [point]}, crs="EPSG:4326")
        projected = point_gdf.to_crs(point_gdf.estimate_utm_crs())
        area_gdf = projected.buffer(5000)
        boundary_gdf = gpd.GeoDataFrame({"geometry": area_gdf}, crs=projected.crs).to_crs("EPSG:4326")

        config = CityLayerConfig(
            rolling_window_days=45,
            cell_size_meters=500,
            max_cloud_cover=30.0,
        )

        grid_gdf, metadata = build_recent_city_detail(boundary_gdf, config)
        geojson = json.loads(grid_gdf.to_json())

        print(f"Success: Found scene from {metadata['scene_date']}")
        return {"metadata": metadata, "geojson": geojson}
    except Exception as e:
        print("Computation failed!")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    print(f"Heat API starting at http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
