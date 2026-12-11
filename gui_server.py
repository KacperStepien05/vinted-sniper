# Settings page for the Vinted bot
# Run: python gui_server.py
# It opens a page in the browser where I can pick brands, sizes, prices etc.
# "Save" writes them into .env, then the bot has to be restarted.

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# paths are relative to this file, so it works from any folder
FOLDER = Path(__file__).parent
ENV_PATH = FOLDER / ".env"
HTML_PATH = FOLDER / "gui.html"
PORT = 8765

# only these keys can be changed from the page
# everything else in .env (like the Discord token) stays the same
EDITABLE_KEYS = [
    "SEARCH_TEXT",
    "BRANDS",
    "CATALOG_IDS",
    "STATUS_IDS",
    "SIZES",
    "PRICE_FROM",
    "PRICE_TO",
    "CHECK_INTERVAL",
]

STATIC_FILES = {
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/script.js": ("script.js", "application/javascript; charset=utf-8"),
}

def read_env():
    # reads .env into a dict, for example {"PRICE_TO": "300"}
    values = {}

    if not ENV_PATH.exists():
        return values

    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        # skip empty lines, comments and broken lines
        if line == "" or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()

    return values


def write_env(values):
    lines = []
    for key, value in values.items():
        lines.append(f"{key}={value}")

    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/config":
            current = read_env()
            settings = {}
            for key in EDITABLE_KEYS:
                settings[key] = current.get(key, "")

            self.send_json(200, settings)
            return

        if self.path in STATIC_FILES:
            filename, content_type = STATIC_FILES[self.path]
            self.send_file(FOLDER / filename, content_type)
            return

        self.send_file(HTML_PATH, "text/html; charset=utf-8")

    def send_file(self, path, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(path.read_bytes())

    def do_POST(self):
        # POST /save -> save the settings from the page into .env
        if self.path != "/save":
            self.send_json(404, {"ok": False, "message": "Not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        new_settings = json.loads(self.rfile.read(length))

        # start from the current .env so the token is not lost
        values = read_env()
        for key in EDITABLE_KEYS:
            if key in new_settings:
                values[key] = str(new_settings[key]).strip()

        write_env(values)
        self.send_json(200, {"ok": True, "message": "Saved! Restart the bot to use the new settings."})

    def send_json(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def log_message(self, format, *args):
        # don't print every request in the terminal
        pass


if __name__ == "__main__":
    server = HTTPServer(("localhost", PORT), Handler)
    url = f"http://localhost:{PORT}"

    print(f"Settings page: {url}  (Ctrl+C to stop)")
    webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
