import pandas as pd
from taxi.transform import COLUMN_NAMES, clean


def trip(**changes):
    """One valid trip. Each test changes only what it checks."""
    row = {
        "taxi_type": "yellow",
        "pickup_datetime": pd.Timestamp("2026-10-05 10:00"),
        "dropoff_datetime": pd.Timestamp("2026-10-05 10:15"),
        "PULocationID": 161, "DOLocationID": 237,
        "passenger_count": 1.0, "trip_distance": 2.5, "payment_type": 1,
        "fare_amount": 14.0, "tip_amount": 3.0, "total_amount": 22.0,
    }
    return pd.DataFrame([{**row, **changes}])


def test_valid_trip_is_kept_with_new_column_names():
    result = clean(trip())
    assert len(result) == 1
    assert list(result.columns) == list(COLUMN_NAMES.values())


def test_negative_fare_is_rejected():
    assert clean(trip(fare_amount=-14.0)).empty


def test_missing_passengers_and_payment_do_not_remove_the_row():
    assert len(clean(trip(passenger_count=None, payment_type=None))) == 1


def test_trip_shorter_than_one_minute_is_rejected():
    result = clean(trip(
        pickup_datetime=pd.Timestamp("2026-10-05 10:00:00"),
        dropoff_datetime=pd.Timestamp("2026-10-05 10:00:59"),
    ))
    assert result.empty


def test_zero_distance_is_rejected():
    assert clean(trip(trip_distance=0.0)).empty


def test_exact_100_miles_is_kept():
    assert len(clean(trip(trip_distance=100.0))) == 1


def test_zero_passengers_becomes_missing():
    result = clean(trip(passenger_count=0.0))
    passenger_col = COLUMN_NAMES["passenger_count"]
    assert len(result) == 1
    assert pd.isna(result.iloc[0][passenger_col])


def test_duplicate_rows_are_deduplicated():
    duplicates = pd.concat([trip(), trip()], ignore_index=True)
    assert len(clean(duplicates)) == 1
