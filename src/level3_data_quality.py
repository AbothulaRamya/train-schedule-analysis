"""Data quality checks and verified schedule output for Level 3."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "schedule_standardized.csv"
DEFAULT_PROCESSED = PROJECT_ROOT / "data" / "processed"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables" / "level3"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
REQUIRED_COLUMNS = {
    "Train_No",
    "SN",
    "Station_Code",
    "Station_Name",
    "Arrival_time",
    "Departure_Time",
    "Distance",
}


def _clean_time_strings(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize blank strings to missing values for time fields."""
    cleaned = frame.copy()
    for column in ["Arrival_time", "Departure_Time"]:
        cleaned[column] = cleaned[column].replace(r"^\s*$", pd.NA, regex=True)
    return cleaned


def handle_missing_schedule_values(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Normalize blank important values to missing and report them without inventing data."""
    required = REQUIRED_COLUMNS.difference(frame.columns)
    if required:
        missing = ", ".join(sorted(required))
        raise ValueError(f"Dataset is missing required columns: {missing}")

    cleaned = frame.copy()
    important_columns = [column for column in REQUIRED_COLUMNS if column in cleaned.columns]
    for column in ("Arrival_time", "Departure_Time"):
        cleaned[column] = cleaned[column].replace(r"^\s*$", pd.NA, regex=True)
    missing_by_column = cleaned[important_columns].isna().sum().astype(int).to_dict()
    missing_cells = int(sum(missing_by_column.values()))
    audit = {
        "missing_cells": missing_cells,
        "missing_schedule_cells": int(
            missing_by_column.get("Arrival_time", 0) + missing_by_column.get("Departure_Time", 0)
        ),
        "filled_from_previous": 0,
        "filled_from_next": 0,
        "left_missing": missing_cells,
        "missing_by_column": missing_by_column,
    }
    return cleaned, audit


def remove_duplicate_train_records(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Remove only full-row exact duplicates; report possible key conflicts separately."""
    before = len(frame)
    cleaned = frame.drop_duplicates(keep="first").copy()
    removed = max(before - len(cleaned), 0)
    key_columns = ["Train_No"]
    if "Route_Number" in frame.columns:
        key_columns.append("Route_Number")
    key_columns.append("SN")
    possible_duplicates = int(frame.duplicated(key_columns, keep=False).sum())
    return cleaned, {
        "before_rows": before,
        "after_rows": len(cleaned),
        "duplicate_rows_removed": removed,
        "possible_duplicate_rows": possible_duplicates,
    }


def verify_station_order(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Audit source row order without sorting or changing the station sequence."""
    sequence_issues = 0
    duplicate_sequence_rows = 0
    distance_issues = 0
    sequence_gaps = 0
    start_not_one = 0
    group_columns = ["Train_No"]
    if "Route_Number" in frame.columns:
        group_columns.append("Route_Number")
    for _, route in frame.groupby(group_columns, sort=False, dropna=False):
        sequence = route["SN"].tolist()
        if len(sequence) != len(set(sequence)):
            duplicate_sequence_rows += 1
        if any(current <= previous for previous, current in zip(sequence, sequence[1:])):
            sequence_issues += 1
        if any(current - previous > 1 for previous, current in zip(sequence, sequence[1:])):
            sequence_gaps += 1
        if sequence and sequence[0] != 1:
            start_not_one += 1
        if "Distance" in route.columns:
            distance = pd.to_numeric(route["Distance"], errors="coerce").tolist()
            if any(
                pd.notna(previous) and pd.notna(current) and current < previous
                for previous, current in zip(distance, distance[1:])
            ):
                distance_issues += 1
    return frame.copy(), {
        "routes_checked": int(frame.groupby(group_columns, dropna=False).ngroups),
        "route_order_issues": sequence_issues,
        "duplicate_sequence_rows": duplicate_sequence_rows,
        "sequence_gap_routes": sequence_gaps,
        "sequence_start_not_one_routes": start_not_one,
        "distance_order_issues": distance_issues,
    }


def build_quality_summary(
    original: pd.DataFrame,
    missing_report: dict[str, int],
    duplicate_report: dict[str, int],
    order_report: dict[str, int],
    verified: pd.DataFrame,
) -> pd.DataFrame:
    """Create a one-row table that explains what changed during cleaning."""
    return pd.DataFrame(
        [
            {
                "source_rows": len(original),
                "verified_rows": len(verified),
                "missing_cells": missing_report["missing_cells"],
                "missing_schedule_cells": missing_report.get("missing_schedule_cells", 0),
                "filled_from_previous": missing_report["filled_from_previous"],
                "filled_from_next": missing_report["filled_from_next"],
                "left_missing": missing_report["left_missing"],
                "duplicates_removed": duplicate_report["duplicate_rows_removed"],
                "possible_duplicate_rows": duplicate_report.get("possible_duplicate_rows", 0),
                "route_order_issues": order_report["route_order_issues"],
                "duplicate_sequence_rows": order_report["duplicate_sequence_rows"],
                "sequence_gap_routes": order_report.get("sequence_gap_routes", 0),
                "distance_order_issues": order_report.get("distance_order_issues", 0),
                "rows_retained": len(verified),
                "rows_excluded": len(original) - len(verified),
                "rows_corrected": 0,
                "rows_problematic": int(
                    verified[list(REQUIRED_COLUMNS.intersection(verified.columns))].isna().any(axis=1).sum()
                ),
            }
        ]
    )


def render_level3_report(
    original: pd.DataFrame,
    verified: pd.DataFrame,
    missing_report: dict[str, int],
    duplicate_report: dict[str, int],
    order_report: dict[str, int],
) -> str:
    """Write a beginner-friendly summary of the Level 3 checks."""
    return f"""# Level 3: Data Quality Checks

## What was checked

- Missing values in required schedule fields: {missing_report['missing_cells']:,}; missing arrival/departure cells: {missing_report.get('missing_schedule_cells', 0):,}. No missing times were filled.
- Duplicate rows removed: {duplicate_report['duplicate_rows_removed']:,}.
- Possible duplicate key rows retained for review: {duplicate_report.get('possible_duplicate_rows', 0):,}.
- Source-order issues: {order_report['route_order_issues']:,} route(s) have non-increasing `SN`; {order_report['sequence_gap_routes']:,} have `SN` gaps; {order_report['sequence_start_not_one_routes']:,} do not start at `SN=1`.
- Distance decreases in source order: {order_report.get('distance_order_issues', 0):,} route(s).

## Rules applied

- Blank schedule strings are normalized to missing values. Missing times and other required fields are never filled with invented values.
- Only exact duplicate rows (all source columns equal) are removed. Repeated train/route/sequence keys that differ elsewhere are reported but retained.
- Original row order is preserved. `SN` and `Distance` are audited; rows are not silently sorted or renumbered.

## Result

- Source rows: {len(original):,}
- Verified rows: {len(verified):,}
- Rows retained: {len(verified):,}
- Rows excluded as exact duplicates: {len(original) - len(verified):,}
- Rows corrected: 0 (normalization of blank strings is not treated as schedule correction)

The original raw dataset remains untouched; rows with missing important fields remain visible and are flagged for later analysis. This output is `data/processed/cleaned_train_schedule.csv`.
"""


def run_level3(
    input_path: Path = DEFAULT_INPUT,
    processed_dir: Path = DEFAULT_PROCESSED,
    table_dir: Path = DEFAULT_TABLES,
    report_dir: Path = DEFAULT_REPORTS,
) -> dict[str, Any]:
    """Load, clean, validate, and save the verified schedule dataset."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")

    raw = pd.read_csv(input_path)
    cleaned_missing, missing_report = handle_missing_schedule_values(raw)
    without_duplicates, duplicate_report = remove_duplicate_train_records(cleaned_missing)
    verified, order_report = verify_station_order(without_duplicates)
    quality_table = build_quality_summary(raw, missing_report, duplicate_report, order_report, verified)

    processed_dir.mkdir(parents=True, exist_ok=True)
    table_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    verified_output = processed_dir / "cleaned_train_schedule.csv"
    quality_output = table_dir / "level3_quality_summary.csv"
    report_output = report_dir / "level3_summary.md"

    verified.to_csv(verified_output, index=False)
    quality_table.to_csv(quality_output, index=False)
    report_output.write_text(
        render_level3_report(raw, verified, missing_report, duplicate_report, order_report),
        encoding="utf-8",
    )

    return {
        "source_rows": len(raw),
        "verified_rows": len(verified),
        "missing_cells": missing_report["missing_cells"],
        "duplicate_rows_removed": duplicate_report["duplicate_rows_removed"],
        "route_order_issues": order_report["route_order_issues"],
        "verified_file": str(verified_output),
        "quality_file": str(quality_output),
        "report_file": str(report_output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Level 3 data quality checks.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Input schedule CSV")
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

    summary = run_level3(args.input, args.processed, args.tables, args.reports)
    print("Level 3 complete")
    print(f"Source rows: {summary['source_rows']:,}")
    print(f"Verified rows: {summary['verified_rows']:,}")
    print(f"Missing cells reported (not filled): {summary['missing_cells']:,}")
    print(f"Duplicate rows removed: {summary['duplicate_rows_removed']:,}")
    print(f"Route order issues: {summary['route_order_issues']:,}")
    print(f"Verified dataset: {summary['verified_file']}")
    print(f"Quality summary: {summary['quality_file']}")
    print(f"Report: {summary['report_file']}")


if __name__ == "__main__":
    main()
