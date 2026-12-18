import pandas as pd
import pytest

from src.level6_interactive_enquiry import find_route_matches, run_level6
from src.level6_train_enquiry import find_direct_trains, get_station_options


def test_find_route_matches_returns_ordered_connections():
    frame = pd.DataFrame(
        {
            "Train_No": [50, 50, 50, 51, 51],
            "SN": [1, 2, 3, 1, 2],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Gamma", "Alpha"],
            "Departure_Time": ["00:05:00", "00:35:00", "01:05:00", "00:05:00", "00:45:00"],
            "Arrival_time": ["00:00:00", "00:30:00", "01:00:00", "00:00:00", "00:40:00"],
            "Distance": [0, 10, 20, 0, 15],
        }
    )

    matches = find_route_matches(frame, "Alpha", "Gamma")

    assert matches["Train_No"].tolist() == [50]
    assert matches["Route_Sequence"].tolist() == ["Alpha -> Beta -> Gamma"]


def test_run_level6_creates_query_files(tmp_path):
    input_path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Train_No": [60, 60, 60, 61, 61],
            "SN": [1, 2, 3, 1, 2],
            "Station_Name": ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"],
            "Departure_Time": ["00:05:00", "00:35:00", "01:05:00", "00:05:00", "00:25:00"],
            "Arrival_time": ["00:00:00", "00:30:00", "01:00:00", "00:00:00", "00:20:00"],
            "Distance": [0, 10, 20, 0, 15],
        }
    ).to_csv(input_path, index=False)

    result = run_level6(
        input_path=input_path,
        output_dir=tmp_path / "tables",
        report_dir=tmp_path / "reports",
        start_station="Alpha",
        end_station="Gamma",
        limit=5,
    )

    assert result["matches_found"] == 1
    assert (tmp_path / "tables" / "level6_route_matches.csv").exists()
    assert (tmp_path / "reports" / "level6_route_enquiry.md").exists()


def test_source_equal_to_destination_returns_no_trains():
    frame = pd.DataFrame(
        {"Train_No": [1, 1], "SN": [1, 2], "Station_Name": ["Alpha", "Beta"]}
    )

    assert find_direct_trains(frame, "Alpha", "Alpha").empty


def test_no_matching_train_returns_empty_results():
    frame = pd.DataFrame(
        {"Train_No": [1, 1], "SN": [1, 2], "Station_Name": ["Alpha", "Beta"]}
    )

    assert find_direct_trains(frame, "Alpha", "Missing").empty


def test_destination_before_source_is_not_returned():
    frame = pd.DataFrame(
        {"Train_No": [1, 1, 1], "SN": [1, 2, 3], "Station_Name": ["Beta", "Middle", "Alpha"]}
    )

    assert find_direct_trains(frame, "Alpha", "Beta").empty


def test_missing_endpoint_schedule_times_are_not_fabricated():
    frame = pd.DataFrame(
        {
            "Train_No": [1, 1],
            "SN": [1, 2],
            "Station_Name": ["Alpha", "Beta"],
            "Departure_Time": [pd.NA, "11:00:00"],
            "Arrival_time": ["10:00:00", pd.NA],
        }
    )

    match = find_direct_trains(frame, "Alpha", "Beta").iloc[0]

    assert pd.isna(match["Departure_Time"])
    assert pd.isna(match["Arrival_Time"])
    assert pd.isna(match["Estimated_Duration"])


def test_multiple_route_variations_are_searched_independently():
    frame = pd.DataFrame(
        {
            "Train_No": [7, 7, 7, 7],
            "Route_Number": [1, 1, 2, 2],
            "SN": [1, 2, 1, 2],
            "Station_Name": ["Alpha", "Beta", "Beta", "Alpha"],
            "Departure_Time": ["09:00:00", "10:00:00", "11:00:00", "12:00:00"],
            "Arrival_time": ["08:55:00", "10:05:00", "10:55:00", "12:05:00"],
        }
    )

    matches = find_direct_trains(frame, "Alpha", "Beta")

    assert matches["Route_Number"].tolist() == [1]


def test_station_options_use_actual_codes_and_names():
    frame = pd.DataFrame(
        {
            "Station_Code": ["B", "A", "A"],
            "Station_Name": ["Beta", "Alpha", "Alpha"],
        }
    )

    options = get_station_options(frame)

    assert options.to_dict("records") == [
        {"Station_Code": "A", "Station_Name": "Alpha"},
        {"Station_Code": "B", "Station_Name": "Beta"},
    ]
