"""Server-authoritative state machine. All seats, even the host, receive a filtered view."""

import hashlib
import secrets
import time

from . import trial, explore, playtest
from .venues import VENUES

from .director import BEATS
from .evidence import SCENES, clock, combine, explanation
from .mystery import (MAX_PLAYERS, MIN_PLAYERS, MISSIONS, character, describe,
                      link_record, reseal, solve, verify)

DEMO = [("Priya", "Delhi"), ("Ash", "Mumbai"), ("Leo", "London"), ("Anya", "Pune"),
        ("Sam", "Delhi"), ("Kavya", "London"), ("Noah", "Pune"), ("Dev", "Mumbai"), ("Mia", "London")]
TAKEOVER_SECONDS = 75
AWARDS = ("Master of Deception", "Most Convincing Alibi", "Sharpest Observer")


class GameError(Exception):
    pass


def require(test, message):
    if not test:
        raise GameError(message)


def clean(value, limit):
    require(isinstance(value, str), "Please enter text.")
    value = " ".join(value.split())
    require(len(value) <= limit, f"Use up to {limit} characters.")
    return value


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create(code, demo):
    return {"code": code, "phase": "lobby", "demo": demo, "host": 0, "players": [],
            "mode": "detective", "venue":"hotel", "polls": [], "screenKey": secrets.token_urlsafe(24),
            "version": 0, "expires": int(time.time()) + 6 * 3600}


def join(room, msg, connection):
    players = room["players"]
    require(room["phase"] == "lobby" and len(players) < MAX_PLAYERS, "This table is full or in play.")
    require(not (room["demo"] and players), "This is a solo demo.")
    name = clean(msg.get("name", ""), 20)
    city = clean(msg.get("city", ""), 24)
    require(name and not any(p["name"].casefold() == name.casefold() for p in players),
            "Pick a name nobody else is using.")
    token = secrets.token_urlsafe(32)
    players.append({"name": name, "city": city, "digest": fingerprint(token), "connection": connection,
                    "seen": int(time.time()), "bot": False, "away": False})
    if room["demo"]:
        players.extend({"name": n, "city": c, "bot": True, "away": False} for n, c in DEMO)
    return len(players) - 1 if not room["demo"] else 0, token


def authenticate(room, msg, connection):
    digest = fingerprint(clean(msg.get("token", ""), 60))
    for i, p in enumerate(room["players"]):
        if p.get("digest") == digest and not p["away"]:
            require(msg["action"] == "resume" or p["connection"] == connection,
                    "Your seat was opened elsewhere.")
            p.update(connection=connection, seen=int(time.time()))
            return i
    raise GameError("This seat has been closed.")


def active(room):
    return [i for i, p in enumerate(room["players"]) if not p["away"]]


def humans(room):
    return [i for i in active(room) if not room["players"][i]["bot"]]


def reset_screen(room):
    room.pop("screenConnection", None)
    room["screenKey"] = secrets.token_urlsafe(24)


def watch(room, msg, connection):
    require(msg.get("token") == room["screenKey"], "This display link has expired.")
    require(not any(p.get("connection") == connection for p in room["players"]),
            "Open the display in its own tab.")
    if msg["action"] == "screenPing":
        require(room.get("screenConnection") == connection, "Display opened elsewhere.")
    room["screenConnection"] = connection


def venue_choice(room, key):
    require(room["phase"]=="lobby" and isinstance(key,str) and key in VENUES, "Choose a case before play.")
    room["venue"]=key


def start(room, make_case):
    size = len(room["players"])
    require(room["phase"] == "lobby" and size >= MIN_PLAYERS, "Gather at least four guests first.")
    case = make_case(size,room["venue"])
    verify(case)
    require(case["truth"]["venue"] == room["venue"], "Case changed. Try again.")
    require(len(case["truth"]["cast"]) == size, "The guest list changed. Try again.")
    if room["demo"] and room["mode"] == "deception":
        # Let the solo player rehearse bluffing without altering the verified case.
        seat = room["host"] = case["truth"]["culprit"]
        players = room["players"]
        players[0], players[seat] = players[seat], players[0]
    room.update(phase="play", case=case, round=0, started=int(time.time()))
    explore.setup(room)


