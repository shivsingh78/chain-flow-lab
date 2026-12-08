from __future__ import annotations

import argparse
import urllib.parse
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

SOURCE_TO_LEGACY = {
    "timestamp": "TS_UTC",
    "vehicle_gps_latitude": "V_LAT",
    "vehicle_gps_longitude": "V_LON",
    "iot_temperature": "IOT_TEMP_VAL_C",
    "cargo_condition_status": "CGO_COND_CD",
    "risk_classification": "RISK_CLS_TXT",
    "delay_probability": "DELAY_PROB_DEC",
    "port_congestion_level": "PRT_CNG_LVL",
    "route_risk_level": "RT_RSK_IDX",
}


def build_engine(database: str) -> Engine:
    host = os.getenv("SQL_SERVER_HOST", "127.0.0.1")
    port = os.getenv("SQL_SERVER_PORT", "1433")
    user = os.getenv("SQL_ADMIN_USER", "sa")
    password = os.getenv("SQL_ADMIN_PASSWORD")
    if not password:
        raise RuntimeError("Set SQL_ADMIN_PASSWORD in .env before running ingestion.")
    encrypt = os.getenv("SQL_ENCRYPT", "yes")
    trust = os.getenv("SQL_TRUST_SERVER_CERTIFICATE", "yes")
    odbc = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={host},{port};DATABASE={database};UID={user};PWD={password};"
        f"Encrypt={encrypt};TrustServerCertificate={trust};"
        "Connection Timeout=15;"
    )
    return create_engine(
        "mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(odbc),
        fast_executemany=True,
        pool_pre_ping=True,
    )


def ensure_database(database: str) -> None:
    master = build_engine("master")
    # CREATE DATABASE must run outside a user transaction.
    with master.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        exists = conn.execute(text("SELECT DB_ID(:db)"), {"db": database}).scalar()
        if exists is None:
            print(f"Creating database [{database}]...")
            conn.exec_driver_sql(f"CREATE DATABASE [{database}]")
    master.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Load the Kaggle logistics CSV into the legacy SQL Server table.")
    parser.add_argument("--input", default=os.getenv("DATASET_PATH", "data/source/dynamic_supply_chain_logistics_dataset.csv"))
    parser.add_argument("--replace", action="store_true", help="Drop the existing FDE view/raw table and reload. Use only before recreating Phase 2 security objects.")
    args = parser.parse_args()

    data_path = Path(args.input)
    if not data_path.is_absolute():
        data_path = ROOT / data_path
    if not data_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {data_path}\nDownload the Kaggle CSV listed in data/source/data.txt first."
        )

    df = pd.read_csv(data_path)
    missing = [col for col in SOURCE_TO_LEGACY if col not in df.columns]
    if missing:
        raise ValueError(
            "The downloaded CSV does not match the expected source schema. "
            f"Missing: {missing}. Found columns: {list(df.columns)}. "
            "Update SOURCE_TO_LEGACY only after inspecting the actual file."
        )

    legacy = df[list(SOURCE_TO_LEGACY)].rename(columns=SOURCE_TO_LEGACY).copy()
    legacy["TS_UTC"] = pd.to_datetime(legacy["TS_UTC"], errors="coerce", utc=True).dt.tz_convert(None)
    for col in ["V_LAT", "V_LON", "IOT_TEMP_VAL_C", "DELAY_PROB_DEC", "PRT_CNG_LVL", "RT_RSK_IDX"]:
        legacy[col] = pd.to_numeric(legacy[col], errors="coerce")
    legacy["SYS_INGEST_FLAG"] = "Y"
    legacy["INGESTED_AT_UTC"] = pd.Timestamp.utcnow().tz_localize(None)

    database = os.getenv("SQL_DATABASE", "ColdChainDemo")
    ensure_database(database)
    engine = build_engine(database)
    with engine.begin() as conn:
        exists = conn.execute(
            text("SELECT OBJECT_ID(N'dbo.TBL_SC_FLEET_HIST_RAW', N'U')")
        ).scalar() is not None
        if exists and not args.replace:
            raise RuntimeError(
                "dbo.TBL_SC_FLEET_HIST_RAW already exists. Stop to avoid duplicate/replacement data. "
                "Use --replace only for a deliberate fresh rebuild; this drops the FDE view first."
            )
        if exists and args.replace:
            conn.exec_driver_sql("IF OBJECT_ID(N'FDE_VIEWS.VW_ACTIVE_FLEET', N'V') IS NOT NULL DROP VIEW FDE_VIEWS.VW_ACTIVE_FLEET")
            conn.exec_driver_sql("DROP TABLE dbo.TBL_SC_FLEET_HIST_RAW")

    print(f"Loading {len(legacy):,} source rows into {database}.dbo.TBL_SC_FLEET_HIST_RAW ...")
    legacy.to_sql(
        "TBL_SC_FLEET_HIST_RAW",
        engine,
        schema="dbo",
        if_exists="fail",
        index=False,
        chunksize=1000,
        method=None,
    )
    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM dbo.TBL_SC_FLEET_HIST_RAW")).scalar_one()
    engine.dispose()
    print(f"Ingestion complete. SQL Server row count: {count:,}")
    print("Next: run scripts/setup_security_and_view.sql in the ColdChainDemo database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
