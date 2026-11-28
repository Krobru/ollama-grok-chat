#!/usr/bin/env python3
"""Construit un .dmg « glisser vers Applications » (ISO 9660 + Joliet + Rock Ridge, enveloppé en UDIF)."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import pycdlib
except ImportError:
    sys.exit("pycdlib est requis pour construire le DMG (venv de packaging).")


def sanitize_iso(name: str, used: set[str], is_dir: bool) -> str:
    raw = name.upper()
    if is_dir:
        raw = re.sub(r"[^A-Z0-9_]", "_", raw)
    elif "." in raw:
        stem, ext = raw.rsplit(".", 1)
        stem = re.sub(r"[^A-Z0-9_]", "_", stem)
        ext = re.sub(r"[^A-Z0-9_]", "_", ext)[:3]
        raw = f"{stem}.{ext}" if ext else stem
    else:
        raw = re.sub(r"[^A-Z0-9_]", "_", raw)
    raw = raw.strip("._") or "X"
    raw = raw[:30]
    candidate = raw
    i = 2
    while candidate in used:
        suffix = f"_{i}"
        candidate = raw[: 30 - len(suffix)] + suffix
        i += 1
    used.add(candidate)
    return candidate


def add_tree(iso, host: Path, iso_dir: str, joliet_dir: str) -> None:
    used: set[str] = set()
    entries = sorted(host.iterdir(), key=lambda p: p.name.lower())
    for entry in entries:
        iso_name = sanitize_iso(entry.name, used, entry.is_dir())
        iso_path = f"{iso_dir}/{iso_name}" if iso_dir != "/" else f"/{iso_name}"
        joliet_path = f"{joliet_dir}/{entry.name}" if joliet_dir != "/" else f"/{entry.name}"
        if entry.is_dir():
            iso.add_directory(
                iso_path=iso_path,
                rr_name=entry.name,
                joliet_path=joliet_path,
            )
            add_tree(iso, entry, iso_path, joliet_path)
        elif entry.is_symlink():
            target = os.readlink(entry)
            iso.add_symlink(
                symlink_path=iso_path,
                rr_symlink_name=entry.name,
                rr_path=target,
                joliet_path=joliet_path,
            )
        elif entry.is_file():
            mode = 0o0100755 if os.access(entry, os.X_OK) else 0o0100644
            iso.add_file(
                str(entry),
                iso_path=iso_path + ";1",
                rr_name=entry.name,
                joliet_path=joliet_path,
                file_mode=mode,
            )


def make_iso(stage: Path, iso_path: Path, vol_name: str) -> None:
    iso = pycdlib.PyCdlib()
    # ISO 9660 : 32 octets ; Joliet : 16 caractères UCS-2. On reste court.
    ident = "BF ALLIANCE"
    iso.new(
        interchange_level=3,
        joliet=3,
        rock_ridge="1.09",
        vol_ident=ident,
        app_ident_str="BFALLIANCE",
        preparer_ident_str="BFALLIANCE",
    )
    add_tree(iso, stage, "/", "/")
    iso.write(str(iso_path))
    iso.close()


def find_wrapper() -> str | None:
    env = os.environ.get("ISO_TO_DMG")
    if env and Path(env).is_file():
        return env
    for c in (
        Path("/tmp/iso-to-dmg/target/release/iso-to-dmg"),
        Path(__file__).resolve().parent / "iso-to-dmg",
        shutil.which("iso-to-dmg"),
    ):
        if c and Path(c).is_file():
            return str(c)
    return None


def wrap_udif(iso_path: Path, dmg_path: Path) -> None:
    wrapper = find_wrapper()
    if not wrapper:
        sys.exit(
            "Outil iso-to-dmg introuvable. Compile-le (cargo build --release dans /tmp/iso-to-dmg)."
        )
    subprocess.check_call([wrapper, str(iso_path), str(dmg_path)])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--app", required=True, help="Chemin du bundle .app")
    p.add_argument("--out", required=True, help="Chemin du .dmg de sortie")
    p.add_argument("--volname", default="IA privée BF Alliance")
    args = p.parse_args()
    app = Path(args.app).resolve()
    if not app.is_dir():
        sys.exit(f"Bundle introuvable : {app}")

    with tempfile.TemporaryDirectory(prefix="bfa-dmg-") as tmp:
        stage = Path(tmp) / "stage"
        stage.mkdir()
        shutil.copytree(app, stage / app.name, symlinks=True)
        # Lien typique « glisser vers Applications »
        os.symlink("/Applications", stage / "Applications")
        (stage / "Lisez-moi.txt").write_text(
            "IA privée BF Alliance 1.0.0\n\n"
            "1. Glisse « IA privée BF Alliance » dans le dossier Applications.\n"
            "2. Au premier lancement : clic droit sur l’icône > Ouvrir\n"
            "   (l’app n’est pas signée par Apple ; macOS le demande une seule fois).\n"
            "3. Lance d’abord Ollama, puis l’application.\n\n"
            "Tout reste en local sur ta machine.\n",
            encoding="utf-8",
        )
        iso_path = Path(tmp) / "image.iso"
        make_iso(stage, iso_path, args.volname)
        out = Path(args.out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        wrap_udif(iso_path, out)
        print(f"ISO : {iso_path.stat().st_size} octets")
        print(f"DMG : {out} ({out.stat().st_size} octets)")


if __name__ == "__main__":
    main()