def act_now(room):
    case = room["case"]
    key = case["plan"][room["round"]]["trace"]
    return key, case["acts"][key]


def clock_pair(room, act):
    """Both holders read their own document and enter their partner's setting."""
    if act["key"] != "photo" or room["demo"]:
        return None
    owners = {c["link"]: c["owner"] for c in act["cards"] if c["link"] is not None}
    if len(set(owners.values())) == 2 and all(i in humans(room) for i in owners.values()):
        return owners
    return None


def suspect_order(case):
    # Public suspect numbers are independent of lobby seat numbers.
    return sorted(range(len(case["truth"]["cast"])), key=lambda i: character(case, i)[0])


def finish_if_ready(room):
    if room["phase"] == "poll":
        trial.close_poll(room, active(room))
    if room["phase"] == "vote" and all("vote" in room["players"][i] for i in active(room)):
        now = time.time()
        target = room.get("deadline", 0)
        room.update(phase="curtain", revealAt=target if 5 < target - now <= 180 else now + 5)


def reveal_if_due(room):
    if room["phase"] == "curtain" and time.time() >= room["revealAt"]:
        room["phase"] = "end"
        return True
    return False


def check_interview(room, me, msg):
    index, standin = msg.get("index"), msg.get("standin")
    require(room["phase"] == "play" and type(index) is int and 0 <= index <= room["round"],
            "Choose a witness from an open act.")
    require(standin is None or (type(standin) is int and 0 <= standin < len(room["players"])
            and room["players"][standin]["away"]), "No understudy is available for that seat.")
    require(clean(msg.get("question"), 180), "Enter a question.")
    player = room["players"][me]
    require(player.get("interviews", 0) < 24, "You’ve used your 24 interviews for this case.")
    player["interviews"] = player.get("interviews", 0) + 1


def depart(room, seat):
    players = room["players"]
    require(type(seat) is int and seat in active(room), "Choose an active guest.")
    if seat == room["host"]:
        reset_screen(room)
    if room["phase"] == "lobby":
        if seat < room["host"]:
            room["host"] -= 1
        elif seat == room["host"]:
            room["host"] = 0
        players.pop(seat)
        return
    p = players[seat]
    explore.depart(room,seat)
    p["away"] = True
    p.pop("connection", None)
    p.pop("digest", None)
    if not humans(room):
        room["expires"] = 0
        return
    if seat == room["host"]:
        room["host"] = humans(room)[0]
    if room["phase"] == "play":
        reseal(room["case"], seat, humans(room))
    finish_if_ready(room)


