

from pathlib import Path

import pandas as pd

DEFAULT_SOURCE_CSV = "etl/Raw Data/TMDB_movie_dataset_v11.csv"

# Only these columns of the raw CSV are needed by the transform phase.
SOURCE_COLUMNS = [
    "id", "title", "vote_average", "vote_count", "status", "release_date",
    "revenue", "runtime", "adult", "budget", "imdb_id", "original_language",
    "original_title", "overview", "popularity", "genres",
    "production_companies", "production_countries", "keywords",
]


def extract(source_csv=DEFAULT_SOURCE_CSV):
    source_csv = Path(source_csv)

    if not source_csv.is_file():
        raise SystemExit(
            f"Source CSV not found: {source_csv}\n"
            "Put TMDB_movie_dataset_v11.csv in the 'Raw Data' folder "
            "or set SOURCE_CSV."
        )

    header = pd.read_csv(source_csv, nrows=0, encoding="utf-8-sig").columns
    missing = [column for column in SOURCE_COLUMNS if column not in header]

    if missing:
        raise SystemExit(f"Missing columns in {source_csv}: {missing}")

    raw_movies = pd.read_csv(
        source_csv,
        usecols=SOURCE_COLUMNS,
        dtype=str,
        keep_default_na=False,
        na_values=[""],
        encoding="utf-8-sig",
    )

    return raw_movies[SOURCE_COLUMNS]
