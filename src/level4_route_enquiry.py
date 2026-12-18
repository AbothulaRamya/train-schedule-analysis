"""Interactive route enquiry for the verified train schedule dataset."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "verified_schedule.csv",
    PROJECT_ROOT / "data" / "processed" / "schedule_standardized.csv",
    PROJECT_ROOT / "data" / "raw" / "Dataset1.csv",
)
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "tables"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
REQUIRED_COLUMNS = {"Train_No", "Station_Name", "SN"}


def _normalize_station(value: Any) -> str:
    """Normalize station labels by trimming whitespace and making them case-insensitive."""
    return " ".join(str(value).strip().split()).casefold()


def _resolve_input_path(input_path: Path | None = None) -> Path:
    """Return the first real schedule file from the project defaults, or the provided path."""
    if input_path is not None:
        return input_path
    for candidate in DEFAULT_INPUT_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "No schedule dataset was found in data/processed or data/raw. "
        "Run the earlier pipeline stages first."
    )


def build_station_lookup(stations: pd.DataFrame) -> dict[str, list[int]]:
    """Return a map of normalized station names to train numbers that visit them."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Dataset is missing required columns: {missing}")

    lookup: dict[str, list[Any]] = {}
    for train_no, route in stations.groupby("Train_No", sort=False):
        ordered = route.sort_values("SN", kind="stable")
        for station_name in ordered["Station_Name"].dropna().astype(str):
            key = _normalize_station(station_name)
            lookup.setdefault(key, [])
            if train_no not in lookup[key]:
                lookup[key].append(train_no)
    return {key: sorted(set(values)) for key, values in lookup.items()}


