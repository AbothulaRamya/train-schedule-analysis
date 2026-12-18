"""Interactive route enquiry for the verified train schedule."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from src.level4_route_enquiry import find_trains_between_stations


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "verified_schedule.csv",
    PROJECT_ROOT / "data" / "processed" / "schedule_standardized.csv",
    PROJECT_ROOT / "data" / "raw" / "Dataset1.csv",
)
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "tables"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"


def _resolve_input_path(input_path: Path | None = None) -> Path:
    """Return the first schedule CSV that exists in the project folders."""
    if input_path is not None:
        return input_path
    for candidate in DEFAULT_INPUT_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("No schedule dataset was found in the expected project folders.")


def find_route_matches(stations: pd.DataFrame, start_station: str, end_station: str, limit: int | None = None) -> pd.DataFrame:
    """Return the ordered route matches between the two stations."""
    if start_station is None or end_station is None:
        raise ValueError("Both start_station and end_station are required.")
    return find_trains_between_stations(stations, start_station, end_station, limit=limit)


def render_level6_report(start_station: str, end_station: str, matches: pd.DataFrame) -> str:
    """Write a human-friendly route enquiry summary."""
    if matches.empty:
        return (
            "# Level 6: Interactive Route Enquiry\n\n"
            f"No trains were found from {start_station} to {end_station}.\n"
        )

    lines = [
        "# Level 6: Interactive Route Enquiry",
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


def run_level6(
    input_path: Path | None = None,
    output_dir: Path = DEFAULT_OUTPUT,
    report_dir: Path = DEFAULT_REPORTS,
    start_station: str | None = None,
    end_station: str | None = None,
    limit: int = 10,
    interactive: bool = False,
) -> dict[str, Any]:
    """Run the route enquiry system either directly or through an interactive prompt."""
    if interactive:
        start_station = input("Enter starting station: ").strip() or start_station
        end_station = input("Enter destination station: ").strip() or end_station
        raw_limit = input("How many matches to show? [10]: ").strip()
        if raw_limit:
            try:
                limit = int(raw_limit)
            except ValueError:
                limit = 10

    if start_station is None or end_station is None:
        raise ValueError("Both start_station and end_station are required.")

    resolved_input = _resolve_input_path(input_path)
    schedule = pd.read_csv(resolved_input)
    matches = find_route_matches(schedule, start_station, end_station, limit=limit)

    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    matches_output = output_dir / "level6_route_matches.csv"
    report_output = report_dir / "level6_route_enquiry.md"
    matches.to_csv(matches_output, index=False)
    report_output.write_text(render_level6_report(start_station, end_station, matches), encoding="utf-8")

    return {
        "source_file": str(resolved_input),
        "start_station": start_station,
        "end_station": end_station,
        "matches_found": int(len(matches)),
        "matches_file": str(matches_output),
        "report_file": str(report_output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive route enquiry system for train journeys.")
    parser.add_argument("--input", type=Path, default=None, help="CSV file with the train schedule")
    parser.add_argument("--start", dest="start_station", default=None, help="Starting station")
    parser.add_argument("--end", dest="end_station", default=None, help="Destination station")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Directory for route match CSV output")
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS, help="Directory for enquiry report output")
    parser.add_argument("--limit", type=int, default=10, help="Maximum number of matches to display")
    args = parser.parse_args()

    if args.start_station is None or args.end_station is None:
        print("Interactive enquiry mode")
        summary = run_level6(
            input_path=args.input,
            output_dir=args.output,
            report_dir=args.reports,
            start_station=None,
            end_station=None,
            limit=args.limit,
            interactive=True,
        )
    else:
        summary = run_level6(
            input_path=args.input,
            output_dir=args.output,
            report_dir=args.reports,
            start_station=args.start_station,
            end_station=args.end_station,
            limit=args.limit,
            interactive=False,
        )

    print("Route enquiry complete")
    print(f"Start: {summary['start_station']}")
    print(f"End: {summary['end_station']}")
    print(f"Matches found: {summary['matches_found']}")
    print(f"Matches file: {summary['matches_file']}")
    print(f"Report file: {summary['report_file']}")


if __name__ == "__main__":
    main()
