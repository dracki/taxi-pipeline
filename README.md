# taxi-pipeline

## Overview

A daily batch pipeline that loads New York City taxi trips into SQL Server. Python reads one day of yellow and green taxi trips from Parquet files, cleans them, and loads them through three layers: **bronze** (raw), **silver** (clean, typed) and **gold** (daily totals per taxi zone).

- Each run loads the next missing day. Passing a date reloads that day, and reloading is safe to repeat.
- If a source file is missing, nothing is loaded and the next run tries the same day again.
- October 2026: 4,415,601 trips read, 237,492 rejected (5.4%), 4,178,109 saved.

**Result: yellow vs green taxis by pickup borough, October 2026** (from `gold.v_boroughs`)

| Borough | Yellow trips | Green trips | Yellow revenue | Green revenue | Yellow $/trip | Green $/trip |
|---|---:|---:|---:|---:|---:|---:|
| Manhattan | 3,626,424 | 26,809 | $101,162,467.68 | $638,151.87 | 27.90 | 23.80 |
| Queens | 341,149 | 10,392 | $24,193,831.58 | $304,108.60 | 70.92 | 29.26 |
| Brooklyn | 138,140 | 7,411 | $5,751,688.79 | $253,453.05 | 41.64 | 34.20 |
| Bronx | 21,837 | 1,101 | $901,673.50 | $37,243.33 | 41.29 | 33.83 |
| Staten Island | 547 | 19 | $29,655.12 | $680.20 | 54.21 | 35.80 |
| EWR (Newark Airport) | 25 | 0 | $2,821.04 | $0.00 | 112.84 | – |
| Unknown | 3,560 | 58 | $138,341.88 | $1,343.01 | 38.86 | 23.16 |
| N/A | 614 | 23 | $60,468.77 | $2,093.87 | 98.48 | 91.04 |
| **Total** | **4,132,296** | **45,813** | **$132,240,948.36** | **$1,237,073.93** | **32.00** | **27.00** |

Manhattan accounts for 88% of yellow trips but only 59% of green trips. Green taxis are relatively stronger in Queens (23% of their trips, against 8% for yellow) and Brooklyn (16% against 3%).

Revenue is the sum of `total_amount`: what passengers were charged, including taxes, tolls and card tips, but not cash tips. `Unknown` and `N/A` are values from the TLC zone dictionary, kept as they are.

### Data source

The data comes from the [NYC Taxi and Limousine Commission (TLC) trip record data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) page. TLC publishes it monthly, typically with a two-month delay. Parquet files are not in this repository, so download these three files:

| File | Where on the TLC page | Direct link |
|---|---|---|
| `yellow_tripdata_2026-10.parquet` | 2026 → October → Yellow Taxi Trip Records | [download](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2026-10.parquet) |
| `green_tripdata_2026-10.parquet` | 2026 → October → Green Taxi Trip Records | [download](https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-10.parquet) |
| `taxi_zone_lookup.csv` | Taxi Zone Lookup Table (CSV) | [download](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv) |

## Architecture

![Two Parquet files and a CSV dictionary are read by Python, started by Windows Task Scheduler, and loaded into the bronze, silver and gold layers in SQL Server](docs/architecture.png)

