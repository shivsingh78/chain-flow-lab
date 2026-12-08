from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

REQUIRED = [
    "timestamp",
    "vehicle_gps_latitude",
    "vehicle_gps_longitude",
    "iot_temperature",
    "cargo_condition_status",
    "risk_classification",
    "delay_probability",
    "port_congestion_level",
    "route_risk_level",
]

ALIASES = {
    "timestamp": ["timestamp", "Timestamp", "TS_UTC"],
    "vehicle_gps_latitude": ["vehicle_gps_latitude", "Vehicle GPS Latitude", "latitude"],
    "vehicle_gps_longitude": ["vehicle_gps_longitude", "Vehicle GPS Longitude", "longitude"],
    "iot_temperature": ["iot_temperature", "IoT Temperature", "temperature"],
    "cargo_condition_status": ["cargo_condition_status", "Cargo Condition Status"],
    "risk_classification": ["risk_classification", "Risk Classification"],
    "delay_probability": ["delay_probability", "Delay Probability"],
    "port_congestion_level": ["port_congestion_level", "Port Congestion Level"],
    "route_risk_level": ["route_risk_level", "Route Risk Level"],
}


def norm(value: str) -> str:
    return "".join(ch.lower() for ch in value if ch.isalnum())


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect the Kaggle CSV before SQL ingestion.")
    parser.add_argument("--input", default="data/source/dynamic_supply_chain_logistics_dataset.csv")
    args = parser.parse_args()
    path = Path(args.input)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    if not path.exists():
        print(f"Dataset not found: {path}")
        print("Download it from the Kaggle URL in data/source/data.txt and place the CSV here.")
        return 2

    df = pd.read_csv(path, nrows=10)
    available = {norm(str(c)): str(c) for c in df.columns}
    missing = []
    resolved = {}
    for canonical in REQUIRED:
        found = next((available[norm(alias)] for alias in ALIASES[canonical] if norm(alias) in available), None)
        if found:
            resolved[canonical] = found
        else:
            missing.append(canonical)

    print(f"File: {path}")
    print(f"Columns discovered: {len(df.columns)}")
    for canonical, actual in resolved.items():
        print(f"  {canonical:28} <- {actual}")
    if missing:
        print("\nMissing required fields:")
        for col in missing:
            print(f"  - {col}")
        print("\nDo not run ingestion until the source-to-legacy mapping is updated.")
        print("Actual columns:", list(df.columns))
        return 1
    print("\nDataset header check passed. This was a 10-row header sample, not a full data-quality audit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
