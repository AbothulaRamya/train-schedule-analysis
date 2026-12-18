"""Create the Level 1 train and route overview from the raw schedule CSV."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables" / "level1"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
REQUIRED_COLUMNS = {"Train_No", "SN", "Station_Name"}


def build_train_overview(stations: pd.DataFrame) -> pd.DataFrame:
    """Return one row per train, ordered by the supplied station sequence."""
    missing_columns = REQUIRED_COLUMNS.difference(stations.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Dataset is missing required columns: {missing}")
    if stations.empty:
        raise ValueError("Dataset contains no station records.")
    if stations[["Train_No", "SN", "Station_Name"]].isna().any().any():
        raise ValueError("Train_No, SN, and Station_Name must not contain missing values.")
    if stations.duplicated(["Train_No", "SN"]).any():
        raise ValueError("Each (Train_No, SN) pair must be unique to define station order.")

    ordered = stations.sort_values(["Train_No", "SN"], kind="stable")
    overview = (
        ordered.groupby("Train_No", sort=True, as_index=False)
        .agg(
            Starting_Station=("Station_Name", "first"),
            Ending_Station=("Station_Name", "last"),
            Station_Count=("Station_Name", "size"),
        )
    )
    if (overview["Station_Count"] < 2).any():
        raise ValueError("Every train must have at least a starting and ending station.")

    overview["Stop_Count"] = overview["Station_Count"] - 2
    return overview[
        [
            "Train_No",
            "Starting_Station",
            "Ending_Station",
            "Station_Count",
            "Stop_Count",
        ]
    ]


def summarize_level1(
    stations: pd.DataFrame, overview: pd.DataFrame
) -> dict[str, Any]:
    """Collect the dataset overview and all minimum/maximum-stop train IDs."""
    minimum_stops = int(overview["Stop_Count"].min())
    maximum_stops = int(overview["Stop_Count"].max())
    minimum_trains = overview.loc[
        overview["Stop_Count"] == minimum_stops, "Train_No"
    ].tolist()
    maximum_trains = overview.loc[
        overview["Stop_Count"] == maximum_stops, "Train_No"
    ].tolist()

    sequences = stations.groupby("Train_No", sort=False)["SN"].apply(list)
    nonconsecutive_groups = sum(
        any(current - previous > 1 for previous, current in zip(sequence, sequence[1:]))
        for sequence in sequences
    )
    non_one_start_groups = sum(sequence[0] != 1 for sequence in sequences)

    minimum_station_records = int(overview["Station_Count"].min())
    maximum_station_records = int(overview["Station_Count"].max())
    minimum_station_record_trains = overview.loc[
        overview["Station_Count"] == minimum_station_records, "Train_No"
    ].tolist()
    maximum_station_record_trains = overview.loc[
        overview["Station_Count"] == maximum_station_records, "Train_No"
    ].tolist()

    return {
        "record_count": int(len(stations)),
        "attribute_count": int(len(stations.columns)),
        "dimensions": (int(len(stations)), int(len(stations.columns))),
        "column_names": [str(column) for column in stations.columns],
        "train_count": int(len(overview)),
        "dtypes": {column: str(dtype) for column, dtype in stations.dtypes.items()},
        "minimum_stop_count": minimum_stops,
        "minimum_train_numbers": minimum_trains,
        "maximum_stop_count": maximum_stops,
        "maximum_train_numbers": maximum_trains,
        "minimum_station_record_count": minimum_station_records,
        "minimum_station_record_train_numbers": minimum_station_record_trains,
        "maximum_station_record_count": maximum_station_records,
        "maximum_station_record_train_numbers": maximum_station_record_trains,
        "nonconsecutive_sequence_groups": int(nonconsecutive_groups),
        "non_one_start_sequence_groups": int(non_one_start_groups),
    }


def render_summary(summary: dict[str, Any]) -> str:
    """Format the Level 1 findings as a readable Markdown report."""
    def format_train_ids(train_numbers: list[int]) -> str:
        preview = ", ".join(map(str, train_numbers[:10]))
        if len(train_numbers) > 10:
            return f"{preview}, ... ({len(train_numbers):,} total; see CSV for all)"
        return preview

    minimum_ids = format_train_ids(summary["minimum_train_numbers"])
    maximum_ids = format_train_ids(summary["maximum_train_numbers"])
    type_lines = "\n".join(
        f"- `{column}`: `{dtype}`" for column, dtype in summary["dtypes"].items()
    )
    return f"""# Level 1: Basic Data Review

