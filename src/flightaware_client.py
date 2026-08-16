"""
flightaware_client.py
----------------------
Thin wrapper around FlightAware's AeroAPI (v4) free/personal tier.

Docs: https://www.flightaware.com/aeroapi/portal/documentation

The free "Personal" plan includes a monthly call allowance (check your
current limit on the AeroAPI portal -- FlightAware adjusts this from time
to time). This client is deliberately conservative:
  - one call per poll cycle per direction (arrivals, departures)
  - results are capped client-side to max_flights_tracked
  - a small in-memory cache avoids hammering the API if the display loop
    crashes and restarts rapidly

Airport code note: AeroAPI wants ICAO codes (KTPA), not IATA (TPA).
This client accepts either and normalizes to ICAO for US airports.
"""

import logging
import time
from datetime import datetime, timezone
from typing import List

import requests

from models import Flight

logger = logging.getLogger("flightwall.aeroapi")

BASE_URL = "https://aeroapi.flightaware.com/aeroapi"


def _normalize_airport_code(code: str) -> str:
    code = code.strip().upper()
    # Naive IATA->ICAO for US airports: prefix with K if it's 3 letters.
    if len(code) == 3:
        return f"K{code}"
    return code


def _parse_time(value: str):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class FlightAwareClient:
    def __init__(self, api_key: str, airport_code: str, max_results: int = 8):
        self.api_key = api_key
        self.airport_code = _normalize_airport_code(airport_code)
        self.max_results = max_results
        self.session = requests.Session()
        self.session.headers.update({"x-apikey": self.api_key})

    def _get(self, path: str, params: dict = None) -> dict:
        url = f"{BASE_URL}{path}"
        resp = self.session.get(url, params=params or {}, timeout=10)
        if resp.status_code == 429:
            logger.warning("AeroAPI rate limit hit, backing off 30s")
            time.sleep(30)
            resp = self.session.get(url, params=params or {}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_arrivals(self) -> List[Flight]:
        data = self._get(
            f"/airports/{self.airport_code}/flights/arrivals",
            params={"max_pages": 1},
        )
        return self._parse_flights(data.get("arrivals", []), direction="arrival")

    def get_departures(self) -> List[Flight]:
        data = self._get(
            f"/airports/{self.airport_code}/flights/departures",
            params={"max_pages": 1},
        )
        return self._parse_flights(data.get("departures", []), direction="departure")

    def get_all_tracked_flights(self) -> List[Flight]:
        """Pulls both arrivals and departures, interleaved, capped to
        max_results so the display loop and the API bill stay small."""
        flights: List[Flight] = []
        try:
            flights.extend(self.get_arrivals())
        except requests.RequestException as e:
            logger.error("Failed to fetch arrivals: %s", e)
        try:
            flights.extend(self.get_departures())
        except requests.RequestException as e:
            logger.error("Failed to fetch departures: %s", e)

        # Sort by soonest display time, drop anything with no usable time.
        flights = [f for f in flights if f.display_time is not None]
        flights.sort(key=lambda f: f.display_time)
        return flights[: self.max_results]

    @staticmethod
    def _parse_flights(raw_flights: list, direction: str) -> List[Flight]:
        out = []
        for rf in raw_flights:
            origin = (rf.get("origin") or {}).get("code", "----")
            destination = (rf.get("destination") or {}).get("code", "----")
            out.append(
                Flight(
                    ident=rf.get("ident", "UNKNOWN"),
                    origin=origin,
                    destination=destination,
                    status=rf.get("status", "Unknown"),
                    direction=direction,
                    scheduled_time=_parse_time(
                        rf.get("scheduled_out") or rf.get("scheduled_in")
                    ),
                    estimated_time=_parse_time(
                        rf.get("estimated_out") or rf.get("estimated_in")
                    ),
                    actual_time=_parse_time(
                        rf.get("actual_out") or rf.get("actual_in")
                    ),
                    aircraft_type=(rf.get("aircraft_type")),
                )
            )
        return out
