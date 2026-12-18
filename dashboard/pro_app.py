"""Professional Streamlit dashboard for train schedule analysis."""
from __future__ import annotations

import sys
from pathlib import Path
from datetime import datetime
import base64

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.level1_basic_review import build_train_overview
from src.level2_data_processing import build_journey_duration_summary, build_station_frequency, classify_duration_categories
from src.level3_data_quality import build_quality_summary, handle_missing_schedule_values, remove_duplicate_train_records, verify_station_order
from src.level4_basic_analysis import build_level4_analysis
from src.level5_advanced_analysis import build_level5_tables

RAW_FILE = PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
CLEAN_FILE = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
ASSETS = PROJECT_ROOT / "assets" / "images"


def image_data_uri(path: Path) -> str:
    """Embed a project-owned image so it remains available offline."""
    if not path.exists():
        return ""
    mime = "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


@st.cache_data(show_spinner="Loading supplied train schedule...")
def load_schedule() -> pd.DataFrame:
    path = CLEAN_FILE if CLEAN_FILE.exists() else RAW_FILE
    if not path.exists():
        raise FileNotFoundError(f"Schedule dataset not found: {path}")
    schedule = pd.read_csv(path)
    if "Arrival_time" in schedule:
        schedule["Arrival_time"] = schedule["Arrival_time"].astype("string")
    if "Departure_Time" in schedule:
        schedule["Departure_Time"] = schedule["Departure_Time"].astype("string")
    return schedule


