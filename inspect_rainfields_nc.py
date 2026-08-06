"""Inspect downloaded bom704 Rainfields NetCDF samples."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import xarray as xr

SAMPLES = Path(__file__).resolve().parent / "ftp_downloads" / "samples"


def main() -> None:
    for path in sorted(SAMPLES.glob("*.nc")):
        print("=" * 70)
        print(path.name, path.stat().st_size, "bytes")
        ds = xr.open_dataset(path)
        print(ds)
        print("dims:", dict(ds.dims))
        print("coords:", list(ds.coords))
        print("data_vars:", list(ds.data_vars))
        print("attrs:")
        for key, val in ds.attrs.items():
            text = str(val)
            if len(text) > 160:
                text = text[:160] + "..."
            print(f"  {key}={text}")
        for name, var in ds.data_vars.items():
            units = var.attrs.get("units")
            long_name = var.attrs.get("long_name")
            print(f"var {name}: shape={var.shape} dims={var.dims} units={units} long={long_name}")
            arr = np.asarray(var.values)
            if np.issubdtype(arr.dtype, np.number) and arr.size:
                finite = np.isfinite(arr)
                if finite.any():
                    print(
                        "  min/max/mean=",
                        float(arr[finite].min()),
                        float(arr[finite].max()),
                        float(arr[finite].mean()),
                        "finite=",
                        int(finite.sum()),
                    )
        for cand in ("lat", "latitude", "lon", "longitude", "x", "y"):
            if cand in ds:
                vals = np.asarray(ds[cand].values)
                print(cand, "len=", vals.size, "range=", float(vals.min()), float(vals.max()))
        ds.close()


if __name__ == "__main__":
    main()
