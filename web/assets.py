"""Serve only the public game files, locally or behind an HTTP API."""

import base64
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
         ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml", ".txt": "text/plain"}
FILES = {"/" + f.name: f for f in Path(__file__).parent.iterdir() if f.suffix in TYPES}


def asset(path):
    path = urlsplit(path).path
    headers = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
               "Cache-Control": "no-cache", "Content-Security-Policy":
               "default-src 'self'; connect-src 'self' wss: ws:; object-src 'none'; "
               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
    if path == "/config.js":
        body = "window.SOCKET_URL = " + json.dumps(os.getenv("SOCKET_URL", "")) + ";"
        headers["Content-Type"] = TYPES[".js"]
        return 200, headers, body.encode()
    file = FILES.get("/index.html" if path == "/" else path)
    if not file:
        return 404, headers, b"Not found"
    headers["Content-Type"] = TYPES[file.suffix]
    if file.suffix in (".woff2", ".png"):
        headers["Cache-Control"] = "public, max-age=86400"
    return 200, headers, file.read_bytes()


def handler(event, context):
    status, headers, body = asset(event["rawPath"])
    return {"statusCode": status, "headers": headers, "isBase64Encoded": True,
            "body": base64.b64encode(body).decode("ascii")}
