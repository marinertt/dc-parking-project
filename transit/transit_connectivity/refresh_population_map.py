"""Add housing/population caches to an existing map without rebuilding transit."""

import argparse
import gzip
import json
from pathlib import Path
from build_heatmap import attach_population, write_outputs

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    root = parser.parse_args().root
    payload = json.loads(
        gzip.decompress((root / "output/heatmap_data.json.gz").read_bytes())
    )
    attach_population(payload, root / "inputs")
    page = write_outputs(payload, root / "output")
    print("Updated map and CSVs with residential population; HTML bytes:", len(page))
