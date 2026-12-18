"""Local game server. Run python run.py and visit http://localhost:8765."""

import argparse
import json
import logging
import time
from http import HTTPStatus
from threading import Lock

from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response
from websockets.sync.server import serve

from backend.server.service import Conflict, handle
from web.assets import asset


class MemoryStore:
    def __init__(self):
        self.rooms = {}
        self.lock = Lock()

    def get(self, code):
        with self.lock:
            return json.loads(self.rooms.get(code, "null"))

    def save(self, room, previous):
        code = room["code"]
        with self.lock:
            if previous == 0:
                for key in list(self.rooms):
                    if json.loads(self.rooms[key])["expires"] < time.time():
                        del self.rooms[key]
            current = json.loads(self.rooms.get(code, "{}"))
            if current.get("version", 0) != previous:
                raise Conflict
            self.rooms[code] = json.dumps(room)


def static(connection, request):
    if request.path == "/ws":
        origin = request.headers.get("Origin")
        if not origin or origin in ("http://" + request.headers["Host"], "https://" + request.headers["Host"]):
            return None
        return connection.respond(HTTPStatus.FORBIDDEN, "Origin rejected")
    status, headers, body = asset(request.path)
    headers.update({"Content-Length": str(len(body)), "Connection": "close"})
    return Response(status, HTTPStatus(status).phrase, Headers(headers), body)


def listen(host, port):
    sockets = {}
    store = MemoryStore()

    def player(ws):
        connection = str(ws.id)
        sockets[connection] = ws
        try:
            for raw in ws:
                try:
                    outbox = handle(store, connection, raw)
                except Exception:
                    logging.exception("Move failed")
                    outbox = {connection: {"error": "Move failed. Try again."}}
                for target, payload in outbox.items():
                    dest = sockets.get(target)
                    if dest:
                        try:
                            dest.send(json.dumps(payload))
                        except ConnectionClosed:
                            pass
        except ConnectionClosed:
            pass
        finally:
            sockets.pop(connection, None)

    return serve(player, host, port, process_request=static, max_size=4096, server_header=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with listen(args.host, args.port) as server:
        print(f"Whodunit Night at http://{args.host}:{args.port}", flush=True)
        server.serve_forever()
