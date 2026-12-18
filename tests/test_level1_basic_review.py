import pandas as pd
import pytest

from src.level1_basic_review import build_train_overview, render_summary, summarize_level1


def test_build_train_overview_orders_stations_and_counts_intermediate_stops():
    stations = pd.DataFrame(
        {
            "Train_No": [20, 10, 20, 10, 20],
            "SN": [3, 2, 1, 1, 2],
            "Station_Name": ["End B", "Middle A", "Start B", "Start A", "Middle B"],
        }
    )

    overview = build_train_overview(stations).set_index("Train_No")

    assert overview.loc[10, "Starting_Station"] == "Start A"
    assert overview.loc[10, "Ending_Station"] == "Middle A"
    assert overview.loc[10, "Stop_Count"] == 0
    assert overview.loc[20, "Starting_Station"] == "Start B"
    assert overview.loc[20, "Ending_Station"] == "End B"
    assert overview.loc[20, "Station_Count"] == 3
    assert overview.loc[20, "Stop_Count"] == 1


def test_summary_includes_all_trains_tied_at_stop_extremes():
    stations = pd.DataFrame(
        {
            "Train_No": [1, 1, 2, 2, 3, 3, 3],
            "SN": [1, 2, 1, 2, 1, 2, 3],
            "Station_Name": ["A", "B", "C", "D", "E", "F", "G"],
        }
    )
    overview = build_train_overview(stations)

    summary = summarize_level1(stations, overview)

    assert summary["record_count"] == 7
    assert summary["attribute_count"] == 3
    assert summary["dimensions"] == (7, 3)
    assert summary["column_names"] == ["Train_No", "SN", "Station_Name"]
    assert summary["minimum_stop_count"] == 0
    assert summary["minimum_train_numbers"] == [1, 2]
    assert summary["maximum_stop_count"] == 1
    assert summary["maximum_train_numbers"] == [3]
    assert summary["minimum_station_record_count"] == 2
    assert summary["minimum_station_record_train_numbers"] == [1, 2]
    assert summary["maximum_station_record_count"] == 3
    assert summary["maximum_station_record_train_numbers"] == [3]

    report = render_summary(summary)
    assert "7 x 3" in report
    assert "`Train_No`, `SN`, `Station_Name`" in report


def test_build_train_overview_rejects_missing_required_columns():
    with pytest.raises(ValueError, match="missing required columns"):
        build_train_overview(pd.DataFrame({"Train_No": [1], "SN": [1]}))


def test_build_train_overview_rejects_a_train_with_only_one_station():
    stations = pd.DataFrame(
        {"Train_No": [1], "SN": [1], "Station_Name": ["Only station"]}
    )

    with pytest.raises(ValueError, match="at least a starting and ending station"):
        build_train_overview(stations)


def test_build_train_overview_rejects_ambiguous_station_order():
    stations = pd.DataFrame(
        {
            "Train_No": [1, 1],
            "SN": [1, 1],
            "Station_Name": ["First", "Other first"],
        }
    )

    with pytest.raises(ValueError, match="pair must be unique"):
        build_train_overview(stations)