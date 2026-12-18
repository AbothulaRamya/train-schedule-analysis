import pandas as pd
from PIL import Image

from src.level5_advanced_analysis import build_level5_tables, run_level5


def sample_schedule():
    return pd.DataFrame(
        {
            "Train_No": [1, 1, 2, 2, 3, 3, 4, 4],
            "Route_Number": [1, 1, 1, 1, 2, 2, 2, 2],
            "SN": [1, 2, 1, 2, 1, 2, 1, 2],
            "Station_Code": ["A", "B", "A", "C", "A", "B", "D", "C"],
            "Station_Name": ["Alpha", "Beta", "Alpha", "Gamma", "Alpha", "Beta", "Delta", "Gamma"],
            "Arrival_time": ["00:00:00", "02:00:00", "00:00:00", "06:00:00", "00:00:00", "15:00:00", "00:00:00", "02:00:00"],
            "Departure_Time": ["00:05:00", "02:05:00", "00:05:00", "06:05:00", "00:05:00", "15:05:00", "00:05:00", "02:05:00"],
        }
    )


def test_level5_builds_route_and_station_cross_tabs():
    tables = build_level5_tables(sample_schedule(), station_limit=3, train_limit=3)

    assert tables["route_distribution"].set_index("Route_Number")["Train_Frequency"].to_dict() == {1: 2, 2: 2}
    assert tables["station_route_crosstab"].loc[("A", "Alpha"), "Route_1"] == 2
    assert tables["station_route_crosstab"].loc[("A", "Alpha"), "Route_2"] == 1
    assert list(tables["station_category_crosstab"].columns) == ["Short", "Medium", "Long"]
    assert tables["station_train_pivot"].shape[0] <= 3
    assert tables["station_train_pivot"].shape[1] <= 3


def test_run_level5_saves_pivots_charts_and_data_based_insights(tmp_path):
    input_path = tmp_path / "sample.csv"
    sample_schedule().to_csv(input_path, index=False)

    result = run_level5(
        input_path=input_path,
        table_dir=tmp_path / "tables",
        charts_dir=tmp_path / "charts",
        report_dir=tmp_path / "reports",
        station_limit=3,
        train_limit=3,
    )

    assert result["route_number_count"] == 2
    assert (tmp_path / "tables" / "level5_station_route_crosstab.csv").exists()
    assert (tmp_path / "tables" / "level5_station_train_pivot.csv").exists()
    for chart in result["charts"].values():
        with Image.open(chart) as image:
            assert image.width > 0 and image.height > 0
    report = (tmp_path / "reports" / "level5_advanced_insights.md").read_text(encoding="utf-8")
    assert "data-based insights" in report.lower()