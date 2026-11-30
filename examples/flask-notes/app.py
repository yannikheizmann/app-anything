import os

from flask import Flask, jsonify, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")
NOTES = [{"id": 1, "text": "buy milk"}, {"id": 2, "text": "ship the package"}]


@app.get("/api/notes")
def list_notes():
    return jsonify(NOTES)


@app.get("/healthz")
def health():
    return "ok"


@app.get("/<path:path>")
def frontend(path):
    return send_from_directory("static", path)


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
