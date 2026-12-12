#!/usr/bin/env python3
"""Lightweight HTTP dashboard for viewing past flights logged to CSV."""

import csv
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_INDEX_PATH = os.path.join(BASE_DIR, "web", "index.html")

try:
    from config import FLIGHT_LOG_PATH
except (ModuleNotFoundError, NameError, ImportError):
    FLIGHT_LOG_PATH = os.path.join(BASE_DIR, "data", "flights.csv")

try:
    from config import DASHBOARD_PORT
except (ModuleNotFoundError, NameError, ImportError):
    DASHBOARD_PORT = 8080

try:
    from config import JOURNEY_CODE_SELECTED
except (ModuleNotFoundError, NameError, ImportError):
    JOURNEY_CODE_SELECTED = ""

CSV_HEADER = (
    "timestamp,callsign,plane,origin,destination,altitude_ft,vertical_speed_fpm\n"
)


def _to_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def load_flights(csv_path=None):
    """Read logged flights from CSV, returning newest records first."""
    if csv_path is None:
        csv_path = FLIGHT_LOG_PATH
    if not os.path.exists(csv_path):
        return []

    records = []
    with open(csv_path, "r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            records.append(
                {
                    "timestamp": (row.get("timestamp") or "").strip(),
                    "callsign": (row.get("callsign") or "").strip(),
                    "plane": (row.get("plane") or "").strip(),
                    "origin": (row.get("origin") or "").strip(),
                    "destination": (row.get("destination") or "").strip(),
                    "altitude": _to_int(row.get("altitude_ft"), 0),
                    "vertical_speed": _to_int(row.get("vertical_speed_fpm"), 0),
                }
            )

    records.reverse()
    return records


class DashboardHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the flight history dashboard."""

    server_version = "FlightDashboard/1.0"

    def log_message(self, format, *args):
        return

    def _send_bytes(self, status, content_type, body, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            if not os.path.exists(WEB_INDEX_PATH):
                self._send_bytes(
                    HTTPStatus.NOT_FOUND, "text/plain; charset=utf-8", b"UI not found"
                )
                return
            with open(WEB_INDEX_PATH, "rb") as f:
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", f.read())
            return

        if path == "/api/flights":
            flights = load_flights()
            payload = json.dumps(
                {
                    "flights": flights,
                    "total": len(flights),
                    "highlight_airport": JOURNEY_CODE_SELECTED,
                }
            ).encode("utf-8")
            self._send_bytes(HTTPStatus.OK, "application/json; charset=utf-8", payload)
            return

        if path == "/api/flights.csv":
            if os.path.exists(FLIGHT_LOG_PATH):
                with open(FLIGHT_LOG_PATH, "rb") as f:
                    data = f.read()
            else:
                data = CSV_HEADER.encode("utf-8")
            self._send_bytes(
                HTTPStatus.OK,
                "text/csv; charset=utf-8",
                data,
                {"Content-Disposition": 'attachment; filename="flights.csv"'},
            )
            return

        self._send_bytes(HTTPStatus.NOT_FOUND, "text/plain; charset=utf-8", b"Not found")


def run_server(host="0.0.0.0", port=DASHBOARD_PORT):
    """Start the threaded HTTP dashboard server."""
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    print(f"Flight Dashboard listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