def apply(room, me, msg, make_case):
    action = msg["action"]
    phase = room["phase"]
    players = room["players"]
    if action in ("resume", "ping"):
        return
    if action == "takeover":
        require(time.time() - players[room["host"]]["seen"] > TAKEOVER_SECONDS, "The host is still here.")
        room["host"] = me
        reset_screen(room)
        return
    if action == "leave":
        require(phase != "curtain", "Ballots sealed. Wait for the reveal.")
        depart(room, me)
        return
    if action in ("start", "next", "cover", "clock", "mode", "floor", "continue", "reveal", "resetScreen","venue"):
        require(room["host"] == me, "Only the host can do that.")
    if action in ("study","feedback","react","withdraw"):
        playtest.move(room,me,msg,require)
    elif action in ("inspect","unlock","offer","answerPact","ability"):
        explore.move(room,me,msg,require)
    elif action == "venue":
        venue_choice(room,msg.get("venue"))
    elif action == "resetScreen":
        reset_screen(room)
    elif action == "mode":
        require(phase == "lobby" and msg.get("mode") in ("detective", "deception"), "Choose a mode before play.")
        room["mode"] = msg["mode"]
    elif action == "clock":
        target = msg.get("at")
        require(phase == "lobby" and type(target) is int and
                (target == 0 or time.time() < target < room["expires"]),
                "Choose a future time within this room’s six-hour lifetime.")
        room["deadline"] = target
    elif action == "ask":
        check_interview(room, me, msg)
    elif action == "introduce":
        require(phase in ("play", "poll", "debate"), "Introductions are closed.")
        players[me]["introduced"] = suspect_order(room["case"]).index(me) + 1
    elif action == "mission":
        require(phase in ("play", "poll", "debate", "vote"), "Objectives are closed.")
        players[me]["mission"] = not players[me].get("mission", False)
    elif action == "wish":
        require(phase == "end", "The resolution board opens after the vote.")
        wish = clean(msg.get("text"), 110)
        require(wish, "Enter a resolution first.")
        players[me]["wish"] = wish
    elif action == "start":
        start(room, make_case)
    elif action == "cover":
        require(phase not in ("end", "curtain") and msg.get("seat") != me, "Choose another guest.")
        # Lobby indexes can move when a player leaves.
        seat = msg.get("seat")
        require(type(seat) is int and seat in active(room) and players[seat]["name"] == msg.get("name"),
                "The guest list changed. Try again.")
        depart(room, seat)
    elif action in ("share", "next", "deduce", "tip"):
        require(phase == "play" and msg.get("round") == room["round"], "The round has changed.")
        key, act = act_now(room)
        if action == "share":
            order = suspect_order(room["case"])
            card = next((c for c in act["cards"] if type(msg.get("suspect")) is int and c["owner"] == me
                         and order.index(c["suspect"]) == msg.get("suspect")), None)
            require(card and not card.get("shared"), "That clue is unavailable.")
            if card["link"] is not None and clock_pair(room, act):
                required = (f"{act['data']['slow']} min" if card["link"] == 0
                            else clock(act["data"]["minute"]))
                require(msg.get("setting") == required, "Check the other guest’s record and try again.")
            card["shared"] = True
            # Simulated guests respond after the human first speaks.
            for c in act["cards"]:
                if players[c["owner"]]["bot"]:
                    c["shared"] = True
        elif action == "tip":
            require(room["mode"] == "deception" and room["case"]["truth"]["culprit"] == me
                    and "tip" not in room, "No anonymous tip available.")
            suspect = msg.get("suspect")
            order = suspect_order(room["case"])
            require(type(suspect) is int and 0 <= suspect < len(order)
                    and any(c.get("shared") and c["suspect"] == order[suspect] for c in act["cards"]),
                    "Choose a published observation.")
            room["tip"] = {"index": room["round"], "suspect": suspect}
        elif action == "deduce":
            require(room["round"] < 2, "Save your final deduction for your ballot.")
            require(not act.get("closed"), "The table already solved that one.")
            require(all(c.get("shared") for c in act["cards"] if c["link"] is not None),
                    "Collect both records before drawing a conclusion.")
            require(msg.get("choice") == combine(key, act["data"]),
                    "That doesn’t fit both records. Compare them again or ask for a hint.")
            act["closed"] = True
        else:
            require(all(c.get("shared") for c in act["cards"]), "Wait for every clue to be shared.")
            if room["round"] < 2:
                require(act.get("closed"), "Link the two records before moving on.")
                trial.begin_poll(room)
            else:
                room["phase"] = "vote"
                for i in active(room):
                    if players[i]["bot"]:
                        players[i]["vote"] = secrets.randbelow(len(players))
    elif action == "predict":
        target = msg.get("seat")
        require(phase == "poll" and msg.get("round") == room["round"] and "lean" not in players[me],
                "This prediction is already sealed or unavailable.")
        require(type(target) is int and -1 <= target < len(players), "Choose a suspect or pass.")
        players[me]["lean"] = target
        finish_if_ready(room)
    elif action in ("floor", "challenge", "continue"):
        require(phase == "debate" and msg.get("round") == room["round"], "Discussion has moved on.")
        leads = room["polls"][-1]["leaders"]
        if action == "floor":
            index = msg.get("index")
            require(type(index) is int and 0 <= index < len(leads), "Choose a speaker.")
            room.update(floor=index, until=time.time() + 20)
        elif action == "challenge":
            target = msg.get("suspect")
            require(type(target) is int and 0 <= target < len(players)
                    and not any(c["by"] == me for c in room["challenges"]),
                    "You can challenge once per debate.")
            room["challenges"].append({"by": me, "suspect": target})
        else:
            room.update(phase="play", round=room["round"] + 1)
    elif action == "reveal":
        require(phase == "curtain", "Wait for all ballots.")
        room["phase"] = "end"
    elif action == "vote":
        target = msg.get("seat")
        require(phase == "vote" and type(target) is int and 0 <= target < len(players),
                "Choose a suspect on the ballot.")
        require("vote" not in players[me], "Your vote is sealed.")
        nominations = msg.get("awards", {})
        require(isinstance(nominations, dict) and all(k in AWARDS and type(v) is int and
                v in active(room) and v != me for k, v in nominations.items()), "Choose a fellow guest.")
        key, act = act_now(room)
        require(msg.get("choice") in SCENES[key]["choices"], "Make your private final deduction.")
        players[me]["final"] = msg["choice"]
        players[me]["awards"] = nominations
        players[me]["vote"] = suspect_order(room["case"])[target]
        finish_if_ready(room)
    else:
        raise GameError("Unknown move.")


