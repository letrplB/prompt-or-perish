"""serve.py — static server for the decks that never lets the browser cache.

python3 tools/serve.py [port] [directory]   (defaults: 8791, the deck folder)

Plain `python3 -m http.server` lets browsers reuse old JS/CSS after an edit;
here every response carries Cache-Control: no-store, so a normal reload shows
the current files.
"""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class NoCache(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
    root = sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).resolve().parent.parent)
    ThreadingHTTPServer(("127.0.0.1", port), partial(NoCache, directory=root)).serve_forever()
