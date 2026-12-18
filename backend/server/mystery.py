"""The case is data. The narrator never gets to write evidence."""

import random
import secrets
from itertools import product

# Name, public occupation, private stake. The stake is a reason to lie, not proof of guilt.
CAST = [
    ("Vera Bell", "Jazz singer", "Vale owned the only recording of your debut. He planned to sell it under someone else’s name."),
    ("Felix Hart", "Magician", "You stole your best trick from Vale. Tonight he threatened to teach it to the whole ballroom."),
    ("Iris Dale", "Botanist", "You sold Vale a common orchid as a rare specimen. He wanted a public apology at midnight."),
    ("Hugo Frost", "Watchmaker", "You pawned the original works of the hotel clock. Vale recognised them in a shop window."),
    ("Nina Park", "Photographer", "Your prize-winning shot was staged. Vale kept the negatives that could prove it."),
    ("Otis Gray", "Hotel chef", "Vale was about to publish your family recipes as his own. He even kept your mother’s notes."),
    ("Ada Stone", "Architect", "Vale took credit for your design of the hotel. He planned to erase your signature from the plans."),
    ("Leo Finch", "Ski champion", "You paid a rival to lose the winter cup. Vale had a copy of the cheque."),
    ("Mira Shah", "Novelist", "Vale recognised his private letters in your bestseller. He had already called a newspaper."),
    ("Kit Reed", "Concierge", "You have been renting the empty suites for cash. Vale asked to see the books tonight."),
    ("Bea Lane", "Art dealer", "You sold Vale a fake portrait. The real one was due to arrive with the morning train."),
]
MIN_PLAYERS, MAX_PLAYERS = 4, len(CAST)

TRAITS = {
    "mask": {
        "values": ["Fox", "Owl", "Stag"],
        "title": "Behind the mask",
        "trace": "The ballroom photographer caught the attack in a mirror. The killer wore the {value} mask.",
        "sources": [
            "In the masquerade album, {name} wears the {value} mask.",
            "The mask maker’s fitting card pairs {name} with the {value} mask.",
            "A tiny portrait in the programme shows {name} in the {value} mask.",
            "At the last waltz, you recognised {name} behind the {value} mask.",
        ],
        "archive": "A torn costume list puts {name} in one of two masks",
    },
    "cloak": {
        "values": ["Scarlet", "Ivory", "Emerald"],
        "title": "A thread of velvet",
        "trace": "Vale tore a strip from the killer’s cloak. The velvet in his hand is {value}.",
        "sources": [
            "You held the door as {name} swept by in a {value} cloak.",
            "A tailor’s receipt records a {value} velvet cloak for {name}.",
            "On the grand staircase you spotted {name} in a {value} cloak.",
            "The cloakroom ticket for {name} describes {value} velvet.",
        ],
        "archive": "The laundry book narrows the cloak for {name} to two colours",
    },
    "key": {
        "values": ["Moon", "Sun", "Star"],
        "title": "The final turn",
        "trace": "The killer broke their key locking the door on the way out. Its brass stem bears a {value} stamp.",
        "sources": [
            "The key register lists {name} beside a {value} stamp.",
            "You remember the {value} on the brass key pinned to the sash of {name}.",
            "A close-up of the toast shows {name} carrying a {value} key.",
            "The porter drew a {value} beside the key issued to {name}.",
        ],
        "archive": "A blurred photo of the key for {name} leaves two possible stamps",
    },
}
AXES = list(TRAITS)


