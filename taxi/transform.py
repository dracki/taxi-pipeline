COLUMN_NAMES = {
    "taxi_type": "taxi_type",
    "pickup_datetime": "pickup_at",
    "dropoff_datetime": "dropoff_at",
    "PULocationID": "pickup_zone",
    "DOLocationID": "dropoff_zone",
    "passenger_count": "passengers",
    "trip_distance": "distance",
    "payment_type": "payment_type",
    "fare_amount": "fare",
    "tip_amount": "tip",
    "total_amount": "total",
}


def clean(df):
    trips = df.rename(columns=COLUMN_NAMES)
    minutes = (trips["dropoff_at"] - trips["pickup_at"]).dt.total_seconds() / 60
    valid = (
        minutes.between(1, 300)
        & (trips["distance"] > 0) & (trips["distance"] <= 100)
        & (trips["fare"] > 0) & (trips["total"] > 0)
    )
    trips = trips[valid].drop_duplicates()
    # 0 passengers means missing information, not an empty taxi
    passengers = trips["passengers"].replace(0, float("nan")).astype("Int64")
    # Int64 with a capital I is an integer type that allows missing values
    payment_type = trips["payment_type"].astype("Int64")
    return trips.assign(passengers=passengers, payment_type=payment_type)