"""Winter cases. The two halves of each puzzle carry independent information."""

VENUES = {
    "hotel": {
        "name": "Frostfall Hotel", "axes": ["photo", "mask", "key"],
        "rooms": ["Lobby", "Ballroom", "Library"],
        "intro": "The lights fail during the countdown. Hotelier Adrian Vale lies dead on the ballroom floor.",
        "story": "A masquerade, two slow cameras and a locked ballroom.",
        "archive": ["A telegram summoned Vale to the masquerade under a false name.",
                    "The orchestra was paid to play through the blackout.",
                    "Vale’s unsigned will leaves the hotel to its staff."],
    },
    "express": {
        "name": "Aurora Express", "axes": ["signal", "chime", "cargo"],
        "rooms": ["Signal cab", "Dining car", "Baggage car"],
        "intro": "The train emerges from a tunnel at midnight. In the dining car, hotelier Adrian Vale is dead. The doors never opened.",
        "story": "A sealed night train, a musical lock and a missing trunk.",
        "archive": ["The driver was ordered to skip the last stop before midnight.",
                    "Vale booked two places at dinner. The other chair stayed empty.",
                    "The missing trunk held a deed to the entire railway."],
    },
    "lodge": {
        "name": "Lantern Lodge", "axes": ["tread", "wax", "lift"],
        "rooms": ["Ski workshop", "Great hall", "Lift station"],
        "intro": "A blizzard cuts the lodge off from the valley. Beside the dying fire, hotelier Adrian Vale is dead. Only one set of tracks leads away.",
        "story": "An isolated chalet, a trail of wax and one last gondola.",
        "archive": ["A mountain rescue whistle was cut from Vale’s jacket.",
                    "A half-burned letter promises to sell the lodge at dawn.",
                    "The last gondola carried an unsigned contract down the mountain."],
    },
}
LAMPS = ["Amber", "Blue", "Green"]
TUNES = ["HHL", "HLH", "LLH", "LHL"]
TINTS = ["Red", "Blue", "Yellow"]
PIGMENTS = {("Blue","Red"):"Violet", ("Red","Yellow"):"Orange", ("Blue","Yellow"):"Green"}
PASSES = ["Pine", "Birch", "Ash"]
EXTRA = {
    "signal": {
        "title":"The last signal", "unit":"Badge", "artifact":"Signal permit", "choices":LAMPS,
        "trace":"The cab override was used to trap Vale. It opens only for a badge matching the last light. The signal cycles Amber → Blue → Green → Amber.",
        "question":"Which badge opened the cab?",
        "hint":"Begin at the logged light. Count one move per pulse, wrapping from Green to Amber.",
    },
    "chime": {
        "title":"Three notes in the dark", "unit":"Chime", "artifact":"Music pass", "choices":TUNES,
        "trace":"The killer tapped their personal music pass at the dining car door. Each pass sounds three notes. H means high, L means low. Only the first pitch and the number of changes survived.",
        "question":"Which chime did the killer play?",
        "hint":"Compare adjacent notes. HHL changes once. HLH changes twice. Check the starting pitch too.",
    },
    "cargo": {
        "title":"The empty trunk", "unit":"Parcel", "artifact":"Weighbridge receipt",
        "choices":["6 kg","7 kg","8 kg","9 kg"],
        "trace":"A pressure pad weighed the killer’s registered parcel inside Vale’s stolen trunk. Nothing else was inside. Each guest checked one parcel.",
        "question":"How heavy was the killer’s parcel?",
        "hint":"Subtract the empty trunk from the loaded weight. Compare the difference with each receipt.",
    },
    "tread": {
        "title":"Tracks in the drift", "unit":"Sole", "artifact":"Boot fitting",
        "choices":["Ring 2","Ring 3","Bar 2","Bar 3"],
        "trace":"The killer left one trail from the hearth to the snow. A rental boot code combines its toe shape with its number of heel studs. No one changed boots.",
        "question":"Which boot made the tracks?",
        "hint":"One print gives you the toe shape and the other the stud count. Put the shape before the number.",
    },
    "wax": {
        "title":"The last candle", "unit":"Wax", "artifact":"Candle order",
        "choices":["Violet","Orange","Green"],
        "trace":"The killer’s custom candle dripped on Vale’s sleeve. The workshop mixes red and blue for violet, red and yellow for orange, blue and yellow for green.",
        "question":"What colour was the killer’s candle?",
        "hint":"Find the pair of pigments in the workshop recipe. Their order doesn’t matter.",
    },
    "lift": {
        "title":"The silent gondola", "unit":"Pass", "artifact":"Lift pass", "choices":PASSES,
        "trace":"The killer used the same personal pass at both lift gates. Each gate accepts only two kinds of pass.",
        "question":"Which pass worked at both gates?",
        "hint":"Cross out any name missing from either gate. Only one type appears on both lists.",
    },
}


