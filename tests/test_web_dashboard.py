import pandas as pd

from src.web_dashboard import (
    build_dashboard_analytics,
    build_route_table_html,
    build_station_query_summary,
    build_station_suggestion_list,
    render_dashboard_html,
)


def test_build_station_query_summary_counts_matches():
    df = pd.DataFrame(
        {
            "Train_No": [1, 1, 2],
            "SN": [1, 2, 1],
            "Station_Name": ["Alpha", "Beta", "Gamma"],
            "Departure_Time": ["00:05:00", "00:35:00", "00:10:00"],
            "Arrival_time": ["00:00:00", "00:30:00", "00:00:00"],
        }
    )

    summary = build_station_query_summary(df, "Alpha", "Beta")

    assert summary["matches_found"] == 1
    assert summary["first_train"] == 1


def test_build_route_table_html_includes_route_rows():
    rows = [
        {"Train_No": 1, "Route_Sequence": "Alpha -> Beta", "Departure_Time": "00:05:00", "Arrival_Time": "00:35:00"},
        {"Train_No": 2, "Route_Sequence": "Alpha -> Gamma", "Departure_Time": "01:05:00", "Arrival_Time": "01:40:00"},
    ]

    html = build_route_table_html(rows)

    assert "Alpha -&gt; Beta" in html
    assert "<table" in html


def test_render_dashboard_html_includes_station_suggestions():
    schedule = pd.DataFrame(
        {"Station_Name": ["Alpha", "Beta", "Gamma", "Alpha"]}
    )

    html = render_dashboard_html("", "", suggestions=build_station_suggestion_list(schedule))

    assert "datalist" in html.lower()
    assert "Alpha" in html
    assert "Beta" in html


def test_build_dashboard_analytics_summarizes_routes_and_stations():
    schedule = pd.DataFrame(
        {
            "Train_No": [10, 10, 11, 11, 12, 12],
            "SN": [1, 2, 1, 2, 1, 2],
            "Station_Code": ["A", "B", "A", "C", "D", "C"],
            "Station_Name": ["Alpha", "Beta", "Alpha", "Gamma", "Delta", "Gamma"],
            "Arrival_time": ["00:00:00", "00:30:00", "00:00:00", "01:00:00", "00:00:00", "02:00:00"],
            "Departure_Time": ["00:05:00", "00:35:00", "00:05:00", "01:05:00", "00:05:00", "02:05:00"],
            "Distance": [0, 10, 0, 30, 0, 60],
        }
    )

    analytics = build_dashboard_analytics(schedule)

    assert analytics["route_count"] == 3
    assert analytics["station_count"] == 4
    assert analytics["schedule_rows"] == 6
    assert sum(analytics["route_counts"].values()) == 3
    assert analytics["top_stations"][0] == {"name": "Alpha", "code": "A", "frequency": 2}


def test_render_dashboard_html_displays_analytics_view():
    analytics = {
        "route_count": 3,
        "station_count": 4,
        "schedule_rows": 6,
        "route_counts": {"Short": 1, "Medium": 1, "Long": 1},
        "top_stations": [{"name": "Alpha", "code": "A", "frequency": 2}],
    }

    html = render_dashboard_html(view="analytics", analytics=analytics)

    assert "Train Schedule Analytics" in html
    assert "Route length mix" in html
    assert "Busiest stations" in html
    assert "Schedule-derived analysis" in html
