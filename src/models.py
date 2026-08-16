"""
models.py
---------
Simple, dependency-free data model for a single flight. Keeping this
separate from the API client means the matrix renderer never has to know
anything about FlightAware's JSON shape -- it just consumes Flight objects.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Flight:
    ident: str                     # e.g. "SWA1234"
    origin: str                    # ICAO/IATA code, e.g. "KDEN" / "DEN"
    destination: str                # ICAO/IATA code, e.g. "KTPA" / "TPA"
    status: str                    # "Scheduled", "En Route", "Landed", etc.
    direction: str                  # "arrival" or "departure"
    scheduled_time: Optional[datetime]
    estimated_time: Optional[datetime]
    actual_time: Optional[datetime]
    aircraft_type: Optional[str] = None

    @property
    def display_time(self) -> Optional[datetime]:
        """Best available time for display: actual > estimated > scheduled."""
        return self.actual_time or self.estimated_time or self.scheduled_time

    @property
    def other_airport(self) -> str:
        """The non-TPA side of the flight, for display purposes."""
        return self.origin if self.direction == "arrival" else self.destination

    def short_time_str(self) -> str:
        t = self.display_time
        return t.strftime("%H:%M") if t else "--:--"
