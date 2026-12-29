import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file if it exists

SERVER = os.getenv("DB_SERVER", "localhost")
DATABASE = os.getenv("DB_NAME", "TaxiNYC")
DATA_DIR = os.getenv("TAXI_DATA_DIR", r"C:\AppFiles\Jupyter")
START_DATE = os.getenv("TAXI_START_DATE", "2026-10-01")