def build_extra(key, rng):
    pick = rng.choice
    if key == "signal":
        return [pick(LAMPS),pick([1,2])]
    if key == "chime":
        return [pick(["H","L"]),pick([1,2])]
    if key == "cargo":
        return [pick([12,13,14]),pick([5,6])]
    if key == "tread":
        return [pick(["Ring","Bar"]),pick([2,3])]
    if key == "wax":
        return rng.sample(TINTS,2)
    if key == "lift":
        return rng.sample(PASSES,2)
    raise ValueError("Unknown record")


def valid_extra(key, data):
    if not isinstance(data, list) or len(data)!=2:
        return False
    a,b=data
    if key in ("wax","lift"):
        allowed = TINTS if key=="wax" else PASSES
        return a in allowed and b in allowed and a != b
    first,second = {"signal":(LAMPS,[1,2]),"chime":(["H","L"],[1,2]),
                    "cargo":([12,13,14],[5,6]),"tread":(["Ring","Bar"],[2,3])}[key]
    return a in first and type(b) is int and b in second


def answer(key, data):
    a,b=data
    if key=="signal":
        return LAMPS[(LAMPS.index(a)+b)%3]
    if key=="chime":
        return next(t for t in TUNES if t[0]==a and sum(x!=y for x,y in zip(t,t[1:]))==b)
    if key=="cargo":
        return f"{a-b} kg"
    if key=="tread":
        return f"{a} {b}"
    if key=="wax":
        return PIGMENTS[tuple(sorted(data))]
    if key=="lift":
        return next(p for p in PASSES if p not in data)
    raise ValueError("Unknown deduction")


def extra_readings(key, data, archive=False):
    a,b=data
    if key=="signal":
        lines=[("Switch log",f"Starting light · {a}"),("Pulse strip",f"Pulses after start · {b}")]
    elif key=="chime":
        lines=[("First note",f"The first pitch was {a}."),("Waveform",f"Changes in pitch · {b}")]
    elif key=="cargo":
        lines=[("Pressure pad",f"Loaded trunk · {a} kg"),("Maker’s plate",f"Empty trunk · {b} kg")]
    elif key=="tread":
        lines=[("Toe cast",f"Toe shape · {a}"),("Heel cast",f"Stud count · {b}")]
    elif key=="wax":
        lines=[("Base sample",f"First pigment · {a}"),("Wick sample",f"Second pigment · {b}")]
    else:
        lines=[("Summit gate","Accepted · " + " or ".join(p for p in PASSES if p!=a)),
               ("Valley gate","Accepted · " + " or ".join(p for p in PASSES if p!=b))]
    if archive:
        return [("Archive copy · "+label, line) for label,line in lines]
    return lines


def extra_explanation(key,data):
    a,b=data
    result=answer(key,data)
    if key=="signal":
        return f"From {a}, advancing {b} step{'s' if b==2 else ''} brings the signal to {result}."
    if key=="chime":
        return f"Starting on {a} with {b} pitch change{'s' if b==2 else ''} gives {result}."
    if key=="cargo":
        return f"The loaded trunk weighed {a} kg. Taking away {b} kg leaves {result}."
    if key=="tread":
        return f"A {a.lower()} toe and {b} heel studs match the {result} sole."
    if key=="wax":
        return f"Mixing {a.lower()} and {b.lower()} produces {result.lower()} wax."
    return f"Only a {result} pass works at both lift gates."
