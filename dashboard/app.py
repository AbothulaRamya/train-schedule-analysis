"""Streamlit presentation layer for the six-level train schedule project."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.level1_basic_review import build_train_overview, summarize_level1
from src.level2_data_processing import (
    build_journey_duration_summary,
    build_station_frequency,
    classify_duration_categories,
    standardize_schedule_times,
)
from src.level3_data_quality import (
    handle_missing_schedule_values,
    remove_duplicate_train_records,
    verify_station_order,
    build_quality_summary,
)
from src.level4_basic_analysis import build_level4_analysis
from src.level5_advanced_analysis import build_level5_tables
from src.level6_train_enquiry import find_direct_trains, get_station_options


RAW_FILE = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
STANDARD_FILE = PROJECT_ROOT / "data" / "processed" / "schedule_standardized.csv"
CLEAN_FILE = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
OUTPUTS = PROJECT_ROOT / "outputs"
NAVIGATION = [
    "Dashboard Overview",
    "Level 1 – Basic Data Review",
    "Level 2 – Simple Data Processing",
    "Level 3 – Data Quality",
    "Level 4 – Basic Analysis",
    "Level 5 – Advanced Analysis",
    "Level 6 – Train Enquiry",
    "About Project",
]


def load_css() -> None:
    css_path = Path(__file__).with_name("styles.css")
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner="Loading supplied train schedule...")
def load_schedule(path: str, modified_ns: int, file_size: int) -> pd.DataFrame:
    """Load a schedule; file metadata in the arguments invalidates the cache on updates."""
    schedule = pd.read_csv(path, low_memory=False)
    required = {
        "Train_No",
        "SN",
        "Station_Code",
        "Station_Name",
        "Route_Number",
        "Arrival_time",
        "Departure_Time",
    }
    missing = required.difference(schedule.columns)
    if missing:
        raise ValueError(f"Schedule is missing required columns: {', '.join(sorted(missing))}")
    return schedule


def schedule_path_for_page(selection: str) -> Path:
    if selection in {
        "Dashboard Overview",
        "Level 1 – Basic Data Review",
        "Level 2 – Simple Data Processing",
    }:
        preferred = RAW_FILE
    elif selection == "Level 3 – Data Quality":
        preferred = STANDARD_FILE
    else:
        preferred = CLEAN_FILE

    if preferred.is_file():
        return preferred.resolve()
    if RAW_FILE.is_file():
        return RAW_FILE.resolve()
    raise FileNotFoundError(f"Schedule dataset not found: {RAW_FILE}")


def schedule_cache_key(path: Path) -> tuple[str, int, int]:
    stat = path.stat()
    return str(path.resolve()), stat.st_mtime_ns, stat.st_size


@st.cache_data(show_spinner=False)
def basic_review_data(path: str, modified_ns: int, file_size: int):
    schedule = load_schedule(path, modified_ns, file_size)
    overview = build_train_overview(schedule)
    schema = pd.DataFrame(
        {"Column": schedule.columns, "Data type": schedule.dtypes.astype(str).values}
    )
    return overview, summarize_level1(schedule, overview), schema


@st.cache_data(show_spinner=False)
def dashboard_overview_data(path: str, modified_ns: int, file_size: int):
    schedule = load_schedule(path, modified_ns, file_size)
    route_column = "Route_Number" if "Route_Number" in schedule.columns else None
    route_count = (
        int(schedule[route_column].nunique())
        if route_column
        else int(schedule["Train_No"].nunique())
    )
    route_data = (
        schedule.groupby(route_column, as_index=False)
        .agg(Train_Frequency=("Train_No", "nunique"))
        if route_column
        else pd.DataFrame()
    )
    frequency = build_station_frequency(schedule).head(10)
    journeys = classify_duration_categories(build_journey_duration_summary(schedule))
    return (
        int(len(schedule)),
        int(schedule["Train_No"].nunique()),
        int(schedule["Station_Code"].nunique()),
        route_count,
        route_data,
        frequency,
        journeys,
    )


@st.cache_data(show_spinner=False)
def level2_data(path: str, modified_ns: int, file_size: int):
    schedule = load_schedule(path, modified_ns, file_size)
    standardized, time_issues = standardize_schedule_times(schedule)
    journeys = classify_duration_categories(build_journey_duration_summary(standardized))
    return standardized, time_issues, journeys, build_station_frequency(schedule)


@st.cache_data(show_spinner=False)
def level3_data(path: str, modified_ns: int, file_size: int):
    schedule = load_schedule(path, modified_ns, file_size)
    checked, missing = handle_missing_schedule_values(schedule)
    deduplicated, duplicates = remove_duplicate_train_records(checked)
    verified, order = verify_station_order(deduplicated)
    quality = build_quality_summary(schedule, missing, duplicates, order, verified)
    missing_values = pd.DataFrame(
        {"Column": schedule.columns, "Missing values": schedule.isna().sum().values}
    )
    return quality, missing_values, duplicates, order


@st.cache_data(show_spinner=False)
def level4_data(path: str, modified_ns: int, file_size: int):
    return build_level4_analysis(load_schedule(path, modified_ns, file_size))


@st.cache_data(show_spinner=False)
def level5_data(path: str, modified_ns: int, file_size: int):
    return build_level5_tables(load_schedule(path, modified_ns, file_size))


@st.cache_data(show_spinner=False)
def station_options(path: str, modified_ns: int, file_size: int):
    return get_station_options(load_schedule(path, modified_ns, file_size))


@st.cache_data(show_spinner=False)
def route_matches(
    path: str,
    modified_ns: int,
    file_size: int,
    source: str,
    destination: str,
):
    return find_direct_trains(
        load_schedule(path, modified_ns, file_size), source, destination
    )


def search_train_overview(overview: pd.DataFrame, query: str) -> pd.DataFrame:
    train_number = query.strip()
    if not train_number:
        return overview
    return overview.loc[overview["Train_No"].astype(str).str.strip().eq(train_number)]


def render_paged_table(
    frame: pd.DataFrame,
    key: str,
    *,
    page_size: int = 100,
    height: int = 430,
    hide_index: bool = True,
) -> None:
    if frame.empty:
        st.info("No rows to display for this selection.")
        return

    total_rows = len(frame)
    page_count = math.ceil(total_rows / page_size)
    if page_count > 1:
        page_key = f"{key}-page"
        if st.session_state.get(page_key, 1) > page_count:
            st.session_state[page_key] = page_count
        page = st.number_input(
            "Page",
            min_value=1,
            max_value=page_count,
            step=1,
            key=page_key,
        )
        start = (page - 1) * page_size
        end = min(start + page_size, total_rows)
        st.caption(f"Showing rows {start + 1:,}–{end:,} of {total_rows:,}.")
        frame = frame.iloc[start:end]

    st.dataframe(
        frame,
        hide_index=hide_index,
        width="stretch",
        height=height,
    )


def load_markdown(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else "Analysis report has not been generated yet."


def page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def render_overview(path: str, modified_ns: int, file_size: int) -> None:
    (
        total_records,
        total_trains,
        station_count,
        route_count,
        route_data,
        frequency,
        journeys,
    ) = dashboard_overview_data(path, modified_ns, file_size)
    page_header(
        "TRAIN SCHEDULE ANALYTICS DASHBOARD",
        "Explore train schedules, journey duration, station frequency, and route-based train information.",
    )
    kpis = st.columns(4)
    for column, label, value in zip(
        kpis,
        ("Total Records", "Unique Trains", "Total Stations", "Total Routes"),
        (total_records, total_trains, station_count, route_count),
    ):
        column.metric(label, f"{value:,}")

    first, second = st.columns(2)
    if not route_data.empty:
        route_column = route_data.columns[0]
        first.plotly_chart(
            px.bar(route_data, x=route_column, y="Train_Frequency", title="Train Distribution by Supplied Route Number"),
            width="stretch",
        )
    else:
        first.info("Route_Number is not present; route frequency cannot be grouped by that field.")
    frequency = frequency.sort_values("Train_Frequency")
    frequency["Station_Label"] = frequency["Station_Name"] + " (" + frequency["Station_Code"] + ")"
    second.plotly_chart(
        px.bar(frequency, x="Train_Frequency", y="Station_Label", orientation="h", title="Top Busy Stations"),
        width="stretch",
    )

    valid = journeys.dropna(subset=["Duration_Hours"])
    st.plotly_chart(
        px.histogram(valid, x="Duration_Hours", nbins=35, title="Journey Duration Distribution", labels={"Duration_Hours": "Duration (hours)"}),
        width="stretch",
    )
    st.subheader("Data quality snapshot")
    if CLEAN_FILE.exists():
        quality_path = OUTPUTS / "tables" / "level3" / "level3_quality_summary.csv"
        if quality_path.exists():
            st.dataframe(pd.read_csv(quality_path), hide_index=True, width="stretch")
        else:
            st.success("Cleaned schedule is available; quality summary table is not generated.")
    else:
        st.warning("Showing the raw dataset. Complete Level 3 to switch the dashboard to the cleaned schedule.")


def render_level1(path: str, modified_ns: int, file_size: int) -> None:
    overview, summary, schema = basic_review_data(path, modified_ns, file_size)
    page_header("Level 1 – Basic Data Review", "Dataset dimensions, schema, endpoints, and station-record counts.")
    st.metric("Dataset dimensions", f"{summary['record_count']:,} × {summary['attribute_count']}")
    left, right = st.columns(2)
    left.subheader("Columns and data types")
    left.dataframe(schema, hide_index=True, width="stretch")
    with right:
        st.subheader("Station records per train")
        train_query = st.text_input(
            "Search exact train number",
            placeholder="Enter a train number",
            key="level1-train-search",
        )
        matching_trains = search_train_overview(overview, train_query)
        if train_query.strip() and matching_trains.empty:
            st.info(f"No train number {train_query.strip()} was found in the supplied dataset.")
        else:
            render_paged_table(
                matching_trains.sort_values("Station_Count", ascending=False),
                "level1-train-overview",
                height=430,
            )
    st.subheader("Minimum and maximum station records")
    minimum = overview[overview["Station_Count"].eq(summary["minimum_station_record_count"])]
    maximum = overview[overview["Station_Count"].eq(summary["maximum_station_record_count"])]
    st.write(f"Minimum: {summary['minimum_station_record_count']} records across {len(minimum):,} train(s). Maximum: {summary['maximum_station_record_count']} records.")
    render_paged_table(
        pd.concat([minimum.assign(Extreme="Minimum"), maximum.assign(Extreme="Maximum")]),
        "level1-stop-extremes",
    )
    st.caption("Endpoints follow the supplied SN sequence. Route_Number is constant in the inspected source dataset.")


def render_level2(path: str, modified_ns: int, file_size: int) -> None:
    standardized, time_issues, journeys, frequency = level2_data(
        path, modified_ns, file_size
    )
    page_header("Level 2 – Simple Data Processing", "Standardized schedule times, endpoint duration, duration bins, and station frequency.")
    left, right = st.columns(2)
    left.subheader("Standardized time sample")
    left.dataframe(standardized[["Train_No", "SN", "Arrival_time_original", "Arrival_time", "Departure_Time_original", "Departure_Time"]].head(100), hide_index=True, width="stretch")
    right.subheader("Journey durations")
    with right:
        render_paged_table(journeys, "level2-journeys")
    st.write(f"Missing or invalid time cells: {len(time_issues):,}")
    if not time_issues.empty:
        render_paged_table(time_issues, "level2-time-issues")
    st.caption("Duration categories use adjustable 4-hour and 12-hour thresholds; they are analytical bins, not official classifications.")
    st.subheader("Station-wise distinct train frequency")
    render_paged_table(frequency, "level2-station-frequency")


def render_level3(path: str, modified_ns: int, file_size: int) -> None:
    quality, missing_values, duplicates, order = level3_data(
        path, modified_ns, file_size
    )
    page_header("Level 3 – Data Quality", "Missing values, duplicate checks, sequence audit, and retained dataset.")
    st.dataframe(quality, hide_index=True, width="stretch")
    st.subheader("Missing values by field")
    st.dataframe(missing_values, hide_index=True, width="stretch")
    st.write({"exact duplicates removed": duplicates["duplicate_rows_removed"], "possible duplicate key rows": duplicates["possible_duplicate_rows"], **order})
    if CLEAN_FILE.exists():
        st.download_button("Download cleaned train schedule", CLEAN_FILE.read_bytes(), "cleaned_train_schedule.csv", "text/csv")
    else:
        st.warning("Run Level 3 to create the downloadable cleaned dataset.")
    st.markdown(load_markdown(OUTPUTS / "reports" / "level3_summary.md"))


def render_level4(path: str, modified_ns: int, file_size: int) -> None:
    page_header("Level 4 – Basic Analysis", "Duration comparisons, journey distribution, and high-traffic stations.")
    journeys, averages, frequency = level4_data(path, modified_ns, file_size)
    left, right = st.columns(2)
    left.plotly_chart(px.bar(averages, x="Duration_Category", y="Average_Duration_Hours", title="Average Duration by Route Type"), width="stretch")
    right.plotly_chart(px.bar(frequency.head(10).sort_values("Train_Frequency"), x="Train_Frequency", y="Station_Name", color="Station_Code", orientation="h", title="Top 10 High-Traffic Stations"), width="stretch")
    st.plotly_chart(px.histogram(journeys.dropna(subset=["Duration_Hours"]), x="Duration_Hours", nbins=35, title="Journey Duration Distribution"), width="stretch")
    st.markdown(load_markdown(OUTPUTS / "reports" / "level4_analysis_summary.md"))


def render_level5(path: str, modified_ns: int, file_size: int) -> None:
    page_header("Level 5 – Advanced Analysis", "Filtered station/train pivots, route and duration cross-tabulations, and comparative charts.")
    tables = level5_data(path, modified_ns, file_size)
    st.subheader("Station-wise train distribution")
    render_paged_table(tables["station_train_pivot"], "level5-train-pivot")
    left, right = st.columns(2)
    left.subheader("Station-wise route cross-tab")
    with left:
        render_paged_table(
            tables["station_route_crosstab"],
            "level5-route-crosstab",
            hide_index=False,
        )
    right.subheader("Station-wise duration cross-tab")
    with right:
        render_paged_table(
            tables["station_category_crosstab"],
            "level5-duration-crosstab",
            hide_index=False,
        )
    st.plotly_chart(px.bar(tables["route_distribution"], x=tables["route_distribution"].columns[0], y="Train_Frequency", title="Route-wise Train Frequency"), width="stretch")
    categories = tables["station_category_crosstab"].reset_index()
    if not categories.empty:
        categories["Station"] = categories["Station_Name"] + " (" + categories["Station_Code"] + ")"
        melted = categories.melt(id_vars="Station", value_vars=["Short", "Medium", "Long"], var_name="Duration category", value_name="Distinct trains")
        st.plotly_chart(px.bar(melted, x="Station", y="Distinct trains", color="Duration category", barmode="group", title="High-Traffic Stations Across Duration Groups"), width="stretch")
    st.markdown(load_markdown(OUTPUTS / "reports" / "level5_advanced_insights.md"))


def render_level6(path: str, modified_ns: int, file_size: int) -> None:
    page_header("Level 6 – Train Enquiry", "Search direct connections in the supplied schedule. Results are not real-time.")
    stations = station_options(path, modified_ns, file_size)
    labels = [f"{row.Station_Name} ({row.Station_Code})" for row in stations.itertuples(index=False)]
    if not labels:
        st.info("No station records are available for route enquiry.")
        return
    label_to_name = {label: row.Station_Name for label, row in zip(labels, stations.itertuples(index=False))}
    with st.form("train_enquiry"):
        source_label = st.selectbox("Source Station", labels, index=None, placeholder="Search source station")
        destination_label = st.selectbox("Destination Station", labels, index=None, placeholder="Search destination station")
        submitted = st.form_submit_button("Search trains", type="primary")
    if submitted:
        if not source_label or not destination_label:
            st.warning("Select both a source and destination station.")
        elif label_to_name[source_label] == label_to_name[destination_label]:
            st.info("Source and destination must be different stations.")
        else:
            matches = route_matches(
                path,
                modified_ns,
                file_size,
                label_to_name[source_label],
                label_to_name[destination_label],
            )
            if matches.empty:
                st.info(f"No direct train was found from {label_to_name[source_label]} to {label_to_name[destination_label]}.")
            else:
                st.success(f"Found {len(matches):,} direct train/route connection(s).")
                render_paged_table(matches, "level6-route-matches")
    st.caption("A match requires both stations in the same Train_No and Route_Number group, with source before destination in SN order.")


def main() -> None:
    st.set_page_config(page_title="Train Schedule Analytics", page_icon="🚆", layout="wide")
    load_css()
    st.sidebar.markdown("## TRAIN SCHEDULE\n### ANALYTICS")
    selection = st.sidebar.radio("Project sections", NAVIGATION, label_visibility="collapsed")
    st.sidebar.markdown("---")
    st.sidebar.caption("Project by Ramya Abothula\nPython Data Analysis Internship\nSysslan IT Solutions")
    pages = {
        "Dashboard Overview": render_overview,
        "Level 1 – Basic Data Review": render_level1,
        "Level 2 – Simple Data Processing": render_level2,
        "Level 3 – Data Quality": render_level3,
        "Level 4 – Basic Analysis": render_level4,
        "Level 5 – Advanced Analysis": render_level5,
        "Level 6 – Train Enquiry": render_level6,
    }
    if selection == "About Project":
        page_header("About Project", "Train Schedule Analysis and Interactive Route Enquiry System Using Python")
        st.write("Project by Ramya Abothula. Completed as part of a Python Data Analysis Internship at Sysslan IT Solutions.")
        st.write("The application analyzes the supplied CSV through six staged Python/Pandas modules. Streamlit is used only to present the calculated results and enquiry controls.")
        st.info("All results are derived from the supplied dataset. No train names, schedule times, or real-time statuses are invented.")
        st.write(f"Source: `{RAW_FILE.relative_to(PROJECT_ROOT)}`")
    else:
        try:
            source_path = schedule_path_for_page(selection)
            pages[selection](*schedule_cache_key(source_path))
        except (FileNotFoundError, pd.errors.ParserError, ValueError) as error:
            st.error(f"Unable to load the selected schedule data: {error}")


if __name__ == "__main__":
    main()