def honours(room, guilty):
    players = room["players"]
    voters = active(room)
    results = [{"title": "Best Detective", "winners": [i for i in voters if players[i]["vote"] == guilty]}]
    for award in AWARDS:
        votes = [players[i].get("awards", {}).get(award) for i in voters]
        best = max(votes.count(i) for i in voters)
        if best:
            results.append({"title": award, "winners": [i for i in voters if votes.count(i) == best]})
    completed = [i for i in voters if players[i].get("mission")]
    if completed:
        results.append({"title": "Mission accomplished", "winners": completed})
    best=max((players[i]["finds"] for i in voters),default=0)
    if best:
        results.append({"title":"Master explorer","winners":[i for i in voters if players[i]["finds"]==best]})
    return results


def view(room, me=None):
    """No seat (me=None) is the read-only screen. Only build private data for a seat."""
    players = room["players"]
    seat = me is not None
    state = {k: room[k] for k in ("code", "version", "phase", "demo", "mode","venue")}
    venue=VENUES[room["venue"]]
    state["place"]={k:venue[k] for k in ("name","rooms","intro","story")}
    state["deadline"] = room.get("deadline", 0)
    state["started"] = room.get("started")
    if seat:
        state.update(me=me, host=room["host"])
        if me == room["host"]:
            state.update(screenKey=room["screenKey"], screenOpen="screenConnection" in room)
        state["canTakeOver"] = time.time() - players[room["host"]]["seen"] > TAKEOVER_SECONDS
        roster = state["players"] = [
            {key: p[key] for key in ("name", "city", "away", "bot")} for p in players
        ]
        for i, p in enumerate(roster):
            age = time.time() - players[i].get("seen", time.time())
            p["presence"] = "absent" if age > TAKEOVER_SECONDS else "reconnecting" if age > 40 else "here"
            if "introduced" in players[i]:
                p["introduced"] = players[i]["introduced"]
    else:
        state.update(audience=True, attending=len(active(room)), size=len(players),
                     sealed=sum("vote" in players[i] for i in active(room)))
    playtest.project(state,room,me)
    if room["phase"] == "lobby":
        return state
    case = room["case"]
    explore.project(state,room,me)
    state.update(trial.public_state(room, active(room)))
    if seat and room["phase"] == "poll" and "lean" in players[me]:
        state["prediction"] = players[me]["lean"]
    if seat and room["phase"] == "debate":
        state["challenged"] = any(c["by"] == me for c in room["challenges"])
    if seat and room["mode"] == "deception":
        state["bluff"] = case["truth"]["culprit"] == me
    if "tip" in room:
        state["tip"] = room["tip"]
    state["director"] = case["director"]
    state["round"] = room["round"]
    order = suspect_order(case)
    if seat:
        state["role"], state["job"], state["secret"] = character(case, me)
        state["mission"] = MISSIONS[case["truth"]["cast"][me]]
        if room["venue"]!="hotel" and case["truth"]["cast"][me] in (3,4,6,9):
            state["mission"]="Get two guests to explain the same piece of evidence in different ways."
        state["completed"] = players[me].get("mission", False)
        state["interviews"] = players[me].get("interviews", 0)
        state["private"] = []
        for i, p in enumerate(roster):
            p["voted"] = "vote" in players[i]
            p["pending"] = 0
    state["suspects"] = [{"role": character(case, i)[0], "job": character(case, i)[1]} for i in order]

    history = state["acts"] = []
    for index, step in enumerate(case["plan"][:room["round"] + 1]):
        key = step["trace"]
        act, info = case["acts"][key], SCENES[key]
        links = [None, None]
        published = {}
        pair = clock_pair(room, act)
        unlocked = not pair or all(c.get("shared") for c in act["cards"] if c["link"] is not None)
        for card in act["cards"]:
            public_id = order.index(card["suspect"])
            if card.get("shared"):
                published[str(public_id)] = card["allowed"]
                if card["link"] is not None and unlocked:
                    links[card["link"]] = link_record(key, act, card)
            elif seat and index == room["round"]:
                roster[card["owner"]]["pending"] += 1
                if card["owner"] == me:
                    state["private"].append({"suspect": public_id,
                        "values": card["allowed"],
                        "text": describe(case, key, card), "archive": bool(card.get("archive")),
                        "artifact": info["artifact"], "link": link_record(key, act, card)})
                    if pair and card["link"] is not None:
                        side = card["link"]
                        state["private"][-1]["sync"] = {
                            "name": roster[pair[1-side]]["name"],
                            "field": "camera delay" if side == 0 else "time of death",
                            "choices": ["2 min", "3 min"] if side == 0 else ["23:59", "00:00"]}
        # Changing a published spotlight when someone leaves could identify
        # that seat's secret character. The cast can field the prompt instead.
        guest = step["guest"]
        public = {k: info[k] for k in ("title", "question", "choices", "trace", "unit")}
        public.update(key=key, links=links, facts=published, guest=order.index(guest),
                      prompt=BEATS[step["beat"]])
        if "partner" in step:
            public["partner"] = order.index(step["partner"])
        if pair and not unlocked:
            public["clockReady"] = sum(bool(c.get("shared")) for c in act["cards"] if c["link"] is not None)
        if act.get("closed") or room["phase"] == "end":
            public["target"] = combine(key, act["data"])
            public["explanation"] = explanation(key, act["data"])
        if room["phase"] == "end":
            survivors = solve(len(players), [act])
            public["excluded"] = [i for i, seat in enumerate(order) if seat not in survivors]
        history.append(public)
    if seat and room["phase"] == "vote":
        state["awards"] = AWARDS
        if roster[me]["voted"]:
            state["myVote"] = order.index(players[me]["vote"])
            state["myFinal"] = players[me]["final"]
    if room["phase"] == "end":
        guilty = case["truth"]["culprit"]
        if seat:
            state["honours"] = honours(room, guilty)
            state["wishes"] = [{"seat": i, "text": p["wish"]} for i, p in enumerate(players) if p.get("wish")]
        votes = [players[i]["vote"] for i in active(room)]
        tally = [votes.count(i) for i in order]
        state["verdict"] = {"culprit": order.index(guilty),
                            "correct": votes.count(guilty), "total": len(votes),
                            "caught": votes.count(guilty) == max(tally) and tally.count(max(tally)) == 1,
                            "tally": tally}
        if seat:
            state["verdict"].update(motive=character(case, guilty)[2], yourVote=order.index(players[me]["vote"]),
                                    yourFinal=players[me]["final"])
    return state
