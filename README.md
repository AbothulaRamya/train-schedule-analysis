# Train Schedule Analysis and Interactive Route Enquiry System

**Project by Ramya Abothula**, completed as part of a Python Data Analysis Internship at Sysslan IT Solutions.

This project follows the six internship levels in order. Python and Pandas modules perform the analysis; the React dashboard uses a FastAPI backend, with Streamlit available as an alternate presentation layer. The source CSV is never modified, and reports are calculated from the supplied data rather than invented.

## Objectives

- Review and validate the supplied train timetable without changing the source CSV.
- Calculate schedule-derived journey duration and station-frequency metrics.
- Preserve the six analysis levels and present their actual results in a dashboard.
- Provide searchable station-to-station enquiry using the supplied schedule.
- Prepare the existing Streamlit app for GitHub and Streamlit Community Cloud.

## Technologies

Python 3.12, Pandas, NumPy, Matplotlib, Seaborn, Plotly, and Streamlit.

## Dataset Inspection

The source is `data/raw/Dataset1.csv`. The inspected file contains 186,074 rows and 12 columns: `SN`, `Train_No`, `Station_Code`, `1A`, `2A`, `3A`, `SL`, `Station_Name`, `Route_Number`, `Arrival_time`, `Departure_Time`, and `Distance`.

- `Route_Number` contains only the value `1`; it does not distinguish route variations in this dataset. `Train_No` is therefore the observed group key, with `Route_Number` included in grouping logic when it is available and variable.
- Source rows are ordered by `SN` within trains. Five groups contain gaps in `SN`; one other group starts at `SN=26`. These are reported, not silently renumbered.
- `Distance` is nondecreasing by `SN` in every train group. Its unit is unspecified, so duration analysis uses schedule times instead.
- No missing or blank fields, invalid arrival/departure times, exact duplicate rows, or duplicate `(Train_No, SN)` keys were found during initial inspection.
- The raw file is preserved. Standardized and cleaned copies are saved under `data/processed/`.

## Local installation

Run commands from the repository root. Python 3.12 is the tested and recommended version.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**macOS/Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Install test-only dependencies with `python -m pip install -r requirements-dev.txt`.

## Levels and Run Commands

### Level 1 – Basic Data Review

File: `src/level1_basic_review.py`

Reports dimensions, column names and data types, train endpoints, station-record counts, and minimum/maximum station-record cases. `Stop_Count` is also retained as an intermediate-stop count (station records minus two).

```powershell
python -m src.level1_basic_review
```

Outputs: `outputs/tables/level1/` and `outputs/reports/level1_summary.md`.

### Level 2 – Simple Data Processing

File: `src/level2_data_processing.py`

Normalizes valid clock values and keeps original time columns for audit. Journey duration uses the first departure and last arrival in `SN` order, with a midnight rollover when needed. Missing/invalid times are reported, never invented. Configurable defaults classify durations as Short (up to 4 hours), Medium (over 4 and up to 12), and Long (over 12); these are analysis bins, not official railway classes.

```powershell
python -m src.level2_data_processing
```

Change category cutoffs with `--short-max-hours` and `--medium-max-hours`. Outputs: `data/processed/schedule_standardized.csv`, `outputs/tables/level2/`, and `outputs/reports/level2_summary.md`.

### Level 3 – Data Quality

File: `src/level3_data_quality.py`

Reports missing important fields, removes only exact whole-row duplicates, and audits `SN` and `Distance` without sorting or changing the input order. Missing schedule times are not filled. The verified output is `data/processed/cleaned_train_schedule.csv`.

```powershell
python -m src.level3_data_quality
```

Outputs: `data/processed/cleaned_train_schedule.csv`, `outputs/tables/level3/`, and `outputs/reports/level3_summary.md`.

### Level 4 – Basic Analysis and Visualization

File: `src/level4_basic_analysis.py`

Compares mean endpoint journey duration across the Level 2 duration categories, identifies the top 10 stations by distinct train count, generates duration/category/station charts, and writes observations from calculated values.

```powershell
python -m src.level4_basic_analysis
```

Outputs: `outputs/tables/level4/`, `outputs/charts/level4/`, and `outputs/reports/level4_analysis_summary.md`.

### Level 5 – Advanced Analysis and Visualization

File: `src/level5_advanced_analysis.py`

Builds a filtered station/train presence pivot, station/route and station/duration cross-tabs, comparative charts, and data-based insights. Large pivots default to the top 20 stations and train numbers; use `--station-limit` and `--train-limit` to adjust. Since the supplied `Route_Number` has one value, the report explicitly explains that route-number comparison is limited.

```powershell
python -m src.level5_advanced_analysis
```

Outputs: `outputs/tables/level5/`, `outputs/charts/level5/`, and `outputs/reports/level5_advanced_insights.md`.

### Level 6 – Train Enquiry

File: `src/level6_train_enquiry.py`

Searches direct station connections within the same train and route group, requiring source to occur before destination in `SN` order. Endpoint times and estimated duration are shown only when supported by valid schedule data. Results are not real-time.

```powershell
python -m src.level6_train_enquiry --source "MADGOAN JN." --destination "SAWANTWADI R"
```

Omit either argument to be prompted. Outputs: `outputs/tables/level6/` and `outputs/reports/level6_train_enquiry.md`.

## Streamlit Dashboard

`dashboard/app.py` is the Streamlit Community Cloud entry point. The dashboard reads the original CSV for Levels 1–2, the standardized CSV for Level 3 when available, and the cleaned CSV for Levels 4–6 when available. All paths are resolved from the repository root, not the current shell directory.

