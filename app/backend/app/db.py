import os
import re
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

# Load .env
ROOT = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(f"{ROOT}/.env")

# Connect to MongoDB
connection_string = os.getenv("MONGODB_URI")

if not connection_string:
    raise RuntimeError("MONGODB_URI not set. Please add to .env")

client = MongoClient(connection_string)

db = client.runsight
runs_collection = db.runs
health_collection = db.daily_health
settings_collection = db.settings

VIEWER_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def valid_viewer(value):
    """A viewer ID is 32 lowercase hex characters. Anything else is treated as no viewer."""
    return value if value and VIEWER_PATTERN.match(value) else None


def imported_runs_collection(viewer):
    """Runs from this viewer's Apple Health upload. Each viewer has their own collection."""
    return db[f"runs_imported_{viewer}"]


def active_runs_collection(viewer=None):
    """The runs this viewer sees. Everyone sees the demo data unless they chose their own import."""
    viewer = valid_viewer(viewer)
    if viewer:
        setting = settings_collection.find_one({"_id": f"runs_source:{viewer}"})
        if setting and setting.get("value") == "imported":
            return imported_runs_collection(viewer)
    return runs_collection
