import pandas as pd

from src.level3_data_quality import (
    handle_missing_schedule_values,
    remove_duplicate_train_records,
    run_level3,
    verify_station_order,
)


def test_handle_missing_schedule_values_does_not_invent_times():
    frame = pd.DataFrame(
        {
            "Train_No": [1, 1, 1],
            "SN": [1, 2, 3],
            "Station_Code": ["A", "B", "C"],
            "Station_Name": ["Alpha", "Beta", "Gamma"],
            "Arrival_time": ["10:00:00", None, "11:00:00"],
            "Departure_Time": ["10:05:00", "10:10:00", "11:05:00"],
            "Distance": [0, 10, 20],
        }
    )

    cleaned, audit = handle_missing_schedule_values(frame)

    assert pd.isna(cleaned.loc[1, "Arrival_time"])
    assert audit["missing_schedule_cells"] == 1
    assert audit["filled_from_previous"] == 0
    assert audit["filled_from_next"] == 0
    assert cleaned["Departure_Time"].notna().all()


def test_remove_duplicate_train_records_removes_exact_duplicates():
    frame = pd.DataFrame(
        {
            "Train_No": [1, 1],
            "SN": [1, 1],
            "Station_Code": ["A", "A"],
            "Station_Name": ["Alpha", "Alpha"],
            "Arrival_time": ["10:00:00", "10:00:00"],
            "Departure_Time": ["10:10:00", "10:10:00"],
            "Distance": [0, 0],
        }
    )

    cleaned, audit = remove_duplicate_train_records(frame)

    assert len(cleaned) == 1
    assert audit["duplicate_rows_removed"] == 1


def test_verify_station_order_preserves_source_order_and_reports_issues():
    frame = pd.DataFrame(
        {
            "Train_No": [1, 1, 1],
            "SN": [3, 1, 2],
            "Station_Code": ["C", "A", "B"],
            "Station_Name": ["Gamma", "Alpha", "Beta"],
            "Arrival_time": ["12:00:00", "10:00:00", "11:00:00"],
            "Departure_Time": ["12:05:00", "10:05:00", "11:05:00"],
            "Distance": [30, 0, 10],
        }
    )

    ordered, audit = verify_station_order(frame)

    assert ordered["SN"].tolist() == [3, 1, 2]
    assert audit["route_order_issues"] == 1
    assert audit["distance_order_issues"] == 1


def test_run_level3_creates_verified_dataset_and_summary_files(tmp_path):
    input_path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Train_No": [7, 7, 8],
            "SN": [2, 1, 1],
            "Station_Code": ["B", "A", "C"],
            "Station_Name": ["Beta", "Alpha", "Delta"],
            "Arrival_time": ["12:00:00", "10:00:00", "14:00:00"],
            "Departure_Time": ["12:05:00", "10:10:00", "14:10:00"],
            "Distance": [10, 0, 5],
        }
    ).to_csv(input_path, index=False)

    summary = run_level3(
        input_path=input_path,
        processed_dir=tmp_path / "processed",
        table_dir=tmp_path / "tables",
        report_dir=tmp_path / "reports",
    )

    assert summary["verified_rows"] == 3
    assert (tmp_path / "processed" / "cleaned_train_schedule.csv").exists()
    assert (tmp_path / "tables" / "level3_quality_summary.csv").exists()
    assert (tmp_path / "reports" / "level3_summary.md").exists()
