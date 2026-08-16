"""
main.py
-------
Entry point for the TPA Flight Wall.

Loop:
  1. Poll FlightAware AeroAPI for current TPA arrivals/departures.
  2. Hand the resulting Flight list to the matrix display.
  3. Cycle through flights on-screen for a few seconds each.
  4. Re-poll on the configured interval (default 60s) to respect
     AeroAPI's free-tier call budget.

Run directly on the Pi:
    python3 main.py

Run as a service (recommended, survives reboots/crashes):
    see systemd/flightwall.service and README.md "Running as a Service"
"""

import logging
import signal
import sys
import time

from config import load_config
from flightaware_client import FlightAwareClient
from matrix_display import MatrixDisplay

running = True


def _handle_shutdown(signum, frame):
    global running
    logging.info("Shutdown signal received, exiting cleanly...")
    running = False


def main():
    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)

    cfg = load_config("config.yaml")
    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    log = logging.getLogger("flightwall.main")

    log.info("Starting TPA Flight Wall (airport=%s, poll=%ss)",
              cfg.airport_code, cfg.poll_interval_seconds)

    client = FlightAwareClient(
        api_key=cfg.api_key,
        airport_code=cfg.airport_code,
        max_results=cfg.max_flights_tracked,
    )
    display = MatrixDisplay(cfg)

    last_poll = 0
    flights = []

    while running:
        now = time.time()

        if now - last_poll >= cfg.poll_interval_seconds:
            try:
                flights = client.get_all_tracked_flights()
                log.info("Fetched %d flights", len(flights))
            except Exception as e:
                log.error("Poll failed, keeping last known flight list: %s", e)
            last_poll = now

        if not flights:
            display.render_idle(cfg.airport_code)
            time.sleep(5)
            continue

        for flight in flights:
            if not running:
                break
            display.render_flight(flight)
            time.sleep(4)  # seconds each flight stays on screen

    display.clear()
    log.info("Flight wall stopped.")


if __name__ == "__main__":
    sys.exit(main() or 0)
