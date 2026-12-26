"""
data_fetcher.py
Download and cache the two data sources of the temperature forecast.

  - Open-Meteo Historical API, ERA5-Land reanalysis: hourly temperature,
    humidity, wind and rain since 2019. This is the "truth" the model learns
    from and is scored against.
  - BMKG public forecast API: BMKG's own 3-day forecast for one kelurahan per
    city, every 3 hours. Used as a professional benchmark for the live
    forecast, not as training data.

Why ERA5-Land is requested explicitly: Open-Meteo's default ("best_match")
stitches several weather models together and switches between them over
time. An earlier version of this project used that default, and its 2025-2026
values ran 0.5-1.4 °C warmer than pure ERA5 for the same place. That looked
like a sudden heat wave to the model, but it was a change of source. One
reanalysis keeps the series consistent; ERA5-Land's 0.1° grid (about 10 km)
also places Bandung's highland cell better than ERA5's 0.25° grid. The cost is
a delay: ERA5-Land is published about 5 days behind real time.

Why BMKG forecasts are kept separately: they are forecasts, not observations.
Mixing them into the history would let the model train on, and be scored
against, another forecast. Each fetch is saved as its own snapshot
(`bmkg_<date>.parquet`), so snapshots collected over time can later be scored
against ERA5-Land as well.

Caching: `data/<city>/history.parquet` is reused unless `force_refresh=True`.
"""

import logging
import os
import time
from datetime import datetime

import pandas as pd
import requests

logger = logging.getLogger(__name__)

# BMKG adm4 (kelurahan) code + coordinates of the city centre for Open-Meteo.
# The 5 largest Indonesian cities by population.
STATIONS = {
    "Jakarta":  {"adm4": "31.71.01.1001", "lat": -6.2088, "lon": 106.8456},  # Gambir, Jakarta Pusat
    "Surabaya": {"adm4": "35.78.01.1001", "lat": -7.2575, "lon": 112.7521},  # Karang Pilang
    "Bandung":  {"adm4": "32.73.01.1001", "lat": -6.9175, "lon": 107.6191},  # Sukarasa, Sukasari
    "Medan":    {"adm4": "12.71.01.1001", "lat": 3.5952,  "lon": 98.6722},   # Pasar Baru; north of the equator
    "Semarang": {"adm4": "33.74.01.1001", "lat": -6.9932, "lon": 110.4203},  # Miroto, Semarang Tengah
}

BMKG_URL = "https://api.bmkg.go.id/publik/prakiraan-cuaca"
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
REANALYSIS = "era5_land"

# Temperature and humidity come from ERA5-Land. ERA5-Land has no wind, rain or
# cloud on Open-Meteo, so those come from ERA5, its parent reanalysis (same
# model, same delay, coarser grid).
LAND_VARS = {"temperature_2m": "temperature", "relative_humidity_2m": "humidity"}
AUX_VARS = {"wind_speed_10m": "wind_speed", "precipitation": "precipitation", "cloud_cover": "cloud_cover"}


def fetch_history(lat, lon, start="2019-01-01"):
    """ERA5-Land temperature and humidity joined with ERA5 wind, rain and cloud."""
    land = fetch_model(lat, lon, start, REANALYSIS, LAND_VARS)
    time.sleep(1)
    aux = fetch_model(lat, lon, start, "era5", AUX_VARS)
    return land.merge(aux, on="timestamp", how="left")


def fetch_model(lat, lon, start, model, variables):
    """Hourly series from one Open-Meteo model, local time (Asia/Jakarta).
    Trailing hours that are not published yet (NaN) are dropped."""
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": start, "end_date": datetime.now().strftime("%Y-%m-%d"),
        "hourly": ",".join(variables), "timezone": "Asia/Jakarta",
    }
    if model != "best_match":
        params["models"] = model
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=90)
    resp.raise_for_status()
    hourly = resp.json()["hourly"]
    df = pd.DataFrame({"timestamp": pd.to_datetime(hourly["time"])})
    for api_name, col in variables.items():
        df[col] = pd.to_numeric(pd.Series(hourly[api_name]), errors="coerce")
    last = df[list(variables.values())[0]].last_valid_index()
    return df.loc[:last].reset_index(drop=True)


def fetch_bmkg_forecast(adm4):
    """BMKG's current forecast for one kelurahan: about 3 days, every 3 hours.
    Returns an empty frame if the API is unreachable."""
    try:
        resp = requests.get(BMKG_URL, params={"adm4": adm4}, timeout=20)
        resp.raise_for_status()
        rows = [item for day in resp.json()["data"][0]["cuaca"] for item in day]
    except Exception as exc:  # the live benchmark is optional
        logger.warning(f"BMKG forecast unavailable for {adm4}: {exc}")
        return pd.DataFrame(columns=["timestamp", "temperature", "issued"])
    df = pd.DataFrame(rows)
    out = pd.DataFrame({
        "timestamp": pd.to_datetime(df["local_datetime"]),
        "temperature": pd.to_numeric(df["t"], errors="coerce"),
    })
    out["issued"] = pd.Timestamp.now().floor("h")
    return out


def load_all(stations=None, start="2019-01-01", force_refresh=False, with_bmkg=True):
    """History (cached) and a fresh BMKG snapshot per city.
    Returns {city: {"history": DataFrame, "bmkg": DataFrame}}."""
    stations = stations or list(STATIONS)
    out = {}
    for name in stations:
        cfg = STATIONS[name]
        city_dir = os.path.join(DATA_DIR, name.lower())
        os.makedirs(city_dir, exist_ok=True)
        path = os.path.join(city_dir, "history.parquet")

        if force_refresh or not os.path.exists(path):
            logger.info(f"[Fetch] {name}: Open-Meteo {REANALYSIS} since {start}")
            hist = fetch_history(cfg["lat"], cfg["lon"], start=start)
            hist.to_parquet(path, index=False)
            time.sleep(1)
        else:
            hist = pd.read_parquet(path)

        bmkg = pd.DataFrame(columns=["timestamp", "temperature", "issued"])
        if with_bmkg:
            bmkg = fetch_bmkg_forecast(cfg["adm4"])
            if not bmkg.empty:
                stamp = bmkg["issued"].iloc[0].strftime("%Y%m%d")
                bmkg.to_parquet(os.path.join(city_dir, f"bmkg_{stamp}.parquet"), index=False)
        out[name] = {"history": hist, "bmkg": bmkg}
    return out


def source_check(name="Jakarta", start="2019-01-01"):
    """Monthly mean temperature from the default 'best_match' blend vs the
    reanalysis this project uses, for one city. Shows why the source is fixed."""
    cfg = STATIONS[name]
    temp_only = {"temperature_2m": "temperature"}
    series = {}
    for model in ["best_match", REANALYSIS]:
        df = fetch_model(cfg["lat"], cfg["lon"], start, model, temp_only)
        series[model] = df.set_index("timestamp")["temperature"]
        time.sleep(1)
    monthly = pd.DataFrame(series).resample("MS").mean().dropna()
    return monthly


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    data = load_all(force_refresh=True)
    for city, d in data.items():
        h = d["history"]
        print(f"{city}: {len(h):,} hours, {h['timestamp'].min()} -> {h['timestamp'].max()}, "
              f"BMKG rows {len(d['bmkg'])}")
