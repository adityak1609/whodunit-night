"""Each scene has two independent records and one observation per suspect."""

AXES = ["photo", "mask", "key"]
MASKS = ["Fox", "Owl", "Stag"]
KEYS = ["Sun", "Moon", "Star"]
DOORS = ["Library", "Atrium", "Gallery"]
SCENES = {
    "photo": {
        "title": "The missing minutes",
        "trace": "Vale died in the ballroom. The garden and lobby cameras caught several guests outside it. Only a photo taken at the instant of the attack proves an alibi.",
        "question": "Which camera time clears a guest?",
        "choices": ["23:56", "23:57", "23:58"],
        "hint": "A slow camera shows an earlier time. Subtract its delay from the time of death.",
        "unit": "Photo",
        "artifact": "Contact sheet",
    },
    "mask": {
        "title": "The looking glass",
        "trace": "A mirror caught the killer’s mask exactly matching one of three patterns on the display. The rack never moved. The guests kept their masks all night.",
        "question": "Which mask did the killer wear?",
        "choices": MASKS,
        "hint": "The inventory is written facing the rack. Reverse left and right for a mirror image.",
        "unit": "Mask",
        "artifact": "Costume receipt",
    },
    "key": {
        "title": "The locked passage",
        "trace": "The killer locked the ballroom from outside with their own key. Each passage accepts just one stamp. Nobody swapped keys.",
        "question": "Which key could seal the exit?",
        "choices": KEYS,
        "hint": "Find the passage used by the killer in the lock register. Read the stamp beside that passage.",
        "unit": "Key",
        "artifact": "Porter’s ledger",
    },
}


def build_records(rng):
    return {
        "photo": {"minute": 0, "slow": rng.choice([2, 3, 4])},
        "mask": {"reflected": rng.choice(["left", "right"]), "rack": rng.sample(MASKS, 3)},
        "key": {"exit": rng.choice(DOORS), "stamps": rng.sample(KEYS, 3)},
    }


def validate_records(key, data):
    if key == "photo":
        return data["minute"] == 0 and data["slow"] in [2, 3, 4]
    if key == "mask":
        return data["reflected"] in ("left", "right") and sorted(data["rack"]) == sorted(MASKS)
    return data["exit"] in DOORS and sorted(data["stamps"]) == sorted(KEYS)


def combine(key, data):
    if key == "photo":
        minute = (data["minute"] - data["slow"]) % 1440
        return f"{minute // 60:02d}:{minute % 60:02d}"
    if key == "mask":
        return data["rack"][-1 if data["reflected"] == "left" else 0]
    return data["stamps"][DOORS.index(data["exit"])]


def options(key):
    if key == "photo":
        return [f"{place} {stamp}" for place in ("Lobby", "Garden")
                for stamp in SCENES[key]["choices"] + ["23:46", "23:48", "23:50"]]
    return SCENES[key]["choices"]


def matches(key, value, answer):
    if key == "photo":
        # Both locations are outside the ballroom. An earlier sighting
        # leaves enough time to reach it, a simultaneous one clears them.
        return value.rsplit(" ", 1)[1] != answer
    return value == answer


def readings(key, data, archive=False):
    """Alternative documents carry the same rule without the witness statement."""
    if key == "photo":
        delay = data["slow"]
        return [
            ("Dispatch log", "Ballroom incident recorded at 00:00 sharp.") if archive else
            ("Medical report", "The fatal blow struck at midnight, exactly 00:00."),
            ("Calibration strip", f"At 12:00 the two cameras both read 11:{60-delay}. The offset never changed.") if archive else
            ("Repair note", f"Both outdoor and lobby cameras ran {delay} minutes slow all night."),
        ]
    if key == "mask":
        side = data["reflected"]
        rack = " · ".join(data["rack"])
        return [
            ("Glass negative", f"The matching pattern is at the far {side} of the reflected row.") if archive else
            ("Mirror sketch", f"In the reflection the killer’s mask matches the {side}most pattern."),
            ("Packing slip", "Actual rack, right to left — " + " · ".join(reversed(data["rack"]))) if archive else
            ("Maker’s inventory", f"Facing the real rack, left to right — {rack}"),
        ]
    door = data["exit"]
    locks = [f"{room} = {stamp}" for room, stamp in zip(DOORS, data["stamps"])]
    return [
        ("Security log", f"Only the {door} passage was locked after the attack.") if archive else
        ("Footprint cast", f"The killer fled through the {door} passage and locked it."),
        ("Fitter’s bill", " · ".join(reversed(locks))) if archive else
        ("Lock register", " · ".join(locks)),
    ]


def explanation(key, data):
    answer = combine(key, data)
    if key == "photo":
        return f"At midnight the cameras read {answer}. Anyone there at {answer} was outside the ballroom."
    if key == "mask":
        return f"Reversing the reflected row puts the {answer} mask in the killer’s position."
    return f"The {data['exit']} lock accepts only a {answer} key."
