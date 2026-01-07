"""GTFS ingestion helpers and lightweight query repository."""
from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
import zipfile

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.config import settings


@dataclass
class Stop:
    stop_id: str
    name: str
    lat: float
    lon: float


@dataclass
class TransitCandidate:
    trip_id: str
    route_id: str
    departure_time: str
    arrival_time: str
    origin_stop: Stop
    destination_stop: Stop
    in_vehicle_seconds: int


def _ensure_directory(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def ingest_gtfs_zip(zip_path: Path, sqlite_path: Path) -> None:
    """Load a GTFS zip bundle into SQLite using pandas for simplicity."""
    if not zip_path.exists():
        raise FileNotFoundError(f"GTFS archive not found at {zip_path}")

    _ensure_directory(sqlite_path)
    if sqlite_path.exists():
        sqlite_path.unlink()

    engine = create_engine(f"sqlite:///{sqlite_path}")

    with zipfile.ZipFile(zip_path, "r") as archive:
        tables = [
            "stops",
            "routes",
            "trips",
            "stop_times",
            "calendar",
            "calendar_dates",
            "fare_attributes",
        ]
        for table in tables:
            filename = f"{table}.txt"
            if filename not in archive.namelist():
                continue
            with archive.open(filename) as fh:
                df = pd.read_csv(fh)
                df.to_sql(table, engine, if_exists="replace", index=False)

    engine.dispose()


class GTFSRepository:
    """Provide simple read-only access to a GTFS SQLite database."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._engine: Optional[Engine] = None
        if db_path.exists():
            self._engine = create_engine(
                f"sqlite:///{db_path}",
                connect_args={"check_same_thread": False},
                pool_pre_ping=True,
            )

    @property
    def available(self) -> bool:
        return self._engine is not None

    def _require_engine(self) -> Engine:
        if not self._engine:
            raise RuntimeError("GTFS database not available. Run the loader script first.")
        return self._engine

    def nearest_stops(self, lat: float, lon: float, limit: int = 3) -> List[Stop]:
        engine = self._require_engine()
        sql = text(
            """
            SELECT stop_id, stop_name, stop_lat, stop_lon
            FROM stops
            ORDER BY ((stop_lat - :lat)*(stop_lat - :lat) + (stop_lon - :lon)*(stop_lon - :lon)) ASC
            LIMIT :limit
            """
        )
        with engine.connect() as conn:
            rows = conn.execute(sql, {"lat": lat, "lon": lon, "limit": limit}).fetchall()
        return [Stop(stop_id=row[0], name=row[1], lat=row[2], lon=row[3]) for row in rows]

    @staticmethod
    def _time_to_seconds(time_str: str) -> int:
        h, m, s = [int(part) for part in time_str.split(":")]
        return h * 3600 + m * 60 + s

    @staticmethod
    def _seconds_to_time(seconds: int) -> str:
        seconds = max(0, seconds)
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        return f"{h:02}:{m:02}:{s:02}"

    def _service_ids_for_date(self, target_date: dt.date) -> List[str]:
        engine = self._require_engine()
        service_ids: List[str] = []
        weekday_index = target_date.weekday()
        weekday_cols = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        with engine.connect() as conn:
            if self._table_exists(conn, "calendar"):
                sql_calendar = text(
                    """
                    SELECT service_id, start_date, end_date,
                           monday, tuesday, wednesday, thursday, friday, saturday, sunday
                    FROM calendar
                    """
                )
                for row in conn.execute(sql_calendar):
                    start = dt.datetime.strptime(str(row[1]), "%Y%m%d").date()
                    end = dt.datetime.strptime(str(row[2]), "%Y%m%d").date()
                    if not (start <= target_date <= end):
                        continue
                    if row[3 + weekday_index]:
                        service_ids.append(row[0])

            if self._table_exists(conn, "calendar_dates"):
                sql_exceptions = text(
                    """
                    SELECT service_id, date, exception_type
                    FROM calendar_dates
                    WHERE date = :date
                    """
                )
                rows = conn.execute(sql_exceptions, {"date": int(target_date.strftime("%Y%m%d"))}).fetchall()
                for service_id, date_int, exception_type in rows:
                    if exception_type == 1 and service_id not in service_ids:
                        service_ids.append(service_id)
                    elif exception_type == 2 and service_id in service_ids:
                        service_ids.remove(service_id)
        return service_ids

    @staticmethod
    def _table_exists(conn, table_name: str) -> bool:
        sql = text(
            """
            SELECT name FROM sqlite_master WHERE type='table' AND name=:name
            """
        )
        row = conn.execute(sql, {"name": table_name}).fetchone()
        return row is not None

    def upcoming_trips(
        self,
        origin_stop_id: str,
        destination_stop_id: str,
        depart_seconds: int,
        service_ids: Iterable[str],
        limit: int = 3,
    ) -> List[TransitCandidate]:
        engine = self._require_engine()
        service_ids = list(service_ids)
        if not service_ids:
            return []
        placeholders = ",".join([":s" + str(i) for i in range(len(service_ids))])
        params: Dict[str, object] = {"depart_seconds": depart_seconds}
        for idx, service_id in enumerate(service_ids):
            params[f"s{idx}"] = service_id
        sql = text(
            f"""
            SELECT st1.trip_id,
                   st1.departure_time,
                   st2.arrival_time,
                   t.route_id,
                   st1.stop_id,
                   st2.stop_id,
                   st2.arrival_time,
                   st1.arrival_time
            FROM stop_times st1
            JOIN stop_times st2 ON st1.trip_id = st2.trip_id AND st1.stop_sequence < st2.stop_sequence
            JOIN trips t ON st1.trip_id = t.trip_id
            WHERE st1.stop_id = :origin
              AND st2.stop_id = :destination
              AND t.service_id IN ({placeholders})
              AND st1.departure_time >= :depart_time
            ORDER BY st1.departure_time
            LIMIT :limit
            """
        )
        params.update(
            {
                "origin": origin_stop_id,
                "destination": destination_stop_id,
                "depart_time": GTFSRepository._seconds_to_time(depart_seconds),
                "limit": limit,
            }
        )
        with engine.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        if not rows:
            return []

        stops = self._fetch_stops([origin_stop_id, destination_stop_id])
        origin_stop = stops.get(origin_stop_id) or Stop(origin_stop_id, origin_stop_id, 0.0, 0.0)
        destination_stop = stops.get(destination_stop_id) or Stop(destination_stop_id, destination_stop_id, 0.0, 0.0)
        results: List[TransitCandidate] = []
        for row in rows:
            departure = row[1]
            arrival = row[2]
            in_vehicle = GTFSRepository._time_to_seconds(arrival) - GTFSRepository._time_to_seconds(departure)
            results.append(
                TransitCandidate(
                    trip_id=row[0],
                    route_id=row[3],
                    departure_time=departure,
                    arrival_time=arrival,
                    origin_stop=origin_stop,
                    destination_stop=destination_stop,
                    in_vehicle_seconds=in_vehicle,
                )
            )
        return results

    def _fetch_stops(self, stop_ids: Iterable[str]) -> Dict[str, Stop]:
        engine = self._require_engine()
        stop_ids = list(stop_ids)
        if not stop_ids:
            return {}
        placeholders = ",".join([":id" + str(i) for i in range(len(stop_ids))])
        params = {f"id{i}": stop_id for i, stop_id in enumerate(stop_ids)}
        sql = text(
            f"""
            SELECT stop_id, stop_name, stop_lat, stop_lon
            FROM stops
            WHERE stop_id IN ({placeholders})
            """
        )
        with engine.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return {row[0]: Stop(stop_id=row[0], name=row[1], lat=row[2], lon=row[3]) for row in rows}


def get_gtfs_repository() -> GTFSRepository:
    path = Path(settings.GTFS_DB_PATH)
    return GTFSRepository(path)
