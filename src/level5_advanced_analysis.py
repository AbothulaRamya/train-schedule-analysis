"""Create station/train pivots, route cross-tabs, charts, and insights for Level 5."""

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
    classify_duration_categories,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables" / "level5"
DEFAULT_CHARTS = PROJECT_ROOT / "outputs" / "charts" / "level5"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"
if not DEFAULT_INPUT.exists():
    DEFAULT_INPUT = LEVEL2_INPUT


def build_level5_tables(
    schedule: pd.DataFrame,
    station_limit: int = 20,
    train_limit: int = 20,
    short_max_hours: float = SHORT_MAX_HOURS,
    medium_max_hours: float = MEDIUM_MAX_HOURS,
) -> dict[str, pd.DataFrame]:
    """Build readable station/train and station/route distribution tables."""
    if station_limit < 1 or train_limit < 1:
        raise ValueError("station_limit and train_limit must be at least 1.")
    group_columns = ["Train_No"]
    if "Route_Number" in schedule.columns:
        group_columns.append("Route_Number")
    journeys = classify_duration_categories(
        build_journey_duration_summary(schedule), short_max_hours, medium_max_hours
    )
    route_types = journeys[group_columns + ["Duration_Category"]]
    route_schedule = schedule.merge(route_types, on=group_columns, how="left", validate="many_to_one")

    station_keys = ["Station_Code", "Station_Name"]
    route_number_column = "Route_Number" if "Route_Number" in schedule.columns else None
    if route_number_column:
        route_distribution = (
            schedule.groupby(route_number_column, as_index=False)
            .agg(Train_Frequency=("Train_No", "nunique"))
            .sort_values("Train_Frequency", ascending=False, kind="stable")
        )
        station_route = pd.crosstab(
            index=[schedule["Station_Code"], schedule["Station_Name"]],
            columns=schedule[route_number_column],
            values=schedule["Train_No"],
            aggfunc=pd.Series.nunique,
        ).fillna(0).astype(int)
        station_route.index.names = station_keys
        station_route.columns = [f"Route_{value}" for value in station_route.columns]
    else:
        route_distribution = pd.DataFrame(
            [{"Route_Number": "not supplied", "Train_Frequency": int(schedule["Train_No"].nunique())}]
        )
        station_route = pd.crosstab(
            index=[schedule["Station_Code"], schedule["Station_Name"]],
            columns=schedule["Train_No"],
        )
        station_route = station_route.gt(0).astype(int)
        station_route.index.names = station_keys

    station_frequency = (
        route_schedule.groupby(station_keys, as_index=False)
        .agg(Train_Frequency=("Train_No", "nunique"))
        .sort_values(["Train_Frequency", "Station_Name", "Station_Code"], ascending=[False, True, True], kind="stable")
    )
    selected_stations = set(
        map(tuple, station_frequency.head(station_limit)[station_keys].itertuples(index=False, name=None))
    )
    station_route_frame = station_route.reset_index()
    station_route_frame = station_route_frame[
        station_route_frame[station_keys].apply(tuple, axis=1).isin(selected_stations)
    ]
    route_frequency_by_station = station_route_frame.set_index(station_keys).sort_index()

    station_category = pd.crosstab(
        index=[route_schedule["Station_Code"], route_schedule["Station_Name"]],
        columns=route_schedule["Duration_Category"],
        values=route_schedule["Train_No"],
        aggfunc=pd.Series.nunique,
    ).fillna(0).astype(int)
    station_category.index.names = station_keys
    for category in ("Short", "Medium", "Long"):
        if category not in station_category:
            station_category[category] = 0
    station_category = station_category[["Short", "Medium", "Long"]]
    selected_category = station_category.reset_index()
    selected_category = selected_category[
        selected_category[station_keys].apply(tuple, axis=1).isin(selected_stations)
    ].set_index(station_keys)

    station_records = route_schedule[station_keys + ["Train_No"]].drop_duplicates()
    train_counts = station_records.groupby("Train_No").size().sort_values(ascending=False)
    selected_trains = train_counts.head(train_limit).index
    train_presence = pd.crosstab(
        index=[route_schedule["Station_Code"], route_schedule["Station_Name"]],
        columns=route_schedule["Train_No"],
    ).gt(0).astype(int)
    train_presence.index.names = station_keys
    train_presence = train_presence.reindex(index=route_frequency_by_station.index).reindex(
        columns=selected_trains, fill_value=0
    )
    train_presence.columns = [f"Train_{train}" for train in train_presence.columns]

    station_frequency["Station_Label"] = (
        station_frequency["Station_Name"].astype(str) + " (" + station_frequency["Station_Code"].astype(str) + ")"
    )
    return {
        "journey_summary": journeys,
        "route_distribution": route_distribution,
        "station_route_crosstab": route_frequency_by_station,
        "station_category_crosstab": selected_category,
        "station_train_pivot": train_presence,
        "station_frequency": station_frequency,
    }


