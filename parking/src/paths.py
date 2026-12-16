"""Resolve a versioned parking snapshot; optionally retrieve its public source archive."""

from pathlib import Path
import hashlib, os, zipfile, io
from urllib.request import urlopen

SNAPSHOT_ID = "20261210-source-audit"


def snapshot_path(root, download=False):
    path = Path(
        os.environ.get("DC_PARKING_SNAPSHOT", Path(root) / "parking/data" / SNAPSHOT_ID)
    )
    if (path / "manifest.json").is_file():
        return path
    if not download:
        raise FileNotFoundError(
            "Parking snapshot missing. Run notebook 00 or src/collect.py."
        )
    url = (
        "https://www.sparktacus.io/dc-transit/parking/snapshots/"
        + SNAPSHOT_ID
        + "/source-data.zip"
    )
    with urlopen(url, timeout=120) as stream:
        content = stream.read()
    if hashlib.sha256(content).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Public archive hash mismatch")
    path.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for entry in archive.infolist():
            if Path(entry.filename).is_absolute() or ".." in Path(entry.filename).parts:
                raise ValueError("Unsafe archive path")
        archive.extractall(path)
    return path


ARCHIVE_SHA256 = "e153f858ca2cdf2e1757d89683c69a4e0063fdf11035fb6499578062ddb3ca6a"
