# TPA Flight Wall

A Raspberry Pi-powered LED display that shows real-time arrivals and
departures at Tampa International Airport (TPA), pulled from FlightAware's
AeroAPI. Built as a home office piece — think airport departure board, but
scoped to a single airport and running on a matrix of LED panels.

![status](https://img.shields.io/badge/status-active-brightgreen)
![python](https://img.shields.io/badge/python-3.9%2B-blue)

## What it does

- Polls FlightAware's AeroAPI for current arrivals and departures at TPA on
  a configurable interval (default: every 60 seconds).
- Normalizes and sorts the results into a simple `Flight` model.
- Cycles the flights across a 64x32 RGB LED matrix, showing flight number,
  direction (arrival/departure), the other airport, and scheduled/estimated
  time.
- Runs continuously as a systemd service, auto-restarting on failure.
- Falls back to a console renderer when the LED hardware library isn't
  present, so the polling/parsing logic can be developed and tested on a
  regular laptop before ever touching the Pi.

## Hardware

| Component | Notes |
|---|---|
| Raspberry Pi Zero 2 W | Runs the polling loop and drives the matrix |
| Adafruit RGB Matrix Bonnet | HAT that interfaces the Pi's GPIO to HUB75 panels |
| P2.5 or P3 HUB75 LED panel (64x32) | The actual display |
| 5V power supply, sized to the panel | Panels are power-hungry — check the panel's spec sheet |

## Architecture

```
┌─────────────────┐      poll every N sec       ┌──────────────────────┐
│  FlightAware     │ ───────────────────────────▶│ flightaware_client.py │
│  AeroAPI (v4)    │◀─────────────────────────── │ (requests + parsing)  │
└─────────────────┘        JSON response          └──────────┬────────────┘
                                                              │
                                                    List[Flight] (models.py)
                                                              │
                                                              ▼
                                                   ┌──────────────────────┐
                                                   │  matrix_display.py    │
                                                   │  (rgbmatrix renderer) │
                                                   └──────────┬────────────┘
                                                              │
                                                              ▼
                                                      64x32 LED panel
```

- **`config.py`** — loads `config.yaml` (gitignored) into a typed `Config`
  object. Nothing else in the codebase reads YAML directly.
- **`models.py`** — a plain `Flight` dataclass. Decouples the API client
  from the renderer so either side can change independently.
- **`flightaware_client.py`** — all AeroAPI HTTP calls live here. Handles
  IATA→ICAO airport code normalization, basic 429 backoff, and caps results
  client-side to respect the free tier's call budget.
- **`matrix_display.py`** — renders `Flight` objects to the LED panel via
  the `rgbmatrix` library. Falls back to printing to stdout if that library
  isn't installed (e.g., running on a dev laptop instead of the Pi).
- **`main.py`** — the loop: poll on an interval, cycle the display through
  whatever flights came back.

## Why FlightAware AeroAPI

FlightAware's AeroAPI (v4) has a free "Personal" tier that includes a
monthly call allowance, which is enough for a single-airport display polling
once a minute. Two calls per poll (arrivals + departures) keeps this well
inside the free tier for normal use. Check FlightAware's current allowance
before scaling this up to multiple airports or a faster poll interval:
https://www.flightaware.com/aeroapi/portal/documentation

## Setup

### 1. Get an AeroAPI key
Sign up at https://www.flightaware.com/aeroapi/ and generate a Personal-tier
API key.

### 2. Clone and configure
```bash
git clone <this-repo-url>
cd flight-wall
cp config.yaml.example config.yaml
```
Edit `config.yaml` and drop your API key in under `flightaware.api_key`.
`config.yaml` is gitignored — it will never get committed.

### 3. Install Python dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Install the LED matrix driver (Pi only)
The `rgbmatrix` Python bindings come from
[hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix)
and are built from source — they aren't a normal pip package because they
wrap native C++ code that talks directly to the Pi's GPIO.

```bash
git clone https://github.com/hzeller/rpi-rgb-led-matrix.git
cd rpi-rgb-led-matrix
make build-python PYTHON=$(which python3)
sudo make install-python PYTHON=$(which python3)
```
Follow the repo's wiring guide for the Adafruit HAT/Bonnet and enable the
`isolcpus` / audio-disable steps in `raspi-config` that library recommends
for flicker-free output on a Pi Zero 2 W.

### 5. Run it
```bash
cd src
python3 main.py
```
On a non-Pi machine without `rgbmatrix` installed, this automatically falls
back to printing flight info to the console — useful for testing the API
integration without hardware attached.

### 6. Run as a service (recommended)
```bash
sudo cp systemd/flightwall.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now flightwall.service
journalctl -u flightwall.service -f   # tail logs
```

## Usage

Once it's set up and running (either directly with `python3 main.py` or as
the `flightwall` service), here's how you interact with it day to day.

### Checking if it's running
```bash
sudo systemctl status flightwall.service
```
Look for `active (running)`. If it says `failed` or `inactive`, jump to
Troubleshooting below.

### Watching live output / logs
```bash
journalctl -u flightwall.service -f
```
This tails the same log lines the app writes internally — each poll cycle
logs how many flights it fetched, and any API errors get logged here too.
`Ctrl+C` to stop watching (this does not stop the service).

### Starting, stopping, restarting
```bash
sudo systemctl start flightwall.service
sudo systemctl stop flightwall.service
sudo systemctl restart flightwall.service
```
Restart it any time after changing `config.yaml` — the app only reads
config on startup, so edits don't take effect until it's restarted.

### Changing what it tracks
Edit `config.yaml`:
- Swap `airport_code` to any other airport (IATA or ICAO) to point the
  display somewhere other than TPA.
- Bump `poll_interval_seconds` up if you want to conserve your AeroAPI
  monthly call allowance, or down if you want faster updates (mind the
  free-tier limit).
- Adjust `max_flights_tracked` to control how many flights cycle through
  before the poll refreshes.

Then `sudo systemctl restart flightwall.service` to pick up the change.

### Running it manually (no service, for testing)
```bash
cd src
python3 main.py
```
`Ctrl+C` stops it cleanly (there's a signal handler that clears the matrix
on shutdown instead of leaving stale pixels lit).

### Running it without the LED hardware attached
If `rgbmatrix` isn't installed (e.g., you're iterating on your laptop
instead of the Pi), `main.py` runs exactly the same way but prints each
flight to the console instead of drawing to a panel — useful for confirming
the AeroAPI integration works before deploying to hardware.

