from datetime import timedelta
from pathlib import Path
from datetime import date

import pandas as pd
import database

WORKING_DIR = r"C:\AppFiles\Jupyter"

# each taxi type uses its own prefix in the date column names
PREFIXES = {"yellow": "tpep", "green": "lpep"}

COLUMNS = [
    "PULocationID", "DOLocationID", "passenger_count",
    "trip_distance", "payment_type",
    "fare_amount", "tip_amount", "total_amount",
]


def file_for(data_dir, taxi_type, day):
    """File name depends on taxi type and month, e.g. green_tripdata_2026-10.parquet."""
    return Path(data_dir) / f"{taxi_type}_tripdata_{day:%Y-%m}.parquet"


def read_trips(data_dir, taxi_type, day):
    """Read only the needed columns and only one day."""
    pickup = f"{PREFIXES[taxi_type]}_pickup_datetime"
    dropoff = f"{PREFIXES[taxi_type]}_dropoff_datetime"
    start = pd.Timestamp(day)
    end = start + timedelta(days=1)
    df = pd.read_parquet(
        file_for(data_dir, taxi_type, day),
        columns=[pickup, dropoff] + COLUMNS,
        filters=[(pickup, ">=", start), (pickup, "<", end)],
    )
    df = df.rename(columns={pickup: "pickup_datetime", dropoff: "dropoff_datetime"})
    df.insert(0, "taxi_type", taxi_type)
    return df


def read_day(data_dir, day):
    """Combine both taxi types into one table, like UNION ALL."""
    return pd.concat(
        [read_trips(data_dir, taxi_type, day) for taxi_type in PREFIXES],
        ignore_index=True,
    )


def read_zones(data_dir):
    """keep_default_na=False keeps the text N/A as text instead of NaN."""
    return pd.read_csv(Path(data_dir) / "taxi_zone_lookup.csv", keep_default_na=False)


df_trips = read_day(WORKING_DIR, date(2026, 10, 5))
df_zones = read_zones(WORKING_DIR)

conn = database.connect()
database.save_zones(conn, df_zones)
database.save_bronze(conn, df_trips)



