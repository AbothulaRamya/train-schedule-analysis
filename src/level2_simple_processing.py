"""Standardize schedule times and create Level 2 route summaries."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
DEFAULT_PROCESSED = PROJECT_ROOT / "data" / "processed"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
TIME_COLUMNS = ("Arrival_time", "Departure_Time")
REQUIRED_COLUMNS = {
    "Train_No",
    "SN",
    "Station_Code",
    "Station_Name",
    "Distance",
    *TIME_COLUMNS,
}
SECONDS_PER_DAY = 24 * 60 * 60


def standardize_schedule_times(stations: pd.DataFrame) -> pd.DataFrame:
    """Validate time strings and return a copy formatted consistently."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Dataset is missing required columns: {missing}")

    standardized = stations.copy()
    for column in TIME_COLUMNS:
        parsed = pd.to_datetime(
            standardized[column].astype("string"),
            format="%H:%M:%S",
            errors="coerce",
        )
        invalid = parsed.isna()
        if invalid.any():
            raise ValueError(
                f"{column} contains {int(invalid.sum())} missing or invalid time value(s)."
            )
        standardized[column] = parsed.dt.strftime("%H:%M:%S")
    return standardized


def _seconds_since_midnight(value: str) -> int:
    """Convert a validated HH:MM:SS value to seconds since midnight."""
    hours, minutes, seconds = (int(part) for part in value.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _route_event_times(route: pd.DataFrame) -> list[str]:
    """Select departure/arrival events that define the complete journey."""
    ordered = route.sort_values("SN", kind="stable")
    records = list(ordered.itertuples(index=False))
    events = [records[0].Departure_Time]
    for record in records[1:-1]:
        events.extend([record.Arrival_time, record.Departure_Time])
    events.append(records[-1].Arrival_time)
    return events


def calculate_route_duration(route: pd.DataFrame) -> tuple[int, int]:
    """Return journey duration seconds and clock rollovers for one train route."""
    ordered = route.sort_values("SN", kind="stable")
    if len(ordered) < 2:
        raise ValueError("A train route must contain at least two station records.")

    event_seconds = [_seconds_since_midnight(value) for value in _route_event_times(ordered)]
    elapsed_seconds = [event_seconds[0]]
    day_offset = 0
    rollover_count = 0
    previous_clock_time = event_seconds[0]
    for clock_time in event_seconds[1:]:
        if clock_time < previous_clock_time:
            day_offset += SECONDS_PER_DAY
            rollover_count += 1
        elapsed_seconds.append(clock_time + day_offset)
        previous_clock_time = clock_time

    return elapsed_seconds[-1] - elapsed_seconds[0], rollover_count


def _format_duration(total_seconds: int) -> str:
    """Format elapsed seconds as unbounded hours plus minutes and seconds."""
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def build_route_summary(stations: pd.DataFrame) -> pd.DataFrame:
    """Create one route row with its elapsed time and source-unit distance."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Dataset is missing required columns: {missing}")
    if stations.duplicated(["Train_No", "SN"]).any():
        raise ValueError("Each (Train_No, SN) pair must be unique to define station order.")

    route_rows: list[dict[str, Any]] = []
    for train_no, route in stations.groupby("Train_No", sort=True):
        ordered = route.sort_values("SN", kind="stable")
        if len(ordered) < 2:
            raise ValueError(f"Train {train_no} has fewer than two station records.")
        duration_seconds, rollover_count = calculate_route_duration(ordered)
        start = ordered.iloc[0]
        end = ordered.iloc[-1]
        distance = float(end["Distance"]) - float(start["Distance"])
        if distance < 0:
            raise ValueError(f"Train {train_no} has a decreasing endpoint distance.")
        route_rows.append(
            {
                "Train_No": train_no,
                "Starting_Station": start["Station_Name"],
                "Ending_Station": end["Station_Name"],
                "Departure_Time": start["Departure_Time"],
                "Arrival_Time": end["Arrival_time"],
                "Journey_Duration": _format_duration(duration_seconds),
                "Journey_Duration_Hours": round(duration_seconds / 3600, 4),
                "Route_Distance": distance,
                "Stop_Count": len(ordered) - 2,
                "Clock_Rollovers": rollover_count,
                "Terminal_Arrival_Is_00_00": end["Arrival_time"] == "00:00:00",
            }
        )
    return pd.DataFrame(route_rows)


def classify_route_lengths(
    routes: pd.DataFrame,
) -> tuple[pd.DataFrame, float, float]:
    """Classify route distance into data-driven lower, middle, and upper thirds."""
    if routes.empty or "Route_Distance" not in routes:
        raise ValueError("Routes must contain at least one Route_Distance value.")
    lower_cutoff = float(routes["Route_Distance"].quantile(1 / 3))
    upper_cutoff = float(routes["Route_Distance"].quantile(2 / 3))
    if lower_cutoff >= upper_cutoff:
        raise ValueError("Distance tercile cutoffs are not distinct; route types are ambiguous.")

    classified = routes.copy()
    classified["Route_Type"] = "Long"
    classified.loc[classified["Route_Distance"] <= upper_cutoff, "Route_Type"] = "Medium"
    classified.loc[classified["Route_Distance"] <= lower_cutoff, "Route_Type"] = "Short"
    return classified, lower_cutoff, upper_cutoff


def build_station_frequency(stations: pd.DataFrame) -> pd.DataFrame:
    """Count distinct train numbers that call at each station code/name."""
    required = {"Train_No", "Station_Code", "Station_Name"}.difference(stations.columns)
    if required:
        missing = ", ".join(sorted(required))
        raise ValueError(f"Dataset is missing required columns: {missing}")
    return (
        stations.groupby(["Station_Code", "Station_Name"], as_index=False)
        .agg(Train_Frequency=("Train_No", "nunique"))
        .sort_values(
            ["Train_Frequency", "Station_Name", "Station_Code"],
            ascending=[False, True, True],
            kind="stable",
        )
        .reset_index(drop=True)
    )


def render_level2_report(
    raw: pd.DataFrame,
    routes: pd.DataFrame,
    station_frequency: pd.DataFrame,
    lower_cutoff: float,
    upper_cutoff: float,
) -> str:
    """Summarize Level 2 processing choices and actual results."""
    ordered = raw.sort_values(["Train_No", "SN"], kind="stable")
    final_rows = ordered.groupby("Train_No", sort=False).tail(1)
    boundary_zero_count = int(final_rows["Arrival_time"].eq("00:00:00").sum())
    route_counts = routes["Route_Type"].value_counts().reindex(
        ["Short", "Medium", "Long"], fill_value=0
    )
    busiest_lines = "\n".join(
        f"- {row.Station_Name} ({row.Station_Code}): {row.Train_Frequency:,} trains"
        for row in station_frequency.head(5).itertuples(index=False)
    )
    route_type_lines = "\n".join(
        f"- {route_type}: {int(count):,} trains"
        for route_type, count in route_counts.items()
    )
    max_duration = routes.loc[routes["Journey_Duration_Hours"].idxmax()]
    return f"""# Level 2: Simple Data Processing

## Results

- Station schedule rows standardized: {len(raw):,}
- Train routes summarized: {len(routes):,}
- Distinct station code/name pairs: {len(station_frequency):,}
- Routes with an endpoint arrival of `00:00:00`: {boundary_zero_count:,}
- Longest computed schedule duration: train {max_duration['Train_No']} at {max_duration['Journey_Duration']}.

## Time handling

- Both schedule fields were validated and written in `HH:MM:SS` format; missing or invalid values stop the run rather than being silently filled.
- Duration starts at the first station's departure and ends at the last station's arrival. First-station arrival and last-station departure are excluded.
- Events are processed in `SN` order. A clock value lower than the preceding event advances the service-day counter by 24 hours, allowing midnight crossings and journeys longer than 24 hours.
- Intermediate `00:00:00` values are treated as midnight. This is supported by examples with a preceding time near 23:xx and following times after midnight, but the file has no missing-time flag.
- {boundary_zero_count:,} final-station arrivals are `00:00:00`; their meaning is uncertain, so the supplied time was used without correction and these routes are flagged in the route table.

## Route length categories

No fixed short/medium/long thresholds were supplied. Categories therefore use the one-third and two-thirds quantiles of endpoint route distance, which yields relative lower, middle, and upper thirds for this dataset. The distance unit is not specified in the source.

- Short: distance <= {lower_cutoff:g} source units
- Medium: distance > {lower_cutoff:g} and <= {upper_cutoff:g} source units
- Long: distance > {upper_cutoff:g} source units

{route_type_lines}

## Highest station frequencies

Frequency is the number of distinct `Train_No` values recorded at a station code/name pair.

{busiest_lines}

The original raw CSV is unchanged. The output is schedule-derived, not live railway information.
"""


def run_level2(
    input_path: Path = DEFAULT_INPUT,
    processed_dir: Path = DEFAULT_PROCESSED,
    table_dir: Path = DEFAULT_TABLES,
    report_dir: Path = DEFAULT_REPORTS,
) -> dict[str, Any]:
    """Run Level 2 and save the standardized schedule and summary tables."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")

    raw = pd.read_csv(input_path)
    standardized = standardize_schedule_times(raw)
    routes = build_route_summary(standardized)
    routes, lower_cutoff, upper_cutoff = classify_route_lengths(routes)
    station_frequency = build_station_frequency(standardized)

    processed_dir.mkdir(parents=True, exist_ok=True)
    table_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    standardized.to_csv(processed_dir / "schedule_standardized.csv", index=False)
    routes.to_csv(table_dir / "level2_route_summary.csv", index=False)
    station_frequency.to_csv(table_dir / "level2_station_frequency.csv", index=False)
    (report_dir / "level2_summary.md").write_text(
        render_level2_report(raw, routes, station_frequency, lower_cutoff, upper_cutoff),
        encoding="utf-8",
    )
    return {
        "station_rows": len(standardized),
        "train_routes": len(routes),
        "station_count": len(station_frequency),
        "route_type_counts": routes["Route_Type"].value_counts().to_dict(),
        "lower_distance_cutoff": lower_cutoff,
        "upper_distance_cutoff": upper_cutoff,
        "terminal_arrival_zero_count": int(routes["Terminal_Arrival_Is_00_00"].sum()),
        "maximum_duration": str(
            routes.loc[routes["Journey_Duration_Hours"].idxmax(), "Journey_Duration"]
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Level 2 schedule processing.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Source CSV path")
    parser.add_argument(
        "--processed", type=Path, default=DEFAULT_PROCESSED, help="Processed data directory"
    )
    parser.add_argument(
        "--tables", type=Path, default=DEFAULT_TABLES, help="Output directory for CSV tables"
    )
    parser.add_argument(
        "--reports", type=Path, default=DEFAULT_REPORTS, help="Output directory for reports"
    )
    args = parser.parse_args()
    summary = run_level2(args.input, args.processed, args.tables, args.reports)

    print("Level 2 complete")
    print(f"Station rows standardized: {summary['station_rows']:,}")
    print(f"Train routes: {summary['train_routes']:,}")
    print(f"Station pairs counted: {summary['station_count']:,}")
    print(f"Route types: {summary['route_type_counts']}")
    print(
        "Distance cutoffs: "
        f"short <= {summary['lower_distance_cutoff']:g}; "
        f"medium <= {summary['upper_distance_cutoff']:g}; long above"
    )
    print(f"Endpoint arrival values of 00:00:00: {summary['terminal_arrival_zero_count']}")
    print(f"Longest computed duration: {summary['maximum_duration']}")
    print(f"Processed schedule: {args.processed / 'schedule_standardized.csv'}")
    print(f"Tables: {args.tables}")
    print(f"Report: {args.reports / 'level2_summary.md'}")


if __name__ == "__main__":
    main()