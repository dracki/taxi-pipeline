import pyodbc


def connect():
    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        "SERVER=localhost;DATABASE=TaxiNYC;"
        "Trusted_Connection=yes;TrustServerCertificate=yes;"
    )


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