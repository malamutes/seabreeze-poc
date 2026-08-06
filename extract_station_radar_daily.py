"""Extract Rainfields3 precipitation at a station lat/lon from local NetCDF files.

Mirrors the radar-comparator role of dpird_stationQC scripts/000_*.R, but from
bom704 Rainfields grids instead of the DPIRD Radar API.

Example:
  python extract_station_radar_daily.py --lat -31.95 --lon 115.86 --station PERTH_DEMO
  python extract_station_radar_daily.py --stations-csv stations.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import CRS, Transformer

ROOT = Path(__file__).resolve().parent
DEFAULT_NC_DIRS = [
    ROOT / "ftp_downloads" / "samples",
    ROOT / "ftp_downloads" / "rainfields_archive",
]


def transformer_from_ds(ds: xr.Dataset) -> Transformer:
    attrs = ds["proj"].attrs
    crs = CRS.from_cf(
        {
            "grid_mapping_name": attrs["grid_mapping_name"],
            "standard_parallel": list(np.asarray(attrs["standard_parallel"]).tolist()),
            "longitude_of_central_meridian": float(attrs["longitude_of_central_meridian"]),
            "latitude_of_projection_origin": float(attrs["latitude_of_projection_origin"]),
            "false_easting": float(attrs.get("false_easting", 0.0)),
            "false_northing": float(attrs.get("false_northing", 0.0)),
            "semi_major_axis": float(attrs["semi_major_axis"]),
            "semi_minor_axis": float(attrs["semi_minor_axis"]),
        }
    )
    return Transformer.from_crs("EPSG:4326", crs, always_xy=True)


def sample_precip_mm(path: Path, lat: float, lon: float) -> dict:
    ds = xr.open_dataset(path)
    try:
        to_xy = transformer_from_ds(ds)
        x_km, y_km = to_xy.transform(lon, lat)
        # dataset x/y are already in km
        precip = ds["precipitation"].sel(x=x_km, y=y_km, method="nearest")
        x_used = float(precip["x"].values)
        y_used = float(precip["y"].values)
        val = float(precip.values)
        if not np.isfinite(val):
            val = np.nan
        product = path.name.split(".")[0]
        return {
            "file": path.name,
            "product_id": product,
            "station_lat": lat,
            "station_lon": lon,
            "grid_x_km": x_used,
            "grid_y_km": y_used,
            "distance_to_cell_km": float(np.hypot(x_used - x_km, y_used - y_km)),
            "start_time_utc": pd.Timestamp(ds["start_time"].values),
            "valid_time_utc": pd.Timestamp(ds["valid_time"].values),
            "radar_rainfall_mm": val,
            "title": ds.attrs.get("title"),
            "station_name": ds.attrs.get("station_name"),
            "grid_nx": int(ds.sizes.get("x", 0)),
            "grid_ny": int(ds.sizes.get("y", 0)),
            "x_span_km": float(ds["x"].max() - ds["x"].min()),
            "y_span_km": float(ds["y"].max() - ds["y"].min()),
        }
    finally:
        ds.close()


def gather_nc_files(dirs: list[Path], products: set[str] | None) -> list[Path]:
    files: list[Path] = []
    for folder in dirs:
        if not folder.exists():
            continue
        files.extend(sorted(folder.glob("*.nc")))
    if products:
        files = [p for p in files if p.name.split(".")[0].upper() in products]
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Point-sample Rainfields NetCDF for stations")
    parser.add_argument("--lat", type=float)
    parser.add_argument("--lon", type=float)
    parser.add_argument("--station", default="STATION")
    parser.add_argument("--stations-csv", type=Path, help="CSV with columns station,lat,lon")
    parser.add_argument("--nc-dir", action="append", type=Path, default=None)
    parser.add_argument("--products", default="IDR70MD,IDR70AD,IDR70M1,IDR317A1,IDR317MD")
    parser.add_argument("--out", type=Path, default=ROOT / "ftp_downloads" / "station_radar_extract.csv")
    args = parser.parse_args()

    stations: list[tuple[str, float, float]] = []
    if args.stations_csv:
        df = pd.read_csv(args.stations_csv)
        for _, row in df.iterrows():
            stations.append((str(row["station"]), float(row["lat"]), float(row["lon"])))
    elif args.lat is not None and args.lon is not None:
        stations.append((args.station, args.lat, args.lon))
    else:
        raise SystemExit("Provide --lat/--lon/--station or --stations-csv")

    nc_dirs = args.nc_dir or DEFAULT_NC_DIRS
    products = {p.strip().upper() for p in args.products.split(",") if p.strip()}
    files = gather_nc_files(nc_dirs, products)
    if not files:
        raise SystemExit(f"No NetCDF files found in {nc_dirs} for products {sorted(products)}")

    rows = []
    for station, lat, lon in stations:
        for path in files:
            try:
                rec = sample_precip_mm(path, lat, lon)
            except Exception as exc:  # noqa: BLE001 - keep batch running
                print(f"skip {path.name}: {exc}")
                continue
            rec["station"] = station
            # BOM daily products are 9am-9am local; expose Perth calendar date of valid_time
            valid_local = rec["valid_time_utc"].tz_localize("UTC").tz_convert("Australia/Perth")
            rec["valid_date_perth"] = valid_local.date().isoformat()
            rows.append(rec)

    out_df = pd.DataFrame(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(args.out, index=False)
    print(f"wrote {len(out_df)} rows -> {args.out}")
    if not out_df.empty:
        print(out_df[["station", "product_id", "valid_date_perth", "radar_rainfall_mm", "x_span_km"]].to_string(index=False))


if __name__ == "__main__":
    main()
