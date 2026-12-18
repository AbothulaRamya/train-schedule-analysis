import pandas as pd
import pytest

from src.level2_data_processing import (
    build_journey_duration_summary,
    build_station_frequency,
    classify_duration_categories,
    standardize_schedule_times,
)


def test_standardize_times_preserves_original_and_flags_invalid_values():
    source = pd.DataFrame(
        {
            "Train_No": [1, 1],
            "SN": [1, 2],
            "Station_Code": ["A", "B"],
            "Station_Name": ["Alpha", "Beta"],
            "Arrival_time": [" 00:00:00 ", "bad"],
            "Departure_Time": ["00:05:00", None],
        }
    )

    standardized, issues = standardize_schedule_times(source)

    assert standardized.loc[0, "Arrival_time"] == "00:00:00"
    assert standardized.loc[1, "Arrival_time"] is pd.NA
    assert standardized.loc[1, "Arrival_time_original"] == "bad"
    assert pd.isna(standardized.loc[1, "Departure_Time_original"])
    assert len(issues) == 2
    assert set(issues["issue"]) == {"invalid", "missing"}


def test_journey_duration_handles_midnight_and_route_variations():
    schedule = pd.DataFrame(
        {
            "Train_No": [1, 1, 1, 1],
            "Route_Number": [1, 1, 2, 2],
            "SN": [1, 2, 1, 2],
            "Station_Name": ["A", "B", "A", "C"],
            "Arrival_time": ["23:00:00", "01:00:00", "10:00:00", "12:30:00"],
            "Departure_Time": ["23:30:00", "01:05:00", "10:15:00", "12:35:00"],
        }
    )

    journeys = build_journey_duration_summary(schedule).set_index("Route_Number")

    assert journeys.loc[1, "Journey_Duration"] == "01:30:00"
    assert journeys.loc[2, "Journey_Duration"] == "02:15:00"
    assert len(journeys) == 2


def test_duration_categories_use_configurable_thresholds_and_skip_missing():
    journeys = pd.DataFrame({"Duration_Hours": [2.0, 5.0, 14.0, pd.NA]})

    classified = classify_duration_categories(journeys, short_max_hours=3, medium_max_hours=10)

    assert classified["Duration_Category"].tolist()[:3] == ["Short", "Medium", "Long"]
    assert pd.isna(classified.loc[3, "Duration_Category"])
    with pytest.raises(ValueError, match="thresholds"):
        classify_duration_categories(journeys, short_max_hours=10, medium_max_hours=5)


def test_missing_endpoint_time_makes_duration_unavailable():
    schedule = pd.DataFrame(
        {
            "Train_No": [9, 9],
            "SN": [1, 2],
            "Arrival_time": [pd.NA, "11:00:00"],
            "Departure_Time": [pd.NA, "11:05:00"],
        }
    )

    journey = build_journey_duration_summary(schedule).iloc[0]

    assert pd.isna(journey["Duration_Hours"])
    assert journey["Duration_Status"] == "missing endpoint schedule time"


def test_station_frequency_counts_distinct_train_numbers():
    schedule = pd.DataFrame(
        {
            "Train_No": [1, 1, 2],
            "Station_Code": ["A", "A", "A"],
            "Station_Name": ["Alpha", "Alpha", "Alpha"],
        }
    )

    frequency = build_station_frequency(schedule)

    assert frequency.loc[0, "Train_Frequency"] == 2