

from datetime import datetime, timezone

import numpy as np
import pandas as pd

TABLE_SCHEMAS = {
    "dim_date": [
        ("date_sk", "INT64"), ("full_date", "DATE"), ("year", "INT64"),
        ("month", "INT64"), ("quarter", "INT64"), ("month_name", "STRING"),
    ],
    "dim_movie": [
        ("movie_sk", "INT64"), ("tmdb_id", "INT64"), ("imdb_id", "STRING"),
        ("title", "STRING"), ("original_title", "STRING"),
        ("runtime", "INT64"), ("original_language_code", "STRING"),
        ("original_language_name", "STRING"), ("primary_country", "STRING"),
        ("overview", "STRING"),
    ],
    "fact_movie": [
        ("movie_sk", "INT64"), ("release_date_sk", "INT64"),
        ("budget", "INT64"), ("revenue", "INT64"),
        ("popularity", "FLOAT64"), ("vote_average", "FLOAT64"),
        ("vote_count", "INT64"), ("has_financials", "BOOL"),
        ("usable_for_roi", "BOOL"), ("is_notable", "BOOL"),
        ("load_date", "DATE"),
    ],
    "bridge_movie_genre": [
        ("movie_sk", "INT64"), ("genre_name", "STRING"),
        ("weight", "FLOAT64"),
    ],
    "bridge_movie_company": [
        ("movie_sk", "INT64"), ("company_name", "STRING"),
        ("weight", "FLOAT64"),
    ],
    "bridge_movie_keyword": [
        ("movie_sk", "INT64"), ("keyword_name", "STRING"),
        ("weight", "FLOAT64"),
    ],
}

# Business rules (clean.sql / table.sql)
MIN_RELEASE_DATE = pd.Timestamp("1900-01-01")
MIN_RUNTIME = 60                 # minutes
MIN_ROI_AMOUNT = 100_000         # budget and revenue, for usable_for_roi
MIN_NOTABLE_VOTES = 10           # vote_count, for is_notable
UNKNOWN = "Unknown"

LANGUAGE_NAMES = {
    "en": "English", "vi": "Vietnamese", "fr": "French", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese", "es": "Spanish", "de": "German",
    "it": "Italian", "hi": "Hindi", "pt": "Portuguese", "ru": "Russian",
    "th": "Thai", "ar": "Arabic", "id": "Indonesian", "tr": "Turkish",
}

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
]




def utc_today():
    return datetime.now(timezone.utc).date()


def safe_cast_int(series):
    return pd.to_numeric(series, errors="coerce").round().astype("Int64")


def safe_cast_float(series):
    return pd.to_numeric(series, errors="coerce").astype("float64")


def to_date_sk(dates):
    return (
        dates.dt.year * 10000 + dates.dt.month * 100 + dates.dt.day
    ).astype("Int64")


def assign_movie_sk(tmdb_id):
    return pd.Series(np.arange(1, len(tmdb_id) + 1), dtype="Int64")



def clean_movies(raw_movies, today=None):
    today = today or utc_today()

    movies = pd.DataFrame({
        "tmdb_id": pd.to_numeric(raw_movies["id"], errors="coerce"),
        "imdb_id": raw_movies["imdb_id"],
        "title": raw_movies["title"],
        "original_title": raw_movies["original_title"],
        "runtime": safe_cast_int(raw_movies["runtime"]),
        "original_language": raw_movies["original_language"],
        "production_countries": raw_movies["production_countries"],
        "overview": raw_movies["overview"],
        "release_date": pd.to_datetime(
            raw_movies["release_date"], format="%Y-%m-%d", errors="coerce"
        ),
        "budget": safe_cast_int(raw_movies["budget"]),
        "revenue": safe_cast_int(raw_movies["revenue"]),
        "popularity": safe_cast_float(raw_movies["popularity"]),
        "vote_average": safe_cast_float(raw_movies["vote_average"]),
        "vote_count": safe_cast_int(raw_movies["vote_count"]),
        "genres": raw_movies["genres"],
        "production_companies": raw_movies["production_companies"],
        "keywords": raw_movies["keywords"],
    })

    is_released = raw_movies["status"] == "Released"
    is_not_adult = raw_movies["adult"].str.strip().str.lower() == "false"
    has_valid_release_date = (
        movies["release_date"].notna()
        & (movies["release_date"] >= MIN_RELEASE_DATE)
        & (movies["release_date"] <= pd.Timestamp(today))
    )
    is_feature_length = (movies["runtime"] >= MIN_RUNTIME).fillna(False)
    # ids that are not whole numbers cannot become tmdb_id (SAFE_CAST)
    has_valid_id = movies["tmdb_id"].notna() & ((movies["tmdb_id"] % 1) == 0)

    movies = movies[
        is_released & is_not_adult & has_valid_release_date
        & is_feature_length & has_valid_id
    ].copy()
    movies["tmdb_id"] = movies["tmdb_id"].astype("Int64")

    movies = movies.sort_values(
        ["vote_count", "revenue"],
        ascending=[False, False],
        na_position="last",
        kind="stable",
    ).drop_duplicates(subset="tmdb_id", keep="first")

    return movies.reset_index(drop=True)



