"""
Unit tests for flightaware_client.py.

Run with:
    pytest tests/

These mock the AeroAPI HTTP calls with `responses` so tests run offline
and don't burn API quota.
"""

import sys
import os
import responses

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from flightaware_client import FlightAwareClient, _normalize_airport_code

FAKE_ARRIVALS_RESPONSE = {
    "arrivals": [
        {
            "ident": "SWA1234",
            "origin": {"code": "KDEN"},
            "destination": {"code": "KTPA"},
            "status": "En Route",
            "scheduled_in": "2026-08-16T18:30:00Z",
            "estimated_in": "2026-08-16T18:35:00Z",
            "actual_in": None,
            "aircraft_type": "B737",
        }
    ]
}

FAKE_DEPARTURES_RESPONSE = {
    "departures": [
        {
            "ident": "SWA5678",
            "origin": {"code": "KTPA"},
            "destination": {"code": "KMDW"},
            "status": "Scheduled",
            "scheduled_out": "2026-08-16T19:00:00Z",
            "estimated_out": None,
            "actual_out": None,
            "aircraft_type": "B737",
        }
    ]
}


def test_normalize_airport_code_iata_to_icao():
    assert _normalize_airport_code("tpa") == "KTPA"


def test_normalize_airport_code_already_icao():
    assert _normalize_airport_code("ktpa") == "KTPA"


@responses.activate
def test_get_arrivals_parses_flights():
    responses.add(
        responses.GET,
        "https://aeroapi.flightaware.com/aeroapi/airports/KTPA/flights/arrivals",
        json=FAKE_ARRIVALS_RESPONSE,
        status=200,
    )
    client = FlightAwareClient(api_key="fake", airport_code="TPA")
    flights = client.get_arrivals()

    assert len(flights) == 1
    f = flights[0]
    assert f.ident == "SWA1234"
    assert f.origin == "KDEN"
    assert f.direction == "arrival"
    assert f.other_airport == "KDEN"


@responses.activate
def test_get_all_tracked_flights_sorts_and_caps():
    responses.add(
        responses.GET,
        "https://aeroapi.flightaware.com/aeroapi/airports/KTPA/flights/arrivals",
        json=FAKE_ARRIVALS_RESPONSE,
        status=200,
    )
    responses.add(
        responses.GET,
        "https://aeroapi.flightaware.com/aeroapi/airports/KTPA/flights/departures",
        json=FAKE_DEPARTURES_RESPONSE,
        status=200,
    )
    client = FlightAwareClient(api_key="fake", airport_code="TPA", max_results=1)
    flights = client.get_all_tracked_flights()

    # max_results=1 should cap the combined list to the single soonest flight
    assert len(flights) == 1
