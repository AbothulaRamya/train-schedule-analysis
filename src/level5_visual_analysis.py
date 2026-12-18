"""Generate Level 5 charts from the verified train schedule."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    system_sites = [
        Path.home() / "AppData" / "Roaming" / "Python" / "Python312" / "site-packages",
        Path(r"C:\Python312\Lib\site-packages"),
    ]
    for system_site in system_sites:
        if system_site.exists():
            sys.path.insert(0, str(system_site))
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError("Pillow is required for Level 5 charts, but it is not available in this environment.") from exc

import pandas as pd

from src.level2_simple_processing import (
    build_route_summary,
    build_station_frequency,
    classify_route_lengths,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_CANDIDATES = (
    PROJECT_ROOT / "data" / "processed" / "verified_schedule.csv",
    PROJECT_ROOT / "data" / "processed" / "schedule_standardized.csv",
    PROJECT_ROOT / "data" / "raw" / "Dataset1.csv",
)
DEFAULT_CHARTS = PROJECT_ROOT / "outputs" / "charts"
DEFAULT_TABLES = PROJECT_ROOT / "outputs" / "tables"
DEFAULT_REPORTS = PROJECT_ROOT / "outputs" / "reports"


def _resolve_input_path(input_path: Path | None = None) -> Path:
    """Return the first usable schedule file from the project defaults or a caller-supplied path."""
    if input_path is not None:
        return input_path
    for candidate in DEFAULT_INPUT_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "No schedule dataset was found in data/processed or data/raw. "
        "Run the earlier pipeline stages first."
    )


def build_route_summary_for_visuals(schedule: pd.DataFrame) -> pd.DataFrame:
    """Prepare route-level summaries and route categories for charting."""
    route_summary = build_route_summary(schedule)
    classified, _, _ = classify_route_lengths(route_summary)
    classified = classified.copy()
    classified["Total_Stations"] = classified["Stop_Count"] + 2
    return classified.sort_values(["Route_Type", "Train_No"], kind="stable").reset_index(drop=True)


def _draw_text(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, fill: str = "black", size: int = 16) -> None:
    """Draw a label using the default Pillow font."""
    font = ImageFont.load_default() if size <= 12 else ImageFont.load_default()
    draw.text((x, y), text, fill=fill, font=font)


def plot_route_type_distribution(summary: pd.DataFrame, output_path: Path) -> None:
    """Save a simple bar chart of route length category counts."""
    counts = summary["Route_Type"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    width, height = 800, 500
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    max_count = max(int(counts.max()), 1)
    left_margin, right_margin = 80, 40
    top_margin, bottom_margin = 60, 80
    plot_width = width - left_margin - right_margin
    plot_height = height - top_margin - bottom_margin
    colors = {"Short": "#4e79a7", "Medium": "#f28e2b", "Long": "#e15759"}

    for index, route_type in enumerate(["Short", "Medium", "Long"]):
        value = int(counts.get(route_type, 0))
        bar_width = plot_width / 3 * 0.6
        x0 = left_margin + index * (plot_width / 3) + 35
        x1 = x0 + bar_width
        bar_height = (value / max_count) * (plot_height - 20)
        y0 = height - bottom_margin - bar_height
        draw.rectangle([x0, y0, x1, height - bottom_margin], fill=colors.get(route_type, "gray"))
        draw.text((x0 + 8, height - bottom_margin + 10), route_type, fill="black")
        draw.text((x0 + 8, y0 - 20), str(value), fill="black")

    draw.text((260, 20), "Route Type Distribution", fill="black")
    image.save(output_path)


def plot_top_station_frequency(station_frequency: pd.DataFrame, output_path: Path) -> None:
    """Save the most frequently used station pairs as a chart."""
    top_stations = station_frequency.head(10).copy()
    width, height = 900, 520
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    max_frequency = max(int(top_stations["Train_Frequency"].max()), 1)
    left_margin, right_margin = 140, 40
    top_margin, bottom_margin = 60, 80
    plot_width = width - left_margin - right_margin
    plot_height = height - top_margin - bottom_margin
    for index, row in enumerate(top_stations.itertuples(index=False)):
        label = str(row.Station_Name)[:12]
        value = int(row.Train_Frequency)
        bar_height = (value / max_frequency) * (plot_height - 20)
        x0 = left_margin
        x1 = left_margin + (value / max_frequency) * plot_width
        y0 = top_margin + index * (plot_height / len(top_stations))
        y1 = y0 + 25
        draw.rectangle([x0, y0, x1, y1], fill="#59a14f")
        draw.text((10, y0), label, fill="black")
        draw.text((x1 + 10, y0), str(value), fill="black")
    draw.text((260, 20), "Top Station Frequency", fill="black")
    image.save(output_path)


def render_level5_report(summary: pd.DataFrame, station_frequency: pd.DataFrame) -> str:
    """Write a compact markdown summary of the Level 5 visuals."""
    route_counts = summary["Route_Type"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    most_common = station_frequency.head(3)
    top_lines = "\n".join(
        f"- {row.Station_Name} ({row.Station_Code}): {row.Train_Frequency:,} trains"
        for row in most_common.itertuples(index=False)
    )
    return f"""# Level 5: Visual Analysis