## Dataset overview

- Schedule records (rows): {summary['record_count']:,}
- Attributes (columns): {summary['attribute_count']}
- Dataset dimensions (rows, columns): `{summary['dimensions'][0]:,} x {summary['dimensions'][1]}`
- Train groups: {summary['train_count']:,}

## Column names

{', '.join(f'`{column}`' for column in summary['column_names'])}

## Field types inferred by Pandas

{type_lines}

## Definitions used

- `Train_No` identifies a train group. `Route_Number` is 1 for every row in this dataset and is not a useful grouping key here.
- Stations are ordered by ascending `SN` within each train. The `(Train_No, SN)` key is unique.
- Station-record count is the number of schedule rows for each train. Intermediate stops, excluding both endpoints, are also reported as station-record count minus two.
- {summary['nonconsecutive_sequence_groups']:,} train groups have a gap greater than one between successive supplied `SN` values. {summary['non_one_start_sequence_groups']:,} other group(s) begin at an `SN` value other than 1. Their supplied sequence values are retained; they are not renumbered.

## Stop extremes

- Fewest station records: {summary['minimum_station_record_count']} ({len(summary['minimum_station_record_train_numbers']):,} train(s)); train number(s): {', '.join(map(str, summary['minimum_station_record_train_numbers'][:10]))}{f", ... ({len(summary['minimum_station_record_train_numbers']):,} total; see CSV for all)" if len(summary['minimum_station_record_train_numbers']) > 10 else ''}
- Most station records: {summary['maximum_station_record_count']} ({len(summary['maximum_station_record_train_numbers']):,} train(s)); train number(s): {', '.join(map(str, summary['maximum_station_record_train_numbers'][:10]))}
- Intermediate-stop range: {summary['minimum_stop_count']} to {summary['maximum_stop_count']}.

See `outputs/tables/level1/level1_train_overview.csv` for every train's endpoints and counts, and `outputs/tables/level1/level1_stop_extremes.csv` for every train tied at either station-record extreme.
"""


def run_level1(
    input_path: Path = DEFAULT_INPUT,
    table_dir: Path = DEFAULT_TABLES,
    report_dir: Path = DEFAULT_REPORTS,
) -> dict[str, Any]:
    """Read the source data, write Level 1 tables/report, and return findings."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")

    stations = pd.read_csv(input_path)
    overview = build_train_overview(stations)
    summary = summarize_level1(stations, overview)
    extremes = pd.concat(
        [
            overview.loc[overview["Station_Count"] == summary["minimum_station_record_count"]].assign(
                Extreme="Minimum"
            ),
            overview.loc[overview["Station_Count"] == summary["maximum_station_record_count"]].assign(
                Extreme="Maximum"
            ),
        ],
        ignore_index=True,
    )

    table_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    overview.to_csv(table_dir / "level1_train_overview.csv", index=False)
    extremes.to_csv(table_dir / "level1_stop_extremes.csv", index=False)
    (report_dir / "level1_summary.md").write_text(
        render_summary(summary), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Level 1 train schedule review.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Source CSV path")
    parser.add_argument(
        "--tables", type=Path, default=DEFAULT_TABLES, help="Output directory for CSV tables"
    )
    parser.add_argument(
        "--reports", type=Path, default=DEFAULT_REPORTS, help="Output directory for reports"
    )
    args = parser.parse_args()

    summary = run_level1(args.input, args.tables, args.reports)
    print("Level 1 complete")
    print(f"Records: {summary['record_count']:,}; attributes: {summary['attribute_count']}")
    print(f"Train groups: {summary['train_count']:,}")
    print(
        f"Fewest station records: {summary['minimum_station_record_count']} "
        f"({len(summary['minimum_station_record_train_numbers']):,} train(s))"
    )
    print(
        f"Most station records: {summary['maximum_station_record_count']} "
        f"({len(summary['maximum_station_record_train_numbers']):,} train(s))"
    )
    print(f"SN gaps: {summary['nonconsecutive_sequence_groups']:,}")
    print(f"SN sequences not starting at 1: {summary['non_one_start_sequence_groups']:,}")
    print(f"Tables: {args.tables}")
    print(f"Report: {args.reports / 'level1_summary.md'}")


if __name__ == "__main__":
    main()