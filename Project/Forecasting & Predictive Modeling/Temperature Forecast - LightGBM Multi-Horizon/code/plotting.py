"""
plotting.py
Every figure of the temperature forecast, in the portfolio's shared chart
style (Project/Executive_Report_Template/chart_style.py).

Why every chart shows the baselines: the question is not "how small is the
error" but "is the model better than the free alternatives, and for how many
days". Each method keeps the same color and line style in every figure, so
the model (solid teal) can be followed from chart to chart:

  LightGBM (anomaly)           solid, accent
  Climatology + 7-day anomaly  dashed, ink
  Persistence                  dotted, red
  Climatology                  solid, muted grey

Line style doubles the color, so the methods stay apart in grayscale print
and for color-blind readers.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Executive_Report_Template"))
import chart_style as cs  # noqa: E402

cs.use()

STYLE = {
    "LightGBM (anomaly)":          dict(color=cs.ACCENT, ls="-", lw=2.4),
    "Climatology + 7-day anomaly": dict(color=cs.INK, ls="--", lw=1.6),
    "Persistence":                 dict(color=cs.BAD, ls=":", lw=2.0),
    "Climatology":                 dict(color=cs.MUTED, ls="-", lw=1.6),
}


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_source_check(monthly, path, city="Jakarta"):
    """Monthly anomaly vs 2019-2024 of the default Open-Meteo blend and of
    ERA5-Land: the gap that opens in 2025-2026 is a change of source."""
    base = monthly[monthly.index < "2025-01-01"]
    normal = base.groupby(base.index.month).mean()
    anom = monthly - normal.reindex(monthly.index.month).to_numpy()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.axhline(0, color=cs.GRID, lw=1)
    ax.plot(anom.index, anom["best_match"], color=cs.BAD, ls=":", lw=2, label="Open-Meteo default (best_match blend)")
    ax.plot(anom.index, anom["era5_land"], color=cs.ACCENT, lw=2.2, label="ERA5-Land (used here)")
    ax.set_ylabel("°C vs 2019-2024 normal")
    ax.set_title(f"{city}: monthly temperature anomaly by data source", loc="left")
    ax.legend(loc="upper left", frameon=False)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    return _save(fig, path)


def plot_mae_by_horizon(by_day, path):
    """Small multiples: MAE per horizon day, one panel per city, same y-axis."""
    cities = list(dict.fromkeys(by_day["city"]))
    fig, axes = plt.subplots(1, len(cities), figsize=(15, 4.2), sharey=True)
    for ax, city in zip(axes, cities):
        g = by_day[by_day["city"] == city].set_index("horizon_day")
        for method, st in STYLE.items():
            ax.plot(g.index, g[method], label=method, **st)
        ax.set_title(city, loc="left")
        ax.set_xticks([1, 7, 14])
        ax.set_xlabel("Days ahead")
    axes[0].set_ylabel("Mean absolute error (°C)")
    axes[0].set_ylim(0, by_day[list(STYLE)].to_numpy().max() * 1.1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.1))
    return _save(fig, path)


def plot_skill(summary, path):
    """How much lower the model's MAE is than each simple rule, per city."""
    piv = summary.pivot(index="city", columns="method", values="MAE")
    model = piv["LightGBM (anomaly)"]
    rows = {m: (1 - model / piv[m]) * 100 for m in ["Persistence", "Climatology + 7-day anomaly"]}
    df = pd.DataFrame(rows).sort_values("Climatology + 7-day anomaly")
    y = np.arange(len(df))
    fig, ax = plt.subplots(figsize=(9, 4))
    h = 0.36
    ax.barh(y + h / 2, df["Persistence"], height=h, color=cs.MUTED, label="vs persistence")
    ax.barh(y - h / 2, df["Climatology + 7-day anomaly"], height=h, color=cs.ACCENT, label="vs climatology + 7-day anomaly (best simple rule)")
    for yi, (a, b) in enumerate(zip(df["Persistence"], df["Climatology + 7-day anomaly"])):
        ax.text(a + 0.4, yi + h / 2, f"{a:.0f}%", va="center", fontsize=10, color=cs.INK)
        ax.text(b + 0.4, yi - h / 2, f"{b:.0f}%", va="center", fontsize=10, color=cs.INK)
    ax.set_yticks(y, df.index)
    ax.set_xlabel("Lower error than the simple rule (%), 14-day average")
    ax.set_xlim(0, df.to_numpy().max() * 1.15)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, fontsize=10)
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def plot_error_by_month(monthly, el_nino_from, path):
    """Two panels on one month axis: the model's bias per month (bar = mean of
    the cities, dots = each city) and rain against the month's 2019-2024
    normal. The El Niño months are shaded in both, so the reader sees that the
    misses cluster in the dry, hot second half of 2026."""
    mean = monthly.groupby("month")[["bias", "rain_pct_of_normal"]].mean()
    months = list(mean.index)
    x = np.arange(len(months))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    first = next((i for i, m in enumerate(months) if m >= el_nino_from), None)
    for ax in (ax1, ax2):
        if first is not None:
            ax.axvspan(first - 0.5, len(months) - 0.5, color=cs.GRID, alpha=0.55, lw=0, zorder=0)
        ax.grid(axis="x", visible=False)

    ax1.axhline(0, color=cs.INK, lw=0.8)
    ax1.bar(x, mean["bias"], width=0.6, color=cs.ACCENT, zorder=2, label="Mean of 5 cities")
    for _, g in monthly.groupby("city"):
        ax1.scatter([months.index(m) for m in g["month"]], g["bias"], s=14, color=cs.MUTED, zorder=3)
    ax1.scatter([], [], s=14, color=cs.MUTED, label="Each city")
    ax1.set_ylabel("Actual - forecast (°C)\nabove 0 = forecast too low")
    ax1.set_title("When the model misses: monthly bias, walk-forward backtest", loc="left")
    ax1.legend(loc="upper left", frameon=False, fontsize=10)
    if first is not None:
        ax1.text(first - 0.35, ax1.get_ylim()[1] * 0.92, f"El Niño (NOAA, from {el_nino_from.strftime('%b %Y')})",
                 fontsize=10, color=cs.INK, va="top")

    ax2.axhline(100, color=cs.INK, lw=0.8)
    ax2.bar(x, mean["rain_pct_of_normal"], width=0.6, color=cs.MUTED, zorder=2)
    ax2.set_ylabel("Rain, % of\n2019-2024 normal")
    ax2.set_xticks(x, [m.strftime("%b\n%Y") if m.month == 1 or i == 0 else m.strftime("%b") for i, m in enumerate(months)])
    return _save(fig, path)


