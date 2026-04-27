"""Typed models for the static India heat-map build pipeline."""

from dataclasses import dataclass

@dataclass(slots=True)
class CitySpec:
    name: str
    state: str
    slug: str
    zoom: int = 10

    def __post_init__(self) -> None:
        if not self.slug:
            raise ValueError("slug must not be empty.")


@dataclass(slots=True)
class IndiaLayerConfig:
    cell_size_degrees: float = 2.5
    forecast_variable: str = "temperature_2m_max"
    forecast_days: int = 1
    timezone: str = "Asia/Kolkata"

    def __post_init__(self) -> None:
        if self.cell_size_degrees <= 0:
            raise ValueError("cell_size_degrees must be positive.")
        if self.forecast_days <= 0:
            raise ValueError("forecast_days must be positive.")


@dataclass(slots=True)
class CityLayerConfig:
    rolling_window_days: int = 21
    cell_size_meters: int = 300
    scale_meters: int = 30
    max_cloud_cover: float = 25.0

    def __post_init__(self) -> None:
        if self.rolling_window_days <= 0:
            raise ValueError("rolling_window_days must be positive.")
        if self.cell_size_meters <= 0:
            raise ValueError("cell_size_meters must be positive.")
        if self.scale_meters <= 0:
            raise ValueError("scale_meters must be positive.")
