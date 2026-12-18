# TMDB Decision Support System

This project contains a BigQuery data warehouse, a Python ETL pipeline, a FastAPI backend, and a React frontend for movie analytics, recommendations, and investment analysis.

## Run the new ETL

Configure `GCP_PROJECT_ID`, `BQ_DATASET`, and `BQ_LOCATION` in `.env`, authenticate with Google Application Default Credentials, then run from the project root:

```powershell
.\.dwndss\Scripts\Activate.ps1
python -m etl.run_etl --source "Raw Data\TMDB_movie_dataset_v11.csv"
```

The ETL cleans the source data, writes six Parquet files under `etl/etl_output`, loads six tables to BigQuery, and creates four analytics views. Each run replaces those six tables.

## Run the web app

Start the API from the project root:

```powershell
.\.dwndss\Scripts\Activate.ps1
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). For configuration details, see [README_DEPLOY.md](README_DEPLOY.md); for analytics and model notes, see [README_DSS.md](README_DSS.md).
