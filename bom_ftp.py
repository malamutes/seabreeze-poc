"""BOM FTP helpers.

Preferred (your approach — credentials stay in local cfg, never pasted in chat):
  ftp -n -s:C:\\Users\\...\\Desktop\\bom-ftp\\bom704pngcfg ftp.bom.gov.au

Or Python (reads same cfg style, does not print password):
  python bom_ftp.py list
  python bom_ftp.py tree /register/bom704
"""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass
from ftplib import FTP, FTP_TLS, error_perm
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DEFAULT_CFG = Path.home() / "OneDrive" / "Desktop" / "bom-ftp" / "bom704pngcfg"
ENV_PATH = ROOT / ".env"


@dataclass
class BomFtpConfig:
    host: str
    port: int
    user: str
    password: str
    remote_dir: str
    use_tls: bool

    @classmethod
    def from_env(cls) -> "BomFtpConfig":
        load_dotenv(ENV_PATH)
        user = os.getenv("BOM_FTP_USER", "").strip()
        password = os.getenv("BOM_FTP_PASS", "")
        if not user or not password:
            raise SystemExit(
                "Missing credentials. Either pass --cfg path\\to\\bom704pngcfg "
                "or copy .env.example -> .env."
            )
        return cls(
            host=os.getenv("BOM_FTP_HOST", "ftp.bom.gov.au").strip(),
            port=int(os.getenv("BOM_FTP_PORT", "21")),
            user=user,
            password=password,
            remote_dir=os.getenv("BOM_FTP_REMOTE_DIR", "").strip(),
            use_tls=os.getenv("BOM_FTP_TLS", "false").strip().lower() in {"1", "true", "yes"},
        )

    @classmethod
    def from_ftp_script(cls, cfg_path: Path, host: str = "ftp.bom.gov.au") -> "BomFtpConfig":
        """Parse a Windows ftp -s script used with: ftp -n -s:cfg host."""
        lines = [
            ln.strip()
            for ln in cfg_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        user = ""
        password = ""
        remote_dir = ""
        i = 0
        while i < len(lines):
            line = lines[i]
            low = line.lower()
            if low.startswith("user "):
                rest = line.split(None, 1)[1]
                bits = rest.split(None, 1)
                if len(bits) == 2:
                    user, password = bits[0], bits[1]
                else:
                    user = bits[0]
                    if i + 1 < len(lines):
                        password = lines[i + 1]
                        i += 1
            elif low.startswith("cd "):
                remote_dir = line.split(None, 1)[1].strip()
            i += 1
        if not user or not password:
            raise SystemExit(f"Could not parse user/password from {cfg_path}")
        # Guard: password line must not look like an ftp command
        if re.match(r"^(bin|ascii|cd|ls|dir|bye|prompt|hash)\b", password, re.I):
            raise SystemExit(f"Parsed password looks like an FTP command in {cfg_path}")
        return cls(
            host=host,
            port=21,
            user=user,
            password=password,
            remote_dir=remote_dir,
            use_tls=False,
        )


def connect(cfg: BomFtpConfig) -> FTP:
    if cfg.use_tls:
        ftp: FTP = FTP_TLS()
        ftp.connect(cfg.host, cfg.port, timeout=60)
        ftp.auth()
        ftp.prot_p()
    else:
        ftp = FTP()
        ftp.connect(cfg.host, cfg.port, timeout=60)
    ftp.login(cfg.user, cfg.password)
    ftp.set_pasv(True)
    if cfg.remote_dir:
        try:
            ftp.cwd(cfg.remote_dir)
        except error_perm:
            pass
    return ftp


def list_dir(ftp: FTP, path: str = ".") -> list[str]:
    lines: list[str] = []
    here = ftp.pwd()
    if path and path not in {".", ""}:
        ftp.cwd(path)
    ftp.retrlines("LIST", lines.append)
    if path and path not in {".", ""}:
        ftp.cwd(here)
    return lines


def nlst(ftp: FTP, path: str = ".") -> list[str]:
    try:
        return ftp.nlst(path)
    except error_perm as exc:
        raise SystemExit(f"NLST failed for {path!r}: {exc}") from exc


def download_file(ftp: FTP, remote_name: str, local_path: Path) -> Path:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    with local_path.open("wb") as fh:
        ftp.retrbinary(f"RETR {remote_name}", fh.write)
    return local_path


def resolve_cfg(args: argparse.Namespace) -> BomFtpConfig:
    cfg_path = Path(args.cfg) if args.cfg else None
    if cfg_path and cfg_path.exists():
        return BomFtpConfig.from_ftp_script(cfg_path, host=args.host)
    if DEFAULT_CFG.exists():
        return BomFtpConfig.from_ftp_script(DEFAULT_CFG, host=args.host)
    return BomFtpConfig.from_env()


def cmd_whoami(cfg: BomFtpConfig) -> None:
    print(f"host={cfg.host}:{cfg.port}")
    print(f"user={cfg.user}")
    print(f"tls={cfg.use_tls}")
    print(f"remote_dir={cfg.remote_dir or '(login home)'}")
    print(f"password=*** ({len(cfg.password)} chars)")


def cmd_list(cfg: BomFtpConfig, path: str | None) -> None:
    ftp = connect(cfg)
    try:
        print(f"pwd={ftp.pwd()}")
        target = path or "."
        print(f"listing={target}")
        print("-" * 60)
        for line in list_dir(ftp, target):
            print(line)
    finally:
        ftp.quit()


def cmd_tree(cfg: BomFtpConfig, start: str | None, max_entries: int = 200) -> None:
    ftp = connect(cfg)
    try:
        if start:
            ftp.cwd(start)
        root = ftp.pwd()
        print(f"pwd={root}")
        names = sorted(nlst(ftp, "."))
        print(f"entries={len(names)} (showing up to {max_entries})")
        for name in names[:max_entries]:
            base = name.rstrip("/").split("/")[-1]
            print(f"  {base}")
            try:
                ftp.cwd(root)
                ftp.cwd(base)
                children = sorted(nlst(ftp, "."))
                for child in children[:30]:
                    print(f"    {child.rstrip('/').split('/')[-1]}")
                if len(children) > 30:
                    print(f"    … +{len(children) - 30} more")
            except error_perm:
                continue
            finally:
                ftp.cwd(root)
    finally:
        ftp.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description="BOM FTP explorer (cfg or .env; never prints password)")
    parser.add_argument(
        "--cfg",
        default=str(DEFAULT_CFG) if DEFAULT_CFG.exists() else None,
        help="Windows ftp -s script path (default: Desktop/bom-ftp/bom704pngcfg)",
    )
    parser.add_argument("--host", default="ftp.bom.gov.au")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("whoami", help="Show non-secret connection settings")
    p_list = sub.add_parser("list", help="LIST a remote directory")
    p_list.add_argument("path", nargs="?", default=None)
    p_tree = sub.add_parser("tree", help="Shallow explore a directory")
    p_tree.add_argument("path", nargs="?", default=None)
    p_tree.add_argument("--max", type=int, default=200)

    args = parser.parse_args()
    cfg = resolve_cfg(args)
    if args.cmd == "whoami":
        cmd_whoami(cfg)
    elif args.cmd == "list":
        if args.path:
            cfg.remote_dir = ""
        cmd_list(cfg, args.path)
    elif args.cmd == "tree":
        if args.path:
            cfg.remote_dir = ""
        cmd_tree(cfg, args.path, args.max)


if __name__ == "__main__":
    main()
