CREATE TABLE silver.trips (
    taxi_type    VARCHAR(6)    NOT NULL,
    pickup_at    DATETIME2(0)  NOT NULL,
    dropoff_at   DATETIME2(0)  NOT NULL,
    pickup_zone  INT           NOT NULL,
    dropoff_zone INT           NOT NULL,
    passengers   TINYINT       NULL,
    distance     DECIMAL(9,2)  NOT NULL,
    payment_type TINYINT       NULL,
    fare         DECIMAL(10,2) NOT NULL,
    tip          DECIMAL(10,2) NOT NULL,
    total        DECIMAL(10,2) NOT NULL
);
CREATE CLUSTERED INDEX IX_trips ON silver.trips (pickup_at);

CREATE TABLE gold.daily_zone (
    trip_date  DATE          NOT NULL,
    taxi_type  VARCHAR(6)    NOT NULL,
    zone_id    INT           NOT NULL,
    trips      INT           NOT NULL,
    revenue    DECIMAL(14,2) NOT NULL,
    updated_at DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT PK_daily_zone PRIMARY KEY (trip_date, taxi_type, zone_id)
);
GO
CREATE VIEW gold.v_boroughs AS
SELECT d.trip_date, d.taxi_type, z.borough,
       SUM(d.trips) AS trips, SUM(d.revenue) AS revenue
FROM gold.daily_zone AS d
JOIN gold.zones AS z ON z.zone_id = d.zone_id
GROUP BY d.trip_date, d.taxi_type, z.borough;