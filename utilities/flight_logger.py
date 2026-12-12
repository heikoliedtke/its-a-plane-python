import csv
import os
from datetime import datetime
from threading import Lock
import time

try:
    from config import FLIGHT_LOG_PATH
except (ModuleNotFoundError, NameError, ImportError):
    FLIGHT_LOG_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "flights.csv",
    )

try:
    from config import FLIGHT_LOG_COOLDOWN_SECONDS
except (ModuleNotFoundError, NameError, ImportError):
    FLIGHT_LOG_COOLDOWN_SECONDS = 900  # 15 minutes

CSV_FIELDS = [
    "timestamp",
    "callsign",
    "plane",
    "origin",
    "destination",
    "altitude_ft",
    "vertical_speed_fpm",
]


class FlightLogger:
    """Thread-safe, deduplicated CSV logger for tracked overhead flights."""

    def __init__(
        self,
        log_path=FLIGHT_LOG_PATH,
        cooldown_seconds=FLIGHT_LOG_COOLDOWN_SECONDS,
    ):
        self.log_path = log_path
        self.cooldown_seconds = cooldown_seconds
        self._lock = Lock()
        self._last_seen = {}

    def _prune_expired(self, now):
        expired = [
            key
            for key, seen_at in self._last_seen.items()
            if (now - seen_at) >= self.cooldown_seconds
        ]
        for key in expired:
            del self._last_seen[key]

    def log_flights(self, flights):
        """Append unseen (outside cooldown) flights to the CSV log."""
        if not flights:
            return 0

        now = time.monotonic()
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rows = []

        with self._lock:
            self._prune_expired(now)
            for flight in flights:
                callsign = str(flight.get("callsign") or "").strip()
                if not callsign:
                    continue

                last_time = self._last_seen.get(callsign)
                if last_time is not None and (now - last_time) < self.cooldown_seconds:
                    continue

                self._last_seen[callsign] = now
                rows.append(
                    {
                        "timestamp": timestamp,
                        "callsign": callsign,
                        "plane": str(flight.get("plane") or "").strip(),
                        "origin": str(flight.get("origin") or "").strip(),
                        "destination": str(flight.get("destination") or "").strip(),
                        "altitude_ft": flight.get("altitude", ""),
                        "vertical_speed_fpm": flight.get("vertical_speed", ""),
                    }
                )

            if not rows:
                return 0

            parent_dir = os.path.dirname(os.path.abspath(self.log_path))
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)

            file_exists = (
                os.path.exists(self.log_path) and os.path.getsize(self.log_path) > 0
            )
            with open(self.log_path, "a", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
                if not file_exists:
                    writer.writeheader()
                writer.writerows(rows)

        return len(rows)
