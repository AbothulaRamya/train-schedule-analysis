import pandas as pd

from src.level5_visual_analysis import build_route_summary_for_visuals, run_level5


def test_build_route_summary_for_visuals_classifies_routes():
    schedule = pd.DataFrame(
        {
            "Train_No": [10, 10, 10, 11, 11, 11, 12, 12],
            "SN": [1, 2, 3, 1, 2, 3, 1, 2],
            "Station_Code": ["A", "B", "C", "D", "E", "F", "G", "H"],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta"],
            "Arrival_time": ["00:00:00", "00:20:00", "00:40:00", "00:00:00", "00:30:00", "00:50:00", "00:00:00", "00:25:00"],
            "Departure_Time": ["00:05:00", "00:25:00", "00:45:00", "00:05:00", "00:35:00", "00:55:00", "00:05:00", "00:30:00"],
            "Distance": [0, 20, 40, 0, 30, 60, 0, 10],
        }
    )

    summary = build_route_summary_for_visuals(schedule)

    assert set(summary["Route_Type"].unique()) == {"Short", "Medium", "Long"}
    assert summary["Total_Stations"].sum() == 8


def test_run_level5_creates_summary_and_charts(tmp_path):
    input_path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Train_No": [20, 20, 20, 21, 21],
            "SN": [1, 2, 3, 1, 2],
            "Station_Code": ["A", "B", "C", "D", "E"],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"],
            "Arrival_time": ["00:00:00", "00:15:00", "00:35:00", "00:00:00", "00:20:00"],
            "Departure_Time": ["00:05:00", "00:20:00", "00:40:00", "00:05:00", "00:25:00"],
            "Distance": [0, 10, 25, 0, 15],
        }
    ).to_csv(input_path, index=False)

    result = run_level5(
        input_path=input_path,
        output_dir=tmp_path / "charts",
        table_dir=tmp_path / "tables",
        report_dir=tmp_path / "reports",
    )

    assert result["route_count"] == 2
    assert (tmp_path / "charts" / "level5_route_type_distribution.png").exists()
    assert (tmp_path / "charts" / "level5_top_stations.png").exists()
    assert (tmp_path / "tables" / "level5_route_summary.csv").exists()
    assert (tmp_path / "reports" / "level5_summary.md").exists()
