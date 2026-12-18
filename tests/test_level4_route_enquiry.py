import pandas as pd

from src.level4_route_enquiry import find_trains_between_stations, run_level4


def test_find_trains_between_stations_returns_routes_in_order():
    frame = pd.DataFrame(
        {
            "Train_No": [1, 1, 1, 2, 2, 2, 3, 3],
            "SN": [1, 2, 3, 1, 2, 3, 1, 2],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Beta", "Gamma", "Delta", "Alpha", "Omega"],
            "Arrival_time": ["00:00:00", "00:30:00", "01:00:00", "00:20:00", "00:45:00", "01:10:00", "00:00:00", "00:40:00"],
            "Departure_Time": ["00:05:00", "00:35:00", "01:05:00", "00:25:00", "00:50:00", "01:15:00", "00:05:00", "00:45:00"],
            "Distance": [0, 10, 20, 10, 20, 30, 0, 15],
        }
    )

    matches = find_trains_between_stations(frame, "Alpha", "Gamma")

    assert matches["Train_No"].tolist() == [1]
    assert matches["Route_Sequence"].tolist() == ["Alpha -> Beta -> Gamma"]


def test_run_level4_creates_matches_and_report(tmp_path):
    input_path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Train_No": [10, 10, 10, 11, 11],
            "SN": [1, 2, 3, 1, 2],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Gamma", "Alpha"],
            "Arrival_time": ["00:00:00", "00:30:00", "01:00:00", "00:00:00", "00:40:00"],
            "Departure_Time": ["00:05:00", "00:35:00", "01:05:00", "00:05:00", "00:45:00"],
            "Distance": [0, 20, 40, 0, 50],
        }
    ).to_csv(input_path, index=False)

    summary = run_level4(
        input_path=input_path,
        output_dir=tmp_path / "tables",
        report_dir=tmp_path / "reports",
        start_station="Alpha",
        end_station="Gamma",
        limit=10,
    )

    assert summary["matches_found"] == 1
    assert (tmp_path / "tables" / "level4_route_matches.csv").exists()
    assert (tmp_path / "reports" / "level4_route_enquiry.md").exists()
