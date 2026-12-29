import pyodbc
from datetime import date, timedelta

import taxi.config as config

MERGE_GOLD = """
        DECLARE @day DATE = ?;

        MERGE gold.daily_zone WITH (HOLDLOCK) AS target
        USING (
            SELECT @day AS trip_date, taxi_type, pickup_zone AS zone_id,
                COUNT(*) AS trips, SUM(total) AS revenue
            FROM silver.trips
            WHERE pickup_at >= @day AND pickup_at < DATEADD(DAY, 1, @day)
            GROUP BY taxi_type, pickup_zone
        ) AS source
        ON target.trip_date = source.trip_date
        AND target.taxi_type = source.taxi_type
        AND target.zone_id = source.zone_id
        WHEN MATCHED AND (target.trips <> source.trips OR target.revenue <> source.revenue) THEN
            UPDATE SET trips = source.trips,
                    revenue = source.revenue,
                    updated_at = SYSDATETIME()
        WHEN NOT MATCHED BY TARGET THEN
            INSERT (trip_date, taxi_type, zone_id, trips, revenue)
            VALUES (source.trip_date, source.taxi_type, source.zone_id, source.trips, source.revenue)
        WHEN NOT MATCHED BY SOURCE AND target.trip_date = @day THEN
            DELETE;
    """

def connect():
    connStr = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={config.SERVER};DATABASE={config.DATABASE};"
        "Trusted_Connection=yes;TrustServerCertificate=yes;"
    )
    return pyodbc.connect(connStr)


def to_rows(df):
    """SQL Server rejects NaN, so missing values become None, which is NULL."""
    objects = df.astype(object).where(df.notna(), None)
    return list(objects.itertuples(index=False, name=None))


def save_bronze(conn, df):
    cur = conn.cursor()
    cur.fast_executemany = True   # sends rows in batches, much faster
    try:
        cur.execute("TRUNCATE TABLE bronze.trips")
        cur.executemany(
            "INSERT INTO bronze.trips VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            to_rows(df),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

def save_zones(conn, df):
    """Small lookup table, so every run replaces all of it."""
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM gold.zones")
        cur.executemany("INSERT INTO gold.zones VALUES (?, ?, ?, ?)", to_rows(df))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

def save_silver(conn, df, day):
    """Replace the whole day: delete old rows and insert new ones."""
    cur = conn.cursor()
    cur.fast_executemany = True
    try:
        cur.execute(
            "DELETE FROM silver.trips "
            "WHERE pickup_at >= ? AND pickup_at < DATEADD(DAY, 1, ?)",
            day, day,
        )
        cur.executemany(
            "INSERT INTO silver.trips VALUES (?, ?, ?, ?, ?, ?, "
            "CAST(? AS FLOAT), ?, CAST(? AS FLOAT), CAST(? AS FLOAT), CAST(? AS FLOAT))",
            to_rows(df),
        )
        cur.execute(MERGE_GOLD, day)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

def next_day(conn, start_date):
    """Watermark: the day after the last loaded one."""
    last_day = conn.cursor().execute("SELECT MAX(trip_date) FROM gold.daily_zone").fetchval()
    return last_day + timedelta(days=1) if last_day else date.fromisoformat(start_date)