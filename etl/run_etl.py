

import argparse
import os
import sys

from etl.extract import DEFAULT_SOURCE_CSV, extract
from etl.load import DEFAULT_OUTPUT_DIR, load
from etl.transform import transform


def run_etl(source_csv=None, output_dir=None, project_id=None,
            dataset_id=None, location=None, skip_load=False,
            skip_views=False):
    from dotenv import load_dotenv
    load_dotenv()

    source_csv = source_csv or os.getenv("SOURCE_CSV", DEFAULT_SOURCE_CSV)
    output_dir = output_dir or os.getenv("ETL_OUTPUT_DIR", DEFAULT_OUTPUT_DIR)
    project_id = project_id or os.getenv("GCP_PROJECT_ID")
    dataset_id = dataset_id or os.getenv("BQ_DATASET")
    location = location or os.getenv("BQ_LOCATION", "US")

    # Fail before the long transform if BigQuery is not configured.
    if not skip_load and not (project_id and dataset_id):
        raise SystemExit(
            "Set GCP_PROJECT_ID and BQ_DATASET in .env (or use --skip-load)."
        )

    print(f"[1/3] Extract: {source_csv}")
    raw_movies = extract(source_csv)
    print(f"  {len(raw_movies):,} raw rows")

    print("[2/3] Transform: clean + build the 6 star-schema tables")
    tables = transform(raw_movies)
    del raw_movies
    print(f"  {len(tables['dim_movie']):,} movies after cleaning")

    print(f"[3/3] Load: Parquet -> {output_dir}")
    load(
        tables, project_id, dataset_id, location,
        output_dir=output_dir, skip_bigquery=skip_load,
        skip_views=skip_views,
    )

    print("\nETL COMPLETED")
    return tables


def main(argv=None):
    parser = argparse.ArgumentParser(description="TMDB ETL pipeline")
    parser.add_argument("--source", help="path of the raw TMDB CSV")
    parser.add_argument("--output-dir", help="folder for the Parquet files")
    parser.add_argument("--skip-load", action="store_true",
                        help="write the Parquet files only")
    parser.add_argument("--skip-views", action="store_true",
                        help="do not (re)create the views")
    args = parser.parse_args(argv)

    run_etl(
        source_csv=args.source,
        output_dir=args.output_dir,
        skip_load=args.skip_load,
        skip_views=args.skip_views,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
