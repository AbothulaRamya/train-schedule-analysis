"""Shared analytics and HTTP handlers for the React dashboard and Vercel functions."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from functools import lru_cache
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.level2_data_processing import (  # noqa: E402
    MEDIUM_MAX_HOURS,
    SHORT_MAX_HOURS,
    build_journey_duration_summary,
    build_station_frequency,
    classify_duration_categories,
)
from src.level6_train_enquiry import get_station_options  # noqa: E402

DATA_FILE = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
GROUP_COLUMNS = ["Train_No", "Route_Number"]

app = FastAPI(title="Train Schedule Analytics API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def load_schedule() -> pd.DataFrame:
    """Load the processed schedule once per server process; never mutate the cached frame."""
    if not DATA_FILE.is_file():
        raise FileNotFoundError(f"Processed schedule not found: {DATA_FILE}")
    frame = pd.read_csv(DATA_FILE, low_memory=False)
    required = {"Train_No", "SN", "Station_Code", "Station_Name", "Arrival_time", "Departure_Time"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Processed schedule is missing columns: {', '.join(sorted(missing))}")
    return frame


@lru_cache(maxsize=1)
def journey_summary() -> pd.DataFrame:
    """Cache route-level durations calculated by the existing Level 2 implementation."""
    frame = load_schedule()
    journeys = build_journey_duration_summary(frame)
    return classify_duration_categories(journeys)


def _journeys_for(frame: pd.DataFrame) -> pd.DataFrame:
    if load_schedule.cache_info().currsize and frame is load_schedule():
        return journey_summary()
    return classify_duration_categories(build_journey_duration_summary(frame))


def _group_columns(frame: pd.DataFrame) -> list[str]:
    return ["Train_No", "Route_Number"] if "Route_Number" in frame.columns else ["Train_No"]


def _filter_schedule(
    frame: pd.DataFrame,
    station: str | None = None,
    train_no: str | None = None,
    category: str | None = None,
    route_number: str | None = None,
) -> pd.DataFrame:
    """Filter schedule rows without truncating endpoint records used for journey durations."""
    columns = _group_columns(frame)
    journeys = _journeys_for(frame)
    selected_journeys = journeys

    if train_no:
        selected_journeys = selected_journeys[
            selected_journeys["Train_No"].astype(str).eq(str(train_no))
        ]
    if route_number and "Route_Number" in selected_journeys:
        selected_journeys = selected_journeys[
            selected_journeys["Route_Number"].astype(str).eq(str(route_number))
        ]
    if category:
        selected_journeys = selected_journeys[
            selected_journeys["Duration_Category"].eq(category)
        ]

    selected_keys = pd.MultiIndex.from_frame(selected_journeys[columns].astype(str))
    row_keys = pd.MultiIndex.from_frame(frame[columns].astype(str))
    filtered = frame.loc[row_keys.isin(selected_keys)]
    if station:
        filtered = filtered[filtered["Station_Name"].astype(str).eq(station)]
    return filtered


def _selected_journeys(frame: pd.DataFrame, filtered: pd.DataFrame) -> pd.DataFrame:
    columns = _group_columns(frame)
    if filtered.empty:
        return _journeys_for(frame).iloc[0:0].copy()
    selected_keys = pd.MultiIndex.from_frame(filtered[columns].astype(str).drop_duplicates())
    journeys = _journeys_for(frame)
    journey_keys = pd.MultiIndex.from_frame(journeys[columns].astype(str))
    return journeys.loc[journey_keys.isin(selected_keys)].copy()


def _duration_label(hours: float | None) -> str:
    if hours is None or not np.isfinite(hours):
        return "Unavailable"
    minutes = max(0, round(hours * 60))
    whole_hours, remaining_minutes = divmod(minutes, 60)
    return f"{whole_hours}h {remaining_minutes:02d}m" if whole_hours else f"{remaining_minutes}m"


def _safe_number(value: Any) -> Any:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def build_analytics(
    frame: pd.DataFrame,
    station: str | None = None,
    train_no: str | None = None,
    category: str | None = None,
    route_number: str | None = None,
) -> dict[str, Any]:
    """Build filter-aware metrics from real schedule rows and complete train journeys."""
    filtered = _filter_schedule(frame, station, train_no, category, route_number)
    journeys = _selected_journeys(frame, filtered)
    duration_values = pd.to_numeric(journeys["Duration_Hours"], errors="coerce")
    valid_durations = duration_values.dropna()
    average_hours = float(valid_durations.mean()) if not valid_durations.empty else None
    categories = ("Short", "Medium", "Long")
    duration_by_category = []
    category_counts = []
    for label in categories:
        subset = journeys[journeys["Duration_Category"].eq(label)]
        values = pd.to_numeric(subset["Duration_Hours"], errors="coerce").dropna()
        duration_by_category.append(
            {
                "category": label,
                "label": f"{label} Route",
                "averageHours": float(values.mean()) if not values.empty else 0,
                "journeyCount": int(len(subset)),
            }
        )
        category_counts.append({"category": label, "count": int(len(subset))})

    total_categorized = sum(item["count"] for item in category_counts)
    for item in category_counts:
        item["percentage"] = (item["count"] / total_categorized * 100) if total_categorized else 0

    frequency = build_station_frequency(filtered).head(5)
    top_stations = [
        {
            "stationName": str(row.Station_Name),
            "stationCode": str(row.Station_Code),
            "trainCount": int(row.Train_Frequency),
        }
        for row in frequency.itertuples(index=False)
    ]
    route_columns = _group_columns(filtered)
    total_routes = int(filtered[route_columns].drop_duplicates().shape[0]) if not filtered.empty else 0
    unique_trains = int(filtered["Train_No"].nunique()) if not filtered.empty else 0
    unique_stations = int(filtered["Station_Code"].nunique()) if not filtered.empty else 0
    busiest = top_stations[0] if top_stations else None
    dominant = max(category_counts, key=lambda item: item["count"]) if total_categorized else None
    long_share = next((item["percentage"] for item in category_counts if item["category"] == "Long"), 0)

    return {
        "kpis": {
            "totalTrains": unique_trains,
            "totalStations": unique_stations,
            "averageJourneyHours": average_hours,
            "averageJourneyLabel": _duration_label(average_hours),
            "totalRoutes": total_routes,
            "scheduleRecords": int(len(filtered)),
        },
        "durationByCategory": duration_by_category,
        "trainDistribution": category_counts,
        "topStations": top_stations,
        "insights": {
            "busiestStation": (
                f'{busiest["stationName"]} ({busiest["stationCode"]}) is served by '
                f'{busiest["trainCount"]:,} distinct trains.'
                if busiest
                else "No station frequency data is available for these filters."
            ),
            "dominantCategory": (
                f'{dominant["category"]} journeys are the largest category '
                f'({dominant["percentage"]:.1f}% of categorized journeys).'
                if dominant
                else "No journeys have valid endpoint times for this selection."
            ),
            "averageDuration": f"Average complete journey duration is {_duration_label(average_hours)}.",
            "longJourneyShare": f"Long journeys account for {long_share:.1f}% of categorized journeys.",
        },
        "durationThresholds": {
            "shortMaxHours": SHORT_MAX_HOURS,
            "mediumMaxHours": MEDIUM_MAX_HOURS,
        },
    }


def build_reports(
    frame: pd.DataFrame,
    station: str | None = None,
    train_no: str | None = None,
    category: str | None = None,
    route_number: str | None = None,
) -> dict[str, Any]:
    """Build bounded, downloadable six-level report data from the selected schedule."""
    filtered = _filter_schedule(frame, station, train_no, category, route_number)
    journeys = _selected_journeys(frame, filtered)
    frequency = build_station_frequency(filtered)
    group_columns = _group_columns(frame)

    train_overview = (
        filtered.groupby(group_columns, dropna=False, as_index=False)
        .agg(Station_Count=("SN", "size"))
        .sort_values("Station_Count", ascending=False, kind="stable")
    )
    missing_values = {
        str(column): int(count) for column, count in filtered.isna().sum().items()
    }
    duplicate_count = int(filtered.duplicated().sum())
    times = ("Arrival_time", "Departure_Time")
    invalid_time_cells = 0
    for column in times:
        parsed = pd.to_datetime(filtered[column], format="%H:%M:%S", errors="coerce")
        invalid_time_cells += int((filtered[column].notna() & parsed.isna()).sum())
    missing_time_cells = sum(int(filtered[column].isna().sum()) for column in times)

    station_keys = ["Station_Code", "Station_Name"]
    route_distribution = (
        filtered.groupby("Route_Number", as_index=False)
        .agg(Train_Frequency=("Train_No", "nunique"))
        .sort_values("Train_Frequency", ascending=False, kind="stable")
        if "Route_Number" in filtered
        else pd.DataFrame([{"Route_Number": "not supplied", "Train_Frequency": unique_train_count(filtered)}])
    )
    top_station_records = frequency.head(20)
    selected_stations = top_station_records["Station_Name"].tolist()
    selected_rows = filtered[filtered["Station_Name"].isin(selected_stations)]
    station_route = pd.crosstab(
        index=[selected_rows["Station_Code"], selected_rows["Station_Name"]],
        columns=selected_rows["Route_Number"] if "Route_Number" in selected_rows else selected_rows["Train_No"],
        values=selected_rows["Train_No"],
        aggfunc=pd.Series.nunique,
    ).fillna(0).astype(int)
    station_route.index.names = station_keys
    category_schedule = selected_rows.merge(
        journeys[group_columns + ["Duration_Category"]],
        on=group_columns,
        how="left",
        validate="many_to_one",
    )
    station_category = pd.crosstab(
        index=[category_schedule["Station_Code"], category_schedule["Station_Name"]],
        columns=category_schedule["Duration_Category"],
        values=category_schedule["Train_No"],
        aggfunc=pd.Series.nunique,
    ).fillna(0).astype(int)
    for label in ("Short", "Medium", "Long"):
        if label not in station_category:
            station_category[label] = 0
    station_category = station_category[["Short", "Medium", "Long"]]

    top_trains = (
        selected_rows.groupby("Train_No")["SN"].count().sort_values(ascending=False).head(20).index
    )
    station_train = pd.crosstab(
        index=[selected_rows["Station_Code"], selected_rows["Station_Name"]],
        columns=selected_rows["Train_No"],
    ).gt(0).astype(int)
    station_train = station_train.reindex(columns=top_trains, fill_value=0)

    return {
        "dataset": {
            "rows": int(len(frame)),
            "columns": int(len(frame.columns)),
            "columnNames": [str(column) for column in frame.columns],
            "filteredRows": int(len(filtered)),
        },
        "level1": {
            "trainRouteGroups": int(len(train_overview)),
            "stationRecordCount": int(len(filtered)),
            "trainOverview": _records(train_overview.head(100)),
            "totalTrainOverviewRows": int(len(train_overview)),
        },
        "level2": {
            "journeyCount": int(len(journeys)),
            "validDurationCount": int(pd.to_numeric(journeys["Duration_Hours"], errors="coerce").notna().sum()),
            "journeys": _records(journeys.head(100)),
            "totalJourneyRows": int(len(journeys)),
            "thresholds": {"shortMaxHours": SHORT_MAX_HOURS, "mediumMaxHours": MEDIUM_MAX_HOURS},
        },
        "level3": {
            "missingValues": missing_values,
            "duplicateRows": duplicate_count,
            "missingTimeCells": missing_time_cells,
            "invalidTimeCells": invalid_time_cells,
        },
        "level4": {
            "topStations": _records(frequency.head(20)),
            "journeyDurationsByCategory": build_analytics(frame, station, train_no, category, route_number)[
                "durationByCategory"
            ],
        },
        "level5": {
            "routeDistribution": _records(route_distribution),
            "stationRouteCrosstab": _records(station_route.reset_index()),
            "stationDurationCrosstab": _records(station_category.reset_index()),
            "stationTrainPivot": _records(station_train.reset_index()),
        },
        "level6": {
            "stationCount": int(filtered["Station_Name"].nunique()),
            "note": "Searches require source and destination on the same Train_No and Route_Number group, in ascending SN order.",
        },
    }


def unique_train_count(frame: pd.DataFrame) -> int:
    return int(frame["Train_No"].nunique()) if not frame.empty else 0


def find_trains_by_code(frame: pd.DataFrame, source_code: str, destination_code: str) -> pd.DataFrame:
    """Find exact station-code matches without conflating similarly named stations."""
    group_columns = _group_columns(frame)
    candidates = frame[frame["Station_Code"].astype(str).isin({source_code, destination_code})]
    route_indices = frame.groupby(group_columns, sort=False, dropna=False).indices
    matches: list[dict[str, Any]] = []

    for keys, candidate_route in candidates.groupby(group_columns, sort=False, dropna=False):
        key_values = keys if isinstance(keys, tuple) else (keys,)
        route_key = keys if isinstance(keys, tuple) else (keys,)
        route = frame.iloc[route_indices[route_key]]
        source_rows = candidate_route[
            candidate_route["Station_Code"].astype(str).eq(source_code)
        ].sort_values("SN", kind="stable")
        destination_rows = candidate_route[
            candidate_route["Station_Code"].astype(str).eq(destination_code)
        ].sort_values("SN", kind="stable")
        pair = next(
            (
                (source_row, destination_row)
                for _, source_row in source_rows.iterrows()
                for _, destination_row in destination_rows.iterrows()
                if source_row["SN"] < destination_row["SN"]
            ),
            None,
        )
        if pair is None:
            continue

        source_row, destination_row = pair
        segment = route.loc[route["SN"].between(source_row["SN"], destination_row["SN"])].sort_values("SN", kind="stable")
        departure = source_row.get("Departure_Time", pd.NA)
        arrival = destination_row.get("Arrival_time", pd.NA)
        duration = None
        status = "unavailable: missing endpoint time"
        if pd.notna(departure) and pd.notna(arrival):
            try:
                start = pd.to_datetime(str(departure), format="%H:%M:%S")
                end = pd.to_datetime(str(arrival), format="%H:%M:%S")
                seconds = int((end - start).total_seconds())
                if seconds < 0:
                    seconds += 24 * 60 * 60
                hours, remainder = divmod(seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                duration = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                status = "estimated from supplied endpoint schedule times"
            except (TypeError, ValueError):
                status = "unavailable: invalid endpoint time"

        matches.append(
            {
                "Train_No": key_values[0],
                "Route_Number": key_values[1] if len(key_values) > 1 else None,
                "Start_Station": str(source_row["Station_Name"]),
                "End_Station": str(destination_row["Station_Name"]),
                "Route_Sequence": " -> ".join(segment["Station_Name"].astype(str)),
                "Departure_Time": departure if pd.notna(departure) else None,
                "Arrival_Time": arrival if pd.notna(arrival) else None,
                "Estimated_Duration": duration,
                "Duration_Status": status,
                "Station_Count": int(len(segment)),
            }
        )

    result = pd.DataFrame(matches)
    if not result.empty:
        result = result.sort_values(["Departure_Time", "Train_No"], kind="stable").reset_index(drop=True)
    return result


def _clock_seconds(value: Any) -> int | None:
    if value is None or pd.isna(value):
        return None
    try:
        parsed = datetime.strptime(str(value).strip(), "%H:%M:%S")
    except ValueError:
        return None
    return parsed.hour * 3600 + parsed.minute * 60 + parsed.second


def _elapsed_clock_seconds(start: Any, end: Any) -> int | None:
    start_seconds = _clock_seconds(start)
    end_seconds = _clock_seconds(end)
    if start_seconds is None or end_seconds is None:
        return None
    return (end_seconds - start_seconds) % (24 * 60 * 60)


def _format_clock_duration(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def find_one_transfer_routes(
    frame: pd.DataFrame, source_code: str, destination_code: str
) -> pd.DataFrame:
    """Find journeys using two distinct trains and a shared transfer station."""
    columns = [
        "Train_No",
        "Route_Number",
        "Start_Station",
        "End_Station",
        "Route_Sequence",
        "Departure_Time",
        "Arrival_Time",
        "Estimated_Duration",
        "Duration_Status",
        "Station_Count",
        "Transfer_Station",
        "Connection_Wait",
    ]
    group_columns = _group_columns(frame)
    candidate_rows = frame[
        frame["Station_Code"].astype(str).isin({source_code, destination_code})
    ]
    if candidate_rows.empty:
        return pd.DataFrame(columns=columns)

    route_indices = frame.groupby(group_columns, sort=False, dropna=False).indices
    first_legs: dict[str, list[dict[str, Any]]] = {}
    second_legs: dict[str, list[dict[str, Any]]] = {}
    for keys, _candidate_route in candidate_rows.groupby(
        group_columns, sort=False, dropna=False
    ):
        key_values = keys if isinstance(keys, tuple) else (keys,)
        route_key = keys if isinstance(keys, tuple) else (keys,)
        route = (
            frame.iloc[route_indices[route_key]]
            .sort_values("SN", kind="stable")
            .reset_index(drop=True)
        )
        station_codes = route["Station_Code"].astype(str).to_numpy()
        station_names = route["Station_Name"].astype(str).to_numpy()

        for source_index in np.flatnonzero(station_codes == source_code):
            for transfer_index in range(source_index + 1, len(route)):
                transfer_code = station_codes[transfer_index]
                if transfer_code in {source_code, destination_code}:
                    continue
                first_legs.setdefault(transfer_code, []).append(
                    {
                        "train_no": key_values[0],
                        "station_names": station_names[source_index : transfer_index + 1].tolist(),
                        "departure": route.iloc[source_index].get("Departure_Time"),
                        "transfer_arrival": route.iloc[transfer_index].get("Arrival_time"),
                        "transfer_name": station_names[transfer_index],
                    }
                )

        for destination_index in np.flatnonzero(station_codes == destination_code):
            for transfer_index in range(destination_index):
                transfer_code = station_codes[transfer_index]
                if transfer_code in {source_code, destination_code}:
                    continue
                second_legs.setdefault(transfer_code, []).append(
                    {
                        "train_no": key_values[0],
                        "station_names": station_names[transfer_index : destination_index + 1].tolist(),
                        "transfer_departure": route.iloc[transfer_index].get("Departure_Time"),
                        "arrival": route.iloc[destination_index].get("Arrival_time"),
                    }
                )

    matches: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for transfer_code in sorted(first_legs.keys() & second_legs.keys()):
        for first_leg in first_legs[transfer_code]:
            for second_leg in second_legs[transfer_code]:
                if str(first_leg["train_no"]) == str(second_leg["train_no"]):
                    continue

                first_duration = _elapsed_clock_seconds(
                    first_leg["departure"], first_leg["transfer_arrival"]
                )
                connection_wait = _elapsed_clock_seconds(
                    first_leg["transfer_arrival"], second_leg["transfer_departure"]
                )
                second_duration = _elapsed_clock_seconds(
                    second_leg["transfer_departure"], second_leg["arrival"]
                )
                total_duration = (
                    first_duration + connection_wait + second_duration
                    if first_duration is not None
                    and connection_wait is not None
                    and second_duration is not None
                    else None
                )
                route_sequence = " -> ".join(
                    first_leg["station_names"] + second_leg["station_names"][1:]
                )
                train_numbers = f"{first_leg['train_no']} + {second_leg['train_no']}"
                dedupe_key = (
                    train_numbers,
                    transfer_code,
                    route_sequence,
                    str(first_leg["departure"]),
                )
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)

                matches.append(
                    {
                        "Train_No": train_numbers,
                        "Route_Number": None,
                        "Start_Station": first_leg["station_names"][0],
                        "End_Station": second_leg["station_names"][-1],
                        "Route_Sequence": route_sequence,
                        "Departure_Time": first_leg["departure"],
                        "Arrival_Time": second_leg["arrival"],
                        "Estimated_Duration": (
                            _format_clock_duration(total_duration)
                            if total_duration is not None
                            else None
                        ),
                        "Duration_Status": (
                            "estimated from timetable clocks; service day/frequency unavailable"
                            if total_duration is not None
                            else "unavailable: missing or invalid schedule time"
                        ),
                        "Station_Count": (
                            len(first_leg["station_names"])
                            + len(second_leg["station_names"])
                            - 1
                        ),
                        "Transfer_Station": first_leg["transfer_name"],
                        "Connection_Wait": (
                            _format_clock_duration(connection_wait)
                            if connection_wait is not None
                            else None
                        ),
                        "_duration_seconds": total_duration,
                    }
                )

    matches.sort(
        key=lambda item: (
            item["_duration_seconds"] is None,
            item["_duration_seconds"] or 0,
            str(item["Departure_Time"] or ""),
            item["Train_No"],
        )
    )
    for match in matches:
        match.pop("_duration_seconds")
    return pd.DataFrame(matches, columns=columns)


def _filters_from_query(query: dict[str, list[str]]) -> dict[str, str | None]:
    def first(key: str) -> str | None:
        value = query.get(key, [None])[0]
        return value.strip() if value and value.strip() else None

    category = first("category")
    if category not in {None, "Short", "Medium", "Long"}:
        raise ValueError("category must be Short, Medium, Long, or empty.")
    return {
        "station": first("station"),
        "train_no": first("train"),
        "category": category,
        "route_number": first("route"),
    }


def dispatch(endpoint: str, query: dict[str, list[str]], frame: pd.DataFrame | None = None) -> Any:
    """Dispatch an HTTP query to the matching dashboard operation."""
    schedule = load_schedule() if frame is None else frame
    if endpoint == "health":
        return {"status": "ok", "rows": int(len(schedule)), "columns": int(len(schedule.columns))}
    if endpoint == "filters":
        return {
            "stations": _records(get_station_options(schedule)),
            "trainNumbers": sorted(schedule["Train_No"].dropna().astype(str).unique().tolist()),
            "routeNumbers": (
                sorted(schedule["Route_Number"].dropna().astype(str).unique().tolist())
                if "Route_Number" in schedule
                else []
            ),
        }
    if endpoint == "analytics":
        return build_analytics(schedule, **_filters_from_query(query))
    if endpoint == "reports":
        return build_reports(schedule, **_filters_from_query(query))
    if endpoint == "routes":
        source = query.get("source", [""])[0].strip()
        destination = query.get("destination", [""])[0].strip()
        if not source or not destination:
            raise ValueError("Select both a source and destination station.")
        if source.casefold() == destination.casefold():
            raise ValueError("Source and destination must be different stations.")
        allowed = set(schedule["Station_Code"].dropna().astype(str))
        if source not in allowed or destination not in allowed:
            raise ValueError("Choose source and destination from the supplied station list.")
        matches = find_trains_by_code(schedule, source, destination)
        journey_type = "direct"
        if matches.empty:
            matches = find_one_transfer_routes(schedule, source, destination)
            journey_type = "one-transfer" if not matches.empty else "none"
        source_names = schedule.loc[schedule["Station_Code"].astype(str).eq(source), "Station_Name"]
        destination_names = schedule.loc[schedule["Station_Code"].astype(str).eq(destination), "Station_Name"]
        return {
            "source": str(source_names.iloc[0]),
            "destination": str(destination_names.iloc[0]),
            "journeyType": journey_type,
            "matchCount": int(len(matches)),
            "matches": _records(matches),
        }
    if endpoint == "download":
        return _download_frame(schedule, query)
    raise ValueError("Unknown API endpoint.")


def _download_frame(schedule: pd.DataFrame, query: dict[str, list[str]]) -> tuple[str, str]:
    filters = _filters_from_query(query)
    filtered = _filter_schedule(schedule, **filters)
    report = query.get("report", [""])[0]
    if report == "journeys":
        data = _selected_journeys(schedule, filtered)
        filename = "journey-duration-analysis.csv"
    elif report == "stations":
        data = build_station_frequency(filtered)
        filename = "station-frequency-analysis.csv"
    elif report == "train-overview":
        data = (
            filtered.groupby(_group_columns(schedule), dropna=False, as_index=False)
            .agg(Station_Count=("SN", "size"))
            .sort_values("Station_Count", ascending=False, kind="stable")
        )
        filename = "train-route-overview.csv"
    elif report == "schedule":
        data = filtered
        filename = "filtered-schedule.csv"
    else:
        raise ValueError("Choose journeys, stations, train-overview, or schedule as the report.")
    return filename, data.to_csv(index=False)


class EndpointHandler(BaseHTTPRequestHandler):
    """Small adapter usable by Vercel's Python HTTP functions."""

    endpoint = ""

    def do_GET(self) -> None:
        try:
            parsed = urlsplit(self.path)
            result = dispatch(self.endpoint, parse_qs(parsed.query, keep_blank_values=True))
            if self.endpoint == "download":
                filename, csv_content = result
                body = csv_content.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            else:
                body = json.dumps(result, default=_safe_number, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=60, s-maxage=300")
            self.end_headers()
            self.wfile.write(body)
        except (ValueError, FileNotFoundError) as error:
            status = 400 if isinstance(error, ValueError) else 500
            body = json.dumps({"error": str(error)}).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as error:
            body = json.dumps({"error": "Analytics request failed.", "detail": str(error)}).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return dispatch("health", {})


@app.get("/api/filters")
def filters() -> dict[str, Any]:
    return dispatch("filters", {})


@app.get("/api/analytics")
def analytics(
    station: str | None = None,
    train: str | None = None,
    category: str | None = None,
    route: str | None = None,
) -> dict[str, Any]:
    return build_analytics(load_schedule(), station, train, category, route)


@app.get("/api/reports")
def reports(
    station: str | None = None,
    train: str | None = None,
    category: str | None = None,
    route: str | None = None,
) -> dict[str, Any]:
    return build_reports(load_schedule(), station, train, category, route)


@app.get("/api/routes")
def routes(source: str, destination: str) -> dict[str, Any]:
    return dispatch("routes", {"source": [source], "destination": [destination]})


@app.get("/api/download")
def download(
    report: str,
    station: str | None = None,
    train: str | None = None,
    category: str | None = None,
    route: str | None = None,
) -> Any:
    from fastapi.responses import Response

    filename, content = _download_frame(
        load_schedule(),
        {
            "report": [report],
            "station": [station or ""],
            "train": [train or ""],
            "category": [category or ""],
            "route": [route or ""],
        },
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
