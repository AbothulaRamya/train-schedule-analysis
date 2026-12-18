import pandas as pd
from PIL import Image

from src.level4_basic_analysis import build_level4_analysis, run_level4


def sample_schedule():
    return pd.DataFrame(
        {
            "Train_No": [1, 1, 2, 2, 3, 3],
            "SN": [1, 2, 1, 2, 1, 2],
            "Station_Code": ["A", "B", "A", "C", "D", "C"],
            "Station_Name": ["Alpha", "Beta", "Alpha", "Gamma", "Delta", "Gamma"],
            "Arrival_time": ["00:00:00", "02:00:00", "00:00:00", "06:00:00", "00:00:00", "15:00:00"],
            "Departure_Time": ["00:05:00", "02:05:00", "00:05:00", "06:05:00", "00:05:00", "15:05:00"],
        }
    )


def test_level4_uses_duration_categories_and_distinct_train_frequency():
    journeys, averages, stations = build_level4_analysis(sample_schedule())

    assert set(journeys["Duration_Category"]) == {"Short", "Medium", "Long"}
    assert averages["Journey_Count"].sum() == 3
    assert stations.iloc[0]["Station_Name"] == "Alpha"
    assert stations.iloc[0]["Train_Frequency"] == 2


def test_run_level4_saves_tables_charts_and_observations(tmp_path):
    input_path = tmp_path / "sample.csv"
    sample_schedule().to_csv(input_path, index=False)

    result = run_level4(
        input_path=input_path,
        table_dir=tmp_path / "tables",
        charts_dir=tmp_path / "charts",
        report_dir=tmp_path / "reports",
    )

    assert result["journey_groups"] == 3
    for chart in result["charts"].values():
        with Image.open(chart) as image:
            assert image.width > 0 and image.height > 0
    report = (tmp_path / "reports" / "level4_analysis_summary.md").read_text(encoding="utf-8")
    assert "highest frequency" in report
    assert (tmp_path / "tables" / "level4_top_stations.csv").exists()