# TMDB Decision Support System

Movie analytics, content-based recommendations, and investment screening built with Python, BigQuery, FastAPI, and React.

## Project structure

```text
backend/                  FastAPI application and routes
etl/                      Extract, clean, build Parquet, load BigQuery, create views
frontend/                 React/Vite web app
sql/                      Four BigQuery analytics view definitions
src/tmdb_dss/             Analytics, recommendation, and investment modules
tests/                    Python tests
```

## Requirements

- Python 3.10 or later
- Node.js and npm
- A Google Cloud project with BigQuery enabled
- A BigQuery dataset in the same location you configure as `BQ_LOCATION`
- Google Cloud CLI for local Application Default Credentials

## 1. Get the movie CSV

Download the CSV from [TMDB Movies Dataset (2023), Kaggle](https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies). Put the downloaded file in the project’s `Raw Data` folder and name it `TMDB_movie_dataset_v11.csv`:

```text
Raw Data/TMDB_movie_dataset_v11.csv
```

The ETL reads the 19 columns it needs from this file. The CSV is not included in the repository.

## 2. Configure Google Cloud

Create or choose a Google Cloud project and a BigQuery dataset. The ETL defaults to the `US` BigQuery location; set `BQ_LOCATION` to match your dataset’s location.

Copy `.env.example` to `.env` and fill in your project and dataset values:

```text
GCP_PROJECT_ID=your_project_id
BQ_DATASET=your_dataset_id
```

Authenticate locally:

```powershell
gcloud auth application-default login
```

For ETL runs, the account needs permission to create BigQuery jobs and replace tables in the dataset. The web app only needs permission to create query jobs and read the dataset. Never commit `.env`, service-account keys, or access tokens.

## 3. Install Python dependencies

From the project root in PowerShell:

```powershell
python -m venv .dwndss
.\.dwndss\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install -e .
```

If PowerShell blocks virtual-environment activation, use Command Prompt instead:

```bat
.dwndss\Scripts\activate.bat
```

## 4. Build and load the warehouse

Run the new ETL from the project root:

```powershell
python -m etl.run_etl --source "Raw Data\TMDB_movie_dataset_v11.csv"
```

It cleans the source rows locally, creates six Parquet files under `etl/etl_output`, loads these six tables, then creates four views:

**Tables:** `dim_date`, `dim_movie`, `fact_movie`, `bridge_movie_genre`, `bridge_movie_company`, `bridge_movie_keyword`.

**Views:** `vw_movie_business_metrics`, `vw_genre_yearly_metrics`, `vw_genre_current_performance`, `vw_movie_trending`.

Each ETL run replaces those six tables. Back up any data you need before rerunning it. If the CSV is elsewhere, pass its path with `--source`.

## 5. Run the web app locally

Start the backend from the project root in one terminal:

```powershell
.\.dwndss\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the app at [http://localhost:5173](http://localhost:5173). FastAPI’s interactive API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

The backend reads `GCP_PROJECT_ID` and `BQ_DATASET` from `.env`. Keep the same values you used when loading the warehouse.

## How the app works

- **Dashboard:** genre distribution, historical trends, genre potential, and trending movies.
- **Recommendations:** content similarity from movie overviews, keywords, genres, and titles, followed by a rating/business-score rerank.
- **Investment Analysis:** filters movies by budget, minimum votes, and optional genres, then ranks candidates using the selected objective.

The recommendation model is built from BigQuery data and cached locally under `data/recommendation_cache`. The first recommendation request after a cache miss can take longer. Restarting the backend clears its in-memory investment data caches; a new ETL load should be followed by restarting the backend so it reads the updated tables.

Investment objectives are `BALANCED`, `HIGH_ROI`, `HIGH_PROFIT`, `POPULARITY`, and `LOW_RISK`. These are heuristic decision-support scores, not validated predictions. The low-risk option uses vote count as a proxy; it is not a financial risk model.

## Limitations

- TMDB budget and revenue fields can be missing or inaccurate. ROI is revenue minus production budget relative to budget; it is not investor return or net profit.
- Genre potential is a relative weighted score based on market share, recent growth, and rating. It is not a probability of success. Its analysis year range is configured in `src/tmdb_dss/analytics/genre_prediction.py`.
- Trending results use a popularity snapshot and do not establish a time-series trend.
- Recommendation quality has not been validated against user feedback or a comprehensive labeled relevance dataset.

## Troubleshooting

- **BigQuery permission or location error:** confirm `.env` project/dataset values, `BQ_LOCATION`, ADC login, and dataset access.
- **CSV not found:** confirm the filename and path are exactly `Raw Data/TMDB_movie_dataset_v11.csv`, or pass the correct path with `--source`.
- **Frontend cannot reach the API:** make sure the backend is running on port 8000 and the frontend on port 5173.
- **Recommendation takes a long time:** the model may be rebuilding its cache after a data change or backend restart.
