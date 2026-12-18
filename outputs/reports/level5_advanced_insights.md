# Level 5: Advanced Analysis and Visualization

## Outputs

- Station/train presence pivot: top 20 stations by distinct-train frequency and up to 20 train numbers with the most station records. Values indicate whether the train is scheduled at the station.
- Station/route cross-tab: distinct train counts per supplied `Route_Number`, filtered to the top 20 stations.
- Station/duration-category cross-tab: distinct train counts across Short, Medium, and Long duration groups for the top 20 stations.
- Route-number frequency table and comparative charts are saved in the Level 5 output folders.

## Data-based insights

- The supplied `Route_Number` has one distinct value (1), so this column does not distinguish route variants in this dataset. Its frequency is shown as a data check, not as evidence of multiple routes.
- CST-MUMBAI (CSMT) is present in 1,027 distinct train schedules.
- Among the selected stations, CST-MUMBAI (CSMT) has the largest difference between duration-category train counts (901).

Duration categories use the configurable Level 2 thresholds and are analytical bins, not official railway classes. Counts use distinct `Train_No` values. The analysis is limited to the supplied schedule; no live information is used.
