"""Analyze journey duration and station traffic and create Level 4 charts."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.level2_data_processing import (
    DEFAULT_INPUT as LEVEL2_INPUT,
    MEDIUM_MAX_HOURS,
    SHORT_MAX_HOURS,
    build_journey_duration_summary,
    build_station_frequency,
    classify_duration_categories,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables" / "level4"
DEFAULT_CHARTS = PROJECT_ROOT / "outputs" / "charts" / "level4"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
if not DEFAULT_INPUT.exists():
    DEFAULT_INPUT = LEVEL2_INPUT


def build_level4_analysis(
    schedule: pd.DataFrame,
    short_max_hours: float = SHORT_MAX_HOURS,
    medium_max_hours: float = MEDIUM_MAX_HOURS,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return journey-level durations, duration averages, and station frequencies."""
    journeys = classify_duration_categories(
        build_journey_duration_summary(schedule), short_max_hours, medium_max_hours
    )
    averages = (
        journeys.dropna(subset=["Duration_Hours", "Duration_Category"])
        .groupby("Duration_Category", as_index=False)
        .agg(
            Average_Duration_Hours=("Duration_Hours", "mean"),
            Journey_Count=("Train_No", "size"),
        )
    )
    category_order = pd.CategoricalDtype(["Short", "Medium", "Long"], ordered=True)
    if not averages.empty:
        averages["Duration_Category"] = averages["Duration_Category"].astype(category_order)
        averages = averages.sort_values("Duration_Category").reset_index(drop=True)
        averages["Duration_Category"] = averages["Duration_Category"].astype("string")
    frequency = build_station_frequency(schedule)
    return journeys, averages, frequency


def _create_charts(
    journeys: pd.DataFrame,
    averages: pd.DataFrame,
    station_frequency: pd.DataFrame,
    charts_dir: Path,
) -> dict[str, Path]:
    """Create the required distribution, category comparison, and station charts."""
    sns.set_theme(style="whitegrid", palette="crest")
    duration_path = charts_dir / "level4_journey_duration_distribution.png"
    average_path = charts_dir / "level4_average_duration_by_route_type.png"
    station_path = charts_dir / "level4_top_stations_by_frequency.png"

    fig, axis = plt.subplots(figsize=(10, 5.5))
    valid_durations = journeys["Duration_Hours"].dropna()
    if valid_durations.empty:
        axis.text(0.5, 0.5, "No reliable journey durations available", ha="center", va="center")
        axis.set_axis_off()
    else:
        sns.histplot(valid_durations, bins=35, kde=True, ax=axis, color="#187f78")
        axis.set(title="Journey Duration Distribution", xlabel="Journey duration (hours)", ylabel="Train routes")
    fig.tight_layout()
    fig.savefig(duration_path, dpi=160)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(8, 5.5))
    if averages.empty:
        axis.text(0.5, 0.5, "No categorized durations available", ha="center", va="center")
        axis.set_axis_off()
    else:
        sns.barplot(data=averages, x="Duration_Category", y="Average_Duration_Hours", ax=axis)
        axis.set(title="Average Journey Duration by Route Type", xlabel="Analyst-defined duration category", ylabel="Average duration (hours)")
    fig.tight_layout()
    fig.savefig(average_path, dpi=160)
    plt.close(fig)

    top_stations = station_frequency.head(10).sort_values("Train_Frequency", ascending=True)
    fig, axis = plt.subplots(figsize=(10, 6))
    if top_stations.empty:
        axis.text(0.5, 0.5, "No station frequency data available", ha="center", va="center")
        axis.set_axis_off()
    else:
        top_stations = top_stations.copy()
        top_stations["Station_Label"] = top_stations["Station_Name"] + " (" + top_stations["Station_Code"] + ")"
        sns.barplot(data=top_stations, x="Train_Frequency", y="Station_Label", ax=axis, color="#d58b37")
        axis.set(title="Top 10 Stations by Distinct Train Frequency", xlabel="Distinct train numbers", ylabel="Station")
    fig.tight_layout()
    fig.savefig(station_path, dpi=160)
    plt.close(fig)
    return {"duration_distribution": duration_path, "average_duration": average_path, "top_stations": station_path}


