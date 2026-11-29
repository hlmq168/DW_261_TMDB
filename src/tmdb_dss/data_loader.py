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


def load_genre_trends():

    return load_view(
        "vw_genre_yearly_metrics"
    )


def load_genre_performance():

    return load_view(
        "vw_genre_current_performance"
    )


def load_trending_movies():

    return load_view(
        "vw_movie_trending"
    )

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