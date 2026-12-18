"""Standardize schedule times and summarize journey durations for Level 2."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
DEFAULT_PROCESSED = PROJECT_ROOT / "data" / "processed"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables" / "level2"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
TIME_COLUMNS = ("Arrival_time", "Departure_Time")
SHORT_MAX_HOURS = 4.0
MEDIUM_MAX_HOURS = 12.0
REQUIRED_COLUMNS = {
    "Train_No",
    "SN",
    "Station_Code",
    "Station_Name",
    *TIME_COLUMNS,
}


def standardize_schedule_times(stations: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalize valid clock values and return an audit of missing/invalid source values."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing_columns))}")

    standardized = stations.copy()
    audit_rows: list[dict[str, Any]] = []
    for column in TIME_COLUMNS:
        original_column = f"{column}_original"
        standardized[original_column] = stations[column]
        normalized: list[object] = []
        for index, value in stations[column].items():
            text = "" if pd.isna(value) else str(value).strip()
            if not text:
                normalized.append(pd.NA)
                audit_rows.append({"row_index": index, "column": column, "original_value": value, "issue": "missing"})
                continue
            try:
                normalized.append(datetime.strptime(text, "%H:%M:%S").strftime("%H:%M:%S"))
            except ValueError:
                normalized.append(pd.NA)
                audit_rows.append({"row_index": index, "column": column, "original_value": value, "issue": "invalid"})
        standardized[column] = pd.Series(normalized, index=stations.index, dtype="string")
    return standardized, pd.DataFrame(audit_rows, columns=["row_index", "column", "original_value", "issue"])


def _route_group_columns(stations: pd.DataFrame) -> list[str]:
    """Use Route_Number with Train_No when supplied, avoiding cross-route mixing."""
    columns = ["Train_No"]
    if "Route_Number" in stations.columns:
        columns.append("Route_Number")
    return columns


def _seconds_since_midnight(value: str) -> int:
    parsed = datetime.strptime(value, "%H:%M:%S")
    return parsed.hour * 3600 + parsed.minute * 60 + parsed.second


def build_journey_duration_summary(stations: pd.DataFrame) -> pd.DataFrame:
    """Calculate endpoint journey durations for each train and available route number."""
    required = {"Train_No", "SN", "Arrival_time", "Departure_Time"}.difference(stations.columns)
    if required:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(required))}")
    group_columns = _route_group_columns(stations)
    if stations.duplicated(group_columns + ["SN"]).any():
        raise ValueError("Each train/route and SN combination must be unique to define station order.")

    rows: list[dict[str, Any]] = []
    for keys, route in stations.groupby(group_columns, sort=True, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        ordered = route.sort_values("SN", kind="stable")
        first = ordered.iloc[0]
        last = ordered.iloc[-1]
        result: dict[str, Any] = {column: value for column, value in zip(group_columns, keys)}
        result.update(
            {
                "Starting_Station": first.get("Station_Name", ""),
                "Ending_Station": last.get("Station_Name", ""),
                "Departure_Time": first["Departure_Time"],
                "Arrival_Time": last["Arrival_time"],
                "Station_Record_Count": int(len(ordered)),
                "Duration_Hours": pd.NA,
                "Journey_Duration": pd.NA,
                "Duration_Status": "calculated",
            }
        )
        if len(ordered) < 2:
            result["Duration_Status"] = "fewer than two schedule records"
        elif pd.isna(first["Departure_Time"]) or pd.isna(last["Arrival_time"]):
            result["Duration_Status"] = "missing endpoint schedule time"
        else:
            try:
                start_seconds = _seconds_since_midnight(str(first["Departure_Time"]))
                end_seconds = _seconds_since_midnight(str(last["Arrival_time"]))
                if end_seconds < start_seconds:
                    end_seconds += 24 * 60 * 60
                duration = end_seconds - start_seconds
                result["Duration_Hours"] = round(duration / 3600, 4)
                hours, remainder = divmod(duration, 3600)
                minutes, seconds = divmod(remainder, 60)
                result["Journey_Duration"] = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            except ValueError:
                result["Duration_Status"] = "invalid endpoint schedule time"
        rows.append(result)
    return pd.DataFrame(rows)


def classify_duration_categories(
    journeys: pd.DataFrame,
    short_max_hours: float = SHORT_MAX_HOURS,
    medium_max_hours: float = MEDIUM_MAX_HOURS,
) -> pd.DataFrame:
    """Add configurable analyst-defined duration categories; these are not official classes."""
    if short_max_hours <= 0 or medium_max_hours <= short_max_hours:
        raise ValueError("Duration thresholds must satisfy 0 < short_max_hours < medium_max_hours.")
    classified = journeys.copy()
    duration = pd.to_numeric(classified["Duration_Hours"], errors="coerce")
    classified["Duration_Category"] = pd.Series(pd.NA, index=classified.index, dtype="string")
    classified.loc[duration.le(short_max_hours), "Duration_Category"] = "Short"
    classified.loc[duration.gt(short_max_hours) & duration.le(medium_max_hours), "Duration_Category"] = "Medium"
    classified.loc[duration.gt(medium_max_hours), "Duration_Category"] = "Long"
    return classified


def build_station_frequency(stations: pd.DataFrame) -> pd.DataFrame:
    """Count distinct train numbers at each station code/name pair."""
    required = {"Train_No", "Station_Code", "Station_Name"}.difference(stations.columns)
    if required:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(required))}")
    return (
        stations.groupby(["Station_Code", "Station_Name"], as_index=False)
        .agg(Train_Frequency=("Train_No", "nunique"))
        .sort_values(["Train_Frequency", "Station_Name", "Station_Code"], ascending=[False, True, True], kind="stable")
        .reset_index(drop=True)
    )


def render_level2_report(
    journeys: pd.DataFrame,
    station_frequency: pd.DataFrame,
    invalid_times: pd.DataFrame,
    short_max_hours: float,
    medium_max_hours: float,
) -> str:
    """Create a report describing duration assumptions and calculated results."""
    counts = journeys["Duration_Category"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    busiest = "\n".join(
        f"- {row.Station_Name} ({row.Station_Code}): {row.Train_Frequency:,} distinct trains"
        for row in station_frequency.head(10).itertuples(index=False)
    )
    return f"""# Level 2: Simple Data Processing

