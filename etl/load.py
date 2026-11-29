
import os
from pathlib import Path

from .transform import TABLE_SCHEMAS

DEFAULT_OUTPUT_DIR = "etl/etl_output"
SQL_DIR = Path("sql")

# Names used inside sql/*.sql, replaced by the configured project/dataset.
SQL_PLACEHOLDER_DATASET = "dsstmdb.tmdbdw"

_ARROW_TYPES = {
    "INT64": "int64", "FLOAT64": "float64", "STRING": "string",
    "BOOL": "bool_", "DATE": "date32",
}


def arrow_schema(table_name):
    """Parquet schema of a table, built from TABLE_SCHEMAS."""
    import pyarrow as pa

    return pa.schema([
        (column, getattr(pa, _ARROW_TYPES[bq_type])())
        for column, bq_type in TABLE_SCHEMAS[table_name]
    ])


def write_parquet(tables, output_dir=DEFAULT_OUTPUT_DIR):
    """Write one Parquet file per table. Returns {table name: path}."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    parquet_paths = {}

    for table_name in TABLE_SCHEMAS:
        path = output_dir / f"{table_name}.parquet"
        tables[table_name].to_parquet(
            path, index=False, engine="pyarrow",
            schema=arrow_schema(table_name),
        )
        parquet_paths[table_name] = path
        print(f"  {table_name:22s} {len(tables[table_name]):>10,} rows -> {path}")

    return parquet_paths


def get_bigquery_client(project_id, location):
    from google.cloud import bigquery

    return bigquery.Client(project=project_id, location=location)


def load_tables(client, project_id, dataset_id, location, parquet_paths,
                expected_rows):
    """Replace the 6 tables in BigQuery with the Parquet files."""
    from google.cloud import bigquery

    # FUTURE (after leaving the sandbox / billing enabled): other load
    # modes, e.g. load into a temporary table and MERGE into the target,
    # can be added here. The sandbox only supports full replacement.
    load_mode = os.getenv("LOAD_MODE", "replace")
    if load_mode != "replace":
        raise NotImplementedError(
            f"LOAD_MODE={load_mode} is not implemented (sandbox: replace only)."
        )

    dataset = bigquery.Dataset(f"{project_id}.{dataset_id}")
    dataset.location = location
    client.create_dataset(dataset, exists_ok=True)

    for table_name in TABLE_SCHEMAS:
        table_id = f"{project_id}.{dataset_id}.{table_name}"
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        )

        with parquet_paths[table_name].open("rb") as file:
            job = client.load_table_from_file(
                file, table_id, job_config=job_config)
        job.result()

        if job.output_rows != expected_rows[table_name]:
            raise RuntimeError(
                f"{table_name}: loaded {job.output_rows} rows, "
                f"expected {expected_rows[table_name]}"
            )
        print(f"  {table_name:22s} {job.output_rows:>10,} rows (OK)")


def create_views(client, project_id, dataset_id, sql_dir=SQL_DIR):
    """Create the analytics views sql/01..04 (in file order)."""
    view_files = sorted(Path(sql_dir).glob("0[0-9]_*.sql"))

    if not view_files:
        raise SystemExit(f"No view SQL files found in {Path(sql_dir).resolve()}")

    for view_file in view_files:
        sql = view_file.read_text(encoding="utf-8").replace(
            SQL_PLACEHOLDER_DATASET, f"{project_id}.{dataset_id}")
        client.query(sql).result()
        print(f"  {view_file.name}")


def load(tables, project_id, dataset_id, location="US",
         output_dir=DEFAULT_OUTPUT_DIR, skip_bigquery=False, skip_views=False):
    """Write Parquet, then (unless skipped) load into BigQuery and create views."""
    parquet_paths = write_parquet(tables, output_dir)

    if skip_bigquery:
        print("  BigQuery load skipped.")
        return parquet_paths

    if not (project_id and dataset_id):
        raise SystemExit("Set GCP_PROJECT_ID and BQ_DATASET in .env.")

    client = get_bigquery_client(project_id, location)
    print(f"  Loading into {project_id}.{dataset_id} ({location})")
    load_tables(
        client, project_id, dataset_id, location, parquet_paths,
        expected_rows={name: len(df) for name, df in tables.items()},
    )

    if not skip_views:
        print("  Creating views")
        create_views(client, project_id, dataset_id)

    return parquet_paths
