# Level 3: Data Quality Checks

## What was checked

- Missing values in required schedule fields: 0; missing arrival/departure cells: 0. No missing times were filled.
- Duplicate rows removed: 0.
- Possible duplicate key rows retained for review: 0.
- Source-order issues: 0 route(s) have non-increasing `SN`; 5 have `SN` gaps; 1 do not start at `SN=1`.
- Distance decreases in source order: 0 route(s).

## Rules applied

- Blank schedule strings are normalized to missing values. Missing times and other required fields are never filled with invented values.
- Only exact duplicate rows (all source columns equal) are removed. Repeated train/route/sequence keys that differ elsewhere are reported but retained.
- Original row order is preserved. `SN` and `Distance` are audited; rows are not silently sorted or renumbered.

## Result

- Source rows: 186,074
- Verified rows: 186,074
- Rows retained: 186,074
- Rows excluded as exact duplicates: 0
- Rows corrected: 0 (normalization of blank strings is not treated as schedule correction)

The original raw dataset remains untouched; rows with missing important fields remain visible and are flagged for later analysis. This output is `data/processed/cleaned_train_schedule.csv`.
