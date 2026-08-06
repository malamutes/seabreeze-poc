"""Sync whitelisted Rainfields3 NetCDF from bom704 FTP to a local archive.

Uses Desktop/bom-ftp/bom704pngcfg by default (password never printed).

Example:
  python sync_rainfields.py
  python sync_rainfields.py --products IDR70MD,IDR70AD,IDR317MD --max-per-product 50
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from bom_ftp import DEFAULT_CFG, BomFtpConfig, connect, download_file, nlst

DEFAULT_PRODUCTS = [
    "IDR70MD",  # Serpentine merged daily 9am-9am
    "IDR70AD",  # Serpentine calibrated daily
    "IDR70M1",  # Serpentine merged 60 min
    "IDR317MD",  # WA mosaic merged daily
    "IDR317AD",  # WA mosaic calibrated daily
]

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "ftp_downloads" / "rainfields_archive"


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync bom704 Rainfields NetCDF whitelist")
    parser.add_argument("--cfg", default=str(DEFAULT_CFG))
    parser.add_argument("--products", default=",".join(DEFAULT_PRODUCTS))
    parser.add_argument("--out", type=Path, default=ARCHIVE)
    parser.add_argument("--max-per-product", type=int, default=200)
    args = parser.parse_args()

    products = {p.strip().upper() for p in args.products.split(",") if p.strip()}
    cfg = BomFtpConfig.from_ftp_script(Path(args.cfg))
    cfg.remote_dir = ""
    ftp = connect(cfg)
    try:
        ftp.cwd("/register/bom704/radar")
        names = [n.split("/")[-1] for n in nlst(ftp, ".")]
        selected: list[str] = []
        for prod in sorted(products):
            hits = sorted(
                n
                for n in names
                if n.upper().startswith(prod + ".") and n.lower().endswith(".nc")
            )
            selected.extend(hits[-args.max_per_product :])
        args.out.mkdir(parents=True, exist_ok=True)
        existing = {p.name for p in args.out.glob("*.nc")}
        todo = [n for n in selected if n not in existing]
        print(f"matched={len(selected)} already_local={len(selected) - len(todo)} download={len(todo)}")
        for name in todo:
            path = download_file(ftp, name, args.out / name)
            print(f"saved {path.name} ({path.stat().st_size} bytes)")
    finally:
        ftp.quit()


if __name__ == "__main__":
    main()