## Route segmentation

- Total routes analyzed: {len(summary):,}
- Short routes: {int(route_counts.get('Short', 0)):,}
- Medium routes: {int(route_counts.get('Medium', 0)):,}
- Long routes: {int(route_counts.get('Long', 0)):,}

## Top station frequency

{top_lines}

The charts saved in `outputs/charts/` summarize route type distribution and the busiest station pairs from the train schedule.
"""


def run_level5(
    input_path: Path | None = None,
    charts_dir: Path = DEFAULT_CHARTS,
    table_dir: Path = DEFAULT_TABLES,
    report_dir: Path = DEFAULT_REPORTS,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate route summaries and static charts for the verified schedule."""
    if output_dir is not None:
        charts_dir = output_dir
    resolved_input = _resolve_input_path(input_path)
    schedule = pd.read_csv(resolved_input)
    summary = build_route_summary_for_visuals(schedule)
    station_frequency = build_station_frequency(schedule)

    charts_dir.mkdir(parents=True, exist_ok=True)
    table_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    route_chart = charts_dir / "level5_route_type_distribution.png"
    station_chart = charts_dir / "level5_top_stations.png"
    route_table = table_dir / "level5_route_summary.csv"
    report_file = report_dir / "level5_summary.md"

    plot_route_type_distribution(summary, route_chart)
    plot_top_station_frequency(station_frequency, station_chart)
    summary.to_csv(route_table, index=False)
    report_file.write_text(render_level5_report(summary, station_frequency), encoding="utf-8")

    return {
        "source_file": str(resolved_input),
        "route_count": int(len(summary)),
        "route_table": str(route_table),
        "route_chart": str(route_chart),
        "station_chart": str(station_chart),
        "report_file": str(report_file),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate route and station charts for the train schedule.")
    parser.add_argument("--input", type=Path, default=None, help="CSV source dataset")
    parser.add_argument("--charts", type=Path, default=DEFAULT_CHARTS, help="Directory for generated charts")
    parser.add_argument("--tables", type=Path, default=DEFAULT_TABLES, help="Directory for summary tables")
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS, help="Directory for reports")
    args = parser.parse_args()

    result = run_level5(
        input_path=args.input,
        charts_dir=args.charts,
        table_dir=args.tables,
        report_dir=args.reports,
    )
    print("Level 5 complete")
    print(f"Routes analyzed: {result['route_count']}")
    print(f"Route table: {result['route_table']}")
    print(f"Route chart: {result['route_chart']}")
    print(f"Station chart: {result['station_chart']}")
    print(f"Report: {result['report_file']}")


if __name__ == "__main__":
    main()