def duration_text(hours: float) -> str:
    if pd.isna(hours):
        return "N/A"
    total_minutes = max(0, int(round(float(hours) * 60)))
    h, m = divmod(total_minutes, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def station_labels(schedule: pd.DataFrame) -> pd.DataFrame:
    return (schedule[["Station_Code", "Station_Name"]].dropna()
            .drop_duplicates().sort_values(["Station_Name", "Station_Code"], kind="stable")
            .reset_index(drop=True))


def direct_trains(schedule: pd.DataFrame, source_code: str, destination_code: str) -> pd.DataFrame:
    if not source_code or not destination_code or source_code == destination_code:
        return pd.DataFrame(columns=["Train_No", "Departure_Time", "Arrival_Time", "Estimated_Duration", "Route_Number"])

    group_cols = ["Train_No"] + (["Route_Number"] if "Route_Number" in schedule else [])
    matches = []
    for keys, route in schedule.groupby(group_cols, sort=False, dropna=False):
        ordered = route.sort_values("SN", kind="stable").copy()
        start_rows = ordered.index[ordered["Station_Code"].astype(str).str.strip() == source_code].tolist()
        end_rows = ordered.index[ordered["Station_Code"].astype(str).str.strip() == destination_code].tolist()
        if not start_rows or not end_rows:
            continue

        pair_found = False
        for start_position in range(len(ordered)):
            if str(ordered.iloc[start_position]["Station_Code"]).strip() != source_code:
                continue
            for end_position in range(start_position + 1, len(ordered)):
                if str(ordered.iloc[end_position]["Station_Code"]).strip() != destination_code:
                    continue
                pair_found = True
                break
            if pair_found:
                break
        if not pair_found:
            continue

        start = ordered.iloc[start_position]
        end = ordered.iloc[end_position]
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
                h, rem = divmod(seconds, 3600)
                m, s = divmod(rem, 60)
                duration = f"{h:02d}:{m:02d}:{s:02d}"
            except ValueError:
                duration = pd.NA

        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        matches.append({
            "Train_No": key_tuple[0],
            "Route_Number": key_tuple[1] if len(key_tuple) > 1 else pd.NA,
            "Departure_Time": departure if pd.notna(departure) else "Unavailable",
            "Arrival_Time": arrival if pd.notna(arrival) else "Unavailable",
            "Estimated_Duration": duration if pd.notna(duration) else "Unavailable",
            "Source": start["Station_Name"],
            "Destination": end["Station_Name"],
        })

    if not matches:
        return pd.DataFrame(columns=["Train_No", "Departure_Time", "Arrival_Time", "Estimated_Duration", "Route_Number"])
    result = pd.DataFrame(matches)
    return result.sort_values(["Departure_Time", "Train_No"], kind="stable").reset_index(drop=True)


def load_css() -> None:
    css = (PROJECT_ROOT / "dashboard" / "pro_styles.css")
    if css.exists():
        st.markdown(f"<style>{css.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_header() -> None:
    train = ASSETS / "train_header.png"
    bg = image_data_uri(train)
    st.markdown(f"""
    <div class="rail-header" style="--train-bg:url('{bg}')">
      <div><h1>Train Schedule Analysis &amp; Route Enquiry System</h1>
      <p>Explore • Analyze • Plan Your Journey</p></div>
    </div>
    """, unsafe_allow_html=True)


def apply_filters(schedule: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.markdown("<div class='sidebar-brand'><div>🚆</div><strong>TrainAnalytics</strong><span>Smart Rail Insights</span></div>", unsafe_allow_html=True)
    st.sidebar.markdown("<div class='nav-label'>NAVIGATION</div>", unsafe_allow_html=True)
    nav_items = [
        ("Dashboard", "🏠  Dashboard"),
        ("Route Enquiry", "🔎  Route Enquiry"),
        ("Analysis Reports", "📊  Analysis Reports"),
        ("About", "ℹ️  About"),
    ]
    if "sidebar_page" not in st.session_state:
        st.session_state.sidebar_page = "Dashboard"
    for page_key, label in nav_items:
        button_type = "primary" if st.session_state.sidebar_page == page_key else "secondary"
        if st.sidebar.button(label, key=f"nav_{page_key}", use_container_width=True, type=button_type):
            st.session_state.sidebar_page = page_key
            st.rerun()
    page = st.session_state.sidebar_page

    st.sidebar.markdown("<div class='filter-title'>FILTERS</div>", unsafe_allow_html=True)
    station_names = ["All Stations"] + sorted(schedule["Station_Name"].dropna().astype(str).unique().tolist())
    station = st.sidebar.selectbox("Station", station_names, index=0)
    train_values = ["All Trains"] + sorted(schedule["Train_No"].dropna().unique().tolist(), key=str)
    train = st.sidebar.selectbox("Train number", train_values[:501], index=0)
    journey = classify_duration_categories(build_journey_duration_summary(schedule))
    category = st.sidebar.selectbox("Route category", ["All Categories", "Short", "Medium", "Long"])

    filtered = schedule.copy()
    if station != "All Stations":
        filtered = filtered[filtered["Station_Name"] == station]
    if train != "All Trains":
        filtered = filtered[filtered["Train_No"] == train]

    if category != "All Categories":
        valid_routes = journey[journey["Duration_Category"] == category]["Train_No"].tolist()
        filtered = filtered[filtered["Train_No"].isin(valid_routes)]

    if st.sidebar.button("Reset Filters", use_container_width=True):
        st.rerun()

    sidebar_train = image_data_uri(ASSETS / "train_sidebar.png")
    st.sidebar.markdown(f"<div class='sidebar-footer'><img src='{sidebar_train}' alt='Indian train'><b>Project by</b><br>Ramya Abothula<br><span>Internship Project</span><br>Sysslan IT Solutions<br><em>#SysslanITSolutions</em></div>", unsafe_allow_html=True)

    return filtered, page


def kpi_cards(schedule: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(schedule))
    train_count = int(schedule["Train_No"].nunique())
    station_count = int(schedule["Station_Name"].nunique())
    route_count = int(schedule[["Train_No", "Route_Number"]].drop_duplicates().shape[0]) if "Route_Number" in schedule else train_count
    avg = journeys["Duration_Hours"].dropna()
    avg_duration = float(avg.mean()) if not avg.empty else 0.0
    cards = [("🚆", "Total Trains", f"{train_count:,}"), ("📍", "Total Stations", f"{station_count:,}"),
             ("🕘", "Avg Journey Duration", duration_text(avg_duration)), ("⌖", "Total Routes", f"{route_count:,}")]
    cols = st.columns(4, gap="medium")
    for col, (icon, title, value) in zip(cols, cards):
        col.markdown(f'<div class="kpi-card"><div class="kpi-icon">{icon}</div><div><span>{title}</span><strong>{value}</strong></div></div>', unsafe_allow_html=True)


def chart_cards(schedule: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(schedule))
    averages = (journeys.dropna(subset=["Duration_Hours", "Duration_Category"])
                .groupby("Duration_Category", as_index=False)["Duration_Hours"].mean())
    averages = averages.set_index("Duration_Category").reindex(["Short", "Medium", "Long"]).reset_index()
    averages["Duration_Hours"] = pd.to_numeric(averages["Duration_Hours"], errors="coerce").fillna(0)

    frequency = build_station_frequency(schedule)
    cols = st.columns(3, gap="medium")

    fig1 = go.Figure(go.Bar(x=["Short Route", "Medium Route", "Long Route"], y=averages["Duration_Hours"],
                            marker_color=["#3B82F6", "#FF9630", "#22A665"],
                            text=[f"{v:.1f}h" for v in averages["Duration_Hours"]], textposition="outside",
                            hovertemplate="%{x}: %{y:.2f} hours<extra></extra>"))
    fig1.update_layout(title="Journey Duration by Route Type", height=290, margin=dict(l=50,r=15,t=45,b=40),
                       yaxis_title="Duration (Hours)", plot_bgcolor="white", paper_bgcolor="white",
                       yaxis=dict(gridcolor="#E5ECF5"), showlegend=False)
    cols[0].plotly_chart(fig1, use_container_width=True, config={"displayModeBar":False})

    top = frequency.head(5).sort_values("Train_Frequency", ascending=True)
    fig2 = go.Figure(go.Bar(x=top["Train_Frequency"], y=top["Station_Name"], orientation="h", marker_color="#2478E8",
                            text=top["Train_Frequency"], textposition="outside",
                            hovertemplate="%{y}: %{x:,} distinct trains<extra></extra>"))
    fig2.update_layout(title="Top 5 High-Traffic Stations", height=290, margin=dict(l=100,r=20,t=45,b=40),
                       xaxis_title="Train Count", plot_bgcolor="white", paper_bgcolor="white",
                       xaxis=dict(gridcolor="#E5ECF5"))
    cols[1].plotly_chart(fig2, use_container_width=True, config={"displayModeBar":False})

    counts = journeys["Duration_Category"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    fig3 = go.Figure(go.Pie(labels=["Short Route", "Medium Route", "Long Route"], values=counts,
                            hole=.58, marker=dict(colors=["#3B82F6", "#FF9630", "#22A665"]),
                            textinfo="none", hovertemplate="%{label}: %{percent}<extra></extra>"))
    fig3.update_layout(title="Train Distribution", height=290, margin=dict(l=10,r=10,t=45,b=10),
                       legend=dict(orientation="v", x=1, y=.5),
                       annotations=[dict(text="100%", x=.5,y=.5,font=dict(size=18),showarrow=False)], paper_bgcolor="white")
    cols[2].plotly_chart(fig3, use_container_width=True, config={"displayModeBar":False})


def route_card(schedule: pd.DataFrame) -> None:
    st.markdown("<div class='section-title'>🚆 Interactive Route Enquiry</div>", unsafe_allow_html=True)
    left, right = st.columns([1.05, 1.95], gap="medium")
    options = station_labels(schedule)
    labels = [f"{r.Station_Name} ({r.Station_Code})" for r in options.itertuples(index=False)]
    code_by_label = {f"{r.Station_Name} ({r.Station_Code})": str(r.Station_Code) for r in options.itertuples(index=False)}

    with left:
        source = st.selectbox("Source Station", [None] + labels, format_func=lambda x: "Search source station" if x is None else x, key="route_source")
        destination = st.selectbox("Destination Station", [None] + labels, format_func=lambda x: "Search destination station" if x is None else x, key="route_destination")
        search = st.button("🔎  Find Direct Trains", type="primary", use_container_width=True)

    with right:
        matches = pd.DataFrame()
        if search:
            if not source or not destination:
                st.warning("Please select both stations.")
            elif source == destination:
                st.info("Source and destination must be different stations.")
            else:
                with st.spinner("Searching valid direct routes..."):
                    matches = direct_trains(schedule, code_by_label[source], code_by_label[destination])
        if not matches.empty:
            st.success(f"Direct Trains Found: {len(matches):,}")
            table = matches[["Train_No", "Departure_Time", "Arrival_Time", "Estimated_Duration", "Route_Number"]].rename(columns={
                "Train_No":"Train Number", "Departure_Time":"Departure", "Arrival_Time":"Arrival",
                "Estimated_Duration":"Duration", "Route_Number":"Route"})
            st.dataframe(table, hide_index=True, use_container_width=True, height=230)
        elif search and source and destination and source != destination:
            st.info("No valid direct train was found for this station pair.")


def bottom_cards(schedule: pd.DataFrame) -> None:
    journeys = classify_duration_categories(build_journey_duration_summary(schedule))
    frequency = build_station_frequency(schedule)
    valid = journeys["Duration_Hours"].dropna()
    avg = duration_text(float(valid.mean())) if not valid.empty else "N/A"
    counts = journeys["Duration_Category"].value_counts().reindex(["Short", "Medium", "Long"], fill_value=0)
    total = int(counts.sum())
    long_pct = float(counts["Long"] / total * 100) if total else 0.0
    dominant = counts.idxmax() if total else "No"
    busiest = (f"{frequency.iloc[0]['Station_Name']} is the busiest station with {int(frequency.iloc[0]['Train_Frequency']):,} distinct trains."
               if not frequency.empty else "No station frequency data is available.")

    cols = st.columns([1,1,.55], gap="medium")
    insights = [busiest, f"{dominant} routes form the largest route category.", f"Average journey duration is {avg}.", f"Long routes account for {long_pct:.1f}% of categorized journeys."]
    cols[0].markdown("<div class='info-card'><h3>💡 Key Insights</h3>" + "".join(f"<p><b>✓</b> {x}</p>" for x in insights) + "</div>", unsafe_allow_html=True)
    cols[1].markdown("""<div class='info-card'><h3>🚀 About This Project</h3><p>A comprehensive analysis of Indian train schedules with an interactive route enquiry system, built using Python, Pandas, and Data Visualization techniques.</p><div class='hashtags'>#SysslanITSolutions &nbsp; #SysslanProjects &nbsp; #TrainAnalytics</div></div>""", unsafe_allow_html=True)
    
    python_asset = image_data_uri(ASSETS / "python_brand.png")
    cols[2].markdown(f"<div class='python-card'><img src='{python_asset}' alt='Python branding'><strong>Powered by Python</strong><span>Data • Analysis • Innovation</span></div>", unsafe_allow_html=True)


def render_dashboard(schedule: pd.DataFrame) -> None:
    kpi_cards(schedule)
    chart_cards(schedule)
    route_card(schedule)
    bottom_cards(schedule)


def render_route_page(schedule: pd.DataFrame) -> None:
    st.markdown("<div class='page-title'><h2>Route Enquiry</h2><p>Search direct station-to-station train connections</p></div>", unsafe_allow_html=True)
    route_card(schedule)


def render_reports(schedule: pd.DataFrame) -> None:
    st.markdown("<div class='page-title'><h2>Analysis Reports</h2><p>Detailed six-level internship analysis</p></div>", unsafe_allow_html=True)
    tabs = st.tabs(["Level 1", "Level 2", "Level 3", "Level 4", "Level 5", "Level 6"])
    with tabs[0]:
        overview = build_train_overview(schedule)
        st.dataframe(overview, hide_index=True, use_container_width=True)
        st.download_button("Download Level 1 CSV", overview.to_csv(index=False).encode(), "level1_train_overview.csv", "text/csv")
    with tabs[1]:
        journeys = classify_duration_categories(build_journey_duration_summary(schedule))
        st.dataframe(journeys, hide_index=True, use_container_width=True)
        st.download_button("Download Level 2 CSV", journeys.to_csv(index=False).encode(), "level2_journey_duration.csv", "text/csv")
    with tabs[2]:
        checked, missing = handle_missing_schedule_values(schedule)
        deduplicated, duplicates = remove_duplicate_train_records(checked)
        _, order = verify_station_order(deduplicated)
        quality = build_quality_summary(schedule, missing, duplicates, order, deduplicated)
        st.dataframe(quality, hide_index=True, use_container_width=True)
    with tabs[3]:
        journeys, averages, frequency = build_level4_analysis(schedule)
        st.dataframe(frequency.head(20), hide_index=True, use_container_width=True)
    with tabs[4]:
        tables = build_level5_tables(schedule)
        st.dataframe(tables["station_train_pivot"], use_container_width=True)
    with tabs[5]:
        st.info("Use the Route Enquiry page or select a station pair below.")
        route_card(schedule)


def render_about(schedule: pd.DataFrame) -> None:
    st.markdown("""
    <div class='about-page'><h2>About This Project</h2>
    <p><b>Train Schedule Analysis &amp; Interactive Route Enquiry System</b></p>
    <p><b>Project by:</b> Ramya Abothula<br><b>Internship organization:</b> Sysslan IT Solutions</p>
    <h3>Objective</h3><p>Analyze the supplied Indian train schedule and provide verified direct-route enquiry using actual schedule data.</p>
    <h3>Six Internship Levels</h3><p>1. Dataset Review · 2. Data Processing · 3. Data Quality · 4. Basic Analysis · 5. Advanced Pivot/Crosstab · 6. Direct Route Enquiry</p>
    <h3>Technologies</h3><p>Python · Pandas · NumPy · Matplotlib · Seaborn · Plotly · Streamlit</p>
    <h3>Dataset</h3><p>186,074 schedule records × 12 columns. Route results are schedule-derived and not real-time.</p>
    </div>
    """, unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="TrainAnalytics | Sysslan IT Solutions", page_icon="🚆", layout="wide", initial_sidebar_state="expanded")
    load_css()
    try:
        schedule = load_schedule()
    except Exception as error:
        st.error(str(error))
        st.stop()

    filtered, page = apply_filters(schedule)
    render_header()

    if page == "Dashboard":
        render_dashboard(filtered if not filtered.empty else schedule)
    elif page == "Route Enquiry":
        render_route_page(filtered if not filtered.empty else schedule)
    elif page == "Analysis Reports":
        render_reports(filtered if not filtered.empty else schedule)
    else:
        render_about(schedule)


if __name__ == "__main__":
    main()
