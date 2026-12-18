"""Interactive station-to-station train enquiry for the Level 6 capstone."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from src.level4_route_enquiry import find_trains_between_stations


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "tables" / "level6"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"


def get_station_options(schedule: pd.DataFrame) -> pd.DataFrame:
    """Return unique station code/name choices for searchable UI controls."""
    required = {"Station_Code", "Station_Name"}.difference(schedule.columns)
    if required:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(required))}")
    return (
        schedule[["Station_Code", "Station_Name"]]
        .dropna()
        .drop_duplicates()
        .sort_values(["Station_Name", "Station_Code"], kind="stable")
        .reset_index(drop=True)
    )


def find_direct_trains(
    schedule: pd.DataFrame,
    source_station: str,
    destination_station: str,
    limit: int | None = None,
) -> pd.DataFrame:
    """Find trains visiting the source before the destination within the same route group."""
    return find_trains_between_stations(schedule, source_station, destination_station, limit=limit)


def render_enquiry_report(source: str, destination: str, matches: pd.DataFrame) -> str:
    """Render route results while clearly identifying unavailable schedule times."""
    if matches.empty:
        result_text = f"No direct train was found from {source} to {destination}."
    else:
        lines = [
            "| Train_No | Route_Number | Source | Destination | Departure | Arrival | Estimated duration |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for row in matches.itertuples(index=False):
            lines.append(
                f"| {row.Train_No} | {row.Route_Number} | {row.Start_Station} | {row.End_Station} | "
                f"{row.Departure_Time if pd.notna(row.Departure_Time) else 'Unavailable'} | "
                f"{row.Arrival_Time if pd.notna(row.Arrival_Time) else 'Unavailable'} | "
                f"{row.Estimated_Duration if pd.notna(row.Estimated_Duration) else 'Unavailable'} |"
            )
        result_text = "\n".join(lines)
    return f"""# Level 6: Interactive Route-Based Train Enquiry

## Search

- Source station: {source}
- Destination station: {destination}

## Results

{result_text}

Results use the supplied schedule only and do not represent real-time railway information. Estimated durations are shown only when both endpoint times are valid.
"""


def run_enquiry(
    source_station: str,
    destination_station: str,
    input_path: Path = DEFAULT_INPUT,
    output_dir: Path = DEFAULT_OUTPUT,
    report_dir: Path = DEFAULT_REPORTS,
    limit: int | None = None,
) -> dict[str, Any]:
    """Load cleaned schedule data, search direct services, and save enquiry results."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")
    schedule = pd.read_csv(input_path)
    matches = find_direct_trains(schedule, source_station, destination_station, limit=limit)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    matches_path = output_dir / "level6_train_enquiry.csv"
    report_path = report_dir / "level6_train_enquiry.md"
    matches.to_csv(matches_path, index=False)
    report_path.write_text(render_enquiry_report(source_station, destination_station, matches), encoding="utf-8")
    return {
        "source_station": source_station,
        "destination_station": destination_station,
        "matches_found": len(matches),
        "matches": matches,
        "matches_file": str(matches_path),
        "report_file": str(report_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the cleaned timetable for direct train connections.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--source", default=None, help="Source station name")
    parser.add_argument("--destination", default=None, help="Destination station name")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    source = args.source or input("Source station: ").strip()
    destination = args.destination or input("Destination station: ").strip()
    result = run_enquiry(source, destination, input_path=args.input, limit=args.limit)
    print(f"Direct train matches: {result['matches_found']}")
    if result["matches_found"]:
        print(result["matches"].to_string(index=False))
    else:
        print(f"No direct train was found from {source} to {destination}.")
    print(f"Results: {result['matches_file']}")
    print(f"Report: {result['report_file']}")


if __name__ == "__main__":
    main()