def build_dim_date(clean_movies):
    release_date = clean_movies["release_date"].drop_duplicates().sort_values()

    return pd.DataFrame({
        "date_sk": to_date_sk(release_date).to_numpy(),
        "full_date": release_date.dt.date.to_numpy(),
        "year": release_date.dt.year.astype("Int64").to_numpy(),
        "month": release_date.dt.month.astype("Int64").to_numpy(),
        "quarter": release_date.dt.quarter.astype("Int64").to_numpy(),
        "month_name": release_date.dt.month.map(
            lambda month: MONTH_NAMES[month - 1]
        ).to_numpy(),
    })


def build_dim_movie(clean_movies, movie_sk):
    language_code = clean_movies["original_language"].str.strip().str.lower()
    primary_country = (
        clean_movies["production_countries"]
        .str.split(",").str[0].str.strip()
        .replace("", np.nan)
        .fillna(UNKNOWN)
    )

    return pd.DataFrame({
        "movie_sk": movie_sk,
        "tmdb_id": clean_movies["tmdb_id"],
        "imdb_id": clean_movies["imdb_id"],
        "title": clean_movies["title"],
        "original_title": clean_movies["original_title"],
        "runtime": clean_movies["runtime"],
        "original_language_code": clean_movies["original_language"],
        "original_language_name": (
            language_code.map(LANGUAGE_NAMES).fillna(UNKNOWN)
        ),
        "primary_country": primary_country,
        "overview": clean_movies["overview"],
    })


def build_fact_movie(clean_movies, movie_sk, load_date):
    budget = clean_movies["budget"].mask(
        (clean_movies["budget"] == 0).fillna(False))
    revenue = clean_movies["revenue"].mask(
        (clean_movies["revenue"] == 0).fillna(False))

    has_financials = budget.notna() & revenue.notna()
    # The old SQL could store NULL in the two flags below; every consumer
    # treats NULL as FALSE, so FALSE is stored directly.
    usable_for_roi = (
        (budget >= MIN_ROI_AMOUNT) & (revenue >= MIN_ROI_AMOUNT)
    ).fillna(False)
    is_notable = (clean_movies["vote_count"] >= MIN_NOTABLE_VOTES).fillna(False)

    return pd.DataFrame({
        "movie_sk": movie_sk,
        "release_date_sk": to_date_sk(clean_movies["release_date"]),
        "budget": budget,
        "revenue": revenue,
        "popularity": clean_movies["popularity"],
        "vote_average": clean_movies["vote_average"],
        "vote_count": clean_movies["vote_count"],
        "has_financials": has_financials.astype(bool),
        "usable_for_roi": usable_for_roi.astype(bool),
        "is_notable": is_notable.astype(bool),
        "load_date": load_date,
    })


def build_bridge(movie_sk, values, name_column, add_unknown):
    pairs = pd.DataFrame({
        "movie_sk": movie_sk.to_numpy(),
        name_column: values.fillna("").str.split(",").to_numpy(),
    }).explode(name_column)

    pairs[name_column] = pairs[name_column].str.strip()
    pairs = pairs[
        (pairs[name_column] != "")
        & (pairs[name_column].str.lower() != UNKNOWN.lower())
    ].drop_duplicates()

    if add_unknown:
        movies_without_value = movie_sk[~movie_sk.isin(pairs["movie_sk"])]
        unknown_pairs = pd.DataFrame({
            "movie_sk": movies_without_value.to_numpy(),
            name_column: UNKNOWN,
        })
        pairs = pd.concat([pairs, unknown_pairs], ignore_index=True)

    pairs = pairs.sort_values(["movie_sk", name_column]).reset_index(drop=True)
    pairs["movie_sk"] = pairs["movie_sk"].astype("Int64")
    pairs["weight"] = (
        1.0 / pairs.groupby("movie_sk")[name_column].transform("size")
    ).astype("float64")

    return pairs[["movie_sk", name_column, "weight"]]


def transform(raw_movies, today=None, load_date=None):
    today = today or utc_today()
    load_date = load_date or today

    movies = clean_movies(raw_movies, today=today)
    if movies.empty:
        raise SystemExit("No movie left after cleaning, nothing to load.")

    movies = movies.sort_values("tmdb_id").reset_index(drop=True)
    movie_sk = assign_movie_sk(movies["tmdb_id"])

    tables = {
        "dim_date": build_dim_date(movies),
        "dim_movie": build_dim_movie(movies, movie_sk),
        "fact_movie": build_fact_movie(movies, movie_sk, load_date),
        "bridge_movie_genre": build_bridge(
            movie_sk, movies["genres"], "genre_name", add_unknown=True),
        "bridge_movie_company": build_bridge(
            movie_sk, movies["production_companies"], "company_name",
            add_unknown=True),
        "bridge_movie_keyword": build_bridge(
            movie_sk, movies["keywords"], "keyword_name", add_unknown=False),
    }

    # Keep exactly the declared columns, in the declared order.
    return {
        name: tables[name][[column for column, _ in columns]]
        for name, columns in TABLE_SCHEMAS.items()
    }
