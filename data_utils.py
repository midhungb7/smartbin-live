"""data_utils.py - shared helpers: campus zones + demo data generator."""
import numpy as np
import pandas as pd

# Campus zones with approximate coordinates (replace with real ones if you like)
ZONES = {
    "Main Block": (12.9346, 77.6068),
    "Library": (12.9355, 77.6075),
    "Canteen": (12.9340, 77.6080),
    "Hostel": (12.9332, 77.6058),
    "Sports Ground": (12.9360, 77.6055),
    "Parking": (12.9338, 77.6090),
}


def make_demo_data() -> pd.DataFrame:
    """Small simulated dataset, used only if campus_sample.csv is missing."""
    rng = np.random.default_rng(42)
    hours = pd.date_range("2026-11-01", periods=24 * 14, freq="h")
    zone_names = list(ZONES)
    rows = []
    for i in range(12):
        zone = zone_names[i % len(zone_names)]
        lat0, lon0 = ZONES[zone]
        lat = lat0 + rng.normal(0, 0.0003)
        lon = lon0 + rng.normal(0, 0.0003)
        fill = rng.uniform(0, 50)
        battery = rng.uniform(70, 100)
        rate = rng.uniform(0.6, 2.2)
        for t in hours:
            boost = 1.8 if 10 <= t.hour <= 14 else 1.0  # busy lunch hours
            fill += rate * boost + rng.normal(0, 0.5)
            if fill >= 97:  # bin emptied
                fill = rng.uniform(0, 5)
            battery = max(5, battery - rng.uniform(0, 0.08))
            rows.append(
                {
                    "timestamp": t,
                    "bin_id": f"BIN-{i + 1:02d}",
                    "zone": zone,
                    "lat": lat,
                    "lon": lon,
                    "fill_level": round(fill, 1),
                    "battery_level": round(battery, 1),
                    "overflow_kg": round(max(0, fill - 90) * 0.5, 2),
                    "needs_collection": int(fill >= 80),
                }
            )
    return pd.DataFrame(rows)


def load_campus_data(path="campus_sample.csv"):
    """Load the prepared real-dataset sample, or fall back to demo data."""
    import os
    if os.path.exists(path):
        df = pd.read_csv(path, parse_dates=["timestamp"])
        source = "Smart Waste IoT dataset (Mendeley) - campus sample"
    else:
        df = make_demo_data()
        source = "Demo data (run prepare_data.py to use the real dataset)"
    return df.sort_values("timestamp").reset_index(drop=True), source