Editable source: [docs/architecture.drawio](docs/architecture.drawio) (open in [draw.io](https://app.diagrams.net)).

1. **Pick the day.** The watermark is the latest `trip_date` in gold; the next run loads the day after it. A date beyond that is refused, because it would leave a gap.
2. **Read.** Only the needed columns and one day of rows are read from each Parquet file.
3. **Clean.** The rules in [Data quality](#data-quality) are applied in pandas.
4. **Load.** Bronze is replaced with the raw day. Silver and gold are then updated in a single transaction, so they cannot disagree after a failure.

Python writes both bronze and silver from the same data in memory. Bronze is a copy of the latest raw day for inspection, not the source for silver and not a history.

### Design decisions

**Why are trips with a missing passenger count kept?**
The count is missing in 1,335,898 rows, 30% of the data. The gap is not random: in the yellow data, the rows without a count are exactly the 1,324,730 trips with `payment_type = 0` (Flex Fare). Their time, distance and fare are still usable. After cleaning, trips without a known count carry $44.6M, a third of all revenue, so dropping them would remove a whole category of trips and distort the report. No metric here uses the passenger count, so the value is stored as `NULL`. A count of 0 (12,727 rows) also becomes `NULL`, because it means missing information, not an empty taxi.

**Why does silver replace the whole day, while gold uses MERGE?**
Source trips have no unique ID, so there is no reliable key to match a silver row against. Deleting the day and inserting it again is simple and gives the same result every time. Gold has a natural key: date, taxi type and zone. `MERGE` can therefore update only totals that changed, insert new ones and delete ones that disappeared. As a result, `updated_at` shows when a number really changed, not when the job last ran.

**Why are amounts in silver DECIMAL?**
`FLOAT` cannot store most cent values exactly, and the sum depends on the order of addition. Adding up the same positive yellow totals in three different orders gave `140002429.1298475`, `140002429.130097` and `140002429.12969434`. `DECIMAL(10,2)` gives exact cents. It also matters for the `MERGE`, which compares old and new revenue with `<>`: with `FLOAT`, rounding noise could look like a change. Bronze keeps `FLOAT` because it stores the values as they arrive.

## Data model

![Columns and types of the bronze, silver and gold tables, with the bronze to silver column mapping and the gold view](docs/data-model.png)

Editable source: [docs/data-model.drawio](docs/data-model.drawio). The dashed arrows from bronze to silver show how columns map, not a data flow: Python writes both tables.

| Table | One row is | Contents | Load method |
|---|---|---|---|
| `bronze.trips` | a raw trip | Source values, all columns nullable, latest loaded day only | `TRUNCATE` + `INSERT` |
| `silver.trips` | a valid trip | Clean names and types; clustered index on `pickup_at` | Delete the day + `INSERT` |
| `gold.daily_zone` | a day, taxi type and pickup zone | `trips`, `revenue`, `updated_at`; primary key `(trip_date, taxi_type, zone_id)` | `MERGE` |
| `gold.zones` | a taxi zone | Borough, zone name, service zone; primary key `zone_id` | Full replace every run |
| `gold.v_boroughs` | a day, taxi type and borough | View joining `daily_zone` and `zones` | – |

In silver, `passengers` and `payment_type` allow `NULL`; every other column is required.

## Data quality

Counts cover all of October 2026: 4,415,601 rows read.

| Rejected | Rows | Share | Why |
|---|---:|---:|---|
| Distance of 0 miles or less | 156,401 | 3.54% | The taxi did not move or the distance was not recorded |
| Shorter than 1 minute | 94,187 | 2.13% | Too short for a real trip; likely a cancelled ride or a meter error |
| Fare of $0 or less | 18,988 | 0.43% | Not a paid trip; 15,945 are negative and are often corrections |
| Total of $0 or less | 17,116 | 0.39% | Same reason; 16,578 are negative |
| Longer than 5 hours | 814 | 0.02% | Likely a meter left running |
| Longer than 100 miles | 183 | <0.01% | Implausible for a city taxi; likely a distance error |
| Exact duplicates | 0 | 0.00% | Would count a trip twice; none in this month, the rule is a safeguard |
| **Rejected in total** | **237,492** | **5.38%** | A row can break several rules, so the counts above add up to more |

The limits themselves are valid: trips of exactly 1 minute, 5 hours or 100 miles are kept.

| Kept, but handled | Rows | How |
|---|---:|---|
| Missing passenger count | 1,335,898 | Stored as `NULL` |
| Passenger count of 0 | 12,727 | Changed to `NULL` |
| Missing payment type | 11,168 | Stored as `NULL` |

These counts are taken before cleaning, so some of these rows are rejected by the rules above. Another 37 rows in the October files have a pickup date outside October. They are never read, because each run selects a single day.

### Known limitations

- **Refunded trips are still counted.** Negative amounts are often corrections of earlier trips. The pipeline rejects the correction but keeps the original trip, so revenue is slightly overstated. For 11,716 of the 16,578 rows with a negative total, silver still holds a trip with the same taxi type, times, zones and distance and exactly the opposite total. Together they are worth about $370,000, or 0.28% of the reported revenue. The fix would be to match each correction to its trip and remove both.
- **Some real revenue may be rejected.** 220,376 rejected rows have a positive total, worth $7.9M. Most of them (154,237 rows, $5.8M) have zero distance, and some may be real trips with a missing distance. This works in the opposite direction and is larger, so revenue is not simply "too high".
- **The source is not audited.** TLC receives the records from technology providers and does not guarantee their accuracy.

## How to run

Requirements: Windows, Python (developed on 3.15), SQL Server, and ODBC Driver 18 for SQL Server. The connection uses Windows authentication.

1. Install the dependencies:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Create the database and tables:

   ```powershell
   sqlcmd -S localhost -E -C -i sql\01_baza.sql
   sqlcmd -S localhost -E -C -d TaxiNYC -i sql\02_silver_gold.sql
   ```

3. Put the [three source files](#data-source) in one folder.

4. Create a `.env` file in the project folder for any setting that differs from its default:

   | Variable | Default | Meaning |
   |---|---|---|
   | `DB_SERVER` | `localhost` | SQL Server instance |
   | `DB_NAME` | `TaxiNYC` | Database name |
   | `TAXI_DATA_DIR` | `C:\AppFiles\Jupyter` | Folder with the source files |
   | `TAXI_START_DATE` | `2026-10-01` | First day to load into an empty database |

5. Run it from the project folder:

   ```powershell
   python -m taxi.main               # load the next day
   python -m taxi.main 2026-10-31    # reload a day
   1..31 | ForEach-Object { python -m taxi.main }    # load all of October into an empty database
   ```

Every run is logged to the console and to `taxi.log`. A failed run exits with code 1.

Log from a successful reload of October 31, followed by a run for a day that is not published yet:

```text
2026-12-30 15:59:57,469 INFO taxi: 2026-10-31: read 170263, rejected 5221, saved 165042
2026-12-30 15:59:58,527 WARNING taxi: 2026-11-01: missing files ['yellow_tripdata_2026-11.parquet', 'green_tripdata_2026-11.parquet'], nothing loaded
```

### Schedule

To run it every day at 06:00 with Windows Task Scheduler, run this from the project folder:

```powershell
$action  = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\python.exe" -Argument "-m taxi.main" -WorkingDirectory "$PWD"
$trigger = New-ScheduledTaskTrigger -Daily -At 06:00
Register-ScheduledTask -TaskName "taxi-pipeline" -Action $action -Trigger $trigger
```

The working directory matters: Python finds the `taxi` package there, and `taxi.log` is written there.

## Tests

The tests cover the cleaning rules in `taxi/transform.py` and need neither a database nor data files. Reading files, loading SQL Server and the `MERGE` have no automated tests.

```powershell
pip install pytest
python -m pytest -v
```

```text
tests/test_transform.py::test_valid_trip_is_kept_with_new_column_names PASSED [ 12%]
tests/test_transform.py::test_negative_fare_is_rejected PASSED           [ 25%]
tests/test_transform.py::test_missing_passengers_and_payment_do_not_remove_the_row PASSED [ 37%]
tests/test_transform.py::test_trip_shorter_than_one_minute_is_rejected PASSED [ 50%]
tests/test_transform.py::test_zero_distance_is_rejected PASSED           [ 62%]
tests/test_transform.py::test_exact_100_miles_is_kept PASSED             [ 75%]
tests/test_transform.py::test_zero_passengers_becomes_missing PASSED     [ 87%]
tests/test_transform.py::test_duplicate_rows_are_deduplicated PASSED     [100%]

============================== 8 passed in 0.81s ==============================
```
