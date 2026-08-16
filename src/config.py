"""
config.py
---------
Loads and validates the flight-wall configuration from config.yaml.

Keeping config out of code (and out of git, via .gitignore) means the
FlightAware API key never ends up committed to the repo. config.yaml.example
is checked in as a template; config.yaml is the real, gitignored file that
lives only on the Pi.
"""

import os
import yaml
from dataclasses import dataclass


@dataclass
class Config:
    api_key: str
    airport_code: str
    poll_interval_seconds: int
    max_flights_tracked: int
    matrix_rows: int
    matrix_cols: int
    matrix_chain_length: int
    matrix_parallel: int
    matrix_hardware_mapping: str
    matrix_brightness: int
    display_mode: str
    log_level: str


def load_config(path: str = "config.yaml") -> Config:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"'{path}' not found. Copy config.yaml.example to config.yaml "
            f"and fill in your FlightAware AeroAPI key."
        )

    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    api_key = raw.get("flightaware", {}).get("api_key")
    if not api_key or api_key == "YOUR_AEROAPI_KEY_HERE":
        raise ValueError(
            "No FlightAware AeroAPI key set in config.yaml. "
            "Get a free key at https://www.flightaware.com/aeroapi/"
        )

    fa = raw.get("flightaware", {})
    matrix = raw.get("matrix", {})
    app = raw.get("app", {})

    return Config(
        api_key=api_key,
        airport_code=fa.get("airport_code", "KTPA"),
        poll_interval_seconds=fa.get("poll_interval_seconds", 60),
        max_flights_tracked=fa.get("max_flights_tracked", 8),
        matrix_rows=matrix.get("rows", 32),
        matrix_cols=matrix.get("cols", 64),
        matrix_chain_length=matrix.get("chain_length", 1),
        matrix_parallel=matrix.get("parallel", 1),
        matrix_hardware_mapping=matrix.get("hardware_mapping", "adafruit-hat"),
        matrix_brightness=matrix.get("brightness", 60),
        display_mode=app.get("display_mode", "cycle"),
        log_level=app.get("log_level", "INFO"),
    )
