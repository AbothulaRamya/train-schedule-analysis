# Level 1: Basic Data Review

## Dataset overview

- Schedule records (rows): 186,074
- Attributes (columns): 12
- Dataset dimensions (rows, columns): `186,074 x 12`
- Train groups: 11,113

## Column names

`SN`, `Train_No`, `Station_Code`, `1A`, `2A`, `3A`, `SL`, `Station_Name`, `Route_Number`, `Arrival_time`, `Departure_Time`, `Distance`

## Field types inferred by Pandas

- `SN`: `int64`
- `Train_No`: `int64`
- `Station_Code`: `str`
- `1A`: `int64`
- `2A`: `int64`
- `3A`: `int64`
- `SL`: `int64`
- `Station_Name`: `str`
- `Route_Number`: `int64`
- `Arrival_time`: `str`
- `Departure_Time`: `str`
- `Distance`: `int64`

## Definitions used

- `Train_No` identifies a train group. `Route_Number` is 1 for every row in this dataset and is not a useful grouping key here.
- Stations are ordered by ascending `SN` within each train. The `(Train_No, SN)` key is unique.
- Station-record count is the number of schedule rows for each train. Intermediate stops, excluding both endpoints, are also reported as station-record count minus two.
- 5 train groups have a gap greater than one between successive supplied `SN` values. 1 other group(s) begin at an `SN` value other than 1. Their supplied sequence values are retained; they are not renumbered.

## Stop extremes

- Fewest station records: 2 (1,249 train(s)); train number(s): 557, 3305, 3306, 5715, 5716, 8001, 8002, 8581, 8582, 12049, ... (1,249 total; see CSV for all)
- Most station records: 118 (1 train(s)); train number(s): 53041
- Intermediate-stop range: 0 to 116.

See `outputs/tables/level1/level1_train_overview.csv` for every train's endpoints and counts, and `outputs/tables/level1/level1_stop_extremes.csv` for every train tied at either station-record extreme.
