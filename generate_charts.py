"""Generate Seabreeze-style Perth coastal forecast chart PNGs."""

from pathlib import Path

from charts import render_all
from data_sources import fetch_all


def main() -> None:
    root = Path(__file__).resolve().parent
    out = root / "charts"
    print("Fetching ECMWF IFS + WAM forecasts via Open-Meteo for Perth…")
    bundle = fetch_all(forecast_days=7)
    print(f"Weather point: {bundle.meta['weather']}")
    print(f"Marine point:  {bundle.meta['marine']}")
    print(f"Sea-level point: {bundle.meta['sea_level']}")
    print("Model verification:")
    for source, provenance in bundle.meta["provenance"].items():
        print(
            f"  {source}: requested {provenance['requested_model']}; "
            f"response.Model() = {provenance['returned_model_number']} "
            f"({provenance['returned_model_name']})"
        )
    paths = render_all(bundle, out)
    print(f"Wrote {len(paths)} charts:")
    for p in paths:
        print(f"  {p}")
    print(bundle.meta["attribution"])


if __name__ == "__main__":
    main()
