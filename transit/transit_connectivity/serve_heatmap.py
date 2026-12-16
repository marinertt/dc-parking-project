"""Open the heatmap through a loopback-only HTTP viewer.

Serving the output folder gives browser tile requests an honest HTTP Referer.
The project root and its .env credential file are never served.
"""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import webbrowser


class MapHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self.path = "/dc_transit_heatmap.html"
        super().do_GET()

    def end_headers(self):
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port", type=int, default=0, help="Local port; 0 selects an available port"
    )
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    output = Path(__file__).resolve().parent / "output"
    if not (output / "dc_transit_heatmap.html").is_file():
        parser.error(
            "Heatmap missing: build transit/transit_connectivity/output/dc_transit_heatmap.html first."
        )
    handler = partial(MapHandler, directory=str(output))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/dc_transit_heatmap.html"
        print(f"Open {url}", flush=True)
        print(
            "Keep this window open while viewing the map. Press Control-C to stop.",
            flush=True,
        )
        if not args.no_browser:
            threading.Timer(0.3, lambda: webbrowser.open(url)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nMap viewer stopped.")


if __name__ == "__main__":
    main()
