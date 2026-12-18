# Level 2: Simple Data Processing

## Results

- Train/route groups: 11,113
- Durations calculated: 11,113
- Groups without a reliable duration: 0
- Missing or invalid time cells: 0
- Short (at most 4 hours): 7,384
- Medium (over 4 and at most 12 hours): 2,428
- Long (over 12 hours): 1,301

## Assumptions

- Journey duration uses the first station's departure and final station's arrival in ascending `SN` order. If the end clock time is earlier than the start, one midnight rollover is applied.
- `Route_Number` is included in the group key when present. In this source it is constant at 1, so `Train_No` identifies the observed groups.
- Duration categories use configurable analyst-selected thresholds of 4 and 12 hours; these are not official railway classifications.
- Original arrival and departure values are retained in the standardized schedule. Missing or invalid endpoint values are not invented and make that group's duration unavailable.

## Busiest stations

Frequency is the number of distinct `Train_No` values at each station code/name pair.

- CST-MUMBAI (CSMT): 1,027 distinct trains
- KALYAN JN (KYN): 828 distinct trains
- THANE (TNA): 796 distinct trains
- SEALDAH (SDAH): 745 distinct trains
- CHENNAI BEAC (MSB): 738 distinct trains
- HOWRAH JN. (HWH): 699 distinct trains
- DADAR (DR): 567 distinct trains
- DUM DUM JN. (DDJ): 463 distinct trains
- KURLA (CLA): 462 distinct trains
- TAMBARAM (TBM): 434 distinct trains

The original CSV is unchanged. Results are derived from the supplied schedule and are not live railway information.
