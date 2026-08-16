"""
matrix_display.py
------------------
Renders Flight objects to the Adafruit RGB Matrix Bonnet-driven LED panel(s).

Hardware target: Raspberry Pi Zero 2 W + Adafruit RGB Matrix Bonnet +
P2.5 or P3 HUB75 panel(s).

Uses the `rgbmatrix` library (hzeller/rpi-rgb-led-matrix Python bindings).
That library needs to be built/installed separately on the Pi -- see
README.md "Hardware Setup" for the install steps, since it's a native
C++ binding and doesn't ship as a normal pip wheel.

For development off the Pi (e.g. testing logic on a laptop), this module
falls back to a console renderer so you can iterate on layout without
needing the hardware attached.
"""

import logging
from typing import List

from models import Flight

logger = logging.getLogger("flightwall.display")

try:
    from rgbmatrix import RGBMatrix, RGBMatrixOptions, graphics
    HARDWARE_AVAILABLE = True
except ImportError:
    HARDWARE_AVAILABLE = False
    logger.warning(
        "rgbmatrix library not found -- falling back to console renderer. "
        "This is expected on non-Pi dev machines."
    )


class MatrixDisplay:
    def __init__(self, cfg):
        self.cfg = cfg
        self.matrix = None
        self.font = None

        if HARDWARE_AVAILABLE:
            options = RGBMatrixOptions()
            options.rows = cfg.matrix_rows
            options.cols = cfg.matrix_cols
            options.chain_length = cfg.matrix_chain_length
            options.parallel = cfg.matrix_parallel
            options.hardware_mapping = cfg.matrix_hardware_mapping
            options.brightness = cfg.matrix_brightness
            options.gpio_slowdown = 2  # Pi Zero 2 W needs this to avoid flicker
            self.matrix = RGBMatrix(options=options)
            self.canvas = self.matrix.CreateFrameCanvas()
            self.font = graphics.Font()
            # Ships with the rpi-rgb-led-matrix repo under ../fonts/
            self.font.LoadFont("fonts/7x13.bdf")
            self.white = graphics.Color(255, 255, 255)
            self.green = graphics.Color(0, 200, 80)
            self.amber = graphics.Color(255, 170, 0)

    def render_flight(self, flight: Flight):
        if HARDWARE_AVAILABLE:
            self._render_flight_hardware(flight)
        else:
            self._render_flight_console(flight)

    def _render_flight_hardware(self, flight: Flight):
        self.canvas.Clear()
        arrow = "ARR" if flight.direction == "arrival" else "DEP"
        color = self.green if flight.direction == "arrival" else self.amber

        line1 = f"{flight.ident} {arrow}"
        line2 = f"{flight.other_airport}  {flight.short_time_str()}"

        graphics.DrawText(self.canvas, self.font, 1, 12, self.white, line1)
        graphics.DrawText(self.canvas, self.font, 1, 26, color, line2)

        self.canvas = self.matrix.SwapOnVSync(self.canvas)

    def _render_flight_console(self, flight: Flight):
        arrow = "->" if flight.direction == "arrival" else "<-"
        print(
            f"[{flight.short_time_str()}] {flight.ident:8s} "
            f"{flight.other_airport:5s} {arrow} TPA  ({flight.status})"
        )

    def render_idle(self, airport_code: str):
        if HARDWARE_AVAILABLE:
            self.canvas.Clear()
            graphics.DrawText(
                self.canvas, self.font, 1, 18, self.white,
                f"{airport_code} - no flights"
            )
            self.canvas = self.matrix.SwapOnVSync(self.canvas)
        else:
            print(f"No flights currently tracked for {airport_code}.")

    def clear(self):
        if HARDWARE_AVAILABLE:
            self.canvas.Clear()
            self.canvas = self.matrix.SwapOnVSync(self.canvas)
