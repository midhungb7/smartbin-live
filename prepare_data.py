"""
prepare_data.py - run ONCE to turn the huge Mendeley dataset into a small
campus sample (campus_sample.csv) that the dashboard can load quickly.

Steps:
 1. Download the CSV from https://data.mendeley.com/datasets/ctt5kwppwt/2
 2. Save it in this folder as  waste_raw.csv
 3. Run:  python prepare_data.py

The raw file has no single 'timestamp' column, so this script builds one
from the 'date' and 'time_slot' columns.
"""
import sys

import numpy as np
import pandas as pd

from data_utils import ZONES  # Dhaka areas are re-mapped to CHRIST campus zones

RAW_FILE = "waste_raw.csv"
OUT_FILE = "campus_sample.csv"
N_BINS = 12  # how many bins to keep
DAYS = 28  # how many days of data to keep

# Column names in the RAW file (change these if your file uses other names)
COL = {
    "bin": "bin_id",
    "date": "date",
    "slot": "time_slot",  # optional (hour of the day)
    "fill": "fill_level",
    "battery": "battery_level",  # optional
    "overflow": "overflow_kg",  # optional
    "need": "needs_collection",  # optional
}


def make_timestamp(df):
    """Combine 'date' + 'time_slot' into one timestamp column."""
    day = pd.to_datetime(df[COL["date"]], errors="coerce").dt.normalize()
    if COL["slot"] not in df.columns:
        return day
    slot = df[COL["slot"]]
    if pd.api.types.is_numeric_dtype(slot):
        hours = slot.astype(float)
    else:
        text = slot.astype(str).str.strip().str.lower()
        named = {"night": 2, "early morning": 5, "morning": 8, "noon": 12,
                 "afternoon": 14, "evening": 18}
        hours = pd.to_numeric(text.str.extract(r"(\d{1,2})")[0], errors="coerce")
        hours = hours.where(~(text.str.contains("pm") & (hours < 12)), hours + 12)
        hours = hours.where(~(text.str.contains("am") & (hours == 12)), 0)
        hours = hours.fillna(text.map(named))
    return day + pd.to_timedelta(hours.fillna(0), unit="h")


# --- check that the columns exist ---
available = pd.read_csv(RAW_FILE, nrows=0).columns.tolist()
for key in ("bin", "date", "fill"):
    if COL[key] not in available:
        print(f"Column '{COL[key]}' not found. Columns in your file:\n{available}")
        print("Fix the COL dictionary at the top of this file and run again.")
        sys.exit(1)
use = [c for c in COL.values() if c in available]

# --- read the big file in pieces and keep only what we need ---
keep_bins, start, pieces = None, None, []
for chunk in pd.read_csv(RAW_FILE, usecols=use, chunksize=500_000):
    chunk["timestamp"] = make_timestamp(chunk)
    chunk = chunk.dropna(subset=["timestamp"])
    if keep_bins is None:  # decide bins and start date from the first piece
        keep_bins = list(chunk[COL["bin"]].unique()[:N_BINS])
        start = chunk["timestamp"].min()
    part = chunk[chunk[COL["bin"]].isin(keep_bins)]
    part = part[part["timestamp"] < start + pd.Timedelta(days=DAYS)]
    pieces.append(part)

df = pd.concat(pieces)

# --- rename to the names the dashboard expects ---
df = df.rename(
    columns={
        COL["bin"]: "bin_id",
        COL["fill"]: "fill_level",
        COL["battery"]: "battery_level",
        COL["overflow"]: "overflow_kg",
        COL["need"]: "needs_collection",
    }
)
df["fill_level"] = df["fill_level"].clip(0, 100)
if "battery_level" not in df:
    df["battery_level"] = 100.0
df["battery_level"] = df["battery_level"].clip(0, 100)
if "overflow_kg" not in df:
    df["overflow_kg"] = 0.0
if "needs_collection" not in df:
    df["needs_collection"] = (df["fill_level"] >= 80).astype(int)

# --- give every bin a campus zone and map position ---
rng = np.random.default_rng(1)
zone_names = list(ZONES)
info = {}
for i, b in enumerate(sorted(keep_bins, key=str)):
    zone = zone_names[i % len(zone_names)]
    lat0, lon0 = ZONES[zone]
    info[b] = (zone, lat0 + rng.normal(0, 0.0003), lon0 + rng.normal(0, 0.0003))
df["zone"] = df["bin_id"].map(lambda b: info[b][0])
df["lat"] = df["bin_id"].map(lambda b: info[b][1])
df["lon"] = df["bin_id"].map(lambda b: info[b][2])

cols = ["timestamp", "bin_id", "zone", "lat", "lon", "fill_level",
        "battery_level", "overflow_kg", "needs_collection"]
df[cols].sort_values("timestamp").to_csv(OUT_FILE, index=False)
print(f"Saved {len(df):,} rows for {len(keep_bins)} bins -> {OUT_FILE}")
print(f"Time range: {df['timestamp'].min()}  to  {df['timestamp'].max()}")