def _create_charts(tables: dict[str, pd.DataFrame], charts_dir: Path) -> dict[str, Path]:
    """Create route frequency, category comparison, and station/train heatmap charts."""
    sns.set_theme(style="whitegrid")
    route_path = charts_dir / "level5_route_number_frequency.png"
    category_path = charts_dir / "level5_station_frequency_by_duration_category.png"
    heatmap_path = charts_dir / "level5_station_train_distribution.png"

    routes = tables["route_distribution"]
    fig, axis = plt.subplots(figsize=(8, 4.5))
    if routes.empty:
        axis.text(0.5, 0.5, "No route-number data available", ha="center", va="center")
        axis.set_axis_off()
    else:
        route_key = routes.columns[0]
        sns.barplot(data=routes, x=route_key, y="Train_Frequency", ax=axis, color="#287f78")
        axis.set(title="Train Frequency by Supplied Route Number", xlabel="Route_Number", ylabel="Distinct train numbers")
    fig.tight_layout()
    fig.savefig(route_path, dpi=160)
    plt.close(fig)

    categories = tables["station_category_crosstab"]
    fig, axis = plt.subplots(figsize=(10, 6))
    if categories.empty:
        axis.text(0.5, 0.5, "No station/category data available", ha="center", va="center")
        axis.set_axis_off()
    else:
        plot_data = categories.copy()
        plot_data.index = [f"{name} ({code})" for code, name in plot_data.index]
        plot_data.plot(kind="barh", stacked=True, ax=axis, color=["#39866f", "#d29a38", "#cf6755"])
        axis.set(title="Top Stations: Distinct Trains by Duration Category", xlabel="Distinct trains", ylabel="Station")
        axis.legend(title="Duration category")
    fig.tight_layout()
    fig.savefig(category_path, dpi=160)
    plt.close(fig)

    presence = tables["station_train_pivot"]
    fig, axis = plt.subplots(figsize=(12, 8))
    if presence.empty or presence.shape[1] == 0:
        axis.text(0.5, 0.5, "No station/train combinations available", ha="center", va="center")
        axis.set_axis_off()
    else:
        labels = [f"{name} ({code})" for code, name in presence.index]
        sns.heatmap(presence, cmap=sns.color_palette(["#f0f3f2", "#147d78"], as_cmap=True), cbar=False, ax=axis)
        axis.set_yticklabels(labels, rotation=0)
        axis.set(title="Station Presence Across the 20 Most-Stop Train Numbers", xlabel="Train number", ylabel="Station")
    fig.tight_layout()
    fig.savefig(heatmap_path, dpi=160)
    plt.close(fig)
    return {"route_frequency": route_path, "station_category": category_path, "station_train_heatmap": heatmap_path}


