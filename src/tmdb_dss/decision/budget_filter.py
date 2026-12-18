import pandas as pd

from ..data_loader import (
    load_filtered_movie_metrics,
)


def filter_movies_by_budget(
    budget=None,
    genres=None,
    min_votes=100,
    require_positive_roi=False,
    min_budget=None,
    max_budget=None,
    start_year=None,
    end_year=None,
    min_rating=None,
    known_budget_only=True
):

    if budget is not None:
        if max_budget is not None:
            raise ValueError("Use either budget or max_budget, not both.")
        max_budget = budget

    if min_budget is not None and min_budget < 0:
        raise ValueError("min_budget cannot be negative.")
    if max_budget is not None and max_budget <= 0:
        raise ValueError("max_budget must be greater than zero.")
    if min_budget is not None and max_budget is not None and min_budget > max_budget:
        raise ValueError("min_budget cannot exceed max_budget.")

    if isinstance(genres, str):
        genres = [genres]

    df = load_filtered_movie_metrics(
        min_budget=min_budget,
        max_budget=max_budget,
        min_votes=min_votes,
        require_positive_roi=require_positive_roi,
        min_rating=min_rating,
        start_year=start_year,
        end_year=end_year,
        genres=genres,
        known_budget_only=known_budget_only,
    )

    # Normalize numeric columns
    numeric_columns = [
        "budget",
        "vote_count",
        "vote_average",
        "weighted_rating",
        "release_year",
        "roi_percent"
    ]

    for column in numeric_columns:
        if column in df.columns:
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    return df.reset_index(drop=True)
