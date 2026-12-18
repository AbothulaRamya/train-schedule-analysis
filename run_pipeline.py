"""Run the complete train schedule analysis pipeline from Levels 1 through 6."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.level1_basic_review import run_level1
from src.level2_data_processing import run_level2
from src.level3_data_quality import run_level3
from src.level4_basic_analysis import run_level4
from src.level5_advanced_analysis import run_level5
from src.level6_train_enquiry import run_enquiry


PROJECT_ROOT = Path(__file__).resolve().parent


def run_full_pipeline(start_station: str = "MADGOAN JN.", end_station: str = "SAWANTWADI R", limit: int = 5) -> dict[str, object]:
    """Execute all project stages in the expected order."""
    level1 = run_level1()
    level2 = run_level2()
    level3 = run_level3()
    cleaned_input = PROJECT_ROOT / "data" / "processed" / "cleaned_train_schedule.csv"
    level4 = run_level4(input_path=cleaned_input)
    level5 = run_level5(input_path=cleaned_input)
    level6 = run_enquiry(
        source_station=start_station,
        destination_station=end_station,
        input_path=cleaned_input,
        limit=limit,
    )

    return {
        "level1": level1,
        "level2": level2,
        "level3": level3,
        "level4": level4,
        "level5": level5,
        "level6": level6,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full train schedule analysis pipeline.")
    parser.add_argument("--start", default="MADGOAN JN.", help="Starting station for journey queries")
    parser.add_argument("--end", default="SAWANTWADI R", help="Destination station for journey queries")
    parser.add_argument("--limit", type=int, default=5, help="Maximum number of route matches to show")
    args = parser.parse_args()

    result = run_full_pipeline(start_station=args.start, end_station=args.end, limit=args.limit)
    print("Complete project pipeline finished")
    print(f"Level 1 trains: {result['level1']['train_count']:,}")
    print(f"Level 2 routes: {result['level2']['journey_groups']:,}")
    print(f"Level 3 verified rows: {result['level3']['verified_rows']:,}")
    print(f"Level 4 durations calculated: {result['level4']['durations_calculated']:,}")
    print(f"Level 5 route-number groups: {result['level5']['route_number_count']:,}")
    print(f"Level 6 direct matches: {result['level6']['matches_found']}")


if __name__ == "__main__":
    main()
