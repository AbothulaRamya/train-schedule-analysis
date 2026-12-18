import pandas as pd

from dashboard.app import search_train_overview


def test_train_number_search_matches_exact_values_and_handles_missing_numbers():
    overview = pd.DataFrame(
        {
            "Train_No": [10103, 10104],
            "Station_Count": [12, 8],
        }
    )

    match = search_train_overview(overview, " 10103 ")
    missing = search_train_overview(overview, "99999")
    all_trains = search_train_overview(overview, "")

    assert match["Train_No"].tolist() == [10103]
    assert missing.empty
    assert len(all_trains) == 2
