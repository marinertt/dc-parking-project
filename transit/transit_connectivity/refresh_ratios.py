"""Refresh map, default ratio CSVs and provenance from the cached access model."""

import gzip
import json
from pathlib import Path
from build_heatmap import write_outputs

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    payload = json.loads(
        gzip.decompress((root / "output/heatmap_data.json.gz").read_bytes())
    )
    html = write_outputs(payload, root / "output")
    print("Updated map and all default ratio exports. HTML bytes:", len(html))