def find_trains_between_stations(
    stations: pd.DataFrame,
    start_station: str,
    end_station: str,
    limit: int | None = None,
) -> pd.DataFrame:
    """List each train whose route includes start and end stations in order."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Dataset is missing required columns: {missing}")

    start_key = _normalize_station(start_station)
    end_key = _normalize_station(end_station)
    if not start_key or not end_key:
        raise ValueError("Both start_station and end_station are required.")
    if start_key == end_key:
        return pd.DataFrame(
            columns=[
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
            ]
        )

    matches: list[dict[str, Any]] = []
    group_columns = ["Train_No"]
    if "Route_Number" in stations.columns:
        group_columns.append("Route_Number")
    for group_key, route in stations.groupby(group_columns, sort=False, dropna=False):
        keys = group_key if isinstance(group_key, tuple) else (group_key,)
        train_no = keys[0]
        route_number = keys[1] if len(keys) > 1 else None
        ordered_route = route.sort_values("SN", kind="stable").copy()
        ordered_route["_norm_station"] = ordered_route["Station_Name"].map(_normalize_station)
        station_names = ordered_route["Station_Name"].astype(str).tolist()
        norm_names = ordered_route["_norm_station"].tolist()

        try:
            start_index = norm_names.index(start_key)
            end_index = norm_names.index(end_key)
        except ValueError:
            continue

        if start_index > end_index:
            continue

        route_sequence = " -> ".join(station_names[start_index : end_index + 1])
        departure_value = ordered_route.iloc[start_index].get("Departure_Time", pd.NA)
        arrival_value = ordered_route.iloc[end_index].get("Arrival_time", pd.NA)
        departure_time = departure_value if pd.notna(departure_value) and str(departure_value).strip() else pd.NA
        arrival_time = arrival_value if pd.notna(arrival_value) and str(arrival_value).strip() else pd.NA
        duration = pd.NA
        duration_status = "unavailable: missing endpoint time"
        if pd.notna(departure_time) and pd.notna(arrival_time):
            try:
                start_clock = datetime.strptime(str(departure_time), "%H:%M:%S")
                end_clock = datetime.strptime(str(arrival_time), "%H:%M:%S")
                seconds = int((end_clock - start_clock).total_seconds())
                if seconds < 0:
                    seconds += 24 * 60 * 60
                hours, remainder = divmod(seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                duration = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                duration_status = "estimated from supplied endpoint schedule times"
            except ValueError:
                duration_status = "unavailable: invalid endpoint time"
        matches.append(
            {
                "Train_No": train_no,
                "Route_Number": route_number,
                "Start_Station": ordered_route.iloc[start_index]["Station_Name"],
                "End_Station": ordered_route.iloc[end_index]["Station_Name"],
                "Route_Sequence": route_sequence,
                "Departure_Time": departure_time,
                "Arrival_Time": arrival_time,
                "Estimated_Duration": duration,
                "Duration_Status": duration_status,
                "Station_Count": end_index - start_index + 1,
            }
        )

    result = pd.DataFrame(matches, columns=[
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
    ])
    if result.empty:
        return result
    result = result.sort_values(["Departure_Time", "Train_No"], kind="stable").reset_index(drop=True)
    if limit is not None:
        result = result.head(limit)
    return result


def render_level4_report(
    start_station: str,
    end_station: str,
    matches: pd.DataFrame,
) -> str:
    """Build a readable markdown route-enquiry summary."""
    if matches.empty:
        return (
            f"# Level 4: Route Enquiry\n\n"
            f"No trains were found for the journey from {start_station} to {end_station}.\n"
        )

    lines = [
        "# Level 4: Route Enquiry",
        "",
        f"## Query: {start_station} -> {end_station}",
        "",
        f"- Matching trains: {len(matches):,}",
        "",
        "| Train_No | Departure_Time | Arrival_Time | Route_Sequence |",
        "| --- | --- | --- | --- |",
    ]
    for row in matches.itertuples(index=False):
        lines.append(
            f"| {row.Train_No} | {row.Departure_Time} | {row.Arrival_Time} | {row.Route_Sequence} |"
        )
    return "\n".join(lines) + "\n"


def run_level4(
    input_path: Path | None = None,
    output_dir: Path = DEFAULT_OUTPUT,
    report_dir: Path = DEFAULT_REPORTS,
    start_station: str | None = None,
    end_station: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Load the verified schedule and search for trains between two passenger stations."""
    resolved_input = _resolve_input_path(input_path)
    if start_station is None or end_station is None:
        raise ValueError("Both start_station and end_station are required.")

    schedule = pd.read_csv(resolved_input)
    matches = find_trains_between_stations(schedule, start_station, end_station, limit=limit)

    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    matches_output = output_dir / "level4_route_matches.csv"
    report_output = report_dir / "level4_route_enquiry.md"
    matches.to_csv(matches_output, index=False)
    report_output.write_text(render_level4_report(start_station, end_station, matches), encoding="utf-8")

    return {
        "source_file": str(resolved_input),
        "start_station": start_station,
        "end_station": end_station,
        "matches_found": int(len(matches)),
        "matches_file": str(matches_output),
        "report_file": str(report_output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the verified rail schedule for station-to-station journeys.")
    parser.add_argument("--input", type=Path, default=None, help="CSV file with the train schedule data")
    parser.add_argument("--start", dest="start_station", required=True, help="Starting station")
    parser.add_argument("--end", dest="end_station", required=True, help="Destination station")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Directory for the route match table")
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS, help="Directory for the enquiry report")
    parser.add_argument("--limit", type=int, default=10, help="Maximum number of route matches to include")
    args = parser.parse_args()

    summary = run_level4(
        input_path=args.input,
        output_dir=args.output,
        report_dir=args.reports,
        start_station=args.start_station,
        end_station=args.end_station,
        limit=args.limit,
    )
    print("Route enquiry complete")
    print(f"Start: {summary['start_station']}")
    print(f"End: {summary['end_station']}")
    print(f"Matches found: {summary['matches_found']}")
    print(f"Matches file: {summary['matches_file']}")
    print(f"Report file: {summary['report_file']}")


if __name__ == "__main__":
    main()
