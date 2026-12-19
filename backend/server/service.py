"""Transport-independent message handling and optimistic room updates."""

import json
import secrets
import time

from . import game, trial
from .director import local_case
from .game import GameError, require
from .witness import interview

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class Conflict(Exception):
    pass


def handle(store, connection, raw, make_case=local_case):
    """Return a per-connection outbox after one atomic commit."""
    try:
        return _handle(store, connection, raw, make_case)
    except (ValueError, UnicodeError):
        message = "Could not read that move."
    except GameError as error:
        message = str(error)
    return {connection: {"error": message}}


def _handle(store, connection, raw, make_case):
    require(isinstance(raw, str) and len(raw) < 2048, "Move too large.")
    msg = json.loads(raw)
    require(isinstance(msg, dict) and isinstance(msg.get("action"), str), "Missing move.")
    action = msg["action"]
    watching = action in ("watch", "screenPing")
    creating = action in ("create", "demo")
    token = None
    generated = {}

    def cached_case(size,venue):
        # A concurrent heartbeat shouldn't trigger another model call.
        if (size,venue) not in generated:
            generated[size,venue] = make_case(size,venue)
        return generated[size,venue]

    for _ in range(12):
        if creating:
            code = "".join(secrets.choice(ALPHABET) for _ in range(6))
            room = game.create(code, action == "demo")
        else:
            code = game.clean(msg.get("code", ""), 6).upper()
            require(len(code) == 6 and all(c in ALPHABET for c in code), "Enter the six-character code.")
            room = store.get(code)
            require(room and room["expires"] > time.time(), "Room not found or expired.")
        previous_phase = room["phase"]
        former = [p["connection"] for p in room["players"] if p.get("connection")]
        if room.get("screenConnection"):
            former.append(room["screenConnection"])
        if watching:
            game.watch(room, msg, connection)
            if not game.reveal_if_due(room) and action == "screenPing":
                return {connection: {"ack": action, "state": game.view(room), "now": int(time.time()*1000)}}
        elif creating or action == "join":
            require(connection != room.get("screenConnection"), "Open a separate player tab.")
            if action == "demo":
                msg.update(name="You", city="Delhi")
            me, token = game.join(room, msg, connection)
            if action == "demo":
                if msg.get("mode") == "deception":
                    room["mode"] = "deception"
                game.venue_choice(room, msg.get("venue","hotel"))
                game.start(room, cached_case)
                me = room["host"]
        else:
            require(connection != room.get("screenConnection"), "The display is read-only.")
            me = game.authenticate(room, msg, connection)
            game.apply(room, me, msg, cached_case)
            game.reveal_if_due(room)
        if not room["players"]:
            room["expires"] = 0
        previous = room["version"]
        room["version"] += 1
        try:
            store.save(room, previous)
            break
        except Conflict:
            time.sleep(secrets.randbelow(35) / 1000)
    else:
        raise GameError("The table is busy. Try again.")

    if previous_phase == "poll" and room["phase"] == "debate":
        # Only the winning conditional write can request an intervention.
        # A stale response must not overwrite a challenge or a new phase.
        cue = trial.react(room)
        if cue:
            current = store.get(code)
            if current and current["phase"] == "debate" and current["round"] == room["round"]:
                current["polls"][-1].update(cue=cue, source="Bedrock · Strands")
                current["version"] += 1
                try:
                    store.save(current, current["version"] - 1)
                    room = current
                except Conflict:
                    pass
    if action=="react":
        return {connection:{"state":game.view(room,me),"now":int(time.time()*1000),"ack":action}}
    if action == "ask":
        # Reserve one interview before inference. A retry of a conditional
        # write must never duplicate the external model call.
        reply = interview(game.view(room, me), msg["index"], msg.get("standin"),
                          game.clean(msg["question"], 180),previous=msg.get("previous"))
        return {connection: {"ack": action, "code": code, "reply": reply,
                             "remaining": 24 - room["players"][me]["interviews"]}}

    outbox = {}
    quiet = action in ("ping", "screenPing") and previous_phase == room["phase"]
    for i in game.humans(room):
        cid = room["players"][i]["connection"]
        if quiet and cid != connection:
            continue
        outbox[cid] = {"state": game.view(room, i), "now": int(time.time() * 1000)}
    display = room.get("screenConnection")
    if display and not quiet:
        outbox[display] = {"state": game.view(room), "now": int(time.time() * 1000)}
    if not quiet:
        for old in set(former) - set(outbox):
            outbox[old] = {"closed": True, "code": code}
    if token:
        outbox[connection]["token"] = token
    if connection in outbox:
        outbox[connection]["ack"] = action
    return outbox
