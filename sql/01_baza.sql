CREATE DATABASE TaxiNYC;
GO
USE TaxiNYC;
GO
CREATE SCHEMA bronze;
GO
CREATE SCHEMA silver;
GO
CREATE SCHEMA gold;
GO
CREATE TABLE bronze.trips (
    taxi_type        VARCHAR(6)   NULL,
    pickup_datetime  DATETIME2(0) NULL,
    dropoff_datetime DATETIME2(0) NULL,
    PULocationID     INT          NULL,
    DOLocationID     INT          NULL,
    passenger_count  FLOAT        NULL,
    trip_distance    FLOAT        NULL,
    payment_type     FLOAT        NULL,
    fare_amount      FLOAT        NULL,
    tip_amount       FLOAT        NULL,
    total_amount     FLOAT        NULL
);

CREATE TABLE gold.zones (
    zone_id      INT           NOT NULL PRIMARY KEY,
    borough      NVARCHAR(50)  NOT NULL,
    zone_name    NVARCHAR(100) NOT NULL,
    service_zone NVARCHAR(50)  NOT NULL
);