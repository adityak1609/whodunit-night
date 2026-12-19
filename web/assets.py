"""Serve only the public game files, locally or behind an HTTP API."""

import base64
import json
import os
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
         ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml", ".txt": "text/plain"}
FILES = {"/" + f.name: f for f in Path(__file__).parent.iterdir() if f.suffix in TYPES}
LINES = {
    "arrival": "Welcome to the Frostfall Hotel. As the old year slips away, someone here is planning a murder.",
    "intro": "As the party counts down to midnight, the lights go out. When they return, hotelier Adrian Vale lies dead in the ballroom. One of you killed him.",
    "photo": "The missing minutes. The cameras kept rolling in the storm. Which guests were outside the ballroom when Vale died?",
    "mask": "The looking glass. Beneath the shattered chandelier, a mirror caught the killer's mask. Can you trust your eyes?",
    "key": "The locked passage. Footprints in the snow lead away from the ballroom. Whose key could lock that passage?",
    "express": "Welcome aboard the Aurora Express. Out of the tunnel, one seat in the dining car is suddenly empty. Adrian Vale is dead.",
    "lodge": "A blizzard cuts Lantern Lodge off from the valley. Beside the fading fire, Adrian Vale lies dead.",
    "signal": "The last signal. Follow the pulses to discover which badge unlocked the cab.",
    "chime": "Three notes in the dark. Listen for the pattern that opened the dining car.",
    "cargo": "The empty trunk. Weigh the evidence and find the parcel the killer carried.",
    "tread": "Tracks in the drift. Match the heel and toe of a single boot.",
    "wax": "The last candle. Two pigments betrayed the killer in a single drop of wax.",
    "lift": "The silent gondola. Only one kind of pass could open both gates.",
    "vote": "The clock has struck twelve. The killer is still amongst you. Seal your accusation.",
    "poll": "Who do you suspect? Make a private prediction. Keep your reasons for the debate.",
    "curtain": "The ballots are sealed. One of you knows more than you let on.",
    "tie": "The room is split. Give each side one fact the other side cannot explain.",
    "turn": "Suspicion has shifted. Who changed their mind, and which record did it?",
    "heavy": "A crowd can be wrong. Who will make the strongest case for the defence?",
    "quiet": "No accusations yet. Pick one record and explain who it clears.",
    "alibi": "Give your alibi in twenty seconds. Then ask another guest to back it up.",
    "challenge": "Find a weakness in the leading theory. Challenge it with a published clue.",
    "archive": "Someone has left. Who can defend the missing guest using the public file?",
    "hurry": "The countdown is nearly over. Give us your strongest piece of evidence.",
}
for person in ("Vera Bell", "Felix Hart", "Iris Dale", "Hugo Frost", "Nina Park", "Otis Gray",
               "Ada Stone", "Leo Finch", "Mira Shah", "Kit Reed", "Bea Lane"):
    LINES[person.replace(" ", "-")] = f"The evidence points to just one guest. {person}. You killed Adrian Vale."


@lru_cache(maxsize=24)
def synthesize(clip):
    import boto3
    response = boto3.client("polly").synthesize_speech(
        VoiceId="Joanna", Engine="neural", OutputFormat="mp3", Text=LINES[clip])
    with closing(response["AudioStream"]) as audio:
        return audio.read()


def asset(path):
    path = urlsplit(path).path
    headers = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
               "Cache-Control": "no-cache", "Content-Security-Policy":
               "default-src 'self'; connect-src 'self' wss: ws:; object-src 'none'; "
               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
    polly = os.getenv("USE_POLLY") == "1"
    if path == "/config.js":
        body = ("window.SOCKET_URL = " + json.dumps(os.getenv("SOCKET_URL", "")) + ";"
                + "window.CLOUD_WITNESS = " + json.dumps(os.getenv("USE_BEDROCK") == "1") + ";"
                + "window.POLLY = " + json.dumps(polly) + ";window.LINES = " + json.dumps(LINES) + ";")
        headers["Content-Type"] = TYPES[".js"]
        return 200, headers, body.encode()
    if polly and path.startswith("/voice-") and path.endswith(".mp3") and path[7:-4] in LINES:
        try:
            audio = synthesize(path[7:-4])
        except Exception:
            return 503, headers, b"Voice unavailable"
        headers.update({"Content-Type": "audio/mpeg", "Cache-Control": "public, max-age=86400"})
        return 200, headers, audio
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
