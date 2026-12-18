from functools import lru_cache

from .connection import get_bigquery_client
from .config import DSS_DATASET
from google.cloud import bigquery
def load_view(view_name):

    client = get_bigquery_client()

    query = f"""
        SELECT *
        FROM `{DSS_DATASET}.{view_name}`
    """

    df = client.query(query).to_dataframe()

    return df


def load_movie_metrics():

    return load_view(
        "vw_movie_business_metrics"
    )


def load_filtered_movie_metrics(
    *, budget=None, min_budget=None, max_budget=None,
    min_votes=100, require_positive_roi=False, min_rating=None,
    start_year=None, end_year=None, genres=None, known_budget_only=True,
):
    """Apply investment filters in BigQuery before transferring rows."""
    client = get_bigquery_client()
    selected_genres = [
        genre.strip().casefold()
        for genre in (genres or [])
        if isinstance(genre, str) and genre.strip()
    ]
    if budget is not None:
        max_budget = budget

    query = f"""
        SELECT bm.*
        FROM `{DSS_DATASET}.vw_movie_business_metrics` AS bm
        WHERE
            (NOT @known_budget_only OR (bm.budget IS NOT NULL AND bm.budget > 0))
            AND (@min_budget IS NULL OR bm.budget IS NULL OR bm.budget <= 0 OR bm.budget >= @min_budget)
            AND (@max_budget IS NULL OR bm.budget IS NULL OR bm.budget <= 0 OR bm.budget <= @max_budget)
            AND (@min_votes IS NULL OR (bm.vote_count IS NOT NULL AND bm.vote_count >= @min_votes))
            AND (@min_rating IS NULL OR (bm.weighted_rating IS NOT NULL AND bm.weighted_rating >= @min_rating))
            AND (@start_year IS NULL OR (bm.release_year IS NOT NULL AND bm.release_year >= @start_year))
            AND (@end_year IS NULL OR (bm.release_year IS NOT NULL AND bm.release_year <= @end_year))
            AND (NOT @require_positive_roi OR (
                COALESCE(bm.usable_for_roi, FALSE)
                AND bm.roi_percent IS NOT NULL
                AND bm.roi_percent > 0
            ))
            AND (ARRAY_LENGTH(@genres) = 0 OR EXISTS (
                SELECT 1
                FROM `{DSS_DATASET}.bridge_movie_genre` AS bg
                WHERE bg.movie_sk = bm.movie_sk
                  AND LOWER(TRIM(bg.genre_name)) IN UNNEST(@genres)
            ))
    """
    params = [
        bigquery.ScalarQueryParameter("known_budget_only", "BOOL", known_budget_only),
        bigquery.ScalarQueryParameter("min_budget", "FLOAT64", min_budget),
        bigquery.ScalarQueryParameter("max_budget", "FLOAT64", max_budget),
        bigquery.ScalarQueryParameter("min_votes", "INT64", min_votes),
        bigquery.ScalarQueryParameter("min_rating", "FLOAT64", min_rating),
        bigquery.ScalarQueryParameter("start_year", "INT64", start_year),
        bigquery.ScalarQueryParameter("end_year", "INT64", end_year),
        bigquery.ScalarQueryParameter("require_positive_roi", "BOOL", require_positive_roi),
        bigquery.ArrayQueryParameter("genres", "STRING", selected_genres),
    ]
    job_config = bigquery.QueryJobConfig(query_parameters=params)
    return client.query(query, job_config=job_config).to_dataframe()


@lru_cache(maxsize=1)
def _load_movie_genres_cached():
    client = get_bigquery_client()
    query = f"""
        SELECT movie_sk, genre_name, weight
        FROM `{DSS_DATASET}.bridge_movie_genre`
        WHERE genre_name != 'Unknown'
    """
    return client.query(query).to_dataframe()


def load_movie_genres():
    """Load the narrow genre bridge once per backend process."""
    return _load_movie_genres_cached().copy()


def load_genre_trends():

    return load_view(
        "vw_genre_yearly_metrics"
    )


def load_genre_performance():

    return load_view(
        "vw_genre_current_performance"
    )


@lru_cache(maxsize=1)
def _load_trending_movies_cached():
    return load_view("vw_movie_trending")


def load_trending_movies():

    return _load_trending_movies_cached().copy()

def load_content_features():

    client = get_bigquery_client()

    genre_query = f"""
        SELECT
            movie_sk,
            genre_name,
            weight
        FROM `{DSS_DATASET}.bridge_movie_genre`
        WHERE genre_name != 'Unknown'
    """

    company_query = f"""
        SELECT
            movie_sk,
            company_name,
            weight
        FROM `{DSS_DATASET}.bridge_movie_company`
        WHERE company_name != 'Unknown'
    """

    movie_query = f"""
        SELECT
            movie_sk,
            tmdb_id,
            title,
            original_language_code,
            primary_country
        FROM `{DSS_DATASET}.dim_movie`
    """

    return {
        "movies": client.query(movie_query).to_dataframe(),
        "genres": client.query(genre_query).to_dataframe(),
        "companies": client.query(company_query).to_dataframe()
    }

def load_recommendation_movies():

    client = get_bigquery_client()

    query = f"""
        SELECT
            m.tmdb_id AS id,
            m.title,
            m.overview,
            k.keywords,
            g.genres,
            d.full_date AS release_date,
            f.popularity
        FROM `{DSS_DATASET}.dim_movie` AS m
        JOIN `{DSS_DATASET}.fact_movie` AS f
            ON f.movie_sk = m.movie_sk
        JOIN `{DSS_DATASET}.dim_date` AS d
            ON d.date_sk = f.release_date_sk
        LEFT JOIN (
            SELECT
                movie_sk,
                STRING_AGG(genre_name, ', ' ORDER BY genre_name) AS genres
            FROM `{DSS_DATASET}.bridge_movie_genre`
            WHERE genre_name != 'Unknown'
            GROUP BY movie_sk
        ) AS g
            ON g.movie_sk = m.movie_sk
        LEFT JOIN (
            SELECT
                movie_sk,
                STRING_AGG(keyword_name, ', ' ORDER BY keyword_name) AS keywords
            FROM `{DSS_DATASET}.bridge_movie_keyword`
            GROUP BY movie_sk
        ) AS k
            ON k.movie_sk = m.movie_sk
        WHERE m.tmdb_id IS NOT NULL
    """

    return client.query(query).to_dataframe()

def get_recommendation_source_metadata():

    client = get_bigquery_client()

    table = client.get_table(
        f"{DSS_DATASET}.dim_movie"
    )

    return {
        "table_id": table.full_table_id,
        "etag": table.etag,
        "modified": (
            table.modified.isoformat()
            if table.modified else None
        ),
        "num_rows": table.num_rows
    }