The dashboard includes Dataset1-derived KPIs, Plotly charts, searchable train-number and station controls, six analysis-level pages, route enquiry, and a cleaned-schedule download. Large tables are paginated. Since `Route_Number` has only one value in this dataset, it is not treated as a meaningful route variation. Results are schedule-derived, not live train-running information.

Launch locally from the repository root:

```powershell
python -m streamlit run dashboard/app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). Run `python run_pipeline.py` when you intentionally want to regenerate the six level outputs.

## React Dashboard

The Vite/React dashboard in `frontend/` uses the FastAPI service in `api/` and reads `data/processed/cleaned_train_schedule.csv`. Install the Python and Node dependencies, then run both services together from the project root:

```powershell
python -m pip install -r requirements.txt
npm install
npm run dev
```

Open `http://127.0.0.1:5173`; the API listens on `http://127.0.0.1:8000`. Activate the project's Python virtual environment before starting the services. The dashboard metrics reflect the supplied timetable and are not live train-running information.

## Complete Pipeline

Run the six stages in order and search a sample journey:

```powershell
python run_pipeline.py --start "MADGOAN JN." --end "SAWANTWADI R" --limit 5
```

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Tests cover data summaries, time validation and midnight handling, non-imputing quality checks, chart/table generation, route ordering, missing endpoint times, and route variations.

## Project Structure

```text
train-schedule-project/
├── .streamlit/config.toml       # Shared Streamlit theme/configuration
├── api/                         # Optional FastAPI endpoints
├── assets/images/               # Existing dashboard assets
├── data/
│   ├── raw/Dataset1.csv         # Original source (unchanged)
│   └── processed/               # Standardized and verified schedules
├── dashboard/
│   ├── app.py                   # Streamlit Community Cloud entry point
│   └── styles.css
├── frontend/                    # Existing React/Vite dashboard
├── notebooks/                   # Guided analysis notebooks
├── outputs/
│   ├── charts/level4/ ... level5/
│   ├── tables/level1/ ... level6/
│   └── reports/
├── src/                         # Python modules for all six levels
├── tests/
├── app.py                       # Existing alternate Streamlit entry point
├── requirements.txt             # Streamlit app runtime dependencies
├── requirements-dev.txt         # Test-only dependencies
└── run_pipeline.py
```

## Project Abstract

This project converts an Indian railway timetable CSV into a complete Python analytics application. It reviews 186,074 schedule records across 12 fields, standardizes valid clock values, validates route sequences, calculates overnight-aware journey durations, analyzes station traffic, builds pivot and crosstab summaries, and searches direct station-to-station train connections. The web dashboard returns direct trains first and searches for a one-transfer itinerary when no direct train is available. Transfer times are schedule-clock estimates because the dataset does not provide service dates or frequency. Train names and live statuses are not invented; route categories are clearly identified as analyst-defined bins.

## Features

- Six ordered analysis levels with the existing Python/Pandas analysis modules.
- Dataset-derived KPIs, interactive Plotly charts, searchable train numbers, and station-to-station route enquiry.
- Cached schedule reads and analysis results keyed to the selected file revision.
- Paginated large tables to keep browser rendering controlled without dropping analytical rows.
- Root-relative data, stylesheet, report, and output paths that work from the repository root.
- Graceful messages for missing datasets, empty station lists, and train numbers with no match.

## GitHub upload

Create an empty GitHub repository, then run these commands from this project directory. Replace the URL with your repository URL. The current project folder is not yet a Git repository.

```powershell
git init
git branch -M main
git add .
git status --short
git commit -m "Prepare train schedule dashboard for deployment"
git remote add origin https://github.com/<GITHUB-USERNAME>/<REPOSITORY>.git
git push -u origin main
```

If `origin` is already configured, update it with `git remote set-url origin <GITHUB-REPOSITORY-URL>`. Review `git status --short` before committing. `.gitignore` excludes environment files, Streamlit secrets, local build/dependency folders, and root-level dashboard screenshots. Do not add credentials or private personal information.

## Deploy on Streamlit Community Cloud

1. Push the project to GitHub as described above.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
3. Connect/authorize the GitHub account if prompted.
4. Choose **Create app** and select the GitHub repository.
5. Select the `main` branch.
6. Set the main file path to `dashboard/app.py`.
7. In **Advanced settings**, choose Python `3.12` (the version used for local validation; Community Cloud currently defaults to 3.12).
8. Select **Deploy** and wait for the build to complete.
9. Open the public `*.streamlit.app` URL and verify the overview, all six levels, train search, and route enquiry.

The root `requirements.txt` contains the app dependencies, and `.streamlit/config.toml` contains the theme and headless setting. No API credentials are required by the current schedule-only application. If secrets are introduced later, store them in Streamlit's Cloud **Secrets** settings, never in GitHub.

## Future enhancements

- Integrate an authorized real-time train-status provider if an official data feed and credentials become available.
- Add service-date-aware search and schedule refresh provenance when those fields are supplied.
- Add deployment health monitoring and a scheduled process for validating refreshed timetable files.

## Presentation Video Guide

1. Introduce the internship project and its goal: schedule analysis plus direct and one-transfer route enquiry.
2. Show the CSV schema and explain that `Train_No` identifies observed groups because `Route_Number` is constant in this file.
3. Demonstrate Levels 1–3: dataset review, duration processing, quality report, and cleaned CSV.
4. Present Level 4’s duration and station charts, then Level 5’s filtered pivot tables and route limitation insight.
5. Demonstrate a valid Level 6 station search and explain that results are schedule-derived, not live.
6. Finish by navigating the Streamlit dashboard and showing the generated outputs and test results.

Use the project's own generated tables and reports while recording so every displayed number matches the source dataset.

## Localhost Run Commands

```powershell
cd .\train-schedule-project
python -m pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

Run these commands from the repository root and open the local URL printed by Streamlit.