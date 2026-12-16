"""Apply refreshed land-use classifications without recomputing transit access."""

import argparse
import gzip
import json
from pathlib import Path
from build_heatmap import attach_landuse, write_outputs

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    payload = json.loads(
        gzip.decompress((args.root / "output/heatmap_data.json.gz").read_bytes())
    )
    attach_landuse(payload, args.root / "inputs")
    page = write_outputs(payload, args.root / "output")
    print(
        "Updated map and five score CSVs with land-use classifications; HTML bytes:",
        len(page),
    )
