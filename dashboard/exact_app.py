"""Exact reference-layout Streamlit dashboard backed by Dataset1.csv."""
from __future__ import annotations

import base64
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.level2_data_processing import (
    build_journey_duration_summary,
    build_station_frequency,
    classify_duration_categories,
)

RAW = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
CLEAN = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
ASSETS = PROJECT_ROOT / "assets" / "images"


@st.cache_data(show_spinner="Loading train schedule…")
def load_data() -> pd.DataFrame:
    path = CLEAN if CLEAN.exists() else RAW
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    frame = pd.read_csv(path)
    for column in ("Arrival_time", "Departure_Time"):
        if column in frame:
            frame[column] = frame[column].astype("string")
    return frame


def img_uri(name: str) -> str:
    path = ASSETS / name
    if not path.exists():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def hms(hours: float) -> str:
    if pd.isna(hours):
        return "N/A"
    minutes = max(0, int(round(float(hours) * 60)))
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def load_css() -> None:
    css = PROJECT_ROOT / "dashboard" / "exact_final.css"
    if css.exists():
        st.markdown(f"<style>{css.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def station_options(frame: pd.DataFrame) -> pd.DataFrame:
    return (
        frame[["Station_Code", "Station_Name"]]
        .dropna()
        .drop_duplicates()
        .sort_values(["Station_Name", "Station_Code"])
        .reset_index(drop=True)
    )


def find_direct_trains(frame: pd.DataFrame, source_code: str, destination_code: str) -> pd.DataFrame:
    if not source_code or not destination_code or source_code == destination_code:
        return pd.DataFrame()
    group_columns = ["Train_No"] + (["Route_Number"] if "Route_Number" in frame else [])
    rows = []
    for keys, route in frame.groupby(group_columns, sort=False, dropna=False):
        ordered = route.sort_values("SN", kind="stable").copy()
        ordered["Station_Code"] = ordered["Station_Code"].astype(str).str.strip()
        start_index = None
        end_index = None
        for i in range(len(ordered)):
            if ordered.iloc[i]["Station_Code"] == source_code:
                start_index = i
                for j in range(i + 1, len(ordered)):
                    if ordered.iloc[j]["Station_Code"] == destination_code:
                        end_index = j
                        break
            if end_index is not None:
                break
        if start_index is None or end_index is None:
            continue

        start = ordered.iloc[start_index]
        end = ordered.iloc[end_index]
        departure = start.get("Departure_Time", pd.NA)
        arrival = end.get("Arrival_time", pd.NA)
        duration = pd.NA
        if pd.notna(departure) and pd.notna(arrival):
            try:
                dep = datetime.strptime(str(departure), "%H:%M:%S")
                arr = datetime.strptime(str(arrival), "%H:%M:%S")
                seconds = int((arr - dep).total_seconds())
                if seconds < 0:
                    seconds += 24 * 3600
                hours, remainder = divmod(seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                duration = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            except ValueError:
                duration = pd.NA

        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        rows.append({
            "Train_No": key_tuple[0],
            "Departure_Time": departure if pd.notna(departure) else "Unavailable",
            "Arrival_Time": arrival if pd.notna(arrival) else "Unavailable",
            "Estimated_Duration": duration if pd.notna(duration) else "Unavailable",
            "Route_Number": key_tuple[1] if len(key_tuple) > 1 else pd.NA,
        })

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["Departure_Time", "Train_No"], kind="stable").reset_index(drop=True)


def sidebar(page: str) -> str:
    sidebar_html = """
    <div class="sb-brand">
      <div class="sb-logo">🚆</div>
      <strong>TrainAnalytics</strong>
      <span>Smart Rail Insights</span>
    </div>
    """
    st.sidebar.markdown(sidebar_html, unsafe_allow_html=True)
    st.sidebar.markdown('<div class="nav-label">&nbsp;</div>', unsafe_allow_html=True)

    items = [
        ("Dashboard", "⌂", "Dashboard"),
        ("Route Enquiry", "⌕", "Route Enquiry"),
        ("Analysis Reports", "▥", "Analysis Reports"),
        ("About", "ⓘ", "About"),
    ]
    for key, icon, label in items:
        kind = "primary" if key == page else "secondary"
        if st.sidebar.button(f"{icon}   {label}", key=f"nav-{key}", use_container_width=True, type=kind):
            st.session_state.exact_page = key
            st.rerun()

    sidebar_img = img_uri("train_sidebar.png")
    footer = (
        f"<div class='sb-footer'><img src='{sidebar_img}' alt='Indian passenger train'>"
        "<b>Project by</b><br>Ramya Abothula<br><span>Internship Project</span>"
        "<br>Sysslan IT Solutions<br><em>#SysslanITSolutions</em></div>"
    )
    st.sidebar.markdown(footer, unsafe_allow_html=True)
    return st.session_state.exact_page


def header() -> None:
    header_img = img_uri("train_header.png")
    st.markdown(
        f"<div class='top-header' style='--header-train:url({header_img})'>"
        "<div><h1>Train Schedule Analysis &amp; Route Enquiry System</h1>"
        "<p>Explore • Analyze • Plan Your Journey</p></div></div>",
        unsafe_allow_html=True,
    )


def kpis(frame: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(frame))
    valid = journeys["Duration_Hours"].dropna()
    avg = float(valid.mean()) if not valid.empty else 0.0
    route_count = int(frame[["Train_No", "Route_Number"]].drop_duplicates().shape[0]) if "Route_Number" in frame else int(frame["Train_No"].nunique())

    cards = [
        ("🚆", "Total Trains", f'{frame["Train_No"].nunique():,}'),
        ("📍", "Total Stations", f'{frame["Station_Name"].nunique():,}'),
        ("◷", "Avg Journey Duration", hms(avg)),
        ("⌘", "Total Routes", f"{route_count:,}"),
    ]
    cols = st.columns(4, gap="small")
    for col, (icon, title, value) in zip(cols, cards):
        col.markdown(
            f"<div class='kpi-card'><div class='kpi-icon'>{icon}</div>"
            f"<div class='kpi-text'><span>{title}</span><strong>{value}</strong></div></div>",
            unsafe_allow_html=True,
        )


def charts(frame: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(frame))
    averages = (
        journeys.dropna(subset=["Duration_Hours", "Duration_Category"])
        .groupby("Duration_Category", as_index=False)["Duration_Hours"].mean()
        .set_index("Duration_Category")
        .reindex(["Short", "Medium", "Long"])
        .reset_index()
    )
    averages["Duration_Hours"] = pd.to_numeric(averages["Duration_Hours"], errors="coerce").fillna(0)

    frequency = build_station_frequency(frame)
    cols = st.columns(3, gap="small")

    duration = go.Figure(go.Bar(
        x=["Short Route", "Medium Route", "Long Route"],
        y=averages["Duration_Hours"],
        marker_color=["#3B82F6", "#FF9630", "#22A665"],
        text=[f"{value:.1f}h" for value in averages["Duration_Hours"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{x}: %{y:.2f} hours<extra></extra>",
    ))
    duration.update_layout(
        title=dict(text="Journey Duration by Route Type", font=dict(size=14, color="#082E64")), height=220,
        margin=dict(l=46, r=12, t=42, b=38),
        yaxis_title="Duration (Hours)", plot_bgcolor="white", paper_bgcolor="white",
        yaxis=dict(gridcolor="#DDE6F2", range=[0, max(1, float(averages["Duration_Hours"].max()) * 1.18)], tickfont=dict(size=10, color="#082E64"), title_font=dict(color="#082E64")),
        xaxis=dict(tickfont=dict(size=10, color="#082E64"), title_font=dict(color="#082E64")), showlegend=False,
    )
    cols[0].plotly_chart(duration, use_container_width=True, config={"displayModeBar": False})

    top = frequency.head(5).sort_values("Train_Frequency", ascending=True)
    traffic = go.Figure(go.Bar(
        x=top["Train_Frequency"], y=top["Station_Name"], orientation="h",
        marker_color="#2478E8", text=[f'{int(v):,}' for v in top["Train_Frequency"]],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:,} distinct trains<extra></extra>",
    ))
    traffic.update_layout(
        title=dict(text="Top 5 High-Traffic Stations", font=dict(size=14, color="#082E64")), height=220,
        margin=dict(l=105, r=28, t=42, b=38), xaxis_title="Train Count",
        plot_bgcolor="white", paper_bgcolor="white", xaxis=dict(gridcolor="#DDE6F2", tickfont=dict(size=10, color="#082E64"), title_font=dict(color="#082E64")),
        yaxis=dict(tickfont=dict(size=10, color="#082E64")),
    )
    cols[1].plotly_chart(traffic, use_container_width=True, config={"displayModeBar": False})

    counts = journeys["Duration_Category"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    total = int(counts.sum())
    percentages = counts / total if total else counts * 0
    labels = ["Short Route", "Medium Route", "Long Route"]
    donut = go.Figure(go.Pie(
        labels=labels, values=counts.tolist(), hole=.58,
        marker=dict(colors=["#3B82F6", "#FF9630", "#22A665"]),
        textinfo="none", sort=False,
        hovertemplate="%{label}: %{percent}<extra></extra>",
    ))
    legend_labels = [f"{label}  {pct:.1%}" for label, pct in zip(labels, percentages)]
    donut.update_traces(showlegend=True)
    donut.update_layout(
        title=dict(text="Train Distribution", font=dict(size=14, color="#082E64")), height=220,
        margin=dict(l=10, r=8, t=42, b=8), showlegend=True,
        legend=dict(title=None, x=.99, y=.5, xanchor="left", font=dict(size=9),
                    itemwidth=36),
        annotations=[dict(text="100%", x=.43, y=.50, showarrow=False,
                          font=dict(size=17, color="#082E64"))],
    )
    cols[2].plotly_chart(donut, use_container_width=True, config={"displayModeBar": False})


def route_card(frame: pd.DataFrame) -> None:
    st.markdown('<div class="section-title"><span>▰</span> Interactive Route Enquiry</div>', unsafe_allow_html=True)
    left, right = st.columns([1.03, 1.97], gap="small")
    options = station_options(frame)
    labels = [f"{row.Station_Name} ({row.Station_Code})" for row in options.itertuples(index=False)]
    code_for_label = {f"{row.Station_Name} ({row.Station_Code})": str(row.Station_Code) for row in options.itertuples(index=False)}

    source_default = next((label for label in labels if "(NDLS)" in label), None)
    destination_default = next((label for label in labels if "(BCT)" in label), None)
    with left:
        source = st.selectbox("Source Station", [None] + labels,
                              index=([None] + labels).index(source_default) if source_default else 0,
                              format_func=lambda x: "Search source station" if x is None else x,
                              key="exact-source")
        destination = st.selectbox("Destination Station", [None] + labels,
                                   index=([None] + labels).index(destination_default) if destination_default else 0,
                                   format_func=lambda x: "Search destination station" if x is None else x,
                                   key="exact-destination")
        search = st.button("⌕   Find Direct Trains", use_container_width=True, type="primary")

    with right:
        outer = st.columns([1.78, .72], gap="small")
        with outer[0]:
            if not source or not destination:
                if search:
                    st.warning("Please select both stations.")
                else:
                    st.markdown('<div class="route-placeholder"><strong>Direct Trains</strong><span>Select stations and search</span></div>', unsafe_allow_html=True)
            elif source == destination:
                st.info("Source and destination must be different stations.")
            else:
                query_key = (code_for_label[source], code_for_label[destination])
                if search or st.session_state.get("route_query_key") != query_key:
                    with st.spinner("Searching direct trains…"):
                        matches = find_direct_trains(frame, *query_key)
                    st.session_state.route_query_key = query_key
                    st.session_state.route_matches = matches
                else:
                    matches = st.session_state.get("route_matches", pd.DataFrame())
                if matches.empty:
                    st.info("No direct train was found for this station pair.")
                else:
                    st.markdown(f'<div class="direct-count">✓ &nbsp; Direct Trains Found: {len(matches):,}</div>', unsafe_allow_html=True)
                    table = matches.rename(columns={
                        "Train_No": "Train Number",
                        "Departure_Time": "Departure",
                        "Arrival_Time": "Arrival",
                        "Estimated_Duration": "Duration",
                        "Route_Number": "Route",
                    })
                    st.dataframe(table[["Train Number", "Departure", "Arrival", "Duration", "Route"]],
                                 hide_index=True, use_container_width=True, height=130)
                    st.download_button("Download matches CSV", table.to_csv(index=False).encode("utf-8"),
                                       file_name="direct_route_matches.csv", mime="text/csv",
                                       key="download-direct-route")
        with outer[1]:
            route_img = img_uri("train_route.png")
            st.markdown(
                f"<div class='route-photo'><img src='{route_img}' alt='Indian passenger train'>"
                "<div>Travel Smart, Travel Better</div></div>", unsafe_allow_html=True,
            )


def bottom(frame: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(frame))
    frequency = build_station_frequency(frame)
    valid = journeys["Duration_Hours"].dropna()
    avg = hms(float(valid.mean())) if not valid.empty else "N/A"
    counts = journeys["Duration_Category"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    total = int(counts.sum())
    long_pct = float(counts["Long"] / total * 100) if total else 0.0
    dominant = counts.idxmax() if total else "N/A"
    busiest = f'{frequency.iloc[0]["Station_Name"]} is the busiest station with {int(frequency.iloc[0]["Train_Frequency"]):,} distinct trains.' if not frequency.empty else "No station frequency data is available."

    cols = st.columns([1, 1, .55], gap="small")
    insights = [
        busiest,
        f"{dominant} routes form the largest route category.",
        f"Average journey duration is {avg}.",
        f"Long routes account for {long_pct:.1f}% of categorized journeys.",
    ]
    cols[0].markdown('<div class="info-card"><h3>💡 &nbsp; Key Insights</h3>' + ''.join(f'<p><b>✓</b>{text}</p>' for text in insights) + '</div>', unsafe_allow_html=True)
    cols[1].markdown('<div class="info-card"><h3>🚀 &nbsp; About This Project</h3><p>A comprehensive analysis of Indian train schedules with an interactive route enquiry system, built using Python, Pandas, and Data Visualization techniques.</p><div class="hashtags">#SysslanITSolutions &nbsp; #SysslanProjects &nbsp; #TrainAnalytics</div></div>', unsafe_allow_html=True)
    python_img = img_uri("python_brand.png")
    cols[2].markdown(
        f"<div class='python-card'><img src='{python_img}' alt='Powered by Python'><strong>Powered by Python</strong><span>Data • Analysis • Innovation</span></div>",
        unsafe_allow_html=True,
    )


def dashboard(frame: pd.DataFrame) -> None:
    kpis(frame)
    charts(frame)
    route_card(frame)
    bottom(frame)


def reports(frame: pd.DataFrame) -> None:
    st.markdown('<div class="page-title"><h2>Analysis Reports</h2><p>Detailed six-level analysis</p></div>', unsafe_allow_html=True)
    tabs = st.tabs(["Level 1", "Level 2", "Level 3", "Level 4", "Level 5", "Level 6"])
    journeys = classify_duration_categories(build_journey_duration_summary(frame))
    frequency = build_station_frequency(frame)
    with tabs[0]:
        level1 = frame.groupby("Train_No", as_index=False).agg(Station_Count=("SN", "size"))
        st.dataframe(level1, hide_index=True, use_container_width=True)
        st.download_button("Download Level 1 CSV", level1.to_csv(index=False).encode("utf-8"), "level1_train_overview.csv", "text/csv")
    with tabs[1]:
        st.dataframe(journeys, hide_index=True, use_container_width=True)
        st.download_button("Download Level 2 CSV", journeys.to_csv(index=False).encode("utf-8"), "level2_journey_duration.csv", "text/csv")
    with tabs[2]:
        quality = pd.DataFrame({"Missing Values": frame.isna().sum(), "Data Type": frame.dtypes.astype(str)})
        st.dataframe(quality, use_container_width=True)
        st.download_button("Download Level 3 CSV", quality.to_csv().encode("utf-8"), "level3_quality_summary.csv", "text/csv")
    with tabs[3]:
        st.dataframe(frequency, hide_index=True, use_container_width=True)
        st.download_button("Download Level 4 CSV", frequency.to_csv(index=False).encode("utf-8"), "level4_station_frequency.csv", "text/csv")
    with tabs[4]:
        top = frequency.head(20)["Station_Name"].tolist()
        pivot = pd.crosstab(frame[frame["Station_Name"].isin(top)]["Station_Name"], frame[frame["Station_Name"].isin(top)]["Train_No"])
        st.dataframe(pivot, use_container_width=True)
        st.download_button("Download Level 5 CSV", pivot.to_csv().encode("utf-8"), "level5_station_train_pivot.csv", "text/csv")
    with tabs[5]:
        route_card(frame)


def about() -> None:
    st.markdown("""
    <div class="about-page"><h2>About This Project</h2>
    <p><b>Train Schedule Analysis &amp; Interactive Route Enquiry System</b></p>
    <p><b>Project by:</b> Ramya Abothula<br><b>Internship organization:</b> Sysslan IT Solutions</p>
    <h3>Project Abstract</h3><p>This project turns the supplied Indian railway timetable into an end-to-end analytics and direct-route enquiry application. It reviews the source schema, standardizes clock values, validates schedule sequence and data quality, calculates overnight-aware train journey durations, summarizes station traffic, and builds pivot/crosstab analysis. The interactive dashboard reports only figures calculated from Dataset1.csv and searches trains by Train_No and ordered station sequence. It is schedule-based, not real-time, and does not invent train names or frequencies.</p>
    <h3>Objective</h3><p>Analyze the supplied train timetable, calculate verified journey metrics, and provide direct station-to-station route enquiry.</p>
    <h3>Six internship levels</h3><p>Dataset Review · Data Processing · Data Quality · Basic Analysis · Advanced Pivot/Crosstab · Direct Route Enquiry</p>
    <h3>Technologies</h3><p>Python · Pandas · NumPy · Plotly · Streamlit · Matplotlib · Seaborn</p>
    <h3>Dataset</h3><p>186,074 rows × 12 columns. Results are schedule-derived and not real-time information.</p>
    </div>
    """, unsafe_allow_html=True)


def apply_sidebar_filters(frame: pd.DataFrame) -> pd.DataFrame:
    """Apply dashboard filters and preserve selections in Streamlit session state."""
    with st.sidebar.expander("Filters", expanded=False):
        station_names = ["All Stations"] + sorted(frame["Station_Name"].dropna().astype(str).unique().tolist())
        train_numbers = ["All Trains"] + sorted(frame["Train_No"].dropna().unique().tolist(), key=str)
        route_numbers = ["All Routes"] + sorted(frame["Route_Number"].dropna().unique().tolist(), key=str) if "Route_Number" in frame else ["All Routes"]

        st.session_state.setdefault("filter_station", "All Stations")
        st.session_state.setdefault("filter_train", "All Trains")
        st.session_state.setdefault("filter_category", "All Categories")
        st.session_state.setdefault("filter_route", "All Routes")

        station_choice = st.selectbox("Station", station_names,
                                      index=station_names.index(st.session_state.filter_station) if st.session_state.filter_station in station_names else 0,
                                      key="station-filter-exact")
        train_choice = st.selectbox("Train number", train_numbers[:501],
                                    index=train_numbers[:501].index(st.session_state.filter_train) if st.session_state.filter_train in train_numbers[:501] else 0,
                                    key="train-filter-exact")
        category_choice = st.selectbox("Route category", ["All Categories", "Short", "Medium", "Long"], key="category-filter-exact")
        route_choice = st.selectbox("Route number", route_numbers,
                                    index=route_numbers.index(st.session_state.filter_route) if st.session_state.filter_route in route_numbers else 0,
                                    key="route-filter-exact")

        st.session_state.filter_station = station_choice
        st.session_state.filter_train = train_choice
        st.session_state.filter_category = category_choice
        st.session_state.filter_route = route_choice

        if st.button("Reset Filters", key="reset-exact-filter", use_container_width=True):
            st.session_state.filter_station = "All Stations"
            st.session_state.filter_train = "All Trains"
            st.session_state.filter_category = "All Categories"
            st.session_state.filter_route = "All Routes"
            st.rerun()

    filtered = frame.copy()
    if st.session_state.filter_station != "All Stations":
        serving_trains = frame.loc[
            frame["Station_Name"] == st.session_state.filter_station, "Train_No"
        ].unique()
        filtered = filtered[filtered["Train_No"].isin(serving_trains)]
    if st.session_state.filter_train != "All Trains":
        filtered = filtered[filtered["Train_No"] == st.session_state.filter_train]
    if "Route_Number" in filtered and st.session_state.filter_route != "All Routes":
        filtered = filtered[filtered["Route_Number"] == st.session_state.filter_route]
    if st.session_state.filter_category != "All Categories":
        journeys = classify_duration_categories(build_journey_duration_summary(frame))
        train_ids = journeys.loc[journeys["Duration_Category"] == st.session_state.filter_category, "Train_No"].tolist()
        filtered = filtered[filtered["Train_No"].isin(train_ids)]
    return filtered


def main() -> None:
    st.set_page_config(page_title="TrainAnalytics", page_icon="🚆", layout="wide", initial_sidebar_state="expanded")
    load_css()
    try:
        frame = load_data()
    except Exception as error:
        st.error(str(error))
        st.stop()

    if "exact_page" not in st.session_state:
        st.session_state.exact_page = "Dashboard"
    page = sidebar(st.session_state.exact_page)
    header()

    filtered_frame = apply_sidebar_filters(frame)

    if page == "Dashboard":
        dashboard(filtered_frame)
    elif page == "Route Enquiry":
        st.markdown('<div class="page-title"><h2>Route Enquiry</h2><p>Search direct station-to-station train connections</p></div>', unsafe_allow_html=True)
        route_card(filtered_frame)
    elif page == "Analysis Reports":
        reports(filtered_frame)
    else:
        about()


if __name__ == "__main__":
    main()
