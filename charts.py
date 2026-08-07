"""Seabreeze-inspired matplotlib charts for Perth coastal forecasts."""

from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from data_sources import ForecastBundle


def _attribution(bundle: ForecastBundle) -> str:
    return bundle.meta.get("plot_attribution", "Open-Meteo")


def _style_axes(ax, ylabel_left: str, ylabel_right: str | None = None, ax2=None):
    ax.set_ylabel(ylabel_left, fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    if ax2 is not None and ylabel_right:
        ax2.set_ylabel(ylabel_right, fontsize=10)
        ax2.spines["top"].set_visible(False)


def _day_ticks(ax, times: pd.Series):
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%A %-d" if False else "%a %d"))
    # Windows strftime lacks %-d; use %#d on Windows or day number via FuncFormatter.
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    ax.set_xlim(times.iloc[0], times.iloc[-1])


def _wind_color(speed_kn: float) -> str:
    # Seabreeze legend (approx): light red, moderate yellow, fresh green, strong brown.
    if speed_kn >= 35:
        return "#8B5A2B"
    if speed_kn >= 18:
        return "#2E8B57"
    if speed_kn >= 12:
        return "#DAA520"
    return "#C0392B"


def _draw_direction_arrows(ax, times, y, going_deg, colors, size: float = 70):
    """Plot Seabreeze-like direction markers (fixed screen size, not quiver length).

    `going_deg` is meteorological travel direction: 0=N, 90=E.
    Matplotlib marker rotation is CCW from east, so rotate = 90 - going_deg.
    """
    from matplotlib.markers import MarkerStyle

    for t, yi, deg, color in zip(times, y, going_deg, colors):
        if pd.isna(yi) or pd.isna(deg):
            continue
        marker = MarkerStyle(">")
        marker._transform = marker.get_transform().rotate_deg(90.0 - float(deg))
        ax.scatter(
            [t],
            [yi],
            marker=marker,
            s=size,
            c=[color],
            linewidths=0.25,
            edgecolors="white",
            zorder=5,
        )


def plot_wind_wave(bundle: ForecastBundle, out: Path | None = None):
    """Wind arrows (speed + direction) over wave-height area — Seabreeze top chart."""
    w = bundle.weather_hourly
    m = bundle.marine_hourly
    df = pd.merge_asof(
        w.sort_values("time"),
        m[["time", "wave_height"]].sort_values("time"),
        on="time",
        direction="nearest",
    )

    fig, ax = plt.subplots(figsize=(14, 5), dpi=140)
    ax.fill_between(df["time"], df["wave_height"], color="#7EB6D9", alpha=0.55, label="Wave height")
    ax.set_ylim(0, max(8, float(df["wave_height"].max()) * 1.25))
    ax2 = ax.twinx()

    # Open-Meteo is hourly — plot every hour (~24 arrows/day), like Seabreeze density.
    # (Earlier PoC thinned to ~8/day which looked sparse.)
    sub = df
    # Meteorological direction = where wind comes FROM. Seabreeze arrows show where wind is GOING.
    going_deg = (sub["wind_direction_10m"].to_numpy() + 180.0) % 360.0
    colors = [_wind_color(float(s)) for s in sub["wind_speed_10m"]]
    _draw_direction_arrows(
        ax2,
        sub["time"].to_numpy(),
        sub["wind_speed_10m"].to_numpy(),
        going_deg,
        colors,
        size=55,
    )
    ax2.plot(df["time"], df["wind_speed_10m"], color="#666666", linewidth=0.6, alpha=0.35)
    ax2.set_ylim(0, max(40, float(df["wind_speed_10m"].max()) * 1.25))

    _style_axes(ax, "Wave Height - Metres", "Wind Speed - kn", ax2)
    _day_ticks(ax, df["time"])
    ax.set_title("7 day wind & wave forecast for Perth (Coastal)", loc="left", fontsize=12, pad=10)
    fig.text(0.99, 0.02, _attribution(bundle), ha="right", fontsize=8, color="#888888")
    fig.tight_layout()
    if out:
        fig.savefig(out, bbox_inches="tight")
    return fig


def plot_wave_period(bundle: ForecastBundle, out: Path | None = None):
    """Wave height area + period/direction arrows — Seabreeze wave chart."""
    m = bundle.marine_hourly
    fig, ax = plt.subplots(figsize=(14, 4.5), dpi=140)
    ax.fill_between(m["time"], m["wave_height"], color="#7EB6D9", alpha=0.55)
    ax.set_ylim(0, max(6, float(m["wave_height"].max()) * 1.25))
    ax2 = ax.twinx()

    # Hourly wave dir/period arrows to match Seabreeze density.
    sub = m
    # Wave direction in Open-Meteo = where waves come FROM; arrow shows travel direction.
    going = (sub["wave_direction"].to_numpy() + 180.0) % 360.0
    colors = ["#2F6FED"] * len(sub)
    _draw_direction_arrows(
        ax2,
        sub["time"].to_numpy(),
        sub["wave_period"].to_numpy(),
        going,
        colors,
        size=50,
    )
    ax2.set_ylim(0, max(20, float(m["wave_period"].max()) * 1.25))

    _style_axes(ax, "Wave Height - Metres", "Wave Period - Second", ax2)
    _day_ticks(ax, m["time"])
    ax.set_title("7 day wave height/dir/period forecast for Perth (Coastal)", loc="left", fontsize=12)
    fig.text(0.99, 0.02, _attribution(bundle), ha="right", fontsize=8, color="#888888")
    fig.tight_layout()
    if out:
        fig.savefig(out, bbox_inches="tight")
    return fig


def plot_tides(bundle: ForecastBundle, out: Path | None = None):
    """Tide area with high/low labels. Uses sea_level_height_msl (not LAT datum)."""
    m = bundle.marine_hourly.copy()
    # Shift so chart starts near typical Fremantle-like positive heights for readability.
    # Open-Meteo MSL anomalies are small; offset for visual PoC only.
    tide = m["sea_level_height_msl"].astype(float)
    display = tide - tide.min() + 0.4
    m["tide_m"] = display

    fig, ax = plt.subplots(figsize=(14, 4.5), dpi=140)
    ax.fill_between(m["time"], m["tide_m"], color="#9ED7E8", alpha=0.75)
    ax.plot(m["time"], m["tide_m"], color="#5BA3B8", linewidth=1.2)

    y = m["tide_m"].to_numpy()
    peaks, _ = find_peaks(y, distance=6)
    troughs, _ = find_peaks(-y, distance=6)

    def _label(idx: int, color: str):
        t = m["time"].iloc[idx]
        val = m["tide_m"].iloc[idx]
        ax.annotate(
            f"{val:.1f}",
            xy=(t, val),
            xytext=(0, 8 if color == "#1F8A3B" else -14),
            textcoords="offset points",
            ha="center",
            va="bottom" if color == "#1F8A3B" else "top",
            fontsize=8,
            color="white",
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.25", fc=color, ec="none", alpha=0.9),
        )

    for i in peaks:
        _label(int(i), "#1F8A3B")
    for i in troughs:
        _label(int(i), "#C0392B")

    ax2 = ax.twinx()
    ax.set_ylim(0, max(2.0, float(m["tide_m"].max()) * 1.25))
    ax2.set_ylim(0, ax.get_ylim()[1] * 3.28084)  # rough metres→feet mirror
    _style_axes(ax, "Tide Height - Metres", "Tide Height - Feet", ax2)
    _day_ticks(ax, m["time"])
    ax.set_title("7 day tide forecast for Fremantle (PoC / MSL-based)", loc="left", fontsize=12)
    fig.text(
        0.01,
        0.02,
        "Note: ECMWF/Open-Meteo sea level ≠ BOM tide-table datum; timing/shape only for PoC.",
        fontsize=7,
        color="#666666",
    )
    fig.text(0.99, 0.02, _attribution(bundle), ha="right", fontsize=8, color="#888888")
    fig.tight_layout()
    if out:
        fig.savefig(out, bbox_inches="tight")
    return fig


def plot_temperature(bundle: ForecastBundle, out: Path | None = None):
    w = bundle.weather_hourly
    d = bundle.weather_daily
    fig, ax = plt.subplots(figsize=(14, 4.2), dpi=140)
    ax.plot(w["time"], w["temperature_2m"], color="#2E8B57", linewidth=1.6)
    ax.axhline(0, color="#cccccc", linewidth=0.8)

    for _, row in d.iterrows():
        day = row["time"].normalize()
        day_slice = w[(w["time"] >= day) & (w["time"] < day + pd.Timedelta(days=1))]
        if day_slice.empty:
            continue
        imax = day_slice["temperature_2m"].idxmax()
        imin = day_slice["temperature_2m"].idxmin()
        for idx, color in ((imax, "#C0392B"), (imin, "#2F6FED")):
            ax.annotate(
                f"{w.loc[idx, 'temperature_2m']:.0f}",
                xy=(w.loc[idx, "time"], w.loc[idx, "temperature_2m"]),
                xytext=(0, 8 if color == "#C0392B" else -12),
                textcoords="offset points",
                ha="center",
                fontsize=8,
                color="white",
                fontweight="bold",
                bbox=dict(boxstyle="square,pad=0.2", fc=color, ec="none"),
            )

    lo = min(-5, float(w["temperature_2m"].min()) - 2)
    hi = max(25, float(w["temperature_2m"].max()) + 2)
    ax.set_ylim(lo, hi)
    ax2 = ax.twinx()
    ax2.set_ylim(lo, hi)
    _style_axes(ax, "Temperature - °C", "Temperature - °C", ax2)
    _day_ticks(ax, w["time"])
    ax.set_title("7 day temperature forecast for Perth (Coastal)", loc="left", fontsize=12)
    fig.text(0.99, 0.02, _attribution(bundle), ha="right", fontsize=8, color="#888888")
    fig.tight_layout()
    if out:
        fig.savefig(out, bbox_inches="tight")
    return fig


def plot_rain(bundle: ForecastBundle, out: Path | None = None):
    w = bundle.weather_hourly
    fig, ax = plt.subplots(figsize=(14, 4.2), dpi=140)
    ax.plot(w["time"], w["precipitation_probability"], color="#E67E22", linewidth=1.5, label="% chance")
    ax.set_ylim(0, 100)
    ax2 = ax.twinx()
    width = pd.Timedelta(hours=0.7)
    ax2.bar(w["time"], w["precipitation"], width=width, color="#5DADE2", alpha=0.75, label="mm")
    ax2.set_ylim(0, max(5, float(w["precipitation"].max()) * 1.4))
    _style_axes(ax, "Rain - % Chance", "Rain - mm", ax2)
    _day_ticks(ax, w["time"])
    ax.set_title("7 day rain forecast for Perth (Coastal)", loc="left", fontsize=12)
    fig.text(0.99, 0.02, _attribution(bundle), ha="right", fontsize=8, color="#888888")
    fig.tight_layout()
    if out:
        fig.savefig(out, bbox_inches="tight")
    return fig


def render_all(bundle: ForecastBundle, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, fn in [
        ("01_wind_wave.png", plot_wind_wave),
        ("02_wave_period.png", plot_wave_period),
        ("03_tides.png", plot_tides),
        ("04_temperature.png", plot_temperature),
        ("05_rain.png", plot_rain),
    ]:
        path = out_dir / name
        fig = fn(bundle, path)
        plt.close(fig)
        paths.append(path)
    return paths