def make_truth(size, rng=None):
    """Choose a culprit, then construct a consistent world around them."""
    if not MIN_PLAYERS <= size <= MAX_PLAYERS:
        raise ValueError("Unsupported number of guests")
    rng = rng or secrets.SystemRandom()
    cast = rng.sample(range(len(CAST)), size)
    culprit = rng.randrange(size)
    signature = tuple(rng.choice(TRAITS[k]["values"]) for k in AXES)

    # A near match for each dimension guarantees every pair of traces is ambiguous.
    profiles = []
    for axis, key in enumerate(AXES):
        other = list(signature)
        other[axis] = rng.choice([v for v in TRAITS[key]["values"] if v != signature[axis]])
        profiles.append(tuple(other))
    universe = product(*(TRAITS[key]["values"] for key in AXES))
    profiles.extend(rng.sample([p for p in universe if p != signature and p not in profiles], size - 4))
    rng.shuffle(profiles)
    profiles.insert(culprit, signature)
    return {"culprit": culprit, "cast": cast, "profiles": [dict(zip(AXES, p)) for p in profiles]}


def derive(truth, rng=None):
    """Each card describes one suspect. The keeper is a different, secret seat."""
    rng = rng or secrets.SystemRandom()
    profiles = truth["profiles"]
    acts = {}
    for key in AXES:
        values = TRAITS[key]["values"]
        target = profiles[truth["culprit"]][key]
        keepers = list(range(len(profiles)))
        rng.shuffle(keepers)
        cards = []
        for i, owner in enumerate(keepers):
            suspect = keepers[(i + 1) % len(keepers)]
            actual = profiles[suspect][key]
            # A separate source with a weaker constraint. It must never make an
            # excluded suspect compatible with this trace or rule out a match.
            decoy = rng.choice([v for v in values if v not in (actual, target)])
            cards.append({"owner": owner, "suspect": suspect, "allowed": [actual],
                          "backup": sorted([actual, decoy]), "source": i % 4})
        acts[key] = {"target": target, "cards": cards}
    return {"truth": truth, "acts": acts}


def solve(size, acts):
    """Enumerate all suspects compatible with the observations alone."""
    possible = set(range(size))
    for act in acts:
        for card in act["cards"]:
            if act["target"] not in card["allowed"]:
                possible.discard(card["suspect"])
    return possible


def verify(case):
    truth, acts = case["truth"], case["acts"]
    profiles = truth["profiles"]
    size = len(profiles)
    seats = set(range(size))
    if set(acts) != set(AXES) or len(set(truth["cast"])) != size:
        raise ValueError("Incomplete case")
    for key, act in acts.items():
        cards = act["cards"]
        if (len(cards) != size or {c["suspect"] for c in cards} != seats
                or act["target"] != profiles[truth["culprit"]][key]):
            raise ValueError("Invalid trace")
        for c in cards:
            actual = profiles[c["suspect"]][key]
            if (actual not in c["allowed"] or actual not in c["backup"]
                    or not set(c["allowed"] + c["backup"]) <= set(TRAITS[key]["values"])
                    or (act["target"] in c["backup"]) != (actual == act["target"])
                    or (act["target"] in c["allowed"]) != (actual == act["target"])):
                raise ValueError("Contradictory evidence")
        if len(solve(size, [a for k, a in acts.items() if k != key])) < 2:
            raise ValueError("A trace is redundant")
    if solve(size, acts.values()) != {truth["culprit"]}:
        raise ValueError("No unique solution")


def reseal(case, departed, recipients):
    """Keep public observations intact. Replace unpublished ones in private."""
    rng = random.SystemRandom()
    for act in case["acts"].values():
        for card in act["cards"]:
            if card["owner"] == departed and not card.get("shared"):
                alternatives = [i for i in recipients if i != card["suspect"]]
                card.update(owner=rng.choice(alternatives or recipients),
                            allowed=card["backup"], archive=True)
                card.pop("source", None)
    verify(case)


def character(case, seat):
    return CAST[case["truth"]["cast"][seat]]


def describe(case, key, card):
    trait = TRAITS[key]
    name = character(case, card["suspect"])[0]
    if card.get("archive"):
        return trait["archive"].format(name=name) + " — " + " or ".join(card["allowed"]) + "."
    value = card["allowed"][0]
    if key == "cloak":
        value = value.lower()
    line = trait["sources"][card["source"]].format(name=name, value=value)
    return line.replace(" a ivory", " an ivory").replace(" a emerald", " an emerald")