## Results

- Train/route groups: {len(journeys):,}
- Durations calculated: {int(journeys['Duration_Hours'].notna().sum()):,}
- Groups without a reliable duration: {int(journeys['Duration_Hours'].isna().sum()):,}
- Missing or invalid time cells: {len(invalid_times):,}
- Short (at most {short_max_hours:g} hours): {int(counts['Short']):,}
- Medium (over {short_max_hours:g} and at most {medium_max_hours:g} hours): {int(counts['Medium']):,}
- Long (over {medium_max_hours:g} hours): {int(counts['Long']):,}

## Assumptions

- Journey duration uses the first station's departure and final station's arrival in ascending `SN` order. If the end clock time is earlier than the start, one midnight rollover is applied.
- `Route_Number` is included in the group key when present. In this source it is constant at 1, so `Train_No` identifies the observed groups.
- Duration categories use configurable analyst-selected thresholds of {short_max_hours:g} and {medium_max_hours:g} hours; these are not official railway classifications.
- Original arrival and departure values are retained in the standardized schedule. Missing or invalid endpoint values are not invented and make that group's duration unavailable.

## Busiest stations

Frequency is the number of distinct `Train_No` values at each station code/name pair.

{busiest}

The original CSV is unchanged. Results are derived from the supplied schedule and are not live railway information.
"""


def run_level2(
    input_path: Path = DEFAULT_INPUT,
    processed_dir: Path = DEFAULT_PROCESSED,
    table_dir: Path = DEFAULT_TABLES,
    report_dir: Path = DEFAULT_REPORTS,
    short_max_hours: float = SHORT_MAX_HOURS,
    medium_max_hours: float = MEDIUM_MAX_HOURS,
) -> dict[str, Any]:
    """Run Level 2 and save standardized records, journey summaries, and frequency tables."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")
    raw = pd.read_csv(input_path)
    standardized, time_issues = standardize_schedule_times(raw)
    journeys = classify_duration_categories(
        build_journey_duration_summary(standardized), short_max_hours, medium_max_hours
    )
    frequency = build_station_frequency(standardized)

    for directory in (processed_dir, table_dir, report_dir):
        directory.mkdir(parents=True, exist_ok=True)
    standardized.to_csv(processed_dir / "schedule_standardized.csv", index=False)
    time_issues.to_csv(table_dir / "level2_time_issues.csv", index=False)
    journeys.to_csv(table_dir / "level2_journey_duration.csv", index=False)
    frequency.to_csv(table_dir / "level2_station_frequency.csv", index=False)
    (report_dir / "level2_summary.md").write_text(
        render_level2_report(journeys, frequency, time_issues, short_max_hours, medium_max_hours),
        encoding="utf-8",
    )
    return {
        "station_rows": len(standardized),
        "journey_groups": len(journeys),
        "durations_calculated": int(journeys["Duration_Hours"].notna().sum()),
        "time_issues": len(time_issues),
        "route_type_counts": journeys["Duration_Category"].value_counts().to_dict(),
        "journeys_file": str(table_dir / "level2_journey_duration.csv"),
        "station_frequency_file": str(table_dir / "level2_station_frequency.csv"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Level 2 schedule processing.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--processed", type=Path, default=DEFAULT_PROCESSED)
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument("--short-max-hours", type=float, default=SHORT_MAX_HOURS)
    parser.add_argument("--medium-max-hours", type=float, default=MEDIUM_MAX_HOURS)
    args = parser.parse_args()
    result = run_level2(
        args.input,
        args.processed,
        args.tables,
        args.reports,
        args.short_max_hours,
        args.medium_max_hours,
    )
    print("Level 2 complete")
    print(f"Schedule records: {result['station_rows']:,}")
    print(f"Train/route groups: {result['journey_groups']:,}")
    print(f"Durations calculated: {result['durations_calculated']:,}")
    print(f"Missing/invalid time cells: {result['time_issues']:,}")
    print(f"Duration categories: {result['route_type_counts']}")
    print(f"Journey table: {result['journeys_file']}")
    print(f"Station frequency table: {result['station_frequency_file']}")


if __name__ == "__main__":
    main()