def render_level5_report(tables: dict[str, pd.DataFrame]) -> str:
    """Write supported observations about route and station distribution."""
    routes = tables["route_distribution"]
    frequency = tables["station_frequency"]
    categories = tables["station_category_crosstab"]
    route_number_variety = int(routes.shape[0])
    if route_number_variety == 1:
        route_note = (
            f"The supplied `Route_Number` has one distinct value ({routes.iloc[0, 0]}), so this column "
            "does not distinguish route variants in this dataset. Its frequency is shown as a data check, "
            "not as evidence of multiple routes."
        )
    else:
        most_frequent_route = routes.iloc[0]
        route_note = (
            f"Route number {most_frequent_route.iloc[0]} has the highest distinct-train frequency "
            f"({int(most_frequent_route['Train_Frequency']):,})."
        )
    busiest_note = "No station frequency data available."
    if not frequency.empty:
        busiest = frequency.iloc[0]
        busiest_note = (
            f"{busiest['Station_Name']} ({busiest['Station_Code']}) is present in "
            f"{int(busiest['Train_Frequency']):,} distinct train schedules."
        )
    category_spread = categories.max(axis=1) - categories.min(axis=1) if not categories.empty else pd.Series(dtype=float)
    spread_note = "No station/category cross-tabulation could be calculated."
    if not category_spread.empty:
        most_varied = category_spread.idxmax()
        spread_note = (
            f"Among the selected stations, {most_varied[1]} ({most_varied[0]}) has the largest "
            f"difference between duration-category train counts ({int(category_spread.max())})."
        )
    return f"""# Level 5: Advanced Analysis and Visualization

## Outputs

- Station/train presence pivot: top 20 stations by distinct-train frequency and up to 20 train numbers with the most station records. Values indicate whether the train is scheduled at the station.
- Station/route cross-tab: distinct train counts per supplied `Route_Number`, filtered to the top 20 stations.
- Station/duration-category cross-tab: distinct train counts across Short, Medium, and Long duration groups for the top 20 stations.
- Route-number frequency table and comparative charts are saved in the Level 5 output folders.

## Data-based insights

- {route_note}
- {busiest_note}
- {spread_note}

Duration categories use the configurable Level 2 thresholds and are analytical bins, not official railway classes. Counts use distinct `Train_No` values. The analysis is limited to the supplied schedule; no live information is used.
"""


def run_level5(
    input_path: Path = DEFAULT_INPUT,
    table_dir: Path = DEFAULT_TABLES,
    charts_dir: Path = DEFAULT_CHARTS,
    report_dir: Path = DEFAULT_REPORTS,
    station_limit: int = 20,
    train_limit: int = 20,
) -> dict[str, Any]:
    """Run advanced Level 5 pivots, cross-tabs, charts, and report generation."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV was not found: {input_path}")
    schedule = pd.read_csv(input_path)
    tables = build_level5_tables(schedule, station_limit, train_limit)
    for directory in (table_dir, charts_dir, report_dir):
        directory.mkdir(parents=True, exist_ok=True)
    outputs = {
        "level5_journey_summary.csv": tables["journey_summary"],
        "level5_route_number_frequency.csv": tables["route_distribution"],
        "level5_station_route_crosstab.csv": tables["station_route_crosstab"],
        "level5_station_duration_crosstab.csv": tables["station_category_crosstab"],
        "level5_station_train_pivot.csv": tables["station_train_pivot"],
    }
    for filename, table in outputs.items():
        table.to_csv(table_dir / filename)
    chart_paths = _create_charts(tables, charts_dir)
    report_path = report_dir / "level5_advanced_insights.md"
    report_path.write_text(render_level5_report(tables), encoding="utf-8")
    return {
        "route_number_count": len(tables["route_distribution"]),
        "station_count": len(tables["station_frequency"]),
        "pivot_shape": tables["station_train_pivot"].shape,
        "charts": {name: str(path) for name, path in chart_paths.items()},
        "report_file": str(report_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Level 5 advanced train schedule analysis.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES)
    parser.add_argument("--charts", type=Path, default=DEFAULT_CHARTS)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument("--station-limit", type=int, default=20)
    parser.add_argument("--train-limit", type=int, default=20)
    args = parser.parse_args()
    result = run_level5(args.input, args.tables, args.charts, args.reports, args.station_limit, args.train_limit)
    print("Level 5 complete")
    print(f"Distinct supplied route numbers: {result['route_number_count']}")
    print(f"Station/train pivot shape: {result['pivot_shape']}")
    print(f"Tables: {args.tables}")
    print(f"Charts: {args.charts}")
    print(f"Report: {result['report_file']}")


if __name__ == "__main__":
    main()