def render_level4_report(
    journeys: pd.DataFrame,
    averages: pd.DataFrame,
    station_frequency: pd.DataFrame,
    short_max_hours: float,
    medium_max_hours: float,
) -> str:
    """Create observations based only on calculated project summaries."""
    top = station_frequency.head(10)
    if top.empty:
        busiest_observation = "No station frequency values were available."
    else:
        station = top.iloc[0]
        busiest_observation = (
            f"{station['Station_Name']} ({station['Station_Code']}) has the highest frequency, "
            f"appearing in {int(station['Train_Frequency']):,} distinct train schedules."
        )
    if averages.empty:
        duration_observation = "No journey-duration averages could be calculated."
        average_lines = "No categories had reliable durations."
    else:
        longest_average = averages.loc[averages["Average_Duration_Hours"].idxmax()]
        duration_observation = (
            f"The {longest_average['Duration_Category'].lower()} category has the highest mean "
            f"endpoint journey duration ({longest_average['Average_Duration_Hours']:.2f} hours)."
        )
        average_lines = "\n".join(
            f"- {row.Duration_Category}: {row.Average_Duration_Hours:.2f} hours across {int(row.Journey_Count):,} train/route group(s)"
            for row in averages.itertuples(index=False)
        )
    valid_count = int(journeys["Duration_Hours"].notna().sum())
    total_count = len(journeys)
    top_lines = "\n".join(
        f"- {row.Station_Name} ({row.Station_Code}): {row.Train_Frequency:,} trains"
        for row in top.itertuples(index=False)
    )
    return f"""# Level 4: Basic Analysis and Visualization

## Average duration by route type

Duration classes use the configurable Level 2 analyst thresholds: Short <= {short_max_hours:g} hours, Medium > {short_max_hours:g} and <= {medium_max_hours:g} hours, Long > {medium_max_hours:g} hours. These labels are analytical bins, not official railway classifications.

{average_lines}

## High-traffic stations

{top_lines}

## Observations

- {duration_observation}
- {busiest_observation}
- Journey durations were available for {valid_count:,} of {total_count:,} train/route groups.

Charts are in `outputs/charts/level4/`; summary tables are in `outputs/tables/level4/`. All observations are calculated from the supplied schedule.
"""


def run_level4(
    input_path: Path = DEFAULT_INPUT,
    table_dir: Path = DEFAULT_TABLES,
    charts_dir: Path = DEFAULT_CHARTS,
    report_dir: Path = DEFAULT_REPORTS,
    short_max_hours: float = SHORT_MAX_HOURS,
    medium_max_hours: float = MEDIUM_MAX_HOURS,
) -> dict[str, Any]:
    """Run Level 4 analysis and save tables, charts, and calculated observations."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")
    schedule = pd.read_csv(input_path)
    journeys, averages, frequency = build_level4_analysis(schedule, short_max_hours, medium_max_hours)
    for directory in (table_dir, charts_dir, report_dir):
        directory.mkdir(parents=True, exist_ok=True)
    journeys.to_csv(table_dir / "level4_journey_duration.csv", index=False)
    averages.to_csv(table_dir / "level4_average_duration_by_route_type.csv", index=False)
    frequency.head(10).to_csv(table_dir / "level4_top_stations.csv", index=False)
    chart_paths = _create_charts(journeys, averages, frequency, charts_dir)
    report_path = report_dir / "level4_analysis_summary.md"
    report_path.write_text(
        render_level4_report(journeys, averages, frequency, short_max_hours, medium_max_hours),
        encoding="utf-8",
    )
    return {
        "journey_groups": len(journeys),
        "durations_calculated": int(journeys["Duration_Hours"].notna().sum()),
        "top_station": frequency.iloc[0]["Station_Name"] if not frequency.empty else None,
        "averages_file": str(table_dir / "level4_average_duration_by_route_type.csv"),
        "top_stations_file": str(table_dir / "level4_top_stations.csv"),
        "charts": {name: str(path) for name, path in chart_paths.items()},
        "report_file": str(report_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Level 4 train schedule analysis.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    parser.add_argument("--charts", type=Path, default=DEFAULT_CHARTS)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument("--short-max-hours", type=float, default=SHORT_MAX_HOURS)
    parser.add_argument("--medium-max-hours", type=float, default=MEDIUM_MAX_HOURS)
    args = parser.parse_args()
    result = run_level4(
        args.input, args.tables, args.charts, args.reports, args.short_max_hours, args.medium_max_hours
    )
    print("Level 4 complete")
    print(f"Train/route groups analyzed: {result['journey_groups']:,}")
    print(f"Durations calculated: {result['durations_calculated']:,}")
    print(f"Top station: {result['top_station']}")
    print(f"Summary tables: {args.tables}")
    print(f"Charts: {args.charts}")
    print(f"Report: {result['report_file']}")


if __name__ == "__main__":
    main()