import pandas as pd

from api.service import build_analytics, build_reports, dispatch, find_trains_by_code


def sample_schedule():
    return pd.DataFrame(
        {
            "Train_No": [1, 1, 1, 2, 2, 3, 3],
            "SN": [1, 2, 3, 1, 2, 1, 2],
            "Station_Code": ["A", "X", "B", "A", "C", "B", "A"],
            "Station_Name": ["Alpha", "Crossing", "Beta", "Alpha", "Gamma", "Beta", "Alpha"],
            "Route_Number": [1, 1, 1, 1, 1, 1, 1],
            "Arrival_time": ["00:00:00", "23:40:00", "00:45:00", "00:00:00", "18:00:00", "10:00:00", "11:00:00"],
            "Departure_Time": ["23:30:00", "23:45:00", "00:50:00", "10:00:00", "18:05:00", "10:05:00", "11:05:00"],
            "Distance": [0, 10, 20, 0, 80, 0, 20],
        }
    )


def sample_transfer_schedule():
    return pd.DataFrame(
        {
            "Train_No": [10, 10, 20, 20],
            "SN": [1, 2, 1, 2],
            "Station_Code": ["A", "X", "X", "B"],
            "Station_Name": ["Alpha", "Crossing", "Crossing", "Beta"],
            "Route_Number": [1, 1, 1, 1],
            "Arrival_time": ["21:55:00", "23:00:00", "23:20:00", "00:30:00"],
            "Departure_Time": ["22:00:00", "23:05:00", "23:30:00", "00:35:00"],
        }
    )


def test_route_lookup_respects_codes_order_and_midnight_rollover():
    matches = find_trains_by_code(sample_schedule(), "A", "B")

    assert matches["Train_No"].tolist() == [1]
    assert matches.iloc[0]["Route_Sequence"] == "Alpha -> Crossing -> Beta"
    assert matches.iloc[0]["Estimated_Duration"] == "01:15:00"


def test_route_dispatch_finds_one_transfer_when_no_direct_train_exists():
    result = dispatch(
        "routes",
        {"source": ["A"], "destination": ["B"]},
        frame=sample_transfer_schedule(),
    )

    assert result["journeyType"] == "one-transfer"
    assert result["matchCount"] == 1
    match = result["matches"][0]
    assert match["Train_No"] == "10 + 20"
    assert match["Transfer_Station"] == "Crossing"
    assert match["Connection_Wait"] == "00:30:00"
    assert match["Estimated_Duration"] == "02:30:00"


def test_route_dispatch_prefers_direct_trains_over_transfer_fallback():
    result = dispatch(
        "routes",
        {"source": ["A"], "destination": ["B"]},
        frame=sample_schedule(),
    )

    assert result["journeyType"] == "direct"
    assert result["matchCount"] == 1


def test_route_dispatch_reports_none_when_no_direct_or_transfer_exists():
    result = dispatch(
        "routes",
        {"source": ["C"], "destination": ["B"]},
        frame=sample_schedule(),
    )

    assert result["journeyType"] == "none"
    assert result["matchCount"] == 0


def test_transfer_results_do_not_invent_duration_when_times_are_missing():
    schedule = sample_transfer_schedule()
    schedule.loc[1, "Arrival_time"] = pd.NA

    result = dispatch(
        "routes",
        {"source": ["A"], "destination": ["B"]},
        frame=schedule,
    )
    match = result["matches"][0]

    assert match["Connection_Wait"] is None
    assert match["Estimated_Duration"] is None


def test_analytics_calculates_group_metrics_and_filtering():
    schedule = sample_schedule()
    result = build_analytics(schedule)
    filtered = build_analytics(schedule, train_no="2")

    assert result["kpis"]["totalTrains"] == 3
    assert result["kpis"]["totalStations"] == 4
    assert result["kpis"]["totalRoutes"] == 3
    assert [item["count"] for item in result["trainDistribution"]] == [2, 1, 0]
    assert filtered["kpis"]["totalTrains"] == 1
    assert filtered["kpis"]["averageJourneyLabel"] == "8h 00m"


def test_analytics_filters_by_route_number():
    schedule = sample_schedule()
    schedule.loc[schedule["Train_No"] == 2, "Route_Number"] = 2

    filtered = dispatch("analytics", {"route": ["2"]}, frame=schedule)

    assert filtered["kpis"]["totalTrains"] == 1
    assert filtered["kpis"]["scheduleRecords"] == 2


def test_report_crosstabs_and_route_validation():
    schedule = sample_schedule()
    reports = build_reports(schedule)

    assert reports["dataset"]["rows"] == len(schedule)
    assert reports["level5"]["stationDurationCrosstab"]
    assert reports["level5"]["stationRouteCrosstab"]
    try:
        dispatch("routes", {"source": ["A"], "destination": ["A"]}, frame=schedule)
    except ValueError as error:
        assert "different" in str(error)
    else:
        raise AssertionError("Selecting the same station should be rejected.")