### Troubleshooting

| Symptom | Likely cause |
|---|---|
| Service shows `failed` on start | Usually a missing/invalid `config.yaml` — check `journalctl -u flightwall.service` for the exact error |
| `FileNotFoundError: config.yaml not found` | You're running from the wrong directory, or forgot to copy `config.yaml.example` → `config.yaml` |
| `ValueError: No FlightAware AeroAPI key set` | `config.yaml` still has the placeholder key — edit it in |
| Display stays on "no flights" | Either TPA genuinely has nothing in the window AeroAPI returned, or the API call is silently failing — check logs for errors |
| Flicker or dim panel on the Pi | Usually a `gpio_slowdown` / power supply issue, not a software bug — see the rpi-rgb-led-matrix wiring guide |
| Getting HTTP 429s in the logs | You're exceeding AeroAPI's free-tier call allowance — raise `poll_interval_seconds` |

## Configuration reference (`config.yaml`)

| Key | Default | Description |
|---|---|---|
| `flightaware.api_key` | — | Your AeroAPI key (required) |
| `flightaware.airport_code` | `TPA` | IATA or ICAO, either works |
| `flightaware.poll_interval_seconds` | `60` | How often to hit the API |
| `flightaware.max_flights_tracked` | `8` | Cap on flights pulled into rotation |
| `matrix.rows` / `matrix.cols` | `32` / `64` | Panel resolution |
| `matrix.chain_length` / `matrix.parallel` | `1` / `1` | For multi-panel setups |
| `matrix.hardware_mapping` | `adafruit-hat` | Matches the Adafruit Bonnet |
| `matrix.brightness` | `60` | 0–100 |
| `app.display_mode` | `cycle` | Currently only mode implemented |
| `app.log_level` | `INFO` | Python logging level |

## Running tests

```bash
pip install -r requirements-dev.txt
pytest tests/
```
Tests mock all HTTP calls (via `responses`), so they run offline and don't
consume AeroAPI quota.

## Project structure

```
flight-wall/
├── README.md
├── LICENSE
├── requirements.txt
├── requirements-dev.txt
├── config.yaml.example
├── .gitignore
├── src/
│   ├── main.py
│   ├── config.py
│   ├── models.py
│   ├── flightaware_client.py
│   └── matrix_display.py
├── systemd/
│   └── flightwall.service
└── tests/
    └── test_flightaware_client.py
```

## Possible next steps

- Weather overlay (temp/conditions at TPA) between flight cycles.
- Highlight/flash a specific tracked flight (e.g., a family member's
  incoming flight) in a distinct color.
- Push flight-delay alerts to a phone via a webhook when `status` changes.
- Swap the console fallback for a small Flask/HTML dashboard for
  headless debugging.

## License

MIT — see `LICENSE`.
