"""Anonymous, simultaneous predictions and the two rounds of cross-examination.

Poll choices and challenges use public suspect numbers. Only the final ballot
is translated back to a seat by game.py. No private card enters the director.
"""

import json
import logging
import os
import secrets
import time

from .director import bedrock

CUES = {
    "tie": "The room is split. Give each side one fact the other side cannot explain.",
    "turn": "Suspicion has shifted. Who changed their mind, and which record did it?",
    "heavy": "A crowd can be wrong. Who will make the strongest case for the defence?",
    "quiet": "No accusations yet. Pick one record and explain who it clears.",
    "alibi": "Give your alibi in twenty seconds. Then ask another guest to back it up.",
    "challenge": "Find a weakness in the leading theory. Challenge it with a published clue.",
    "archive": "Someone has left. Who can defend the missing guest using the public file?",
    "hurry": "The countdown is nearly over. Give us your strongest piece of evidence.",
}
DIRECTION = """You host a New Year's investigation. Read the anonymous poll, public case
progress and available cues. Pick the most dramatic appropriate cue to get people
talking. Return just JSON {"cue":"id"}. Never add text or propose facts."""


def begin_poll(room):
    room["phase"] = "poll"
    size = len(room["players"])
    for player in room["players"]:
        if player["bot"] and not player["away"]:
            player["lean"] = secrets.randbelow(size)


def close_poll(room, active):
    voters = [room["players"][i] for i in active]
    if not all("lean" in p for p in voters):
        return
    votes = [p["lean"] for p in voters]
    tally = [votes.count(i) for i in range(len(room["players"]))]
    ranked = sorted((i for i, v in enumerate(tally) if v), key=lambda i: -tally[i])
    previous = room["polls"][-1]["leaders"] if room["polls"] else []
    if not ranked:
        cues = ["quiet"]
    else:
        cues = ["alibi", "challenge"]
        if previous and ranked[0] not in previous[:1]:
            cues.insert(0, "turn")
        if len(ranked) > 1 and tally[ranked[0]] == tally[ranked[1]]:
            cues.insert(0, "tie")
        elif tally[ranked[0]] * 2 > sum(tally):
            cues.insert(0, "heavy")
        if any(p["away"] for p in room["players"]):
            cues.append("archive")
        if 0 < room.get("deadline", 0) - time.time() < 180:
            cues.insert(0, "hurry")
    room["polls"].append({"tally": tally, "leaders": ranked[:2], "count": sum(tally),
                          "cue": cues[0], "options": cues, "source": "House script"})
    room.update(phase="debate", floor=0, until=0, challenges=[])
    # Retain no ballot-to-voter mapping once the snapshot has closed.
    for player in room["players"]:
        player.pop("lean", None)


def react(room, agent=None):
    """Run once per closed poll. The caller commits the poll before inference."""
    if not agent and os.getenv("USE_BEDROCK") != "1":
        return None
    snapshot = room["polls"][-1]
    public = {"act": room["round"] + 1, "polls": [s["tally"] for s in room["polls"]],
              "traces": [s["trace"] for s in room["case"]["plan"][:room["round"] + 1]],
              "away": sum(p["away"] for p in room["players"]),
              "cues": {k: CUES[k] for k in snapshot["options"]}}
    try:
        ident = json.loads(str((agent or bedrock)(json.dumps(public), DIRECTION)))["cue"]
        if isinstance(ident, str) and ident in public["cues"]:
            return ident
    except Exception as error:
        logging.warning("Trial director fallback (%s)", type(error).__name__)
    return None


def public_state(room, active):
    data = {"polls": [{k: poll[k] for k in ("tally", "count", "leaders")} for poll in room["polls"]]}
    phase = room["phase"]
    if phase == "poll":
        data["responses"] = sum("lean" in room["players"][i] for i in active)
    if phase == "debate":
        poll = room["polls"][-1]
        data.update(floor=room["floor"], until=room["until"], cue=poll["cue"],
                    instruction=CUES[poll["cue"]], caller=poll["source"],
                    challenges=[c["suspect"] for c in room["challenges"]])
    if phase == "curtain":
        data["revealAt"] = room["revealAt"]
    return data