def plot_forecast(city, hourly, forecast, bmkg, path, days_back=7):
    """Last week of ERA5-Land, the 14-day forecast with its 80% band, the
    normal for each hour, and BMKG's own forecast where it overlaps."""
    last = forecast["origin"].iloc[0]
    hist = hourly.loc[last - pd.Timedelta(days=days_back): last, "temperature"]
    fig, ax = plt.subplots(figsize=(12, 4.4))
    ax.fill_between(forecast["timestamp"], forecast["lo"], forecast["hi"], color=cs.ACCENT, alpha=0.15, lw=0,
                    label="80% band (from backtest errors)")
    ax.plot(hist.index, hist, color=cs.INK, lw=1.4, label="ERA5-Land (observed)")
    ax.plot(forecast["timestamp"], forecast["clim_target"], color=cs.MUTED, lw=1.2, label="Normal for the hour")
    ax.plot(forecast["timestamp"], forecast["forecast"], color=cs.ACCENT, lw=2, label="Model forecast")
    if bmkg is not None and not bmkg.empty:
        ax.plot(bmkg["timestamp"], bmkg["temperature"], "o", ms=6, color=cs.BAD, mec="white", mew=1.2,
                label=f"BMKG forecast, issued {bmkg['issued'].iloc[0]:%d %b} (Sumber: BMKG)")
    top = ax.get_ylim()[1]
    ax.axvline(last, color=cs.INK, lw=0.8, ls="--")
    ax.text(last, top, f" last data\n {last:%d %b %H:%M}", va="top", fontsize=10, color=cs.INK)
    if bmkg is not None and not bmkg.empty:
        now = bmkg["issued"].iloc[0]
        ax.axvline(now, color=cs.INK, lw=0.8, ls=":")
        ax.text(now, top, f" today\n {now:%d %b %H:%M}", va="top", fontsize=10, color=cs.INK)
    ax.set_ylabel("Temperature (°C)")
    ax.set_title(f"{city}: 14-day hourly forecast", loc="left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=5, frameon=False, fontsize=10)
    return _save(fig, path)


def plot_backtest_example(city, scored, path):
    """One past forecast against what happened, to show what an MAE means."""
    o = scored.groupby("origin")["fold"].first().index[-20]
    g = scored[scored["origin"] == o]
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(g["timestamp"], g["actual"], color=cs.INK, lw=1.4, label="What happened (ERA5-Land)")
    ax.plot(g["timestamp"], g["pred_model"], label="LightGBM (anomaly)", **STYLE["LightGBM (anomaly)"])
    ax.plot(g["timestamp"], g["pred_persistence"], label="Persistence", **STYLE["Persistence"])
    mae = (g["actual"] - g["pred_model"]).abs().mean()
    ax.set_title(f"{city}: forecast issued {o:%d %b %Y %H:%M}, model MAE {mae:.2f} °C", loc="left")
    ax.set_ylabel("Temperature (°C)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False)
    return _save(fig, path)


LABELS = {
    "anom_now": "Anomaly now", "anom_same_hour_last": "Same hour, last day", "anom_same_hour_3d": "Same hour, last 3 days",
    "anom_mean_24h": "Anomaly, last 24 h", "anom_mean_72h": "Anomaly, last 72 h", "anom_mean_7d": "Anomaly, last 7 days",
    "anom_mean_30d": "Anomaly, last 30 days", "anom_std_7d": "Anomaly spread, 7 days", "temp_now": "Temperature now",
    "temp_change_24h": "Change over 24 h", "humidity_now": "Humidity now", "humidity_mean_24h": "Humidity, last 24 h",
    "wind_now": "Wind now", "rain_sum_24h": "Rain, last 24 h", "rain_sum_7d": "Rain, last 7 days",
    "cloud_mean_24h": "Cloud, last 24 h", "horizon_h": "Hours ahead", "target_hour_sin": "Hour of day (sin)",
    "target_hour_cos": "Hour of day (cos)", "target_doy_sin": "Day of year (sin)", "target_doy_cos": "Day of year (cos)",
    "clim_target": "Normal at target hour", "clim_origin": "Normal at forecast hour", "origin_hour": "Forecast hour",
}


def plot_importance(imp, city, path):
    """Share of the model's total gain per feature."""
    imp = imp.sort_values().rename(index=lambda f: LABELS.get(f, f))
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.barh(imp.index, imp * 100, color=cs.highlight(list(imp.index), imp.index[-1]))
    for y, v in enumerate(imp * 100):
        ax.text(v + 0.3, y, f"{v:.0f}%", va="center", fontsize=12, color=cs.INK)
    ax.tick_params(axis="y", labelsize=13)
    ax.set_xlabel("Share of total gain (%)")
    ax.set_title(f"{city}: what the model relies on", loc="left")
    ax.grid(axis="y", visible=False)
    return _save(fig, path)
